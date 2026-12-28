"""What the person asked to change on a drawn design, kept on the plan and held on every later draw (issue 754).

A live chat put phone and email on one row; the widths it wrote were the house's own, so the org's one-column principle took them for
untouched and wrote them over, and the reply said the change was made. An edit of a drawn plan is now recorded in ``plan["asked"]``:

    {"what": "field", "id": "phone_2", "key": "widths", "value": [6, 6, 12], "name": "Phone"}

``what`` is field, section or page; ``order`` rows hold the questions of a section, or the sections of a page, in the order asked, with those the
person moved in (``moved``). ``named``: an edit of the last list named this very value. ``was`` is what the first ask of a thing found there. A part with no id of its own, or one another part has too, is given one that
stays (``asked_id``), so an ask never lands on another part or loses its own when a field is chosen or a section is moved. ``holds``
is what the house rules and the org's principles ask before they write; ``restore`` runs after all of them, so a rule nobody taught
this keeps the edit too. A later edit of the same thing takes the first one's place. asboard.py reads the boards against these rows.

Python 3 standard library only.
"""
from __future__ import annotations

import collections
import copy
import json

from . import edits as editing
from . import planrules
import addressparts  # the shared lib is on the path through planrules
import reusedcomponent  # the shared lib is on the path through planrules
from reusedcomponent import by_default

FIELD_KEYS = ("label", "label_hidden", "help", "helpTextDisplay", "placeholder", "control", "variant", "columns", "widths", "required", "read_only", "options",
              "attestation_text")
SECTION_KEYS = ("Header_Title__c", "Header_Subtitle__c", "Header_Style__c", "Header_Icon_Name__c", "Show_Header__c", "Section_Frame__c", "rich_text",
                "rich_text_collapsed", "columns")
PAGE_KEYS = ("Page_Label__c", "Description__c", "Details__c", "Button_Label__c")
LAID_OUT = ("widths", "control", "variant", "columns", "help", "options", "attestation_text")  # what a reused component decides beside its words
KEYS = {"field": FIELD_KEYS, "section": SECTION_KEYS, "page": PAGE_KEYS}
# Taken away, these stay away; any other key taken out goes back to what the run writes there
STAYS_OUT = {"help", "placeholder", "Header_Title__c", "Header_Subtitle__c", "Header_Icon_Name__c", "rich_text", "rich_text_collapsed", "Description__c", "Details__c"}
SAID = "changed by an edit, in the review"
SAID_BEFORE = "changed on the person's word, in the review"  # in a plan drawn before issue 785, read and never written


def labels(options) -> list[str]:
    return [str(o.get("label") if isinstance(o, dict) else o) for o in options or []]


def field_id(field: dict) -> str:
    """Which question this is: the one id the boards, the checks and the asks know it by."""
    return str(field.get("asked_id") or field.get("source_id") or field.get("field") or field.get("label") or "")


def section_id(section: dict) -> str:
    return str(section.get("asked_id") or section.get("component") or section.get("Header_Title__c") or section.get("Title__c") or "")


def page_id(page: dict) -> str:
    """A page by its first section, which it keeps when it is renamed or another page goes in before it."""
    return str(page.get("asked_id") or next((section_id(s) for s in page.get("sections") or []), page.get("Page_Label__c") or ""))


def title_of(section: dict) -> str:
    return str(section.get("Header_Title__c") or section.get("Title__c") or "a section")


def parts(plan: dict):
    """(what, its id, the part) of every page, section and question."""
    for page in planrules.pages(plan):
        yield "page", page_id(page), page
        for section in page.get("sections") or []:
            yield "section", section_id(section), section
            for field in section.get("fields") or []:
                yield "field", field_id(field), field


def _own(what: str, part: dict) -> str:
    """The id a part has without a given one."""
    return {"field": field_id, "section": section_id, "page": page_id}[what]({k: v for k, v in part.items() if k != "asked_id"})


def stamped(plan: dict) -> dict:
    """A copy in which every part keeps its id through the edits, and no two have the same."""
    out = copy.deepcopy(plan)
    every = [(what, part, _own(what, part)) for what, _, part in parts(out)]
    taken = {(what, part["asked_id"]) for what, part, _ in every if part.get("asked_id")}
    for what, part, own in every:
        if part.get("asked_id") or not own:
            continue
        ident, n = own, 2
        while (what, ident) in taken:
            ident, n = f"{own}#{n}", n + 1
        taken.add((what, ident))
        if what == "page" or ident != own or own != str(part.get("source_id" if what == "field" else "component") or ""):
            part["asked_id"] = ident
    return out


