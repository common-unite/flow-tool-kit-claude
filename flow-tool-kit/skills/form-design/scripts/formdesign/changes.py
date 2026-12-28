"""What a chat writes for a change of a drawn design, as the edits the plan takes (issue 828).

A move, a new question and a rule were put together by hand from the plan, and a chat looked in the scripts for each. Each is one line now, worked out here before anything else reads the list:

    {"at": "field[grade]", "after": "field[phone]"}                                          a move, in its section or to another
    {"at": "pages[0].sections[2]", "show_when": "Date of birth = under 18"}                   a rule, in the words a spec has for one
    {"at": "pages[0].sections[1]", "add": {"label": "Swim level", "type": "select", "options": ["Beginner", "Advanced"], "after": "Grade"}}      a new question (new_question.py)
    {"new_page": ...}, {"page": "Review", "before": "Address"}                                a page that comes or moves (pageedits.py)

And a setting that is none is refused with those there are: `title` on a section was written, changed nothing, and the run said that it was applied.
Python 3 standard library only.
"""
from __future__ import annotations

import difflib
import functools
import json
import pathlib

from . import askedfor, edits, planrules, replycheck
import pageedits  # the shared lib is on the path through planrules

SHAPES = """A change is one JSON list, each line of it one of these:
  {"at": "field[<id>].label", "set": "<new words>"}     (required true or false, help, options ["A", "B"], widths [desktop, tablet, phone] of 12)
  {"at": "field[<id>]", "remove": true}     (or a section or a page, by its path)
  {"at": "field[<id>]", "after": "field[<id>]"}     (a move; after a section's path: first in that section; after null: first in its own. A section moves the same way)
  {"at": "pages[0].sections[1]", "add": {"label": "<its words>", "type": "<kind>", "after": "<a label>", "required": false}}     (a new question, its field and control worked out here; kinds: %s)
  {"at": "field[<id>]", "show_when": "<a question's label> = <its answer, or an age such as under 18>"}     (or a section or a page, by its path; null: always shown)
%s
Every id and path: %s"""
# What a person would call a setting, by the name it has here
CALLED = {"question": {"title": "label", "name": "label", "text": "label", "choices": "options", "type": "control", "width": "widths", "help_text": "help", "rule": "condition"},
          "section": {"title": "Header_Title__c", "subtitle": "Header_Subtitle__c", "name": "Header_Title__c", "label": "Header_Title__c", "icon": "Header_Icon_Name__c", "text": "rich_text",
                      "frame": "Section_Frame__c", "questions": "fields", "rule": "condition"},
          "page": {"title": "Page_Label__c", "name": "Page_Label__c", "label": "Page_Label__c", "description": "Description__c", "button": "Button_Label__c", "text": "Details__c", "rule": "condition"}}
LISTS = {"options": '["A", "B"]', "widths": "[6, 6, 12]"}


def shapes(command: str) -> str:
    """The lines an edits list is made of. `command`: the one that prints every id and path."""
    import new_question  # beside this folder's parent, which every caller runs from
    return SHAPES % (", ".join(new_question.TYPES), pageedits.shapes("  "), command)


def next_change(command: str, listing: str) -> list[str]:
    """After a draw: the one command for whatever they ask to change, comments on the canvas among it (issues 311 and 828)."""
    return ["CHANGES. When they ask for one, or to apply their comments (first read every open one on the canvas, in one call): all of it in one list, in one command:",
            f"{command} <<'EDITS'", "[<each change>]", "EDITS", shapes(listing),
            "Mark as resolved only a comment that was sent to you, once it is applied. One that is only pinned stays open: try no call on it, and say that they close it themselves when they have checked it."]


@functools.lru_cache(None)
def _read_here(key: str) -> bool:
    """Whether any script of the plugin has a word for this setting: one that none has changes nothing."""
    skills = pathlib.Path(__file__).resolve().parents[3]
    return any(f'"{key}"' in path.read_text(encoding="utf-8", errors="ignore") for path in skills.glob("*/scripts/**/*.py"))


