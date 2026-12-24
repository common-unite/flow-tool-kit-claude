#!/usr/bin/env python3
"""A choice that belongs in a global value set: the offer, its own yes, and the one added value. Claude Code only.

    python3 globalsets.py offer <plan.json> --org <alias>
    python3 globalsets.py record <plan.json> --set <name> --value <value> --words "<what the person said>"
    python3 globalsets.py prepare <plan.json> --set <name> --value <value> --file <retrieved globalValueSet-meta.xml> --org <alias>
    python3 globalsets.py compare <plan.json> --set <name> --value <value> --file <the file to deploy>

A global value set's values reach every field that uses the set, so a value is added to one only after the person is told so,
every one of those fields is named, and they answer yes to "Are you sure you want to add this value?". That is its own question
in its own message, never part of newfields.py's list and never covered by its yes. The person decides.

offer     reads the org and prints that question for each value the plan adds to a set (add_values on a field with a value_set).
          Every field, or it does not ask: see the read below.
record    writes the answer in the plan. Only a plain yes is a yes, by chat's own check (chatbuild.why_not) on the question as offer
          printed it: a vague go-ahead, or a yes that adds anything, is refused and nothing is recorded.
prepare   after that yes: reads the fields again (a list that changed is asked again), checks the retrieved file is fresh, keeps a
          copy of it, and writes the one value into the file. It writes a local file only.
compare   the copy against the file to deploy: exits 1 when anything but the added value differs. Run it last, then deploy that file.

The read. No query returns a set's users: MetadataComponentDependency answers with no rows for a set that fields do use (seen in an
org, 2026-11-30), so it is never used. Every custom field in the org (CustomField, Tooling API) is listed instead; FieldDefinition
tells the picklists apart; and the Metadata of each picklist, and of each field FieldDefinition does not show (an object this user
cannot see), says which set it uses. The list counts as complete only when every field was listed, every one that is or may be a
picklist was read, the count did not change meanwhile, and the form's own field is among them. Anything else is "may be
incomplete", and nothing is offered. Standard picklists take their values from standard value sets, so they are not in it.

A set that belongs to a package (its ManageableState is not unmanaged) is never offered: the org cannot change it, or a change
there would ship. Python 3 standard library only, plus the Salesforce CLI through sforg.py.
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
import chatbuild  # noqa: E402  the one yes check, chat's
import newfields  # noqa: E402
from sforg import BuildError, Org, quoted  # noqa: E402

N = "FlowToolKit__"
CHUNK = 25          # fields whose Metadata is read in one query
TABLES = 20         # objects whose fields are listed in one query
FRESH = 15 * 60     # a retrieved file older than this is not fresh
SURE = "Are you sure you want to add this value?"
# A yes is chat's yes (chatbuild.why_not), held by the same table of messages: these are the words that answer "Are you sure ...?"
# whole, with no yes in them, and the plain no's to it besides chat's own.
ALONE = ("I'm sure", "I am sure", "add it", "add this value", "add the value")
NO = re.compile(r"^(?:leave it out|skip it|never)\b", re.I)


class Incomplete(Exception):
    """The org's answer cannot be shown to hold every field that uses the set, so nothing is offered."""


# ---------------------------------------------------------------- the read
def rows(org, soql: str) -> list[dict]:
    """Every row of a Tooling query, or Incomplete: a refused query, a page left unread or a count that does not match."""
    try:
        result = org.tooling_result(soql)
    except BuildError as error:
        raise Incomplete(f"a read of the org failed ({str(error)[:160]})") from None
    found = result.get("records") or []
    if not result.get("done", False) or result.get("totalSize") != len(found):
        raise Incomplete(f"a read of the org returned {len(found)} of {result.get('totalSize')} rows")
    return found


def set_values(org, found: dict) -> list[str]:
    got = rows(org, f"SELECT Id, FullName, Metadata FROM GlobalValueSet WHERE Id = '{found['Id']}'")
    if len(got) != 1 or not (got[0].get("Metadata") or {}).get("customValue"):
        raise Incomplete(f"the values of {found['DeveloperName']} could not be read")
    return [str(v.get("valueName")) for v in got[0]["Metadata"]["customValue"]]


