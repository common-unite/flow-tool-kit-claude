"""A page the run made longer than the design system's own forms are, drawn as pages of its size (issue 754).

A plain ask came out as one page of seven sections, 4,900 px tall. The page length is the design system's (dslimits.PAGE_SECTIONS) and so is the
way it is split: the details, then a release or a second task (form-type-rules.md, row 4). Only on a design nobody has seen yet, and never
one that keeps its original's pages, a survey, or a form asked for on one page. `line` is what the reply says of it.

Python 3 standard library only.
"""
from __future__ import annotations

import math
import re

from . import dslimits, planrules, starterlook

ONE_PAGE = re.compile(r"\b(?:one|single|1)[- ]page\b", re.I)
CLOSES = ("agreement", "signature")


def _asked_whole(plan: dict) -> bool:
    words = " ".join(str(x or "") for x in ((plan.get("source") or {}).get("description"), plan.get("keep_pages")))
    return bool(plan.get("keep_pages")) or planrules.kept(plan, "pages") or bool(ONE_PAGE.search(words))


def _counted(sections: list) -> int:
    """The titled sections: a box that goes on with the one above it, or a note, is no section of its own."""
    return sum(1 for s in sections if s.get("Header_Title__c") and not s.get("continues"))


def _at(sections: list) -> int | None:
    """Where the page breaks: before the agreement and signature that close it, else where the first of its even parts ends, between two titled
    sections. None for a page that fits."""
    end = len(sections)
    while end and (starterlook.kind_of(sections[end - 1])[0] in CLOSES or sections[end - 1].get("continues") or planrules.asks_consent(sections[end - 1])):
        end -= 1
    before, closing = _counted(sections[:end]), _counted(sections[end:])
    if closing > 1 and before > 1:
        return end
    count = before if closing <= 1 else before + closing
    if count <= dslimits.PAGE_SECTIONS:
        return None  # a signature alone closes its page: it is no second task (form-type-rules.md, row 4)
    starts = [n for n, s in enumerate(sections) if n and s.get("Header_Title__c") and not s.get("continues")]
    first = (before + closing) / math.ceil(count / dslimits.PAGE_SECTIONS)
    return min(starts, key=lambda n: abs(_counted(sections[:n]) - first)) if starts else None


def _free(title: str, labels: set) -> str:
    """The title, or the first form of it no other page has."""
    return next(t for t in (title, *(f"{title} {n}" for n in range(2, 99))) if t not in labels)


def apply(plan: dict) -> list[str]:
    """Split each page that is too long, in place. One line for each page made."""
    if planrules.is_built(plan) or (plan.get("ledger") or {}).get("first_draw", "a plan of no spec") or planrules.is_original(plan) or planrules.kind(plan) == "survey" or _asked_whole(plan):
        return []
    lines, out = [], []
    for page in planrules.pages(plan):
        parts, todo = [], [page]
        count = _counted(page.get("sections") or [])
        while todo:
            part = todo.pop(0)
            sections = part.get("sections") or []
            at = _at(sections) if _counted(sections) > dslimits.PAGE_SECTIONS else None
            if not at:
                parts.append(part)
                continue
            rest = sections[at:]
            closing = all(starterlook.kind_of(s)[0] in CLOSES or s.get("continues") or planrules.asks_consent(s) for s in rest)
            title = dslimits.CLOSING if closing else re.sub(r"^\d+[.)]?\s+", "", str(rest[0].get("Header_Title__c")))
            more = {k: part[k] for k in ("condition", "header") if k in part}
            if part.get("Button_Label__c"):
                more["Button_Label__c"], part["Button_Label__c"] = part["Button_Label__c"], "Continue"
            part["sections"] = sections[:at]
            todo[:0] = [part, {"Page_Label__c": title, **more, "sections": rest}]  # both are measured again
        out += parts
        made = parts[1:]
        if not made:
            continue
        # A name two pages would have: the page that was split gives its own up, and no other page is renamed
        others = {str(p.get("Page_Label__c")) for p in [*planrules.pages(plan), *out] if all(p is not x for x in parts)}
        if page.get("Page_Label__c") in {p["Page_Label__c"] for p in made}:
            page["Page_Label__c"] = _free("Details", others | {p["Page_Label__c"] for p in made})
        for new in made:
            new["Page_Label__c"] = _free(new["Page_Label__c"], others | {str(p.get("Page_Label__c")) for p in parts if p is not new})
        plan.setdefault("page_split", []).append({"page": str(page.get("Page_Label__c") or "the form"), "sections": count, "into": [p["Page_Label__c"] for p in made]})
        lines += [f"page {page.get('Page_Label__c')!r}: {count} sections are more than a page of the design system's forms holds, so {p['Page_Label__c']!r} is a page of its own" for p in made]
    if lines:
        plan["pages"] = out
    return lines


def line(plan: dict) -> str:
    labels, said = [str(p.get("Page_Label__c") or "") for p in planrules.pages(plan)], []
    for split in plan.get("page_split") or []:
        into = [t for t in split["into"] if t in labels]
        if into and split["page"] in labels:
            names = [split["page"], *into]
            whole = "this form" if len(names) == len(labels) else "one long part of this form"
            said.append(f"I drew {whole} as {len(names)} pages, {', '.join(names[:-1])} and {names[-1]}: {split['sections']} sections make one very long page.")
    return " ".join([*said, "Say so if you want it on one page."]) if said else ""
