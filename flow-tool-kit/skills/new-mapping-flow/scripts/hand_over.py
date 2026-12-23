#!/usr/bin/env python3
"""What goes with a new mapping flow's files, word for word: what in the org already does the same, the choice about it, the risk of each
matching rule, and every step and command from the files to a tested flow (issue 684).

    python3 hand_over.py <Flow_Api_Name>.flow-meta.xml [more files] --automations automations.json [--org-alias <alias>] [--runs-for <where>]

A step of the packaged conversion runs only where the form names it: for a conversion rule of the form (--runs-for Contact1), or for each row
of a Repeater or Table section (--runs-for "<the section's title>"). Say which when the form converts that record in more than one place; with
several files, <Flow_Api_Name>=<where>. It may be given more than once.

automations.json is submission_automations.py's report for this org. Without it, or when its lists could not be read or are over a day
old, nothing is handed over: whether another flow makes the same record is the first thing the person needs to know. It also stops on a
record Id written into a flow (right in one org only) and on a file that is not a draft. Nothing here changes an org, and nothing is ever
turned off by the skill: that choice is the person's. Exit 1 when something has to be fixed first. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import flowreads as fr  # noqa: E402  (beside this file)
import submission_automations as sa  # noqa: E402  (beside this file; finds the plugin's shared folder)
import flowjson  # noqa: E402  (shared/lib)
from flowreads import N, SUBMISSION, a, bare, plain  # noqa: E402

FOLDERS = {".flow-meta.xml": "flows", ".permissionset-meta.xml": "permissionsets", ".cls": "classes", ".cls-meta.xml": "classes"}
MAX_AGE = dt.timedelta(hours=24)
TEMPLATE = "{!$Record." + N + "Form_Template__r." + N
# Where a flow is chosen on the Form Template, by conversion rule, and by record when the rule is not known. A section has one setting for its rows
SETTINGS = {"Contact1": "Contact1", "Contact2": "Contact2", "Lead1": "Lead1", "Lead2": "Lead2", "Account": "Account", "Opportunity": "Opportunity", "Create Case": "Case"}
BY_OBJECT = {"Contact": "Conversion Map Flow (Contact1), or (Contact2) for a second person", "Lead": "Conversion Map Flow (Lead1), or (Lead2) for a second person",
             **{o: f"Conversion Map Flow ({o})" for o in ("Account", "Opportunity", "Case", "CampaignMember", "Order")}}
ROW_OBJECTS = ("Contact", "Lead", "Case")
NAMES, REACH = {"FirstName", "LastName", "Name"}, {"Email", "Phone", "MobilePhone", "PersonEmail", "HomePhone"}


# ---------------------------------------------------------------- what already does the same
def makes(seen: dict) -> list[str]:
    """The objects a flow creates, its packaged save step's included, the submission's own rows left out."""
    found = [w["object"] for w in seen["writes"] if w["does"] == "creates"] + [sa.packaged_step(s) for s in seen["subflows"]]
    return [o for o in dict.fromkeys(found) if o and not o.startswith(N + "Form_Submission")]


def converts(name: str, seen: dict) -> str | None:
    """The record a step of the conversion is for: by the package's naming, or the only one it makes."""
    found, made = sa.STEP.search(name), makes(seen)
    return found[1].replace("Campaign_Member", "CampaignMember") if found else made[0] if len(made) == 1 else None


def title(place: dict) -> str:
    return f"each row of {place['section']}" if place["section"] else f"the form's rule {place['rule']}"


