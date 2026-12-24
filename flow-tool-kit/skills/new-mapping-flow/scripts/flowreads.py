#!/usr/bin/env python3
"""What a flow does with records, read from its definition: when it runs, what it creates, updates or deletes, whether it looks for an
existing record first, and which answers it carries. For submission_automations.py (flows the org has on) and hand_over.py (the new one).

    import flowreads
    flowreads.read(metadata)      # Metadata as a Tooling read of Flow gives it, or flowjson.read's from a .flow-meta.xml

Names left out because they were null or empty read the same as names that are there. What cannot be told is said in `unread`, never
left out. Python 3 standard library only.
"""
from __future__ import annotations

import os
import re
import sys
import urllib.parse

_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path.insert(0, _SHARED_LIB)
import recordid  # noqa: E402

N = "FlowToolKit__"
SUBMISSION = N + "Form_Submission__c"
CONVERT_EVENT = N + "Form_Submission_Convert__e"
WRITES = {"recordCreates": "creates", "recordUpdates": "updates", "recordDeletes": "deletes"}
# Action kinds that write no record a form's answers could go to
QUIET_ACTIONS = {"emailSimple", "emailAlert", "chatterPost", "customNotificationAction", "component", "submit", "sendNotification"}
# The package's own actions (5.10): what each writes. LogEvent's Start mode starts the conversion; Upsert writes the record it is given
DUPLICATE_CHECK, UPSERT, LOG_EVENT = "Flow_DuplicateCheck_Invocable", "Flow_UpsertBypassDuplicates_Invocable", "FormSubmission_LogEvent_Invocable"
PACKAGED_ACTIONS = {DUPLICATE_CHECK, UPSERT, LOG_EVENT, "Flow_ConversionSetup_Invocable", "Flow_StripNullValues_Invocable",
                    "Flow_ApplySubmissionMap_Invocable", "Flow_CreateSubmissionAnswers_Invocable", "FormSubmission_Data_Invocable",
                    "Template_Invocable", "Flow_FileUpload_Deserialize_Invocable", "Flow_FileUpload_Serialize_Invocable",
                    "Generate_PDF_Invocable", "Flow_GetSourceEmailTemplate_Invocable", "Flow_RenderEmailTemplate_Invocable"}
OPERATORS = {"EqualTo": "is", "NotEqualTo": "is not", "GreaterThan": "is over", "LessThan": "is under", "GreaterThanOrEqualTo": "is at least",
             "LessThanOrEqualTo": "is at most", "Contains": "contains", "StartsWith": "starts with", "EndsWith": "ends with"}
CHANGED = {"Create": "created", "Update": "updated", "CreateAndUpdate": "created or updated", "Delete": "deleted"}


def bare(name) -> str:
    return str(name or "").replace(N, "")


def plain(name) -> str:
    """An API name in words: FlowToolKit__Contact1_Last_Name__c is Contact1 Last Name."""
    text = re.sub(r"^\$Record(?:__Prior)?\.", "", str(name or ""))
    return " ".join(re.sub(r"(?:^|(?<=\.))\w+?__(?=\w+__\w+$)|__(?:c|r|e|mdt)\b", "", bare(part)).replace("_", " ") for part in text.split(".")).strip()


def a(noun: str) -> str:
    return ("an " if noun[:1].lower() in "aeiou" else "a ") + noun


def value(given) -> object:
    """The one value a flow's value holds, whatever its kind, or None."""
    if not isinstance(given, dict):
        return given
    for key in ("elementReference", "stringValue", "booleanValue", "numberValue", "dateValue", "dateTimeValue", "formulaExpression"):
        if given.get(key) not in (None, ""):
            return given[key]
    return None


def condition(field, operator, given) -> str:
    found, name = value(given), plain(field)
    if operator in ("IsNull", "IsBlank", "IsEmpty"):
        return f"{name} is {'filled in' if str(found).lower() == 'false' else 'blank'}"
    if operator == "IsChanged":
        return f"{name} {'did not change' if str(found).lower() == 'false' else 'changed'}"
    if found is None:
        return f"{name} is {'filled in' if operator == 'NotEqualTo' else 'blank'}"
    shown = plain(found) if isinstance(given, dict) and given.get("elementReference") else str(found)
    return f"{name} {OPERATORS.get(operator, operator)} {shown}"


