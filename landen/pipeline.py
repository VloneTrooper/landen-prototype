"""The end-to-end pipeline for one reporting cycle:

ingest -> resolve entity -> extract events -> map to standards -> validate
-> route each field (auto-accept or review queue) -> store with provenance.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import PACKAGE_VERSION
from .classify import classify_demographics, classify_naics, naics_candidates
from .entity import match, normalize
from .extract_offline import OfflineExtractor
from .ingest import read_responses
from .models import FieldResult, Response
from .rules import build_fields
from .standards import naics_by_code, quarter_months, rulebook, standards_version, threshold
from .store import Store


def get_extractor(mode: str = "offline"):
    if mode == "offline":
        return OfflineExtractor()
    from .extract_llm import LLMExtractor
    return LLMExtractor(provider=mode)


def _audit_pick(cycle_id: str, company_id: str, field: str) -> bool:
    """Deterministic ~5% random sample of auto-accepted fields for spot checks."""
    h = int(hashlib.sha256(f"{cycle_id}|{company_id}|{field}".encode()).hexdigest(), 16)
    return (h % 1000) < rulebook()["random_audit_rate"] * 1000


def analyze(response: Response, cycle_id: str, extractor) -> tuple[list, list[FieldResult]]:
    events = extractor.extract(response)
    fields = build_fields(events, quarter_months(cycle_id))
    naics = classify_naics(response.answer("describe"))
    choice = extractor.choose_naics(response.answer("describe"), naics_candidates(response.answer("describe"), top=8))
    if choice and choice.get("code") in naics_by_code():
        if choice["code"] != naics.value:
            naics.notes.append(f"Model chose {choice['code']} over keyword match {naics.value}")
        naics.value = choice["code"]
        naics.confidence = float(choice.get("confidence", naics.confidence))
        if naics.confidence >= threshold("naics_code"):
            naics.flags = [f for f in naics.flags if not f.startswith("Ambiguous")]
    fields += [naics, classify_demographics(response.answer("demographics"))]
    return events, fields


def run_cycle(store: Store, cycle_id: str, source: str | Path | bytes, mode: str = "offline",
              source_name: str | None = None, actor: str = "pipeline") -> dict:
    extractor = get_extractor(mode)
    responses = read_responses(source)
    if store.one("SELECT id FROM cycles WHERE id=?", (cycle_id,)):
        store.delete_cycle(cycle_id)
    store.db.execute("INSERT INTO cycles (id, source_file, extractor, standards_version, package_version, created_at) "
                     "VALUES (?,?,?,?,?,datetime('now'))",
                     (cycle_id, source_name or (str(source) if not isinstance(source, bytes) else "upload"),
                      extractor.name, standards_version(), PACKAGE_VERSION))
    summary = {"cycle": cycle_id, "responses": 0, "auto_accepted": 0, "needs_review": 0, "new_companies": 0}
    for resp in responses:
        alias = normalize(resp.company_name)
        domain = resp.email.split("@")[-1].lower() if "@" in resp.email else None
        cid, score, note, review_link = match(resp.company_name, store.roster(), resp.email, store.email_roster())
        if cid is None:
            cid = store.add_company(resp.company_name, alias, domain)
            summary["new_companies"] += 1
        else:
            store.add_alias(alias, cid)
        cur = store.db.execute("INSERT INTO responses (cycle_id, company_id, name_as_written, answers_json, entity_note) "
                               "VALUES (?,?,?,?,?)", (cycle_id, cid, resp.company_name, json.dumps(resp.answers), note))
        rid = cur.lastrowid
        events, fields = analyze(resp, cycle_id, extractor)
        for e in events:
            store.db.execute("INSERT INTO events (response_id, kind, question, source_sentence, confidence, attrs_json, flags_json) "
                             "VALUES (?,?,?,?,?,?,?)", (rid, e.kind, e.question, e.source_sentence, e.confidence,
                                                        json.dumps(e.attrs), json.dumps(e.flags)))
        for fr in fields:
            if review_link:
                fr.flags.append(note)
            auto = fr.confidence >= threshold(fr.field) and not fr.flags
            status = "auto_accepted" if auto else "needs_review"
            audit = 1 if auto and _audit_pick(cycle_id, cid, fr.field) else 0
            store.db.execute(
                "INSERT INTO fields (response_id, cycle_id, company_id, field, proposed_json, confidence, sources_json, "
                "flags_json, notes_json, status, audit_sample, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,datetime('now'))",
                (rid, cycle_id, cid, fr.field, json.dumps(fr.value), fr.confidence, json.dumps(fr.sources),
                 json.dumps(fr.flags), json.dumps(fr.notes), status, audit))
            summary[status] += 1
        summary["responses"] += 1
    store.log(actor, "run_cycle", cycle_id, detail=json.dumps(summary))
    store.commit()
    return summary
