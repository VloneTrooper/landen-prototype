"""Rules engine: turn extracted events into reportable fields.

Funder definitions live here and in standards/rulebook.json, not in the
extractors. The defaults are conservative: anything ambiguous is counted as
zero and flagged for a person, never counted by default.
"""
from __future__ import annotations

from .models import Event, FieldResult
from .standards import rulebook

MONTH_NAMES = ["", "January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


def _min_conf(events: list[Event], default: float) -> float:
    return min((e.confidence for e in events), default=default)


def jobs_field(events: list[Event], period_months: list[int]) -> FieldResult:
    rb = rulebook()["jobs"]
    team = [e for e in events if e.question == "team"]
    hires = [e for e in team if e.kind == "hire"]
    departs = [e for e in team if e.kind == "depart"]
    flags = [f for e in team for f in e.flags]
    notes: list[str] = []
    jobs = 0
    for h in hires:
        etype, n, month = h.attrs.get("employment_type"), int(h.attrs.get("count") or 1), h.attrs.get("month")
        if etype in rb["counts_as_job"]:
            if period_months and month and month not in period_months:
                flags.append(f"Hire dated {MONTH_NAMES[month]} falls outside this reporting period; not counted")
                continue
            jobs += n
        elif etype in rb["reported_but_not_counted"]:
            notes.append(f"{n} part-time hire(s) noted, not counted as jobs created")
        elif etype in ("contractor", "intern", "volunteer"):
            notes.append(f"{n} {etype}(s) excluded from jobs created")
    if departs:
        notes.append(f"{sum(int(d.attrs.get('count') or 1) for d in departs)} departure(s) reported; check jobs-retained reporting")
    sources = sorted({e.source_sentence for e in team if e.source_sentence})
    return FieldResult("jobs_created", jobs, _min_conf(team, 0.4), sources, flags, notes)


def capital_fields(events: list[Event], period_months: list[int] | None = None) -> tuple[FieldResult, FieldResult]:
    rb = rulebook()["capital"]
    fund = [e for e in events if e.question == "funding"]
    deals = [e for e in fund if e.kind == "fund"]
    for e in deals:
        m = e.attrs.get("month")
        if period_months and m and m not in period_months and e.attrs.get("funding_type") != "not_closed":
            e.flags.append(f"{e.attrs.get('raw')} dated {MONTH_NAMES[m]}, outside this reporting period; excluded")
            e.attrs["funding_type"] = "outside_period"
    private = [e for e in deals if e.attrs.get("funding_type") in rb["private"]]
    grants = [e for e in deals if e.attrs.get("funding_type") in rb["grant"]]
    excluded = [e for e in deals if e.attrs.get("funding_type") in rb["excluded"] + ["outside_period"]]
    unclear = [e for e in deals if e.attrs.get("funding_type") == "unclear"]
    base_flags = [f for e in fund if e.kind == "none_reported" for f in e.flags]

    p_notes = [f"EDA-funded {e.attrs.get('raw')} excluded per metric definition" for e in excluded
               if e.attrs.get("funding_type") == "eda_grant"]
    p_notes += [f"{e.attrs.get('raw')} grant reported under grant funding, not private capital" for e in grants]
    p_flags = base_flags + [f for e in private + excluded + unclear for f in e.flags]
    p_events = private + excluded + unclear or fund
    p = FieldResult("private_capital_raised", sum(int(e.attrs["amount"]) for e in private),
                    _min_conf(p_events, 0.4), sorted({e.source_sentence for e in p_events if e.source_sentence}), p_flags, p_notes)

    g_flags = base_flags + [f for e in grants + unclear for f in e.flags]
    g_events = grants + unclear or fund
    g = FieldResult("grant_funding", sum(int(e.attrs["amount"]) for e in grants),
                    _min_conf(g_events, 0.4), sorted({e.source_sentence for e in g_events if e.source_sentence}), g_flags,
                    [f"EDA-funded {e.attrs.get('raw')} excluded" for e in excluded if e.attrs.get("funding_type") == "eda_grant"])
    return p, g


def revenue_field(events: list[Event]) -> FieldResult:
    rev = [e for e in events if e.question == "revenue" and e.kind == "revenue"]
    if not rev:
        return FieldResult("revenue", None, 0.3, [], ["No revenue information extracted"])
    e = rev[0]
    return FieldResult("revenue", e.attrs.get("amount"), e.confidence,
                       [e.source_sentence] if e.source_sentence else [], list(e.flags),
                       [f"Basis: {e.attrs.get('basis')}"])


def build_fields(events: list[Event], period_months: list[int]) -> list[FieldResult]:
    p, g = capital_fields(events, period_months)
    return [jobs_field(events, period_months), p, g, revenue_field(events)]