def _restamp(before: dict, plan: dict) -> dict:
    """`plan` with the ids an edit left behind: a page or a section sent whole comes back without them, so two text blocks with no title were one, and the order
    the person asked for could not be found on the board (issue 769). Each takes the id of the part it was, by what it holds."""
    bare = lambda part: json.dumps({k: v for k, v in part.items() if k != "asked_id"}, sort_keys=True)  # noqa: E731
    was: dict = {}
    for what, _, part in parts(before):
        if part.get("asked_id") and what != "page":
            was.setdefault((what, bare(part)), []).append(part["asked_id"])
    every = [(what, part, _own(what, part)) for what, _, part in parts(plan) if what != "page"]
    taken = {(what, part["asked_id"]) for what, part, _ in every if part.get("asked_id")}
    for what, part, own in every:
        if part.get("asked_id") or not own:
            continue
        ident = next((i for i in was.get((what, bare(part)), []) if (what, i) not in taken), None)
        if ident is None and sum((w, o) == (what, own) for w, _, o in every) > 1 and own != str(part.get("component") or part.get("source_id") or ""):
            ident = next(i for i in (own, *(f"{own}#{n}" for n in range(2, len(every) + 2))) if (what, i) not in taken)
        if ident:
            part["asked_id"] = ident
            taken.add((what, ident))
    return plan


def _unstamp(plan: dict) -> None:
    """Only what an ask rests on keeps a given id, and the parts that would be taken for it."""
    held = {(r["what"], r["id"]) for r in rows(plan)} | {(("field" if r["what"] == "section" else "section"), i) for r in rows(plan) if r["key"] == "order" for i in r["value"]}
    for what, ident, part in list(parts(plan)):
        if part.get("asked_id") and (what, ident) not in held and (what, _own(what, part)) not in held:
            part.pop("asked_id")


def off(plan: dict) -> set:
    """(what, id) of each part that is not drawn now because nobody could answer it (emptybox.py): what was asked of it waits with it."""
    out = set()
    for box in plan.get("left_off") or []:
        out |= {("section", section_id(box["section"])), *(("field", field_id(f)) for f in box["section"].get("fields") or [])}
        out |= {("page", box["page"]["asked_id"])} if box["page"].get("asked_id") else set()
    return out - {(what, ident) for what, ident, _ in parts(plan)}


def find(plan: dict, what: str, ident: str) -> dict | None:
    if what == "page":  # its own id, else whichever section comes first on it now
        own = next((p for p in planrules.pages(plan) if p.get("asked_id") == ident), None)
        return own or next((p for p in planrules.pages(plan) if ident in ([section_id(s) for s in p.get("sections") or []] or [page_id(p)])), None)
    found = [part for kind, i, part in parts(plan) if kind == what and i == ident]
    return found[0] if len(found) == 1 else None


def rows(plan: dict) -> list[dict]:
    return [r for r in plan.get("asked") or [] if isinstance(r, dict) and r.get("what") and r.get("key")]


def holds(plan: dict, what: str, ident: str, key: str) -> bool:
    """The person set this, so no house rule and no principle of the org writes over it."""
    return any(r["what"] == what and r["id"] == ident and (r["key"] == key or key == "Show_Header__c" and r["key"] == "Header_Title__c" and r["value"])
               for r in rows(plan))


def touched(plan: dict, section: dict) -> bool:
    """The person asked for something on this section, or for its place: it stays a section."""
    ident = section_id(section)
    return any(r["what"] == "section" and r["id"] == ident or r["what"] == "page" and r["key"] == "order" and ident in r["value"] for r in rows(plan))


def grouped(plan: dict, section: dict) -> bool:
    """The person put this section's questions in it, in this order: nothing joins, splits or sorts it."""
    return holds(plan, "section", section_id(section), "order")


def _name(what: str, part: dict) -> str:
    return str(part.get("Page_Label__c") or "a page") if what == "page" else title_of(part) if what == "section" else str(part.get("label") or part.get("field") or "a question")


def _homes(plan: dict) -> dict:
    return {field_id(f): section_id(s) for p in planrules.pages(plan) for s in p.get("sections") or [] for f in s.get("fields") or []}


