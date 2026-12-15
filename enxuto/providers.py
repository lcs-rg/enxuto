from dataclasses import dataclass
import json
import logging
import os
import re
from typing import Any, Literal, Protocol

import httpx

from enxuto.chunking import Chunk

logger = logging.getLogger("uvicorn.error")

Mode = Literal["verboso", "enxuto"]
FALLBACK_PROVIDER_NAME = "offline (fallback)"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_FALLBACK_MODELS = ("qwen/qwen3.8-27b", "openai/gpt-oss-20b")


@dataclass(frozen=True)
class ProviderOutput:
    """Resultado devolvido por qualquer provider (offline ou ao vivo)."""

    resposta: list[str]
    fontes_usadas: list[str]
    tokens_estimados: int
    provider_usado: str = "offline"


class LLMProvider(Protocol):
    """Contrato único implementado pelo modo offline e pelos providers ao vivo."""

    name: str

    def generate(self, question: str, chunks: list[Chunk], mode: Mode) -> ProviderOutput: ...


def estimate_tokens(text: str) -> int:
    """Estimativa simples (~1 token a cada 4 caracteres em PT-BR) para transparência na demo."""
    cleaned = text.strip()
    if not cleaned:
        return 0
    return max(1, round(len(cleaned) / 4))


def _extract_primary_topic(chunks: list[Chunk]) -> tuple[str, str, list[str], str]:
    """Extrai título, parágrafos principais e próxima ação da fonte mais relevante."""
    primary_source = chunks[0].source
    same_source = sorted(
        (c for c in chunks if c.source == primary_source),
        key=lambda c: c.index,
    )

    # Desduplica parágrafos repetidos pelo overlap entre chunks do mesmo arquivo
    paragraphs: list[str] = []
    seen: set[str] = set()
    for chunk in same_source:
        for raw_part in chunk.text.split("\n\n"):
            part = raw_part.strip()
            if part and part not in seen:
                seen.add(part)
                paragraphs.append(part)

    title = primary_source.replace(".md", "").replace("-", " ").title()
    body: list[str] = []
    next_action = ""

    for part in paragraphs:
        if part.startswith("# "):
            title = part.removeprefix("# ").strip()
        elif part.lower().startswith("próxima ação:"):
            next_action = part
        else:
            body.append(part)

    return primary_source, title, body, next_action


_ASSISTANT_IDENTITY = (
    "Você é a Aurora, assistente virtual oficial de atendimento via WhatsApp da Loja Aurora "
    "(marca brasileira de moda, calçados, bolsas e acessórios). "
    "Sua função é atender clientes com rapidez, clareza e precisão sobre catálogo, tamanhos e cuidados, "
    "trocas e devoluções, entregas e frete, pagamentos (Pix, cartão, cupons e Aurora Club), "
    "showroom/atendimento humano, além de consultar pedidos (código AUR-XXXX) e estoque em tempo real. "
    "Escreva em português do Brasil natural para WhatsApp, sem citar termos internos como "
    "'trechos fornecidos' ou 'base de contexto' e sem se referir à loja como fictícia."
)


def _mode_instruction(mode: Mode, *, for_mcp: bool = False) -> str:
    if mode == "enxuto":
        return (
            "Modo ENXUTO (otimizado para custo por mensagem no WhatsApp): responda em EXATAMENTE 1 mensagem "
            "no array 'resposta', completa, escaneável e resolutiva, contendo: resposta direta com todos os "
            "fatos essenciais, próxima ação clara e a fonte usada (ex.: 'Fonte: arquivo.md'). "
            "Evite saudação longa de enchimento (cumprimente brevemente apenas se o cliente mandou apenas uma "
            "saudação) e NUNCA termine com perguntas genéricas de encerramento (como 'Posso ajudar em mais algo?' "
            "ou 'Precisa de mais dicas?'); só pergunte algo se faltar um dado indispensável para resolver."
        )
    if for_mcp:
        return (
            "Modo VERBOSO: quebre a resposta em EXATAMENTE 4 mensagens separadas no array 'resposta' "
            "narrando o processo (1: saudação dizendo que vai consultar no sistema, 2: confirmação de que achou, "
            "3: todos os dados exatos retornados pela ferramenta + fonte, 4: próxima ação + pergunta de follow-up)."
        )
    return (
        "Modo VERBOSO: quebre a resposta em 3 a 4 mensagens separadas no array 'resposta' "
        "(1: saudação e reconhecimento, 2: explicação principal, 3: detalhe complementar com fonte, "
        "4: próxima ação + pergunta de follow-up)."
    )


