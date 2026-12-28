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

A choice an otherwise fitting field lacks is named, and the plan records it in `add_values`: the form shows it only once the
field has it (Setup, or Claude Code's deploy; chat cannot add one to Form Submission or a packaged field). Where it goes depends on the field: a global value set's value (`value_set`) goes in the set, which build-template asks for
on its own, naming every field that uses it; a value the field has and the record type lacks (`field_values`, `record_type_values`) is offered to the record type only. A field
that offers none of the planned choices, and a scale field, never fit, whatever `add_values` says.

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
# A typed answer never saves on these, and a question a person answers never on the submission's own fields (issue 656: an
# account's name typed into the Account lookup, "Membership Status" on the submission's Status)
TYPED = ("TextInput", "TextArea", "FormattedInput", "RichTextInput")
NEVER_TYPED = {"Picklist": "a picklist", "MultiselectPicklist": "a multi-select picklist", "Checkbox": "a checkbox", "Lookup": "a lookup"}
TYPE_WORDS = {"Picklist": "a single-choice picklist", "MultiselectPicklist": "a multi-select picklist", "Checkbox": "a checkbox"}


@functools.lru_cache(maxsize=1)
def packaged_rows() -> tuple:
    """The package's Form Submission fields as form-migrate lists them (name, label, type, picklistValues), or () when it is not found."""
    _SHARED_LIB = SKILL_DIR.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
    _SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
    sys.path.insert(0, str(_SHARED_LIB))
    try:
        import siblings
        folder = pathlib.Path(siblings.find(str(SKILL_DIR), "form-migrate", markers=["/".join(PACKAGED_LIST)]))
        return tuple(r for r in json.loads(folder.joinpath(*PACKAGED_LIST).read_text()).get("fields") or [] if r.get("name"))
    except Exception:  # noqa: BLE001 - no list to read means nothing to check against, never a failed design
        return ()


@functools.lru_cache(maxsize=1)
def packaged() -> dict:
    """{bare field name: {"type", "values"}} for the package's Form Submission fields, or {} when form-migrate is not found."""
    return {bare(r["name"]).lower(): {"type": r.get("type"), "values": r.get("picklistValues")} for r in packaged_rows()}


def choices(row: dict) -> list[tuple[str, str]]:
    """[(what a packaged field stores, what it shows)] of its list: a language is stored as a code (issue 826: a form that offers "Danish" got a new field, for the code in this list)."""
    values = [str(v) for v in row.get("picklistValues") or []]
    return list(zip(values, map(str, row.get("picklistLabels") or values)))


def system_fields() -> frozenset:
    """The submission's own fields no question saves on: the field ladder's list (shared/lib/fieldmeaning.py)."""
    packaged_rows()  # puts the plugin's shared/lib on the path
    import fieldmeaning
    return frozenset(fieldmeaning.PLUMBING)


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


def misfit(control: str | None, name: str | None) -> bool:
    """A packaged Form Submission field this control's answer can never save on."""
    info = packaged().get(bare(name).lower()) or {}
    return control in TYPED and info.get("type") in NEVER_TYPED


def add_problem(where: str, field: dict, name: str, values: list, planned: list[str], unfit: list[str]) -> list[str]:
    """What an otherwise fitting field still needs for its planned choices, or [] when the plan records every one of them.
    A value is added to the field, or only offered to the record type when the field has it and the record type does not."""
    listed = json.dumps
    offered = {str(v).casefold(): str(v) for v in values}
    held = field.get("record_type_values")
    if held is not None and not field.get("field_values"):
        return [f"{where}: record_type_values is read together with field_values. Record the values {name} itself has, so a value only the record "
                "type lacks is told from one the field lacks"]
    held = None if held is None else {str(v).casefold() for v in held}
    hidden = [v for v in planned if held is not None and v.casefold() in offered and v.casefold() not in held]
    needed = unfit + hidden
    known = {v.casefold() for v in needed} | (set(offered) if field.get("field_values") else set())  # added since, and read: newfields.py drops it
    over = [str(v) for v in field.get("add_values") or [] if str(v).casefold() not in known]
    if over:  # adding a value the field has, in another case too, makes a second one
        spelled = [{"label": v, "value": offered[v.casefold()]} for v in over if v.casefold() in offered and offered[v.casefold()] != v]
        return [f"{where}: add_values lists {', '.join(over)}, which {name} already has or the question does not offer (it has "
                f"{', '.join(str(v) for v in values)}). List only {listed(needed, ensure_ascii=False)}"
                + (f", and write the field's own spelling in the options: {listed(spelled, ensure_ascii=False)}" if spelled else "")
                + ". When the org lacks a value the package has, record the org's own values in field_values; when only the record type the form "
                "uses lacks it, record that one's in record_type_values too"]
    added = {str(v).casefold() for v in field.get("add_values") or []}
    to_field, to_type = [v for v in unfit if v.casefold() not in added], [v for v in hidden if v.casefold() not in added]
    if not to_field and not to_type:
        return []
    said = []
    if to_field:
        why = {True: " It is a restricted picklist, so the org refuses any value that is not on it.",
               False: " It is not restricted, so the org would save the value, but a form offers only the values the field has."}
        it = "it" if len(to_field) == 1 else "them"
        # In a global value set the field's file holds only the set's name: the value goes in the set, and the build asks for it on its own
        said.append(f"its options {', '.join(to_field)} are not among them.{why.get(field.get('restricted'), '')} Add {it} to "
                    + (f"the global value set {field['value_set']}, never in the field's file. That changes every field that uses the set, so say in the "
                       f"plan that {it if it == 'it' else 'they'} would go there: build-template asks for that on its own, naming every one of those fields, "
                       "and nothing is asked in the draft" if field.get("value_set") else "the field and to the record type the form uses"))
    if to_type:
        said.append(f"its options {', '.join(to_type)} are on the field and not on the record type the form uses, so the form would not show "
                    f"{'it' if len(to_type) == 1 else 'them'}. Offer {'it' if len(to_type) == 1 else 'them'} to that record type (the field stays as it is)")
    return [f"{where}: {name} offers {', '.join(str(v) for v in values)}, and {'. And '.join(said)}: record \"add_values\": "
            f"{listed(needed, ensure_ascii=False)} on the question and say it under the draft as an assumption (it is never a question"
            + ("). " if to_field and field.get("value_set") else "; build-template lists it in its one ask). Or use a field whose values are the "
               "question's, or propose a new field (new_field: true). ") + "Never another value in its place"]


def fit_problems(where: str, field: dict, obj: str | None = None) -> list[str]:
    """Why an existing field does not fit the question, or [] when it does (or nothing is known about it)."""
    if field.get("new_field") or not field.get("field") or field.get("status") == "gap":
        return []
    own = bare(field["field"])
    if (field.get("source_id") and field.get("control") != "Lookup" and str(field["field"]).replace("*__", N).startswith(N)
            and bare(obj or "Form_Submission__c").lower() == "form_submission__c" and own in system_fields()):
        return [f"{where}: {field['field']} is the submission's own field, which the package fills (its status, its links to records), "
                f"never an answer to {field.get('label')!r}; use a field of that meaning, or propose a new field (new_field: true)"]
    info = known(field, obj)
    if not info:
        return []
    name, control, kind = field["field"], field.get("control"), info.get("type")
    if control in TYPED and kind in NEVER_TYPED:
        return [f"{where}: {name} is {NEVER_TYPED[kind]} field, and {field.get('label')!r} is typed freely; use a field of the question's own "
                "type, or propose a new field (new_field: true)"]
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
    if not scale and len(unfit) < len(planned):  # the field fits; what it or its record type lacks is added, never swapped
        problem = add_problem(where, field, name, values, planned, unfit)
        if problem or unfit:
            return problem
    if unfit or (scale and {v.casefold() for v in planned} != offered):
        reason = (f"its options {', '.join(unfit)} are not among them" if unfit else
                  "it is a scale field, which always draws its whole scale, and the question asks only part of it")
        return [f"{where}: {name} offers {', '.join(str(v) for v in values)}, and {reason}. A packaged field is used only when its type, "
                "values and meaning match the question: use a field whose values are the question's, or propose a new field (new_field: true)"]
    return []
