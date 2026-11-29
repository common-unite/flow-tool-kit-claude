"""The field-fit check: a question goes on an existing or packaged field only when that field genuinely fits it.

A packaged generic or spare field (a Text Question slot, a Yes/No Question, a scale such as Frequency Question) is used
only when its type, its picklist values and its meaning all match the question. Otherwise the plan proposes a new field
(`new_field: true`), which build-template creates after one yes, so the question is in the draft. The meaning is the
designer's judgement; this check catches what can be read: the field's type against the question's control, and the
field's values against the question's options. A donation frequency (One time, Monthly, Yearly) on a Never to Always
Frequency Question field fails here: the live form would show the wrong choices.

Where a field's type and values come from:

* the plan field's own `field_type` and `field_values`, read from the org when the design was made (they win, because an
  org can add values to a field);
* else, for a packaged Form Submission field, form-migrate's list of the package's fields (found beside this skill).

A field neither names is not checked. Python 3 standard library only.
"""
from __future__ import annotations

import functools
import json
import pathlib
import re
import sys

from . import conditions

N = "FlowToolKit__"
SKILL_DIR = pathlib.Path(__file__).resolve().parents[2]
PACKAGED_LIST = ("scripts", "formmigrate", "data", "form-submission-fields.json")
# Scale fields draw their own packaged scale and ignore the options a form gives them, so the question must ask exactly it
SCALE = re.compile(r"^(?:Agreement|Satisfaction|Frequency|Importance|Likelihood|Confidence|Ease|Usefulness|Familiarity|"
                   r"Expectations|Change|Scale)_Question_\d+__c$|^Rating_\d+__c$", re.I)
# The field types each control can save into. A control left out here is not checked
CONTROL_TYPES = {
    "Picklist": {"Picklist"},
    "MultiPicklist": {"MultiselectPicklist"},
    "Checkbox": {"Checkbox"},
    "NumberInput": {"Number", "Currency", "Percent"},
    "DateInput": {"Date", "DateTime", "Time"},
}
TYPE_WORDS = {"Picklist": "a single-choice picklist", "MultiselectPicklist": "a multi-select picklist", "Checkbox": "a checkbox"}


@functools.lru_cache(maxsize=1)
def packaged() -> dict:
    """{bare field name: {"type", "values"}} for the package's Form Submission fields, or {} when form-migrate is not found."""
    sys.path.insert(0, str(SKILL_DIR / "_shared" / "lib"))
    try:
        import siblings
        folder = pathlib.Path(siblings.find(str(SKILL_DIR), "form-migrate", markers=["/".join(PACKAGED_LIST)]))
        rows = json.loads(folder.joinpath(*PACKAGED_LIST).read_text()).get("fields") or []
    except Exception:  # noqa: BLE001 - no list to read means nothing to check against, never a failed design
        return {}
    return {bare(r["name"]).lower(): {"type": r.get("type"), "values": r.get("picklistValues")} for r in rows if r.get("name")}


def bare(name: str | None) -> str:
    return str(name or "").replace("*__", N).removeprefix(N)


def known(field: dict, obj: str | None) -> dict:
    """The field's type and values: the plan's own reading of the org first, else the package's list for Form Submission."""
    own = {"type": field.get("field_type"), "values": field.get("field_values")}
    if own["type"] or own["values"]:
        return own
    if bare(obj or "Form_Submission__c").lower() != "form_submission__c" or not str(field.get("field") or "").replace("*__", N).startswith(N):
        return {}
    return packaged().get(bare(field.get("field")).lower(), {})


def fit_problems(where: str, field: dict, obj: str | None = None) -> list[str]:
    """Why an existing field does not fit the question, or [] when it does (or nothing is known about it)."""
    if field.get("new_field") or not field.get("field") or field.get("status") == "gap":
        return []
    info = known(field, obj)
    if not info:
        return []
    name, control, kind = field["field"], field.get("control"), info.get("type")
    allowed = CONTROL_TYPES.get(control)
    if kind and allowed and kind not in allowed:
        return [f"{where}: {name} is {TYPE_WORDS.get(kind, 'a ' + kind)} field, which a {control} question cannot save into; use a field of the "
                "question's own type, or propose a new field (new_field: true)"]
    values = info.get("values")
    if control not in ("Picklist", "MultiPicklist") or not values:
        return []
    planned = [str(o["value"]) for o in conditions.options_of(field)]
    offered = {str(v).casefold() for v in values}
    unfit = [v for v in planned if v.casefold() not in offered]
    scale = SCALE.match(bare(name))
    if unfit or (scale and {v.casefold() for v in planned} != offered):
        reason = (f"its options {', '.join(unfit)} are not among them" if unfit else
                  "it is a scale field, which always draws its whole scale, and the question asks only part of it")
        return [f"{where}: {name} offers {', '.join(str(v) for v in values)}, and {reason}. A packaged field is used only when its type, "
                "values and meaning match the question: use a field whose values are the question's, or propose a new field (new_field: true)"]
    return []
