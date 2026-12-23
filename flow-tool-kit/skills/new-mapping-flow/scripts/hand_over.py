#!/usr/bin/env python3
"""What goes with a new mapping flow's files, word for word: what in the org already does the same, the choice about it, the risk of each
matching rule, and every step and command from the files to a tested flow (issue 684).

    python3 hand_over.py <Flow_Api_Name>.flow-meta.xml [more files] --automations automations.json [--org-alias <alias>]

automations.json is submission_automations.py's report for this org. Without it, or when its lists could not be read or are over a day
old, nothing is handed over: whether another flow makes the same record is the first thing the person needs to know. It also stops on a
record Id written into a flow (right in one org only) and on a file that is not a draft. Nothing here changes an org, and nothing is ever
turned off by the skill: that choice is the person's. Exit 1 when something has to be fixed first. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import flowreads as fr  # noqa: E402  (beside this file)
import submission_automations as sa  # noqa: E402  (beside this file; finds the plugin's shared folder)
import flowjson  # noqa: E402  (shared/lib)
from flowreads import N, SUBMISSION, a, bare, plain  # noqa: E402

FOLDERS = {".flow-meta.xml": "flows", ".permissionset-meta.xml": "permissionsets", ".cls": "classes", ".cls-meta.xml": "classes"}
MAX_AGE = dt.timedelta(hours=24)
TEMPLATE = "{!$Record." + N + "Form_Template__r." + N
NAMES, REACH = {"FirstName", "LastName", "Name"}, {"Email", "Phone", "MobilePhone", "PersonEmail", "HomePhone"}


# ---------------------------------------------------------------- what already does the same
def makes(seen: dict) -> list[str]:
    """The objects a flow creates, its packaged save step's included, the submission's own rows left out."""
    found = [w["object"] for w in seen["writes"] if w["does"] == "creates"] + [sa.packaged_step(s) for s in seen["subflows"]]
    return [o for o in dict.fromkeys(found) if o and not o.startswith(N + "Form_Submission")]


def overlaps(report: dict, name: str, seen: dict) -> list[dict]:
    """What else in the org creates a record this flow creates, from the same submission. The flow's own earlier version is not one, and
    neither is the form's conversion rule when the new flow is the step that rule runs."""
    out = []
    for obj in makes(seen):
        for entry in sa.makers(report, obj):
            if bare(entry["name"]).split("__")[-1] == name or entry["kind"] == "rule" and seen["step"]:
                continue
            links = [f for w in entry["writes"] if w["does"] == "updates" and w["object"] == SUBMISSION for f in w["fields"]]
            out.append({"object": obj, "entry": entry, "shared": [f for f in links if f in seen["references"]]})
    return out


def condition(report: dict, step: bool) -> str:
    """The change that keeps the other flow off this form, in words that hold in every org: a setting of the template the package has, as
    read from this org. Never the template's Id, which is another one in each org, and never its title, which anyone can rename."""
    has = {bare(f) for f in report.get("carries") or []}
    why = "It carries to every org: no template Id (another one in each org) and no template title (anyone can rename it)."
    if step and "Conversion_Type__c" in has:
        return (f"add a Decision as its first step that goes on only when {TEMPLATE}Conversion_Type__c}} equals Bypass. It then leaves alone every form that "
                f"converts through Flow Tool Kit, this one included, and a submission with no Form Template. {why}")
    if "Data_Conversion_Tag_s__c" in has:
        return ("add a value for this form to the picklist value set Data Conversion Tag(s) (Setup, Picklist Value Sets), choose it in Data Conversion Tag(s) on the "
                f"Form Template, and add a Decision as its first step that goes on only when a Boolean formula is true: NOT(INCLUDES({TEMPLATE}"
                f"Data_Conversion_Tag_s__c}}, '<the value>')). {why} The value and the template's setting go to each org with the flow.")
    return ("add a Decision as its first step on a setting of your own: a checkbox on Form Template, or a custom metadata value. This org's Form Template shows neither "
            f"Conversion Type nor Data Conversion Tag(s) to this user. {why}")


