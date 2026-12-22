#!/usr/bin/env python3
"""Access to a flow or an Apex class from claude.ai chat: one question, then one record for each permission set.

    python3 chataccess.py (--flow <Flow_Api_Name> | --class <Apex_Class>) --plan <plan.json> [--plan <plan.json> ...]
                          [--rows reads.json] [--connector "<name>"] --out grant.json

Access to one flow (a draft too) or one Apex class in the permission set chat made for each plan: SetupEntityAccess records. It
prints the reads it needs first (save what came back by key, run again with --rows), then the question to ask, word for word: the
flow or class, every set, and who has each set. It writes the requests build-template's chatbuild.py gives out one at a time after
the yes, the first of them reading again what the question rested on: anything else there now is a stop.

The set is only ever the one chat made in this org, by the plan's own sealed record and the org's answer: never one a plan only
names, a profile's or a package's. A set someone who is not signed in has, and one inside a group, are routes of their own (Giving a
guest user anything; A set inside a group), and stop while those are off. Never a flow that runs in system mode, and nothing is deleted. Giving the set to a person is
build-template's newfields.py --chat assign. Nothing here reaches an org. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(SKILL_DIR)), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path.insert(0, _SHARED_LIB)
import chatchange as cc  # noqa: E402

FLOW, CLASS, GUEST, GROUP = "Access to a flow", "Access to an Apex class", "Giving a guest user anything", "A set inside a group"
NOT_YET = {FLOW: "giving a permission set access to a flow", CLASS: "giving a permission set access to an Apex class"}
NOT_SIGNED_IN = "anyone who is not signed in"
SHOWN = 20  # names in one question; past it the rest are counted, and a guest user is always named


def listed(words) -> str:
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def its_set(plan_path: str, org) -> dict:
    """The permission set chat made for this plan's form, in this org."""
    found = org.known_set(json.loads(pathlib.Path(plan_path).read_text(encoding="utf-8")))
    if not found:
        raise ValueError(f"chat has made no permission set for the form in {plan_path} in this org, and it changes no other. The person does this one in "
                         "Setup (references/setup-clicks.md)")
    return {**found, "Id": found["id"]}


def is_guest(user: dict) -> bool:
    """A user whose kind was not read counts as one: never less careful for a missing answer."""
    return (user.get("UserType") or "Guest") == "Guest"


def person_words(user: dict) -> str:
    if is_guest(user):
        return f"{NOT_SIGNED_IN} (the guest user {user.get('Name')})"
    return f"{user.get('Name')} ({user.get('Username')}{', inactive' if user.get('IsActive') is False else ''})"


def holders(read, sets: list[dict], cb) -> dict:
    """{set Id: {user Id: the user}}, through a permission set group too. A set a guest has, or inside a group, is another route's."""
    ids, who = cc.quoted(sorted(s["Id"] for s in sets)), "AssigneeId, Assignee.Name, Assignee.Username, Assignee.IsActive, Assignee.UserType"
    have = {s["Id"]: {} for s in sets}
    for r in read(f"SELECT PermissionSetId, {who} FROM PermissionSetAssignment WHERE PermissionSetId IN ({ids})"):
        have[r["PermissionSetId"]][r["AssigneeId"]] = r.get("Assignee") or {}
    parts = read(f"SELECT PermissionSetId, PermissionSetGroupId FROM PermissionSetGroupComponent WHERE PermissionSetId IN ({ids})")
    if parts and not cb.route_on(GROUP):
        raise cc.NotYet("giving access in a permission set that is inside a group, where someone who is not signed in may have it. The person does it in Setup")
    if parts:
        groups = cc.quoted(sorted({p["PermissionSetGroupId"] for p in parts}))
        for r in read(f"SELECT PermissionSetGroupId, {who} FROM PermissionSetAssignment WHERE PermissionSetGroupId IN ({groups})"):
            for p in parts:
                if p["PermissionSetGroupId"] == r["PermissionSetGroupId"]:
                    have[p["PermissionSetId"]][r["AssigneeId"]] = r.get("Assignee") or {}
    if any(is_guest(u) for people in have.values() for u in people.values()) and not cb.route_on(GUEST):
        raise cc.NotYet(f"giving access in a permission set that {NOT_SIGNED_IN} has. The person does it in Setup")
    return have


def who_has(people: dict) -> str:
    rows = sorted(people.values(), key=lambda u: (not is_guest(u), str(u.get("Name"))))
    if not rows:
        return "nobody has it yet"
    shown = rows[:max(SHOWN, sum(is_guest(u) for u in rows))]
    more = [f"{len(rows) - len(shown)} more"] if len(rows) > len(shown) else []
    return f"{len(rows)} {'user has' if len(rows) == 1 else 'users have'} it: " + listed([person_words(u) for u in shown] + more)


