"""What the person gives beside "build it": the name of the form, and the org's field that the reply offered in place of a new one (issue 748). The chat passes each on with the dry run (--call, --use),
and the question it prints shows both, so no word of theirs is read here.

    asked    what the reply after the canvas asked for or offered, from what the draw read in the org
    take     the plan with what they gave
    into_build   the same for the build, held to what a rule on the field needs

Python 3 standard library only.
"""
from __future__ import annotations

import json
import re


def _org_read(drawn: dict | None) -> dict:
    read = ((drawn or {}).get("intake") or {}).get("org_read") or {}
    return {} if read.get("other") else read


def _name(plan: dict | None) -> str:
    return " ".join(str(((plan or {}).get("template") or {}).get("Name") or "").split())


def _bare(field: dict) -> str:
    return str(field.get("field") or "").replace("*__", "")


def _at(plan: dict, row: list) -> list[tuple]:
    """The question an offer was made for: its object and its source id, never its field's name or its label, which another question can have too."""
    import orgdesign
    return [(f, of) for f, of in orgdesign._fields(plan) if row[4] and f.get("source_id") == row[4] and orgdesign.guestread.object_of(of, None) == row[3]]


def asked(drawn: dict | None) -> dict:
    """{"name": the taken name, "" when none was asked for, "fields": [[the question, the org's field, the new field, its object, its source id]]}: the org's fields the reply
    offered, from the org's answer or from its library (nearfield)."""
    import orgdesign
    read, rows = _org_read(drawn), []
    for r in read.get("renamed") or []:
        if len(r) > 3 and r[3].get("source_id"):  # a plan drawn by an earlier release has rows of three
            rows.append([*r[:3], r[3].get("object"), r[3].get("source_id")])
    near = {m.get("source_id"): m for m in (drawn or {}).get("library_matches") or [] if isinstance(m, dict) and m.get("kind") == "near" and "Ask with the draft" in str(m.get("line"))}
    for f, of in orgdesign._fields(drawn or {}):
        obj = orgdesign.guestread.object_of(of, None)
        if f.get("new_field") and f.get("source_id") in near and not any(r[4] == f["source_id"] for r in rows) and orgdesign.alone(drawn, f):
            rows.append([str(f.get("label") or near[f["source_id"]]["field"]), near[f["source_id"]]["field"], _bare(f), obj, f["source_id"]])
    def free(r):  # nobody else on this form saves there, and it was not offered to one before: a yes never puts two questions on one field (issue 753)
        mine = next((f for f, of in orgdesign._fields(drawn or {}) if f.get("source_id") == r[4] and orgdesign.guestread.object_of(of, None) == r[3]), None)
        if orgdesign.orgfacts.developer(r[1]).casefold() in orgdesign.samefield.promised(drawn or {}, mine, r[3]):
            return False
        return not any(_bare(f) == r[1] and orgdesign.guestread.object_of(of, None) == r[3] and f.get("source_id") != r[4] for f, of in orgdesign._fields(drawn or {}))
    rows = [r for n, r in enumerate(rows) if free(r) and not any((x[1], x[3]) == (r[1], r[3]) for x in rows[:n])]
    return {"name": str(read.get("name_taken") or (_name(drawn) if read.get("same_name") else "")), "fields": rows}


def _spoken(name: str) -> str:
    return re.sub(r"__c$", "", str(name).replace("*__", "")).replace("_", " ")


