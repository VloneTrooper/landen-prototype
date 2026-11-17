"""Deterministic mappings to federal code sets: NAICS 2022 and SPD 15.

Demographics never go to an LLM. They are mapped only from what the founder
wrote about themselves, using the SPD 15 category list. A blank or declined
answer stays "Not reported". Nothing is inferred from names or writing style.
"""
from __future__ import annotations

import re

from .models import FieldResult
from .standards import naics_codes, spd15


def _phrase_in(phrase: str, text: str) -> bool:
    return re.search(r"(?<![a-z])" + re.escape(phrase) + r"s?(?![a-z])", text) is not None


def naics_candidates(description: str, top: int = 5) -> list[tuple[str, str, float]]:
    """Score each NAICS code by keyword phrases found in the description.
    Longer phrases weigh more. Returns (code, title, score), best first."""
    text = (description or "").lower()
    scored = []
    for c in naics_codes():
        score = sum(len(kw.split()) for kw in c.keywords if _phrase_in(kw.lower(), text))
        if score:
            scored.append((c.code, c.title, float(score)))
    scored.sort(key=lambda x: -x[2])
    return scored[:top]


def classify_naics(description: str) -> FieldResult:
    cands = naics_candidates(description)
    if not cands:
        return FieldResult("naics_code", None, 0.2, [description] if description else [],
                           ["No NAICS match from the description; reviewer should choose a code"])
    best = cands[0]
    alts = [f"{c} {t}" for c, t, _ in cands[1:3]]
    notes = [f"Matched: {best[0]} {best[1]}"]
    if len(cands) > 1 and best[2] < 2 * cands[1][2]:
        return FieldResult("naics_code", best[0], 0.6, [description],
                           [f"Ambiguous industry: also fits {', '.join(alts)}"], notes)
    conf = 0.92 if best[2] >= 2 else 0.8
    flags = [] if conf >= 0.85 else ["Weak keyword match; confirm the industry code"]
    return FieldResult("naics_code", best[0], conf, [description], flags, notes)


def classify_demographics(text: str) -> FieldResult:
    std = spd15()
    raw = (text or "").strip()
    if not raw:
        return FieldResult("founder_race_ethnicity", [], 1.0, [], [], ["Not reported (question left blank); never inferred"])
    low = raw.lower()
    if any(re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", low) for p in std["not_reported_phrases"]):
        return FieldResult("founder_race_ethnicity", [], 1.0, [raw], [], ["Founder declined; recorded as Not reported"])
    cats = sorted({cat for cat, words in std["categories"].items() if any(_phrase_in(w, low) for w in words)})
    if not cats:
        return FieldResult("founder_race_ethnicity", [], 0.3, [raw],
                           ["Self-description did not match an SPD 15 category; reviewer maps it or records Not reported"])
    return FieldResult("founder_race_ethnicity", cats, 0.98, [raw], [], ["Mapped from the founder's own words only"])
