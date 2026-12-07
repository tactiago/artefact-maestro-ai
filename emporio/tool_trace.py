"""Extract live tool calls from agent message history for eval and example transcripts."""

from __future__ import annotations

import json
from typing import Any


def _summarize(name: str, result_json: str) -> str:
    try:
        payload = json.loads(result_json)
    except json.JSONDecodeError:
        return "erro ao ler resultado"
    if not isinstance(payload, dict):
        return ""
    if name == "search_products" and payload.get("ok"):
        return f"{payload.get('count', 0)} itens"
    if name == "get_product_price" and payload.get("found"):
        price = payload.get("price_brl")
        return f"{payload.get('name')} — R$ {price}"
    if name == "get_order_status":
        if payload.get("verified"):
            return f"verificado — {payload.get('status')}"
        return "não verificado"
    if name == "list_active_promotions" and payload.get("ok"):
        return f"{payload.get('count', 0)} promoções"
    if name == "search_store_policies" and payload.get("ok"):
        results = payload.get("results") or []
        return f"{len(results)} trecho(s) de política"
    if name == "escalate_to_human" and payload.get("ok"):
        return f"ticket {payload.get('ticket_id')}"
    if payload.get("error"):
        return str(payload["error"])[:120]
    return "ok"


def collect_tool_events(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One event per model tool call, in order, with result summary."""
    results_by_id: dict[str, str] = {}
    for message in messages:
        if message.get("role") == "tool" and message.get("tool_call_id"):
            results_by_id[str(message["tool_call_id"])] = str(message.get("content") or "")

    events: list[dict[str, Any]] = []
    for message in messages:
        if message.get("role") != "assistant":
            continue
        for tc in message.get("tool_calls") or []:
            fn = tc.get("function") or {}
            name = str(fn.get("name") or "")
            args_raw = fn.get("arguments") or "{}"
            try:
                args = json.loads(args_raw)
            except json.JSONDecodeError:
                args = {"raw": args_raw}
            tc_id = str(tc.get("id") or "")
            result = results_by_id.get(tc_id, "")
            events.append(
                {
                    "tool": name,
                    "args": args,
                    "summary": _summarize(name, result),
                    "synthetic": bool(message.get("synthetic_tool")),
                }
            )
    return events


def format_tool_line(event: dict[str, Any]) -> str:
    args = event.get("args") or {}
    parts = [f"{key}={json.dumps(value, ensure_ascii=False)}" for key, value in args.items()]
    args_text = ", ".join(parts) if parts else ""
    prefix = "🔧 tool (recuperação): " if event.get("synthetic") else "🔧 tool: "
    arrow = event.get("summary") or ""
    if arrow:
        return f"{prefix}{event['tool']}({args_text}) → {arrow}"
    return f"{prefix}{event['tool']}({args_text})"
