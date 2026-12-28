#!/usr/bin/env python3
"""Finds an org's own active flows that fail on Stripe app 2.13, saves each with the setting changed as a new version that is off, and
turns those on after a second yes (issue 611). Claude Code with the Salesforce CLI; from the person's project folder:

    python3 stripeflows.py list --target-org <alias> [--keep-version "<flow>"]   reads only; writes the plan, prints the list and the question
    python3 stripeflows.py save [--flow "<flow>"]                                prints the first question again, for all or for the named ones
    python3 stripeflows.py save --reply "<their words>"                          saves those as new versions; nothing is turned on
    python3 stripeflows.py turn-on [--flow "<flow>"]                             prints the second question, for all or for the named ones
    python3 stripeflows.py turn-on --reply "<their words>"                       turns those on

The plan is _audits/stripe-flows/plan.json (--work for another folder), for the org listed last. A list of another org keeps the one
before it as plan-<org id>.json. It holds the questions asked, the changes and what was saved, never a flow's definition: each flow is
read again from the org right before it is changed.

How it writes (new-mapping-flow's flow-save-api.md, confirmed on API 68.0): Flow Builder's own save as saveAsNewVersion, which never
writes over a version and never turns one on, then Tooling FlowDefinition's activeVersionNumber. A write is sent once: the plan says so
before it goes, and the org is read after it. When that read fails, or the run is cut off, the next run looks at the org first and
takes over what arrived. Exit codes: 0 done, 1 a stop with its reason, 2 no plain yes, so nothing was sent.
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stripescan as scan  # noqa: E402  (it finds the plugin's shared folder, or stops with one line)
import flowjson  # noqa: E402
import onequestion  # noqa: E402
import plainyes  # noqa: E402

OWN, UNLOCKED = "unmanaged", "installedEditable"  # FlowDefinitionView.ManageableState: the org's own flow, and one an unlocked package brought
SAVED_HERE = ("Flow", "AutoLaunchedFlow")  # the kinds Flow Builder's save was confirmed with
FIRST_SAVE = 68.0  # the API version Flow Builder's save came with
ASK = "ASK, word for word, alone in its message:"
ARRIVES = 120  # seconds a save can still arrive after a run that was cut off
NAMED = 5  # flows a question names one to a line; more go on one line, so a question stays short


class Stop(Exception):
    """The run ends here, with this reason."""


class NoAnswer(Stop):
    """No answer from Salesforce itself, so a write may have arrived all the same."""


class Unsure(Stop):
    """A write went out and the org could not be read after it."""


# ---- the org -------------------------------------------------------------------------------------------------------------

class Org:
    def __init__(self, alias: str):
        self.alias, self.api = alias, None

    def rest(self, method: str, path: str, body=None):
        """One request through the Salesforce CLI, sent once: its answer, or None when it has none."""
        args = ["sf", "api", "request", "rest", path, "--method", method, "--target-org", self.alias]
        with tempfile.TemporaryDirectory() as folder:
            if body is not None:
                file = pathlib.Path(folder) / "body.json"
                file.write_text(json.dumps(body), encoding="utf-8")
                args += ["--body", f"@{file}"]
            try:
                done = subprocess.run(args, capture_output=True, text=True, timeout=300)
            except FileNotFoundError:
                raise Stop("The Salesforce CLI (sf) is not installed.") from None
            except subprocess.TimeoutExpired:
                raise NoAnswer("The org did not answer within 5 minutes.") from None
        text = (done.stdout or "").strip()
        start = min((i for i in (text.find("{"), text.find("[")) if i >= 0), default=-1)
        try:
            answer = json.loads(text[start:]) if start >= 0 else None
        except ValueError:
            answer = None
        refused = isinstance(answer, list) and answer and isinstance(answer[0], dict) and answer[0].get("errorCode")
        if refused:
            raise Stop(f"Salesforce answered: {answer[0].get('message')}")
        if done.returncode:
            raise NoAnswer("The Salesforce CLI answered: " + (text or done.stderr or "nothing").strip()[:400])
        return answer

    def path(self, rest: str) -> str:
        """On the org's newest API version: an older one leaves newer parts of a flow out of the read, and so out of the copy."""
        if not self.api:
            self.api = max((v["version"] for v in self.rest("GET", "/services/data")), key=float)
        return f"/services/data/v{self.api}/{rest}"

    def query(self, soql: str, tooling=False) -> list:
        path, rows = self.path(("tooling/" if tooling else "") + "query?q=" + urllib.parse.quote_plus(soql)), []
        while path:
            answer = self.rest("GET", path) or {}
            rows += answer.get("records") or []
            path = answer.get("nextRecordsUrl")
        return rows

    def who(self) -> dict:
        row = self.query("SELECT Id, Name, IsSandbox, OrganizationType, NamespacePrefix FROM Organization")[0]
        production = not row["IsSandbox"] and row["OrganizationType"] != "Developer Edition"
        kind = "production" if production else "a sandbox or scratch org" if row["IsSandbox"] else "a Developer Edition org"
        name = " ".join(row["Name"].split())
        return {"id": row["Id"], "name": name, "production": production, "words": f"{name} ({kind})", "namespace": row["NamespacePrefix"]}

    def definitions(self) -> list:
        return self.query("SELECT DurableId, ApiName, NamespacePrefix, Label, ProcessType, ManageableState, ActiveVersionId, LatestVersionId FROM FlowDefinitionView")

    def version(self, version_id: str) -> dict:
        """One version with its whole definition (Tooling gives it for one record a query)."""
        rows = self.query(f"SELECT Id, VersionNumber, Status, Metadata FROM Flow WHERE Id = '{version_id}'", True) if re.fullmatch(r"301\w{12,15}", str(version_id)) else []
        if len(rows) != 1 or not isinstance(rows[0].get("Metadata"), dict):
            raise Stop("this version could not be read")
        return rows[0]


