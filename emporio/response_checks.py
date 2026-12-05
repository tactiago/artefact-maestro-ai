from __future__ import annotations

import json
import re
from typing import Any

# Brazilian-style currency mentions in assistant text
_PRICE_IN_TEXT = re.compile(
    r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+(?:,\d{2})?)",
    re.IGNORECASE,
)


def _parse_brl_fragment(fragment: str) -> float | None:
    cleaned = fragment.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_prices_from_text(text: str) -> set[float]:
    found: set[float] = set()
    for m in _PRICE_IN_TEXT.finditer(text):
        value = _parse_brl_fragment(m.group(1))
        if value is not None:
            found.add(round(value, 2))
    return found


def extract_prices_from_tool_payload(payload: Any) -> set[float]:
    prices: set[float] = set()

    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for key, val in obj.items():
                if key in {"price_brl", "line_total_brl"} and isinstance(val, (int, float)):
                    prices.add(round(float(val), 2))
                else:
                    walk(val)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    walk(payload)
    return prices


def allowed_prices_from_messages(
    messages: list[dict[str, Any]],
    up_to_index: int | None = None,
) -> set[float]:
    allowed: set[float] = set()
    end = len(messages) if up_to_index is None else up_to_index + 1
    for msg in messages[:end]:
        if msg.get("role") != "tool":
            continue
        content = msg.get("content", "")
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            continue
        allowed |= extract_prices_from_tool_payload(payload)
    return allowed


def block_unverified_price_claims(reply: str, allowed_prices: set[float]) -> str:
    mentioned = extract_prices_from_text(reply)
    if not mentioned:
        return reply
    unauthorized = {p for p in mentioned if p not in allowed_prices}
    if not unauthorized:
        return reply
    return (
        "Para te passar valores com segurança, deixa eu consultar o sistema oficial da loja. "
        "Me diz o modelo ou SKU que você quer (ou o tipo de instrumento e a faixa de preço) "
        "que eu busco agora. Se preferir, nossa equipe atende no (67) 3041-5500 ramal 2."
    )