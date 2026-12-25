"""The payment step: one rule for the canvas, the plan check and the build (issue 626).

A plan's ``payment`` is ``{"required": true, "condition": <a rule>}``. The package takes payment after the form, on the
template's Payment Required and Payment Conditions. An omitted ``required`` is true: build-template writes
``Payment_Required__c`` as ``required`` with true as its default, form-design's canvas draws the step unless it is false,
and the drop check counts it as the step that takes the card details. A ``payment`` that is not a dictionary, or is an
empty one, is no payment step; form-design's plan check (checks.py) reports a malformed value in its own words.

    import paymentstep
    payment = paymentstep.step(plan)          # the payment dictionary, or None when the plan has no payment step
    paymentstep.required(payment)             # Payment Required as build-template writes it
    paymentstep.later(payment)                # the person left it for later: its step is drawn, and Payment Required stays off
    paymentstep.waits_for(plan)               # the flow, custom component or prefill flow that gives the amount, or None

A payment is never required while nothing on the form can give its amount (issue 712: three questions and the amount sat in a Flow
Section "built after the template", and payment was required from the first build), nor while nothing does. The build leaves Payment Required off until that flow
or component is in the org and turned on; the canvas and the build question say so in the same words. A prefill flow gives the amount only
when the plan says it does (``prefill.fills`` names the amount's question or field), and waits for the org the same way (issue 716).

Python 3 standard library only.
"""
from __future__ import annotations


def required(payment: dict) -> bool:
    """Payment Required for a payment dictionary: its ``required``, true when omitted."""
    return bool(payment.get("required", True))


def later(payment: dict) -> bool:
    """``{"required": false, "later": true}``: "leave the payment for later" (issue 743). The step keeps its place, so its card questions go to it and every other question
    of the payment page stays, and nothing is switched off after the yes. A billing address the person leaves out with it comes back with it (`waits_with`)."""
    return payment.get("later") is True and not required(payment)


def step(plan: dict) -> dict | None:
    """The plan's payment step, as the canvas draws it and the build writes it, or None: a nonempty payment dictionary
    whose ``required`` is not false, or one left for later. Never raises on a malformed value; the plan check names it."""
    payment = plan.get("payment") if isinstance(plan, dict) else None
    if not isinstance(payment, dict) or not payment or not (required(payment) or later(payment)):
        return None
    return payment


def waits_with(plan: dict) -> list[str]:
    """What the design left off the form with a payment that is left for later, on the person's word (issue 769): a whole section by its title,
    else its questions by their own words."""
    out = []
    for box in plan.get("left_off") or []:
        if isinstance(box, dict) and box.get("why") == "billing":
            section = box.get("section") or {}
            title = str(section.get("Header_Title__c") or section.get("Title__c") or "").strip(" :*")
            names = [str(f.get("label") or "").strip(" :*") for f in section.get("fields") or [] if f.get("source_id")]
            out += names if box.get("places") or not title else [title]
    return list(dict.fromkeys(x for x in out if x))


FILLS = ("To turn it on: choices with their prices or a flow that works the amount out go into the design first, then this build runs again with that in place "
         "and turns the payment on.")
PARTS = {"Flow": ("FlowApiName__c", "flow"), "Lightning Web Component": ("lwcComponentName__c", "custom component")}
AMOUNT = "Amount__c"
PREFILL = "prefill flow"
SKILLS = {"nothing": "form-design", "later": "form-design", "flow": "build-flow-section", PREFILL: "Flow Builder (Claude Code for a deploy)"}  # who makes what the amount waits for


def _bare(name) -> str:
    return str(name or "").replace("*__", "").removeprefix("FlowToolKit__")


def prefill_flow(plan: dict) -> str | None:
    """The template's prefill flow: prefill.flow, unless the plan sets Prefill_Flow_Api_Name__c on the template itself."""
    prefill = plan.get("prefill")
    named = (plan.get("template") or {}).get("Prefill_Flow_Api_Name__c") or (prefill.get("flow") if isinstance(prefill, dict) else None)
    return str(named).strip() or None if named else None


def _prefilled(plan: dict, f: dict) -> bool:
    """Whether the plan says its prefill flow gives this question's answer: prefill.fills names its source id or its field."""
    prefill = plan.get("prefill")
    fills = prefill.get("fills") if isinstance(prefill, dict) else None
    given = {_bare(x) for x in ([fills] if isinstance(fills, str) else fills if isinstance(fills, list) else [])} - {""}
    return bool(given & {_bare(f.get("source_id")), _bare(f.get("field"))})


