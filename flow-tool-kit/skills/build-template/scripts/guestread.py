"""Which questions a site's guest user cannot read, and the permission sets that open each one, for a form people fill in signed out.

Signed out on an Experience Cloud site, the form shows a question only when the site's guest user can read its field: a question it
cannot read is not drawn, and a section whose every question is hidden shows as an empty box. Nothing in the build sees that, and in
chat nothing opens the form, so this read of the org is the only warning before the link is shared. It covers every question's
field, the package's own too (Flow Tool Kit's fields are read only through the sets that grant them, such as Form Questions All
Access), not only the fields a build made.

    found = check(plan, namespace, org_or_reader)   # None: not checked; {"sites": [...], "hidden": [...]}
    words = follow_up(found)                       # the closing words, or None when there is nothing to say

The reads, each narrow, work through the CLI's Org and through chat's connector reader alike (`query`; in chat a read not answered
yet is listed in `reader.needs`, and the result waits for it):

1. the active sites and their guest users, which fields of the questions can have field access at all (EntityParticle), and the
   permission sets (no profile's) that open each question's field to read;
2. once the guests are known, who has which set, and the questions' fields those sets open.

Salesforce lets only an account with View Setup and Configuration read FieldPermissions: a refused read is "not checked", never
"every guest can read them". Python 3 standard library only. Changes nothing in the org.
"""
from __future__ import annotations

import re

import buildlist
from addressparts import permission_field
from sforg import OrgTimeout, quoted

N = "FlowToolKit__"
PACKAGE_OBJECTS = {"Form_Submission__c", "Form_Template__c"}
SITES = "SELECT MasterLabel, GuestUserId FROM Site WHERE Status = 'Active' AND GuestUserId != null"
MOST_SETS = 3  # sets named for one question; the rest are counted
REFUSED = ("Save the answer as it came and go on: the reply then says whether a site's guest user can read every question was not checked. "
           "A refusal of this read stops nothing.")


def stored(name: str, namespace: str | None) -> str:
    """A name as the org stores it: the package's prefix for *__, the org's own namespace on a custom name of its own."""
    name = str(name).replace("*__", N)
    return f"{namespace}__{name}" if namespace and name.endswith("__c") and name.count("__") == 1 else name


def object_of(name: str, namespace: str | None) -> str:
    name = str(name).replace("*__", N)
    return N + name if name in PACKAGE_OBJECTS else stored(name, namespace)


