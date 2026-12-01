"""The sensitive-information check: a question the partner asked for is built as asked, never second-guessed.

form-migrate marks a question that collects a government identifier, an account number, income or other
financial circumstances, health information, a password, or a date of birth with the person's name (``ir.json`` ``fields[].sensitive``). The plan may carry the mark
on the field it becomes, as ``"sensitive": {"category": ...}``, for the build. The partner chose their questions, so
the plan never asks whether to keep one, never offers a safer substitute (an age instead of a date of birth, the last
four digits) and never drops one for being sensitive. Guest security is handled quietly in the build (guests can
submit but never read records back) and gets at most one line in the plan.

``mark(field)`` and ``listed(pages)`` word the mark for the canvas, in plain words: the person reviewing sees which
questions are sensitive. The mark is drawn for the review only, never on the form that gets built.

``problems(plan, ir)`` returns (errors, warnings): an error for each question in ``questions`` that names a marked
source field and second-guesses it. Messages name a date asked as Month, Day and Year by the one question it is
(``sensitive.question``), never by its first part.
"""
from __future__ import annotations

import json
import re

SECOND_GUESS = re.compile(
    r"\b(collect|drop|remove|leave (it |them )?(off|out)|instead|safer|substitute|age range|last four|"
    r"whether to (ask|include)|on the (public |guest )?form)\b", re.I)

# The mark's category in plain words, as form-migrate's sensitive.py names each kind
KINDS = {"password": "a password or security answer", "government_id": "a government identifier",
         "financial_account": "a bank or card account", "financial_circumstances": "income or financial circumstances",
         "health": "health information", "birthdate": "a date of birth with the person's name"}


def mark(field: dict) -> str | None:
    """What makes a plan field sensitive, in plain words; None when the plan does not mark it. The words are the drawing's
    own, so nothing a plan holds (a field name, a matched word) reaches the canvas through the mark."""
    held = field.get("sensitive")
    if not held:
        return None
    return KINDS.get(str((held.get("category") if isinstance(held, dict) else held) or ""), "personal information")


def marked(section: dict) -> list[dict]:
    """A section's marked questions: its fields, a repeater field's own columns and its repeater design's columns. The parts
    of an address are drawn as one component, and no kind of mark is about them."""
    out = []
    for f in section.get("fields") or []:
        if f.get("control") != "Address":
            out += [c for c in [f, *((f.get("repeater") or {}).get("columns") or [])] if mark(c)]
    ids = {str(f.get("source_id") or f.get("field") or f.get("label")) for f in out}
    columns = ((section.get("repeater_design") or {}).get("repeater") or {}).get("columns") or []
    return out + [c for c in columns if mark(c) and str(c.get("source_id") or c.get("field") or c.get("label")) not in ids]


def listed(pages: list) -> list[tuple[str, str]]:
    """Every marked question of the form in order, as (its label, what makes it sensitive)."""
    return [(str(f.get("label") or "Untitled question"), mark(f)) for page in pages for section in page.get("sections") or []
            for f in marked(section)]


def shown(source: dict) -> str:
    """How a source question reads in a message: a date asked in parts by its date (form-migrate's question), else
    its label."""
    return (source.get("sensitive") or {}).get("question") or source.get("label") or ""


def problems(plan: dict, ir: dict | None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    if not ir:
        return errors, []
    questions = [json.dumps(q) if not isinstance(q, str) else q for q in plan.get("questions") or []]
    for source in ir.get("fields") or []:
        mark = source.get("sensitive")
        if not mark:
            continue
        named = re.compile(rf"(?<!\w){re.escape(source['id'])}(?!\w)")
        for question in questions:
            if named.search(question) and SECOND_GUESS.search(question):
                kind = mark.get("kind") or mark.get("category") or "sensitive information"
                errors.append(f"source field {source['id']} ({shown(source)!r}) collects {kind}, and a question asks "
                              "whether to keep or replace it: the partner asked for it, so build it as asked and take "
                              "the question out (guest security is one plan line at most, never a question)")
                break
    return errors, []


def missing_marks(plan: dict, ir: dict | None) -> list[str]:
    """A source question marked sensitive carries its mark onto the plan field it becomes."""
    fields = {str(f.get("source_id")): f for page in plan.get("pages") or [] for section in page.get("sections") or []
              for f in section.get("fields") or []}
    return [f"source field {source['id']} ({shown(source)!r}) is marked sensitive in ir.json and the plan's field is not: "
            f"write \"sensitive\": {{\"category\": \"{source['sensitive'].get('category')}\"}} on it"
            for source in (ir or {}).get("fields") or []
            if source.get("sensitive") and fields.get(str(source.get("id"))) and not fields[str(source["id"])].get("sensitive")]
