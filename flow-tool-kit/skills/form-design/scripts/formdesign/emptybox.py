"""A box, or a page, on which nobody could answer anything is not drawn, and the reply says where its questions went (issue 754).

A FormAssembly form shows returning members their membership, filled in and locked. Its rule read a value nobody sees, so the design showed everyone
five empty locked boxes: such a box now shows once it is filled in, and to nobody else. And once the payment was left for later, a page still opened
with an empty type and an empty amount. A box with no rule whose every question is locked, with nothing in the design to fill it, comes off the form
and is kept whole in ``plan["left_off"]``. On every draw each one is put back first (`restore`) and judged again by the same test (`apply`), so it is on
the form as soon as something fills it, a prefill flow, a link's parameter, the payment turned on, or ``empty_boxes`` in ``keep``, whatever came first.

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import re

from . import askedfor, conditions, planrules
import paymentstep  # noqa: E402  the shared lib, on the path through planrules

KEEP = "empty_boxes"
NUMBER = re.compile(r"^(\d+)(?= \S)")


def _title(part: dict) -> str:
    return re.sub(r"^\d+ (?=\S)", "", str(part.get("Header_Title__c") or part.get("Title__c") or part.get("Page_Label__c") or "")).strip(" :*")


def _filled(plan: dict) -> bool:
    """A prefill flow may fill any locked question, so with one named nothing is empty for sure."""
    return paymentstep.prefill_flow(plan) not in (None, "Bypass")


def _locked(plan: dict, section: dict, read: set) -> bool:
    """Nobody can answer anything in it, and nothing on the form reads it."""
    asked = [f for f in section.get("fields") or [] if not planrules.is_address_part(f)]
    if not asked or section.get("Component_Type__c") in ("Flow", "Lightning Web Component") or section.get("condition"):
        return False
    return all(f.get("read_only") and f.get("source_id") and str(f["source_id"]) not in read and planrules._bare(f.get("field")) not in read
               and not askedfor.holds(plan, "field", askedfor.field_id(f), "read_only") for f in asked)


def _given(plan: dict, section: dict) -> bool:
    """A link's parameter fills one of its questions."""
    given = {planrules._bare(p.get("field")) for p in plan.get("url_parameters") or [] if isinstance(p, dict)}
    return any(planrules._bare(f.get("field")) in given for f in section.get("fields") or [])


def _read(plan: dict) -> set:
    """What a rule or the payment reads: the box that holds it stays, so nothing is decided by a question that is gone."""
    out = set()
    for _, rule in conditions.iter_rules(plan):
        for c in rule.get("conditions") or []:
            out |= {str(c.get("source_id")), planrules._bare(c.get("field"))}
    amount = (plan.get("payment") or {}).get("amount") if not paymentstep.later(plan.get("payment") or {}) else None
    if isinstance(amount, dict):
        out |= {str(amount.get("source_id")), planrules._bare(amount.get("field"))}
    return out - {"", "None"}


def _filled_rule(section: dict) -> dict:
    """Shown when one of its own locked answers is there: its number or Id where it has one."""
    asked = [f for f in section["fields"] if not planrules.is_address_part(f)]
    f = next((f for f in asked if re.search(r"\b(number|id)\b", str(f.get("label") or ""), re.I)), asked[0])
    return {"label": f"{str(f.get('label') or 'It').strip(' :*')} is filled in", "object": f.get("object") or "Form_Submission__c", "mode": "showWhen", "type": "AND",
            "conditions": [{"field": f["field"], "operator": "NOTBLANK", "source_id": f["source_id"]}]}


def _ours(section: dict) -> bool:
    """Its show rule is the one `_filled_rule` wrote, not one the person gave it since."""
    own = {planrules._bare(f.get("field")) for f in section.get("fields") or []}
    tests = (section.get("condition") or {}).get("conditions") or []
    return len(tests) == 1 and tests[0].get("operator") == "NOTBLANK" and planrules._bare(tests[0].get("field")) in own


def _runs(plan: dict) -> bool:
    return not planrules.is_built(plan) and planrules.has_source_form(plan)