def _kind(plan: dict, part) -> str | None:
    for page in plan.get("pages") or []:
        if page is part:
            return "page"
        for section in page.get("sections") or []:
            if section is part:
                return "section"
            if any(f is part for f in section.get("fields") or []):
                return "question"
    return None


def _setting(plan: dict, edit: dict) -> None:
    """Refuses a setting that a question, a section or a page has none of, and a value of the wrong shape: neither changes the form, and nothing said so."""
    action, trail = edits.locate(plan, edit)
    part, key = trail[-1]
    kind = _kind(plan, part) if isinstance(part, dict) else None
    if not kind or not isinstance(key, str) or action == "remove":
        return
    if key not in part and not key.endswith("__c") and (key in CALLED[kind] or not _read_here(key)):
        known = sorted({*askedfor.KEYS["field" if kind == "question" else kind], *CALLED[kind].values()})
        near = CALLED[kind].get(key) or next(iter(difflib.get_close_matches(key, known, n=1, cutoff=0.7)), "")
        raise edits.EditError(f"{edit['at']!r}: a {kind} has no setting {key!r}{f', it is {near!r} here' if near else ''}. What it takes: {', '.join(known)}")
    if action == "set" and key in LISTS and edit["set"] is not None and not isinstance(edit["set"], list):
        raise edits.EditError(f"{edit['at']!r}: {key} is a list, such as {LISTS[key]}, not {type(edit['set']).__name__ if not isinstance(edit['set'], str) else 'one piece of text'}")


def _rule(plan: dict, edit: dict) -> dict:
    """The show rule a line names, written as the spec's own "show when" is."""
    import spec_plan  # beside this folder's parent, as new_question
    part = edits.locate(plan, {"at": edit["at"], "remove": True})[1][-1]
    part = part[0][part[1]]
    if not _kind(plan, part):
        raise edits.EditError(f"{edit['at']!r} is no question, section or page, so it has no rule")
    if edit["show_when"] is None:
        return {"at": f"{edit['at']}.condition", **({"remove": True} if part.get("condition") else {"set": None})}
    errors: list = []
    when = spec_plan.parse_when(f"show when {edit['show_when']}", 0, errors)
    fields = {f.get("source_id"): (s, f) for page in plan.get("pages") or [] for s in page.get("sections") or [] for f in s.get("fields") or [] if f.get("source_id")}
    rule = spec_plan.condition(when, fields, 0, errors) if when else None
    if rule is None:
        raise edits.EditError(f"{edit['at']!r}: " + "; ".join(str(x).split("\n")[0].removeprefix("line 0: ") for x in errors))
    return {"at": f"{edit['at']}.condition", "set": rule}


TAKEN_OUT = "taken out in a change of the design"  # why a question is not on the form, in `dropped`


def _dropped(plan: dict, edit: dict, given: list, source: set) -> list[dict]:
    """The source's questions a taken-out part asks, in `dropped` as the person's own word ("theirs"): the draw refuses one that is in neither place, or dropped by anyone else, so "take the T-shirt size out" failed as it is printed."""
    try:
        home, key = edits.locate(plan, edit)[1][-1]
    except edits.EditError:
        return []
    part, there = home[key], {d.get("source_id") for d in plan.get("dropped") or [] if isinstance(d, dict)}
    placed = json.dumps([e for e in given if e is not edit])  # moved by hand, or dropped with a reason of its own, in the same list
    asks = [f for s in part.get("sections") or [part] for f in s.get("fields") or [s]] if isinstance(part, dict) and _kind(plan, part) else []
    return [{"at": "dropped", "append": {"source_id": f["source_id"], "label": str(f.get("label") or ""), "reason": TAKEN_OUT, "theirs": True}} for f in asks if f.get("source_id") in source and f["source_id"] not in there and json.dumps(f["source_id"]) not in placed]


def _way(node, wanted: list, at: str = "") -> str | None:
    """The path of this very list in the plan."""
    if node is wanted:
        return at
    for key, value in node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ():
        if isinstance(value, (dict, list)) and (found := _way(value, wanted, f"{at}[{key}]" if isinstance(node, list) else f"{at}.{key}" if at else key)) is not None:
            return found
    return None


