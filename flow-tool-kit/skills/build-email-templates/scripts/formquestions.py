"""Which questions a form asks, for an email of its submission (issue 732): the one list every part of this skill reads.

    questions(design=...)       from a saved design (plan.json), by the very section walk build-template builds from (fieldmap.section_parts)
    questions(sections=...)     from the form's sections as the org keeps them

Both give (the questions whose answer an email can merge, [(a question it cannot, why)]), in the form's own order. Each question is in one of the
two and none is dropped without a word. A question on a Contact or another object is known by the Form Submission field its component copies the
answer to. `held` is components_held: what the org says of the components a design or a section only names (to_read says which those are).

Nothing here reads an org or writes a file. Python 3 standard library only.
"""
from __future__ import annotations

import json
import os
import re
import sys

import siblings

N = "FlowToolKit__"
FIRST, LAST, EMAIL, PHONE = "Contact1_First_Name__c", "Contact1_Last_Name__c", "Contact1_Email__c", "Contact1_Phone__c"
SUBMISSION = "Form_Submission__c"
FIELD = re.compile(r"[A-Za-z]\w*__c")
CONTACT_ASKS = ((FIRST, "First Name"), (LAST, "Last Name"), (EMAIL, "Email"), (PHONE, "Phone"))  # what the package's own contact component asks
CONTACT_COMPONENT = N + "Primary_Contact_Default"
CONTACT_MAP = {"firstname": N + FIRST, "lastname": N + LAST, "email": N + EMAIL, "phone": N + PHONE}
REPEATS = ("Repeater", "Table")
STORED = ("reuse", "update", "extend")  # a component the org has: what it asks is in its own record, whatever the design repeats of it
PICTURES = ("SignaturePad", "FileUpload", "ImageUpload")  # "all" leaves it out, and it is still shown when it is named
ROWS, ELSEWHERE, UNREAD, OWN, NOWHERE = "rows", "elsewhere", "unread", "own", "nowhere"  # why an answer cannot be merged
INNER = {"formComponent": UNREAD, "flowScreen": OWN, "lwcSection": OWN}  # an inner section whose questions are not its own fields
OWN_SECTIONS = ("Flow", "Lightning Web Component")


