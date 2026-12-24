"""The same choices in other words: a field's list holds a question's answers when each choice is one of its values, written another way.

A camp form asked for "Youth Small" to "Adult Large" and got a new T-shirt field, though the package's Shirt Size holds "Youth S" to "3XL"
(issue 741). The person's words stay on the form and the field's own value is what is saved, so a wrong pair saves another answer. Two
choices are the same only by a rewrite named here, and no other: capitals, spacing, a dash or quote drawn in another style, a colon, comma
or bracket beside a word, a full stop or the like at the end, and the clothes sizes, where every choice of both lists is one. A sign, a
decimal point, a range, a unit, a currency, a percent, a plus and a "not" are words of the answer: they are never taken away. Python 3
standard library only.
"""
from __future__ import annotations

import re

from . import conditions, controller

WHO = {"adult": "adult", "adults": "adult", "youth": "youth", "child": "youth", "childs": "youth", "childrens": "youth", "kid": "youth", "kids": "youth"}
SIZE = {"small": "s", "sm": "s", "medium": "m", "med": "m", "md": "m", "large": "l", "lg": "l"}
EXTRA = {"extra", "x"}
LETTERS = re.compile(r"([2-9]?)(x*)([sml])")
LETTER = r"[^\W\d_]"


def _drawn(text) -> str:
    return re.sub("[\u2018\u2019]", "'", re.sub("[\u201c\u201d]", '"', re.sub("[\u2010-\u2014]", "-", str(text))))


def _spaced(text) -> str:
    """Capitals and spacing, and the style a dash or a quote is drawn in."""
    return " ".join(_drawn(text).casefold().split())


def _pointed(text) -> str:
    """Then the marks that only set words apart: a colon, semicolon or comma beside a word and before a space, brackets around words, and
    what ends the line. "1, 2", "(5)" and "Monday - Friday" keep theirs."""
    said = re.sub(rf"(?<={LETTER})[:;,]\s+|[:;,]\s+(?={LETTER})", " ", _spaced(text))
    said = re.sub(rf"\(({LETTER}[^()]*)\)", r" \1 ", said)
    return " ".join(said.split()).rstrip(" .,:;")


def _size(text) -> tuple | None:
    """(whose, how many X, S M or L) of a clothes size; None when it is not one. A size that names nobody is an adult's."""
    words = re.split(r"[\s-]+", _spaced(text).replace("'", ""))
    whose = {WHO[w] for w in words if w in WHO}
    left = [w for w in words if w not in WHO]
    many = 0
    while left and (left[0] in EXTRA or re.fullmatch(r"[2-9]x", left[0])):
        many += 1 if left[0] in EXTRA else int(left[0][0])
        left = left[1:]
    letters = LETTERS.fullmatch(SIZE.get(left[0], left[0])) if len(left) == 1 else None
    if len(whose) > 1 or not letters or letters[1] and letters[2] != "x" or letters[3] == "m" and (many or letters[2]):
        return None
    return next(iter(whose), "adult"), many + (int(letters[1]) if letters[1] else len(letters[2])), letters[3]


def each(options: list, values: list) -> dict:
    """{a choice: the field's value for it}, of those that have one of their own: never two of them on one value. `values`: words, or {"value", "label"}."""
    held = [(str(v.get("value")), str(v.get("label") or v.get("value"))) if isinstance(v, dict) else (str(v), str(v)) for v in values or []]
    asked = list(dict.fromkeys(map(str, options)))
    sizes = bool(asked) and all(_size(o) for o in asked) and all(_size(label) for _, label in held)
    out: dict = {}
    for option in asked:
        for same in (str, _spaced, _pointed, *([_size] if sizes else [])):
            hits = {value for value, label in held if same(option) in (same(value), same(label))}
            if hits:
                break
        if len(hits) == 1:
            out[option] = next(iter(hits))
    taken = list(out.values())
    return {o: v for o, v in out.items() if taken.count(v) == 1}


def meant(value, options: list) -> list:
    """The choices a typed value can stand for by those rewrites: one, or none, or several it cannot tell apart ("A" and "a"). Never the closest."""
    options = list(dict.fromkeys(map(str, options)))
    quoted = re.fullmatch(r"([\"'])(.+)\1", _drawn(value).strip())
    quoted = quoted[2] if quoted and str(value) not in options else None  # the quotes are how it was typed, never part of the answer
    value = quoted or value
    sizes = bool(_size(value)) and all(_size(o) for o in options)
    for same in (*([] if quoted else [str]), _spaced, _pointed, *([_size] if sizes else [])):  # quoted, it is not "exactly as offered": 'a' beside "A" and "a" is asked
        hits = [o for o in options if same(o) == same(value)]
        if hits:
            return hits
    return []


def stored(options: list, values: list) -> dict | None:
    """{each choice: the field's value for it}, or None when one has none of its own."""
    found = each(options, values)
    return found if found and len(found) == len(set(map(str, options))) else None


def settle(plan: dict, field: dict, values: list, some: bool = False) -> list:
    """Puts the field's own values behind the words the form shows, on the question and in every rule that reads it: [(shown, saved)] of those
    that differ. `some`: those that have one, where the field lacks the others. A question that took another field: controller.follow first."""
    shown = conditions.options_of(field)
    found = (each if some else stored)([o["value"] for o in shown], values)
    changed = {k: v for k, v in (found or {}).items() if k != v}
    if not changed:
        return []
    field["options"] = [{"label": o["label"], "value": found[str(o["value"])]} if str(o["value"]) in changed else (o["label"] if o["label"] == o["value"] else o) for o in shown]

    objs = controller.objects(plan, field)
    for part in ("pages", "payment"):
        for c in list(controller.reading(plan.get(part), field.get("source_id"), [field.get("field")], objs)):
            if str(c.get("value")) in changed:
                c["value"] = changed[str(c["value"])]
    return list(changed.items())


def said(changed: list) -> str:
    return "; ".join(f"{shown!r} is saved as {value!r}" for shown, value in changed)
