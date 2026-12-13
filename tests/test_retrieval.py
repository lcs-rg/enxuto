from pathlib import Path

import pytest

from enxuto.chunking import load_and_chunk_kb
from enxuto.retrieval import (
    PROD_EMBEDDING_THRESHOLD,
    TOP_K,
    Retriever,
)


@pytest.fixture(scope="module")
def retriever() -> Retriever:
    chunks = load_and_chunk_kb(Path("kb"))
    return Retriever(chunks)


@pytest.mark.parametrize(
    ("query", "expected_source"),
    [
        ("Comprei um vestido e ficou grande, como faço a troca de tamanho?", "troca-de-tamanho.md"),
        ("Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?", "pagamento-e-pix.md"),
        ("Como faço para rastrear meu pedido da Loja Aurora?", "rastreio-de-pedido.md"),
        ("Existe algum cupom de desconto para primeira compra?", "cupom-de-desconto.md"),
        ("Quanto precisa gastar para ganhar frete grátis?", "frete-gratis.md"),
        ("Os itens que deixei no carrinho ficam reservados?", "recuperacao-de-carrinho.md"),
    ],
)
def test_retrieves_relevant_source_for_on_topic_questions(
    retriever: Retriever,
    query: str,
    expected_source: str,
) -> None:
    """Perguntas da Loja Aurora passam no portão RAG e trazem a fonte correta no TOP_K."""
    results = retriever.search(query)

    assert 1 <= len(results) <= TOP_K
    sources = [r.chunk.source for r in results]
    assert expected_source in sources
    assert results[0].chunk.source == expected_source
    assert results[0].rrf_score > 0
    assert results[0].tfidf_score > 0
    assert PROD_EMBEDDING_THRESHOLD == 0.70


@pytest.mark.parametrize(
    "off_topic_query",
    [
        "Qual a previsão do tempo em São Paulo amanhã?",
        "Me passa uma receita rápida de bolo de cenoura com chocolate",
        "Quem ganhou a última final da Libertadores?",
        "Qual o prazo de validade do meu passaporte brasileiro?",
    ],
)
def test_rag_gate_blocks_off_topic_questions(
    retriever: Retriever,
    off_topic_query: str,
) -> None:
    """Perguntas fora de escopo (mesmo com palavras genéricas como 'prazo') caem no portão RAG."""
    results = retriever.search(off_topic_query)

    assert results == []
