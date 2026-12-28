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
conversion event, and on an object one of those flows, or the Apex one of them runs, creates; process builders; Apex triggers on the same objects, with the classes they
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
import flowjson  # noqa: E402  (shared/lib)
import savedanswers  # noqa: E402  (shared/lib)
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
SECTIONS = ("SELECT Id, Name, " + ", ".join(N + f for f in ("Title__c", "Header_Title__c", "Component_Type__c", "Conversion_Rule__c", "FlowApiName_Related__c", "Contact_Matching_Rules__c",
                                                              "Lead_Matching_Rules__c", "Update_Most_Confident_Contact__c", "Update_Most_Confident_Lead__c", "Position__c",
                                                              f"Form_Template_Page__r.{N}Position__c"))
            + f" FROM {N}Form_Template_Page_Section__c WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '%s' AND ({N}Conversion_Rule__c != null "
              f"OR {N}Component_Type__c IN ('Repeater', 'Table')) ORDER BY {N}Form_Template_Page__r.{N}Position__c, {N}Position__c")
ROWS = (None, "Repeater", "Table")  # the sections whose rows convert one by one; None when the answer left the type out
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
VERSION = 3  # of the report: 3 keeps the definition of each of the org's own flows that starts by itself, for hand_over.py to change
ONCE = "It runs once, when the submission is created: submitting one that was saved before does not run it."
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
        self.alias, self.run, self.dropped = alias, run or ocrunner.run_query, []

    def ask(self, soql: str, tooling: bool = False) -> list[dict]:
        found = self.run({"soql": soql, "tooling": tooling}, self.alias)
        self.dropped = found.get("dropped_columns") or []  # what the runner left out to get an answer
        if found.get("error"):
            raise Failed(str(found["error"]))
        return found["records"]

    def settle(self) -> None:
        return None


def same(text) -> str:
    """A title as it is compared: any case, any spacing."""
    return " ".join(str(text or "").split()).casefold()


def section_names(sections: list[dict]) -> list[tuple[str, str]]:
    """[(what a section is called here, its title)]: its title while nothing else on the form has it, else the title and where the section is, and
    its record's own number when that says no more. Two sections of one title are never one (issue 699), nor is a section called Account the rule Account."""
    titles = [" ".join(str(s.get(N + "Title__c") or s.get(N + "Header_Title__c") or s.get("Name")).split()) for s in sections]

    def number(value) -> str:
        return f"{value:g}" if isinstance(value, (int, float)) else str(value or "")

    def where(s: dict) -> str:
        page, at = number((s.get(N + "Form_Template_Page__r") or {}).get(N + "Position__c")), number(s.get(N + "Position__c"))
        return f"page {page}, section {at}" if page and at else ""

    placed = [f"{same(t)} ({where(s)})" for s, t in zip(sections, titles)]
    taken = [*map(same, titles), *map(same, RULE_OBJECTS)]
    return [(t if taken.count(same(t)) == 1 else f"{t} ({where(s) if where(s) and placed.count(p) == 1 else s.get('Name') or s.get('Id')})", t)
            for s, t, p in zip(sections, titles, placed)]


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
PUBLISH = re.compile(r"\bEventBus\s*\.\s*(publish)\s*\(\s*(new\s+)?(?:List\s*<\s*)?([A-Za-z_][\w.]*)", re.I)
CALLS = re.compile(r"(?:\bnew\s+([A-Z]\w*)\s*\(|\b([A-Z]\w*)\s*\.\s*\w+\s*\()")
APEX_WORDS = {"insert": "creates", "upsert": "creates", "publish": "creates", "update": "updates", "delete": "deletes", "merge": "deletes"}
SYSTEM = {"Trigger", "System", "Database", "String", "List", "Map", "Set", "Integer", "Decimal", "Date", "Datetime", "DateTime", "JSON", "Math", "Schema", "Test",
          "UserInfo", "Id", "Boolean", "EventBus", "Limits", "Long", "Double", "Time", "Type", "Object", "SObject", "Assert", "Blob", "Exception"}
