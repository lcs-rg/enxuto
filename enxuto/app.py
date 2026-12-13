from collections import defaultdict, deque
import os
from pathlib import Path
import time
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from enxuto.chunking import load_and_chunk_kb
from enxuto.graph import EnxutoGraphRunner
from enxuto.pricing import ExchangeRateProvider, compare_costs
from enxuto.providers import FALLBACK_PROVIDER_NAME, get_provider
from enxuto.retrieval import Retriever

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_KB_DIR = PROJECT_ROOT / "kb"
DEFAULT_FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
DEFAULT_RATE_LIMIT_PER_MINUTE = 20


class CompareRequest(BaseModel):
    """Entrada do endpoint POST /compare."""

    pergunta: str = Field(..., min_length=1, description="Pergunta do cliente para comparar os dois modos.")


class _IPRateLimiter:
    """Rate limiter enxuto por IP em janela deslizante de 60s para proteger o deploy público."""

    def __init__(self, max_requests: int = DEFAULT_RATE_LIMIT_PER_MINUTE, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, ip: str) -> bool:
        if self.max_requests <= 0:
            return True
        now = time.monotonic()
        bucket = self._hits[ip]
        while bucket and (now - bucket[0]) >= self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


def _resolve_client_ip(request: Request) -> str:
    """Respeita X-Forwarded-For (proxy do Hugging Face Spaces / Render) com fallback para client.host."""
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _fallback_html() -> str:
    return (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'/>"
        "<title>Enxuto — /compare</title></head><body style='font-family:system-ui;padding:2rem;'>"
        "<h1>Enxuto — API pronta</h1>"
        "<p>O build do front-end ainda não foi gerado. Rode <code>cd frontend; npm install; npm run build</code> "
        "e recarregue esta página, ou envie um <code>POST /compare</code>.</p></body></html>"
    )


def create_app(
    *,
    runner: EnxutoGraphRunner | None = None,
    exchange_provider: ExchangeRateProvider | None = None,
    frontend_dist: Path | None = None,
    rate_limit_per_minute: int | None = None,
) -> FastAPI:
    """Cria a aplicação FastAPI orquestrada pelo grafo LangGraph."""
    active_runner = runner or EnxutoGraphRunner(
        retriever=Retriever(load_and_chunk_kb(DEFAULT_KB_DIR)),
        provider=get_provider(),
    )
    active_fx = exchange_provider or ExchangeRateProvider()
    dist_dir = frontend_dist or DEFAULT_FRONTEND_DIST
    limit = (
        rate_limit_per_minute
        if rate_limit_per_minute is not None
        else int(os.getenv("RATE_LIMIT_PER_MINUTE", str(DEFAULT_RATE_LIMIT_PER_MINUTE)))
    )
    limiter = _IPRateLimiter(max_requests=limit)

    api = FastAPI(title="Enxuto — Comparador de Custo por Mensagem")

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        api.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "provider": active_runner.provider.name}

    @api.post("/compare")
    def compare(payload: CompareRequest, request: Request) -> dict[str, Any]:
        client_ip = _resolve_client_ip(request)
        if not limiter.allow(client_ip):
            raise HTTPException(
                status_code=429,
                detail="Limite de requisições por minuto atingido para este IP. Aguarde alguns segundos e tente novamente.",
            )

        question = payload.pergunta.strip()
        fx = active_fx.get_rate()

        verboso_state = active_runner.run(question=question, mode="verboso", usd_to_brl=fx.rate)
        enxuto_state = active_runner.run(question=question, mode="enxuto", usd_to_brl=fx.rate)

        verboso_cost = verboso_state["custo"]
        enxuto_cost = enxuto_state["custo"]
        savings = compare_costs(verboso=verboso_cost, enxuto=enxuto_cost)

        # Transparência real: se qualquer modo degradou para fallback, reporta explicitamente
        used_providers = {
            verboso_state.get("provider", active_runner.provider.name),
            enxuto_state.get("provider", active_runner.provider.name),
        }
        effective_provider = (
            FALLBACK_PROVIDER_NAME
            if FALLBACK_PROVIDER_NAME in used_providers
            else enxuto_state.get("provider", active_runner.provider.name)
        )

        combined_sources = list(
            dict.fromkeys(
                [*enxuto_state["fontes_usadas"], *verboso_state["fontes_usadas"]]
            )
        )

        return {
            "encontrou": enxuto_state["encontrou"],
            "fontes_usadas": combined_sources,
            "provider": effective_provider,
            "usd_to_brl": fx.rate,
            "cambio_fonte": fx.fonte,
            "usou_mcp": enxuto_state.get("usou_mcp", False),
            "pii_mascarado": enxuto_state.get("pii_mascarado", False),
            "pergunta_exibicao": enxuto_state.get("pergunta", question),
            "verboso": {
                "mensagens": verboso_state["resposta"],
                "custo_usd": verboso_cost.custo_usd,
                "custo_brl": verboso_cost.custo_brl,
                "tokens_estimados": verboso_cost.tokens_estimados,
            },
            "enxuto": {
                "mensagens": enxuto_state["resposta"],
                "custo_usd": enxuto_cost.custo_usd,
                "custo_brl": enxuto_cost.custo_brl,
                "tokens_estimados": enxuto_cost.tokens_estimados,
            },
            "economia": {
                "percentual": savings.percentual,
                "usd": savings.usd,
                "brl": savings.brl,
            },
        }

    def _serve_frontend() -> Any:
        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
        return HTMLResponse(_fallback_html())

    @api.get("/")
    def index_page() -> Any:
        return _serve_frontend()

    @api.get("/compare")
    def compare_page() -> Any:
        return _serve_frontend()

    return api


app = create_app()
