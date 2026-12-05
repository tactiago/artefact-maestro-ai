from __future__ import annotations

import json
import re
from typing import Any

from emporio.guardrails import injection_refusal_message, looks_like_injection
from emporio.llm import HUMAN_HANDOFF, SYSTEM_PROMPT, build_client, chat_completion_with_retry
from emporio.response_checks import allowed_prices_from_messages, block_unverified_price_claims
from emporio.tools import TOOL_DEFINITIONS, ToolExecutor


class ChatAgent:
    def __init__(self, executor: ToolExecutor | None = None, max_tool_rounds: int = 5) -> None:
        self.executor = executor or ToolExecutor()
        self.max_tool_rounds = max_tool_rounds
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    def reset(self) -> None:
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    def chat(self, user_text: str, *, use_llm: bool = True) -> str:
        if looks_like_injection(user_text):
            refusal = injection_refusal_message()
            self.messages.append({"role": "user", "content": user_text})
            self.messages.append({"role": "assistant", "content": refusal})
            return refusal

        self.messages.append({"role": "user", "content": user_text})
        if not use_llm:
            return "(modo sem LLM — use ferramentas via trace determinístico)"

        client, model = build_client()
        for round_idx in range(self.max_tool_rounds):
            response = chat_completion_with_retry(
                client,
                model=model,
                messages=self.messages,
                tools=TOOL_DEFINITIONS,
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
                reply = msg.content or ""
                allowed = allowed_prices_from_messages(self.messages)
                return block_unverified_price_claims(reply, allowed)

            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                    if not isinstance(args, dict):
                        raise TypeError("arguments must be a JSON object")
                except (json.JSONDecodeError, TypeError) as exc:
                    result = json.dumps(
                        {"ok": False, "error": f"JSON inválido: {exc}"},
                        ensure_ascii=False,
                    )
                else:
                    result = self.executor.run(tc.function.name, args)
                self.messages.append(
                    {"role": "tool", "tool_call_id": tc.id, "content": result}
                )

        handoff = (
            "Usei várias consultas e ainda não consegui fechar sua resposta aqui. "
            f"{HUMAN_HANDOFF}"
        )
        self.messages.append({"role": "assistant", "content": handoff})
        return handoff


def route_tools_for_message(user_text: str, executor: ToolExecutor) -> list[dict[str, Any]]:
    """Deterministic routing hints for offline eval (not used at inference time)."""
    text = user_text.lower()
    trace: list[dict[str, Any]] = []
    policy_hints = (
        "endereço",
        "endereco",
        "horário",
        "horario",
        "pagamento",
        "devolv",
        "troca",
    )
    if any(w in text for w in policy_hints):
        trace.append(
            {
                "tool": "search_store_policies",
                "args": {"query": user_text},
                "result": json.loads(executor.run("search_store_policies", {"query": user_text})),
            }
        )
    if "pedido" in text or "ord-" in text or "status" in text:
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