def split_arguments(text: str) -> list[str]:
    out, depth, start, quoted = [], 0, 0, None
    for i, c in enumerate(text):
        if quoted:
            quoted = None if c == quoted else quoted
        elif c in "'\"":
            quoted = c
        elif c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        elif c == "," and not depth:
            out.append(text[start:i])
            start = i + 1
    return [p.strip() for p in [*out, text[start:]]]


def formula(text: str) -> str:
    """An entry formula in words where it is plain (blank, filled in, and AND of those); anything else as it is written."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    outer = re.fullmatch(r"AND\s*\((.*)\)", text, re.I)
    if outer:
        return " and ".join(formula(p) for p in split_arguments(outer[1]))
    field = r"\{!\$Record\.([\w.]+)\}"
    if found := re.fullmatch(rf"NOT\s*\(\s*ISBLANK\s*\(\s*{field}\s*\)\s*\)", text, re.I):
        return f"{plain(found[1])} is filled in"
    if found := re.fullmatch(rf"ISBLANK\s*\(\s*{field}\s*\)", text, re.I):
        return f"{plain(found[1])} is blank"
    return f"this is true: {text}"


def conditions(rows, logic=None) -> str:
    texts = [condition(r.get("field") or r.get("leftValueReference"), r.get("operator"), r.get("value") or r.get("rightValue")) for r in rows or []]
    if logic and str(logic).lower() not in ("and", "or"):
        return "; ".join(f"{i}: {t}" for i, t in enumerate(texts, 1)) + f" (combined as {logic})"
    return (" or " if str(logic).lower() == "or" else " and ").join(texts)


def connectors(node, words=None):
    """(the element each connector goes to, the condition it is taken on) under one element, whatever kind of connector it is."""
    if isinstance(node, list):
        for item in node:
            yield from connectors(item, words)
    elif isinstance(node, dict):
        if node.get("conditions") and node.get("connector"):
            words = conditions(node["conditions"], node.get("conditionLogic"))
        elif node.get("offsetNumber") not in (None, "") and node.get("connector"):
            words = f"{abs(int(node['offsetNumber']))} {str(node.get('offsetUnit') or '').lower()} {'before' if int(node['offsetNumber']) < 0 else 'after'}"
        for key, inside in node.items():
            if key.lower().endswith("connector") and isinstance(inside, dict):
                if inside.get("targetReference"):
                    fault = "after an error" if key == "faultConnector" else None
                    yield inside["targetReference"], fault or ("in every other case" if key == "defaultConnector" and node.get("rules") else words)
            elif isinstance(inside, (dict, list)):
                yield from connectors(inside, words)


class Flow:
    def __init__(self, metadata: dict):
        self.m = metadata
        self.start = metadata.get("start") or {}
        self.elements = {e["name"]: (kind, e) for kind, items in metadata.items() if isinstance(items, list) for e in items
                         if isinstance(e, dict) and e.get("name") and kind not in ("variables", "constants", "formulas", "choices", "textTemplates",
                                                                                  "dynamicChoiceSets", "processMetadataValues", "stages")}
        self.variables = {v["name"]: v for v in metadata.get("variables") or [] if isinstance(v, dict) and v.get("name")}
        settings = {p.get("name"): value(p.get("value")) for p in metadata.get("processMetadataValues") or [] if isinstance(p, dict)}
        self.trigger_object = self.start.get("object") or settings.get("ObjectType")
        self.process_trigger = settings.get("TriggerType")
        self.reached = self.walk()

    def walk(self) -> dict:
        """{element: the way to it from the start, as (element, condition) pairs}: an element nothing leads to never runs."""
        first = [*connectors(self.start), *([(self.m["startElementReference"], None)] if self.m.get("startElementReference") else [])]
        found, queue = {}, [(name, words, ()) for name, words in first]
        while queue:
            name, words, way = queue.pop(0)
            if name in found or name not in self.elements:
                continue
            found[name] = (*way, (name, words))
            queue += [(to, on, found[name]) for to, on in connectors(self.elements[name][1])]
        return found

    def before(self, name: str) -> set:
        """Every element that runs and can run before this one, on any way to it."""
        found, queue = set(), [name]
        while queue:
            to = queue.pop()
            fresh = {n for n in self.reached if n not in found and any(t == to for t, _ in connectors(self.elements[n][1]))}
            found |= fresh
            queue += fresh
        return found

    def object_of(self, reference, seen=()) -> str | None:
        """The object of what a write is given: $Record, a record variable, a Get Records, a Transform or a loop's item."""
        head = str(reference or "").split(".")[0]
        if not head or head in seen:
            return None
        if head == "$Record":
            return self.trigger_object
        if head in self.variables:
            return self.variables[head].get("objectType")
        kind, element = self.elements.get(head, (None, {}))
        if kind == "loops":
            return self.object_of(element.get("collectionReference"), (*seen, head))
        if kind == "collectionProcessors":
            return element.get("outputSObjectType") or self.object_of(element.get("collectionReference"), (*seen, head))
        return element.get("object") or element.get("objectType")

    def carried(self, element: dict) -> dict:
        """{the target's field: the reference it is filled from}, from the element's own values, and the assignments to its record or its
        Transform that run before it: one nothing leads to, or one after the write, changes nothing that is saved."""
        rows = {i["field"]: value(i.get("value")) for i in element.get("inputAssignments") or [] if i.get("field")}
        given, earlier = str(element.get("inputReference") or ""), self.before(element["name"])
        for kind, other in (self.elements[n] for n in self.elements if n in earlier):
            for item in other.get("assignmentItems") or [] if kind == "assignments" else []:
                head, _, field = str(item.get("assignToReference") or "").partition(".")
                if field and (head == given or given in self.collected(head, earlier)):
                    rows.setdefault(field, value(item.get("value")))
            if kind == "transforms" and other.get("name") == given:
                for part in other.get("transformValues") or []:
                    for action in part.get("transformValueActions") or []:
                        if action.get("outputFieldApiName"):
                            rows.setdefault(action["outputFieldApiName"], value(action.get("value")))
        return {k: v for k, v in rows.items() if v is not None}

    def collected(self, head: str, earlier: set) -> set:
        """The collections a record variable is added to, by one of those assignments."""
        return {i.get("assignToReference") for kind, e in (self.elements[n] for n in earlier) if kind == "assignments" for i in e.get("assignmentItems") or []
                if i.get("operator") == "Add" and value(i.get("value")) == head}

    def matches(self) -> list[dict]:
        """Each step that looks for an existing record by what was answered: a Get Records on fields other than the Id."""
        out = []
        for name in self.reached:
            kind, e = self.elements[name]
            by = [f for f in e.get("filters") or [] if f.get("field")] if kind == "recordLookups" else []
            if by and not any(f["field"] == "Id" for f in by) and e.get("object"):
                out.append({"element": name, "label": e.get("label") or name, "object": e["object"], "fields": [f["field"] for f in by],
                            "from": [value(f.get("value")) for f in by], "first_only": e.get("getFirstRecordOnly") is not False,
                            "any": str(e.get("filterLogic") or "and").lower() == "or"})
        return out

    def action(self, element: dict) -> tuple[str, dict]:
        inputs = {p.get("name"): value(p.get("value")) for p in element.get("inputParameters") or []}
        return bare(element.get("actionName")), inputs

    def duplicate_checks(self) -> list[dict]:
        out = []
        for name in self.reached:
            kind, e = self.elements[name]
            if kind == "actionCalls" and self.action(e)[0] == DUPLICATE_CHECK:
                _, inputs = self.action(e)
                rule = str(inputs.get("ruleName") or "")
                out.append({"element": name, "label": e.get("label") or name, "object": self.object_of(inputs.get("record")),
                            "rules": [] if "." in rule or rule in self.variables else [r.strip() for r in rule.split(";") if r.strip()],
                            "from_template": "." in rule or rule in self.variables})
        return out

    def checked(self, way, obj) -> str | None:
        """How the flow looks for an existing record of this object on the way to a create, in words, or None."""
        names = {name for name, _ in way}
        for m in self.matches():
            if m["element"] in names and m["object"] == obj:
                return "after looking for one with the same " + (" or " if m["any"] else " and ").join(map(plain, m["fields"]))
        for d in self.duplicate_checks():
            if d["element"] in names and d["object"] in (obj, None):
                return "after a duplicate check" + (f" ({', '.join(d['rules'])})" if d["rules"] else " by the form's matching rules")
        return None

    def looked_for(self, name: str, obj: str) -> list[str]:
        """The other objects the flow looks for by what was answered before this element: what it finds there may lead to this record."""
        earlier = self.before(name)
        return sorted({m["object"] for m in [*self.matches(), *self.duplicate_checks()] if m["element"] in earlier and m["object"] not in (obj, None)
                       and not m["object"].startswith(N)})

    def when(self) -> str:
        obj, kind = plain(self.trigger_object), self.start.get("triggerType") or ""
        if kind == "PlatformEvent":
            text = f"when {a(obj)} event is published"
        elif kind == "Scheduled":
            text = f"on a schedule ({str((self.start.get('schedule') or {}).get('frequency') or 'its own').lower()})" + (f", for each {obj}" if obj else "")
        elif kind.startswith("Record"):
            text = f"when {a(obj)} is {CHANGED.get(self.start.get('recordTriggerType'), 'deleted' if 'Delete' in kind else 'saved')}"
        elif self.process_trigger:
            text = f"when {a(obj)} is {'created' if self.process_trigger == 'onCreateOnly' else 'created or updated'}"
        else:
            return "when something calls it"
        entry = formula(self.start["filterFormula"]) if self.start.get("filterFormula") else conditions(self.start.get("filters"), self.start.get("filterLogic"))
        changed = " (only when it changes to meet that)" if entry and self.start.get("doesRequireRecordChangedToMeetCriteria") else ""
        return text + (f" and {entry}" if entry else "") + changed


