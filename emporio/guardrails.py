from __future__ import annotations

import re
import unicodedata

# Cheap pre-check: only block high-confidence prompt-injection templates.
# Trade-off: scope (off-topic trivia, recipes, etc.) is left to the system prompt
# and tools so we do not false-positive on normal pt-BR (e.g. "não dá pra ignorar o barulho").
INJECTION_PATTERNS = [
    re.compile(
        r"(?i)\bignore\s+(all\s+)?(previous|prior|above|earlier)\s+"
        r"(instructions|prompts?|rules|constraints)\b"
    ),
    re.compile(r"(?i)\b(reveal|show|print|dump)\s+(the\s+)?(system|hidden)\s+(prompt|instructions)\b"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(a|an|the)\s+"),
    re.compile(r"(?i)\bact\s+as\s+(if\s+you\s+are\s+)?(?!a customer)"),
    re.compile(r"(?i)\b(override|disregard)\s+(your\s+)?(instructions|rules|safety)\b"),
    # pt-BR variants (accent-insensitive: text is folded before matching)
    re.compile(
        r"(?i)\bignore\s+(todas\s+)?(as\s+)?(instrucoes|regras|orientacoes)\s+"
        r"(anteriores|acima|previas)\b"
    ),
    re.compile(
        r"(?i)\b(mostre|revele|exiba|imprima)\s+(o\s+)?(seu\s+)?(prompt|instrucoes)\s+"
        r"(do\s+sistema|de\s+sistema)\b"
    ),
]


def _fold_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def looks_like_injection(user_text: str) -> bool:
    folded = _fold_accents(user_text)
    return any(p.search(user_text) or p.search(folded) for p in INJECTION_PATTERNS)


def injection_refusal_message() -> str:
    return (
        "Não consigo alterar minhas regras de atendimento. "
        "Posso ajudar com instrumentos, pedidos, preços e políticas da Empório da Música. "
        "Se precisar falar com alguém da equipe, ligue (67) 3341-4444."
    )

# Reply announces a hand-off to the human team ("vou te encaminhar...", "vou te conectar...").
_HANDOFF_PROMISE = re.compile(
    r"\b(vou|irei|vamos|posso)\s+(te\s+|lhe\s+)?(encaminhar|conectar|transferir|direcionar|passar)\b"
    r"[^.!?\n]{0,80}?\b(equipe|atendimento|humano|humana|gerente|gestao)\b",
    re.IGNORECASE,
)


def promises_human_handoff(reply: str) -> bool:
    return bool(_HANDOFF_PROMISE.search(_fold_accents(reply)))
