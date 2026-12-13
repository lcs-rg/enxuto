from fastapi.testclient import TestClient
import httpx
import pytest

from enxuto.app import create_app
from enxuto.pricing import ExchangeRateProvider


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """App de teste 100% offline isolado de qualquer .env local (zero chamada de rede)."""
    monkeypatch.setenv("LLM_PROVIDER", "offline")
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


def test_post_compare_enforces_rate_limit_per_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /compare limita requisições por IP (respeitando X-Forwarded-For) devolvendo 429."""
    monkeypatch.setenv("LLM_PROVIDER", "offline")
    offline_transport = httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ConnectError("offline")))
    fx = ExchangeRateProvider(fallback_rate=5.80, transport=offline_transport)
    limited_client = TestClient(create_app(exchange_provider=fx, rate_limit_per_minute=2))

    headers_ip_a = {"X-Forwarded-For": "203.0.113.10"}
    headers_ip_b = {"X-Forwarded-For": "203.0.113.20"}
    payload = {"pergunta": "Existe algum cupom de desconto para primeira compra?"}

    assert limited_client.post("/compare", json=payload, headers=headers_ip_a).status_code == 200
    assert limited_client.post("/compare", json=payload, headers=headers_ip_a).status_code == 200
    blocked = limited_client.post("/compare", json=payload, headers=headers_ip_a)
    assert blocked.status_code == 429
    # Outro IP continua passando normalmente
    assert limited_client.post("/compare", json=payload, headers=headers_ip_b).status_code == 200