def field_count(org) -> int:
    try:
        return int(org.tooling_result("SELECT COUNT() FROM CustomField").get("totalSize"))
    except (BuildError, TypeError, ValueError):
        raise Incomplete("the org's custom fields could not be counted") from None


def set_key(name: str) -> tuple[str | None, str]:
    """(namespace or None, developer name) of a set's name. From API 57 a set's full name ends in __gvs."""
    parts = re.sub(r"__gvs$", "", str(name or ""), flags=re.I).split("__", 1)
    return (parts[0].lower(), parts[1].lower()) if len(parts) == 2 else (None, parts[0].lower())


def same_set(name: str, found: dict) -> bool:
    """Whether a field's valueSetName is this set. A name with no namespace is taken as it, so a field is never missed."""
    namespace, developer = set_key(name)
    return developer == str(found["DeveloperName"]).lower() and namespace in (None, str(found.get("NamespacePrefix") or "").lower())


def find_set(org, name: str) -> dict:
    found = [s for s in rows(org, "SELECT Id, DeveloperName, NamespacePrefix, ManageableState, MasterLabel FROM GlobalValueSet") if same_set(name, s)]
    if len(found) != 1:
        raise Incomplete(f"the org has {len(found)} global value sets named {name}")
    return found[0]


def users(org, found: dict, own: str) -> list[dict]:
    """Every field that uses the set, as {object, object_label, field, label}; Incomplete unless the list is every one."""
    fields = rows(org, "SELECT Id, DeveloperName, TableEnumOrId FROM CustomField ORDER BY Id")
    if len(fields) != field_count(org):
        raise Incomplete("the org's custom fields could not all be listed")
    tables, shown = sorted({f["TableEnumOrId"] for f in fields}), {}
    for at in range(0, len(tables), TABLES):
        ids = quoted(t[:15] if t.startswith("01I") else t for t in tables[at:at + TABLES])
        for d in rows(org, "SELECT DurableId, DataType, EntityDefinition.QualifiedApiName, EntityDefinition.Label FROM FieldDefinition "
                           f"WHERE EntityDefinitionId IN ({ids}) AND DurableId LIKE '%.00N%'"):
            shown[str(d["DurableId"]).rsplit(".", 1)[-1][:15]] = d
    # A field FieldDefinition does not show is on an object this user cannot see: it may be a picklist, so it is read too
    to_read = [f["Id"] for f in fields if "picklist" in str((shown.get(f["Id"][:15]) or {"DataType": "picklist"}).get("DataType") or "picklist").lower()]
    hidden = [i for i in to_read if i[:15] not in shown]
    to_read.sort(key=lambda i: i[:15] in shown)  # the ones that may not be readable first: the answer then comes at once
    out = []
    for at in range(0, len(to_read), CHUNK):
        part = to_read[at:at + CHUNK]
        try:
            read = rows(org, f"SELECT Id, FullName, Metadata FROM CustomField WHERE Id IN ({quoted(part)})")
        except Incomplete as error:
            more = f"; {len(hidden)} of the org's {len(fields)} custom fields are on objects this user cannot see" if hidden else ""
            raise Incomplete(f"{error}{more}") from None
        if {r["Id"] for r in read} != set(part) or not all(r.get("Metadata") for r in read):
            raise Incomplete(f"{len(part)} custom fields were asked for and not every one was read")
        for r in read:
            if same_set(((r["Metadata"] or {}).get("valueSet") or {}).get("valueSetName"), found):
                obj, field = r["FullName"].split(".", 1)
                entity = (shown.get(r["Id"][:15]) or {}).get("EntityDefinition") or {}
                out.append({"object": obj, "object_label": entity.get("Label") or obj, "field": field, "label": r["Metadata"].get("label") or field})
    if field_count(org) != len(fields):
        raise Incomplete("the org's fields changed while they were read")
    if own not in {f"{u['object']}.{u['field']}" for u in out}:
        raise Incomplete(f"the org does not show {own} among the fields that use {found['DeveloperName']}")
    return sorted(out, key=lambda u: (u["object_label"], u["label"], u["object"], u["field"]))


