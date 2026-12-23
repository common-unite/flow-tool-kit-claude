#!/usr/bin/env python3
"""Everything that is on in the org and runs when a form is submitted, with what each creates or updates and when. Run it before saying
anything about what converts today, and before a new mapping flow is handed over (issue 684: an active flow that made a Contact from every
submission was missed, because only flows with "Convert" in the name were searched).

    python3 submission_automations.py --object Contact [--template <Form Template Id>] --org <org-alias> --out automations.json
    python3 submission_automations.py --object Contact [--template <Form Template Id>] [--rows reads.json] --out automations.json

The first runs the reads with the Salesforce CLI. The second is chat's: it prints the reads still needed, each with its key; run each
through the Salesforce connector, save what came back under its key in one JSON file (names that are null or empty may be left out) and
run it again with --rows, until it prints the report. Every read is a query. Nothing here changes an org.

What it reads: every active flow that starts by itself, whatever its name, on Form Submission, on the objects that look up to it, on its
conversion event, and on an object one of those flows creates; process builders; Apex triggers on the same objects, with the classes they
call; the template's conversion rules and matching rules. Flow Tool Kit's own flows and triggers are described from PACKAGED below. What
cannot be read (a managed flow or class, a refused read) is named under "Not read", and then nothing is said to be complete.

Exit 0 with a report or with reads to run, 1 when a list itself could not be read. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
sys.path.insert(1, str(_SHARED_LIB / "orgreads"))
import flowreads as fr  # noqa: E402  (beside this file)
from flowreads import N, SUBMISSION, a, bare, plain  # noqa: E402

SKILL_DIR = pathlib.Path(__file__).resolve().parents[1]
FLOW_COLUMNS = ("ApiName, Label, NamespacePrefix, InstalledPackageName, ProcessType, TriggerType, RecordTriggerType, "
                "TriggerObjectOrEventLabel, TriggerObjectOrEventId, ActiveVersionId, DurableId, IsOverridable, OverriddenById, OverriddenFlowId")
# No name in the filter, ever: what a flow is called says nothing about what it does. (The view takes no OR.)
FLOWS = f"SELECT {FLOW_COLUMNS} FROM FlowDefinitionView WHERE IsActive = true AND TriggerType != null"
PROCESSES = f"SELECT {FLOW_COLUMNS} FROM FlowDefinitionView WHERE IsActive = true AND ProcessType = 'Workflow'"
EVENTS = ("BeforeInsert", "AfterInsert", "BeforeUpdate", "AfterUpdate", "BeforeDelete", "AfterDelete", "AfterUndelete")
TRIGGERS = f"SELECT Id, Name, NamespacePrefix, TableEnumOrId, {', '.join('Usage' + e for e in EVENTS)} FROM ApexTrigger WHERE Status = 'Active'"
FORM_OBJECTS = f"SELECT DurableId, QualifiedApiName FROM EntityDefinition WHERE QualifiedApiName LIKE '{N}Form_Submission%'"
# Fields of the template a condition can test in every org (hand_over.py): offered only when the org's package has them
CARRIES = ("Conversion_Type__c", "Data_Conversion_Tag_s__c")
OFFERS = (f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{N}Form_Template__c' AND QualifiedApiName IN ("
          + ", ".join(f"'{N}{f}'" for f in CARRIES) + ")")
RULE_FLOWS = {"Contact1": "FlowApiName_Contact1__c", "Contact2": "FlowApiName_Contact2__c", "Lead1": "FlowApiName_Lead1__c", "Lead2": "FlowApiName_Lead2__c",
              "Account": "FlowApiName_Account__c", "Opportunity": "FlowApiName_Opportunity__c", "Create Case": "FlowApiName_Case__c"}
RULE_OBJECTS = {"Contact1": "Contact", "Contact2": "Contact", "Lead1": "Lead", "Lead2": "Lead", "Account": "Account", "Opportunity": "Opportunity",
                "Create Case": "Case", "Case": "Case"}
MATCHED = {o: (f"{o}_Matching_Rules__c", f"Update_Most_Confident_{o}__c") for o in ("Account", "Contact", "Lead")}
TEMPLATE = ("SELECT Id, Name, " + ", ".join(N + f for f in ("Conversion_Type__c", "Conversion_Rules__c", "FlowApiName_Controller__c", *RULE_FLOWS.values(),
                                                              *(f for pair in MATCHED.values() for f in pair))) + f" FROM {N}Form_Template__c WHERE Id = '%s'")
SECTIONS = ("SELECT Id, Name, " + ", ".join(N + f for f in ("Title__c", "Header_Title__c", "Conversion_Rule__c", "FlowApiName_Related__c", "Contact_Matching_Rules__c",
                                                              "Lead_Matching_Rules__c", "Update_Most_Confident_Contact__c", "Update_Most_Confident_Lead__c"))
            + f" FROM {N}Form_Template_Page_Section__c WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '%s' AND {N}Conversion_Rule__c != null")
# Flow Tool Kit's own, read from the package (5.10). Each: what it does with records, in words, and the objects it creates.
# Anything of the package's not here is read like any other flow, so a new one is never passed over.
PACKAGED = {
    "Form_Submission_After_Update_Create_Submission_Answers": ("saves the answers as Form Submission Answer rows once a conversion is complete or "
                                                               "bypassed, on a form with analytics on", ["Form_Submission_Answer__c"]),
    "Form_Submission_Before_Save_Clear_Anonymous_Identity": ("clears who the person is on an anonymous submission", []),
    "Form_Submission_Expire_Resume_Tokens": ("clears old resume links once a day", []),
    "Form_Submission_Send_Resume_Link": ("emails the resume link", []),
    "Form_Submission_Send_Start_Link": ("emails the start link", []),
    "Form_Templates_Form_Submission_After_Insert_Update_Handle_Form_Submitted": ("starts the packaged conversion once a submission is submitted; what that "
                                                                                 "makes is the form's conversion rules", []),
    "trigger Form_Submission": ("fills in ids, owner and dates on the submission itself", []),
    "trigger Form_Submission_Convert": ("runs the conversion flow each conversion event names, and logs it", ["Form_Submission_Conversion_Log__c"]),
}
STEP = re.compile(r"_Convert_(?:Process|Upsert)_(Account|Contact|Lead|Case|Opportunity|Campaign_Member)")
SUBFLOW_ROUNDS = 6
NOT_LOOKED_AT = "Not looked at: scheduled Apex, integrations and other apps that write records by themselves."


class Waiting(Exception):
    """Reads are still needed."""


class Failed(Exception):
    """A read the org did not answer."""


class Chat:
    """The person's connector: answered from the saved rows, or listed to run. build-template's reader opens every envelope."""

    def __init__(self, saved: dict):
        import chatchange
        self.cb = chatchange.chatbuild(SKILL_DIR)
        self.org = self.cb.RowsOrg(saved)

    def ask(self, soql: str, tooling: bool = False) -> list[dict]:
        try:
            return self.org.ask(soql, tooling)
        except self.cb.BuildError as error:
            raise Failed(str(error)) from None

    def settle(self) -> None:
        if self.org.needs:
            raise Waiting

    def needs(self) -> list[dict]:
        return self.org.needs


class Cli:
    """The Salesforce CLI, read only."""

    def __init__(self, alias: str, run=None):
        import ocrunner
        self.alias, self.run = alias, run or ocrunner.run_query

    def ask(self, soql: str, tooling: bool = False) -> list[dict]:
        found = self.run({"soql": soql, "tooling": tooling}, self.alias)
        if found.get("error"):
            raise Failed(str(found["error"]))
        return found["records"]

    def settle(self) -> None:
        return None


def names(values) -> str:
    return ", ".join("'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'" for v in sorted(set(values)))


def stored(row: dict) -> str:
    name = row.get("ApiName") or row.get("Name")
    return f"{row['NamespacePrefix']}__{name}" if row.get("NamespacePrefix") else name


def split(text) -> list[str]:
    return [p.strip() for p in str(text or "").split(";") if p.strip()]


# ---------------------------------------------------------------- Apex, as far as text can say
DML = re.compile(r"\b(insert|upsert|update|delete|merge)\s+(?:as\s+(?:user|system)\s+)?(new\s+)?(?:(?:List|Set)\s*<\s*)?([A-Za-z_][\w.]*)", re.I)
DATABASE = re.compile(r"\bDatabase\s*\.\s*(insert|upsert|update|delete|merge)(?:Immediate|Async)?\s*\(\s*(new\s+)?(?:List\s*<\s*)?([A-Za-z_][\w.]*)", re.I)
CALLS = re.compile(r"(?:\bnew\s+([A-Z]\w*)\s*\(|\b([A-Z]\w*)\s*\.\s*\w+\s*\()")
APEX_WORDS = {"insert": "creates", "upsert": "creates", "update": "updates", "delete": "deletes", "merge": "deletes"}
SYSTEM = {"Trigger", "System", "Database", "String", "List", "Map", "Set", "Integer", "Decimal", "Date", "Datetime", "DateTime", "JSON", "Math", "Schema", "Test",
          "UserInfo", "Id", "Boolean", "EventBus", "Limits", "Long", "Double", "Time", "Type", "Object", "SObject", "Assert", "Blob", "Exception"}


def apex(code: str) -> dict:
    """{writes, calls, unread} of a trigger's or class's text: the record each DML line writes, by how its variable is declared."""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", code, flags=re.S)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    out = {"writes": [], "calls": [], "unread": []}
    for verb, made, name in DML.findall(text) + DATABASE.findall(text):
        head, declared = name.split(".")[0], None
        if made:
            declared = name
        elif head.lower() == "trigger":
            declared = "$trigger"
        else:
            found = re.findall(rf"(?:(?:List|Set|Map)\s*<\s*(?:\w+\s*,\s*)?([\w.]+)\s*>|\b([A-Za-z_]\w*)(?:\s*\[\s*\])?)\s+{re.escape(head)}\s*(?=[=;:,)])", text)
            types = [x or y for x, y in found if (x or y).lower() not in ("return", "new", "insert", "update", "upsert", "delete", "in", "merge")]
            declared = types[0] if types and types[0].lower() not in ("sobject", "id") else None
        if declared:
            out["writes"].append({"does": APEX_WORDS[verb.lower()], "object": declared, "check": None, "only": None, "fields": {}})
        else:
            out["unread"].append(f"it runs {verb.lower()} on {name}, and the code does not say which object that is")
    objects = {bare(w["object"]) for w in out["writes"]}
    out["calls"] = sorted({x or y for x, y in CALLS.findall(text)} - SYSTEM - objects - {c for c in re.findall(r"\b(?:class|trigger)\s+(\w+)", text)})
    out["calls"] = [c for c in out["calls"] if not c.endswith(("__c", "__e", "__mdt"))]
    return out


# ---------------------------------------------------------------- the reads and what they say
def collect(org, target: str | None = None, template_id: str | None = None, now: dt.datetime | None = None) -> dict:
    """Every automation a submission sets off. ``org`` answers ask(soql, tooling) and settle(). Raises Waiting while chat still has reads to run."""
    out = {"automations_version": 1, "taken_at": (now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"), "object": target, "template": None,
           "automations": [], "not_read": [], "matching": [], "carries": [], "scheduled": [], "problems": []}

    def ask(what: str, soql: str, tooling: bool = False, must: bool = True) -> list[dict]:
        try:
            return org.ask(soql, tooling)
        except Failed as error:
            if must:
                out["problems"].append(f"{what} could not be read: {error}")
            else:
                out["not_read"].append({"name": what, "why": str(error)})
            return []

    flows = ask("The org's active flows", FLOWS) + ask("The org's active process builders", PROCESSES)
    triggers = ask("The org's Apex triggers", TRIGGERS, True)
    form_objects = ask("Flow Tool Kit's submission objects", FORM_OBJECTS)
    out["carries"] = [r["QualifiedApiName"] for r in ask("The template's fields", OFFERS, True, must=False)]
    template = ask("The form's template", TEMPLATE % template_id) if template_id else []
    sections = ask("The form's sections", SECTIONS % template_id) if template_id else []
    org.settle()
    if not any(r.get("QualifiedApiName") == SUBMISSION for r in form_objects) and not out["problems"]:
        out["problems"].append("Form Submission was not found in this org, so its flows cannot be told apart. Is Flow Tool Kit installed here?")
    if template_id and not template and not out["problems"]:
        out["problems"].append(f"The Form Template {template_id} was not found in this org.")

    # Which object each flow and trigger starts on: a view gives a custom object by Id and a standard one by name
    known = {r["DurableId"][:15]: r["QualifiedApiName"] for r in form_objects if r.get("DurableId")}
    ids = {i[:15] for i in [*(f.get("TriggerObjectOrEventId") or "" for f in flows), *(t.get("TableEnumOrId") or "" for t in triggers)] if i.startswith("01I")}
    if ids - set(known):
        rows = ask("The objects the org's flows start on", f"SELECT DurableId, QualifiedApiName FROM EntityDefinition WHERE DurableId IN ({names(ids - set(known))})")
        org.settle()
        known |= {r["DurableId"][:15]: r["QualifiedApiName"] for r in rows if r.get("DurableId")}

    def object_of(row: dict) -> str | None:
        given = row.get("TriggerObjectOrEventId") or row.get("TableEnumOrId") or ""
        return known.get(given[:15], None if given.startswith("01I") else given or None)

    for f in flows:
        if f.get("ProcessType") != "Workflow" and not object_of(f):
            if f.get("TriggerObjectOrEventId") or str(f.get("TriggerType")).startswith("Record"):
                out["not_read"].append({"name": f.get("Label") or stored(f), "why": f"it starts on {f.get('TriggerObjectOrEventLabel') or 'an object'}, "
                                        "which this user cannot see, so whether that has to do with the form is not known"})
            elif f.get("TriggerType") == "Scheduled":
                out["scheduled"].append(f.get("Label") or stored(f))
    related = {r["QualifiedApiName"] for r in form_objects if r.get("QualifiedApiName")} | {SUBMISSION}
    others = {o for o in map(object_of, [*flows, *triggers]) if o and o not in related and o.endswith("__c") and not o.startswith(N)}
    if others:
        rows = ask("The objects that look up to Form Submission", "SELECT ChildSobject.QualifiedApiName FROM RelationshipDomain WHERE ParentSobject.QualifiedApiName = "
                   f"'{SUBMISSION}' AND ChildSobject.QualifiedApiName IN ({names(others)})", True)
        org.settle()
        related |= {(r.get("ChildSobject") or {}).get("QualifiedApiName") for r in rows} - {None}

    # The conversion rules: what the form's own settings make, and the org's own flows they run
    rule_flows = []
    if template:
        row = template[0]
        out["template"] = {"id": row["Id"], "name": row.get("Name"), "conversion_type": row.get(N + "Conversion_Type__c"), "rules": split(row.get(N + "Conversion_Rules__c"))}
        on = out["template"]["conversion_type"] not in (None, "", "Bypass")
        starts = [(rule, row.get(N + RULE_FLOWS[rule]), f"the form's conversion rule {rule}") for value in out["template"]["rules"]
                  for rule in RULE_FLOWS if value == rule or rule == "Opportunity" and value.startswith("Opportunity")] if on else []
        for s in sections if on and "Related Records" in out["template"]["rules"] else []:  # the rule that converts rows
            rule = str(s.get(N + "Conversion_Rule__c") or "").split(" ")[0]
            if rule in RULE_OBJECTS:
                title = s.get(N + "Title__c") or s.get(N + "Header_Title__c") or s.get("Name")
                starts.append((rule, s.get(N + "FlowApiName_Related__c"), f"the conversion rule {rule} on each row of {title}"))
        controller = row.get(N + "FlowApiName_Controller__c")
        if on and controller and not controller.startswith(N):
            rule_flows.append((controller, "the form's own conversion controller"))
        for rule, flow, said in starts:
            obj = RULE_OBJECTS[rule]
            if flow and not flow.startswith(N):
                rule_flows.append((flow, said))
                continue
            out["automations"].append({"kind": "rule", "name": rule, "label": said[:1].upper() + said[1:], "owner": "Flow Tool Kit", "on": SUBMISSION, "flow": flow,
                                       "when": "when a submission is submitted", "read": True, "conversion": False, "changeable": True, "writes": [
                                           {"does": "creates", "object": obj, "check": "or updates the one it matches" if obj in MATCHED else None, "only": None, "fields": {}}]})
        for scope, name in [(row, None), *((s, s.get(N + "Title__c") or s.get(N + "Header_Title__c") or s.get("Name")) for s in sections)]:
            for obj, (rules, confident) in MATCHED.items():
                if name is None or str(scope.get(N + "Conversion_Rule__c") or "").startswith(obj) and N + rules in scope:
                    out["matching"].append({"who": f"each row of {name}" if name else "the person or organization on the form itself", "section": name, "object": obj,
                                            "rules": split(scope.get(N + rules)), "most_confident": bool(scope.get(N + confident))})
        wanted = {r.split("__")[-1] for m in out["matching"] for r in m["rules"]}
        if wanted:
            rows = ask("The fields the matching rules compare", "SELECT MatchingRule.DeveloperName, Field, MatchingMethod FROM MatchingRuleItem WHERE "
                       f"MatchingRule.DeveloperName IN ({names(wanted)})", must=False)
            out["matching_fields"] = {}
            for r in rows:
                out["matching_fields"].setdefault((r.get("MatchingRule") or {}).get("DeveloperName"), []).append({"field": r.get("Field"), "how": r.get("MatchingMethod")})

    # Each flow on those objects, then the flows it calls and the flows on what it creates, until nothing new turns up
    done, called, code_wanted = set(), {}, {}
    rows_by_name = {stored(f): f for f in flows}
    unknown_object = [f for f in flows if f.get("ProcessType") == "Workflow" and not object_of(f)]
    waiting = [(f, None) for f in flows if object_of(f) in related] + [(f, None) for f in unknown_object]
    lookups = dict(rule_flows)
    for _ in range(SUBFLOW_ROUNDS):
        fresh = {n for n in lookups if n not in rows_by_name and n not in called}
        if fresh:
            for row in ask("The flows those flows call", f"SELECT {FLOW_COLUMNS} FROM FlowDefinitionView WHERE IsActive = true AND ApiName IN "
                           f"({names(n.split('__')[-1] if '__' in n else n for n in fresh)})"):
                rows_by_name.setdefault(stored(row), row)
        reads = []
        for row, by in [*waiting, *((rows_by_name[n], lookups[n]) for n in lookups if n in rows_by_name)]:
            name = stored(row)
            if name in done:
                continue
            done.add(name)
            reads.append((row, by, describe(org, row, by, object_of(row))))
        org.settle()
        for name in fresh:
            called[name] = True
            if name not in rows_by_name:
                out["not_read"].append({"name": name, "why": f"it is called by {lookups[name]}, and the org shows no active flow of that name to this user"})
        if not reads:
            break
        waiting, lookups = [], {}
        for row, by, make in reads:
            entry = make()
            if entry is None:
                continue
            if row in unknown_object and entry["on"] not in related:
                if not entry["read"]:
                    out["not_read"].append({"name": entry["label"], "why": entry["why"]})
                elif not entry["on"]:
                    out["not_read"].append({"name": entry["label"], "why": "it is a process builder, and which object it starts on could not be told"})
                continue
            out["automations"].append(entry)
            if not entry["read"]:
                out["not_read"].append({"name": entry["label"], "why": entry["why"]})
            out["not_read"] += [{"name": entry["label"], "why": u} for u in entry.get("unread") or []]
            for s in entry.get("subflows") or []:
                step = packaged_step(s)
                if step:
                    entry["writes"].append({"does": "creates", "object": step, "check": "or updates the one it matches" if step in MATCHED else None, "only": None, "fields": {}})
                elif step is None and s not in done:
                    lookups[s] = entry["label"]
            for c in entry.get("apex") or []:
                code_wanted.setdefault(str(c).split("__")[-1] if str(c).count("__") else str(c), []).append(entry)
            for obj in sorted({w["object"] for w in entry["writes"] if w["does"] == "creates"} - related - {target}) if entry["owner"] != "Flow Tool Kit" else ():
                related.add(obj)
                next_up = [f for f in flows if object_of(f) == obj and stored(f) not in done]
                if obj.endswith(("__c", "__e")):
                    waiting += [(f, None) for f in next_up]
                elif next_up:  # a standard object's flows run for every record of it, not only the form's: named, not followed
                    out["not_read"].append({"name": f"the active flows on {plain(obj)}", "why": f"{entry['label']} creates {a(plain(obj))}, which sets them off: "
                                            + ", ".join(f.get("Label") or stored(f) for f in next_up)})

    else:
        if waiting or lookups:
            out["not_read"].append({"name": "flows called further down", "why": f"followed {SUBFLOW_ROUNDS} calls deep and no further: "
                                    + ", ".join([*map(stored, (f for f, _ in waiting)), *lookups])})

    # Apex triggers on the same objects, then the classes they and the flows name, one call deep
    bodies = []
    for t in triggers:
        obj = object_of(t)
        if obj not in related:
            continue
        name, events = stored(t), [e for e in EVENTS if t.get("Usage" + e)]
        when = f"when {a(plain(obj))} is " + " or ".join(dict.fromkeys({"Insert": "created", "Update": "updated", "Delete": "deleted", "Undelete": "restored"}[
            re.sub("^(Before|After)", "", e).capitalize()] for e in events)) if events else f"on {plain(obj)}"
        entry = {"kind": "trigger", "name": name, "label": f"the Apex trigger {name}", "owner": owner(t), "on": obj, "when": when, "writes": [], "read": True,
                 "conversion": False, "changeable": not t.get("NamespacePrefix")}
        out["automations"].append(entry)
        if t.get("NamespacePrefix") == N[:-2] and "trigger " + t["Name"] in PACKAGED:
            entry.update(packaged("trigger " + t["Name"]))
            continue
        bodies.append((entry, t["Id"]))
    if bodies:
        try:
            found = {r["Id"][:15]: r.get("Body") for r in org.ask(f"SELECT Id, Body FROM ApexTrigger WHERE Id IN ({names(i for _, i in bodies)})", True)}
        except Failed as error:
            found = {}
            out["not_read"].append({"name": "The triggers' code", "why": str(error)})
        org.settle()
        for entry, trigger_id in bodies:
            body = found.get(trigger_id[:15])
            if not body or body == "(hidden)":
                entry.update(read=False, why="its code is hidden (a managed package)" if entry["owner"] != "the org's own" else "its code did not come back")
                out["not_read"].append({"name": entry["label"], "why": entry["why"]})
                continue
            seen = apex(body)
            entry["writes"] += [{**w, "object": entry["on"] if w["object"] == "$trigger" else w["object"]} for w in seen["writes"]]
            out["not_read"] += [{"name": entry["label"], "why": u} for u in seen["unread"]]
            for c in seen["calls"]:
                code_wanted.setdefault(c, []).append(entry)
    if code_wanted:
        rows = ask("The Apex classes they call", f"SELECT Name, NamespacePrefix, Body FROM ApexClass WHERE Name IN ({names(code_wanted)})", True, must=False)
        org.settle()
        classes = {r["Name"]: r.get("Body") for r in rows}
        for name, entries in sorted(code_wanted.items()):
            body, by = classes.get(name), ", ".join(dict.fromkeys(e["label"] for e in entries))
            if not body or body == "(hidden)":
                out["not_read"].append({"name": f"the Apex class {name}", "why": f"{by} calls it, and its code is not shown to this user"})
                continue
            seen = apex(body)
            for entry in entries:
                entry["writes"] += [{**w, "object": entry["on"] if w["object"] == "$trigger" else w["object"]} for w in seen["writes"]]
            out["not_read"] += [{"name": f"the Apex class {name}", "why": u} for u in seen["unread"]]
            deeper = [c for c in seen["calls"] if c not in code_wanted]
            if deeper:
                out["not_read"].append({"name": f"what the Apex class {name} calls", "why": "not followed further: " + ", ".join(deeper)})
    org.settle()
    out["not_read"] = [n for i, n in enumerate(out["not_read"]) if n not in out["not_read"][:i]]
    out["complete"] = not out["problems"] and not out["not_read"]
    return out


def packaged_step(name: str) -> str | None:
    """The object a flow of the package's conversion family writes, "" for one that writes none of its own (Setup, email), None for any other flow."""
    if not name.startswith(N + "Form_Submission_Convert"):
        return None
    found = STEP.search(name)
    return found[1].replace("Campaign_Member", "CampaignMember") if found else ""


