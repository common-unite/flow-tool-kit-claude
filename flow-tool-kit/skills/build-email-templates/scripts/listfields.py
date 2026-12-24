"""Several choices in one answer, as a list a person can read (issue 696).

Salesforce keeps the answer to a multi-select picklist as one text, "Composting;Seed Starting", and an email template prints it that
way: a Lightning template only puts a value in, and has nothing that changes one. Flow Tool Kit has no field that holds the list either.
What Salesforce documents for it is a formula field with one INCLUDES for each choice (Knowledge article 000381324, "Formula field based
on picklist 'multi-select' field values"), so that is what is offered: one Text formula on Form Submission for each such answer an email
merges, named after it, with Read on it in a permission set of its own.

A list has its choices with a comma between them, or one on each line when that is what was asked (`choices_as` "lines" in the plan's
emails, issue 714): BR(), a text formula's own line break, after each choice. Rendered in an org, an email merges it as a real line break
(references/merge-fields.md). The two are two fields: an email
that shows the one is never changed by an email that wants the other.

    multi_selects(org)          the multi-select answers the org context knows, by the name the plan merges them with
    offer(entry)                the field that shows one of them as a list, or {"why": why there is none}
    renamed / noted             an email that merges the list, or one that keeps the stored text and says what the semicolon is
    chat(...)                   the requests that make the fields and their access from chat, and the question's lines about them

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import html as _html
import re
from collections import Counter
from xml.sax.saxutils import escape

import apiname  # on the path through emailbuild: a name Salesforce takes
import letterhead as lh
from emaillook import BODY_P

MULTI = ("Picklist (Multi-Select)", "MultiselectPicklist")  # as FieldDefinition says it, and as metadata does
MOST = 3900  # characters in one formula (Salesforce Help, Formula Field Limits)
NAME, LABEL = 40, 40  # a custom field's own limits, the name without __c
NOTE = "a semicolon separates each choice"
LIST, LINES = "list", "lines"  # how the choices are shown: with commas between them, or one on each line
WAYS = (LIST, LINES)
BLOCK = re.compile(r"(?:<(?:p|div|td|li|h[1-6]|br)\b[^>]*>|</(?:p|div|table|ul|ol|h[1-6])>)$", re.I)  # what already starts a line
ROUTE = "New field: A multi-select's choices as a list, for an email"
ACCESS, ASSIGN = "A permission set of chat's own, with access to its fields", "Giving someone a permission set"
KEPT = "Salesforce keeps several choices as one text with semicolons (\"One;Two\"), and an email template cannot change that."


def plain(name: str) -> str:
    """A field's own name: no namespace and no __c."""
    return re.sub(r"^\w+?__(?=\w+__c$)", "", name).removesuffix("__c")


def list_name(source: str, marked: bool = False, way: str = LIST) -> str:
    """The list field of one answer. A name cut short, or one another answer would have too (`marked`), carries six characters made from
    the answer's whole API name: two answers never have one field."""
    own, end = plain(source), "_Lines" if way == LINES else "_List"
    if marked or len(own) > NAME - len(end):
        end = f"_{hashlib.sha256(source.casefold().encode()).hexdigest()[:6]}{end}"
    return own[:NAME - len(end)].rstrip("_") + end + "__c"


def list_names(sources, way: str = LIST) -> dict:
    """{an answer's API name: its list field}: FlowToolKit__Topics__c and the org's own Topics__c each have one of their own."""
    sources = set(sources)
    times = Counter(list_name(s, way=way).casefold() for s in sources)
    return {s: list_name(s, times[list_name(s, way=way).casefold()] > 1, way) for s in sources}


def two_answers(fields: list[dict]) -> list[str]:
    """The names of list fields that would show more than one answer: none is ever built or sent."""
    shows_of: dict = {}
    for f in fields:
        shows_of.setdefault(f["name"].casefold(), (f["name"], set()))[1].add(f["source"])
    return sorted(f"{name} would show {' and '.join(sorted(sources))}" for name, sources in shows_of.values() if len(sources) > 1)


def two_orders(emails: list[tuple[str, dict]]) -> list[str]:
    """The answers whose one new list field two forms would show in two orders: [(form, its list field)], every email's own, since one template
    two forms share keeps only the first's. One formula has one order."""
    held: dict = {}
    for form, f in emails:
        if not f["exists"]:
            held.setdefault(f["name"].casefold(), (f["source_label"], {}))[1].setdefault(f["formula"], form)
    return sorted(f"{label} ({' and '.join(sorted(forms.values()))})" for label, forms in held.values() if len(forms) > 1)


