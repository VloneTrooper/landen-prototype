"""Unit tests for the rules that matter most in a federal report."""
from landen.classify import classify_demographics, classify_naics
from landen.extract_offline import extract_funding, extract_revenue, extract_team, parse_amount
from landen.models import Response
from landen.rules import build_fields

Q3 = [7, 8, 9]


def fields_for(team="", funding="", revenue=""):
    events = extract_team(team) + extract_funding(funding) + extract_revenue(revenue)
    return {f.field: f for f in build_fields(events, Q3)}


def test_parse_amounts():
    assert parse_amount("$250k") == 250_000
    assert parse_amount("$1.2M") == 1_200_000
    assert parse_amount("1.2 million") == 1_200_000
    assert parse_amount("half a million") == 500_000
    assert parse_amount("$42,000") == 42_000


def test_contractors_and_interns_are_not_jobs():
    f = fields_for(team="Hired two summer interns from the U, and Jake on a 1099 basis for bookkeeping.")
    assert f["jobs_created"].value == 0
    assert any("excluded" in n for n in f["jobs_created"].notes)


def test_hire_outside_period_is_flagged_not_counted():
    f = fields_for(team="We brought Maria on full-time in March, plus two part-time contractors to help with harvest season.")
    assert f["jobs_created"].value == 0
    assert any("outside this reporting period" in x for x in f["jobs_created"].flags)


def test_split_headcount():
    f = fields_for(team="Onboarded 3 engineers this quarter, two full-time and one part-time.")
    assert f["jobs_created"].value == 2


def test_unknown_employment_type_goes_to_review():
    f = fields_for(team="brought on a new installer in august")
    assert f["jobs_created"].value == 0
    assert f["jobs_created"].flags


def test_sbir_is_a_grant_not_private_capital():
    f = fields_for(funding="NSF SBIR Phase I came through ($275,000) and our angels topped up the SAFE with another 150k.")
    assert f["private_capital_raised"].value == 150_000
    assert f["grant_funding"].value == 275_000


def test_eda_money_excluded():
    f = fields_for(funding="We got $40k from the accelerator's EDA-backed seed fund and a $60k bridge note from our lead investor.")
    assert f["private_capital_raised"].value == 60_000
    assert f["grant_funding"].value == 0


def test_term_sheet_not_counted():
    f = fields_for(funding="We have a term sheet for $1.2M from Album VC; expected to close in November.")
    assert f["private_capital_raised"].value == 0
    assert f["private_capital_raised"].flags


def test_mrr_converted_and_flagged():
    f = fields_for(revenue="MRR is around $15k.")
    assert f["revenue"].value == 45_000
    assert f["revenue"].flags


def test_blank_revenue_stays_blank():
    f = fields_for(revenue="")
    assert f["revenue"].value is None
    assert f["revenue"].flags


def test_demographics_never_inferred():
    blank = classify_demographics("")
    assert blank.value == [] and blank.confidence == 1.0
    declined = classify_demographics("Prefer not to say")
    assert declined.value == []
    assert classify_demographics("Black and white (biracial)").value == ["Black or African American", "White"]
    assert classify_demographics("I'm Navajo (Diné)").value == ["American Indian or Alaska Native"]


def test_naics_ambiguity_flagged():
    r = classify_naics("AI scheduling software for physical therapy clinics.")
    assert r.value == "513210"
    assert r.flags


def test_response_answer_strips():
    assert Response("X", {"team": "  hi "}).answer("team") == "hi"
