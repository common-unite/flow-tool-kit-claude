"""A form that is in the org is drawn for a change with nothing reset that the change does not name (issue 779).

Every draw puts the house defaults and the form's own principles on the whole plan. On a form that is built, that is a change of the live form nobody asked for: "make the phone optional" put seven questions on
rows of their own. So the plan is held beside three others: as it was before the edits (`before`), with them (`edited`), and as the rules settle the edited one (`settled`):

    a value the edits changed       as the rules settle it
    a value they did not            as it was, whatever the rules make of it
    a question the edits added      whole, as the rules settle it, and so is one whose field or control they changed: its width and settings go by that
    something only the rules added  kept when it comes with the edits (the new answer's place in the submission map), not when the rules add it without them too, and never how the live form's steps look
    pages, sections, questions      those of the edited plan, in its order

What the plan keeps of itself (notes, principles, what was asked) is as settled. Python 3 standard library only.
"""
from __future__ import annotations

import copy

MADE_OF = ("field", "object", "control", "variant", "component_type")  # another one is another question
OWN_NOTES = {"build", "ledger", "spec", "notes", "questions", "decisions", "dropped", "gaps", "principles", "keep", "canvas_url", "library_matches", "brand_board", "intake", "drawn", "asked",
             "asked_pages", "changes_from_source", "corrected", "page_split", "unsettled_rules", "suggestions", "images", "images_from_kit", "at_first", "past_limit", "which", "left_out"}
STEPS = ("Stage_Indicator_Type__c", "Stage_Mode_Layout__c")  # how its steps look: a page more is no reason to change it (issue 830)
NONE = object()


def _known(row) -> str | None:
    """What a page, a section, a question or a component is known by."""
    if not isinstance(row, dict):
        return None
    if isinstance(row.get("sections"), list):
        return "page:" + str(next((s.get("component") for s in row["sections"] if s.get("component")), row.get("Page_Label__c")))
    if row.get("source_id") or row.get("asked_id"):
        return f"question:{row.get('source_id') or row.get('asked_id')}"
    if "fields" in row and ("component" in row or "Title__c" in row or "Header_Title__c" in row):
        return f"section:{row.get('component') or row.get('Header_Title__c') or row.get('Title__c')}"
    return f"key:{row['key']}" if row.get("key") else None


def _by_name(rows) -> dict | None:
    """{its name: the row}, or None for a list whose rows have none, or share one: that list is one value."""
    if not isinstance(rows, list) or not rows:
        return {} if rows == [] else None
    names = [_known(x) for x in rows]
    return dict(zip(names, rows)) if None not in names and len(set(names)) == len(names) else None


def _another(before: dict, edited: dict) -> bool:
    return "control" in edited and any(before.get(k) != edited.get(k) for k in MADE_OF)


def _value(before, edited, settled, alone):
    """alone: what the rules make of the plan without the edits."""
    if edited is NONE:
        return settled if before is NONE and settled is not NONE and alone is NONE else NONE
    if settled is NONE:
        return edited if edited == before else NONE  # the edits changed it, and the rules take it away
    if all(isinstance(x, dict) for x in (before, edited, settled)):
        if _another(before, edited):
            return settled
        alone = alone if isinstance(alone, dict) else {}
        found = {k: _value(before.get(k, NONE), edited.get(k, NONE), settled.get(k, NONE), alone.get(k, NONE)) for k in [*edited, *(k for k in settled if k not in edited)]}
        return {k: v for k, v in found.items() if v is not NONE}
    rows = [_by_name(x) for x in (before, edited, settled)]
    if all(x is not None for x in rows) and rows[1]:
        was, now, made = rows
        without = _by_name(alone) or {}
        return [_value(was.get(k, NONE), row, made.get(k, row), without.get(k, NONE)) if k in was else made.get(k, row) for k, row in now.items()]
    return edited if edited == before else settled


def keep(before: dict, edited: dict, settled: dict, alone: dict) -> dict:
    """The plan that is drawn and built: `settled`, with everything the edits did not change as it was."""
    out = {}
    for key in [*settled, *(k for k in edited if k not in settled)]:
        found = settled.get(key, NONE) if key in OWN_NOTES else _value(*(x.get(key, NONE) for x in (before, edited, settled, alone)))
        if found is not NONE:
            out[key] = copy.deepcopy(found)
    for key in STEPS:
        if isinstance(out.get("template"), dict) and key not in (edited.get("template") or {}):
            out["template"].pop(key, None)
    return out
