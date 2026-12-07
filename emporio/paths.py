"""Locate catalog files when the process cwd is not the repo root.

Vercel runs the API with the deployment root as cwd. A local `python -m`
keeps `__file__` inside the source tree. Both have to find `data/`.
"""

from __future__ import annotations

import os
from pathlib import Path

_SOURCE_DATA = Path(__file__).resolve().parents[1] / "data"


def data_dir() -> Path:
    override = os.getenv("EMPORIO_DATA_DIR")
    if override:
        return Path(override)
    if (_SOURCE_DATA / "products.csv").is_file():
        return _SOURCE_DATA
    cwd = Path.cwd() / "data"
    if (cwd / "products.csv").is_file():
        return cwd
    return _SOURCE_DATA


def policy_path() -> Path:
    return data_dir() / "politicas_da_loja.md"