def packaged(key: str) -> dict:
    said, objects = PACKAGED[key]
    return {"said": said, "conversion": "Handle_Form_Submitted" in key, "writes": [{"does": "creates", "object": N + o, "check": None, "only": None, "fields": {}} for o in objects]}


def owner(row: dict) -> str:
    if not row.get("NamespacePrefix"):
        return "the org's own"
    return "Flow Tool Kit" if row["NamespacePrefix"] == N[:-2] else f"the package {row.get('InstalledPackageName') or row['NamespacePrefix']}"


def describe(org, row: dict, by: str | None, obj: str | None):
    """Ask for one flow's definition now; what comes back is read once every read of the round is in."""
    name = stored(row)
    entry = {"kind": "flow", "name": name, "label": row.get("Label") or name, "owner": owner(row), "on": obj, "when": "", "writes": [], "read": True, "conversion": False,
             "called_by": by, "definition": row.get("DurableId"), "changeable": not row.get("NamespacePrefix"), "overridable": bool(row.get("IsOverridable"))}
    known = row.get("NamespacePrefix") == N[:-2] and row["ApiName"] in PACKAGED
    if known and row.get("OverriddenById"):
        return lambda: None  # the org's override runs in its place, and is in the list by itself
    if known:
        return lambda: {**entry, "when": "", **packaged(row["ApiName"])}
    why: list[str] = []
    rows = []
    try:
        rows = org.ask(f"SELECT Id, Metadata FROM Flow WHERE Id = '{row.get('ActiveVersionId')}'", True)
    except Failed as error:
        why.append(str(error))

    def make() -> dict:
        found = rows[0].get("Metadata") if rows else None
        if isinstance(found, str):
            try:
                found = json.loads(found)
            except ValueError:
                found = None
        if not isinstance(found, dict) or not (found.get("start") or found.get("startElementReference")):
            managed = f"it belongs to {entry['owner']}, which does not show its contents" if row.get("NamespacePrefix") else "its definition did not come back"
            start = f"when {a(plain(obj))} is {fr.CHANGED.get(row.get('RecordTriggerType'), 'saved')}" if obj else ""
            return {**entry, "read": False, "when": start, "why": why[0] if why else managed}
        seen = fr.read(found)
        return {**entry, "on": obj or seen["object"], "when": f"when {by} runs it" if by else seen["when"], "writes": seen["writes"], "subflows": seen["subflows"],
                "apex": seen["apex"], "unread": seen["unread"], "conversion": seen["conversion"], "step": seen["step"]}
    return make


