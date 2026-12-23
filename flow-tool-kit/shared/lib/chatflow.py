#!/usr/bin/env python3
"""A flow from claude.ai chat, through the person's Salesforce connector: saved as a draft, and a saved version turned on, each after a
question of its own (issue 332). From a skill's folder:

    python3 ../../shared/lib/chatflow.py save <Flow_Api_Name.flow-meta.xml> [--rows reads.json] [--connector "<name>"] --out save.json
    python3 ../../shared/lib/chatflow.py on <Flow_Api_Name> [--version <n>] [--rows reads.json] [--connector "<name>"] --out on.json

Each prints the reads it needs first (save what came back by key, run again with --rows), then the question to ask, word for word,
alone in its message. It writes the requests build-template's chatbuild.py gives out after the yes (yes, next, sent, then reads and
check), the first of them reading again what the question rested on: anything else there by then is a stop.

save    while the org connector standard marks its route `not yet`: the draft as a file, with the command that deploys it, and no question (issue
        712: a yes was asked for a save no connector can make). Once the route is on:
        the checked flow file (new-mapping-flow's, or build-flow-section's flowsection.py check) as its Metadata (flowjson.py), sent whole to
        Flow Builder's own save, POST /services/data/v68.0/flowbuilder/flow/actions/save: {"flow": {"fullName", "metadata"}, "saveType"}.
        A name the org does not have is saveAsNewDefinition, an org's own flow saveAsNewVersion (by its stored name, with its prefix):
        never any other saveType, since the save writes over the latest version when it does not know the one it is given. The draft
        is always in user mode (runInMode UserMode, the only place the save takes it): a file that says system mode is not from chat, and
        one that says DefaultMode or nothing is saved in user mode, and the question says so. Its status is always Draft: the save
        never turns a flow on. Read back by its version's Id (Tooling: Status, RunInMode, ProcessType and Metadata) and compared, the
        whole definition, with what was sent (chatbuild.kept_as_sent).
on      one version of the org's own flow (the latest unless --version), when it is a valid draft (or a version that was on before) that
        runs in user mode: the flow's whole definition (Tooling FlowDefinition: activeVersionNumber, description, masterLabel, urls) read
        before the question and again after the yes, sent back whole with that version's number, PATCH
        /tooling/sobjects/FlowDefinition/<Id>. Read back: FlowDefinitionView's ActiveVersionId and IsActive.

The confirmed requests and answers are in new-mapping-flow's references/flow-save-api.md. A route the org connector standard marks
`not yet` writes nothing. Never system mode, never a package's flow, and nothing is deleted. Nothing here reaches an org.
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import pathlib
import sys
import urllib.parse
import uuid
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
# This file is <plugin>/shared/lib/chatflow.py: any name inside <plugin>/skills/ stands for a skill of this plugin
SKILL_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "skills", "a-skill")
sys.path.insert(0, HERE)
import chatchange as cc  # noqa: E402
import flowjson  # noqa: E402

SAVE, ON = "A flow, saved as a draft", "Turning a flow on"
NOT_YET = {SAVE: "saving a flow", ON: "turning a flow on"}
SAVE_PATH = "/services/data/v68.0/flowbuilder/flow/actions/save"  # 404 on API 67.0: the save is there from 68.0
VALIDATE_PATH = "/services/data/v68.0/flowbuilder/flow/actions/validate"  # saves nothing: {"flow": {"fullName", "metadata"}}


def draft_file(source: str, out: str) -> tuple[str, dict]:
    """(the path, the Metadata) of the flow file handed over after a server error: the source file with its own status Draft and runInMode
    UserMode, the two things the save changed (critic round 1 on 2.2.72: the file handed over was the source, Active or DefaultMode as it
    came, while the question promised a draft in user mode). Written beside the requests file, under handover/<requests file's name>-<a new
    random id>/, with the source's name, so a deploy makes the flow the question described; its Metadata is what the validate sends, so the
    file checked is the file handed over. Every save request gets a folder of its own, made new and never reused (critic rounds 1 on 2.2.73
    and 2.2.74): another draft of the same flow, even into the same --out, never replaces the file an earlier request hands over, and the
    source itself is never the file written."""
    ET.register_namespace("", flowjson.NS.strip("{}"))
    tree = ET.parse(source)
    root = tree.getroot()
    for tag, value in (("runInMode", USER_MODE), ("status", "Draft")):
        found = root.find(flowjson.NS + tag)
        if found is None:  # placed where Salesforce writes it, in name order among the flow's own elements
            found = ET.Element(flowjson.NS + tag)
            later = next((i for i, child in enumerate(root) if str(child.tag).removeprefix(flowjson.NS) > tag), len(root))
            root.insert(later, found)
            found.tail, found.text = "\n    ", None
        found.text = value
    requests = pathlib.Path(out).resolve()
    (requests.parent / "handover").mkdir(parents=True, exist_ok=True)
    while True:
        folder = requests.parent / "handover" / f"{requests.name}-{uuid.uuid4().hex[:12]}"
        try:
            folder.mkdir()  # exist_ok False: a folder that is there already is never written into
            break
        except FileExistsError:
            continue
    path = folder / os.path.basename(source)
    tree.write(path, encoding="UTF-8", xml_declaration=True)
    return str(path), flowjson.metadata(path.read_text(encoding="utf-8"))


TO_DEPLOY = ("- With the Salesforce CLI (Claude Code, or whoever deploys to your org): put it in force-app/main/default/flows/ of a Salesforce project "
             "and run sf project deploy start --source-dir force-app/main/default/flows/{base} --target-org <your org>. It arrives as a draft; "
             "turn it on in Flow Builder.\n"
             "- Without the CLI: Setup has no import for a flow file, so build it in Setup, Flows, New Flow, following the file, then save and turn it on.")


def hand_over(file: str, name: str, full: str, sent: dict, org_words: str, tried: bool = True) -> dict:
    """The flow as a file, with the command that deploys it. No connector creates flows (issue 633: every create answered 500, and a second round did
    the same after a yes, issue 712), so with the save's route off this is all `save` does (`tried` false): no question, and nothing sent to the
    org. After a save that did answer a server error it is what chat says, and the save is never sent again. `validate` saves nothing: it says
    whether Salesforce finds errors in the file. `file` is draft_file's, and `sent` its Metadata: the file validated is the file handed over."""
    base = os.path.basename(file)
    lead = (f"The connector cannot create flows yet: Salesforce answered the save of {name} with a server error, and the read shows nothing was "
            f"saved in {org_words}. I did not send it again, and nothing else was changed. " if tried else
            f"The flow {name} goes into {org_words} as a file, because no chat can create a flow there. Nothing in the org was changed. ")
    return {"file": file,
            "validate": {"method": "POST", "path": VALIDATE_PATH, "body": {"flow": {"fullName": full, "metadata": sent}}},
            "words": f"{lead}Here is the flow as a file, {base}, ready to go in:\n" + TO_DEPLOY.format(base=base),
            "next": ("send `validate` once, as printed (it saves nothing), and say what it answered in one line: isSuccess true with no errors is \"Salesforce "
                     "checked the flow and found no errors\"; otherwise each error's message. Then say `tell_them` word for word and attach `file`. "
                     + ("Never send the save again, by this or any other route" if tried else
                        "Ask nothing: there is no save to say yes to, and no other route saves it either. With no connector, skip `validate` and say the flow was not checked by Salesforce"))}


