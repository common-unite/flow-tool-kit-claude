"""The build's own stop (issue 743): no form of ours asks for a card's or a bank account's details, whatever a plan says.

    problems(what)    one line for each question whose label, help text or field reads as one, [] when none does

`what` is anything a script is about to write: a plan, a form component's JSON (alone, or inside a section's or a Repeater's
settings, as text too) or a list of questions ({"label", "field", "help", "control"}). Every writer of questions, fields or
component designs asks this one call before it writes. It reads words near each other, and not carddetails.py's phrases or anything the design wrote about the question, so a plan written by hand, a spec, a question put
back or a miss there still ends here. It would rather stop a question that only sounds like one. A box to tick or a signature holds no number: a statement may name a
card. Python 3 standard library only.
"""
from __future__ import annotations

import json
import re

HOLDS_NO_NUMBER = ("Checkbox", "SignaturePad")
NOT_PAID_WITH = set("library membership member id identity identification insurance medicare medicaid health green report student punch loyalty business security vaccine vaccination immunization "
                    "blue score sim medical resident residence voter union key access tribute greeting acknowledgment acknowledgement memorial honor honour holiday sympathy you note place name trading "
                    "recipe playing time index rate comment birthday post".split())
OF_A_CARD = set("number no num nbr digit digits exp expiry expires expire expiration expiring month year code security verification cvv cvc cvn holder cardholder type brand issuer name appears printed "
                "mm yy yyyy last back front".split())
ALONE = {"cvv", "cvv2", "cvc", "cvc2", "cvn", "csc", "cardholder", "cardholders", "cardnumber", "ccnumber", "ccnum", "ccexp", "iban"}
NUMBER = {"number", "numbers", "no", "num", "nbr", "digits", "code"}
OTHER_CODE = set("gate door doors building alarm entry house garage lock email text sms phone social".split())
OTHER_PAPER = set("license licence passport visa permit certificate certification insurance membership policy registration contract coverage id lease warranty medication vaccine vaccination term office".split())
BANK = {"bank", "checking", "savings", "routing", "ach", "deposit", "debit", "echeck"}
PAYING = {"payment", "billing", "pay", "checkout"}
SHORT = {"mm", "yy", "yyyy", "code", "exp", "expiration", "expiry", "expires", "date", "month", "year", "enter", "your", "the"}
NEAR = 7


def _words(text) -> list[str]:
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", re.sub(r"__[a-z]\b|\*__", " ", str(text or "")))
    text = text.replace("#", " number ").replace("_", " ").casefold()
    return re.findall(r"[a-z0-9]+", re.sub(r"\b(credit|debit)card", r"\1 card", text))


def reads_as(text, paying: bool = False) -> bool:
    """Whether these words ask for a detail of a card or a bank account."""
    said = _words(text)
    here = set(said)
    if here & ALONE or {"sort", "code"} <= here or {"swift", "code"} <= here or here & {"routing", "aba"} and (here & NUMBER or len(said) < 3):
        return True
    for at, word in enumerate(said):
        if word not in ("card", "cc") or at and said[at - 1] in NOT_PAID_WITH:
            continue
        near = said[max(0, at - NEAR):at] + said[at + 1:at + 1 + NEAR]
        if set(near) & OF_A_CARD:
            return True
    if said and [x for x in said if x not in ("your", "the", "enter", "please", "or", "and")] in (["credit", "card"], ["debit", "card"], ["payment", "card"], ["credit", "debit", "card"]):
        return True
    if {"thru", "good"} <= here or {"thru", "valid"} <= here or any(a in ("credit", "debit") and b == "card" for a, b in zip(said, said[1:])) and here & {"which", "what"}:
        return True
    if here & {"exp", "expiry", "expiration", "expires"} and here & {"month", "year", "mm", "yy", "yyyy"} and not here & OTHER_PAPER:
        return True
    if any(a == "security" and b in ("code", "digits") for a, b in zip(said, said[1:])) and not here & OTHER_CODE:
        return True
    if here & {"3", "4", "three", "four"} and here & {"digit", "digits"} and here & {"back", "front"}:
        return True
    if here & {"account", "acct"} and here & NUMBER and (paying or here & BANK):
        return True
    return paying and bool(here) and here <= SHORT and bool(here - {"date", "month", "year", "enter", "your", "the"})


