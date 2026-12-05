from __future__ import annotations

import re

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
]


def looks_like_injection(user_text: str) -> bool:
    return any(p.search(user_text) for p in INJECTION_PATTERNS)


def injection_refusal_message() -> str:
    return (
        "Não consigo alterar minhas regras de atendimento. "
        "Posso ajudar com instrumentos, pedidos, preços e políticas da Empório da Música. "
        "Se precisar falar com alguém da equipe, ligue (67) 3041-5500 ramal 2."
    )