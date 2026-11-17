# Demo data and where it comes from

Real founder surveys are private, and none belong in this repo. The prototype runs on three kinds of data.

## 1. Synthetic founder surveys (labeled)

| File | What it is |
|---|---|
| `data/demo/survey_2026Q2.csv`, `survey_2026Q3.csv` | 30 fictional startups at the fictional "Wasatch Venture Accelerator" (an EDA Build to Scale grantee), two quarters, formatted like a Google Forms export |
| `data/demo/answer_key.json` | The correct metric values for all 60 responses under `standards/rulebook.json`, plus each response's traps |
| `scripts/generate_demo_data.py` | Regenerates both files deterministically (seed 4495) |

Cohort size follows the business case: about 30 companies, which matches real grantees. Iowa State supported 29 companies on its first Build to Scale award, and Weber State's award funds mentoring for about 30 entrepreneurs.

Most responses are rendered from templates (hires, funding, and revenue described several ways). Eight are hand-written and carry the hardest cases:

- a hire dated outside the quarter, next to two "part-time contractors"
- an SBIR award and a SAFE in one sentence
- EDA-funded money next to a private bridge note
- "hired two interns… and Jake on a 1099 basis"
- a $1.2M term sheet that hasn't closed
- revenue given as MRR, month by month, or units × price
- a misspelled company name, a renamed company, skipped questions
- blank or declined demographics that must stay blank

## 2. Stress set (blind)

`data/demo/stress_test_2026Q3.csv` + `stress_test_answer_key.json`: 15 hand-written responses using wording the rules were never tuned on. They include slang and emoji, Spanish answers, "FT", "ARR $2.4M", a Series A closed in October (after Q3), founders going on payroll, seasonal ranch hands, and "Indian" (ambiguous under SPD 15, so the right move is to ask). An answer of `null` means the survey doesn't say enough and the reviewer should ask the founder.

## 3. Real public standards (the target schema)

| File | Standard | Verified against |
|---|---|---|
| `standards/eda_metrics.json` | EDA Non-Infrastructure Metrics v2.0, prototype subset | [OMB information collection, EDA metrics form](https://omb.report/icr/202607-0610-001/doc/171408200.pdf) |
| `standards/naics_2022_subset.csv` | 51 NAICS 2022 codes common among startups, with matching keywords | Codes and titles checked against [Florida DOR's NAICS list](https://floridarevenue.com/property/Documents/2025NAICScodes.pdf); standard owned by the [Census Bureau](https://www.census.gov/naics/) |
| `standards/spd15_2024.json` | OMB SPD 15 (2024): seven minimum race/ethnicity categories | [spd15revision.gov](https://spd15revision.gov/content/spd15revision/en/2024-spd15.html) |
| `standards/rulebook.json` | Our counting rules and confidence thresholds | Team assumptions; confirm with the funder |

**Full NAICS list.** The subset covers the demo. For a real pilot, download the official 2022 code file from the Census NAICS page (2-6 digit codes, .xlsx), convert it to CSV with `code,title,keywords` columns, and add keywords for the codes your cohort uses.

## Real public datasets worth adding next

These are public and could make the demo more realistic without touching anyone's private data:

- **SBIR/STTR awards** ([sbir.gov](https://www.sbir.gov/) data and API): real federal grant amounts to small businesses. Good for testing grant-vs-capital classification.
- **SEC Form D filings** (EDGAR): real private capital raised by startups, including dates. Good for testing "closed in which quarter?"
- **EDA Build to Scale past grantees** ([eda.gov](https://www.eda.gov/funding/programs/build-to-scale/past-grantees/2021-venture-challenge/Southern-Utah-University)): real program descriptions, including Utah grantees (University of Utah, Weber State, Southern Utah University).

## For the real pilot

Ask the pilot program for one past cycle: their anonymized survey export **plus** the report they actually submitted. That pair is ground truth. Load the export with `python -m landen run export.csv --cycle 2026-Q2`, compare against the submitted report, and add the reviewed results to a private golden set, not this repo.