# ---------------------------------------------------------------- the offer
def question(found: dict, value: str, fields: list[dict]) -> str:
    one = len(fields) == 1
    return (f"This updates a global value set, {found.get('MasterLabel') or found['DeveloperName']} ({found['DeveloperName']}), which is used "
            + ("by one field. " if one else f"across {len(fields)} fields. ")
            + f"Adding {value} to it changes {'that field' if one else 'every one of them'}:\n"
            + "\n".join(f"- {u['object_label']} ({u['object']}): {u['label']} ({u['field']})" for u in fields)
            + f"\nThe value to add: {value}. {SURE}")


def wanted(plan: dict) -> list[dict]:
    """The values the plan adds to a global value set, once each, with no answer yet or one still waiting."""
    return [g for g in newfields.global_values(plan) if g["answer"] not in ("yes", "no")]


def entry(plan: dict, name: str, value: str) -> dict | None:
    return next((a for a in plan.get("global_value_answers") or [] if set_key(a.get("set")) == set_key(name) and a.get("value") == value), None)


def offers(org, plan: dict) -> list[dict]:
    """One result per value: an `ask` to show word for word in its own message, or `no_offer` with the reason."""
    out, read = [], {}
    for item in wanted(plan):
        row = {"set": item["set"], "value": item["value"], "question": item["label"]}
        old = entry(plan, item["set"], item["value"])
        if old:
            plan["global_value_answers"].remove(old)  # asked again from a fresh read: an earlier list no longer counts
        try:
            own = f"{item['object']}.{item['field']}"
            key = (set_key(item["set"]), own)
            if key not in read:
                found = find_set(org, item["set"])
                read[key] = (found, None if str(found.get("ManageableState") or "") != "unmanaged" else users(org, found, own))
            found, fields = read[key]
            if fields is None:
                row["no_offer"] = (f"{found['DeveloperName']} is a package's global value set ({found.get('ManageableState')}), which this org does not "
                                   f"change, so nothing is offered. Use a field whose values fit or a new field for {item['label']}.")
            elif item["value"].casefold() in {v.casefold() for v in set_values(org, found)}:
                row["no_offer"] = (f"{found['DeveloperName']} already has {item['value']} (it may be inactive, or not offered by the record type), so there is "
                                   "nothing to add to the set. Read the values again into field_values and record_type_values.")
            else:
                row.update(fields=fields, ask=question(found, item["value"], fields))
                plan.setdefault("global_value_answers", []).append({"set": item["set"], "value": item["value"], "answer": "asked", "ask": row["ask"],
                                                                    "fields": [f"{u['object']}.{u['field']}" for u in fields]})
        except Incomplete as error:
            row["no_offer"] = (f"The list of fields that use {item['set']} may be incomplete: {error}. So adding {item['value']} is not offered. "
                               "Someone who can see every object can look at the set in Setup (Picklist Value Sets, Fields Where Used) and decide there.")
        out.append(row)
    return out


# ---------------------------------------------------------------- the answer
def yes_state(asked: dict | None = None, name: str = "", value: str = "") -> dict:
    """The question as chat's yes check reads it: its words as offer printed them, and what a yes to it may name."""
    asked = asked or {}
    text = asked.get("ask") or (f"The value to add: {value}. {SURE}" if value else SURE)
    return {"question": {"text": text}, "namespace_check": {"name": None},
            "yes_to": {"only_yes": True, "do": ["add"], "what": ["value", "choice", "option"], "names": [x for x in (value,) if x], "alone": list(ALONE),
                       "where": [f"to {x}" for x in ("it", "the set", "this set", "the value set", "the global value set", *[x for x in (name,) if x])]}}


def answer_of(words: str, asked: dict | None = None, name: str = "", value: str = "") -> str | None:
    """yes, no, or None for anything else. A yes is what chat takes as a plain yes to this question (chatbuild.why_not), nothing more."""
    said = re.sub(r"\s+", " ", str(words or "").replace("’", "'")).strip()
    if chatbuild.NO.match(said) or NO.match(said):
        return "no"
    if re.search(r"\b(?:everything|all of|the list|whatever)\b", said, re.I):
        return None  # said of a list of questions, and this value is one that asks its own
    return "yes" if chatbuild.why_not(yes_state(asked, name, value), str(words or "")) is None else None


