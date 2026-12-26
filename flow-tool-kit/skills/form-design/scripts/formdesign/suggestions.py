"""What an application that signs nowhere is asked, never drawn as part of the form (Q59, issue 487).

A certification statement or a signature goes on a form only when the source has it or the person asked for it. An
application with neither gets one plain question, on the For you to decide board and in the closing lines: "Do you want
to add a certification statement and signature?" (`question`). Nothing is added by default, in either look, and nothing
is ever a card on a page board (issue 481).

plan `suggestions` holds each kind the question covers as {"kind": signature, certify or county, "status": proposed,
approved or declined} (plan-format.md). A status that is neither approved nor declined is still proposed: nothing is
approved by leaving it out. An unanswered one stops neither the draft nor the build: the build leaves it out and its
question names it (build-template's suggestionsleft), and it stays proposed:

- proposed: the question on the For you to decide board, never in `pages`, so it is not built, not counted, not on the
  review screen and not in the field audit. One whose section a plan put in `pages` before the answer is drawn there inside
  a marked box, left off the review screen and the audit, and warned about.
- approved: its section is in `pages` and draws as part of the form. declined: not drawn, and not in `pages`.

`problems` holds the answers and the form together and refuses a signature or certification section nobody asked for.
parity.py reads every board without the marked boxes. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re

from . import planrules
from .nodes import BRAND, el, esc, raw

CERTIFY = re.compile(r"\bI (hereby )?(certify|attest|affirm|declare)\b", re.I)
# A brief's description that asks for the statement itself ("they certify their answers are true"): only then is it drawn
TRUE = r"\btrue (and|&) (complete|correct|accurate)\b"  # "... is true and complete", with or without "I certify"
ASKED = re.compile(r"\bcertif|\battest|" + TRUE, re.I)
# plan.dropped's reason, which the draw's facts line says: an "I certify" statement the description does not ask is
# suggested, never added silently (ftk-start brief-mode, form-design drawing.md, Suggestions)
UNASKED = "not asked for: a certification statement goes on only when the source has one or you ask for it"
# Q59: the one plain question an application that signs nowhere gets, on the decide board and in the closing lines
QUESTION = "Do you want to add a certification statement and signature?"
# A description that asks for the signature itself ("they sign at the end")
SIGN_ASKED = re.compile(r"\bsign(s|ed|ing|ature)?\b", re.I)
COUNTY = re.compile(r"\bcounty\b", re.I)
WORDING = "I certify that the information in this form is true and complete."  # an example, said to be one
KINDS = {"signature": "Signature", "certify": "I certify statement", "county": "County"}
WHY = {"signature": "An application usually closes with a signature, and your form does not ask for one.",
       "certify": "An application usually asks people to certify their answers, and your form does not. The wording shown is an "
                  "example: it is yours to write.",
       "county": "County, in its own section beside the address (an older plan proposed it; it is no longer suggested by default)."}
HEIGHTS = {"signature": 620, "certify": 400, "county": 350}


def name(kind: str) -> str:
    return KINDS[kind]


def held(plan: dict) -> dict:
    """Every suggestion of a known kind, by kind: proposed, approved or declined. The last entry of a kind counts."""
    out = {}
    for s in plan.get("suggestions") or []:
        if isinstance(s, dict) and s.get("kind") in KINDS:
            status = str(s.get("status") or "").strip().lower()
            out[s["kind"]] = status if status in ("approved", "declined") else "proposed"
    return out


def proposed(plan: dict) -> list[str]:
    """The kinds still waiting for an answer, in the order a form asks them: the statement, then the signature under it."""
    waiting = held(plan)
    return [k for k in ("county", "certify", "signature") if waiting.get(k) == "proposed"]


def _answers(plan: dict) -> dict:
    return {(s.get("kind"), str(s.get("title") or s.get("section") or "") if s.get("kind") == SECTION else ""): str(s.get("status") or "").strip().lower()
            for s in plan.get("suggestions") or [] if isinstance(s, dict)}


def answered(before: dict, plan: dict, words: str | None) -> str:
    """An answer to a suggestion is the person's (issue 793: a chat wrote "declined" by itself, twice). Each one these edits record keeps their words, in place; without words, what is wrong."""
    was, now = _answers(before), _answers(plan)
    new = [k for k, status in now.items() if status not in ("", "proposed") and status != was.get(k)]
    if other := [now[k] for k in new if now[k] not in ("approved", "declined")]:
        return f"a suggestion is proposed, approved or declined, never {other[0]!r}"
    if new and not str(words or "").strip():
        names = ", ".join(title or KINDS.get(kind, str(kind)) for kind, title in new)
        return (f"these edits record an answer to what the design suggested ({names}), and nothing says the person gave one. When they did, run this again with --their-words \"<what they wrote>\". "
                "When they did not, leave it proposed: the build leaves it out by itself, and its question names it")
    for s in plan.get("suggestions") or [] if new else []:
        if isinstance(s, dict) and (s.get("kind"), str(s.get("title") or s.get("section") or "") if s.get("kind") == SECTION else "") in new:
            s["words"] = words.strip()
    return ""


