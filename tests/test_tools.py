from datetime import date

from emporio.data.loaders import DataStore
from emporio.tools import ToolExecutor


def test_search_violoes_under_1000_in_stock() -> None:
    ex = ToolExecutor(store=DataStore(), today=date(2025, 12, 5))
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
    assert data["price_brl"] == 1899.0


def test_order_unverified_does_not_leak_status() -> None:
    ex = ToolExecutor(store=DataStore())
    import json

    raw = ex.run("get_order_status", {"order_id": "ORD-5002"})
    data = json.loads(raw)
    assert data["verified"] is False
    assert "em_transporte" not in raw


def test_order_with_email() -> None:
    ex = ToolExecutor(store=DataStore())
    import json

    raw = ex.run(
        "get_order_status",
        {"order_id": "ORD-5002", "email": "bruno.costa@email.com"},
    )
    data = json.loads(raw)
    assert data["verified"] is True
    assert data["status"] == "em_transporte"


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
    assert "3041-5500" in data["handoff"]