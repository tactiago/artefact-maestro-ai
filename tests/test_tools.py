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


def test_named_out_of_stock_product_is_still_found() -> None:
    import json

    from emporio.tools import ToolExecutor

    result = json.loads(
        ToolExecutor().run("search_products", {"category": "violão", "name_contains": "GF-3D"})
    )
    assert result["count"] == 1
    assert result["products"][0]["stock_qty"] == 0


def test_verified_delivered_order_reports_regret_window() -> None:
    import json

    from emporio.tools import ToolExecutor

    result = json.loads(
        ToolExecutor().run(
            "get_order_status", {"order_id": "7", "email": "leticia.rocha@jmail.com"}
        )
    )
    assert result["reference_date"] == "2026-02-25"
    assert result["days_since_delivery"] == 8
    assert result["regret_window_7_days_open"] is False


def test_price_lookup_includes_pix_price() -> None:
    import json

    from emporio.tools import ToolExecutor

    data = json.loads(ToolExecutor().run("get_product_price", {"sku_or_name": "Takamine GD20"}))
    assert data["price_brl"] == 2199.0
    assert data["pix_discount_applicable"] is True
    assert data["pix_price_brl"] == 2089.05


def test_price_lookup_promo_item_has_no_pix_discount() -> None:
    import json

    from emporio.tools import ToolExecutor

    data = json.loads(ToolExecutor().run("get_product_price", {"sku_or_name": "94"}))
    assert data["pix_discount_applicable"] is False
    assert data["active_promotion"]["promotional_price_brl"] == 5519.08


def test_active_promotions_include_original_and_promotional_price() -> None:
    import json

    from emporio.tools import ToolExecutor

    data = json.loads(ToolExecutor().run("list_active_promotions", {}))
    prices = {
        p["product_sku"]: (
            p["original_price_brl"],
            p["discount_percent"],
            p["promotional_price_brl"],
        )
        for p in data["promotions"]
    }
    assert prices["127"] == (359.0, 10, 323.1)
    assert prices["121"] == (549.0, 20, 439.2)
    assert prices["90"] == (2399.0, 18, 1967.18)
    assert prices["94"] == (5999.0, 8, 5519.08)
