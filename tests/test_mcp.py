import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import httpx
import pytest

from enxuto.app import create_app
from enxuto.chunking import load_and_chunk_kb
from enxuto.graph import EnxutoGraphRunner
from enxuto.pricing import ExchangeRateProvider
from enxuto.providers import get_provider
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

    # Garante alinhamento exato do pedido AUR-5290 com o roteiro da demo (Ponto Parceiro SP / RET-5290-SP)
    resp_5290 = client.post("/compare", json={"pergunta": "Qual o status do pedido AUR-5290?"})
    assert resp_5290.status_code == 200
    data_5290 = resp_5290.json()
    assert data_5290["usou_mcp"] is True
    assert "Ponto Parceiro" in data_5290["enxuto"]["mensagens"][0]
    assert "RET-5290-SP" in data_5290["enxuto"]["mensagens"][0]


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


def test_mcp_with_groq_accepts_factually_valid_output_and_blocks_hallucinated_numbers(
    monkeypatch: pytest.MonkeyPatch,
    retriever: Retriever,
) -> None:
    """Groq redige retorno do MCP; se código/rastreio vierem exatos usa o LLM, se alterar cai no template."""
    monkeypatch.setenv("GROQ_API_KEY", "chave-ficticia-de-teste")

    # 1. Saída fiel do LLM (contém AUR-1042, BR987654321AUR e 2 dias úteis) -> aceita Groq
    valid_json = json.dumps(
        {
            "resposta": [
                "Seu pedido AUR-1042 está em transporte (rastreio BR987654321AUR, previsão de 2 dias úteis). "
                "Acompanhe em lojaaurora.exemplo/pedidos. Fonte: mcp:loja-tools/consultar_pedido"
            ]
        }
    )
    valid_provider = get_provider(
        "groq",
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={"choices": [{"message": {"content": valid_json}}], "usage": {"total_tokens": 180}},
            )
        ),
    )
    runner_ok = EnxutoGraphRunner(retriever=retriever, provider=valid_provider, mcp_client=LojaToolsMCPClient())
    state_ok = runner_ok.run("Qual o status do pedido AUR-1042?", mode="enxuto")

    assert state_ok["usou_mcp"] is True
    assert state_ok["provider"] == "groq"
    assert state_ok["tokens_estimados"] == 180
    assert "BR987654321AUR" in state_ok["resposta"][0]

    # 2. Saída alucinada do LLM (trocou o código de rastreio!) -> cai no template determinístico exato
    hallucinated_json = json.dumps(
        {
            "resposta": [
                "Seu pedido AUR-1042 está em transporte com rastreio BR000000000ERRADO em 2 dias úteis."
            ]
        }
    )
    bad_provider = get_provider(
        "groq",
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={"choices": [{"message": {"content": hallucinated_json}}], "usage": {"total_tokens": 150}},
            )
        ),
    )
    runner_guard = EnxutoGraphRunner(retriever=retriever, provider=bad_provider, mcp_client=LojaToolsMCPClient())
    state_guard = runner_guard.run("Qual o status do pedido AUR-1042?", mode="enxuto")

    assert state_guard["usou_mcp"] is True
    assert state_guard["provider"] == "offline (fallback)"
    assert "AUR-1042" in state_guard["resposta"][0]
    assert "BR987654321AUR" in state_guard["resposta"][0]
    assert "BR000000000ERRADO" not in state_guard["resposta"][0]
