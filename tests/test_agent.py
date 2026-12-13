from pathlib import Path
import json

import httpx
import pytest

from enxuto.agent import NOT_FOUND_MESSAGE, Agent
from enxuto.chunking import Chunk, load_and_chunk_kb
from enxuto.graph import EnxutoGraphRunner
from enxuto.providers import OfflineProvider, ProviderOutput, get_provider
from enxuto.retrieval import Retriever


@pytest.fixture(scope="module")
def retriever() -> Retriever:
    return Retriever(load_and_chunk_kb(Path("kb")))


@pytest.fixture(params=[Agent, EnxutoGraphRunner], ids=["direct_agent", "langgraph_runner"])
def agent_cls(request: pytest.FixtureRequest):
    """Roda exatamente os mesmos testes no agente direto e no grafo LangGraph (paridade garantida)."""
    return request.param


def test_enxuto_mode_replies_in_single_message_with_used_sources(
    retriever: Retriever, agent_cls
) -> None:
    """No modo enxuto, uma pergunta da base é resolvida em 1 única mensagem com fonte usada."""
    agent = agent_cls(retriever=retriever, provider=OfflineProvider())

    result = agent.reply("Comprei um vestido e ficou grande, como faço a troca de tamanho?", mode="enxuto")

    assert result.encontrou is True
    assert len(result.resposta) == 1
    assert result.fontes_usadas == ["troca-de-tamanho.md"]
    assert "troca-de-tamanho.md" in result.resposta[0]
    assert result.tokens_estimados > 0
    assert set(result.to_dict().keys()) == {"resposta", "encontrou", "fontes_usadas"}


def test_verboso_mode_splits_reply_into_multiple_messages_using_same_sources(
    retriever: Retriever, agent_cls
) -> None:
    """No modo verboso, a mesma pergunta gera ~4 mensagens usando as mesmas fontes."""
    agent = agent_cls(retriever=retriever, provider=OfflineProvider())

    enxuto_res = agent.reply("Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?", mode="enxuto")
    verboso_res = agent.reply("Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?", mode="verboso")

    assert verboso_res.encontrou is True
    assert 3 <= len(verboso_res.resposta) <= 4
    assert len(verboso_res.resposta) > len(enxuto_res.resposta)
    assert verboso_res.fontes_usadas == enxuto_res.fontes_usadas == ["pagamento-e-pix.md"]
    assert verboso_res.tokens_estimados > enxuto_res.tokens_estimados


def test_rag_gate_blocks_off_topic_without_calling_provider(
    retriever: Retriever, agent_cls
) -> None:
    """Quando o portão RAG barra, o provider nunca é chamado e os tokens são zero."""

    class SpyProvider:
        name = "spy"

        def generate(self, question: str, chunks: list[Chunk], mode: str) -> ProviderOutput:
            raise AssertionError("Provider não deveria ser chamado quando o portão RAG bloqueia!")

    agent = agent_cls(retriever=retriever, provider=SpyProvider())

    result = agent.reply("Qual a previsão do tempo em São Paulo amanhã?", mode="enxuto")

    assert result.encontrou is False
    assert result.resposta == [NOT_FOUND_MESSAGE]
    assert result.fontes_usadas == []
    assert result.tokens_estimados == 0


def test_agent_filters_out_sources_not_present_in_retrieved_chunks(
    retriever: Retriever, agent_cls
) -> None:
    """Mesmo que um provider cite uma fonte inventada, apenas fontes recuperadas são retornadas."""

    class HallucinatingSourceProvider:
        name = "stub"

        def generate(self, question: str, chunks: list[Chunk], mode: str) -> ProviderOutput:
            return ProviderOutput(
                resposta=["Resposta de teste."],
                fontes_usadas=[chunks[0].source, "fonte-inventada.md"],
                tokens_estimados=42,
            )

    agent = agent_cls(retriever=retriever, provider=HallucinatingSourceProvider())

    result = agent.reply("Existe algum cupom de desconto para primeira compra?", mode="enxuto")

    assert result.encontrou is True
    assert result.fontes_usadas == ["cupom-de-desconto.md"]
    assert "fonte-inventada.md" not in result.fontes_usadas


