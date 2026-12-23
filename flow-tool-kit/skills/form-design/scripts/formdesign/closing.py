"""The reply's one closing ask (issue 452). A first canvas used to end on two: the brand kit's offer and the
build step, or a fillable PDF's "is that right?" beside the look question. A draw gathers everything it could ask, in
order of what the person must decide first, and prints one as the reply's ask; each of the others is one statement the
person can take up, never a second question.

Every ask a reply makes is one this module prints (issue 469: a brief's "Tell me which of those to add" and the brand
kit's question closed one reply, and a "[program contact]" on the Confirmation board was never asked). A statement asks
nothing: no question mark and no "tell me" or "say so" (pinned by tests/skills/form-design/test_retest_469.py). The
build line (BUILD) is one of the draw's statements too, printed until the form is in an org, so the chat never words
the build step itself (issue 528).

Python 3 standard library only.
"""
from __future__ import annotations

import re

from . import built, steptables  # the shared lib is on the path through built
import chatcreates  # noqa: E402  what a chat can add to a list
import partwords  # noqa: E402  a flow is a file somebody deploys, and what the form does without it
import paymentstep  # noqa: E402  a payment that waits for the flow with its amount
import reusedcomponent  # noqa: E402  a component as the person knows it, and how well it matches

# Issue 472: this line said "at its end" while the draw's last line says the reply ends with the canvas link, and a brief's
# reply (the most closing lines) ended on the ask with no link: the ask is the last thing before the link, never after it
ONE = "The reply's one ask, as it is, last before the canvas link that ends the reply (ask nothing else in this reply; the next step is a statement, never a second question)"
STATED = "Not asked in this reply, which has its one ask: say it as one statement, as it is"
# Issue 528: the build step was the chat's own line, and every 2.2.53 brief reply worded it as a second ask ("Tell me which
# org it goes in"). The draw prints it, said as printed; which org is asked only when the build starts (asking.md)
BUILD = "Nothing is in Salesforce yet; the build starts in the org you name, after a yes that names it."
BUILD_SAID = "The build line, said once as printed, a statement before the one ask, never a question about the org"
# A placeholder the starter writes into the form's own words ("[program contact]", "[two business days]")
PLACEHOLDER = re.compile(r"\[[^\[\]<>{}]{2,60}\]")
REUSED = "Each reuse and how well it matches, said in this reply as printed, a statement"
CHOICES = "Choices a field does not have, said in this reply as printed, a statement. Never another choice in its place: that changes what an answer means"
PAYMENT = "The payment that waits for its amount, said in this reply as printed, a statement"
FLOWS = ("Each flow this design needs, said in this reply as printed, a statement: the way without a flow first. Never offer to save a flow in the org or ask a yes for it")
PICTURES = "Each picture that is not on the form yet, said in this reply as printed, a statement"
TABLE = "A limit in the original's own table to check, said in this reply as printed and never worked out again, a statement"
# Words before a clickable question card fold away with the steps, so a reply that ended in one showed nobody its version (issue 712)
IN_VIEW = "unless an earlier reply said it and asked its question in plain text: words before a question card fold away, so after a card it is said here"
VERSION = f"The reply's second line, right under the opening, {IN_VIEW}"
READ = f"Then the read's own line, {IN_VIEW}"
SHOWN = ("Confirmation_Page_Message__c", "Offline_Message__c")  # the template's words the Confirmation board draws


def lines(asks: list, indent: str = "    ", built: bool = False) -> list[str]:
    """`asks`: (how the ask is introduced, the ask's own words, the same thing as a statement), most pressing first.
    The first is asked; the rest are stated. Printed in the order the reply says them: the statements, then the build
    line while the form is in no org yet (`built` false), then the one ask, last before the canvas link (issue 528)."""
    kept = [a for a in asks if a and a[1]]
    out = [f"{indent}{STATED}: {statement}" for _, _, statement in kept[1:] if statement]
    if not built:
        out.append(f'{indent}{BUILD_SAID}: "{BUILD}"')
    if kept:
        how, ask, _ = kept[0]
        out.append(f"{indent}{ONE}. {how}\n{indent}" + ask.replace("\n", "\n" + indent))
    else:
        out.append(f"{indent}This reply asks nothing: it ends on the canvas link and the next step as one statement.")
    return out


def reuses(plan: dict) -> list[str]:
    """Each component of the org or the package a section reuses, or will, with how well it matches: said in the first reply about the
    design, never kept for the build question (issue 705)."""
    out = []
    for c in plan.get("components") or []:
        match = c.get("library_match") or {}
        if not match.get("name") or match.get("answer") == "new":
            continue
        close = f" ({reusedcomponent.percent(match)})" if match.get("score") else ""
        then = ("which it reuses" if c.get("decision") == "reuse" else "which the build reuses unless you say to build it new"
                if reusedcomponent.by_default(match) else "built new unless you name the component in your yes")
        out.append(f"{match.get('section') or 'A section'}: {reusedcomponent.called(match)}{close}, {then}.")
    return out