def restore(plan: dict) -> list:
    """Every box this took off or gave a rule, back as the form has it, so the rules and `apply` judge the whole form as it is now. Returns what to hand
    to `apply`: the boxes that were off, and those that were shown when filled in."""
    if not _runs(plan):
        return []
    was = []
    for box in sorted(plan.pop("left_off", None) or [], key=lambda b: b["at"]):
        pages, section = planrules.pages(plan), box["section"]
        page = next((p for p in pages if any(s.get("component") in box["beside"] for s in p.get("sections") or [])), None)
        if page is None:
            page = {**box["page"], "sections": []}
            if box.get("header_lent") and pages and pages[0].get("header") == page.get("header"):
                pages[0].pop("header")
            plan["pages"].insert(min(box["at"][0], len(pages)), page)
        page["sections"].insert(min(box["at"][1], len(page["sections"])), section)
        if box["component"]:
            plan.setdefault("components", []).insert(box.get("component_at", len(plan.get("components") or [])), box["component"])
        gone = {str(f.get("source_id")) for f in section.get("fields") or []}
        plan["dropped"] = [d for d in plan.get("dropped") or [] if not (isinstance(d, dict) and d.get("left_off") and str(d.get("source_id")) in gone)]
        was.append(("off", section.get("component")))
    for section in (s for p in planrules.pages(plan) for s in p.get("sections") or [] if s.get("shown_when_filled")):
        if _ours(section):
            section.pop("condition")
            was.append(("shown", section.get("component")))
        section.pop("shown_when_filled")
    if any(kind == "off" for kind, _ in was):
        renumber(plan)
    return was


def apply(plan: dict, before: list | None = None) -> list[str]:
    """Take each empty box off, as the form is now. One line for each that is not as it was on the last draw (`before`, from `restore`)."""
    if not _runs(plan):
        return []
    before = restore(plan) if before is None else before
    lines, now = [], []
    keep, filled = planrules.kept(plan, KEEP), _filled(plan)
    read, took = _read(plan), False
    later = paymentstep.later(plan.get("payment") or {})
    unsettled = {r.get("which"): r for r in plan.get("unsettled_rules") or [] if r.get("what") == "section"}
    whole = [(p, page, list(page.get("sections") or [])) for p, page in enumerate(planrules.pages(plan))]
    order = [c.get("key") for c in plan.get("components") or []]
    for p, page, sections in [] if keep else whole:
        for s, section in enumerate(sections):
            if not _locked(plan, section, read):
                continue
            shown = str((unsettled.get(section.get("component")) or {}).get("source_rule") or "").rstrip(".")
            if shown:  # the original's own rule, by what the form can read: the box shows once a prefill or a link has filled it, and to nobody else
                section["condition"], section["shown_when_filled"] = _filled_rule(section), shown
                now.append(("shown", section.get("component")))
                if now[-1] not in before:
                    lines.append(f"{_title(section)}: shown when it is filled in (the original: {shown})")
                continue
            if filled or _given(plan, section) or sum(len(x.get("sections") or []) for x in planrules.pages(plan)) == 1:
                continue
            why = "payment" if later and p == len(whole) - 1 else "locked"
            component = next((c for c in plan.get("components") or [] if c.get("key") == section.get("component")), {})
            plan.setdefault("left_off", []).append({
                "section": copy.deepcopy(section), "component": copy.deepcopy(component), "page": {k: copy.deepcopy(v) for k, v in page.items() if k != "sections"},
                "at": [p, s], "beside": [x.get("component") for x in sections if x is not section], "why": why,
                **({"component_at": order.index(component["key"])} if component.get("key") in order else {})})
            page["sections"] = [x for x in page["sections"] if x is not section]
            plan["components"] = [c for c in plan.get("components") or [] if c is not component]
            for f in section.get("fields") or []:
                if f.get("source_id"):
                    plan.setdefault("dropped", []).append({"source_id": f["source_id"], "left_off": True,
                                                           "reason": f"nobody types it and nothing in this design fills it: {_title(section)} is not drawn"})
            now.append(("off", section.get("component")))
            if now[-1] not in before:
                lines.append(f"{_title(section)}: not drawn, nobody could answer anything in it")
            took = True
    if took:
        first = planrules.pages(plan)[0]
        plan["pages"] = [page for page in planrules.pages(plan) if page.get("sections")]
        if first.get("header") and not first.get("sections") and "header" not in plan["pages"][0]:
            plan["pages"][0]["header"] = copy.deepcopy(first["header"])
            next(box for box in plan["left_off"] if box["at"][0] == 0)["header_lent"] = True
        renumber(plan)
    here = {s.get("component"): s for _, _, sections in whole for s in sections}
    lines += [f"{_title(here[key])}: back on the form, now that something fills it" for kind, key in before if kind == "off" and (kind, key) not in now and key in here]
    lines += [f"{_title(here[key])}: shown to everyone" for kind, key in before if kind == "shown" and (kind, key) not in now and key in here]
    return lines


