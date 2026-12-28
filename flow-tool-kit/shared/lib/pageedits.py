"""A page that is added to a form, moved, or changes places with another, as one line of a change, by the names people read (issue 830).

A practice walk asked for "a page about emergency contacts before the review" and for the first two pages to change places. No printed line said how, and four natural tries were refused. The same lines are
printed now with the first drawing's changes (form-design) and with those of a form that is built (build-template), and both are read here:

    {"new_page": "Emergency contacts", "before": "Review", "sections": [{"title": "...", "questions": [{"label": "...", "type": "text"}]}]}
    {"page": "About you", "after": "Address"}          a move          {"page": "About you", "swap": "Address"}

new_question.py makes the page's questions. Python 3 standard library only.
"""
from __future__ import annotations

import re

NEW, SWAP, PLACES = "new_page", "swap", ("before", "after", "place")
ADDED = '{"new_page": "<its name>", "before": "<a page>", "sections": [{"title": "<its title>", "questions": [{"label": "Contact name", "type": "text", "required": true}]}]}'
MOVED, SWAPPED = '{"page": "<its name>", "before": "<a page>"}', '{"page": "<its name>", "swap": "<the other page>"}'
WHERE = '"before" or "after" a page, or "place": "first" or "last"; the review people see at the end is after the last page'


class Wrong(ValueError):
    """What cannot be done as it is written, with what there is."""


def shapes(lead: str = "", types: str = "") -> str:
    """The lines as they are printed. lead: what each starts with. types: the kinds of answer, where no line beside these says them."""
    return (f"{lead}{ADDED}     (a new page with all its questions, worked out here: {WHERE}{'; ' + chr(34) + 'type' + chr(34) + ': ' + types if types else ''})\n"
            f"{lead}{MOVED}     (a page moves: the same places)     {lead}{SWAPPED}     (two pages change places)")


def is_one(edit) -> bool:
    return isinstance(edit, dict) and (NEW in edit or "page" in edit and (SWAP in edit or any(k in edit for k in PLACES)))


def tried(edit) -> bool:
    """Whether an edit that is none was about a whole page: one that comes, goes elsewhere, or holds sections."""
    said = " ".join(map(str, edit)) if isinstance(edit, dict) else ""
    return bool(re.search(r"page", said, re.I) or isinstance(edit, dict) and (edit.get("at") == "pages" or re.fullmatch(r"pages\[\d+\]", str(edit.get("at"))) or "sections" in edit
                                                                              or any(isinstance(v, dict) and ("sections" in v or "page" in v) for v in edit.values())))


def _plain(text) -> str:
    return " ".join(re.findall(r"\w+", str(text or "").casefold()))


def _page(pages: list, name) -> int:
    at = re.fullmatch(r"pages\[(\d+)\]", str(name).strip())
    found = [int(at[1])] if at and int(at[1]) < len(pages) else [n for n, p in enumerate(pages) if _plain(p.get("Page_Label__c")) == _plain(name)]
    if len(found) != 1:
        there = "; ".join(f"pages[{n}] {p.get('Page_Label__c') or ''}".strip() for n, p in enumerate(pages))
        raise Wrong(f"{'More than one page is' if found else 'No page is'} called \"{name}\". The pages, each by its name or its address: {there}")
    return found[0]


def _place(plan: dict, pages: list, edit: dict) -> int:
    """Where it goes, counted in `pages` as they are."""
    said = [k for k in PLACES if k in edit]
    if len(said) != 1:
        raise Wrong(f"Say where the page goes, once: {WHERE}")
    key, where = said[0], edit[said[0]]
    if key == "place" or where is None or _plain(where) in ("first", "last") and not any(_plain(p.get("Page_Label__c")) == _plain(where) for p in pages):
        if where is not None and _plain(where) not in ("first", "last"):
            raise Wrong(f"\"place\" is \"first\" or \"last\", not \"{where}\". Beside a page: \"before\" or \"after\" its name")
        return 0 if where is None or _plain(where) == "first" else len(pages)
    try:
        return _page(pages, where) + (key == "after")
    except Wrong:
        if key == "before" and "review" in _plain(where).split() and (len(pages) == 1 or (plan.get("template") or {}).get("Enable_Review_Screen__c")):
            return len(pages)  # Flow Tool Kit's own review screen, which is no page of the form and comes after the last one; a form of one page has none yet
        raise


def check(plan: dict, edit: dict) -> None:
    """Wrong, when the line says less or more than it needs, or names a page there is not."""
    new = NEW in edit or "sections" in edit
    known = {NEW, *PLACES, "sections"} if NEW in edit else {"page", SWAP, *PLACES}
    if set(edit) - known or SWAP in edit and any(k in edit for k in PLACES):
        raise Wrong(f"A page is {'added' if new else 'moved'} by a line of its own, like this:\n{ADDED if new else MOVED + chr(10) + SWAPPED}")
    if NEW in edit:
        sections = edit.get("sections")
        if not _plain(edit[NEW]) or not isinstance(sections, list) or not sections or not all(isinstance(s, dict) and isinstance(s.get("questions"), list) and s["questions"]
                                                                                            and all(isinstance(q, dict) for q in s["questions"]) for s in sections):
            raise Wrong(f"A new page needs its name, and at least one section with a question in it:\n{ADDED}")
        if any(_plain(p.get("Page_Label__c")) == _plain(edit[NEW]) for p in plan.get("pages") or []):
            raise Wrong(f"The form has a page called \"{edit[NEW]}\" already. Give the new one another name, or add the questions to that page")
    placed(plan, edit, {})


def placed(plan: dict, edit: dict, new: dict | None = None) -> list:
    """The form's pages with that one done. new: the page to add, drawn."""
    pages = list(plan.get("pages") or [])
    if NEW in edit:
        pages.insert(_place(plan, pages, edit), new)
        return pages
    n = _page(pages, edit["page"])
    if SWAP in edit:
        m = _page(pages, edit[SWAP])
        if m == n:
            raise Wrong(f"\"{edit['page']}\" cannot change places with itself")
        pages[n], pages[m] = pages[m], pages[n]
        return pages
    page = pages[n]
    if any(edit.get(k) is not None and k != "place" and _plain(edit[k]) == _plain(edit["page"]) for k in PLACES):
        raise Wrong(f"\"{edit['page']}\" cannot go beside itself: name another page")
    at = _place(plan, pages, edit)
    return [*(p for p in pages[:at] if p is not page), page, *(p for p in pages[at:] if p is not page)]
