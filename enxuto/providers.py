from dataclasses import dataclass
import os
from typing import Literal, Protocol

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


def get_provider(provider_name: str | None = None) -> LLMProvider:
    """Instancia o provider configurado em LLM_PROVIDER (padrão: offline)."""
    selected = (provider_name or os.getenv("LLM_PROVIDER", "offline")).strip().lower()
    if selected == "offline":
        return OfflineProvider()
    if selected in {"groq", "openrouter", "gemini"}:
        raise NotImplementedError(
            f"Provider ao vivo '{selected}' será conectado na Etapa 6; use LLM_PROVIDER=offline por enquanto."
        )
    raise ValueError(
        f"LLM_PROVIDER inválido: '{selected}'. Opções suportadas: offline, groq, openrouter, gemini."
    )
