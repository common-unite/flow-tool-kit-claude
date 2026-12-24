"""The lines plan_form.py prints for the chat that writes plan.json from the read: what the source holds that the plan must
keep, said once, in the words the respondent reads.

- REPEATS: each block that repeats, named by its label (a group with none by its questions' words), never its id.
- DATES: a date asked as Month, Day and Year (formmigrate.dateparts) is one date question on one date field.
- MULTI: a question whose choices are picked several at a time is one MultiPicklist on one field, never a box per choice.
- TITLES: each page's and section's title from the read's labels, never a source id ("tfa_193").

starter_plan.py used to apply these itself; chat writes the plan now, so the read says them (#382).
Python 3 standard library only.
"""
from __future__ import annotations

import re

from . import commonsections, dateparts  # commonsections puts the plugin's shared/lib on the path

import sourcequestions  # noqa: E402  which of them a person meets, as form-design counts them
import siblings  # noqa: E402  the plugin's own version, said once in the first reply (issue 705)

# A source's own id where words belong: a FormAssembly tfa_ id anywhere, or a whole Salesforce record Id. The same pattern
# as form-design's planrules.SOURCE_ID, which stops a plan that shows one
SOURCE_ID = re.compile(r"\btfa_\d+|^(?=[a-zA-Z0-9]*\d)[a-zA-Z0-9]{15}(?:[a-zA-Z0-9]{3})?$")
NOT_SECTIONS = ("page", "content", "form")
MULTI_KINDS = ("multiselect", "checkbox-group")


# The reply's facts come from printed lines, said as printed (issue 469: the first reply said "10 show/hide rules" from a
# capture's raw condition count, the READ line said 6). Every reader that ends the first reply's read prints this one line.
# The read line is plain words with no label: a printed "READ:" label was said to the person (issue 477). The pages still
# call it the READ line.
FIRST = ("Say the line above as printed, first in the reply, and the scripts sentence when one is printed below: these counts "
         "and no other (its rule count is the one rule count for every reply; no label, no count of your own, no other line about "
         "the plugin or what runs), the plugin's version line, printed last here, right under it, then the one question")


def is_fillable_pdf(document: dict) -> bool:
    """A PDF whose own boxes were read, by the adapter or from pdf-fields.json through a capture."""
    return any(f.get("pdf_field_name") or f.get("pdf_field_names") for f in document.get("fields") or [])


def read_summary(document: dict) -> str:
    """What was read, in one line the person can check: pages, questions by kind, required, rules. The one place a reply's
    counts of the source come from (the READ line of plan_form.py and of every capture)."""
    from . import ir  # here: ir is the larger module, and only this line needs it

    every = document.get("fields") or []
    fields = sourcequestions.of(document) if not is_fillable_pdf(document) else every
    hidden = len(every) - len(fields)  # said apart: "73 questions" was 59 and 14 values nobody is asked (issue 748)
    # A select-all list is one question drawn as several boxes; the person counts the boxes.
    boxes = sum(len(f.get("pdf_field_names") or [1]) for f in fields)
    signs = sum(1 for f in fields if f.get("source_kind") == "signature")
    choices = sum(len(f.get("pdf_field_names") or [1]) for f in fields
                  if f.get("options") or (f.get("input_type") or "") == "checkbox")
    pages = len([s for s in document.get("structure") or [] if s.get("tag") == "page"])
    parts = (f"{pages} page{'' if pages == 1 else 's'}" if pages else
             f"{len({f.get('section_path') for f in fields if f.get('section_path')}) or 1} sections")  # a question outside them is in none
    required = sum(1 for f in fields if f.get("required"))
    what = "fillable fields" if is_fillable_pdf(document) else "questions"
    text = (f"{parts}, {boxes} {what} ({boxes - choices - signs} text, {choices} choices, "
            f"{signs} signature{'' if signs == 1 else 's'}), {required} required, "
            f"{len(ir.show_rules(document))} show-and-hide rule{'' if len(ir.show_rules(document)) == 1 else 's'}")
    # A fillable PDF's scripts (issue 536): a required toggle and a script not read are said in the count, never dropped
    required_when, unread = len(ir.required_rules(document)), len(ir.unread_scripts(document))
    if required_when:
        text += f", {required_when} required-when rule{'' if required_when == 1 else 's'}"
    if unread:
        text += f", {unread} script{'' if unread == 1 else 's'} not read (kept as a note to decide)"
    if hidden:
        text += f", and {hidden} value{'' if hidden == 1 else 's'} people never see"
    return text + (f", {len(fields)} questions once each select-all list is one" if boxes != len(fields) else "")


