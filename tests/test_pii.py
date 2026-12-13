from pathlib import Path

from fastapi.testclient import TestClient
import httpx

from enxuto.agent import Agent
from enxuto.app import create_app
from enxuto.chunking import Chunk, load_and_chunk_kb
from enxuto.graph import EnxutoGraphRunner
from enxuto.pii import mask_pii
from enxuto.pricing import ExchangeRateProvider
from enxuto.providers import ProviderOutput
from enxuto.retrieval import Retriever


def test_masks_cpf_card_email_and_phone_preserving_order_code() -> None:
    """Mascara CPF, cartão, e-mail e telefone sem tocar no código de pedido AUR-1042."""
    raw = (
        "Quero rastrear o pedido AUR-1042. Meu CPF é 123.456.789-00, "
        "cartão 4532 1234 5678 9010, e-mail maria@exemplo.com e telefone (11) 98765-4321."
    )

    result = mask_pii(raw)

    assert result.pii_mascarado is True
    assert "AUR-1042" in result.masked_text
    assert "[CPF]" in result.masked_text
    assert "[CARTAO]" in result.masked_text
    assert "[EMAIL]" in result.masked_text
    assert "[TELEFONE]" in result.masked_text
    assert "123.456.789-00" not in result.masked_text
    assert "4532 1234 5678 9010" not in result.masked_text
    assert "maria@exemplo.com" not in result.masked_text
    assert "98765-4321" not in result.masked_text


def test_clean_question_keeps_text_unchanged_with_flag_false() -> None:
    """Pergunta comum da Loja Aurora não aciona falso positivo de PII."""
    question = "Comprei um vestido e ficou grande, como faço a troca de tamanho?"

    result = mask_pii(question)

    assert result.pii_mascarado is False
    assert result.masked_text == question


def test_graph_masks_pii_before_provider_and_compare_exposes_flag() -> None:
    """O nó inicial do grafo mascara PII antes de o provider ver o texto e marca pii_mascarado=True."""
    seen_questions: list[str] = []

    class CaptureProvider:
        name = "capture"

        def generate(self, question: str, chunks: list[Chunk], mode: str) -> ProviderOutput:
            seen_questions.append(question)
            return ProviderOutput(
                resposta=["Troca gratuita em até 30 dias."],
                fontes_usadas=[chunks[0].source],
                tokens_estimados=50,
            )

    retriever = Retriever(load_and_chunk_kb(Path("kb")))
    runner = EnxutoGraphRunner(retriever=retriever, provider=CaptureProvider())

    offline_fx = ExchangeRateProvider(
        fallback_rate=5.80,
        transport=httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ConnectError("offline"))),
    )
    client = TestClient(create_app(runner=runner, exchange_provider=offline_fx))

    resp = client.post(
        "/compare",
        json={
            "pergunta": "Como faço a troca de tamanho? Meu CPF é 123.456.789-00 e e-mail ana@teste.com"
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["pii_mascarado"] is True
    assert "123.456.789-00" not in data["pergunta_exibicao"]
    assert "ana@teste.com" not in data["pergunta_exibicao"]
    assert "[CPF]" in data["pergunta_exibicao"]
    assert "[EMAIL]" in data["pergunta_exibicao"]
    assert len(seen_questions) == 2
    assert all("123.456.789-00" not in q and "ana@teste.com" not in q for q in seen_questions)
    assert all("[CPF]" in q and "[EMAIL]" in q for q in seen_questions)

    # Garante também que o fluxo direto Agent.reply mascara PII igualmente (sem vazamento)
    seen_questions.clear()
    direct_agent = Agent(retriever=retriever, provider=CaptureProvider())
    direct_res = direct_agent.reply(
        "Como faço a troca de tamanho? Meu CPF é 123.456.789-00 e e-mail ana@teste.com",
        mode="enxuto",
    )
    assert direct_res.pii_mascarado is True
    assert "123.456.789-00" not in seen_questions[0]
    assert "[CPF]" in seen_questions[0]
