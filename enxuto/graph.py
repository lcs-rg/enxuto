from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from enxuto.agent import (
    AgentResponse,
    build_not_found_response,
    generate_grounded_response,
)
from enxuto.chunking import Chunk
from enxuto.pii import mask_pii
from enxuto.pricing import CostEstimate, DEFAULT_USD_TO_BRL, calculate_cost
from enxuto.providers import LLMProvider, Mode, OfflineProvider
from enxuto.retrieval import Retriever


class EnxutoState(TypedDict, total=False):
    """Estado explícito e tipado que percorre o grafo LangGraph do Enxuto."""

    pergunta: str
    modo: Mode
    usd_to_brl: float
    trechos: list[Chunk]
    encontrou: bool
    resposta: list[str]
    fontes_usadas: list[str]
    tokens_estimados: int
    custo: CostEstimate
    provider: str
    usou_mcp: bool
    pii_mascarado: bool


def build_enxuto_graph(retriever: Retriever, provider: LLMProvider):
    """Monta o grafo explícito: mask_pii -> retrieval -> [portão RAG] -> geracao|nao_encontrou -> medicao_custo.

    Sem checkpointer nem persistência no MVP: os nós apenas chamam as funções puras já testadas.
    """

    def mask_pii_node(state: EnxutoState) -> dict:
        # Nó determinístico na entrada: dado sensível nunca chega ao retrieval nem ao LLM
        pii = mask_pii(state["pergunta"])
        return {
            "pergunta": pii.masked_text,
            "pii_mascarado": pii.pii_mascarado,
        }

    def retrieval_node(state: EnxutoState) -> dict:
        results = retriever.search(state["pergunta"])
        chunks = [item.chunk for item in results]
        return {
            "trechos": chunks,
            "encontrou": bool(chunks),
            "provider": provider.name,
            "usou_mcp": False,
        }

    def rag_gate_edge(state: EnxutoState) -> Literal["geracao", "nao_encontrou"]:
        # Aresta condicional do Portão RAG: sem trecho acima do limiar, nunca entra em geração
        return "geracao" if state.get("encontrou") else "nao_encontrou"

    def geracao_node(state: EnxutoState) -> dict:
        reply = generate_grounded_response(
            question=state["pergunta"],
            chunks=state["trechos"],
            mode=state["modo"],
            provider=provider,
        )
        return {
            "resposta": reply.resposta,
            "encontrou": reply.encontrou,
            "fontes_usadas": reply.fontes_usadas,
            "tokens_estimados": reply.tokens_estimados,
        }

    def nao_encontrou_node(state: EnxutoState) -> dict:
        reply = build_not_found_response(mode=state["modo"], provider_name=provider.name)
        return {
            "resposta": reply.resposta,
            "encontrou": reply.encontrou,
            "fontes_usadas": reply.fontes_usadas,
            "tokens_estimados": reply.tokens_estimados,
        }

    def medicao_custo_node(state: EnxutoState) -> dict:
        cost = calculate_cost(
            messages=len(state["resposta"]),
            estimated_tokens=state["tokens_estimados"],
            usd_to_brl=state.get("usd_to_brl", DEFAULT_USD_TO_BRL),
        )
        return {"custo": cost}

    graph = StateGraph(EnxutoState)
    graph.add_node("mask_pii", mask_pii_node)
    graph.add_node("retrieval", retrieval_node)
    graph.add_node("geracao", geracao_node)
    graph.add_node("nao_encontrou", nao_encontrou_node)
    graph.add_node("medicao_custo", medicao_custo_node)

    graph.add_edge(START, "mask_pii")
    graph.add_edge("mask_pii", "retrieval")
    graph.add_conditional_edges(
        "retrieval",
        rag_gate_edge,
        {
            "geracao": "geracao",
            "nao_encontrou": "nao_encontrou",
        },
    )
    graph.add_edge("geracao", "medicao_custo")
    graph.add_edge("nao_encontrou", "medicao_custo")
    graph.add_edge("medicao_custo", END)

    return graph.compile()


class EnxutoGraphRunner:
    """Fachada enxuta sobre o grafo compilado, mantendo a mesma interface pública de Agent."""

    def __init__(self, retriever: Retriever, provider: LLMProvider | None = None) -> None:
        self.retriever = retriever
        self.provider = provider or OfflineProvider()
        self.graph = build_enxuto_graph(retriever=self.retriever, provider=self.provider)

    def run(
        self,
        question: str,
        mode: Mode = "enxuto",
        usd_to_brl: float = DEFAULT_USD_TO_BRL,
    ) -> EnxutoState:
        """Executa o grafo completo retornando mensagens, fontes e custo calculado."""
        return self.graph.invoke(
            {
                "pergunta": question,
                "modo": mode,
                "usd_to_brl": usd_to_brl,
            }
        )

    def reply(self, question: str, mode: Mode = "enxuto") -> AgentResponse:
        """Mesma assinatura de Agent.reply para provar paridade nos testes dos seams."""
        final_state = self.run(question=question, mode=mode)
        return AgentResponse(
            resposta=final_state["resposta"],
            encontrou=final_state["encontrou"],
            fontes_usadas=final_state["fontes_usadas"],
            tokens_estimados=final_state["tokens_estimados"],
            mode=mode,
            provider=final_state["provider"],
            pii_mascarado=final_state.get("pii_mascarado", False),
        )
