"""Shared data structures.

The pipeline has one hand-off format: extractors produce `Event`s (a hire, a
funding event, a revenue figure), and the rules engine turns events into
`FieldResult`s (one per reportable metric). Offline and LLM extractors both
emit the same events, so the rulebook is the single place where funder
definitions live.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

QUESTIONS = {
    "company": "Company name",
    "describe": "Briefly describe what your company does",
    "team": "Any changes to your team this quarter? Describe new hires, departures, and roles.",
    "funding": "Did you raise money or receive grants this quarter? Describe amounts and sources.",
    "revenue": "Approximate revenue this quarter",
    "demographics": "Optional: how do you self-identify (race/ethnicity)? Used only for aggregate reporting.",
    "other": "Anything else we should know?",
}

EMPLOYMENT_TYPES = ["full_time", "part_time", "contractor", "intern", "volunteer", "unknown"]
FUNDING_TYPES = ["equity", "convertible", "debt", "friends_family", "federal_grant", "eda_grant",
                 "other_grant", "not_closed", "unclear"]
REVENUE_BASES = ["quarter_total", "monthly_recurring", "monthly_figures", "units_times_price", "none", "unknown"]


@dataclass
class Response:
    """One founder's survey response for one cycle (one row of the form export)."""
    company_name: str
    answers: dict[str, str]          # keys from QUESTIONS
    email: str = ""
    timestamp: str = ""

    def answer(self, key: str) -> str:
        return (self.answers.get(key) or "").strip()


@dataclass
class Event:
    kind: str                         # hire | depart | fund | revenue | none_reported
    question: str                     # team | funding | revenue
    source_sentence: str
    confidence: float
    attrs: dict[str, Any] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FieldResult:
    field: str
    value: Any
    confidence: float
    sources: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)   # force human review
    notes: list[str] = field(default_factory=list)   # shown to reviewer, do not force review

    def to_dict(self) -> dict:
        return asdict(self)
