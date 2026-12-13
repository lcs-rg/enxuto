import httpx
import pytest

from enxuto.pricing import (
    META_RATES_USD,
    ExchangeRateProvider,
    calculate_cost,
    compare_costs,
)


def test_calculate_cost_uses_meta_brazil_service_and_marketing_rates() -> None:
    """Valida tarifas oficiais Meta Brasil (01/10/2026) em USD e conversão para BRL."""
    service_4 = calculate_cost(messages=4, estimated_tokens=600, usd_to_brl=5.80, category="service")
    service_1 = calculate_cost(messages=1, estimated_tokens=480, usd_to_brl=5.80, category="service")
    marketing_1 = calculate_cost(messages=1, estimated_tokens=100, usd_to_brl=5.80, category="marketing")

    assert META_RATES_USD["service"] == pytest.approx(0.0068)
    assert META_RATES_USD["marketing"] == pytest.approx(0.0625)
    assert service_4.custo_usd == pytest.approx(0.0272)
    assert service_4.custo_brl == pytest.approx(0.1578)
    assert service_1.custo_usd == pytest.approx(0.0068)
    assert service_1.custo_brl == pytest.approx(0.0394)
    assert marketing_1.custo_usd == pytest.approx(0.0625)

    savings = compare_costs(verboso=service_4, enxuto=service_1)
    assert savings.percentual == pytest.approx(75.0)
    assert savings.usd == pytest.approx(0.0204)
    assert savings.brl == pytest.approx(0.1184)


def test_exchange_rate_provider_uses_live_cache_and_offline_fallback() -> None:
    """Sem rede, degrada para valor configurado; se já obteve ao vivo, cai para o cache."""
    # 1. Falha de rede sem cache prévio -> fallback configurado
    failing_transport = httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ConnectError("offline")))
    offline_fx = ExchangeRateProvider(fallback_rate=5.80, transport=failing_transport)
    rate_offline = offline_fx.get_rate()
    assert rate_offline.rate == pytest.approx(5.80)
    assert rate_offline.fonte == "configurado"

    # 2. Sucesso ao vivo seguido de falha de rede -> usa cache sem quebrar
    call_count = {"n": 0}

    def flaky_handler(request: httpx.Request) -> httpx.Response:
        call_count["n"] += 1
        if call_count["n"] == 1:
            return httpx.Response(200, json={"USDBRL": {"bid": "5.95"}})
        raise httpx.ConnectError("rede caiu")

    flaky_fx = ExchangeRateProvider(
        fallback_rate=5.80,
        cache_ttl_seconds=0.0,  # força nova tentativa na 2a chamada para exercitar fallback -> cache
        transport=httpx.MockTransport(flaky_handler),
    )
    first = flaky_fx.get_rate()
    second = flaky_fx.get_rate()

    assert first.rate == pytest.approx(5.95)
    assert first.fonte == "ao_vivo"
    assert second.rate == pytest.approx(5.95)
    assert second.fonte == "cache"
