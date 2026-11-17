"""Export the funder-ready report: one row per company, fields in the funder's
order, cumulative totals across cycles, plus the audit trail.

Export is blocked while any field still needs review: no unreviewed value
reaches a federal report."""
from __future__ import annotations

import csv
import io

from .standards import eda_fields
from .store import Store


class ExportBlocked(RuntimeError):
    pass


def final_value(f: dict):
    return f["final"] if f["status"] in ("accepted", "edited") else f["proposed"]


def open_items(store: Store, cycle_id: str) -> int:
    row = store.one("SELECT COUNT(*) AS n FROM fields WHERE cycle_id=? AND status IN ('needs_review','asked_founder')", (cycle_id,))
    return row["n"] if row else 0


def report_rows(store: Store, cycle_id: str) -> list[dict]:
    order = [f["id"] for f in eda_fields()]
    by_company: dict[str, dict] = {}
    for f in store.fields(cycle_id):
        row = by_company.setdefault(f["company_id"], {"company_id": f["company_id"], "company": f["canonical_name"]})
        v = final_value(f)
        row[f["field"]] = "; ".join(v) if isinstance(v, list) else ("Not reported" if v == [] else v)
        if f["field"] == "founder_race_ethnicity" and not v:
            row[f["field"]] = "Not reported"
    # cumulative totals: this cycle plus all earlier cycles
    earlier = [c["id"] for c in store.cycles() if c["id"] <= cycle_id]
    for cid, row in by_company.items():
        for metric in ("jobs_created", "private_capital_raised"):
            total = 0
            for cyc in earlier:
                for f in store.fields(cyc):
                    if f["company_id"] == cid and f["field"] == metric and isinstance(final_value(f), (int, float)):
                        total += final_value(f)
            row[f"cumulative_{metric}"] = total
    cols = ["company_id", "company"] + order + ["cumulative_jobs_created", "cumulative_private_capital_raised"]
    return [{c: r.get(c, "") for c in cols} for r in sorted(by_company.values(), key=lambda r: r["company"])]


def export_csv(store: Store, cycle_id: str, draft: bool = False) -> str:
    n = open_items(store, cycle_id)
    if n and not draft:
        raise ExportBlocked(f"{n} field(s) still need review or are waiting on a founder")
    rows = report_rows(store, cycle_id)
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return buf.getvalue()


def audit_csv(store: Store, cycle_id: str) -> str:
    rows = store.q("SELECT ts, actor, action, field_id, before_json AS before, after_json AS after, detail "
                   "FROM audit_log WHERE cycle_id=? ORDER BY id", (cycle_id,))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["ts", "actor", "action", "field_id", "before", "after", "detail"])
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def sign_off(store: Store, cycle_id: str, director: str) -> None:
    n = open_items(store, cycle_id)
    if n:
        raise ExportBlocked(f"Cannot sign off: {n} field(s) still open")
    store.db.execute("UPDATE cycles SET signed_off_by=?, signed_off_at=datetime('now') WHERE id=?", (director, cycle_id))
    store.log(director, "sign_off", cycle_id)
    store.commit()
