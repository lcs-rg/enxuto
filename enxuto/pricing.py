from dataclasses import dataclass
import os
import time
from typing import Literal

import httpx

# Tarifas Meta WhatsApp Business Platform no Brasil vigentes desde 01/10/2026 (USD/mensagem)
# Fontes verificadas em 11/12/2026: 360dialog.com e bigin.com.
META_RATES_USD: dict[str, float] = {
    "service": 0.0068,
    "utility": 0.0068,
    "authentication": 0.0068,
    "marketing": 0.0625,
}

# Referência de expansão europeia (dossiê 12/12/2026): Espanha service = US$ 0,0200 (~3x Brasil)
SPAIN_SERVICE_RATE_USD = 0.0200

DEFAULT_USD_TO_BRL = 5.80
EXCHANGE_API_URL = "https://economia.awesomeapi.com.br/json/last/USD-BRL"

ExchangeSource = Literal["ao_vivo", "cache", "configurado"]


@dataclass(frozen=True)
class CostEstimate:
    """Custo estimado de um modo (verboso ou enxuto) para uma pergunta."""

    messages: int
    custo_usd: float
    custo_brl: float
    tokens_estimados: int


@dataclass(frozen=True)
class SavingsEstimate:
    """Economia obtida pelo modo enxuto em relação ao modo verboso."""

    percentual: float
    usd: float
    brl: float


@dataclass(frozen=True)
class ExchangeRate:
    """Cotação USD -> BRL com indicação transparente da origem (ao_vivo, cache ou configurado)."""

    rate: float
    fonte: ExchangeSource


def calculate_cost(
    messages: int,
    estimated_tokens: int,
    usd_to_brl: float = DEFAULT_USD_TO_BRL,
    category: str = "service",
) -> CostEstimate:
    """Calcula custo Meta em USD/BRL a partir da quantidade de mensagens entregues."""
    if category not in META_RATES_USD:
        raise ValueError(f"Categoria Meta desconhecida: '{category}'.")

    unit_usd = META_RATES_USD[category]
    cost_usd = round(messages * unit_usd, 6)
    cost_brl = round(cost_usd * usd_to_brl, 4)
    return CostEstimate(
        messages=messages,
        custo_usd=cost_usd,
        custo_brl=cost_brl,
        tokens_estimados=estimated_tokens,
    )


def compare_costs(verboso: CostEstimate, enxuto: CostEstimate) -> SavingsEstimate:
    """Calcula a economia percentual e nominal (USD/BRL) do modo enxuto sobre o verboso."""
    if verboso.custo_usd <= 0:
        return SavingsEstimate(percentual=0.0, usd=0.0, brl=0.0)

    saved_usd = round(max(0.0, verboso.custo_usd - enxuto.custo_usd), 6)
    # Diferença sobre os valores arredondados garante consistência visual exata na tela
    saved_brl = round(max(0.0, verboso.custo_brl - enxuto.custo_brl), 4)
    pct = round(((verboso.custo_usd - enxuto.custo_usd) / verboso.custo_usd) * 100.0, 2)
    return SavingsEstimate(percentual=max(0.0, pct), usd=saved_usd, brl=saved_brl)


class ExchangeRateProvider:
    """Obtém câmbio USD/BRL ao vivo (opcional) com cache e degradação silenciosa offline."""

    def __init__(
        self,
        *,
        fallback_rate: float | None = None,
        cache_ttl_seconds: float = 900.0,
        timeout_seconds: float = 1.5,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        env_rate = float(os.getenv("USD_TO_BRL", str(DEFAULT_USD_TO_BRL)))
        self.fallback_rate = fallback_rate if fallback_rate is not None else env_rate
        self.cache_ttl_seconds = cache_ttl_seconds
        self.timeout_seconds = timeout_seconds
        self._transport = transport
        self._cached_rate: float | None = None
        self._cached_at: float = 0.0

    def get_rate(self) -> ExchangeRate:
        now = time.monotonic()
        if (
            self._cached_rate is not None
            and self.cache_ttl_seconds > 0
            and (now - self._cached_at) < self.cache_ttl_seconds
        ):
            return ExchangeRate(rate=self._cached_rate, fonte="cache")

        try:
            with httpx.Client(timeout=self.timeout_seconds, transport=self._transport) as client:
                resp = client.get(EXCHANGE_API_URL)
                resp.raise_for_status()
                bid = float(resp.json()["USDBRL"]["bid"])
                if bid > 0:
                    self._cached_rate = round(bid, 4)
                    self._cached_at = now
                    return ExchangeRate(rate=self._cached_rate, fonte="ao_vivo")
        except Exception:
            # Falha de rede nunca quebra a demo: usa último cache ou fallback configurado
            pass

        if self._cached_rate is not None:
            return ExchangeRate(rate=self._cached_rate, fonte="cache")

        return ExchangeRate(rate=round(self.fallback_rate, 4), fonte="configurado")
