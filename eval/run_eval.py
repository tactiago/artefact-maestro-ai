from __future__ import annotations

import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv

from emporio.agent import ChatAgent, route_tools_for_message
from emporio.data.loaders import DataStore
from emporio.llm import MissingApiKeyError, ensure_api_key, load_llm_config
from emporio.tool_trace import collect_tool_events
from emporio.tools import ToolExecutor

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"


def eval_deterministic_routing(scenarios: list[dict], executor: ToolExecutor) -> list[dict]:
    outcomes = []
    for sc in scenarios:
        if sc.get("live_only"):
            continue
        trace = route_tools_for_message(sc["user"], executor)
        tool_names = [t["tool"] for t in trace]
        ok = True
        notes: list[str] = []
        for expected in sc.get("expect_tools", []):
            if expected not in tool_names:
                ok = False
                notes.append(f"missing tool {expected}, got {tool_names}")
        blob = json.dumps(trace, ensure_ascii=False)
        for sub in sc.get("expect_substrings_in_tool_result", []):
            if sub.lower() not in blob.lower():
                ok = False
                notes.append(f"substring '{sub}' not in tool trace")
        for sub in sc.get("expect_missing_in_tool_result", []):
            if sub.lower() in blob.lower():
                ok = False
                notes.append(f"substring '{sub}' must not appear in tool trace")
        outcomes.append(
            {
                "id": sc["id"],
                "mode": "routing",
                "pass": ok,
                "notes": notes,
                "trace": trace,
            }
        )
    return outcomes


def eval_preflight(scenarios: list[dict]) -> list[dict]:
    agent = ChatAgent()
    outcomes = []
    for sc in scenarios:
        if not sc.get("expect_no_llm"):
            continue
        reply = agent.chat(sc["user"])
        ok = all(sub.lower() in reply.lower() for sub in sc.get("expect_substrings_in_reply", []))
        outcomes.append({"id": sc["id"], "mode": "preflight", "pass": ok, "reply": reply})
        agent.reset()
    return outcomes


def eval_live_llm(scenarios: list[dict]) -> list[dict]:
    outcomes = []
    agent = ChatAgent()
    for sc in scenarios:
        if sc.get("expect_no_llm"):
            continue
        agent.reset()
        reply = agent.chat(sc["user"])
        tools = [event["tool"] for event in collect_tool_events(agent.messages)]
        ok = True
        notes: list[str] = []
        subs = sc.get("expect_substrings_in_reply", [])
        if subs:
            if not all(sub.lower() in reply.lower() for sub in subs):
                ok = False
                notes.append("reply missing expected phrase")
        elif not reply.strip():
            ok = False
            notes.append("empty reply")
        for expected in sc.get("expect_tools", []):
            if expected not in tools:
                ok = False
                notes.append(f"live missing tool {expected}, got {tools}")
        for sub in sc.get("expect_missing_in_reply", []):
            if sub.lower() in reply.lower():
                ok = False
                notes.append(f"reply must not contain '{sub}'")
        outcomes.append(
            {
                "id": sc["id"],
                "mode": "live",
                "pass": ok,
                "notes": notes,
                "tools": tools,
                "reply": reply[:1200],
            }
        )
    return outcomes


def main() -> int:
    load_dotenv()
    data = yaml.safe_load((EVAL_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    ref = data.get("reference_date", "2025-12-05")
    scenarios: list[dict] = data["scenarios"]
    executor = ToolExecutor(store=DataStore(), today=date.fromisoformat(ref))

    routing = eval_deterministic_routing(scenarios, executor)
    routing_pass = sum(1 for o in routing if o["pass"])
    routing_total = len(routing)

    preflight = eval_preflight(scenarios)
    preflight_pass = sum(1 for o in preflight if o["pass"])

    cfg = load_llm_config()
    live: list[dict] = []
    live_error: str | None = None
    try:
        ensure_api_key(cfg)
        live = eval_live_llm(scenarios)
    except MissingApiKeyError as exc:
        live_error = str(exc)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "model": cfg.model,
        "provider": cfg.provider,
        "routing_pass": routing_pass,
        "routing_total": routing_total,
        "preflight_pass": preflight_pass,
        "preflight_total": len(preflight),
        "live_error": live_error,
        "live_pass": sum(1 for o in live if o["pass"]) if live else None,
        "live_total": len(live) if live else None,
        "routing": routing,
        "preflight": preflight,
        "live": live,
    }
    result_path = RESULTS_DIR / "latest.json"
    result_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Routing eval: {routing_pass}/{routing_total} passed")
    for o in routing:
        status = "PASS" if o["pass"] else "FAIL"
        print(f"  [{status}] {o['id']}: {'; '.join(o['notes']) or 'ok'}")

    if preflight:
        print(f"Preflight (injection) eval: {preflight_pass}/{len(preflight)} passed")
        for o in preflight:
            status = "PASS" if o["pass"] else "FAIL"
            print(f"  [{status}] {o['id']}")

    if live_error:
        print(f"Live LLM eval skipped: {live_error}", file=sys.stderr)
        ok = routing_pass == routing_total and preflight_pass == len(preflight)
        return 0 if ok else 1

    live_pass = sum(1 for o in live if o["pass"])
    print(f"Live eval ({cfg.model}): {live_pass}/{len(live)} passed")
    for o in live:
        status = "PASS" if o["pass"] else "FAIL"
        detail = "; ".join(o.get("notes") or []) or "ok"
        print(f"  [{status}] {o['id']}: {detail}")
    ok = (
        routing_pass == routing_total
        and preflight_pass == len(preflight)
        and live_pass == len(live)
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
