"""Several choices in one answer, as a list a person can read (issue 696).

Salesforce keeps the answer to a multi-select picklist as one text, "Composting;Seed Starting", and an email template prints it that
way: a Lightning template only puts a value in, and has nothing that changes one. Flow Tool Kit has no field that holds the list either.
What Salesforce documents for it is a formula field with one INCLUDES for each choice (Knowledge article 000381324, "Formula field based
on picklist 'multi-select' field values"), so that is what is offered: one Text formula on Form Submission for each such answer an email
merges, named after it, with Read on it in a permission set of its own.

    multi_selects(org)          the multi-select answers the org context knows, by the name the plan merges them with
    offer(entry)                the field that shows one of them as a list, or {"why": why there is none}
    renamed / noted             an email that merges the list, or one that keeps the stored text and says what the semicolon is
    chat(...)                   the requests that make the fields and their access from chat, and the question's lines about them

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from xml.sax.saxutils import escape

import letterhead as lh

MULTI = ("Picklist (Multi-Select)", "MultiselectPicklist")  # as FieldDefinition says it, and as metadata does
MOST = 3900  # characters in one formula (Salesforce Help, Formula Field Limits)
NAME, LABEL = 40, 40  # a custom field's own limits, the name without __c
NOTE = "a semicolon separates each choice"
ROUTE = "New field: A multi-select's choices as a list, for an email"
ACCESS, ASSIGN = "A permission set of chat's own, with access to its fields", "Giving someone a permission set"
KEPT = "Salesforce keeps several choices as one text with semicolons (\"One;Two\"), and an email template cannot change that."


def plain(name: str) -> str:
    """A field's own name: no namespace and no __c."""
    return re.sub(r"^\w+?__(?=\w+__c$)", "", name).removesuffix("__c")


def list_name(source: str, marked: bool = False) -> str:
    """The list field of one answer. A name cut short, or one another answer would have too (`marked`), carries six characters made from
    the answer's whole API name: two answers never have one field."""
    own, end = plain(source), "_List"
    if marked or len(own) > NAME - len(end):
        end = f"_{hashlib.sha256(source.casefold().encode()).hexdigest()[:6]}_List"
    return own[:NAME - len(end)].rstrip("_") + end + "__c"


def list_names(sources) -> dict:
    """{an answer's API name: its list field}: FlowToolKit__Topics__c and the org's own Topics__c each have one of their own."""
    sources = set(sources)
    times = Counter(list_name(s).casefold() for s in sources)
    return {s: list_name(s, times[list_name(s).casefold()] > 1) for s in sources}


def two_answers(fields: list[dict]) -> list[str]:
    """The names of list fields that would show more than one answer: none is ever built or sent."""
    shows_of: dict = {}
    for f in fields:
        shows_of.setdefault(f["name"].casefold(), (f["name"], set()))[1].add(f["source"])
    return sorted(f"{name} would show {' and '.join(sorted(sources))}" for name, sources in shows_of.values() if len(sources) > 1)


def own_row(rows: dict, name: str) -> dict | None:
    """The org's own field by that name, with the org's prefix or without: a packaged one is another field."""
    return next((r for n, r in rows.items() if n.casefold() == name.casefold()
                 or (not n.startswith("FlowToolKit__") and f"{plain(n)}__c".casefold() == name.casefold())), None)


def list_label(label: str) -> str:
    return label[:LABEL - len(" List")].rstrip() + " List"


def multi_selects(org: dict, catalog: dict | None = None) -> dict:
    """{the name a plan merges: {"api", "label", "name": its list field, "values": [(value, label)], "there": the list field's own row or None}},
    from what chatemail.py context wrote, or from the rows of the two queries in references/emails-format.md. org-catalog's catalog knows
    which answers are multi-selects too, though not their choices."""
    out = {m["field"]: m for m in (org or {}).get("multi_selects") or []}
    index = ((catalog or {}).get("fields_index") or {}).get(lh.SUBMISSION) or {}
    rows = {n: {"QualifiedApiName": n, "DataType": f.get("type"), "Label": f.get("label")} for n, f in (index.get("fields") or {}).items() if isinstance(f, dict)}
    rows.update({f["QualifiedApiName"]: f for f in (org or {}).get("submission_fields") or [] if isinstance(f, dict) and f.get("QualifiedApiName")})
    names = list_names(n for n, row in rows.items() if row.get("DataType") in MULTI)
    for source, name in names.items():
        out.setdefault(source, entry(source, rows[source], (org or {}).get("picklist_values") or [], own_row(rows, name), name))
    return out


