"""What the build creates in the org beside the form itself, in the builder's own words: one list for the reply after a first
canvas (form-design's closing.creates) and for the build (issue 717).

The reply counted every question marked new and named no field, so it could say more than the build makes. The choice of
fields, their API names, types and objects, the permission set's name and who gets it are build-template's newfields.py, read
from there and never copied here:

    creates(plan, skill_dir, chat)   {"own", "who", "fields": newfields.summary's rows, "permission_set": its name, "given_to": who gets it}, or
                                     None when that list cannot be made (the skill is not here, or a field it would refuse)
    said(made)                       the same as one sentence part and its lines
    access(made)                     who needs which permission set, and that the build gives none on a field that was there before
    kind_named(org)                  "sandbox" or "production" when the words that name an org say which, else ""
    wrong_org(plan, organization)    why the build stops: the org read is production and a sandbox was named (intake.org_kind), "" when it goes on
    where(plan)                      which org it goes into: production, or the sandbox the first read met; "" for one that is not known (intake.build_in)

Python 3 standard library only.
"""
from __future__ import annotations

import importlib
import re
import sys

import siblings

CHAT = "the account this chat is connected with"  # wholebuild.py's default: who a chat's permission set is given to
# The list's own words for what the build would ask about again. One copy: the build's comparison (build-template's approvedlist.py)
# looks for these same constants, so the two cannot drift apart
ONE_SET = "one permission set"
GIVEN_TO = f"given to {CHAT}"
PRODUCTION = "this is production, not a sandbox"
SAME_NAME = "Your org already has a form named {form}, and a yes makes another one with that name."  # said before the question, read by the build (issue 734)
NAME_TAKEN = "Your org already has a form named {form}, so this one is named {name}. A yes takes that name, and a yes that gives another name takes yours."  # settled at the draw (issue 748)
MOST = 4  # fields of the org's own named in the first reply; the build's question names every one


def builder(skill_dir, module: str = "newfields"):
    """build-template's newfields.py (or another of its modules), or None when that skill is not beside this one. Its folder goes last on the path, so a
    script of this skill is never hidden by one of the same name there."""
    try:
        folder = str(siblings.find(str(skill_dir), "build-template", subdir="scripts", markers=["newfields.py"]))
    except siblings.NotFound:
        return None
    before = list(sys.path)
    sys.path.append(folder)
    try:
        return importlib.import_module(module)
    finally:
        sys.path[:] = [*before, *([] if folder in before else [folder])]


def creates(plan: dict, skill_dir, chat: bool = True) -> dict | None:
    fields = builder(skill_dir)
    if fields is None:
        return None
    try:
        rows = fields.summary(plan)
    except (KeyError, ValueError):  # a question the build refuses to make one field of: it says so itself
        return None
    new = {f"{r['object']}.{r['api_name']}" for r in rows}  # two objects can have a field of one name
    own = [label for name, label in fields.asked_fields(plan, None).items() if name not in new]
    read = (plan.get("intake") or {}).get("org_read") or {}
    return {"own": own, "read": bool(read.get("name") and not read.get("other") and (read.get("guests") or read.get("opens"))), "who": fields.who_fills_it_in(plan), "fields": rows, "permission_set": fields.permission_set_name(plan) if rows else "", "given_to": (CHAT if chat else fields.ASSIGNED_TO) if rows else ""}


# Words only a sandbox's name holds. "dev" is not one: a Developer Edition org is no sandbox
_SANDBOX = re.compile(r"\b(sandbox|sbx|uat|qa|sit|staging|preprod|scratch)\b|\b(test|testing|training)\W*$", re.I)
_PRODUCTION = re.compile(r"\b(production|prod)\b", re.I)


def kind_named(org) -> str:
    text = str(org or "").replace("_", " ")
    return "sandbox" if _SANDBOX.search(text) else "production" if _PRODUCTION.search(text) else ""


def wrong_org(plan: dict, organization: dict) -> str:
    """Asked at the build's first read of the org, before any write: an org nobody could check when the canvas was drawn."""
    read = (plan.get("intake") or {}).get("org_read") or {}
    if read.get("other") and str(read.get("org_id"))[:15] == str(organization.get("Id"))[:15]:
        return (f"Nothing was written. This form was asked for in another org than the one this chat is connected with, {organization.get('Name') or 'which has no name'}, and the reply said so. "
                f"Say so and stop: the right org's connector is turned on and this runs again. Only when the person says in their own words that this is the org they mean, put its Id, "
                f"{organization['Id']}, on the org: line of spec.txt and draw again with --org-rows, as the draw said.")
    if (plan.get("intake") or {}).get("org_kind") != "sandbox" or organization.get("IsSandbox") not in (False, "false"):
        return ""
    return (f"Nothing was written. This form was asked for in a sandbox, and the org this chat is connected with, {organization.get('Name') or 'which has no name'}, "
            "is production. Say so and stop: the sandbox's connector is turned on and this runs again. Only when the person says in their own words that "
            "it goes to production is intake.org_kind in the plan changed to \"production\".")


def where(plan: dict) -> str:
    org = (plan.get("intake") or {}).get("build_in") or {}
    if org.get("production") and org.get("name"):
        return f" It is built in {org['name']}, and {PRODUCTION}."
    read = (plan.get("intake") or {}).get("org_read") or {}  # the org's own answer: said whatever the reply asks, so no yes has to name it (issue 734)
    return f" It is built in {read['name']}, a sandbox or scratch org." if read.get("name") and read.get("sandbox") and not read.get("other") else ""


def access(made: dict) -> str:
    """Who has to be given what, said before the first yes: it was read and said only after it, and the yes was asked for again (issue 726).
    No org is read for the first canvas, so the sets of the org's own are named by the build, in its question."""
    own, who = made["own"], made["who"]
    if made.get("read"):  # which sets open each one was read with the design, and is a line of the reply's own (orgdesign.said, issue 734)
        return " The build gives no access to a field that was there before." if own else ""
    ours = "the permission set Form (Flow User), which opens most of Flow Tool Kit's own questions"
    shown = ", ".join(x.rstrip(" :*") for x in own[:MOST]) + (f" and {len(own) - MOST} more" if len(own) > MOST else "")
    theirs = (f", and a permission set of yours that opens {'the field' if len(own) == 1 else f'the {len(own)} fields'} your org already had ({shown})") if own else ""
    return (f" Before you share the form, give {who} {ours}{theirs}, in Setup. "
            f"The build gives no access to a field that was there before; it reads which sets open each one and names them, and does not ask you again for that.")


def said(made: dict) -> str:
    """", 2 new fields and one permission set, X_Form_Fields, ...: <each field>": what follows the form's own pages and sections."""
    rows = made["fields"]
    if not rows:
        return ", and no new field."
    one = len(rows) == 1
    return (f", {len(rows)} new field{'' if one else 's'}, and {ONE_SET}, {made['permission_set']}, with Read and Edit on "
            f"{'it' if one else 'them'}, given to {made['given_to']}. The new field{' is' if one else 's are'} "
            + "; ".join(f"{r['label'].rstrip(' :*')} ({r['api_name']}, {r['type']}, on {r['object']})" for r in rows) + ".")