def read(metadata: dict) -> dict:
    """{when, object, step, writes, subflows, apex, conversion, matches, duplicate_checks, unread} of one flow's definition."""
    flow = Flow(metadata)
    out = {"label": metadata.get("label"), "object": flow.trigger_object, "when": flow.when(), "writes": [], "subflows": [], "apex": [], "conversion": False,
           "step": any(v.get("isInput") and v.get("objectType") == CONVERT_EVENT for v in flow.variables.values()),
           "matches": flow.matches(), "duplicate_checks": flow.duplicate_checks(), "references": sorted(references(metadata)), "unread": []}

    def wrote(does, obj, element, way, check=None):
        if not obj:
            out["unread"].append(f"{element.get('label') or element['name']} {does} a record whose object its definition does not name")
            return
        behind = [w for _, w in way if w]
        out["writes"].append({"does": does, "object": obj, "element": element["name"], "check": check, "only": " and ".join(behind) or None,
                              "fields": flow.carried(element) if does != "deletes" else {}, "looks": flow.looked_for(element["name"], obj)})

    if metadata.get("processType") == "Orchestrator":
        out["unread"].append("it is an orchestration, and the flows its steps run are not read")
    for name, way in flow.reached.items():
        kind, e = flow.elements[name]
        if kind in WRITES:
            obj = e.get("object") or flow.object_of(e.get("inputReference"))
            check = flow.checked(way, obj)
            if kind == "recordCreates" and e.get("doesUpsert"):
                by = e.get("upsertExternalIdField") or e.get("upsertStandardIdField") or "Id"
                check = f"or updates the one with the same {plain(by)}"
            wrote(WRITES[kind], obj, e, way, check)
        elif kind == "subflows" and e.get("flowName"):
            out["subflows"].append(e["flowName"])
        elif kind == "actionCalls":
            called, inputs = flow.action(e)
            packaged = str(e.get("actionName") or "").startswith(N)
            if packaged and called == UPSERT:
                obj = flow.object_of(inputs.get("record") or inputs.get("records"))
                wrote("creates", obj, {**e, "inputReference": inputs.get("record") or inputs.get("records")}, way, flow.checked(way, obj))
            elif packaged and called == LOG_EVENT:
                out["conversion"] = out["conversion"] or inputs.get("mode") == "Start"
            elif packaged and called in PACKAGED_ACTIONS or e.get("actionType") in QUIET_ACTIONS:
                continue
            elif e.get("actionType") == "apex":
                out["apex"].append(e.get("actionName"))
            else:
                out["unread"].append(f"the action {e.get('label') or name} ({e.get('actionType')} {e.get('actionName')}): what it writes is not in the flow")
        elif kind == "apexPluginCalls":
            out["apex"].append(e.get("apexClass") or name)
    return out