def _changed(before: dict, after: dict, direct: tuple | None, found: dict, unlike: tuple = ()) -> list[dict]:
    """The rows one edit makes: every value it changed, and the one its path names even where it writes what was there already. `found` is the plan
    as the whole list found it: a move is one edit that takes a question out and another that puts it in. `unlike`: the values it writes that the canvas shows otherwise."""
    was, homes = {}, _homes(found)
    for what, ident, part in [*parts(before), *(x for x in parts(found) if x[0] == "field")]:
        was.setdefault((what, ident), part)
    for page in planrules.pages(after):  # a page written again whole: the one it was, by the sections it still holds
        if ("page", page_id(page)) in was:
            continue
        here = [section_id(s) for s in page.get("sections") or []]
        old = max(planrules.pages(before), key=lambda p: sum(section_id(s) in here for s in p.get("sections") or []), default=None)
        if old is not None and any(section_id(s) in here for s in old.get("sections") or []):
            was[("page", page_id(page))] = old
    out = []
    for what, ident, part in parts(after):
        old = was.get((what, ident))
        if not ident or old is None:
            continue
        for key in KEYS[what]:
            named = direct == (what, ident, key) or (what, ident, key) in unlike
            swapped = key == "variant" and part.get("control") != old.get("control")  # a control is asked for with the look it is given
            if part.get(key) != old.get(key) or named or swapped:
                out.append({"what": what, "id": ident, "key": key, "value": copy.deepcopy(part.get(key)), "name": _name(what, old), "out": key not in part, "was": copy.deepcopy(old.get(key)),
                            **({"named": True} if named else {})})
        if what == "page":
            here, there = ([section_id(s) for s in p.get("sections") or []] for p in (part, old))
            if direct and direct[0] == "page" and direct[1] != ident:
                direct = direct if direct[1] not in there else (direct[0], ident, direct[2])
            both = [i for i in here if ("section", i) in was]
            if [i for i in both if i in there] != [i for i in there if i in both] or any(i not in there for i in both):
                out.append({"what": what, "id": ident, "key": "order", "value": here, "name": _name(what, part), "was": there, "moved": [i for i in both if i not in there]})
        elif what == "section":
            here, there = ([field_id(f) for f in p.get("fields") or []] for p in (part, old))
            moved_in = [i for i in here if i not in there and i in homes]
            if [i for i in here if i in there] != [i for i in there if i in here] or moved_in:
                out.append({"what": what, "id": ident, "key": "order", "value": here, "name": _name(what, part), "was": there, "moved": moved_in})
    known = {(what, ident) for what, ident, _ in parts(before)}
    for page in planrules.pages(after):  # a section the edit made: its questions, new ones and those the form had, stay in it
        for section in page.get("sections") or []:
            here = [field_id(f) for f in section.get("fields") or []]
            if section_id(section) and ("section", section_id(section)) not in known:
                out.append({"what": "section", "id": section_id(section), "key": "order", "value": here, "name": title_of(section), "was": [],
                            "moved": [i for i in here if i in homes], "made": True})
    return out


def _same(key: str, one, other) -> bool:
    """Whether two values of a question's setting read the same on a board."""
    if key == "label":
        return planrules._norm(one) == planrules._norm(other)
    if key == "field":
        return reusedcomponent.bare(one) == reusedcomponent.bare(other)
    return bool(one) == bool(other) if key == "required" or not one and not other else one == other


def _canvas(plan: dict) -> dict:
    """{a question of a section the canvas draws as a component of the org: that question as it is drawn}, by its id; {} where the design's own are what is drawn."""
    keys, own, out = reusedcomponent.shown_as(plan), {field_id(f) for _, f in _questions(plan)}, {}
    for section, f in _questions(reusedcomponent.as_reused(plan)) if keys else []:
        if section.get("component") in keys and (ident := field_id(f)) in own:
            out.setdefault(ident, f)
    return out


