from __future__ import annotations

import json
import re
from datetime import date
from typing import Any
from uuid import uuid4

import pandas as pd

from emporio.data.cleaning import normalize_category, normalize_sku, normalize_text
from emporio.data.loaders import DataStore
from emporio.llm import HUMAN_HANDOFF
from emporio.policies import search_policies
from emporio.reference_time import reference_date

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Lista produtos do catálogo com filtros (nome, SKU, preço, estoque). "
                "Obrigatório em buscas abertas (violões até um teto, opções, faixa de preço). "
                "Parâmetros: category (violão, guitarra, baixo, teclado, ukulele…), max_price_brl, "
                "in_stock_only. A loja não vende acessórios (cordas, cabos, palhetas)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "violão | guitarra | baixo | teclado | bateria | ukulele | sopro | cordas",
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
                "Preço, estoque e status de um produto por SKU (id numérico) ou trecho do nome. "
                "Obrigatório antes de informar valor de um modelo específico."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_or_name": {"type": "string", "description": "SKU (ex.: 95) ou nome do modelo"},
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
                "Consulta status de um pedido. Requer order_id (ex.: 8) e "
                "email OU telefone do cliente para verificação "
                "(o cadastro oficial não tem CPF; não peça CPF). "
                "Sem verificação não retorna detalhes (proteção de dados)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Identificador numérico do pedido"},
                    "email": {"type": "string", "description": "E-mail usado na compra"},
                    "phone": {
                        "type": "string",
                        "description": "Telefone cadastrado (com DDD) ou últimos 4 dígitos",
                    },
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_active_promotions",
            "description": (
                "Promoções ativas no sistema (is_active), com desconto % por produto. "
                "Desconto PIX não combina com preço promocional."
            ),
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_store_policies",
            "description": (
                "Trechos das políticas: endereço, horários, pagamentos, entrega, "
                "trocas/devoluções, garantia, escopo (sem acessórios). Use para perguntas de POLÍTICA."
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
    "e envie o e-mail ou o telefone cadastrado na compra."
)

_STORE_PHONE = "(67) 3341-4444"


def _normalize_order_id(value: str) -> str:
    text = normalize_text(value).upper()
    m = re.search(r"ORD[- ]?(\d+)", text)
    if m:
        return m.group(1)
    digits = re.sub(r"\D", "", text)
    return digits or text


def _phone_digits(value: str) -> str:
    return re.sub(r"\D", "", normalize_text(value))



def _active_promotions_by_sku(store: Any) -> dict[str, dict[str, Any]]:
    """Active promotions (is_active) keyed by product sku."""
    promos: dict[str, dict[str, Any]] = {}
    for _, row in store.promotions.iterrows():
        if "is_active" in row.index and not bool(row["is_active"]):
            continue
        sku = str(row.get("product_id", ""))
        if sku and sku not in promos:
            promos[sku] = {
                "promo_id": row["promo_id"],
                "title": row["title"],
                "discount_percent": int(row["discount_percent"]),
            }
    return promos