def choice(number: int, found: dict, report: dict, step: bool, label: str) -> str:
    entry, noun = found["entry"], plain(found["object"])
    named = entry["label"] + (f" ({entry['name']})" if entry["kind"] == "flow" else "")
    risk = (f"Both read {', '.join(map(plain, found['shared']))}, so the second may update the first one's {noun} instead of making another: the test below shows which."
            if found["shared"] else f"With both on, one submission can make two {noun}s.")
    if entry["kind"] == "rule":
        change, how = f"Take {entry['name']} out of Conversion Rules on the Form Template, so only {label} makes the {noun}", ""
        off = f"Leave {label} off, and keep the conversion rule"
    elif entry["changeable"] or entry.get("overridable"):
        where = "" if entry["changeable"] else " in an override of it (Save As, flow override)"
        change = "Change it so it leaves this form's submissions alone"
        how = f"How to change it{where}: {condition(report, step)}" if entry["kind"] == "flow" else "How to change it: in its code, by the same setting of the form, never by a record Id."
        off = "Turn it off: it then stops for every form that uses it"
    else:
        change, how = f"Leave {label} off until {entry['owner']} can be set to skip this form: its contents cannot be changed here", ""
        off = "Turn it off: it then stops for every form that uses it"
    named = named[:1].lower() + named[1:] if entry["kind"] != "flow" else named
    return (f"{number}. What should happen to {named}? {risk}\n   A. {change} (recommended)\n   B. {off}\n   C. Keep both on\n   Other: ...\n"
            "   Additional information (optional): ..." + (f"\n\n{how}" if how else ""))


# ---------------------------------------------------------------- the risk of each matching rule
def risk(obj: str, fields, close: bool = False) -> str:
    """What a match on these fields gets wrong, both ways."""
    names, noun = set(map(bare, fields)), plain(obj)
    by, person = " and ".join(map(plain, dict.fromkeys(fields))), obj in ("Contact", "Lead")
    if not person:
        return f"two different {noun} records with the same {by} are taken as one, and the second one's answers go onto the first; a different spelling makes a second record"
    if names <= REACH:
        return (f"two people who share {a(by.lower())} (a couple, a parent and a child, an office inbox) are taken as one, and the second person's answers go onto the "
                f"first one's {noun}; a person who uses a new one gets a second {noun}")
    if names <= NAMES:
        return (f"two different people with the same {by.lower()} are taken as one, and the second person's answers go onto the first one's {noun}; a nickname or a "
                f"different spelling makes a second {noun}")
    text = (f"two people with the same {by} (a parent and a child with one name and a shared inbox) are taken as one, and the second person's answers go onto the first "
            f"one's {noun}; a nickname, a different spelling or a new address makes a second {noun}")
    return text + ("; it also takes close spellings as the same, so similar people can be taken as one" if close else "")