NOT_TYPES = {"return", "new", "insert", "update", "upsert", "delete", "in", "merge", "class", "else", "throw"}


def declared(text: str, name: str, at: int) -> str | None:
    """The type a variable has where a line uses it: the nearest declaration whose block holds that line. Two methods can each have
    their own `rows`. None when it is not declared there."""
    blocks, opened = {}, []
    for m in re.finditer(r"[{}]", text):
        if m[0] == "{":
            opened.append(m.start())
        elif opened:
            blocks[opened.pop()] = m.start()
    best = (-1, None)
    for m in re.finditer(rf"(?:(?:List|Set|Map)\s*<\s*(?:\w+\s*,\s*)?([\w.]+)\s*>|\b([A-Za-z_]\w*)(?:\s*\[\s*\])?)\s+{re.escape(name)}\s*(?=[=;:,)])", text, re.I):
        kind = m[1] or m[2]
        if kind.lower() in NOT_TYPES:
            continue
        start = max((b for b, e in blocks.items() if b < m.start() < e), default=0)
        end = blocks.get(start, len(text))
        inside = text[start:m.start()]
        if inside.count("(") > inside.count(")"):  # a parameter, or a loop's variable: for the block or the one line that follows
            depth, i = 1, m.end()
            while i < len(text) and depth:
                depth += {"(": 1, ")": -1}.get(text[i], 0)
                i += 1
            after = re.match(r"\s*\{", text[i:])
            start, end = m.start(), blocks.get(i + after.end() - 1, len(text)) if after else text.find(";", i) % (len(text) + 1)
        elif not re.search(r"\bclass\s+\w[^{};]*$", text[:start]):  # a class's own variable counts wherever it stands in the class
            start = m.start()
        if start <= at <= end and start > best[0]:
            best = (start, kind)
    return best[1]


def apex(code: str) -> dict:
    """{writes, calls, unread} of a trigger's or class's text: the record each DML line writes, by how its variable is declared."""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", code, flags=re.S)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    out = {"writes": [], "calls": [], "unread": []}
    for m in [*DML.finditer(text), *DATABASE.finditer(text), *PUBLISH.finditer(text)]:
        verb, made, name = m.groups()
        head, *rest = re.sub(r"^this\.", "", name, flags=re.I).split(".")
        if made:
            kind = name
        elif head.lower() == "trigger":
            kind = "$trigger"
        else:  # what a variable's own property holds is not said by the variable's type
            kind = None if rest and rest[0].lower() not in ("values", "clone", "deepclone") else declared(text, head, m.start())
        if kind and kind.lower() not in ("sobject", "id"):
            out["writes"].append({"does": APEX_WORDS[verb.lower()], "object": kind, "check": None, "only": None, "fields": {}})
        else:
            out["unread"].append(f"it runs {verb.lower()} on {name}, and the code does not say which object that is")
    objects = {bare(w["object"]) for w in out["writes"]}
    out["calls"] = sorted({x or y for x, y in CALLS.findall(text)} - SYSTEM - objects - {c for c in re.findall(r"\b(?:class|trigger)\s+(\w+)", text)})
    out["calls"] = [c for c in out["calls"] if not c.endswith(("__c", "__e", "__mdt"))]
    return out