def left(plan: dict) -> set:
    """The source ids of the questions in a box that is not drawn: left out for a reason the reply gives."""
    return {str(f.get("source_id")) for box in plan.get("left_off") or [] for f in box["section"].get("fields") or [] if f.get("source_id")}


def said(plan: dict) -> list[str]:
    """For the reply: each box that is not drawn, what was in it, and what brings it back."""
    out = [f"“{_title(s)}” is hidden until {str(s['condition']['label']).removesuffix(' is filled in')} is filled in. Your original shows it only when {s['shown_when_filled']}, a value people "
           "never see. A prefill flow fills it in for the people it is for, so tell me if you want that."
           for p in planrules.pages(plan) for s in p.get("sections") or [] if s.get("shown_when_filled") and s.get("condition")]
    pages = {str(p.get("Page_Label__c")) for p in planrules.pages(plan)}
    for box in plan.get("left_off") or []:
        names = [str(f.get("label") or "").strip(" :*") for f in box["section"].get("fields") or [] if not planrules.is_address_part(f)]
        listed = f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else names[0]
        page = str(box["page"].get("Page_Label__c") or "").strip(" :*")
        what = f"“{_title(box['section'])}” is not on the form" + (f", and neither is the page {page}, which held nothing else" if box["page"].get("Page_Label__c") not in pages and page else "")
        one = "it" if len(names) == 1 else "them"
        why = {"payment": f"It shows {listed}, which nobody types, and with the payment left for later nothing gives {one}",
               "locked": f"It shows {listed}, which nobody types, and nothing in this design gives {one}"}[box["why"]]
        back = {"payment": "It comes back when the payment is turned on"}.get(box["why"], "It comes back once a prefill flow gives them, so tell me if you want that")
        out.append(f"{what}. {why}. {back}.")
    return out


def renumber(plan: dict) -> None:
    """The numbers the run put before its section titles, in order again after a box came off or moved. Never a number of the original's own or the person's:
    only where every title has one. What is said of a section's match in the component library says the new title too (`match_words`)."""
    titled = [s for p in planrules.pages(plan) for s in p.get("sections") or [] if s.get("Header_Title__c") and not s.get("continues")]
    if planrules.is_original(plan) or not titled or not all(NUMBER.match(str(s["Header_Title__c"])) for s in titled):
        return
    for number, section in enumerate(titled, 1):
        for key in ("Header_Title__c", "Title__c"):
            if NUMBER.match(str(section.get(key) or "")):
                section[key] = NUMBER.sub(str(number), section[key])


def match_words(plan: dict) -> list[str]:
    """What is said of a component match names the section as it is titled now (a chat sent one more edit only to correct "3 Emergency Contact")."""
    lines = []
    titles = {s.get("component"): str(s.get("Header_Title__c") or "") for p in planrules.pages(plan) for s in p.get("sections") or []}
    for c in plan.get("components") or []:
        match, title = c.get("library_match") or {}, titles.get(c.get("key"))
        old = str(match.get("section") or "")
        if not title or not old or old == title or planrules.is_built(plan) or not NUMBER.match(old) and not askedfor.holds(plan, "section", str(c.get("key")), "Header_Title__c"):
            continue
        match["section"] = title
        match["question"] = str(match.get("question") or "").replace(f" for {old}?", f" for {title}?")
        lines.append(f"{title}: its match in the component library is said under its title")
    return lines
