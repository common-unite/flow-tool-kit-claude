#!/usr/bin/env python3
"""The new fields a plan needs, as metadata to deploy before the template is built, so the form saves end to end.

    python3 newfields.py <plan.json> --list [--only <Field__c,...>] [--catalog <catalog.json>] [--permission-set <API name>]
    python3 newfields.py <plan.json> --out <project-dir> [--catalog <catalog.json>] [--permission-set <API name>]
    python3 newfields.py <plan.json> --home [--rows <reads.json>] [--only <Field__c,...>]
    python3 newfields.py <plan.json> --use-generic --rows <reads.json> [--only <Field__c,...>]
    python3 newfields.py <plan.json> --chat fields --rows <reads.json> --out <fields.json> [--only <Field__c,...>]
    python3 newfields.py <plan.json> --chat access --rows <reads.json> [--from <fields.json>] --out <access.json>
    python3 newfields.py <plan.json> --chat assign --rows <reads.json> --person <user Id> --out <assign.json>
        (--answered <build-requests.json> with those three, after a yes to the whole build: what its question named is not asked again)
    python3 newfields.py <plan.json> --chat value --rows <reads.json> --field <Object__c.Field__c> --value <value> --out <value.json>

form-design marks a field it proposes with "new_field": true (and lists it in the plan's questions). This writes one
CustomField file per new field, on the object the plan names (Form Submission, or the object of a component in a paid
org), and one permission set that grants Read and Edit on all of them, for the people who fill in the form (guest
user, portal users or staff). Then deploy with the Salesforce CLI from Claude Code:

    sf project deploy start --source-dir <each file it wrote> --target-org <org-alias>      (printed whole, as `deploy`: never a folder)

Each field gets a description at creation (the documentation standard): what the question captures and where it is
used. On Form Submission there is no inline help by default, because a respondent can see it. The field type comes from
the control; a field the plan's control cannot type (a whole Address, a Repeater) is refused with the reason.
Check each name first with org-catalog's name-check: never create a field with the name of a packaged one.

The meaning check (../../shared/lib/fieldmeaning.py) runs first, against org-catalog's catalog.json: --catalog, else the one the project
config names. While an existing field may already mean the same and the plan does not say why it is not used, nothing is listed or
written, so the one list holds only fields that passed. The fix is in the plan, never a question. No catalog: it was not run, and
the list says so.

The list also names the choices the plan adds to a field the org has (add_values, less the field_values read from the org), so one
yes covers both. No file is written for them: how they are added is in ../../shared/standards/extending-the-org.md.

In claude.ai chat no Form Template is created while a question has no field. --home prints the one question about it (the generic
Form Submission fields, recommended whenever one fits, with chat creating only the rest; chat creates them all, recommended only
when nothing fits; the person by hand; Claude Code), with the generic fields that fit each question, read from the org (an email or
phone question takes a Text Question); --use-generic puts the ones that fit into the plan. --chat writes the requests chatbuild.py gives
out one at a time, each step under the yes to the whole build (--answered) or its own: the fields, then one permission set of chat's own with Read and Edit on exactly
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
import shlex
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import addressparts  # noqa: E402  the parts of an address, each a text field of its own
import stopfirst  # noqa: E402  why it stopped, in the first line
import apiname  # noqa: E402  a name Salesforce takes, made from the form's words
import cardstop  # noqa: E402  no field is made for a card's details (issue 743)
import buildlist  # noqa: E402  the audience a design starts with before anybody said one
import brandimages  # noqa: E402  flow-tool-kit.json's entry for one org, one copy with brand-kit and the emails
from addressparts import permission_field  # noqa: E402  an address part's access is its compound field's (issue 693)
import chatcreates  # noqa: E402  what a single new field cannot be, said before it is promised (issue 705)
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
    if control == "TextInput" or control == "Address" and variant in addressparts.PARTS:
        return "Text", "<length>255</length>"
    raise ValueError(f"{field.get('label') or field.get('field')} cannot be created: {chatcreates.no_field(field) or 'it is not one field'}")


def description(field: dict, form: str) -> str:
    text = field.get("description") or (f"Answer to \"{field.get('label') or field['field']}\" on the {form} form.")
    text = re.sub(r"\s+", " ", text).strip()  # the question only: where the answer is mapped lives on the component's map
    return (text[:1].upper() + text[1:])[:1000]


FIELD_LABEL_LIMIT = 40  # Salesforce's limit on a custom field's own label


def short_label(text: str, limit: int = FIELD_LABEL_LIMIT) -> str:
    """Words cut to fit `limit` so they still read: at the last whole word, less a bracket left open and a trailing comma, colon
    or dash ("Which vehicles can you drive? (select all that apply)" is "Which vehicles can you drive?"). Only a first word longer
    than the limit is cut inside it."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    whole = text[:limit + 1].rsplit(" ", 1)[0] if " " in text[:limit + 1] else ""
    closed = whole[:whole.rfind("(")] if whole.count("(") > whole.count(")") else whole
    return closed.rstrip(" ,;:-") or whole.rstrip(" ,;:-") or text[:limit]


def field_label(field: dict) -> str:
    """The new field's own label in Salesforce: the plan's short label or the question, cut readably to 40 characters."""
    name = field["field"].replace("*__", "")
    return short_label(field.get("short_label") or field.get("label") or name.removesuffix("__c").replace("_", " "))


def question_label(field: dict) -> str:
    """The question's whole words, as the form shows them: what every line the person reads names a field by. The field's own
    label (field_label) is cut to 40 characters for Salesforce; the question never is."""
    return re.sub(r"\s+", " ", field.get("label") or "").strip() or field_label(field)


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


def no_card_fields(plan: dict) -> None:
    """No field is made for a card's or a bank account's detail, before a form is built or without one (issue 743)."""
    if found := cardstop.problems(plan):
        raise ValueError("; ".join(found))


def new_fields(plan: dict) -> list[tuple[str, dict]]:
    """(object, field) for every new field in the plan, once each."""
    components = {c.get("key"): c for c in plan.get("components") or []}
    out, seen = [], set()
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                if not field.get("new_field") or field.get("ux_only"):
                    continue  # a UX-only question (issue 476) is never a new field: it sits on the package's own switch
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
    """The set's name, as it is said before the yes and as it is built: the first one free in the org, once the org was read (issue 748)."""
    read = ((plan.get("intake") or {}).get("org_read") or {}).get("permission_set") or {}
    free = read.get("name") if read.get("form") == (plan.get("template") or {}).get("Name") else None
    return override or (plan.get("build") or {}).get("permission_set") or free or first_set_name(plan)


def first_set_name(plan: dict, override: str | None = None) -> str:
    form = (plan.get("template") or {}).get("Name") or "this"
    return override or (plan.get("build") or {}).get("permission_set") or (apiname.make(form, ending="_Form_Fields", limit=72) if apiname.words(form) else "Form_Fields")


def bare(name: str) -> str:
    return str(name).split(".")[-1].replace("*__", "").removeprefix(N)


def picks(only):
    """Whether a new field is one of these: named with its object ("Contact.Region__c") only that object's, and named alone any of that name. Two objects can have a field of one name."""
    if not only:
        return lambda obj, name: True
    own = lambda n: re.sub(r"^\w+?__(?=\w+__c$)", "", bare(n)).casefold()  # noqa: E731  the org's own prefix, as a stored name has it
    alone = {f(x) for x in only if "." not in str(x) for f in (own, lambda n: bare(n).casefold())}
    whole = {(fieldmeaning.object_key(str(x).split(".", 1)[0]), own(x)) for x in only if "." in str(x)}
    return lambda obj, name: bare(name).casefold() in alone or (fieldmeaning.object_key(obj), own(name)) in whole


def called(plan: dict, full: str) -> str:
    """A new field ("Contact.Region__c") as a command names it: by its name alone, and with its object where the plan has a new field of that name on another."""
    twins = {obj for obj, f in new_fields(plan) if bare(f["field"]).casefold() == bare(full).casefold()}
    return full if len(twins) > 1 else full.split(".", 1)[1]