NEW, NEW_VERSION = "saveAsNewDefinition", "saveAsNewVersion"
USER_MODE, SYSTEM = "UserMode", ("SystemModeWithSharing", "SystemModeWithoutSharing")
KINDS = {"Flow": "a screen flow", "AutoLaunchedFlow": "an autolaunched flow"}
CHANGES = {"Create": "created", "Update": "updated", "CreateAndUpdate": "created or updated", "Delete": "deleted"}
SAVE_PLAN = ("The connector then shows its own plan and asks you to approve it: approve it only when its plan is this one flow, {name}, saved in {org} "
             "and nothing more. Anything else in it is a stop: say what it shows, approve nothing, and ask again.")


def when_it_runs(kind: str, trigger: str | None, obj: str | None, change: str | None, lead: str = "Once it is on, it") -> str:
    """When the flow runs, once it is on, in plain words. `lead`: how the sentence starts."""
    if trigger in ("RecordAfterSave", "RecordBeforeSave", "RecordBeforeDelete"):
        return f"{lead} runs by itself every time a {obj} record is {CHANGES.get(change or '', 'saved')}."
    if trigger == "PlatformEvent":
        return f"{lead} runs by itself every time a {obj} event is published (a Flow Tool Kit form's conversion runs this way)."
    if trigger == "Scheduled":
        return f"{lead} runs by itself on a schedule."
    if kind == "Flow":
        return f"It is a screen flow. {lead} runs when someone opens it (a form's page section, a page or a button)."
    return f"{lead} runs only when something calls it (another flow, a form or an action)."


