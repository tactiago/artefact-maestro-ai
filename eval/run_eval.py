from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import yaml
from dotenv import load_dotenv

from emporio.agent import ChatAgent, route_tools_for_message
from emporio.data.loaders import DataStore
from emporio.tools import ToolExecutor

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"


def eval_deterministic_routing(scenarios: list[dict], executor: ToolExecutor) -> list[dict]:
    outcomes = []
    for sc in scenarios:
        trace = route_tools_for_message(sc["user"], executor)
        tool_names = [t["tool"] for t in trace]
        ok = True
        notes: list[str] = []
        for expected in sc.get("expect_tools", []):
            if expected not in tool_names:
                ok = False
                notes.append(f"missing tool {expected}, got {tool_names}")
        for sub in sc.get("expect_substrings_in_tool_result", []):
            blob = json.dumps(trace, ensure_ascii=False)
            if sub.lower() not in blob.lower():
                ok = False
                notes.append(f"substring '{sub}' not in tool trace")
        outcomes.append({"id": sc["id"], "mode": "routing", "pass": ok, "notes": notes, "trace": trace})
    return outcomes


def eval_live_llm(scenarios: list[dict]) -> list[dict]:
    outcomes = []
    agent = ChatAgent()
    for sc in scenarios:
        if sc.get("expect_no_llm"):
            reply = agent.chat(sc["user"])
            ok = all(sub.lower() in reply.lower() for sub in sc.get("expect_substrings_in_reply", []))
            outcomes.append({"id": sc["id"], "mode": "live", "pass": ok, "reply": reply})
        else:
            agent.reset()
            reply = agent.chat(sc["user"])
            ok = bool(reply)
            outcomes.append({"id": sc["id"], "mode": "live", "pass": ok, "reply": reply[:500]})
    return outcomes


def main() -> int:
    load_dotenv()
    data = yaml.safe_load((EVAL_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    ref = data.get("reference_date", "2025-12-05")
    scenarios: list[dict] = data["scenarios"]
    executor = ToolExecutor(store=DataStore(), today=date.fromisoformat(ref))

    routing = eval_deterministic_routing(scenarios, executor)
    routing_pass = sum(1 for o in routing if o["pass"])

    live: list[dict] = []
    live_error = None
    try:
        live = eval_live_llm(scenarios)
    except RuntimeError as exc:
        live_error = str(exc)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "routing_pass": routing_pass,
        "routing_total": len(routing),
        "live_error": live_error,
        "live": live,
        "routing": routing,
    }
    (RESULTS_DIR / "latest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Routing eval: {routing_pass}/{len(routing)} passed")
    for o in routing:
        status = "PASS" if o["pass"] else "FAIL"
        print(f"  [{status}] {o['id']}: {'; '.join(o['notes']) or 'ok'}")

    if live_error:
        print(f"Live LLM eval skipped: {live_error}")
        return 0 if routing_pass == len(routing) else 1

    live_pass = sum(1 for o in live if o["pass"])
    print(f"Live eval: {live_pass}/{len(live)} passed")
    return 0 if routing_pass == len(routing) and live_pass == len(live) else 1


if __name__ == "__main__":
    sys.exit(main())