def runs_for(report: dict, name: str, seen: dict, given: list[str]) -> tuple[list[dict], str | None]:
    """(the places on the form a step of the conversion runs in, what is wrong with how that was said). No place and nothing wrong: the form
    has no rule for it yet, or was not read."""
    if not seen["step"]:
        return [], None
    places, obj = report.get("places") or [], converts(name, seen)
    if not given:
        there = [p for p in places if p["flow"] == name]
        possible = there or [p for p in places if p["object"] == obj or not obj and p["object"] in makes(seen)]
        if len(possible) > 1 and not there:
            return [], (f"{name} can run in {len(possible)} places on this form, and which one decides where it is chosen and what else makes the same record. Run this again with "
                        "--runs-for and one of: " + ", ".join(f'"{p["section"] or p["rule"]}" ({title(p)})' for p in possible) + ".")
        # The step reads the other person's answers too: that the form has only one rule for a person does not say the step is for that one
        others = {f"Contact{n}" for n in "12" if any(bare(f) == f"Contact{n}_Last_Name__c" for f in seen["references"])} - {p["rule"].replace("Lead", "Contact") for p in possible}
        if others and not there and possible and obj in ("Contact", "Lead") and not possible[0]["section"]:
            return [], (f"{name} reads the answers of {' and '.join(sorted(others))} too, so whether it is for {title(possible[0])} is not certain. Run this again with --runs-for and "
                        f"the rule it is for (Contact1, Contact2) or the title of the Repeater or Table section whose rows it converts.")
        return possible, None
    out = []
    for where in given:
        found = [p for p in places if (p["section"] or p["rule"]).lower() == where.lower()]
        rule = next((r for r in SETTINGS if r.lower() == where.lower()), None)
        section = next((s for s in report.get("sections") or [] if str(s).lower() == where.lower()), where if not report.get("template") else None)
        if not found and not rule and not section:
            known = [*SETTINGS, *(f'"{s}"' for s in report.get("sections") or [])]
            return [], f"--runs-for {where}: the form has no rule and no Repeater or Table section of that name. Use one of: {', '.join(known)}."
        out += found or [{"rule": rule, "value": rule, "section": None if rule else section, "object": sa.RULE_OBJECTS.get(rule, obj), "flow": None, "on": False}]
    return out, None


def another_record(place: dict, own: list[dict], seen: dict, obj: str, step_for: str | None) -> bool:
    """Whether what a place on the form makes is by design another record than the new step's: the second person, or another section's rows. Not so
    when the step makes this record beside the one it is for, or fills it from that person's answers."""
    if obj != step_for or not own:
        return False
    person = re.search(r"\d$", place["rule"])
    read = {str(source) for w in seen["writes"] if w["object"] == obj for source in w["fields"].values()}
    return bool(place["section"]) or not (person and any(f"Contact{person[0]}_" in source for source in read))


def overlaps(report: dict, name: str, seen: dict, own: list[dict] = ()) -> tuple[list[dict], list[str]]:
    """(what else in the org creates a record this flow creates, from the same submission; what goes on beside it for another record). The flow's
    own earlier version is not one, and neither is what runs today in the one place the new step takes over."""
    out, beside = [], []
    for obj in makes(seen):
        for entry in sa.makers(report, obj):
            if bare(entry["name"]).split("__")[-1] == name:
                continue
            at = [p for p in report.get("places") or [] if p["on"] and (
                (p["rule"], p["section"]) == (entry["name"], entry.get("section")) if entry["kind"] == "rule" else p["flow"] == entry["name"])]
            left = [p for p in at if p not in own]
            if at and seen["step"]:
                left = [p for p in left if not another_record(p, own, seen, obj, converts(name, seen))]
                beside += [f"{title(p)[:1].upper() + title(p)[1:]} goes on making its own {plain(obj)}, for another record than this flow's." for p in at
                           if p not in own and p not in left]
                if not left:
                    continue
            links = [f for w in entry["writes"] if w["does"] == "updates" and w["object"] == SUBMISSION for f in w["fields"]]
            out.append({"object": obj, "entry": entry, "places": left, "shared": [f for f in links if f in seen["references"]]})
    return out, list(dict.fromkeys(beside))


def condition(report: dict, step: bool, on: str | None = SUBMISSION) -> str:
    """The change that keeps the other flow off this form, in words that hold in every org: a setting of the template the package has, as
    read from this org. Never the template's Id, which is another one in each org, and never its title, which anyone can rename."""
    has = {bare(f) for f in report.get("carries") or []}
    if on not in (SUBMISSION, None):
        return (f"add a Decision as its first step on a setting of the form, read through the {plain(on)}'s lookup to its Form Submission and that submission's Form Template: "
                "Conversion Type, Data Conversion Tag(s) or a checkbox of your own. No template Id (another one in each org) and no template title (anyone can rename it).")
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
    if found["places"]:  # a place on the form runs it: the form's own setting is the change, whichever flow that is
        change, how = " and ".join(f"set Conversion Rule to Bypass on the section {p['section']}" if p["section"] else
                                   f"take {p['rule']} out of Conversion Rules on the Form Template" for p in found["places"]) + f", so only {label} makes the {noun}", ""
        change = change[:1].upper() + change[1:]
        off = f"Leave {label} off, and keep the conversion rule"
    elif entry["changeable"] or entry.get("overridable"):
        where = "" if entry["changeable"] else " in an override of it (Save As, flow override)"
        change = "Change it so it leaves this form's submissions alone"
        how = f"How to change it{where}: {condition(report, step, entry['on'])}" if entry["kind"] == "flow" else "How to change it: in its code, by the same setting of the form, never by a record Id."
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
            made, looks = plain(w["object"]), " and ".join(a(plain(o)) for o in w.get("looks") or [])
            out.append(f"{plain(w['element'])} creates {a(made)} and looks for none itself. The flow looks for {looks} first: anyone not found that way gets another {made}."
                       if looks else f"{plain(w['element'])} creates {a(made)} with no matching at all: someone who submits twice, or is in the org already, gets another one.")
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