def unlike(plan: dict, edit: dict) -> list[tuple]:
    """(what, its id, the key) of each value this edit writes that the canvas shows otherwise, whatever the plan has. A section drawn as a component of the org shows that one's words, marks
    and fields, so "make the phone optional" can write what the design holds already and still be the change that was asked (issue 785: nothing was recorded, the board went on saying
    required, and the reply said the design was updated). A whole section or list of questions written again names none of them: EditError with what to send in its place, unless all it does is put
    the same questions in another order."""
    shown = _canvas(plan) if "set" in edit else {}
    if not shown:
        return []
    holder, key = editing.locate(plan, edit)[1][-1]
    of = {id(f): field_id(f) for _, f in _questions(plan)}
    here = holder[key] if isinstance(holder, list) and isinstance(key, int) and key < len(holder) else None
    if id(holder) in of or id(here) in of:
        ident, values = (of[id(holder)], {key: edit["set"]}) if id(holder) in of else (of[id(here)], edit["set"] if isinstance(edit["set"], dict) else {})
        return [("field", ident, k) for k, v in values.items() if ident in shown and not _same(k, v, shown[ident].get(k))]
    inside = list(_dicts(edit["set"]))
    own = {field_id(f): f for _, f in _questions(plan)}
    was, now = ([json.dumps(f, sort_keys=True) for _, f in _questions(p)] for p in (plan, editing.apply(plan, [edit])[0]))
    if was != now and sorted(was) == sorted(now):
        return []
    for ident, f in shown.items():
        again = next((x for x in inside if "control" in x and f.get("source_id") and x.get("source_id") == f["source_id"]), None)
        some = [k for k in ("label", "required") if again is not None and k in again and _same(k, again[k], own[ident].get(k)) and not _same(k, again[k], f.get(k))]
        if some:
            raise editing.EditError(f"{edit['at']!r} writes a whole part again, and {own[ident].get('label')!r} in it has the design's own {' and '.join(some)}, where the canvas shows "
                                    + " and ".join(f"{f.get('label')!r}" if k == "label" else "required" if f.get("required") else "optional" for k in some)
                                    + ", as the component it reuses has it. Name each value to change with an edit of its own (field[<id>].<key>, or the section's own key), and nothing else changes")
    return []


def unshown(plan: dict, given: list) -> bool:
    """Whether one of these edits writes a value the canvas shows otherwise."""
    now, found = plan, False
    for edit in given:
        found = bool(unlike(now, edit)) or found
        now = editing.apply(now, [edit])[0]
    return found


def _dicts(node):
    if isinstance(node, dict):
        yield node
    for one in node.values() if isinstance(node, dict) else node if isinstance(node, list) else []:
        yield from _dicts(one)


def leave(plan: dict, given: list) -> list[str]:
    """Before edits that save a question of a reused section somewhere else: that section is built new, for a reused component keeps its own field and the canvas would go on showing it."""
    now, out = copy.deepcopy(plan), []
    for edit in given:
        moved, now = [ident for _, ident, key in unlike(now, edit) if key == "field"], editing.apply(now, [edit])[0]
        for ident in moved:
            out += leave_for(plan, ident, next((str(f.get("field")) for _, f in _questions(now) if field_id(f) == ident), ""))
    return out


def leave_for(plan: dict, ident: str, to: str) -> list[str]:
    """The section of this question is built new, when the canvas draws it as a component of the org that saves it in another field than `to`."""
    section = next((s for s, f in _questions(plan) if field_id(f) == ident), {})
    component = next((c for c in plan.get("components") or [] if isinstance(c, dict) and c.get("key") == section.get("component")), {})
    shown = _canvas(plan).get(ident)
    if shown is None or _same("field", shown.get("field"), to):
        return []
    _new(plan, section, component)
    component["asked_new"]["moved"] = [ident]
    return [f"{title_of(section)}: built new, for a question that saves in another field"]


def _new(plan: dict, section: dict, component: dict) -> None:
    match = component["library_match"]
    if by_default(match):
        _keep_marks(plan, section, match)
    match["answer"] = "new"
    component["asked_new"] = {"name": match.get("label") or match["name"]}


def _direct(plan: dict, edit: dict) -> tuple | None:
    """(what, id, key) an edit's path names, for a "set" of one value."""
    if "set" not in edit:
        return None
    trail = editing.locate(plan, edit)[1]
    holder, key = trail[-1]
    return next(((what, ident, key) for what, ident, part in parts(plan) if part is holder and key in KEYS[what]), None)


def named(plan: dict, given: list) -> set:
    """(what, id, key) of each value these edits name by its own path, whether or not they change it: naming it is the person's answer for it."""
    out, now = set(), plan
    for edit in given:
        out.add(_direct(now, edit))
        now = editing.apply(now, [edit])[0]
    return out - {None}


def answers(plan: dict, given: list) -> bool:
    """Whether these edits name what the reply left open: who has to fill in a billing address, or a control it offered. The same value again is an answer too (issue 776)."""
    open_ = {(ident, k) for what, ident, f in parts(plan) if what == "field" for k in (("required",) if f.get("waits_required") else ()) + (("control", "variant") if f.get("asked_control") else ())}
    open_ |= {(str(r.get("id")), k) for r in plan.get("at_first") or [] for k in ("control", "variant")}
    return bool(open_) and any(what == "field" and (ident, key) in open_ for what, ident, key in named(plan, given))


