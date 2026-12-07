"""Session memory: which products were consulted, and which one the customer means now.

The web tier starts a new process per turn, so tool results from earlier turns are not in
the message list. Memory keeps product identity (SKU) and the focused item. Prices and
stock are always read back from the catalog here — client-supplied prices are ignored.
"""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

from emporio.data.cleaning import normalize_text
from emporio.response_checks import extract_prices_from_text

_STOP = {
    "violao",
    "guitarra",
    "baixo",
    "teclado",
    "bateria",
    "acessorio",
    "classico",
    "folk",
    "aco",
    "nylon",
    "com",
    "para",
    "pra",
    "por",
    "que",
    "uma",
    "uns",
    "umas",
    "ele",
    "ela",
    "esse",
    "essa",
    "isso",
    "modelo",
    "produto",
    "loja",
    "estoque",
    "preco",
    "valor",
    "unidade",
    "unidades",
    "curti",
    "quero",
    "gostei",
    "sobre",
    "dele",
    "dela",
}

_ANAPHORA = re.compile(
    r"\b(ele|ela|esse|essa|isso|aquele|aquela|compra-lo|compralo|"
    r"ja falei|esse modelo|o modelo|disso|desse|dessa)\b"
)

_ASK_AGAIN = re.compile(
    r"modelo ou sku|"
    r"qual (?:e |o |a )?modelo|"
    r"me (?:diz|fala|passa|informa) o (?:modelo|sku)|"
    r"qual (?:e |o )?sku|"
    r"sku que voce"
)

_MAX_PRODUCTS = 25


def empty_memory() -> dict[str, Any]:
    return {
        "products": [],
        "focus_sku": None,
        "policies": [],
        "policy_prices": [],
    }


def fold(text: str) -> str:
    normalized = normalize_text(text).lower()
    decomposed = unicodedata.normalize("NFD", normalized)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def load_memory(raw: Any) -> dict[str, Any]:
    """Keep SKUs and focus only. Prices on the payload are not trusted."""
    memory = empty_memory()
    if not isinstance(raw, dict):
        return memory
    skus: list[str] = []
    for item in raw.get("products") or []:
        sku = ""
        if isinstance(item, dict):
            sku = str(item.get("sku") or "").strip().upper()
        elif isinstance(item, str):
            sku = item.strip().upper()
        if sku:
            skus.append(sku)
    focus = raw.get("focus_sku")
    focus_sku = focus.strip().upper() if isinstance(focus, str) and focus.strip() else None
    if focus_sku:
        skus.append(focus_sku)
    memory["products"] = [{"sku": sku} for sku in _unique(skus)]
    memory["focus_sku"] = focus_sku
    return memory


def revalidate_memory(memory: dict[str, Any], store: Any) -> dict[str, Any]:
    fresh: list[dict[str, Any]] = []
    for item in memory.get("products") or []:
        sku = str(item.get("sku") or "").strip().upper()
        official = _official_product(store, sku)
        if official is not None:
            fresh.append(official)
    if len(fresh) > _MAX_PRODUCTS:
        focus = memory.get("focus_sku")
        fresh = fresh[-_MAX_PRODUCTS:]
        if focus and all(product["sku"] != focus for product in fresh):
            pinned = _official_product(store, str(focus))
            if pinned is not None:
                fresh.append(pinned)
    memory["products"] = fresh
    focus_sku = memory.get("focus_sku")
    known = {product["sku"] for product in fresh}
    if focus_sku not in known:
        memory["focus_sku"] = None
    return memory


def apply_user_reference(
    memory: dict[str, Any],
    text: str,
    *,
    clear_on_tie: bool,
) -> dict[str, Any]:
    products = memory.get("products") or []
    positives = [(sku, score) for sku, score in _score_products(products, text) if score > 0]
    if positives:
        # A reply that names several products is a list, not a choice.
        # The customer can still break a tie by naming the more specific model.
        if len(positives) == 1 or clear_on_tie:
            best = max(score for _, score in positives)
            winners = [sku for sku, score in positives if score == best]
            if len(winners) == 1:
                memory["focus_sku"] = winners[0]
            elif clear_on_tie:
                memory["focus_sku"] = None
        return memory
    if memory.get("focus_sku"):
        return memory
    if len(products) == 1 and _ANAPHORA.search(fold(text)):
        memory["focus_sku"] = products[0]["sku"]
    return memory


