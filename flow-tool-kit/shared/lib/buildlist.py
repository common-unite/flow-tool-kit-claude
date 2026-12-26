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
# settled at the draw (issue 748); the name of the record and the title a visitor reads are two things (issue 776)
NAME_TAKEN = "The name {form} is taken in your org, so the form will be saved as {name}; {shows}. A yes takes that name, and a yes that gives another name takes yours."
# What the built banner shows then, which is all that line may promise (issue 776)
SHOWS_OWN = "visitors still see {title}, in a header that shows it. If your org can't make that header, the banner shows {name} instead, and the build's reply says so"
# A guest sees a header of the org's own only through a sharing rule no chat can make, and without it the whole form is blank: so a form guests may open keeps the packaged one
GUEST_RULE = "a guest sharing rule on Form Component: Read, where Record Type is Record Component"
SHOWS_PUBLIC = ("visitors read {name} in its banner, because a form that people can open without signing in keeps Flow Tool Kit's own banner. A header that shows {title} is a later step, "
                f"in Claude Code or by an admin, and it needs {GUEST_RULE}. If only people who are signed in fill it in, say so, and the build makes that header")
# Nobody said who fills it in, so nothing says that guests can open it (issue 821)
SHOWS_UNSAID = ("visitors read {name} in its banner, which is Flow Tool Kit's own. If only people who are signed in fill it in, say so, and the build makes a header that shows {title}. For any other form that header is a "
                f"later step, in Claude Code or by an admin, and it needs {GUEST_RULE}")
STARTS_AS = "public guests"  # what form-design's draw writes before anybody said who fills the form in: a safe start, and nobody's word
SHOWS_NAMED = "its banner is the header your org has, {header}, which shows {name} wherever it takes the form's name"
SHOWS_SAME = "visitors read that name too, as this design's title has it"
MOST = 4  # fields of the org's own named in the first reply; the build's question names every one
LISTED = "the For you to decide board lists"  # how a line of the reply says where its list is (issue 785)


def taken(plan: dict) -> str:
    """The name another form of the org has, when this one is saved under its next free number; "" when the form keeps its own name."""
    name = str((plan.get("template") or {}).get("Name") or "").strip()
    was = str(((plan.get("intake") or {}).get("org_read") or {}).get("name_taken") or "").strip()
    return was if was and re.fullmatch(re.escape(was[:76].rstrip()) + r" \d+", name) else ""


def visible_title(plan: dict) -> str:
    """The title a visitor reads: the one the person or the source gave. The record's name, which only the org's own people see, may carry a number after it (issue 776:
    three canvases showed "... 5" in the banner and on every page)."""
    template = plan.get("template") or {}
    name, own = str(template.get("Name") or "").strip(), str((template.get("banner") or {}).get("title") or "").strip()
    return (own or taken(plan)) if taken(plan) else name


def own_title(plan: dict) -> str:
    """The visible title the built header has to hold itself, "" when the record's name is the title: the shared headers merge {{Name}}."""
    title = visible_title(plan) if taken(plan) else ""
    return title if title != str((plan.get("template") or {}).get("Name") or "").strip() else ""


def named_header(plan: dict) -> str:
    """The header the design names, which a build uses as it is; "" when the build chooses one."""
    name = str((plan.get("template") or {}).get("FormQualifiedApiName_Header__c") or "").strip()
    return name or ("a header of its own" if plan.get("header") == "metadata" else "")


_SIGNED_IN = re.compile(r"\b(?:signed|logged) in\b")
_INSIDE = {"staff", "employee", "employees", "admin", "admins", "administrator", "administrators", "internal", "portal", "intranet", "authenticated", "colleague", "colleagues"}
_BESIDE = {"the", "our", "your", "their", "all", "only", "just", "of", "in", "on", "to", "for", "who", "are", "a", "an", "org", "organization", "office", "team", "user", "users", "member", "members",
           "people", "person", "salesforce", "account", "accounts", "with", "use", "site", "s"}
_OUTSIDE = re.compile(r"\b(?:guests?|public|anonym\w*|visitors?)\b|\b(?:not|never|no|without)\b")


def signed_in_only(plan: dict) -> bool:
    """Whether the design says that everybody who fills this in is signed in. Every group it names has to be one of them: what is not known, or not said, is a form guests may open."""
    text = re.sub(r"[-_']", " ", str((plan.get("intake") or {}).get("audience") or "").lower())
    text = re.sub(r"\b(?:not|never|no)(?: for| open to)?(?: the)? (?:public|guests?|visitors?|anonymous users?)\b", " ", text)
    groups = [words for part in re.split(r"[^a-z0-9 ]|\b(?:and|or|plus)\b", text) if (words := part.split())]
    inside = lambda words: not _OUTSIDE.search(" ".join(words)) and (  # noqa: E731
        bool(_SIGNED_IN.search(" ".join(words))) or bool(_INSIDE & {*words}) and {*words} <= _INSIDE | _BESIDE)
    return bool(groups) and all(map(inside, groups))


def public_said(plan: dict) -> bool:
    """Whether somebody said that people who are not signed in fill this in."""
    intake = plan.get("intake") or {}
    text = str(intake.get("audience") or "").lower()
    return not (intake.get("starter") and text == STARTS_AS) and not signed_in_only(plan) and bool(re.search(r"\b(?:guests?|public|anonym\w*|visitors?|anyone)\b|\bnot (?:signed|logged) in\b", text))


def own_header(plan: dict) -> str:
    """The title of the header a chat's build makes for this form; "" when it makes none."""
    return own_title(plan) if not named_header(plan) and signed_in_only(plan) else ""


def name_line(plan: dict) -> str:
    """NAME_TAKEN for this form, for the reply and the notes' board; "" when its name is free."""
    if not taken(plan):
        return ""
    held = {"form": taken(plan), "name": str(plan["template"]["Name"]).strip(), "title": visible_title(plan), "header": named_header(plan)}
    return NAME_TAKEN.format(**held, shows=(SHOWS_NAMED if named_header(plan) else SHOWS_OWN if own_header(plan) else (SHOWS_PUBLIC if public_said(plan) else SHOWS_UNSAID) if own_title(plan) else SHOWS_SAME).format(**held))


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
    return {"own": own, "read": bool(read.get("name") and not read.get("other") and (read.get("guests") or read.get("opens"))), "who": fields.who_fills_it_in(plan), "fields": rows, "permission_set": fields.permission_set_name(plan) if rows else "", "given_to": (read.get("me") or CHAT if chat else fields.ASSIGNED_TO) if rows else ""}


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
                f"{organization['Id']}, on the org: line of spec.txt and draw again.")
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