def seen(plan: dict, drawn: bool) -> bool:
    """The design was drawn: before that an edit fixes the run's own draft, and is nobody's word."""
    ledger = plan.get("ledger") or {}
    return bool(ledger.get("first_draw") or "first_draw" not in ledger and (drawn or plan.get("canvas_url")))  # a plan of no spec keeps no times


def record(before: dict, given: list, plan: dict, ir: dict | None = None) -> None:
    """Write on the edited `plan` what its edits asked for. `before` is the design as it was drawn, `stamped`, and `plan` was edited from that."""
    now, made = before, []
    _restamp(before, plan)
    had = {(what, ident): part.get("condition") for what, ident, part in parts(before)}
    for what, ident, part in parts(plan):  # a rule this message asks for is the person's own (planrules.persons_rule)
        if isinstance(part.get("condition"), dict) and part["condition"] != had.get((what, ident)):
            part["condition"]["asked"] = True
    for edit in given:
        direct = _direct(now, edit)
        then = _restamp(before, editing.apply(now, [edit])[0])
        made += _changed(now, then, direct, before, unlike(now, edit))
        now = then
    held = {(r["what"], r["id"], r["key"]): r for r in rows(plan)}
    for row in held.values():
        row.pop("named", None)
    for row in made:
        if row["what"] == "page":  # the name an earlier edit's rows gave this page
            row["id"] = next((i for what, i, _ in held if what == "page" and find(plan, "page", i) is find(plan, "page", row["id"])), row["id"])
        gone, at = row.pop("out", False), (row["what"], row["id"], row["key"])
        first = held.get(at)
        if first is not None:  # what the form itself had there, before the person's first word on it
            row["was"] = first.get("was")
            if row["key"] == "order":
                row["moved"] = list(dict.fromkeys([*(first.get("moved") or []), *row["moved"]]))
                row.update({"made": True} if first.get("made") else {})
        if gone and row["key"] not in STAYS_OUT:
            held.pop(at, None)  # "take it out" is "as the form would have it"
            continue
        held.pop(at, None)
        held[at] = row
    _settle(plan, held)
    _reasons(plan, made, ir)
    count = [len(planrules.pages(p)) for p in (before, plan)]
    if count[0] != count[1]:
        plan["asked_pages"] = {"was": (before.get("asked_pages") or {}).get("was", count[0]), "now": count[1]}
    _unstamp(plan)


def _settle(plan: dict, held: dict) -> None:
    """Only what is still on the form, and one row for a question's place: a later move takes it out of the section it was asked in before."""
    away = off(plan)
    there = {(what, ident) for what, ident, _ in parts(plan)} | away
    kept = [r for (what, ident, _), r in held.items() if find(plan, what, ident) is not None or (what, ident) in away]
    for whole, piece in (("section", "field"), ("page", "section")):
        taken: set = set()
        for row in reversed([r for r in kept if r["key"] == "order" and r["what"] == whole]):
            row["value"] = [i for i in row["value"] if i not in taken and (piece, i) in there]
            row["moved"] = [i for i in row.get("moved") or [] if i in row["value"]]
            taken |= set(row["value"])
    kept = [r for r in kept if r["key"] != "order" or r["value"] or r.get("made")]
    for row in kept:  # a title is on the board only while its header shows, and is kept for when it shows again
        section = find(plan, "section", row["id"]) if row["what"] == "section" and row["key"] in ("Header_Title__c", "Header_Subtitle__c") else None
        row.pop("hidden", None)
        if section is not None and (section.get("Show_Header__c") is False or row["key"] == "Header_Subtitle__c" and not section.get("Header_Title__c")):
            row["hidden"] = True
    if kept:
        plan["asked"] = kept
    else:
        plan.pop("asked", None)


def _reasons(plan: dict, made: list, ir: dict | None) -> None:
    """A question that now reads or is required otherwise than its original says whose word that is, where the checks look for it."""
    source = {str(f.get("id")): f for f in (ir or {}).get("fields") or []}
    for row in made:
        note = {"label": "label_change", "required": "required_change"}.get(row["key"]) if row["what"] == "field" else None
        field = find(plan, "field", row["id"]) if note else None
        theirs = source.get(row["id"])
        if field is None or theirs is None or str(field.get(note) or "").strip():
            continue
        same = planrules._norm(theirs.get("label")) == planrules._norm(field.get("label")) if note == "label_change" else theirs.get("required") in (None, bool(field.get("required")))
        if not same:
            field[note] = SAID


def _plain(value):
    return planrules._norm(str(value).strip(" *"))