def _bare(f: dict) -> str:
    return str(f.get("field") or "").removeprefix("FlowToolKit__")


def _asking(section: dict, kind: str) -> list[dict]:
    """The questions of this section that ask what a suggestion of that kind would add."""
    fields = section.get("fields") or []
    if kind == "signature":
        return [f for f in fields if _bare(f) in planrules.SIGNATURE_FIELDS.values()]
    if kind == "county":
        return [f for f in fields if COUNTY.search(f"{f.get('label') or ''} {_bare(f).replace('_', ' ')}")]
    above = CERTIFY.search(str(section.get("rich_text") or ""))
    return [f for f in fields if f.get("control") == "Checkbox"
            and (above or CERTIFY.search(" ".join(str(f.get(k) or "") for k in ("label", "help", "attestation_text"))))]


def certifies(entry: dict) -> bool:
    """A question that is an "I certify" statement: its label, help or statement says it."""
    words = " ".join(str(entry.get(k) or "") for k in ("label", "help", "attestation_text"))
    return bool(CERTIFY.search(words) or re.search(TRUE, words, re.I))


def unasked(plan: dict) -> bool:
    """A brief whose description does not ask for an "I certify" statement: one is a suggestion, never part of the form
    (issue 477: drawn as a required consent card and counted as a question)."""
    source = plan.get("source") or {}
    return source.get("platform") == "brief" and not ASKED.search(str(source.get("description") or ""))


def early(plan: dict, section: dict) -> list[str]:
    """The kinds nobody has answered that this section of the form already asks, unless the source asks them itself: a
    source's own statement was drawn as a suggestion saying "Your form does not ask for this" (issue 656)."""
    source = planrules.has_source_form(plan)
    asking = {k: _asking(section, k) for k in proposed(plan)}
    return [k for k, fields in asking.items() if fields and not (source and all(f.get("source_id") for f in fields))]


def unanswered(plan: dict) -> set[int]:
    """The questions in `pages` that belong to an unanswered suggestion, by identity: not on the review screen, not in the audit."""
    return {id(f) for page in planrules.pages(plan) for s in page.get("sections") or [] for k in early(plan, s) for f in _asking(s, k)}


def propose_beside(plan: dict, base: pathlib.Path) -> list[str]:
    """The suggestions of an ir.json beside the plan that the plan's own source.ir did not give it: the build names those
    too (build-template reads that file), so the draft shows them. Changes the plan in place, one line per suggestion."""
    try:
        ir = json.loads((base / "ir.json").read_text())
    except (OSError, ValueError):
        return []
    return planrules.propose(plan, ir) if isinstance(ir, dict) else []


def _where(plan: dict, test) -> list[tuple[int, dict]]:
    return [(n, s) for n, page in enumerate(planrules.pages(plan)) for s in page.get("sections") or [] if test(s)]


def places(plan: dict) -> dict:
    """{kind: (page index, the section its card is drawn under, what approving does)} for each proposed kind the form does
    not already ask (`early`). County goes under the address, the statement under the signature the form has; the rest close the form.
    None with the original look: the form is drawn as its source, with nothing the source lacks (`unshown`)."""
    if planrules.is_original(plan):
        return {}
    out, last = {}, (_where(plan, lambda s: True) or [None])[-1]
    for kind in proposed(plan):
        if _there(plan, kind):
            continue
        spot, effect = last, "it is added as the last section of your form"
        if kind == "county":
            address = _where(plan, lambda s: any(f.get("control") == "Address" for f in s.get("fields") or []))
            spot = address[0] if address else last
            effect = "it is added in its own section beside the address" if address else effect
        elif kind == "certify":
            signed = _where(plan, lambda s: _asking(s, "signature"))
            spot = signed[-1] if signed else last
            effect = "it is added " + ("to the signature section" if signed else "at the end of your form") + ", with the wording you choose"
        if spot:
            out[kind] = (*spot, effect)
    return out


