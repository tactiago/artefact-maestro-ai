"""JSON stdin/stdout bridge for the web tier (one turn per invocation)."""

from __future__ import annotations

import json
import sys
from typing import Any

from openai import APIStatusError

from emporio.agent import ChatAgent
from emporio.llm import explain_api_error
from emporio.memory import export_memory


def run_turn(
    payload: dict[str, Any],
    on_status: Any = None,
    *,
    client: Any = None,
    model: str | None = None,
) -> dict[str, Any]:
    user = str(payload.get("message", "")).strip()
    if not user:
        return {"ok": False, "error": "empty message"}
    agent = ChatAgent(client=client, model=model, memory=payload.get("memory"))
    history = payload.get("history") or []
    if not isinstance(history, list):
        return {"ok": False, "error": "history must be a list"}
    for turn in history:
        if not isinstance(turn, dict):
            continue
        u = turn.get("user")
        a = turn.get("assistant")
        if u:
            agent.messages.append({"role": "user", "content": str(u)})
        if a:
            agent.messages.append({"role": "assistant", "content": str(a)})
    try:
        reply = agent.chat(user, on_status=on_status)
    except APIStatusError as exc:
        return {"ok": False, "error": explain_api_error(exc)}
    except Exception as exc:  # noqa: BLE001 — surface to API layer
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "reply": reply, "memory": export_memory(agent.memory)}


def _emit(event: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    payload = json.load(sys.stdin)
    if payload.get("stream"):
        def on_status(text: str) -> None:
            _emit({"type": "status", "text": text})

        _emit({"type": "result", **run_turn(payload, on_status=on_status)})
        return
    sys.stdout.write(json.dumps(run_turn(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()