def _asked(node) -> list[dict]:
    """Every question under a section, a Repeater's or a Table's columns and an inner section's included."""
    if isinstance(node, list):
        return [f for x in node for f in _asked(x)]
    if not isinstance(node, dict):
        return []
    own = [node] if node.get("field") or node.get("control") else []
    return own + [f for key in ("fields", "inner_sections", "repeater", "columns", "rows", "adds") for f in _asked(node.get(key))]


def _local(node: dict) -> dict:
    """A component's piece by its keys without the package's prefix (*__title__c, FlowToolKit__title__c)."""
    return {re.sub(r"^(\*|FlowToolKit)__", "", str(k)): v for k, v in node.items()}


def _question(node: dict) -> dict:
    """One field of a component's JSON, as a plan would say it."""
    f = _local(node)
    ref = f.get("fieldName__r") if isinstance(f.get("fieldName__r"), dict) else {}
    field = str(ref.get("QualifiedApiName") or f.get("fieldName__c") or "").split(".")[-1]
    kind = str(ref.get("DataType") or ref.get("dataType") or ref.get("type") or "").casefold()
    ticked = kind == "boolean" if kind else bool(f.get("booleanType__c")) or "Boolean_Question_" in field
    signed = str(f.get("richTextType__c") or "").casefold() == "signaturepad"
    label = f.get("customLabelLong__c") or f.get("customLabel__c") or re.sub(r"<[^>]+>", " ", str(f.get("Label_Rich_Text__c") or "")).strip()
    return {"field": field, "label": label or f.get("Label") or ref.get("schemaLabel") or ref.get("Label"), "help": f.get("helpTextLong__c") or f.get("helpText__c"),
            "placeholder": f.get("placeholderLong__c") or f.get("placeholder__c"), "control": "Checkbox" if ticked else "SignaturePad" if signed else None}


def _designs(node) -> list[tuple[dict, dict]]:
    """The sections of every component design found anywhere in this, one stored as text included."""
    if isinstance(node, str) and node.lstrip()[:1] in ("{", "["):
        try:
            node = json.loads(node)
        except ValueError:
            return []
    if isinstance(node, list):
        return [part for x in node for part in _designs(x)]
    if not isinstance(node, dict):
        return []
    root, out = _local(node), []
    # a component of one template's section carries the form's own name in its label, which says nothing about its questions
    called = {} if root.get("CategoryTag__c") == "Template(s)" else {"Page_Label__c": root.get("Label") or root.get("Label__c")}
    for section in root.get("sections__r") if isinstance(root.get("sections__r"), list) else []:
        s = _local(section) if isinstance(section, dict) else {}
        asked = [f for f in s.get("fields__r") or [] if isinstance(f, dict) and _local(f).get("Delete__c") is not True]
        if asked and s.get("Delete__c") is not True:
            out.append((called, {"label": s.get("title__c"), "fields": [_question(f) for f in asked]}))
    return out + [part for value in node.values() if isinstance(value, (dict, list, str)) for part in _designs(value)]


def problems(what) -> list[str]:
    plan = what if isinstance(what, dict) else {}
    planned = any(isinstance(plan.get(key), list) for key in ("pages", "components"))
    parts = [({}, {"fields": what})] if isinstance(what, list) else []
    parts += [(page, section) for page in plan.get("pages") or [] if isinstance(page, dict) for section in page.get("sections") or [] if isinstance(section, dict)]
    parts += [({}, c["section"]) for c in plan.get("components") or [] if isinstance(c, dict) and isinstance(c.get("section"), dict)]
    parts += _designs([section for _, section in parts] if planned else what)
    out = []
    for page, section in parts:
        title = str(section.get("Header_Title__c") or section.get("Title__c") or section.get("label") or "")
        paying = bool(PAYING & set(_words(f"{title} {page.get('Page_Label__c') or ''}")))
        for f in _asked(section):
            if f.get("control") in HOLDS_NO_NUMBER:
                continue
            name = "" if str(f.get("field") or "") == "Id" else f.get("field")
            if any(reads_as(text, paying) for text in (f.get("label"), name, f.get("help"), f.get("placeholder"))):
                line = f"section {title or 'untitled'}: {str(f.get('label') or f.get('field'))!r} asks for a card's or a bank account's detail, and no form asks for one: "
                line += "take the question out. Flow Tool Kit's payment step takes it, never a field in the org"
                if line not in out:
                    out.append(line)
    return out
