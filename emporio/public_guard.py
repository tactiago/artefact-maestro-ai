"""Limits for the public panel.

The edge firewall is the limit that survives a new instance. This module is the
same policy inside the app, so a rejected turn never calls the model, and the
panel can explain why.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

RATE_LIMIT_MESSAGE = "Muitas mensagens em pouco tempo. Espere um pouco e continue a avaliação."
ORIGIN_MESSAGE = "Este atendimento só responde pelo painel do Empório da Música."

_DAY_S = 86_400
_MAX_TRACKED_IPS = 2_000


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


@dataclass(frozen=True)
class RateDecision:
    allowed: bool
    retry_after: int


class UsageGuard:
    """Per-IP fixed windows. Not shared across server instances."""

    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, ip: str, now: float | None = None) -> RateDecision:
        burst_limit = _int_env("EMPORIO_RATE_BURST", 30)
        burst_window = _int_env("EMPORIO_RATE_BURST_WINDOW", 600)
        day_limit = _int_env("EMPORIO_RATE_DAY", 80)
        moment = time.time() if now is None else now
        with self._lock:
            if len(self._hits) > _MAX_TRACKED_IPS:
                self._hits.clear()
            hits = [stamp for stamp in self._hits.get(ip, []) if moment - stamp < _DAY_S]
            day_block = len(hits) >= day_limit
            burst = [stamp for stamp in hits if moment - stamp < burst_window]
            burst_block = len(burst) >= burst_limit
            if day_block or burst_block:
                self._hits[ip] = hits
                if burst and burst_block:
                    wait = max(1, int(burst_window - (moment - min(burst))))
                else:
                    wait = _DAY_S
                return RateDecision(False, wait)
            hits.append(moment)
            self._hits[ip] = hits
            return RateDecision(True, 0)


def client_ip(headers: Mapping[str, str]) -> str:
    """Prefer the address Vercel sets. A client-supplied forwarding header is not a new quota."""
    for key in ("x-real-ip", "x-vercel-forwarded-for"):
        raw = headers.get(key)
        if raw:
            ip = raw.split(",")[0].strip()
            if ip:
                return ip
    return "local"


def same_origin_allowed(headers: Mapping[str, str], *, require: bool) -> bool:
    site = (headers.get("sec-fetch-site") or "").strip().lower()
    if site == "cross-site":
        return False
    origin = (headers.get("origin") or "").strip()
    if not origin:
        return not require
    host = (headers.get("x-forwarded-host") or headers.get("host") or "").split(",")[0].strip()
    if not host:
        return False
    return urlsplit(origin).netloc.lower() == host.lower()


def trim_history(
    history: list[dict[str, str]],
    *,
    turns: int = 8,
    chars: int = 1_500,
) -> list[dict[str, str]]:
    kept = history[-turns:]
    return [{"user": turn["user"][:chars], "assistant": turn["assistant"][:chars]} for turn in kept]


def trim_memory(raw: Any, *, max_chars: int = 12_000) -> Any:
    if not isinstance(raw, dict):
        return None
    try:
        encoded = json.dumps(raw, ensure_ascii=False)
    except (TypeError, ValueError):
        return None
    if len(encoded) > max_chars:
        return None
    return raw
