from __future__ import annotations

import json

from fastapi.testclient import TestClient

import server


def _client() -> TestClient:
    return TestClient(server.app)


def setup_function() -> None:
    server.GUARD.reset()


def test_health_sees_catalog() -> None:
    body = _client().get("/api/health").json()
    assert body == {"ok": True}


def test_chat_rejects_empty_message(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    response = _client().post("/api/chat", json={"message": "  "})
    assert response.status_code == 400
    assert response.json()["error"] == "message is required"


def test_chat_requires_api_key(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("EMPORIO_LLM_PROVIDER", "gemini")
    response = _client().post("/api/chat", json={"message": "tem violão?"})
    assert response.status_code == 503
    assert "API key" in response.json()["error"]


def test_chat_streams_status_and_reply(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def fake_turn(payload, on_status=None, client=None, model=None):
        assert payload["message"] == "quero um violão"
        if on_status:
            on_status("Buscando no catálogo…")
        return {
            "ok": True,
            "reply": "O Giannini N-10 está em estoque.",
            "memory": {"focus_sku": "VIOL-001", "products": []},
        }

    monkeypatch.setattr(server, "run_turn", fake_turn)
    response = _client().post("/api/chat", json={"message": "quero um violão", "history": []})
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    events = [
        json.loads(line.removeprefix("data: "))
        for line in response.text.split("\n")
        if line.startswith("data: ")
    ]
    assert events[0] == {"type": "status", "text": "Buscando no catálogo…"}
    assert events[-1]["type"] == "reply"
    assert "Giannini" in events[-1]["text"]
    assert events[-1]["memory"]["focus_sku"] == "VIOL-001"


def test_chat_rate_limit_stops_before_the_model(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("EMPORIO_RATE_BURST", "1")
    monkeypatch.setattr(
        server,
        "run_turn",
        lambda *args, **kwargs: {"ok": True, "reply": "ok", "memory": None},
    )
    client = _client()
    assert client.post("/api/chat", json={"message": "oi"}).status_code == 200
    limited = client.post("/api/chat", json={"message": "de novo"})
    assert limited.status_code == 429
    assert "Muitas mensagens" in limited.json()["error"]


def test_cross_site_request_does_not_call_the_model(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        server,
        "run_turn",
        lambda *args, **kwargs: {"ok": True, "reply": "não devia", "memory": None},
    )
    response = _client().post(
        "/api/chat",
        json={"message": "oi"},
        headers={"origin": "https://evil.test", "sec-fetch-site": "cross-site"},
    )
    assert response.status_code == 403
    assert "painel" in response.json()["error"]
