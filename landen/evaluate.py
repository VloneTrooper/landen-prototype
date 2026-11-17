"""Score the pipeline against a labeled answer key (the golden set).

Reports the Project One go/no-go metrics:
  - auto-fill rate (share of fields accepted without review)  target >= 60%
  - accuracy of auto-accepted fields                          target >= 98%
  - wrong values that slipped past review routing             target 0
plus per-field accuracy and a calibration table.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .pipeline import run_cycle
from .standards import eda_fields
from .store import Store

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "data" / "demo"
SETS = {
    "demo": [("2026-Q2", DEMO / "survey_2026Q2.csv"), ("2026-Q3", DEMO / "survey_2026Q3.csv")],
    "stress": [("2026-Q3", DEMO / "stress_test_2026Q3.csv")],
}
KEYS = {"demo": DEMO / "answer_key.json", "stress": DEMO / "stress_test_answer_key.json"}


def _norm(v):
    return sorted(v) if isinstance(v, list) else v


def evaluate(set_name: str = "demo", mode: str = "offline") -> dict:
    key = json.loads(KEYS[set_name].read_text(encoding="utf-8"))["responses"]
    truth = {(r["cycle"], r["company_name_as_written"]): r["answer"] for r in key}
    store = Store(":memory:")
    for cycle, path in SETS[set_name]:
        run_cycle(store, cycle, path, mode=mode, source_name=path.name)

    per_field = defaultdict(lambda: {"n": 0, "correct": 0, "auto": 0, "auto_correct": 0})
    buckets = defaultdict(lambda: {"n": 0, "correct": 0})
    misses = []
    for cycle, _ in SETS[set_name]:
        for f in store.fields(cycle):
            exp = truth[(cycle, f["name_as_written"])][f["field"]]
            correct = _norm(f["proposed"]) == _norm(exp)
            auto = f["status"] == "auto_accepted"
            s = per_field[f["field"]]
            s["n"] += 1
            s["correct"] += correct
            s["auto"] += auto
            s["auto_correct"] += auto and correct
            b = min(int(f["confidence"] * 10), 9) / 10
            buckets[b]["n"] += 1
            buckets[b]["correct"] += correct
            if not correct:
                misses.append({"cycle": cycle, "company": f["name_as_written"], "field": f["field"],
                               "proposed": f["proposed"], "expected": exp, "confidence": round(f["confidence"], 2),
                               "routed_to_review": not auto, "flags": f["flags"]})
    tot = {k: sum(s[k] for s in per_field.values()) for k in ("n", "correct", "auto", "auto_correct")}
    return {
        "set": set_name, "mode": mode,
        "fields_scored": tot["n"],
        "raw_accuracy": tot["correct"] / tot["n"],
        "auto_fill_rate": tot["auto"] / tot["n"],
        "auto_accepted_accuracy": (tot["auto_correct"] / tot["auto"]) if tot["auto"] else None,
        "wrong_values_auto_accepted": tot["auto"] - tot["auto_correct"],
        "wrong_values_routed_to_review": sum(1 for m in misses if m["routed_to_review"]),
        "per_field": {f["id"]: per_field[f["id"]] for f in eda_fields() if f["id"] in per_field},
        "calibration": {f"{b:.1f}-{b + 0.1:.1f}": v for b, v in sorted(buckets.items())},
        "misses": misses,
    }


def go_no_go(r: dict) -> list[tuple[str, str, str, bool]]:
    rows = [("Fields auto-filled at high confidence", ">= 60%", f"{r['auto_fill_rate']:.0%}", r["auto_fill_rate"] >= 0.60)]
    aa = r["auto_accepted_accuracy"]
    rows.append(("Accuracy of auto-accepted fields", ">= 98%", "n/a" if aa is None else f"{aa:.1%}", aa is not None and aa >= 0.98))
    rows.append(("Wrong values that skipped review", "0", str(r["wrong_values_auto_accepted"]), r["wrong_values_auto_accepted"] == 0))
    return rows


def render(r: dict) -> str:
    out = [f"\n=== Landen evaluation: {r['set']} set, {r['mode']} extractor ===",
           f"Fields scored: {r['fields_scored']}   raw accuracy before review: {r['raw_accuracy']:.1%}",
           "", "Go/no-go (Project One targets)"]
    for name, target, actual, ok in go_no_go(r):
        out.append(f"  [{'PASS' if ok else 'FAIL'}] {name:<40} target {target:<6} actual {actual}")
    out += ["", f"  {'field':<24}{'accuracy':>10}{'auto-filled':>13}{'auto acc.':>11}"]
    for fid, s in r["per_field"].items():
        aa = f"{s['auto_correct'] / s['auto']:.0%}" if s["auto"] else "-"
        out.append(f"  {fid:<24}{s['correct'] / s['n']:>10.0%}{s['auto'] / s['n']:>13.0%}{aa:>11}")
    out += ["", "  Calibration (confidence band -> share correct)"]
    for band, v in r["calibration"].items():
        out.append(f"    {band}: {v['correct']}/{v['n']} correct")
    if r["misses"]:
        out += ["", f"  Wrong proposals ({len(r['misses'])}); 'routed' means a reviewer sees it before export"]
        for m in r["misses"]:
            tag = "routed " if m["routed_to_review"] else "MISSED "
            out.append(f"    {tag} {m['company']:<22} {m['field']:<22} proposed {m['proposed']!s:<12} expected {m['expected']!s}")
    return "\n".join(out)