def the_flow(read, name: str, namespace: str | None) -> dict:
    found = cc.named(read("SELECT DurableId, ApiName, NamespacePrefix, Label, IsActive, ActiveVersionId, LatestVersionId, OverriddenById "
                       f"FROM FlowDefinitionView WHERE ApiName = {cc.quoted([name.rpartition('__')[2]])}"), name, namespace)
    if len(found) != 1:
        raise ValueError(f"{'no flow' if not found else 'more than one flow'} named {name} is in the org: name it by its API name, and a package's with its prefix")
    flow = found[0]
    if flow.get("OverriddenById"):
        raise ValueError(f"another flow runs in place of {name} (its override, {flow['OverriddenById']}): name the one that runs")
    modes = read(f"SELECT RunInMode FROM FlowVersionView WHERE DurableId = {cc.quoted([flow.get('ActiveVersionId') or flow.get('LatestVersionId')])}")
    if len(modes) != 1 or not modes[0].get("RunInMode"):
        raise ValueError(f"how {name} runs could not be read, so nothing is asked: look at it in Flow Builder first")
    if str(modes[0]["RunInMode"]).startswith("System"):
        raise ValueError(f"Not from chat: {name} runs in system mode, so whoever runs it reads and changes what the flow does. Giving access to it is a choice "
                         "made in Setup, Permission Sets, Flow Access, by someone who knows what it opens")
    return {"id": flow["DurableId"], "kind": "flow", "names": [flow.get("Label"), name], "words": f"the flow {flow.get('Label')} ({name})" + ("" if flow.get("IsActive") else ", which is not turned on")}


def the_class(read, name: str, namespace: str | None) -> dict:
    found = cc.named(read(f"SELECT Id, Name, NamespacePrefix FROM ApexClass WHERE Name = {cc.quoted([name.rpartition('__')[2]])}"), name, namespace)
    if len(found) != 1:
        raise ValueError(f"{'no' if not found else 'more than one'} Apex class named {name} is in the org: name a package's with its prefix")
    return {"id": found[0]["Id"], "kind": "class", "names": [name], "words": f"the Apex class {name}"}


def grant(args, read, org, cb) -> dict:
    sets = list({s["Id"]: s for s in (its_set(p, org) for p in args.plan)}.values())
    target = the_flow(org.rest, args.flow, org.namespace) if args.flow else the_class(org.rest, args.apex, org.namespace)

    def where(*ids) -> str:
        return f"FROM SetupEntityAccess WHERE SetupEntityId = {cc.quoted([target['id']])} AND ParentId IN ({cc.quoted(ids)})"

    already = {r["ParentId"] for r in read("SELECT Id, ParentId " + where(*sorted(s["Id"] for s in sets)))}
    left = [s for s in sets if s["Id"] not in already]
    if not left:
        return {"nothing_to_do": f"{listed(s['Label'] for s in sets)} already gives access to {target['words']}"}
    have, one = holders(org.rest, left, cb), len(left) == 1
    return {"change": "grant",
            "requests": [cc.create(cb, f"grant:{n}", "SetupEntityAccess", {"ParentId": s["Id"], "SetupEntityId": target["id"]}, f"Access in {s['Label']}: added.",
                                   "SELECT Id " + where(s["Id"])) for n, s in enumerate(left, 1)],
            "question": org.asked(f"Give {'this permission set' if one else 'these permission sets'} in {org.words} access to {target['words']}?\n"
                   + "\n".join(f"- {s['Label']} ({s['Name']}): {who_has(have[s['Id']])}." for s in left)
                   + f"\nEveryone who has {'it' if one else 'one of them'} can run it from then on, and so can anyone given it later. Nothing else in "
                     f"{'the set' if one else 'a set'} changes, and nothing is deleted.", f"Shall I give that access in {org.words}?"),
            "yes_to": {"do": ["give", "grant", "add"], "what": ["access"], "names": [], "count": len(left),
                       "where": [f"to {the} {target['kind']}" for the in ("the", "that")]
                       + [way for n in target["names"] if n for way in (f"to {n}", f"to the {target['kind']} {n}", f"to the {n} {target['kind']}")]},
            "beside": "A grant does nothing while the flow does not require permission to run (section 2): say whether it does." if args.flow else None}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Access to a flow or an Apex class from claude.ai chat, after its own question")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--flow", help="the flow's API name")
    what.add_argument("--class", dest="apex", help="the Apex class's name")
    parser.add_argument("--plan", action="append", required=True, help="a form's plan.json: the permission set chat made for it (repeatable)")
    cc.arguments(parser)
    args = parser.parse_args(argv)
    route = FLOW if args.flow else CLASS
    return cc.run("chataccess", SKILL_DIR, lambda cb: cb.route_on(route), NOT_YET[route], args, lambda read, org, cb: grant(args, read, org, cb))


if __name__ == "__main__":
    sys.exit(main())
