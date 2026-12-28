"""What Flow Tool Kit does to a form because of our own write is ours, and no edit of somebody else (issue 826).

A change that put a section between two others stopped itself after the yes: the package gave the section below it the next number in the same second, and that new time was taken for an
administrator's edit. The package's own triggers, read in it (Form_Page, Form_Page_Section, FormTemplatePageSections_Utility, FormTemplatePage_Utility, Recalculate_Positions_Invocable):

    a section is put on a page, taken off it, or gets another number    every section of that page is numbered again from 1, and the page is saved; of two with one number, the one saved last is first
    a page is put on a form, taken off it, or gets another number       every page of the form is numbered again from 1, the same way
    a page is made                                                     it comes with one section, the package's own

So a record with a new time is ours only when both hold: these rules, run over our own writes, save it (`saved_again`), and, read whole once more, nothing on it is another than it was at the
question but its number, which is the one those rules give it (`other_than_its_place`). The same user in the same second is no proof: another edit can be both. A person's edit still stops it.

Python 3 standard library only.
"""
from __future__ import annotations

import chatbuild as cb

N = "FlowToolKit__"  # chatbuild reads this file first
PLACE, PAGE_OF = f"{N}Position__c", f"{N}Form_Template_Page__c"
OBJECTS = (f"{N}Form_Template_Page__c", f"{N}Form_Template_Page_Section__c")
KEY, STEP, FORM = "renumbered", "renumbered", "the form"  # its pages are all on one
NEVER = {"Id", "attributes", "SystemModstamp", PLACE, f"{N}ExternalId__c"}  # the package writes a section's own Id in the last one with every save
WHAT = "Checking that only the place of these changed"


def short(value) -> str:
    return str(value or "")[:15]


def as_it_was(there: dict, writes: list) -> dict:
    """What the watch keeps of the form at the question, when a write of this change makes the package number anything again: where each page and section stood, and each whole."""
    if not any(r["kind"] == "create" or PLACE in r["body"] for r in writes if r.get("object") in OBJECTS and r["kind"] != "read"):
        return {}
    rows = [(obj, r) for obj, kind in ((cb.PAGE, "pages"), (cb.SECTION, "sections")) for r in there.get(kind) or []]
    return {short(r["Id"]): {"object": obj, "on": short(r.get(PAGE_OF)) if obj == cb.SECTION else FORM, "row": {k: v for k, v in r.items() if k.endswith("__c") or k in NEVER}} for obj, r in rows}


def _calls(state: dict) -> list[list[dict]]:
    """The pages and sections written so far, call by call, in order: records of one call are numbered again once."""
    went = {step: n for n, steps in enumerate((state.get("together") or {}).get("went") or []) for step in steps}
    out: list = []
    for step in state["done"]:
        r = next((x for x in state["requests"] if x["step"] == step), {})
        if r.get("object") not in OBJECTS or r["kind"] == "read":
            continue
        if out and step in went and went[step] == went.get(out[-1][-1]["step"]):
            out[-1].append(r)
        else:
            out.append([r])
    return out


def saved_again(state: dict, was: dict) -> dict:
    """{a record: the number it has now}, of each the package saved because of the writes so far. A page whose sections were numbered is saved too."""
    form = {i: [x["object"], x["on"], float(x["row"].get(PLACE) or 0), str(x["row"].get("SystemModstamp") or "")] for i, x in was.items()}
    out, turn = set(), 0
    for call in _calls(state):
        turn += 1
        again: list = []
        for r in call:
            obj, body = r["object"], cb.fill(r["body"], state["ids"])
            record = short(state["ids"].get(r["step"]) if r["kind"] == "create" else cb.target_id(state, r))
            new = record not in form
            old = form.setdefault(record, [obj, short(body.get(PAGE_OF)) if obj == cb.SECTION else FORM, 1.0, ""])
            place = max(float(body[PLACE] or 0), 0.0) if PLACE in body else old[2]
            if new or place != old[2]:
                again.append((obj, old[1]))
            old[2], old[3] = place, f"~{turn:06d}"  # after every time an org gives
        for obj, on in dict.fromkeys(again):
            beside = sorted(((i, x) for i, x in form.items() if x[:2] == [obj, on]), key=lambda x: x[1][3], reverse=True)
            for n, (record, x) in enumerate(sorted(beside, key=lambda x: x[1][2]), 1):
                if x[2] != n:
                    x[2], x[3] = float(n), f"~{turn:06d}+"
                    out.add(record)
            out |= {on} if obj == cb.SECTION else set()
    return {i: form[i][2] for i in out if i in form}


