"""HTTP bridge for the web panel on Vercel.

Local `next dev` still spawns `python -m emporio.json_chat`. Production routes
`/api/*` to this FastAPI app so the same agent runs where Node cannot.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

from emporio.json_chat import run_turn
from emporio.paths import data_dir
from emporio.public_guard import (
    ORIGIN_MESSAGE,
    RATE_LIMIT_MESSAGE,
    UsageGuard,
    client_ip,
    same_origin_allowed,
    trim_history,
    trim_memory,
)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
GUARD = UsageGuard()

MAX_MESSAGE = 4000


def sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _provider_key() -> str:
    provider = os.getenv("EMPORIO_LLM_PROVIDER", "gemini").lower()
    if provider == "openrouter":
        return os.getenv("OPENROUTER_API_KEY", "")
    if provider == "openai":
        return os.getenv("OPENAI_API_KEY", "")
    return os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")


def _history(raw: Any) -> list[dict[str, str]] | JSONResponse:
    if raw is None:
        return []
    if not isinstance(raw, list):
        return JSONResponse({"ok": False, "error": "history must be a list"}, status_code=400)
    history: list[dict[str, str]] = []
    for turn in raw:
        if not isinstance(turn, dict):
            continue
        user = turn.get("user")
        assistant = turn.get("assistant")
        if isinstance(user, str) and isinstance(assistant, str):
            history.append({"user": user, "assistant": assistant})
    return history


@app.get("/api/health")
def health() -> dict[str, bool]:
    return {"ok": (data_dir() / "products.csv").is_file()}


@app.post("/api/chat", response_model=None)
async def chat(request: Request) -> JSONResponse | StreamingResponse:
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"ok": False, "error": "Invalid JSON body"}, status_code=400)
    if not isinstance(body, dict):
        return JSONResponse({"ok": False, "error": "Invalid JSON body"}, status_code=400)

    message = str(body.get("message") or "").strip()
    if not message:
        return JSONResponse({"ok": False, "error": "message is required"}, status_code=400)
    if len(message) > MAX_MESSAGE:
        return JSONResponse(
            {"ok": False, "error": "A mensagem passa de 4.000 caracteres."},
            status_code=400,
        )

    history = _history(body.get("history"))
    if isinstance(history, JSONResponse):
        return history

    if not same_origin_allowed(
        request.headers,
        require=os.getenv("EMPORIO_REQUIRE_ORIGIN") == "1",
    ):
        return JSONResponse({"ok": False, "error": ORIGIN_MESSAGE}, status_code=403)

    decision = GUARD.check(client_ip(request.headers))
    if not decision.allowed:
        return JSONResponse(
            {"ok": False, "error": RATE_LIMIT_MESSAGE},
            status_code=429,
            headers={"retry-after": str(decision.retry_after)},
        )

    if not _provider_key():
        return JSONResponse(
            {
                "ok": False,
                "error": (
                    "No LLM API key on the server. "
                    "Add GEMINI_API_KEY (or OpenRouter/OpenAI) as an environment variable."
                ),
            },
            status_code=503,
        )

    payload = {
        "message": message,
        "history": trim_history(history),
        "memory": trim_memory(body.get("memory")),
    }
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    def on_status(text: str) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, {"type": "status", "text": text})

    def work() -> None:
        try:
            result = run_turn(payload, on_status=on_status)
        except Exception as exc:  # noqa: BLE001 — last resort; run_turn already catches
            result = {"ok": False, "error": str(exc)}
        loop.call_soon_threadsafe(queue.put_nowait, {"type": "done", "result": result})

    threading.Thread(target=work, daemon=True).start()

    async def events():
        while True:
            if await request.is_disconnected():
                break
            event = await queue.get()
            if event.get("type") == "done":
                result = event.get("result") or {}
                if result.get("ok") and isinstance(result.get("reply"), str):
                    yield sse(
                        {
                            "type": "reply",
                            "text": result["reply"],
                            "memory": result.get("memory"),
                        }
                    )
                else:
                    error = result.get("error")
                    yield sse(
                        {
                            "type": "error",
                            "error": error if isinstance(error, str) else "Falha no atendimento",
                        }
                    )
                break
            if event.get("type") == "status" and isinstance(event.get("text"), str):
                yield sse({"type": "status", "text": event["text"]})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "cache-control": "private, no-cache, no-transform",
            "x-accel-buffering": "no",
        },
    )
