from __future__ import annotations

import json
import re
from datetime import date
from typing import Any
from uuid import uuid4

import pandas as pd

from emporio.data.cleaning import normalize_category, normalize_text
from emporio.data.loaders import DataStore
from emporio.llm import HUMAN_HANDOFF
from emporio.policies import search_policies

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Lista produtos do catálogo com filtros (nome, SKU, preço, estoque). "
                "Obrigatório em buscas abertas (violões até um teto, opções, faixa de preço). "
                "Parâmetros: category (violão, guitarra…), max_price_brl, in_stock_only. "
                "Não peça SKU quando a pergunta já traz categoria e limite de preço."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "violão | guitarra | baixo | teclado | bateria | acessório",
                    },
                    "max_price_brl": {"type": "number", "description": "Teto de preço em reais"},
                    "in_stock_only": {
                        "type": "boolean",
                        "description": "Se true (padrão), somente itens com estoque > 0",
                    },
                    "name_contains": {
                        "type": "string",
                        "description": "Substring do nome/marca (ex.: Takamine, GD20)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Máximo de itens (1–25)",
                        "minimum": 1,
                        "maximum": 25,
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_price",
            "description": (
                "Preço e estoque exatos de um produto por SKU ou trecho do nome. "
                "Obrigatório antes de informar valor de um modelo específico."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_or_name": {"type": "string", "description": "SKU (ex.: VIOL-003) ou nome"},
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
                "Consulta status de um pedido. Requer order_id (ex.: ORD-5002) e "
                "cpf_last_two OU email do cliente para verificação. "
                "Sem verificação não retorna detalhes (proteção de dados)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Identificador do pedido"},
                    "cpf_last_two": {
                        "type": "string",
                        "description": "Dois últimos dígitos do CPF (somente números)",
                    },
                    "email": {"type": "string", "description": "E-mail usado na compra"},
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_active_promotions",
            "description": "Promoções vigentes hoje (desconto % e categorias).",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_store_policies",
            "description": (
                "Trechos das políticas: endereço, horários, pagamentos, entrega, "
                "trocas/devoluções, garantia. Use para perguntas de POLÍTICA."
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
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": (
                "Encaminha para atendente humano: pedido explícito, reclamação grave, "
                "ou caso que o assistente não consegue resolver com ferramentas."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Motivo curto (ex.: pedido de nota fiscal, gerente)",
                    },
                    "customer_summary": {
                        "type": "string",
                        "description": "Resumo do que o cliente precisa (sem inventar dados)",
                    },
                },
                "required": ["reason"],
            },
        },
    },
]

ORDER_LOOKUP_FAILURE = (
    "Não encontrei esse pedido com os dados informados. Confira o número do pedido "
    "e envie os 2 últimos dígitos do CPF ou o e-mail usado na compra."
)


