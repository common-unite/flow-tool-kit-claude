"""The edits of a refused list that do work, so one edit nobody can make never costs the rest a try each (issue 754).

A live chat sent the same change four times: each refusal named an error, and the next list was a guess. When the checks refuse a list, each edit is
left out in turn and the rest checked the way the draw checks them. The first list that passes is written beside the plan, and the edit it is without is named.

Python 3 standard library only.
"""
from __future__ import annotations

import collections
import copy
import re

from . import conditions, edits, keptasked

MOST = 16  # a longer list is a rewrite of the plan, and each try is a whole check


def working(plan: dict, given: list, faults) -> tuple[list, list]:
    """(the edits that pass together, those left out), or ([], []) when no such list is found. `faults(edits)` gives the errors of a list."""
    if not 1 < len(given) <= MOST:
        return [], []
    numbered = list(enumerate(given))
    tries = [[x for x in numbered if x[0] != n] for n, _ in reversed(numbered)]  # an edit that rests on an earlier one goes first
    for kept in tries:
        if _same(plan, given, kept) and not _faults(faults, kept):
            return _split(given, kept)
    kept = []
    for x in numbered:  # more than one of them: each is added to those that work
        if not _faults(faults, [*kept, x]):
            kept.append(x)
    return _split(given, kept) if kept and _same(plan, given, kept) else ([], [])


def left_out(given: list, works: list, without: list, faults) -> list[str]:
    """A line for each edit the list is without: its number, what it does, where, and why, never the value it holds (an edit can hold an answer or a token)."""
    out = []
    for edit in without:
        n = next(n for n, x in enumerate(given, 1) if x is edit)
        what = next((k for k in ("set", "append", "remove") if k in edit), "change")
        errors = _faults(faults, [(0, x) for x in [*works, edit]])
        out.append(f"edit {n} of {len(given)}, {what} {edit.get('at')}: {_without_values(errors[0], edit) if errors else 'the checks refuse it beside the others'}")
    return out


def _leaves(value) -> list[str]:
    if isinstance(value, (dict, list)):
        return [x for v in (value.values() if isinstance(value, dict) else value) for x in _leaves(v)]
    return [] if value is None or isinstance(value, bool) else [str(value)]


def _without_values(reason: str, edit: dict) -> str:
    """The reason with none of the edit's own values in it, whole or cut."""
    held = sorted({x for k in ("set", "append") for x in _leaves(edit.get(k)) if len(x) > 2}, key=len, reverse=True)
    for value in held:
        reason = reason.replace(value, "…")
    low = reason.casefold()
    pieces = (value.casefold()[n:n + 6] for value in held for n in range(max(1, len(value) - 5)))
    return "a check of the design refuses it, named in the errors above" if any(piece in low for piece in pieces) else re.sub(r"\s+", " ", reason)


def _split(given: list, kept: list) -> tuple[list, list]:
    numbers = {n for n, _ in kept}
    return [edit for _, edit in kept], [edit for n, edit in enumerate(given) if n not in numbers]


def _faults(faults, kept: list) -> list:
    try:
        return faults([copy.deepcopy(edit) for _, edit in kept])
    except edits.EditError as exc:
        return [str(exc)]


def _asked(plan: dict) -> collections.Counter:
    return collections.Counter(str(f["source_id"]) for _, _, f in conditions.iter_fields(plan) if f.get("source_id"))


def _same(plan: dict, given: list, kept: list) -> bool:
    """Each edit left in changes the thing it changed in the whole list: "fields[0]" is another question once one before it is not moved."""
    try:
        meant, here = keptasked._targets(plan, list(enumerate(given))), keptasked._targets(plan, kept)
        whole, part = (_asked(edits.apply(plan, some)[0]) for some in (given, [edit for _, edit in kept]))
    except (edits.EditError, KeyError, TypeError, IndexError):
        return False
    if any(part[i] != whole[i] and part[i] != 1 for i in {*whole, *part, *_asked(plan)}):
        return False  # half of a move: the question would be on the form twice, or not at all
    return all(here[n] == meant[n] for n, _ in kept)
