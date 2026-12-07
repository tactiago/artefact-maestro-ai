"""Detect open catalog queries that must hit search_products before any price list."""

from __future__ import annotations

import re
from typing import Any

from emporio.memory import fold

_CATEGORY_BY_TOKEN: dict[str, str] = {
    "violao": "violão",
    "violoes": "violão",
    "guitarra": "guitarra",
    "guitarras": "guitarra",
    "baixo": "baixo",
    "baixos": "baixo",
    "teclado": "teclado",
    "teclados": "teclado",
    "bateria": "bateria",
    "baterias": "bateria",
    "acessorio": "acessório",
    "acessorios": "acessório",
}

_OPEN_LISTING = re.compile(
    r"\b("
    r"quais|que opcoes|opcoes de|opções de|tem algum|tem alguma|"
    r"disponiveis|disponível|disponivel|mostre|liste|listar|"
    r"catalogo|catálogo|o que voces tem|o que vocês tem|"
    r"me indica|me indique|alternativas"
    r")\b",
    re.I,
)

_BUDGET = re.compile(
    r"(?:"
    r"ate|até|menos de|no maximo|no máximo|por volta de|uns|umas|custo|custando|"
    r"faixa|orcamento|orçamento"
    r")\s+",
    re.I,
)

_SPECIFIC_PRICE = re.compile(
    r"\b(quanto custa|qual (?:é|e) o preço|qual (?:é|e) o valor|preco do|preço do)\b",
    re.I,
)


def _parse_max_price_brl(user_text: str, folded: str) -> float | None:
    patterns = [
        re.search(r"R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)", user_text, re.I),
        re.search(r"R\$\s*(\d+)", user_text, re.I),
        re.search(r"(?:ate|até|mil)\s*(?:de\s+)?(\d{1,3}(?:\.\d{3})+|\d+)", folded),
        re.search(r"\b(\d{3,4})\s*(?:reais|real)\b", folded),
    ]
    if re.search(r"\bmil\b", folded) and not re.search(r"\d", folded):
        return 1000.0
    for match in patterns:
        if not match:
            continue
        raw = match.group(1).replace(".", "")
        try:
            return float(raw)
        except ValueError:
            continue
    return None


def infer_category(folded: str) -> str | None:
    for token, category in _CATEGORY_BY_TOKEN.items():
        if re.search(rf"\b{re.escape(token)}\b", folded):
            return category
    return None


def is_open_catalog_query(user_text: str) -> bool:
    return infer_catalog_search_args(user_text) is not None


def infer_catalog_search_args(user_text: str) -> dict[str, Any] | None:
    """Build search_products args for broad catalog questions; None if not applicable."""
    folded = fold(user_text)
    category = infer_category(folded)
    if not category:
        return None

    if _SPECIFIC_PRICE.search(folded) and not _OPEN_LISTING.search(folded):
        return None

    wants_list = bool(_OPEN_LISTING.search(folded))
    has_ceiling = _parse_max_price_brl(user_text, folded) is not None
    wants_budget = bool(_BUDGET.search(folded)) or has_ceiling
    wants_generic = bool(re.search(r"\b(quero|preciso|busco|procurando)\b", folded))

    if not (wants_list or wants_budget or wants_generic):
        return None

    args: dict[str, Any] = {
        "category": category,
        "in_stock_only": True,
        "limit": 10,
    }
    ceiling = _parse_max_price_brl(user_text, folded)
    if ceiling is not None:
        args["max_price_brl"] = ceiling
    return args
