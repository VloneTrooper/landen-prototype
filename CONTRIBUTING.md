# Contributing

This repo is shared by the IS 4495 Landen team. You don't need to be a programmer to contribute: rulebook changes, demo data, docs, and presentation material all count.

## One-time setup

1. Accept the collaborator invite (GitHub emails it to you, or check github.com/notifications).
2. Clone and install:
   ```bash
   git clone https://github.com/VloneTrooper/landen-prototype.git
   cd landen-prototype
   python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt -r requirements-dev.txt
   pytest                                              # should print "20 passed"
   ```
3. Prefer not to use the command line? Install [GitHub Desktop](https://desktop.github.com/), or edit files directly on github.com (pencil icon → "Create a new branch" → "Propose changes").

## Workflow

1. **Pick or open an issue** so two people aren't doing the same thing. Assign it to yourself.
2. **Branch** from `main`: `git checkout -b yourname/short-description`
3. **Commit** small, clear steps: `git commit -m "Count SBA 7(a) loans as private capital"`
4. **Run the checks** before pushing:
   ```bash
   pytest
   python -m landen eval        # paste the go/no-go lines into your PR if numbers changed
   ```
5. **Open a pull request** into `main`. One teammate reviews it before merging.

Never commit API keys. Put them in your shell environment (`export ANTHROPIC_API_KEY=...`) or a `.env` file. `.env` is already in `.gitignore`.

## Ground rules for this project

- **Funder definitions live in `standards/rulebook.json` and `landen/rules.py`**, not in the extractors. If you change what counts as a job or as private capital, say so in the PR and update the answer keys.
- **Don't tune the rules to the stress set.** `data/demo/stress_test_2026Q3.csv` is our blind test. To improve on a stress case, add a *new* similar case to the demo generator, fix it there, and report the stress score as-is. Add new blind cases in a separate PR from rule changes, ideally written by someone who didn't touch the rules.
- **Demographics are never inferred** and never sent to an LLM. Any change near `classify_demographics` needs a second reviewer.
- **No real founder data in this repo.** Pilot data stays in the program's systems.

## Who owns what (edit as we split the work)

| Area | Files | Owner |
|---|---|---|
| Extraction rules | `landen/extract_offline.py`, `landen/rules.py`, `standards/rulebook.json` | _TBD_ |
| LLM extractor + benchmarking | `landen/extract_llm.py`, `docs/EVALUATION.md` | _TBD_ |
| Reviewer console (UI) | `landen/web/` | _TBD_ |
| Demo data and answer keys | `scripts/`, `data/demo/` | _TBD_ |
| Report, slides, demo script | `docs/` | _TBD_ |

## Good first issues

- Run the LLM extractor on the stress set and record results in `docs/EVALUATION.md`.
- Add five new blind stress cases (written by someone who hasn't read `extract_offline.py`).
- Load the full NAICS 2022 code list (`docs/DATA.md` explains where to get it).
- Add a founder-facing follow-up form (today, "Ask founder" only logs the question).
- Swap rapidfuzz for Splink once responses carry more columns.
