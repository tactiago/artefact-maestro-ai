from __future__ import annotations

import re
import unicodedata
from typing import Any

import pandas as pd


def normalize_text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", text)


def normalize_category(value: Any) -> str:
    text = normalize_text(value).lower()
    mapping = {
        "violao": "violão",
        "violões": "violão",
        "guitarra": "guitarra",
        "guitarras": "guitarra",
        "baixo": "baixo",
        "baixos": "baixo",
        "teclado": "teclado",
        "teclados": "teclado",
        "teclados e pianos": "teclado",
        "bateria": "bateria",
        "baterias e percussão": "bateria",
        "baterias e percussao": "bateria",
        "ukulele": "ukulele",
        "ukuleles": "ukulele",
        "instrumentos de sopro (madeiras)": "sopro",
        "instrumentos de sopro (metais)": "sopro",
        "cordas orquestrais": "cordas",
        "acessorio": "acessório",
        "acessórios": "acessório",
        "acessorios": "acessório",
    }
    if text in mapping:
        return mapping[text]
    stripped = text.rstrip("s")
    return mapping.get(stripped, text)


def infer_brand_from_name(name: str) -> str:
    parts = normalize_text(name).split()
    return parts[0] if parts else ""


def parse_price_brl(value: Any) -> float:
    if isinstance(value, (int, float)) and not (isinstance(value, float) and pd.isna(value)):
        return float(value)
    text = normalize_text(value)
    text = text.replace("R$", "").replace(".", "").replace(",", ".")
    text = re.sub(r"[^\d.]", "", text)
    return float(text) if text else 0.0


def parse_int(value: Any) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, float) and not pd.isna(value):
        return int(value)
    text = re.sub(r"\D", "", normalize_text(value))
    return int(text) if text else 0


def normalize_sku(value: Any) -> str:
    return normalize_text(value).upper()


def normalize_cpf(value: Any) -> str:
    return re.sub(r"\D", "", normalize_text(value))


def rename_with_aliases(df: pd.DataFrame, aliases: dict[str, list[str]]) -> pd.DataFrame:
    lower_cols = {c.lower(): c for c in df.columns}
    rename_map: dict[str, str] = {}
    for canonical, options in aliases.items():
        for opt in options:
            if opt.lower() in lower_cols:
                rename_map[lower_cols[opt.lower()]] = canonical
                break
    out = df.rename(columns=rename_map)
    return out