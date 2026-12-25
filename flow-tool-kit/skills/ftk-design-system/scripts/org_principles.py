#!/usr/bin/env python3
"""The org's design principles: how it shows, lays out, heads, labels and helps its fields, measured over every component
(record and metadata) and every active Form Template's own sections, so a new design follows the org (issue 392).

The component library's build writes them (org_components.py build): project/design-principles.json for form-design and
project/DESIGN-PRINCIPLES.md for people, one line per principle with its evidence (n of N and two or three examples). A
principle under 60% agreement or with fewer than 5 cases is "no clear preference", and the FlowToolKit house default stays
(../../shared/lib/orgprinciples.py holds the list, the threshold and the house defaults).

On its own, over a library pull and optionally org-catalog's read (its template sections, when the library read has none):
    python3 org_principles.py measure <library raw.json> --out <folder> [--catalog <org-catalog raw.json>]

Every read is configuration only. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from collections import Counter
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
_SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import orgprinciples as op  # noqa: E402
import siblings  # noqa: E402

sys.path.insert(0, siblings.find(str(HERE.parent), "org-catalog", subdir="scripts", markers=["ocbuild.py"], env="ORG_CATALOG_SCRIPTS"))
from ocutil import NS, SUBMISSION, canonical_object, ns, parse_json, plain, records, val  # noqa: E402

EXAMPLES = 3
# The reads the principles add to the library pull: metadata components' settings and the active templates' own sections
SECTION_CONFIG, FIELD_CONFIG, TEMPLATE_SECTIONS = "mdt_section_config", "mdt_field_config", "template_sections"
READS = [
    {"key": SECTION_CONFIG, "order": "Id", "size": 100, "optional": True, "offset": True, "parent": f"{NS}Form__r.QualifiedApiName", "why": "each metadata component section's settings (frame, type), for the design principles",
     "soql": f"SELECT Id, QualifiedApiName, {NS}config__c FROM {NS}Form_Section__mdt"},
    {"key": FIELD_CONFIG, "order": "Id", "size": 50, "optional": True, "offset": True, "parent": f"{NS}Form__r.QualifiedApiName", "why": "each metadata component field's settings (display, width, label, help), for the design principles",
     "soql": f"SELECT Id, QualifiedApiName, {NS}config__c, {NS}required__c FROM {NS}Form_Field__mdt"},
    {"key": TEMPLATE_SECTIONS, "order": "Id", "size": 20, "optional": True,
     "why": "the active Form Templates' sections (frame, header and the JSON of a section built in place), for the design principles",
     "soql": f"SELECT Id, {NS}Form_Template_Page__c, {NS}Form_Template_Page__r.{NS}Form_Template__c, {NS}Form_Template_Page__r.{NS}Form_Template__r.Name, "
             f"{NS}Position__c, {NS}Title__c, {NS}Header_Title__c, {NS}Show_Header__c, {NS}Header_Style__c, {NS}Header_Display__c, "
             f"{NS}Section_Frame__c, {NS}Component_Type__c, {NS}FormQualifiedApiName__c, {NS}FormConfigJSON__c "
             f"FROM {NS}Form_Template_Page_Section__c WHERE {NS}Form_Template_Page__r.{NS}Form_Template__r.{NS}IsActive__c = true"},
]
SECTION_IDS, IDS_MOST = "template_section_ids", 2000
TYPED_WORDS = re.compile(r"\be-?mail\b|\b(phone|mobile|cell)\b|\bdate\b|\bbirth ?date\b|\bdate of birth\b|\bDOB\b", re.I)
INPUT_SECTIONS = ("inputSection", "addressSection", "likertSection")
KIND_SECTIONS = {"richTextSection": "rich text", "accordionSection": "accordion", "carouselSection": "carousel", "dividerSection": "divider",
                 "illustrationSection": "illustration", "imageSection": "image", "tableSection": "table", "formComponent": "component inside",
                 "flowScreen": "flow", "lwcSection": "custom LWC", "likertSection": "likert", "recordCardSection": "card",
                 "bannerSection": "banner"}
ROOT_KINDS = {"default": "tab set", "scoped": "tab set", "vertical": "tab set", "carousel": "carousel", "table": "table", "review": "review"}


def rows(raw: dict, base: str) -> list:
    """Every row of one paged read: the unpaged key, its pages base@1, base@2 ... and a custom metadata read's partitions
    base~0@1 ...; a row read twice (by Id) counts once."""
    queries = raw.get("queries") or {}

    def place(key):
        found = re.fullmatch(r"(?:~(\d+))?@(\d+)", key[len(base):]) if key.startswith(base) else None
        return (int(found.group(1) or -1), int(found.group(2))) if found else None
    keys = [base] + sorted((k for k in queries if place(k)), key=place)
    out, seen = [], set()
    for row in (r for k in keys for r in records(raw, k)):
        rid = row.get("Id") if isinstance(row, dict) else None
        if rid and rid in seen:
            continue
        seen.add(rid)
        out.append(row)
    return out


LISTED = {SECTION_CONFIG: "sections_mdt", FIELD_CONFIG: "fields_mdt"}  # the rows whose settings each of these reads


def held(raw: dict, key: str) -> bool:
    """Whether this read's answers are in another one's rows, or will be: the list of a metadata component's sections and fields brings their settings.
    A file read before that did not, and is still completed by this read."""
    base = LISTED.get(key)
    return bool(base) and not (listed := rows(raw, base)) or bool(base) and any(str(k).endswith("config__c") for k in listed[0])


def settings(raw: dict, key: str) -> list:
    """Each section's or field's settings row, from whichever read brought it."""
    own = [r for r in rows(raw, LISTED[key]) if any(str(k).endswith("config__c") for k in r)]
    return own or rows(raw, key)


def at_once(raw: dict, q: dict, pages) -> list:
    """The pages of the active forms' sections, all in one round: their Ids first, in one small read. Each page waited for the one before it, a round a page, and a chat made
    two reads of its own to go round that (issue 770). Any other read, or a file whose pages were begun the old way, goes on by `pages`."""
    if q["key"] != TEMPLATE_SECTIONS or any(k.split("@")[0] == TEMPLATE_SECTIONS for k in raw.get("queries") or {}) and SECTION_IDS not in raw["queries"]:
        return pages(raw, q)
    queries = raw.get("queries") or {}
    if SECTION_IDS not in queries:
        return [{"key": SECTION_IDS, "optional": True, "why": "the Ids of the active forms' sections, so that all their pages can go in one round",
                 "soql": f"SELECT Id {q['soql'][q['soql'].index('FROM '):]} ORDER BY Id LIMIT {IDS_MOST}"}]
    ids = [str(r.get("Id")) for r in queries[SECTION_IDS].get("records") or []]
    if "error" in queries[SECTION_IDS]:
        return pages(raw, q)
    first = q["soql"] + (" AND " if " WHERE " in q["soql"] else " WHERE ")
    todo = [{"key": f"{TEMPLATE_SECTIONS}@{n}", "optional": True, "why": q["why"], "soql": first + f"Id IN ({', '.join(chr(39) + i + chr(39) for i in ids[at:at + q['size']])}) ORDER BY Id LIMIT {q['size']}"}
            for n, at in enumerate(range(0, len(ids), q["size"]), 1) if f"{TEMPLATE_SECTIONS}@{n}" not in queries]
    return todo or (pages(raw, q) if len(ids) == IDS_MOST else [])  # past that many, page by page as before


def bare_keys(node):
    """A component's JSON with every key unprefixed (FlowToolKit__x and *__x are x)."""
    if isinstance(node, dict):
        return {re.sub(r"^(FlowToolKit__|\*__)", "", k): bare_keys(v) for k, v in node.items()}
    if isinstance(node, list):
        return [bare_keys(x) for x in node]
    return node


