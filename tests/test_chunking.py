from pathlib import Path

from enxuto.chunking import load_and_chunk_kb


def test_chunks_by_paragraph_respects_max_chars_and_one_unit_overlap(tmp_path: Path) -> None:
    """Chunks consecutivos respeitam <= 600 chars e carregam overlap de 1 parágrafo."""
    p1 = "Primeiro parágrafo sobre trocas na Loja Aurora. " + ("detalhe " * 25)
    p2 = "Segundo parágrafo sobre código de postagem reversa. " + ("etapa " * 28)
    p3 = "Terceiro parágrafo sobre vale-troca imediato. " + ("regra " * 28)
    p4 = "Quarto parágrafo com próxima ação no portal. " + ("acao " * 25)
    doc = tmp_path / "politica.md"
    doc.write_text(f"{p1}\n\n{p2}\n\n{p3}\n\n{p4}\n", encoding="utf-8")

    chunks = load_and_chunk_kb(tmp_path, max_chars=600, overlap=1)

    assert len(chunks) >= 2
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(c.source == "politica.md" for c in chunks)
    assert all(0 < len(c.text) <= 600 for c in chunks)

    # Verifica overlap de 1 unidade: o último parágrafo de um chunk reaparece no início do próximo
    for prev_chunk, next_chunk in zip(chunks, chunks[1:]):
        last_unit = prev_chunk.text.split("\n\n")[-1]
        assert next_chunk.text.startswith(last_unit)


def test_splits_single_paragraph_exceeding_max_chars(tmp_path: Path) -> None:
    """Um parágrafo isolado maior que 600 chars é quebrado sem perder o final do texto."""
    sentences = [f"Frase número {i} da política fictícia da Loja Aurora." for i in range(1, 20)]
    long_paragraph = " ".join(sentences)
    assert len(long_paragraph) > 600

    (tmp_path / "longo.md").write_text(long_paragraph, encoding="utf-8")

    chunks = load_and_chunk_kb(tmp_path, max_chars=600, overlap=1)

    assert len(chunks) >= 2
    assert all(0 < len(c.text) <= 600 for c in chunks)
    assert "Frase número 1 " in chunks[0].text
    assert "Frase número 19 " in chunks[-1].text


def test_loads_real_loja_aurora_kb() -> None:
    """Carrega todos os 37 tópicos reais da Loja Aurora em kb/ dentro do limite de 600 chars."""
    chunks = load_and_chunk_kb(Path("kb"), max_chars=600, overlap=1)

    sources = {c.source for c in chunks}
    assert len(sources) == 37
    assert {
        "sobre-a-loja-e-assistente.md",
        "boas-vindas-e-menu.md",
        "troca-de-tamanho.md",
        "pagamento-e-pix.md",
        "rastreio-de-pedido.md",
        "programa-fidelidade.md",
        "catalogo-vestidos.md",
    }.issubset(sources)
    assert all(0 < len(c.text) <= 600 for c in chunks)