def under(plan: dict, page: dict, section: dict) -> list[str]:
    """The kinds whose card is drawn under this section of this page: none. A suggestion is shown only on the For you to
    decide board (`notes`), never drawn on a page board as a section of the form (issue 481: the "I certify" card on page 2
    read as part of the form). `places` still says where an approved one goes."""
    return []


def _controls(kind: str) -> list:
    def column(width, node):
        return el("FTK.Column", {"large": width, "medium": width, "small": 12}, node)
    if kind == "signature":
        return [column(6, el("FTK.TextInput", {"label": "Printed Name"})), column(6, el("FTK.DateInput", {"label": "Date", "type": "date"})),
                column(12, el("FTK.SignaturePad", {"label": "Signature", "required": True}))]
    if kind == "certify":
        return [column(12, el("FTK.Checkbox", {"variant": "attestation", "label": "I certify", "labelHidden": True, "attestationText": WORDING}))]
    return [column(6, el("FTK.TextInput", {"label": "County"}))]


def _heading(plan: dict) -> dict:
    """The heading an approved one would get: on the form's band, or on the frame's border in the title color."""
    saved = planrules.saved_tokens(plan)
    worn = planrules.headings.theme(plan)
    look = planrules.headings.section({"Header_Title__c": "x", "Section_Frame__c": "box",
                                       "Header_Style__c": "classic" if planrules.headings.band(saved) else "outlined"}, saved, worn)
    band, title = look["band"], look["title_color"]
    return {"headerStyle": "classic" if band else "outlined", "headerBackground": band, "titleColor": _bound(title, plan)}


def _bound(color: str, plan: dict):
    """The brand follows the canvas's brand control; any other color is fixed (boards.on_brand)."""
    return BRAND if color.lower() == planrules.style(plan)["brand"].lower() else color


def card(plan: dict, kind: str) -> dict:
    """One suggestion, marked as one: what it is, what approving and declining do, then how it would look."""
    effect = places(plan)[kind][2]
    head = raw('<div class="fd-suggestion-head"><span class="fd-suggestion-pill">Suggestion: not part of your form</span>'
               f'<p><strong>{esc(name(kind))}.</strong> {esc(WHY[kind])}</p>'
               f'<p><strong>Approve:</strong> {esc(effect)}.<br><strong>Decline:</strong> it is not added, and your form stays as you have it.</p>'
               '<p>Nothing is added until you approve it. Answer in a comment on this box, or in your reply.</p></div>')
    look = {"title": name(kind), **_heading(plan)} if kind != "certify" else {"showHeader": False}
    frame = _bound(planrules.headings.frame_color(planrules.headings.theme(plan), planrules.saved_tokens(plan)), plan)
    section = el("FTK.Section", {**look, "frame": "box", "borderColor": frame, "borderSize": 1}, _controls(kind))
    return {**el("div", {"class": "fd-suggestion"}, head, section), "suggestion": kind}


def framed(kinds: list[str], node: dict) -> dict:
    """A section put in `pages` before its suggestion was answered, marked: it is in the plan, and it is still a suggestion."""
    head = raw('<div class="fd-suggestion-head"><span class="fd-suggestion-pill">Suggestion: not approved yet</span>'
               f'<p><strong>{esc(" and ".join(name(k) for k in kinds))}.</strong> Your form does not ask for this; it is suggested here.</p>'
               '<p><strong>Approve:</strong> it stays in your form.<br><strong>Decline:</strong> it is taken out.</p>'
               '<p>Nothing is built until you answer. Answer in a comment on this box, or in your reply.</p></div>')
    return {**el("div", {"class": "fd-suggestion"}, head, node), "early": list(kinds)}


def without(node):
    """A drawn tree with every suggestion card taken out: what is left is the form."""
    if isinstance(node, list):
        return [without(n) for n in node if not (isinstance(n, dict) and n.get("suggestion"))]
    if isinstance(node, dict) and "c" in node:
        return {**node, "c": without(node["c"])}
    return node


def _there(plan: dict, kind: str) -> list[str]:
    return [page.get("Page_Label__c") or f"page {n}" for n, page in enumerate(planrules.pages(plan), 1)
            for s in page.get("sections") or [] if _asking(s, kind)]


