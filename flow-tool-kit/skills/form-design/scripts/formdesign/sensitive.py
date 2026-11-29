"""The sensitive-information check: a question the partner asked for is built as asked, never second-guessed.

form-migrate marks a question that collects a government identifier, an account number, health information, a
password, or a date of birth with the person's name (``ir.json`` ``fields[].sensitive``). The plan may carry the mark
on the field it becomes, as ``"sensitive": {"category": ...}``, for the build. The partner chose their questions, so
the plan never asks whether to keep one, never offers a safer substitute (an age instead of a date of birth, the last
four digits) and never drops one for being sensitive. Guest security is handled quietly in the build (guests can
submit but never read records back) and gets at most one line in the plan.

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