def text(value) -> str:
    return plain(str(value or "")).strip(" :*")


# ---- one source --------------------------------------------------------------------------------------------------------

def lookup(fields_doc: dict, obj: str, field: str) -> dict:
    fields = (((fields_doc or {}).get("objects") or {}).get(canonical_object(obj)) or {}).get("fields") or {}
    if field in fields:
        return fields[field]
    low = str(field).lower()
    return next((f for n, f in fields.items() if n.lower() == low or re.sub("^" + NS, "", n).lower() == re.sub("^" + NS, "", low)), {})


def kind_of(data_type, f: dict) -> str | None:
    """A field's kind from its Salesforce type; else from the display key it carries; None when neither says."""
    t = str(data_type or "").lower()
    for words, kind in ((("multi",), "multipicklist"), (("picklist",), "picklist"), (("checkbox", "boolean"), "checkbox"),
                        (("email",), "email"), (("phone",), "phone"), (("date/time", "datetime"), "datetime"), (("date",), "date"),
                        (("currency", "number", "percent", "double", "int"), "number"),
                        (("long text", "text area", "textarea", "rich", "html"), "textarea"), (("lookup", "master-detail", "reference"), "lookup"),
                        (("address", "geolocation"), "address"), (("text", "string", "url"), "text")):
        if any(w in t for w in words):
            return kind
    picklist = str(f.get("picklistType__c") or "")
    if picklist.startswith(("multiselect", "selectall")):
        return "multipicklist"
    if picklist and picklist != "standard":
        return "picklist"
    if f.get("booleanType__c") not in (None, "", "default"):
        return "checkbox"
    return None


