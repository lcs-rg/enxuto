"""Cliente MCP local via stdio com sessão persistente reutilizável e fallback resiliente para a base KB."""

import asyncio
import atexit
from dataclasses import dataclass
import json
import logging
from pathlib import Path
import re
import sys
import threading
from typing import Any
import unicodedata

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent

_ORDER_CODE_RE = re.compile(r"\b(AUR-\d{3,6})\b", re.IGNORECASE)
_STOCK_KEYWORDS = ("estoque", "disponivel", "disponibilidade", "tem tamanho", "tem o tamanho")
_KNOWN_PRODUCTS = (
    "Vestido Midi Linho",
    "Vestido Tubinho Alfaiataria",
    "Camisa Social Branca",
    "Blusa Canelada Manga Curta",
    "Calça Alfaiataria Bege",
    "Blazer Estruturado Azul-Marinho",
    "Mocassim Couro Sintético Caramelo",
    "Tênis Casual Branco Minimalista",
)
_SIZE_RE = re.compile(r"\b(?:tamanho\s+)?(PP|GG|P|M|G|3[4-9]|4[01])\b", re.IGNORECASE)


@dataclass(frozen=True)
class MCPToolCallResult:
    """Resultado de uma tentativa de chamada ao servidor MCP loja-tools."""

    usou_mcp: bool
    ferramenta: str | None
    dados: dict[str, Any] | None
    erro: str | None = None


def _normalize(text: str) -> str:
    nfd = unicodedata.normalize("NFD", text.lower())
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def detect_tool_intent(question: str) -> tuple[str, dict[str, str]] | None:
    """Identifica de forma determinística se a pergunta pede ação (pedido/estoque) em vez de política KB."""
    order_match = _ORDER_CODE_RE.search(question)
    if order_match:
        return ("consultar_pedido", {"codigo_pedido": order_match.group(1).upper()})

    norm = _normalize(question)
    if any(kw in norm for kw in _STOCK_KEYWORDS):
        matched_product = ""
        for product in _KNOWN_PRODUCTS:
            if _normalize(product) in norm:
                matched_product = product
                break
        if not matched_product:
            # Tenta capturar palavra-chave simples de peça (vestido, camisa, calca)
            for fallback_name, product in (
                ("vestido", "Vestido Midi Linho"),
                ("camisa", "Camisa Social Branca"),
                ("blusa", "Blusa Canelada Manga Curta"),
                ("calca", "Calça Alfaiataria Bege"),
                ("blazer", "Blazer Estruturado Azul-Marinho"),
                ("mocassim", "Mocassim Couro Sintético Caramelo"),
                ("tenis", "Tênis Casual Branco Minimalista"),
            ):
                if fallback_name in norm:
                    matched_product = product
                    break

        size_match = _SIZE_RE.search(question)
        if matched_product and size_match:
            return (
                "verificar_estoque",
                {"produto": matched_product, "tamanho": size_match.group(1).upper()},
            )

    return None


def _parse_mcp_tool_content(call_result: Any) -> dict[str, Any]:
    """Extrai o dicionário retornado pelo servidor MCP (structuredContent ou TextContent JSON)."""
    structured = getattr(call_result, "structuredContent", None)
    if isinstance(structured, dict):
        if "result" in structured and isinstance(structured["result"], dict):
            return structured["result"]
        return structured

    for block in getattr(call_result, "content", []) or []:
        text = getattr(block, "text", None)
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return {"texto": text}
    return {}


