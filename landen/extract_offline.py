"""Offline extractor: deterministic pattern rules, no API key needed.

This is the demo/fallback engine. It reads the team, funding, and revenue
answers and emits `Event`s with a confidence score. It is deliberately
conservative: when wording is unusual, it returns low confidence so the item
goes to a reviewer instead of guessing. The LLM extractor (extract_llm.py)
emits the same events and is the production path.
"""
from __future__ import annotations

import re

from .models import Event, Response

NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10, "another": 1, "new": 1}
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTH_RE = re.compile(r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b", re.I)

HIRE_VERBS = re.compile(r"\b(hired?|hiring|joined|brought on|bring on|brought .{1,30}? on|added|onboarded|took on|started|welcomed|new hire)\b", re.I)
DEPART = re.compile(r"\b(left|moved on|quit|resigned|departed|let go|laid off|parted ways)\b", re.I)
NONE_TEAM = re.compile(r"^\s*(no( changes?)?|none|no new hires?|same team( as last quarter)?|n/?a|nothing)\b", re.I)
NONE_FUND = re.compile(r"^\s*(no|none|nothing( new| this quarter)?|n/?a|not this quarter)\b|bootstrapp", re.I)

AMOUNT_RE = re.compile(
    r"(a quarter million|half a million)"
    r"|(\$\s?\d[\d,]*(?:\.\d+)?\s*(?:k|K|M|million|thousand)?\b)"
    r"|(\b\d[\d,]*(?:\.\d+)?\s*(?:k|K|M|million|thousand)\b)"
)


def parse_amount(text: str) -> int | None:
    t = text.lower().replace("$", "").replace(",", "").strip()
    if t == "a quarter million":
        return 250_000
    if t == "half a million":
        return 500_000
    m = re.match(r"(\d+(?:\.\d+)?)\s*(k|m|million|thousand)?", t)
    if not m:
        return None
    n = float(m.group(1))
    mult = {"k": 1_000, "thousand": 1_000, "m": 1_000_000, "million": 1_000_000}.get(m.group(2) or "", 1)
    return int(round(n * mult))


def find_amounts(text: str) -> list[tuple[int, str]]:
    out = []
    for m in AMOUNT_RE.finditer(text):
        raw = m.group(0)
        val = parse_amount(raw)
        if val is not None:
            out.append((val, raw))
    return out


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?;])\s+(?=[A-Z0-9$])", text.strip())
    return [p.strip() for p in parts if p.strip()]


def clauses(sentence: str) -> list[str]:
    parts = re.split(r",?\s+(?:and|plus|but)\s+|;\s+", sentence)
    return [p.strip(" .,") for p in parts if p and p.strip(" .,")]


def month_of(text: str) -> int | None:
    m = MONTH_RE.search(text)
    if not m:
        return None
    return MONTHS[m.group(1).lower()[:3]]


def employment_type(text: str) -> str:
    t = text.lower()
    if re.search(r"\bunpaid\b|\bvolunteer", t):
        return "volunteer"
    if re.search(r"\bintern(s|ing|ship)?\b", t):
        return "intern"
    if re.search(r"\bcontractors?\b|\b1099\b|\bfreelanc|\bconsultants?\b", t):
        return "contractor"
    if re.search(r"part[- ]time|hours a week|hrs/w", t):
        return "part_time"
    if re.search(r"full[- ]time", t):
        return "full_time"
    return "unknown"


def person_count(text: str) -> int:
    m = re.search(r"\b(a|an|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:new\s+|summer\s+|full[- ]time\s+|part[- ]time\s+)*([a-z]+)", text, re.I)
    if m and m.group(2).lower() not in ("basis", "hours", "week", "quarter"):
        word = m.group(1).lower()
        n = int(word) if word.isdigit() else NUMBER_WORDS.get(word, 1)
        return n
    return 1


