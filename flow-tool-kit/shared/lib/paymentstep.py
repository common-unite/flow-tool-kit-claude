"""The payment step: one rule for the canvas, the plan check and the build (issue 626).

A plan's ``payment`` is ``{"required": true, "condition": <a rule>}``. The package takes payment after the form, on the
template's Payment Required and Payment Conditions. An omitted ``required`` is true: build-template writes
``Payment_Required__c`` as ``required`` with true as its default, form-design's canvas draws the step unless it is false,
and the drop check counts it as the step that takes the card details. A ``payment`` that is not a dictionary, or is an
empty one, is no payment step; form-design's plan check (checks.py) reports a malformed value in its own words.

    import paymentstep
    payment = paymentstep.step(plan)          # the payment dictionary, or None when the plan has no payment step
    paymentstep.required(payment)             # Payment Required as build-template writes it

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
