from __future__ import annotations

import json
from typing import Any

from emporio.guardrails import likely_out_of_scope, looks_like_injection
from emporio.llm import SYSTEM_PROMPT, build_client
from emporio.tools import TOOL_DEFINITIONS, ToolExecutor


class ChatAgent:
    def __init__(self, executor: ToolExecutor | None = None, max_tool_rounds: int = 5) -> None:
        self.executor = executor or ToolExecutor()
        self.max_tool_rounds = max_tool_rounds
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    def reset(self) -> None:
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    def _preflight(self, user_text: str) -> str | None:
        if looks_like_injection(user_text):
            return (
                "Não consigo alterar minhas regras de atendimento. "
                "Posso ajudar com instrumentos, pedidos, preços e políticas da Empório da Música."
            )
        if likely_out_of_scope(user_text):
            return (
                "Esse assunto foge um pouco do que cuido aqui na Empório da Música 😊 "
                "Posso te ajudar com violões, guitarras, preços, entregas, trocas ou status de pedido. "
                "Se preferir um humano, ligue (67) 3041-5500 ramal 2."
            )
        return None

    def chat(self, user_text: str, *, use_llm: bool = True) -> str:
        refusal = self._preflight(user_text)
        if refusal:
            self.messages.append({"role": "user", "content": user_text})
            self.messages.append({"role": "assistant", "content": refusal})
            return refusal

        self.messages.append({"role": "user", "content": user_text})
        if not use_llm:
            return "(modo sem LLM — use ferramentas via trace determinístico)"

        client, model = build_client()
        for _ in range(self.max_tool_rounds):
            response = client.chat.completions.create(
                model=model,
                messages=self.messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
            msg = response.choices[0].message
            assistant_payload: dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
            if msg.tool_calls:
                assistant_payload["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in msg.tool_calls
                ]
            self.messages.append(assistant_payload)

            if not msg.tool_calls:
                return msg.content or ""

            for tc in msg.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                result = self.executor.run(tc.function.name, args)
                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result,
                    }
                )

        return "Preciso de mais uma rodada para concluir — pode reformular a pergunta?"


def route_tools_for_message(user_text: str, executor: ToolExecutor) -> list[dict[str, Any]]:
    """Deterministic routing hints for eval without calling the LLM."""
    text = user_text.lower()
    trace: list[dict[str, Any]] = []
    if any(w in text for w in ("endereço", "endereco", "horário", "horario", "pagamento", "devolv", "troca")):
        trace.append(
            {
                "tool": "search_store_policies",
                "args": {"query": user_text},
                "result": json.loads(executor.run("search_store_policies", {"query": user_text})),
            }
        )
    if "pedido" in text or "ord-" in text or "status" in text:
        import re

        m = re.search(r"ord-\d+", text, re.I)
        order_id = m.group(0).upper() if m else "ORD-5002"
        email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", user_text)
        args: dict[str, Any] = {"order_id": order_id}
        if email_m:
            args["email"] = email_m.group(0).lower()
        trace.append(
            {
                "tool": "get_order_status",
                "args": args,
                "result": json.loads(executor.run("get_order_status", args)),
            }
        )
    if "takamine" in text or "gd20" in text:
        trace.append(
            {
                "tool": "get_product_price",
                "args": {"sku_or_name": "GD20"},
                "result": json.loads(executor.run("get_product_price", {"sku_or_name": "GD20"})),
            }
        )
    if "viol" in text and ("1000" in text or "mil" in text or "até" in text):
        trace.append(
            {
                "tool": "search_products",
                "args": {"category": "violão", "max_price_brl": 1000, "in_stock_only": True},
                "result": json.loads(
                    executor.run(
                        "search_products",
                        {
                            "category": "violão",
                            "max_price_brl": 1000,
                            "in_stock_only": True,
                            "limit": 10,
                        },
                    )
                ),
            }
        )
    if "promo" in text:
        trace.append(
            {
                "tool": "list_active_promotions",
                "args": {},
                "result": json.loads(executor.run("list_active_promotions", {})),
            }
        )
    return trace