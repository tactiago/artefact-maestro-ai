"""JSON stdin/stdout bridge for the web tier (one turn per invocation)."""

from __future__ import annotations

import json
import sys
from typing import Any

from emporio.agent import ChatAgent


def run_turn(payload: dict[str, Any]) -> dict[str, Any]:
    user = str(payload.get("message", "")).strip()
    if not user:
        return {"ok": False, "error": "empty message"}
    agent = ChatAgent()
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
        reply = agent.chat(user)
    except Exception as exc:  # noqa: BLE001 — surface to API layer
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "reply": reply}


def main() -> None:
    payload = json.load(sys.stdin)
    sys.stdout.write(json.dumps(run_turn(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()