#!/usr/bin/env python3
"""A listing's Repeater, checked against the org before it is drawn or built (issue 595).

In the package one wrong filter field, operator or value stops the whole Repeater, and an unknown card field is left blank.

* ``problems(item, objects)``: what in one Repeater the package would refuse. Without the org's fields (``objects`` None) only
  what is wrong in any org: an operator the package does not have, a relative date, a blank value, broken filter logic. With
  them, every filter, sort, live filter and card field too, each with the org's nearest name.
* ``settle_cards(site, page)``: each Repeater that names a shared card (``recordCard``, a key of site.json ``recordCards``)
  takes its object, card and card type from there.
* objects.json beside site.json holds the org's fields, read by this file's commands (reads only):

    python3 repeaterquery.py read --site _site/<slug> --target-org <alias> [--object <Object> ...]
    python3 repeaterquery.py add  --site _site/<slug> --object <Object> --answer describe.json   (chat: a connector's answer)

  ``read`` takes the objects the site's Repeaters name, and the parents their cards show, plus each --object.

The rules are formGraphqlQueryBuilder's (buildWhere, typedValue, validateLiveFilter) and formBuilderHelper's operators.
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import difflib
import json
import pathlib
import re
import subprocess
import sys

OBJECTS_FILE = "objects.json"
REGIONS = ("sections", "header", "footerContent")
COMPARE = ("lt", "gt", "lte", "gte")
NUMBERS = {"CURRENCY", "DOUBLE", "INTEGER", "INT", "LONG", "PERCENT"}
TEXTS = {"STRING", "PHONE", "EMAIL", "URL"}
BLANKS, LISTS, YES_NO = ("BLANK", "NOTBLANK"), ("in", "nin"), ("isTrue", "isFalse")
OPERATORS = ("eq", "ne", *COMPARE, "like", *LISTS, *YES_NO, *BLANKS, "CONTAINS", "DOESNOTCONTAIN")
LIVE_OPERATORS = ("eq", "ne", *COMPARE, "like", *LISTS, "contains", "startsWith", "endsWith")
# Today and Now, as Flow Tool Kit 5.11 resolves them in a Repeater filter on a Date or Date/Time field (flowFormHelper
# RELATIVE_DATE_TOKEN and toRelativeDateToken, used by formGraphqlQueryBuilder): TODAY() or NOW() with an optional day offset
# (TODAY(+30), NOW(-7)) or hour offset (NOW(+3h)), and today, now, {{today}} or {{now}} as an admin types them
PACKAGE_RELATIVE = re.compile(r"\s*(?:(?:TODAY|NOW)\s*\(\s*(?:[+-]?\d{1,4}h?)?\s*\)|(?:\{\{\s*)?(?:TODAY|NOW)(?:\s*\}\})?)\s*", re.I)
# SOQL's date literals: the Repeater sends any other value as it is written, so none of them works
RELATIVE = re.compile(r"(?:TODAY|YESTERDAY|TOMORROW|NOW(?:\(\))?|TODAY\(\)|(?:LAST|THIS|NEXT)_(?:WEEK|MONTH|QUARTER|YEAR|FISCAL_QUARTER|FISCAL_YEAR|90_DAYS)"
                      r"|(?:LAST_N|NEXT_N|N)_[A-Z_]+:\d+)", re.I)
TOKEN = re.compile(r"\{\{\s*(?:\$\w+\.)?([A-Za-z_][\w.]*)\s*\}\}")
API_NAME = re.compile(r"[A-Za-z_]\w*")
ONE_BINDING = "the only page binding is {!recordId} (for the signed-in person's own records, filter on a checkbox formula field with isTrue)"


# ---- The org's fields -------------------------------------------------------------------------------------------------

def slim(answer):
    """One object's describe as {field: {label, type, filterable, sortable, relationshipName, referenceTo}}: a REST describe (the
    sf CLI's wrapper or not), UI API object info, or an objectSchema entry. A fact the answer does not give is left out."""
    answer = answer.get("result", answer) if isinstance(answer, dict) else answer
    listed = answer.get("fields") if isinstance(answer, dict) else answer
    rows = list(listed.values()) if isinstance(listed, dict) else listed or []
    out = {}
    for f in rows:
        name = f.get("name") or f.get("apiName")
        if not name:
            continue
        parents = f.get("referenceTo") if f.get("referenceTo") is not None else [r.get("apiName") for r in f.get("referenceToInfos") or []]
        row = {"label": f.get("label"), "type": str(f.get("type") or f.get("dataType") or "").upper(), "filterable": f.get("filterable"),
               "sortable": f.get("sortable"), "relationshipName": f.get("relationshipName"), "referenceTo": parents or None}
        out[name] = {k: v for k, v in row.items() if v is not None}
    return out


