"""Reviewer console API (FastAPI) + static single-page console."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .. import review
from ..export import ExportBlocked, audit_csv, export_csv, open_items, report_rows, sign_off
from ..pipeline import run_cycle
from ..standards import eda_fields, naics_codes, rulebook, spd15, standards_version, threshold
from ..store import Store

STATIC = Path(__file__).parent / "static"
DB_PATH = os.getenv("LANDEN_DB", str(Path(__file__).resolve().parents[2] / "landen.db"))

app = FastAPI(title="Landen reviewer console", version="0.1.0")
store = Store(DB_PATH)
FLAG_WEIGHT = 0.5


def risk(f: dict) -> float:
    """Higher = review first: low confidence and more flags."""
    return (1 - f["confidence"]) + FLAG_WEIGHT * len(f.get("flags") or [])


class Reviewer(BaseModel):
    reviewer: str


class EditBody(BaseModel):
    reviewer: str
    value: str | int | float | list[str] | None
    reason_code: str
    comment: str = ""


class AskBody(BaseModel):
    reviewer: str
    question: str | None = None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"fields": eda_fields(), "naics": [{"code": c.code, "title": c.title} for c in naics_codes()],
            "spd15": list(spd15()["categories"]), "reason_codes": review.REASON_CODES,
            "standards_version": standards_version(),
            "thresholds": {f["id"]: threshold(f["id"]) for f in eda_fields()},
            "audit_rate": rulebook()["random_audit_rate"]}


@app.get("/api/cycles")
def cycles():
    return store.cycles()


@app.get("/api/cycles/{cycle_id}/queue")
def queue(cycle_id: str):
    items = store.fields(cycle_id, "needs_review") + store.fields(cycle_id, "asked_founder")
    items.sort(key=lambda f: (f["status"] == "asked_founder", -risk(f)))
    audit = [f for f in store.fields(cycle_id, "auto_accepted") if f["audit_sample"]]
    return {"needs_review": items, "audit_sample": audit, "open": open_items(store, cycle_id)}


@app.get("/api/cycles/{cycle_id}/fields")
def all_fields(cycle_id: str):
    return store.fields(cycle_id)


@app.get("/api/fields/{field_id}")
def get_field(field_id: int):
    f = store.field(field_id)
    if not f:
        raise HTTPException(404, "Not found")
    f["events"] = store.q("SELECT kind, question, source_sentence, confidence, attrs_json, flags_json FROM events WHERE response_id=?",
                          (f["response_id"],))
    f["followups"] = store.q("SELECT question, created_at, created_by FROM followups WHERE field_id=? ORDER BY id", (field_id,))
    f["draft_question"] = review.draft_question(f)
    f["threshold"] = threshold(f["field"])
    return f


def _act(fn, *args, **kw):
    try:
        return fn(store, *args, **kw)
    except review.ReviewError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/fields/{field_id}/accept")
def accept(field_id: int, body: Reviewer):
    return _act(review.accept, field_id, body.reviewer)


@app.post("/api/fields/{field_id}/edit")
def edit(field_id: int, body: EditBody):
    return _act(review.edit, field_id, body.reviewer, body.value, body.reason_code, body.comment)


@app.post("/api/fields/{field_id}/ask")
def ask(field_id: int, body: AskBody):
    return _act(review.ask_founder, field_id, body.reviewer, body.question)


@app.get("/api/cycles/{cycle_id}/report")
def report(cycle_id: str):
    return {"rows": report_rows(store, cycle_id), "open": open_items(store, cycle_id)}


@app.get("/api/cycles/{cycle_id}/export.csv")
def export(cycle_id: str, draft: bool = False):
    try:
        body = export_csv(store, cycle_id, draft=draft)
    except ExportBlocked as e:
        raise HTTPException(409, str(e)) from e
    name = f"landen_{cycle_id}{'_DRAFT' if draft else ''}.csv"
    return PlainTextResponse(body, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/cycles/{cycle_id}/audit.csv")
def audit(cycle_id: str):
    return PlainTextResponse(audit_csv(store, cycle_id), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="landen_{cycle_id}_audit.csv"'})


@app.get("/api/cycles/{cycle_id}/audit")
def audit_json(cycle_id: str):
    return store.q("SELECT ts, actor, action, field_id, before_json AS before, after_json AS after, detail "
                   "FROM audit_log WHERE cycle_id=? ORDER BY id DESC LIMIT 200", (cycle_id,))


@app.post("/api/cycles/{cycle_id}/signoff")
def signoff(cycle_id: str, body: Reviewer):
    try:
        sign_off(store, cycle_id, body.reviewer)
    except ExportBlocked as e:
        raise HTTPException(409, str(e)) from e
    return {"ok": True}


@app.post("/api/upload")
async def upload(cycle_id: str = Form(...), file: UploadFile = File(...), mode: str = Form("offline")):
    data = await file.read()
    try:
        return run_cycle(store, cycle_id.strip(), data, mode=mode, source_name=file.filename, actor="upload")
    except (ValueError, ImportError) as e:
        raise HTTPException(400, str(e)) from e


app.mount("/static", StaticFiles(directory=STATIC), name="static")