def summary(plan: dict, only=None) -> list[dict]:
    """Every new field the plan proposes (or only those named), with what the ask shows: label, API name, type, object
    and the questions that use it."""
    wanted = picks(only)
    used = questions(plan)
    rows = []
    for obj, field in new_fields(plan):
        if not wanted(obj, field["field"]):
            continue
        rows.append({"label": question_label(field), "field_label": field_label(field), "api_name": field["field"].replace("*__", ""),
                     "type": type_text(field), "object": obj, "questions": used.get((obj, field["field"]), [])})
    return rows


def short_said(row: dict) -> str:
    """The field's own label, said when Salesforce's 40 characters made it shorter than the question."""
    return f"; its label in Salesforce: {row['field_label']} (40 characters at most)" if row["field_label"] != row["label"] else ""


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
                row = out.setdefault((obj, field["field"].replace("*__", N)), {"label": question_label(field), "values": [],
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
                                                                          "label": question_label(field)})
    return list(out.values())


def find_catalog(plan: dict, plan_path: pathlib.Path, config: str | None = None) -> pathlib.Path | None:
    """org-catalog's catalog.json as the project config names it for the plan's org; None when there is none to read."""
    folder = plan_path.resolve().parent
    for path in [pathlib.Path(config)] if config and pathlib.Path(config).is_file() else [f / "flow-tool-kit.json" for f in (folder, *folder.parents)]:
        if path.is_file():
            entry = org_entry(read_config(path), plan)
            found = path.resolve().parent / str(entry.get("catalog") or "")
            return found if entry.get("catalog") and found.is_file() else None
    return None


def read_config(path: pathlib.Path) -> dict:
    """flow-tool-kit.json, or a stop in words: a file cut off in the middle, or one that is not a JSON object, is said with its
    place and what to do, never as a Python traceback. Nothing is built."""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Stopped: {path} cannot be read: it is cut off or is not JSON (line {exc.lineno}, column {exc.colno}: {exc.msg}). "
                         "Nothing was built. Put back a complete copy, or run ftk-start again to write it, then run this again.")
    if not isinstance(data, dict):
        raise SystemExit(f"Stopped: {path} holds a {type(data).__name__}, not the settings object ftk-start writes. Nothing was built. "
                         "Put back a complete copy, or run ftk-start again to write it, then run this again.")
    return data


def org_entry(config: dict, plan: dict) -> dict:
    """The config's entry for the plan's org (intake.org_id, 15 or 18 characters); with no org named, the only one. An org the
    config does not hold gets {}: another org's edition, audiences, name prefix and catalog are never this one's."""
    return brandimages.org_entry(config, (plan.get("intake") or {}).get("org_id"))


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
    lines = [f"- {r['label']}: {r['api_name']}, {r['type']}, on {r['object']}" + short_said(r) for r in rows]
    return (f"This form needs {len(rows)} new field{'s' if len(rows) != 1 else ''} so every question is in the draft. Creating them changes "
            f"your org: each field below, and one permission set, {permission_set_name(plan, permission_set)}, with Read and Edit on them, "
            f"assigned to {ASSIGNED_TO}.\n" + "\n".join(lines) + "".join(f"\n{x}" for x in left_out(plan, None)) + (f"\n{choices}" if added else "") +
            f"\nCreate these fields and the permission set, {'add these choices, ' if added else ''}and assign it?")


# "Anyone" alone is no guest ("anyone who rents a plot"): only anyone with the link, on the web or without signing in is (issue 679)
GUESTS = ("guest", "public", "anonymous")
NOT_SIGNED_IN = re.compile(r"\banyone\b[^.;]*?\b(?:with (?:the|a) link|online|on the (?:web|internet)|website|without (?:an? )?(?:account|login|signing|logging)|"
                           r"(?:not|never) (?:signed|logged|signing|logging))\b|^\W*anyone\W*$")


ANYBODY = "the people who fill in the form"  # no audience the plan names


def who_fills_it_in(plan: dict) -> str:
    """The people the permission set is for, from the form's audience: never the guest user on an internal form."""
    text = str((plan.get("intake") or {}).get("audience") or "").lower()
    text = NOT_SIGNED_IN.sub(" guests ", text)
    text = re.sub(r"\b(?:no|not|never|without)\b[^,.;]*", "", text)  # "internal staff, not the public" names staff only
    found = [words for words, keys in (("the site guest user", GUESTS),
                                       ("portal users", ("portal", "community", "member", "signed-in", "signed in")),
                                       ("staff", ("internal", "staff", "employee", "admin"))) if any(k in text for k in keys)]
    return " and ".join([", ".join(found[:-1]), found[-1]] if len(found) > 1 else found) or ANYBODY


def had_before(plan: dict, namespace: str | None, opens=()) -> dict:
    """{object.field: label} of the form's questions on fields of the org's own that this form does not add."""
    import orgsets
    new = {orgsets.local(f"{obj}.{f['field'].replace('*__', N)}", namespace) for obj, f in new_fields(plan)}
    return {f: label for f, label in asked_fields(plan, namespace).items() if f not in new and f not in opens}


def left_out(plan: dict, namespace: str | None, opens=()) -> list[str]:
    """What the question says of the form's other fields of the org's own (issue 679): a set of ours opens only the fields this form
    adds (the org connector standard), so a field the org had before is named here, before the yes, and never found out later."""
    had = had_before(plan, namespace, opens)
    if not had:
        return []
    one = len(had) == 1
    return [f"This form also asks {'a field' if one else f'{len(had)} fields'} your org already had, and this permission set does not open {'it' if one else 'them'}: "
            + "; ".join(f"{label} ({name.split('.', 1)[1]}, on {name.split('.', 1)[0]})" for name, label in sorted(had.items())) + f". Whoever fills in the form needs Read and Edit on {'it' if one else 'them'} too, "
            "from a permission set they have already or in Setup."]


def audience_said(plan: dict) -> bool:
    """Whether somebody said who fills the form in. form-design's draw starts every form as one for "public guests", which is a safe start and nobody's word: on 2.2.114 a question told a person
    their form was for the site guest user (issue 817)."""
    intake = plan.get("intake") or {}
    return who_fills_it_in(plan) != ANYBODY and not (intake.get("starter") and intake.get("audience") == buildlist.STARTS_AS)


def set_says(form: str, plan: dict) -> str:
    """The permission set's own description: what it does. It names nobody to give it to, which is the person's to decide; the site
    guest user is said only for a form the plan says guests fill in (issue 679)."""
    return f"Read and edit on the fields the {form} form added." + (" Guests fill in this form, so the site guest user needs them too."
                                                                    if "guest" in who_fills_it_in(plan) and audience_said(plan) else "")


def for_whom(plan: dict) -> str:
    """Who the plan says fills the form in, said as the plan's words before the question names the account (issue 613: "It is
    for the site guest user." opened a question about the connected user, with nothing to say how the two meet). "" when nobody said it."""
    if not audience_said(plan):
        return ""
    who = who_fills_it_in(plan)
    return (f"The form's plan says it is for {who}." + (" A guest user gets the set in Setup, never from chat; this question is about "
            "signed-in people." if "guest" in who else ""))


def permission_set_xml(label: str, entries: list[tuple[str, dict]], says: str | None = None, title: str | None = None) -> str:
    perms = "".join(f"    <fieldPermissions>\n        <editable>true</editable>\n        <field>{esc(obj)}.{esc(f['field'])}</field>\n"
                    "        <readable>true</readable>\n    </fieldPermissions>\n" for obj, f in sorted(entries, key=lambda e: (e[0], e[1]["field"])))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<PermissionSet xmlns="http://soap.sforce.com/2006/04/metadata">\n'
            f"    <description>{esc(says or set_says(label, {}))}</description>\n"
            f"{perms}    <hasActivationRequired>false</hasActivationRequired>\n    <label>{esc(title or (label + ' Form Fields')[:80])}</label>\n"
            "</PermissionSet>\n")


def write(plan: dict, out: pathlib.Path, permission_set: str | None = None) -> list[str]:
    no_card_fields(plan)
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
        title = next((label for n, label in set_pairs(plan, permission_set) if n == name), None)
        path.write_text(permission_set_xml(form, entries, set_says(form, plan), title))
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
         "reuse": "Giving someone a permission set chat did not make, that opens only this form's own fields",
         "guest": "Giving a guest user anything", "group": "A set inside a group", "value": "A value on a field's own list, on an object with no record types",
         "value_record_types": "A value on a field's own list, on an object with record types"}