def questions(plan: dict, namespace: str | None) -> dict:
    """{object: {field as stored: question}} for every question on the form that is a field, whoever made the field."""
    components, out = {c.get("key"): c for c in plan.get("components") or []}, {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                name = str(field.get("field") or "").strip()
                if not re.fullmatch(r"[\w*]+", name):
                    continue
                obj = object_of(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c", namespace)
                label = re.sub(r"\s+", " ", str(field.get("label") or "")).strip() or name.replace("*__", "")
                out.setdefault(obj, {}).setdefault(stored(name, namespace), label)
    return out


def part(row: dict, path: str):
    """A value of a row, its relationship nested (the REST answer) or spelled with a dot (some connectors)."""
    if path in row:
        return row[path]
    value = row
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    return value


def check(plan: dict, namespace: str | None, org, audiences=None) -> dict | None:
    """{"sites": [(site label, guest user Id)], "hidden": [{"question", "object", "field", "sites", "sets"}]}: each question some
    active site's guest user cannot read, with the sites whose guest cannot and the sets (label, API name) that open it.
    {"sites": [], "hidden": []} when there is nothing to check (no active site, no question, or a form for signed-in people only);
    None when the org did not answer a read (refused, or this account cannot read field access)."""
    if audiences and "guest" not in audiences or buildlist.signed_in_only(plan):
        return {"sites": [], "hidden": []}
    wanted = questions(plan, namespace)
    if not wanted:
        return {"sites": [], "hidden": []}
    asked = [SITES]
    try:
        site_rows = org.query(SITES)
        permissionable, openers = {}, {}
        for obj, fields in sorted(wanted.items()):
            names = sorted(fields)
            either = sorted({x for f in names for x in (f, permission_field(f))})  # an address part's access is its compound field's (issue 693)
            asked.append(f"SELECT QualifiedApiName, FieldDefinition.QualifiedApiName FROM EntityParticle WHERE EntityDefinition.QualifiedApiName = '{obj}' AND IsPermissionable = true "
                         f"AND QualifiedApiName IN ({quoted(names)})")
            # Through Tooling: the other API lists only the fields the running user can read, so a field given to nobody yet (the
            # chat's own, before its set is assigned) would not be there (seen in a test org, 2026-12-02)
            permissionable[obj] = {part(r, "QualifiedApiName"): str(part(r, "FieldDefinition.QualifiedApiName") or permission_field(str(part(r, "QualifiedApiName"))))
                                   for r in org.tooling_query(asked[-1])}
            asked.append("SELECT Field, Parent.Name, Parent.Label, Parent.NamespacePrefix, Parent.Type FROM FieldPermissions WHERE "
                         f"SobjectType = '{obj}' AND PermissionsRead = true AND Parent.IsOwnedByProfile = false AND Field IN ({quoted(f'{obj}.{f}' for f in either)})")
            openers[obj] = org.query(asked[-1])
        guests: dict = {}
        for r in site_rows:
            if part(r, "GuestUserId"):
                guests.setdefault(str(part(r, "GuestUserId")), set()).add(str(part(r, "MasterLabel") or "a site"))
        readable: dict = {}
        if guests:
            ids = quoted(sorted(guests))
            asked.append(f"SELECT AssigneeId, PermissionSetId FROM PermissionSetAssignment WHERE AssigneeId IN ({ids})")
            holders: dict = {}
            for r in org.query(asked[-1]):
                holders.setdefault(str(part(r, "PermissionSetId"))[:15], set()).add(str(part(r, "AssigneeId")))
            for obj, fields in sorted(wanted.items()):
                asked.append(f"SELECT Field, ParentId FROM FieldPermissions WHERE SobjectType = '{obj}' AND PermissionsRead = true AND Field IN "
                             f"({quoted(f'{obj}.{f}' for f in sorted({x for f in fields for x in (f, permission_field(f))}))}) AND ParentId IN (SELECT PermissionSetId FROM PermissionSetAssignment "
                             f"WHERE AssigneeId IN ({ids}))")
                for r in org.query(asked[-1]):
                    for guest in holders.get(str(part(r, "ParentId"))[:15], ()):
                        readable.setdefault(guest, set()).add(str(part(r, "Field")))
    except OrgTimeout:
        raise  # the Org's own stop: the build ends there, and says so
    except Exception:  # noqa: BLE001 - the Org raises BuildError, chat's reader too: refused, or this account cannot read field access
        return None
    finally:
        for need in getattr(org, "needs", None) or []:
            if need.get("soql") in asked:
                need["if_refused"] = REFUSED
    if getattr(org, "needs", None):
        return {"sites": [], "hidden": [], "waiting": True}
    sites = sorted(((", ".join(sorted(labels)), guest) for guest, labels in guests.items()), key=lambda s: s[0])
    hidden = []
    for obj, fields in sorted(wanted.items()):
        for field, label in sorted(fields.items(), key=lambda x: x[1]):
            if field not in permissionable[obj]:
                continue  # not in the org, or a field everyone reads (a required one, Name): nothing to give
            keeper = f"{obj}.{permissionable[obj][field]}"
            cannot = [name for name, guest in sites if keeper not in readable.get(guest, set())]
            if not cannot:
                continue
            sets = sorted({(str(part(r, "Parent.Label") or part(r, "Parent.Name")), (f"{part(r, 'Parent.NamespacePrefix')}__" if part(r, "Parent.NamespacePrefix") else "")
                            + str(part(r, "Parent.Name"))) for r in openers[obj] if part(r, "Field") == keeper
                           and part(r, "Parent.Type") in (None, "Regular")})
            hidden.append({"question": label, "object": obj, "field": field, "opened_by": keeper.split(".", 1)[1], "sites": cannot, "sets": sets})
    return {"sites": sites, "hidden": hidden}


def with_new(found: dict | None, make: dict | None) -> dict | None:
    """The same with the questions whose fields are made with the form (wholebuild.prepare): the org does not have them yet, so its reads say nothing of them, and nobody was given the new permission set
    that opens them. A set of before may be a guest's already, and that is not known (the walk of issue 826: the reply named no question at all)."""
    if not (found or {}).get("sites") or not make or "id" in make["covers"]["set"]:
        return found
    own, sites, have = make["covers"]["set"], [name for name, _ in found["sites"]], {(h["object"], h["question"]) for h in found["hidden"]}
    return {**found, "hidden": [*({"question": r["label"], "object": r["object"], "field": r["api_name"], "sites": sites, "sets": [(own["label"], own["name"])]} for r in make["rows"]
                                  if (r["object"], r["label"]) not in have), *found["hidden"]]}


def facts(found: dict | None) -> list:
    """What was found as it can be compared: each hidden question's field on its object, the sites that hide it, and the sets that open it."""
    return sorted([f"{h['object']}.{h['field']}", sorted(h["sites"]), sorted(name for _, name in h["sets"])] for h in (found or {}).get("hidden") or [])


def set_words(sets: list) -> str:
    if not sets:
        return "no permission set of your own opens it yet (one that came with a package may): it needs a set with Read on that field"
    shown = [f"{label} ({name})" for label, name in sets[:MOST_SETS]]
    more = len(sets) - MOST_SETS
    return "opened by " + ", ".join(shown) + (f" and {more} more" if more > 0 else "")


def follow_up(found: dict | None) -> dict | None:
    """The closing words about guests: each hidden question and what opens it, or that it was not checked. None when every question
    shows signed out, or there is no site to show it on."""
    if found is None:
        return {"follow_up": "questions a site's guest user cannot read", "names": [], "skill": "the person, in Setup",
                "what": "Whether each question shows to people who are not signed in was not checked: the org did not answer the read of who can see "
                        "which field (it needs View Setup and Configuration). On a public form, open it signed out on the site before you share the link."}
    if not found.get("hidden"):
        return None
    # Only the sites where some question is hidden, never every active site: a site whose guest reads every field (one holding Form
    # Flow User) named here sends the person to the wrong guest users (#295)
    every = {name for h in found["hidden"] for name in h["sites"]}
    lines, together = [], {}
    for h in found["hidden"]:  # the parts of one address are one field to open, said once
        together.setdefault((h["object"], h.get("opened_by") or h["field"], tuple(h["sites"])), []).append(h)
    for (_, field, sites), parts in together.items():
        where = "" if set(sites) == every else f" (on {', '.join(sites)})"
        lines.append(f"{', '.join(chr(34) + h['question'] + chr(34) for h in parts)} ({field}{', one permission for all of it' if len(parts) > 1 else ''}){where}: {set_words(parts[0]['sets'])}")
    many = len(found["hidden"])
    return {"follow_up": "questions a site's guest user cannot read", "names": [h["question"] for h in found["hidden"]],
            "sites": [name for name, _ in found["sites"] if name in every],
            "skill": "the person, in Setup: Users, the site's guest user, Permission Set Assignments",
            "what": f"Signed out on {', '.join(sorted(every))}, {many} question{'s do' if many != 1 else ' does'} not show, because the site's guest user "
                    f"cannot read {'their fields' if len(lines) != 1 else 'their field' if many != 1 else 'its field'}; a section whose every question is hidden shows as an empty box. "
                    + "; ".join(lines) + ". Before you share the link, give the guest user a set that opens each one, in Setup. A set that opens more "
                    "than these fields opens that to anyone who is not signed in too: choose the narrowest."}
