"""The first draft of a copy: another form's email made this form's own (issue 773: it greeted nobody, thanked twice, and showed one person's name under another's label).

    fitted_to(asks, there, use, people, questions, form)   the asks with what makes the copy right for this form

Only what is certain is changed: it greets by name only where the form shows whose name it is (emailplan.greeted_by), and an answer goes to the question whose very words its line has. What is not certain is a line in the one question. Python 3 standard library only.
"""
from __future__ import annotations

import emailedit
import emailplan as ep
from emailwords import STORED


LISTED = ("_Lines__c", "_List__c", "_Lines", "_List")


def in_the_forms_words(q: dict) -> set:
    return {emailedit.point(x) for x in (q.get("label") or "", ep.asked_in_words(q))} - {""}


def fitted_to(asks: dict, there: dict, use: str, people: dict, questions: list[dict], form: str, no_name: str = "") -> dict:
    mail, out = emailedit.Email(there.get("HtmlValue")), dict(asks)
    known = {}
    for q in questions:
        if q.get("field"):
            known.setdefault(ep.bare(q["field"]), []).append(q)
    points, notes = [], []
    for b in mail.lines:
        text = emailedit.plain(b.held)
        merged, said = STORED.findall(text), STORED.split(text)[0].strip().rstrip(":").strip()
        if len(merged) != 1 or not said or len(said.split()) > 12:
            continue
        field, name = emailedit.bare(merged[0]), emailedit.point(said)
        mine = [q for f, qs in known.items() for q in qs if f.removesuffix("__c") == field or field.startswith(f.removesuffix("__c") + "_") and field.endswith(LISTED)]  # an answer's own field, or the one that lists its choices
        if any(name in in_the_forms_words(q) for q in mine) or mine and ep.greets_already([STORED.sub(lambda m: "{{" + ep.bare(m[1]) + "}}", text)]):  # "Dear <their first name>," is a greeting, and no answer under a label
            continue
        same = {f: qs[0] for f, qs in known.items() if any(name in in_the_forms_words(q) for q in qs)}
        if len(same) == 1:
            points.append([merged[0], "{{" + next(iter(same.values()))["field"] + "}}", said])
            notes.append(f"\"{said}\" shows this form's own answer to it: in the email it is copied from, that line shows another answer.")
        elif mine and not set(ep.plain(said).split()) & {w for q in mine for w in ep.plain(ep.asked_in_words(q)).split()}:
            notes.append(f"The line \"{said}\" shows what this form asks as \"{ep.asked_in_words(mine[0]).rstrip(':')}\". Tell me if it should go, or say something else.")
        elif not mine and known and field not in ("Name", "CreatedDate"):
            notes.append(f"The line \"{said}\" shows an answer I do not see on this form, so it would be empty. Tell me if it should go.")
    if points or notes:
        out.update(points=points, notes=notes)
    if use == "confirmation" and out.get("paragraphs"):
        head = mail.heading()
        first_lines = [STORED.sub(lambda m: "{{" + emailedit.bare(m[1]) + "}}", emailedit.plain(b.held)) for b in mail.shown if head is None or b.whole[0] >= head.whole[0]][:4]
        if ep.greets_already(first_lines):  # its own greeting stays as it is: no second one (issue 773: "Dear Ana," over "Hello Ana,")
            return out
        was = out.get("heading") or (STORED.sub(lambda m: "{{" + emailedit.bare(m[1]) + "}}", emailedit.plain(head.held)) if head is not None else "")
        made = ep.greeting(form, {"heading": was, "body": out["paragraphs"]}, people, {"paragraphs": True, **({"heading": True} if out.get("heading") else {})})
        out["paragraphs"] = made["body"]
        if head is not None and made["heading"] != was:
            out["heading"] = made["heading"]
        if no_name and not ep.greets_already([made["heading"], *out["paragraphs"][:2]]):
            out["notes"] = [*(out.get("notes") or []), no_name]
    return out
