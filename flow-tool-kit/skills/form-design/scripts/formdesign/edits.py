"""The fixes a draw_plan.py run applies to plan.json before it checks and draws (--edits), so every error the last run
listed is corrected, rechecked and drawn in one command.

An edit names one place in the plan by its path, written as the errors write it, and does one thing there:

    {"at": "pages[0].sections[1].Header_Subtitle__c", "set": "Tell us who you are."}     create or replace a value
    {"at": "pages[0].sections[1].Header_Subtitle__c", "remove": true}                    take a key or a list item out
    {"at": "dropped", "append": {"source_id": "tfa_9", "reason": "A spam timer"}}        add to a list (made when missing)

A list item is its index, counted from 0, or a key it holds: `pages[0].sections[1].fields[source_id=tfa_12].required`.
A value that is a sentence stands in quotes, as JSON writes it: `questions[ask="Which weeks [of July]?"]`.
A path that starts at a field's own id, `field[tfa_12].required`, finds that field (or repeater column) wherever it is.
Edits apply in order. All of them apply or none does: one that cannot be applied stops the run before anything is written.
"""
from __future__ import annotations

import copy
import difflib
import json
import pathlib
import re
import sys

from . import conditions

STEP = re.compile(r"""\.?([^.\[\]]+)|\[((?:[\w-]+=)"(?:[^"\\]|\\.)*"|[^\]]*)\]""")
ACTIONS = ("set", "append", "remove")
NAMED = "its name"
NAMES = ("key", "component", "source_id", "id", "name", "Title__c", "Header_Title__c", "Page_Label__c", "label")  # what an item of a list is called, the first that fits


class EditError(ValueError):
    """Edits that cannot be read or applied."""


def load(source: str) -> list:
    """The edits from a file, from the command's own input when the name is `-`, or the JSON itself, as a printed command gives it."""
    try:
        edits = json.loads(source if source.lstrip()[:1] in ("[", "{") else sys.stdin.read() if source == "-" else pathlib.Path(source).read_text())
    except (OSError, ValueError) as exc:
        raise EditError(f"the edits could not be read as JSON: {exc}")
    if isinstance(edits, dict):
        edits = [edits]
    if not isinstance(edits, list) or not edits or not all(isinstance(e, dict) for e in edits):
        raise EditError('the edits are a JSON list of {"at": path, "set" or "append": value, or "remove": true}')
    return edits


def steps(path: str) -> list:
    """`pages[0].fields[source_id=q1].label` as ["pages", 0, "fields", ("source_id", "q1"), "label"]."""
    out, end = [], 0
    for match in STEP.finditer(path):
        if match.start() != end:
            break
        end = match.end()
        key, inside = match.groups()
        if key is not None:
            out.append(key)
        elif re.fullmatch(r"\d+", inside):
            out.append(int(inside))
        elif "=" in inside:
            key, value = inside.split("=", 1)
            out.append((key, json.loads(value) if re.fullmatch(r'"(?:[^"\\]|\\.)*"', value) else value))
        elif out == ["field"]:
            out.append(("source_id", inside))
        elif re.fullmatch(r"[\w #.-]+", inside) and out:
            out.append((NAMED, inside))  # components[p1s1]: an item by the name it goes by (issue 776)
        else:
            raise EditError(f"{path!r}: [{inside}] is neither a number nor key=value")
    if not out or end != len(path):
        raise EditError(f"{path!r} is not a path (pages[0].sections[1].Header_Subtitle__c)")
    return out


def _index(items: list, step, path: str) -> int:
    if isinstance(step, int):
        if step >= len(items):
            raise EditError(f"{path!r}: there is no item {step}, the list holds {len(items)}")
        return step
    if not isinstance(step, tuple):
        raise EditError(f"{path!r}: {step!r} is inside a list, so name the item first ([0] or [key=value])")
    if step[0] == NAMED:
        hits = ([i for i, item in enumerate(items) if isinstance(item, dict) and str(item.get(k)) == step[1]] for k in NAMES)
        found = next((h for h in hits if h), [])
        if len(found) != 1:
            here = [next((f"[{k}={item[k]}]" for k in NAMES if item.get(k)), f"[{n}]") for n, item in enumerate(items) if isinstance(item, dict)]
            raise EditError(f"{path!r}: {step[1]!r} names {len(found)} items of the list, not one. It holds {', '.join(here[:12]) or 'nothing'}")
        return found[0]
    found = [i for i, item in enumerate(items) if isinstance(item, dict) and str(item.get(step[0])) == step[1]]
    if len(found) != 1:
        raise EditError(f"{path!r}: {'='.join(step)} names {len(found)} items of the list, not one")
    return found[0]


