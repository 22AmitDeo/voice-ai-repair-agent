"""Keyword rules.

Two jobs:
1. is_urgent and wants_no_calls always run, on top of the model. Missing a burning
   smell or a do-not-call request is not acceptable, so neither depends on a model.
2. extract_offline stands in for the model when no LLM is configured. It covers the
   phrasings in the demo and tests; it is not meant to match a real model.
"""

import re

from .models import SLOTS, CustomerReply

URGENT = re.compile(
    r"burn|smok|spark|shock|\bfire\b|gas leak|smell of gas|jal(ne|a|i)? (ki|rah)|dhua|chingari|current lag"
    r"|जलने|जल रह|धुआ|धुआँ|धुएं|चिंगारी|करंट|आग|गैस लीक", re.I)
NO_CALLS = re.compile(
    r"(do not|don'?t|never|stop) (call|phon|ring)|(call|phone) (mat|na) kar"
    r"|(कॉल|फोन|फ़ोन) (मत|ना|न) कर", re.I)

NOT_HOME = re.compile(
    r"(not|won'?t) be (at )?home|not at home|ghar (par|pe) nahi|घर (पर|पे) नहीं", re.I)
CANCEL = re.compile(r"\bcancel\b|रद्द|कैंसल|कैंसिल", re.I)
OTHER_DAY = re.compile(
    r"day after|next week|another day|other day|monday|tuesday|wednesday|thursday|friday|saturday|sunday"
    r"|parso|परसों|अगले हफ्ते", re.I)
AGREES = re.compile(r"\b(yes|ok|okay|fine|sure|works|haan|theek|thik)\b|हाँ|हां|ठीक", re.I)
UNSURE = re.compile(r"not sure|don'?t know|let'?s see|no idea|pata nahi|पता नहीं|देखते हैं", re.I)
QUESTION = re.compile(
    r"^(how|what|which|is there|are there|do you|do i|can i|kitna|kya)\b|^(क्या|कितना|कितने|कैसे)", re.I)
LANDMARK_EN = re.compile(r"\b(near|opposite|behind|next to|beside|in front of)\b.*", re.I)
LANDMARK_HI = re.compile(r"ke (paas|samne|peeche)|के (पास|सामने|पीछे|बगल)", re.I)

HOUR_UNIT = r"(?:am|pm|a\.m\.|p\.m\.|o'?clock|baje|बजे)"
RANGE = re.compile(rf"(\d{{1,2}})\s*(?:am|pm)?\s*(?:to|and|-|se|से)\s*(\d{{1,2}})\s*{HOUR_UNIT}?", re.I)
HOUR = re.compile(rf"(?:after|before|around|at|by)\s+(\d{{1,2}})\b|(\d{{1,2}})\s*{HOUR_UNIT}", re.I)
MORNING = re.compile(r"morning|subah|सुबह", re.I)
AFTERNOON = re.compile(r"after ?noon|after lunch|dopahar|दोपहर|लंच", re.I)
EVENING = re.compile(r"evening|shaam|sham\b|शाम", re.I)


def is_urgent(text: str) -> bool:
    return bool(URGENT.search(text))


def wants_no_calls(text: str) -> bool:
    return bool(NO_CALLS.search(text))


def _hour24(hour: int) -> int:
    return hour + 12 if hour < 9 else hour  # visits run 9 to 18, so "4" can only mean 16


def parse_slots(text: str) -> list[str]:
    bounds = [(s, int(s[:2]), int(s[3:])) for s in SLOTS]
    if m := RANGE.search(text):
        start, end = _hour24(int(m[1])), _hour24(int(m[2]))
        return [s for s, lo, hi in bounds if lo < end and hi > start]
    if m := HOUR.search(text):
        hour = _hour24(int(m[1] or m[2]))
        return [next((s for s, _, hi in bounds if hour < hi), SLOTS[-1])]
    if AFTERNOON.search(text):
        return ["14-16", "16-18"]
    if MORNING.search(text):
        return ["09-11", "11-13"]
    if EVENING.search(text):
        return ["16-18"]
    return []


def extract_offline(inputs: dict) -> CustomerReply:
    text, asked = inputs["reply"].strip(), inputs["asked_for"]
    # Split into clauses, without breaking on "St. Mary's" or "Dr. Rao".
    clauses = [c.strip(" .") for c in re.split(r"(?<=\?)|[,।!]|(?<!\bSt)(?<!\bDr)\.\s+", text) if c and c.strip(" .")]

    question = landmark = None
    slots: list[str] = []
    rest = []
    for clause in clauses:
        clause_slots = parse_slots(clause)
        if clause_slots:
            slots = slots or clause_slots
        elif clause.endswith("?") or QUESTION.search(clause):
            question = question or clause
        elif m := LANDMARK_EN.search(clause):
            landmark = m[0]
        elif LANDMARK_HI.search(clause):
            landmark = clause
        else:
            rest.append(clause)

    unsure = bool(UNSURE.search(text))
    leftover = ", ".join(rest) or None
    if unsure:
        leftover = None
    if asked == "landmark" and not landmark:
        landmark, leftover = leftover, None
    problem = leftover if asked == "problem" else None
    accepts = asked == "slot" and inputs["proposed_slot"] != "none" and not slots and not unsure and bool(AGREES.search(text))

    if wants_no_calls(text):
        intent = "do_not_call"
    elif NOT_HOME.search(text):
        intent, problem, landmark = "not_home", None, None
    elif CANCEL.search(text):
        intent = "cancel"
    elif problem or landmark or slots or accepts or OTHER_DAY.search(text):
        intent = "details"
    else:
        intent = "question" if question else "unclear"

    return CustomerReply(
        language="hi" if re.search(r"[\u0900-\u097F]|\b(hai|nahi|baje|ke paas)\b", text, re.I) else "en",
        intent=intent,
        appliance_problem=problem,
        landmark=landmark,
        preferred_slots=slots,
        accepts_proposed_slot=accepts,
        other_day=bool(OTHER_DAY.search(text)),
        urgent=is_urgent(text),
        question=question,
    )
