import re
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from enxuto.agent import (
    AgentResponse,
    build_not_found_response,
    generate_grounded_response,
)
from enxuto.chunking import Chunk
from enxuto.pii import mask_pii
from enxuto.pricing import CostEstimate, DEFAULT_USD_TO_BRL, calculate_cost
from enxuto.providers import (
    FALLBACK_PROVIDER_NAME,
    LLMProvider,
    Mode,
    OfflineProvider,
    estimate_tokens,
)
from enxuto.retrieval import Retriever
from mcp_server.client import LojaToolsMCPClient, detect_tool_intent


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
    ferramenta_mcp: str | None
    dados_mcp: dict[str, Any] | None
    pii_mascarado: bool


def _format_mcp_messages(
    tool_name: str,
    data: dict[str, Any],
    mode: Mode,
) -> list[str]:
    """Formata resposta de ação via MCP: verboso narra cada passo (4 msgs) vs enxuto (1 msg)."""
    source = f"mcp:loja-tools/{tool_name}"

    if tool_name == "consultar_pedido":
        code = str(data.get("codigo_pedido", ""))
        if not data.get("encontrado"):
            msg = f"Pedido {code} não localizado na Loja Aurora. Confira o código AUR-XXXX em lojaaurora.exemplo/pedidos. Fonte: {source}"
            if mode == "enxuto":
                return [msg]
            return [
                f"Olá! Vou consultar o pedido {code} no sistema da Loja Aurora agora mesmo...",
                "Estou verificando na base de pedidos aqui, só mais um segundo.",
                f"Não localizei o código {code} nos pedidos registrados ({source}).",
                "Você pode confirmar se o código está no padrão AUR-XXXX para eu consultar novamente?",
            ]

        item = data.get("item", "seu pedido")
        status = data.get("status", "em processamento")
        rastreio = data.get("rastreio", "-")
        previsao = data.get("previsao", "-")
        transportadora = data.get("transportadora", "transportadora")

        if mode == "enxuto":
            return [
                f"Pedido {code} ({item}): {status} pela {transportadora} · Rastreio: {rastreio} · Previsão: {previsao}.\n"
                f"Próxima ação: acompanhe em lojaaurora.exemplo/pedidos.\n"
                f"Fonte: {source}"
            ]

        return [
            f"Olá! Claro, vou consultar o pedido {code} no sistema da Loja Aurora agora mesmo, só um instante...",
            f"Pronto, achei o seu pedido {code} ({item}) aqui no sistema!",
            f"Ele está com status '{status}' via {transportadora}. O código de rastreio é {rastreio} com previsão de {previsao}. (Fonte: {source})",
            "Você pode acompanhar também em lojaaurora.exemplo/pedidos. Posso ajudar com mais algum detalhe da entrega?",
        ]

    # Ferramenta verificar_estoque
    produto = str(data.get("produto", "produto"))
    tamanho = str(data.get("tamanho", ""))
    disponivel = bool(data.get("disponivel"))
    quantidade = int(data.get("quantidade", 0))

    if disponivel:
        status_text = f"disponível ({quantidade} unidades em estoque)"
        action_text = "Próxima ação: adicione ao carrinho em lojaaurora.exemplo para reservar no pagamento."
    else:
        status_text = "esgotado no momento"
        action_text = "Próxima ação: ative o 'Avise-me' na página do produto em lojaaurora.exemplo."

    if mode == "enxuto":
        return [
            f"{produto} tamanho {tamanho}: {status_text}.\n"
            f"{action_text}\n"
            f"Fonte: {source}"
        ]

    return [
        f"Olá! Vou consultar agora mesmo o estoque de {produto} no tamanho {tamanho} para você...",
        "Pronto, acabei de receber o retorno do nosso estoque!",
        f"O item {produto} (tamanho {tamanho}) está {status_text}. (Fonte: {source})",
        f"{action_text} Gostaria que eu verificasse outro tamanho ou outra peça?",
    ]


