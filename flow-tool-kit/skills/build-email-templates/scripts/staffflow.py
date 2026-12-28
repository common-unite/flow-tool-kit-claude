"""Which flow of the org is a form's staff notice: decided by what each flow's definition holds, never by its name or its description (issue 732).

ONE STAFF FLOW FOR EACH FORM RECORD. Every flow of the org's own that runs after a Form Submission is saved is a candidate until its definition says otherwise,
and a definition says one of these:

    mine     it is the very flow this skill makes for this form: the one it would make now is made and the two are compared, step by step, with every way between them,
             every value and who it goes to (addresses written out, as ours are). Only the template, the addresses and the words may differ, and its start asks for this
             form's record, submitted, with a date, no child row, and nothing else. The build takes its name, so a deploy replaces it
    by name  the same, with the form's name in place of its record: never replaced, since any form of that name sets it off. It is named, to be turned off
    other    it names another form's record or another name, or it starts on another object
    none     it emails and notifies nobody, and runs nothing that could
    unsure   anything else: another operator, a mixed condition, no form at all, one step or value more or less than ours. Never taken for this form's, and no second flow is
             offered beside it: the person looks at it and says

A read that failed, that is not whole or that has another shape is no answer: `inventory` says which read is still owed. Python 3 standard library only.
"""
from __future__ import annotations

import functools
import json
import re
from xml.sax.saxutils import escape as xml_escape

import addresses  # the one validator of an email address
import flowjson  # shared/lib: a flow file as the org keeps it
import orgread
import recordid  # shared/lib

N = "FlowToolKit__"
SUBMISSION = N + "Form_Submission__c"
STAFF_FLOW = "Form_Submission_After_Save_Notify_Staff"
FLOWS_SOQL = ("SELECT ApiName, Description, IsActive, ActiveVersionId, LatestVersionId, TriggerObjectOrEventId FROM FlowDefinitionView WHERE TriggerType = 'RecordAfterSave' "
              "AND ManageableState = 'unmanaged'")
# Which object the Ids in it are of: the view gives a custom object by its Id, a standard one by its name
OBJECT_SOQL = f"SELECT DurableId, QualifiedApiName FROM EntityDefinition WHERE QualifiedApiName = '{SUBMISSION}'"
NOTIFIES = re.compile(r"mail|notif|chatter|sms|messag", re.I)
QUIET = {"component", "submit", "quickAction"}  # kinds of action that send nothing by themselves
MORE = ("apexPluginCalls", "assignments", "collectionProcessors", "customErrors", "loops", "orchestratedStages", "recordCreates", "recordDeletes", "recordLookups", "recordRollbacks",
        "recordUpdates", "screens", "steps", "subflows", "transforms", "waits")  # what a staff notice of this skill never has


def definition_soql(version: str) -> str:
    """One version's definition. A Tooling read, and Salesforce gives a definition for one Id at a time."""
    return f"SELECT Id, Metadata FROM Flow WHERE Id = '{version}'"


# ---------------------------------------------------------------- the reads, and whether each is an answer
def listed(data) -> tuple[list[dict] | None, str]:
    """The list of flows, or what is wrong with it."""
    rows, why = orgread.whole(data, FLOWS_SOQL, ("ApiName", "IsActive", "LatestVersionId"))
    if rows and any(r["IsActive"] is True and not r.get("ActiveVersionId") for r in rows):
        return None, "a flow that is on has no ActiveVersionId"
    return rows, why


def object_id(data) -> str | None:
    rows, _ = orgread.whole(data, OBJECT_SOQL, ("DurableId", "QualifiedApiName"))
    return next((str(r["DurableId"])[:15] for r in rows or [] if r["QualifiedApiName"] == SUBMISSION and str(r["DurableId"]).startswith("01I") and "." not in str(r["DurableId"])), None)


def version(row: dict) -> str:
    """The version whose definition counts: the one that is on, though a newer one may wait; else the latest."""
    return str(row.get("ActiveVersionId") or row["LatestVersionId"])