# ---------------------------------------------------------------- team
def extract_team(text: str) -> list[Event]:
    if not text:
        return [Event("none_reported", "team", "", 0.4, flags=["Team question left blank"])]
    if NONE_TEAM.match(text) and not HIRE_VERBS.search(text) and not DEPART.search(text):
        return [Event("none_reported", "team", text, 0.97)]
    events: list[Event] = []
    for sent in sentences(text):
        # "3 engineers, two full-time and one part-time" -> use the split, not the total
        split = re.search(r"\b(\w+)\s+full[- ]time\s+and\s+(\w+)\s+part[- ]time\b", sent, re.I)
        if split and HIRE_VERBS.search(sent):
            ft = NUMBER_WORDS.get(split.group(1).lower(), int(split.group(1)) if split.group(1).isdigit() else 1)
            pt = NUMBER_WORDS.get(split.group(2).lower(), int(split.group(2)) if split.group(2).isdigit() else 1)
            mon = month_of(sent)
            events.append(Event("hire", "team", sent, 0.9, {"employment_type": "full_time", "count": ft, "month": mon}))
            events.append(Event("hire", "team", sent, 0.9, {"employment_type": "part_time", "count": pt, "month": mon}))
            continue
        sentence_has_verb = bool(HIRE_VERBS.search(sent))
        for cl in clauses(sent):
            if DEPART.search(cl):
                events.append(Event("depart", "team", sent, 0.9, {"count": 1, "month": month_of(cl)}))
                continue
            etype = employment_type(cl)
            has_verb = bool(HIRE_VERBS.search(cl))
            interning = etype == "intern" and re.search(r"interning|intern", cl, re.I)
            working_with = etype == "contractor" and re.search(r"working with|using|engaged", cl, re.I)
            if etype == "volunteer":
                events.append(Event("hire", "team", sent, 0.85, {"employment_type": "volunteer", "count": person_count(cl), "month": month_of(cl)}))
                continue
            if not (has_verb or interning or working_with or (sentence_has_verb and etype != "unknown")):
                continue
            conf = 0.95 if etype != "unknown" and has_verb else 0.9 if etype != "unknown" else 0.5
            flags = [] if etype != "unknown" else ["Employment type not stated (full-time, part-time, contractor, or intern?)"]
            events.append(Event("hire", "team", sent, conf,
                                {"employment_type": etype, "count": person_count(cl), "month": month_of(cl)}, flags))
    if not events:
        return [Event("none_reported", "team", text, 0.6, flags=["Could not find hires or departures; please read the answer"])]
    return events


# ---------------------------------------------------------------- funding
def classify_funding(clause: str) -> tuple[str, float]:
    t = clause.lower()
    if re.search(r"term sheet|soft[- ]circl|expected to close|nothing has closed|not (yet )?closed|in talks|verbal|hope to|plan(ning)? to raise|raising|pending", t):
        return "not_closed", 0.92
    if re.search(r"\beda\b|build to scale|accelerator'?s .*(seed )?(grant|fund)", t):
        return "eda_grant", 0.93
    if re.search(r"\bsbir\b|\bsttr\b|\bnsf\b|\bnih\b|\bdoe\b|\busda\b|\bnasa\b|federal", t):
        return "federal_grant", 0.93
    if re.search(r"\bgrant\b|\baward", t):
        return "other_grant", 0.85
    if re.search(r"\bloan\b|line of credit|\bdebt\b", t):
        return "debt", 0.92
    if re.search(r"\bparents?\b|\bfamily\b|\bfriends\b|\bmom\b|\bdad\b|\buncle\b|\baunt\b", t):
        return "friends_family", 0.7
    if re.search(r"\bsafe\b|convertible|\bnote\b", t):
        return "convertible", 0.93
    if re.search(r"\bround\b|pre-seed|\bseed\b|series [a-c]|equity|angels?\b|\bvc\b|invest", t):
        return "equity", 0.92
    return "unclear", 0.5


