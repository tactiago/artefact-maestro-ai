from __future__ import annotations

import re
from pathlib import Path

from rapidfuzz import fuzz

DEFAULT_POLICY_PATH = Path(__file__).resolve().parents[1] / "data" / "politicas_da_loja.md"


def load_policy_text(path: Path | None = None) -> str:
    p = path or DEFAULT_POLICY_PATH
    return p.read_text(encoding="utf-8")


def _split_sections(markdown: str) -> list[tuple[str, str]]:
    parts = re.split(r"\n(?=## )", markdown.strip())
    sections: list[tuple[str, str]] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        lines = part.splitlines()
        title = lines[0].lstrip("#").strip() if lines else "Introdução"
        body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
        sections.append((title, body))
    return sections


def search_policies(
    query: str,
    markdown: str | None = None,
    top_k: int = 2,
) -> list[dict[str, str]]:
    """Lightweight lexical retrieval with section titles for citation."""
    text = markdown or load_policy_text()
    sections = _split_sections(text)
    q = query.lower()
    scored: list[tuple[float, str, str]] = []
    for title, body in sections:
        blob = f"{title}\n{body}"
        score = max(
            fuzz.partial_ratio(q, title.lower()),
            fuzz.partial_ratio(q, body.lower()),
            fuzz.token_set_ratio(q, blob.lower()),
        )
        scored.append((score, title, body))
    scored.sort(key=lambda x: x[0], reverse=True)
    results: list[dict[str, str]] = []
    for score, title, body in scored[:top_k]:
        if score < 35:
            continue
        snippet = body[:1200] + ("…" if len(body) > 1200 else "")
        results.append(
            {
                "section": title,
                "score": str(int(score)),
                "excerpt": snippet,
            }
        )
    if not results and sections:
        title, body = sections[0]
        results.append({"section": title, "score": "0", "excerpt": body[:800]})
    return results