# The source check's kinds of difference (sourcecheck.py) an asked change explains, by what was asked
EXPLAINS = {"label": ("label", "label_hidden"), "control": ("control", "variant"), "format": ("control", "variant"), "choices": ("options", "control"),
            "required": ("required",)}


def explains(plan: dict, code: str, about: str) -> bool:
    """A question's difference from the original that is the person's own change: never corrected back, and no fault. What a page or a section differs in is
    matched to its own page or section where it is found (sourcecheck.py), with `row`, `moved` and `turned`."""
    return any(r["what"] == "field" and r["id"] == about and r["key"] in EXPLAINS.get(code.split(".")[0], ()) for r in rows(plan))


def row(plan: dict, what: str, ident: str, key: str) -> dict | None:
    return next((r for r in rows(plan) if (r["what"], r["id"], r["key"]) == (what, ident, key)), None)


def moved(plan: dict, what: str) -> set:
    """The questions ("field"), or the sections, the person moved to where they are now."""
    return {i for r in rows(plan) if r["key"] == "order" and r["what"] == ("section" if what == "field" else "page") for i in r.get("moved") or []}


def turned(plan: dict, what: str, first: str, then: str) -> bool:
    """The person put `then` before `first`, which came in that order until they did."""
    if {first, then} & moved(plan, what):
        return True
    for r in rows(plan):
        was = r.get("was") or []
        if r["key"] == "order" and r["what"] == ("section" if what == "field" else "page") and {first, then} <= set(r["value"]) & set(was):
            return was.index(first) < was.index(then) and r["value"].index(then) < r["value"].index(first)
    return False


def _put(part: dict, row: dict) -> bool:
    value, key = row["value"], row["key"]
    if key == "label" and value and _plain(value) == _plain(part.get(key)):
        return False  # a required mark typed into the words is drawn as the mark
    if key == "attestation_text" and value and _plain(value) == _plain(part.get(key)):
        return False  # and so is a required statement's, which ends with it
    if key == "options" and labels(value) == labels(part.get(key)):
        return False  # the values a choice is saved as are the field's own
    if value is None:
        return part.pop(key, None) is not None
    if part.get(key) == value:
        return False
    part[key] = copy.deepcopy(value)
    return True


def _in_order(now: list, wanted: list, ident) -> list:
    """The list with what was asked in the order asked, in the places those had; what the run put beside them stays where it is."""
    rank = {i: n for n, i in enumerate(wanted)}
    mine = iter(sorted((x for x in now if ident(x) in rank), key=lambda x: rank[ident(x)]))
    return [next(mine) if ident(x) in rank else x for x in now]


def restore(plan: dict) -> list[str]:
    """Every asked value back on the plan, after the rules have run. One line for each that a rule had written over."""
    lines = []
    for row in rows(plan):
        part = find(plan, row["what"], row["id"])
        if part is None:
            continue
        if row["key"] != "order":
            done = _put(part, row)
        else:
            key, ident = ("fields", field_id) if row["what"] == "section" else ("sections", section_id)
            held = _in_order(part.get(key) or [], row["value"], ident)
            done = [id(x) for x in held] != [id(x) for x in part.get(key) or []]
            part[key] = held
        lines += [f"{row['name']}: {row['key']} stays as asked"] if done else []
    return lines


KEPT_SHOWN = "as the canvas showed it: the change was to another part"


def _keep_marks(plan: dict, section: dict, match: dict) -> None:
    """The one thing a section loses when it leaves its component is the required marks the canvas showed (issue 785: radio buttons on one question made a name and a phone optional).
    They are carried across, question by question where the component asks the same one in the same field, and nothing else is: the design's own questions, words, fields, help and
    rules are on the plan already, and stay as they are. One the component splits in two or saves somewhere else is another question there, so its mark says nothing of this one."""
    bare = reusedcomponent.bare
    asks = [q for q in (match.get("holds") or {}).get("questions") or [] if len(q.get("to") or []) == 1 and "required" in q["to"][0] and bare(q["to"][0].get("field")) == bare(q.get("field"))]
    fields = section.get("fields") or []

    def carry(f: dict, required: bool) -> bool:
        if required == bool(f.get("required")) or holds(plan, "field", field_id(f), "required"):
            return False
        f.update(required=required, required_change=KEPT_SHOWN)
        return True
    done = []
    for q in asks:
        f = next((f for f in fields if (f.get("source_id") == q["source_id"] if q.get("source_id") else bare(f.get("field")) == bare(q.get("field")))), None)
        if f is not None and bare(f.get("field")) == bare(q.get("field")) and carry(f, bool(q["to"][0]["required"])):
            done.append(id(f))
    for kind, run in addressparts.groups(fields):  # an address's own row is marked as its parts are, as on the canvas
        whole = next((f for f in run if addressparts.plan_variant(f) == "Address"), None) if kind == "address" else None
        if whole is not None and any(id(f) in done for f in run):
            carry(whole, any(f.get("required") for f in run if f is not whole))