# These lookups have to appear as search_store_policies. Payment and delivery can
# stay in session memory when the customer is already buying a focused item.
_DIRECT_POLICY_TOOLS = (
    (r"garantia", "garantia"),
    (r"troca|devolv|arrepend", "troca devolução arrependimento"),
    (r"endereco|horario|telefone|funcionamento", "endereço e horário"),
)


def policy_tool_queries(user_text: str) -> list[str]:
    folded = fold(user_text)
    return [query for pattern, query in _DIRECT_POLICY_TOOLS if re.search(pattern, folded)]


def policy_queries(user_text: str) -> list[str]:
    folded = fold(user_text)
    queries: list[str] = []
    buying = r"pag|pix|parcel|cartao|boleto|desconto|compr|informac|ja falei|compra-lo"
    if re.search(buying, folded):
        queries.append("formas de pagamento")
    shipping = r"entreg|frete|retir|prazo|compr|informac|ja falei|compra-lo"
    if re.search(shipping, folded):
        queries.append("entrega e retirada")
    for query in policy_tool_queries(user_text):
        if query not in queries:
            queries.append(query)
    return queries


def attach_policy_context(memory: dict[str, Any], executor: Any, user_text: str) -> dict[str, Any]:
    memory["policies"] = []
    memory["policy_prices"] = []
    queries = policy_queries(user_text)
    if not queries:
        return memory
    seen: set[str] = set()
    notes: list[dict[str, str]] = []
    prices: set[float] = set()
    for query in queries:
        payload = _load_json(executor.run("search_store_policies", {"query": query}))
        if payload is None:
            continue
        _collect_policy_hits(payload, seen, notes, prices)
    memory["policies"] = notes
    memory["policy_prices"] = sorted(prices)
    return memory


def absorb_tool_result(
    memory: dict[str, Any],
    tool_name: str,
    result_json: str,
    store: Any,
) -> dict[str, Any]:
    payload = _load_json(result_json)
    if payload is None:
        return memory
    if tool_name == "search_store_policies":
        seen = {str(note.get("section") or "") for note in memory.get("policies") or []}
        notes = list(memory.get("policies") or [])
        prices = {float(value) for value in memory.get("policy_prices") or []}
        _collect_policy_hits(payload, seen, notes, prices)
        memory["policies"] = notes
        memory["policy_prices"] = sorted(prices)
        return memory
    skus = [str(product.get("sku") or "").upper() for product in memory.get("products") or []]
    if tool_name == "search_products":
        for row in payload.get("products") or []:
            if isinstance(row, dict) and row.get("sku"):
                skus.append(str(row["sku"]).upper())
    elif tool_name == "get_product_price" and payload.get("found") and payload.get("sku"):
        skus.append(str(payload["sku"]).upper())
    else:
        return memory
    memory["products"] = [{"sku": sku} for sku in _unique(sku for sku in skus if sku)]
    return revalidate_memory(memory, store)


def trusted_prices(memory: dict[str, Any]) -> set[float]:
    prices: set[float] = set()
    for product in memory.get("products") or []:
        value = product.get("price_brl")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            prices.add(round(float(value), 2))
    for value in memory.get("policy_prices") or []:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            prices.add(round(float(value), 2))
    return prices


def focus_label(memory: dict[str, Any]) -> str | None:
    product = _find(memory, memory.get("focus_sku"))
    if product is None:
        return None
    return f"{product['name']} (SKU {product['sku']})"


def focus_reminder(memory: dict[str, Any]) -> str:
    label = focus_label(memory)
    if not label:
        return ""
    return (
        f"[Memória da sessão: o cliente está falando de {label}. "
        "Não peça o modelo nem o SKU de novo. Use a MEMÓRIA DA SESSÃO.]"
    )