def point(name: str, seen: dict, own: list[dict]) -> list[str]:
    """How the form is told to run a step: the Form Template's setting for a rule of its own, the section's for its rows. The package reads each
    from its own place (FlowApiName_Contact1__c and the like on the template, FlowApiName_Related__c on the section), never one for the other."""
    value = f"Enter exactly {name}, save, then edit only its Label to a friendly name."

    def on_template(field: str, rule: str | None = None, on: bool = True) -> str:
        return (f"Point the form at it: Setup, Object Manager, Form Template, Fields, {field}, Values, New. {value} On the Form Template, choose that label in the same field."
                + ("" if on else f" It runs only on a form that converts: Conversion Type other than Bypass, and {rule} in Conversion Rules."))

    def on_section(section: str, rule: str | None, on: bool = True) -> str:
        under = rule or "the rule its rows convert under (Contact2 for rows of people)"
        return (f"Point {section} at it: Setup, Object Manager, Form Template Page Section, Fields, Conversion Map Flow, Values, New. {value} Then in the same object's Field "
                f"Dependencies, Conversion Rule and Conversion Map Flow, Edit, include the value under {under}. In Form Builder, in the section's settings, Conversion Rules, choose "
                f"Conversion Rule {under}, then that label in Conversion Map Flow. A flow chosen on the Form Template does not run for a section's rows."
                + ("" if on else " It runs only on a form that converts: Conversion Type other than Bypass."))

    if own:
        return [on_section(f"the section {p['section']}", p["value"], p["on"]) if p["section"] else on_template(f"Conversion Map Flow ({SETTINGS[p['rule']]})", p["rule"], p["on"]) for p in own]
    obj = converts(name, seen)
    if obj not in BY_OBJECT:
        return [f"Have the conversion run it: the package has no setting for {'this record' if not obj else a(plain(obj))}, so your own copy of the conversion controller calls it "
                "(references/new-object-rule.md), chosen on the Form Template in Conversion Map Flow (Controller)."]
    if obj not in ROW_OBJECTS:
        return [on_template(BY_OBJECT[obj])]
    return [f"For the {plain(obj)} of the form itself. {on_template(BY_OBJECT[obj])}\n   For the rows of a Repeater or Table section instead. {on_section('the section', None)}"]


def expected(flows: list[tuple[str, dict, dict]], made: str | None) -> tuple[bool, str]:
    """(whether the flow looks for the record it makes, what two submissions by one person should leave). A step that looks for something else says
    nothing about that by itself."""
    if not made:
        return False, "Then look at the records"
    noun, seen = plain(made), next(seen for _, _, seen in flows if made in makes(seen))
    creates = [w for w in seen["writes"] if w["does"] == "creates" and w["object"] == made]
    saves = [s for s in seen["subflows"] if sa.packaged_step(s) == made]
    if all(w["check"] for w in creates) and (not saves or made in sa.MATCHED):
        return True, f"Expect one {noun}, not two"
    looks = [a(plain(o)) for o in dict.fromkeys(o for w in creates for o in w.get("looks") or [])]
    looks += [f"whatever {s} finds" for s in seen["subflows"] if sa.packaged_step(s) is None]
    if looks:
        return False, (f"It looks for {' and '.join(looks)}, and for no {noun} itself: expect one {noun} when what it finds the second time leads to the first one's, and two when "
                       "it does not")
    return False, f"Expect two, one a submission, since it matches nothing; more means something else makes {a(noun)} too"