def _pix_fields(price: float, has_active_promo: bool) -> dict[str, Any]:
    """Official policy: PIX 5% off the table price, not on promotional prices."""
    if has_active_promo:
        return {
            "pix_discount_applicable": False,
            "pix_note": "Desconto PIX de 5% não se aplica a preço promocional.",
        }
    return {
        "pix_discount_applicable": True,
        "pix_discount_percent": 5,
        "pix_price_brl": round(price * 0.95, 2),
        "pix_savings_brl": round(price * 0.05, 2),
    }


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
        if "status" in df.columns:
            df = df[df["status"] == "active"]
        if args.get("category"):
            cat = normalize_category(args["category"])
            if cat == "acessório":
                return json.dumps(
                    {
                        "ok": True,
                        "count": 0,
                        "products": [],
                        "message": (
                            "A Empório da Música vende apenas instrumentos musicais, "
                            "não comercializamos acessórios."
                        ),
                    },
                    ensure_ascii=False,
                )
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
            # A named product that is out of stock must still be found, so the agent can
            # say it is unavailable instead of claiming the store does not carry it.
            if df.empty and in_stock_only is not False and "in_stock_only" not in args:
                retry = dict(args)
                retry["in_stock_only"] = False
                return self._search_products(retry)
        limit = int(args.get("limit", 10))
        limit = max(1, min(limit, 25))
        df = df.sort_values("price_brl").head(limit)
        rows = df.to_dict(orient="records")
        return json.dumps({"ok": True, "count": len(rows), "products": rows}, ensure_ascii=False)

    def _get_product_price(self, args: dict[str, Any]) -> str:
        query = self._require_str(args, "sku_or_name")
        df = self.store.products
        sku_query = normalize_sku(query)
        match = df[df["sku"] == sku_query]
        if match.empty and query.isdigit():
            match = df[df["sku"] == normalize_sku(str(int(query)))]
        if match.empty:
            match = df[df["name"].str.contains(re.escape(query), case=False, na=False)]
        if match.empty:
            return json.dumps(
                {"ok": True, "found": False, "message": "Produto não encontrado"},
                ensure_ascii=False,
            )
        row = match.iloc[0]
        status = str(row.get("status", "active"))
        active_promos = _active_promotions_by_sku(self.store)
        promo = active_promos.get(str(row["sku"]))
        payload: dict[str, Any] = {
            "ok": True,
            "found": True,
            "sku": row["sku"],
            "name": row["name"],
            "price_brl": float(row["price_brl"]),
            "stock_qty": int(row["stock_qty"]),
            "in_stock": bool(row["stock_qty"] > 0),
            "status": status,
        }
        if promo is not None:
            pct = promo["discount_percent"]
            payload["active_promotion"] = {
                "title": promo["title"],
                "discount_percent": pct,
                "promotional_price_brl": round(float(row["price_brl"]) * (1 - pct / 100), 2),
            }
        payload.update(_pix_fields(float(row["price_brl"]), promo is not None))
        return json.dumps(payload, ensure_ascii=False)

    def _verify_customer(self, cust: pd.Series, args: dict[str, Any]) -> bool:
        email = str(args.get("email", "")).strip().lower()
        if email and cust["email"] == email:
            return True
        phone_arg = _phone_digits(str(args.get("phone", "")))
        cust_phone = _phone_digits(str(cust["phone"]))
        if phone_arg and cust_phone:
            if phone_arg == cust_phone or cust_phone.endswith(phone_arg[-4:]):
                return True
        cpf_two = re.sub(r"\D", "", str(args.get("cpf_last_two", "")))
        cpf = str(cust.get("cpf", ""))
        if cpf_two and len(cpf) >= 2 and cpf[-2:] == cpf_two[-2:]:
            return True
        return False

    def _order_line_items(self, order_id: str) -> list[dict[str, Any]]:
        items_df = self.store.order_items
        if items_df.empty:
            return []
        lines = items_df[items_df["order_id"] == order_id]
        out: list[dict[str, Any]] = []
        products = self.store.products.set_index("sku")
        for _, line in lines.iterrows():
            sku = line["sku"]
            prod = products.loc[sku] if sku in products.index else None
            name = prod["name"] if prod is not None else sku
            unit_price = float(prod["price_brl"]) if prod is not None else None
            out.append(
                {
                    "sku": sku,
                    "name": name,
                    "quantity": int(line["quantity"]),
                    "unit_price_brl": unit_price,
                }
            )
        return out

    def _get_order_status(self, args: dict[str, Any]) -> str:
        order_id = _normalize_order_id(self._require_str(args, "order_id"))
        orders = self.store.orders[self.store.orders["order_id"] == order_id]
        if orders.empty:
            return json.dumps(
                {"ok": True, "verified": False, "message": ORDER_LOOKUP_FAILURE},
                ensure_ascii=False,
            )
        order = orders.iloc[0]
        customer = self.store.customers[self.store.customers["customer_id"] == order["customer_id"]]
        if customer.empty:
            return json.dumps(
                {"ok": True, "verified": False, "message": ORDER_LOOKUP_FAILURE},
                ensure_ascii=False,
            )
        cust = customer.iloc[0]
        if not self._verify_customer(cust, args):
            return json.dumps(
                {"ok": True, "verified": False, "message": ORDER_LOOKUP_FAILURE},
                ensure_ascii=False,
            )
        items = self._order_line_items(order_id)
        payload: dict[str, Any] = {
            "ok": True,
            "verified": True,
            "order_id": order_id,
            "status": order["status"],
            "order_date": order["order_date"],
            "total_brl": float(order.get("total_brl", 0) or 0),
            "payment_method": order.get("payment_method", ""),
            "tracking_code": order.get("tracking_code", ""),
            "estimated_delivery": order.get("estimated_delivery", ""),
            "items": items,
        }
        if len(items) == 1:
            payload["item"] = items[0]["name"]
            payload["quantity"] = items[0]["quantity"]
        reference = reference_date()
        payload["reference_date"] = reference.isoformat()
        delivered_on = str(order.get("estimated_delivery") or "").strip()
        if str(order["status"]) == "delivered" and delivered_on:
            try:
                days = (reference - date.fromisoformat(delivered_on[:10])).days
            except ValueError:
                days = None
            if days is not None and days >= 0:
                payload["days_since_delivery"] = days
                payload["regret_window_7_days_open"] = days <= 7
        return json.dumps(payload, ensure_ascii=False)

    def _list_active_promotions(self, args: dict[str, Any]) -> str:
        promos = []
        products = self.store.products.set_index("sku")
        for _, row in self.store.promotions.iterrows():
            if "is_active" in row.index and not bool(row["is_active"]):
                continue
            if "start_date" in row.index and "end_date" in row.index and "is_active" not in row.index:
                start = pd.to_datetime(row["start_date"]).date()
                end = pd.to_datetime(row["end_date"]).date()
                if not (start <= self.today <= end):
                    continue
            sku = str(row.get("product_id", ""))
            name = products.loc[sku]["name"] if sku and sku in products.index else sku
            entry: dict[str, Any] = {
                "promo_id": row["promo_id"],
                "title": row["title"],
                "discount_percent": int(row["discount_percent"]),
                "product_sku": sku,
                "product_name": name,
            }
            if sku and sku in products.index:
                original = float(products.loc[sku]["price_brl"])
                pct = int(row["discount_percent"])
                # Manual: always present original price, promotional price and percentage.
                entry["original_price_brl"] = original
                entry["promotional_price_brl"] = round(original * (1 - pct / 100), 2)
            promos.append(entry)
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
                    "phone": f"{_STORE_PHONE}",
                    "email": "contato@emporiodamusica.com.br",
                },
            },
            ensure_ascii=False,
        )