def matching(report: dict, seen: dict) -> list[str]:
    """One line for every rule the new flow matches a person or a record by, whoever it is for."""
    out, targets = [], set(makes(seen)) | {w["object"] for w in seen["writes"] if w["does"] == "updates"}
    items = report.get("matching_fields") or {}
    for m in seen["matches"]:
        if m["object"] not in targets or m["object"].startswith(N):
            continue
        several = " When several match it takes the first one it finds." if m["first_only"] else ""
        each = m["fields"] if m["any"] else [m["fields"]]
        text = "; or ".join(risk(m["object"], [f] if isinstance(f, str) else f) for f in each)
        out.append(f"{m['label']} matches {a(plain(m['object']))} on {(' or ' if m['any'] else ' and ').join(map(plain, m['fields']))}: {text}.{several}")

    def ruled(who: str, obj: str, rules: list[str], confident) -> None:
        for rule in rules:
            found = items.get(rule.split("__")[-1]) or []
            if found:
                what = risk(obj, [i["field"] for i in found], any(i.get("how") not in (None, "Exact") for i in found))
            elif rule.startswith("Standard_"):
                what = (f"it is Salesforce's own rule, which takes close names, emails, phones and addresses as the same, so relatives and people with similar names can be "
                        f"taken as one, and the second one's answers go onto the first one's {plain(obj)}")
            else:
                what = "the fields it compares could not be read. Open it in Setup, Matching Rules, before the flow is turned on"
            after = {True: " When several match, the closest one is updated.", False: " When several match, nothing is written until someone picks one."}.get(confident, "")
            out.append(f"{who}: the matching rule {rule} finds the {plain(obj)}: {what}.{after}")

    steps = [sa.packaged_step(s) for s in seen["subflows"]] if seen["step"] else []
    for d in seen["duplicate_checks"]:
        if d["rules"]:
            ruled(d["label"], d["object"] or "Contact", d["rules"], None)
    by_template = {d["object"] for d in seen["duplicate_checks"] if d["from_template"]} | {s for s in steps if s in sa.MATCHED}
    for obj in sorted(o for o in by_template if o):
        settings = [m for m in report.get("matching") or [] if m["object"] == obj]
        if not settings:
            out.append(f"The {plain(obj)} is matched by the matching rules set on the form, and those were not read: run submission_automations.py with --template, "
                       "then this again, before the flow is turned on.")
        for m in settings:
            if m["rules"]:
                ruled(m["who"][:1].upper() + m["who"][1:], obj, m["rules"], m["most_confident"])
            elif not m["section"]:
                out.append(f"{m['who'][:1].upper() + m['who'][1:]}: no matching rule is chosen for the {plain(obj)}, so a match by any of the org's active duplicate rules "
                           "counts, whatever it compares.")
    for w in seen["writes"]:
        if w["does"] == "creates" and not w["check"] and not w["object"].startswith(N) and w["object"] in ("Contact", "Lead", "Account"):
            out.append(f"{plain(w['element'])} creates {a(plain(w['object']))} with no matching at all: someone who submits twice, or is in the org already, gets another one.")
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- the files, and the steps
def place(path: pathlib.Path) -> str:
    """Where a file goes in a Salesforce project."""
    parts = path.parts
    if "objects" in parts:
        return "force-app/main/default/" + "/".join(parts[len(parts) - 1 - parts[::-1].index("objects"):])
    folder = next((f for end, f in FOLDERS.items() if path.name.endswith(end)), None)
    if not folder:
        raise ValueError(f"{path.name}: give it with its folder (objects/<Object>/fields/...), so where it goes is known")
    return f"force-app/main/default/{folder}/{path.name}"


def steps(files: list[pathlib.Path], flows: list[tuple[str, dict, dict]], found: bool, alias: str) -> str:
    places = [place(f) for f in files]
    folders = " ".join(dict.fromkeys(p.rpartition("/")[0] for p in places))
    out = ["1. In a terminal with the Salesforce CLI, make a project (skip this in a Salesforce project you have) and put the files in it:",
           "```bash", "sf project generate --name form-mapping", "cd form-mapping", f"mkdir -p {folders}", "```"]
    out += [f"   - {f.name} goes in {p.rpartition('/')[0]}/" for f, p in zip(files, places)]
    out += ["2. Sign in to the org (skip this when the CLI has it already):", "```bash", f"sf org login web --alias {alias}", "```",
            "3. See whether the org has a flow of this name already, in a folder of its own. Compare before you go on, so nobody's change is written over:",
            "```bash", *(f'sf project retrieve start --metadata "Flow:{name}" --output-dir org-copy --target-org {alias}' for name, _, _ in flows), "```",
            "4. Deploy the files together. The flow arrives as a draft, so nothing runs yet:",
            "```bash", "sf project deploy start " + " ".join(f"--source-dir {p}" for p in places) + f" --target-org {alias}", "```"]
    number = 5
    if found:
        out.append(f"{number}. Make the change chosen above first, before the new flow is on. I turn nothing off myself.")
        number += 1
    for name, metadata, seen in flows:
        out.append(f"{number}. Turn it on: Setup, Flows, {metadata.get('label') or name}, open the version, Activate.")
        number += 1
        if seen["step"]:
            obj = (makes(seen) or ["Contact"])[0]
            field = {"Contact": "Conversion Map Flow (Contact1), or (Contact2) for a second person", "Lead": "Conversion Map Flow (Lead1)"}.get(obj, f"Conversion Map Flow ({plain(obj)})")
            out.append(f"{number}. Point the form at it: Setup, Object Manager, Form Template, Fields, {field}, Values, New. Enter exactly {name}, save, then edit only its Label to a "
                       "friendly name. On the Form Template, choose that label in the same field.")
            number += 1
    made = next((o for _, _, seen in flows for o in makes(seen)), None)
    matched = any(seen["matches"] or seen["duplicate_checks"] or seen["subflows"] for _, _, seen in flows)
    expect = "Then look at the records:" if not made else f"Expect one {plain(made)}, not two:" if matched else f"Expect two, one a submission, since it matches nothing; more means something else makes a {plain(made)} too:"
    out.append(f"{number}. Test it: submit the form twice with the same invented person and the email pat.sample@example.org. {expect}")
    if made in ("Contact", "Lead"):
        out += ["```bash", f"sf data query --query \"SELECT Id, Name, CreatedDate, CreatedBy.Name FROM {made} WHERE Email = 'pat.sample@example.org'\" --target-org {alias}", "```"]
        out += ["   Then submit once more with another first name and the same email, to see what the matching does with two people who share one."] if matched else []
    out.append(f"To undo it: Setup, Flows, open {' and '.join(m.get('label') or n for n, m, _ in flows)}, Deactivate. Records it made stay.")
    return "\n".join(out)


