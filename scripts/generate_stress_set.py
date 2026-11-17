"""Write the stress-test set: 15 hand-written, deliberately messy founder
responses (typos, emoji, Spanish, abbreviations, ranges, events dated outside
the quarter). The rules were NOT tuned to this set after it was written, so
its score is the honest estimate of how the offline extractor handles
wording it has not seen.

answer value null = the survey does not contain enough to decide; the
correct action is to ask the founder.

Run:  python scripts/generate_stress_set.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from generate_demo_data import COLUMNS

OUT = Path(__file__).resolve().parent.parent / "data" / "demo"
CYCLE = "2026-Q3"

ROWS = [
    # id, name, describe, team, funding, revenue, demographics, answer, why
    ("S01", "Prairie Pixel", "Mobile app that lets farmers market vendors take card payments",
     "hired my roommate lol (full time now!!) + a designer on upwork",
     "pitch comp win! $10K from the Utah Entrepreneur Challenge", "maybe 3-4k?", "latina",
     {"jobs_created": 1, "private_capital_raised": 0, "grant_funding": 10000, "revenue": None, "naics_code": "513210", "founder_race_ethnicity": ["Hispanic or Latino"]},
     "slang, Upwork contractor, pitch-competition prize, revenue range"),
    ("S02", "Oquirrh Optics", "Lidar sensors and navigation systems for autonomous tractors",
     "We grew from 4 to 7 FTEs.", "Closed our $2M seed (Album VC led, SLC Angels participated). Also got a $750K SBIR Phase II",
     "$0", "", {"jobs_created": 3, "private_capital_raised": 2000000, "grant_funding": 750000, "revenue": 0, "naics_code": "334511", "founder_race_ethnicity": []},
     "headcount change instead of named hires"),
    ("S03", "Kodiak Kitchens", "Fast casual restaurant plus a food truck",
     "hired 2 line cooks (part time) and promoted Sam to full-time manager", "SBA 7(a) loan, $350,000",
     "Q3 sales $210,450.12", "Korean American",
     {"jobs_created": 0, "private_capital_raised": 350000, "grant_funding": 0, "revenue": 210450, "naics_code": "722513", "founder_race_ethnicity": ["Asian"]},
     "promotion is not a new job; cents in revenue"),
    ("S04", "Glacier Grid", "Battery storage optimization software for utilities",
     "No new hires but our CTO went full-time in July (was part-time before).", "Raised $300k",
     "~$1.1M (one big utility contract)", "prefer not",
     {"jobs_created": 0, "private_capital_raised": 300000, "grant_funding": 0, "revenue": 1100000, "naics_code": "513210", "founder_race_ethnicity": []},
     "'no new hires' plus a full-time conversion; unlabeled raise"),
    ("S05", "Wildflower Wellness", "Home health nursing for rural seniors",
     "Welcomed two new full time nurses 🎉 in sept", "N/A", "$45K/month", "",
     {"jobs_created": 2, "private_capital_raised": 0, "grant_funding": 0, "revenue": 135000, "naics_code": None, "founder_race_ethnicity": []},
     "emoji, monthly revenue, industry outside the NAICS subset"),
    ("S06", "Bear Lake Brewing", "Craft brewery and taproom",
     "Hired Tom. And Kate.", "Family put in 80K, plus a $20K microloan", "taproom did $62k", "white/hispanic",
     {"jobs_created": None, "private_capital_raised": 100000, "grant_funding": 0, "revenue": 62000, "naics_code": "312120", "founder_race_ethnicity": ["Hispanic or Latino", "White"]},
     "employment type missing; family money plus a loan"),
    ("S07", "Timp Robotics", "Autonomous warehouse robots",
     "Laid off 3 people :( no hires", "Bridge from existing investors ($400k convertible) — closed 9/15", "Rev: 95k (Q3)", "Asian",
     {"jobs_created": 0, "private_capital_raised": 400000, "grant_funding": 0, "revenue": 95000, "naics_code": None, "founder_race_ethnicity": ["Asian"]},
     "layoffs; industry outside subset"),
    ("S08", "Spanish Fork Foods", "Salsas y tortillas empacadas (packaged salsa and tortillas)",
     "Contratamos a 2 personas de tiempo completo en agosto.", "no", "$33,000", "Mexicano",
     {"jobs_created": 2, "private_capital_raised": 0, "grant_funding": 0, "revenue": 33000, "naics_code": "311999", "founder_race_ethnicity": ["Hispanic or Latino"]},
     "Spanish-language answers"),
    ("S09", "Lone Peak Legal Tech", "Case management software for immigration law firms",
     "Our two co-founders started drawing salaries in August (first time full-time)",
     "$125,000 from Wasatch Venture Accelerator's EDA Build to Scale fund", "Pre-rev", "Black",
     {"jobs_created": None, "private_capital_raised": 0, "grant_funding": 0, "revenue": 0, "naics_code": "513210", "founder_race_ethnicity": ["Black or African American"]},
     "founders going on payroll (program policy question); EDA money; 'pre-rev'"),
    ("S10", "Cache Valley Cattle Co", "Cattle ranch selling grass-fed beef direct to consumers",
     "seasonal hands for branding season (4 guys, ~6 weeks)", "USDA Value-Added Producer Grant: $49,800",
     "sold 120 head at about $2,100/head", "",
     {"jobs_created": 0, "private_capital_raised": 0, "grant_funding": 49800, "revenue": 252000, "naics_code": None, "founder_race_ethnicity": []},
     "seasonal temp workers; units x price with '/head'"),
    ("S11", "Moab Mapworks", "GIS mapping software for outdoor recreation",
     "Brought on Ana (FT, GIS analyst) 7/12", "we raised $650k pre-seed on SAFEs", "$12k", "Diné",
     {"jobs_created": 1, "private_capital_raised": 650000, "grant_funding": 0, "revenue": 12000, "naics_code": "513210", "founder_race_ethnicity": ["American Indian or Alaska Native"]},
     "'FT' abbreviation and numeric date"),
    ("S12", "Ogden Organics", "Organic microgreens grown in a greenhouse",
     "We hired an operations manager.", "$1,500 from mom", "8k-10k", "Pacific Islander",
     {"jobs_created": None, "private_capital_raised": 1500, "grant_funding": 0, "revenue": None, "naics_code": "111998", "founder_race_ethnicity": ["Native Hawaiian or Pacific Islander"]},
     "employment type missing; revenue range"),
    ("S13", "Provo Payments", "Payment processing API for credit unions",
     "no change", "we closed on a $5M Series A in early October", "ARR $2.4M", "Indian",
     {"jobs_created": 0, "private_capital_raised": 0, "grant_funding": 0, "revenue": 600000, "naics_code": "522320", "founder_race_ethnicity": None},
     "round closed after the quarter; ARR not quarterly revenue; 'Indian' is ambiguous under SPD 15"),
    ("S14", "Sugarhouse Studio", "Brand design and advertising agency",
     "1 FT designer, 1 PT copywriter (both start Oct 1)", "Our first angel check: 25K", "18,500", "white",
     {"jobs_created": 0, "private_capital_raised": 25000, "grant_funding": 0, "revenue": 18500, "naics_code": "541810", "founder_race_ethnicity": ["White"]},
     "hires start after the quarter; revenue without a $ sign"),
    ("S15", "Dixie Drone Works", "Drone crop-spraying services for alfalfa growers",
     "Added a full-time pilot and a full time mechanic in August", "Utah Science Tech & Research (USTAR) grant $100K",
     "$27k from crop-spraying contracts", "Black",
     {"jobs_created": 2, "private_capital_raised": 0, "grant_funding": 100000, "revenue": 27000, "naics_code": "115112", "founder_race_ethnicity": ["Black or African American"]},
     "two hires in one clause pair; state grant"),
]


def main() -> None:
    rows, key = [], {"cycle": CYCLE, "note": "Hand-written stress set; null = cannot be determined, ask the founder.", "responses": []}
    for i, (sid, name, desc, team, fund, rev, demo, ans, why) in enumerate(ROWS):
        rows.append({COLUMNS[0]: f"2026-10-05 10:{i:02d}:00", COLUMNS[1]: f"founder@{name.lower().replace(' ', '')}.example",
                     COLUMNS[2]: name, COLUMNS[3]: desc, COLUMNS[4]: team, COLUMNS[5]: fund, COLUMNS[6]: rev,
                     COLUMNS[7]: demo, COLUMNS[8]: ""})
        key["responses"].append({"cycle": CYCLE, "company_id": sid, "company_name_as_written": name, "answer": ans, "why_hard": why})
    with (OUT / "stress_test_2026Q3.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    (OUT / "stress_test_answer_key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote data/demo/stress_test_2026Q3.csv ({len(rows)} responses) and stress_test_answer_key.json")


if __name__ == "__main__":
    main()
