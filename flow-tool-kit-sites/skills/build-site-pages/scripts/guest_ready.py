"""What a visitor who is not signed in can reach of a page, read from the org before the page is built (issue 834).

    lines(design, record_object, site_name, org)    one line for each thing the page needs, read from the org (nothing is written)
    UNREAD                                          the same list as things to check, when no org was given

A page whose visitor lacks one of these publishes without an error and shows an empty list or an empty block.
Python 3 standard library only; needs the Salesforce CLI.
"""
import json
import pathlib
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import repeaterquery
import visibility

GRAPHQL = ("Block GraphQL for Guest Users is off (one setting for every site in the org): while it is on, no Repeater shows a visitor any record. "
           "Turning it off is its own question (guest-access.md, section 5)")
UNREAD = ("the visitor's profile or a permission set reads each object and field the page shows",
          "a guest sharing rule shares the records it shows, and only those (a child set to Controlled by Parent follows its parent)",
          "Allow guest users to access public APIs is on for this site (Workspaces, Administration, Preferences)", GRAPHQL)


def sf(*args):
    done = subprocess.run(["sf", *args, "--json"], capture_output=True, text=True)
    try:
        answer = json.loads(done.stdout[done.stdout.find("{"):])
    except ValueError:
        raise RuntimeError((done.stderr or done.stdout).strip()[:200] or "the sf CLI gave no answer")
    if answer.get("status") not in (0, None):
        raise RuntimeError(str(answer.get("message") or "the read failed")[:200])
    return answer.get("result") or {}


def rows(soql, org):
    return sf("data", "query", "--query", soql, "--target-org", org).get("records") or []


def listed(names):
    return ", ".join("'" + re.sub(r"[^\w]", "", name) + "'" for name in sorted(names))


def needs(design, record_object):
    """{object: fields} the page reads: its Repeaters' own fields, and the page record's in blocks and rules. A field through a lookup is
    left to the parent's own access, which the page's logged-out check shows"""
    found = {record_object: set()} if record_object else {}
    for _, item in repeaterquery.repeaters(design):
        if item.get("object"):
            found.setdefault(item["object"], set()).update(name for name in repeaterquery.names_used(item) if "." not in name)
    if record_object:
        for region in repeaterquery.REGIONS:
            for section in design.get(region) if isinstance(design.get(region), list) else []:
                for item in visibility.items(section):
                    if item.get("kind") == "block":
                        found[record_object].update(name for name in repeaterquery.tokens({k: v for k, v in (item.get("props") or {}).items() if k != "visibility"}) if "." not in name)
        for _, _, rule in visibility.rules(design):
            found[record_object].update(c["fieldApiName"] for c in rule["conditions"] if c["fieldApiName"] not in visibility.CONTEXT)
    return {obj: fields - {"Id"} for obj, fields in found.items()}


def shares(path, guest):
    """What this file's guest sharing rules give this guest user, one line a rule: a rule names one site's guest, never every site's"""
    found = []
    for rule in ET.parse(path).iter():
        if rule.tag.endswith("}sharingGuestRules"):
            text = lambda node, name: next((e.text or "" for e in node.iter() if e.tag.endswith("}" + name)), "")
            if text(rule, "guestUser") == guest:
                items = [f"{text(e, 'field')} {text(e, 'operation')} {text(e, 'value')}" for e in rule if e.tag.endswith("}criteriaItems")]
                found.append(" and ".join(items) + (f" ({text(rule, 'booleanFilter')})" if text(rule, "booleanFilter") else "") or text(rule, "label"))
    return found