def _build_prompts(question: str, chunks: list[Chunk], mode: Mode) -> tuple[str, str]:
    """Monta system + user prompts exigindo identidade clara, grounding estrito e saída JSON estruturada."""
    system_prompt = (
        f"{_ASSISTANT_IDENTITY} "
        "REGRA DE VERACIDADE: responda EXCLUSIVAMENTE com base nos fatos presentes nos trechos recuperados "
        "da Loja Aurora, sem inventar preços, prazos, cupons, links ou políticas. "
        "Se o cliente perguntar quem você é, qual sua função ou como pode ajudar, apresente-se como Aurora "
        "e liste objetivamente o que você resolve com base nos trechos. "
        f"{_mode_instruction(mode)} "
        "Em 'fontes_usadas', liste APENAS os nomes exatos dos arquivos (ex.: \"troca-de-tamanho.md\") "
        "cujos fatos você efetivamente usou na resposta — nunca cite um arquivo apenas por aparecer no contexto. "
        'Devolva APENAS JSON válido no formato: {"resposta": ["msg1"], "fontes_usadas": ["arquivo.md"]}.'
    )

    context_blocks = [f"[{chunk.source}]\n{chunk.text}" for chunk in chunks]
    user_prompt = (
        "Trechos recuperados da base:\n\n"
        + "\n\n---\n\n".join(context_blocks)
        + f"\n\nPergunta do cliente: {question}"
    )
    return system_prompt, user_prompt


def _build_mcp_prompts(
    question: str,
    tool_name: str,
    data: dict[str, Any],
    mode: Mode,
) -> tuple[str, str]:
    """Monta prompts para o LLM redigir a resposta a partir do JSON retornado pela tool MCP."""
    source = f"mcp:loja-tools/{tool_name}"
    system_prompt = (
        f"{_ASSISTANT_IDENTITY} "
        "Redija a resposta usando EXCLUSIVAMENTE os dados do JSON retornado pela consulta em tempo real ao sistema. "
        "REGRA CRÍTICA: copie EXATAMENTE todos os códigos de pedido, códigos de rastreio, tamanhos, "
        "datas e números do JSON sem alterar ou omitir nenhum dígito. "
        f"Inclua a próxima ação adequada e a fonte '{source}'. {_mode_instruction(mode, for_mcp=True)} "
        'Devolva APENAS JSON válido no formato: {"resposta": ["msg1"]}.'
    )
    user_prompt = (
        f"Ferramenta MCP executada: {tool_name}\n"
        f"JSON retornado:\n{json.dumps(data, ensure_ascii=False, indent=2)}\n\n"
        f"Pergunta do cliente: {question}"
    )
    return system_prompt, user_prompt


