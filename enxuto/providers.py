from dataclasses import dataclass
import json
import os
import re
from typing import Literal, Protocol

import httpx

from enxuto.chunking import Chunk

Mode = Literal["verboso", "enxuto"]


@dataclass(frozen=True)
class ProviderOutput:
    """Resultado devolvido por qualquer provider (offline ou ao vivo)."""

    resposta: list[str]
    fontes_usadas: list[str]
    tokens_estimados: int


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


def _build_prompts(question: str, chunks: list[Chunk], mode: Mode) -> tuple[str, str]:
    """Monta system + user prompts exigindo grounding estrito e saída JSON estruturada."""
    if mode == "enxuto":
        mode_rule = (
            "Modo ENXUTO: responda em EXATAMENTE 1 mensagem no array 'resposta' contendo "
            "resposta direta, próxima ação e fonte usada. Sem saudações longas nem follow-up desnecessário."
        )
    else:
        mode_rule = (
            "Modo VERBOSO: quebre a resposta em 3 a 4 mensagens separadas no array 'resposta' "
            "(1: saudação e reconhecimento, 2: explicação principal, 3: detalhe complementar com fonte, "
            "4: próxima ação + pergunta de follow-up)."
        )

    system_prompt = (
        "Você é o atendente da Loja Aurora (loja fictícia de moda e acessórios). "
        "Responda EXCLUSIVAMENTE com base nos trechos fornecidos, sem inventar regras. "
        f"{mode_rule} "
        'Devolva APENAS JSON válido no formato: {"resposta": ["msg1"], "fontes_usadas": ["arquivo.md"]}.'
    )

    context_blocks = [f"[{chunk.source}]\n{chunk.text}" for chunk in chunks]
    user_prompt = (
        "Trechos recuperados da base:\n\n"
        + "\n\n---\n\n".join(context_blocks)
        + f"\n\nPergunta do cliente: {question}"
    )
    return system_prompt, user_prompt


def _parse_structured_response(raw_text: str, chunks: list[Chunk], mode: Mode) -> tuple[list[str], list[str]]:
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
    except Exception:
        pass

    fallback_msg = cleaned or chunks[0].text
    return [fallback_msg], [chunks[0].source]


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
        timeout_seconds: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.name = name
        self._api_url = api_url
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._transport = transport
        self._fallback = OfflineProvider()

    def generate(self, question: str, chunks: list[Chunk], mode: Mode) -> ProviderOutput:
        system_prompt, user_prompt = _build_prompts(question, chunks, mode)
        payload = {
            "model": self._model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                resp = client.post(self._api_url, json=payload, headers=headers)
                resp.raise_for_status()
                body = resp.json()

            raw_text = body["choices"][0]["message"]["content"]
            messages, sources = _parse_structured_response(raw_text, chunks, mode)
            tokens = int(body.get("usage", {}).get("total_tokens", 0)) or (
                estimate_tokens(system_prompt + user_prompt) + estimate_tokens(raw_text)
            )
            return ProviderOutput(resposta=messages, fontes_usadas=sources, tokens_estimados=tokens)
        except Exception:
            # Falha de rede durante a demo nunca quebra a apresentação: degrada para offline
            return self._fallback.generate(question, chunks, mode)


class GeminiProvider:
    """Provider ao vivo para Google Gemini REST API usando x-goog-api-key no header."""

    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-2.0-flash",
        timeout_seconds: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._transport = transport
        self._fallback = OfflineProvider()

    def generate(self, question: str, chunks: list[Chunk], mode: Mode) -> ProviderOutput:
        system_prompt, user_prompt = _build_prompts(question, chunks, mode)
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

        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                resp = client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                body = resp.json()

            raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
            messages, sources = _parse_structured_response(raw_text, chunks, mode)
            tokens = int(body.get("usageMetadata", {}).get("totalTokenCount", 0)) or (
                estimate_tokens(system_prompt + user_prompt) + estimate_tokens(raw_text)
            )
            return ProviderOutput(resposta=messages, fontes_usadas=sources, tokens_estimados=tokens)
        except Exception:
            return self._fallback.generate(question, chunks, mode)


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
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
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
            model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
            transport=transport,
        )

    raise ValueError(
        f"LLM_PROVIDER inválido: '{selected}'. Opções suportadas: offline, groq, openrouter, gemini."
    )
