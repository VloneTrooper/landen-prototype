"""Load the versioned standards package: EDA metric fields, NAICS 2022,
SPD 15, and the rulebook. Every reported value records this version."""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

STANDARDS_DIR = Path(__file__).resolve().parent.parent / "standards"


@dataclass(frozen=True)
class NaicsCode:
    code: str
    title: str
    keywords: tuple[str, ...]


@lru_cache
def eda_fields() -> list[dict]:
    data = json.loads((STANDARDS_DIR / "eda_metrics.json").read_text(encoding="utf-8"))
    return sorted(data["fields"], key=lambda f: f["report_order"])


@lru_cache
def field_labels() -> dict[str, str]:
    return {f["id"]: f["label"] for f in eda_fields()}


@lru_cache
def rulebook() -> dict:
    return json.loads((STANDARDS_DIR / "rulebook.json").read_text(encoding="utf-8"))


@lru_cache
def spd15() -> dict:
    return json.loads((STANDARDS_DIR / "spd15_2024.json").read_text(encoding="utf-8"))


@lru_cache
def naics_codes() -> list[NaicsCode]:
    with (STANDARDS_DIR / "naics_2022_subset.csv").open(encoding="utf-8") as f:
        return [NaicsCode(r["code"], r["title"], tuple(k.strip() for k in r["keywords"].split(";") if k.strip()))
                for r in csv.DictReader(f)]


@lru_cache
def naics_by_code() -> dict[str, NaicsCode]:
    return {c.code: c for c in naics_codes()}


def standards_version() -> str:
    eda = json.loads((STANDARDS_DIR / "eda_metrics.json").read_text(encoding="utf-8"))["version"]
    return f"EDA {eda} | NAICS 2022 | SPD15 2024 | rulebook {rulebook()['version']}"


def threshold(field_id: str) -> float:
    t = rulebook()["confidence_threshold"]
    return float(t.get(field_id, t["default"]))


def quarter_months(cycle_id: str) -> list[int]:
    """'2026-Q3' -> [7, 8, 9]. Unknown formats return [] (no period check)."""
    m = re.search(r"Q([1-4])", cycle_id or "")
    if not m:
        return []
    return rulebook()["period"]["quarters"][f"Q{m.group(1)}"]
