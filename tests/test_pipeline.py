"""End-to-end tests: pipeline, entity resolution, review, export gate, API."""
import json
from pathlib import Path

import pytest

from landen import review
from landen.evaluate import evaluate
from landen.export import ExportBlocked, export_csv, sign_off
from landen.extract_llm import LLMExtractor
from landen.models import Response
from landen.pipeline import run_cycle
from landen.store import Store

DEMO = Path(__file__).resolve().parent.parent / "data" / "demo"


@pytest.fixture
def store():
    s = Store(":memory:")
    run_cycle(s, "2026-Q2", DEMO / "survey_2026Q2.csv")
    run_cycle(s, "2026-Q3", DEMO / "survey_2026Q3.csv")
    return s


def test_renamed_companies_link_to_one_entity(store):
    assert store.one("SELECT COUNT(*) AS n FROM companies")["n"] == 30
    names = {r["name_as_written"] for r in store.q(
        "SELECT r.name_as_written FROM responses r JOIN companies c ON c.id=r.company_id WHERE c.canonical_name='GrainTech'")}
    assert names == {"GrainTech", "Grain Tech LLC"}


def test_export_blocked_until_reviewed_then_signed(store):
    with pytest.raises(ExportBlocked):
        export_csv(store, "2026-Q3")
    for f in store.fields("2026-Q3", "needs_review"):
        review.accept(store, f["id"], "Tester")
    csv_text = export_csv(store, "2026-Q3")
    assert "Grain Tech" not in csv_text and "GrainTech" in csv_text  # canonical name used
    sign_off(store, "2026-Q3", "Director")
    f = store.fields("2026-Q3")[0]
    with pytest.raises(review.ReviewError):
        review.accept(store, f["id"], "Tester")


def test_edit_requires_reason_and_is_audited(store):
    f = store.fields("2026-Q3", "needs_review")[0]
    with pytest.raises(review.ReviewError):
        review.edit(store, f["id"], "Tester", 3, "because")
    review.edit(store, f["id"], "Tester", "3", "wrong_number", "checked with founder")
    log = store.q("SELECT * FROM audit_log WHERE field_id=?", (f["id"],))
    assert log and log[-1]["action"] == "edit"


def test_ask_founder_drafts_specific_question(store):
    f = next(x for x in store.fields("2026-Q3", "needs_review") if x["field"] == "jobs_created" and x["name_as_written"] == "Wasatch Watage")
    out = review.ask_founder(store, f["id"], "Tester")
    assert "full-time" in out["question"]
    assert out["status"] == "asked_founder"


def test_demo_set_meets_targets():
    r = evaluate("demo")
    assert r["auto_fill_rate"] >= 0.6
    assert r["wrong_values_auto_accepted"] == 0


def test_llm_events_are_mapped_and_quotes_verified():
    resp = Response("Sol Robotics", {"team": "No changes.", "funding": "NSF SBIR came through ($275,000) and angels added 150k on the SAFE.",
                                     "revenue": "MRR is $5k."})
    data = {"events": [
        {"kind": "fund", "question": "funding", "source_sentence": "NSF SBIR came through ($275,000)", "funding_type": "federal_grant",
         "amount": 275000, "confidence": 0.95, "needs_clarification": False},
        {"kind": "fund", "question": "funding", "source_sentence": "angels wired us 150k", "funding_type": "convertible",
         "amount": 150000, "confidence": 0.95, "needs_clarification": False},
        {"kind": "revenue", "question": "revenue", "source_sentence": "MRR is $5k.", "revenue_basis": "monthly_recurring",
         "amount": 5000, "confidence": 0.9, "needs_clarification": False},
        {"kind": "none_reported", "question": "team", "source_sentence": "No changes.", "confidence": 0.95, "needs_clarification": False},
    ]}
    events = LLMExtractor.to_events(data, resp)
    fake = [e for e in events if e.attrs.get("amount") == 150000][0]
    assert fake.confidence <= 0.3 and any("not found" in f for f in fake.flags)  # hallucinated quote caught
    rev = [e for e in events if e.kind == "revenue"][0]
    assert rev.attrs["amount"] == 15000


def test_api_smoke(tmp_path, monkeypatch):
    monkeypatch.setenv("LANDEN_DB", str(tmp_path / "api.db"))
    import importlib

    import landen.web.app as appmod
    importlib.reload(appmod)
    from fastapi.testclient import TestClient
    c = TestClient(appmod.app)
    with open(DEMO / "survey_2026Q2.csv", "rb") as fh:
        r = c.post("/api/upload", data={"cycle_id": "2026-Q2", "mode": "offline"}, files={"file": ("q2.csv", fh, "text/csv")})
    assert r.status_code == 200, r.text
    q = c.get("/api/cycles/2026-Q2/queue").json()
    assert q["needs_review"]
    fid = q["needs_review"][0]["id"]
    assert c.get(f"/api/fields/{fid}").json()["draft_question"]
    assert c.post(f"/api/fields/{fid}/accept", json={"reviewer": "T"}).status_code == 200
    assert c.get("/api/cycles/2026-Q2/export.csv").status_code == 409
    assert c.get("/api/cycles/2026-Q2/export.csv?draft=true").status_code == 200
    assert json.loads(c.get("/api/meta").text)["fields"]
