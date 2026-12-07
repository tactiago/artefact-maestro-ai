from __future__ import annotations

from emporio.public_guard import (
    UsageGuard,
    client_ip,
    same_origin_allowed,
    trim_history,
    trim_memory,
)


def test_burst_then_day_window(monkeypatch) -> None:
    monkeypatch.setenv("EMPORIO_RATE_BURST", "2")
    monkeypatch.setenv("EMPORIO_RATE_BURST_WINDOW", "600")
    monkeypatch.setenv("EMPORIO_RATE_DAY", "3")
    guard = UsageGuard()
    assert guard.check("1.1.1.1", now=1_000).allowed
    assert guard.check("1.1.1.1", now=1_010).allowed
    blocked = guard.check("1.1.1.1", now=1_020)
    assert not blocked.allowed
    assert blocked.retry_after <= 600
    assert guard.check("1.1.1.1", now=1_000 + 601).allowed
    assert not guard.check("1.1.1.1", now=1_000 + 602).allowed


def test_ignores_forwarded_for_spoof() -> None:
    headers = {
        "x-forwarded-for": "1.2.3.4",
        "x-real-ip": "203.0.113.8",
    }
    assert client_ip(headers) == "203.0.113.8"


def test_cross_site_is_rejected_even_without_require() -> None:
    headers = {"sec-fetch-site": "cross-site", "origin": "https://evil.test", "host": "evil.test"}
    assert same_origin_allowed(headers, require=False) is False


def test_missing_origin_depends_on_require() -> None:
    headers = {"host": "artefact-maestro-ai.vercel.app"}
    assert same_origin_allowed(headers, require=False) is True
    assert same_origin_allowed(headers, require=True) is False


def test_matching_origin_is_allowed() -> None:
    headers = {
        "origin": "https://artefact-maestro-ai.vercel.app",
        "x-forwarded-host": "artefact-maestro-ai.vercel.app",
        "sec-fetch-site": "same-origin",
    }
    assert same_origin_allowed(headers, require=True) is True


def test_trim_history_keeps_the_tail() -> None:
    history = [{"user": "u" * 20, "assistant": "a" * 20} for _ in range(10)]
    kept = trim_history(history, turns=2, chars=4)
    assert kept == [
        {"user": "uuuu", "assistant": "aaaa"},
        {"user": "uuuu", "assistant": "aaaa"},
    ]


def test_trim_memory_drops_a_payload_that_is_not_a_small_object() -> None:
    assert trim_memory(["not", "a", "dict"]) is None
    assert trim_memory({"focus_sku": "VIOL-001"}) == {"focus_sku": "VIOL-001"}
    assert trim_memory({"blob": "x" * 20_000}) is None
