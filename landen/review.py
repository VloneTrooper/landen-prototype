"""Reviewer actions: accept, edit (with a reason code), or ask the founder.
Every action is written to the audit log with before/after values."""
from __future__ import annotations

from .standards import field_labels
from .store import Store

REASON_CODES = ["wrong_number", "wrong_category", "outside_period", "not_closed", "ambiguous",
                "missing_information", "entity_mismatch", "other"]


class ReviewError(ValueError):
    pass


def _get(store: Store, field_id: int) -> dict:
    f = store.field(field_id)
    if not f:
        raise ReviewError(f"Field {field_id} not found")
    if store.one("SELECT signed_off_at FROM cycles WHERE id=? AND signed_off_at IS NOT NULL", (f["cycle_id"],)):
        raise ReviewError("This cycle is signed off and locked")
    return f


def accept(store: Store, field_id: int, reviewer: str) -> dict:
    f = _get(store, field_id)
    store.update_field(field_id, status="accepted", final_json=_dump(f["proposed"]), reviewer=reviewer, reason_code=None)
    store.log(reviewer, "accept", f["cycle_id"], field_id, f["proposed"], f["proposed"])
    store.commit()
    return store.field(field_id)


def edit(store: Store, field_id: int, reviewer: str, value, reason_code: str, comment: str = "") -> dict:
    if reason_code not in REASON_CODES:
        raise ReviewError(f"reason_code must be one of {REASON_CODES}")
    f = _get(store, field_id)
    value = coerce(f["field"], value)
    store.update_field(field_id, status="edited", final_json=_dump(value), reviewer=reviewer,
                       reason_code=reason_code, comment=comment)
    store.log(reviewer, "edit", f["cycle_id"], field_id, f["proposed"], value, f"{reason_code}: {comment}".strip(": "))
    store.commit()
    return store.field(field_id)


def ask_founder(store: Store, field_id: int, reviewer: str, question: str | None = None) -> dict:
    f = _get(store, field_id)
    q = question or draft_question(f)
    store.db.execute("INSERT INTO followups (field_id, question, created_at, created_by) VALUES (?,?,datetime('now'),?)",
                     (field_id, q, reviewer))
    store.update_field(field_id, status="asked_founder", reviewer=reviewer)
    store.log(reviewer, "ask_founder", f["cycle_id"], field_id, f["proposed"], None, q)
    store.commit()
    out = store.field(field_id)
    out["question"] = q
    return out


def draft_question(f: dict) -> str:
    """One specific, plain-language question tied to the flagged sentence."""
    src = (f.get("sources") or [""])[0]
    quote = f'You wrote: "{src}". ' if src else ""
    label = field_labels().get(f["field"], f["field"])
    flags = " ".join(f.get("flags") or []).lower()
    if "employment type" in flags:
        return quote + "Was each new person a full-time employee, part-time employee, contractor, or intern, and what month did they start?"
    if "outside this reporting period" in flags:
        return quote + "Can you confirm the start date? We can only count hires that started during this quarter."
    if "has not closed" in flags:
        return quote + "Has this round closed? If so, on what date and for how much?"
    if "friends-and-family" in flags:
        return quote + "Was this money an equity investment, a loan, or a gift?"
    if "monthly" in flags or "summed" in flags:
        return quote + "What was your total revenue for the full quarter?"
    if "units" in flags:
        return quote + "What was your total revenue for the quarter, in dollars?"
    if "left blank" in flags or "no revenue figure" in flags or "ask the founder" in flags:
        return f"We're missing your answer for {label.lower()}. Could you share it for this quarter?"
    if f["field"] == "naics_code":
        return "In one sentence, what is the main product or service you sell, and who pays for it?"
    if f["field"] == "founder_race_ethnicity":
        return "Optional: how do you self-identify? You can choose more than one category, or prefer not to say."
    return quote + f"Could you clarify this for our {label.lower()} report?"


def coerce(field: str, value):
    if value in ("", None):
        return None
    if field == "founder_race_ethnicity":
        if isinstance(value, str):
            return sorted(v.strip() for v in value.split(";") if v.strip())
        return sorted(value)
    if field == "naics_code":
        return str(value).strip()
    try:
        return int(round(float(str(value).replace(",", "").replace("$", ""))))
    except ValueError as exc:
        raise ReviewError(f"{field} needs a number") from exc


def _dump(v) -> str:
    import json
    return json.dumps(v)
