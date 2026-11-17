"""Command line: python -m landen <command>

  demo                 Load the two demo quarters into landen.db (resets it)
  serve [--port 8000]  Start the reviewer console at http://localhost:8000
  run CSV --cycle ID   Run the pipeline on a survey export
  eval [--set demo|stress|all] [--mode offline|anthropic|openai]
                       Score the pipeline against the answer key
  export --cycle ID    Write the funder CSV (add --draft to include unreviewed values)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = os.getenv("LANDEN_DB", str(ROOT / "landen.db"))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="landen", description="Landen prototype")
    p.add_argument("--db", default=DEFAULT_DB)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--mode", default="offline")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--host", default="127.0.0.1")
    r = sub.add_parser("run")
    r.add_argument("csv")
    r.add_argument("--cycle", required=True)
    r.add_argument("--mode", default="offline")
    e = sub.add_parser("eval")
    e.add_argument("--set", default="all", choices=["demo", "stress", "all"])
    e.add_argument("--mode", default="offline")
    e.add_argument("--json", action="store_true")
    x = sub.add_parser("export")
    x.add_argument("--cycle", required=True)
    x.add_argument("--draft", action="store_true")
    x.add_argument("--out")
    a = p.parse_args(argv)

    if a.cmd == "serve":
        import uvicorn
        os.environ["LANDEN_DB"] = a.db
        print(f"Landen reviewer console: http://{a.host}:{a.port}  (database {a.db})")
        uvicorn.run("landen.web.app:app", host=a.host, port=a.port)
        return 0

    if a.cmd == "eval":
        from .evaluate import evaluate, render
        sets = ["demo", "stress"] if a.set == "all" else [a.set]
        results = [evaluate(s, a.mode) for s in sets]
        print(json.dumps(results, indent=2, default=str) if a.json else "\n".join(render(r) for r in results))
        return 0

    from .pipeline import run_cycle
    from .store import Store

    if a.cmd == "demo":
        if Path(a.db).exists():
            Path(a.db).unlink()
        store = Store(a.db)
        for cycle in ("2026-Q2", "2026-Q3"):
            path = ROOT / "data" / "demo" / f"survey_{cycle.replace('-', '')}.csv"
            print(json.dumps(run_cycle(store, cycle, path, mode=a.mode, source_name=path.name)))
        print(f"\nDemo loaded into {a.db}. Next: python -m landen serve")
        return 0

    store = Store(a.db)
    if a.cmd == "run":
        print(json.dumps(run_cycle(store, a.cycle, a.csv, mode=a.mode, source_name=Path(a.csv).name), indent=2))
        return 0
    if a.cmd == "export":
        from .export import ExportBlocked, export_csv
        try:
            body = export_csv(store, a.cycle, draft=a.draft)
        except ExportBlocked as exc:
            print(f"Export blocked: {exc}. Review them in the console, or pass --draft.", file=sys.stderr)
            return 2
        if a.out:
            Path(a.out).write_text(body, encoding="utf-8")
            print(f"wrote {a.out}")
        else:
            print(body)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
