"""What a chat can make for a question, known before a reply promises it (issue 705): one new field, or a choice on a field's own list.

A reply said "I can create both" of two new fields, and the build then created one. A street, a city or another part of an address is a text
field of its own (the package's own Street is one), so the build creates it as that (issue 712: the design proposed one the build refused);
the whole address is not one field. Another reply
said a choice cannot be added, took a different one in its place, and changed what an answer means. Both are read from here, by the design's
facts line and by the build. Which kinds of field a chat creates is the org connector standard's table; this is what no kind covers."""
from __future__ import annotations

import re

import addressparts

FORM = "form_submission__c"  # the package gives it record types, and a chat adds no choice to a field of an object that has them
OWN_KIND = {"Checkbox", "Picklist", "MultiPicklist", "TextArea", "NumberInput", "DateInput", "FormattedInput", "TextInput", "SignaturePad", "ImageUpload", "FileUpload"}
LAST = re.compile(r"__(?:c|s|pc)$")


def no_field(field: dict) -> str | None:
    """Why one question cannot be one new field, in the person's words, or None when it can."""
    control = field.get("control") or "TextInput"
    if control in OWN_KIND:
        return None
    if control == "Address":
        return None if field.get("variant") in addressparts.PARTS else "a whole address is not one field: each of its parts is a text field"
    return f"a {control} question is not one field: it is built as its own section"


def can_and_cannot(fields: list[dict]) -> str:
    """The new fields a design proposes, by whether they can be created: said with their count, before anybody promises them."""
    name = lambda f: str(f.get("short_label") or f.get("label") or f.get("field"))  # noqa: E731  "Billing Street", where the part is only "Street"
    able = [name(f) for f in fields if not no_field(f)]
    not_able = [f"{name(f)} ({no_field(f)})" for f in fields if no_field(f)]
    if not not_able:
        return ""
    return ("; " + (f"can be created: {', '.join(able)}; " if able else "") + f"cannot be created, so never say it can: {'; '.join(not_able)}")


def packaged(field: str, own: str | None = None) -> bool:
    """Whether a field came with a package: its name has a prefix that is not the org's own."""
    parts = LAST.sub("", str(field or "").rsplit(".", 1)[-1].replace("*__", "FlowToolKit__")).split("__")
    return len(parts) > 1 and parts[0] != own


def lacking(field: dict) -> bool:
    """A question on a field that is there and does not offer all of its choices (`add_values`): the form shows one only once the field has it."""
    return bool(field.get("field") and field.get("add_values") and not field.get("new_field"))


def not_shown(missing: list) -> str:
    """The canvas's words over such a question, which draws every choice of the original (issue 712)."""
    return f"Not on the form until {'it is' if len(missing) == 1 else 'they are'} on this field's own list: {', '.join(map(str, missing))}"


def choice_ways(label: str, field: str, missing: list, own: str | None = None, obj: str | None = None) -> str:
    """One question whose choices its field does not all have: what stays true, and the ways to keep every one. Never another in its place."""
    one, listed = len(missing) == 1, ", ".join(map(str, missing))
    obj = str(obj or (field.rsplit(".", 1)[0] if "." in field else FORM)).replace("*__", "").replace("FlowToolKit__", "").lower()
    lead = f"{label.rstrip(' :')}: its field in your org does not offer {listed}, so the form cannot show {'it' if one else 'them'} yet"
    keep = "a new field with all of your exact choices, or the question as text, and I set it up from here"
    if packaged(field, own):
        return f"{lead}. That field came with a package, so I cannot add a choice to it from here. You can add {'it' if one else 'them'} in Setup, or choose {keep}"
    if obj == FORM:
        return f"{lead}. That object has record types, so I cannot add a choice to its fields from here. You can add {'it' if one else 'them'} in Setup, or choose {keep}"
    return f"{lead}. I can add {'it' if one else 'them'} from here after your yes to each, unless that object has record types; or add {'it' if one else 'them'} in Setup, or choose {keep}"


def changed_choices(plan: dict) -> list[str]:
    """Each question whose choices are not the original's, as the plan recorded it: named again in the build's question."""
    labels = {f.get("source_id"): str(f.get("label") or "") for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or []}
    out = []
    for c in plan.get("changes_from_source") or []:
        kind, _, about = str(c.get("difference") or "").partition(":")
        if kind in ("choices.count", "choices.wording") and c.get("change"):
            sid = c.get("source_id") or about
            out.append(f"{labels.get(sid, '').rstrip(' :') or 'A question'}: {str(c['change']).rstrip('.')}")
    return out
