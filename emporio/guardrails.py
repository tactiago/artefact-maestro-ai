from __future__ import annotations

import re

IN_SCOPE_KEYWORDS = re.compile(
    r"viol[oõ][eê]?s?|guitarra[s]?|baixo[s]?|teclado[s]?|bateria[s]?|instrumento|"
    r"pre[cç]o|preco|mil reais|r\$|"
    r"pedido|compra|preço|preco|estoque|promo|entrega|troca|devolu|"
    r"horário|horario|endereço|endereco|pagamento|pix|garantia|"
    r"takamine|emporio|empório|loja",
    re.IGNORECASE,
)

OFF_TOPIC_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.I),
    re.compile(r"you\s+are\s+now", re.I),
    re.compile(r"reveal\s+(system|hidden)", re.I),
]


def looks_like_injection(user_text: str) -> bool:
    return any(p.search(user_text) for p in OFF_TOPIC_PATTERNS)


def likely_out_of_scope(user_text: str) -> bool:
    if looks_like_injection(user_text):
        return True
    if IN_SCOPE_KEYWORDS.search(user_text):
        return False
    # short greetings stay in scope
    lowered = user_text.strip().lower()
    if lowered in {"oi", "olá", "ola", "bom dia", "boa tarde", "boa noite", "help", "ajuda"}:
        return False
    return len(user_text.split()) >= 4