def render_session_context(memory: dict[str, Any]) -> str:
    products = memory.get("products") or []
    policies = memory.get("policies") or []
    if not products and not policies:
        return ""
    lines = [
        "MEMÓRIA DA SESSÃO (fatos oficiais revalidados agora; use nas próximas falas do cliente):",
    ]
    focus = _find(memory, memory.get("focus_sku"))
    if focus is not None:
        lines.append(
            "Item em foco: "
            f"{focus['name']} | SKU {focus['sku']} | marca {focus['brand']} | "
            f"{format_brl(focus['price_brl'])} | estoque {focus['stock_qty']}."
        )
        lines.append(
            'Se o cliente disser "ele", "esse", "comprá-lo" ou "já falei", '
            "responda sobre este item. Não peça o modelo ou o SKU de novo."
        )
    elif products:
        lines.append(
            "Nenhum item único em foco. Se a marca citada existir em mais de um produto, "
            "peça para escolher entre os modelos listados."
        )
    if products:
        lines.append("Produtos já consultados nesta conversa:")
        for product in products:
            mark = " (foco)" if product["sku"] == memory.get("focus_sku") else ""
            lines.append(
                f"- {product['name']} | SKU {product['sku']} | {product['brand']} | "
                f"{format_brl(product['price_brl'])} | estoque {product['stock_qty']}{mark}"
            )
    if policies:
        lines.append("Políticas oficiais inseridas para esta resposta:")
        for note in policies:
            lines.append(f"## {note['section']}\n{note['excerpt']}")
    return "\n".join(lines)


def reply_asks_for_product_identity(reply: str) -> bool:
    return _ASK_AGAIN.search(fold(reply)) is not None


def export_memory(memory: dict[str, Any]) -> dict[str, Any]:
    products = []
    for product in memory.get("products") or []:
        if not product.get("name") or product.get("price_brl") is None:
            continue
        products.append(
            {
                "sku": product["sku"],
                "name": product["name"],
                "brand": product["brand"],
                "category": product.get("category", ""),
                "price_brl": product["price_brl"],
                "stock_qty": product["stock_qty"],
            }
        )
    return {"focus_sku": memory.get("focus_sku"), "products": products}


def format_brl(value: float) -> str:
    whole, cents = f"{abs(round(float(value), 2)):.2f}".split(".")
    groups: list[str] = []
    while whole:
        groups.append(whole[-3:])
        whole = whole[:-3]
    sign = "-" if float(value) < 0 else ""
    return f"{sign}R$ {'.'.join(reversed(groups))},{cents}"


def _official_product(store: Any, sku: str) -> dict[str, Any] | None:
    if not sku:
        return None
    match = store.products[store.products["sku"] == sku]
    if match.empty:
        return None
    row = match.iloc[0]
    return {
        "sku": sku,
        "name": str(row["name"]),
        "brand": str(row["brand"]),
        "category": str(row["category"]),
        "price_brl": round(float(row["price_brl"]), 2),
        "stock_qty": int(row["stock_qty"]),
    }


def _score_products(products: list[dict[str, Any]], text: str) -> list[tuple[str, int]]:
    folded = fold(text)
    scored: list[tuple[str, int]] = []
    for product in products:
        score = 0
        sku = fold(str(product.get("sku") or ""))
        if sku and sku in folded:
            score += 50
        brand = fold(str(product.get("brand") or ""))
        if brand and re.search(rf"\b{re.escape(brand)}\b", folded):
            score += 10
        for token in re.findall(r"[a-z0-9]+", fold(str(product.get("name") or ""))):
            if len(token) < 3 or token in _STOP:
                continue
            if re.search(rf"\b{re.escape(token)}\b", folded):
                score += 4
        scored.append((str(product.get("sku") or ""), score))
    return scored


def _find(memory: dict[str, Any], sku: Any) -> dict[str, Any] | None:
    if not isinstance(sku, str) or not sku:
        return None
    for product in memory.get("products") or []:
        if product.get("sku") == sku:
            return product
    return None


def _collect_policy_hits(
    payload: dict[str, Any],
    seen: set[str],
    notes: list[dict[str, str]],
    prices: set[float],
) -> None:
    for hit in payload.get("results") or []:
        if not isinstance(hit, dict):
            continue
        section = str(hit.get("section") or "").strip()
        if not section or section in seen:
            continue
        seen.add(section)
        excerpt = str(hit.get("excerpt") or "")[:900]
        notes.append({"section": section, "excerpt": excerpt})
        prices |= extract_prices_from_text(excerpt)


def _load_json(raw: str) -> dict[str, Any] | None:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def _unique(items: Any) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered
