"""Read a survey export (Google Forms, Qualtrics, Microsoft Forms CSV) into
`Response` objects. Columns are matched by keyword so programs do not have
to rename their form questions."""
from __future__ import annotations

import csv
import io
from pathlib import Path

from .models import Response

COLUMN_HINTS = {
    "company": ["company name", "company", "startup name", "venture name"],
    "describe": ["describe what your company does", "what does your company do", "description", "describe"],
    "team": ["team", "hires", "employees", "headcount"],
    "funding": ["raise money", "funding", "grants", "capital", "investment"],
    "revenue": ["revenue", "sales"],
    "demographics": ["self-identify", "race", "ethnicity", "demographic"],
    "other": ["anything else", "other", "comments", "notes"],
}


def map_columns(header: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    lowered = {h: h.lower() for h in header}
    for key, hints in COLUMN_HINTS.items():
        for hint in hints:
            hit = next((h for h, low in lowered.items() if hint in low and h not in mapping.values()), None)
            if hit:
                mapping[key] = hit
                break
    return mapping


def read_responses(source: str | Path | bytes) -> list[Response]:
    if isinstance(source, bytes):
        text = source.decode("utf-8-sig")
    else:
        text = Path(source).read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    header = reader.fieldnames or []
    cols = map_columns(header)
    if "company" not in cols:
        raise ValueError(f"Could not find a company-name column in: {header}")
    email_col = next((h for h in header if "email" in h.lower()), None)
    time_col = next((h for h in header if "timestamp" in h.lower() or "date" in h.lower()), None)
    out = []
    for row in reader:
        name = (row.get(cols["company"]) or "").strip()
        if not name:
            continue
        out.append(Response(
            company_name=name,
            answers={k: (row.get(col) or "") for k, col in cols.items()},
            email=(row.get(email_col) or "") if email_col else "",
            timestamp=(row.get(time_col) or "") if time_col else "",
        ))
    return out
