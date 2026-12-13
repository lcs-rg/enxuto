from pathlib import Path

import pytest

from enxuto.agent import NOT_FOUND_MESSAGE, Agent
from enxuto.chunking import Chunk, load_and_chunk_kb
from enxuto.providers import OfflineProvider, ProviderOutput
from enxuto.retrieval import Retriever


@pytest.fixture(scope="module")
def retriever() -> Retriever:
    return Retriever(load_and_chunk_kb(Path("kb")))


def test_enxuto_mode_replies_in_single_message_with_used_sources(retriever: Retriever) -> None:
    """No modo enxuto, uma pergunta da base é resolvida em 1 única mensagem com fonte usada."""
    agent = Agent(retriever=retriever, provider=OfflineProvider())

    result = agent.reply("Comprei um vestido e ficou grande, como faço a troca de tamanho?", mode="enxuto")

    assert result.encontrou is True
    assert len(result.resposta) == 1
    assert result.fontes_usadas == ["troca-de-tamanho.md"]
    assert "troca-de-tamanho.md" in result.resposta[0]
    assert result.tokens_estimados > 0
    assert set(result.to_dict().keys()) == {"resposta", "encontrou", "fontes_usadas"}


def test_verboso_mode_splits_reply_into_multiple_messages_using_same_sources(retriever: Retriever) -> None:
    """No modo verboso, a mesma pergunta gera ~4 mensagens usando as mesmas fontes."""
    agent = Agent(retriever=retriever, provider=OfflineProvider())

    enxuto_res = agent.reply("Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?", mode="enxuto")
    verboso_res = agent.reply("Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?", mode="verboso")

    assert verboso_res.encontrou is True
    assert 3 <= len(verboso_res.resposta) <= 4
    assert len(verboso_res.resposta) > len(enxuto_res.resposta)
    assert verboso_res.fontes_usadas == enxuto_res.fontes_usadas == ["pagamento-e-pix.md"]
    assert verboso_res.tokens_estimados > enxuto_res.tokens_estimados


def test_rag_gate_blocks_off_topic_without_calling_provider(retriever: Retriever) -> None:
    """Quando o portão RAG barra, o provider nunca é chamado e os tokens são zero."""

    class SpyProvider:
        name = "spy"

        def generate(self, question: str, chunks: list[Chunk], mode: str) -> ProviderOutput:
            raise AssertionError("Provider não deveria ser chamado quando o portão RAG bloqueia!")

    agent = Agent(retriever=retriever, provider=SpyProvider())

    result = agent.reply("Qual a previsão do tempo em São Paulo amanhã?", mode="enxuto")

    assert result.encontrou is False
    assert result.resposta == [NOT_FOUND_MESSAGE]
    assert result.fontes_usadas == []
    assert result.tokens_estimados == 0


def test_agent_filters_out_sources_not_present_in_retrieved_chunks(retriever: Retriever) -> None:
    """Mesmo que um provider cite uma fonte inventada, apenas fontes recuperadas são retornadas."""

    class HallucinatingSourceProvider:
        name = "stub"

        def generate(self, question: str, chunks: list[Chunk], mode: str) -> ProviderOutput:
            return ProviderOutput(
                resposta=["Resposta de teste."],
                fontes_usadas=[chunks[0].source, "fonte-inventada.md"],
                tokens_estimados=42,
            )

    agent = Agent(retriever=retriever, provider=HallucinatingSourceProvider())

    result = agent.reply("Existe algum cupom de desconto para primeira compra?", mode="enxuto")

    assert result.encontrou is True
    assert result.fontes_usadas == ["cupom-de-desconto.md"]
    assert "fonte-inventada.md" not in result.fontes_usadas