def _move(plan: dict, edit: dict) -> list[dict]:
    """The question (or section) out of its list, and the list it goes in written again with it."""
    home, n = edits.locate(plan, {"at": edit["at"], "remove": True})[1][-1]
    if not isinstance(home, list):
        raise edits.EditError(f"{edit['at']!r} is no question, section or page, so it has no place to move from")
    moved, to, at = home[n], home, 0
    if edit["after"] is not None:
        if not isinstance(edit["after"], str):
            raise edits.EditError(f"{edit['at']!r}: \"after\" is the path of what it goes right after, such as \"field[phone]\", or null for first in its section")
        holder, m = edits.locate(plan, {"at": edit["after"], "remove": True})[1][-1]
        other = holder[m]
        if other is moved:
            raise edits.EditError(f"{edit['at']!r}: it cannot go after itself")
        inside = {"question": "fields", "section": "sections"}.get(_kind(plan, moved) or "")
        if isinstance(holder, list) and _kind(plan, other) == _kind(plan, moved):
            to, at = holder, m + 1
        elif inside and isinstance(other, dict) and isinstance(other.get(inside), list):
            to = other[inside]  # after a section's own path: first in it
        else:
            raise edits.EditError(f"{edit['at']!r} cannot go after {edit['after']!r}: a question goes after a question, or first in a section; a section after a section, or first on a page")
    if to is home:
        rest = [x for x in home if x is not moved]
        return [{"at": _way(plan, home), "set": [*rest[:at - (n < at)], moved, *rest[at - (n < at):]]}]
    return [{"at": edit["at"], "remove": True}, {"at": _way(plan, to), "set": [*to[:at], moved, *to[at:]]}]


def _section(plan: dict, place) -> str:
    """A section's path, also for its title, as build-template's changes name one: that stopped with a bare "'Parent'"."""
    if place in plan or not isinstance(place, str) or place.startswith("pages["):
        return place
    there = {f"pages[{p}].sections[{n}]": str(s.get("Header_Title__c") or s.get("Title__c") or "") for p, page in enumerate(plan["pages"]) for n, s in enumerate(page.get("sections") or [])}
    found = [path for path, title in there.items() if title.strip().lower() == place.strip().lower()]
    if len(found) != 1:
        raise edits.EditError(f"{place!r} is {'the title of more than one section' if found else 'no section of this form'}. They are: {'; '.join(f'{path} {title}' for path, title in there.items())}")
    return found[0]


def native(plan: dict, given: list, folder: pathlib.Path) -> list:
    """The same list in the edits the plan takes. Raises edits.EditError, with what there is, for one that names nothing."""
    out, now, theirs = [], plan, replycheck.first_sent(folder / "design")  # from the first reply on, what is taken out is the person's word (issue 776)
    source = {f.get("id") for f in (planrules.load_ir(plan, folder) or {}).get("fields") or []} if theirs else set()
    for n, edit in enumerate(given, 1):
        try:
            if pageedits.is_one(edit):
                out.append(edit)
                continue
            if pageedits.tried(edit) and set(edit) - {"at", *edits.ACTIONS, "after", "show_when"}:
                raise edits.EditError(f"a page is added or moved like this:\n{pageedits.shapes()}")
            if set(edit) in ({"at", "add"}, {"section", "add"}) and isinstance(edit["add"], dict):
                out.append({"section": _section(plan, edit.get("at") or edit["section"]), "add": edit["add"]})
                continue
            made = _move(now, edit) if set(edit) == {"at", "after"} else [_rule(now, edit)] if set(edit) == {"at", "show_when"} else [edit, *(_dropped(now, edit, given, source) if theirs and edit.get("remove") is True else [])]
            for one in made:
                _setting(now, one)
                now = edits.apply(now, [one])[0]
        except edits.EditError as why:
            why = str(why).split("edit 1 of 1: ", 1)[-1]
            raise edits.EditError(f"edit {n} of {len(given)}: {why}" if len(given) > 1 else why) from None
        out += made
    if any("add" in x or pageedits.is_one(x) for x in out):
        import new_question
        try:
            return new_question.as_edits(plan, out, folder)
        except new_question.Unplaced as why:
            raise edits.EditError(str(why)) from None
    return out