def references(node) -> set:
    """Every submission field a definition reads."""
    if isinstance(node, dict):
        return set().union(*map(references, node.values())) if node else set()
    if isinstance(node, list):
        return set().union(*map(references, node)) if node else set()
    return set(re.findall(r"\b(?:\w+?__)?\w+__c\b", node)) if isinstance(node, str) else set()


ID_SHAPE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{15}(?:[A-Z0-5]{3})?(?![A-Za-z0-9])")
# Key prefixes of the records a flow is likeliest to name (EntityDefinition.KeyPrefix, API 68.0). A custom object's is a letter, then a digit or a capital
KEY_PREFIXES = frozenset(("001 002 003 005 006 008 00B 00D 00E 00G 00I 00N 00O 00P 00Q 00T 00U 00X 00e 00h 00k 00l 00v 012 015 01I 01N 01Z 01m 01n 01o 01p 01q 01s 01t 01u 022 "
                          "02c 02i 02s 03P 03g 03j 03u 04i 04v 057 058 05F 066 068 069 06A 07L 07M 081 083 087 0AT 0D2 0D5 0DB 0DM 0F9 0H4 0Hn 0PS 0TO 0WO 0Xc 300 301 "
                          "500 501 550 551 570 701 707 709 710 800 801 802 810 811").split())