# ---------------------------------------------------------------- what is said
def write_words(w: dict, on: str | None = None) -> str:
    noun = plain(w["object"])
    text = f"{w['does']} " + (f"the {noun}" if w["object"] == on and w["does"] != "creates" else a(noun))
    if w["does"] == "creates":
        text += f", {w['check']}" if w.get("check") else ", with no check for an existing one"
    elif w.get("fields"):
        text += " (" + ", ".join(map(plain, w["fields"])) + ")"
    return text + (f", when {w['only']}" if w.get("only") else "")


def line(entry: dict) -> str:
    head = entry["label"] if entry["kind"] != "flow" else f"{entry['label']} ({entry['name']}, {entry['owner']})"
    if not entry["read"]:
        return f"{head}: runs {entry['when'] or 'by itself'}. Not read: {entry['why']}."
    if entry.get("said"):
        return f"{head}: {entry['said']}."
    does = "; ".join(dict.fromkeys(write_words(w, entry["on"]) for w in entry["writes"])) or ("starts the packaged conversion" if entry.get("conversion") else "writes no record")
    return f"{head}: {entry['when']}, {does}."


def makers(report: dict, obj: str) -> list[dict]:
    """The automations that create this object from a submission."""
    return [e for e in report["automations"] if any(w["does"] == "creates" and w["object"] == obj for w in e["writes"])]


