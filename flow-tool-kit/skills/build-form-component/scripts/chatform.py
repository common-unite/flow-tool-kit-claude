#!/usr/bin/env python3
"""A metadata form component from claude.ai chat, on Flow Tool Kit 5.10 or later: Builder Request's deployMetadataForm, each change
with its own question (issue 586, slice 4 of 582).

    python3 chatform.py object <Name.json> [--object <Object>] [--rows reads.json] [--connector "<name>"] --out object.json
    python3 chatform.py form <Name.json> [--record <Name.deployed.json>] [--object <Object>] [--rows reads.json] [--connector "<name>"] --out form.json
    python3 chatform.py answer <form.json or object.json> --rows answer.json [--design <Name.json>] [--record ...] [--plan plan.json --key <key>]
    python3 chatform.py check <form.json or object.json> [--rows back.json]

object  sets the form's object up for forms (ensureFormObject), its own question, only when the org has no Form Object for it.
form    deploys the component JSON as it is (deployMetadataForm, alone in its call): a new form, or, with the record of an earlier
        deploy (default <Name>.deployed.json beside the JSON), an update of that form under the org's names. An object with no Form
        Object stops it: object first.
answer  records the action's answer in place of chatbuild.py sent (the action answers with a deployment, not a record): a refusal
        is a stop, an answer that cannot be read is a stop that sends nothing again, and a form's answer writes its deployed record
        (the org's names) and, with --plan and --key, components[key].deployed_name.
check   the read back: the deployment by Id (Tooling, Succeeded) and, for a form, the form by the org's name and the version record
        the package saves by itself. Once it passes it writes <Name>.built.json, what the org's component library takes (`library`),
        saved there in the same reply with no question. Without --rows it prints the reads. A deployment still running is said as deploying, and read again next turn: never waited on in place.

object and form print the reads they need first (save what came back by key, run again with --rows), then the question to ask,
word for word, and write the requests build-template's chatbuild.py gives out after the yes. The gate is the org's own: the action
must be there (ApexClass) and the installed Flow Tool Kit 5.10 or later (an org with no installed package row holds the package's
own source). Off while the org connector standard (Chat's routes) says `not yet` for a metadata form. Nothing is deleted, and nothing
here reaches an org. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(SKILL_DIR)), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path[:0] = [_SHARED_LIB, HERE]  # its own folder too: python3 -I does not look there
import builderrequest as br  # noqa: E402
import cardstop  # noqa: E402  no form asks for a card's details (issue 743)
import chatchange as cc  # noqa: E402
import savedanswers  # noqa: E402

FORM_ROUTE = "A metadata form component, on Flow Tool Kit 5.10 or later"
OBJECT_ROUTE = "Setting an object up for metadata forms, on Flow Tool Kit 5.10 or later"
NOT_YET = {FORM_ROUTE: "deploying a metadata form component. Its JSON is ready for Claude Code, or for Import in Form Builder as a record one",
           OBJECT_ROUTE: "setting an object up for metadata forms (a Form Object)"}
ACTION_SOQL = f"SELECT Id, Name, NamespacePrefix FROM ApexClass WHERE Name = '{br.ACTION}'"
DEPLOYED = "Succeeded"
VERSION = "form/version"
CACHE = "After an update, Reset Form Cache in Form Builder: the old form keeps drawing until then."


def load_json(path, what: str) -> dict:
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"the {what} {path} could not be read ({error})") from None


def the_action(read) -> str:
    """The action's namespace in this org, through two reads: it is there, and the installed Flow Tool Kit is 5.10 or later. A stop
    otherwise, with nothing written."""
    classes = read(ACTION_SOQL)
    installed = br.version_from_rows(read(br.VERSION_SOQL, True))
    if not classes or (installed and not br.available(installed)):
        raise ValueError(f"this org's Flow Tool Kit ({installed or 'its version'}) has no Builder Request, so a metadata form is not deployed from chat. "
                         f"{br.SLOWER} Below it, Claude Code deploys the component's files (references/metadata-path.md)")
    namespaces = {c.get("NamespacePrefix") or "" for c in classes}
    if len(namespaces) != 1:
        raise ValueError("this org has more than one Builder Request action, so none is called: name the one to use in Claude Code")
    return namespaces.pop()


def labelled(design: dict) -> str:
    return str(design.get("Label") or design.get("QualifiedApiName") or "the form")


def counted(design: dict) -> tuple[int, int]:
    sections = [s for k, v in design.items() if k.endswith("sections__r") for s in v or []]
    return len(sections), sum(len(next((v for k, v in s.items() if k.endswith("fields__r")), None) or []) for s in sections)


def action_request(cb, step: str, namespace: str, operation: str, request: dict, say: str) -> dict:
    """One call of the action, alone: a change whose answer is a deployment, read back by its Id until it has Succeeded."""
    return {"step": step, "kind": "create", "method": "POST", "path": br.action_path(namespace), "body": br.body([(operation, request)]),
            "waits_for": [], "say": say, "operation": operation,
            "read_back": f"{cb.API}/tooling/sobjects/DeployRequest/{{{{id:{step}}}}}?fields=Id,Status,NumberComponentErrors,ErrorStatusCode,ErrorMessage",
            "expect": {"Status": DEPLOYED}}


def form_object(org, namespace: str, obj: str) -> str | None:
    return br.form_object_for(org.rest(br.form_object_soql(namespace)), obj)


def object_change(args, design: dict, read, org, cb) -> dict:
    if found := cardstop.problems(design):
        raise ValueError("; ".join(found) + ". Nothing was written")
    namespace = the_action(read)
    obj = args.object or br.design_object(design, namespace)
    if not obj:
        raise ValueError("the JSON names no object (*__ObjectApiName__c): give it with --object")
    found = form_object(org, namespace, obj)
    if found:
        return {"nothing_to_do": f"{obj} is set up for forms already (Form Object {found}): deploy the form next (chatform.py form)"}
    request = action_request(cb, "form-object", namespace, "ensureFormObject", {"objectApiName": obj}, f"{obj}, set up for forms: done.")
    return {"change": "form object", "requests": [request],
            "yes_to": {"do": ["set up", "add", "create"], "what": ["form object", "object"], "names": [obj], "count": 1, "where": ["for forms"]},
            "question": org.asked(f"Set up {obj} for forms in {org.words}?\n- One Form Object is added for {obj}, so a metadata form can be on it. "
                                  "Nothing else changes, and nothing is deleted.\n- It is a deploy: I read it back by its Id, and the form waits until it has "
                                  "Succeeded. Its own question comes after.", f"Shall I set up {obj} for forms in {org.words}?"),
            "next": "ask it, as written, in its own message, and end the turn; on the yes, build-template's chatbuild.py: yes with this question's id, then "
                    "next, one request at a time (the read of the org goes back with next --org); the action's answer goes to chatform.py answer (never chatbuild.py sent), then chatform.py check. "
                    "Nothing is called done before the check passes"}


def form_change(args, design: dict, read, org, cb) -> dict:
    if found := cardstop.problems(design):
        raise ValueError("; ".join(found) + ". Nothing was written")
    namespace = the_action(read)
    record_file = args.record or br.record_path(args.design)
    record = load_json(record_file, "deployed record") if pathlib.Path(record_file).is_file() else None
    obj = args.object or br.design_object(design, namespace)
    if not obj:
        raise ValueError("the JSON names no object (*__ObjectApiName__c): give it with --object")
    if not form_object(org, namespace, obj):
        raise ValueError(f"{obj} has no Form Object in this org yet, so no form can be on it: set it up first, as its own question "
                         "(chatform.py object). Nothing was written")
    n = f"{namespace}__" if namespace else ""
    if record:
        if not record.get("qualifiedApiName"):
            raise ValueError(f"{record_file} names no form: deploy without it for a new form, or write it again from the answer")
        there = org.rest(f"SELECT Id, QualifiedApiName, Label FROM {n}Form__mdt WHERE QualifiedApiName = {cc.quoted([record['qualifiedApiName']])}")
        if len(there) != 1:
            raise ValueError(f"the form {record['qualifiedApiName']} that {record_file} names is not in this org, so nothing is updated. Deploy it as a new "
                             "form only by moving that file away first")
    sent, before = br.for_update(design, record) if record else design, None
    if record and br.keeps_version(design):  # the newest version record there is now, so only a newer one is said to be this deploy's
        found = read(version_soql(n, record["qualifiedApiName"]))
        before = found[0].get(f"{n}Version__c") if found else None
    label, (sections, fields) = labelled(design), counted(design)
    request = action_request(cb, "form", namespace, "deployMetadataForm", br.deploy_request(sent, None if br.design_object(design, namespace) else obj),
                             f"The metadata form {label}: {'updated' if record else 'deployed'}.")
    request["stored"] = {"Label": label, "update": record["qualifiedApiName"] if record else None, "version": br.keeps_version(design), "version_before": before}
    lines = [f"- Form: {label}" + (f" (stored as {record['formName']})" if record else "") + f", on {obj}",
             f"- {sections} section{'s' if sections != 1 else ''} and {fields} field{'s' if fields != 1 else ''}, as the checked JSON has them",
             ("- An update: every Form Template, flow and record page that uses it shows the change. " + CACHE) if record else
             "- New: the org names it and every piece, the way Form Builder names a copy. I keep those names, so the next deploy updates it.",
             *([f"- {br.VERSION_RECORD}"] if br.keeps_version(design) else []),
             "- It is a deploy: I read it back by its Id and the form by its name. Nothing is deleted."]
    verb = "update" if record else "deploy"
    return {"change": "metadata form", "requests": [request],
            "yes_to": {"do": ["deploy", "update", "create", "add", "make"], "what": ["metadata form", "form", "form component", "component"], "names": [label], "count": 1},
            "question": org.asked(f"{verb.capitalize()} this metadata form in {org.words}?\n" + "\n".join(lines),
                                  f"Shall I {verb} the metadata form {label} in {org.words}?"),
            "next": "ask it, as written, in its own message, and end the turn; on the yes, build-template's chatbuild.py: yes with this question's id, then "
                    "next, one request at a time (the read of the org goes back with next --org); the action's answer goes to chatform.py answer (never chatbuild.py sent), then chatform.py check. "
                    "Nothing is called done before the check passes"}


# ---------------------------------------------------------------- after the yes: the answer, and the read back
def the_step(state: dict) -> dict:
    found = [r for r in state["requests"] if r.get("operation") in ("deployMetadataForm", "ensureFormObject")]
    if len(found) != 1:
        raise ValueError("this file holds no Builder Request change: record its answers with chatbuild.py sent")
    return found[0]


def answer(args) -> int:
    cb = cc.chatbuild(SKILL_DIR)
    path = pathlib.Path(args.file)
    state = cb.load(path)
    request = the_step(state)
    step = request["step"]
    given = cb.upcoming(state)
    if not given or given["step"] != step or state.get("out") != step:
        raise cb.BuildError(f"{step} was not handed out, so it has no answer to record: chatbuild.py next.")
    if not pathlib.Path(args.rows).is_file():  # never taken for an answer that is empty (issue 740)
        raise ValueError(f"the answer {args.rows} could not be read: there is no such file. Nothing was recorded")
    try:
        raw = load_json(args.rows, "answer")
    except ValueError:  # words that are no JSON are an answer too
        raw = pathlib.Path(args.rows).read_text(encoding="utf-8")
    result = br.parse(raw, request["body"])[0]
    out, record_file = None, None
    if result.ok and step == "form" and not cb.RECORD_ID.match(str((result.data or {}).get("deploymentId") or "")):
        result = br.Result(False, None, f"it came back with no deployment ({str(result.data)[:120]})", result.data, result.operation)
    if result.ok:
        data = result.data or {}

        def recorded(state):
            if step == "form-object" and data.get("status") == "exists":
                state["done"].append(step)
                state.pop("out", None)
                return {"say": f"{data.get('formObject') or 'Its Form Object'} was there already: nothing was added.", "left": 0}
            said = cb.sent(state, step, data.get("deploymentId"))
            if step == "form":
                state["ids"]["form/name"] = data.get("qualifiedApiName")
            return said
        out = cb.kept(recorded)(state)
        if step == "form":
            if not args.design:
                raise cb.BuildError("give --design <Name.json> with a form's answer, so its deployed record is written beside it")
            record_file = args.record or br.record_path(args.design)
            previous = load_json(record_file, "deployed record") if pathlib.Path(record_file).is_file() else None
            record = br.deployed_record(data, load_json(args.design, "component JSON"), previous)
            br._write(record_file, record)
            state["built_from"] = [str(pathlib.Path(p).resolve()) for p in (args.design, record_file)]
            out.update(record=record_file, formName=record["formName"], updated=record["updated"])
            if args.plan and args.key:
                state["plan_file"] = str(pathlib.Path(args.plan).resolve())
                out["plan"] = (f"{args.plan}: components[{args.key}].deployed_name is {record['formName']}" if br.record_in_plan(args.plan, args.key, record)
                               else f"no component {args.key} in {args.plan}")
        out["next"] = "chatform.py check prints the reads: the deployment by its Id, read once a turn, never waited on in place"
    elif isinstance(result.data, dict) and isinstance(result.data.get("error"), dict):  # the action's own refusal: nothing was saved
        line = br.stop_text(result)

        def refused(state):
            state.pop("out", None)
            state["refused"] = {"step": step, "error": line}
            said = cb.progress(state)
            return {**said, "question": cb.ask_now(state, said["tell_them"])}
        out = cb.kept(refused)(state)
        out["say_first"] = line
    else:  # nothing that says what happened: never sent again from this file
        out = cb.unclear(state, step, result.message or "no answer from the action", looked_at=True)
    path.write_text(json.dumps(cb.sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if result.ok else 1


def form_read(cb, state: dict, request: dict, namespace: str) -> dict | None:
    name = state["ids"].get("form/name")
    if request["step"] != "form" or not name:
        return None
    n = f"{namespace}__" if namespace else ""
    soql = f"SELECT Id, QualifiedApiName, Label FROM {n}Form__mdt WHERE QualifiedApiName = {cc.quoted([name])}"
    return {"step": "form/stored", "method": "GET", **cb.apart(cb.get(soql))}


def version_read(cb, state: dict, request: dict, namespace: str) -> dict | None:
    """The Form Component record the package saves by itself after the deploy (br.VERSION_RECORD): read so the reply can count it."""
    name = state["ids"].get("form/name")
    if request["step"] != "form" or not name or not request["stored"].get("version"):
        return None
    return {"step": VERSION, "method": "GET", **cb.apart(cb.get(version_soql(f"{namespace}__" if namespace else "", name)))}


def version_soql(n: str, name: str) -> str:
    return f"SELECT Id, Name, {n}Version__c FROM {n}Form_Component__c WHERE {n}QualifiedApiName__c = {cc.quoted([name])} ORDER BY {n}Version__c DESC LIMIT 1"


def version_line(cb, rows: dict, before=None) -> str:
    """What the reply says of that record. It is saved a little after the deploy, and by the package, so none yet is no failure; one that
    was there before an update (`before`, its version) is not this deploy's."""
    try:
        found = cb.answer_rows(rows.get(VERSION))
    except cb.BuildError:
        found = []
    number = next((v for k, v in (found[0] if found else {}).items() if k.endswith("Version__c")), None)
    found = [] if before is not None and (number is None or float(number) <= float(before)) else found
    return br.VERSION_RECORD + (f" It is there now: {found[0].get('Name')}." if found else " I have not seen it yet: it comes a little after the deploy.")