def describe(obj, org):
    """(fields, error) for one object, read with the Salesforce CLI"""
    done = subprocess.run(["sf", "sobject", "describe", "--sobject", obj, "--target-org", org, "--json"], capture_output=True, text=True)
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        return None, (done.stderr or done.stdout).strip()[:300] or "the sf CLI gave no answer"
    if answer.get("status") not in (0, None):
        return None, str(answer.get("message") or "the describe failed")
    return slim(answer), None


def component_object(name, org):
    """(object, error): the object a Form Component in the org is for, (None, None) when the org has no component of that name.
    A record component's name ends in _v0, as the Repeater stores it; any other name is a metadata form"""
    if not re.fullmatch(r"[A-Za-z]\w*", str(name)):
        return None, f"{name!r} is not an API name"
    record = name.endswith("_v0")
    soql = (f"SELECT FlowToolKit__ObjectApiName__c FROM FlowToolKit__Form_Component__c WHERE FlowToolKit__VersionId__c = '{name}' LIMIT 1" if record
            else f"SELECT FlowToolKit__Form_Object__r.FlowToolKit__Object__r.QualifiedApiName FROM FlowToolKit__Form__mdt WHERE QualifiedApiName = '{name}' LIMIT 1")
    done = subprocess.run(["sf", "data", "query", "--query", soql, "--target-org", org, "--json"], capture_output=True, text=True)
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        return None, (done.stderr or done.stdout).strip()[:300] or "the sf CLI gave no answer"
    if answer.get("status") not in (0, None):
        return None, str(answer.get("message") or "the query failed")
    rows = (answer.get("result") or {}).get("records") or []
    if not rows:
        return None, None
    form_object = (rows[0].get("FlowToolKit__Form_Object__r") or {}).get("FlowToolKit__Object__r") or {}
    return rows[0].get("FlowToolKit__ObjectApiName__c") or form_object.get("QualifiedApiName") or "", None


def read_objects(items, org, also=(), reader=describe):
    """{object: fields} for every object the Repeaters need, parents followed; an object the org refuses raises ValueError"""
    objects, todo = {}, list(dict.fromkeys([*also, *(o for i in items for o in needed(i, {}))]))
    while todo:
        for obj in todo:
            fields, error = reader(obj, org)
            if error:
                raise ValueError(f"{obj} was not read from {org}: {error}. Use the object's full API name, its prefix included (FlowToolKit__... for a packaged one)")
            objects[obj] = fields
        todo = list(dict.fromkeys(o for i in items for o in needed(i, objects) if o not in objects))
    return objects


# ---- One Repeater ------------------------------------------------------------------------------------------------------

def tokens(value):
    """Every field path a card's {{...}} merge fields name"""
    if isinstance(value, str):
        return [m.group(1) for m in TOKEN.finditer(value)]
    values = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [t for v in values for t in tokens(v)]


def parent(fields, name):
    """The lookup a parent path's step goes through. An answer with no relationship names takes the usual ones"""
    for api, field in fields.items():
        if field.get("relationshipName") == name:
            return field
    if any("relationshipName" in f for f in fields.values()):
        return None
    return fields.get(name[:-3] + "__c" if name.endswith("__r") else name + "Id")


