from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from enxuto.agent import Agent
from enxuto.chunking import load_and_chunk_kb
from enxuto.pricing import ExchangeRateProvider, calculate_cost, compare_costs
from enxuto.providers import get_provider
from enxuto.retrieval import Retriever

load_dotenv()

DEFAULT_KB_DIR = Path(__file__).resolve().parent.parent / "kb"
DEFAULT_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


class CompareRequest(BaseModel):
    """Entrada do endpoint POST /compare."""

    pergunta: str = Field(..., min_length=1, description="Pergunta do cliente para comparar os dois modos.")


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
    agent: Agent | None = None,
    exchange_provider: ExchangeRateProvider | None = None,
    frontend_dist: Path | None = None,
) -> FastAPI:
    """Cria a aplicação FastAPI com dependências injetáveis para facilitar os testes."""
    active_agent = agent or Agent(
        retriever=Retriever(load_and_chunk_kb(DEFAULT_KB_DIR)),
        provider=get_provider(),
    )
    active_fx = exchange_provider or ExchangeRateProvider()
    dist_dir = frontend_dist or DEFAULT_FRONTEND_DIST

    api = FastAPI(title="Enxuto — Comparador de Custo por Mensagem")

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        api.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "provider": active_agent.provider.name}

    @api.post("/compare")
    def compare(payload: CompareRequest) -> dict[str, Any]:
        question = payload.pergunta.strip()
        verboso_reply = active_agent.reply(question, mode="verboso")
        enxuto_reply = active_agent.reply(question, mode="enxuto")

        fx = active_fx.get_rate()
        verboso_cost = calculate_cost(
            messages=len(verboso_reply.resposta),
            estimated_tokens=verboso_reply.tokens_estimados,
            usd_to_brl=fx.rate,
        )
        enxuto_cost = calculate_cost(
            messages=len(enxuto_reply.resposta),
            estimated_tokens=enxuto_reply.tokens_estimados,
            usd_to_brl=fx.rate,
        )
        savings = compare_costs(verboso=verboso_cost, enxuto=enxuto_cost)

        return {
            "encontrou": enxuto_reply.encontrou,
            "fontes_usadas": enxuto_reply.fontes_usadas,
            "provider": active_agent.provider.name,
            "usd_to_brl": fx.rate,
            "cambio_fonte": fx.fonte,
            "usou_mcp": False,
            "pii_mascarado": False,
            "verboso": {
                "mensagens": verboso_reply.resposta,
                "custo_usd": verboso_cost.custo_usd,
                "custo_brl": verboso_cost.custo_brl,
                "tokens_estimados": verboso_cost.tokens_estimados,
            },
            "enxuto": {
                "mensagens": enxuto_reply.resposta,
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
