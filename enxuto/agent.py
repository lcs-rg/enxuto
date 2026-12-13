from dataclasses import dataclass

from enxuto.chunking import Chunk
from enxuto.pii import mask_pii
from enxuto.providers import LLMProvider, Mode, OfflineProvider
from enxuto.retrieval import Retriever, tokenize

NOT_FOUND_MESSAGE = (
    "Não encontrei essa informação na base de conhecimento da Loja Aurora. "
    "Se precisar de ajuda sobre outro assunto, nosso atendimento humano funciona "
    "de segunda a sexta das 9h às 18h e aos sábados das 9h às 13h."
)


@dataclass(frozen=True)
class AgentResponse:
    """Saída estruturada do agente com metadados de transparência para a comparação."""

    resposta: list[str]
    encontrou: bool
    fontes_usadas: list[str]
    tokens_estimados: int
    mode: Mode
    provider: str
    pii_mascarado: bool = False

    def to_dict(self) -> dict[str, object]:
        """Contrato estruturado mínimo definido na spec: {resposta, encontrou, fontes_usadas}."""
        return {
            "resposta": self.resposta,
            "encontrou": self.encontrou,
            "fontes_usadas": self.fontes_usadas,
        }


def build_not_found_response(
    mode: Mode,
    provider_name: str,
    *,
    pii_mascarado: bool = False,
) -> AgentResponse:
    """Resposta padrão do Portão RAG: 0 tokens de geração e nenhuma chamada ao modelo."""
    return AgentResponse(
        resposta=[NOT_FOUND_MESSAGE],
        encontrou=False,
        fontes_usadas=[],
        tokens_estimados=0,
        mode=mode,
        provider=provider_name,
        pii_mascarado=pii_mascarado,
    )


def _normalize_source_name(raw_source: str) -> str:
    """Limpa colchetes, aspas ou prefixo 'kb/' caso um LLM devolva o nome formatado."""
    cleaned = raw_source.strip().strip("[]()\"'`.,;")
    if cleaned.startswith("kb/"):
        cleaned = cleaned.removeprefix("kb/")
    return cleaned


def _align_grounded_sources(
    messages: list[str],
    llm_sources: list[str],
    chunks: list[Chunk],
) -> list[str]:
    """Garante que fontes_usadas contenha apenas fontes recuperadas e reflita os fatos da resposta."""
    if not chunks:
        return []

    retrieved_order = list(dict.fromkeys(chunk.source for chunk in chunks))
    valid_sources = set(retrieved_order)

    cited_sources = list(
        dict.fromkeys(
            normalized
            for src in llm_sources
            if (normalized := _normalize_source_name(src)) in valid_sources
        )
    )

    if len(retrieved_order) == 1:
        return [retrieved_order[0]]

    full_response = " ".join(messages)
    full_response_lower = full_response.lower()

    # Agrupa tokens de cada arquivo recuperado e identifica termos distintivos (exclusivos de cada fonte)
    source_tokens: dict[str, set[str]] = {src: set() for src in retrieved_order}
    for chunk in chunks:
        source_tokens[chunk.source].update(tokenize(chunk.text))

    distinctive_tokens: dict[str, set[str]] = {}
    for src, tokens in source_tokens.items():
        others = set().union(*(t for other_src, t in source_tokens.items() if other_src != src))
        distinctive_tokens[src] = tokens - others

    response_tokens = set(tokenize(full_response))
    distinctive_overlap = {
        src: len(response_tokens & distinctive_tokens[src]) for src in retrieved_order
    }
    total_overlap = {src: len(response_tokens & source_tokens[src]) for src in retrieved_order}

    # Fontes válidas citadas explicitamente dentro do texto da resposta (ex.: "Fonte: troca-de-tamanho.md")
    explicit_in_text = [src for src in retrieved_order if src.lower() in full_response_lower]

    best_source = max(
        retrieved_order,
        key=lambda src: (distinctive_overlap[src], total_overlap[src]),
    )

    if explicit_in_text:
        extra_supported = [
            src
            for src in cited_sources
            if src not in explicit_in_text and distinctive_overlap[src] >= 2
        ]
        return explicit_in_text + extra_supported

    if not cited_sources:
        return [best_source] if total_overlap[best_source] > 0 else [retrieved_order[0]]

    # Se o LLM citou uma fonte sem respaldo factual enquanto outra fonte recuperada domina os fatos, corrige
    if distinctive_overlap[best_source] >= 2 and best_source not in cited_sources:
        supported_cited = [src for src in cited_sources if distinctive_overlap[src] >= 2]
        return [best_source, *supported_cited]

    return cited_sources


def generate_grounded_response(
    question: str,
    chunks: list[Chunk],
    mode: Mode,
    provider: LLMProvider,
    *,
    pii_mascarado: bool = False,
) -> AgentResponse:
    """Gera a resposta via provider e garante que fontes_usadas reflita apenas fontes recuperadas e usadas."""
    output = provider.generate(question, chunks, mode)
    grounded_sources = _align_grounded_sources(output.resposta, output.fontes_usadas, chunks)

    return AgentResponse(
        resposta=output.resposta,
        encontrou=True,
        fontes_usadas=grounded_sources,
        tokens_estimados=output.tokens_estimados,
        mode=mode,
        provider=output.provider_usado or provider.name,
        pii_mascarado=pii_mascarado,
    )


class Agent:
    """Agente de atendimento em fluxo direto (usado também nos testes de paridade com o grafo)."""

    def __init__(self, retriever: Retriever, provider: LLMProvider | None = None) -> None:
        self.retriever = retriever
        self.provider = provider or OfflineProvider()

    def reply(self, question: str, mode: Mode = "enxuto") -> AgentResponse:
        # Mesmo cuidado do nó inicial do grafo: mascara PII antes do retrieval e do LLM
        pii = mask_pii(question)
        results = self.retriever.search(pii.masked_text)

        # Portão RAG: sem trecho acima do piso, não chama o modelo (zero token de geração)
        if not results:
            return build_not_found_response(
                mode=mode,
                provider_name=self.provider.name,
                pii_mascarado=pii.pii_mascarado,
            )

        chunks = [result.chunk for result in results]
        return generate_grounded_response(
            question=pii.masked_text,
            chunks=chunks,
            mode=mode,
            provider=self.provider,
            pii_mascarado=pii.pii_mascarado,
        )