def waits_for(plan: dict) -> dict | None:
    """What gives the amount this payment charges and may not be in the org: {"place" (p2.s1, or "prefill"), "kind", "name", "title",
    "label" (the amount's question)}. Kind "flow" or "custom component": the section's. Kind "prefill flow": the plan says the prefill gives it.
    Kind "later": the person left the payment for later. Kind "nothing": the amount is shown and never typed, and nothing in the plan fills it in ("prefill" then names a prefill flow the plan
    does not say gives it, and "declared" another one the plan says does). None with no payment step, or an amount a person or a link gives."""
    payment = step(plan)
    if payment is None:
        return None
    if later(payment):
        return {"place": "", "kind": "later", "name": "", "title": "", "label": "payment", "with": waits_with(plan)}
    amount = payment.get("amount") if isinstance(payment.get("amount"), dict) else {}
    sid, field, shown = amount.get("source_id"), _bare(amount.get("field") or AMOUNT), None
    for p, page in enumerate(plan.get("pages") or [], 1):
        for n, section in enumerate(page.get("sections") or [], 1):
            key, kind = PARTS.get(section.get("Component_Type__c"), ("", "nothing"))
            for f in section.get("fields") or []:
                if f.get("source_id") == sid if sid else _bare(f.get("field")) == field:
                    found = {"place": f"p{p}.s{n}", "kind": kind, "name": str(section.get(key) or ""),
                             "title": str(section.get("Header_Title__c") or section.get("Title__c") or "the section with it"),
                             "label": str(amount.get("label") or f.get("label") or "the amount").strip(" :*")}
                    if kind != "nothing":
                        return found
                    shown = _unfilled(plan, f, found) if f.get("read_only") and not _filled(plan, f) else None
    return shown


def _unfilled(plan: dict, f: dict, found: dict) -> dict:
    """An amount only a prefill flow can give, or nothing. What the plan says a prefill gives holds for the flow the form will use: when the
    plan's two places for its name disagree, nobody knows which of them gives it, so neither counts."""
    prefill, flow = plan.get("prefill"), prefill_flow(plan)
    declared = str((prefill.get("flow") if isinstance(prefill, dict) else None) or flow or "").strip()
    if flow and declared != flow and _prefilled(plan, f):
        return {**found, "prefill": flow, "declared": declared}
    flow = None if flow == "Bypass" else flow  # "Bypass" is no flow: it turns the prefill off
    if flow and _prefilled(plan, f):
        return {**found, "place": "prefill", "kind": PREFILL, "name": flow}
    return {**found, "prefill": flow}


def _filled(plan: dict, f: dict) -> bool:
    """Whether a link fills in a question nobody types. A default or a formula written on the question is no amount: the package has no such
    setting on a question, so the built form never shows it (issue 716)."""
    return _bare(f.get("field")) in {_bare(p.get("field")) for p in plan.get("url_parameters") or []}


def _named_prefill(waits: dict, names: bool = False) -> str:
    """The missing half when the form has a prefill flow that does not count. The canvas shows no API name, the build's question does."""
    flow, declared = waits.get("prefill"), waits.get("declared")
    if declared:
        said = f": {declared} is said to give “{waits['label']}”, and {flow} is the one the form would run" if names else ""
        return f" The design names two different prefill flows, and the two names disagree{said}. Say which one it is, and the payment waits for that one alone."
    if not flow:
        return ""
    return (f" The form's prefill flow{f', {flow},' if names else ''} does not count: the design does not say it gives “{waits['label']}”. If it does, say so and it goes into the "
            "design; the payment is then turned on once that flow is in your org and turned on.")


def waiting(waits: dict) -> str:
    """The rule, true before anybody knows what is in the org: what the canvas says."""
    if waits["kind"] == "later":
        with_it, one = waits.get("with") or [], len(waits.get("with") or []) == 1
        named = with_it[0] if one else f"{', '.join(with_it[:-1])} and {with_it[-1]}" if with_it else ""
        rest = (f". {named} {'is' if one else 'are'} left out with it, as you said, and {'comes' if one else 'come'} back when it is turned on. Every other question of the "
                "payment page but the card's own stays on the form. ") if with_it else ", and every question of the payment page but the card's own stays on the form. "
        return (f"The payment is left for later, as you asked, so the build leaves it off{rest}"
                "Until it is turned on people can send the form without paying, so do not share it yet")
    if waits["kind"] == "nothing":
        return (f"Nothing on this form fills in “{waits['label']}”, the amount to charge, and people cannot type it, so the build leaves the payment off. {FILLS}{_named_prefill(waits)} "
                "Until then people can send the form without paying, so do not share it yet")
    gives = "This form's prefill flow gives" if waits["kind"] == PREFILL else f"The {waits['kind']} in “{waits['title']}” works out"
    return (f"{gives} “{waits['label']}”, the amount to charge, so the build turns the payment on only once "
            f"that {waits['kind']} is in your org{' and turned on' if 'flow' in waits['kind'] else ''}. Until then people can send the form without paying, so do not share it yet")


def left_off(waits: dict) -> str:
    """What this build does, in its question and its follow-ups, when that flow or component is not there."""
    if waits["kind"] == "later":
        return ("Payment is not required yet: it is left for later, as you asked, so this build leaves Payment Required off, and people could send the form without paying. "
                "To turn it on, say so: it goes into the design, and this build runs again. Do not share the form before that.")
    if waits["kind"] == "nothing":
        return (f"Payment is not required yet: nothing on this form fills in “{waits['label']}”, the amount to charge, and people cannot type it. A required payment with no amount "
                f"would stop everyone, so this build leaves Payment Required off, and people could send the form without paying. {FILLS}{_named_prefill(waits, True)} Do not share the form before that.")
    return (f"Payment is not required yet: “{waits['label']}”, the amount to charge, is {'given' if waits['kind'] == PREFILL else 'worked out'} by the {waits['kind']} {waits['name']}, which is not in this "
            f"org{', turned on,' if 'flow' in waits['kind'] else ''} yet. A required payment with no amount would stop everyone, so this build leaves Payment Required off, and people could send "
            f"the form without paying. Do not share the form until the {waits['kind']} is there and this build has run again: that turns the payment on.")