def needed(item, objects):
    """The objects whose fields this Repeater's check needs, as far as ``objects`` already tells"""
    found = [item["object"]] if item.get("object") else []
    live = item.get("liveFilter")
    if isinstance(live, dict) and live.get("object"):
        found.append(live["object"])
    for path in tokens(item.get("card") or {}):
        current = item.get("object")
        for step in path.split(".")[:-1]:
            refs = (parent(objects.get(current) or {}, step) or {}).get("referenceTo") or []
            if len(refs) != 1:
                break
            current = refs[0]
            found.append(current)
    return list(dict.fromkeys(found))


def nearest(name, names):
    """The org's name the design most likely meant: the same one with a prefix, then in another case, then a close spelling"""
    names = list(names)
    ending = [n for n in names if n.lower().endswith("__" + name.lower()) or n.lower() == name.lower()]
    return ending[0] if ending else next(iter(difflib.get_close_matches(name, names, 1, 0.75)), None)


def unknown(what, name, obj, names):
    close = nearest(name, names)
    return f"{what} {name!r}, which {obj} does not have in this org{f': use {close}' if close else ''}"


def operators(kind):
    """The filter operators the package offers for a field type (queryFilterOperators)"""
    equal = ("eq", "ne")
    if kind == "BOOLEAN":
        return (*equal, *YES_NO)
    if kind in ("PICKLIST", "REFERENCE", "ID"):
        return (*equal, *LISTS, *BLANKS)
    if kind == "MULTIPICKLIST":
        return (*equal, *BLANKS)
    if kind in TEXTS:
        return (*equal, "like", *LISTS, *BLANKS, "CONTAINS", "DOESNOTCONTAIN")
    if kind == "TEXTAREA":
        return (*equal, "like", *LISTS, *BLANKS)
    if kind in NUMBERS or kind in ("TIME", "DATE", "DATETIME"):
        return (*equal, *COMPARE, *BLANKS)
    return (*equal, *COMPARE, "like", *LISTS, *YES_NO, *BLANKS)


def live_operators(kind):
    """The live filter operators for a field type (liveFilterOperators)"""
    if kind == "BOOLEAN":
        return ("eq", "ne")
    offered = tuple(o for o in operators(kind) if o not in (*BLANKS, *YES_NO, "CONTAINS", "DOESNOTCONTAIN"))
    return (*offered, "contains", "startsWith", "endsWith") if "like" in offered else offered


def value_problem(value, kind, obj, operator=None):
    """What is wrong with one filter value, or None. ``kind`` None: the field's type is not known"""
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return f"has the value {json.dumps(value)}: write one plain value"
    text = str(value).strip()
    if not text:
        return "has no value"
    if PACKAGE_RELATIVE.fullmatch(text) and kind in (None, "DATE", "DATETIME"):
        # offersRelativeDate: a Date takes Today or Now with any operator, a Date/Time with any but Equals
        if kind == "DATETIME" and operator == "eq":
            return f"has the relative date {text} with eq: Now is an exact moment, so a Date/Time field takes it with lt, gt, lte, gte or ne"
        return None
    if RELATIVE.fullmatch(text) and kind in (None, "DATE", "DATETIME"):
        return (f"has the SOQL date literal {text}, which a Repeater cannot filter on: write TODAY() or NOW() with a day offset "
                f"(TODAY(-1), TODAY(+30)) or an hour offset (NOW(+3h)), which Flow Tool Kit 5.11 works out on the live page")
    if "{!recordId}" in text:
        text = text.replace("{!recordId}", "")
        return f"has the value {value!r}: {ONE_BINDING}" if re.search(r"\{[!{]", text) else None
    if re.search(r"\{[!{]", text):
        return f"has the value {value!r}: {ONE_BINDING}"
    if kind in NUMBERS:
        try:
            float(text)
        except ValueError:
            return f"has the value {value!r} on a number field"
    if kind == "BOOLEAN" and value not in (True, False, "true", "false"):
        return f"has the value {value!r} on a checkbox: use true or false"
    if kind in ("DATE", "DATETIME"):
        try:
            datetime.date.fromisoformat(text) if kind == "DATE" else datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return f"has the value {value!r} on a date field: write the date as YYYY-MM-DD"
    return None