def stored_name(row: dict) -> str:
    return f"{row['NamespacePrefix']}__{row['ApiName']}" if row.get("NamespacePrefix") else row["ApiName"]


DEFINITION_VIEW = ("SELECT DurableId, ApiName, NamespacePrefix, Label, Description, ProcessType, TriggerType, TriggerObjectOrEventLabel, RecordTriggerType, "
                   "ManageableState, IsActive, ActiveVersionId, LatestVersionId FROM FlowDefinitionView WHERE ApiName = {name}")


def the_flow(org, name: str) -> dict | None:
    """The org's own flow of this name, or None when there is none. A package's, or two by one name, is a stop."""
    rows = cc.named(org.rest(DEFINITION_VIEW.format(name=cc.quoted([name.rpartition("__")[2]]))), name, org.namespace)
    if len(rows) > 1:
        raise ValueError(f"more than one flow is named {name} in the org: name it by its API name, with its prefix")
    if rows and rows[0].get("ManageableState") not in (None, "unmanaged"):
        raise ValueError(f"Not from chat: {name} is a package's flow, which is never changed from chat. Clone it in Flow Builder and name the clone")
    return rows[0] if rows else None


def sound(name: str, metadata: dict) -> tuple[str, str]:
    """(the label, what it does) of a flow chat may hand over or save: never one in system mode, and always one that says what it does."""
    mode, label, about = metadata.get("runInMode"), str(metadata.get("label") or "").strip(), str(metadata.get("description") or "").strip()
    if mode in SYSTEM or mode not in (None, "", "DefaultMode", USER_MODE):
        raise ValueError(f"Not from chat: the file says {name} runs in system mode ({mode}), and chat saves a flow only in user mode. Whether a flow "
                         "runs in system mode is the org's own choice, made in Flow Builder by someone who knows what it opens")
    if not label or not about:
        raise ValueError("the flow has no label or no description, so the question cannot say what it does: give it both (the documentation "
                         "standard, section 2), check the file again, and run this again")
    return label, about


def as_file(args) -> int:
    """`save` while no connector creates flows: the draft as a file with its commands, at once. No read and no question."""
    name, metadata = args.parsed
    label, about = sound(name, metadata)
    start = metadata.get("start") or {}
    file, sent = draft_file(args.file, args.out)
    given = hand_over(file, name, name, sent, "your org", tried=False)
    runs = when_it_runs(metadata["processType"], start.get("triggerType"), start.get("object"), start.get("recordTriggerType"))
    cc.write(args.out, given)
    print(json.dumps({"file": file, "validate": given["validate"] if len(json.dumps(sent)) < 6000 else f"in {args.out}, as `validate`",
                      "tell_them": f"{label} ({name}): {about} {runs}\n{given['words']}", "next": given["next"]}, indent=1, ensure_ascii=False))
    return 0