class LojaToolsMCPClient:
    """Conecta via stdio ao servidor local mcp_server.loja_tools mantendo sessão quente com fallback seguro."""

    def __init__(
        self,
        *,
        server_command: str | None = None,
        server_args: list[str] | None = None,
        timeout_seconds: float = 25.0,
        cwd: Path | str | None = None,
    ) -> None:
        self.server_command = server_command or sys.executable
        self.server_args = server_args if server_args is not None else ["-m", "mcp_server.loja_tools"]
        self.timeout_seconds = timeout_seconds
        self.cwd = Path(cwd) if cwd is not None else _PROJECT_ROOT

        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._worker_task: asyncio.Task[None] | None = None
        self._queue: asyncio.Queue[tuple[str, dict[str, str], asyncio.Future[dict[str, Any]]] | None] | None = None
        self._ready: asyncio.Event | None = None
        self._startup_error: BaseException | None = None

        atexit.register(self.close)

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        if self._loop is not None and not self._loop.is_closed():
            return self._loop

        loop = asyncio.new_event_loop()
        ready_evt = threading.Event()

        def _runner() -> None:
            asyncio.set_event_loop(loop)
            ready_evt.set()
            loop.run_forever()

        thread = threading.Thread(target=_runner, name="enxuto-mcp-stdio", daemon=True)
        thread.start()
        ready_evt.wait(timeout=5.0)

        self._loop = loop
        self._thread = thread
        return loop

    async def _session_worker(self) -> None:
        """Mantém stdio_client + ClientSession na mesma Task (requisito do anyio) e atende chamadas pela fila."""
        assert self._queue is not None
        assert self._ready is not None

        params = StdioServerParameters(
            command=self.server_command,
            args=self.server_args,
            cwd=str(self.cwd),
        )
        try:
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    self._ready.set()
                    while True:
                        item = await self._queue.get()
                        if item is None:
                            break
                        tool_name, arguments, fut = item
                        try:
                            result = await session.call_tool(tool_name, arguments=arguments)
                            if not fut.done():
                                fut.set_result(_parse_mcp_tool_content(result))
                        except BaseException as exc:
                            if not fut.done():
                                fut.set_exception(exc)
                            raise
        except BaseException as exc:
            self._startup_error = exc
            if not self._ready.is_set():
                self._ready.set()
            # Libera qualquer chamada pendente na fila para não ficar bloqueada até timeout
            while not self._queue.empty():
                pending = self._queue.get_nowait()
                if pending is not None:
                    _, _, fut = pending
                    if not fut.done():
                        fut.set_exception(exc)

    async def _ensure_worker_async(self) -> None:
        if self._worker_task is not None and not self._worker_task.done():
            return

        self._queue = asyncio.Queue()
        self._ready = asyncio.Event()
        self._startup_error = None
        self._worker_task = asyncio.create_task(self._session_worker())

    async def _shutdown_worker_async(self) -> None:
        task = self._worker_task
        queue = self._queue
        self._worker_task = None
        self._queue = None
        self._ready = None

        if task is None:
            return

        if not task.done():
            if queue is not None:
                queue.put_nowait(None)
            try:
                await asyncio.wait_for(task, timeout=2.0)
            except BaseException:
                task.cancel()
                try:
                    await task
                except BaseException:
                    pass

    async def _call_tool_async(self, tool_name: str, arguments: dict[str, str]) -> dict[str, Any]:
        await self._ensure_worker_async()
        assert self._ready is not None
        assert self._queue is not None

        await self._ready.wait()
        if self._startup_error is not None or self._worker_task is None or self._worker_task.done():
            err = self._startup_error or RuntimeError("Servidor MCP encerrado inesperadamente.")
            await self._shutdown_worker_async()
            raise err

        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        await self._queue.put((tool_name, arguments, fut))
        return await fut

    def _run_coro(self, tool_name: str, arguments: dict[str, str]) -> dict[str, Any]:
        with self._lock:
            loop = self._ensure_loop()
            future = asyncio.run_coroutine_threadsafe(
                asyncio.wait_for(self._call_tool_async(tool_name, arguments), timeout=self.timeout_seconds),
                loop,
            )
            try:
                return future.result(timeout=self.timeout_seconds + 1.0)
            except BaseException:
                future.cancel()
                # Reinicia o worker na próxima chamada caso o pipe tenha travado ou fechado
                try:
                    asyncio.run_coroutine_threadsafe(self._shutdown_worker_async(), loop).result(timeout=2.5)
                except BaseException:
                    pass
                raise

    def close(self) -> None:
        """Encerra ordenadamente o subprocesso MCP e o event loop dedicado."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self._shutdown_worker_async(), loop).result(timeout=2.5)
        except BaseException:
            pass
        try:
            loop.call_soon_threadsafe(loop.stop)
        except BaseException:
            pass

    def call_for_question(self, question: str) -> MCPToolCallResult:
        """Executa a ferramenta MCP se a pergunta pedir ação; qualquer erro degrada sem exceção."""
        intent = detect_tool_intent(question)
        if intent is None:
            return MCPToolCallResult(usou_mcp=False, ferramenta=None, dados=None)

        tool_name, arguments = intent
        try:
            data = self._run_coro(tool_name, arguments)
            if not data:
                return MCPToolCallResult(
                    usou_mcp=False,
                    ferramenta=tool_name,
                    dados=None,
                    erro="Resposta vazia do servidor MCP.",
                )
            return MCPToolCallResult(usou_mcp=True, ferramenta=tool_name, dados=data)
        except Exception as exc:
            logger.warning("Falha na chamada MCP '%s' (fallback para KB): %s", tool_name, exc)
            # Se o servidor MCP cair ou não responder, a aplicação segue intacta pela base KB
            return MCPToolCallResult(
                usou_mcp=False,
                ferramenta=tool_name,
                dados=None,
                erro=str(exc),
            )