def _parse_structured_response(
    raw_text: str,
    fallback_text: str,
    fallback_source: str,
    mode: Mode,
) -> tuple[list[str], list[str]]:
    """Extrai resposta e fontes_usadas do JSON retornado pelo LLM, com fallback seguro."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()

    try:
        parsed = json.loads(cleaned)
        raw_messages = parsed.get("resposta", [])
        if isinstance(raw_messages, str):
            messages = [raw_messages.strip()] if raw_messages.strip() else []
        else:
            messages = [str(m).strip() for m in raw_messages if str(m).strip()]

        raw_sources = parsed.get("fontes_usadas", [])
        sources = [str(s).strip() for s in raw_sources if str(s).strip()]

        if messages:
            if mode == "enxuto" and len(messages) > 1:
                messages = ["\n".join(messages)]
            return messages, sources
    except Exception as exc:
        if cleaned.startswith(("{", "[")):
            raise ValueError("JSON malformado retornado pelo LLM.") from exc

    return [cleaned or fallback_text], [fallback_source]


class OfflineProvider:
    """Provider padrão da demo: monta a resposta pelos trechos recuperados, sem rede e sem chave."""

    name = "offline"

    def generate(self, question: str, chunks: list[Chunk], mode: Mode) -> ProviderOutput:
        primary_source, title, body, next_action = _extract_primary_topic(chunks)
        main_answer = body[0] if body else chunks[0].text
        extra_detail = body[1] if len(body) > 1 else ""
        action_line = next_action or "Próxima ação: acesse lojaaurora.exemplo/pedidos para continuar."

        if mode == "enxuto":
            # 1 única mensagem: resposta direta + próxima ação + fonte
            single_message = f"{main_answer}\n{action_line}\nFonte: {primary_source}"
            messages = [single_message]
        else:
            # 4 mensagens separadas simulando um agente sem controle de custo por mensagem
            msg_1 = (
                f"Olá! Tudo bem? Obrigado por falar com a Loja Aurora. "
                f"Vou te explicar certinho como funciona sobre {title}."
            )
            msg_2 = main_answer
            msg_3 = (
                f"{extra_detail} (Fonte: {primary_source})"
                if extra_detail
                else f"Essas condições fazem parte da nossa política oficial ({primary_source})."
            )
            msg_4 = (
                f"{action_line} Ficou alguma dúvida ou você gostaria de verificar mais alguma informação?"
            )
            messages = [msg_1, msg_2, msg_3, msg_4]

        # Estimativa equivalente de prompt + saída caso a mesma resposta fosse gerada por um LLM
        context_chars = question + "\n" + "\n".join(c.text for c in chunks)
        output_chars = "\n".join(messages)
        tokens = estimate_tokens(context_chars) + estimate_tokens(output_chars)

        return ProviderOutput(
            resposta=messages,
            fontes_usadas=[primary_source],
            tokens_estimados=tokens,
            provider_usado="offline",
        )


class _OpenAICompatibleProvider:
    """Base enxuta via httpx para APIs compatíveis com Chat Completions (Groq e OpenRouter)."""

    def __init__(
        self,
        *,
        name: str,
        api_url: str,
        api_key: str,
        model: str,
        fallback_models: tuple[str, ...] = (),
        timeout_seconds: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.name = name
        self._api_url = api_url
        self._api_key = api_key
        self._model = model
        self._fallback_models = fallback_models
        self._timeout = timeout_seconds
        self._transport = transport
        self._fallback = OfflineProvider()

    def _post_completion(
        self,
        client: httpx.Client,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        use_json_mode: bool,
    ) -> httpx.Response:
        payload: dict[str, Any] = {
            "model": model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if use_json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Enxuto/1.0 (FastAPI)",
        }
        return client.post(self._api_url, json=payload, headers=headers)

    def _call_chat_json(self, system_prompt: str, user_prompt: str) -> tuple[str, int]:
        models_to_try = (self._model, *(m for m in self._fallback_models if m != self._model))
        last_error: Exception | None = None

        with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
            for model in models_to_try:
                resp = self._post_completion(
                    client,
                    model=model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    use_json_mode=True,
                )
                # Alguns modelos rejeitam response_format=json_object com 400 (json_validate_failed):
                # refaz 1 tentativa sem response_format pois _parse_structured_response já faz parsing seguro.
                if resp.status_code == 400:
                    logger.warning(
                        "Provider '%s' (%s) retornou HTTP 400 (%s); tentando novamente sem response_format.",
                        self.name,
                        model,
                        resp.text[:200],
                    )
                    resp = self._post_completion(
                        client,
                        model=model,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        use_json_mode=False,
                    )

                if resp.status_code == 404 and model != models_to_try[-1]:
                    logger.warning(
                        "Modelo '%s' indisponível em '%s' (HTTP 404: %s); tentando fallback.",
                        model,
                        self.name,
                        resp.text[:200],
                    )
                    continue

                if resp.is_error:
                    detail = resp.text[:300]
                    last_error = RuntimeError(f"HTTP {resp.status_code}: {detail}")
                    raise last_error

                body = resp.json()
                raw_text = body["choices"][0]["message"]["content"]
                tokens = int(body.get("usage", {}).get("total_tokens", 0)) or (
                    estimate_tokens(system_prompt + user_prompt) + estimate_tokens(raw_text)
                )
                return raw_text, tokens

        raise last_error or RuntimeError(f"Nenhum modelo disponível para '{self.name}'.")

    def generate(self, question: str, chunks: list[Chunk], mode: Mode) -> ProviderOutput:
        system_prompt, user_prompt = _build_prompts(question, chunks, mode)
        try:
            raw_text, tokens = self._call_chat_json(system_prompt, user_prompt)
            messages, sources = _parse_structured_response(
                raw_text, chunks[0].text, chunks[0].source, mode
            )
            return ProviderOutput(
                resposta=messages,
                fontes_usadas=sources,
                tokens_estimados=tokens,
                provider_usado=self.name,
            )
        except Exception as exc:
            logger.warning("Provider '%s' falhou (%s); degradando para offline (fallback).", self.name, exc)
            fb = self._fallback.generate(question, chunks, mode)
            return ProviderOutput(
                resposta=fb.resposta,
                fontes_usadas=fb.fontes_usadas,
                tokens_estimados=fb.tokens_estimados,
                provider_usado=FALLBACK_PROVIDER_NAME,
            )

    def generate_from_mcp(
        self,
        question: str,
        tool_name: str,
        data: dict[str, Any],
        mode: Mode,
    ) -> ProviderOutput | None:
        system_prompt, user_prompt = _build_mcp_prompts(question, tool_name, data, mode)
        source = f"mcp:loja-tools/{tool_name}"
        try:
            raw_text, tokens = self._call_chat_json(system_prompt, user_prompt)
            messages, _ = _parse_structured_response(raw_text, "", source, mode)
            if not messages or not messages[0]:
                return None
            return ProviderOutput(
                resposta=messages,
                fontes_usadas=[source],
                tokens_estimados=tokens,
                provider_usado=self.name,
            )
        except Exception as exc:
            logger.warning("Provider '%s' falhou no MCP (%s); usando template determinístico.", self.name, exc)
            return None


class GeminiProvider:
    """Provider ao vivo para Google Gemini REST API usando x-goog-api-key no header."""

    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._transport = transport
        self._fallback = OfflineProvider()

    def _call_gemini_json(self, system_prompt: str, user_prompt: str) -> tuple[str, int]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            body = resp.json()

        raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
        tokens = int(body.get("usageMetadata", {}).get("totalTokenCount", 0)) or (
            estimate_tokens(system_prompt + user_prompt) + estimate_tokens(raw_text)
        )
        return raw_text, tokens

    def generate(self, question: str, chunks: list[Chunk], mode: Mode) -> ProviderOutput:
        system_prompt, user_prompt = _build_prompts(question, chunks, mode)
        try:
            raw_text, tokens = self._call_gemini_json(system_prompt, user_prompt)
            messages, sources = _parse_structured_response(
                raw_text, chunks[0].text, chunks[0].source, mode
            )
            return ProviderOutput(
                resposta=messages,
                fontes_usadas=sources,
                tokens_estimados=tokens,
                provider_usado=self.name,
            )
        except Exception as exc:
            logger.warning("Provider 'gemini' falhou (%s); degradando para offline (fallback).", exc)
            fb = self._fallback.generate(question, chunks, mode)
            return ProviderOutput(
                resposta=fb.resposta,
                fontes_usadas=fb.fontes_usadas,
                tokens_estimados=fb.tokens_estimados,
                provider_usado=FALLBACK_PROVIDER_NAME,
            )

    def generate_from_mcp(
        self,
        question: str,
        tool_name: str,
        data: dict[str, Any],
        mode: Mode,
    ) -> ProviderOutput | None:
        system_prompt, user_prompt = _build_mcp_prompts(question, tool_name, data, mode)
        source = f"mcp:loja-tools/{tool_name}"
        try:
            raw_text, tokens = self._call_gemini_json(system_prompt, user_prompt)
            messages, _ = _parse_structured_response(raw_text, "", source, mode)
            if not messages or not messages[0]:
                return None
            return ProviderOutput(
                resposta=messages,
                fontes_usadas=[source],
                tokens_estimados=tokens,
                provider_usado=self.name,
            )
        except Exception as exc:
            logger.warning("Provider 'gemini' falhou no MCP (%s); usando template determinístico.", exc)
            return None


def _require_env_key(env_var: str, provider_name: str) -> str:
    value = os.getenv(env_var, "").strip()
    if not value:
        raise ValueError(
            f"Chave ausente para LLM_PROVIDER={provider_name}: defina {env_var} no ambiente ou no .env."
        )
    return value


def get_provider(
    provider_name: str | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
) -> LLMProvider:
    """Instancia o provider configurado em LLM_PROVIDER (padrão: offline)."""
    selected = (provider_name or os.getenv("LLM_PROVIDER", "offline")).strip().lower()
    if selected == "offline":
        return OfflineProvider()

    if selected == "groq":
        return _OpenAICompatibleProvider(
            name="groq",
            api_url="https://api.groq.com/openai/v1/chat/completions",
            api_key=_require_env_key("GROQ_API_KEY", "groq"),
            model=os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL),
            fallback_models=GROQ_FALLBACK_MODELS,
            transport=transport,
        )

    if selected == "openrouter":
        return _OpenAICompatibleProvider(
            name="openrouter",
            api_url="https://openrouter.ai/api/v1/chat/completions",
            api_key=_require_env_key("OPENROUTER_API_KEY", "openrouter"),
            model=os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct"),
            transport=transport,
        )

    if selected == "gemini":
        return GeminiProvider(
            api_key=_require_env_key("GEMINI_API_KEY", "gemini"),
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            transport=transport,
        )

    raise ValueError(
        f"LLM_PROVIDER inválido: '{selected}'. Opções suportadas: offline, groq, openrouter, gemini."
    )