def logic_problem(rule, count):
    """What is wrong with how the conditions are combined, or None"""
    kind = rule.get("conditionType")
    if kind not in (None, "AND", "OR", "CUSTOM"):
        return f"has conditionType {kind!r}: use one of AND, OR, CUSTOM"
    if kind != "CUSTOM":
        return None
    text = str(rule.get("customLogic") or "").upper()
    parts = re.findall(r"\d+|AND|OR|NOT|[()]", text)
    numbers = {int(p) for p in parts if p.isdigit()}
    if "".join(parts) != re.sub(r"\s", "", text) or numbers != set(range(1, count + 1)) or text.count("(") != text.count(")"):
        return f"has customLogic {rule.get('customLogic')!r}: use every condition number from 1 to {count}, with AND, OR, NOT and parentheses"
    return None


def filter_problems(item, fields):
    rule, obj, found = item.get("filter"), item.get("object"), []
    if rule in (None, {}, ""):
        return found
    if not isinstance(rule, dict) or not isinstance(rule.get("conditions") or [], list):
        return ["filter is not {\"conditionType\": \"AND\", \"conditions\": [...]}"]
    conditions = rule.get("conditions") or []
    for n, c in enumerate(conditions, 1):
        name, operator = str((c or {}).get("fieldApiName") or ""), (c or {}).get("operator")
        where, kind = f"filter condition {n}", None
        if not API_NAME.fullmatch(name):
            found.append(f"{where} has the field {name!r}: give a field on {obj} itself, never a parent path")
        elif fields is not None and name not in fields:
            found.append(unknown(f"{where} has the field", name, obj, fields))
        elif fields is not None:
            kind = fields[name].get("type") or None
            if fields[name].get("filterable") is False:
                found.append(f"{where} has the field {name}, which Salesforce does not filter on (a long or rich text field)")
        offered = operators(kind) if kind else OPERATORS
        if operator not in offered:
            found.append(f"{where} ({name}) has the operator {operator!r}: use one of {', '.join(offered)}")
        elif operator not in BLANKS and operator not in YES_NO:
            value = c.get("value", "")
            values = (value if isinstance(value, list) else str(value or "").split(",")) if operator in LISTS else [value]
            wrong = next((w for w in (value_problem(v, kind, obj, operator) for v in values) if w), None) if values else "has no value"
            if wrong:
                found.append(f"{where} ({name}) {wrong}")
    wrong = logic_problem(rule, len(conditions)) if conditions else None
    return found + ([f"filter {wrong}"] if wrong else [])


def live_problems(item, fields, objects):
    live, obj, found = item.get("liveFilter"), item.get("object"), []
    if not isinstance(live, dict):
        return found
    source = (objects or {}).get(live.get("object"))
    for n, c in enumerate(live.get("conditions") or [], 1):
        if not isinstance(c, dict):
            continue
        name, value, where, kind = str(c.get("fieldApiName") or ""), str(c.get("value") or ""), f"live filter condition {n}", None
        if fields is not None:
            if name not in fields:
                found.append(unknown(f"{where} has the field", name, obj, fields))
            else:
                kind = fields[name].get("type") or None
        if source is not None and value not in source:
            found.append(unknown(f"{where} reads the form field", value, live.get("object"), source))
        offered = live_operators(kind) if kind else LIVE_OPERATORS
        if c.get("operator") not in offered:
            found.append(f"{where} ({name}) has the operator {c.get('operator')!r}: use one of {', '.join(offered)}")
    return found