@pytest.mark.parametrize(
    ("provider_name", "env_var"),
    [
        ("groq", "GROQ_API_KEY"),
        ("openrouter", "OPENROUTER_API_KEY"),
        ("gemini", "GEMINI_API_KEY"),
    ],
)
def test_get_provider_requires_api_key_for_live_providers(
    monkeypatch: pytest.MonkeyPatch,
    provider_name: str,
    env_var: str,
) -> None:
    """Falha com mensagem clara quando a chave obrigatória do provider ao vivo não existe."""
    monkeypatch.delenv(env_var, raising=False)

    with pytest.raises(ValueError, match=env_var):
        get_provider(provider_name)


@pytest.mark.parametrize(
    ("provider_name", "env_var"),
    [
        ("groq", "GROQ_API_KEY"),
        ("openrouter", "OPENROUTER_API_KEY"),
        ("gemini", "GEMINI_API_KEY"),
    ],
)
def test_live_providers_parse_structured_output_and_sanitize_sources(
    monkeypatch: pytest.MonkeyPatch,
    retriever: Retriever,
    provider_name: str,
    env_var: str,
) -> None:
    """Valida Groq, OpenRouter e Gemini via httpx.MockTransport sem rede real."""
    monkeypatch.setenv(env_var, "chave-ficticia-de-teste")

    structured_payload = json.dumps(
        {
            "resposta": ["Troca gratuita em até 30 dias. Acesse lojaaurora.exemplo/trocas. Fonte: troca-de-tamanho.md"],
            "fontes_usadas": ["troca-de-tamanho.md", "fonte-alucinada.md"],
        }
    )

    def mock_handler(request: httpx.Request) -> httpx.Response:
        if provider_name == "gemini":
            assert request.headers.get("x-goog-api-key") == "chave-ficticia-de-teste"
            return httpx.Response(
                200,
                json={
                    "candidates": [{"content": {"parts": [{"text": structured_payload}]}}],
                    "usageMetadata": {"totalTokenCount": 321},
                },
            )
        assert request.headers.get("authorization") == "Bearer chave-ficticia-de-teste"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": structured_payload}}],
                "usage": {"total_tokens": 210},
            },
        )

    provider = get_provider(provider_name, transport=httpx.MockTransport(mock_handler))
    runner = EnxutoGraphRunner(retriever=retriever, provider=provider)

    result = runner.reply("Comprei um vestido e ficou grande, como faço a troca de tamanho?", mode="enxuto")

    assert result.encontrou is True
    assert result.provider == provider_name
    assert len(result.resposta) == 1
    assert result.fontes_usadas == ["troca-de-tamanho.md"]
    assert result.tokens_estimados == (321 if provider_name == "gemini" else 210)


def test_live_provider_falls_back_to_offline_on_network_error(
    monkeypatch: pytest.MonkeyPatch,
    retriever: Retriever,
) -> None:
    """Se a rede cair durante a demo, o provider ao vivo degrada para offline sem quebrar."""
    monkeypatch.setenv("GROQ_API_KEY", "chave-ficticia-de-teste")
    failing_transport = httpx.MockTransport(
        lambda req: (_ for _ in ()).throw(httpx.ConnectError("sem internet"))
    )

    provider = get_provider("groq", transport=failing_transport)
    runner = EnxutoGraphRunner(retriever=retriever, provider=provider)

    result = runner.reply("Vocês dão desconto pagando no Pix?", mode="enxuto")

    assert result.encontrou is True
    assert result.provider == "offline (fallback)"
    assert len(result.resposta) == 1
    assert result.fontes_usadas == ["pagamento-e-pix.md"]


