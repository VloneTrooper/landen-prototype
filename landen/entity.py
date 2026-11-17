"""Entity resolution: link "GrainTech" and "Grain Tech LLC" to one company.

The prototype uses rapidfuzz string similarity on normalized names. The
design document calls for Splink (probabilistic record linkage) once there
are more columns to compare, such as email domain and NAICS code.
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz

from .standards import rulebook

SUFFIXES = r"\b(llc|l\.l\.c|inc|incorporated|corp|corporation|co|ltd|pbc)\b\.?"


def normalize(name: str) -> str:
    n = (name or "").lower()
    n = re.sub(SUFFIXES, " ", n)
    n = re.sub(r"[^a-z0-9]", "", n)
    return n


def match(name: str, roster: dict[str, str], email: str = "", email_roster: dict[str, str] | None = None):
    """roster: normalized alias -> company_id. Returns (company_id|None, score, note, needs_review)."""
    rb = rulebook()["entity_resolution"]
    norm = normalize(name)
    if norm in roster:
        return roster[norm], 100.0, None, False
    domain = email.split("@")[-1].lower() if "@" in email else ""
    if domain and email_roster and domain in email_roster:
        cid = email_roster[domain]
        return cid, 95.0, f"Linked by email domain ({domain})", False
    best_id, best_score, best_alias = None, 0.0, ""
    for alias, cid in roster.items():
        s = fuzz.ratio(norm, alias)
        if s > best_score:
            best_id, best_score, best_alias = cid, s, alias
    if best_score >= rb["auto_link_score"]:
        return best_id, best_score, f"Name differs from earlier cycles; linked (similarity {best_score:.0f})", False
    if best_score >= rb["review_link_score"]:
        return best_id, best_score, f"Possible match to an existing company (similarity {best_score:.0f}); confirm", True
    return None, best_score, None, False
