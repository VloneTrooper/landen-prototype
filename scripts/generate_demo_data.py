"""Generate Landen demo data: two quarters of founder surveys for a fictional
EDA Build to Scale accelerator, plus an answer key for evaluation.

Every company, founder, and number here is invented. The surveys look like a
Google Forms export, and the free text is written to contain the traps real
program staff deal with: contractors and interns described as "hires", SBIR
awards mixed with angel money, term sheets that have not closed, monthly
revenue, renamed companies, and blank or declined demographics.

Run:  python scripts/generate_demo_data.py
Writes data/demo/survey_2026Q2.csv, survey_2026Q3.csv, answer_key.json
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "demo"
SEED = 4495

PROGRAM = "Wasatch Venture Accelerator (fictional EDA Build to Scale grantee)"
CYCLES = {
    "2026-Q2": {"months": ["April", "May", "June"], "stamp": "2026-07-03"},
    "2026-Q3": {"months": ["July", "August", "September"], "stamp": "2026-10-02"},
}

COLUMNS = [
    "Timestamp",
    "Email Address",
    "Company name",
    "Briefly describe what your company does",
    "Any changes to your team this quarter? Describe new hires, departures, and roles.",
    "Did you raise money or receive grants this quarter? Describe amounts and sources.",
    "Approximate revenue this quarter",
    "Optional: how do you self-identify (race/ethnicity)? Used only for aggregate reporting.",
    "Anything else we should know?",
]

FIRST_NAMES = ["Maria", "Devon", "Priya", "Jake", "Aisha", "Tomas", "Lena", "Marcus", "Hana", "Owen",
               "Sofia", "Ravi", "Grace", "Eli", "Nadia", "Caleb", "Yuki", "Andre", "Bianca", "Theo",
               "Ivy", "Mateo", "Rosa", "Felix", "June", "Kofi", "Lucy", "Sam", "Noor", "Wes"]
ROLES = ["operations lead", "software engineer", "sales rep", "lab technician", "product designer",
         "marketing manager", "data scientist", "field technician", "customer success manager",
         "mechanical engineer", "bookkeeper", "hardware engineer"]
INVESTORS = ["Kickstart Fund", "a group of Park City angels", "Album VC", "two local angels",
             "Peterson Partners", "our lead angel", "an alumni angel network"]
BANKS = ["Zions Bank", "a local credit union", "our SBA lender"]

# (id, Q2 name, Q3 name, description, naics, demographics text, SPD 15 answer)
COMPANIES = [
    ("C01", "GrainTech", "Grain Tech LLC", "We build retrofit kits that make old grain dryers run on half the propane. Farm equipment, basically.", "333111", "Mexican-American", ["Hispanic or Latino"]),
    ("C02", "Sol Robotics", "Sol Robotics", "We manufacture weeding robots and tractor attachments for vegetable farms.", "333111", "", []),
    ("C03", "Hive Health", "Hive Health", "AI scheduling software for physical therapy clinics.", "513210", "Asian (Korean)", ["Asian"]),
    ("C04", "Mesa Labs", "Mesa Labs", "Contract lab testing service for cannabis and hemp products.", "541380", "", []),
    ("C05", "Peak Pulse", "PeakPulse Inc.", "A medical wearable that monitors heart rhythm for post-surgery patients.", "334510", "White", ["White"]),
    ("C06", "Wasatch Wattage", "Wasatch Watage", "Community solar farms for rural Utah towns.", "221114", "I'm Navajo (Diné)", ["American Indian or Alaska Native"]),
    ("C07", "Canyon Cartography", "Canyon Cartography", "Lidar navigation and detection systems for search-and-rescue drones.", "334511", "Black", ["Black or African American"]),
    ("C08", "Basin Bites", "Basin Bites", "Shelf-stable protein bars made from Utah-grown lentils. Packaged food.", "311999", "Prefer not to say", []),
    ("C09", "Ledgerly", "Ledgerly", "Payment processing for small farm co-ops.", "522320", "Lebanese American", ["Middle Eastern or North African"]),
    ("C10", "Alta Genomics", "Alta Genomics", "Biotech R&D: protein engineering for drought-tolerant crops.", "541714", "Indian American", ["Asian"]),
    ("C11", "Trailhead Tutoring", "Trailhead Tutoring", "Online tutoring and test prep for rural high schoolers.", "611710", "White", ["White"]),
    ("C12", "Redrock Recycling", "Redrock Recycling", "A materials recovery facility that sorts construction plastics for recycling.", "562920", "Hispanic", ["Hispanic or Latino"]),
    ("C13", "Bonneville Batteries", "Bonneville Batteries", "We manufacture sodium-ion battery cells for grid energy storage.", "335910", "Black and white (biracial)", ["Black or African American", "White"]),
    ("C14", "FreightFox", "FreightFox", "A freight brokerage marketplace connecting rural shippers with carriers.", "488510", "white", ["White"]),
    ("C15", "Summit Surgical", "Summit Surgical", "Single-use surgical instruments for outpatient orthopedic procedures.", "339112", "Samoan", ["Native Hawaiian or Pacific Islander"]),
    ("C16", "Cloudcroft", "Cloudcroft", "GPU cloud hosting for university research labs.", "518210", "Chinese", ["Asian"]),
    ("C17", "Quartzite Chips", "Quartzite Chips", "Semiconductor sensor chips for agricultural soil monitoring.", "334413", "Iranian", ["Middle Eastern or North African"]),
    ("C18", "Uinta Outfitters", "Uinta Outfitters", "Ski touring and climbing gear manufacturing — outdoor sporting goods.", "339920", "White", ["White"]),
    ("C19", "Brine Biologics", "Brine Biologics", "Biotechnology startup engineering enzymes from Great Salt Lake microbes.", "541714", "", []),
    ("C20", "ParcelPath", "ParcelPath", "Last-mile courier and delivery service for rural pharmacies.", "492110", "Nigerian", ["Black or African American"]),
    ("C21", "Keystone Code", "Keystone Code", "Custom software development shop building apps for nonprofits.", "541511", "Filipino", ["Asian"]),
    ("C22", "Lumen Learning Lab", "Lumen Learning Lab", "Coding bootcamp and computer training for adults changing careers.", "611420", "Puerto Rican", ["Hispanic or Latino"]),
    ("C23", "Saltbox Studio", "Saltbox Studio", "Marketing consulting for outdoor-industry brands.", "541613", "decline to answer", []),
    ("C24", "TerraNano", "TerraNano", "Nanotechnology R&D: nanoparticle coatings that keep seeds from rotting.", "541713", "Tongan", ["Native Hawaiian or Pacific Islander"]),
    ("C25", "Homestead HVAC", "Homestead HVAC", "Heat pump installation and HVAC contracting for older homes.", "238220", "White", ["White"]),
    ("C26", "Snowline Software", "Snowline Software", "SaaS platform that helps ski resorts schedule lift maintenance.", "513210", "Ute", ["American Indian or Alaska Native"]),
    ("C27", "Copperton Clinics", "Copperton Clinics", "A primary care physician practice with clinics in mining towns.", "621111", "Egyptian", ["Middle Eastern or North African"]),
    ("C28", "Ridgeline Rentals", "Ridgeline Rentals", "Property management software and services for small landlords.", "531311", "Japanese", ["Asian"]),
    ("C29", "Geyser Gym", "Geyser Gym", "A climbing gym and fitness center in Ogden.", "713940", "Jamaican", ["Black or African American"]),
    ("C30", "Dry Fork Drones", "Dry Fork Drones", "We design and build eVTOL aircraft for crop spraying.", "336411", "Guatemalan", ["Hispanic or Latino"]),
]


def money(amount: int, rng: random.Random) -> str:
    if amount == 250_000 and rng.random() < 0.4:
        return "a quarter million dollars"
    if amount == 500_000 and rng.random() < 0.4:
        return "half a million"
    if amount >= 1_000_000:
        m = amount / 1_000_000
        return rng.choice([f"${m:g}M", f"{m:g} million", f"${amount:,}"])
    k = amount / 1000
    return rng.choice([f"${amount:,}", f"${k:g}k", f"{k:g}K", f"${k:g}K"])


def render_hire(e, rng):
    _, kind, name, role, month = e
    t = {
        "full_time": [f"We hired {name} as a full-time {role} in {month}.",
                      f"{name} joined full-time as our {role} in {month}.",
                      f"Brought on {name} full time as {role} ({month})."],
        "part_time": [f"{name} started part-time as a {role} in {month}.",
                      f"Added a part-time {role}, {name}, about 20 hours a week, starting {month}."],
        "contractor": [f"We're working with a contractor, {name}, on {role} work.",
                       f"Hired {name} on a 1099 basis to help with {role} work in {month}."],
        "intern": [f"{name} is interning with us as a {role} intern this summer.",
                   f"Took on a {role} intern ({name}) in {month}."],
    }[kind]
    return rng.choice(t)


def render_depart(e, rng):
    _, name, role, month = e
    return rng.choice([f"{name} left the company in {month}.", f"Our {role}, {name}, moved on in {month}."])


def render_fund(e, rng):
    _, kind, amount, src = e
    m = money(amount, rng)
    t = {
        "equity": [f"Closed a {m} pre-seed round led by {src}.", f"We raised {m} in a priced seed round from {src}."],
        "convertible": [f"Raised {m} on a SAFE from {src}.", f"{src.capitalize()} put {m} into our convertible note."],
        "debt": [f"Took out a {m} loan from {src}."],
        "friends_family": [f"My parents invested {m} in the company."],
        "federal_grant": [f"We were awarded a {m} SBIR Phase I grant from {src}.", f"Won a {m} STTR award from {src}."],
        "eda_grant": [f"Received {m} from the accelerator's EDA-funded seed grant."],
        "other_grant": [f"Got a {m} grant from {src}."],
        "not_closed": [f"We have a term sheet for {m} from {src}, expected to close next quarter.",
                       f"Soft-circled about {m} from {src} but nothing has closed yet."],
    }[kind]
    return rng.choice(t)


def render_revenue(r, rng):
    style, amount = r[0], r[1]
    if style == "pre":
        return rng.choice(["Pre-revenue.", "$0 - still pre-revenue", "None yet"])
    if style == "mrr":
        return f"MRR is about {money(amount, rng)}."
    return rng.choice([f"About {money(amount, rng)}", f"{money(amount, rng)} in sales", f"~{money(amount, rng)}"])


def answer_from_events(events, revenue, cycle_months):
    jobs = sum(1 for e in events if e[0] == "hire" and e[1] == "full_time" and e[4] in cycle_months)
    private = sum(e[2] for e in events if e[0] == "fund" and e[1] in ("equity", "convertible", "debt", "friends_family"))
    grants = sum(e[2] for e in events if e[0] == "fund" and e[1] in ("federal_grant", "other_grant"))
    if revenue[0] == "pre":
        rev = 0
    elif revenue[0] == "mrr":
        rev = revenue[1] * 3
    else:
        rev = revenue[1]
    return jobs, private, grants, rev


def random_events(rng, months, names):
    events = []
    for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
        kind = rng.choices(["full_time", "part_time", "contractor", "intern"], [5, 2, 2, 1])[0]
        events.append(("hire", kind, names.pop(), rng.choice(ROLES), rng.choice(months)))
    if rng.random() < 0.2:
        events.append(("depart", names.pop(), rng.choice(ROLES), rng.choice(months)))
    for _ in range(rng.choice([0, 0, 1, 1, 2])):
        kind = rng.choices(["equity", "convertible", "debt", "friends_family", "federal_grant", "eda_grant", "other_grant", "not_closed"],
                           [3, 4, 1, 1, 2, 1, 1, 2])[0]
        amount = rng.choice([25_000, 40_000, 50_000, 75_000, 100_000, 150_000, 250_000, 275_000, 500_000, 1_200_000])
        src = {"debt": rng.choice(BANKS), "federal_grant": rng.choice(["the NSF", "the NIH", "the DOE", "the USDA"]),
               "other_grant": "the Utah Innovation Center (state program)"}.get(kind, rng.choice(INVESTORS))
        events.append(("fund", kind, amount, src))
    style = rng.choices(["quarter", "pre", "mrr"], [6, 2, 2])[0]
    amount = {"quarter": rng.choice([12_500, 18_000, 27_400, 42_000, 58_900, 65_000, 88_200, 120_000, 176_500, 310_000]), "pre": 0,
              "mrr": rng.choice([4_000, 9_000, 15_000])}[style]
    return events, (style, amount)


# Hand-written responses: real founders don't write in templates. These carry
# the hardest cases and their answer keys are set by hand.
HAND = {
    ("C01", "2026-Q3"): {
        "team": "We brought Maria on full-time in March, plus two part-time contractors to help with harvest season.",
        "funding": "Still bootstrapping, though we're soft-circling a seed round around $500k.",
        "revenue": "Sold about 40 dryer retrofit kits at $2,500 each.",
        "answer": {"jobs_created": 0, "private_capital_raised": 0, "grant_funding": 0, "revenue": 100_000},
        "traps": ["hire date outside the reporting period", "contractors described alongside a hire",
                  "round soft-circled, not closed", "revenue stated as units x price", "company renamed (GrainTech -> Grain Tech LLC)"],
    },
    ("C02", "2026-Q3"): {
        "team": "No changes.",
        "funding": "NSF SBIR Phase I came through ($275,000) and our angels topped up the SAFE with another 150k.",
        "revenue": "Pilot revenue from one utility, $42,000.",
        "answer": {"jobs_created": 0, "private_capital_raised": 150_000, "grant_funding": 275_000, "revenue": 42_000},
        "traps": ["federal SBIR grant and private SAFE in one sentence", "blank demographics must stay blank"],
    },
    ("C03", "2026-Q3"): {
        "team": "Same team as last quarter except Devon left. We did hire Priya (full time, ML engineer) on Aug 3.",
        "funding": "Nothing new.",
        "revenue": "MRR is around $15k.",
        "answer": {"jobs_created": 1, "private_capital_raised": 0, "grant_funding": 0, "revenue": 45_000},
        "traps": ["departure and hire in one answer", "MRR must be converted to a quarter", "industry is ambiguous (software vs. health care)"],
    },
    ("C04", "2026-Q3"): {
        "team": "Hired two summer interns from the U, and Jake on a 1099 basis for bookkeeping.",
        "funding": "We got $40k from the accelerator's EDA-backed seed fund and a $60k bridge note from our lead investor.",
        "revenue": "Monthly revenue was $8k in July, $10k in August and $12k in September.",
        "answer": {"jobs_created": 0, "private_capital_raised": 60_000, "grant_funding": 0, "revenue": 30_000},
        "traps": ["'hired' used for interns and a contractor", "EDA money mixed with a private note", "revenue given month by month",
                  "founder's name must not be used to infer demographics (field left blank)"],
    },
    ("C05", "2026-Q3"): {
        "team": "Onboarded 3 engineers this quarter, two full-time and one part-time.",
        "funding": "We have a term sheet for $1.2M from Album VC; expected to close in November.",
        "revenue": "Pre-revenue (FDA clearance pending).",
        "answer": {"jobs_created": 2, "private_capital_raised": 0, "grant_funding": 0, "revenue": 0},
        "traps": ["count given as a number word with a split", "term sheet not closed", "company renamed (Peak Pulse -> PeakPulse Inc.)"],
    },
    ("C06", "2026-Q3"): {
        "team": "brought on a new installer in august",
        "funding": "",
        "revenue": "",
        "answer": {"jobs_created": 0, "private_capital_raised": 0, "grant_funding": 0, "revenue": None},
        "traps": ["employment type not stated (should be asked, not guessed)", "skipped funding and revenue questions",
                  "company name misspelled (Wasatch Wattage -> Wasatch Watage)"],
    },
    ("C08", "2026-Q2"): {
        "team": "We hired Grace full time to run production in May and our co-founder's cousin helps out on weekends (unpaid).",
        "funding": "Took a $50,000 loan from Zions Bank to buy a co-packing line.",
        "revenue": "~$18k in sales",
        "answer": {"jobs_created": 1, "private_capital_raised": 50_000, "grant_funding": 0, "revenue": 18_000},
        "traps": ["unpaid helper is not a job", "bank loan counts as private capital under the prototype rulebook"],
    },
    ("C13", "2026-Q2"): {
        "team": "Hired Andre (full-time, hardware engineer) in April and Bianca full-time as ops lead in June.",
        "funding": "Won a $250,000 DOE SBIR and closed a $500k seed round from Kickstart Fund.",
        "revenue": "Pre-revenue.",
        "answer": {"jobs_created": 2, "private_capital_raised": 500_000, "grant_funding": 250_000, "revenue": 0},
        "traps": ["two hires in one sentence", "federal grant and private round in one sentence"],
    },
}


def main() -> None:
    rng = random.Random(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    key = {"program": PROGRAM, "seed": SEED, "fields": ["jobs_created", "private_capital_raised", "grant_funding",
                                                        "revenue", "naics_code", "founder_race_ethnicity"],
           "note": "Answer key under the prototype rulebook (standards/rulebook.json). revenue=null means it cannot be determined from the survey and the right action is to ask the founder.",
           "responses": []}

    for cycle, meta in CYCLES.items():
        rows = []
        for i, (cid, q2name, q3name, desc, naics, demo_text, demo_key) in enumerate(COMPANIES):
            name = q2name if cycle == "2026-Q2" else q3name
            names = [n for n in FIRST_NAMES]
            rng.shuffle(names)
            hand = HAND.get((cid, cycle))
            if hand:
                team, funding, revenue_text = hand["team"], hand["funding"], hand["revenue"]
                ans = dict(hand["answer"])
                traps = hand["traps"]
            else:
                events, revenue = random_events(rng, meta["months"], names)
                team_parts = [render_hire(e, rng) if e[0] == "hire" else render_depart(e, rng) for e in events if e[0] in ("hire", "depart")]
                fund_parts = [render_fund(e, rng) for e in events if e[0] == "fund"]
                team = " ".join(team_parts) or rng.choice(["No changes.", "Same team as last quarter.", "No new hires."])
                funding = " ".join(fund_parts) or rng.choice(["No.", "Nothing this quarter.", "None"])
                revenue_text = render_revenue(revenue, rng)
                jobs, private, grants, rev = answer_from_events(events, revenue, meta["months"])
                ans = {"jobs_created": jobs, "private_capital_raised": private, "grant_funding": grants, "revenue": rev}
                traps = sorted({f"{e[1]} hire" for e in events if e[0] == "hire" and e[1] != "full_time"} |
                               {f"{e[1]} funding" for e in events if e[0] == "fund" and e[1] not in ("equity", "convertible")} |
                               ({"monthly recurring revenue"} if revenue[0] == "mrr" else set()) |
                               ({"departure"} if any(e[0] == "depart" for e in events) else set()))
            ans["naics_code"] = naics
            ans["founder_race_ethnicity"] = demo_key
            slug = q2name.lower().replace(" ", "")
            rows.append({
                COLUMNS[0]: f"{meta['stamp']} {9 + i // 4:02d}:{(i * 7) % 60:02d}:00",
                COLUMNS[1]: f"founder@{slug}.example",
                COLUMNS[2]: name,
                COLUMNS[3]: desc,
                COLUMNS[4]: team,
                COLUMNS[5]: funding,
                COLUMNS[6]: revenue_text,
                COLUMNS[7]: demo_text,
                COLUMNS[8]: "",
            })
            key["responses"].append({"cycle": cycle, "company_id": cid, "company_name_as_written": name,
                                     "canonical_name": q2name, "answer": ans, "traps": traps})
        path = OUT / f"survey_{cycle.replace('-', '')}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {path.relative_to(OUT.parent.parent)} ({len(rows)} responses)")

    (OUT / "answer_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    print(f"wrote data/demo/answer_key.json ({len(key['responses'])} labeled responses)")


if __name__ == "__main__":
    main()