# ---------------------------------------------------------------- the reads and what they say
def collect(org, target: str | None = None, template_id: str | None = None, now: dt.datetime | None = None) -> dict:
    """Every automation a submission sets off. ``org`` answers ask(soql, tooling) and settle(). Raises Waiting while chat still has reads to run."""
    out = {"automations_version": VERSION, "taken_at": (now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"), "object": target, "template": None,
           "automations": [], "not_read": [], "matching": [], "sections": [], "places": [], "carries": [], "scheduled": [], "problems": []}

    def ask(what: str, soql: str, tooling: bool = False, must: bool = True) -> list[dict]:
        try:
            rows = org.ask(soql, tooling)
            if missing := getattr(org, "dropped", None):
                out["not_read"].append({"name": what, "why": f"read without {', '.join(missing)}, which this org does not have or this user cannot see, so what "
                                        "that says is not known"})
            return rows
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
    # An object's share, history and change event come back beside it as <its Id>.Share and so on: they are not the object
    known = {r["DurableId"][:15]: r["QualifiedApiName"] for r in form_objects if r.get("DurableId") and "." not in r["DurableId"]}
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
        # Every place on this form that runs a conversion flow: a rule of its own, or a section whose rows convert. A section needs no value in
        # Conversion Rules (the package has none for it): its own Conversion Rule is enough on a form that converts
        for value in out["template"]["rules"]:
            for rule in RULE_FLOWS:
                if value == rule or rule == "Opportunity" and value.startswith("Opportunity"):
                    out["places"].append({"rule": rule, "value": value, "section": None, "object": RULE_OBJECTS[rule], "flow": row.get(N + RULE_FLOWS[rule]), "on": on})
        called = section_names(sections)
        for s, (title, own) in zip(sections, called):
            value = str(s.get(N + "Conversion_Rule__c") or "")
            if s.get(N + "Component_Type__c") not in ROWS:
                continue
            rule = value.split(" ")[0]
            # One with no rule yet (or Bypass, a new section's own value) runs nothing today, and can still be where a new step goes (issue 699)
            out["sections"].append({"name": title, "title": own, "id": s.get("Id"), "record": s.get("Name"), "converts": rule in RULE_OBJECTS})
            if rule in RULE_OBJECTS:
                out["places"].append({"rule": rule, "value": value, "section": title, "object": RULE_OBJECTS[rule], "flow": s.get(N + "FlowApiName_Related__c"), "on": on})
        controller = row.get(N + "FlowApiName_Controller__c")
        if on and controller and not controller.startswith(N):
            rule_flows.append((controller, "the form's own conversion controller"))
        for place in out["places"] if on else []:
            rule, flow, obj = place["rule"], place["flow"], place["object"]
            said = f"the conversion rule {rule} on each row of {place['section']}" if place["section"] else f"the form's conversion rule {rule}"
            if flow and not flow.startswith(N):
                rule_flows.append((flow, said))
                continue
            out["automations"].append({"kind": "rule", "name": rule, "section": place["section"], "label": said[:1].upper() + said[1:], "owner": "Flow Tool Kit",
                                       "on": SUBMISSION, "flow": flow, "when": "when a submission is submitted", "read": True, "conversion": False, "changeable": True, "writes": [
                                           {"does": "creates", "object": obj, "check": "or updates the one it matches" if obj in MATCHED else None, "only": None, "fields": {}}]})
        idle = {s["name"] for s in out["sections"] if not s["converts"]}  # its matching rules count once a step runs there: said only then
        for scope, name in [(row, None), *((s, name) for s, (name, _) in zip(sections, called))]:
            for obj, (rules, confident) in MATCHED.items():
                if name is None or str(scope.get(N + "Conversion_Rule__c") or "").startswith(obj) and N + rules in scope or name in idle and scope.get(N + rules):
                    out["matching"].append({"who": f"each row of {name}" if name else "the person or organization on the form itself", "section": name, "object": obj,
                                            "rules": split(scope.get(N + rules)), "most_confident": bool(scope.get(N + confident))})
        wanted = {r.split("__")[-1] for m in out["matching"] for r in m["rules"]}
        if wanted:
            rows = ask("The fields the matching rules compare", "SELECT MatchingRule.DeveloperName, Field, MatchingMethod FROM MatchingRuleItem WHERE "
                       f"MatchingRule.DeveloperName IN ({names(wanted)})", must=False)
            out["matching_fields"] = {}
            for r in rows:
                out["matching_fields"].setdefault((r.get("MatchingRule") or {}).get("DeveloperName"), []).append({"field": r.get("Field"), "how": r.get("MatchingMethod")})

    # Each flow on those objects, then the flows it calls, the triggers and the classes, and the flows and triggers on what any of them creates,
    # until nothing new turns up
    done, called, code_wanted, code, held = set(), set(), {}, {}, []
    rows_by_name = {stored(f): f for f in flows}
    unknown_object = [f for f in flows if f.get("ProcessType") == "Workflow" and not object_of(f)]
    waiting = [(f, None) for f in flows if object_of(f) in related] + [(f, None) for f in unknown_object]
    lookups = dict(rule_flows)
    # Apex takes an object's name in any case; the org's own spelling is what everything else here uses
    spelled = {o.lower(): o for o in [*known.values(), *(o for o in map(object_of, [*flows, *triggers]) if o), *RULE_OBJECTS.values(), *([target] if target else [])]}

    def follow(entry: dict, writes: list[dict]) -> None:
        """What an automation creates sets off the flows, processes and triggers on that object: they are next."""
        for obj in sorted({w["object"] for w in writes if w["does"] == "creates"} - related - {target}) if entry["owner"] != "Flow Tool Kit" else ():
            related.add(obj)
            next_up = [f for f in flows if object_of(f) == obj and stored(f) not in done]
            processes = [e for e in held if e["on"] == obj]
            if obj.endswith(("__c", "__e")):
                waiting.extend((f, None) for f in next_up)
                for e in processes:
                    held.remove(e)
                    take(e)
            elif next_up or processes:  # a standard object's flows run for every record of it, not only the form's: named, not followed
                out["not_read"].append({"name": f"the active flows on {plain(obj)}", "why": f"{entry['label']} creates {a(plain(obj))}, which sets them off: "
                                        + ", ".join([*(f.get("Label") or stored(f) for f in next_up), *(e["label"] for e in processes)])})

    def take(entry: dict) -> None:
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
        follow(entry, entry["writes"])

    def write(entry: dict, seen: dict) -> None:
        """What a trigger's or class's text says it writes, put on the automation that runs it."""
        found = [{**w, "object": entry["on"] if w["object"] == "$trigger" else spelled.get(w["object"].lower(), w["object"])} for w in seen["writes"]]
        found = [w for w in found if w["object"]]
        entry["writes"] += found
        follow(entry, found)

    def read_flows() -> None:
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
                reads.append((row, describe(org, row, by, object_of(row))))
            org.settle()
            called.update(fresh)
            for name in fresh - set(rows_by_name):
                out["not_read"].append({"name": name, "why": f"it is called by {lookups[name]}, and the org shows no active flow of that name to this user"})
            waiting.clear()
            lookups.clear()
            if not reads:
                return
            for row, make in reads:
                entry = make()
                if entry is None:
                    continue
                if row in unknown_object and entry["on"] not in related:
                    if not entry["read"]:
                        out["not_read"].append({"name": entry["label"], "why": entry["why"]})
                    elif not entry["on"]:
                        out["not_read"].append({"name": entry["label"], "why": "it is a process builder, and which object it starts on could not be told"})
                    else:
                        held.append(entry)
                    continue
                take(entry)
        if waiting or lookups:
            out["not_read"].append({"name": "flows called further down", "why": f"followed {SUBFLOW_ROUNDS} calls deep and no further: "
                                    + ", ".join([*map(stored, (f for f, _ in waiting)), *lookups])})
            waiting.clear()
            lookups.clear()

    def read_triggers(fresh: list[dict]) -> None:
        bodies = []
        for t in fresh:
            obj, name, events = object_of(t), stored(t), [e for e in EVENTS if t.get("Usage" + e)]
            when = f"when {a(plain(obj))} is " + " or ".join(dict.fromkeys({"Insert": "created", "Update": "updated", "Delete": "deleted", "Undelete": "restored"}[
                re.sub("^(Before|After)", "", e).capitalize()] for e in events)) if events else f"on {plain(obj)}"
            entry = {"kind": "trigger", "name": name, "label": f"the Apex trigger {name}", "owner": owner(t), "on": obj, "when": when, "writes": [], "read": True,
                     "conversion": False, "changeable": not t.get("NamespacePrefix")}
            out["automations"].append(entry)
            if t.get("NamespacePrefix") == N[:-2] and "trigger " + t["Name"] in PACKAGED:
                entry.update(packaged("trigger " + t["Name"]))
                continue
            bodies.append((entry, t["Id"]))
        if not bodies:
            return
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
            write(entry, seen)
            out["not_read"] += [{"name": entry["label"], "why": u} for u in seen["unread"]]
            for c in seen["calls"]:
                code_wanted.setdefault(c, []).append(entry)

    def read_classes(wanted: dict[str, list[dict]]) -> None:
        fresh = set(wanted) - set(code)
        if fresh:
            rows = ask("The Apex classes they call", f"SELECT Name, NamespacePrefix, Body FROM ApexClass WHERE Name IN ({names(fresh)})", True, must=False)
            org.settle()
            bodies = {r["Name"]: r.get("Body") for r in rows}
            code.update({name: apex(bodies[name]) if bodies.get(name) not in (None, "", "(hidden)") else None for name in fresh})
        for name, entries in sorted(wanted.items()):
            if code[name] is None:
                by = ", ".join(dict.fromkeys(e["label"] for e in entries))
                out["not_read"].append({"name": f"the Apex class {name}", "why": f"{by} calls it, and its code is not shown to this user"})
                continue
            for entry in entries:
                write(entry, code[name])
            out["not_read"] += [{"name": f"the Apex class {name}", "why": u} for u in code[name]["unread"]]

    read = set()
    while True:  # each pass takes flows, triggers or classes not taken before, so it ends
        read_flows()
        fresh = [t for t in triggers if t["Id"] not in read and object_of(t) in related]
        read |= {t["Id"] for t in fresh}
        read_triggers(fresh)
        wanted = dict(code_wanted)
        code_wanted.clear()
        read_classes(wanted)
        if not (fresh or wanted or waiting or lookups):
            break
    for name, seen in sorted(code.items()):  # a class is read one call deep
        deeper = [c for c in seen["calls"] if c not in code] if seen else []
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
             "called_by": by, "changeable": not row.get("NamespacePrefix"), "overridable": bool(row.get("IsOverridable"))}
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
        start = found.get("start") or {}
        if not by and str(start.get("triggerType") or "").startswith("Record") and (obj or seen["object"]) == SUBMISSION:
            if start.get("recordTriggerType") == "Create":
                entry["once"] = ONCE
            if entry["changeable"]:
                entry["definition"] = flowjson.lean(found)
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
    return f"{head}: {entry['when']}, {does}." + (f" {entry['once']}" if entry.get("once") else "")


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
    if data["automations_version"] != VERSION:
        raise ValueError(f"{path} was written by another version of this skill: run submission_automations.py again")
    return data