def save(args, read, org, cb) -> dict:
    name, metadata = args.parsed
    prefix, bare = name.rpartition("__")[0], name.rpartition("__")[2]
    if prefix and prefix != org.namespace:
        raise ValueError(f"the file is named for the namespace {prefix}, and {org.words} has {'the namespace ' + org.namespace if org.namespace else 'none'}: "
                         "name the file by the flow's own API name")
    mode, (label, about) = metadata.get("runInMode"), sound(name, metadata)
    start = metadata.get("start") or {}
    sent = copy.deepcopy(metadata)
    sent.update(status="Draft", runInMode=USER_MODE)
    found = the_flow(org, name)
    notes = [] if mode == USER_MODE else ["The file does not say user mode; it is saved in user mode."]
    notes += ["The file says Active; it is saved as a draft all the same."] if str(metadata.get("status") or "Draft") != "Draft" else []
    if found:
        if found.get("ProcessType") != metadata["processType"]:
            raise ValueError(f"{org.words} has a flow named {name} that is {KINDS.get(found.get('ProcessType'), found.get('ProcessType'))}, and this file is "
                             f"{KINDS.get(metadata['processType'], metadata['processType'])}: give this one another name")
        latest = org.rest(f"SELECT DurableId, VersionNumber, Status, RunInMode FROM FlowVersionView WHERE DurableId = {cc.quoted([found['LatestVersionId']])}")
        if len(latest) != 1 or not str(latest[0].get("VersionNumber") or "").isdigit():
            raise ValueError(f"the versions of {name} could not be read, so nothing is asked")
        number = int(latest[0]["VersionNumber"])
        on = "No version of it is on, and none is turned on." if not found.get("IsActive") else "The version that is on now stays on: saving changes nothing in it."
        version = f"It is saved as version {number + 1} of the flow {found.get('Label')} ({name}), which has {number} {'version' if number == 1 else 'versions'} now. {on}"
        full, save_type, names = stored_name(found), NEW_VERSION, ""
        look = f"SELECT Id FROM Flow WHERE DefinitionId = {cc.quoted([found['DurableId']])} AND VersionNumber > {number}"
    else:
        version = f"It is a new flow: the org has no flow named {name}."
        full, save_type, names = bare, NEW, cb.namespace_line(org.check, bare)
        look = (f"SELECT Id FROM Flow WHERE Definition.DeveloperName = {cc.quoted([bare])} AND Definition.NamespacePrefix = "
                + (cc.quoted([org.namespace]) if org.namespace else "null"))
    question = org.asked("\n".join([f"Save the flow {label} ({name}) in {org.words}, as a draft?", f"What it does: {about}",
                                    when_it_runs(metadata["processType"], start.get("triggerType"), start.get("object"), start.get("recordTriggerType")),
                                    version, *notes,
                                    "It is saved as a draft that runs in user mode, never system mode. A draft does not run, and saving it turns nothing on: "
                                    "turning it on is a question of its own. Nothing else is changed, and nothing is deleted."]),
                         f"Shall I save it as a draft in {org.words}?", names)
    handed, kept = draft_file(args.file, args.out)
    if kept != sent:
        raise ValueError(f"the draft copy of {name} for a hand-over reads differently from what the save sends, so nothing is asked")
    made = cb.whole_id("save")  # the version's Id, filled in once the save answers: kept as it is in the address, for chatbuild to fill
    read_back = cb.get(f"SELECT Id, Status, VersionNumber, RunInMode, ProcessType, Metadata FROM Flow WHERE Id = '{made}'", True).replace(urllib.parse.quote_plus(made), made)
    return {"change": "flow_save", "question": question,
            "requests": [{"step": "save", "kind": "create", "object": "Flow", "method": "POST", "path": SAVE_PATH,
                          "body": {"flow": {"fullName": full, "metadata": sent}, "saveType": save_type}, "waits_for": [],
                          "say": f"The flow {label}: saved as a draft.", "look": {"by": "name", "soql": look, "tooling": True}, "read_back": read_back,
                          "expect": {"Status": "Draft", "RunInMode": USER_MODE, "ProcessType": metadata["processType"]}, "metadata_sent": sent,
                          "hand_over": hand_over(handed, name, full, kept, org.words)}],
            "yes_to": {"do": ["save", "create", "add"], "what": ["flow", "draft"], "names": [label, name],
                       "where": ["as a draft", "as draft", "in user mode", "as a draft in user mode", "as a draft, in user mode"]},
            "connector": SAVE_PLAN.format(name=name, org=org.words)}