def record(plan: dict, name: str, value: str, words: str) -> dict:
    asked = entry(plan, name, value)
    if not asked:
        raise BuildError(f"{value} in {name} was not asked yet: run offer and show its question first. An answer to any other question is not this one.")
    answer = answer_of(words, asked, name, value)
    if not answer:
        raise BuildError(f"\"{words}\" is not a plain yes or no to \"{SURE}\", so nothing is recorded and nothing changes. Ask the same question "
                         "again, word for word, and end the turn.")
    asked.update(answer=answer, said=str(words))
    return asked


# ---------------------------------------------------------------- the one value
def approved(plan: dict, name: str, value: str) -> dict:
    asked = entry(plan, name, value)
    if not asked or asked.get("answer") != "yes":
        raise BuildError(f"No yes is recorded for adding {value} to {name}, so nothing is prepared.")
    return asked


def copy_path(plan_path: pathlib.Path, name: str) -> pathlib.Path:
    return plan_path.parent / "global-value-sets" / f"{'__'.join(x for x in set_key(name) if x)}.before.xml"


def tree(text: str) -> list:
    """A set's file as [(tag, text, children)], without the layout, to compare exactly."""
    def plain(node):
        return (node.tag.split("}")[-1], (node.text or "").strip(), tuple(plain(c) for c in node))
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise BuildError("The file holds a document type or an entity, which a retrieved file never does: stop, deploy nothing.")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise BuildError(f"The file is not readable XML ({error}): stop, deploy nothing.") from None
    if root.tag.split("}")[-1] != "GlobalValueSet":
        raise BuildError("The file is not a GlobalValueSet: stop, deploy nothing.")
    return [plain(c) for c in root]


def value_name(node) -> str | None:
    return next((t for tag, t, _ in node[2] if tag == "fullName"), None) if node[0] == "customValue" else None


def added_node(value: str) -> tuple:
    return ("customValue", "", (("fullName", value, ()), ("default", "false", ()), ("label", value, ())))


def differences(before: str, after: str, value: str) -> list[str]:
    """Everything but the one added value that differs; empty when the file adds that value and nothing else."""
    old, new = tree(before), tree(after)
    found = [n for n in new if n == added_node(value)]
    problems = []
    if any((value_name(n) or "").casefold() == value.casefold() for n in old):
        problems.append(f"the retrieved set already has {value}")
    if len(found) != 1:
        problems.append(f"the file adds {value} {len(found)} times, as a plain value (not the default, not inactive)")
    rest = list(new)
    for n in found[:1]:
        rest.remove(n)
    for n in old:
        if n not in rest:
            problems.append(f"{value_name(n) or n[0]} is in the retrieved file and missing or changed in the one to deploy")
    for n in rest:
        if n not in old:
            problems.append(f"{value_name(n) or n[0]} is in the file to deploy and not in the retrieved one")
    if not problems and rest != old:
        problems.append("the values are in another order or repeated")
    return problems


