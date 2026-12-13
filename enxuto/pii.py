from dataclasses import dataclass
import re

# Ordem intencional das regex: padrões mais específicos primeiro para evitar sobreposição
# e preservar códigos de pedido da Loja Aurora (ex.: AUR-1042).
_PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[EMAIL]",
    ),
    (
        "cartao",
        re.compile(r"(?<!\d)(?:\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{1,7}|\d{13,19})(?!\d)"),
        "[CARTAO]",
    ),
    (
        "cpf_formatado",
        re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)"),
        "[CPF]",
    ),
    (
        "telefone",
        re.compile(r"(?<!\d)(?:\+?55\s?)?(?:\(\d{2}\)\s?|\b\d{2}\s)9?\d{4}-?\d{4}(?!\d)"),
        "[TELEFONE]",
    ),
    (
        "cpf_numerico",
        re.compile(r"(?<!\d)(?<!-)\d{11}(?!\d)"),
        "[CPF]",
    ),
]


@dataclass(frozen=True)
class PiiResult:
    """Resultado do mascaramento determinístico de PII antes de qualquer chamada de modelo."""

    masked_text: str
    pii_mascarado: bool
    tipos_detectados: list[str]


def mask_pii(text: str) -> PiiResult:
    """Mascara CPF, cartão, e-mail e telefone via regex determinística (espelha Blip Studio / LGPD)."""
    masked = text
    detected: list[str] = []

    for label, pattern, token in _PII_PATTERNS:
        updated, count = pattern.subn(token, masked)
        if count > 0:
            masked = updated
            normalized_label = "cpf" if label.startswith("cpf") else label
            if normalized_label not in detected:
                detected.append(normalized_label)

    return PiiResult(
        masked_text=masked,
        pii_mascarado=bool(detected),
        tipos_detectados=detected,
    )