def read_since(saved: dict, path) -> dt.datetime:
    """When the first of the saved rows was read: the time printed with the reads and saved with them, or the file's own when it was left out.
    Running this again over rows from yesterday does not make them today's."""
    if saved.get("taken_at"):
        since = dt.datetime.fromisoformat(str(saved["taken_at"]).replace("Z", "+00:00"))
        return since if since.tzinfo else since.replace(tzinfo=dt.timezone.utc)
    return dt.datetime.fromtimestamp(savedanswers.oldest(path), dt.timezone.utc) if path else dt.datetime.now(dt.timezone.utc)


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
    try:
        saved = savedanswers.saved(args.rows) if args.rows and not args.org else {}
    except ValueError as error:
        parser.error(str(error))
    org, since = Cli(args.org) if args.org else Chat(saved), None if args.org else read_since(saved, args.rows)
    try:
        report = collect(org, args.object, args.template, since)
    except Waiting:
        print(json.dumps({"taken_at": since.isoformat(timespec="seconds"), "reads": org.needs(), "next": f"run each through the connector, {org.cb.HOW_READ}, save what came back under its key in "
                          "one JSON file, with taken_at as printed here (null and empty names may be left out), and run this again with --rows <that file>. Say nothing about what converts today until it prints the report"}, indent=1))
        return 0
    pathlib.Path(args.out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(text(report))
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