def take(plan: dict, found: dict, choices=None, left: list | None = None) -> dict:
    """The plan with what the yes gave: its name, and each question on the org's own field, with that field's choices where they were read (`choices(object, field)`) and every
    rule on it compared with the value the org saves for the same choice. `left` gets each rule whose choice the org's field does not surely have: [row, where it stands, its value, the org's
    choices]; the caller then keeps the plan it had."""
    import checked
    import orgdesign
    import picklists
    same, controller = orgdesign.design("samechoice"), orgdesign.design("controller")
    held = [c for c in plan.get("components") or [] if isinstance(c, dict) and isinstance(c.get("checked"), dict) and not checked.problem(c, c["checked"].get("by"), checked.component_basis(plan, c))]
    if found["name"]:
        plan["template"]["Name"] = found["name"]
    for row in found["fields"]:
        was, obj = row[1], row[3]
        for field, of in [x for x in _at(plan, row) if _bare(x[0]) == row[2] and x[0].get("new_field")]:
            old, field["field"] = field["field"], ("*__" if str(field["field"]).startswith("*__") else "") + was
            field.pop("new_field"), field.pop("meaning_check", None), field.pop("add_values", None)
            offered = choices(obj, was) if choices and picklists.is_choice(field) else None
            if offered == [] and any(m.get("source_id") == row[4] and m.get("kind") == "near" for m in plan.get("library_matches") or [] if isinstance(m, dict)):
                offered = None  # the library offered it, since it has every choice of this question
            controller.follow(plan, field, old)
            if offered is None:
                continue
            theirs = not same.takes(field, offered)  # one it does not have: the form shows the field's own list
            if left is not None:
                left += [[row, at, value, [name for _, name in offered]] for at, value in same.unsure(plan, field, offered, theirs=theirs)]
            same.settle(plan, field, offered, theirs=theirs)
    for c in held if found["fields"] else []:  # checked as it was drawn: the same questions on another field of the same kind is no new design
        c["checked"] = checked.stamp(c["checked"]["by"], checked.component_basis(plan, c))
    return plan


def not_moved(left: list) -> str:
    """Why an offered field was not taken, in the reply's words: each rule that needs a new value, and what it can be."""
    out = []
    for row in {json.dumps(r[0]): r[0] for r in left}.values():
        rules = list(dict.fromkeys((at, value) for r, at, value, _ in left if r == row))
        there = next(names for r, _, _, names in left if r == row)
        which = "; ".join(f"the rule on {at} looks for \"{value}\"" for at, value in rules[:5]) + (f"; and {len(rules) - 5} more" if len(rules) > 5 else "")
        out.append(f"I did not put {row[0]} on your org's field {row[1]}: {which}, and " + (f"none of that field's choices is surely the same one ({', '.join(there[:12])}{', ...' if len(there) > 12 else ''}). "
                   f"Tell me which of them each of these rules should look for" if there else "I could not read that field's choices. Tell me the choice each of these rules should look for")
                   + f", and I use {row[1]}. This question makes the new field {row[2]} instead.")
    return " ".join(out)


def into_build(path, plan: dict, name: str | None, uses: list, drawn: dict | None, lines) -> tuple[dict, list[str], str]:
    """(the plan with the name and the fields they gave, what else it changes from the canvas, why an offered field was not taken). A field that was not offered is an error: which are, is said.
    `lines(plan, before)`: canvasdrift's, against the canvas with the same put on it."""
    import orgdesign
    import orgfacts
    from sforg import BuildError
    offers, fields = asked(drawn or plan)["fields"], []
    for said in uses:
        mine = " ".join(said.split()).casefold()
        rows = [r for r in offers if mine in {x.casefold() for x in (r[1], _spoken(r[1]), r[0])}]
        if len(rows) != 1:
            raise BuildError(f"Nothing was built: {said} is not one field the reply offered in place of a new one. It offered: {', '.join(f'{r[1]} for {r[0]}' for r in offers) or 'none'}.")
        fields += rows
    found = {"name": " ".join(str(name or "").split())[:80], "fields": fields}
    facts = orgfacts.as_read(path.parent) if fields else None
    choices = lambda obj, field: orgdesign._choices(facts, obj, field) if facts else []  # noqa: E731  [] when nobody could read them
    before, left = json.dumps(plan, sort_keys=True), []
    taken = take(json.loads(json.dumps(plan)), found, choices, left)
    if left:  # a rule on it compares with a choice that field does not have
        found, taken = {**found, "fields": []}, take(json.loads(json.dumps(plan)), {**found, "fields": []})
    if json.dumps(taken, sort_keys=True) != before:
        path.write_text(json.dumps(taken, indent=1, ensure_ascii=False))
    return taken, lines(taken, take(json.loads(json.dumps(drawn)), found, choices) if drawn else None), not_moved(left) if left else ""