def prepare(org, plan: dict, plan_path: pathlib.Path, name: str, value: str, file: pathlib.Path) -> str:
    asked = approved(plan, name, value)
    if not re.search(r"\.globalValueSet(-meta\.xml)?$", file.name):
        raise BuildError(f"{file.name} is not a global value set's file.")
    if time.time() - file.stat().st_mtime > FRESH:
        raise BuildError(f"{file} was not retrieved just now: retrieve it again right before. A deploy replaces the whole list, so an older file drops "
                         "every value added since.")
    item = next((g for g in newfields.global_values(plan) if set_key(g["set"]) == set_key(name) and g["value"] == value), None)
    if not item:
        raise BuildError(f"The plan does not add {value} to {name}.")
    found = find_set(org, name)
    if set_key(file.name.split(".globalValueSet")[0])[1] != found["DeveloperName"].lower():
        raise BuildError(f"{file.name} is not {found['DeveloperName']}'s file.")
    if str(found.get("ManageableState") or "") != "unmanaged":
        raise BuildError(f"{found['DeveloperName']} is a package's global value set: nothing is prepared.")
    now = [f"{u['object']}.{u['field']}" for u in users(org, found, f"{item['object']}.{item['field']}")]
    if sorted(now) != sorted(asked.get("fields") or []):
        raise BuildError("The fields that use the set are not the ones the person said yes to: run offer again and ask again.")
    before = file.read_text(encoding="utf-8")
    if any((value_name(n) or "").casefold() == value.casefold() for n in tree(before)):
        raise BuildError(f"{name} already has {value} (it may be inactive): nothing to add. Read the values again.")
    at = before.rfind("</customValue>")
    if at < 0:
        raise BuildError(f"{file.name} holds no values: stop, deploy nothing.")
    at += len("</customValue>")
    text = html.escape(value, quote=False)
    node = f"\n    <customValue>\n        <fullName>{text}</fullName>\n        <default>false</default>\n        <label>{text}</label>\n    </customValue>"
    keep = copy_path(plan_path, name)
    keep.parent.mkdir(parents=True, exist_ok=True)
    keep.write_text(before, encoding="utf-8")
    file.write_text(before[:at] + node + before[at:], encoding="utf-8")
    return str(keep)


def compare(plan: dict, plan_path: pathlib.Path, name: str, value: str, file: pathlib.Path) -> list[str]:
    approved(plan, name, value)
    keep = copy_path(plan_path, name)
    if not keep.is_file():
        raise BuildError("There is no copy of the retrieved file to compare with: retrieve it again and run prepare.")
    return differences(keep.read_text(encoding="utf-8"), file.read_text(encoding="utf-8"), value)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Offer a value for a global value set, as its own question; after its yes, add that value and nothing else")
    parser.add_argument("action", choices=["offer", "record", "prepare", "compare"])
    parser.add_argument("plan")
    parser.add_argument("--org")
    parser.add_argument("--set", dest="name")
    parser.add_argument("--value")
    parser.add_argument("--words")
    parser.add_argument("--file")
    args = parser.parse_args(argv)
    for flag, needed in (("name", "record prepare compare"), ("value", "record prepare compare"), ("words", "record"), ("file", "prepare compare")):
        if args.action in needed and not getattr(args, flag):
            parser.error(f"{args.action} needs --{'set' if flag == 'name' else flag}")
    path = pathlib.Path(args.plan)
    plan = json.loads(path.read_text(encoding="utf-8"))
    try:
        if args.action == "offer":
            out = {"offers": offers(Org(args.org), plan),
                   "next": "Each ask is its own message, word for word, and the turn ends there: one value at a time, never with the list of new fields and "
                           "never covered by its yes. A vague go-ahead is not a yes. No: record it, leave the value out and list the question as a follow-up. "
                           "A no_offer is said as it is and nothing is asked."}
        elif args.action == "record":
            row = record(plan, args.name, args.value, args.words)
            out = {"recorded": row, "next": "Retrieve the set fresh, then prepare, compare and deploy that one file (extending-the-org.md)." if row["answer"] == "yes"
                   else "The value stays out: list the question as a follow-up and go on with the rest. Never ask it again on your own."}
        elif args.action == "prepare":
            out = {"copy": prepare(Org(args.org), plan, path, args.name, args.value, pathlib.Path(args.file)),
                   "next": "Run compare now. When it passes, deploy that file and nothing else (sf project deploy start --source-dir <file>). A refused or "
                           "failed deploy is a stop: never another route."}
        else:
            problems = compare(plan, path, args.name, args.value, pathlib.Path(args.file))
            if problems:
                sys.exit("globalsets: stop, deploy nothing. Besides the added value:\n" + "\n".join(f"- {p}" for p in problems))
            out = {"compare": f"only {args.value} is added"}
    except Incomplete as error:
        sys.exit(f"globalsets: stop, nothing is prepared: the list of fields may be incomplete ({error})")
    except (BuildError, OSError) as error:
        sys.exit(f"globalsets: {error}")
    if args.action in ("offer", "record"):
        path.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
