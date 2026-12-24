"""A billing address, or a total due, the spec dropped for the payment step, put back on the form (issues 734, 743).

The payment step takes a card's own fields only. A spec that dropped the street, city and state with them, or the whole payment page because the
person leaves the payment for later, was refused, a failed step in the person's chat for what has one right answer: they stay, asked where the
original asks them, and the run says so. Only what is surely an ordinary question comes back (planrules.surely_ordinary, a closed list): anything
else stays out, and the reply names it for the person to decide (planrules.not_carried). Python 3 standard library only.
"""
from __future__ import annotations

from . import planrules

SAID = "BILLING: {names} stay{s} on the form, in {title!r}: the payment step takes only a card's own details."


def _page(field: dict, nodes: dict):
    """The source page a question is on, or None."""
    at, seen = field.get("section_id") if field.get("section_id") in nodes else field.get("section_path"), set()
    while at in nodes and at not in seen:
        if nodes[at].get("tag") == "page":
            return at
        seen.add(at)
        at = nodes[at].get("parent_id")
    return None


def keep(spec, asked: list, dates: dict, resolve, place, title_of, nodes: dict | None = None) -> list[str]:
    """Moves each such drop line to a question line; the lines the run prints. place(field): its source section; title_of(key): its title. A source page
    that was dropped whole comes back as a page of its own."""
    listed, nodes = {}, nodes or {}
    for section in spec.sections():
        for q in section["questions"]:
            field, _ = resolve(q["ref"], asked, dates)
            if field is not None:
                listed[field.get("id")] = section
    found, rows = [], [str(s.get("title") or "").casefold() for s in spec.sections() if len(str(s.get("title") or "")) > 3]
    for drop in spec.drops:
        field, _ = resolve(drop[0], asked, dates)
        if field is None or field.get("id") in listed or not planrules.PAY.search(drop[1] or ""):
            continue
        # Another row of a Repeater names its section, and the spec's own check reads it
        if planrules.billing_part(field) or planrules.surely_ordinary(field) and not any(title in drop[1].casefold() for title in rows):
            found.append((drop, field))
    # The ZIP alone is the card's own: it stays only beside a street, a city or a state of the same section
    whole = {place(f) for _, f in found if planrules.billing_part(f) and not planrules.is_card_detail(f)}
    found = [(d, f) for d, f in found if place(f) in whole or not planrules.is_card_detail(f)]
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
            own = _page(mine[0][1], nodes)
            if own is not None and own not in {_page(f, nodes) for f in asked if f.get("id") in listed}:
                new = {"title": title_of(own), "button": "", "line": mine[0][0][2], "sections": []}
                spec.pages.insert(next(n for n, p in enumerate(spec.pages) if p is page) + 1, new)
                page, after = new, None
            section = {"title": title_of(key) or ("Billing Address" if any(planrules.billing_part(f) for _, f in mine) else ""), "line": mine[0][0][2], "opts": [], "questions": []}
            page["sections"].insert(next((n for n, s in enumerate(page["sections"]) if s is after), -1) + 1, section)
        for drop, field in mine:
            spec.drops.remove(drop)
            section["questions"].append({"ref": str(field.get("id")), "opts": [], "line": drop[2]})
            listed[field.get("id")] = section
        names = [str(f.get("label") or "").strip(" :*") for _, f in mine]
        out.append(SAID.format(names=", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1], s="" if len(names) > 1 else "s",
                               title=section["title"] or "its section"))
    return out