def today(report: dict, obj: str) -> str:
    """The one sentence on what makes this record today: never "nothing" while something is not read."""
    if report["problems"]:
        return f"What makes a {obj} today is not known: " + " ".join(report["problems"])
    found = makers(report, obj)
    unread = "; ".join(dict.fromkeys(n["name"] for n in report["not_read"]))
    form = "" if report.get("template") else " The form's own conversion rules were not read: no Form Template was named."
    if found:
        return f"A submission makes {a(obj)} today: " + " ".join(line(e) for e in found) + (f" Not read, so there may be more: {unread}." if unread else "") + form
    if unread:
        return f"Nothing I could read makes {a(obj)} from a submission today, but these were not read, so I cannot say nothing does: {unread}.{form}"
    return f"No active flow, process, trigger or conversion rule makes {a(obj)} from a submission today.{form}"


def text(report: dict) -> str:
    lines = [f"Problem: {p}" for p in report["problems"]]
    if report["problems"]:
        return "\n".join([*lines, "Say so, and say nothing about what converts today until these reads work."])
    if report.get("object"):
        lines += [today(report, report["object"]), ""]
    lines += ["What runs when a form is submitted:"] + [f"- {line(e)}" for e in report["automations"]]
    if report["not_read"]:
        lines += ["", "Not read:"] + [f"- {n['name']}: {n['why']}" for n in report["not_read"]]
    scheduled = f" Flows that run on a schedule and start on no record: {', '.join(report['scheduled'])}." if report.get("scheduled") else ""
    return "\n".join([*lines, "", NOT_LOOKED_AT + scheduled])


