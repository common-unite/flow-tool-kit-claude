"""The edits of a plan with those taken out that took a question off the form (issue 741).

A question the person sees in the source stays on the form. A live chat dropped five of them in a list of 46 edits, and the whole list was refused
with only the rule for a reason. The refusal now says where each question is and what shows it, and the list without those edits is written beside
the plan, checked. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re

from . import conditions, edits, planrules

FILE = "edits-corrected.json"


def _held(plan: dict) -> dict:
    return {str(f.get("source_id")): (page, section, f) for page, section, f in conditions.iter_fields(plan) if f.get("source_id")}


def _taken(plan: dict, ir: dict | None) -> list[str]:
    return [m[1] for m in (re.match(r"dropped (\S+) ", p) for p in planrules.dropped_visible_problems(plan, ir)) if m and not m[1].startswith("'")]


MARK = "\0id"  # a plan's own key is never this


def _marked(node, name: str):
    """A copy of this part of a plan with a name on every object in it, so one that moves up a list is still the same one."""
    if isinstance(node, dict):
        return {**{k: _marked(v, f"{name}/{k}") for k, v in node.items()}, MARK: name}
    return [_marked(v, f"{name}/{n}") for n, v in enumerate(node)] if isinstance(node, list) else node


def _target(plan: dict, edit: dict) -> tuple:
    """What an edit changes, by name: the object it is on, or the nearest one around it with the way from there and what is there now."""
    trail = edits.locate(plan, edit)[1]
    value, last = trail[-1]
    there = value[last] if isinstance(value, list) or last in value else None
    if isinstance(there, dict):
        return (there[MARK],)
    way: list = []
    for holder, key in reversed(trail):
        way.insert(0, key)
        if isinstance(holder, dict):
            return holder[MARK], *way, None if isinstance(there, list) else json.dumps(there)
    raise edits.EditError(f"{edit['at']}: no object holds it")


def _targets(plan: dict, given: list) -> dict:
    """{the edit's place in the whole list: what it changes}, each edit applied before the next one is read. `given`: [(place, edit)]."""
    now, out = _marked(plan, "plan"), {}
    for n, edit in given:
        out[n] = _target(now, edit)
        now = edits.apply(now, [{k: _marked(v, f"edit {n}") if k in ("set", "append") else v for k, v in edit.items()}])[0]
    return out


def without(plan: dict, given: list, ir: dict | None) -> tuple[list | None, list[str]]:
    """(the edits that leave every question on the form, or None when they cannot be told apart; what to do about each question)."""
    try:
        after = edits.apply(plan, given)[0]
    except edits.EditError:
        return None, []
    gone = [i for i in _taken(after, ir) if i in _held(plan)]
    if not gone:
        return None, []
    out = []
    for i in gone:
        _, section, field = _held(plan)[i]
        rules = [str(r.get("label")) for r in (field.get("condition"), section.get("condition")) if isinstance(r, dict) and r.get("label")]
        out.append(f"FIX: leave out each edit that drops or removes {i} {field.get('label')!r}: it stays in {section.get('Header_Title__c') or section.get('Title__c') or 'its section'!r}, "
                   + (f"shown when: {' and '.join(rules)}" if rules else "shown to everyone, and the reply says when your original shows it"))
    kept, now, fixed = [], plan, plan  # the plan as the whole list leaves it so far, and as the edits left in do
    try:
        for n, edit in enumerate(given):
            then = edits.apply(now, [edit])[0]
            lost = any(i in _held(now) and i not in _held(then) for i in gone)
            named = edit.get("at") == "dropped" and isinstance(edit.get("append"), dict) and str(edit["append"].get("source_id")) in gone
            now = then
            if lost or named:
                continue
            after = edits.apply(fixed, [edit])[0]
            if any(i in _held(fixed) and i not in _held(after) for i in gone):
                continue  # it took out a section or page the list had emptied, which holds them again
            kept.append((n, edit))
            fixed = after
        # Written only when each edit left in changes the very thing it changed in the whole list: "fields[0]" is another question once one is back
        meant, here = _targets(plan, list(enumerate(given))), _targets(plan, kept)
        same = kept and all(here[n] == meant[n] for n, _ in kept) and set(gone) <= set(_held(fixed)) and not _taken(fixed, ir)
        return ([edit for _, edit in kept] if same else None), out
    except (edits.EditError, KeyError, TypeError, IndexError):
        return None, out


def write(folder: pathlib.Path, kept: list) -> pathlib.Path:
    path = folder / FILE
    path.write_text(json.dumps(kept, indent=1, ensure_ascii=False) + "\n")
    return path
