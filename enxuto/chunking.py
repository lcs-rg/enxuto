from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Chunk:
    """Representa um trecho indexável extraído de um documento markdown da KB."""

    source: str
    index: int
    text: str


def _split_long_unit(unit: str, max_chars: int) -> list[str]:
    """Quebra um parágrafo maior que max_chars respeitando fronteiras de palavra."""
    if len(unit) <= max_chars:
        return [unit]

    parts: list[str] = []
    current = ""
    for word in unit.split():
        # Caso extremo: palavra isolada maior que max_chars
        if len(word) > max_chars:
            if current:
                parts.append(current)
                current = ""
            for start in range(0, len(word), max_chars):
                parts.append(word[start : start + max_chars])
            continue

        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            parts.append(current)
            current = word

    if current:
        parts.append(current)
    return parts


def _chunk_text(text: str, max_chars: int = 600, overlap: int = 1) -> list[str]:
    """Agrupa parágrafos em chunks de até max_chars com overlap de unidades entre chunks."""
    raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    units: list[str] = []
    for paragraph in raw_paragraphs:
        units.extend(_split_long_unit(paragraph, max_chars))

    if not units:
        return []

    chunks: list[str] = []
    current_units: list[str] = []

    for unit in units:
        candidate = "\n\n".join(current_units + [unit])
        if not current_units or len(candidate) <= max_chars:
            current_units.append(unit)
            continue

        chunks.append("\n\n".join(current_units))

        # Overlap de 1 unidade: reaproveita a última unidade se ela couber junto com a próxima
        overlap_units = current_units[-overlap:] if overlap > 0 else []
        if overlap_units and len("\n\n".join(overlap_units + [unit])) <= max_chars:
            current_units = overlap_units + [unit]
        else:
            current_units = [unit]

    if current_units:
        chunks.append("\n\n".join(current_units))

    return chunks


def load_and_chunk_kb(
    kb_dir: Path | str = Path("kb"),
    max_chars: int = 600,
    overlap: int = 1,
) -> list[Chunk]:
    """Carrega todos os arquivos .md da pasta kb_dir e devolve a lista de chunks."""
    base_path = Path(kb_dir)
    chunks: list[Chunk] = []

    for md_file in sorted(base_path.glob("*.md")):
        content = md_file.read_text(encoding="utf-8")
        for idx, chunk_text in enumerate(_chunk_text(content, max_chars=max_chars, overlap=overlap)):
            chunks.append(Chunk(source=md_file.name, index=idx, text=chunk_text))

    return chunks
