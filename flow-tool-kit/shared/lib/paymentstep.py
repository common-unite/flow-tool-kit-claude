"""The payment step: one rule for the canvas, the plan check and the build (issue 626).

A plan's ``payment`` is ``{"required": true, "condition": <a rule>}``. The package takes payment after the form, on the
template's Payment Required and Payment Conditions. An omitted ``required`` is true: build-template writes
``Payment_Required__c`` as ``required`` with true as its default, form-design's canvas draws the step unless it is false,
and the drop check counts it as the step that takes the card details. A ``payment`` that is not a dictionary, or is an
empty one, is no payment step; form-design's plan check (checks.py) reports a malformed value in its own words.

    import paymentstep
    payment = paymentstep.step(plan)          # the payment dictionary, or None when the plan has no payment step
    paymentstep.required(payment)             # Payment Required as build-template writes it
    paymentstep.waits_for(plan)               # the flow or custom component that works out the amount, or None

A payment is never required while nothing on the form can give its amount (issue 712: three questions and the amount sat in a Flow
Section "built after the template", and payment was required from the first build), nor while nothing does. The build leaves Payment Required off until that flow
or component is in the org and turned on; the canvas and the build question say so in the same words.

Python 3 standard library only.
"""
from __future__ import annotations


def required(payment: dict) -> bool:
    """Payment Required for a payment dictionary: its ``required``, true when omitted."""
    return bool(payment.get("required", True))


def step(plan: dict) -> dict | None:
    """The plan's payment step, as the canvas draws it and the build writes it, or None: a nonempty payment dictionary
    whose ``required`` is not false. Never raises on a malformed value; the plan check names it."""
    payment = plan.get("payment") if isinstance(plan, dict) else None
    if not isinstance(payment, dict) or not payment or not required(payment):
        return None
    return payment


FILLS = ("To turn it on: choices with their prices or a flow that works the amount out go into the design first, then this build runs again with that in place "
         "and turns the payment on.")
PARTS = {"Flow": ("FlowApiName__c", "flow"), "Lightning Web Component": ("lwcComponentName__c", "custom component")}
AMOUNT = "Amount__c"


def _bare(name) -> str:
    return str(name or "").replace("*__", "").removeprefix("FlowToolKit__")


def waits_for(plan: dict) -> dict | None:
    """The section whose flow or custom component works out the amount this payment charges: {"place" (p2.s1), "kind", "name", "title",
    "label" (the amount's question)}. Kind "nothing": the amount is shown and never typed, and nothing in the plan fills it in. None with no
    payment step, or an amount a person or a prefill gives."""
    payment = step(plan)
    if payment is None:
        return None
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
                    shown = found if f.get("read_only") and not _filled(plan, f) else None
    return shown


def _filled(plan: dict, f: dict) -> bool:
    """Whether a link, a prefill or a value of its own fills in a question nobody types."""
    links = {_bare(p.get("field")) for p in plan.get("url_parameters") or []}
    return bool((plan.get("prefill") or {}).get("flow") or (plan.get("template") or {}).get("Prefill_Flow_Api_Name__c") or _bare(f.get("field")) in links
                or any("default" in str(k).lower() or "formula" in str(k).lower() for k in {**f, **(f.get("config") or {})}))


def waiting(waits: dict) -> str:
    """The rule, true before anybody knows what is in the org: what the canvas says."""
    if waits["kind"] == "nothing":
        return (f"Nothing on this form fills in “{waits['label']}”, the amount to charge, and people cannot type it, so the build leaves the payment off. {FILLS} "
                "Until then people can send the form without paying, so do not share it yet")
    return (f"The {waits['kind']} in “{waits['title']}” works out “{waits['label']}”, the amount to charge, so the build turns the payment on only once "
            f"that {waits['kind']} is in your org{' and turned on' if waits['kind'] == 'flow' else ''}. Until then people can send the form without paying, so do not share it yet")


def left_off(waits: dict) -> str:
    """What this build does, in its question and its follow-ups, when that flow or component is not there."""
    if waits["kind"] == "nothing":
        return (f"Payment is not required yet: nothing on this form fills in “{waits['label']}”, the amount to charge, and people cannot type it. A required payment with no amount "
                f"would stop everyone, so this build leaves Payment Required off, and people could send the form without paying. {FILLS} Do not share the form before that.")
    return (f"Payment is not required yet: “{waits['label']}”, the amount to charge, is worked out by the {waits['kind']} {waits['name']}, which is not in this "
            f"org{', turned on,' if waits['kind'] == 'flow' else ''} yet. A required payment with no amount would stop everyone, so this build leaves Payment Required off, and people could send "
            f"the form without paying. Do not share the form until the {waits['kind']} is there and this build has run again: that turns the payment on.")
