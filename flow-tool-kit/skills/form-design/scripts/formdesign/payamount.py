"""What the payment step charges, said on the design (issue 656: a canvas said only that payment is required).

The package's payment step charges the submission's Amount (FlowToolKit__Amount__c, or what a Stripe formula reads from
it). A plan names the question that holds the amount in ``payment.amount``, ``{"source_id", "label", "field"}``: written by
the spec when exactly one question can be it, else asked. Nothing here moves an answer to another field.

Python 3 standard library only.
"""
from __future__ import annotations

import re

from . import conditions, fieldfit

AMOUNT_FIELD = "Amount__c"
ASKS_AMOUNT = re.compile(r"\b(total( due| amount)?|amount|dues|fees?|cost|price|payment|donation|balance)\b", re.I)
A_COUNT = re.compile(r"\b(number|how many|count|date|type|method|status|name|frequency|plan)\b", re.I)


def candidates(plan: dict) -> list[dict]:
    """The questions that can hold the amount: a number, or a value shown and never typed, whose label names money."""
    out = []
    for _, _, f in conditions.iter_fields(plan):
        if f.get("control") not in ("NumberInput", "TextInput") or f.get("control") == "TextInput" and not f.get("read_only"):
            continue
        label = str(f.get("label") or "")
        if fieldfit.bare(f.get("field")) == AMOUNT_FIELD or ASKS_AMOUNT.search(label) and not A_COUNT.search(label):
            out.append(f)
    exact = [f for f in out if fieldfit.bare(f.get("field")) == AMOUNT_FIELD]
    return exact or out


def settle(plan: dict) -> None:
    """The amount on a new payment step: named when one question holds it, and asked whenever it is not sure."""
    payment = plan.get("payment")
    if not payment or payment.get("amount") or payment.get("later"):  # left for later: what it charges is asked when it is turned on
        return
    found = candidates(plan)
    reads = "The payment step charges the submission's Amount"
    if len(found) == 1:
        f = found[0]
        payment["amount"] = {"source_id": f.get("source_id"), "label": str(f.get("label") or "").strip(" :*"), "field": f.get("field")}
        if fieldfit.bare(f.get("field")) == AMOUNT_FIELD:
            return
        ask = f"{reads}, and “{payment['amount']['label']}” saves on a field of its own. Should the payment charge “{payment['amount']['label']}”? I suggest yes."
    elif found:
        ask = f"{reads}. Which question holds it: {', '.join('“' + str(f.get('label') or '').strip(' :*') + '”' for f in found)}?"
    else:
        ask = f"{reads}, and no question on this form holds an amount. What should it charge?"
    plan.setdefault("questions", []).append({"ask": ask, "why": "The payment step needs an amount to charge"})


def said(plan: dict) -> str:
    """The payment placeholder's line about the amount: charged only once its question saves on the submission's Amount (issue
    670); until then the question is a proposal the person has not answered."""
    amount = (plan.get("payment") or {}).get("amount") or {}
    label = amount.get("label")
    if not label and (plan.get("payment") or {}).get("later"):
        return "What it charges is settled when it is turned on"
    if not label:
        return "The amount it charges is not settled yet: see For you to decide"
    field = next((f.get("field") for _, _, f in conditions.iter_fields(plan) if f.get("source_id") and f["source_id"] == amount.get("source_id")),
                 amount.get("field"))
    if fieldfit.bare(field) == AMOUNT_FIELD:
        return f"Charges the amount in “{label}”"
    return f"Proposed: charge the amount in “{label}”, once you confirm it and it saves on the submission's Amount"