NOT_YET = {"fields": "creating these fields", "access": "creating a permission set", "assign": "giving someone a permission set",
           "value": "adding a value to a field's list", "reuse": "giving someone a permission set I did not make"}


class NotYet(Exception):
    """A route that is off: said plainly, and nothing is written. `chat_how` is how it gets done, as chat says it."""

    def __init__(self, what: str, chat_how: str | None = None):
        super().__init__(what)
        self.what, self.chat_how = what, chat_how


# Which surface this is comes from the session (which-surface.md, Which surface this is), passed as --surface, as ds_install.py takes it.
# Chat keeps its own words. A Claude Code session that builds through a connector is already in Claude Code (issue 443): it never
# sends the person there; it offers its own Salesforce CLI when that is signed in to this org, and leaves the route out when not.
CLI_CREATES = "I create {them} with the Salesforce CLI, after you say yes to the exact list"


def cli_signed_in(alias: str | None, org_id: str | None = None) -> bool:
    """Whether this Claude Code session reaches the org through the Salesforce CLI: the build's own sign-in check (sforg.Org, which
    runs `sf org display`), and, once the connector's Organization row is read, the CLI's org is that same org."""
    import sforg
    try:
        org = sforg.Org(alias)
        rows = org.query("SELECT Id FROM Organization") if org_id else []
    except sforg.BuildError:
        return False
    return not org_id or bool(rows) and str(rows[0].get("Id") or "")[:15] == str(org_id)[:15]


def not_yet_words(error: NotYet, surface: str = "chat", cli: bool = False) -> str:
    """A route that is off, in this session's words: chat's are today's; Claude Code's name Setup, and its CLI only when signed in."""
    if surface != "code":
        return f"Not from chat yet: {error.what}" + (f". {error.chat_how}" if error.chat_how else "") + ". Nothing was written."
    return (f"Not through the connector yet: {error.what}. Nothing was written. Do it in Setup"
            + (", or say so and I do it with the Salesforce CLI" if cli else "") + ".")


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
        return [PLAIN["Url"]] if variant == "url" else [PLAIN["TextInput"]]  # an email or a phone number is text, its shape checked by the form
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
    taken, out, wanted = used_names(plan), {}, picks(only)
    for obj, field in new_fields(plan):
        if obj != N + "Form_Submission__c" or not wanted(obj, field["field"]):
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
    wanted = picks(only)
    return [(o, f) for o, f in new_fields(plan) if wanted(o, f["field"])]


def home_ask(plan: dict, rows: list[dict], fits: dict, org: str | None = None, only=None, surface: str = "chat", cli: bool = False) -> str:
    """The one question about fields that do not exist: where each answer goes. Nothing is built before every one has a home.
    Whenever the form's generic fields hold a question they are the recommendation, and only the questions nothing holds are
    listed as new: a new field for every question fills an org's field limit within a few forms. Creating them all is
    recommended only when nothing fits; what chat's routes do not reach yet is said plainly. In chat the last way is Claude Code;
    in Claude Code it is this session's own CLI, only when it is signed in (`cli`), and never "Claude Code" (issue 443)."""
    one, them = len(rows) == 1, "it" if len(rows) == 1 else "them"
    off = "Not from chat yet" if surface != "code" else "Not through the connector yet"
    entries = chosen(plan, only)
    able = [question_label(f) for _, f in entries if chat_creates(f)]
    not_yet = [f"{question_label(f)} ({KINDS[field_type(f)[0]]})" for _, f in entries if not chat_creates(f)]
    fit = [f"{question_label(f)} in {fits[(o, f['field'])]['label']}" for o, f in entries if (o, f["field"]) in fits]
    unfit = [f for o, f in entries if (o, f["field"]) not in fits]
    rest = [question_label(f) for f in unfit]
    lines = [f"- {'; '.join(r['questions']) or r['label']}: {r['field_label']}, {r['type']}, on {r['object']}"
             for r, (o, f) in zip(rows, entries) if (o, f["field"]) not in fits]
    if fit:  # what the generic fields hold is said once, in the recommended answer; the list is only what needs a new field
        lines = ([f"The form's generic fields hold {'it' if one else ('all of them' if not rest else f'{len(fit)} of them')}."]
                 + ([f"Only {'this one needs' if len(rest) == 1 else 'these need'} a new field:"] + lines if rest else []))
    here = f" here{' in ' + org if org else ''}"
    options = []
    if fit:
        made = all(chat_creates(f) for f in unfit)
        options.append(f"Use the form's generic fields, with each question's own words as its label: {'; '.join(fit)}"
                       + ("" if not rest else f". I create the new {'one' if len(rest) == 1 else 'ones'}, {', '.join(rest)},{here}, after you say yes to "
                          "the exact list" if made else f". None fits {', '.join(rest)}, so choose another way for that") + " (recommended)")
    if able:
        options.append(f"I create {them if not not_yet else ', '.join(able)}{here}{', each as a new field' if fit else ''}, after you say yes to the exact list"
                       + (f". {off}: {', '.join(not_yet)}, so choose another way for that" if not_yet else ""))
    options.append(f"You add {them} by hand in Setup and tell me; I read the org again and link {them}")
    if surface != "code":
        options.append(f"Claude Code creates {them}")
    elif cli:
        options.append(CLI_CREATES.format(them=them))
    if not fit:
        options[0] += " (recommended)"
    if not able:
        lines.append(f"{off}: creating {', '.join(not_yet)}.")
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

    components = {c.get("key"): c for c in plan.get("components") or []}
    twice = {name for (_, name) in fits if len({o for o, f in new_fields(plan) if bare(f["field"]) == bare(name)}) > 1}  # new on two objects: only this one's own sections follow
    for (obj, name), found in fits.items():
        for page in plan.get("pages") or []:
            for section in page.get("sections") or []:
                on = (components.get(section.get("component")) or {}).get("object") or section.get("object") or "Form_Submission__c"
                for field in section.get("fields") or []:
                    if field.get("field") == name and field.get("new_field") and fieldmeaning.object_key(field.get("object") or on) == fieldmeaning.object_key(obj):
                        field["label"] = question_label(field)
                        field.pop("new_field")
                        field.pop("meaning_check", None)
        for part in ([s for p in plan.get("pages") or [] for s in p.get("sections") or [] if fieldmeaning.object_key((components.get(s.get("component")) or {}).get("object") or s.get("object")) == fieldmeaning.object_key(obj)]
                     if name in twice else [plan.get(k) for k in ("pages", "payment", "url_parameters")]):
            rename(part, name, found["field"])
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
    import whichorg
    text = "\n".join(filter(None, [ask_text, cb.namespace_line(check, name, keeps), whichorg.before(None), shall]))
    asked = cb.question(text)  # it says what was refused, when an answer to it was
    return cb.sealed({"change": change, whichorg.FLAG: True, "org": org, "namespace_check": check, "ask": asked["text"], "question": asked, "requests": requests,
                      "ids": {}, "done": [], **more})


def stored(name: str, namespace: str | None) -> str:
    """The name to send, and the one the org is expected to store: as the plan has it, or under the org's own namespace (a name sent
    without it was refused there). What the org really gave is read by Id."""
    return f"{namespace}__{name}" if namespace and name.count("__") == 1 else name


def held_as(field: dict, meta: dict) -> dict:
    """What the org's component library keeps of it once it is made."""
    values = ((meta.get("valueSet") or {}).get("valueSetDefinition") or {}).get("value") or []
    return {"label": meta.get("label"), "type": meta.get("type"), "help": meta.get("inlineHelpText"), "values": [[str(v.get("fullName")), str(v.get("label") or v.get("fullName"))] for v in values]}