def path_problem(path, obj, objects):
    """A card's field path followed through the org's lookups; None when every step is there (or cannot be told)"""
    current = obj
    steps = path.split(".")
    for step in steps[:-1]:
        fields = objects.get(current)
        if fields is None:
            return None
        field = parent(fields, step)
        if not field:
            return unknown(f"card shows {{{{{path}}}}}, through the lookup", step, current, [f["relationshipName"] for f in fields.values() if f.get("relationshipName")])
        refs = field.get("referenceTo") or []
        if len(refs) != 1:
            return f"card shows {{{{{path}}}}}: {step} can point at more than one object, which a card cannot read" if refs else None
        current = refs[0]
    fields = objects.get(current)
    if fields is None or steps[-1] in fields or steps[-1] == "Id":
        return None
    return unknown(f"card shows {{{{{path}}}}}, the field", steps[-1], current, fields)


RECORD_PATH = re.compile(r"/(?!sfc/)[^?#]*\{\{\s*Id\s*\}\}[^?#]*")


def link_problems(card):
    """A fixed address to the card's own record. "/{{Id}}" is the card's This record choice: the package turns it into the address each
    site uses, where a fixed path breaks on a site that names the page another way (issue 603). An address with a ? pre-fills something"""
    buttons = card.get("buttons") or []
    if isinstance(buttons, str):
        try:
            buttons = json.loads(buttons)
        except ValueError:
            buttons = []
    links = [("the card link", card.get("link"))] + [(f"the button {b.get('label')!r}", b.get("url")) for b in buttons if isinstance(b, dict)]
    return [f"opens the record from {name} with a fixed address, {url}: use /{{{{Id}}}} (This record), which is right on every site"
            for name, url in links if isinstance(url, str) and url.strip() != "/{{Id}}" and RECORD_PATH.fullmatch(url.strip())]


def problems(item, objects=None):
    """What in one Repeater the package would refuse or leave blank. objects: {object: fields} as slim() gives, or None"""
    obj = item.get("object")
    fields = None
    if objects is not None and obj:
        missing = [o for o in needed(item, objects) if o not in objects]
        if missing:
            return [f"needs the fields of {', '.join(missing)}, which were not read from the org"]
        fields = objects[obj]
    found = filter_problems(item, fields) + live_problems(item, fields, objects) + link_problems(item.get("card") or {})
    sort = item.get("sortField")
    if sort and fields is not None and sort != "Id":
        if sort not in fields:
            found.append(unknown("sorts by", str(sort), obj, fields))
        elif fields[sort].get("sortable") is False:
            found.append(f"sorts by {sort}, which Salesforce does not sort on")
    elif sort and not API_NAME.fullmatch(str(sort)):
        found.append(f"sorts by {sort!r}: give a field on {obj} itself, never a parent path")
    if objects is not None:
        found += [p for p in (path_problem(path, obj, objects) for path in dict.fromkeys(tokens(item.get("card") or {}))) if p]
    return found


def names_used(item):
    """Every field name a Repeater sends to the org, for the list of names still to check"""
    listed = [c.get("fieldApiName") for c in ((item.get("filter") or {}).get("conditions") or []) if isinstance(c, dict)] if isinstance(item.get("filter"), dict) else []
    return [n for n in dict.fromkeys([*listed, item.get("sortField"), *tokens(item.get("card") or {})]) if n and n != "Id"]


# ---- A page's Repeaters, and the cards they share ----------------------------------------------------------------------

def section_repeaters(section):
    stack, found = [i for c in section.get("columns") or [] for i in c.get("items") or []], []
    while stack:
        item = stack.pop(0)
        if item.get("kind") == "repeater":
            found.append(item)
        for tab in item.get("tabs") or []:
            stack += tab.get("items") or []
    return found