def entry(field: str, row: dict, values: list, there: dict | None, name: str) -> dict:
    api = row["QualifiedApiName"]
    mine = [v for v in values if (v.get("EntityParticle") or {}).get("QualifiedApiName") == api]
    return {"field": field, "api": api, "label": row.get("Label") or lh.label_for(field), "name": name, "there": there,
            "values": [[str(v["Value"]), str(v.get("Label") or v["Value"])] for v in mine if v.get("Value")]}


def separator(values: list) -> str:
    return "; " if any("," in label for _, label in values) else ", "


def formula(api: str, values: list) -> str:
    """One INCLUDES for each choice, by its API name, each with the separator before it, and the first separator cut off."""
    def text(value: str) -> str:
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    sep = separator(values)
    return "MID(" + " & ".join(f"IF(INCLUDES({api}, {text(value)}), {text(sep + label)}, \"\")" for value, label in values) + f", {len(sep) + 1}, {MOST})"


def description(api: str, label: str, sep: str) -> str:
    return (f"{shows(api)} with a {'comma' if sep == ', ' else 'semicolon and a space'} between them, for emails. "
            f"A choice added to {label} later shows here only once it is added to this formula.")


def shows(api: str) -> str:
    return f"The choices picked in {api}, as a list"


def is_list_of(api: str, row: dict | None) -> bool:
    """Whether a field the org has by that name is this very list, by its kind and its own description."""
    return bool(row) and str(row.get("DataType") or "").startswith("Formula") and str(row.get("Description") or "").startswith(shows(api))


def offer(m: dict) -> dict:
    """The list field for one multi-select answer, or {"why"} when there is none to offer."""
    name = m.get("name") or list_name(m["api"])
    if m.get("there") and str(m["there"].get("DataType") or "").startswith("Formula") and "Description" not in m["there"]:
        return {"why": f"the org has a field named {name}, and what it shows was not read (its Description)"}
    if m.get("there") and not is_list_of(m["api"], m["there"]):
        return {"why": f"the org has another field named {name}"}
    if not m.get("values"):
        return {"why": "its choices were not read from the org"}
    made = formula(m["api"], m["values"])
    if len(made) > MOST:
        return {"why": f"its {len(m['values'])} choices need a formula of {len(made)} characters, and Salesforce takes {MOST}"}
    return {"name": name, "label": list_label(m["label"]), "source": m["api"], "source_label": m["label"], "choices": len(m["values"]), "formula": made,
            "description": description(m["api"], m["label"], separator(m["values"])), "exists": bool(m.get("there"))}


# ---------------------------------------------------------------- the email's own words
def each_text(email: dict, change) -> dict:
    out = {**email, **{k: change(email[k]) for k in ("subject", "heading") if isinstance(email.get(k), str)}}
    if email.get("body"):
        out["body"] = [change(str(p)) for p in email["body"]]
    return out


def renamed(email: dict, source: str, name: str) -> dict:
    return each_text(email, lambda text: lh.MERGE.sub(lambda m: "{{" + name + "}}" if m[1] == source else m[0], text))


def noted(email: dict, source: str) -> dict:
    """The stored text, and beside it in the body what the semicolon is. `choices_note` holds the words, for an email in another language."""
    note = str(email.get("choices_note") or NOTE)

    def change(text: str) -> str:
        if note in text or "semicolon" in text.lower():
            return text
        return lh.MERGE.sub(lambda m: f"{m[0]} ({note})" if m[1] == source else m[0], text)
    return {**email, "body": [change(str(p)) for p in email.get("body") or []]}


def sample_list(value, sep: str = ", ") -> str:
    return sep.join(x.strip() for x in str(value).split(";") if x.strip())


# ---------------------------------------------------------------- as metadata
def field_parts(f: dict, name: str) -> list[str]:
    return [f"<fullName>{escape(name)}</fullName>", f"<label>{escape(f['label'])}</label>", f"<description>{escape(f['description'])}</description>",
            "<type>Text</type>", f"<formula>{escape(f['formula'])}</formula>", "<formulaTreatBlanksAs>BlankAsBlank</formulaTreatBlanksAs>",
            "<required>false</required>"]


HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n'
XMLNS = 'xmlns="http://soap.sforce.com/2006/04/metadata"'


def field_xml(f: dict) -> str:
    return f"{HEAD}<CustomField {XMLNS}>\n" + "".join(f"    {p}\n" for p in field_parts(f, f["name"])) + "</CustomField>\n"


def set_pairs(form: str, tries: int = 6) -> list[tuple[str, str]]:
    """(API name, label) of the permission set, in the order they are tried. 80 characters at most: the end of the form's name goes."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", form).strip("_") or "Form"
    slug = slug if slug[0].isalpha() else "Form_" + slug
    out = []
    for n in range(1, tries + 1):
        end, words = "_Email_Fields" + (f"_{n}" if n > 1 else ""), " Email Fields" + (f" {n}" if n > 1 else "")
        out.append((slug[:80 - len(end)].rstrip("_") + end, form[:80 - len(words)].rstrip() + words))
    return out


# Every set those names could meet, whatever the form: what Claude Code reads before a name is taken
SETS_SOQL = "SELECT Name, Label FROM PermissionSet WHERE Name LIKE '%Email_Fields%' OR Label LIKE '%Email Fields%'"


def free_set(form: str, taken: list[dict]) -> tuple[str, str] | None:
    """The first (API name, label) that no set in `taken` has, or None. A deploy onto a set the org has would change that set, and giving it
    to someone gives all it opens: a set of ours is always a new one."""
    held = {str(row[k]).casefold() for row in taken for k in ("Name", "Label")}
    return next((pair for pair in set_pairs(form) if not {x.casefold() for x in pair} & held), None)


def set_says(form: str) -> str:
    return f"Read on the list fields the {form} form's emails show. Whoever the email is rendered as needs it."


def set_xml(form: str, fields: list[dict], label: str) -> str:
    access = "".join(f"    <fieldPermissions>\n        <editable>false</editable>\n        <field>{lh.SUBMISSION}.{escape(f['name'])}</field>\n"
                     "        <readable>true</readable>\n    </fieldPermissions>\n" for f in sorted(fields, key=lambda f: f["name"]))
    return (f"{HEAD}<PermissionSet {XMLNS}>\n    <description>{escape(set_says(form))}</description>\n{access}"
            f"    <hasActivationRequired>false</hasActivationRequired>\n    <label>{escape(label)}</label>\n</PermissionSet>\n")


# ---------------------------------------------------------------- from chat
def in_org(fields: list[dict], read, cb, namespace: str | None) -> tuple[list[dict], list[dict]]:
    """(the list fields still to make, those the org has), read now: another email of this form may have made one since the build. A
    field by that name that is something else is a stop."""
    if not fields:
        return [], []
    import newfields
    twice = two_answers(fields)
    if twice:
        raise ValueError(f"one field cannot show two answers ({'; '.join(twice)}): read the org context again and build again")
    called = {newfields.stored(f["name"], namespace): f for f in fields}
    rows = {r["QualifiedApiName"]: r for r in read(f"SELECT QualifiedApiName, DataType, Description FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = "
                                                   f"'{lh.SUBMISSION}' AND QualifiedApiName IN ({cb.quoted(sorted(called))})", True)}
    other = sorted(n for n, f in called.items() if n in rows and not is_list_of(f["source"], rows[n]))
    if other:
        raise ValueError(f"your org has another field named {', '.join(other)}, so the list has no field to come from: read the org context again and build again")
    return [f for n, f in called.items() if n not in rows], [f for n, f in called.items() if n in rows]


def by_hand(new: list[dict], namespace: str | None) -> str:
    """What is offered while the route is off: the field, named, with all a person needs to add it in Setup, or the email without it."""
    import newfields
    fields = "\n".join(f"- {f['label']}: Field Name {f['name'].removesuffix('__c')}, type Formula, returns Text\n  Formula: {f['formula']}\n  Description: {f['description']}" for f in new)
    called, those = " and ".join(f"{f['label']} ({newfields.stored(f['name'], namespace)})" for f in new), "it" if len(new) == 1 else "them"
    return (f"making {called}, which shows {' and '.join(f['source_label'] for f in new)} as a list. {KEPT} Offer both, in one message, and end the turn:\n"
            f"A. The person adds {those} in Setup, Object Manager, Form Submission, Fields & Relationships, with exactly these values, and gives Read on {those} to the account this chat "
            f"is connected with, and to the user the conversion runs as when the org names one. Then run context and the build again, and this step.\n{fields}\n"
            f"B. No new field: build again with emailbuild.py build --no-list-field, and this step. The email then says that {NOTE}")


def chat(new: list[dict], form: str, read, org, cb) -> tuple[list[dict], list[str]]:
    """(the requests, the question's lines) for the fields to make, a permission set with Read on them alone, and that set for the account
    this chat is connected with: Salesforce shows a field in an email only to a user who can read it."""
    import chatchange
    import newfields
    import orgsets
    import wholebuild
    off = next((r for r in (ROUTE, ACCESS, ASSIGN) if not cb.route_on(r)), None)
    if off:
        raise chatchange.NotYet(by_hand(new, org.namespace))
    pairs = set_pairs(form)
    soql = orgsets.taken_soql(pairs)
    taken = read(soql)
    name, label = orgsets.free(pairs, taken)
    creates = []
    for f in new:
        full, step = f"{lh.SUBMISSION}.{newfields.stored(f['name'], org.namespace)}", f"field:{f['name']}"
        xml = f"<CustomObject {XMLNS}><fields>{''.join(field_parts(f, full.split('.', 1)[1]))}</fields></CustomObject>"
        creates.append({"step": step, "kind": "create", "method": "POST", "path": cb.FIELD_PATH, "params": {"type": "CustomField", "fullName": full}, "type": "CustomField",
                        "batch": "fields", **({"skillId": cb.FIELD_SKILL_ID} if cb.FIELD_SKILL_ID else {}), "body": newfields.body("CustomField", full, xml),
                        "waits_for": [], "say": f"The field {f['label']}: created.", "label": f["label"], "read_back": f"{cb.API}/tooling/sobjects/CustomField/{cb.whole_id(step)}",
                        "expect": {f"Metadata.{k}": f[k] for k in ("label", "description", "formula")}})
    ids = ", ".join(f"'{cb.whole_id(r['step'])}'" for r in creates)
    names = {**cb.read("fields/names", f"SELECT Id, DeveloperName, NamespacePrefix FROM CustomField WHERE Id IN ({ids})", "fields/names", "The new field: found in the org.", tooling=True),
             "names_of": {r["step"]: r["body"]["fullName"] for r in creates}}
    free_still = {**cb.read_again("names", cb.get(soql), taken, "Its name and its label: read again."), "until": "set"}
    made = {"step": "set", "kind": "create", "method": "POST", "path": newfields.METADATA_PATH, "type": "PermissionSet", "waits_for": [],
            "body": newfields.body("PermissionSet", name, newfields.set_xml({"label": label, "description": set_says(form)})), "say": f"The permission set {name}: created.",
            "read_back": f"{cb.API}/sobjects/PermissionSet/{cb.whole_id('set')}?fields=" + ",".join(cb.SET_FIELDS),
            "expect": {"Name": name, "NamespacePrefix": org.namespace, "Label": label, "Description": set_says(form)}}
    access = [{**r, "body": {**r["body"], "PermissionsEdit": False}, "say": r["say"].replace("Access to", "Read on")} for r in newfields.grants([(r, r["body"]["fullName"]) for r in creates])]
    account = {**cb.read("account", f"SELECT CreatedById FROM PermissionSet WHERE Id = '{cb.whole_id('set')}'", "account", "The account this chat is connected with: read."), "field": "CreatedById"}
    given = [{**r, "waits_for": cb.waits(r)} for r in newfields.assignments(cb.whole_id("set"), {"people": [cb.whole_id("account")], "names": [wholebuild.OWN]})]
    one = len(new) == 1
    lines = [f"It also needs {'a new field' if one else 'new fields'}. {KEPT}",
             *(f"- New field: {f['label']} ({newfields.stored(f['name'], org.namespace)}), a formula on Form Submission that shows the choices of {f['source_label']} as a list. It knows "
               f"every choice there now ({f['choices']}); one added later shows only once it is added to the formula." for f in new),
             f"- New permission set: {label} (API name {name}), with Read on {'that field' if one else 'those fields'} and nothing else, given to {wholebuild.OWN}.",
             f"One yes covers all of it. If you would rather have no new field, say so: the email then shows the choices as Salesforce keeps them, and says that {NOTE}."]
    return [free_still, *creates, names, made, *access, account, *given], lines