def stored_name(row: dict) -> str:
    return f"{row['NamespacePrefix']}__{row['ApiName']}" if row.get("NamespacePrefix") else row["ApiName"]


def own(row: dict, org: dict) -> bool:
    return row.get("ManageableState") in (OWN, UNLOCKED) and row.get("NamespacePrefix") in (None, "", org["namespace"])


# ---- the questions -----------------------------------------------------------------------------------------------------

def called(flow: dict) -> str:
    """The flow by its label, with its API name when another flow of the org has the same label."""
    return f"{flow['label']} ({flow['name']})" if flow.get("twin") else flow["label"]


def names(flows: list) -> list:
    """The flows as a question says them: one to a line, or all on one line. A question shows no API name, so flows of one label are told apart by theirs in words."""
    label = lambda f: onequestion.plainly(f["label"]).casefold()  # noqa: E731
    shown = [label(f) for f in flows]
    lines = [f"{f['number']}. {f['label']}" + (f", the one named {f['name']}" if f.get("twin") or shown.count(label(f)) > 1 else "") for f in flows]
    return lines if len(lines) <= NAMED else ["; ".join(lines) + "."]


def count(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def save_question(flows: list, org: dict) -> dict:
    kinds = [c["do"] for f in flows for c in f["changes"]]
    says = [f"{count(len(flows), 'active flow')} in {org['words']} can fail on Stripe app 2.13:", *names(flows)]
    if "setting" in kinds:
        says.append(f"I would set Transaction Control to \"Let the flow decide\" on {count(kinds.count('setting'), 'step')}.")
    if "version" in kinds:
        says += [f"I would name Stripe version {scan.VERSION} on {count(kinds.count('version'), 'step')} that {'names' if kinds.count('version') == 1 else 'name'} none.",
                 "A flow built after your move to Stripe app 2.13 should not get that version: tell me first."]
    return onequestion.put([*says, "Each is saved as a new version that is off. The versions that run now stay on, unchanged."], "save", "the new versions", org["words"],
                           of=("versions", "flows"), by_name=org["production"])


def on_question(flows: list, org: dict) -> dict:
    return onequestion.put([*names(flows), "These new versions are saved and off. I have not run them.",
                            "Turned on, they run in place of the versions that run now. The old versions stay in the org, so you can go back.",
                            "If a later step fails, the steps before it stay done.",
                            "Between two screens nothing waits. With no screen open, each later step can wait up to about a minute.",
                            "A program that starts one of these can get its answer before the flow ends."],
                           "turn", f"{'it' if len(flows) == 1 else 'them'} on", org["words"], of=("new versions", "versions", "flows"), by_name=org["production"])


# ---- the list ------------------------------------------------------------------------------------------------------------

def stripe_app(org: Org) -> str | None:
    """The Stripe app's version, "" when it could not be read, None when the org does not have it."""
    try:
        rows = org.query("SELECT SubscriberPackage.NamespacePrefix, SubscriberPackageVersion.MajorVersion, SubscriberPackageVersion.MinorVersion "
                         "FROM InstalledSubscriberPackage", True)
    except Stop:
        return ""
    # Stripe's extensions share the app's namespace and have versions of their own, so the app is the highest
    found = [(r["SubscriberPackageVersion"]["MajorVersion"], r["SubscriberPackageVersion"]["MinorVersion"]) for r in rows
             if (r.get("SubscriberPackage") or {}).get("NamespacePrefix") == "stripeGC" and r.get("SubscriberPackageVersion")]
    return ".".join(map(str, max(found))) if found else None


def read_versions(org: Org, rows: list) -> tuple[dict, list]:
    """({flow: its active version}, the flows that could not be read)."""
    def one(row):
        try:
            return row["ApiName"], org.version(row["ActiveVersionId"])
        except Stop:
            return row["ApiName"], None
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        read = dict(pool.map(one, rows))
    return {k: v for k, v in read.items() if v}, sorted(k for k, v in read.items() if not v)


def own_apex(org: Org, versions: dict, namespace) -> dict:
    """{action: what its class shows} for the Apex actions that are the org's own."""
    actions = {s.get("actionName") for v in versions.values() for s in v["Metadata"].get("actionCalls") or [] if s.get("actionType") == "apex"}
    prefix = f"{namespace}__" if namespace else None
    classes = {a: a[len(prefix):] if prefix and a.startswith(prefix) else a for a in actions if a}
    wanted, facts = sorted({c for c in classes.values() if "__" not in c}), {}
    for i in range(0, len(wanted), 50):
        listed = "', '".join(wanted[i:i + 50])
        for row in org.query(f"SELECT Name, Body FROM ApexClass WHERE Name IN ('{listed}') AND NamespacePrefix = " + (f"'{namespace}'" if namespace else "null")):
            facts[row["Name"]] = scan.apex_facts(row["Body"])
    return {a: facts[c] for a, c in classes.items() if c in facts}


def after(change: dict) -> str:
    return " and ".join(f'"{title}"' for title in change["after"])


def needs(change: dict) -> str:
    """What a step needs, and why."""
    if change["do"] == "version":
        return f"name Stripe version {scan.VERSION}; it names none, and 2.13 then uses a newer one."
    return f'set Transaction Control to "Let the flow decide"; it can run after {after(change)}.'


def by_hand(flows: list, found: dict, kinds: dict, unread: list, unlocked=()) -> list:
    """What the setting cannot fix, each with what to do. Takes those steps out of `found`."""
    said = []
    for flow in flows:
        def say(what, flow=flow):
            said.append(f"{flow.label} ({flow.name}): {what}")
        keep = []
        for change in found.get(flow.name, []):
            step, title = flow.steps[change["step"]], change["title"]
            if change["do"] == "check":
                say(f'"{title}" runs another package\'s Apex ({step.action}) after {after(change)}. Its code is hidden, so I cannot see whether it calls '
                    'an outside service. If it does, it can fail there. Set its Transaction Control to "Let the flow decide" by hand and run it once. '
                    "If it still fails, ask that package's publisher.")
            elif flow.name in unlocked:
                what = "add callout=true to the InvocableMethod line of its Apex." if change["do"] == "apex" else needs(change)
                say(f"it came with an unlocked package, so I do not change it: the package's next version would put the old one back. In the package's own source, "
                    f'on "{title}": {what}')
            elif kinds.get(flow.name) not in SAVED_HERE:
                say(f'"{title}" needs the change, and this kind of flow is not saved from here. Make the change in Setup, or move the work to a flow.')
            elif change["do"] == "apex":
                say(f'"{title}" runs your own Apex, which is not marked as making a callout, so the setting does nothing for it. A developer adds callout=true '
                    "to the action's InvocableMethod line. Then run this again.")
            elif change["do"] == "setting" and change["step"] in flow.right_away:
                say(f'"{title}" is on the path that runs as soon as the record is saved. Move it to the path that runs asynchronously, then run this again.')
            else:
                keep.append(change)
                if change["do"] == "setting" and step.action in scan.CUSTOMER_ACTIONS:
                    say(f'"{title}" also needs the Stripe Connector release made for Stripe app 2.13. The setting alone does not fix an older one.')
        found[flow.name] = keep
        for step in flow.steps.values():
            if step.version_unknown:
                say(f'"{step.title}" takes its Stripe version from a variable or formula. Check that it is never blank.')
            if step.subflow in unread:
                say(f'it runs {step.subflow}, which could not be read. Check each Stripe step that comes after it.')
    if any(s.call == scan.CHANGE and s.action.startswith(scan.ACTION_2022) for f in flows for s in f.steps.values()):
        said.append("Flows that staff or site visitors run: a step that changes something in Stripe with a 2022 action can still stop for people who "
                    "are not admins. No setting fixes that. See Staff and visitors in why-flows-fail.md.")
    return said


def make_list(args) -> int:
    close_questions(args.work)  # first: a yes after a list that failed must not answer an older question, for another org even
    org = Org(args.target_org)
    who = org.who()
    app = stripe_app(org)
    if app is None:
        print(f"{who['words']} does not have the Stripe app, so there is nothing to check.")
        return 0
    definitions = org.definitions()
    mine = {r["ApiName"]: r for r in definitions if own(r, who) and r.get("ActiveVersionId")}
    versions, unread = read_versions(org, list(mine.values()))
    apex = own_apex(org, versions, who["namespace"])
    # A flow is called by its stored name, which has the org's own prefix in an org with a namespace
    flows = [scan.Flow(stored_name(mine[n]), v["Metadata"], apex) for n, v in versions.items()]
    missing = [stored_name(mine[n]) for n in unread]
    row_of = {stored_name(r): r for r in mine.values()}
    found = scan.Scan(flows, missing).run()
    keep = chosen(args.keep_version, [{"name": f.name, "label": f.label} for f in flows]) if args.keep_version else []
    for flow in keep:
        found[flow["name"]] = [c for c in found.get(flow["name"], []) if c["do"] != "version"]
    hand = by_hand(flows, found, {n: r["ProcessType"] for n, r in row_of.items()}, missing, {n for n, r in row_of.items() if r["ManageableState"] == UNLOCKED})
    labels, plan = {f.name: f.label for f in flows}, []
    shared = [label.casefold() for label in labels.values()]
    for name in sorted(n for n in found if found[n]):
        row = row_of[name]
        plan.append({"number": len(plan) + 1, "name": name, "label": labels[name], "twin": shared.count(labels[name].casefold()) > 1, "definition": row["DurableId"], "active": row["ActiveVersionId"],
                     "active_number": versions[row["ApiName"]]["VersionNumber"], "newer_draft": row["LatestVersionId"] != row["ActiveVersionId"], "changes": found[name]})
    packaged = sorted({r["NamespacePrefix"] or "a package" for r in definitions if r.get("ActiveVersionId") and not own(r, who) and scan.PACKAGED_STRIPE.fullmatch(stored_name(r))})
    keep_other_org(args.work, who)
    for flow in plan:  # a new version this saved before, from the same version and for the same changes, is not saved again
        flow.update(saved_before(args.work, who, flow))
    book = {"alias": args.target_org, "org": who, "flows": plan, "asked": {}, "by_hand": hand, "unread": missing}
    write(args.work, book)
    for line in settle(args.work, book, org):
        print(line, flush=True)
    waiting = [f for f in plan if not f.get("saved")]
    question = save_question(waiting, who) if waiting else None
    book["asked"] = {"save": question, "save_flows": [f["name"] for f in waiting]}
    write(args.work, book)
    print("\n".join(report(who, app, len(flows), plan, hand, missing, packaged)))
    if question:
        print(f"\n{ASK}\n{question['text']}")
    return 0


def saved_before(work: str, who: dict, flow: dict) -> dict:
    for name in ("plan.json", f"plan-{who['id']}.json"):
        try:
            old = load(work, name)
        except Stop:
            continue
        if old["org"]["id"] == who["id"]:
            same = next((f for f in old["flows"] if all(f[k] == flow[k] for k in ("name", "active", "changes"))), {})
            return {k: same[k] for k in ("saved", "sending") if same.get(k)}
    return {}


def report(who, app, read, plan, hand, unread, packaged) -> list:
    lines = [f"{who['words']}{', Stripe app ' + app if app else ''}. I read {count(read, 'active flow')} of the org's own."]
    lines.append(f"\n{count(len(plan), 'flow')} to change:" if plan else "\nNo flow needs a change I can make.")
    for flow in plan:
        lines.append(f"{flow['number']}. {flow['label']} ({flow['name']})")
        for change in flow["changes"]:
            lines.append(f'   - "{change["title"]}": {needs(change)}')
        if flow.get("saved"):
            lines.append(f"   - Saved already as version {flow['saved']['number']}, off." + (f" {trouble(flow)}" if flow["saved"]["problem"] else ""))
        elif flow["newer_draft"]:
            lines.append("   - It has a newer draft. The draft stays as it is and does not get the change.")
    if hand:
        lines += ["\nA setting does not fix these:", *(f"- {x}" for x in hand)]
    if unread:
        lines += ["\nI could not read these. Check them in Flow Builder:", *(f"- {x}" for x in unread)]
    if packaged:
        lines.append(f"\nFlows from packages ({', '.join(packaged)}) are not changed here. Only their publisher can fix them, in a new version of the package.")
    return lines


# ---- the plan, and what a person names --------------------------------------------------------------------------------------

def write(work: str, plan: dict) -> None:
    """Whole or not at all: a run cut off here leaves the plan before it."""
    folder = pathlib.Path(work)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plan.json.new").write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(folder / "plan.json.new", folder / "plan.json")


def load(work: str, name="plan.json") -> dict:
    try:
        return json.loads((pathlib.Path(work) / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Stop("There is no list yet: run `list` first.") from None


def close_questions(work: str) -> None:
    try:
        plan = load(work)
    except Stop:
        return
    plan["asked"] = {}
    write(work, plan)


def keep_other_org(work: str, who: dict) -> None:
    """The plan of another org stays, under that org's Id, for when it is listed again."""
    try:
        old = load(work)["org"]["id"]
    except Stop:
        return
    if old != who["id"]:
        os.replace(pathlib.Path(work) / "plan.json", pathlib.Path(work) / f"plan-{old}.json")


def withdraw(work: str, plan: dict, question: str) -> None:
    """An earlier question is no longer open: a yes after a new one that failed must not answer the old one."""
    plan["asked"][question] = None
    write(work, plan)


def chosen(wanted: list, flows: list) -> list:
    """The flows a person named, by label, API name (with or without the org's own prefix) or number in the list."""
    out = []
    for name in wanted:
        hits = [f for f in flows if name.casefold() in (f["label"].casefold(), f["name"].casefold(), f["name"].rpartition("__")[2].casefold(), str(f.get("number", "")))]
        if len(hits) != 1:
            raise Stop(f"{'More than one flow is' if hits else 'No flow here is'} named {name}. Name it by its API name. A flow from a package is not "
                       "changed here: only its publisher can fix it.")
        out += hits
    return out


def same_org(plan: dict) -> Org:
    org = Org(plan["alias"])
    if org.who()["id"] != plan["org"]["id"]:
        raise Stop("This sign-in now opens another org than the one the list was made for. Nothing was changed: run `list` again.")
    return org


def refuse(question: dict, reply: str) -> int:
    print("Nothing was changed." if plainyes.is_plain_no(reply) else
          f"Answer what they said first.\n{ASK}\n{onequestion.again(question, onequestion.refused(reply))['text']}")
    return 2


# ---- the save ------------------------------------------------------------------------------------------------------------

def current(org: Org, plan: dict, flow: dict) -> dict:
    """The flow's row now, when it is still the org's own and the same version is on."""
    row = next((r for r in org.definitions() if r["DurableId"] == flow["definition"]), None)
    if not row or not own(row, plan["org"]) or row["ManageableState"] != OWN:
        raise Stop(f"{called(flow)} is not a flow of the org's own any more.")
    if row["ActiveVersionId"] != flow["active"]:
        raise Stop(f"Another version of {called(flow)} is on now than when the list was made. Run `list` again.")
    return row


def corrected(org: Org, flow: dict) -> dict:
    """The version that runs now, with the changes in the plan and nothing else."""
    metadata = org.version(flow["active"])["Metadata"]
    if not {c["step"] for c in flow["changes"]} <= {s["name"] for s in metadata.get("actionCalls") or []}:
        raise Stop(f"{called(flow)} does not have the steps the list named. Run `list` again.")
    return scan.fixed(metadata, flow["changes"])


def landed(org: Org, flow: dict, before: int, new: dict, said="") -> dict | None:
    """{"id", "number", "problem"} of the version that came after `before`: the one that is as it was sent, else the newest. None when none came."""
    rows = org.query(f"SELECT Id, VersionNumber FROM Flow WHERE DefinitionId = '{flow['definition']}' AND VersionNumber > {before} ORDER BY VersionNumber DESC", True)
    found = None
    for row in rows:
        kept = org.version(row["Id"])
        where = scan.difference(new, kept["Metadata"])
        problem = (f"the org's copy differs from what was sent, at {where}" if where else
                   f"Salesforce saved it with errors{': ' + said if said else ''}" if kept["Status"] == "InvalidDraft" else None)
        if not problem:
            return {"id": row["Id"], "number": row["VersionNumber"], "problem": None}
        found = found or {"id": row["Id"], "number": row["VersionNumber"], "problem": problem}
    return found


def save_one(org: Org, plan: dict, flow: dict, work: str) -> None:
    """Saves one flow, and puts the new version in the plan as flow["saved"]."""
    row = current(org, plan, flow)
    new = corrected(org, flow)
    if float(org.api) < FIRST_SAVE:
        raise Stop(f"This org is on API {org.api}, and saving a flow this way needs 68.0. Make the changes in Flow Builder, from the list.")
    before = org.query(f"SELECT Id, VersionNumber FROM Flow WHERE DefinitionId = '{flow['definition']}' ORDER BY VersionNumber DESC LIMIT 1", True)[0]["VersionNumber"]
    said, answered = "", True
    # Without the empty names: a Tooling read gives some the save does not know ("outputConfigParams"), and it refuses the whole flow for one
    sent = {**flowjson.lean(new), "status": "Draft"}
    path = org.path("flowbuilder/flow/actions/save")
    flow["sending"] = {"before": before, "at": time.time()}  # ahead of the save: a run cut off here leaves word of it
    write(work, plan)
    try:
        answer = org.rest("POST", path, {"flow": {"fullName": stored_name(row), "metadata": sent}, "saveType": "saveAsNewVersion"})
        if isinstance(answer, dict):
            said = "; ".join(str(e.get("message")) for e in [*(answer.get("errors") or []), *(answer.get("warnings") or [])] if isinstance(e, dict))
    except Stop as error:
        said, answered = str(error), not isinstance(error, NoAnswer)
    # What the org holds decides, not the answer: the save is never sent twice
    try:
        saved = landed(org, flow, before, new, said)
    except Stop as error:
        raise Unsure(f"{called(flow)} was sent, not confirmed: the org could not be read after it ({str(error).rstrip('.')}).") from None
    if not saved and not answered:
        raise Unsure(f"{called(flow)} was sent, not confirmed: no answer came, and it is not in the org yet ({said.rstrip('.')}).")
    del flow["sending"]
    if saved:
        flow["saved"] = saved
    write(work, plan)
    if not saved:
        raise Stop(f"{called(flow)} was not saved. {said or 'Salesforce gave no reason.'}")


def settle(work: str, plan: dict, org: Org | None = None) -> list:
    """What became of the writes an earlier run sent and could not confirm, from the org, as lines to say. The plan is put right."""
    unsure, said = [f for f in plan["flows"] if f.get("sending") or f.get("turning")], []
    if not unsure:
        return said
    org = org or same_org(plan)
    on = {r["DurableId"]: r["ActiveVersionId"] for r in org.definitions()}
    for flow in unsure:
        if flow.get("sending"):
            saved = landed(org, flow, flow["sending"]["before"], corrected(org, flow))
            if not saved and time.time() - flow["sending"]["at"] < ARRIVES:
                raise Stop(f"{called(flow)} was sent a moment ago, not confirmed, and it is not in the org yet. Run this again in {ARRIVES // 60} minutes. Nothing was sent now.")
            del flow["sending"]
            if saved:
                flow["saved"] = saved
                said.append(f"{called(flow)}: the save sent before did arrive. " + (trouble(flow) if saved["problem"] else f"It is version {saved['number']}, off."))
            else:
                said.append(f"{called(flow)}: the save sent before did not arrive. It is still to save.")
        else:
            del flow["turning"]
            flow["on"] = on.get(flow["definition"]) == flow["saved"]["id"]
            said.append(f"{called(flow)}: version {flow['saved']['number']} is {'on' if flow['on'] else 'not on yet'}.")
        write(work, plan)
    return said


def trouble(flow: dict) -> str:
    """A saved version that is not offered, and what to do about it."""
    saved = flow["saved"]
    return (f"Version {saved['number']} of {called(flow)} cannot be turned on from here: {saved['problem']}. Open it in Flow Builder beside version {flow['active_number']}, and turn it on there "
            f"if it is right. To have it saved again, run `save --flow \"{flow['name']}\"`.")


def stopped(error: Stop, flows: list, what: str) -> Stop:
    """The reason, and the flows nothing was sent for."""
    left = [called(f) for f in flows]
    return Stop(f"{error} I stopped there." + (" The next run looks at the org first." if isinstance(error, Unsure) else "") + (f" {what}: {'; '.join(left)}." if left else ""))


def save(args) -> int:
    plan = load(args.work)
    if args.reply is None:
        withdraw(args.work, plan, "save")
        for line in settle(args.work, plan):
            print(line, flush=True)
    # A version the org kept differently is saved again only when it is named
    waiting, again = [f for f in plan["flows"] if not f.get("saved")], [f for f in plan["flows"] if f.get("saved") and f["saved"]["problem"]]
    if not waiting and not (again and (args.flow or args.reply is not None)):
        raise Stop("\n".join(["The list has nothing left to save.", *map(trouble, again)]))
    if args.reply is None:
        flows = chosen(args.flow, [*waiting, *again]) if args.flow else waiting
        plan["asked"].update(save=save_question(flows, plan["org"]), save_flows=[f["name"] for f in flows])
        write(args.work, plan)
        print(f"{ASK}\n{plan['asked']['save']['text']}")
        return 0
    if args.flow or not plan["asked"].get("save"):
        raise Stop("Run `save` without --reply first: it prints the question the reply answers.")
    if not plainyes.is_plain(args.reply, plan["asked"]["save"]["asks"]):
        return refuse(plan["asked"]["save"], args.reply)
    org = same_org(plan)
    withdraw(args.work, plan, "save")  # one yes, one use
    flows = [f for f in [*waiting, *again] if f["name"] in plan["asked"]["save_flows"]]
    for i, flow in enumerate(flows):
        try:
            save_one(org, plan, flow, args.work)
        except Stop as error:
            raise stopped(error, flows[i + isinstance(error, Unsure):], "Not saved") from None
        print(f"{flow['number']}. {called(flow)}: saved as version {flow['saved']['number']}, off. Version {flow['active_number']} still runs."
              + (f" {trouble(flow)}" if flow["saved"]["problem"] else ""), flush=True)
    print("\nNothing was turned on. NEXT: say this, then `turn-on` prints the second question.")
    return 0


# ---- turning on ----------------------------------------------------------------------------------------------------------

def turn_on_one(org: Org, plan: dict, flow: dict, work: str) -> None:
    current(org, plan, flow)
    kept = org.version(flow["saved"]["id"])
    # Obsolete: it was on before, and the person went back to the old version
    if kept["Status"] not in ("Draft", "Obsolete") or scan.difference(corrected(org, flow), kept["Metadata"]):
        raise Stop(f"Version {flow['saved']['number']} of {called(flow)} is not as I saved it.")
    whole = org.query(f"SELECT Id, Metadata FROM FlowDefinition WHERE Id = '{flow['definition']}'", True)[0]["Metadata"]
    said, answered = "", True
    path = org.path(f"tooling/sobjects/FlowDefinition/{flow['definition']}")
    flow["turning"] = True  # ahead of the change: a run cut off here leaves word of it
    write(work, plan)
    try:
        org.rest("PATCH", path, {"Metadata": {**whole, "activeVersionNumber": flow["saved"]["number"]}})
    except Stop as error:
        said, answered = str(error), not isinstance(error, NoAnswer)
    try:
        now = next((r["ActiveVersionId"] for r in org.definitions() if r["DurableId"] == flow["definition"]), None)
    except Stop as error:
        raise Unsure(f"Turning on {called(flow)} was sent, not confirmed: the org could not be read after it ({str(error).rstrip('.')}).") from None
    on = now == flow["saved"]["id"]
    if not on and not answered:
        raise Unsure(f"Turning on {called(flow)} was sent, not confirmed: no answer came, and it is not on yet ({said.rstrip('.')}).")
    del flow["turning"]
    flow["on"] = on
    write(work, plan)
    if not on:
        raise Stop(f"{called(flow)} was not turned on. {said or 'Salesforce gave no reason.'}")


def turn_on(args) -> int:
    plan = load(args.work)
    if args.reply is None:
        withdraw(args.work, plan, "on")
        for line in settle(args.work, plan):
            print(line, flush=True)
    ready = [f for f in plan["flows"] if f.get("saved") and not f["saved"]["problem"] and not f.get("on")]
    if not ready:
        raise Stop("\n".join(["No saved version is waiting to be turned on.", *(trouble(f) for f in plan["flows"] if f.get("saved") and f["saved"]["problem"])]))
    if args.reply is None:
        flows = chosen(args.flow, ready) if args.flow else ready
        plan["asked"].update(on=on_question(flows, plan["org"]), on_flows=[f["name"] for f in flows])
        write(args.work, plan)
        print(f"{ASK}\n{plan['asked']['on']['text']}")
        return 0
    if args.flow or not plan["asked"].get("on"):
        raise Stop("Run `turn-on` without --reply first: it prints the question the reply answers.")
    if not plainyes.is_plain(args.reply, plan["asked"]["on"]["asks"]):
        return refuse(plan["asked"]["on"], args.reply)
    org = same_org(plan)
    flows = [f for f in ready if f["name"] in plan["asked"]["on_flows"]]
    withdraw(args.work, plan, "on")  # one yes, one use
    for i, flow in enumerate(flows):
        try:
            turn_on_one(org, plan, flow, args.work)
        except Stop as error:
            raise stopped(error, flows[i + isinstance(error, Unsure):], "Not turned on") from None
        print(f"{flow['number']}. {called(flow)}: version {flow['saved']['number']} is on. To go back, turn version {flow['active_number']} on in Setup, Flows.", flush=True)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Finds and fixes the org's own flows that fail on Stripe app 2.13")
    sub = parser.add_subparsers(dest="action", required=True)
    listing = sub.add_parser("list", help="read the active flows and write the plan; changes nothing")
    listing.add_argument("--target-org", required=True, help="the org's alias or username in the Salesforce CLI")
    listing.add_argument("--keep-version", action="append", metavar="FLOW", help="a flow built after the move to Stripe app 2.13: its Stripe version is left alone")
    listing.set_defaults(run=make_list)
    saving = sub.add_parser("save", help="save the new versions, off, after the first yes")
    saving.add_argument("--flow", action="append", help="only this flow (label, API name or number in the list); repeat for more")
    saving.add_argument("--reply", help="the person's reply to the question, word for word; without it the question is printed again")
    saving.set_defaults(run=save)
    turning = sub.add_parser("turn-on", help="print the second question, or turn the versions on after its yes")
    turning.add_argument("--flow", action="append", help="only this flow (label, API name or number in the list); repeat for more")
    turning.add_argument("--reply", help="the person's reply to the second question, word for word")
    turning.set_defaults(run=turn_on)
    for one in (listing, saving, turning):
        one.add_argument("--work", default=os.path.join("_audits", "stripe-flows"), help="the folder of plan.json (default: _audits/stripe-flows)")
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except Stop as error:
        print(error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
