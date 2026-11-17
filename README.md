# Landen prototype

**Make startup data government-legible.** Landen reads founders' free-text quarterly survey answers and turns them into the metrics federally funded incubators have to report (EDA Build to Scale, SBA Growth Accelerator Fund). Every value comes with the sentence it came from, a confidence score, and a human reviewer who signs off before anything leaves the building.

Built by the IS 4495 (Business Strategy and AI, University of Utah, Fall 2026) consulting team for our client Landen. This prototype implements the design in our AI Business Case (Project One) and Design & Architecture plan (Homework Three).

> **Prototype status.** All demo companies and numbers are invented. The counting rules in `standards/rulebook.json` are our team's interpretation and must be confirmed with a real program and its funder before any real report is filed.

## Quickstart (5 minutes)

Requires Python 3.10+.

```bash
git clone https://github.com/VloneTrooper/landen-prototype.git
cd landen-prototype
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m landen demo      # load two demo quarters (60 founder surveys)
python -m landen serve     # open http://localhost:8000
```

Then, in the console:
1. Type your name in **Reviewer**.
2. Work the **Review queue**. Each item shows the proposed value, the founder's sentence, and why it was flagged. **Accept**, **Edit value** (a reason is required), or **Ask founder** (Landen drafts a specific question).
3. Open **Report & sign-off**. Export stays blocked until every flagged value is settled. Then download the funder CSV and the audit trail, and sign off.

## What it does

```
founder survey CSV ─► ingest ─► resolve company ─► extract facts ─► map to federal standards ─► validate ─► route
                                (GrainTech =         (offline rules    (EDA metrics, NAICS 2022,    (rulebook)   ├─ auto-accept (high confidence, no flags)
                                 Grain Tech LLC)      or an LLM)        SPD 15)                                  └─ review queue ─► reviewer ─► sign-off ─► export
```

| Stage | File | Notes |
|---|---|---|
| Ingest | `landen/ingest.py` | Google Forms / Qualtrics / Microsoft Forms CSV; columns matched by keyword |
| Entity resolution | `landen/entity.py` | Name normalization + fuzzy match + email domain (design doc: Splink later) |
| Extraction | `landen/extract_offline.py`, `landen/extract_llm.py` | Both emit the same `Event`s: hires, departures, funding, revenue |
| Standards mapping | `landen/rules.py`, `landen/classify.py` | Funder definitions live here, not in the extractors |
| Routing + storage | `landen/pipeline.py`, `landen/store.py` | SQLite; every value keeps sources, flags, version, reviewer |
| Review | `landen/review.py`, `landen/web/` | FastAPI + a no-build vanilla JS console |
| Export | `landen/export.py` | Funder field order, cumulative totals, blocked until reviewed |
| Evaluation | `landen/evaluate.py` | Scores against the answer key using the Project One go/no-go targets |

### Two extractors
- **Offline rules** (default) run with no API key, so the demo works anywhere.
- **LLM** is the production path. Install `pip install -r requirements-llm.txt`, set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`, then use `--mode anthropic` or `--mode openai` (or pick it on the console's **Load a cycle** tab). The model only extracts facts and quotes its source. A quote that doesn't appear in the founder's answer is flagged automatically. Demographics are **never** sent to the model.

> The LLM path is written and unit-tested against a mocked response, but it has **not** been run against a live API yet. Running `python -m landen eval --mode anthropic` with a key is the first job for whoever has API credits (see open issues).

## Results so far

`python -m landen eval` scores two labeled sets (full output in [`docs/EVALUATION.md`](docs/EVALUATION.md)):

| Go/no-go target (Project One) | Demo set, offline | Stress set, offline |
|---|---|---|
| Fields auto-filled ≥ 60% | 88% ✅ | 66% ✅ |
| Auto-accepted accuracy ≥ 98% | 100% ✅ | 86% ❌ |
| Wrong values that skipped review = 0 | 0 ✅ | 8 ❌ |

**Read this honestly.** The demo set is template-generated, and the same team wrote the templates and the rules, so 100% there only proves the plumbing works. The **stress set** is 15 hand-written, messy responses: slang, Spanish, "FT", ARR, a round that closed after the quarter. It was scored blind, without tuning the rules to it. That makes it our honest baseline: offline rules break on unfamiliar wording, which is why the design calls for an LLM extractor **and** mandatory review. Benchmarking the LLM extractor on the same stress set is the next step.

## Demo data

See [`docs/DATA.md`](docs/DATA.md). In short:
- `data/demo/survey_2026Q2.csv`, `survey_2026Q3.csv`: 30 fictional startups at a fictional EDA-funded accelerator, two quarters, with built-in traps (contractors called "hires", SBIR mixed with angel money, term sheets, MRR, renamed companies, blank demographics). Regenerate with `python scripts/generate_demo_data.py`.
- `data/demo/stress_test_2026Q3.csv`: the 15 hand-written blind cases.
- `data/demo/*answer_key.json`: the correct answers under our rulebook.
- `standards/`: the target schema, verified against public sources (EDA metrics, NAICS 2022, SPD 15 2024).

## Commands

```bash
python -m landen demo                         # reset landen.db and load both demo quarters
python -m landen serve [--port 8000]          # reviewer console
python -m landen run FILE.csv --cycle 2026-Q4 [--mode offline|anthropic|openai]
python -m landen eval [--set demo|stress|all] [--mode ...] [--json]
python -m landen export --cycle 2026-Q3 [--draft] [--out report.csv]
pytest                                        # 20 tests
```

## Working on this repo

We work in branches and pull requests. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for setup, workflow, and who owns which part.

## Course context

- Project One: AI Business Case (government-legibility focus, Mendelow matrix)
- Homework Three: Design & Architecture (lifecycle, infrastructure, deployment, pitfalls, wireframe)
- Project Two / final presentation: this prototype and its evaluation
