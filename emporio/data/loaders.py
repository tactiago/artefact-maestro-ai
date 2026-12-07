from __future__ import annotations

from pathlib import Path

import pandas as pd

from emporio.data.cleaning import (
    normalize_category,
    normalize_cpf,
    normalize_sku,
    normalize_text,
    parse_int,
    parse_price_brl,
    rename_with_aliases,
)
from emporio.data.schema import (
    CUSTOMER_ALIASES,
    ORDER_ALIASES,
    PRODUCT_ALIASES,
    PROMOTION_ALIASES,
)
from emporio.paths import data_dir

DEFAULT_DATA_DIR = data_dir()


class DataStore:
    """Validated in-memory tables loaded from CSV."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir if data_dir is not None else DEFAULT_DATA_DIR
        self.products = self._load_products()
        self.customers = self._load_customers()
        self.orders = self._load_orders()
        self.promotions = self._load_promotions()

    def _load_products(self) -> pd.DataFrame:
        path = self.data_dir / "products.csv"
        df = rename_with_aliases(pd.read_csv(path), PRODUCT_ALIASES)
        required = {"sku", "name", "category", "brand", "price_brl", "stock_qty"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"products.csv missing columns: {missing}")
        df["sku"] = df["sku"].map(normalize_sku)
        df["name"] = df["name"].map(normalize_text)
        df["category"] = df["category"].map(normalize_category)
        df["brand"] = df["brand"].map(normalize_text)
        df["price_brl"] = df["price_brl"].map(parse_price_brl)
        df["stock_qty"] = df["stock_qty"].map(parse_int)
        if "description" not in df.columns:
            df["description"] = ""
        else:
            df["description"] = df["description"].fillna("").map(normalize_text)
        return df

    def _load_customers(self) -> pd.DataFrame:
        path = self.data_dir / "customers.csv"
        df = rename_with_aliases(pd.read_csv(path), CUSTOMER_ALIASES)
        df["customer_id"] = df["customer_id"].map(normalize_text)
        df["name"] = df["name"].map(normalize_text)
        df["email"] = df["email"].map(lambda x: normalize_text(x).lower())
        df["cpf"] = df["cpf"].map(normalize_cpf)
        df["phone"] = df["phone"].map(normalize_text)
        return df

    def _load_orders(self) -> pd.DataFrame:
        path = self.data_dir / "orders.csv"
        df = rename_with_aliases(pd.read_csv(path), ORDER_ALIASES)
        df["order_id"] = df["order_id"].map(normalize_text).str.upper()
        df["customer_id"] = df["customer_id"].map(normalize_text)
        df["order_date"] = pd.to_datetime(df["order_date"]).dt.date.astype(str)
        df["status"] = df["status"].map(lambda s: normalize_text(s).lower().replace(" ", "_"))
        df["sku"] = df["sku"].map(normalize_sku)
        df["quantity"] = df["quantity"].map(parse_int)
        df["line_total_brl"] = df["line_total_brl"].map(parse_price_brl)
        return df

    def _load_promotions(self) -> pd.DataFrame:
        path = self.data_dir / "promotions.csv"
        df = rename_with_aliases(pd.read_csv(path), PROMOTION_ALIASES)
        df["promo_id"] = df["promo_id"].map(normalize_text)
        df["title"] = df["title"].map(normalize_text)
        df["discount_percent"] = df["discount_percent"].map(parse_int)
        df["categories"] = df["categories"].map(
            lambda c: ",".join(normalize_category(x) for x in str(c).split(","))
        )
        return df