def chat_fields(plan: dict, org: str, check: dict, reader, only=None) -> dict | None:
    """The fields' own yes and its requests: every field's create, sent together (one batch), each with the field skill's Id when it is
    known, then one Tooling read of all their Ids, which alone shows the names the org gave them. One whose name the org has already is
    never sent. None while a read is missing."""
    import chatbuild as cb
    no_card_fields(plan)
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
        step = f"field:{obj}.{name}" if name in names else f"field:{name}"  # one step for each, though two objects have a field of one name
        names.append(name)
        meta, label, full = metadata_json(field, form), question_label(field), f"{obj}.{stored(name, check['namespace'])}"
        values = [str(v.get("fullName")) for v in ((meta.get("valueSet") or {}).get("valueSetDefinition") or {}).get("value") or []]
        requests.append({"step": step, "kind": "create", "method": "POST", "path": cb.FIELD_PATH, "params": {"type": "CustomField", "fullName": full},
                         "type": "CustomField", "batch": "fields", **({"skillId": cb.FIELD_SKILL_ID} if cb.FIELD_SKILL_ID else {}),
                         "body": body("CustomField", full, chat_xml(field, form, full.split(".", 1)[1])), "waits_for": [],
                         "say": f"The field {label}: created.", "label": label, **({"values": values} if values else {}), "held": held_as(field, meta),
                         "read_back": f"{cb.API}/tooling/sobjects/CustomField/{cb.whole_id(step)}",
                         "expect": {f"Metadata.{k}": meta[k] for k in ("label", "type", "length", "precision", "scale", "required", "description") if k in meta}})
    made = [r for r in requests if r["kind"] == "create"]
    if made:  # FullName and Metadata answer for one record a query at most, so the names come from DeveloperName and NamespacePrefix
        ids = ", ".join(f"'{cb.whole_id(r['step'])}'" for r in made)
        found = cb.read("fields/names", f"SELECT Id, DeveloperName, NamespacePrefix FROM CustomField WHERE Id IN ({ids})", "fields/names",
                        "The fields: found in the org." if len(made) > 1 else f"The field {made[0]['label']}: found in the org.", tooling=True)
        requests.append({**found, "names_of": {r["step"]: r["body"]["fullName"] for r in made}})
    rows = summary(plan, [f"{o}.{f['field']}" for o, f in able]) if names else []
    it = "it" if len(rows) == 1 else "them"
    return chat_file("fields", org, check, requests, f"Create {'this field' if len(rows) == 1 else f'these {len(rows)} fields'} in {org}?\n"
                     + "\n".join(f"- {r['label']}: {r['api_name']}, {r['type']}, on {r['object']}" + short_said(r) for r in rows)
                     + f"\nNobody sees {it} until access is given, which I ask about next, on its own. Then who gets it (the permission set), "
                       "and then building the form, each with its own yes.", f"Shall I create {it} in {org}?",
                     name=names[0] if names else None, yes_to={
                         "do": ["create", "add", "make"], "what": ["field", "custom field"] if len(rows) == 1 else ["fields", "custom fields"], "count": len(rows),
                         "names": list(dict.fromkeys([rows[0]["label"], rows[0]["field_label"], rows[0]["api_name"]])) if len(rows) == 1 else [],
                         "later": LATER_STEPS}, stored={n: stored(n, check["namespace"]) for n in names})


# The steps after the fields that their question announces, as a yes may name them ("then carry on with access and the form", issue 627)
LATER_STEPS = ["access", "the access", "the permission set", "permission set", "who gets it", "the form", "building the form"]


