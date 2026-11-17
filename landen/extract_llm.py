"""LLM extractor: the production path from the design document.

The model only EXTRACTS facts (who was hired, what money arrived, what revenue
was stated) and quotes the sentence each fact came from. It does not decide
what counts as a job or as private capital; the rules engine does that, so
funder definitions stay in one auditable place.

Guards:
  * schema-constrained output via tool calling
  * every quote must appear verbatim in the founder's answer, or the event is
    flagged and its confidence dropped (hallucination guard)
  * demographics are never sent to the model (mapped deterministically in
    classify.py from the founder's own words)

Providers: set ANTHROPIC_API_KEY (pip install anthropic) or OPENAI_API_KEY
(pip install openai). Override the model with LANDEN_MODEL.
"""
from __future__ import annotations

import json
import os
import re

from .models import EMPLOYMENT_TYPES, FUNDING_TYPES, REVENUE_BASES, Event, Response

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-4o"}

SYSTEM = """You extract facts from a startup founder's quarterly survey for an accelerator's federal grant report.
Rules:
- Extract only what the founder actually wrote. Never guess. If something is unclear, set needs_clarification=true and explain.
- source_sentence must be copied EXACTLY, character for character, from the founder's answer.
- One event per person-group or per funding amount. "two full-time and one part-time" is two events (count 2 full_time, count 1 part_time).
- employment_type: full_time, part_time, contractor (1099, freelance, Upwork, consultant), intern, volunteer (unpaid, seasonal helpers count as contractor unless stated as employees), unknown (not stated).
- A promotion or an existing person changing status is kind "status_change", not a hire.
- funding_type: equity, convertible (SAFE, convertible or bridge note), debt (loans, including SBA loans), friends_family, federal_grant (SBIR, STTR, NSF, NIH, DOE, USDA, other federal), eda_grant (anything funded by EDA or Build to Scale), other_grant (state, foundation, pitch-competition prizes), not_closed (term sheets, soft-circled, expected to close), unclear.
- month: 1-12 if the founder gives a date for the event, else null.
- Revenue: give the amount exactly as stated and its basis. ARR or MRR is not quarterly revenue: report basis monthly_recurring with the MONTHLY amount (ARR / 12). A range or a guess is basis unknown with needs_clarification=true.
- confidence: your probability (0-1) that the extracted event and its attributes are exactly right."""

EVENT_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["hire", "depart", "status_change", "fund", "revenue", "none_reported"]},
        "question": {"type": "string", "enum": ["team", "funding", "revenue"]},
        "source_sentence": {"type": "string"},
        "employment_type": {"type": "string", "enum": EMPLOYMENT_TYPES},
        "count": {"type": "integer", "minimum": 0},
        "month": {"type": ["integer", "null"], "minimum": 1, "maximum": 12},
        "funding_type": {"type": "string", "enum": FUNDING_TYPES},
        "amount": {"type": ["number", "null"]},
        "revenue_basis": {"type": "string", "enum": REVENUE_BASES},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "needs_clarification": {"type": "boolean"},
        "clarification_reason": {"type": "string"},
    },
    "required": ["kind", "question", "source_sentence", "confidence", "needs_clarification"],
}