def build_new(plan: dict) -> list[str]:
    """A section that would be drawn as a component of the org which words or requires a question otherwise than the person asked is built
    new instead: what they asked is on the form, every other question of it is the design's own, and the required marks the canvas showed stay. One line for each, and the reply says it (component `asked_new`)."""
    lines, shown = [], _canvas(plan)
    components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            match = (components.get(section.get("component")) or {}).get("library_match") or {}
            if not match.get("name") or match.get("answer"):
                continue
            asked = [f for question in (match.get("holds") or {}).get("questions") or [] if (f := reusedcomponent._entry(section.get("fields") or [], question)) is not None and question.get("to")
                     and (any(k in question["to"][0] and holds(plan, "field", field_id(f), k) and not _same(k, question["to"][0][k], f.get(k)) for k in ("label", "required"))
                          # Its layout, controls, help and choices are its own as well: what was asked of them is on the form only when it is built new
                          or any(holds(plan, "field", field_id(f), k) for k in LAID_OUT))]
            # and what the canvas shows of a question none of its own answers, an address's row over its parts
            asked = asked or [f for f in section.get("fields") or [] if field_id(f) in shown and any(holds(plan, "field", field_id(f), k) and not _same(k, shown[field_id(f)].get(k), f.get(k))
                                                                                                    for k in ("label", "required"))]
            if asked:
                _new(plan, section, components[section["component"]])
                lines.append(f"{title_of(section)}: built new, for the change made to {asked[0].get('label')!r}")
    return lines


HELD = ("label", "label_hidden", "help", "placeholder", "control", "variant", "columns", "widths", "required", "read_only", "options")
FOLLOW = {"control": HELD, "variant": HELD, "options": ("control", "variant", "columns", "widths"), "label": ("label_hidden",)}  # what an ask of one setting may move on that same question


def only_parts(plan: dict, given: list) -> set | None:
    """(what, id, key) of each value these edits set, None when one of them does more than set a value of one question, section or page."""
    out, now = set(), plan
    for edit in given:
        direct = _direct(now, edit)
        if direct is None:
            return None
        out.add(direct)
        now = editing.apply(now, [edit])[0]
    return out


def hold_rest(plan: dict, without: dict, asked: set) -> list[str]:
    """Every setting of a question that this change did not name, back as the design has it without the change (`without`: the same rules on the design before it). The rules read the
    whole form again, and a new word on one question gave the one beside it another width (issue 785). An address is one question: its parts follow its own setting."""
    was = _by_own(without)
    now, kept = {id(f): key for key, f in _by_own(plan).items()}, {c.get("key") for c in plan.get("components") or [] if isinstance(c, dict) and c.get("asked_new")}
    named, lines = {}, []
    for what, ident, key in asked:
        if what == "field":
            named.setdefault(ident, set()).update({key, *FOLLOW.get(key, ())})
    addresses = {section_id(s) for s, f in _questions(plan) if f.get("control") == "Address" and field_id(f) in named}
    for section, f in _questions(plan):
        old = was.get(now.get(id(f)))
        if old is None or f.get("control") == "Address" and section_id(section) in addresses:
            continue
        for key in HELD:
            if key == "required" and section.get("component") in kept:  # the marks the canvas showed of a component that left the form (`_keep_marks`)
                continue
            if key == "required" and old.get("waits_required"):  # held back until the person says whether it stays, by its own rule and on every draw (emptybox.py)
                continue
            if key in named.get(field_id(f), ()) or f.get(key) == old.get(key) or holds(plan, "field", field_id(f), key):
                continue
            if key in old:
                f[key] = copy.deepcopy(old[key])
            else:
                f.pop(key)
            if key in ("label", "required"):  # with why it differs from the source
                f.pop(f"{key}_change", None)
                f.update({f"{key}_change": old[f"{key}_change"]} if old.get(f"{key}_change") else {})
            lines.append(f"{f.get('label')}: {key} stays as it was, for the change named another part")
    return lines