def own_row(rows: dict, name: str) -> dict | None:
    """The org's own field by that name, with the org's prefix or without: a packaged one is another field."""
    return next((r for n, r in rows.items() if n.casefold() == name.casefold()
                 or (not n.startswith("FlowToolKit__") and f"{plain(n)}__c".casefold() == name.casefold())), None)


# a cut label never ends in one of these: "Which Seed Swap Tables Would You" says no more than "Which Seed Swap Tables"
SMALL = frozenset("a an and any are as at be by can could did do does for from had has have how if in into is it its like may might my of on or our shall she should so than that the "
                  "their them then these they this those to us was we were what when where which who will with would you your".split())


def list_label(label: str, way: str = LIST) -> str:
    """The list field's label: the answer's own, shortened at a word where the two are longer than a label may be (issue 724)."""
    end = " Lines" if way == LINES else " List"
    room, whole = LABEL - len(end), label.strip()
    if len(whole) <= room:
        return whole + end
    kept = whole[:room + 1].rsplit(None, 1)[0].split() if re.search(r"\s", whole[:room + 1]) else []
    while len(kept) > 1 and kept[-1].strip(".,:;?!()'\"").casefold() in SMALL:
        kept.pop()
    return (" ".join(kept).rstrip(" .,:;(-/&") or whole[:room].rstrip()) + end


def in_words(labels: list[str], most: int = 15) -> str:
    """The choices in their order, as the question says them."""
    return ", ".join(labels[:most]) + (f", and {len(labels) - most} more" if len(labels) > most else "")


def multi_selects(org: dict, catalog: dict | None = None) -> dict:
    """{the name a plan merges: {"api", "label", "name": its list field, "values": [(value, label)], "there": the list field's own row or None,
    "lines": {"name", "there"}: the same of the field that shows one on each line}},
    from what chatemail.py context wrote, or from the rows of the two queries in references/emails-format.md. org-catalog's catalog knows
    which answers are multi-selects too, though not their choices."""
    out = {m["field"]: m for m in (org or {}).get("multi_selects") or []}
    index = ((catalog or {}).get("fields_index") or {}).get(lh.SUBMISSION) or {}
    rows = {n: {"QualifiedApiName": n, "DataType": f.get("type"), "Label": f.get("label")} for n, f in (index.get("fields") or {}).items() if isinstance(f, dict)}
    rows.update({f["QualifiedApiName"]: f for f in (org or {}).get("submission_fields") or [] if isinstance(f, dict) and f.get("QualifiedApiName")})
    names, lines = (list_names([n for n, row in rows.items() if row.get("DataType") in MULTI], way) for way in WAYS)
    for source, name in names.items():
        out.setdefault(source, entry(source, rows[source], (org or {}).get("picklist_values") or [], own_row(rows, name), name,
                                     {"name": lines[source], "there": own_row(rows, lines[source])}))
    return out


def entry(field: str, row: dict, values: list, there: dict | None, name: str, lines: dict) -> dict:
    api = row["QualifiedApiName"]
    mine = [v for v in values if (v.get("EntityParticle") or {}).get("QualifiedApiName") == api]
    return {"field": field, "api": api, "label": row.get("Label") or lh.label_for(field), "name": name, "there": there, "lines": lines,
            "values": [[str(v["Value"]), str(v.get("Label") or v["Value"])] for v in mine if v.get("Value")]}


def form_order(plan: dict, field: str) -> list[str]:
    """The choices of this answer in the order the form shows them: the options of its question in the plan."""
    import emailplan
    return next((q["options"] for q in emailplan.of_design(plan) if q["options"] and emailplan.bare(q["field"]) == emailplan.bare(field)), [])


def in_order(values: list, order: list[str]) -> list:
    """The choices as `order` has them, by value or by label. One it does not name comes after, as the org gave it."""
    at = {}
    for n, x in enumerate(order):
        at.setdefault(str(x).strip().casefold(), n)
    return sorted(values, key=lambda v: min(at.get(str(x).strip().casefold(), len(order)) for x in v))


def set_values(row: dict | None) -> list[str]:
    """The choices of a field's own definition (CustomField.Metadata), in the order they were set up. None in it when a global value set holds them."""
    held = ((((row or {}).get("Metadata") or {}).get("valueSet") or {}).get("valueSetDefinition") or {}).get("value") or []
    return [str(v.get("valueName") or v.get("fullName") or v.get("label")) for v in held if isinstance(v, dict)]


