from pathlib import Path
import sys

from fastapi.testclient import TestClient
import httpx
import pytest

from enxuto.app import create_app
from enxuto.chunking import load_and_chunk_kb
from enxuto.graph import EnxutoGraphRunner
from enxuto.pricing import ExchangeRateProvider
from enxuto.retrieval import Retriever
from mcp_server.client import LojaToolsMCPClient


@pytest.fixture(scope="module")
def retriever() -> Retriever:
    return Retriever(load_and_chunk_kb(Path("kb")))


def test_mcp_consultar_pedido_via_stdio_contrasts_verboso_vs_enxuto(retriever: Retriever) -> None:
    """Consulta real ao servidor MCP loja-tools (stdio): verboso narra passos (4 msgs) vs enxuto (1 msg)."""
    offline_fx = ExchangeRateProvider(
        fallback_rate=5.80,
        transport=httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ConnectError("offline"))),
    )
    runner = EnxutoGraphRunner(retriever=retriever, mcp_client=LojaToolsMCPClient())
    client = TestClient(create_app(runner=runner, exchange_provider=offline_fx))

    resp = client.post("/compare", json={"pergunta": "Qual o status e rastreio do pedido AUR-1042?"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["encontrou"] is True
    assert data["usou_mcp"] is True
    assert data["fontes_usadas"] == ["mcp:loja-tools/consultar_pedido"]
    assert len(data["verboso"]["mensagens"]) == 4
    assert len(data["enxuto"]["mensagens"]) == 1
    assert "AUR-1042" in data["enxuto"]["mensagens"][0]
    assert "BR987654321AUR" in data["enxuto"]["mensagens"][0]
    assert data["economia"]["percentual"] == pytest.approx(75.0)


def test_mcp_verificar_estoque_via_stdio_returns_grounded_stock(retriever: Retriever) -> None:
    """Consulta de estoque aciona verificar_estoque no servidor MCP loja-tools."""
    runner = EnxutoGraphRunner(retriever=retriever, mcp_client=LojaToolsMCPClient())

    state = runner.run("Tem estoque do Vestido Midi Linho tamanho M?", mode="enxuto")

    assert state["encontrou"] is True
    assert state["usou_mcp"] is True
    assert state["fontes_usadas"] == ["mcp:loja-tools/verificar_estoque"]
    assert len(state["resposta"]) == 1
    assert "Vestido Midi Linho" in state["resposta"][0]
    assert "disponível" in state["resposta"][0].lower()


def test_mcp_server_down_falls_back_gracefully_without_breaking_kb(retriever: Retriever) -> None:
    """Se o servidor MCP cair, perguntas da base e de rastreio continuam funcionando sem erro."""
    broken_mcp = LojaToolsMCPClient(
        server_command=sys.executable,
        server_args=["-c", "import sys; sys.exit(1)"],
    )
    runner = EnxutoGraphRunner(retriever=retriever, mcp_client=broken_mcp)

    # 1. Pergunta normal da KB continua intacta
    kb_state = runner.run("Comprei um vestido e ficou grande, como faço a troca de tamanho?", mode="enxuto")
    assert kb_state["encontrou"] is True
    assert kb_state["usou_mcp"] is False
    assert kb_state["fontes_usadas"] == ["troca-de-tamanho.md"]

    # 2. Pergunta de rastreio com código cai graciosamente na política de rastreio da KB
    fallback_state = runner.run("Como rastrear o pedido AUR-1042?", mode="enxuto")
    assert fallback_state["encontrou"] is True
    assert fallback_state["usou_mcp"] is False
    assert fallback_state["fontes_usadas"] == ["rastreio-de-pedido.md"]