def holder_reads(set_id: str) -> list[str]:
    return [f"SELECT AssigneeId, Assignee.Name, Assignee.Username, Assignee.UserType FROM PermissionSetAssignment WHERE PermissionSetId = '{set_id}'",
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
    held_by(people)
    return people


def held_by(people: list[dict] | None) -> list[list[str]]:
    """Who has a set, one user record each: [[the user's Id, name, username]]. A yes is held to these, never to a name alone: two people
    can have the same one (issue 689)."""
    rows = [[str(p.get("AssigneeId") or "")[:15], *(str((p.get("Assignee") or {}).get(k) or "") for k in ("Name", "Username"))] for p in people or []]
    if not all(all(r) for r in rows):
        raise ValueError("who has the permission set could not be read whole, so nothing is asked and nothing is written. Read it again")
    return sorted(rows, key=lambda r: (r[1], r[2], r[0]))


def said_held(rows: list[list[str]]) -> str:
    return ", ".join(f"{name} ({username})" for _, name, username in rows)


def made_before(plan: dict, check: dict, reader) -> list[tuple] | None:
    """The plan's new fields that are in the org, read from it: for when the file that made them is another chat's."""
    import chatbuild as cb
    out = []
    for obj, field in new_fields(plan):
        name = field["field"].replace("*__", "")
        step = f"field:{obj}.{name}" if any(r["step"] == f"field:{name}" for r, _ in out) else f"field:{name}"
        out += [({"step": step, "label": question_label(field)}, f"{obj}.{r['QualifiedApiName']}") for r in reader.tooling_query(
            f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' "
            f"AND QualifiedApiName IN ({cb.quoted(sorted({name, stored(name, check['namespace'])}))})")]
    return None if reader.needs else out


def asked_fields(plan: dict, namespace: str | None) -> dict:
    """{object.field, without the org's own prefix: the question} for every field of the org's own that this form asks. A standard
    field and another package's are never among them."""
    import orgsets
    components, out = {c.get("key"): c for c in plan.get("components") or []}, {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                obj = object_name(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c")
                name = orgsets.local(f"{obj}.{permission_field(str(field.get('field') or '').replace('*__', N))}", namespace)
                if orgsets.own_field(name.split(".", 1)[1]):
                    out.setdefault(name, question_label(field))
    return out


def own_by_object(plan: dict, namespace: str | None) -> dict:
    """{object: [field, ...]} of this form's own fields, as the org stores them, for a query on them."""
    out: dict = {}
    for name in asked_fields(plan, namespace):
        obj, field = (stored(x, namespace) if x.endswith("__c") else x for x in name.split(".", 1))
        out.setdefault(obj, []).append(f"{obj}.{field}")
    return {obj: sorted(fields) for obj, fields in out.items()}


def set_pairs(plan: dict, permission_set: str | None) -> list[tuple[str, str]]:
    import orgsets
    if permission_set:
        orgsets.check_name(permission_set)
    return orgsets.candidates((plan.get("template") or {}).get("Name") or "this", first_set_name(plan, permission_set))


def in_setup(plan: dict, row: dict) -> str:
    return (f"In Setup, Permission Sets, open {row.get('Label')}, look at what it opens, and give it under Manage Assignments to {who_fills_it_in(plan)}, or make a set there "
            "with Read and Edit on this form's fields")


def reusable(plan: dict, check: dict, pairs: list[tuple[str, str]], rows: list[dict], reader) -> dict | None:
    """The one set of this form's name or label that can be given as it is (orgsets.judge). A NotThisOne says why none can, and what to do."""
    import orgsets
    mine = [r for r in orgsets.whole_rows(rows) if orgsets.answers_to(r, pairs[0])]
    fields = asked_fields(plan, check["namespace"])
    needed = {orgsets.local(f"{obj}.{f['field'].replace('*__', N)}", check["namespace"]): question_label(f) for obj, f in new_fields(plan)}
    try:
        return orgsets.judge(mine, fields, needed, check, reader, OPENS)
    except orgsets.NotThisOne as why:
        raise orgsets.NotThisOne(f"your org has the permission set {orgsets.title(mine[0])} already, I did not make it in this conversation, and I can't give it from here: {why}. "
                                 f"{in_setup(plan, mine[0])}. Nothing was asked and nothing was written") from None


def whole_again(good: dict, plan: dict, first: str) -> list[dict]:
    """Chat's own set, read whole again after the yes, before anything is added to it. What it opens is not read again once something was."""
    import chatbuild as cb
    import orgsets
    out = [{**cb.read_again(f"own:{k}", path, found, "What the permission set is and opens: read again."), **({"until": first} if k == "fields" else {})}
           for k, path, found in good["reads"] if k not in ("people", "groups")]
    return [*out, {"step": "own:whole", "kind": "read", "method": "GET", "path": METADATA_PATH, "params": {"type": "PermissionSet", "fullName": orgsets.full_name(good["row"])},
                   "gives": "own:whole", "waits_for": [], "expects_xml": good["xml"], "until": first, "say": "The whole permission set: read again."}]


def own_contents(plan: dict, check: dict, have: dict, reader) -> dict | None:
    """What chat's own set opens, judged from the org as a set it did not make is: a mark in a description and a record in a plan can be
    written by hand, and a set that opens anything else is not added to. None while a read is missing."""
    import orgsets
    rows = reader.query(orgsets.by_id(have["id"]))
    if reader.needs:
        return None
    try:
        return orgsets.judge(rows, asked_fields(plan, check["namespace"]), {}, check, reader, OPENS, grants=True) if orgsets.whole_rows(rows) else None
    except orgsets.NotThisOne as why:
        raise orgsets.NotThisOne(f"the plan says chat made the permission set {have['Name']}, and it does not hold what chat's own set holds, so nothing is added to it: {why}. Look at "
                                 "it in Setup, and add the fields there") from None


def not_new(plan: dict, check: dict, reader, own_set: str = "") -> tuple[list[str], set] | None:
    """(the fields the plan marks as new that the org does not say were made for this form: another description, or a permission set that
    opens them already; those chat's own set opens). A field made in this chat is in its own sealed file, and is not looked at here. None
    while a read is missing."""
    import chatbuild as cb
    mine: set = set()
    form, out = (plan.get("template") or {}).get("Name") or "this", []
    by_object: dict = {}
    for obj, field in new_fields(plan):
        by_object.setdefault(obj, {}).update({n: field for n in {field["field"].replace("*__", ""), stored(field["field"].replace("*__", ""), check["namespace"])}})
    for obj, names in sorted(by_object.items()):
        rows = reader.tooling_query(f"SELECT QualifiedApiName, Description FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' "
                                    f"AND QualifiedApiName IN ({cb.quoted(sorted(names))})")
        opened = reader.query(f"SELECT Field, ParentId, Parent.Label FROM FieldPermissions WHERE SobjectType = '{obj}' AND Parent.IsOwnedByProfile = false AND Field IN "
                              f"({cb.quoted(sorted(f'{obj}.{n}' for n in names))})")
        for r in rows:
            field = names.get(r.get("QualifiedApiName")) or {}
            full = f"{obj}.{r.get('QualifiedApiName')}"
            parents = [x for x in opened if x.get("Field") == full]
            if own_set and any(str(x.get("ParentId"))[:15] == own_set[:15] for x in parents):
                mine.add(full)
                continue
            by = next((str((x.get("Parent") or {}).get("Label")) for x in parents), None)
            if by:
                out.append(f"{question_label(field)} (the permission set {by} opens it already)")
            elif not field or str(r.get("Description") or "").strip() != description(field, form).strip():
                out.append(f"{question_label(field) if field else r.get('QualifiedApiName')} (it was in your org before this form)")
    return None if reader.needs else (out, mine)


def chat_access(plan: dict, org: str, check: dict, made_file: dict | None, reader, permission_set: str | None = None) -> dict | None:
    """The access's own yes: one permission set of chat's own, Read and Edit on exactly the fields just created, on nobody. The set
    chat made for this form before, by its own sealed record, gets the new fields added; no other set is ever touched, whatever the
    plan names, and one of the same name or label is never written over: a new set takes a name and a label the org does not have.
    With no file of fields made here, a set the org has that opens this form's fields is offered as it is, and nothing is asked here
    (chat_assign asks); a field that was there before is not made new by marking it. None while a read is missing."""
    import chatbuild as cb
    import orgsets
    pairs = set_pairs(plan, permission_set)
    kept, mine = (plan.get("build") or {}).get("chat_permission_set"), set()
    if not made_file and not kept:
        rows = reader.query(orgsets.taken_soql(pairs))
        if reader.needs:
            return None
        there = [r for r in orgsets.whole_rows(rows) if orgsets.answers_to(r, pairs[0])]
        own = [r for r in there if r["NamespacePrefix"] in (None, check["namespace"])]
        if own or there and not new_fields(plan):  # a package's set of that label leaves new fields their own set, under another
            good = reusable(plan, check, pairs, rows, reader)
            return good and {"nothing_to_make": f"Your org already has the permission set {orgsets.title(good['row'])}. I did not make it in this conversation. I read all of it, and "
                             "it opens only fields this form asks, so no new one is needed.", "opens": good["lines"],
                             "next": "say that line, then newfields.py --chat assign, which asks who gets it, as its own question. Nothing is written here"}
    if not made_file:
        have = cb.known_set(plan, check, reader)
        found = not_new(plan, check, reader, have["id"] if have else "")
        if reader.needs or found is None:
            return None
        before, mine = found
        if before:
            raise NotYet(f"giving access to a field your org had before: {'; '.join(before)}. A field is not made new by marking it so in the plan (new_field): take that off. "
                         "Who needs it gets it in Setup")
    name = pairs[0][0]
    made = made_before(plan, check, reader) if not made_file else [(r, made_file["ids"].get(r["step"] + "/name")) for r in made_file["requests"] if r["kind"] == "create"]
    if made is None:
        return None
    if made_file and not made or not all(full for _, full in made):
        raise ValueError("the fields' own names are not read yet: finish the fields' file first (chatbuild.py), then give access")
    form = (plan.get("template") or {}).get("Name") or "this"
    have = cb.known_set(plan, check, reader)
    people = holders(have["id"], reader) if have else None
    if reader.needs:
        return None
    if not have and not made:
        raise ValueError("none of this form's new fields is in your org yet, so there is no access to give: create them first (newfields.py --chat fields)" if new_fields(plan) else
                         "this form's plan has no new field, so there is no access to give from here. Who needs a field your org had already gets it in Setup")
    good = own_contents(plan, check, have, reader) if have else None
    if have and good is None:
        return None
    if have:
        there_already = f"{have['Name']}, which I made in {org}"
        made = [(r, full) for r, full in made if orgsets.local(full, check["namespace"]) not in good["opens"]]
    taken = [] if have or reader.needs else reader.query(orgsets.taken_soql(pairs))
    if reader.needs:
        return None
    own = [r for r in taken if orgsets.answers_to(r, pairs[0]) and r.get("NamespacePrefix") in (None, check["namespace"])]
    if own and made_file:  # made by an earlier run of this very step, and not in the plan yet: a second one is not made for the same fields
        try:
            same = reusable(plan, check, pairs, taken, reader)
        except orgsets.NotThisOne:
            same = {"opens": set()}
        if same is None:
            return None
        if all(orgsets.local(full, check["namespace"]) in same["opens"] for _, full in made):
            there_already, made = orgsets.title(same["row"]), []
    if not made:
        return {"nothing_to_make": f"Read and Edit on this form's new fields are in the permission set {there_already} already, so there is nothing to add.",
                "next": "say that line, then newfields.py --chat assign, which asks who gets it, as its own question. Nothing is written here"}
    name, label = (have["Name"], None) if have else orgsets.free(pairs, taken)
    again = [cb.read_again(f"holders:{n}", cb.get(soql), reader.query(soql), "Who has it: read again.") for n, soql in enumerate(holder_reads(have["id"]), 1)] if have else []
    again += whole_again(good, plan, made[0][0]["step"].replace("field:", "access:")) if have else []
    free_still = {**cb.read_again("names", cb.get(orgsets.taken_soql(pairs)), taken, "Its name and its label: read again."), "until": "set",
                  "no_way_on": f"A permission set with the name or the label I asked about ({name}, {label}), or one numbered like it, is in {org} now and was not when I asked, so I made "
                               "nothing. A yes does not go on from this question: I read your org again and ask a new one, with a name and a label that are free."}
    requests = again if have else [free_still, set_request(plan, check, name, label)]
    requests += grants(made)
    these = "this field" if len(made) == 1 else f"these {len(made)} fields"
    start = f"Add {these} to the permission set {name}, which I made in {org}" if have else f"Create the permission set {label} (API name {name}) in {org}"
    other = [orgsets.title(r) for r in taken if orgsets.answers_to(r, pairs[0])]
    beside = [f"Your org has {' and '.join(other)} already, which I did not make here and do not touch, so this one has its own name and label."] if other and not have else []
    who = held_by(people)
    given = f"? {said_held(who)} {'has' if len(who) == 1 else 'have'} it, and will see and fill in" if who else ", given to nobody? It opens"
    yes_to = {"do": ["add"], "what": ["field", "access"] if len(made) == 1 else ["fields", "access"], "count": len(made),
              "names": [made[0][0]["label"], made[0][1].split(".", 1)[-1]] if len(made) == 1 else [],
              "where": [f"to {the}{n}" for the in ("the permission set", "the set", "") for n in ("", f" {name}" if the else name) if the or n]} if have else \
             {"do": ["create", "make", "add"], "what": ["permission set", "set", "access"], "names": [name, label]}
    yes_to["said"] = [f"with Read and Edit on {these} and nothing else", f"with Read and Edit on {these}", "given to nobody"]
    out = chat_file("access", org, check, requests, f"{start}, with Read and Edit on {these} and nothing else{given}:\n"
                    + "\n".join([*(f"- {r['label']}: {full}" for r, full in made), *left_out(plan, check["namespace"], good["opens"] if good else ()), *beside]), f"Shall I {'add' if have else 'create'} it in {org}?",
                    name=None if have else name, keeps="A permission set", yes_to=yes_to, permission_set=name, opens=[r["label"] for r, _ in made], set_record=have,
                    set_label=label, held_by=who)
    out["ids"] = {"set": have["id"]} if have else {}
    return cb.sealed(out)


def set_request(plan: dict, check: dict, name: str, label: str) -> dict:
    """The create of the one permission set of chat's own."""
    import chatbuild as cb
    form = (plan.get("template") or {}).get("Name") or "this"
    meta = {"label": label, "hasActivationRequired": False, "description": f"{set_says(form, plan)} {cb.set_mark(check['org_id'], name, check['checked'])}"}
    return {"step": "set", "kind": "create", "method": "POST", "path": METADATA_PATH, "type": "PermissionSet", "body": body("PermissionSet", name, set_xml(meta)), "waits_for": [],
            "say": f"The permission set {name}: created.", "read_back": f"{cb.API}/sobjects/PermissionSet/{cb.whole_id('set')}?fields=" + ",".join(cb.SET_FIELDS),
            "expect": {"Name": name, "NamespacePrefix": check["namespace"], "Label": label, "Description": meta["description"]}}


def grants(made: list[tuple[dict, str]]) -> list[dict]:
    """Read and Edit on each field just made, one FieldPermissions record each (made: [(its create, its stored name)]). They are saved together,
    up to 200 in one collection call, each record's own result read (chatbuild.py, issue 361), and read back in one query."""
    import chatbuild as cb
    out = []
    for request, full in made:
        row = {"step": request["step"].replace("field:", "access:"), "kind": "create", "object": "FieldPermissions", "method": "POST", "together": "access",
               "path": f"{cb.API}/sobjects/FieldPermissions", "say": f"Access to {request['label']}: added.",
               "body": {"ParentId": cb.whole_id("set"), "SobjectType": full.split(".", 1)[0], "Field": full, "PermissionsRead": True, "PermissionsEdit": True}}
        out.append({**row, "waits_for": cb.waits(row)})
    return out


def person_named(name: str, reader) -> str | None:
    """The Id of the one user of that name, or of that username, which no two users share. None while the read is missing; nobody and
    more than one are both a stop."""
    import chatbuild as cb
    rows = reader.query(f"SELECT Id, Name, Username FROM User WHERE Name = {cb.quoted([name])}" + (f" OR Username = {cb.quoted([name])}" if "@" in name else ""))
    if reader.needs:
        return None
    if len(rows) != 1:
        raise ValueError(f"no user in this org is named {name}: ask for the name as Setup, Users shows it" if not rows else
                         f"{len(rows)} users are named {name} ({', '.join(str(r.get('Username')) for r in rows)}): ask which one, and run it again with that one's username in place of the name")
    return rows[0]["Id"]


def users_soql(people: list[str]) -> str:
    import chatbuild as cb
    return f"SELECT Id, Name, Username, UserType, IsActive FROM User WHERE Id IN ({cb.quoted(sorted(people))})"


def users_again(who: dict) -> dict:
    """The very users the question named, read again after the yes: a name, a username or an account that changed since is a stop."""
    import chatbuild as cb
    return cb.read_again("again:users", cb.get(users_soql(who["people"])), who["users"], "Who gets it: read again.")


def chat_reuse(plan: dict, org: str, check: dict, people: list[str], reader, named: list[str] = (), permission_set: str | None = None) -> dict | None:
    """Giving a set chat did not make, as it is and whole: its own yes, which says chat did not make it here, names everything it opens,
    read from the org before the question and all of it again after the yes, and changes nothing in it. None while a read is missing."""
    import chatbuild as cb
    import orgsets
    pairs = set_pairs(plan, permission_set)
    soql = orgsets.taken_soql(pairs)
    rows = reader.query(soql)
    if reader.needs:
        return None
    if permission_set and not any(orgsets.same_text(r["Name"], permission_set) for r in orgsets.whole_rows(rows)):
        raise ValueError(not_found(permission_set, [r for r in rows if orgsets.answers_to(r, pairs[0])]))
    if not any(orgsets.answers_to(r, pairs[0]) for r in orgsets.whole_rows(rows)):
        raise ValueError("there is no permission set of chat's own for this form yet: finish the access file first (chatbuild.py check). Your org has none of this form's name "
                         f"or label either ({pairs[0][0]}, {pairs[0][1]})")
    if not cb.route_on(ROUTE["reuse"]):
        raise NotYet(NOT_YET["reuse"])
    good = reusable(plan, check, pairs, rows, reader)
    if good is None:
        return None
    row = good["row"]
    who = who_gets(row["Id"], str(row["CreatedById"] or ""), "the account the permission set was made with", people, named, reader)
    if who is None:
        return None
    has = [n for n, user in zip(who["names"], who["people"]) if any(str(p.get("AssigneeId"))[:15] == user[:15] for p in good["people"])]
    if has:
        raise ValueError(f"{', '.join(has)} {'has' if len(has) == 1 else 'have'} the permission set {orgsets.title(row)} already, so there is nothing to give. Ask who else gets it")
    requests = [{**cb.read_again(f"again:{k}", path, found, "What the permission set is and opens: read again."), **({"until": "person:1"} if k == "people" else {})}
                for k, path, found in [("set", cb.get(soql), rows), *good["reads"]]]
    requests.append(users_again(who))
    requests.append({"step": "again:whole", "kind": "read", "method": "GET", "path": METADATA_PATH, "params": {"type": "PermissionSet", "fullName": orgsets.full_name(row)},
                     "gives": "again:whole", "waits_for": [], "expects_xml": good["xml"], "say": "The whole permission set: read again."})
    asked = asked_fields(plan, check["namespace"])
    left = [] if check["namespace"] == N.removesuffix("__") else sorted(label for f, label in asked.items() if f not in good["opens"])
    had = held_by(good["people"])
    text = [f"Give the permission set {orgsets.title(row)} in {org} to {', '.join(who['said'])}? Your org has it already: I did not make it in this conversation, and I change nothing "
            "in it. I read all of it, and this is everything it lets them do:", *(f"- {line}" for line in good["lines"]), "Every one is a field this form asks, and it opens nothing else."]
    text += [f"It does not open these fields of yours that the form also asks: {', '.join(left)}. People need access to those from somewhere else."] if left else []
    text += [f"{said_held(had)} {'has' if len(had) == 1 else 'have'} it now." if had else "Nobody has it now.",
             f"This form's plan says who fills it in: {who_fills_it_in(plan)}. Those are the plan's words, not the permission set's, and who gets it is yours to say. Chat gives it to "
             f"nobody who is not signed in. Say yes for {', '.join(who['said'])}, {who['others']}, or nobody."]
    return chat_file("reuse", org, check, requests + assignments(row["Id"], who), "\n".join(text), f"Shall I assign it to {', '.join(who['names'])} in {org}?",
                     yes_to=yes_to_give([row["Name"], row["Label"]], who))


def not_found(name: str, others: list[dict]) -> str:
    """A set named that the org does not have: no other is asked about in its place before the person chooses."""
    import orgsets
    return (f"your org has no permission set named {name}, so nothing is asked and nothing is given. "
            + (f"This form's own is {' and '.join(map(orgsets.title, others))}: say both, and ask which is meant. " if others else "Ask which is meant. ")
            + "Run it again with the API name they give, or without --permission-set for the form's own")


def who_gets(set_id: str, account: str, which: str, people: list[str], named: list[str], reader) -> dict | None:
    """The people a set would be given to, as the org names them; with nobody given, the account it was made with. None while a read is missing."""
    import chatbuild as cb
    bad = [p for p in people if not cb.RECORD_ID.match(p) or not p.startswith("005")]
    if bad:
        raise ValueError(f"name who gets the set by their user Id or their name, once each (--person <user Id>, --named \"<name>\"): {bad[0]!r} is not an Id")
    people = [*people, *(p for p in [person_named(n, reader) for n in named] if p)]
    if reader.needs:
        return None
    people = list(dict.fromkeys(people)) or ([account] if cb.RECORD_ID.match(account) else [])
    if not people:
        raise ValueError("the account this chat is connected with could not be read, so ask who gets the set by name (--named \"<name>\")")
    users = reader.query(users_soql(people))
    if reader.needs:
        return None
    return known_people(people, users, account, which)


def chat_assign(plan: dict, org: str, check: dict, people: list[str], reader, named: list[str] = (), permission_set: str | None = None) -> dict | None:
    """Giving chat's own set to people: its own yes, naming each person, as the org names them, and everything the set opens, read
    from the org before the question and again after the yes. With nobody given, it asks about the account this chat is connected with
    and says who that is. None while a read is missing."""
    import chatbuild as cb
    import orgsets
    bad = [p for p in people if not cb.RECORD_ID.match(p) or not p.startswith("005")]
    if bad:
        raise ValueError(f"name who gets the set by their user Id or their name, once each (--person <user Id>, --named \"<name>\"): {bad[0]!r} is not an Id")
    have = cb.known_set(plan, check, reader)
    if not have and not reader.needs:
        return chat_reuse(plan, org, check, people, reader, named, permission_set)
    if permission_set and have and have["Name"].casefold() != permission_set.casefold():
        raise ValueError(f"the permission set chat made for this form is {have['Name']}, not {permission_set}, so nothing is asked and nothing is given. Ask which is meant: for "
                         "chat's own, run it again without --permission-set; another one is given in Setup")
    people = [*people, *(p for p in [person_named(n, reader) for n in named] if p)]
    made_by = reader.query(f"SELECT CreatedById FROM PermissionSet WHERE Id = '{have['id']}'") if have else []
    if reader.needs:
        return None
    account = str(made_by[0].get("CreatedById") or "") if len(made_by) == 1 else ""
    people = list(dict.fromkeys(people)) or ([account] if cb.RECORD_ID.match(account) else [])
    if not people:
        raise ValueError("the account this chat is connected with could not be read, so ask who gets the set by name (--named \"<name>\")")
    users = reader.query(users_soql(people))
    what = opens(have["id"], reader) if have else None
    if reader.needs or what is None:
        return None
    # whose account it is: known when this very chat made the set with it, else only that the set was made with it
    which = "the account this chat is connected with" if have.get("session") == cb.here() else "the account the permission set was made with"
    who = known_people(people, users, account, which)
    requests = [cb.read_again(f"opens:{k}", path, rows, "What the permission set opens: read again.") for k, path, rows in what[1]] + [users_again(who)] + assignments(have["id"], who)
    said = ", ".join(who["said"])
    opened = {orgsets.local(str(r.get("Field")), check["namespace"]) for k, _, rows in what[1] if k == "fields" for r in rows}
    return chat_file("assign", org, check, requests, f"Give the permission set {have['Name']} in {org} to {said}? This is everything it lets them do, read from your org:\n"
                     + "\n".join(f"- {line}" for line in what[0]) + "".join(f"\n{x}" for x in left_out(plan, check["namespace"], opened)) + f"\n{(for_whom(plan) + ' ').lstrip()}Say yes for {said}, {who['others']}, or nobody.",
                     f"Shall I assign it to {', '.join(who['names'])} in {org}?", yes_to=yes_to_give([have["Name"]], who),
                     gives={"set": have["Name"], "people": who["people"], "names": who["said"], "users": identities(who["users"]), "opens": what[0],  # what a yes to the whole build is held to (issue 676)
                            "own": have.get("session") == cb.here() and who["people"] == [account] and str(who["users"][0]["IsActive"]).lower() == "true"})


def identities(users: list[dict]) -> dict:
    """{the user's Id: [name, username, whether active]}: what a yes that names people is held to."""
    return {str(u["Id"])[:15]: [u["Name"], u["Username"], str(u["IsActive"]).lower() == "true"] for u in users}


def known_people(people: list[str], users: list[dict], account: str, which: str) -> dict:
    """Each person as the org has them, and how the question says them. A guest, and anyone it cannot read, is a stop."""
    import chatbuild as cb
    known = {str(u.get("Id"))[:15]: u for u in users}
    if set(known) != {p[:15] for p in people} or not all(u.get("Name") and u.get("Username") and u.get("UserType") and str(u.get("IsActive")).lower() in ("true", "false") for u in users):
        raise ValueError("not everyone named is a user in this org, so nothing is written")
    if any(u["UserType"] == "Guest" for u in users) and not cb.route_on(ROUTE["guest"]):
        raise NotYet("giving something to anyone who is not signed in (a guest user)", "The person does it in Setup")
    names = ["anyone who is not signed in" if known[user[:15]]["UserType"] == "Guest" else known[user[:15]]["Name"] for user in people]
    own = [n for n, user in zip(names, people) if user[:15] == account[:15]]
    said = []
    for n, user in zip(names, people):
        about = [] if n != known[user[:15]]["Name"] else [known[user[:15]]["Username"]]  # two people can have one name, never one username
        about += [which] if user[:15] == account[:15] else []
        about += ["not active in the org"] if str(known[user[:15]]["IsActive"]).lower() == "false" else []
        said.append(n + (f" ({', '.join(about)})" if about else ""))
    others = "another person's name" if own or not account else f"another person's name, {which}"
    return {"people": people, "names": names, "said": said, "others": others, "own": own, "which": which, "users": users}


def assignments(set_id: str, who: dict) -> list[dict]:
    """One PermissionSetAssignment for each person; two or more are saved together in one collection call (issue 361)."""
    import chatbuild as cb
    return [{"step": f"person:{n}", "kind": "create", "object": "PermissionSetAssignment", "method": "POST", "waits_for": [], "together": "assign",
             "path": f"{cb.API}/tooling/sobjects/PermissionSetAssignment", "body": {"AssigneeId": user, "PermissionSetId": set_id},
             "say": f"The permission set for {name}: added."} for n, (user, name) in enumerate(zip(who["people"], who["names"]), 1)]


THE_ONE = ["that user", "this user", "the user", "that person", "this person", "the person"]  # the one person a question names, said back


def yes_to_give(sets: list[str], who: dict) -> dict:
    """What a yes to giving a set may say. The question names each person; when it names one, "that user" or "that person" can only
    be them, so it is a yes too (a rehearsal's "yes, assign it to that user" was refused). With two or more, only their names."""
    names = who["names"]
    one = [*who["said"], *(f"{name} ({u['Username']})" for name, u in zip(names, who["users"])), *(u["Username"] for u in who["users"])] if len(names) == 1 else []
    return {"do": ["assign", "give", "add", "make"], "what": ["permission set", "set", "assignment", "access"], "names": sets,
            "who": [", ".join(names), *one, *(THE_ONE if len(names) == 1 else []),
                    *([who["which"], "that account", "this account"] if who["own"] and len(names) == 1 else []),
                    *([", ".join(names[:-1]) + f" and {names[-1]}", f"{names[0]} and {names[1]}"] if len(names) == 2 else [])]}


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


OWN_ROWS = re.compile(r"rows-(?:fields|access|assign|form-requests|reuse)-\w+\.json")  # what wholebuild.next_steps and chatbuild.reuse_next call the rows of their steps


def rows_there(path: str | None) -> str | None:
    """The path of the rows, or None for one the printed steps name and this run is the first of: its reads are not made yet. Any other path that is not there is an
    error when it is read, never an empty answer (issue 740)."""
    return None if path and OWN_ROWS.fullmatch(pathlib.Path(path).name) and not pathlib.Path(path).exists() else path


def org_rows(path: str | None, form: str | None = None) -> dict:
    """The org's answers a command works from, each while it stands."""
    return __import__("chatbuild").org_answers(path, form) if path else {}


def saved_rows(path: str | None) -> dict:
    """What a file or a folder of answers holds."""
    return __import__("chatbuild").saved_answers(path) if path else {}


def keeps_its_inputs(out: str | None, **inputs) -> None:
    """A command never writes over a file it reads: the one that holds the yes is read again by every later step (issue 689)."""
    for what, path in inputs.items():
        if out and path and pathlib.Path(out).resolve() == pathlib.Path(path).resolve():
            raise ValueError(f"--out {out} is the file given with --{what.replace('_', '-')}, which would be written over. Nothing was done: give --out another name")


def chat_main(args, plan: dict, only) -> int:
    import chatbuild as cb
    row = None
    code = args.surface == "code"
    try:
        if args.chat:
            if args.chat != "fields" and not cb.route_on(ROUTE[args.chat]) or args.chat == "fields" and not any(chat_creates(f) for _, f in chosen(plan, only)):
                raise NotYet(NOT_YET[args.chat])
            keeps_its_inputs(args.out, answered=args.answered, **{"from": args.made}, rows=args.rows, plan=args.plan)
            import wholebuild
            made, reader = saved_rows(args.made), cb.RowsOrg({**(wholebuild.still_stands(args.answered, args.chat == "fields") if args.answered else {}), **org_rows(rows_there(args.rows))})
            import orgfacts
            reader.facts = orgfacts.load(pathlib.Path(args.plan).parent, args.answered)
            if args.answered:  # said before what the unfinished step lacks is met as something else
                wholebuild.past(saved_rows(args.answered), args.chat, None)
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
                     chat_assign(plan, org_name, check, args.person, reader, args.named, args.permission_set) if args.chat == "assign" else
                     chat_value(plan, org_name, check, args.field, args.value, reader))
            if reader.needs or state is None:
                print(json.dumps({"reads": reader.needs, "next": "run them all in one message, as parallel tool calls, save what came back under each key in the same file, and run "
                                  "this again; nothing is asked before they are in"}, indent=1))
                return 0
            if "nothing_to_make" in state:
                print(json.dumps(state, indent=1, ensure_ascii=False))
                return 0
            state["plan"] = str(args.plan)
            if args.answered:  # the yes to the whole build (issue 676), held to what that question named
                whole = saved_rows(args.answered)
                cb.intact(whole)
                if cb.another_design(whole, plan):  # nothing of a yes is written for a design it was not about, the field and its access included (issue 784)
                    import madesofar
                    raise ValueError(f"the design changed after that yes, so nothing more is written. {madesofar.said(whole)} Run buildtemplate.py's dry run again and ask its question")
                wholebuild.past(whole, args.chat, args.out)
                state = wholebuild.carried(wholebuild.given_at_once(state, whole) if args.chat == "access" else state, whole, rows=args.rows)
                pathlib.Path(args.answered).write_text(json.dumps(whole, indent=1, ensure_ascii=False))
            pathlib.Path(args.out).write_text(json.dumps(state, indent=1, ensure_ascii=False))
            if state.get("yes"):
                print(json.dumps({"requests": len(state["requests"]), **({"say_now": state["say_now"]} if state.get("say_now") else {}), "next": state["next"]}, indent=1, ensure_ascii=False))
                return 0
            out = {"ask": state["ask"], "question": state["question"]["id"], "requests": len(state["requests"]), "next": "ask it, as written, in its own message, "
                   "and end the turn; on the yes, chatbuild.py yes with this question's id, then next (the read of the org goes back with next --org) and sent, " + ("every field at once, sent together in one message, "
                   if args.chat == "fields" else "one request at a time, ") + "then reads and check"}
            left = [question_label(f) for _, f in chosen(plan, only) if args.chat == "fields" and not chat_creates(f)]
            if left:
                out["not_from_chat_yet"] = left
        else:
            org = cb.RowsOrg(org_rows(rows_there(args.rows)))
            import fromlibrary
            if fromlibrary.used(plan) and not args.rows and not code:  # a new form asks its org's library, never the org (issue 753)
                org.library = fromlibrary.held(plan, args.plan)
                if org.library is None:
                    raise fromlibrary.first_the_library(plan, args.plan)
            row = cb.organization(org)
            fits = generic_fits(plan, org, only)
            if org.needs:
                out = {"reads": org.needs, "next": "run them all in one message, as parallel tool calls, save what came back under each key in one JSON file, and run this "
                                                   "again with --rows <that file>; repeat while it prints reads"}
            elif args.home:
                rows = summary(plan, only)
                cli = code and cli_signed_in(args.org, row.get("Id"))
                out = {"fields": rows, "ask": home_ask(plan, rows, fits, cb.org_words(row, args.connector), only, args.surface, cli),
                       "generic": {f: v["field"] for (_, f), v in fits.items()},
                       "next": "ask it, as written, in its own message, and end the turn. Nothing is created and no Form Template is made before every "
                               "question has a field. They chose that you create them: buildtemplate.py --dry-run --chat --create-fields, whose one question names them and the whole build"}
            else:
                out = {"changed": use_generic(plan, fits), "left": [r["label"] for r in (summary(plan, only))],
                       "next": "draw the plan again, then run the dry run again with --chat"}
                pathlib.Path(args.plan).write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    except NotYet as what:
        sys.exit("newfields: " + not_yet_words(what, args.surface, code and cli_signed_in(args.org, (row or {}).get("Id"))))
    except cb.Steps as first:  # nothing is wrong: something else comes first
        print(first)
        return 0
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
    parser.add_argument("--permission-set", help="the permission set's API name (default: <form>_Form_Fields); with --chat assign, the set of that name the org has")
    parser.add_argument("--home", action="store_true", help="chat: the one question about where the missing fields' answers go, and the reads it needs")
    parser.add_argument("--use-generic", action="store_true", help="chat, on that answer: put the generic Form Submission fields that fit into the plan")
    parser.add_argument("--rows", help="with --home, --use-generic and --chat: the rows of the reads they print, by key")
    parser.add_argument("--chat", choices=["fields", "access", "assign", "value"], help="chat: write one step's requests and its own yes (chatbuild.py gives them out)")
    parser.add_argument("--connector", help="with --home and --chat: the connector's name, as the chat shows it")
    parser.add_argument("--surface", default="chat", choices=["chat", "code"],
                        help="with --home and --chat: code in a Claude Code session that builds through a connector (which-surface.md, Which surface this is); "
                             "its words never send the person to Claude Code, and offer the Salesforce CLI only when it is signed in to this org")
    parser.add_argument("--org", help="with --surface code: the Salesforce CLI's alias for this org (default: the CLI's default org)")
    parser.add_argument("--from", dest="made", help="with --chat access, the fields' finished file; without it (another chat's), the plan's fields are read in the org")
    parser.add_argument("--answered", help="with --chat fields, access and assign: the file whose question named the whole build and had its yes. What that question "
                                           "named is not asked again; anything else is")
    parser.add_argument("--person", action="append", default=[], help="with --chat assign, once per person: their user Id")
    parser.add_argument("--named", action="append", default=[], help="with --chat assign, once per person: their name, as Setup, Users shows it")
    parser.add_argument("--field", help="with --chat value: <Object__c.Field__c>")
    parser.add_argument("--value", help="with --chat value: the one value the plan adds")
    args = parser.parse_args(argv)
    chat = args.home or args.use_generic or args.chat
    if not (args.list or args.out or chat) or (args.chat and not args.out):
        parser.error("--out is required, or --list to see the fields and the ask first")
    plan = json.loads(pathlib.Path(args.plan).read_text())
    only = [x.strip() for x in (args.only or "").split(",") if x.strip()] or None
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
                      "deploy": "sf project deploy start " + " ".join(f"--source-dir {shlex.quote(f)}" for f in written) + " --target-org <org-alias>",
                      "next": "deploy them (the deploy command here: these files and no others), assign the permission set to you and to the people who fill in the form "
                              "(sf org assign permset), and run the build; the yes to the list covered all three"} if written
                     else {"written": [], "next": "the plan has no new fields"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(stopfirst.run(main))