def _next(value, step, path: str):
    if isinstance(value, list):
        return value[_index(value, step, path)]
    if not isinstance(value, dict) or not isinstance(step, str):
        raise EditError(f"{path!r}: {step!r} is not a place in the plan")
    if step not in value:
        raise EditError(f"{path!r}: there is no {step!r} there; it holds {', '.join(sorted(value)) or 'nothing'}")
    return value[step]


def _field(plan: dict, source_id: str, path: str) -> tuple[list, int]:
    """The list that holds the one field or repeater column with this source id, and its index in it."""
    holders = [s.get("fields") or [] for p in plan.get("pages") or [] for s in p.get("sections") or []]
    holders += [(f.get("repeater") or {}).get("columns") or [] for _, _, f in conditions.iter_fields(plan)]
    found = [(h, i) for h in holders for i, item in enumerate(h) if isinstance(item, dict) and item.get("source_id") == source_id]
    if not found:  # its words on the form, when one question alone has them
        found = [(h, i) for h in holders for i, item in enumerate(h) if isinstance(item, dict) and str(item.get("label") or "").strip().casefold() == source_id.strip().casefold()]
    if len(found) != 1:
        there = [f"{item['source_id']} ({item.get('label')})" for h in holders for item in h if isinstance(item, dict) and item.get("source_id")]
        near = difflib.get_close_matches(source_id.casefold(), [x.casefold() for x in there], n=5, cutoff=0.3)
        some = [x for x in there if x.casefold() in near] or there[:12]
        raise EditError(f"{path!r}: {len(found) or 'no'} question{'s have' if len(found) > 1 else ' has'} the id {source_id!r}. {'The nearest' if near else 'There are'}: {', '.join(some) or 'none'}")
    return found[0]


def locate(plan: dict, edit: dict) -> tuple[str, list]:
    """(what the edit does, [(the list or object, the index or key in it)] from the first it names to the place it changes): the one reading of a path."""
    path, actions = edit.get("at"), [k for k in ACTIONS if k in edit]
    if not isinstance(path, str) or len(actions) != 1 or set(edit) - {"at", *ACTIONS} or ("remove" in edit and edit["remove"] is not True):
        raise EditError(f'{json.dumps(edit)[:120]} needs "at" and one of "set": value, "append": value or "remove": true')
    where, value, trail = steps(path), plan, []
    if where[0] == "field" and len(where) > 1 and isinstance(where[1], tuple):
        value, index = _field(plan, where[1][1], path)
        where = [index, *where[2:]]
    for n, step in enumerate(where):
        there = _next(value, step, path) if n < len(where) - 1 else None
        trail.append((value, _index(value, step, path) if isinstance(value, list) else step))
        value = there
    return actions[0], trail


def _apply(plan: dict, edit: dict) -> str:
    action, trail = locate(plan, edit)
    path, (value, last) = edit["at"], trail[-1]
    if action == "append":
        target = value.setdefault(last, []) if isinstance(value, dict) and isinstance(last, str) else _next(value, last, path)
        if not isinstance(target, list):
            raise EditError(f"{path!r} is not a list, so nothing can be added to it")
        target.append(edit["append"])
        return f"{path}: added an item"
    if action == "remove":
        _next(value, last, path)  # says what is there when it is not
        del value[last]
        return f"{path}: removed"
    if not isinstance(value, list) and (not isinstance(value, dict) or not isinstance(last, str)):
        raise EditError(f"{path!r}: {last!r} is not a place in the plan")
    value[last] = edit["set"]
    return f"{path}: set"


def apply(plan: dict, edits: list) -> tuple[dict, list[str]]:
    """The plan with every edit applied, and one line per edit. The plan given is never changed: when one edit cannot be
    applied, none is."""
    out, lines = copy.deepcopy(plan), []
    for n, edit in enumerate(edits, 1):
        try:
            lines.append(_apply(out, edit))
        except EditError as exc:
            raise EditError(f"edit {n} of {len(edits)}: {exc}")
    return out, lines
