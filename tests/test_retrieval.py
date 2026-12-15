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


# Regressão explícita de TODOS os chips de base (trilha Base + chips históricos)
@pytest.mark.parametrize(
    ("chip_query", "expected_source"),
    [
        ("Comprei um vestido e ficou grande, como faço a troca de tamanho?", "troca-de-tamanho.md"),
        ("Como faço para rastrear meu pedido da Loja Aurora?", "rastreio-de-pedido.md"),
        ("Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?", "pagamento-e-pix.md"),
        ("Como funciona o cashback do Aurora Club?", "programa-fidelidade.md"),
        ("Existe algum cupom de desconto para primeira compra?", "cupom-de-desconto.md"),
        ("Os itens que deixei no carrinho ficam reservados?", "recuperacao-de-carrinho.md"),
    ],
)
def test_current_ui_chips_keep_exact_top1_source_regression(
    retriever: Retriever,
    chip_query: str,
    expected_source: str,
) -> None:
    """Garante que a expansão da KB para 30 tópicos nunca regride o Top-1 dos chips atuais."""
    results = retriever.search(chip_query)

    assert 1 <= len(results) <= TOP_K
    assert results[0].chunk.source == expected_source
    assert results[0].rrf_score > 0
    assert results[0].tfidf_score > 0
    assert PROD_EMBEDDING_THRESHOLD == 0.70


@pytest.mark.parametrize(
    ("query", "expected_source"),
    [
        ("Oi", "boas-vindas-e-menu.md"),
        ("Olá, tudo bem?", "boas-vindas-e-menu.md"),
        ("Quem é você?", "sobre-a-loja-e-assistente.md"),
        ("Qual a sua função?", "sobre-a-loja-e-assistente.md"),
        ("O que você faz?", "sobre-a-loja-e-assistente.md"),
        ("O que a Loja Aurora vende?", "sobre-a-loja-e-assistente.md"),
        ("Vocês têm loja física ou showroom?", "lojas-fisicas-e-falar-com-humano.md"),
        ("Esqueci minha senha de login", "conta-login-e-senha.md"),
        ("A Loja Aurora é confiável e segura?", "compra-segura-e-confiabilidade.md"),
        ("Peça em promoção ou Black Friday tem troca?", "promocoes-liquidacao-e-outlet.md"),
        ("Recebi o produto errado no meu pedido", "item-errado-ou-pedido-incompleto.md"),
        ("Como funciona o cashback do Aurora Club?", "programa-fidelidade.md"),
        ("Vocês vendem vale-presente e embrulham para presente sem preço na etiqueta?", "vale-presente-e-embalagem.md"),
        ("Posso retirar meu pedido em um ponto parceiro em São Paulo?", "retirada-ponto-parceiro.md"),
        ("Quais modelos de vestido de linho vocês têm e qual o preço?", "catalogo-vestidos.md"),
        ("A bolsa tote preta cabe um notebook de 14 polegadas?", "catalogo-bolsas-e-acessorios.md"),
        ("Posso lavar roupa de linho e viscose na secadora ou encolhe?", "tecidos-e-cuidados-lavagem.md"),
    ],
)
def test_retrieves_new_service_and_catalog_topics(
    retriever: Retriever,
    query: str,
    expected_source: str,
) -> None:
    """Identidade/boas-vindas, serviços e catálogo são recuperados no Top-1."""
    results = retriever.search(query)

    assert 1 <= len(results) <= TOP_K
    assert results[0].chunk.source == expected_source


@pytest.mark.parametrize(
    "off_topic_query",
    [
        "Qual a previsão do tempo em São Paulo amanhã?",
        "Me passa uma receita rápida de bolo de cenoura com chocolate",
        "Quem ganhou a última final da Libertadores?",
        "Qual o prazo de validade do meu passaporte brasileiro?",
        "Como declarar imposto de renda de ações na bolsa?",
        "Como trocar o pneu furado do meu carro na estrada?",
        "Quem descobriu o Brasil?",
    ],
)
def test_rag_gate_blocks_off_topic_questions(
    retriever: Retriever,
    off_topic_query: str,
) -> None:
    """Perguntas fora de escopo (mesmo com palavras como 'prazo', 'bolsa' ou 'trocar') caem no portão RAG."""
    results = retriever.search(off_topic_query)

    assert results == []


def test_long_product_exchange_question_ranks_troca_de_tamanho_first(
    retriever: Retriever,
) -> None:
    """Pergunta longa citando modelo específico de vestido para trocar prioriza troca-de-tamanho.md."""
    query = (
        "comprei um vestido midi de linho tamanho M semana passada, "
        "ficou apertado, consigo trocar pelo G? ainda está com etiqueta"
    )
    results = retriever.search(query)

    assert 1 <= len(results) <= TOP_K
    assert results[0].chunk.source == "troca-de-tamanho.md"
