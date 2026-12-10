"""Fixed reference clock for demos, eval, and store-hours answers."""

from __future__ import annotations

import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

_STORE_TZ = ZoneInfo("America/Campo_Grande")

# Default aligns with official orders (Feb–Mar 2026); override via env.
_DEFAULT_DT = "2026-02-25T14:30:00-04:00"


def reference_datetime() -> datetime:
    raw = os.getenv("EMPORIO_REFERENCE_DATETIME", _DEFAULT_DT)
    try:
        return datetime.fromisoformat(raw).astimezone(_STORE_TZ)
    except ValueError:
        return datetime(2026, 2, 25, 14, 30, tzinfo=_STORE_TZ)


def reference_date() -> date:
    raw = os.getenv("EMPORIO_REFERENCE_DATE", "").strip()
    if raw:
        return date.fromisoformat(raw)
    return reference_datetime().date()


def store_open_status(when: datetime | None = None) -> dict[str, str]:
    """Whether the physical store is open at the reference instant (official hours)."""
    moment = (when or reference_datetime()).astimezone(_STORE_TZ)
    weekday = moment.weekday()
    minutes = moment.hour * 60 + moment.minute
    if weekday == 6:
        return {
            "status": "fechada",
            "detail": "Domingo e feriados a loja permanece fechada.",
        }
    if weekday == 5:
        if 9 * 60 <= minutes < 13 * 60:
            return {"status": "aberta", "detail": "Sábado: funcionamos das 9h às 13h."}
        return {
            "status": "fechada",
            "detail": "Hoje é sábado e estamos fora do horário (9h–13h).",
        }
    if 9 * 60 <= minutes < 18 * 60:
        return {"status": "aberta", "detail": "Segunda a sexta: horário de 9h às 18h."}
    return {
        "status": "fechada",
        "detail": "Segunda a sexta atendemos das 9h às 18h.",
    }


def format_reference_clock_line() -> str:
    moment = reference_datetime()
    open_info = store_open_status(moment)
    stamp = moment.strftime("%Y-%m-%d %H:%M %Z")
    return (
        f"Referência de data/hora do atendimento: {stamp}. "
        f"Loja física agora: {open_info['status']} ({open_info['detail']})"
    )