def places(state: dict, obj: str, moved: list) -> list[tuple]:
    """[(a step, its number, what it is)]: these, which are out of their place, and each beside them, all to be written in one call. Written alone, one would have the number of another until the package
    numbers them, and it goes before that one. What is on the form and not in the design goes after the rest."""
    ids, was = state["ids"], {i: x for i, x in (state.get("as_it_was") or {}).items() if x["object"] == obj}
    sent = [r for r in state["requests"] if r.get("object") == obj and r["kind"] != "read" and r["step"] in state["done"]]
    of = {short(ids.get(r["step"]) if r["kind"] == "create" else cb.target_id(state, r)): r for r in sent}
    on = lambda i: was[i]["on"] if i in was else short(cb.fill(of[i]["body"], ids).get(PAGE_OF)) if obj == cb.SECTION else FORM  # noqa: E731
    mine = {i for i, r in of.items() if r["step"] in moved}
    out, past, stay = [], len(was) + len(of), {short(x.get("id")) for x in state.get("stay") or []}
    for i in [*of, *(i for i in was if i not in of)]:
        if i not in mine and on(i) not in {on(m) for m in mine}:
            continue
        place = cb.fill(of[i]["body"], ids).get(PLACE) if i in of else past + len(out) if i in stay else None
        place = was[i]["row"].get(PLACE) if place is None and i in was else place
        if place is None:
            continue
        step = of[i]["step"] if i in of else f"{cb.LEVELS[obj]}:beside:{i}"
        ids.setdefault(step, was[i]["row"]["Id"] if i in was else ids.get(step))
        out.append((step, place, cb.title(of[i]) if i in of else f"The {cb.LEVELS[obj]} beside it"))
    return out


def came_with(state: dict, added: set, found: list) -> set:
    """Of these new sections, the one the package puts on each page this change made, before it is looked up."""
    if "sections/made" in state["done"]:
        return set()
    made = {short(state["ids"].get(r["step"])) for r in state["requests"] if r.get("object") == cb.PAGE and r["kind"] == "create" and r["step"] in state["done"]}
    on: dict = {}
    for row in found:
        if short(row.get(PAGE_OF)) in made:
            on.setdefault(short(row.get(PAGE_OF)), []).append(short(row.get("Id")))
    return {rows[0] for rows in on.values() if len(rows) == 1} & added


def look(state: dict, records: list, stamps: dict, was: dict) -> None:
    """These are read whole once more, right after the watch and in one message with its other answers still to come: what the package did, or somebody's work."""
    places = saved_again(state, was)
    for obj in OBJECTS:
        mine = [i for i in records if was[i]["object"] == obj]
        if not mine:
            continue
        step = f"{STEP}:{cb.LEVELS[obj]}"
        state["requests"] = [r for r in state["requests"] if r["step"] != step]
        state["done"] = [s for s in state["done"] if s != step]
        fields = sorted({k for i in mine for k in was[i]["row"] if k.endswith("__c")} | {PLACE})
        request = {**cb.read(step, f"SELECT Id, SystemModstamp, {', '.join(fields)} FROM {obj} WHERE Id IN ({cb.quoted(sorted(was[i]['row']['Id'] for i in mine))})", step,
                             "Flow Tool Kit gave these their new place because of my own change; nothing else on them changed."), "what": WHAT,
                   KEY: {i: {"place": places[i], "stamp": stamps[i]} for i in mine}}
        at = max(n for n, r in enumerate(state["requests"]) if "unmoved" in r or KEY in r) + 1
        state["requests"].insert(at, request)


def _unlike(obj: str, key: str, was, now) -> bool:
    import formchange
    return not (cb.same_field(obj, key, was, now) or obj == cb.SECTION and cb.blank(was) and cb.same(now, formchange.SECTION_DEFAULTS.get(key)))


def other_than_its_place(state: dict, request: dict, found: list) -> list[str]:
    """What stops it: each record somebody changed. The others are taken as they are now, so the change goes on under its yes."""
    rows, watched = {short(r.get("Id")): r for r in found}, {i: x for r in state["requests"] for i, x in (r.get("unmoved") or {}).items()}
    was, out = state["as_it_was"], []
    for record, x in request[KEY].items():
        now, then = rows.get(record), was[record]
        if now and float(now.get(PLACE) or 0) == x["place"] and not any(_unlike(then["object"], k, v, now.get(k)) for k, v in then["row"].items() if k not in NEVER):
            watched[record]["stamp"] = str(now.get("SystemModstamp") or "")
            continue
        out.append(f"{watched[record]['what']} {'was changed' if now else 'is not there any more'}")
        state["moved"] = [*(state.get("moved") or []), record]
    return out