def steps(files: list[pathlib.Path], flows: list[tuple[str, dict, dict]], found: bool, alias: str, own: dict[str, list[dict]]) -> str:
    places = [place(f) for f in files]
    folders = " ".join(dict.fromkeys(p.rpartition("/")[0] for p in places))
    out = ["1. In a terminal with the Salesforce CLI, make a project (skip this in a Salesforce project you have) and put the files in it:",
           "```bash", "sf project generate --name form-mapping", "cd form-mapping", f"mkdir -p {folders}", "```"]
    out += [f"   - {f.name} goes in {p.rpartition('/')[0]}/" for f, p in zip(files, places)]
    out += ["2. Sign in to the org (skip this when the CLI has it already):", "```bash", f"sf org login web --alias {alias}", "```",
            "3. See whether the org has a flow of this name already, in a folder of its own (\"cannot be found\" means it has none). Compare before you go on, so nobody's change is written over:",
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
            for text in point(name, seen, own[name]):
                out.append(f"{number}. {text}")
                number += 1
    made = next((o for _, _, seen in flows for o in makes(seen)), None)
    matched, expect = expected(flows, made)
    out.append(f"{number}. Test it: submit the form twice with the same invented person and the email pat.sample@example.org. {expect}{':' if made in ('Contact', 'Lead') else '.'}")
    if made in ("Contact", "Lead"):
        out += ["```bash", f"sf data query --query \"SELECT Id, Name, CreatedDate, CreatedBy.Name FROM {made} WHERE Email = 'pat.sample@example.org'\" --target-org {alias}", "```"]
        out += ["   Then submit once more with another first name and the same email, to see what the matching does with two people who share one."] if matched else []
    first = "first choose the earlier value (Default) again where the form or section names it, since a conversion stops at a flow that is off. Then " if any(
        seen["step"] for _, _, seen in flows) else ""
    out.append(f"To undo it: {first}Setup, Flows, open {' and '.join(m.get('label') or n for n, m, _ in flows)}, Deactivate. Records it made stay.")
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


def hand_over(report: dict, files: list[pathlib.Path], alias: str = "<org-alias>", now: dt.datetime | None = None, runs: list[str] = ()) -> tuple[list[str], str]:
    """(what has to be fixed first, the hand-over's words)."""
    flows = [(name, metadata, fr.read(metadata)) for name, metadata in (flowjson.read(f) for f in files if f.name.endswith(".flow-meta.xml"))]
    if not flows:
        raise ValueError("name the new flow's .flow-meta.xml")
    wrong = problems(report, flows, now or dt.datetime.now(dt.timezone.utc))
    own: dict[str, list[dict]] = {}
    step_names = [name for name, _, seen in flows if seen["step"]]
    said = [(flow, where) if where and flow in step_names else (step_names[0] if len(step_names) == 1 else None, r) for r in runs for flow, _, where in [r.partition("=")]]
    if any(flow is None for flow, _ in said):
        wrong.append(f"--runs-for: say which flow it is for, as <Flow_Api_Name>=<where> ({', '.join(step_names) or 'none of these flows is a step of the conversion'}).")
    for name, _, seen in flows:
        own[name], problem = runs_for(report, name, seen, [where for flow, where in said if flow == name])
        wrong += [problem] if problem else []
    found, beside = [], []
    for name, metadata, seen in flows:
        same, others = overlaps(report, name, seen, own[name])
        found += [(o, seen["step"], metadata.get("label") or name) for o in same]
        beside += others
    unread = report["not_read"]
    out = ["## What already runs"]
    for obj in dict.fromkeys(o for _, _, seen in flows for o in makes(seen)):
        out.append(sa.today(report, obj))
    out += list(dict.fromkeys(beside))
    if found:
        out += ["", "\n\n".join(choice(n, o, report, step, label) for n, (o, step, label) in enumerate(found, 1))]
    if unread:
        out += ["", "Not read, so check each before the new flow is turned on:"] + [f"- {n['name']}: {n['why']}" for n in unread]
    risks = [line for _, _, seen in flows for line in matching(report, seen)]
    out += ["", "## Who can be matched wrongly"] + ([f"- {r}" for r in dict.fromkeys(risks)] or ["- Nothing is matched: the flow makes and updates no record by what was answered."])
    out += ["", "## From the files to a tested flow", steps(files, flows, bool(found), alias, own)]
    return wrong, "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="What goes with a new mapping flow's files: overlaps, matching risks, and the exact steps")
    parser.add_argument("files", nargs="+", help="the new flow's .flow-meta.xml, and any file that deploys with it")
    parser.add_argument("--automations", required=True, help="submission_automations.py's report for this org")
    parser.add_argument("--org-alias", default="<org-alias>", help="the Salesforce CLI's name for the org, when it is known")
    parser.add_argument("--runs-for", action="append", default=[], metavar="WHERE", help="where a step of the conversion runs: a rule of the form (Contact1) or a "
                        "Repeater or Table section's title; <Flow_Api_Name>=<where> with several files")
    args = parser.parse_args(argv)
    try:
        wrong, words = hand_over(sa.load(args.automations), [pathlib.Path(f) for f in args.files], args.org_alias, runs=args.runs_for)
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
