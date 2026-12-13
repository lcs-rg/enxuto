from fastapi.testclient import TestClient
import httpx
import pytest

from enxuto.app import create_app
from enxuto.pricing import ExchangeRateProvider


@pytest.fixture()
def client() -> TestClient:
    """App de teste 100% offline usando transporte mockado (zero chamada de rede)."""
    offline_transport = httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ConnectError("offline")))
    fx = ExchangeRateProvider(fallback_rate=5.80, transport=offline_transport)
    app = create_app(exchange_provider=fx)
    return TestClient(app)


def test_post_compare_returns_full_contract_for_on_topic_question(client: TestClient) -> None:
    """POST /compare retorna o contrato JSON completo mostrando 4 msgs vs 1 msg e 75% de economia."""
    response = client.post(
        "/compare",
        json={"pergunta": "Comprei um vestido e ficou grande, como faço a troca de tamanho?"},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["encontrou"] is True
    assert data["fontes_usadas"] == ["troca-de-tamanho.md"]
    assert data["provider"] == "offline"
    assert data["usd_to_brl"] == pytest.approx(5.80)
    assert data["cambio_fonte"] == "configurado"
    assert data["usou_mcp"] is False
    assert data["pii_mascarado"] is False

    assert len(data["verboso"]["mensagens"]) == 4
    assert len(data["enxuto"]["mensagens"]) == 1
    assert data["verboso"]["custo_usd"] == pytest.approx(0.0272)
    assert data["enxuto"]["custo_usd"] == pytest.approx(0.0068)
    assert data["economia"]["percentual"] == pytest.approx(75.0)


def test_post_compare_returns_rag_gate_zero_tokens_for_off_topic_question(client: TestClient) -> None:
    """Pergunta fora de escopo retorna encontrou=False, fontes vazias e 0 tokens nos dois modos."""
    response = client.post(
        "/compare",
        json={"pergunta": "Qual a previsão do tempo em São Paulo amanhã?"},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["encontrou"] is False
    assert data["fontes_usadas"] == []
    assert data["verboso"]["tokens_estimados"] == 0
    assert data["enxuto"]["tokens_estimados"] == 0
    assert len(data["verboso"]["mensagens"]) == 1
    assert len(data["enxuto"]["mensagens"]) == 1


def test_get_compare_serves_html_page(client: TestClient) -> None:
    """GET /compare responde 200 com HTML pronto para abrir no navegador."""
    response = client.get("/compare")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