def turn_on(args, read, org, cb) -> dict:
    name = args.flow
    found = the_flow(org, name)
    if not found:
        raise ValueError(f"{org.words} has no flow of its own named {name}: name it by its API name")
    versions = org.rest(f"SELECT DurableId, VersionNumber, Status, RunInMode, Description FROM FlowVersionView WHERE FlowDefinitionViewId = "
                        f"{cc.quoted([found['DurableId']])} AND " + (f"VersionNumber = {int(args.version)}" if args.version else f"DurableId = {cc.quoted([found['LatestVersionId']])}"))
    if len(versions) != 1:
        raise ValueError(f"{name} has no version {args.version}" if args.version else f"the latest version of {name} could not be read, so nothing is asked")
    version = versions[0]
    number, status, label = int(version["VersionNumber"]), version.get("Status"), found.get("Label") or name
    if status == "Active":
        return {"nothing_to_do": f"Version {number} of {label} ({name}) is on already in {org.words}: nothing to turn on."}
    if status not in ("Draft", "Obsolete"):
        raise ValueError(f"version {number} of {name} is {status}: the org found errors in it that stop it being turned on. Open it in Flow Builder, where they "
                         "are shown, and save the fixed flow again")
    if version.get("RunInMode") != USER_MODE:
        raise ValueError(f"Not from chat: version {number} of {name} does not run in user mode ({version.get('RunInMode') or 'DefaultMode'}), and chat turns "
                         "on only a flow that does. Turn it on in Flow Builder, or save it from chat first, which saves it in user mode")
    whole = org.rest(f"SELECT Id, Metadata FROM FlowDefinition WHERE Id = {cc.quoted([found['DurableId']])}", tooling=True)
    if len(whole) != 1 or not isinstance(whole[0].get("Metadata"), dict):
        raise ValueError(f"the definition of {name} could not be read, so nothing is asked")
    before = whole[0]["Metadata"]
    now_on = before.get("activeVersionNumber")
    after = {**before, "activeVersionNumber": number}
    about = str(version.get("Description") or found.get("Description") or "").strip() or "(the flow has no description)"
    question = org.asked("\n".join([f"Turn on the flow {label} ({name}), version {number}, in {org.words}?", f"What it does: {about}",
                                    when_it_runs(found.get("ProcessType"), found.get("TriggerType"), found.get("TriggerObjectOrEventLabel"), found.get("RecordTriggerType"), "From then on it"),
                                    f"It runs in user mode. {f'Version {now_on}, on now, is turned off by it.' if now_on else 'No version of it is on now.'}",
                                    "Nothing else in the flow changes, and nothing is deleted. It is turned off again the same way, or in Flow Builder."]),
                         f"Shall I turn it on in {org.words}?")
    definition = f"{cb.API}/tooling/sobjects/FlowDefinition/{found['DurableId']}"
    return {"change": "flow_on", "question": question, "ids": {"on": found["DurableId"]},
            "requests": [{"step": "on", "kind": "update", "object": "FlowDefinition", "method": "PATCH", "path": definition, "body": {"Metadata": after},
                          "waits_for": [], "say": f"The flow {label}, version {number}: turned on.",
                          "read_back": cb.get(f"SELECT DurableId, ActiveVersionId, IsActive FROM FlowDefinitionView WHERE DurableId = {cc.quoted([found['DurableId']])}"),
                          "expect": {"ActiveVersionId": version["DurableId"], "IsActive": True}}],
            "yes_to": {"do": ["turn on", "activate", "switch on", "turn"], "what": ["flow", "version"], "names": [label, name, f"version {number}"],
                       "where": ["on", f"version {number}", f"version {number} on"]}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A flow from claude.ai chat: saved as a draft, or a saved version turned on, each after its own question")
    sub = parser.add_subparsers(dest="action", required=True)
    saving = sub.add_parser("save", help="save a checked flow file as a draft, in user mode")
    saving.add_argument("file", help="the flow file: <Flow_Api_Name>.flow-meta.xml")
    cc.arguments(saving)
    turning = sub.add_parser("on", help="turn on one saved version of the org's own flow")
    turning.add_argument("flow", help="the flow's API name")
    turning.add_argument("--version", type=int, help="the version's number (default: the latest)")
    cc.arguments(turning)
    args = parser.parse_args(argv)
    route = SAVE if args.action == "save" else ON
    make = save if args.action == "save" else turn_on
    if args.action == "save":
        try:
            args.parsed = flowjson.read(args.file)  # the file first: one that is not a flow asks for no read
        except (OSError, flowjson.NotAFlow) as error:
            sys.exit(f"chatflow: {error}")
        try:
            if not cc.chatbuild(SKILL_DIR).route_on(SAVE):
                return as_file(args)
        except (OSError, ValueError, cc.siblings.NotFound) as error:
            sys.exit(f"chatflow: {error}")
    return cc.run("chatflow", SKILL_DIR, lambda cb: cb.route_on(route), NOT_YET[route], args, lambda read, org, cb: make(args, read, org, cb))


if __name__ == "__main__":
    sys.exit(main())