def read_line(document: dict) -> str:
    """The READ line: the words the reply says first, as printed, so it carries no label of its own."""
    return f"I read {read_summary(document)}."


def scripts_line(document: dict) -> str:
    """The one statement every reply makes about a FormAssembly page's scripts (ladder.scripts_said), printed by its read
    and by form-design's source print alike: "" for no scripts, or a source whose page code ladder does not know."""
    from . import ladder  # here: only a source with scripts needs it

    if (document.get("source") or {}).get("platform") != "formassembly":
        return ""
    return ladder.scripts_said(document.get("custom_scripts") or [])


def captured(document: dict, note: str) -> list[str]:
    """A capture's printed lines: the READ line, how to say it, the scripts sentence when there is one, then what was
    written, with no count of its own."""
    scripts = scripts_line(document)
    return [read_line(document), FIRST + ".", *([scripts] if scripts else []), note, siblings.version_line()]


def look_question(source: str, confirms: bool = False) -> list[str]:
    """The first reply's one question, printed by every read that comes before it (issue 717), so nobody writes it by hand.
    confirms: a fillable PDF's, whose answer can correct the read's count too."""
    return ["The look question, last in this reply as printed, unless the request already says which look: the turn ends on it.",
            f"Do you want the form to look like your original (the {source}), or optimised for Flow Tool Kit?",
            "A. Look like your original (recommended)", "B. Optimised for Flow Tool Kit",
            *(["If a count is off, say which with your answer."] if confirms else [])]


def looks_like_id(text) -> bool:
    return bool(SOURCE_ID.search(str(text or "").strip()))


def _in(node: dict, fields: list) -> list:
    return [f for f in fields if node.get("id") in (f.get("section_id"), f.get("repeat_section"), f.get("section_path"))]


def title(node: dict | None, fields: list = ()) -> str:
    """A node's title as the respondent reads it: its label or name, else an id that is words (a brief's or a Google Forms
    page is named by its id), else (a group, never a page) its questions' words; never a source id. "" when none."""
    if not node:
        return ""
    for text in (node.get("label"), node.get("name"), str(node.get("id") or "").rsplit("/", 1)[-1]):  # a path id: its last step
        text = str(text or "").strip()
        if text and not looks_like_id(text):
            return text
    if node.get("tag") == "page":
        return ""
    words = [str(f.get("label") or "").strip() for f in _in(node, list(fields))]
    words = [w for w in words if w and not looks_like_id(w)]
    return " and ".join(words[:2]) if words else ""


