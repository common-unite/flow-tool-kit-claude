"""A billing address the spec dropped for the payment step, put back on the form (issue 734).

The payment step takes a card's own fields only. A spec that dropped the street, city and state with them was refused, a failed step in the
person's chat for what has one right answer: they stay, asked where the original asks them, and the run says so. Python 3 standard library only.
"""
from __future__ import annotations

import re

from . import planrules

PAY = re.compile(r"\b(pay(?:ment|s|ing)?|card|billing|stripe|checkout|charge)\b", re.I)
PARTS = (("Street", re.compile(planrules.PART_LABEL % r"street(?: address)?|address(?:\W+(?:line\W*)?[12])?|(?:apt|apartment|suite|unit)(?: number)?", re.I)), *planrules.PART_LABELS)
SAID = "BILLING: {names} stay{s} on the form, in {title!r}: the payment step takes only a card's own details."


def _part(field: dict) -> str | None:
    label = str(field.get("label") or "").strip(" :*")
    return next((name for name, words in PARTS if words.fullmatch(label)), None)


def keep(spec, asked: list, dates: dict, resolve, place, title_of) -> list[str]:
    """Moves each such drop line to a question line; the lines the run prints. place(field): its source section; title_of(key): its title."""
    listed = {}
    for section in spec.sections():
        for q in section["questions"]:
            field, _ = resolve(q["ref"], asked, dates)
            if field is not None:
                listed[field.get("id")] = section
    found = []
    for drop in spec.drops:
        field, _ = resolve(drop[0], asked, dates)
        if field is not None and field.get("id") not in listed and PAY.search(drop[1] or "") and _part(field):
            found.append((drop, field))
    # The ZIP alone is the card's own: it stays only beside a street, a city or a state of the same section
    whole = {place(f) for _, f in found if not planrules.is_card_detail(f)}
    found = [(d, f) for d, f in found if place(f) in whole]
    out = []
    for key in dict.fromkeys(place(f) for _, f in found):
        mine = [(d, f) for d, f in found if place(f) == key]
        order = [f.get("id") for f in asked]
        section = next((listed[f.get("id")] for f in asked if f.get("id") in listed and place(f) == key), None)
        if section is None:
            before = [listed[i] for i in order[:order.index(mine[0][1].get("id"))] if i in listed]
            after = before[-1] if before else (spec.sections() or [None])[-1]
            page = next((p for p in spec.pages if any(s is after for s in p["sections"])), None)
            if page is None:
                continue  # no section at all: the spec's own errors say so
            section = {"title": title_of(key) or "Billing Address", "line": mine[0][0][2], "opts": [], "questions": []}
            page["sections"].insert(next(n for n, s in enumerate(page["sections"]) if s is after) + 1, section)
        for drop, field in mine:
            spec.drops.remove(drop)
            section["questions"].append({"ref": str(field.get("id")), "opts": [], "line": drop[2]})
        names = [str(f.get("label") or "").strip(" :*") for _, f in mine]
        out.append(SAID.format(names=", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1], s="" if len(names) > 1 else "s",
                               title=section["title"] or "its section"))
    return out
