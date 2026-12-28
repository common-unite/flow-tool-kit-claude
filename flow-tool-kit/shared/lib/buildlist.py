"""What the design and the build both say of a form's name, its header and the org it goes into: one copy, so the canvas and the build cannot drift apart (issues 717, 748 and 776).

    builder(skill_dir, module)       build-template's own module, read from there and never copied
    kind_named(org)                  "sandbox" or "production" when the words that name an org say which, else ""
    wrong_org(plan, organization)    why the build stops: the org read is production and a sandbox was named (intake.org_kind), "" when it goes on

Python 3 standard library only.
"""
from __future__ import annotations

import importlib
import re
import sys

import siblings

SAME_NAME = "Your org already has a form named {form}, and this one would be another with that name."
# settled at the draw (issue 748); the name of the record and the title a visitor reads are two things (issue 776)
NAME_TAKEN = "The name {form} is taken in your org, so the form will be saved as {name}; {shows}. To give it another name, say it with \"build it\"."
# What the built banner shows then, which is all that line may promise (issue 776)
SHOWS_OWN = "visitors still see {title}, in a header that shows it. If your org can't make that header, the banner shows {name} instead, and the build's reply says so"
# A guest sees a header of the org's own only through a sharing rule no chat can make, and without it the whole form is blank: so a form guests may open keeps the packaged one
GUEST_RULE = "a guest sharing rule on Form Component: Read, where Record Type is Record Component"
SHOWS_PUBLIC = ("visitors read {name} in its banner, because a form that people can open without signing in keeps Flow Tool Kit's own banner. A header that shows {title} is a later step, "
                f"in Claude Code or by an admin, and it needs {GUEST_RULE}. If only people who are signed in fill it in, say so, and the build makes that header")
# Nobody said who fills it in, so nothing says that guests can open it (issue 821)
SHOWS_UNSAID = ("visitors read {name} in its banner, which is Flow Tool Kit's own. If only people who are signed in fill it in, say so, and the build makes a header that shows {title}. For any other form that header is a "
                f"later step, in Claude Code or by an admin, and it needs {GUEST_RULE}")
SHOWS_NAMED = "its banner is the header your org has, {header}, which shows {name} wherever it takes the form's name"
SHOWS_SAME = "visitors read that name too, as this design's title has it"
NOT_LOOKED = "I have not checked this form against your org yet. The build does that first."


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


# "Anyone" alone is no guest ("anyone who rents a plot"): only anyone with the link, on the web or without signing in is (issue 679)
_NOT_SIGNED_IN = re.compile(r"\banyone\b[^.;]*?\b(?:with (?:the|a) link|online|on the (?:web|internet)|website|without (?:an? )?(?:account|login|signing|logging)|"
                            r"(?:not|never) (?:signed|logged|signing|logging))\b|^\W*anyone\W*$|\b(?:not|never|without) (?:signed|logged|signing|logging)[ -]in\b")
_KINDS = (("guest", ("guest", "public", "anonym", "visitor")), ("portal", ("portal", "community", "member", "signed-in", "signed in", "logged in")), ("staff", ("internal", "staff", "employee", "admin")))
_THEY = r"(?:our |the |your |all |any )*"
_DO = r"(?:fill|complet|sign up|appl(?:y|ies)|register|enrol|submit|request|renew)"
_SAID = (("guest", re.compile(r"(?:\b(?:not|never|without|no need to|nobody|no one)|n.t)\s+(?:\w+\s+){0,4}?(?:sign|log)(?:ed|ging|ing)?[ -]?in\b|\b(?:general )?public\b(?=[^.;]*\b" + _DO + r")|\b(?:for|from|by|open to) the (?:general )?public\b|\bpublic (?:\w+ ){0,2}form\b"
                              r"|\banyone\b[^.;]{0,40}\b(?:with the link|online|on the (?:web|internet))\b|\bwebsite visitors\b", re.I)),
         ("signed", re.compile(r"\b(?:signed|logged)[ -]?in\b|\b(?:signs?|logs?) in (?:to|first|before)\b|\bportal\b", re.I)),
         ("members", re.compile(r"\b(?:for|by|from) " + _THEY + r"(?:(?!family|household|staff|board|team|crew|committee)\w+ )?members\b(?! of)|(?<!family )(?<!household )(?<!staff )(?<!board )(?<!team )\bmembers (?:can |will |to |must )?(?:use\b|" + _DO + ")", re.I)),
         ("staff", re.compile(r"\b(?:for|(?:fill\w*|complet\w+)(?: in| out)? by) " + _THEY + r"(?:\w+ )?(?:staff|employees|case ?workers)\b(?! (?:members? )?(?:to )?(?:review|approv|follow|check|see))|\b(?:staff|employees|case ?workers) (?:members? )?(?:can |will |to |must )?" + _DO
                              + r"|\binternal (?:\w+ )?form\b", re.I)))


def audience_in(words) -> str:
    """Who fills the form in, from the person's own words, as the plan keeps it (intake.audience); "" when they did not say. Nothing else may write one: a form for signed-in families was drawn, and its
    email asked about, as one that people who are not signed in fill in, because every design started as "public guests" (issue 828)."""
    words = " ".join(str(words or "").split())
    found = [name for name, said in _SAID if said.search(words)]
    if "guest" in found and "signed" in found and not re.search(r"\bpublic\b", words, re.I):
        found.remove("signed")  # "without signing in" is no sign-in
    names = {"guest": "the public", "signed": "signed-in people", "members": "members", "staff": "staff"}
    return " and ".join(names[x] for x in found if not (x == "members" and "signed" in found))


def who(plan: dict) -> tuple:
    """Of "guest", "portal" and "staff", who the plan says fills this form in, () when nobody said: the one reading of it, and () is never taken for the public."""
    intake = plan.get("intake") or {}
    text = str(intake.get("audience") or "").lower()
    if intake.get("starter") and text == "public guests":  # what a version before 2.2.117 wrote on every new design: nobody's word (issue 817)
        return ()
    text = re.sub(r"\b(?:no|not|never|without)\b[^,.;]*", "", _NOT_SIGNED_IN.sub(" guests ", text))  # "internal staff, not the public" names staff only
    return tuple(name for name, keys in _KINDS if any(k in text for k in keys))


def public_said(plan: dict) -> bool:
    """Whether somebody said that people who are not signed in fill this in."""
    return "guest" in who(plan) and not signed_in_only(plan)


def guests_may(plan: dict) -> bool:
    """Whether people who are not signed in may be among them: said so, or nobody said who it is, so what only suits a form for staff is not used on it."""
    return "guest" in who(plan) or not who(plan)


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