def test_enxuto_mode_includes_all_essential_facts_for_aurora_club(retriever: Retriever) -> None:
    """Modo enxuto preserva todos os fatos essenciais (5%, 7 dias, 90 dias, 30%) no 1º parágrafo."""
    runner = EnxutoGraphRunner(retriever=retriever, provider=OfflineProvider())

    result = runner.reply("Como funciona o cashback do Aurora Club?", mode="enxuto")

    assert result.encontrou is True
    assert result.fontes_usadas == ["programa-fidelidade.md"]
    assert "5%" in result.resposta[0]
    assert "90 dias" in result.resposta[0]
    assert "30%" in result.resposta[0]


def test_groq_retries_on_404_deprecated_model_and_400_json_mode(
    monkeypatch: pytest.MonkeyPatch,
    retriever: Retriever,
) -> None:
    """Groq faz fallback de modelo em 404 e retry sem response_format em 400 antes de desistir."""
    monkeypatch.setenv("GROQ_API_KEY", "chave-ficticia-de-teste")
    monkeypatch.setenv("GROQ_MODEL", "modelo-antigo-404")

    calls: list[tuple[str, bool]] = []
    ok_payload = json.dumps(
        {
            "resposta": ["Cashback de 5% válido por 90 dias. Fonte: programa-fidelidade.md"],
            "fontes_usadas": ["programa-fidelidade.md"],
        }
    )

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        model = body["model"]
        has_json_fmt = "response_format" in body
        calls.append((model, has_json_fmt))
        if model == "modelo-antigo-404":
            return httpx.Response(404, json={"error": {"code": "model_not_found"}})
        if has_json_fmt:
            return httpx.Response(400, json={"error": {"code": "json_validate_failed"}})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": ok_payload}}], "usage": {"total_tokens": 144}},
        )

    provider = get_provider("groq", transport=httpx.MockTransport(handler))
    runner = EnxutoGraphRunner(retriever=retriever, provider=provider)

    result = runner.reply("Como funciona o cashback do Aurora Club?", mode="enxuto")

    assert result.encontrou is True
    assert result.provider == "groq"
    assert result.tokens_estimados == 144
    assert calls[0] == ("modelo-antigo-404", True)
    assert calls[-1][1] is False


def test_long_exchange_question_returns_troca_de_tamanho_source_and_facts(
    retriever: Retriever,
) -> None:
    """Pergunta longa sobre troca de vestido midi linho exibe troca-de-tamanho.md e os fatos corretos."""
    runner = EnxutoGraphRunner(retriever=retriever, provider=OfflineProvider())
    query = (
        "comprei um vestido midi de linho tamanho M semana passada, "
        "ficou apertado, consigo trocar pelo G? ainda está com etiqueta"
    )

    enxuto = runner.reply(query, mode="enxuto")
    verboso = runner.reply(query, mode="verboso")

    assert "troca-de-tamanho.md" in enxuto.fontes_usadas
    assert "troca-de-tamanho.md" in verboso.fontes_usadas
    assert "30 dias" in " ".join(enxuto.resposta)


def test_agent_aligns_fontes_usadas_when_llm_misattributes_retrieved_source(
    retriever: Retriever,
) -> None:
    """Se o LLM responder com fatos de troca-de-tamanho.md mas citar catalogo-vestidos.md, corrige a fonte."""

    class MisattributingProvider:
        name = "stub"

        def generate(self, question: str, chunks: list[Chunk], mode: str) -> ProviderOutput:
            return ProviderOutput(
                resposta=[
                    "A troca de tamanho é gratuita na primeira solicitação em até 30 dias corridos "
                    "com a etiqueta original preservada e código de postagem reversa nos Correios."
                ],
                fontes_usadas=["catalogo-vestidos.md"],
                tokens_estimados=95,
                provider_usado="groq",
            )

    runner = EnxutoGraphRunner(retriever=retriever, provider=MisattributingProvider())
    query = (
        "comprei um vestido midi de linho tamanho M semana passada, "
        "ficou apertado, consigo trocar pelo G? ainda está com etiqueta"
    )

    result = runner.reply(query, mode="enxuto")

    assert result.encontrou is True
    assert result.fontes_usadas == ["troca-de-tamanho.md"]