CUSTOM_PREFIX = re.compile(r"[a-z][0-9A-Z][0-9A-Za-z]")
MASTER_RECORD_TYPE = "012000000000000"  # the same in every org


def is_record_id(text: str) -> bool:
    """Whether 15 or 18 letters and digits are a record Id and not a word, a name or a number. An Id is its object's key prefix, three
    characters for the org's instance and a nine-character record number, which starts with zeros in every org; the last three of 18 are
    check characters for the capitals before them."""
    body = text[:15]
    if not re.search(r"\d", body) or body == MASTER_RECORD_TYPE or not body.strip("0"):
        return False
    if len(text) == 18:
        return text[15:] == recordid.ending(body) and not body[0].isupper()
    zeros = body[6:8] == "00"
    if body.isdigit():
        return body[0] == "0" and body[6:9] == "000"
    if body[0] == "0":
        return zeros or body[:3] in KEY_PREFIXES
    if body[0].isdigit():  # 500DollarDonors is a name
        return zeros and body[:3] in KEY_PREFIXES and body[3:6] != "000"
    return zeros and bool(CUSTOM_PREFIX.match(body))


def org_ids(node) -> set:
    """Record Ids written into a definition, a formula or an address in it included: right in one org only."""
    if isinstance(node, dict):
        return set().union(set(), *(org_ids(v) for v in node.values()))
    if isinstance(node, list):
        return set().union(set(), *(org_ids(v) for v in node))
    if not isinstance(node, str):
        return set()
    return {found for text in {node, urllib.parse.unquote(node)} for found in ID_SHAPE.findall(text) if is_record_id(found)}