def extract_funding(text: str) -> list[Event]:
    if not text:
        return [Event("none_reported", "funding", "", 0.4, flags=["Funding question left blank"])]
    events: list[Event] = []
    for sent in sentences(text):
        for cl in clauses(sent):
            for amount, raw in find_amounts(cl):
                ftype, conf = classify_funding(cl)
                flags = []
                if ftype == "not_closed":
                    flags.append(f"{raw} has not closed; excluded from capital raised")
                elif ftype == "friends_family":
                    flags.append("Friends-and-family money: confirm the instrument (equity, loan, or gift)")
                elif ftype == "unclear":
                    flags.append("Source of funds unclear")
                events.append(Event("fund", "funding", sent, conf, {"funding_type": ftype, "amount": amount, "raw": raw}, flags))
    if not events:
        if NONE_FUND.search(text):
            return [Event("none_reported", "funding", text, 0.95)]
        return [Event("none_reported", "funding", text, 0.55, flags=["No amount found; please read the answer"])]
    return events


# ---------------------------------------------------------------- revenue
def extract_revenue(text: str) -> list[Event]:
    if not text:
        return [Event("revenue", "revenue", "", 0.3, {"basis": "unknown", "amount": None}, ["Revenue question left blank; ask the founder"])]
    t = text.lower()
    amounts = find_amounts(text)
    units = re.search(r"\b(\d[\d,]*)\s+[\w\s-]{0,40}?\bat\s+(\$\s?\d[\d,]*(?:\.\d+)?\s*[kKM]?)\s*(each|apiece|per unit)", text)
    if units:
        n = int(units.group(1).replace(",", ""))
        price = parse_amount(units.group(2)) or 0
        return [Event("revenue", "revenue", text, 0.6, {"basis": "units_times_price", "amount": n * price},
                      [f"Computed as {n} units x {units.group(2).strip()}; confirm with the founder"])]
    if re.search(r"pre[- ]revenue|no revenue|none yet|^\s*none\b|^\s*\$?0\b|^\s*n/?a\b", t) and not amounts:
        return [Event("revenue", "revenue", text, 0.95, {"basis": "none", "amount": 0})]
    if re.search(r"pre[- ]revenue", t):
        return [Event("revenue", "revenue", text, 0.95, {"basis": "none", "amount": 0})]
    if re.search(r"\bmrr\b|per month|/mo\b|monthly recurring", t) and len(amounts) == 1:
        return [Event("revenue", "revenue", text, 0.65, {"basis": "monthly_recurring", "amount": amounts[0][0] * 3},
                      [f"Monthly figure ({amounts[0][1]}) multiplied by 3 for the quarter; confirm"])]
    month_hits = MONTH_RE.findall(text)
    if len(amounts) > 1 and (len(month_hits) >= 2 or "monthly" in t):
        total = sum(a for a, _ in amounts)
        return [Event("revenue", "revenue", text, 0.65, {"basis": "monthly_figures", "amount": total},
                      [f"Summed {len(amounts)} monthly figures; confirm the quarter total"])]
    if len(amounts) == 1:
        return [Event("revenue", "revenue", text, 0.93, {"basis": "quarter_total", "amount": amounts[0][0]})]
    if len(amounts) > 1:
        return [Event("revenue", "revenue", text, 0.4, {"basis": "unknown", "amount": None}, ["Several amounts; could not tell which is quarterly revenue"])]
    return [Event("revenue", "revenue", text, 0.3, {"basis": "unknown", "amount": None}, ["No revenue figure found; ask the founder"])]


class OfflineExtractor:
    name = "offline-rules"

    def extract(self, response: Response) -> list[Event]:
        return (extract_team(response.answer("team"))
                + extract_funding(response.answer("funding"))
                + extract_revenue(response.answer("revenue")))

    def choose_naics(self, description: str, candidates: list[tuple[str, str, float]]):
        return None  # use the keyword classifier's top pick