class Tally:
    def __init__(self):
        self.counts: dict = {}

    def add(self, key: str, value) -> None:
        if value is None or value == "":
            return
        self.counts.setdefault(key, Counter())[str(value)] += 1

    def as_dict(self) -> dict:
        return {k: dict(v) for k, v in sorted(self.counts.items())}


def width(f: dict):
    w = f.get("widthLarge__c")
    return "12" if w in (None, "") else str(w)


def field_facts(f: dict, obj: str, fields_doc: dict, t: Tally) -> int:
    """One field's display, width, label and help. Returns the rich-text blocks it carries (a prompt, a rich label)."""
    name = ns(str(f.get("fieldName__c") or ""))
    obj = canonical_object(f.get("Object__c") or obj or SUBMISSION)
    meta = lookup(fields_doc, obj, name) if name else {}
    kind = kind_of(meta.get("type"), f)
    custom = text(f.get("customLabelLong__c") or f.get("customLabel__c"))
    shown = custom or text(meta.get("label"))
    if kind == "picklist":
        t.add("display.picklist", f.get("picklistType__c") or "standard")
    elif kind == "multipicklist":
        t.add("display.multipicklist", f.get("picklistType__c") or "standard")
    elif kind == "checkbox":
        t.add("display.checkbox", f.get("booleanType__c") or "default")
    if kind in ("text", "email", "phone", "date", "datetime") and TYPED_WORDS.search(shown):
        t.add("display.typed", "text" if kind == "text" else "typed")
    if kind in op.WIDTH_KINDS or kind == "datetime":
        t.add(f"layout.width.{'date' if kind == 'datetime' else kind}", width(f))
    t.add("labels.variant", f.get("labelVariant__c") or "standard")
    if meta.get("label"):
        t.add("labels.source", "own" if custom and custom.lower() != text(meta["label"]).lower() else "field")
    common = op.term(name, shown, kind, obj)
    if common and shown:
        t.add(f"labels.wording.{common}", shown)
    helped = text(f.get("helpTextLong__c") or f.get("helpText__c")) or (text(meta.get("help")) if not f.get("disableHelpText__c") else "")
    if helped:
        t.add("help.display", f.get("helpTextDisplay__c") or "Hover Bubble")
    if kind in ("text", "email", "phone", "number", "textarea", "date", "datetime"):
        t.add("help.placeholder", "placeholder" if text(f.get("placeholderLong__c") or f.get("placeholder__c")) else "none")
    prompt = text(f.get("fieldPrompt__c"))
    t.add("help.prompt", "prompt" if prompt else "none")
    return int(bool(prompt)) + int(bool(text(f.get("Label_Rich_Text__c"))))