def _validate_mcp_factual_fidelity(
    messages: list[str],
    tool_name: str,
    data: dict[str, Any],
) -> bool:
    """Garante que códigos e números críticos do JSON MCP apareçam exatos na saída do LLM."""
    full_text = " ".join(messages)
    if not full_text.strip():
        return False

    if tool_name == "consultar_pedido":
        code = str(data.get("codigo_pedido", "")).strip()
        if code and code.upper() not in full_text.upper():
            return False

        if data.get("encontrado"):
            rastreio = str(data.get("rastreio", "")).strip()
            # Códigos de rastreio com dígitos (ex.: BR987654321AUR, RET-5290-SP) precisam bater exatos
            if any(ch.isdigit() for ch in rastreio) and rastreio.upper() not in full_text.upper():
                return False

            # Números de prazo ou datas na previsão (ex.: "2", "10/12/2026") precisam aparecer exatos
            for num in re.findall(r"\d+(?:/\d+)*", str(data.get("previsao", ""))):
                if num not in full_text:
                    return False
        return True

    # verificar_estoque
    tamanho = str(data.get("tamanho", "")).strip()
    if tamanho and not re.search(rf"\b{re.escape(tamanho)}\b", full_text, re.IGNORECASE):
        return False

    if data.get("disponivel"):
        qty = str(data.get("quantidade", "")).strip()
        if qty and not re.search(rf"\b{re.escape(qty)}\b", full_text):
            return False

    return True