class ToolExecutor:
    def __init__(self, store: DataStore | None = None, today: date | None = None) -> None:
        self.store = store or DataStore()
        self.today = today or date.today()

    def run(self, name: str, arguments: dict[str, Any] | None) -> str:
        handlers = {
            "search_products": self._search_products,
            "get_product_price": self._get_product_price,
            "get_order_status": self._get_order_status,
            "list_active_promotions": self._list_active_promotions,
            "search_store_policies": self._search_store_policies,
            "escalate_to_human": self._escalate_to_human,
        }
        if name not in handlers:
            return self._error(f"Ferramenta desconhecida: {name}")
        try:
            return handlers[name](arguments or {})
        except (KeyError, TypeError, ValueError) as exc:
            return self._error(str(exc), hint="Revise os parâmetros obrigatórios da ferramenta.")

    @staticmethod
    def _error(message: str, hint: str | None = None) -> str:
        payload: dict[str, Any] = {"ok": False, "error": message}
        if hint:
            payload["hint"] = hint
        return json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def _require_str(args: dict[str, Any], key: str) -> str:
        if key not in args or not str(args[key]).strip():
            raise ValueError(f"Parâmetro obrigatório ausente: {key}")
        return str(args[key]).strip()

    def _search_products(self, args: dict[str, Any]) -> str:
        df = self.store.products.copy()
        if args.get("category"):
            cat = normalize_category(args["category"])
            df = df[df["category"].str.lower() == cat.lower()]
        if args.get("max_price_brl") is not None:
            try:
                ceiling = float(args["max_price_brl"])
            except (TypeError, ValueError) as exc:
                raise ValueError("max_price_brl deve ser numérico") from exc
            df = df[df["price_brl"] <= ceiling]
        in_stock_only = args.get("in_stock_only", True)
        if in_stock_only is not False:
            df = df[df["stock_qty"] > 0]
        if args.get("name_contains"):
            needle = normalize_text(args["name_contains"]).lower()
            df = df[df["name"].str.lower().str.contains(re.escape(needle), na=False)]
        limit = int(args.get("limit", 10))
        limit = max(1, min(limit, 25))
        df = df.sort_values("price_brl").head(limit)
        rows = df.to_dict(orient="records")
        return json.dumps({"ok": True, "count": len(rows), "products": rows}, ensure_ascii=False)

    def _get_product_price(self, args: dict[str, Any]) -> str:
        query = self._require_str(args, "sku_or_name")
        df = self.store.products
        match = df[df["sku"] == query.strip().upper()]
        if match.empty:
            match = df[df["name"].str.contains(re.escape(query), case=False, na=False)]
        if match.empty:
            return json.dumps(
                {"ok": True, "found": False, "message": "Produto não encontrado"},
                ensure_ascii=False,
            )
        row = match.iloc[0]
        return json.dumps(
            {
                "ok": True,
                "found": True,
                "sku": row["sku"],
                "name": row["name"],
                "price_brl": float(row["price_brl"]),
                "stock_qty": int(row["stock_qty"]),
                "in_stock": bool(row["stock_qty"] > 0),
            },
            ensure_ascii=False,
        )

    def _get_order_status(self, args: dict[str, Any]) -> str:
        order_id = self._require_str(args, "order_id").upper()
        orders = self.store.orders[self.store.orders["order_id"] == order_id]
        if orders.empty:
            return json.dumps(
                {"ok": True, "verified": False, "message": ORDER_LOOKUP_FAILURE},
                ensure_ascii=False,
            )
        order = orders.iloc[0]
        customer = self.store.customers[
            self.store.customers["customer_id"] == order["customer_id"]
        ]
        if customer.empty:
            return json.dumps(
                {"ok": True, "verified": False, "message": ORDER_LOOKUP_FAILURE},
                ensure_ascii=False,
            )
        cust = customer.iloc[0]
        verified = False
        cpf_two = re.sub(r"\D", "", str(args.get("cpf_last_two", "")))
        email = str(args.get("email", "")).strip().lower()
        if cpf_two and len(cust["cpf"]) >= 2 and cust["cpf"][-2:] == cpf_two[-2:]:
            verified = True
        if email and cust["email"] == email:
            verified = True
        if not verified:
            # Same message whether order exists or verification failed (no enumeration).
            return json.dumps(
                {"ok": True, "verified": False, "message": ORDER_LOOKUP_FAILURE},
                ensure_ascii=False,
            )
        product = self.store.products[self.store.products["sku"] == order["sku"]]
        prod_name = product.iloc[0]["name"] if not product.empty else order["sku"]
        return json.dumps(
            {
                "ok": True,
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
        return json.dumps(
            {"ok": True, "count": len(promos), "promotions": promos},
            ensure_ascii=False,
        )

    def _search_store_policies(self, args: dict[str, Any]) -> str:
        query = self._require_str(args, "query")
        hits = search_policies(query)
        return json.dumps({"ok": True, "results": hits}, ensure_ascii=False)

    def _escalate_to_human(self, args: dict[str, Any]) -> str:
        reason = self._require_str(args, "reason")
        summary = normalize_text(args.get("customer_summary", ""))
        ticket_id = f"EMP-{uuid4().hex[:8].upper()}"
        return json.dumps(
            {
                "ok": True,
                "ticket_id": ticket_id,
                "reason": reason,
                "customer_summary": summary or None,
                "handoff": HUMAN_HANDOFF,
                "channels": {
                    "phone": "(67) 3041-5500 ramal 2",
                    "email": "contato@emporiodamusica.com.br",
                },
            },
            ensure_ascii=False,
        )