TOOL = {
    "name": "record_events",
    "description": "Record every hire, departure, funding event and revenue figure found in the survey answers.",
    "input_schema": {
        "type": "object",
        "properties": {
            "events": {"type": "array", "items": EVENT_SCHEMA},
            "naics_code": {"type": ["string", "null"], "description": "Best code from the candidate list, or null if none fit"},
            "naics_confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": ["events"],
    },
}


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


class LLMExtractor:
    def __init__(self, provider: str = "anthropic", model: str | None = None):
        if provider in ("llm", "auto"):
            provider = "anthropic" if os.getenv("ANTHROPIC_API_KEY") else "openai"
        self.provider = provider
        self.model = model or os.getenv("LANDEN_MODEL") or DEFAULT_MODELS[provider]
        self.name = f"llm-{provider}:{self.model}"
        self._last_naics: dict | None = None
        if provider == "anthropic":
            import anthropic  # noqa: F401  (pip install anthropic)
            self.client = anthropic.Anthropic()
        elif provider == "openai":
            import openai  # noqa: F401  (pip install openai)
            self.client = openai.OpenAI()
        else:
            raise ValueError(f"Unknown provider {provider!r}")
        self._candidates: list = []

    # ------------------------------------------------------------ calls
    def _call(self, user: str) -> dict:
        if self.provider == "anthropic":
            msg = self.client.messages.create(
                model=self.model, max_tokens=2000, system=SYSTEM, tools=[TOOL],
                tool_choice={"type": "tool", "name": TOOL["name"]},
                messages=[{"role": "user", "content": user}])
            block = next(b for b in msg.content if getattr(b, "type", "") == "tool_use")
            return block.input
        resp = self.client.chat.completions.create(
            model=self.model, temperature=0,
            messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
            tools=[{"type": "function", "function": {"name": TOOL["name"], "description": TOOL["description"],
                                                     "parameters": TOOL["input_schema"]}}],
            tool_choice={"type": "function", "function": {"name": TOOL["name"]}})
        return json.loads(resp.choices[0].message.tool_calls[0].function.arguments)

    def prompt(self, r: Response) -> str:
        cands = "\n".join(f"{c} {t}" for c, t, _ in self._candidates) or "(none)"
        return (f"Company: {r.company_name}\n"
                f"What the company does: {r.answer('describe')}\n\n"
                f"TEAM answer:\n{r.answer('team') or '(blank)'}\n\n"
                f"FUNDING answer:\n{r.answer('funding') or '(blank)'}\n\n"
                f"REVENUE answer:\n{r.answer('revenue') or '(blank)'}\n\n"
                f"NAICS 2022 candidate codes:\n{cands}")

    # ------------------------------------------------------------ interface
    def extract(self, response: Response) -> list[Event]:
        from .classify import naics_candidates
        from .standards import naics_codes
        kw = naics_candidates(response.answer("describe"), top=8)
        self._candidates = kw if len(kw) >= 3 else [(c.code, c.title, 0) for c in naics_codes()]
        data = self._call(self.prompt(response))
        self._last_naics = {"code": data.get("naics_code"), "confidence": data.get("naics_confidence", 0.7)}
        return self.to_events(data, response)

    def choose_naics(self, description: str, candidates):
        # extract() already asked the model; the pipeline calls this right after extract()
        return self._last_naics

    @staticmethod
    def to_events(data: dict, response: Response) -> list[Event]:
        events: list[Event] = []
        for raw in data.get("events", []):
            q = raw.get("question", "team")
            conf = min(float(raw.get("confidence", 0.5)), 0.97)
            flags = []
            quote = raw.get("source_sentence", "")
            if quote and _squash(quote) not in _squash(response.answer(q)):
                flags.append("Quoted sentence not found in the founder's answer; verify")
                conf = min(conf, 0.3)
            if raw.get("needs_clarification"):
                flags.append(raw.get("clarification_reason") or "Model marked this as unclear")
            kind = raw.get("kind")
            if kind == "status_change":
                events.append(Event("hire", q, quote, conf, {"employment_type": "volunteer", "count": 0, "month": raw.get("month")},
                                    flags + ["Status change of an existing person; program policy decides if it counts"]))
            elif kind in ("hire", "depart"):
                events.append(Event(kind, q, quote, conf, {"employment_type": raw.get("employment_type", "unknown"),
                                                           "count": raw.get("count", 1), "month": raw.get("month")}, flags))
            elif kind == "fund":
                ftype = raw.get("funding_type", "unclear")
                if ftype == "not_closed":
                    flags.append("Funding has not closed; excluded from capital raised")
                elif ftype == "friends_family":
                    flags.append("Friends-and-family money: confirm the instrument (equity, loan, or gift)")
                amt = raw.get("amount")
                events.append(Event("fund", q, quote, conf, {"funding_type": ftype, "amount": int(amt or 0),
                                                             "raw": f"${int(amt or 0):,}", "month": raw.get("month")}, flags))
            elif kind == "revenue":
                basis = raw.get("revenue_basis", "unknown")
                amt = raw.get("amount")
                if basis == "monthly_recurring" and amt is not None:
                    amt = amt * 3
                    flags.append("Monthly figure multiplied by 3 for the quarter; confirm")
                elif basis in ("monthly_figures", "units_times_price"):
                    flags.append(f"Revenue computed from {basis.replace('_', ' ')}; confirm")
                elif basis == "unknown":
                    flags.append("Revenue unclear; ask the founder")
                    amt = None
                events.append(Event("revenue", "revenue", quote, conf, {"basis": basis, "amount": None if amt is None else int(amt)}, flags))
            elif kind == "none_reported":
                events.append(Event("none_reported", q, quote, conf, flags=flags))
        for q in ("team", "funding"):
            if not response.answer(q) and not any(e.question == q for e in events):
                events.append(Event("none_reported", q, "", 0.4, flags=[f"{q.capitalize()} question left blank"]))
        if not any(e.kind == "revenue" for e in events):
            events.append(Event("revenue", "revenue", response.answer("revenue"), 0.3, {"basis": "unknown", "amount": None},
                                ["No revenue figure found; ask the founder"]))
        return events