def order_soql(field: str) -> str:
    """One field's own definition: Salesforce gives Metadata for one record a query, and PicklistValueInfo keeps no order."""
    space, _, own = field.removesuffix("__c").rpartition("__")
    return (f"SELECT Id, Metadata FROM CustomField WHERE EntityDefinition.QualifiedApiName = '{lh.SUBMISSION}' AND DeveloperName = '{own}' AND NamespacePrefix = "
            + (f"'{space}'" if space else "null"))


INCLUDED = re.compile(r'IF\(\s*INCLUDES\(\s*(\w+)\s*,\s*"((?:[^"\\]|\\.)*)"\s*\)\s*,\s*"((?:[^"\\]|\\.)*)"\s*(&\s*BR\(\)\s*)?,\s*""\s*\)', re.I)


def in_formula(api: str, text, way: str = LIST) -> list[list[str]]:
    """The choices a list field's own formula shows, in its order: [[value, label]]. None when it is not a formula of this module's shape."""
    text = str(text or "").strip()
    parts, sep = INCLUDED.findall(text), ""
    if way == LIST:
        whole = re.fullmatch(r"MID\((.*),\s*3\s*,\s*\d+\s*\)", text, re.S | re.I)
        text, sep = whole[1] if whole else "", "; " if parts and parts[0][2].startswith("; ") else ", "
    rest = re.sub(r"[\s&]", "", INCLUDED.sub("", text))
    if not parts or rest or not text or any(plain(a).casefold() != plain(api).casefold() or bool(br) != (way == LINES) or not label.startswith(sep) for a, _, label, br in parts):
        return []

    def said(x: str) -> str:
        return re.sub(r"\\(.)", r"\1", x)
    return [[said(value), said(label[len(sep):])] for _, value, label, _ in parts]


def separator(values: list) -> str:
    return "; " if any("," in label for _, label in values) else ", "


def formula(api: str, values: list, way: str = LIST) -> str:
    """One INCLUDES for each choice, by its API name, each with the separator before it, and the first separator cut off. One on each
    line has the break after each choice, and nothing is cut: how long a BR() counts in a formula is not documented, and a break that
    ends a paragraph draws nothing."""
    def text(value: str) -> str:
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if way == LINES:
        return " & ".join(f"IF(INCLUDES({api}, {text(value)}), {text(label)} & BR(), \"\")" for value, label in values)
    sep = separator(values)
    return "MID(" + " & ".join(f"IF(INCLUDES({api}, {text(value)}), {text(sep + label)}, \"\")" for value, label in values) + f", {len(sep) + 1}, {MOST})"


def description(api: str, label: str, sep: str, way: str = LIST) -> str:
    return (f"{shows(api, way)}{'' if way == LINES else ' with a ' + ('comma' if sep == ', ' else 'semicolon and a space') + ' between them'}, for emails. "
            f"A choice added to {label} later shows here only once it is added to this formula.")


def shows(api: str, way: str = LIST) -> str:
    return f"The choices picked in {api}, {'one on each line' if way == LINES else 'as a list'}"


def is_list_of(api: str, row: dict | None, way: str = LIST) -> bool:
    """Whether a field the org has by that name is this very list, by its kind and its own description."""
    return bool(row) and str(row.get("DataType") or "").startswith("Formula") and str(row.get("Description") or "").startswith(shows(api, way))


def other_way(m: dict, way: str) -> dict | None:
    """The plugin's own field that shows this answer the other way, when the org has it: named, since neither changes the other."""
    lines = m.get("lines") or {}
    name, row, other = (m.get("name"), m.get("there"), LIST) if way == LINES else (lines.get("name"), lines.get("there"), LINES)
    return {"name": name, "label": list_label(m["label"], other), "way": other} if is_list_of(m["api"], row, other) else None