def fieldmap():
    """build-template's own section walk, from that skill of the same plugin."""
    folder = siblings.find(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build-template", subdir="scripts", markers=["fieldmap.py"])
    if folder not in sys.path:
        sys.path.append(folder)
    import fieldmap as found
    return found


def bare(name) -> str:
    """A field's name with no package's or form's prefix."""
    return str(name or "").split(".")[-1].replace("*__", "").removeprefix(N)


def plain_name(name) -> str:
    """A component's name as the org keeps it, without the version a section may add to it."""
    return re.sub(r"_v\d+$", "", str(name or "").replace("*__", N))


def choices(options) -> list[str]:
    return [str(o.get("value", o.get("label")) if isinstance(o, dict) else o) for o in options or []]


def opened(text):
    try:
        return json.loads(text) if isinstance(text, str) else text
    except ValueError:
        return None


def copied(mapping) -> dict[str, str]:
    """{a field of the component's own object, bare and in lower case: the Form Submission field its answer is copied to}: from the plan's
    form_template_mapping ({component field: submission field}) or the package's own Submission Field Map (the other way round, with a lookupField)."""
    mapping = opened(mapping)
    fields = mapping.get("fields") if isinstance(mapping, dict) else None
    if not isinstance(fields, dict):
        return {}
    pairs = [(own, to) for to, own in fields.items()] if "lookupField" in mapping else [(own, t) for own, to in fields.items() for t in (to if isinstance(to, list) else [to])]
    out: dict = {}
    for own, to in pairs:
        to = str(to or "").replace("*__", N)
        if own and FIELD.fullmatch(to):
            out.setdefault(bare(own).casefold(), to)
    return out


def on_submission(field, obj, mapping: dict) -> str | None:
    """The Form Submission field that holds this question's answer, whatever object the question is on; None when none does."""
    name = str(field or "").replace("*__", N)
    if bare(obj or SUBMISSION) != SUBMISSION and not name.startswith((N + "Contact1_", N + "Contact2_")):  # those are the submission's whatever object a row names
        return mapping.get(bare(name).casefold())
    return name if FIELD.fullmatch(name) else None


# ---------------------------------------------------------------- a section, from either place: {"title", "repeats", "object", "map", "fields", "left"}
def contact_fields() -> list[dict]:
    return [{"field": N + f, "object": SUBMISSION, "label": label, "options": [], "required": False, "new": True, "several": False} for f, label in CONTACT_ASKS]


def planned(f: dict) -> dict:
    """One question of a design."""
    control = f.get("control")
    return {"field": None if f.get("ux_only") else f.get("field"), "object": f.get("object"), "label": str(f.get("label") or ""), "options": choices(f.get("options")),
            "required": bool(f.get("required")), "new": bool(f.get("new_field")), "several": control == "MultiPicklist", **({"no_words": True} if control in PICTURES else {}),
            **({"row": True} if control == "Address" and (f.get("variant") or "Address") == "Address" else {})}


def in_json(node, obj=None, mapping=None, asked=False) -> tuple[list[dict], list[str], list[tuple[str, str]]]:
    """(the questions, the components it only names, the inner sections with questions of their own) of a section's JSON, inside JSON. What was deleted is not asked."""
    fields, names, left = [], [], []

    def look(node, obj, mapping, asked):
        if isinstance(node, str):
            node = opened(node) if node.lstrip()[:1] in ("{", "[") else None
        if isinstance(node, list):
            for x in node:
                look(x, obj, mapping, asked)
        if not isinstance(node, dict):
            return
        inside = {bare(k): v for k, v in node.items()}
        if inside.get("Delete__c"):
            return
        if asked and inside.get("fieldName__c"):
            on, _, name = str(inside["fieldName__c"]).replace("*__", N).rpartition(".")
            drawn = str(inside.get("richTextType__c") or inside.get("longTextType__c") or "").lower()
            fields.append({"field": name, "object": on or obj, "map": mapping, "label": str(inside.get("customLabel__c") or ""), "required": bool(inside.get("required__c")), "new": True,
                           "options": [x.strip() for x in str(inside.get("picklistOptionOverrides__c") or "").split(";") if x.strip()],
                           "several": "multi" in str(inside.get("picklistType__c") or "").lower(), **({"no_words": True} if re.search("signature|file|image", drawn) else {}),
                           **({"row": True} if inside.get("addressFieldType__c") == "Address" else {})})
            return
        obj = inside.get("ObjectApiName__c") or (inside.get("object") if "formJsonConfig" in inside or "formSelectionMode" in inside else None) or obj
        mapping = copied(inside.get("Submission_Field_Map__c")) or mapping
        if inside.get("formQualifiedApiName") and not inside.get("formJsonConfig"):
            names.append(plain_name(inside["formQualifiedApiName"]))
        if inside.get("sectionType__c") in INNER:
            left.append((str(inside.get("title__c") or inside.get("Label") or "a section inside a section"), INNER[inside["sectionType__c"]]))
        for k, v in node.items():
            look(v, obj, mapping, bare(k) == "fields__r")
    look(node, obj, mapping, asked)
    return fields, list(dict.fromkeys(names)), left


def with_component(block: dict, name: str, held: dict, repeat_of=()) -> None:
    """What a named component asks, added to the section that shows it; one nobody could read is said by its name."""
    known = held.get(name) or {}
    if name == CONTACT_COMPONENT and not repeat_of and not known.get("fields"):
        block["fields"] += contact_fields()
    have = {bare(f.get("field")).casefold() for f in repeat_of}
    block["fields"] += [{**f, "object": f.get("object") or known.get("object") or block["object"], "map": {**(f.get("map") or known.get("map") or {}), **block["map"]}}
                        for f in known.get("fields") or [] if bare(f["field"]).casefold() not in have]


def of_plan(design: dict | None, held: dict, every: bool = False) -> list[dict]:
    components, out = parts(design), []
    walk = fieldmap().section_parts if design else None
    reads = {n for names in to_read(design, every=every) for n in names}
    for page in (design or {}).get("pages") or []:
        for section in page.get("sections") or []:
            c = components.get(section.get("component")) or {}
            name, stored = plain_name(c.get("name")), c.get("decision") in STORED
            inner = walk(c["section"] if c.get("section") and (c.get("decision") == "shared-record" or not asks_itself(section)) else section)
            fields = [planned(f) for part in inner for f in part.get("fields") or []]
            known = held.get(name) or {}
            block = {"title": str(section.get("Header_Title__c") or section.get("Title__c") or c.get("label") or c.get("name") or "a section with no title"),
                     "repeats": section.get("component_type") in REPEATS or section.get("Component_Type__c") in REPEATS, "object": c.get("object") or section.get("object"),
                     "map": {**(CONTACT_MAP if name == CONTACT_COMPONENT else {}), **(known.get("map") or {}), **copied(c.get("submission_field_map")),
                             **copied(c.get("form_template_mapping") or section.get("form_template_mapping"))},
                     "fields": list(fields), "left": [(str(part.get("title") or part.get("label") or name or "a section inside a section"), INNER[part["type"]])
                                                      for part in inner if part.get("type") in INNER and not part.get("fields")]}
            if not block["repeats"] and (stored or name == CONTACT_COMPONENT):
                with_component(block, name, held, fields)
            block["unread"] = name in reads and not known.get("fields") and not known.get("map")
            if block["unread"] and (every or not fields):
                block["left"].append((str(c.get("label") or c.get("name")), UNREAD))
            if (section.get("Component_Type__c") in OWN_SECTIONS or c.get("decision") in ("flow-section", "custom-lwc")) and not fields:
                block["left"].append((block["title"], OWN))
            out.append(block)
    return out


def of_org(sections: list[dict], held: dict) -> list[dict]:
    out = []
    for row in sections or []:
        fields, names, left = in_row(row)
        block = {"title": str(row.get(N + "Title__c") or next(iter(names), None) or "a section with no title"), "repeats": row.get(N + "Component_Type__c") in REPEATS,
                 "object": None, "map": {}, "fields": fields, "left": left}
        block["object"] = next((x.get("object") for x in (opened(row.get(N + "FormConfigJSON__c")),) if isinstance(x, dict)), None)
        for name in names if not block["repeats"] else ():
            with_component(block, name, held)
            if name != CONTACT_COMPONENT and not (held.get(name) or {}).get("fields"):
                block["left"].append((name, UNREAD))
        if row.get(N + "Component_Type__c") in OWN_SECTIONS and not fields and not names:
            block["left"].append((block["title"], OWN))
        out.append(block)
    return out


def in_row(row: dict) -> tuple[list[dict], list[str], list[tuple[str, str]]]:
    """in_json of one section in the org. A record component whose questions came with the section is not named again, and the name beside the JSON counts
    only where there is no JSON: it stays on a section that holds a form of its own, where it shows nothing."""
    config, component = row.get(N + "FormConfigJSON__c"), row.get(N + "Form_Component__r")
    fields, names, left = in_json([config, component], SUBMISSION, {})
    stored, beside = opened(config), row.get(N + "FormQualifiedApiName__c")
    if component and in_json(component)[0]:
        its = plain_name((stored or {}).get("formQualifiedApiName") if isinstance(stored, dict) else beside)
        names = [n for n in names if n != its]
    return fields, names or ([plain_name(beside)] if beside and not fields and not config else []), left


def questions(design: dict | None = None, sections: list[dict] | None = None, held: dict | None = None,
              every: bool = False) -> tuple[list[dict], list[tuple[str, str]]]:
    """(the questions an email of the submission can merge, [(what it cannot show, why)]). See the top of this file. `every`: all of them are wanted, so a
    component the org did not give is said even where the design repeats its questions."""
    known, left = [], []
    for block in of_org(sections, held or {}) if sections is not None else of_plan(design, held or {}, every):
        if block["repeats"]:  # each of its rows is a record of its own, so nothing in it, a component's questions too, is an answer of the submission
            left += [(f["label"] or bare(f.get("field")), ROWS) for f in block["fields"] if not f.get("row")] or [(block["title"], ROWS)]
            continue
        for f in block["fields"]:
            name = on_submission(f.get("field"), f.get("object") or block["object"], f.get("map") or block["map"])
            if name:
                known.append({"field": name, **{k: f[k] for k in ("label", "options", "required", "new", "several", "no_words") if k in f}})
            elif not f.get("row"):  # the row that only draws an address: its parts are questions of their own
                left.append((f["label"] or bare(f.get("field")) or "a question with no label", NOWHERE if not f.get("field") else UNREAD if block.get("unread") else ELSEWHERE))
        left += block["left"]
    return known, list(dict.fromkeys(left))


# ---------------------------------------------------------------- what the org is read for
def parts(design: dict | None) -> dict:
    return {c.get("key"): c for c in (design or {}).get("components") or [] if isinstance(c, dict)}


def asks_itself(section: dict) -> bool:
    return bool(section.get("fields") or section.get("inner_sections"))


def to_read(design: dict | None = None, sections: list[dict] | None = None, every: bool = False) -> tuple[list[str], list[str]]:
    """(the components read as records, those read as metadata; one whose kind nobody knows is in both). Of a design: those whose map or questions it
    does not hold, and with `every` each one the org keeps, since the org's own copy says what it asks."""
    records, metadata = set(), set()

    def add(name: str, shape=None) -> None:
        if name and name != CONTACT_COMPONENT:
            records.update([name] if shape != "metadata" else [])
            metadata.update([name] if shape != "record" else [])
    for row in sections or []:
        if row.get(N + "Component_Type__c") not in REPEATS:
            for name in in_row(row)[1]:
                add(name)
    components = parts(design)
    for page in (design or {}).get("pages") or []:
        for section in page.get("sections") or []:
            c = components.get(section.get("component")) or {}
            if c.get("decision") not in STORED or section.get("component_type") in REPEATS or section.get("Component_Type__c") in REPEATS:
                continue
            fields = [f for part in fieldmap().section_parts(section) for f in part.get("fields") or []]
            other = [f for f in fields if f.get("field") and not on_submission(f["field"], f.get("object") or c.get("object"), {})]
            mapped = copied(c.get("form_template_mapping")) or copied(c.get("submission_field_map"))
            if every or not fields or other and not mapped:
                add(plain_name(c.get("name")), "metadata" if c.get("packaged") else c.get("shape"))
    return sorted(records), sorted(metadata)


def components_held(records: list[dict], metadata: list[dict] = (), designs: dict | None = None) -> dict:
    """{a component's name: {"object", "map", "fields"}} from its Form Component rows (the record, its newest version), its Form metadata rows (the
    map) and build-template's own read of its metadata fields (recordcomponents.metadata_designs: in the form's order, without the deleted)."""
    out: dict = {}
    for row in sorted(records, key=lambda r: ((r.get("RecordType") or {}).get("DeveloperName") == "Record_Component", float(r.get(N + "Version__c") or 0))):
        root = opened(row.get(N + "FormConfigJSON__c"))
        name = plain_name(row.get(N + "QualifiedApiName__c"))
        before = out.get(name) or {}
        inside = {bare(k): v for k, v in root.items()} if isinstance(root, dict) else {}
        out[name] = {"object": row.get(N + "ObjectApiName__c") or before.get("object"), "map": copied(row.get(N + "Submission_Field_Map__c") or inside.get("Submission_Field_Map__c")) or before.get("map") or {},
                     "fields": in_json(root)[0] or before.get("fields") or []}
    for row in metadata:
        inside = {bare(k): v for k, v in (opened(row.get(N + "config__c")) or {}).items()}
        one = out.setdefault(plain_name(row.get("QualifiedApiName")), {"object": None, "map": {}, "fields": []})
        one["map"] = one["map"] or copied(inside.get("Submission_Field_Map__c"))
        one["object"] = one["object"] or inside.get("ObjectApiName__c")
    for name, root in (designs or {}).items():
        one = out.setdefault(plain_name(name), {"object": None, "map": {}, "fields": []})
        one["fields"] = one["fields"] or in_json(root)[0]
    return out
