#!/usr/bin/env python3
"""The new fields a plan needs, as metadata to deploy before the template is built, so the form saves end to end.

    python3 newfields.py <plan.json> --list [--only <Field__c,...>] [--catalog <catalog.json>] [--permission-set <API name>]
    python3 newfields.py <plan.json> --out <project-dir> [--catalog <catalog.json>] [--permission-set <API name>]
    python3 newfields.py <plan.json> --home [--rows <reads.json>] [--only <Field__c,...>]
    python3 newfields.py <plan.json> --use-generic --rows <reads.json> [--only <Field__c,...>]
    python3 newfields.py <plan.json> --chat fields --rows <reads.json> --out <fields.json> [--only <Field__c,...>]
    python3 newfields.py <plan.json> --chat access --rows <reads.json> [--from <fields.json>] --out <access.json>
    python3 newfields.py <plan.json> --chat assign --rows <reads.json> --person <user Id> --out <assign.json>
    python3 newfields.py <plan.json> --chat value --rows <reads.json> --field <Object__c.Field__c> --value <value> --out <value.json>

form-design marks a field it proposes with "new_field": true (and lists it in the plan's questions). This writes one
CustomField file per new field, on the object the plan names (Form Submission, or the object of a component in a paid
org), and one permission set that grants Read and Edit on all of them, for the people who fill in the form (guest
user, portal users or staff). Then deploy with the Salesforce CLI from Claude Code:

    sf project deploy start --source-dir <project-dir>/force-app/main/default/objects <project-dir>/force-app/main/default/permissionsets --target-org <org-alias>

Each field gets a description at creation (the documentation standard): what the question captures and where it is
used. On Form Submission there is no inline help by default, because a respondent can see it. The field type comes from
the control; a field the plan's control cannot type (an Address, a Repeater) is refused with the reason.
Check each name first with org-catalog's name-check: never create a field with the name of a packaged one.

The meaning check (_shared/lib/fieldmeaning.py) runs first, against org-catalog's catalog.json: --catalog, else the one the project
config names. While an existing field may already mean the same and the plan does not say why it is not used, nothing is listed or
written, so the one list holds only fields that passed. The fix is in the plan, never a question. No catalog: it was not run, and
the list says so.

The list also names the choices the plan adds to a field the org has (add_values, less the field_values read from the org), so one
yes covers both. No file is written for them: how they are added is in _shared/standards/extending-the-org.md.

In claude.ai chat no Form Template is created while a question has no field. --home prints the one question about it (chat
creates them, the generic Form Submission fields, the person by hand, Claude Code), with the generic fields that fit each
question, read from the org; --use-generic puts the ones that fit into the plan. --chat writes the requests chatbuild.py gives
out one at a time, each step with its own yes: the fields, then one permission set of chat's own with Read and Edit on exactly
those fields and given to nobody, then the set given to each person named. The set it adds to or gives is only the one the plan's
own sealed record says chat made in this org, checked with the org; a set a plan only names is refused. --chat value adds one value
to the end of a field's own list, as the whole definition read again after the yes, sent whole and compared. A step whose route is off in the org connector
standard (Chat's routes) says "not from chat yet" and writes nothing.

--list writes nothing: it prints the one question to ask before any field is created, every new field with its label, API
name, type and object, the questions that use it, the permission set and who it is assigned to (--only keeps the fields the
org lacks, as the build names them). Creating fields changes the person's org, so they are created only after a yes to that
list, and that one yes covers the deploy and the assignment. These are the only field files any skill writes: never hand-write
a field or its permission set. --out records a --permission-set name in the plan (build.permission_set), so the build names
the same one.
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "_shared" / "lib"))
import fieldmeaning  # noqa: E402  the meaning check: a field that already means the same is used before a new one

N = "FlowToolKit__"
# Who the permission set goes to, in the one ask: without this user on it, the build cannot see the fields it just created
ASSIGNED_TO = "you (so the build can see them) and the people who fill in the form: the site guest user, portal users or staff"
PACKAGE_OBJECTS = {"Form_Submission__c", "Form_Template__c"}


def object_name(obj: str) -> str:
    obj = obj.replace("*__", N)
    return N + obj if obj in PACKAGE_OBJECTS else obj


def esc(text) -> str:
    """Text for XML: escaped, and without the control characters XML cannot hold."""
    return html.escape(re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", str(text)), quote=False)


LENGTHS = {"Text": (1, 255), "LongTextArea": (256, 131072)}


def field_type(field: dict) -> tuple[str, str]:
    """(metadata type, extra XML) for a plan field's control and variant, at the length the plan asks for (Text and Long Text)."""
    kind, extra = control_type(field)
    length = field.get("length")
    if length is None:
        return kind, extra
    if kind not in LENGTHS or field.get("control") == "FileUpload":
        raise ValueError(f"{field.get('field')}: a length is only for a Text or Long Text field")
    low, high = LENGTHS[kind]
    if not isinstance(length, int) or isinstance(length, bool) or not low <= length <= high:
        raise ValueError(f"{field.get('field')}: the length of this field is a whole number from {low} to {high}, not {length!r}"
                         + (" (over 255 is a TextArea)" if kind == "Text" else " (255 or fewer is a TextInput)"))
    return kind, re.sub(r"<length>\d+</length>", f"<length>{length}</length>", extra)


def control_type(field: dict) -> tuple[str, str]:
    control, variant = field.get("control") or "TextInput", field.get("variant") or "standard"
    options = [o.get("value", o.get("label")) if isinstance(o, dict) else o for o in field.get("options") or []]
    values = "".join(f"<value><fullName>{esc(v)}</fullName><default>false</default><label>{esc(v)}</label></value>" for v in options)
    picklist = f"<valueSet><restricted>true</restricted><valueSetDefinition><sorted>false</sorted>{values}</valueSetDefinition></valueSet>"
    if control == "Checkbox":
        return "Checkbox", "<defaultValue>false</defaultValue>"
    if control == "Picklist":
        return "Picklist", picklist
    if control == "MultiPicklist":
        return "MultiselectPicklist", picklist + f"<visibleLines>{min(max(len(options), 3), 10)}</visibleLines>"
    if control == "TextArea":
        return "LongTextArea", "<length>32768</length><visibleLines>5</visibleLines>"
    if control == "NumberInput":
        return ("Currency", "<precision>16</precision><scale>2</scale>") if variant == "currency" else ("Number", "<precision>18</precision><scale>2</scale>")
    if control == "DateInput":
        return {"time": "Time", "datetime": "DateTime"}.get(variant, "Date"), ""
    if control == "FormattedInput":
        return {"email": "Email", "phone": "Phone", "url": "Url"}.get(variant, "Text"), "" if variant in ("email", "phone", "url") else "<length>255</length>"
    if control in ("SignaturePad", "ImageUpload"):
        return "Html", "<length>131072</length><visibleLines>10</visibleLines>"
    if control == "FileUpload":
        return "LongTextArea", "<length>32768</length><visibleLines>3</visibleLines>"
    if control == "TextInput":
        return "Text", "<length>255</length>"
    raise ValueError(f"{field.get('field')}: a {control} cannot be a single new field; build it as its own section")


def description(field: dict, form: str) -> str:
    text = field.get("description") or (f"Answer to \"{field.get('label') or field['field']}\" on the {form} form.")
    text = re.sub(r"\s+", " ", text).strip()  # the question only: where the answer is mapped lives on the component's map
    return (text[:1].upper() + text[1:])[:1000]


def field_label(field: dict) -> str:
    name = field["field"].replace("*__", "")
    return (field.get("short_label") or field.get("label") or name.removesuffix("__c").replace("_", " "))[:40]