def repeaters(page):
    """(where, item) for every Repeater of a page: sections, header and footer, tab contents and drawn states"""
    for region in REGIONS:
        sections = page.get(region)
        for n, section in enumerate(sections if isinstance(sections, list) else [], 1):
            where = (section.get("_design") or {}).get("id") or (f"section {n}" if region == "sections" else f"{region} {n}")
            for item in section_repeaters(section):
                yield where, item
    for state in (page.get("_design") or {}).get("states") or []:
        for section in state.get("sections") or []:
            for item in section_repeaters(section):
                yield f"state {state.get('id')}", item


def settle_cards(site, page):
    """A copy of the page where each Repeater naming a shared card carries it: object, card, cardType, and, once the card is a
    Form Component in the org, ``cardComponent`` (its name). Returns (page, problems)"""
    page, cards, wrong = copy.deepcopy(page), (site or {}).get("recordCards") or {}, []
    for where, item in repeaters(page):
        key = item.get("recordCard")
        if not key:
            continue
        shared = cards.get(key)
        if not isinstance(shared, dict) or not shared.get("object") or not shared.get("card"):
            wrong.append(f"{where}: the Repeater's recordCard {key!r} is not a card in site.json recordCards with an object and a card")
            continue
        if item.get("card") or item.get("formQualifiedApiName"):
            wrong.append(f"{where}: the Repeater has recordCard {key!r} and its own card or formQualifiedApiName: keep one")
            continue
        if item.setdefault("object", shared["object"]) != shared["object"]:
            wrong.append(f"{where}: the Repeater lists {item['object']} and its recordCard {key!r} is for {shared['object']}")
            continue
        item["card"] = copy.deepcopy(shared["card"])
        if shared.get("cardType"):
            item["cardType"] = shared["cardType"]
        if shared.get("formQualifiedApiName"):
            item["cardComponent"] = shared["formQualifiedApiName"]
        elif shared.get("inline") is True:
            item["cardInline"] = True
    return page, wrong


def load_objects(path):
    path = pathlib.Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def site_repeaters(folder):
    folder = pathlib.Path(folder)
    site = json.loads((folder / "site.json").read_text(encoding="utf-8"))
    pages = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "pages").glob("*.json"))] + [site.get("page") or {}]
    return [item for page in pages for _, item in repeaters(settle_cards(site, page)[0])]


def main(argv=None):
    ap = argparse.ArgumentParser(description="The org's fields for a site's Repeaters, into objects.json (reads only)")
    ap.add_argument("command", choices=("read", "add"))
    ap.add_argument("--site", required=True, help="the site folder, _site/<slug>")
    ap.add_argument("--target-org", help="read: the org")
    ap.add_argument("--object", action="append", default=[], help="an object to read besides the Repeaters' own; with add, the object the answer describes")
    ap.add_argument("--answer", help="add: a file holding one object's describe, object info or objectSchema entry")
    args = ap.parse_args(argv)
    folder = pathlib.Path(args.site)
    path = folder / OBJECTS_FILE
    have = load_objects(path) or {}
    if args.command == "add":
        if len(args.object) != 1 or not args.answer:
            ap.error("add needs one --object and --answer")
        fields = slim(json.loads(pathlib.Path(args.answer).read_text(encoding="utf-8")))
        if not fields:
            sys.exit(f"repeaterquery.py: {args.answer} holds no fields; nothing was written")
        read = {args.object[0]: fields}
    else:
        if not args.target_org:
            ap.error("read needs --target-org")
        items = site_repeaters(folder) if (folder / "site.json").exists() else []
        try:
            read = read_objects(items, args.target_org, args.object)
        except ValueError as error:
            sys.exit(f"repeaterquery.py: {error}")
    have.update(read)
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(have, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    for obj, fields in read.items():
        print(f"{obj}: {len(fields)} fields")
        for name in sorted(fields):
            print(f"  {name} | {fields[name].get('label') or ''} | {fields[name].get('type', '').lower()}")
    print(f"written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
