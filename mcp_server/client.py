"""Cliente MCP local via stdio com timeout curto e fallback resiliente para a base KB."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import re
import sys
from typing import Any
import unicodedata

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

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
    """Conecta via stdio ao servidor local mcp_server.loja_tools com fallback seguro em falhas."""

    def __init__(
        self,
        *,
        server_command: str | None = None,
        server_args: list[str] | None = None,
        timeout_seconds: float = 8.0,
    ) -> None:
        self.server_command = server_command or sys.executable
        self.server_args = server_args if server_args is not None else ["-m", "mcp_server.loja_tools"]
        self.timeout_seconds = timeout_seconds

    async def _call_tool_async(self, tool_name: str, arguments: dict[str, str]) -> dict[str, Any]:
        params = StdioServerParameters(
            command=self.server_command,
            args=self.server_args,
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)
                return _parse_mcp_tool_content(result)

    def _run_coro(self, tool_name: str, arguments: dict[str, str]) -> dict[str, Any]:
        async def _bounded() -> dict[str, Any]:
            return await asyncio.wait_for(
                self._call_tool_async(tool_name, arguments),
                timeout=self.timeout_seconds,
            )

        try:
            asyncio.get_running_loop()
            # Caso chamado dentro de um event loop já ativo, executa em thread isolada
            with ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, _bounded()).result(timeout=self.timeout_seconds + 1.0)
        except RuntimeError:
            return asyncio.run(_bounded())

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
            # Se o servidor MCP cair ou não responder, a aplicação segue intacta pela base KB
            return MCPToolCallResult(
                usou_mcp=False,
                ferramenta=tool_name,
                dados=None,
                erro=str(exc),
            )