def _by_own(plan: dict) -> dict:
    """{its own id, with its field where two questions share one: the question}, none where that is no answer either: a printed name, a date and a signature the design added have
    one source id between them."""
    every = [f for _, f in _questions(plan)]
    ids = collections.Counter(_own("field", f) for f in every)
    keys = [_own("field", f) if ids[_own("field", f)] == 1 else (_own("field", f), f.get("field")) for f in every]
    return {key: f for key, f in zip(keys, every) if keys.count(key) == 1}


def _questions(plan: dict):
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            yield from ((section, f) for f in section.get("fields") or [])


LAID = {"widths": "width", "control": "control", "variant": "control", "columns": "columns", "help": "help text", "options": "choices", "attestation_text": "statement"}
MOST = 3  # of a kind in one line of the reply


def new_lines(plan: dict) -> list[str]:
    """For the reply: each component of the org a change took off the form, with what that component has and what this design has, read from both as they are now. Nothing is said of how
    they came to differ, nor of the questions that do not (issue 785)."""
    out, parts_ = [], {s.get("component"): s for p in planrules.pages(plan) for s in p.get("sections") or []}
    for c in plan.get("components") or []:
        if not isinstance(c, dict) or not c.get("asked_new") or c.get("key") not in parts_ or c.get("decision") == "reuse":
            continue
        section, block = parts_[c["key"]], f"Your {c['asked_new']['name']}"
        pairs = [(f, q["to"]) for q in ((c.get("library_match") or {}).get("holds") or {}).get("questions") or [] if q.get("to") and (f := reusedcomponent._entry(section.get("fields") or [], q)) is not None]
        said = [f"{title_of(section)} is built new and does not reuse your {c['asked_new']['name']}."]
        for state, other in ((False, True), (True, False)):
            some = [_quoted([_called(f)]) for f, to in pairs if bool(f.get("required")) is other and all("required" in x and bool(x["required"]) is state for x in to)]
            said += [f"{block} has {_some(some)} {_state(state)}; this design has {'it' if len(some) == 1 else 'them'} {_state(other)}."] if some else []
        # Said, for the first reply gives what building it new without a change would do to them (issue 798: a chat then called them optional on the canvas that has them required)
        for state in (True, False):
            stay = [_quoted([_called(f)]) for f, _ in pairs if f.get("required_change") == KEPT_SHOWN and bool(f.get("required")) is state]
            said += [f"{_some(stay)} {'stays' if len(stay) == 1 else 'stay'} {_state(state)}, as the canvas had {'it' if len(stay) == 1 else 'them'}."] if stay else []
        words = [(_quoted([str(x.get("label") or "") for x in to]), _quoted([_called(f)])) for f, to in pairs if all(x.get("label") for x in to) and (len(to) > 1 or not _same("label", to[0]["label"], f.get("label")))]
        said += [f"{block} asks {_some([a for a, _ in words])}; this design asks {_some([b for _, b in words])}."] if words else []
        moved = [(f, to) for f, to in pairs if field_id(f) in (c["asked_new"].get("moved") or []) and not _same("field", to[0].get("field"), f.get("field"))]
        said += [f"{block} saves {_quoted([_called(f)])} in {_spoken(to[0].get('field'))}; this design saves it in {_spoken(f.get('field'))}." for f, to in moved]
        for word in dict.fromkeys(LAID.values()):
            some = [_quoted([_called(f)]) for f, _ in pairs if any(LAID[k] == word and holds(plan, "field", field_id(f), k) for k in LAID)]
            said += [f"This design has its own {word} for {_some(some)}."] if some else []
        out.append(" ".join(said))
    return out


def _called(f: dict) -> str:
    return str(f.get("label") or _spoken(f.get("field"))).strip(" :*")


def _spoken(name) -> str:
    return reusedcomponent.bare(name).removesuffix("__c").replace("_", " ")


def _state(required: bool) -> str:
    return "required" if required else "optional"


def _quoted(names: list) -> str:
    return " and ".join(f"\u201c{x}\u201d" for x in names)


def _some(names: list) -> str:
    """The first few of a list by name, and how many more there are."""
    more = len(names) - MOST
    names = names if more < 1 else [*names[:MOST], f"{more} more"]
    return reusedcomponent.named(names)


def lost(plan: dict, asked: dict) -> bool:
    """The design itself no longer holds what this row asked: a rule wrote over it."""
    now = find(plan, asked["what"], asked["id"]).get(asked["key"])
    same = asked["key"] in ("label", "attestation_text") and _plain(now) == _plain(asked["value"]) or asked["key"] == "options" and labels(now) == labels(asked["value"])
    return not same and json.dumps(now) != json.dumps(asked["value"]) and not (asked["value"] in (None, "", False) and now in (None, "", False))
