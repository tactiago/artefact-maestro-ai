from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from emporio.catalog_intent import infer_catalog_search_args, is_open_catalog_query
from emporio.guardrails import (
    injection_refusal_message,
    looks_like_injection,
    promises_human_handoff,
)
from emporio.llm import (
    HUMAN_HANDOFF,
    SYSTEM_PROMPT,
    assistant_message_from_completion,
    build_client,
    chat_completion_with_retry,
)
from emporio.memory import (
    absorb_tool_result,
    apply_user_reference,
    attach_policy_context,
    empty_memory,
    focus_label,
    focus_reminder,
    load_memory,
    policy_tool_queries,
    render_session_context,
    reply_asks_for_product_identity,
    revalidate_memory,
    trusted_prices,
)
from emporio.reference_time import reference_date
from emporio.response_checks import (
    allowed_prices_from_messages,
    block_unverified_price_claims,
    customer_amount_echoes,
    is_price_guard_fallback,
    pix_discounted_prices,
)
from emporio.tool_trace import collect_tool_events
from emporio.tools import TOOL_DEFINITIONS, ToolExecutor

StatusFn = Callable[[str], None]

_TOOL_STATUS = {
    "search_products": "Buscando no catálogo…",
    "get_product_price": "Consultando preço e estoque…",
    "get_order_status": "Verificando o pedido…",
    "list_active_promotions": "Consultando promoções…",
    "search_store_policies": "Lendo as políticas da loja…",
    "escalate_to_human": "Preparando o contato da equipe…",
}


def _notify(on_status: StatusFn | None, text: str) -> None:
    if on_status is not None:
        on_status(text)


_HANDOFF_NUDGE = (
    "Sua resposta anterior oferecia encaminhar o cliente ao atendimento humano sem registrar o caso. "
    "Chame escalate_to_human agora e então responda ao cliente com os contatos oficiais da equipe."
)

_IDENTITY_NUDGE = (
    "O item já está na memória da sessão. "
    "Responda agora sobre esse item com preço, estoque, pagamento e entrega oficiais. "
    "Não peça modelo nem SKU."
)