def repeats(document: dict) -> list[str]:
    """One line per block that repeats: a printed table follows the look, anything else what a row is."""
    fields, lines = document.get("fields") or [], []
    for node in document.get("structure") or []:
        if not node.get("repeat") and "repeat" not in (node.get("layout") or []):
            continue
        asked = _in(node, fields)
        name = title(node, fields) or str(node.get("repeat_label") or "").strip() or "a repeating block"
        # The line settles the spec's setting itself: a skill loaded to decide it cost the first canvas time (issue 461,
        # defect 11: four of these lines sent a FormAssembly chat to load repeating-data before its first draw)
        if node.get("repeats_field") or len(asked) < 2:
            lines.append(f"REPEATS: {name}, one question the source lets people give more than once. It stays one question in "
                         "its section (no section setting); the draw lists it as a difference. Decide nothing else here, and load no "
                         "skill for it before the first canvas.")
            continue
        if any(f.get("common_section") == "references" for f in asked):  # issue 477: a Table drew "0 of 0" for References
            lines.append(f"REPEATS: {name}, {len(asked)} questions a row: the References common section, one Repeater a row per "
                         "reference in both looks, never a Table. Its section line takes \"| repeater\" and nothing else; the run "
                         "sets its rows. Load no skill for it before the first canvas.")
            continue
        lines.append(f"REPEATS: {name}, {len(asked)} questions a row. Its section line takes \"| repeater\": a block the source "
                     "prints as a table takes \"| table\" in the original look, people included (source_table true); optimised, a "
                     "record in short cells is \"| table\" and a person typed in full \"| repeater\". Decide from this line and "
                     "say which and why with the draft; load no skill for it before the first canvas.")
    return lines


def dates(document: dict, targets: dict | None = None) -> list[str]:
    """One line per date asked in parts. targets: {source id: the field form-migrate proposed}."""
    lines = []
    for group in dateparts.groups(document):
        field = (targets or {}).get(group.anchor)
        lines.append(f"DATES: {group.question} is one date question ({group.title!r}, DateInput) on one date field"
                     + (f", {field}" if field else "") + f", with the source id {group.anchor}; "
                     f"{' and '.join(group.folded)} go in dropped (Month, Day and Year are one date). Never three picklists.")
    return lines


def is_multi(field: dict) -> bool:
    """A question whose choices are picked several at a time: check boxes of one question, a multi-select list."""
    kind = str(field.get("input_type") or field.get("tag") or "").lower()
    options = field.get("options") or []
    checks = "checkbox" in " ".join(map(str, field.get("validation") or [])) or field.get("multiple")
    return len(options) > 1 and (kind in MULTI_KINDS or kind == "checkbox" or (kind == "choice-group" and bool(checks)))


def multi(document: dict, targets: dict | None = None) -> list[str]:
    lines = []
    for f in document.get("fields") or []:
        if is_multi(f):
            field = (targets or {}).get(f.get("id"))
            lines.append(f"MULTI: {str(f.get('label') or '').strip()!r} ({f.get('id')}), {len(f['options'])} choices picked several at "
                         "a time: one question, MultiPicklist (multiselectcheckbox), on one field" + (f", {field}" if field else "")
                         + ", never a box or a field per choice.")
    return lines


def titles(document: dict) -> list[str]:
    """One line per page: its title and its sections' titles from the read's labels; a node named only by an id is said so."""
    structure = document.get("structure") or []
    fields = document.get("fields") or []
    nodes = {n.get("id"): n for n in structure if n.get("id") is not None}

    def page_of(node):
        seen = set()
        while node and node.get("tag") != "page" and node.get("id") not in seen:
            seen.add(node.get("id"))
            node = nodes.get(node.get("parent_id"))
        return node

    lines = []
    for page in [n for n in structure if n.get("tag") == "page"] or [None]:
        sections = [n for n in structure if n.get("tag") not in NOT_SECTIONS and page_of(n) is page
                    and (n.get("label") or n.get("name") or n.get("tag") == "section")]
        named = [title(n, fields) or "untitled: name it from its questions" for n in sections]
        if page is None and not named:
            continue
        lines.append((f"TITLES: page {title(page, fields) or 'untitled: name it from its sections'!r}" if page else "TITLES: ")
                     + (f"{', ' if page else ''}sections {', '.join(repr(t) for t in named)}" if named else "")
                     + ". Title the plan's pages and sections with these words, never a source id.")
    return lines


def lines(document: dict, targets: dict | None = None) -> list[str]:
    return titles(document) + repeats(document) + dates(document, targets) + multi(document, targets)