def component_facts(root: dict, obj: str, fields_doc: dict, t: Tally) -> None:
    """Every section and field of one component (its JSON, keys unprefixed)."""
    kind = ROOT_KINDS.get(str(root.get("type__c") or ""))
    if kind in op.GROUPING:
        t.add("headers.grouping", kind)
    obj = root.get("ObjectApiName__c") or val(root, "Form_Object__r.QualifiedApiName") or obj
    fields_total = rich = 0
    for section in root.get("sections__r") or []:
        stype = section.get("sectionType__c") or "inputSection"
        fields = [f for f in section.get("fields__r") or [] if isinstance(f, dict) and not f.get("Delete__c")]
        if KIND_SECTIONS.get(stype) in op.GROUPING:  # the grouping kinds only (op.GROUPING); a banner or image groups no questions
            t.add("headers.grouping", KIND_SECTIONS[stype])
        elif section.get("enableAccordion__c"):
            t.add("headers.grouping", "accordion")
        if stype in ("richTextSection", "bannerSection") or text(section.get("helpText__c")):
            rich += 1
        if stype in INPUT_SECTIONS and fields:
            t.add("headers.theme", section.get("sectionTheme__c") or "clean")
        for f in fields:
            rich += field_facts(f, section.get("Object__c") or obj, fields_doc, t)
        fields_total += len(fields)
        widths = [width(f) for f in fields if width(f) != "shrink"]
        if stype in INPUT_SECTIONS and len(widths) >= 2:
            common = Counter(widths).most_common(1)[0][0]
            t.add("layout.across", str(max(1, min(4, 12 // max(1, int(float(common)))))))
            n = op.rows([width(f) for f in fields])
            t.add("layout.rows", "1 to 3" if n <= 3 else "4 to 6" if n <= 6 else "7 or more")
    if fields_total:
        t.add("help.density", "rich" if rich and rich * 4 >= fields_total else "clean")


def template_facts(sections: list, fields_doc: dict, t: Tally) -> None:
    """One template's own sections: frame and header (when the read carries them), and the JSON of a section built in place."""
    for row in sections:
        if any(k.endswith("Section_Frame__c") for k in row):
            t.add("headers.frame", val(row, f"{NS}Section_Frame__c") or "clean")
        if any(k.endswith("Show_Header__c") for k in row):
            shown = bool(val(row, f"{NS}Show_Header__c"))
            t.add("headers.show", "shown" if shown else "hidden")
            if shown:
                t.add("headers.style", "divider" if val(row, f"{NS}Header_Display__c") == "Divider" else val(row, f"{NS}Header_Style__c") or "classic")
        config = parse_json(val(row, f"{NS}FormConfigJSON__c"))
        if "formSelectionMode" not in config and any(k in config for k in ("*__sections__r", f"{NS}sections__r")):
            config = {"formSelectionMode": "custom", "formJsonConfig": config}  # a form with no wrapper around it, which the package reads too (issue 721)
        if config.get("formSelectionMode") == "custom":
            root = bare_keys(parse_json(config.get("formJsonConfig")))
            if root:
                component_facts(root, config.get("object") or root.get("ObjectApiName__c") or SUBMISSION, fields_doc, t)


# ---- the org's sources ---------------------------------------------------------------------------------------------------

def metadata_roots(raw: dict) -> list:
    """Each of the org's own metadata components as a component JSON, from its inventory rows and its settings (config__c,
    on the row or from the principles' config reads). A field whose settings were not read is left out."""
    sec_cfg = {val(r, "QualifiedApiName"): val(r, f"{NS}config__c") for r in settings(raw, SECTION_CONFIG)}
    fld_cfg = {val(r, "QualifiedApiName"): val(r, f"{NS}config__c") for r in settings(raw, FIELD_CONFIG)}
    forms = {val(r, "QualifiedApiName"): r for r in rows(raw, "forms_mdt") if val(r, "QualifiedApiName") and val(r, "NamespacePrefix") != "FlowToolKit"}
    sections, fields = {}, {}
    for r in rows(raw, "sections_mdt"):
        if not val(r, f"{NS}Delete__c"):
            sections.setdefault(val(r, f"{NS}Form__r.QualifiedApiName"), []).append(r)
    for r in rows(raw, "fields_mdt"):
        if not val(r, f"{NS}Delete__c"):
            fields.setdefault(val(r, f"{NS}Form_Section__r.QualifiedApiName"), []).append(r)
    out = []
    for name, form in sorted(forms.items()):
        root = {"type__c": val(form, f"{NS}type__c"), "sections__r": []}
        obj = val(form, f"{NS}Form_Object__r.{NS}Object__r.QualifiedApiName") or SUBMISSION
        read = False
        for s in sorted(sections.get(name, []), key=lambda r: val(r, f"{NS}position__c") or 0):
            cfg = val(s, f"{NS}config__c") if any(k.endswith("config__c") for k in s) else sec_cfg.get(val(s, "QualifiedApiName"))
            section = bare_keys(parse_json(ns(cfg))) if cfg is not None else {}
            items = []
            for f in sorted(fields.get(val(s, "QualifiedApiName"), []), key=lambda r: val(r, f"{NS}position__c") or 0):
                fc = val(f, f"{NS}config__c") if any(k.endswith("config__c") for k in f) else fld_cfg.get(val(f, "QualifiedApiName"))
                if fc is None:
                    continue
                read = True
                items.append({**bare_keys(parse_json(ns(fc))), "fieldName__c": val(f, f"{NS}fieldName__r.QualifiedApiName") or val(f, f"{NS}fieldName__c"),
                              "Object__c": val(f, f"{NS}Object__r.QualifiedApiName") or obj})
            read = read or cfg is not None
            root["sections__r"].append({**section, "fields__r": items})
        if read:
            out.append({"id": f"metadata:{name}", "label": val(form, "MasterLabel") or name, "kind": "metadata", "object": obj, "root": root})
    return out


def template_groups(raw: dict) -> list:
    """Each active template's own sections: from the principles' read, else from org-catalog's template detail read."""
    found = rows(raw, TEMPLATE_SECTIONS)
    groups = {}
    if found:
        for r in found:
            tid = val(r, f"{NS}Form_Template_Page__r.{NS}Form_Template__c")
            groups.setdefault(tid, {"label": val(r, f"{NS}Form_Template_Page__r.{NS}Form_Template__r.Name") or tid, "sections": []})["sections"].append(r)
    else:
        templates = {r.get("Id"): r for r in records(raw, "templates")}
        pages = {}
        for key in raw.get("queries") or {}:
            if key.startswith("tpl_pages:"):
                pages.update({r.get("Id"): val(r, f"{NS}Form_Template__c") for r in records(raw, key)})
        for key in raw.get("queries") or {}:
            if key.startswith("tpl_sections:"):
                for r in records(raw, key):
                    tid = pages.get(val(r, f"{NS}Form_Template_Page__c"))
                    t = templates.get(tid) or {}
                    if t and val(t, f"{NS}IsActive__c") is False:
                        continue
                    groups.setdefault(tid, {"label": val(t, "Name") or tid, "sections": []})["sections"].append(r)
    return [{"id": f"template:{tid}", "kind": "template", **g} for tid, g in sorted(groups.items(), key=lambda kv: str(kv[0])) if tid]


def measure(records_: list, metadata: list, templates: list, fields_doc: dict) -> dict:
    """{source id: {label, kind, tally}} over record components ({id, label, object, root}), metadata components (the same)
    and templates ({id, label, sections})."""
    out = {}
    for src in list(records_) + list(metadata):
        t = Tally()
        component_facts(bare_keys(src["root"]), src.get("object") or SUBMISSION, fields_doc, t)
        out[src["id"]] = {"label": src["label"], "kind": src.get("kind") or "record", "tally": t.as_dict()}
    for src in templates:
        t = Tally()
        template_facts(src["sections"], fields_doc, t)
        out[src["id"]] = {"label": src["label"], "kind": "template", "tally": t.as_dict()}
    return out


# ---- the principles ------------------------------------------------------------------------------------------------------

def wording(counts: Counter) -> tuple[dict, dict]:
    """Labels counted without case: ({lower: n}, {lower: the most used spelling})."""
    merged, spelled = Counter(), {}
    for label, n in counts.items():
        merged[label.lower()] += n
        spelled.setdefault(label.lower(), Counter())[label] += n
    return dict(merged), {k: v.most_common(1)[0][0] for k, v in spelled.items()}


def principles(sources: dict, org: dict | None = None, title: str | None = None, missing: list | None = None) -> dict:
    """The design principles over every source's tally: per principle its choice, n of N, examples and its line."""
    totals: dict = {}
    for src in sources.values():
        for key, counts in (src.get("tally") or {}).items():
            totals.setdefault(key, Counter()).update(counts)
    keys = [k for k in op.PRINCIPLES if not k.startswith("labels.wording.")] + sorted(k for k in totals if k.startswith("labels.wording."))
    out = {}
    for key in keys:
        counts = totals.get(key) or Counter()
        spelled = {}
        if key.startswith("labels.wording."):
            counts, spelled = wording(counts)
        p = op.decide(key, counts)
        if spelled and p["top"] is not None:
            p["counts"] = {spelled[k]: n for k, n in p["counts"].items()}
            p["top"] = spelled[p["top"]]
            p["choice"] = p["top"] if p["clear"] else None
        top = p["top"]
        holders = []
        for src in sources.values():
            mine = (src.get("tally") or {}).get(key) or {}
            n = sum(v for k, v in mine.items() if top is not None and k.lower() == str(top).lower()) if key.startswith("labels.wording.") else mine.get(top, 0)
            if n:
                holders.append((-n, str(src.get("label") or ""), src.get("label")))
        p["examples"] = list(dict.fromkeys(label for _, _, label in sorted(holders)))[:EXAMPLES]
        area, ptitle, house = op.info(key)
        p.update(area=area, title=ptitle, house=house, name=op.name(key, p["choice"]) if p["choice"] is not None else None)
        p["line"] = op.line(key, p)
        out[key] = p
    kinds = Counter(src.get("kind") for src in sources.values())
    org = org or {}
    return {"v": 1, "title": title or f"{org.get('name') or 'Your org'} design principles", "org": org,
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "threshold": {"share": op.SHARE, "min_cases": op.MIN_CASES},
            "read": {"record": kinds.get("record", 0), "metadata": kinds.get("metadata", 0), "template": kinds.get("template", 0)},
            "not_read": list(missing or []), "principles": out, "sources": dict(sorted(sources.items()))}


def markdown(doc: dict) -> str:
    read = doc.get("read") or {}
    lines = [f"# {doc['title']}", "",
             f"How this org designs its forms, measured over {read.get('record', 0)} record components, {read.get('metadata', 0)} metadata "
             f"components and {read.get('template', 0)} active Form Templates' own sections. A principle is clear at "
             f"{round(op.SHARE * 100)}% agreement over at least {op.MIN_CASES} cases; otherwise the FlowToolKit house default stays. "
             "form-design follows the clear ones before the first draw and names each one it used in the canvas notes.", ""]
    by_area = {}
    for key, p in (doc.get("principles") or {}).items():
        if p.get("N") or not key.startswith(("labels.wording.", "layout.width.")):
            by_area.setdefault(p["area"], []).append(p["line"])
    for area in op.AREAS:
        if by_area.get(area):
            lines += [f"## {area}", ""] + [f"- {x}" for x in by_area[area]] + [""]
    if doc.get("not_read"):
        lines += ["## Not read", ""] + [f"- {x}" for x in doc["not_read"]] + [""]
    return "\n".join(lines)


def merge(old: dict | None, new_sources: dict, keep: set) -> dict:
    """A refresh: the sources read now, and the record components the org did not change kept as the library has them."""
    kept = {sid: s for sid, s in ((old or {}).get("sources") or {}).items() if sid in keep and sid not in new_sources}
    return {**kept, **new_sources}


def write(doc: dict, out: pathlib.Path) -> list:
    """design-principles.json and DESIGN-PRINCIPLES.md under out/; returns their paths as the library holds them."""
    for rel, body in ((op.JSON_FILE, json.dumps(doc, indent=1, ensure_ascii=False) + "\n"), (op.MD_FILE, markdown(doc))):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text(body, encoding="utf-8")
    return [op.JSON_FILE, op.MD_FILE]


def not_read(raw: dict) -> list:
    """What the principles could not read, in plain words."""
    queries = raw.get("queries") or {}
    out = []
    if not settings(raw, SECTION_CONFIG) and not settings(raw, FIELD_CONFIG) and not any(k.split("@")[0].split("~")[0] in (FIELD_CONFIG, SECTION_CONFIG) for k in queries) and rows(raw, "forms_mdt"):
        out.append("Metadata components' settings (config): not in this read, so metadata components count only once read again")
    if not rows(raw, TEMPLATE_SECTIONS) and not any(k.startswith("tpl_sections:") for k in queries):
        out.append("Form Templates' own sections: not in this read")
    elif not rows(raw, TEMPLATE_SECTIONS):
        out.append("Section frame and header style of template sections: org-catalog's read has no such columns")
    for k, e in queries.items():
        if k.split("@")[0].split("~")[0] in (SECTION_CONFIG, FIELD_CONFIG, TEMPLATE_SECTIONS) and "error" in e:
            out.append(f"The read {k} failed: {str(e['error'])[:120]}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("measure", help="the principles of one library pull, written to <out>/project/")
    p.add_argument("raw")
    p.add_argument("--out", required=True)
    p.add_argument("--catalog", help="org-catalog's raw.json: its template sections and metadata inventory, where the pull has none")
    args = ap.parse_args(argv)
    import org_components as oc  # the library's own choice of rows, read lazily: it imports this module
    raw = json.loads(pathlib.Path(args.raw).read_text(encoding="utf-8"))
    if args.catalog:
        cat = json.loads(pathlib.Path(args.catalog).read_text(encoding="utf-8"))
        for key, entry in (cat.get("queries") or {}).items():
            if key.startswith(("tpl_pages:", "tpl_sections:")) or key == "templates":
                raw["queries"].setdefault(key, entry)
            if key in ("forms_mdt", "sections_mdt", "fields_mdt") and len(entry.get("records") or []) > len(rows(raw, key)):
                for k in [k for k in raw["queries"] if k == key or k.startswith(key + "@")]:
                    raw["queries"].pop(k)
                raw["queries"][key] = entry
    objects = sorted({k.split(":", 1)[1].split("@")[0] for k in raw.get("queries") or {} if k.startswith("fields:")})
    fields_doc = {"objects": oc.field_doc(raw, {}, objects)}
    org_row = (records(raw, "org") or [{}])[0]
    org = {"id": org_row.get("Id"), "name": val(org_row, "Name") or ""}
    sources = measure(oc.record_sources(raw), metadata_roots(raw), template_groups(raw), fields_doc)
    doc = principles(sources, org, missing=not_read(raw))
    written = write(doc, pathlib.Path(args.out))
    clear = [k for k, p in doc["principles"].items() if p.get("clear")]
    print(f"{len(sources)} sources; {len(clear)} clear principle(s): {', '.join(clear) or 'none'}. Wrote {', '.join(written)} under {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