def candidates(rows: list[dict], submission: str | None) -> list[dict]:
    """The flows that may start on a Form Submission: all but those the view says start on another object."""
    def another(row) -> bool:
        on = str(row.get("TriggerObjectOrEventId") or "")
        if on.startswith("01I"):
            return bool(submission) and on[:15] != submission
        return bool(re.fullmatch(r"[A-Za-z]\w*", on)) and on != SUBMISSION
    return [r for r in rows if not another(r)]


def many(rows) -> bool:
    """Whether to ask which object the view's Ids are of before any definition is read: a definition says it too, so for a few flows that read is saved."""
    return sum(str(r.get("TriggerObjectOrEventId") or "").startswith("01I") for r in rows) > 3


def definition(value) -> dict | None:
    """A flow's Metadata when it is whole, else None."""
    start = value.get("start") if isinstance(value, dict) else None
    good = isinstance(start, dict) and isinstance(start.get("object"), str) and isinstance(value.get("actionCalls"), list)
    return value if good and all(isinstance(value.get(k), (list, type(None))) for k in MORE) else None


def defined(answer, wanted: str) -> tuple[dict | None, str]:
    """(the definition in what the org gave for this one version, "") or (None, what is wrong): the Id that came back is the one asked for, so a draft's, or another
    flow's, is never taken for it."""
    rows, why = orgread.whole(answer, definition_soql(wanted), ("Id", "Metadata"))
    if why or len(rows) != 1:
        return None, why or "it holds no definition of that flow"
    found = rows[0]["Metadata"]
    try:
        found = definition(json.loads(found) if isinstance(found, str) else found)
    except ValueError:
        found = None
    return found, "" if found else "it holds no definition of that flow"


def inventory(flows, submission) -> tuple[list[dict], list[str]]:
    """(the org's flows, each with its "Metadata" where that was read, the reads still owed, each as a sentence): from rows as a connector or the CLI returns them, each
    candidate with the answer to the read of its definition, as it came, under "Definition"."""
    ask = "a data query"
    if flows is None:
        return [], [f"The org's own flows that run after a record is saved ({ask}): {FLOWS_SOQL}"]
    rows, why = listed(flows)
    if rows is None:
        return [], [f"The org's own flows that run after a record is saved, again, since what is there is no whole answer ({why}; {ask}): {FLOWS_SOQL}"]
    if submission is not None and (why := orgread.whole(submission, OBJECT_SOQL, ("DurableId", "QualifiedApiName"))[1]):
        return rows, [f"Which object those flows start on, again, since what is there is no whole answer ({why}; {ask}): {OBJECT_SOQL}"]
    read = {r["ApiName"]: defined(r["Definition"], version(r)) if r.get("Definition") is not None else (None, "") for r in rows}
    rows = [{**{k: v for k, v in r.items() if k not in ("Definition", "Metadata")}, **({"Metadata": read[r["ApiName"]][0]} if read[r["ApiName"]][0] else {})} for r in rows]
    on = object_id(submission)
    if not on and many(r for r in rows if not r.get("Metadata")):
        return rows, [f"Which object those flows start on ({ask}): {OBJECT_SOQL}"]
    return rows, [f"The definition of the flow {r['ApiName']} (a Tooling query; its whole answer goes on that flow's row, as \"Definition\"" +
                  (f"; what is there is no such answer: {read[r['ApiName']][1]}" if read[r["ApiName"]][1] else "") + f"): {definition_soql(version(r))}"
                  for r in candidates(rows, on) if not r.get("Metadata")]


def makes_contacts(rows: list[dict], form: str | None = None, form_id: str | None = None) -> tuple[str, bool] | None:
    """(a flow of the org's own that is on, starts on a submission of this form, and makes a Contact or puts one on the submission, whether it puts it there); None where no definition that was read shows one.
    The one that puts it there comes first."""
    out = []
    for r in rows:
        found = definition((r.get("Definition") or r).get("Metadata")) if r.get("IsActive") is True else None
        if found and found["start"]["object"] == SUBMISSION:
            records, names, _ = starts_on(found["start"])
            if form and (records or names) and form not in names and str(form_id or "-")[:15] not in {x[:15] for x in records}:
                continue  # it starts for another form
            sets = [str(a.get("field")) for kind in ("recordCreates", "recordUpdates") for x in found.get(kind) or [] for a in x.get("inputAssignments") or []]
            links = any(f.removeprefix(N) == "Contact_1__c" for f in sets)
            if links or any(x.get("object") == "Contact" for x in found.get("recordCreates") or []):
                out.append((" ".join(str(found.get("label") or r["ApiName"]).replace("_", " ").replace('"', "'").split()), links))
    return max(out, key=lambda x: x[1], default=None)


