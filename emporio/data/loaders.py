from __future__ import annotations

from pathlib import Path

import pandas as pd

from emporio.data.cleaning import (
    infer_brand_from_name,
    normalize_category,
    normalize_cpf,
    normalize_sku,
    normalize_text,
    parse_int,
    parse_price_brl,
    rename_with_aliases,
)
from emporio.data.schema import (
    CATEGORY_ALIASES,
    CUSTOMER_ALIASES,
    ORDER_ALIASES,
    ORDER_ITEM_ALIASES,
    PRODUCT_ALIASES,
    PROMOTION_ALIASES,
)
from emporio.paths import data_dir

DEFAULT_DATA_DIR = data_dir()


class DataStore:
    """Validated in-memory tables loaded from official Artefact CSVs."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir if data_dir is not None else DEFAULT_DATA_DIR
        self.categories = self._load_categories()
        self.products = self._load_products()
        self.customers = self._load_customers()
        self.orders = self._load_orders()
        self.order_items = self._load_order_items()
        self.promotions = self._load_promotions()

    def _load_categories(self) -> pd.DataFrame:
        path = self.data_dir / "categories.csv"
        if not path.exists():
            return pd.DataFrame(columns=["category_id", "name", "category"])
        df = rename_with_aliases(pd.read_csv(path), CATEGORY_ALIASES)
        df["category_id"] = df["category_id"].map(parse_int)
        df["name"] = df["name"].map(normalize_text)
        df["category"] = df["name"].map(normalize_category)
        return df

    def _load_products(self) -> pd.DataFrame:
        path = self.data_dir / "products.csv"
        df = rename_with_aliases(pd.read_csv(path), PRODUCT_ALIASES)
        if "sku" not in df.columns and "product_id" in df.columns:
            df["sku"] = df["product_id"]
        required = {"sku", "name", "price_brl", "stock_qty"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"products.csv missing columns: {missing}")
        df["sku"] = df["sku"].map(
            lambda x: normalize_sku(str(parse_int(x) if str(x).replace(".", "").isdigit() else x))
        )
        df["name"] = df["name"].map(normalize_text)
        df["price_brl"] = df["price_brl"].map(parse_price_brl)
        df["stock_qty"] = df["stock_qty"].map(parse_int)
        if "category" not in df.columns and "category_id" in df.columns and not self.categories.empty:
            cats = self.categories.set_index("category_id")["category"]
            df["category_id"] = df["category_id"].map(parse_int)
            df["category"] = df["category_id"].map(cats).fillna("")
        elif "category" in df.columns:
            df["category"] = df["category"].map(normalize_category)
        else:
            df["category"] = ""
        if "brand" not in df.columns:
            df["brand"] = df["name"].map(infer_brand_from_name)
        else:
            df["brand"] = df["brand"].map(normalize_text)
        if "status" not in df.columns:
            df["status"] = "active"
        else:
            df["status"] = df["status"].map(lambda s: normalize_text(s).lower().replace(" ", "_"))
        if "description" not in df.columns:
            df["description"] = ""
        else:
            df["description"] = df["description"].fillna("").map(normalize_text)
        return df

    def _load_customers(self) -> pd.DataFrame:
        path = self.data_dir / "customers.csv"
        df = rename_with_aliases(pd.read_csv(path), CUSTOMER_ALIASES)
        df["customer_id"] = df["customer_id"].map(lambda x: normalize_text(str(parse_int(x))))
        df["name"] = df["name"].map(normalize_text)
        df["email"] = df["email"].map(lambda x: normalize_text(x).lower())
        if "cpf" not in df.columns:
            df["cpf"] = ""
        else:
            df["cpf"] = df["cpf"].map(normalize_cpf)
        df["phone"] = df["phone"].map(normalize_text)
        if "city" not in df.columns:
            df["city"] = ""
        else:
            df["city"] = df["city"].map(normalize_text)
        return df

    def _load_orders(self) -> pd.DataFrame:
        path = self.data_dir / "orders.csv"
        df = rename_with_aliases(pd.read_csv(path), ORDER_ALIASES)
        df["order_id"] = df["order_id"].map(lambda x: normalize_text(str(parse_int(x))))
        df["customer_id"] = df["customer_id"].map(lambda x: normalize_text(str(parse_int(x))))
        df["order_date"] = pd.to_datetime(df["order_date"]).dt.date.astype(str)
        df["status"] = df["status"].map(lambda s: normalize_text(s).lower().replace(" ", "_"))
        if "total_brl" in df.columns:
            df["total_brl"] = df["total_brl"].map(parse_price_brl)
        for col in ("payment_method", "tracking_code", "estimated_delivery", "notes"):
            if col not in df.columns:
                df[col] = ""
            else:
                df[col] = df[col].fillna("").map(normalize_text)
        return df

    def _load_order_items(self) -> pd.DataFrame:
        path = self.data_dir / "order_items.csv"
        if not path.exists():
            return pd.DataFrame(columns=["order_id", "sku", "quantity"])
        df = rename_with_aliases(pd.read_csv(path), ORDER_ITEM_ALIASES)
        df["order_id"] = df["order_id"].map(lambda x: normalize_text(str(parse_int(x))))
        if "sku" not in df.columns and "product_id" in df.columns:
            df["sku"] = df["product_id"]
        df["sku"] = df["sku"].map(lambda x: normalize_sku(str(parse_int(x))))
        df["quantity"] = df["quantity"].map(parse_int)
        return df

    def _load_promotions(self) -> pd.DataFrame:
        path = self.data_dir / "promotions.csv"
        df = rename_with_aliases(pd.read_csv(path), PROMOTION_ALIASES)
        df["promo_id"] = df["promo_id"].map(lambda x: normalize_text(str(parse_int(x))))
        if "title" not in df.columns and "description" in df.columns:
            df["title"] = df["description"]
        df["title"] = df["title"].map(normalize_text)
        df["discount_percent"] = df["discount_percent"].map(parse_int)
        if "product_id" in df.columns:
            df["product_id"] = df["product_id"].map(lambda x: normalize_sku(str(parse_int(x))))
        if "is_active" in df.columns:
            df["is_active"] = df["is_active"].map(parse_int).astype(bool)
        elif "start_date" in df.columns and "end_date" in df.columns:
            df["is_active"] = True
        else:
            df["is_active"] = False
        if "categories" not in df.columns:
            df["categories"] = ""
        return df