def retrieved(objects, guest, org):
    """({object: what its rules share with this guest user}, whether visitors are blocked from GraphQL or None when the org does not say). No query
    reaches either, so both are retrieved into a folder of their own and dropped. The setting's name reads the other way round:
    enableGraphQLApiForGuestUsers true blocks visitors (Settings:Security, API 68.0)"""
    with tempfile.TemporaryDirectory() as folder:
        names = [f"SharingRules:{obj}" for obj in sorted(objects)] + ["Settings:Security"]
        sf("project", "retrieve", "start", "--target-metadata-dir", folder, "--unzip", *(part for name in names for part in ("--metadata", name)), "--target-org", org)
        shared, blocked = {}, None
        for path in pathlib.Path(folder).rglob("*"):
            if ".sharingRules" in path.name and shares(path, guest):
                shared[path.name.split(".")[0]] = shares(path, guest)
            elif path.name.startswith("Security.settings"):
                blocked = next((e.text == "true" for e in ET.parse(path).iter() if e.tag.endswith("}enableGraphQLApiForGuestUsers")), None)
        return shared, blocked


def lines(design, record_object, site_name, org, lwr=True):
    """lwr: an Aura site shows a visitor its forms, lists and records with public API access off (seen on a scratch org, API 68.0), so only LWR is asked"""
    wanted = needs(design, record_object)
    try:
        sites = rows(f"SELECT GuestUserId, MasterLabel FROM Site WHERE Name = {listed([site_name])} LIMIT 1", org)
        if not sites or not sites[0].get("GuestUserId"):
            return [f"not read: {org} has no site {site_name} with a guest user. Check by hand: {'; '.join(UNREAD)}"]
        out, networks = [], [] if not lwr else [n for n in rows("SELECT Name, OptionsGuestChatterEnabled FROM Network", org) if n.get("Name") == sites[0]["MasterLabel"]]
        if lwr and (not networks or not networks[0].get("OptionsGuestChatterEnabled")):
            out.append("MISSING: Allow guest users to access public APIs is off for this site: forms and lists do not load for a visitor on LWR (its own question, guest-access.md, section 5)"
                       if networks else "not read: the site's Network, for Allow guest users to access public APIs")
        if wanted:
            sets = {r["PermissionSetId"] for r in rows(f"SELECT PermissionSetId FROM PermissionSetAssignment WHERE AssigneeId = {listed([sites[0]['GuestUserId']])}", org)}
            where = f"ParentId IN ({listed(sets)}) AND SobjectType IN ({listed(wanted)}) AND PermissionsRead = true"
            objects = {r["SobjectType"] for r in rows(f"SELECT SobjectType FROM ObjectPermissions WHERE {where}", org)} if sets else set()
            fields = {r["Field"] for r in rows(f"SELECT Field FROM FieldPermissions WHERE {where}", org)} if sets else set()
            guest = rows(f"SELECT CommunityNickname FROM User WHERE Id = {listed([sites[0]['GuestUserId']])}", org)
            shared, blocked = retrieved(wanted, guest[0]["CommunityNickname"] if guest else None, org)
            for obj, names in sorted(wanted.items()):
                granted = {f["name"] for f in sf("sobject", "describe", "--sobject", obj, "--target-org", org).get("fields") or [] if f.get("permissionable")}  # the others need no grant
                missing = sorted(name for name in names & granted if f"{obj}.{name}" not in fields)
                if obj not in objects:
                    out.append(f"MISSING: a visitor cannot read {obj}")
                if missing:
                    out.append(f"MISSING: a visitor cannot read {obj}: {', '.join(missing)}")
                if obj not in shared:
                    out.append(f"MISSING: {obj} has no guest sharing rule for this site's guest, so a visitor sees no record of it (a child set to Controlled by Parent follows its parent)")
            if any(True for _ in repeaterquery.repeaters(design)) and blocked is not False:
                out.append(f"{'MISSING' if blocked else 'not read, look in Setup'}: {GRAPHQL}")
        out = out or [f"the visitor can read every object and field the page shows ({', '.join(sorted(wanted)) or 'none'}), each has a guest sharing rule{', and public API access is on' if lwr else ''}"]
        if wanted:
            out += [f"a visitor sees only the {obj} records where {'; or '.join(shared[obj])}: check that the page's are among them" for obj in sorted(shared)]
    except RuntimeError as wrong:
        return [f"not read from {org}: {wrong}. Check by hand: {'; '.join(UNREAD)}"]
    return out