def choices(plan: dict) -> list[str]:
    """Each question whose field lacks some of its choices, and what a chat can do about it, true for that field (issue 705)."""
    return [chatcreates.choice_ways(str(f.get("label") or f["field"]), str(f["field"]), f["add_values"], obj=s.get("object")) + "."
            for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if chatcreates.lacking(f)]


def facts(plan: dict, ir: dict | None) -> list[str]:
    """The statements about this form a person acts on, each with how it is said (issue 712): the payment that waits for a flow, a picture nobody
    found in the org, a limit in the source's own table that goes the wrong way."""
    waits = paymentstep.waits_for(plan)
    out = [f'{PAYMENT}: "{paymentstep.waiting(waits)}."'] if waits and not in_org(plan) else []
    out += [f'{FLOWS}: "{line}."'.replace('.."', '."') for line in partwords.design(plan)] if not in_org(plan) else []
    out += [] if built.missing() else [f'{PICTURES}: "{note}"' for note in built.picture_notes(plan)]
    return out + [f'{TABLE}: "{line}"' for line in steptables.lines(ir)]


def in_org(plan: dict) -> bool:
    """The form is in an org: build-template wrote the template's id into the plan (plan-keys.md, build.template_id)."""
    build = plan.get("build")
    return isinstance(build, dict) and bool(build.get("template_id"))


def placeholders(plan: dict) -> list[str]:
    """Each placeholder the Confirmation board shows, in order, once."""
    template = plan.get("template") or {}
    found: list = []
    for key in SHOWN:
        for words in PLACEHOLDER.findall(str(template.get(key) or "")):
            if words not in found:
                found.append(words)
    return found


def plain(placeholder: str) -> str:
    """A placeholder as the person reads it: its words, never the brackets ("[program contact]" is "program contact")."""
    return placeholder.strip("[] ")


def placeholder_ask(plan: dict) -> tuple | None:
    """A placeholder on the canvas is named in the closing lines: asked when it is the reply's one ask, else stated. The
    words the person reads never carry the bracketed placeholder itself (issue 488 item 4)."""
    found = placeholders(plan)
    if not found:
        return None
    names = ", ".join(plain(p) for p in found)
    asked = next((str(q.get("ask")) for q in plan.get("questions") or []
                  if q.get("placeholder") in found or any(p in str(q.get("ask") or "") for p in found)), None)
    return (f"The Confirmation board has a blank for the {names}, which the source did not fill:",
            asked if asked and not PLACEHOLDER.search(asked) else f"What should the confirmation give for the {names}?",
            f"The confirmation leaves the {names} blank for now, and the For you to decide board names it.")


def brief_offer(plan: dict, ir: dict | None) -> tuple | None:
    """A form from a description: the nearest common form's other sections and the parts the description left out, offered
    in the closing lines, never in a reply of their own (ftk-start brief-mode.md, step 2). From the description kept in the
    read (capture.json's "description"), so the offer is the run's, never the chat's."""
    words = str(((ir or {}).get("source") or {}).get("description") or "").strip()
    if not words:
        return None
    try:
        import patterns  # the shared library beside draw_plan.py (../../shared/lib)
        start = patterns.brief_start(words)
    except Exception:  # the design system's patterns folder is not here: nothing to offer
        return None
    drawn = {str(s.get("Header_Title__c") or s.get("Title__c") or "").strip().lower()
             for page in plan.get("pages") or [] for s in page.get("sections") or []}
    from . import suggestions  # Q59: the one plain question covers the signature, so it is not offered twice
    if suggestions.question(plan):
        drawn |= {"signature", "certify", "certification"}
    # Issue 542: a suggested section already answered is not offered again; one still proposed is a card on the board
    answered = {str(s.get("title") or "").strip().lower() for s in suggestions.sections(plan, None) if s["status"] != "proposed"}
    offered = [str(s.get("title")) for s in start.get("suggested") or []
               if s.get("title") and str(s["title"]).strip().lower() not in drawn | answered]
    carded = bool(suggestions.sections(plan))
    offered += [f"{part} (in {a.get('title')})" for a in start.get("asked") or [] for part in a.get("more_parts") or []]
    if not offered:
        return None
    names = ", ".join(offered)
    board = " The suggested sections are cards on the For you to decide board." if carded else ""
    return ("What forms like this often also have, from the description's nearest common form; each is added only on a yes:",
            f"Forms like this often also have: {names}.{board} "
            + ("Add any of the suggested sections on the board?" if carded else "Want any of them?") + " Each is added only if you say yes.",
            f"Forms like this often also have {names}; none is on the form unless you add it.")