def problems(plan: dict) -> list[str]:
    """An answer and the form agree: a declined one is not in the pages, and an approved one is. No answer is never an error."""
    out = []
    if unasked(plan) and held(plan).get("certify") != "approved":
        for page in planrules.pages(plan):
            for section in page.get("sections") or []:
                for f in section.get("fields") or []:
                    if certifies(f):
                        out.append(f"suggestions: {f.get('label')!r} is an \"I certify\" statement the description does not ask for, so it "
                                   "is never part of the form unless the person asks for it (Q59): take it out of the pages")
    out += injected(plan) + section_problems(plan)
    for kind, status in held(plan).items():
        there = _there(plan, kind)
        if status == "declined" and there:
            out.append(f"suggestions: {kind} is declined and {there[0]!r} still asks it, so it would be built. Take it out of the pages, or "
                       "write approved once the person has said so")
        elif status == "approved" and not there and not (kind == "certify" and _attested(plan)):
            out.append(f"suggestions: {kind} is approved and no page asks it, so the form would be built without it. Add its section "
                       "to the pages")
    return out


def injected(plan: dict) -> list[str]:
    """A signature or certification statement nobody asked for and the source does not have (Q59, issue 487): in a brief,
    one its description does not ask for (a plan with no description is not judged); in a source plan, a statement no
    question of the source is behind (a source's signature comes from its own signature mark, so it is never judged
    here). A yes to the question (status approved) is the ask."""
    source, status, out = plan.get("source") or {}, held(plan), []
    brief, words = source.get("platform") == "brief", str(source.get("description") or "")
    for kind in ("signature", "certify"):
        if status.get(kind) == "approved" or (brief and not words) or (not brief and kind == "signature"):
            continue
        for page in planrules.pages(plan):
            for section in page.get("sections") or []:
                fields = _asking(section, kind) if kind == "signature" else [f for f in section.get("fields") or [] if certifies(f)]
                if not fields:
                    continue
                if brief:
                    unasked_here = not (SIGN_ASKED if kind == "signature" else ASKED).search(words)
                else:
                    unasked_here = not any(f.get("source_id") for f in fields)
                if unasked_here:
                    out.append(f"suggestions: {section.get('Header_Title__c') or 'a section'!r} adds {name(kind).lower()} that the "
                               + ("description does not ask for" if brief else "source does not have")
                               + f" (Q59): take it out of the pages; the run asks once instead, \"{QUESTION}\", and it goes in only on a yes")
                    break
    return out


def unknown(s) -> bool:
    """An entry the design has no drawing for."""
    return not (isinstance(s, dict) and (s.get("kind") in KINDS or s.get("kind") == SECTION))


def warnings(plan: dict) -> list[str]:
    """What is drawn all the same: an unanswered suggestion already in the pages, and an entry the design has no drawing for."""
    out = [f"suggestions: {s!r} is not one the design draws ({', '.join([*KINDS, SECTION])}): tell the person about it in your reply"
           for s in plan.get("suggestions") or [] if unknown(s)]
    return out + [f"suggestions: {kind} is not answered and {_there(plan, kind)[0]!r} already asks it. It is drawn there as a suggestion and "
                  "the build leaves it out until it is approved; keep it out of the pages until then" for kind in proposed(plan) if _there(plan, kind)]


def _attested(plan: dict) -> bool:
    """An approved statement in the partner's own words need not say "I certify"."""
    return bool(_where(plan, lambda s: any(f.get("variant") == "attestation" for f in s.get("fields") or [])))


def unshown(plan: dict) -> list[str]:
    """The proposed kinds the canvas does not draw, because the form keeps its original's look and the source has none."""
    return [k for k in proposed(plan) if not _there(plan, k)] if planrules.is_original(plan) else []


def questions(plan: dict) -> list[tuple[str, str]]:
    """(question, what a yes adds) for the proposed kinds no page asks yet (Q59): the signature and certification statement in
    one plain question, County in its own. In both looks, on the For you to decide board, never drawn on a page."""
    kinds, out = [k for k in proposed(plan) if not _there(plan, k)], []
    if "signature" in kinds:
        out.append((QUESTION if "certify" in kinds else "Do you want to add a signature?",
                    "the built-in signature (Printed Name, Date and the pad) is added as the last section of your form"
                    + (", with a statement in your own words" if "certify" in kinds else "")))
    elif "certify" in kinds:
        out.append(("Do you want to add a certification statement?", "a statement in your own words is added to the signature section"))
    if "county" in kinds:
        out.append(("Do you want County added in its own section beside the address?", "County is added in its own section beside the address"))
    return out


def question(plan: dict) -> str:
    """The first of `questions`, the one a closing ask can be ("" with none)."""
    return next((q for q, _ in questions(plan)), "")


def said(plan: dict) -> str:
    """Nothing: the original look asks the same one question as the optimised look (Q59), never an assumption line."""
    return ""