def new_fields(cb, state: dict, design: dict) -> dict:
    """{object: [the fields the plan made for this component]}, for the library's own field list. Nothing without a plan."""
    if not state.get("plan_file") or not pathlib.Path(state["plan_file"]).is_file():
        return {}
    import newfields  # build-template's, on the path with chatbuild
    asked, out = br.asked_fields(design), {}  # by object too: another object's field can have the same name (issue 689)
    for obj, field in newfields.new_fields(load_json(state["plan_file"], "plan")):
        name = field["field"].replace("*__", br.PREFIX)
        if (br.unprefixed(obj), br.unprefixed(name)) in asked:
            out.setdefault(obj, []).append({"name": name, "label": newfields.field_label(field), "type": newfields.field_type(field)[0], "help": field.get("help_text"),
                                            "values": [o.get("value", o.get("label")) if isinstance(o, dict) else o for o in field.get("options") or []]})
    return out


def for_the_library(cb, state: dict) -> dict | None:
    """What the org's component library takes from this deploy, written beside the JSON, and the step that saves it there."""
    if not state.get("built_from"):
        return None
    design_file, record_file = state["built_from"]
    if not all(pathlib.Path(p).is_file() for p in (design_file, record_file)):
        return None
    request = json.loads(the_step(state)["body"]["inputs"][0]["requestJson"])  # what was deployed, never the JSON as it is by now
    record, built = load_json(record_file, "deployed record"), br.built_path(design_file)
    rows = br.built_rows(request["form"], record)
    if record.get("updated"):  # a part an update leaves out stays in the org, so it stays in the library
        rows, unknown = br.with_retained(rows, load_json(built, "library rows") if pathlib.Path(built).is_file() else {}, request["form"], record)
        if unknown:
            return {"next": f"This update left {unknown} part{'s' if unknown != 1 else ''} of the component as {'they were' if unknown != 1 else 'it was'} in the org, and nothing here says what "
                            f"{'they ask' if unknown != 1 else 'it asks'}, so the component is not added to the library from this deploy: say in one line that the library is refreshed "
                            "from the org instead (ftk-design-system's references/org-components.md)"}
    rows["fields"] = new_fields(cb, state, request["form"])
    br._write(built, rows)
    return {"built": built, "next": br.LIBRARY_NEXT}


