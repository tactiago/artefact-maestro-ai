from __future__ import annotations

import json
from datetime import date
from typing import Any

import pandas as pd

from emporio.data.loaders import DataStore
from emporio.policies import search_policies

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Busca produtos no catálogo com filtros opcionais. "
                "Use para disponibilidade, opções e preços listados."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "Ex.: violão, guitarra, baixo, teclado, bateria, acessório",
                    },
                    "max_price_brl": {
                        "type": "number",
                        "description": "Preço máximo em reais",
                    },
                    "in_stock_only": {
                        "type": "boolean",
                        "description": "Se true, apenas itens com estoque > 0",
                        "default": True,
                    },
                    "name_contains": {
                        "type": "string",
                        "description": "Trecho do nome do produto (ex.: Takamine, GD20)",
                    },
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_price",
            "description": "Retorna preço e estoque exatos de um SKU ou nome de produto.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_or_name": {
                        "type": "string",
                        "description": "SKU ou parte do nome do produto",
                    },
                },
                "required": ["sku_or_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": (
                "Consulta status de pedido. Exige order_id e verificação "
                "(últimos 2 dígitos do CPF OU e-mail do cliente)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "cpf_last_two": {"type": "string", "description": "Ex.: '01'"},
                    "email": {"type": "string"},
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_active_promotions",
            "description": "Lista promoções vigentes na data de hoje.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_store_policies",
            "description": (
                "Busca trechos das políticas da loja: horários, endereço, "
                "pagamentos, trocas/devoluções, entrega."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Pergunta ou palavras-chave"},
                },
                "required": ["query"],
            },
        },
    },
]


class ToolExecutor:
    def __init__(self, store: DataStore | None = None, today: date | None = None) -> None:
        self.store = store or DataStore()
        self.today = today or date.today()

    def run(self, name: str, arguments: dict[str, Any]) -> str:
        handlers = {
            "search_products": self._search_products,
            "get_product_price": self._get_product_price,
            "get_order_status": self._get_order_status,
            "list_active_promotions": self._list_active_promotions,
            "search_store_policies": self._search_store_policies,
        }
        if name not in handlers:
            return json.dumps({"error": f"Ferramenta desconhecida: {name}"}, ensure_ascii=False)
        return handlers[name](arguments)

    def _search_products(self, args: dict[str, Any]) -> str:
        df = self.store.products.copy()
        if args.get("category"):
            cat = str(args["category"]).lower()
            df = df[df["category"].str.lower() == cat]
        if args.get("max_price_brl") is not None:
            df = df[df["price_brl"] <= float(args["max_price_brl"])]
        if args.get("in_stock_only", True):
            df = df[df["stock_qty"] > 0]
        if args.get("name_contains"):
            needle = str(args["name_contains"]).lower()
            df = df[df["name"].str.lower().str.contains(needle, na=False)]
        limit = int(args.get("limit", 10))
        df = df.sort_values("price_brl").head(limit)
        rows = df.to_dict(orient="records")
        return json.dumps({"count": len(rows), "products": rows}, ensure_ascii=False)

    def _get_product_price(self, args: dict[str, Any]) -> str:
        key = str(args["sku_or_name"]).strip().upper()
        df = self.store.products
        match = df[df["sku"] == key]
        if match.empty:
            match = df[df["name"].str.contains(args["sku_or_name"], case=False, na=False)]
        if match.empty:
            return json.dumps({"found": False, "message": "Produto não encontrado"}, ensure_ascii=False)
        row = match.iloc[0]
        return json.dumps(
            {
                "found": True,
                "sku": row["sku"],
                "name": row["name"],
                "price_brl": row["price_brl"],
                "stock_qty": int(row["stock_qty"]),
                "in_stock": bool(row["stock_qty"] > 0),
            },
            ensure_ascii=False,
        )

    def _get_order_status(self, args: dict[str, Any]) -> str:
        order_id = str(args["order_id"]).strip().upper()
        orders = self.store.orders[self.store.orders["order_id"] == order_id]
        if orders.empty:
            return json.dumps(
                {"found": False, "message": "Pedido não encontrado"},
                ensure_ascii=False,
            )
        order = orders.iloc[0]
        customer = self.store.customers[
            self.store.customers["customer_id"] == order["customer_id"]
        ]
        if customer.empty:
            return json.dumps({"found": False, "message": "Cliente não vinculado"}, ensure_ascii=False)
        cust = customer.iloc[0]
        verified = False
        cpf_two = str(args.get("cpf_last_two", "")).strip()
        email = str(args.get("email", "")).strip().lower()
        if cpf_two and len(cust["cpf"]) >= 2 and cust["cpf"][-2:] == cpf_two[-2:]:
            verified = True
        if email and cust["email"] == email:
            verified = True
        if not verified:
            return json.dumps(
                {
                    "found": True,
                    "verified": False,
                    "message": (
                        "Para sua segurança, informe os 2 últimos dígitos do CPF "
                        "ou o e-mail usado na compra."
                    ),
                },
                ensure_ascii=False,
            )
        product = self.store.products[self.store.products["sku"] == order["sku"]]
        prod_name = product.iloc[0]["name"] if not product.empty else order["sku"]
        return json.dumps(
            {
                "found": True,
                "verified": True,
                "order_id": order_id,
                "status": order["status"],
                "order_date": order["order_date"],
                "item": prod_name,
                "quantity": int(order["quantity"]),
                "line_total_brl": float(order["line_total_brl"]),
            },
            ensure_ascii=False,
        )

    def _list_active_promotions(self, args: dict[str, Any]) -> str:
        promos = []
        for _, row in self.store.promotions.iterrows():
            start = pd.to_datetime(row["start_date"]).date()
            end = pd.to_datetime(row["end_date"]).date()
            if start <= self.today <= end:
                promos.append(
                    {
                        "promo_id": row["promo_id"],
                        "title": row["title"],
                        "discount_percent": int(row["discount_percent"]),
                        "categories": row["categories"],
                        "valid_until": str(end),
                    }
                )
        return json.dumps({"count": len(promos), "promotions": promos}, ensure_ascii=False)

    def _search_store_policies(self, args: dict[str, Any]) -> str:
        hits = search_policies(str(args["query"]))
        return json.dumps({"results": hits}, ensure_ascii=False)