def build_enxuto_graph(
    retriever: Retriever,
    provider: LLMProvider,
    mcp_client: LojaToolsMCPClient | None = None,
):
    """Monta o grafo explícito do Enxuto (LangGraph sem checkpointer/persistência):

    mask_pii -> [mcp_tool | retrieval]
      - mcp_tool -> [geracao_mcp | fallback retrieval]
      - retrieval -> [geracao | nao_encontrou] (Portão RAG)
    -> medicao_custo -> END
    """

    def mask_pii_node(state: EnxutoState) -> dict[str, Any]:
        # Nó determinístico na entrada: dado sensível nunca chega ao retrieval, MCP ou LLM
        pii = mask_pii(state["pergunta"])
        return {
            "pergunta": pii.masked_text,
            "pii_mascarado": pii.pii_mascarado,
            "provider": provider.name,
            "usou_mcp": False,
        }

    def route_after_pii(state: EnxutoState) -> Literal["mcp_tool", "retrieval"]:
        if mcp_client is not None and detect_tool_intent(state["pergunta"]) is not None:
            return "mcp_tool"
        return "retrieval"

    def mcp_tool_node(state: EnxutoState) -> dict[str, Any]:
        assert mcp_client is not None
        mcp_res = mcp_client.call_for_question(state["pergunta"])
        if not mcp_res.usou_mcp or not mcp_res.ferramenta or not mcp_res.dados:
            return {"usou_mcp": False, "ferramenta_mcp": None, "dados_mcp": None}
        return {
            "usou_mcp": True,
            "ferramenta_mcp": mcp_res.ferramenta,
            "dados_mcp": mcp_res.dados,
        }

    def route_after_mcp(state: EnxutoState) -> Literal["geracao_mcp", "retrieval"]:
        # Se o servidor MCP cair ou falhar, faz fallback transparente para o fluxo normal da KB
        return "geracao_mcp" if state.get("usou_mcp") else "retrieval"

    def geracao_mcp_node(state: EnxutoState) -> dict[str, Any]:
        tool_name = str(state["ferramenta_mcp"])
        data = state["dados_mcp"] or {}
        source = f"mcp:loja-tools/{tool_name}"

        # O provider decide o caminho: quando ao vivo (ex.: Groq), redige sobre o JSON MCP
        # e passa pelo guardião factual determinístico; se falhar, cai no template exato.
        if provider.name != "offline" and hasattr(provider, "generate_from_mcp"):
            llm_out = provider.generate_from_mcp(
                question=state["pergunta"],
                tool_name=tool_name,
                data=data,
                mode=state["modo"],
            )
            if llm_out is not None and _validate_mcp_factual_fidelity(llm_out.resposta, tool_name, data):
                return {
                    "resposta": llm_out.resposta,
                    "encontrou": True,
                    "fontes_usadas": [source],
                    "tokens_estimados": llm_out.tokens_estimados,
                    "provider": llm_out.provider_usado,
                    "usou_mcp": True,
                }
            # LLM falhou na rede ou alterou/omitiu código ou número -> fallback determinístico honesto
            fallback_msgs = _format_mcp_messages(tool_name=tool_name, data=data, mode=state["modo"])
            return {
                "resposta": fallback_msgs,
                "encontrou": True,
                "fontes_usadas": [source],
                "tokens_estimados": estimate_tokens(state["pergunta"] + "\n" + "\n".join(fallback_msgs)),
                "provider": FALLBACK_PROVIDER_NAME,
                "usou_mcp": True,
            }

        messages = _format_mcp_messages(tool_name=tool_name, data=data, mode=state["modo"])
        tokens = estimate_tokens(state["pergunta"] + "\n" + "\n".join(messages))
        return {
            "resposta": messages,
            "encontrou": True,
            "fontes_usadas": [source],
            "tokens_estimados": tokens,
            "provider": provider.name,
            "usou_mcp": True,
        }

    def retrieval_node(state: EnxutoState) -> dict[str, Any]:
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

    def geracao_node(state: EnxutoState) -> dict[str, Any]:
        reply = generate_grounded_response(
            question=state["pergunta"],
            chunks=state["trechos"],
            mode=state["modo"],
            provider=provider,
            pii_mascarado=state.get("pii_mascarado", False),
        )
        return {
            "resposta": reply.resposta,
            "encontrou": reply.encontrou,
            "fontes_usadas": reply.fontes_usadas,
            "tokens_estimados": reply.tokens_estimados,
            "provider": reply.provider,
        }

    def nao_encontrou_node(state: EnxutoState) -> dict[str, Any]:
        reply = build_not_found_response(
            mode=state["modo"],
            provider_name=provider.name,
            pii_mascarado=state.get("pii_mascarado", False),
        )
        return {
            "resposta": reply.resposta,
            "encontrou": reply.encontrou,
            "fontes_usadas": reply.fontes_usadas,
            "tokens_estimados": reply.tokens_estimados,
            "provider": reply.provider,
        }

    def medicao_custo_node(state: EnxutoState) -> dict[str, Any]:
        cost = calculate_cost(
            messages=len(state["resposta"]),
            estimated_tokens=state["tokens_estimados"],
            usd_to_brl=state.get("usd_to_brl", DEFAULT_USD_TO_BRL),
        )
        return {"custo": cost}

    graph = StateGraph(EnxutoState)
    graph.add_node("mask_pii", mask_pii_node)
    graph.add_node("mcp_tool", mcp_tool_node)
    graph.add_node("geracao_mcp", geracao_mcp_node)
    graph.add_node("retrieval", retrieval_node)
    graph.add_node("geracao", geracao_node)
    graph.add_node("nao_encontrou", nao_encontrou_node)
    graph.add_node("medicao_custo", medicao_custo_node)

    graph.add_edge(START, "mask_pii")
    graph.add_conditional_edges(
        "mask_pii",
        route_after_pii,
        {
            "mcp_tool": "mcp_tool",
            "retrieval": "retrieval",
        },
    )
    graph.add_conditional_edges(
        "mcp_tool",
        route_after_mcp,
        {
            "geracao_mcp": "geracao_mcp",
            "retrieval": "retrieval",
        },
    )
    graph.add_conditional_edges(
        "retrieval",
        rag_gate_edge,
        {
            "geracao": "geracao",
            "nao_encontrou": "nao_encontrou",
        },
    )
    graph.add_edge("geracao_mcp", "medicao_custo")
    graph.add_edge("geracao", "medicao_custo")
    graph.add_edge("nao_encontrou", "medicao_custo")
    graph.add_edge("medicao_custo", END)

    return graph.compile()


class EnxutoGraphRunner:
    """Fachada enxuta sobre o grafo compilado, mantendo a mesma interface pública de Agent."""

    def __init__(
        self,
        retriever: Retriever,
        provider: LLMProvider | None = None,
        mcp_client: LojaToolsMCPClient | None = None,
        enable_mcp: bool = True,
    ) -> None:
        self.retriever = retriever
        self.provider = provider or OfflineProvider()
        self.mcp_client = mcp_client if mcp_client is not None else (LojaToolsMCPClient() if enable_mcp else None)
        self.graph = build_enxuto_graph(
            retriever=self.retriever,
            provider=self.provider,
            mcp_client=self.mcp_client,
        )

    def run(
        self,
        question: str,
        mode: Mode = "enxuto",
        usd_to_brl: float = DEFAULT_USD_TO_BRL,
    ) -> EnxutoState:
        """Executa o grafo completo retornando mensagens, fontes, flags e custo calculado."""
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
