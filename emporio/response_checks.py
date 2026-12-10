from __future__ import annotations

import json
import re
from typing import Any

# Brazilian-style currency mentions in assistant text.
# Thousands come before the no-cents fallback so "R$ 1.000" is 1000, not 1.
_PRICE_IN_TEXT = re.compile(
    r"R\$\s*("
    r"\d{1,3}(?:\.\d{3})+,\d{2}"
    r"|\d{1,3}(?:\.\d{3})+"
    r"|\d+,\d{2}"
    r"|\d+"
    r")",
    re.IGNORECASE,
)

# Numbers the customer already used as a budget ("até 1000 reais", "R$ 1.000").
_CUSTOMER_AMOUNT = re.compile(
    r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)"
    r"|(?:até|ate|menos de|no máximo|no maximo|uns|umas|por volta de)\s+"
    r"(\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)"
    r"|(\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)\s*(?:reais|real)\b",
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


# Official policy: PIX à vista gives 5% off the table price (not on promotional prices).
PIX_DISCOUNT_RATE = 0.05


def pix_discounted_prices(prices: set[float]) -> set[float]:
    """Prices after the official 5% PIX discount, plus the savings amount, in cents."""
    derived: set[float] = set()
    for price in prices:
        derived.add(round(price * (1 - PIX_DISCOUNT_RATE), 2))
        derived.add(round(price * PIX_DISCOUNT_RATE, 2))
    return derived


def customer_amount_echoes(text: str) -> set[float]:
    """Budgets the customer stated. Repeating them is not a new price claim."""
    found: set[float] = set()
    for match in _CUSTOMER_AMOUNT.finditer(text):
        fragment = next(group for group in match.groups() if group)
        value = _parse_brl_fragment(fragment)
        if value is not None:
            found.add(round(value, 2))
    return found


def extract_prices_from_tool_payload(payload: Any) -> set[float]:
    prices: set[float] = set()

    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for key, val in obj.items():
                if key in {
                    "price_brl",
                    "line_total_brl",
                    "unit_price_brl",
                    "total_brl",
                    "pix_price_brl",
                    "pix_savings_brl",
                    "original_price_brl",
                    "promotional_price_brl",
                } and isinstance(val, (int, float)):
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


def block_unverified_price_claims(
    reply: str,
    allowed_prices: set[float],
    *,
    focus_label: str | None = None,
    echoed_prices: set[float] | None = None,
) -> str:
    mentioned = extract_prices_from_text(reply)
    if not mentioned:
        return reply
    echoed = echoed_prices or set()
    verified = {price for price in mentioned if price in allowed_prices}
    unauthorized: set[float] = set()
    for price in mentioned:
        if price in allowed_prices:
            continue
        if price in echoed and verified:
            continue
        unauthorized.add(price)
    if not unauthorized:
        return reply
    if focus_label:
        return (
            "Não vou confirmar um valor que não veio do sistema da loja. "
            f"Seguimos com **{focus_label}**, que você já escolheu. "
            "Se quiser, eu te passo de novo o preço, o estoque e as condições "
            "de pagamento e entrega desse modelo. "
            "Se preferir falar com a equipe: (67) 3341-4444."
        )
    return (
        "Para te passar valores com segurança, deixa eu consultar o sistema oficial da loja. "
        "Me diz o modelo ou SKU que você quer (ou o tipo de instrumento e a faixa de preço) "
        "que eu busco agora. Se preferir, nossa equipe atende no (67) 3341-4444."
    )


def is_price_guard_fallback(reply: str) -> bool:
    return "Me diz o modelo ou SKU que você quer" in reply