class ChatAgent:
    def __init__(
        self,
        executor: ToolExecutor | None = None,
        max_tool_rounds: int = 5,
        *,
        client: Any = None,
        model: str | None = None,
        memory: dict[str, Any] | None = None,
    ) -> None:
        self.executor = executor or ToolExecutor(today=reference_date())
        self.max_tool_rounds = max_tool_rounds
        self._client = client
        self._model = model
        self.memory = load_memory(memory)
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        self._active_user_text = ""

    def reset(self) -> None:
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.memory = empty_memory()
        self._active_user_text = ""

    def tool_events(self) -> list[dict[str, Any]]:
        return collect_tool_events(self.messages)

    def chat(
        self,
        user_text: str,
        *,
        use_llm: bool = True,
        on_status: StatusFn | None = None,
    ) -> str:
        if looks_like_injection(user_text):
            refusal = injection_refusal_message()
            self.messages.append({"role": "user", "content": user_text})
            self.messages.append({"role": "assistant", "content": refusal})
            return refusal

        self._active_user_text = user_text
        self._prepare_memory(user_text)
        self.messages.append({"role": "user", "content": user_text})
        if not use_llm:
            return "(modo sem LLM — use ferramentas via trace determinístico)"

        client, model = self._llm()
        reply = self._generate(client, model, on_status=on_status, allow_identity_retry=True)
        self.memory = apply_user_reference(self.memory, reply, clear_on_tie=False)
        return reply

    def _llm(self) -> tuple[Any, str]:
        if self._client is not None:
            return self._client, self._model or "test-model"
        return build_client()

    def _prepare_memory(self, user_text: str) -> None:
        self.memory = revalidate_memory(load_memory(self.memory), self.executor.store)
        self.memory = apply_user_reference(self.memory, user_text, clear_on_tie=True)
        self.memory = attach_policy_context(self.memory, self.executor, user_text)

    def _messages_for_model(self) -> list[dict[str, Any]]:
        outbound = [dict(message) for message in self.messages]
        block = render_session_context(self.memory)
        if block and outbound and outbound[0].get("role") == "system":
            outbound[0] = {
                **outbound[0],
                "content": str(outbound[0].get("content") or "").rstrip() + "\n\n" + block,
            }
        reminder = focus_reminder(self.memory)
        if not reminder:
            return outbound
        for index in range(len(outbound) - 1, -1, -1):
            content = outbound[index].get("content")
            if outbound[index].get("role") == "user" and isinstance(content, str):
                outbound[index] = {**outbound[index], "content": content + "\n\n" + reminder}
                break
        return outbound

    def _guard(self, reply: str) -> str:
        catalog_prices = allowed_prices_from_messages(self.messages)
        allowed = (
            catalog_prices | trusted_prices(self.memory) | pix_discounted_prices(catalog_prices)
        )
        echoed: set[float] = set()
        for message in self.messages:
            content = message.get("content")
            if message.get("role") == "user" and isinstance(content, str):
                echoed |= customer_amount_echoes(content)
        return block_unverified_price_claims(
            reply,
            allowed,
            focus_label=focus_label(self.memory),
            echoed_prices=echoed,
        )

    def _promises_handoff_without_escalation(self, reply: str) -> bool:
        """The reply says it will hand off, but escalate_to_human was not called this turn."""
        if not promises_human_handoff(reply):
            return False
        if self._called_tool_this_turn("escalate_to_human"):
            return False
        # Only enforce the escalation for a verified order whose CDC 7-day regret window
        # already closed; other hand-off offers stay with the model.
        return self._turn_has_closed_regret_window()

    def _turn_has_closed_regret_window(self) -> bool:
        last_user = max(
            (i for i, m in enumerate(self.messages) if m.get("role") == "user"),
            default=0,
        )
        for message in self.messages[last_user:]:
            if message.get("role") != "tool":
                continue
            try:
                payload = json.loads(str(message.get("content") or ""))
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict) and payload.get("regret_window_7_days_open") is False:
                return True
        return False

    def _called_tool_this_turn(self, name: str) -> bool:
        last_user = max(
            (i for i, m in enumerate(self.messages) if m.get("role") == "user"),
            default=0,
        )
        for message in self.messages[last_user:]:
            if message.get("role") != "assistant":
                continue
            for tc in message.get("tool_calls") or []:
                if (tc.get("function") or {}).get("name") == name:
                    return True
        return False

    def _had_tool(self, name: str) -> bool:
        return any(event.get("tool") == name for event in self.tool_events())

    def _inject_tool_round(
        self,
        name: str,
        args: dict[str, Any],
        *,
        on_status: StatusFn | None,
        synthetic: bool,
    ) -> None:
        from uuid import uuid4

        _notify(on_status, _TOOL_STATUS.get(name, "Consultando a loja…"))
        call_id = f"call_{uuid4().hex[:8]}"
        assistant_payload: dict[str, Any] = {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": call_id,
                    "type": "function",
                    "function": {
                        "name": name,
                        "arguments": json.dumps(args, ensure_ascii=False),
                    },
                }
            ],
        }
        if synthetic:
            assistant_payload["synthetic_tool"] = True
        self.messages.append(assistant_payload)
        result = self.executor.run(name, args)
        self.messages.append({"role": "tool", "tool_call_id": call_id, "content": result})
        self.memory = absorb_tool_result(self.memory, name, result, self.executor.store)
        self.memory = apply_user_reference(
            self.memory,
            self._active_user_text,
            clear_on_tie=True,
        )

    def _generate(
        self,
        client: Any,
        model: str,
        *,
        on_status: StatusFn | None,
        allow_identity_retry: bool,
        extra: list[dict[str, Any]] | None = None,
        force_tool: str | None = None,
    ) -> str:
        handoff_retry_done = force_tool == "escalate_to_human"
        catalog_args = infer_catalog_search_args(self._active_user_text)
        direct_policy = policy_tool_queries(self._active_user_text)
        for round_idx in range(self.max_tool_rounds):
            thinking = round_idx == 0 and not extra
            status = "Pensando na sua pergunta…" if thinking else "Organizando a resposta…"
            _notify(on_status, status)
            outbound = self._messages_for_model()
            if extra:
                outbound = outbound + extra
            tool_choice: Any = "auto"
            if force_tool and not self._called_tool_this_turn(force_tool):
                tool_choice = {"type": "function", "function": {"name": force_tool}}
            if (
                catalog_args
                and not self._had_tool("search_products")
                and round_idx == 0
                and not extra
            ):
                tool_choice = {"type": "function", "function": {"name": "search_products"}}
            elif (
                direct_policy
                and not self._had_tool("search_store_policies")
                and round_idx == 0
                and not extra
            ):
                tool_choice = {"type": "function", "function": {"name": "search_store_policies"}}
            response = chat_completion_with_retry(
                client,
                model=model,
                messages=outbound,
                tools=TOOL_DEFINITIONS,
                tool_choice=tool_choice,
            )
            msg = response.choices[0].message
            self.messages.append(assistant_message_from_completion(msg))

            if not msg.tool_calls:
                raw = msg.content or ""
                if (
                    catalog_args
                    and not self._had_tool("search_products")
                    and is_open_catalog_query(self._active_user_text)
                ):
                    self.messages.pop()
                    self._inject_tool_round(
                        "search_products",
                        catalog_args,
                        on_status=on_status,
                        synthetic=True,
                    )
                    continue
                if direct_policy and not self._had_tool("search_store_policies"):
                    self.messages.pop()
                    for query in direct_policy:
                        self._inject_tool_round(
                            "search_store_policies",
                            {"query": query},
                            on_status=on_status,
                            synthetic=True,
                        )
                    continue
                if (
                    allow_identity_retry
                    and self.memory.get("focus_sku")
                    and reply_asks_for_product_identity(raw)
                ):
                    self.messages.pop()
                    return self._generate(
                        client,
                        model,
                        on_status=on_status,
                        allow_identity_retry=False,
                        extra=[{"role": "user", "content": _IDENTITY_NUDGE}],
                    )
                guarded = self._guard(raw)
                if not handoff_retry_done and self._promises_handoff_without_escalation(guarded):
                    # Gemini rejects synthetic function calls (no thought signature), so ask the
                    # model to call escalate_to_human itself and regenerate the reply.
                    handoff_retry_done = True
                    self.messages.pop()
                    return self._generate(
                        client,
                        model,
                        on_status=on_status,
                        allow_identity_retry=allow_identity_retry,
                        extra=[{"role": "user", "content": _HANDOFF_NUDGE}],
                        force_tool="escalate_to_human",
                    )
                if (
                    is_price_guard_fallback(guarded)
                    and catalog_args
                    and not self._had_tool("search_products")
                ):
                    self._inject_tool_round(
                        "search_products",
                        catalog_args,
                        on_status=on_status,
                        synthetic=True,
                    )
                    continue
                return guarded

            for tc in msg.tool_calls:
                _notify(on_status, _TOOL_STATUS.get(tc.function.name, "Consultando a loja…"))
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
                self.messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
                self.memory = absorb_tool_result(
                    self.memory,
                    tc.function.name,
                    result,
                    self.executor.store,
                )
                self.memory = apply_user_reference(
                    self.memory,
                    self._active_user_text,
                    clear_on_tie=True,
                )

        handoff = (
            f"Usei várias consultas e ainda não consegui fechar sua resposta aqui. {HUMAN_HANDOFF}"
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
        m = re.search(r"ord[- ]?(\d+)", text, re.I)
        if not m and "pedido" in text:
            m = re.search(r"pedido\s*#?\s*(\d+)", text, re.I)
        if not m:
            m = re.search(r"\b(\d+)\b", text)
        order_id = m.group(1) if m else "8"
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
