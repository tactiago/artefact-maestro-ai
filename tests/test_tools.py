from datetime import date

from emporio.data.loaders import DataStore
from emporio.reference_time import reference_date
from emporio.tools import ToolExecutor


def test_search_violoes_under_1000_in_stock() -> None:
    ex = ToolExecutor(store=DataStore(), today=reference_date())
    import json

    raw = ex.run(
        "search_products",
        {"category": "violão", "max_price_brl": 1000, "in_stock_only": True, "limit": 20},
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["count"] >= 1
    for p in data["products"]:
        assert p["price_brl"] <= 1000
        assert p["stock_qty"] > 0


def test_takamine_price() -> None:
    ex = ToolExecutor(store=DataStore())
    import json

    raw = ex.run("get_product_price", {"sku_or_name": "Takamine GD20"})
    data = json.loads(raw)
    assert data["found"] is True
    assert data["price_brl"] == 2199.0


def test_order_unverified_does_not_leak_status() -> None:
    ex = ToolExecutor(store=DataStore())
    import json

    raw = ex.run("get_order_status", {"order_id": "8"})
    data = json.loads(raw)
    assert data["verified"] is False
    assert "shipped" not in raw


def test_order_with_email() -> None:
    ex = ToolExecutor(store=DataStore())
    import json

    raw = ex.run(
        "get_order_status",
        {"order_id": "8", "email": "anacarol.ferreira@coldmail.com"},
    )
    data = json.loads(raw)
    assert data["verified"] is True
    assert data["status"] == "shipped"
    assert data["tracking_code"]


def test_bad_tool_args_return_structured_error() -> None:
    ex = ToolExecutor(store=DataStore())
    import json

    raw = ex.run("get_product_price", {})
    data = json.loads(raw)
    assert data["ok"] is False


def test_escalate_to_human() -> None:
    ex = ToolExecutor(store=DataStore())
    import json

    raw = ex.run("escalate_to_human", {"reason": "Cliente pediu gerente"})
    data = json.loads(raw)
    assert data["ok"] is True
    assert "ticket_id" in data
    assert "3341-4444" in data["handoff"]


def test_active_promotions_use_is_active_flag() -> None:
    ex = ToolExecutor(store=DataStore(), today=date(2026, 2, 25))
    import json

    raw = ex.run("list_active_promotions", {})
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["count"] == 4
    titles = {p["title"] for p in data["promotions"]}
    assert "Oferta Especial" in titles or "Desconto Exclusivo" in titles