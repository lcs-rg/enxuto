from dataclasses import dataclass

from enxuto.chunking import Chunk
from enxuto.pii import mask_pii
from enxuto.providers import LLMProvider, Mode, OfflineProvider
from enxuto.retrieval import Retriever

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


def generate_grounded_response(
    question: str,
    chunks: list[Chunk],
    mode: Mode,
    provider: LLMProvider,
    *,
    pii_mascarado: bool = False,
) -> AgentResponse:
    """Gera a resposta via provider e garante que fontes_usadas só contenha fontes recuperadas."""
    output = provider.generate(question, chunks, mode)

    valid_sources = {chunk.source for chunk in chunks}
    # Preserva ordem e elimina qualquer fonte que não veio do retrieval (anti-alucinação)
    grounded_sources = list(dict.fromkeys(src for src in output.fontes_usadas if src in valid_sources))
    if not grounded_sources and chunks:
        grounded_sources = [chunks[0].source]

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
