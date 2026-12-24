"""Who or what a section is about, so a library component is offered only where it means the same (issue 729).

The library match compares questions: a name, a phone and a relationship are the same questions for an emergency contact, a
reference and a guardian, so a references component held all of an emergency contact's and was offered for it. The subject is
read from evidence of its own, the catalog's (patterns.best_section): the title and the questions together. Python 3 standard
library only.
"""
from __future__ import annotations

import re

import patterns

# Sections about one particular other person: their component never fills a section that does not say it is about them
OF_ONE_PERSON = ("emergency_contact", "references", "second_person", "household_members")
LEAST = 0.5
ANOTHER = re.compile(r"\b(alternate|alternative|secondary|second|backup|other)\b", re.I)
# A place that is served or used, with an address's own parts: never where the person lives
PLACE = re.compile(r"\b(service|project|program|event|venue|site|work|meeting|delivery|pick-?up)\b|\bareas?\b|\blocation\b", re.I)


def of(title: str, fields: list, obj: str | None = None) -> str | None:
    """The common section these questions are, or None. An Account's component is the organization's, whoever its questions name."""
    if str(obj or "").endswith("Account"):
        return "organization"
    found = patterns.best_section({"Header_Title__c": title, "fields": [{"label": f.get("label"), "field": f.get("field")} for f in fields]})
    if found in ("contact", "second_person") and not patterns.EVIDENCE[found]["title"].search(title):
        if ANOTHER.search(title):
            return "second_person"
        if found == "second_person" or not any("Contact1_" in str(f.get("field")) for f in fields):
            return None  # "Person": a name and a phone, and nothing says whose
    return found


# A signature that comes with something to certify or agree to: its words, its title, or a tick box beside the pad
STATEMENT = re.compile(r"\b(certif(?!icate)\w*|attest\w*|declar\w*|acknowledg\w*|agree\w*|consents?|waivers?|true and (correct|complete|accurate))\b", re.I)
TICKED = re.compile(r"(^|__)(Boolean_Question_|Agree|Certif|Attest|Acknowledg|\w*(Consent|Waiver|Agreement)__c$)", re.I)


def certifies(title: str, fields: list, words: str = "") -> bool:
    """Whether a library component beside a signature may also have the person certify or agree to something (issue 741): a tick box
    with no words of its own counts, since what it says is not known until it is read."""
    return bool(STATEMENT.search(f"{title} {words}")) or any(
        f.get("control") == "Checkbox" or STATEMENT.search(str(f.get("label") or "")) or TICKED.search(str(f.get("field") or "")) for f in fields)


# A question that takes an answer of its own: "Certification number" certifies nothing
ANSWERED = re.compile(r"^(Text|Formatted|Number|Date|File|Image|Lookup|MultiPick|Address)")


def asks_to_certify(section: dict) -> bool:
    """Whether what the person asked has them certify or agree: its words, the attestation box, or a consent's own field. A tick box
    beside a signature ("Email me a copy") is no certification (issue 741)."""
    fields = section.get("fields") or []
    title = str(section.get("Header_Title__c") or section.get("Title__c") or "")
    return bool(STATEMENT.search(f"{title} {section.get('rich_text') or ''}")) or any(
        f.get("variant") == "attestation" or not ANSWERED.match(str(f.get("control") or ""))
        and (STATEMENT.search(str(f.get("label") or "")) or TICKED.search(str(f.get("field") or "")) and "Boolean_Question_" not in str(f.get("field"))) for f in fields)


def _place(title: str) -> set:
    return {m.group(0).lower() for m in PLACE.finditer(title)}


def same(section: dict, title: str, obj: str | None, fields: list, score: float = 1.0) -> bool:
    """Whether a component (its label, object and fields) is about what this section is about. Two subjects the catalog does not
    know are left to the questions; one it does not know takes a known section only when half its fields are that section's
    (one "I agree" is no reason to offer a six-question statement of good standing)."""
    label = str(section.get("Header_Title__c") or section.get("Title__c") or "")
    named = str(title or "").rsplit("|", 1)[-1].strip()
    wants, holds = section.get("common_section") or patterns.best_section(section), of(named, fields, obj)
    if wants and holds and wants != holds:
        return False
    if wants and not holds and score < LEAST:
        return False
    if holds in OF_ONE_PERSON and wants != holds:
        return False
    if holds == "signature" and certifies(named, fields) and not asks_to_certify(section):
        return False  # a certification nobody asked for is never added (Q59), and a component that has one adds it
    return holds != "address" or _place(named) <= _place(label)