def field_xml(field: dict, form: str) -> str:
    kind, extra = field_type(field)
    name = field["field"].replace("*__", "")
    label = field_label(field)
    help_text = f"<inlineHelpText>{esc(field['help_text'][:255])}</inlineHelpText>" if field.get("help_text") else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<CustomField xmlns="http://soap.sforce.com/2006/04/metadata">\n'
            f"    <fullName>{esc(name)}</fullName>\n    <description>{esc(description(field, form))}</description>\n"
            f"    {help_text}<externalId>false</externalId>\n    <label>{esc(label)}</label>\n"
            f"    <required>false</required>\n    <trackHistory>false</trackHistory>\n    <type>{kind}</type>\n    {extra}\n"
            "</CustomField>\n").replace("    \n", "")


def new_fields(plan: dict) -> list[tuple[str, dict]]:
    """(object, field) for every new field in the plan, once each."""
    components = {c.get("key"): c for c in plan.get("components") or []}
    out, seen = [], set()
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                if not field.get("new_field"):
                    continue
                obj = object_name(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c")
                key = (obj, field["field"])
                if key not in seen:
                    seen.add(key)
                    out.append((obj, field))
    return out


def questions(plan: dict) -> dict:
    """{(object, field): ["<question> (page <n>, <section>)", ...]}: every question that asks a new field."""
    components = {c.get("key"): c for c in plan.get("components") or []}
    out: dict = {}
    for p, page in enumerate(plan.get("pages") or []):
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            title = section.get("Header_Title__c") or section.get("Title__c") or "untitled section"
            for field in section.get("fields") or []:
                if field.get("new_field"):
                    obj = object_name(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c")
                    out.setdefault((obj, field["field"]), []).append(f"{field.get('label') or field['field']} (page {p + 1}, {title})")
    return out


def type_text(field: dict) -> str:
    """The field type in the words Setup uses, with a choice field's values: what the person agrees to create."""
    kind, _ = field_type(field)
    length = field.get("length")
    words = {"Text": f"Text ({length or 255})", "LongTextArea": "Long Text Area" + (f" ({length})" if length else ""), "MultiselectPicklist": "Picklist (Multi-Select)", "Html": "Rich Text Area",
             "DateTime": "Date/Time", "Url": "URL"}.get(kind, kind)
    if kind in ("Picklist", "MultiselectPicklist"):
        values = [o.get("value", o.get("label")) if isinstance(o, dict) else o for o in field.get("options") or []]
        words += ": " + ", ".join(str(v) for v in values)
    return words


def permission_set_name(plan: dict, override: str | None = None) -> str:
    form = (plan.get("template") or {}).get("Name") or "this"
    return override or (plan.get("build") or {}).get("permission_set") or re.sub(r"[^A-Za-z0-9]+", "_", form).strip("_")[:60] + "_Form_Fields"


def bare(name: str) -> str:
    return str(name).split(".")[-1].replace("*__", "").removeprefix(N)


def summary(plan: dict, only=None) -> list[dict]:
    """Every new field the plan proposes (or only those named), with what the ask shows: label, API name, type, object
    and the questions that use it."""
    wanted = {bare(x) for x in only} if only else None
    used = questions(plan)
    rows = []
    for obj, field in new_fields(plan):
        if wanted is not None and bare(field["field"]) not in wanted:
            continue
        rows.append({"label": field_label(field), "api_name": field["field"].replace("*__", ""), "type": type_text(field), "object": obj,
                     "questions": used.get((obj, field["field"]), [])})
    return rows


def added_values(plan: dict) -> list[dict]:
    """The choices the plan adds to a picklist the org already has, per field, less the ones the plan read there (field_values)."""
    components = {c.get("key"): c for c in plan.get("components") or []}
    out: dict = {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                if field.get("new_field") or not field.get("field") or not field.get("add_values"):
                    continue
                obj = object_name(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c")
                have = {str(v).casefold() for v in field.get("field_values") or []}
                held = {str(v).casefold() for v in field.get("record_type_values") or []} if "record_type_values" in field else have
                row = out.setdefault((obj, field["field"].replace("*__", N)), {"label": field.get("label") or field_label(field), "values": [],
                                                                              "record_type_only": []})
                for value in map(str, field["add_values"]):
                    key, listed = value.casefold(), {v.casefold() for v in row["values"] + row["record_type_only"]}
                    if key in listed or (key in have and key in held):
                        continue  # listed for another question, or in the org by now
                    if key not in have and field.get("value_set"):
                        continue  # globalsets.py asks for it, on its own: it reaches every field that uses the set
                    row["record_type_only" if key in have else "values"].append(value)
    return [{"field": name, "object": obj, **row} for (obj, name), row in out.items() if row["values"] or row["record_type_only"]]


def global_values(plan: dict) -> list[dict]:
    """The choices the plan adds to a global value set, once each, with the person's answer: None, asked, yes or no. They are never in
    the list of new fields: globalsets.py asks for each one on its own, because it reaches every field that uses the set."""
    components = {c.get("key"): c for c in plan.get("components") or []}
    out: dict = {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                if field.get("new_field") or not field.get("field") or not field.get("value_set"):
                    continue
                have = {str(v).casefold() for v in field.get("field_values") or []}
                obj = object_name(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c")
                for value in map(str, field.get("add_values") or []):
                    if value.casefold() in have:
                        continue  # in the org by now
                    answer = next((a.get("answer") for a in plan.get("global_value_answers") or []
                                   if a.get("set") == field["value_set"] and a.get("value") == value), None)
                    out.setdefault((field["value_set"], value.casefold()), {"set": field["value_set"], "value": value, "answer": answer, "object": obj,
                                                                          "field": field["field"].replace("*__", N),
                                                                          "label": field.get("label") or field_label(field)})
    return list(out.values())


def find_catalog(plan: dict, plan_path: pathlib.Path, config: str | None = None) -> pathlib.Path | None:
    """org-catalog's catalog.json as the project config names it for the plan's org; None when there is none to read."""
    folder = plan_path.resolve().parent
    for path in [pathlib.Path(config)] if config else [f / "flow-tool-kit.json" for f in (folder, *folder.parents)]:
        if path.is_file():
            try:
                orgs = json.loads(path.read_text()).get("orgs") or {}
            except (ValueError, AttributeError):
                return None
            org_id = (plan.get("intake") or {}).get("org_id")
            entry = orgs.get(org_id) if org_id in orgs else (next(iter(orgs.values())) if len(orgs) == 1 else {})
            found = path.resolve().parent / str(entry.get("catalog") or "")
            return found if found.is_file() else None
    return None


NOT_CHECKED = "not run (no catalog): say so in one line. Run org-catalog, or pass --catalog <catalog.json>"


def meaning_problems(plan: dict, catalog: pathlib.Path | None, only=None) -> tuple[str, list[str]]:
    """(how the meaning check went, its errors). While there is an error, nothing is listed or written."""
    if not catalog:
        return NOT_CHECKED, []
    try:
        read = json.loads(pathlib.Path(catalog).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return f"not run ({catalog} could not be read): run org-catalog again", []
    errors, notes = fieldmeaning.plan_problems(read, plan, only)
    return "; ".join(["run, with fields it could not check", *notes]) if notes else "run, every new field passed", errors


def meaning_stop(errors: list[str]) -> str:
    return ("A field that may already mean the same is not answered, so nothing is listed or written. Correct the plan (use that field, or "
            "record on the question why it does not fit) and run again. It is not a question for the person:\n" + "\n".join(errors))


def ask(plan: dict, rows: list[dict], permission_set: str | None = None) -> str:
    """The one question, asked in its own message before any field is created; the person's yes comes in a later one."""
    added = "".join((f"\n- {r['label']}: add {', '.join(r['values'])} to {r['field']}, on {r['object']}" if r["values"] else "") +
                    (f"\n- {r['label']}: offer {', '.join(r['record_type_only'])} to the record type the form uses ({r['field']}, on {r['object']}, "
                     "already has it)" if r["record_type_only"] else "") for r in added_values(plan))
    choices = f"These choices are added to fields your org already has, and to the record type the form uses:{added}" if added else ""
    if not rows:
        return f"This form offers choices your org does not have yet. Adding them changes your org. {choices}\nAdd these choices?" if added else ""
    lines = [f"- {r['label']}: {r['api_name']}, {r['type']}, on {r['object']}" for r in rows]
    return (f"This form needs {len(rows)} new field{'s' if len(rows) != 1 else ''} so every question is in the draft. Creating them changes "
            f"your org: each field below, and one permission set, {permission_set_name(plan, permission_set)}, with Read and Edit on them, "
            f"assigned to {ASSIGNED_TO}.\n" + "\n".join(lines) + (f"\n{choices}" if added else "") +
            f"\nCreate these fields and the permission set, {'add these choices, ' if added else ''}and assign it?")


def who_fills_it_in(plan: dict) -> str:
    """The people the permission set is for, from the form's audience: never the guest user on an internal form."""
    text = str((plan.get("intake") or {}).get("audience") or "").lower()
    text = re.sub(r"\b(?:no|not|never|without)\b[^,.;]*", "", text)  # "internal staff, not the public" names staff only
    found = [words for words, keys in (("the site guest user", ("guest", "public", "anonymous", "anyone")),
                                       ("portal users", ("portal", "community", "member", "signed-in", "signed in")),
                                       ("staff", ("internal", "staff", "employee", "admin"))) if any(k in text for k in keys)]
    return " and ".join([", ".join(found[:-1]), found[-1]] if len(found) > 1 else found) or "the people who fill in the form"


def permission_set_xml(label: str, entries: list[tuple[str, dict]], people: str = "the people who fill in the form") -> str:
    perms = "".join(f"    <fieldPermissions>\n        <editable>true</editable>\n        <field>{esc(obj)}.{esc(f['field'])}</field>\n"
                    "        <readable>true</readable>\n    </fieldPermissions>\n" for obj, f in sorted(entries, key=lambda e: (e[0], e[1]["field"])))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<PermissionSet xmlns="http://soap.sforce.com/2006/04/metadata">\n'
            f"    <description>{esc(f'Read and edit on the fields the {label} form added. Assign it to {people}.')}</description>\n"
            f"{perms}    <hasActivationRequired>false</hasActivationRequired>\n    <label>{esc((label + ' Form Fields')[:80])}</label>\n"
            "</PermissionSet>\n")


def write(plan: dict, out: pathlib.Path, permission_set: str | None = None) -> list[str]:
    form = (plan.get("template") or {}).get("Name") or "this"
    entries = new_fields(plan)
    written = []
    base = out / "force-app" / "main" / "default"
    for obj, field in entries:
        path = base / "objects" / obj / "fields" / f"{field['field']}.field-meta.xml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(field_xml(field, form))
        written.append(str(path))
    if entries:
        name = permission_set_name(plan, permission_set)
        path = base / "permissionsets" / f"{name}.permissionset-meta.xml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(permission_set_xml(form, entries, who_fills_it_in(plan)))
        written.append(str(path))
    return written


# ---------------------------------------------------------------- claude.ai chat: a home for every field
GENERIC = re.compile(rf"^{N}(?P<kind>[A-Za-z_]+?)_Question_(?P<place>\d+)__c$")
# The plain generic fields by what a question answers; a picklist question takes a kind whose own values hold all of its choices
PLAIN = {"TextInput": "Text", "TextArea": "Long_Text", "NumberInput": "Number", "DateInput": "Date", "Checkbox": "Boolean", "Url": "Url"}
GENERIC_SOQL = ("SELECT QualifiedApiName, Label FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = "
                f"'{N}Form_Submission__c' AND QualifiedApiName LIKE '{N}%Question_%'")
# Each kind of field is its own route, because each is tested on its own: its line in the org connector standard turns it on
KINDS = {"Text": "Text", "Picklist": "Picklist", "MultiselectPicklist": "Multi-select picklist", "LongTextArea": "Long text", "Html": "Rich text",
         "Number": "Number", "Currency": "Currency", "Percent": "Percent", "Date": "Date", "DateTime": "Date and time", "Time": "Time", "Checkbox": "Checkbox",
         "Email": "Email", "Phone": "Phone", "Url": "URL"}
ROUTE = {"access": "A permission set of chat's own, with access to its fields", "assign": "Giving someone a permission set",
         "guest": "Giving a guest user anything", "group": "A set inside a group", "value": "A value on a field's own list, on an object with no record types",
         "value_record_types": "A value on a field's own list, on an object with record types"}
NOT_YET = {"fields": "creating these fields", "access": "creating a permission set", "assign": "giving someone a permission set",
           "value": "adding a value to a field's list"}


class NotYet(Exception):
    """A route that is off: said plainly, and nothing is written."""


def generic_values_soql(kinds) -> str:
    """The values of each picklist kind, read from its first field: every field of a kind offers the same ones."""
    names = ",".join(f"'{N}{k}_Question_1__c'" for k in sorted(kinds))
    return (f"SELECT EntityParticle.QualifiedApiName, Value, IsActive FROM PicklistValueInfo WHERE EntityParticle.EntityDefinition.QualifiedApiName = "
            f"'{N}Form_Submission__c' AND EntityParticle.QualifiedApiName IN ({names})")


def generic_kind(field: dict, values: dict) -> list[str]:
    """The kinds of generic field that hold this question's answer as it is; none when nothing fits."""
    control, variant = field.get("control") or "TextInput", field.get("variant") or "standard"
    if control == "Picklist":
        wanted = {str(o.get("value", o.get("label")) if isinstance(o, dict) else o) for o in field.get("options") or []}
        return sorted(k for k, v in values.items() if wanted and wanted <= set(v))
    if control == "FormattedInput":
        return [PLAIN["Url"]] if variant == "url" else [] if variant in ("email", "phone") else [PLAIN["TextInput"]]
    if (control, variant) in (("NumberInput", "currency"), ("DateInput", "time"), ("DateInput", "datetime")) or control not in PLAIN:
        return []
    return [PLAIN[control]]


def used_names(plan: dict) -> set[str]:
    """Every field name the plan uses, in a question, a rule, a mapping or a link parameter: a generic field is used once a form."""
    return set(re.findall(r"[A-Za-z][A-Za-z0-9_]*__c", json.dumps(plan).replace(N, "").replace("*__", "")))


def generic_fits(plan: dict, org, only=None) -> dict:
    """{(object, field): the generic field for it}, from what the org has and this form does not use yet. A question on another
    object has none: the generic fields are on Form Submission."""
    fields = {str(r.get("QualifiedApiName")): r.get("Label") for r in org.query(GENERIC_SOQL)}
    kinds: dict = {}
    for name in fields:
        found = GENERIC.match(name)
        if found:
            kinds.setdefault(found["kind"], []).append((int(found["place"]), name))
    values: dict = {}
    if kinds:
        for r in org.query(generic_values_soql(set(kinds) - set(PLAIN.values()))):
            found = GENERIC.match(str((r.get("EntityParticle") or {}).get("QualifiedApiName") or r.get("EntityParticle.QualifiedApiName") or ""))
            if found and r.get("IsActive") is not False:
                values.setdefault(found["kind"], []).append(str(r.get("Value")))
    taken, out, wanted = used_names(plan), {}, {bare(x) for x in only} if only else None
    for obj, field in new_fields(plan):
        if obj != N + "Form_Submission__c" or (wanted is not None and bare(field["field"]) not in wanted):
            continue
        free = next((name for kind in generic_kind(field, values) for _, name in sorted(kinds.get(kind, [])) if bare(name) not in taken), None)
        if free:
            taken.add(bare(free))
            out[(obj, field["field"])] = {"field": free, "label": fields[free]}
    return out


def kind_route(field: dict) -> str:
    return "New field: " + KINDS[field_type(field)[0]]


def chat_creates(field: dict) -> bool:
    """Whether the route for this kind of field is on."""
    import chatbuild as cb
    return cb.route_on(kind_route(field))


def chosen(plan: dict, only=None) -> list[tuple[str, dict]]:
    wanted = {bare(x) for x in only} if only else None
    return [(o, f) for o, f in new_fields(plan) if wanted is None or bare(f["field"]) in wanted]


def home_ask(plan: dict, rows: list[dict], fits: dict, org: str | None = None, only=None) -> str:
    """The one question about fields that do not exist: where each answer goes. Nothing is built before every one has a home.
    Chat is the first choice for whatever its routes reach; what they do not reach yet is said plainly."""
    one, them = len(rows) == 1, "it" if len(rows) == 1 else "them"
    entries = chosen(plan, only)
    able = [field_label(f) for _, f in entries if chat_creates(f)]
    not_yet = [f"{field_label(f)} ({KINDS[field_type(f)[0]]})" for _, f in entries if not chat_creates(f)]
    fit = [f"{field_label(f)} in {fits[(o, f['field'])]['label']}" for o, f in entries if (o, f["field"]) in fits]
    unfit = [field_label(f) for o, f in entries if (o, f["field"]) not in fits]
    lines = [f"- {'; '.join(r['questions']) or r['label']}: {r['label']}, {r['type']}, on {r['object']}" for r in rows]
    options = []
    if able:
        options.append(f"I create {them if not not_yet else ', '.join(able)} here{' in ' + org if org else ''}, after you say yes to the exact list"
                       + (f". Not from chat yet: {', '.join(not_yet)}, so choose another way for that" if not_yet else ""))
    if fit:
        options.append(f"Use the form's generic fields, with each question's own words as its label: {'; '.join(fit)}"
                       + (f". None fits {', '.join(unfit)}, so choose another way for that" if unfit else ""))
    options.append(f"You add {them} by hand in Setup and tell me; I read the org again and link {them}")
    options.append(f"Claude Code creates {them}")
    options[0] += " (recommended)"
    if not able:
        lines.append(f"Not from chat yet: creating {', '.join(not_yet)}.")
    return (f"This form asks {'a question that has' if one else f'{len(rows)} questions that have'} no field in your org yet, and every answer needs a "
            "home before I create the form:\n" + "\n".join(lines) + f"\n\n1. Where should {'this answer' if one else 'these answers'} go?\n"
            + "\n".join(f"   {letter}. {text}" for letter, text in zip("ABCD", options))
            + "\n   Other: ...\n   Additional information (optional): ...")


def use_generic(plan: dict, fits: dict) -> list[dict]:
    """Put each generic field in the plan: the question keeps its own words as its label, and every rule follows it."""
    changed = []

    def rename(node, old: str, new: str):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "field" and isinstance(v, str) and bare(v) == bare(old):
                    node[k] = new
                else:
                    rename(v, old, new)
        elif isinstance(node, list):
            for v in node:
                rename(v, old, new)

    for (obj, name), found in fits.items():
        for page in plan.get("pages") or []:
            for section in page.get("sections") or []:
                for field in section.get("fields") or []:
                    if field.get("field") == name and field.get("new_field"):
                        field["label"] = field.get("label") or field_label(field)
                        field.pop("new_field")
                        field.pop("meaning_check", None)
        for part in ("pages", "payment", "url_parameters"):
            rename(plan.get(part), name, found["field"])
        changed.append({"question_field": name, "now": found["field"]})
    return changed


NUMBERS = {"length", "precision", "scale", "visibleLines"}


def metadata_json(field: dict, form: str) -> dict:
    """The field's definition as the org answers it, from the very XML that is sent: what its read back is compared with."""
    def value(node):
        children, text = list(node), (node.text or "").strip()
        if not children:
            return {"true": True, "false": False}.get(text, int(text) if node.tag.split("}")[-1] in NUMBERS else text)
        out: dict = {}
        for child in children:
            key = child.tag.split("}")[-1]
            if key == "value":
                out.setdefault(key, []).append(value(child))
            else:
                out[key] = value(child)
        return out
    return {k: v for k, v in value(ET.fromstring(chat_xml(field, form, "X__c"))[0]).items() if k != "fullName"}


METADATA_PATH = "/headless/metadata"
XMLNS = "http://soap.sforce.com/2006/04/metadata"
REQUIRED = {"Text": "{extra}<required>false</required>", "Picklist": "<required>false</required>{extra}"}


def chat_xml(field: dict, form: str, name: str) -> str:
    """One field as the connector takes it: the parts, and their order, of the bodies that worked (2026-11-30)."""
    kind, extra = field_type(field)
    extra = re.sub(r">\s+<", "><", extra)
    extra = REQUIRED.get(kind, "{extra}").replace("{extra}", extra)
    help_text = f"<inlineHelpText>{esc(field['help_text'][:255])}</inlineHelpText>" if field.get("help_text") else ""
    return (f'<CustomObject xmlns="{XMLNS}"><fields><fullName>{esc(name)}</fullName><label>{esc(field_label(field))}</label>'
            f"<description>{esc(description(field, form))}</description>{help_text}<type>{kind}</type>{extra}</fields></CustomObject>")


def set_xml(meta: dict) -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?><PermissionSet xmlns="{XMLNS}"><label>{esc(meta["label"])}</label>'
            f"<description>{esc(meta['description'])}</description><hasActivationRequired>false</hasActivationRequired></PermissionSet>")


def body(kind: str, full_name: str, xml: str) -> dict:
    """The whole body of a metadata request: nothing is left for the chat to put together."""
    return {"type": kind, "fullName": full_name, "xmlRep": xml}


def listed_in(xml: str, name: str) -> list[str]:
    """The values of the one field in a definition's XML, with the rest checked: this field, its own list, nothing this cannot read."""
    cannot = "the field's own definition is not one I can add a value to from here, so nothing is sent"
    if re.search(r"<!(?:DOCTYPE|ENTITY|\[CDATA\[)|<!--", xml, re.I):
        raise ValueError(cannot)
    try:
        top = ET.fromstring(xml.encode("utf-8"))
    except (ET.ParseError, ValueError):
        raise ValueError(cannot) from None
    at = "{" + XMLNS + "}"
    fields = top.findall(at + "fields")
    sets = fields[0].findall(f"{at}valueSet/{at}valueSetDefinition") if len(fields) == 1 else []
    own = fields[0].findtext(at + "fullName") if fields else None
    if top.tag != at + "CustomObject" or len(sets) != 1 or own not in (name, name.split("__", 1)[1] if name.count("__") == 2 else name) or fields[0].find(f"{at}valueSet/{at}valueSetName") is not None:
        raise ValueError(cannot)
    values = [v.findtext(at + "fullName") for v in sets[0].findall(at + "value")]
    if not values or None in values or len(re.findall(r"</valueSetDefinition>", xml)) != 1:
        raise ValueError(cannot)
    return values


def with_value(xml: str, name: str, value: str) -> str:
    """The same XML, character for character, with one value after the last."""
    before = listed_in(xml, name)
    end = xml[:xml.index("</valueSetDefinition>")].rindex("</value>") + len("</value>")
    out = xml[:end] + f"<value><fullName>{esc(value)}</fullName><default>false</default><label>{esc(value)}</label></value>" + xml[end:]
    if listed_in(out, name) != [*before, value]:
        raise ValueError("the value could not be added to the field's own definition, so nothing is sent")
    return out


def chat_file(change: str, org: str, check: dict, requests: list, ask_text: str, shall: str, name: str | None = None, keeps: str | None = None, **more) -> dict:
    """The yes and its requests. `name`: one thing it makes that has a name of its own; None when it makes none. `keeps`: the kind of
    thing it is, when its name takes no prefix."""
    import chatbuild as cb
    text = "\n".join(filter(None, [ask_text, cb.namespace_line(check, name, keeps), shall]))
    return cb.sealed({"change": change, "org": org, "namespace_check": check, "ask": text, "question": cb.question(text), "requests": requests,
                      "ids": {}, "done": [], **more})


def stored(name: str, namespace: str | None) -> str:
    """The name to send, and the one the org is expected to store: as the plan has it, or under the org's own namespace (a name sent
    without it was refused there). What the org really gave is read by Id."""
    return f"{namespace}__{name}" if namespace and name.count("__") == 1 else name


def chat_fields(plan: dict, org: str, check: dict, reader, only=None) -> dict | None:
    """The fields' own yes and its requests: each field created, then read by Id, which alone shows the name the org gave it. One
    whose name the org has already is never sent. None while a read is missing."""
    import chatbuild as cb
    form, requests, names = (plan.get("template") or {}).get("Name") or "this", [], []
    able = [(o, f) for o, f in chosen(plan, only) if chat_creates(f)]
    there = []
    for obj in sorted({o for o, _ in able}):
        wanted = sorted({n for o, f in able if o == obj for n in (f["field"].replace("*__", ""), stored(f["field"].replace("*__", ""), check["namespace"]))})
        there += [r.get("QualifiedApiName") for r in reader.tooling_query("SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName "
                                                                          f"= '{obj}' AND QualifiedApiName IN ({cb.quoted(wanted)})")]
    if reader.needs:
        return None
    if there:
        raise ValueError(f"your org has these already, so nothing is created: {', '.join(sorted(map(str, there)))}. Run the build's dry run again")
    for obj, field in able:
        name = field["field"].replace("*__", "")
        names.append(name)
        step, meta, label, full = f"field:{name}", metadata_json(field, form), field_label(field), f"{obj}.{stored(name, check['namespace'])}"
        values = [str(v.get("fullName")) for v in ((meta.get("valueSet") or {}).get("valueSetDefinition") or {}).get("value") or []]
        requests.append({"step": step, "kind": "create", "method": "POST", "path": METADATA_PATH, "type": "CustomField",
                         "body": body("CustomField", full, chat_xml(field, form, full.split(".", 1)[1])), "waits_for": [],
                         "say": f"The field {label}: created.", "label": label, **({"values": values} if values else {}),
                         "read_back": f"{cb.API}/tooling/sobjects/CustomField/{cb.whole_id(step)}",
                         "expect": {f"Metadata.{k}": meta[k] for k in ("label", "type", "length", "precision", "scale", "required", "description") if k in meta}})
        found = cb.read(f"{step}/name", f"SELECT Id, FullName FROM CustomField WHERE Id = '{cb.whole_id(step)}'", f"{step}/name", f"The field {label}: found in the org.",
                        tooling=True)
        requests.append({**found, "field": "FullName", "expects": full})
    rows = summary(plan, names) if names else []
    it = "it" if len(rows) == 1 else "them"
    return chat_file("fields", org, check, requests, f"Create {'this field' if len(rows) == 1 else f'these {len(rows)} fields'} in {org}?\n"
                     + "\n".join(f"- {r['label']}: {r['api_name']}, {r['type']}, on {r['object']}" for r in rows)
                     + f"\nNobody sees {it} until access is given, which I ask about next, on its own.", f"Shall I create {it} in {org}?",
                     name=names[0] if names else None, yes_to={
                         "do": ["create", "add", "make"], "what": ["field", "custom field"] if len(rows) == 1 else ["fields", "custom fields"], "count": len(rows),
                         "names": [rows[0]["label"], rows[0]["api_name"]] if len(rows) == 1 else []}, stored={n: stored(n, check["namespace"]) for n in names})


def holder_reads(set_id: str) -> list[str]:
    return [f"SELECT Assignee.Name, Assignee.UserType FROM PermissionSetAssignment WHERE PermissionSetId = '{set_id}'",
            f"SELECT Id FROM PermissionSetGroupComponent WHERE PermissionSetId = '{set_id}'"]


# Everything a permission set can open, each read whole; what a SetupEntityAccess points at is named from its own object
OPENS = {"fields": "SELECT Field, PermissionsRead, PermissionsEdit FROM FieldPermissions WHERE ParentId = '{id}'",
         "objects": "SELECT SobjectType, PermissionsRead, PermissionsCreate, PermissionsEdit, PermissionsDelete, PermissionsViewAllRecords, "
                    "PermissionsModifyAllRecords FROM ObjectPermissions WHERE ParentId = '{id}'",
         "entities": "SELECT SetupEntityId, SetupEntityType FROM SetupEntityAccess WHERE ParentId = '{id}'",
         "tabs": "SELECT Name, Visibility FROM PermissionSetTabSetting WHERE ParentId = '{id}'"}
ENTITY = {"ApexClass": ("the Apex class", "SELECT Id, Name FROM ApexClass WHERE Id IN ({ids})", "Id", "Name"),
          "ApexPage": ("the Visualforce page", "SELECT Id, Name FROM ApexPage WHERE Id IN ({ids})", "Id", "Name"),
          "FlowDefinition": ("the flow", "SELECT DurableId, Label FROM FlowDefinitionView WHERE DurableId IN ({ids})", "DurableId", "Label"),
          "Flow": ("the flow", "SELECT DurableId, Label FROM FlowDefinitionView WHERE DurableId IN ({ids})", "DurableId", "Label"),
          "CustomPermission": ("the custom permission", "SELECT Id, MasterLabel FROM CustomPermission WHERE Id IN ({ids})", "Id", "MasterLabel")}
CAN = {"PermissionsRead": "see", "PermissionsCreate": "create", "PermissionsEdit": "change", "PermissionsDelete": "delete",
       "PermissionsViewAllRecords": "see every record of", "PermissionsModifyAllRecords": "change every record of"}


def opens(set_id: str, reader) -> tuple[list[str], list[tuple]] | None:
    """(everything the set opens, as the question lists it, read from the org; the reads it rests on). Never from the plan: a flow or
    a class may have been granted to it since. What cannot be read or named means no question. None while a read is missing."""
    import chatbuild as cb
    whole = reader.record("PermissionSet", set_id)
    rows = {k: reader.query(soql.replace("{id}", set_id)) for k, soql in OPENS.items()}
    if reader.needs:
        return None
    if len(whole) != 1 or str(whole[0].get("Id"))[:15] != set_id[:15]:
        raise ValueError("what the permission set opens could not be read whole, so nothing is asked and nothing is given")
    lines, asked = [], {}
    for r in rows["fields"]:
        can = [w for k, w in CAN.items() if r.get(k)]
        lines += [f"{' and '.join(can)} {r['Field']}"] if can else []
    for r in rows["objects"]:
        can = [w for k, w in CAN.items() if r.get(k)]
        lines += [f"{', '.join(can)} {r['SobjectType']} records"] if can else []
    for r in rows["entities"]:
        asked.setdefault(r.get("SetupEntityType"), []).append(r["SetupEntityId"])
    for kind, ids in sorted(asked.items(), key=lambda x: str(x[0])):
        if kind not in ENTITY:
            raise ValueError(f"the permission set opens something I cannot name ({kind}), so nothing is asked and nothing is given. Look at it in Setup")
        word, soql, key, label = ENTITY[kind]
        named = reader.query(soql.replace("{ids}", cb.quoted(sorted(ids))))
        names = {str(n.get(key))[:15]: n.get(label) for n in named}
        if not reader.needs and not all(names.get(i[:15]) for i in ids):
            raise ValueError(f"the permission set opens something I cannot name ({kind}), so nothing is asked and nothing is given. Look at it in Setup")
        lines += [f"run {word} {names.get(i[:15])}" if kind != "CustomPermission" else f"use {word} {names.get(i[:15])}" for i in ids]
    if reader.needs:
        return None
    lines += [f"open the tab {r['Name']}" for r in rows["tabs"]]
    lines += ["the system permission " + re.sub(r"(?<=[a-z])(?=[A-Z])", " ", k.removeprefix("Permissions")) for k, v in sorted(whole[0].items())
              if k.startswith("Permissions") and v is True]
    if not lines:
        raise ValueError("the permission set opens nothing, so there is nothing to give: finish the access first")
    return lines, [("set", f"{cb.API}/sobjects/PermissionSet/{set_id}", whole)] + [(k, cb.get(soql.replace("{id}", set_id)), rows[k]) for k, soql in OPENS.items()]


def holders(set_id: str, reader) -> list[dict] | None:
    """Who has a set: never a change to one a guest has, or one inside a group, until that route is on. None while a read is missing."""
    import chatbuild as cb
    people, groups = (reader.query(soql) for soql in holder_reads(set_id))
    if reader.needs:
        return None
    guest = any(str((p.get("Assignee") or {}).get("UserType") or "Guest") == "Guest" for p in people)
    if guest and not cb.route_on(ROUTE["guest"]):
        raise NotYet("adding to a permission set that someone who is not signed in has")
    if groups and not cb.route_on(ROUTE["group"]):
        raise NotYet("adding to a permission set that is inside a group")
    return people


def made_before(plan: dict, check: dict, reader) -> list[tuple] | None:
    """The plan's new fields that are in the org, read from it: for when the file that made them is another chat's."""
    import chatbuild as cb
    out = []
    for obj, field in new_fields(plan):
        name = field["field"].replace("*__", "")
        out += [({"step": f"field:{name}", "label": field_label(field)}, f"{obj}.{r['QualifiedApiName']}") for r in reader.tooling_query(
            f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' "
            f"AND QualifiedApiName IN ({cb.quoted(sorted({name, stored(name, check['namespace'])}))})")]
    return None if reader.needs else out


def chat_access(plan: dict, org: str, check: dict, made_file: dict | None, reader, permission_set: str | None = None) -> dict | None:
    """The access's own yes: one permission set of chat's own, Read and Edit on exactly the fields just created, on nobody. The set
    chat made for this form before, by its own sealed record, gets the new fields added; no other set is ever touched, whatever the
    plan names, and one of the same name is never written over. None while a read is missing."""
    import chatbuild as cb
    form, name = (plan.get("template") or {}).get("Name") or "this", permission_set_name(plan, permission_set)
    made = made_before(plan, check, reader) if not made_file else [(r, made_file["ids"].get(r["step"] + "/name")) for r in made_file["requests"] if r["kind"] == "create"]
    if made is None:
        return None
    if not made or not all(full for _, full in made):
        raise ValueError("the fields' own names are not read yet: finish the fields' file first (chatbuild.py), then give access")
    have = cb.known_set(plan, check, reader)
    people = holders(have["id"], reader) if have else None
    same_name = [] if have or reader.needs else reader.query(f"SELECT Id FROM PermissionSet WHERE Name = {cb.quoted([name])}")
    if reader.needs:
        return None
    if same_name:
        raise ValueError(f"your org has a permission set named {name} already, and chat did not make it, so it is not touched. Choose another name with the person "
                         "(--permission-set)")
    name = have["Name"] if have else name
    meta = {"label": (form + " Form Fields")[:80], "hasActivationRequired": False,
            "description": f"Read and edit on the fields the {form} form added. Assign it to {who_fills_it_in(plan)}. {cb.set_mark(check['org_id'], name, check['checked'])}"}
    again = [cb.read_again(f"holders:{n}", cb.get(soql), reader.query(soql), "Who has it: read again.") for n, soql in enumerate(holder_reads(have["id"]), 1)] if have else []
    requests = again if have else [{"step": "set", "kind": "create", "method": "POST", "path": METADATA_PATH, "type": "PermissionSet",
                                 "body": body("PermissionSet", name, set_xml(meta)), "waits_for": [],
                                 "say": f"The permission set {name}: created.",
                                 "read_back": f"{cb.API}/sobjects/PermissionSet/{cb.whole_id('set')}?fields=" + ",".join(cb.SET_FIELDS),
                                 "expect": {"Name": name, "NamespacePrefix": check["namespace"], "Label": meta["label"], "Description": meta["description"]}}]
    for request, full in made:
        row = {"step": request["step"].replace("field:", "access:"), "kind": "create", "object": "FieldPermissions", "method": "POST",
               "path": f"{cb.API}/sobjects/FieldPermissions", "say": f"Access to {request['label']}: added.",
               "body": {"ParentId": cb.whole_id("set"), "SobjectType": full.split(".", 1)[0], "Field": full, "PermissionsRead": True, "PermissionsEdit": True}}
        requests.append({**row, "waits_for": cb.waits(row)})
    these = "this field" if len(made) == 1 else f"these {len(made)} fields"
    start = f"Add {these} to the permission set {name}, which I made in {org}" if have else f"Create the permission set {name} in {org}"
    who = sorted({str((p.get("Assignee") or {}).get("Name")) for p in people or []})
    given = f"? {', '.join(who)} {'has' if len(who) == 1 else 'have'} it, and will see and fill in" if who else ", given to nobody? It opens"
    yes_to = {"do": ["add"], "what": ["field", "access"] if len(made) == 1 else ["fields", "access"], "count": len(made),
              "names": [made[0][0]["label"], made[0][1].split(".", 1)[-1]] if len(made) == 1 else [],
              "where": [f"to {the}{n}" for the in ("the permission set", "the set", "") for n in ("", f" {name}" if the else name) if the or n]} if have else \
             {"do": ["create", "make", "add"], "what": ["permission set", "set", "access"], "names": [name]}
    out = chat_file("access", org, check, requests, f"{start}, with Read and Edit on {these} and nothing else{given}:\n"
                    + "\n".join(f"- {r['label']}: {full}" for r, full in made), f"Shall I {'add' if have else 'create'} it in {org}?",
                    name=None if have else name, keeps="A permission set", yes_to=yes_to, permission_set=name, opens=[r["label"] for r, _ in made], set_record=have)
    out["ids"] = {"set": have["id"]} if have else {}
    return cb.sealed(out)


def person_named(name: str, reader) -> str | None:
    """The user of that name. None while the read is missing; nobody and more than one are both a stop."""
    import chatbuild as cb
    rows = reader.query(f"SELECT Id, Name, Username FROM User WHERE Name = {cb.quoted([name])}")
    if reader.needs:
        return None
    if len(rows) != 1:
        raise ValueError(f"no user in this org is named {name}: ask for the name as Setup, Users shows it" if not rows else
                         f"{len(rows)} users are named {name} ({', '.join(str(r.get('Username')) for r in rows)}): ask which one, and give that one's Id (--person)")
    return rows[0]["Id"]


def chat_assign(plan: dict, org: str, check: dict, people: list[str], reader, named: list[str] = ()) -> dict | None:
    """Giving chat's own set to people: its own yes, naming each person, as the org names them, and everything the set opens, read
    from the org before the question and again after the yes. With nobody given, it asks about the account this chat is connected with
    and says who that is. None while a read is missing."""
    import chatbuild as cb
    bad = [p for p in people if not cb.RECORD_ID.match(p) or not p.startswith("005")]
    if bad:
        raise ValueError(f"name who gets the set by their user Id or their name, once each (--person <user Id>, --named \"<name>\"): {bad[0]!r} is not an Id")
    have = cb.known_set(plan, check, reader)
    if not have and not reader.needs:
        raise ValueError("there is no permission set of chat's own for this form yet: finish the access file first (chatbuild.py check)")
    people = [*people, *(p for p in [person_named(n, reader) for n in named] if p)]
    made_by = reader.query(f"SELECT CreatedById FROM PermissionSet WHERE Id = '{have['id']}'") if have else []
    if reader.needs:
        return None
    account = str(made_by[0].get("CreatedById") or "") if len(made_by) == 1 else ""
    people = list(dict.fromkeys(people)) or ([account] if cb.RECORD_ID.match(account) else [])
    if not people:
        raise ValueError("the account this chat is connected with could not be read, so ask who gets the set by name (--named \"<name>\")")
    users = reader.query(f"SELECT Id, Name, UserType, IsActive FROM User WHERE Id IN ({cb.quoted(sorted(people))})")
    what = opens(have["id"], reader) if have else None
    if reader.needs or what is None:
        return None
    known = {str(u.get("Id"))[:15]: u for u in users}
    if set(known) != {p[:15] for p in people} or not all(u.get("Name") and u.get("UserType") and str(u.get("IsActive")).lower() in ("true", "false") for u in users):
        raise ValueError("not everyone named is a user in this org, so nothing is written")
    if any(u["UserType"] == "Guest" for u in users) and not cb.route_on(ROUTE["guest"]):
        raise NotYet("giving something to anyone who is not signed in (a guest user). The person does it in Setup")
    requests = [cb.read_again(f"opens:{k}", path, rows, "What the permission set opens: read again.") for k, path, rows in what[1]]
    names = []
    for n, user in enumerate(people, 1):
        row = known[user[:15]]
        names.append("anyone who is not signed in" if row["UserType"] == "Guest" else row["Name"])
        requests.append({"step": f"person:{n}", "kind": "create", "object": "PermissionSetAssignment", "method": "POST", "waits_for": [],
                         "path": f"{cb.API}/tooling/sobjects/PermissionSetAssignment", "body": {"AssigneeId": user, "PermissionSetId": have["id"]},
                         "say": f"The permission set for {names[-1]}: added."})
    own = [n for n, user in zip(names, people) if user[:15] == account[:15]]
    # whose account it is: known when this very chat made the set with it, else only that the set was made with it
    which = "the account this chat is connected with" if have.get("session") == cb.here() else "the account the permission set was made with"
    said = []
    for n, user in zip(names, people):
        about = [which] if user[:15] == account[:15] else []
        about += ["not active in the org"] if str(known[user[:15]]["IsActive"]).lower() == "false" else []
        said.append(n + (f" ({', '.join(about)})" if about else ""))
    others = "another person's name" if own or not account else f"another person's name, {which}"
    return chat_file("assign", org, check, requests, f"Give the permission set {have['Name']} in {org} to {', '.join(said)}? This is everything it lets them do, read from your org:\n"
                     + "\n".join(f"- {line}" for line in what[0]) + f"\nIt is for {who_fills_it_in(plan)}. Say yes for {', '.join(said)}, {others}, or nobody.",
                     f"Shall I assign it to {', '.join(names)} in {org}?",
                     yes_to={"do": ["assign", "give", "add", "make"], "what": ["permission set", "set", "assignment", "access"], "names": [have["Name"]],
                             "who": [", ".join(names), *([which, "that account", "this account"] if own and len(names) == 1 else []), *([", ".join(names[:-1]) + f" and {names[-1]}", f"{names[0]} and {names[1]}"] if len(names) == 2 else [])]})


def chat_value(plan: dict, org: str, check: dict, field: str, value: str, reader) -> dict | None:
    """One value at the end of a field's own list, its own yes. The whole definition is read before the question and again after the
    yes, sent whole with the one value added, and compared whole. None while a read is missing."""
    import chatbuild as cb
    obj, _, name = str(field or "").replace("*__", N).partition(".")
    row = next((r for r in added_values(plan) if (r["object"], r["field"]) == (obj, name)), None)
    if not row or value not in row["values"]:
        raise ValueError(f"the plan does not add {value!r} to {field}")
    found = reader.tooling_query(f"SELECT QualifiedApiName, DurableId FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' "
                                 f"AND QualifiedApiName = {cb.quoted([name])}")
    types = reader.query(f"SELECT Id FROM RecordType WHERE SobjectType = '{obj}'")
    if reader.needs:
        return None
    if types and not cb.route_on(ROUTE["value_record_types"]):
        raise NotYet(f"adding a value to a field whose object has record types ({obj}). The person adds it in Setup, to the field and to the record type")
    custom = str(found[0].get("DurableId") or "").rsplit(".", 1)[-1] if len(found) == 1 else ""
    if not custom.startswith("00N"):
        raise NotYet("adding a value to a standard field. The person adds it in Setup")
    read_soql = f"SELECT Id, FullName, ManageableState, Metadata FROM CustomField WHERE Id = '{custom}'"
    definition = reader.tooling_query(read_soql)
    if reader.needs:
        return None
    if len(definition) != 1 or not definition[0].get("Metadata") or definition[0].get("FullName") != f"{obj}.{name}":
        raise ValueError("the field's own definition could not be read, so nothing is sent")
    if definition[0].get("ManageableState") != "unmanaged":
        raise NotYet("adding a value to a package's field. The person adds it in Setup")
    before = definition[0]["Metadata"]
    listed = ((before.get("valueSet") or {}).get("valueSetDefinition") or {}).get("value") or []
    if (before.get("valueSet") or {}).get("valueSetName") or not listed:
        raise NotYet("adding a value to a list the field does not own (a global value set)")
    if value.casefold() in {cb.value_name(v).casefold() for v in listed}:
        raise ValueError(f"the field already has {value} (it may be inactive), so there is nothing to add")
    xml = reader.definition("CustomField", f"{obj}.{name}")
    if reader.needs:
        return None
    if listed_in(xml[0]["xmlRep"], name) != [cb.value_name(v) for v in listed]:
        raise ValueError("the field's own definition answered two different lists, so nothing is sent. Read it again")
    sent_xml = with_value(xml[0]["xmlRep"], name, value)
    new = {**{k: None for k in listed[-1]}, ("valueName" if "valueName" in listed[-1] else "fullName"): value, "label": value, "default": False}
    after = json.loads(json.dumps(before))
    after["valueSet"]["valueSetDefinition"]["value"].append(new)
    whole = f"{cb.API}/tooling/sobjects/CustomField/{custom}"
    requests = [{"step": "value/whole", "kind": "read", "method": "GET", **cb.apart(cb.get(read_soql, True)), "gives": "value/whole", "waits_for": [],
                 "expects_whole": before, "say": f"The field {row['label']}: read again."},
                {"step": "value/xml", "kind": "read", "method": "GET", "path": METADATA_PATH, "params": {"type": "CustomField", "fullName": f"{obj}.{name}"},
                 "gives": "value/xml", "waits_for": [], "expects_xml": xml[0]["xmlRep"], "say": f"The field {row['label']}: read whole again."},
                {"step": "value", "kind": "replace", "method": "PUT", "path": METADATA_PATH, "type": "CustomField", "waits_for": [], "before": before, "after": after,
                 "body": body("CustomField", f"{obj}.{name}", sent_xml), "read_back": whole,
                 "values": [cb.value_name(v) for v in after["valueSet"]["valueSetDefinition"]["value"]],
                 "say": f"The value {value} on {row['label']}: added."}]
    out = chat_file("value", org, check, requests, f"Add the value {value} to the end of {row['label']} ({obj}.{name}) in {org}? It has "
                    + ", ".join(cb.value_name(v) for v in listed) + ". Its whole definition is sent back with this one value added, and compared after.",
                    f"Shall I add it in {org}?", field=name, value=value, yes_to={
                        "do": ["add", "create", "put"], "what": ["value", "choice", "option"], "names": [value],
                        "where": ["to the list", "to the end", "to the end of the list", "to the field", f"to {row['label']}", f"to the end of {row['label']}", f"to {name}"]})
    out["ids"] = {"value": custom}
    return cb.sealed(out)


def saved_rows(path: str | None) -> dict:
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8")) if path else {}


def chat_main(args, plan: dict, only) -> int:
    import chatbuild as cb
    try:
        if args.chat:
            if args.chat != "fields" and not cb.route_on(ROUTE[args.chat]) or args.chat == "fields" and not any(chat_creates(f) for _, f in chosen(plan, only)):
                raise NotYet(NOT_YET[args.chat])
            made, reader = saved_rows(args.made), cb.RowsOrg(saved_rows(args.rows))
            row = cb.organization(reader)
            if row is None:
                print(json.dumps({"reads": reader.needs, "next": "run it through the connector, save what came back under its key in one JSON file, and run this "
                                  "again with --rows <that file>: the org's namespace is read before anything is asked or written"}, indent=1))
                return 0
            if made:
                cb.intact(made)
            check, org_name = cb.checked_org(row), cb.org_words(row, args.connector)
            if made and (made.get("namespace_check") or {}).get("org_id") != check["org_id"]:
                raise ValueError("the file given with --from was made in another org, so nothing is written")
            state = (chat_fields(plan, org_name, check, reader, only) if args.chat == "fields" else
                     chat_access(plan, org_name, check, made, reader, args.permission_set) if args.chat == "access" else
                     chat_assign(plan, org_name, check, args.person, reader, args.named) if args.chat == "assign" else
                     chat_value(plan, org_name, check, args.field, args.value, reader))
            if reader.needs or state is None:
                print(json.dumps({"reads": reader.needs, "next": "run each through the connector, save what came back under its key in the same file, and run "
                                  "this again; nothing is asked before they are in"}, indent=1))
                return 0
            state["plan"] = str(args.plan)
            pathlib.Path(args.out).write_text(json.dumps(state, indent=1, ensure_ascii=False))
            out = {"ask": state["ask"], "question": state["question"]["id"], "requests": len(state["requests"]), "next": "ask it, as written, in its own message, "
                   "and end the turn; on the yes, chatbuild.py yes with this question's id, then next and sent, one request at a time, then reads and check"}
            left = [field_label(f) for _, f in chosen(plan, only) if args.chat == "fields" and not chat_creates(f)]
            if left:
                out["not_from_chat_yet"] = left
        else:
            org = cb.RowsOrg(saved_rows(args.rows))
            row = cb.organization(org)
            fits = generic_fits(plan, org, only)
            if org.needs:
                out = {"reads": org.needs, "next": "run each through the connector, save what came back under its key in one JSON file, and run this "
                                                   "again with --rows <that file>; repeat while it prints reads"}
            elif args.home:
                rows = summary(plan, only)
                out = {"fields": rows, "ask": home_ask(plan, rows, fits, cb.org_words(row, args.connector), only), "generic": {f: v["field"] for (_, f), v in fits.items()},
                       "next": "ask it, as written, in its own message, and end the turn. Nothing is created and no Form Template is made before every "
                               "question has a field"}
            else:
                out = {"changed": use_generic(plan, fits), "left": [r["label"] for r in (summary(plan, only))],
                       "next": "draw the plan again, then run the dry run again with --chat"}
                pathlib.Path(args.plan).write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    except NotYet as what:
        sys.exit(f"newfields: Not from chat yet: {what}. Nothing was written.")
    except (ValueError, cb.BuildError) as error:
        sys.exit(f"newfields: {error}")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the plan's new fields and their permission set as metadata")
    parser.add_argument("plan")
    parser.add_argument("--out", help="the project folder (an SFDX project), where force-app/ is written")
    parser.add_argument("--list", action="store_true", help="write nothing: print the one ask, every new field with its label, API name, type and object")
    parser.add_argument("--only", help="with --list: comma-separated fields to list (the ones the org lacks, as the build names them)")
    parser.add_argument("--catalog", help="org-catalog's catalog.json (default: the one flow-tool-kit.json names): nothing is listed or written while a "
                                          "field that may already mean the same is not ruled out")
    parser.add_argument("--permission-set", help="the permission set's API name (default: <form>_Form_Fields)")
    parser.add_argument("--home", action="store_true", help="chat: the one question about where the missing fields' answers go, and the reads it needs")
    parser.add_argument("--use-generic", action="store_true", help="chat, on that answer: put the generic Form Submission fields that fit into the plan")
    parser.add_argument("--rows", help="with --home, --use-generic and --chat: the rows of the reads they print, by key")
    parser.add_argument("--chat", choices=["fields", "access", "assign", "value"], help="chat: write one step's requests and its own yes (chatbuild.py gives them out)")
    parser.add_argument("--connector", help="with --home and --chat: the connector's name, as the chat shows it")
    parser.add_argument("--from", dest="made", help="with --chat access, the fields' finished file; without it (another chat's), the plan's fields are read in the org")
    parser.add_argument("--person", action="append", default=[], help="with --chat assign, once per person: their user Id")
    parser.add_argument("--named", action="append", default=[], help="with --chat assign, once per person: their name, as Setup, Users shows it")
    parser.add_argument("--field", help="with --chat value: <Object__c.Field__c>")
    parser.add_argument("--value", help="with --chat value: the one value the plan adds")
    args = parser.parse_args(argv)
    chat = args.home or args.use_generic or args.chat
    if not (args.list or args.out or chat) or (args.chat and not args.out):
        parser.error("--out is required, or --list to see the fields and the ask first")
    plan = json.loads(pathlib.Path(args.plan).read_text())
    only = [bare(x.strip()) for x in (args.only or "").split(",") if x.strip()] or None
    catalog = pathlib.Path(args.catalog) if args.catalog else find_catalog(plan, pathlib.Path(args.plan))
    checked, errors = meaning_problems(plan, catalog, only)
    if errors:
        sys.exit("newfields: " + meaning_stop(errors))
    if chat:
        return chat_main(args, plan, only)
    if args.list:
        try:
            rows, values, shared = summary(plan, only), added_values(plan), global_values(plan)
        except ValueError as error:
            sys.exit(f"newfields: {error}")
        covers = ["writing the files (newfields.py --out), deploying them and assigning the permission set"] if rows else []
        covers += ["adding the choices as extending-the-org.md says"] if values else []
        print(json.dumps({"fields": rows, "values": values, "global_values": shared, "meaning_check": checked if rows else "no new fields to check", "permission_set": permission_set_name(plan, args.permission_set),
                          "assigned_to": ASSIGNED_TO, "ask": ask(plan, rows, args.permission_set),
                          "next": "ask once, in its own message, word for word as the ask above, and create nothing until the yes. The yes covers "
                                  + ", and ".join(covers) + ": ask for none of them again" if covers else "the plan has no new fields" + (", and the list has nothing to ask" if shared else ""),
                          **({"global_values_next": "not in this ask and never covered by its yes: in Claude Code, globalsets.py offer prints one question per "
                                                    "value, each in its own message (build-template, step 3)"} if shared else {})},
                         indent=1, ensure_ascii=False))
        return 0
    if args.permission_set and (plan.get("build") or {}).get("permission_set") != args.permission_set:
        plan.setdefault("build", {})["permission_set"] = args.permission_set
        pathlib.Path(args.plan).write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    try:
        written = write(plan, pathlib.Path(args.out), args.permission_set)
    except ValueError as error:
        sys.exit(f"newfields: {error}")
    print(json.dumps({"written": written, "permission_set": permission_set_name(plan, args.permission_set),
                      "next": "deploy them (sf project deploy start), assign the permission set to you and to the people who fill in the form "
                              "(sf org assign permset), and run the build; the yes to the list covered all three"} if written
                     else {"written": [], "next": "the plan has no new fields"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