def load(path) -> dict:
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "automations_version" not in data:
        raise ValueError(f"{path} is not submission_automations.py's report")
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Everything that runs in the org when a form is submitted, and what it creates or updates")
    parser.add_argument("--object", help="the record the form should create or update, such as Contact")
    parser.add_argument("--template", help="the Form Template's Id in this org, once it is built: its conversion and matching rules are read")
    parser.add_argument("--org", help="the Salesforce CLI's alias of the org; without it the reads are printed for the connector")
    parser.add_argument("--rows", help="what came back for each printed read, by its key, in one JSON file")
    parser.add_argument("--out", default="automations.json", help="the report as JSON, for mapping_coverage.py, mapping_plan.py and hand_over.py")
    args = parser.parse_args(argv)
    if args.template and not re.fullmatch(r"[A-Za-z0-9]{15}(?:[A-Za-z0-9]{3})?", args.template):
        parser.error("--template takes the Form Template's record Id")
    org = Cli(args.org) if args.org else Chat(json.loads(pathlib.Path(args.rows).read_text(encoding="utf-8")) if args.rows else {})
    try:
        report = collect(org, args.object, args.template)
    except Waiting:
        print(json.dumps({"reads": org.needs(), "next": "run each through the connector, save what came back under its key in one JSON file (null and empty names may be "
                          "left out), and run this again with --rows <that file>. Say nothing about what converts today until it prints the report"}, indent=1))
        return 0
    pathlib.Path(args.out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(text(report))
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
