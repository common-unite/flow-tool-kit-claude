#!/usr/bin/env python3
"""What goes with a recommendation to convert, word for word: what in the org already does the same, the choice about it, the risk of each
match, and every step and command to a tested form (issues 684, 703). For a new flow's files, and for the packaged conversion alone:

    python3 hand_over.py <Flow_Api_Name>.flow-meta.xml [more files] --automations automations.json [--org-alias <alias>] [--runs-for <where>]
    python3 hand_over.py --packaged Contact1 --packaged Contact2 --automations automations.json [--org-alias <alias>]

--packaged is each value the form's Conversion Rules get, or keep ("Contact1 👉 Set Mailing Address" too), or a Repeater or Table section whose
rows convert ("<the section's title>=Contact2" when it has no rule yet). A flow of the org's own that has to leave this form alone comes changed,
as a file in changed/ beside the report, a draft like the new ones.

A step of the packaged conversion runs only where the form names it: for a conversion rule of the form (--runs-for Contact1), or for each row
of a Repeater or Table section (--runs-for "<the section's title>", or its name in the report or its record Id when another section, or a rule, is
called the same). Say which when the form converts that record in more than one place; with several files, <Flow_Api_Name>=<where>. It may be
given more than once.

automations.json is submission_automations.py's report for this org. Without it, or when its lists could not be read or are over a day
old, nothing is handed over: whether another flow makes the same record is the first thing the person needs to know. It also stops on a
record Id written into a flow (right in one org only) and on a file that is not a draft. Nothing here changes an org, and nothing is ever
turned off by the skill: that choice is the person's. Exit 1 when something has to be fixed first. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import copy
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
HOLDS = {"Contact1": "Contact_1__c", "Contact2": "Contact_2__c", "Lead1": "Lead_1__c", "Lead2": "Lead_2__c", "Account": "Account__c", "Opportunity": "Opportunity__c",
         "Create Case": "Case__c"}  # the submission's lookup a rule fills: a rule updates the record that is there already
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


def not_yet(section: dict | None, obj: str | None, rule: str | None = None, name: str | None = None) -> dict:
    """A place on the form that converts nothing today: a rule that is not chosen, or a section with no conversion rule."""
    return {"rule": rule, "value": rule, "section": section["name"] if section else name, "object": sa.RULE_OBJECTS.get(rule, obj), "flow": None, "on": False}


def called(places: list[dict], report: dict) -> str:
    """What --runs-for takes for each of these places, each of them naming one place only."""
    titles = {sa.same(s["title"]) for s in report.get("sections") or []}
    return ", ".join(dict.fromkeys(f'"{title(p)}"' if not p["section"] and sa.same(p["rule"]) in titles else f'"{p["section"] or p["rule"]}" ({title(p)})' for p in places))


def one_place(report: dict, where: str, obj: str | None) -> tuple[list[dict], str | None]:
    """(the one place --runs-for names, what is wrong with it). A name two places have picks neither (issue 699)."""
    places, sections, key = report.get("places") or [], report.get("sections") or [], sa.same(where)
    rule = next((r for r in SETTINGS if key in (sa.same(r), sa.same(title({"rule": r, "section": None})))), None)
    named = [s for s in sections if where.strip() in (s["id"], str(s["id"])[:15], s["record"]) or sa.same(s["name"]) == key] or [
        s for s in sections if sa.same(s["title"]) == key]  # "the form's rule Account" is no section's title, so it is always the rule
    if len(named) + bool(rule) > 1:
        either = [f'"{title({"rule": rule, "section": None})}"'] if rule else []
        return [], (f"--runs-for {where}: {len(named) + bool(rule)} places on this form are called that, and the step runs in one of them. Run this again with --runs-for and one of: "
                    + ", ".join(either + [f'"{s["name"]}"' for s in named]) + ".")
    if named:
        return [p for p in places if p["section"] == named[0]["name"]] or [not_yet(named[0], obj)], None
    if rule:
        return [p for p in places if not p["section"] and p["rule"] == rule] or [not_yet(None, obj, rule)], None
    if not report.get("template"):  # the form was not read, so the section is taken by the title that was given
        return [not_yet(None, obj, name=where)], None
    known = [*SETTINGS, *(f'"{s["name"]}"' for s in sections)]
    return [], f"--runs-for {where}: the form has no rule and no Repeater or Table section of that name. Use one of: {', '.join(known)}."


def runs_for(report: dict, name: str, seen: dict, given: list[str]) -> tuple[list[dict], str | None]:
    """(the places on the form a step of the conversion runs in, what is wrong with how that was said). No place and nothing wrong: the form
    has no rule for it yet, or was not read."""
    if not seen["step"]:
        return [], None
    places, obj = report.get("places") or [], converts(name, seen)
    if not given:
        there = [p for p in places if p["flow"] == name]
        possible = there or [p for p in places if p["object"] == obj or not obj and p["object"] in makes(seen)]
        if possible and not there and obj in ROW_OBJECTS and not any(re.match(r"Contact\d_", bare(f)) for f in seen["references"]):
            possible = possible + [not_yet(s, obj) for s in report.get("sections") or [] if not s["converts"]]  # nothing in the step says it is for the form's own person
        if len({(p["rule"], p["section"]) for p in possible}) > 1 and not there:
            return [], (f"{name} can run in {len(possible)} places on this form, and which one decides where it is chosen and what else makes the same record. Run this again with "
                        f"--runs-for and one of: {called(possible, report)}.")
        # The step reads the other person's answers too: that the form has only one rule for a person does not say the step is for that one
        others = {f"Contact{n}" for n in "12" if any(bare(f) == f"Contact{n}_Last_Name__c" for f in seen["references"])} - {p["rule"].replace("Lead", "Contact") for p in possible}
        if others and not there and possible and obj in ("Contact", "Lead") and not possible[0]["section"]:
            return [], (f"{name} reads the answers of {' and '.join(sorted(others))} too, so whether it is for {title(possible[0])} is not certain. Run this again with --runs-for and "
                        f"the rule it is for (Contact1, Contact2) or the title of the Repeater or Table section whose rows it converts.")
        return possible, None
    out = []
    for where in given:
        found, wrong = one_place(report, where, obj)
        if wrong:
            return [], wrong
        out += [p for p in found if p not in out]
    return out, None


def packaged(report: dict, given: list[str]) -> tuple[list[tuple[str, dict, dict]], dict[str, list[dict]], list[str]]:
    """(a step for each object the packaged conversion makes, read as a flow that calls the package's own save is; the places each runs in; what is
    wrong with how they were said)."""
    own, wrong = {}, []
    for text in given:
        where, _, under = (part.strip() for part in text.partition("="))
        base = next((r for r in SETTINGS if where == r or where.startswith(r + " ")), None)
        found, problem = one_place(report, base or where, sa.RULE_OBJECTS.get(under))
        if problem:
            wrong.append(problem.replace("--runs-for", "--packaged"))
            continue
        for p in found:
            p = {**p, "value": where if base and not p["section"] else under or p["value"], "rule": under or p["rule"]}
            if p["section"] and p["rule"] not in SETTINGS:
                wrong.append(f'--packaged {where}: say which rule its rows convert under, as "{where}=Contact2".')
                continue
            own.setdefault(p["object"] or sa.RULE_OBJECTS[p["rule"]], []).append(p)
    flows = []
    for obj, places in own.items():
        rules = list(dict.fromkeys(p["rule"] for p in places if not p["section"]))
        said = [f"the form's rule{'s' if len(rules) > 1 else ''} {' and '.join(rules)}"] if rules else []
        said += [title(p) for p in places if p["section"]]
        name = N + "Form_Submission_Convert_Process_" + obj
        flows.append((name, {"label": " and ".join(dict.fromkeys(said)), "packaged": True}, {
            "writes": [], "subflows": [f"{N}Form_Submission_Convert_Upsert_{obj}_Overridable"], "matches": [], "duplicate_checks": [], "step": True,
            "references": [N + HOLDS[r] for r in rules]}))
    return flows, {name: own[obj] for (name, _, _), obj in zip(flows, own)}, wrong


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


def setting(report: dict, step: bool, label: str = "") -> tuple[str, str] | None:
    """(the template's field, its value) that keeps another flow off this form, as this org's package has them, or None."""
    has = {bare(f) for f in report.get("carries") or []}
    if step and "Conversion_Type__c" in has:
        return "Conversion_Type__c", "Bypass"
    if "Data_Conversion_Tag_s__c" in has:
        return "Data_Conversion_Tag_s__c", " ".join(re.sub(r"[;'\"\\]", " ", label).split())[:80] or "<the value>"
    return None


def guarded(definition: dict, field: str, value: str) -> dict | None:
    """The other flow with a Decision in front of everything it does, on every way out of its start, so it goes on only for a form that setting
    leaves to it. A draft: the version that is on stays on. None when its start leads nowhere."""
    out = copy.deepcopy(definition)
    elements = {e["name"]: e for items in out.values() if isinstance(items, list) for e in items if isinstance(e, dict) and e.get("name")}
    taken = {n.lower() for n in elements}

    def free(name: str) -> str:
        made = next(n for n in [name, *(f"{name}_{i}" for i in range(2, 99))] if n.lower() not in taken)
        taken.add(made.lower())
        return made

    test = {"leftValueReference": f"$Record.{N}Form_Template__r.{N}{field}", "operator": "EqualTo", "rightValue": {"stringValue": value}}
    if field != "Conversion_Type__c":
        formula = free("Form_Has_No_Flow_Of_Its_Own")
        out.setdefault("formulas", []).append({"name": formula, "dataType": "Boolean", "expression": f"NOT(INCLUDES({TEMPLATE}{field}}}, '{value}'))"})
        test = {"leftValueReference": formula, "operator": "EqualTo", "rightValue": {"booleanValue": True}}
    asked: dict[str, str] = {}
    for way in [out["start"], *(out["start"].get("scheduledPaths") or [])]:
        to = (way.get("connector") or {}).get("targetReference")
        if not to:
            continue
        if to not in asked:
            asked[to] = free("Is_This_Form_Left_To_This_Flow")
            out.setdefault("decisions", []).append({
                "name": asked[to], "label": "Is this form left to this flow?", "locationX": elements.get(to, {}).get("locationX", 0), "locationY": elements.get(to, {}).get("locationY", 0),
                "defaultConnectorLabel": "No, it converts by itself", "rules": [{"name": free("Left_To_This_Flow"), "label": "Yes", "conditionLogic": "and", "conditions": [test],
                                                                                "connector": {"targetReference": to}}]})
        way["connector"]["targetReference"] = asked[to]
    out["status"] = "Draft"
    return out if asked else None


def condition(report: dict, step: bool, on: str | None = SUBMISSION, label: str = "") -> str:
    """The change that keeps the other flow off this form, in words that hold in every org: a setting of the template the package has, as
    read from this org. Never the template's Id, which is another one in each org, and never its title, which anyone can rename."""
    field, value = setting(report, step, label) or (None, None)
    if on not in (SUBMISSION, None):
        return (f"add a Decision as its first step on a setting of the form, read through the {plain(on)}'s lookup to its Form Submission and that submission's Form Template: "
                "Conversion Type, Data Conversion Tag(s) or a checkbox of your own. No template Id (another one in each org) and no template title (anyone can rename it).")
    why = "It carries to every org: no template Id (another one in each org) and no template title (anyone can rename it)."
    if field == "Conversion_Type__c":
        return (f"add a Decision as its first step that goes on only when {TEMPLATE}Conversion_Type__c}} equals Bypass. It then leaves alone every form that "
                f"converts through Flow Tool Kit, this one included, and a submission with no Form Template. {why}")
    if field:
        return (f"add the value {value} to the picklist value set Data Conversion Tag(s) (Setup, Picklist Value Sets), choose it in Data Conversion Tag(s) on the "
                f"Form Template, and add a Decision as its first step that goes on only when a Boolean formula is true: NOT(INCLUDES({TEMPLATE}"
                f"Data_Conversion_Tag_s__c}}, '{value}')). {why} The value and the template's setting go to each org with the flow.")
    return ("add a Decision as its first step on a setting of your own: a checkbox on Form Template, or a custom metadata value. This org's Form Template shows neither "
            f"Conversion Type nor Data Conversion Tag(s) to this user. {why}")


def moment(entry: dict) -> str:
    """Exactly when a flow runs, as its definition says it."""
    if entry["kind"] != "flow" or not entry["when"]:
        return ""
    return f"Today it runs {entry['when']}. " + (f"{entry['once']} " if entry.get("once") else "")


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
        how = f"How to change it{where}: {condition(report, step, entry['on'], label)}" if entry["kind"] == "flow" else "How to change it: in its code, by the same setting of the form, never by a record Id."
        if entry.get("called_by"):  # it starts on nothing itself, so the setting is tested where it is called
            how = how.replace("How to change it: ", f"How to change it: in {entry['called_by']}, which calls it, ").replace("as its first step", "before the step that calls it")
        elif found.get("file"):
            how += (f" {found['file']} is that change made, ready to deploy, with its commands below." + (" After it, the flow still runs at the same moment as today, only for fewer forms."))
        off = "Turn it off: it then stops for every form that uses it"
    else:
        change, how = f"Leave {label} off until {entry['owner']} can be set to skip this form: its contents cannot be changed here", ""
        off = "Turn it off: it then stops for every form that uses it"
    named = named[:1].lower() + named[1:] if entry["kind"] != "flow" else named
    return (f"{number}. What should happen to {named}? {moment(entry)}{risk}\n   A. {change} (recommended)\n   B. {off}\n   C. Keep both on\n   Other: ...\n"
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


def matching(report: dict, seen: dict, own: list[dict] = ()) -> list[str]:
    """One line for every rule the new flow matches a person or a record by, whoever it is for. A section that converts nothing today is
    passed over unless the step goes there (`own`)."""
    idle = {s["name"] for s in report.get("sections") or [] if not s["converts"]} - {p["section"] for p in own}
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
        for rule in dict.fromkeys(rules):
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
        settings = [m for m in report.get("matching") or [] if m["object"] == obj and m["section"] not in idle]
        if not settings:
            out.append(f"The {plain(obj)} is matched by the matching rules set on the form, and those were not read: run submission_automations.py with --template, "
                       "then this again, before it is turned on.")
        # Each person of the form by the rule that makes them: the new ones, and those that convert beside them today
        rules = [r for r in SETTINGS if any(p["rule"] == r and not p["section"] and p["object"] == obj for p in [*own, *(p for p in report.get("places") or [] if p["on"])])]
        for m in settings:
            whose = [f"{r} (the {'organization' if obj == 'Account' else 'person'} it makes from the form's own answers)" for r in rules] if rules and not m["section"] else [
                m["who"][:1].upper() + m["who"][1:]]
            for who in whose:
                if m["rules"]:
                    ruled(who, obj, m["rules"], m["most_confident"])
                elif not m["section"]:
                    out.append(f"{who}: no matching rule is chosen for the {plain(obj)}, so a match by any of the org's active duplicate rules counts, whatever it compares.")
        if len([r for r in rules if r[-1] in "12"]) == 2:
            out.append(f"{rules[1]} after {rules[0]}: both are matched by the same rules, the second one last. When it shares with the first what they compare, such as a last name "
                       f"and a home phone, it can be taken as the first one, and its answers go onto that {plain(obj)}.")
        if settings:
            out.append(f"Every {plain(obj)} above: a matching rule counts only while an active duplicate rule uses it (Setup, Duplicate Rules). With none on, nobody is matched and every "
                       f"submission makes a new {plain(obj)}. A match gets the answers that are filled in; a blank answer clears nothing.")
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

    if own:  # two values of one rule are one setting
        return list(dict.fromkeys(on_section(f"the section {p['section']}", p["value"], p["on"]) if p["section"] else on_template(f"Conversion Map Flow ({SETTINGS[p['rule']]})", p["rule"], p["on"]) for p in own))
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


def form_step(report: dict, own: dict[str, list[dict]]) -> str | None:
    """What the packaged conversion needs set on the form, with what is there today kept. None when the form has it all."""
    places, at = [p for ps in own.values() for p in ps], report.get("template") or {}
    values = list(dict.fromkeys(v for p in places if not p["section"] for v in (p["rule"] if p["rule"] != "Opportunity" else p["value"], p["value"])))
    kinds = {p["object"] or sa.RULE_OBJECTS[p["rule"]] for p in places}
    out, now = [], at.get("conversion_type")
    if now in (None, "", "Bypass"):
        kind = {"Contact": "Contact(s)", "Lead": "Lead(s)", "Account": "Account"}.get(*kinds) if len(kinds) == 1 and not any("Add to" in v for v in values) else None
        out.append(f"Conversion Type: {kind}" if kind else "Conversion Type: the one whose list offers every rule below")
    if [v for v in values if v not in (at.get("rules") or [])]:
        kept = [r for r in at.get("rules") or [] if r not in values]
        out.append(f"Conversion Rules: {', '.join(values)}" + (f" (beside {', '.join(kept)}, which stay)" if kept else ""))
    text = f"Set the form{'' if at else ', once it is in the org'}: on the Form Template, {'; '.join(out)}." if out else ""
    for p in places:
        if p["section"] and not p["on"]:
            text += f" In Form Builder, in the settings of the section {p['section']}, Conversion Rules: Conversion Rule {p['value']}."
        if p["flow"] and not p["flow"].startswith(N):
            text += f" {title(p)[:1].upper() + title(p)[1:]} runs {p['flow']} today, not the packaged flow: choose Default there."
    return text.strip() or None


def steps(files: list[pathlib.Path], flows: list[tuple[str, dict, dict]], found: bool, alias: str, own: dict[str, list[dict]], report: dict | None = None,
          changed: list[tuple[str, dict, str]] = ()) -> str:
    """`changed`: (API name, definition, label) of each flow of the org's own that comes changed, for whoever chooses A."""
    out, n, places = [], 0, [place(f) for f in files]
    new, ready = [f for f in flows if not f[1].get("packaged")], [f for f in flows if f[1].get("packaged")]
    theirs = [f"force-app/main/default/flows/{name}.flow-meta.xml" for name, _, _ in changed]

    def say(text: str, *commands: str) -> None:
        nonlocal n
        n += 1
        out.append(f"{n}. {text}")
        out.extend(["```bash", *commands, "```"] if commands else [])

    if places or theirs:
        say("In a terminal with the Salesforce CLI, make a project (skip this in a Salesforce project you have) and put the files in it:", "sf project generate --name form-mapping",
            "cd form-mapping", "mkdir -p " + " ".join(dict.fromkeys(p.rpartition("/")[0] for p in [*places, *theirs])))
        out += [f"   - {f.name} goes in {p.rpartition('/')[0]}/" for f, p in zip(files, places)]
        out += [f"   - {p.rpartition('/')[2]} (the changed {label}, for A only) goes in {p.rpartition('/')[0]}/" for p, (_, _, label) in zip(theirs, changed)]
        for name, version in ((name, flowjson.needs(flowjson.lean(m))) for name, m, _ in [*new, *changed]):
            if version:
                out.append(f"   {name} uses what came with API {version}.0. In a project you have, sourceApiVersion in sfdx-project.json has to be {version}.0 or later: "
                           "--api-version on the deploy does not change it.")
    say("Sign in to the org (skip this when the CLI has it already):", f"sf org login web --alias {alias}")
    if places or theirs:
        copies = [name for name, _, _ in [*new, *changed]]
        say("See whether the org has a flow of this name already, in a folder of its own (\"cannot be found\" means it has none). Compare before you go on, so nobody's change is written over:"
            if new else "Keep a copy of the version that is on, in a folder of its own, to go back to:",
            *(f'sf project retrieve start --metadata "Flow:{name}" --output-dir org-copy --target-org {alias}' for name in copies))
    if places:
        say("Deploy the files together. The flow arrives as a draft, so nothing runs yet:",
            "sf project deploy start " + " ".join(f"--source-dir {p}" for p in places) + f" --target-org {alias}")
    if found:
        say(f"Make the change chosen above first, before {'the new flow is on' if new else 'the form converts'}. I turn nothing off myself."
            + (" On A, for each changed file, the next steps are the change; on B or C, leave them out." if changed else ""))
        for path, (_, _, label) in zip(theirs, changed):
            say(f"On A, deploy the changed {label}. It arrives as a draft beside the version that is on, which keeps running:", f"sf project deploy start --source-dir {path} --target-org {alias}")
            say(f"On A, Setup, Flows, {label}, open the newest version, Activate. It takes the place of the version that is on.")
    to_set = form_step(report or {}, {name: own[name] for name, _, _ in ready}) if ready else None
    if ready:
        say(to_set or "Nothing to set on the form: it has these conversion rules already, so it converts today.")
    form_at = n
    for name, metadata, seen in new:
        say(f"Turn it on: Setup, Flows, {metadata.get('label') or name}, open the version, Activate.")
        for text in point(name, seen, own[name]) if seen["step"] else ():
            say(text)
    made = next((o for _, _, seen in flows for o in makes(seen)), None)
    matched, expect = expected(flows, made)
    if matched and any(sa.packaged_step(s) for _, _, seen in flows for s in seen["subflows"]):
        expect += " (two when no active duplicate rule uses the form's matching rules)"
    query = f"sf data query --query \"SELECT Id, Name, CreatedDate, CreatedBy.Name FROM {made} WHERE Email = 'pat.sample@example.org'\" --target-org {alias}"
    say(f"Test it: submit the form twice with the same invented person and the email pat.sample@example.org. {expect}{':' if made in ('Contact', 'Lead') else '.'}",
        *([query] if made in ("Contact", "Lead") else []))
    if made in ("Contact", "Lead") and matched:
        out.append("   Then submit once more with another first name and the same email, to see what the matching does with two people who share one.")
    undo = []
    if to_set:
        at = (report or {}).get("template") or {}
        undo.append(f"set what step {form_at} set on the form back to what it was (today: Conversion Type {at.get('conversion_type') or 'Bypass'}, Conversion Rules "
                    f"{', '.join(at.get('rules') or []) or 'none'})")
    if any(seen["step"] for _, _, seen in new):
        undo.append("first choose the earlier value (Default) again where the form or section names it, since a conversion stops at a flow that is off")
    if new:
        undo.append(f"Setup, Flows, open {' and '.join(m.get('label') or name for name, m, _ in new)}, Deactivate")
    undo += [f"on A, Setup, Flows, {label}, open the version that was on before, Activate" for _, _, label in changed]
    out += [f"To undo it: {'. Then '.join(undo)}. Records it made stay."] if undo else []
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


def hand_over(report: dict, files: list[pathlib.Path], alias: str = "<org-alias>", now: dt.datetime | None = None, runs: list[str] = (), ready: list[str] = (),
              folder: pathlib.Path | None = None) -> tuple[list[str], str]:
    """(what has to be fixed first, the hand-over's words). `ready`: what the packaged conversion makes with no new flow. The changed flows are
    written to `folder`."""
    flows = [(name, metadata, fr.read(metadata)) for name, metadata in (flowjson.read(f) for f in files if f.name.endswith(".flow-meta.xml"))]
    if not flows and not ready:
        raise ValueError("name the new flow's .flow-meta.xml, or what the packaged conversion makes with --packaged Contact1 and the like")
    wrong = problems(report, flows, now or dt.datetime.now(dt.timezone.utc))
    own: dict[str, list[dict]] = {}
    step_names = [name for name, _, seen in flows if seen["step"]]
    said = [(flow, where) if where and flow in step_names else (step_names[0] if len(step_names) == 1 else None, r) for r in runs for flow, _, where in [r.partition("=")]]
    if any(flow is None for flow, _ in said):
        wrong.append(f"--runs-for: say which flow it is for, as <Flow_Api_Name>=<where> ({', '.join(step_names) or 'none of these flows is a step of the conversion'}).")
    for name, _, seen in flows:
        own[name], problem = runs_for(report, name, seen, [where for flow, where in said if flow == name])
        wrong += [problem] if problem else []
    if ready:
        more, places, said_wrong = packaged(report, ready)
        flows, own, wrong = [*flows, *more], {**own, **places}, wrong + said_wrong
    found, beside, changed = [], [], {}
    for name, metadata, seen in flows:
        same, others = overlaps(report, name, seen, own[name])
        for o in same:
            entry, test = o["entry"], setting(report, seen["step"], metadata.get("label") or name)
            if test and entry.get("definition") and entry["on"] == SUBMISSION and not o["places"]:
                after = changed.get(entry["name"]) or guarded(entry["definition"], *test)
                if after:
                    changed[entry["name"]] = after
                    o["file"] = str((folder or pathlib.Path("changed")) / f"{entry['name']}.flow-meta.xml")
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
        out += ["", "Not read, so check each before anything new is turned on:"] + [f"- {n['name']}: {n['why']}" for n in unread]
    theirs = [(name, after, after.get("label") or name) for name, after in changed.items()]
    if folder and theirs and not wrong:
        folder.mkdir(parents=True, exist_ok=True)
        for name, after, _ in theirs:
            (folder / f"{name}.flow-meta.xml").write_text(flowjson.xml(after), encoding="utf-8")
    risks = [line for name, _, seen in flows for line in matching(report, seen, own[name])]
    out += ["", "## Who can be matched wrongly"] + ([f"- {r}" for r in dict.fromkeys(risks)] or ["- Nothing is matched: the flow makes and updates no record by what was answered."])
    out += ["", "## From the files to a tested flow" if files or theirs else "## From here to a tested form",
            steps(files, flows, bool(found), alias, own, report, theirs)]
    return wrong, "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="What goes with a new mapping flow's files: overlaps, matching risks, and the exact steps")
    parser.add_argument("files", nargs="*", help="the new flow's .flow-meta.xml, and any file that deploys with it")
    parser.add_argument("--automations", required=True, help="submission_automations.py's report for this org")
    parser.add_argument("--org-alias", default="<org-alias>", help="the Salesforce CLI's name for the org, when it is known")
    parser.add_argument("--runs-for", action="append", default=[], metavar="WHERE", help="where a step of the conversion runs: a rule of the form (Contact1) or a "
                        "Repeater or Table section's title (or its record Id); <Flow_Api_Name>=<where> with several files")
    parser.add_argument("--packaged", action="append", default=[], metavar="RULE", help="with no new flow: each value of the form's Conversion Rules (Contact1, \"Contact1 👉 Set "
                        "Mailing Address\"), or a Repeater or Table section whose rows convert (<title>, or <title>=Contact2 when it has no rule yet)")
    args = parser.parse_args(argv)
    try:
        wrong, words = hand_over(sa.load(args.automations), [pathlib.Path(f) for f in args.files], args.org_alias, runs=args.runs_for, ready=args.packaged,
                                 folder=pathlib.Path(args.automations).parent / "changed")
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