# Issue 542: a brief's suggested sections (the nearest common form's other sections, patterns.brief_start) are the plan's
# suggestions too, {"kind": "section", "section": its common section, "title", "why", "status"}, drawn as cards on the For you
# to decide board so the options are seen, never on a page and never added before a yes. The signature is never one: the
# Q59 question asks it.
SECTION = "section"
NOT_SECTIONS = {"signature"}


def sections(plan: dict, status: str | None = "proposed") -> list[dict]:
    """The plan's section suggestions, each once by its common section (the last entry counts), with `status` (None: all)."""
    out: dict = {}
    for s in plan.get("suggestions") or []:
        if isinstance(s, dict) and s.get("kind") == SECTION and (s.get("section") or s.get("title")):
            state = str(s.get("status") or "").strip().lower()
            out[str(s.get("section") or s.get("title"))] = {**s, "status": state if state in ("approved", "declined") else "proposed"}
    return [s for s in out.values() if status is None or s["status"] == status]


def _titles(plan: dict) -> set[str]:
    return {str(s.get("Header_Title__c") or s.get("Title__c") or "").strip().lower()
            for page in planrules.pages(plan) for s in page.get("sections") or []}


def propose_sections(plan: dict, ir: dict | None = None) -> list[str]:
    """A brief's suggested sections the plan does not hold yet, written as proposed, in place. Each card's why is the
    package's own starter template that has the section, and what the section collects. One line per suggestion written."""
    source = plan.get("source") or {}
    words = str(source.get("description") or ((ir or {}).get("source") or {}).get("description") or "").strip()
    if source.get("platform") not in (None, "", "brief") or not words:
        return []
    try:
        import patterns  # the shared library beside draw_plan.py (../../shared/lib)
        start = patterns.brief_start(words)
    except Exception:  # the design system's patterns folder is not here: nothing to suggest
        return []
    held_, drawn, new = {str(s.get("section") or s.get("title")) for s in sections(plan, None)}, _titles(plan), []
    for s in start.get("suggested") or []:
        pattern, title = str(s.get("pattern") or ""), str(s.get("title") or "").strip()
        if not title or pattern in NOT_SECTIONS or pattern in held_ or title.lower() in drawn:
            continue
        what = patterns.subtitle(pattern)
        why = (f"The package's {start['nearest']} template has it." if start.get("nearest") else "Forms like this often have it.") \
            + (f" {what}" if what else "")
        new.append({"kind": SECTION, "section": pattern, "title": title, "why": why, "status": "proposed"})
    if new:
        plan["suggestions"] = list(plan.get("suggestions") or []) + new
    return [f"suggestions: + section {s['title']} (proposed)" for s in new]


def section_problems(plan: dict) -> list[str]:
    """A section suggestion's answer and the form agree: an approved one is a section of the form, a declined one is not."""
    drawn, out = _titles(plan), []
    for s in sections(plan, None):
        there = str(s.get("title") or "").strip().lower() in drawn
        if s["status"] == "approved" and not there:
            out.append(f"suggestions: section {s.get('title')!r} is approved and no page has it, so the form would be built without it. "
                       "Add it to the pages with its common section's shape")
        elif s["status"] == "declined" and there:
            out.append(f"suggestions: section {s.get('title')!r} is declined and a page still has it, so it would be built. Take it out")
    return out


def starter_line(plan: dict, ir: dict | None = None) -> str:
    """Issue 546: one line, a note and never an ask, when a brief's description names one of the package's starter
    templates (patterns.starter_template): it ships in the org, ready to use from Explore Templates. "" otherwise."""
    source = plan.get("source") or {}
    words = str(source.get("description") or ((ir or {}).get("source") or {}).get("description") or "").strip()
    if source.get("platform") not in (None, "", "brief") or not words:
        return ""
    try:
        import patterns
        found = patterns.starter_template(words)
    except Exception:
        return ""
    if not found:
        return ""
    return (f"Starter template: Flow Tool Kit ships a {found['title']} template. Open the Explore Templates tab to use it, or "
            "paste template JSON with Import Template there.")


def notes(plan: dict) -> list[str]:
    """The For you to decide board's lines: the one question for what no page asks (Q59), and a marked one already in the pages."""
    out = [f"- Question: {q} Yes: {effect}. No: nothing is added." for q, effect in questions(plan)]
    return out + [f"- Suggestion, not approved yet: {name(k)}. Approve: it stays in your form. Decline: it is taken out."
                  for k in proposed(plan) if _there(plan, k)]
