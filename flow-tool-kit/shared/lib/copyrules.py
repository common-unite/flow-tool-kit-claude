"""The words a page and a section need, one rule for the design and the build (issue 726).

The design left out a section's line because the organization's design principles say its forms are clean (help.density), and the
build then refused the plan the person had just said yes to, so words were written after the yes and the yes was asked for again.
Both read this file now: form-design's checks before the first draw, build-template's check_copy before anything is written. What
the design may leave out the build accepts, and what the build needs the first draw has.

    needs_subtitle(plan, section)   a titled section shows a one-line description, unless the plan keeps the original's own words, the
                                    organization's forms are clean, or its header is hidden
    short(plan, page)               a page description of the run's own under two sentences. None at all is no problem: a page shows the
                                    source's or the person's words, or nothing (issue 481), and the source's own words are never padded

Python 3 standard library only.
"""
from __future__ import annotations

import html
import re

from originallook import is_original

FLOWS = ("Flow", "Lightning Web Component")  # sections with a screen of their own: their Title__c is enough
LABEL = re.compile(r"\{\{\$Label\.[A-Za-z0-9_]+\}\}")  # a translated plan: the copy was checked in the source language


def density(plan: dict):
    """How much helper text the org's forms carry (help.density), when the org's design principles say so clearly."""
    return (((plan.get("principles") or {}).get("clear") or {}).get("help.density") or {}).get("choice")


def asked(plan: dict, section: dict, *keys: str) -> bool:
    """The person set one of these on this section in the review (form-design's askedfor.py): no house rule of the wording refuses it."""
    ident = section.get("asked_id") or section.get("component")
    return any(isinstance(r, dict) and r.get("what") == "section" and r.get("id") == ident and r.get("key") in keys for r in plan.get("asked") or [])


def needs_subtitle(plan: dict, section: dict) -> bool:
    # a box that goes on with the one above it (placing.boxes) gets its line from the draw (consistency.box_lines), when its questions make one
    return (bool(section.get("Header_Title__c")) and not section.get("continues") and section.get("Show_Header__c") is not False
            and density(plan) != "clean" and not is_original(plan) and not asked(plan, section, "Header_Subtitle__c"))


def short(plan: dict, page: dict) -> bool:
    words = html.unescape(re.sub(r"<[^>]+>", " ", page.get("Description__c") or "")).strip()
    if not words or page.get("description_source") or is_original(plan) or LABEL.fullmatch(words):
        return False
    return len(re.findall(r"[.!?](?:\s|$)", words + " ")) < 2


def missing(plan: dict, section: dict) -> list[str]:
    """The words the build still needs on one section. A headerless one (a follow-up, a lone question, a note) keeps its name for the section list."""
    if section.get("Component_Type__c") in FLOWS and section.get("Title__c"):
        return []
    wanted = ["Title__c"] + (["Header_Subtitle__c"] if needs_subtitle(plan, section) else [])
    return [k for k in wanted if not section.get(k)]


def problems(plan: dict) -> list[str]:
    out = []
    for page in plan.get("pages") or []:
        label = page.get("Page_Label__c") or "?"
        if short(plan, page):
            out.append(f"page {label}: Description__c needs at least two sentences built from the page's questions, or none")
        for section in page.get("sections") or []:
            lacks = missing(plan, section)
            if lacks:
                out.append(f"page {label}, section {section.get('Header_Title__c') or section.get('component') or '?'}: missing {', '.join(lacks)}")
    return out