def check(args) -> int:
    cb = cc.chatbuild(SKILL_DIR)
    state = cb.load(pathlib.Path(args.file))
    request = the_step(state)
    namespace = request["path"].rsplit("/", 1)[1].removesuffix(br.ACTION).removesuffix("__")
    reads = [*cb.read_back(state), *filter(None, [form_read(cb, state, request, namespace), version_read(cb, state, request, namespace)])]
    if not args.rows:
        print(json.dumps({"reads": reads, "next": "run each through the connector, save each answer whole under its step in one JSON file, then chatform.py "
                                                  "check with --rows <that file>"}, indent=1, ensure_ascii=False))
        return 0
    rows = savedanswers.saved(args.rows, [r["step"] for r in reads])
    out = cb.check(state, rows)
    if request["step"] in state["ids"]:
        try:
            status = (cb.answer_rows(rows.get(request["step"])) or [{}])[0].get("Status")
        except cb.BuildError:
            status = None
        if status in ("Pending", "InProgress", "Canceling"):
            out["next"] = f"Say it is deploying ({status}), and read it again next turn with the same reads: it is not called done before it has Succeeded."
        elif status and status != DEPLOYED:
            row = (cb.answer_rows(rows.get(request["step"])) or [{}])[0]
            out["next"] = (f"Say it plainly: the deploy {status}, {row.get('ErrorMessage') or row.get('ErrorStatusCode') or 'with errors'}. Nothing more is sent, "
                           "and nothing is deleted. The person looks at it in Setup, Deployment Status.")
    stored = form_read(cb, state, request, namespace)
    if stored and out["passed"]:
        try:
            found = cb.answer_rows(rows.get(stored["step"]))
        except cb.BuildError:
            found = []
        if len(found) != 1:
            out["passed"] = False
            out["not_read_back"].append(stored["step"])
        elif found[0].get("Label") != request["stored"]["Label"]:
            out["passed"] = False
            out["differences"].append({"where": "the form's label", "sent": request["stored"]["Label"], "in_the_org": found[0].get("Label")})
        if not out["passed"]:
            out["next"] = "Do not say it is built. Say each difference plainly."
    if out["passed"] and request["step"] == "form":
        out["say_with_it"] = [f"Stored as {state['ids'].get('form/name')}: a page section names it by that name.", *([version_line(cb, rows, request["stored"].get("version_before"))] if request["stored"].get("version") else []),
                              *([CACHE] if request["stored"].get("update") else [])]
        library = for_the_library(cb, state)
        if library:
            out["library"] = library
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if out["passed"] else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A metadata form component from claude.ai chat, through Builder Request, each change its own question")
    sub = parser.add_subparsers(dest="change", required=True)
    for name in ("object", "form"):
        p = sub.add_parser(name)
        p.add_argument("design", help="the component JSON, checked (component.py check)")
        p.add_argument("--object", help="the form's object, when the JSON does not name it")
        if name == "form":
            p.add_argument("--record", help="the record of an earlier deploy (default <Name>.deployed.json): present means an update")
        cc.arguments(p)
    p = sub.add_parser("answer")
    p.add_argument("file", help="the requests file the change was sent from")
    p.add_argument("--rows", required=True, help="the action's answer, saved whole")
    p.add_argument("--design", help="the component JSON (a form's answer writes its deployed record beside it)")
    p.add_argument("--record")
    p.add_argument("--plan", help="plan.json: record the org's name as components[key].deployed_name")
    p.add_argument("--key")
    p = sub.add_parser("check")
    p.add_argument("file", help="the requests file the change was sent from")
    p.add_argument("--rows", help="each read's answer, whole, under its step")
    args = parser.parse_args(argv)
    if args.change in ("answer", "check"):
        try:
            return {"answer": answer, "check": check}[args.change](args)
        except (cc.siblings.NotFound, OSError, ValueError, KeyError) as error:
            sys.exit(f"chatform: {error}")
        except cc.chatbuild(SKILL_DIR).BuildError as error:
            sys.exit(f"chatform: {error}")
    args.design = str(args.design)
    try:
        design = load_json(args.design, "component JSON")
    except ValueError as error:
        sys.exit(f"chatform: {error}")
    route = FORM_ROUTE if args.change == "form" else OBJECT_ROUTE
    make = form_change if args.change == "form" else object_change
    return cc.run("chatform", SKILL_DIR, lambda cb: cb.route_on(route), NOT_YET[route], args, lambda read, org, cb: make(args, design, read, org, cb))


if __name__ == "__main__":
    sys.exit(main())