def offer(m: dict, way: str = LIST) -> dict:
    """The list field for one multi-select answer, shown the way that was asked, or {"why"} when there is none to offer."""
    beside, m = other_way(m, way), {**m, **(m.get("lines") or {"name": None, "there": None})} if way == LINES else m
    name = m.get("name") or list_name(m["api"], way=way)
    if m.get("there") and str(m["there"].get("DataType") or "").startswith("Formula") and "Description" not in m["there"]:
        return {"why": f"the org has a field named {name}, and what it shows was not read (its Description)"}
    if m.get("there") and not is_list_of(m["api"], m["there"], way):
        return {"why": f"the org has another field named {name}"}
    if not m.get("values"):
        return {"why": "its choices were not read from the org"}
    made = formula(m["api"], m["values"], way)
    if len(made) > MOST:
        return {"why": f"its {len(m['values'])} choices need a formula of {len(made)} characters, and Salesforce takes {MOST}"}
    return {"name": name, "label": list_label(m["label"], way), "way": way, **({"beside": beside} if beside else {}), "source": m["api"], "source_label": m["label"], "choices": len(m["values"]), "order": [label for _, label in m["values"]], "ordered": bool(m.get("ordered")), "formula": made,
            **({"own": in_formula(m["api"], m["there"].get("formula"), way)} if m.get("there") else {}),
            "description": description(m["api"], m["label"], separator(m["values"]), way), "exists": bool(m.get("there"))}


# ---------------------------------------------------------------- the email's own words
def each_text(email: dict, change) -> dict:
    out = {**email, **{k: change(email[k]) for k in ("subject", "heading") if isinstance(email.get(k), str)}}
    if email.get("body"):
        out["body"] = [change(str(p)) for p in email["body"]]
    return out


def lined(paragraph: str, source: str, name: str) -> str:
    """One paragraph whose answer shows one choice on each line: the first starts a line of its own, and a full stop after the merge
    goes, since it would stand on a line of its own under the last."""
    if source not in lh.merges(paragraph):
        return paragraph
    text = paragraph.strip()
    text = text if text.startswith("<") else f"<p {BODY_P}>{_html.escape(text)}</p>"
    out, at = "", 0
    for m in lh.MERGE.finditer(text):
        if m[1] != source:
            continue
        out += text[at:m.start()].rstrip()
        out += ("" if not out or BLOCK.search(out) else "<br/>") + "{{" + name + "}}"
        at = m.end() + len(re.match(r"[.,;]?\s*", text[m.end():])[0])
    return out + text[at:]


def renamed(email: dict, source: str, name: str, way: str = LIST) -> dict:
    if way == LINES:  # the subject and the heading never have one (emailbuild.py stops it)
        return {**email, "body": [lined(str(p), source, name) for p in email.get("body") or []]}
    return each_text(email, lambda text: lh.MERGE.sub(lambda m: "{{" + name + "}}" if m[1] == source else m[0], text))


def noted(email: dict, source: str) -> dict:
    """The stored text, and beside it in the body what the semicolon is. `choices_note` holds the words, for an email in another language."""
    note = str(email.get("choices_note") or NOTE)

    def change(text: str) -> str:
        if note in text or "semicolon" in text.lower():
            return text
        return lh.MERGE.sub(lambda m: f"{m[0]} ({note})" if m[1] == source else m[0], text)
    return {**email, "body": [change(str(p)) for p in email.get("body") or []]}


def sample_list(value, sep: str = ", ", way: str = LIST, values=()) -> str:
    """The sample's picks as the field will show them: the form's order, and each choice by its label."""
    picks = [x.strip() for x in str(value).split(";") if x.strip()]
    said = {x.casefold(): (n, label) for n, (v, label) in reversed(list(enumerate(values))) for x in (v, label)}
    if all(x.casefold() in said for x in picks):
        picks = [label for _, label in sorted({said[x.casefold()] for x in picks})]
    return ("\n" if way == LINES else sep).join(picks)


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
    out = []
    for n in range(1, tries + 1):
        end, words = "_Email_Fields" + (f"_{n}" if n > 1 else ""), " Email Fields" + (f" {n}" if n > 1 else "")
        out.append((apiname.make(form, ending=end), form[:80 - len(words)].rstrip() + words))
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
    other = sorted(n for n, f in called.items() if n in rows and not is_list_of(f["source"], rows[n], f.get("way") or LIST))
    if other:
        raise ValueError(f"your org has another field named {', '.join(other)}, so the list has no field to come from: read the org context again and build again")
    return [f for n, f in called.items() if n not in rows], [f for n, f in called.items() if n in rows]


def how(f: dict) -> str:
    return "one on each line" if f.get("way") == LINES else "as a list"


def order_said(f: dict) -> str:
    return "the form's own order" if f.get("ordered") else "the order the org lists them"