def problems(report: dict, flows: list[tuple[str, dict, dict]], now: dt.datetime) -> list[str]:
    out = [f"What runs in the org today is not known: {p} Run submission_automations.py again." for p in report["problems"]]
    taken = dt.datetime.fromisoformat(report["taken_at"])
    if now - taken > MAX_AGE:
        out.append("The read of what runs in the org is over a day old: run submission_automations.py again.")
    for name, metadata, _ in flows:
        ids = sorted(fr.org_ids({k: v for k, v in metadata.items() if k != "description"}))
        if ids:
            out.append(f"{name} has a record Id written into it ({', '.join(ids)}), which is another one in every other org. Use a setting that carries instead: "
                       f"{TEMPLATE}Conversion_Type__c}}, Data Conversion Tag(s), a record type's DeveloperName or a custom metadata value.")
        if metadata.get("status") != "Draft":
            out.append(f"{name} says {metadata.get('status') or 'no status'}: set <status>Draft</status>, so the deploy cannot turn it on before the choice is made.")
    return out


def hand_over(report: dict, files: list[pathlib.Path], alias: str = "<org-alias>", now: dt.datetime | None = None) -> tuple[list[str], str]:
    """(what has to be fixed first, the hand-over's words)."""
    flows = [(name, metadata, fr.read(metadata)) for name, metadata in (flowjson.read(f) for f in files if f.name.endswith(".flow-meta.xml"))]
    if not flows:
        raise ValueError("name the new flow's .flow-meta.xml")
    wrong = problems(report, flows, now or dt.datetime.now(dt.timezone.utc))
    found = [(o, seen["step"], metadata.get("label") or name) for name, metadata, seen in flows for o in overlaps(report, name, seen)]
    unread = report["not_read"]
    out = ["## What already runs"]
    for obj in dict.fromkeys(o for _, _, seen in flows for o in makes(seen)):
        out.append(sa.today(report, obj))
    if found:
        out += ["", "\n\n".join(choice(n, o, report, step, label) for n, (o, step, label) in enumerate(found, 1))]
    if unread:
        out += ["", "Not read, so check each before the new flow is turned on:"] + [f"- {n['name']}: {n['why']}" for n in unread]
    risks = [line for _, _, seen in flows for line in matching(report, seen)]
    out += ["", "## Who can be matched wrongly"] + ([f"- {r}" for r in dict.fromkeys(risks)] or ["- Nothing is matched: the flow makes and updates no record by what was answered."])
    out += ["", "## From the files to a tested flow", steps(files, flows, bool(found), alias)]
    return wrong, "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="What goes with a new mapping flow's files: overlaps, matching risks, and the exact steps")
    parser.add_argument("files", nargs="+", help="the new flow's .flow-meta.xml, and any file that deploys with it")
    parser.add_argument("--automations", required=True, help="submission_automations.py's report for this org")
    parser.add_argument("--org-alias", default="<org-alias>", help="the Salesforce CLI's name for the org, when it is known")
    args = parser.parse_args(argv)
    try:
        wrong, words = hand_over(sa.load(args.automations), [pathlib.Path(f) for f in args.files], args.org_alias)
    except (OSError, ValueError) as error:
        print(f"hand_over: {error}", file=sys.stderr)
        return 1
    if wrong:
        print("Fix first, then run this again. Hand nothing over yet:\n" + "\n".join(f"- {w}" for w in wrong))
        return 1
    print(words)
    return 0


if __name__ == "__main__":
    sys.exit(main())
