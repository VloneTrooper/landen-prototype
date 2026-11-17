"""SQLite storage: companies, cycles, responses, extracted events, field values,
and an append-only audit log. Every field value keeps its source sentences,
the standards version that produced it, and who reviewed it."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (id TEXT PRIMARY KEY, canonical_name TEXT NOT NULL, email_domain TEXT);
CREATE TABLE IF NOT EXISTS aliases (alias TEXT PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id));
CREATE TABLE IF NOT EXISTS cycles (
  id TEXT PRIMARY KEY, source_file TEXT, extractor TEXT, standards_version TEXT, package_version TEXT,
  created_at TEXT, signed_off_by TEXT, signed_off_at TEXT);
CREATE TABLE IF NOT EXISTS responses (
  id INTEGER PRIMARY KEY AUTOINCREMENT, cycle_id TEXT, company_id TEXT, name_as_written TEXT,
  answers_json TEXT, entity_note TEXT);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, response_id INTEGER, kind TEXT, question TEXT,
  source_sentence TEXT, confidence REAL, attrs_json TEXT, flags_json TEXT);
CREATE TABLE IF NOT EXISTS fields (
  id INTEGER PRIMARY KEY AUTOINCREMENT, response_id INTEGER, cycle_id TEXT, company_id TEXT, field TEXT,
  proposed_json TEXT, confidence REAL, sources_json TEXT, flags_json TEXT, notes_json TEXT,
  status TEXT, audit_sample INTEGER DEFAULT 0, final_json TEXT, reviewer TEXT, reason_code TEXT,
  comment TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS followups (
  id INTEGER PRIMARY KEY AUTOINCREMENT, field_id INTEGER, question TEXT, created_at TEXT, created_by TEXT);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, actor TEXT, action TEXT, cycle_id TEXT, field_id INTEGER,
  before_json TEXT, after_json TEXT, detail TEXT);
"""

STATUSES = ("auto_accepted", "needs_review", "accepted", "edited", "asked_founder")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # ---------------------------------------------------------- helpers
    def q(self, sql: str, args: tuple = ()) -> list[dict]:
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple = ()) -> dict | None:
        r = self.db.execute(sql, args).fetchone()
        return dict(r) if r else None

    def log(self, actor: str, action: str, cycle_id: str | None = None, field_id: int | None = None,
            before: Any = None, after: Any = None, detail: str = "") -> None:
        self.db.execute("INSERT INTO audit_log (ts, actor, action, cycle_id, field_id, before_json, after_json, detail) "
                        "VALUES (?,?,?,?,?,?,?,?)", (now(), actor, action, cycle_id, field_id,
                                                     json.dumps(before), json.dumps(after), detail))

    # ---------------------------------------------------------- companies
    def roster(self) -> dict[str, str]:
        return {r["alias"]: r["company_id"] for r in self.q("SELECT alias, company_id FROM aliases")}

    def email_roster(self) -> dict[str, str]:
        return {r["email_domain"]: r["id"] for r in self.q("SELECT id, email_domain FROM companies WHERE email_domain IS NOT NULL")}

    def add_company(self, name: str, alias: str, email_domain: str | None) -> str:
        n = (self.one("SELECT COUNT(*) AS n FROM companies") or {"n": 0})["n"] + 1
        cid = f"CO{n:03d}"
        self.db.execute("INSERT INTO companies (id, canonical_name, email_domain) VALUES (?,?,?)", (cid, name, email_domain))
        self.add_alias(alias, cid)
        return cid

    def add_alias(self, alias: str, company_id: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO aliases (alias, company_id) VALUES (?,?)", (alias, company_id))

    # ---------------------------------------------------------- cycles
    def cycles(self) -> list[dict]:
        rows = self.q("SELECT * FROM cycles ORDER BY id")
        for r in rows:
            counts = self.q("SELECT status, COUNT(*) AS n FROM fields WHERE cycle_id=? GROUP BY status", (r["id"],))
            r["counts"] = {c["status"]: c["n"] for c in counts}
            r["companies"] = (self.one("SELECT COUNT(*) AS n FROM responses WHERE cycle_id=?", (r["id"],)) or {"n": 0})["n"]
        return rows

    def delete_cycle(self, cycle_id: str) -> None:
        ids = [r["id"] for r in self.q("SELECT id FROM responses WHERE cycle_id=?", (cycle_id,))]
        for rid in ids:
            self.db.execute("DELETE FROM events WHERE response_id=?", (rid,))
        self.db.execute("DELETE FROM fields WHERE cycle_id=?", (cycle_id,))
        self.db.execute("DELETE FROM responses WHERE cycle_id=?", (cycle_id,))
        self.db.execute("DELETE FROM cycles WHERE id=?", (cycle_id,))

    # ---------------------------------------------------------- fields
    def field(self, field_id: int) -> dict | None:
        f = self.one("SELECT f.*, c.canonical_name, r.name_as_written, r.answers_json, r.entity_note "
                     "FROM fields f JOIN companies c ON c.id=f.company_id JOIN responses r ON r.id=f.response_id "
                     "WHERE f.id=?", (field_id,))
        return decode(f) if f else None

    def fields(self, cycle_id: str, status: str | None = None) -> list[dict]:
        sql = ("SELECT f.*, c.canonical_name, r.name_as_written, r.entity_note FROM fields f "
               "JOIN companies c ON c.id=f.company_id JOIN responses r ON r.id=f.response_id WHERE f.cycle_id=?")
        args: tuple = (cycle_id,)
        if status:
            sql += " AND f.status=?"
            args += (status,)
        return [decode(r) for r in self.q(sql + " ORDER BY c.canonical_name, f.id", args)]

    def update_field(self, field_id: int, **cols: Any) -> None:
        cols["updated_at"] = now()
        sets = ", ".join(f"{k}=?" for k in cols)
        self.db.execute(f"UPDATE fields SET {sets} WHERE id=?", (*cols.values(), field_id))

    def commit(self) -> None:
        self.db.commit()


def decode(row: dict) -> dict:
    out = dict(row)
    for k in list(out):
        if k.endswith("_json"):
            out[k[:-5]] = json.loads(out.pop(k)) if out[k] is not None else None
    return out