def already(f: dict) -> str:
    """What the org has for this answer already, and what using or changing it means: said in the first reply (issue 714)."""
    grows = f"A choice added to {f['source_label']} later shows in it only once it is added to its formula."
    if f["exists"]:
        own = [label for _, label in f.get("own") or []]
        shown = f": {in_words(own)}" if own else ", which was not read, so the preview may show another"
        asked = f.get("order") or []
        if f.get("ordered") and own and [x for x in asked if x in own] != [x for x in own if x in asked]:
            shown += f". The form shows them in another order: {in_words(asked)}"
        return (f"Your org has the field {f['label']} ({f['name']}) already, which shows {f['source_label']} {how(f)}: this email uses it as it is, and no new field is made. "
                f"The choices keep the order its formula has{shown}. "
                f"{grows} Changing it changes every email that shows it.")
    if not f.get("beside"):
        return ""
    b = f["beside"]
    return (f"Your org has the field {b['label']} ({b['name']}) already, which shows {f['source_label']} {how(b)}. You asked for {how(f)}, so this email gets a field of its own, "
            f"{f['label']}, and {b['label']} stays as it is: changing its formula would change every email that shows it.")


def by_hand(new: list[dict], namespace: str | None) -> str:
    """What is offered while the route is off: the field, named, with all a person needs to add it in Setup, or the email without it."""
    import newfields
    fields = "\n".join(f"- {f['label']}: Field Name {f['name'].removesuffix('__c')}, type Formula, returns Text\n  Formula: {f['formula']}\n  Description: {f['description']}" for f in new)
    called, those = " and ".join(f"{f['label']} ({newfields.stored(f['name'], namespace)})" for f in new), "it" if len(new) == 1 else "them"
    shows = " and ".join(f"{f['source_label']} {how(f)}" for f in new)
    return (f"making {called}, which shows {shows}. {KEPT} Offer both, in one message, and end the turn:\n"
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
    if len(creates) == 1:  # one field's whole definition comes with its name, so it is not read again at the end (Salesforce gives it for one record a query)
        names = {**names, **cb.read("fields/names", f"SELECT Id, DeveloperName, NamespacePrefix, Metadata FROM CustomField WHERE Id = {ids}", "fields/names", "The new field: found in the org.", tooling=True),
                 "reads_back": creates[0]["step"]}
    free_still = {**cb.read_again("names", cb.get(soql), taken, "Its name and its label: read again."), "until": "set"}
    made = {"step": "set", "kind": "create", "method": "POST", "path": newfields.METADATA_PATH, "type": "PermissionSet", "waits_for": [],
            "body": newfields.body("PermissionSet", name, newfields.set_xml({"label": label, "description": set_says(form)})), "say": f"The permission set {name}: created.",
            "read_back": f"{cb.API}/sobjects/PermissionSet/{cb.whole_id('set')}?fields=" + ",".join(cb.SET_FIELDS),
            "expect": {"Name": name, "NamespacePrefix": org.namespace, "Label": label, "Description": set_says(form)}}
    access = [{**r, "body": {**r["body"], "PermissionsEdit": False}, "say": r["say"].replace("Access to", "Read on")} for r in newfields.grants([(r, r["body"]["fullName"]) for r in creates])]
    account = {**cb.read("account", f"SELECT CreatedById, {', '.join(cb.SET_FIELDS)} FROM PermissionSet WHERE Id = '{cb.whole_id('set')}'", "account", "The account this chat is connected with: read."), "field": "CreatedById", "reads_back": "set"}
    given = [{**r, "waits_for": cb.waits(r)} for r in newfields.assignments(cb.whole_id("set"), {"people": [cb.whole_id("account")], "names": [wholebuild.OWN]})]
    one = len(new) == 1
    lines = [f"It also needs {'a new field' if one else 'new fields'}. {KEPT}",
             *(f"- New field: {f['label']} ({newfields.stored(f['name'], org.namespace)}), a formula on Form Submission that shows the choices of {f['source_label']} {how(f)}. It knows "
               f"every choice there now ({f['choices']}), in {order_said(f)}: {in_words(f['order'])}; one added later shows only once it is added to the formula." for f in new),
             f"- New permission set: {label} (API name {name}), with Read on {'that field' if one else 'those fields'} and nothing else, given to {wholebuild.OWN}. "
             "Salesforce shows a field in an email only to a user who can read it.",
             f"One yes covers all of it. If you would rather have no new field, say so: the email then shows the choices as Salesforce keeps them, and says that {NOTE}."]
    # what needs no answer of the one before it stands side by side, so it can be sent together (chatemail.py go): the two reads, then who can read what
    return [free_still, *creates, made, names, account, *[{**r, "wave": "access"} for r in (*access, *given)]], lines