# ---------------------------------------------------------------- the one flow this skill makes
def soql_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def staff_flow_xml(form: str, template: str, to: list, form_id: str | None = None, mark: str = "") -> str:
    """A record-triggered flow on Form Submission: after a submission is received (Status becomes Submitted with a Submission
    Date, not a child row) for this Form Template, it renders the template with the package's Render Email Template action and
    sends it to the staff addresses. It runs after the respondent's save is committed, so a failed email never fails a submit.
    With the Form Template's Id the form is found by its record alone, so renaming it stops nothing (issue 714) and another form that takes
    its old name sends nothing here (issue 716). In another org the form has another Id, so the flow is made again for that org. Fifteen
    characters are compared, the part both spellings of an Id share. Without the Id, the name is all there is: for a preview, and never deployed (not_yet)."""
    label = f"Form Submission (After Save --> Notify Staff, {form[:33 - len(mark)] if mark else form}{mark})"[:80]
    addresses = ", ".join(to)
    this_form = (f"LEFT({{!$Record.FlowToolKit__Form_Template__c}}, 15) = '{form_id[:15]}'" if form_id else
                 f"{{!$Record.FlowToolKit__Form_Template__r.Name}} = '{soql_text(form)}'")
    entry = ("AND(\n    ISPICKVAL({!$Record.FlowToolKit__Status__c}, 'Submitted'),\n"
             "    NOT(ISBLANK({!$Record.FlowToolKit__Submission_Date__c})),\n"
             "    ISBLANK({!$Record.FlowToolKit__Parent_Form_Submission__c}),\n"
             f"    {this_form}\n)")
    desc = (f"Emails staff ({addresses}) when a {form} submission is received, using the {template} email template rendered "
            "against the submission. Runs after the save is committed, so the respondent's submit never waits on or fails with the "
            "email. A failed render or send is logged on the submission's Conversion Log. To change who is told, edit the "
            "addresses in Send Staff Notification."
            + (f" The form is found by its record ({form_id}), so it can be renamed. For another org, make this flow again: the form's record differs there."
               if form_id else ""))
    e = xml_escape
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
    <actionCalls>
        <description>Merges the submission's fields into the {e(template)} template. It needs no recipient, so the template merges only Form Submission fields.</description>
        <name>Render_Email_Template</name>
        <label>Render Email Template</label>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <actionName>FlowToolKit__Flow_RenderEmailTemplate_Invocable</actionName>
        <actionType>apex</actionType>
        <connector>
            <targetReference>Switch_Render</targetReference>
        </connector>
        <faultConnector>
            <targetReference>Fault_Render_Email_Template</targetReference>
        </faultConnector>
        <flowTransactionModel>CurrentTransaction</flowTransactionModel>
        <inputParameters>
            <name>emailTemplate</name>
            <value>
                <stringValue>{e(template)}</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>relatedRecordId</name>
            <value>
                <elementReference>$Record.Id</elementReference>
            </value>
        </inputParameters>
        <nameSegment>FlowToolKit__Flow_RenderEmailTemplate_Invocable</nameSegment>
        <offset>0</offset>
        <storeOutputAutomatically>true</storeOutputAutomatically>
    </actionCalls>
    <actionCalls>
        <description>Sends the rendered subject and body to the staff addresses from the org's Default Workflow User.</description>
        <name>Send_Staff_Notification</name>
        <label>Send Staff Notification</label>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <actionName>emailSimple</actionName>
        <actionType>emailSimple</actionType>
        <faultConnector>
            <targetReference>Fault_Send_Staff_Notification</targetReference>
        </faultConnector>
        <flowTransactionModel>CurrentTransaction</flowTransactionModel>
        <inputParameters>
            <name>emailAddresses</name>
            <value>
                <stringValue>{e(addresses)}</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>senderType</name>
            <value>
                <stringValue>DefaultWorkflowUser</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>emailSubject</name>
            <value>
                <elementReference>Render_Email_Template.renderedSubject</elementReference>
            </value>
        </inputParameters>
        <inputParameters>
            <name>emailBody</name>
            <value>
                <elementReference>Render_Email_Template.renderedHtmlBody</elementReference>
            </value>
        </inputParameters>
        <inputParameters>
            <name>sendRichBody</name>
            <value>
                <booleanValue>true</booleanValue>
            </value>
        </inputParameters>
        <nameSegment>emailSimple</nameSegment>
        <offset>0</offset>
    </actionCalls>
    <actionCalls>
        <description>Logs why the template could not be rendered on the submission's Conversion Log. Log Only: the submission is not changed.</description>
        <name>Fault_Render_Email_Template</name>
        <label>Log Error</label>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <actionName>FlowToolKit__FormSubmission_LogEvent_Invocable</actionName>
        <actionType>apex</actionType>
        <flowTransactionModel>CurrentTransaction</flowTransactionModel>
        <inputParameters>
            <name>record</name>
            <value>
                <elementReference>$Record</elementReference>
            </value>
        </inputParameters>
        <inputParameters>
            <name>logOnly</name>
            <value>
                <booleanValue>true</booleanValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>status</name>
            <value>
                <stringValue>Error</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>conversionStatus</name>
            <value>
                <stringValue>Error</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>flowLabel</name>
            <value>
                <stringValue>{e(label)}</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>message</name>
            <value>
                <stringValue>Staff notification not sent: the email template could not be rendered. {{!Render_Email_Template.errorMessage}}</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>faultMessage</name>
            <value>
                <elementReference>$Flow.FaultMessage</elementReference>
            </value>
        </inputParameters>
        <nameSegment>FlowToolKit__FormSubmission_LogEvent_Invocable</nameSegment>
        <offset>0</offset>
    </actionCalls>
    <actionCalls>
        <description>Logs why the email could not be sent on the submission's Conversion Log. Log Only: the submission is not changed.</description>
        <name>Fault_Send_Staff_Notification</name>
        <label>Log Error</label>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <actionName>FlowToolKit__FormSubmission_LogEvent_Invocable</actionName>
        <actionType>apex</actionType>
        <flowTransactionModel>CurrentTransaction</flowTransactionModel>
        <inputParameters>
            <name>record</name>
            <value>
                <elementReference>$Record</elementReference>
            </value>
        </inputParameters>
        <inputParameters>
            <name>logOnly</name>
            <value>
                <booleanValue>true</booleanValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>status</name>
            <value>
                <stringValue>Error</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>conversionStatus</name>
            <value>
                <stringValue>Error</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>flowLabel</name>
            <value>
                <stringValue>{e(label)}</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>message</name>
            <value>
                <stringValue>Staff notification not sent</stringValue>
            </value>
        </inputParameters>
        <inputParameters>
            <name>faultMessage</name>
            <value>
                <elementReference>$Flow.FaultMessage</elementReference>
            </value>
        </inputParameters>
        <nameSegment>FlowToolKit__FormSubmission_LogEvent_Invocable</nameSegment>
        <offset>0</offset>
    </actionCalls>
    <apiVersion>62.0</apiVersion>
    <decisions>
        <description>The render action reports a failure on Has Error instead of stopping the flow, so it is checked here.</description>
        <name>Switch_Render</name>
        <label>Switch</label>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <defaultConnector>
            <targetReference>Send_Staff_Notification</targetReference>
        </defaultConnector>
        <defaultConnectorLabel>Rendered</defaultConnectorLabel>
        <rules>
            <name>Render_Failed</name>
            <conditionLogic>and</conditionLogic>
            <conditions>
                <leftValueReference>Render_Email_Template.hasError</leftValueReference>
                <operator>EqualTo</operator>
                <rightValue>
                    <booleanValue>true</booleanValue>
                </rightValue>
            </conditions>
            <connector>
                <targetReference>Fault_Render_Email_Template</targetReference>
            </connector>
            <label>Render failed</label>
        </rules>
    </decisions>
    <description>{e(desc)}</description>
    <environments>Default</environments>
    <interviewLabel>{e(label)} {{!$Flow.CurrentDateTime}}</interviewLabel>
    <label>{e(label)}</label>
    <processMetadataValues>
        <name>BuilderType</name>
        <value>
            <stringValue>LightningFlowBuilder</stringValue>
        </value>
    </processMetadataValues>
    <processMetadataValues>
        <name>CanvasMode</name>
        <value>
            <stringValue>AUTO_LAYOUT_CANVAS</stringValue>
        </value>
    </processMetadataValues>
    <processType>AutoLaunchedFlow</processType>
    <start>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <doesRequireRecordChangedToMeetCriteria>true</doesRequireRecordChangedToMeetCriteria>
        <filterFormula>{e(entry)}</filterFormula>
        <object>FlowToolKit__Form_Submission__c</object>
        <recordTriggerType>CreateAndUpdate</recordTriggerType>
        <scheduledPaths>
            <connector>
                <targetReference>Render_Email_Template</targetReference>
            </connector>
            <pathType>AsyncAfterCommit</pathType>
        </scheduledPaths>
        <triggerType>RecordAfterSave</triggerType>
    </start>
    <status>Active</status>
</Flow>
"""


ANY = {"emailTemplate": re.compile(r"[^{}]+").fullmatch, "emailAddresses": addresses.all_valid, "flowLabel": re.compile(r"[^{}]+").fullmatch}  # what differs from one of ours to the next, and how it is always given
UNSEEN = {"label", "description", "interviewLabel", "defaultConnectorLabel", "locationX", "locationY", "nameSegment", "versionSegment", "versionString", "offset", "status", "apiVersion",
          "environments", "processMetadataValues"}  # words, places on the canvas and versions: they change nothing it does


def shape(node):
    """A definition with only what it does, and the few values that differ from one of ours to the next as one mark: the same shape is the same flow. Every step, every way
    from one to the next and every value stays in it, each as often as it is there."""
    if isinstance(node, list):
        return sorted((shape(x) for x in node), key=lambda x: json.dumps(x, sort_keys=True))
    if not isinstance(node, dict):
        return node
    kept = {k: shape(v) for k, v in node.items() if k not in UNSEEN}
    kept = {k: v for k, v in kept.items() if v not in (None, False, "", [], {})}  # the org gives every name it knows, most of them empty
    if node.get("name") in ANY and set(kept.get("value") or ()) == {"stringValue"} and ANY[node["name"]](str(kept["value"]["stringValue"]).strip()):
        kept["value"] = "any"
    return kept


def without_form(found: dict) -> dict:
    return shape({**found, "start": {k: v for k, v in found["start"].items() if k != "filterFormula"}})


@functools.lru_cache(maxsize=1)
def ours() -> dict:
    """What every staff notice of this skill is but for the form it is for. The steps have been the same since the first release that made one."""
    return without_form(flowjson.metadata(staff_flow_xml("Form", "Template", ["staff@example.org"], "a0F" + "0" * 12)))


# ---------------------------------------------------------------- what one definition says
RECORD = rf"\{{!\$Record\.(?:{N})?Form_Template__c\}}"
NAMED = rf"\{{!\$Record\.(?:{N})?Form_Template__r\.Name\}}"
FIELD = rf"\{{!\$Record\.(?:{N})?%s\}}"
AN_ID = r"(?P<q>['\"])(?P<id>[A-Za-z0-9]{15}(?:[A-Za-z0-9]{3})?)(?P=q)"
A_NAME = r"(?P<q>['\"])(?P<name>(?:[^'\"\\]|\\.|(?!(?P=q))['\"])*)(?P=q)"
OF_RECORD = [re.compile(p, re.I) for p in (rf"{RECORD}={{1,2}}{AN_ID}", rf"LEFT\({RECORD},15\)={{1,2}}{AN_ID}", rf"CASESAFEID\({RECORD}\)={{1,2}}{AN_ID}", rf"{AN_ID}={{1,2}}{RECORD}")]
OF_NAME = [re.compile(p, re.I) for p in (rf"{NAMED}={{1,2}}{A_NAME}", rf"{A_NAME}={{1,2}}{NAMED}")]
EVERY_NOTICE = [re.compile(p, re.I) for p in (rf"ISPICKVAL\({FIELD % 'Status__c'},['\"]Submitted['\"]\)", rf"NOT\(ISBLANK\({FIELD % 'Submission_Date__c'}\)\)",
                                              rf"ISBLANK\({FIELD % 'Parent_Form_Submission__c'}\)")]


def squeezed(text: str) -> str | None:
    """A formula with no space or comment outside its quotes; None when a quote or a comment is left open."""
    out = re.sub(r"""('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")|/\*.*?\*/|\s+""", lambda m: m[1] or "", text, flags=re.S)
    left = re.sub(r"""'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*\"""", "", out)
    return None if re.search(r"""['"]|/\*""", left) else out


def split_at(text: str, mark: str) -> list[str] | None:
    """A squeezed formula at each `mark` that is in no bracket and no quote; None when its brackets do not close."""
    parts, last, depth = [], 0, 0
    for m in re.finditer(r"""'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|[()]|""" + re.escape(mark), text, re.S):
        if m[0] == "(":
            depth += 1
        elif m[0] == ")":
            depth -= 1
            if depth < 0:
                return None
        elif m[0] == mark and not depth:
            parts.append(text[last:m.start()])
            last = m.end()
    return None if depth else [*parts, text[last:]]


def pieces(text: str | None) -> list[str]:
    """The parts of a squeezed formula that all have to be true. What cannot be taken apart for certain is one part, which is none of the known ones."""
    if not text:
        return [""]
    either, both = split_at(text, "||"), split_at(text, "&&")
    if either is None or len(either) > 1:
        return [text]
    if len(both) > 1:
        return [x for part in both for x in pieces(part)]
    wrapped = re.fullmatch(r"(AND)?\((.*)\)", text, re.S | re.I)
    inside = split_at(wrapped[2], ",") if wrapped else None
    if inside and (wrapped[1] or len(inside) == 1):
        return [x for part in inside for x in pieces(part)]
    return [text]


def starts_on(start: dict) -> tuple[set, set, bool]:
    """(the records its start asks for, the form names, whether there is anything else in it). Only a positive equality counts for a form."""
    records, names, more = set(), set(), False
    if str(start.get("filterFormula") or "").strip():
        for part in pieces(squeezed(str(start["filterFormula"]))):
            record, name = (next((m for p in ways if (m := p.fullmatch(part))), None) for ways in (OF_RECORD, OF_NAME))
            if record:
                records.add(record["id"])
            elif name:
                names.add(re.sub(r"\\(.)", r"\1", name["name"]))
            elif not any(p.fullmatch(part) for p in EVERY_NOTICE):
                more = True
    filters = start.get("filters") or []
    logic = str(start.get("filterLogic") or "and").strip().casefold()
    if filters and logic != "and" and re.sub(r"\s+", " ", logic) != " and ".join(str(n) for n in range(1, len(filters) + 1)):
        return records, names, True  # mixed: no part of it holds by itself
    for f in filters:
        given = f.get("value") if isinstance(f.get("value"), dict) else {}
        field, how, text = str(f.get("field") or "").removeprefix(N), f.get("operator"), given.get("stringValue")
        if how == "EqualTo" and field == "Form_Template__c" and re.fullmatch(r"\w{15}(?:\w{3})?", str(text or "")):
            records.add(text)
        elif how == "EqualTo" and field == "Form_Template__r.Name" and text:
            names.add(text)
        elif not (how == "EqualTo" and field == "Status__c" and text == "Submitted" or how == "IsNull" and (field, given.get("booleanValue")) in
                  (("Submission_Date__c", False), ("Parent_Form_Submission__c", True))):
            more = True
    return records, names, more


def says(found: dict, form: str, form_id: str | None) -> tuple[str, str]:
    """(one of mine, by name, other, none, unsure; for unsure what there is to look at)."""
    start = found["start"]
    if start["object"] not in (SUBMISSION, SUBMISSION.removeprefix(N)):
        return "other", ""
    records, names, more = starts_on(start)
    key = str(form_id or "")[:15]
    if any(r[:15] != key for r in records) or any(n.casefold() != form.casefold() for n in names):
        return "other", ""  # all of it has to be true, and this part never is for this form
    actions = [a if isinstance(a, dict) else {} for a in found["actionCalls"]]
    kinds = [(str(a.get("actionType")), str(a.get("actionName"))) for a in actions]
    calls = [str(s.get("flowName")) if isinstance(s, dict) else "" for s in found.get("subflows") or []]
    tells = any(NOTIFIES.search(kind + " " + name) for kind, name in kinds) or any(NOTIFIES.search(c) for c in calls)
    hidden = [name for kind, name in kinds if kind not in QUIET and not name.startswith(N) and not NOTIFIES.search(kind + " " + name)] + [c for c in calls if not c.startswith(N)]
    hidden += ["an Apex step"] if found.get("apexPluginCalls") else []
    if not tells and not hidden:
        return "none", ""
    asked = pieces(squeezed(str(start.get("filterFormula") or "")))
    notice = without_form(found) == ours() and all(any(p.fullmatch(part) for part in asked) for p in EVERY_NOTICE)
    if notice and not more and records and not names:
        return "mine", ""
    if notice and not more and names and not records:
        return "by name", ""
    what = "it sends email or notices" if tells else f"it runs {', '.join(dict.fromkeys(hidden))}, and what that sends is not in it"
    when = "it is not, step for step, a staff notice as I make one" if (records or names) and not more else "its start conditions do not say which form it is for" if not records and not names \
        else "its start conditions ask for more than the form"
    return "unsure", f"{what}, and {when}"


# ---------------------------------------------------------------- the one decision
def sends(form: str, form_id: str | None, rows, submission: str | None) -> list[str]:
    """The email templates the org's own flows for this very record send, those that are on first. `rows`: inventory's."""
    out = []
    for r in candidates(list(rows), submission):
        found = definition(r.get("Metadata"))
        if found and says(found, form, form_id)[0] == "mine":
            out += [(not r.get("ActiveVersionId"), t) for t in templates_in(found)]
    return list(dict.fromkeys(t for _, t in sorted(out)))


def mentions(node, name: str, record: str) -> bool:
    """Whether a flow has this template's name or its Id anywhere in it: in an action, a constant, a formula or a record it looks up."""
    if isinstance(node, (list, dict)):
        return any(mentions(x, name, record) for x in (node.values() if isinstance(node, dict) else node))
    return isinstance(node, str) and bool(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", node, re.I) or re.search(rf"(?<!\w){re.escape(record[:15])}(?:\w{{3}})?(?!\w)", node))


def templates_in(node) -> list[str]:
    if isinstance(node, list):
        return [t for x in node for t in templates_in(x)]
    if not isinstance(node, dict):
        return []
    value = node.get("value")
    own = [value["stringValue"]] if node.get("name") == "emailTemplate" and isinstance(value, dict) and value.get("stringValue") else []
    return [*own, *(t for x in node.values() for t in templates_in(x))]


def own_name(form: str, form_id: str | None) -> str:
    """The name a new one gets: of the form's record, the same for both spellings of its Id and in any capitals; of the form's name where it has no record yet."""
    if form_id:
        return f"{STAFF_FLOW}_{recordid.to_18(form_id)[3:]}"
    return f"{STAFF_FLOW}_{re.sub(r'[^A-Za-z0-9]+', '_', form).strip('_') or 'Form'}"[:80].rstrip("_")


def decide(form: str, form_id: str | None, rows=(), submission: str | None = None, before=(), looked=()) -> dict:
    """{"name", "state": new, off or on, "older": the others that are on and send for it, "unsure": [{"name", "why"}]}.

    A deploy by a name the org has replaces that flow, and by any other name adds one: so the name of the form's own is taken where there is one, on before
    off. `rows`: inventory's. `before`: the flows the last build in this folder wrote. `looked`: the flows a person looked at and said are no notice of this form."""
    own, said = own_name(form, form_id), {}
    for r in candidates(list(rows), submission):
        found = definition(r.get("Metadata"))
        said[r["ApiName"]] = (bool(r.get("ActiveVersionId")), *(says(found, form, form_id) if found else ("unsure", "its definition was not read")))
    mine = sorted((n for n, (_, what, _) in said.items() if what == "mine"), key=lambda n: (not said[n][0], n != own, n))
    taken = {str(r["ApiName"]).casefold() for r in rows}
    if mine:
        name = mine[0]
    else:
        written = [f["name"] for f in before if isinstance(f, dict) and f.get("name") and form_id and str(f.get("form_id") or "")[:15] == form_id[:15] and f["name"].casefold() not in taken]
        name, n = written[0] if written else own, 1
        while name.casefold() in taken:  # another flow has it: never replaced
            n += 1
            name = f"{own[:77]}_{n}"
    older = [n for n, (on, what, _) in said.items() if on and what in ("mine", "by name") and n != name]
    unsure = [{"name": n, "why": why} for n, (on, what, why) in said.items() if on and what == "unsure" and n not in looked]
    return {"name": name, "state": "new" if not mine else "on" if said[name][0] else "off", **({"older": older} if older else {}), **({"unsure": unsure} if unsure else {})}


# ---------------------------------------------------------------- what is said of it, in the question, with the file and with the result
def cannot_tell(form: str, unsure: list[dict]) -> str:
    return (f"I could not tell whether a staff notice already exists for the form {form}, so I give no flow for it. Here is what to look at in Setup, Flows: "
            + "; ".join(f"{u['name']} is on: {u['why']}" for u in unsure) + ". If it emails staff about this form, keep it or turn it off. If it does not, tell me so and I write the flow's file for you.")


def there_is(flow: dict) -> str:
    """What the org has now, one of three."""
    name = flow["name"]
    return {"on": f"Your org has this form's staff notice flow already, {name}, and it is on: it sends as it was until the file is deployed, which replaces it" + ("." if flow.get("older") else ", so there is still one."),
            "off": f"Your org has this form's staff notice flow already, {name}, and it is off: no staff notice goes out until the file is deployed, which replaces it and is on.",
            "new": f"I found no staff notice flow in your org that goes by this form's record: the file adds one, {name}." +
                   ("" if flow.get("older") else " No staff notice goes out until it is deployed.")}[flow.get("state") or "new"]


def beside_it(flow: dict) -> str:
    """What a person knows before the yes of another flow that is on; what to do about it comes with the file."""
    named = lambda names: " and ".join(names)  # noqa: E731
    if flow.get("unsure"):
        return f"I could not tell whether a staff notice already exists for the form {flow['form']}: {named(u['name'] for u in flow['unsure'])} is on. So no staff notice flow is made."
    return f"Another staff notice for this form is on already, {named(flow['older'])}, and it stays on." if flow.get("older") else ""


NOT_SENDING, SENDING, NEW_ONE = "The staff notice does not send yet", "The staff notice in your org sends as it was", "The new staff notice does not send yet"


def sends_now(flow: dict, file: str) -> str:
    """The one plain line on a flow that is still a file, true for what the org has."""
    to, state = ", ".join(flow["to"]), flow.get("state") or "new"
    if state == "on":
        return f"{SENDING}: {flow['name']} is on, and the new one goes to {to} once {file} is deployed, which replaces it."
    if state == "off":
        return f"{NOT_SENDING}: {flow['name']} is off, and nothing goes to {to} until {file} is deployed, which replaces it."
    if flow.get("older"):
        return f"{NEW_ONE}: nothing of it goes to {to} until {file} is deployed. {' and '.join(flow['older'])} is on and sends for this form now."
    return f"{NOT_SENDING}: nothing goes to {to} until {file} is deployed."
