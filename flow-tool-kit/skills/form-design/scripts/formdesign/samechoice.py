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
    """{a choice: the field's value for it}, of those that have one of their own: never two of them on one value. `values`: words, or {"value", "label"}, or (value, label).
    A choice is what a person reads, so the field's label says it first. A value says it only where its label is no other choice of the question."""
    held = [(str(v.get("value")), str(v.get("label") or v.get("value"))) if isinstance(v, dict) else tuple(map(str, v)) if isinstance(v, (tuple, list)) else (str(v), str(v)) for v in values or []]
    asked = list(dict.fromkeys(map(str, options)))
    sizes = bool(asked) and all(_size(o) for o in asked) and all(_size(label) for _, label in held)
    rewrites, words = (str, _spaced, _pointed, *([_size] if sizes else [])), {_pointed(o) for o in asked}
    out: dict = {}
    for option in asked:
        for same in rewrites:
            hits = {value for value, label in held if same(option) == same(label)}
            if hits:
                break
        for same in () if hits else rewrites:
            hits = {value for value, label in held if same(option) == same(value) and _pointed(label) not in words}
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


def of(field: dict, values: list, coded: bool = True) -> dict:
    """{a choice's own value: the field's value for it}, by the words the form shows for it, else (`coded`) by a value the plan gave it that the field has: "1" for Yes says nothing of a
    list the question was not written for."""
    shown = [(str(o["value"]), str(o["label"])) for o in conditions.options_of(field)]
    by_words, by_value = each([label for _, label in shown], values), each([value for value, _ in shown], values) if coded else {}
    one = lambda n, x: [s[n] for s in shown].count(x) == 1  # noqa: E731
    out = {value: by_words[label] if label in by_words else by_value[value] for value, label in shown if one(0, value) and one(1, label) and (label in by_words or value in by_value)}
    return {value: to for value, to in out.items() if list(out.values()).count(to) == 1}


def takes(field: dict, values: list) -> bool:
    """Whether the field has a value of its own for every choice of the question."""
    return bool(field.get("options")) and len(of(field, values)) == len({str(o["value"]) for o in conditions.options_of(field)})


WHOLE = ("==", "INCLUDES", "!=", "EXCLUDES")  # they compare with one whole choice


def _holds(operator: str, saved: str, value: str):
    """Whether a condition holds for one saved choice, as the package compares them; None for an operator that is not known."""
    if operator == "CONTAINS":
        return value.casefold() in saved.casefold()
    try:
        a, b = float(saved), float(value)
    except ValueError:
        return False if operator in ("<", ">", "<=", ">=") else None
    return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}.get(operator)


def _compares(condition: dict, planned: list, to: dict, values: list):
    """The value a condition compares with once its question saves the field's own values; None when none is certain."""
    value, operator = str(condition["value"]), str(condition.get("operator") or "==")
    if operator in WHOLE:
        if value in planned:
            return to.get(value)
        held = [(str(v.get("value")), str(v.get("label") or v.get("value"))) if isinstance(v, dict) else tuple(map(str, v)) if isinstance(v, (tuple, list)) else (str(v), str(v)) for v in values]
        fits = {v for v, label in held if value in (v, label)}  # no choice of the question: one of the field's own, given for this very rule
        return next(iter(fits)) if len(fits) == 1 else None
    for new in dict.fromkeys((value, to.get(value, value))):
        same = [v in to and (was := _holds(operator, v, value)) is not None and was == _holds(operator, to[v], new) for v in planned]
        if same and all(same):
            return new
    return None


def _moves(plan: dict, field: dict, values: list, some: bool, theirs: bool) -> tuple[dict, list, list]:
    """({a choice's value: the field's}, [(condition, its new value)], [(where it stands, its value)] of each condition with no certain one)."""
    planned = [str(o["value"]) for o in conditions.options_of(field)]
    found = of(field, values, coded=not theirs) if some or theirs or takes(field, values) else {}
    if not theirs:
        if all(k == v for k, v in found.items()):
            return found, [], []
        found = {**{v: v for v in planned if some and v not in found and v not in found.values()}, **found}  # the field gets the ones it lacks, each as it is
    moved, left = [], []
    objs = controller.objects(plan, field)
    for part in ("pages", "payment"):
        for c in list(controller.reading(plan.get(part), field.get("source_id"), [field.get("field")], objs)):
            if c.get("value") in (None, "") or c.get("operator") in conditions.NO_VALUE:
                continue
            new = _compares(c, planned, found, values)
            if new is None:
                left.append((controller.where(plan, c), str(c["value"])))
            else:
                moved.append((c, new))
    return found, moved, left


def unsure(plan: dict, field: dict, values: list, some: bool = False, theirs: bool = False) -> list:
    """[(the question, section or page, the value)] of each rule that has no single certain value on a field with these choices: the question does not take it (issue 748)."""
    return _moves(plan, field, values, some, theirs)[2]


def settle(plan: dict, field: dict, values: list, some: bool = False, theirs: bool = False) -> list:
    """A question took another field: the field's own values go behind the words the form shows, on the question and in every rule that reads it, by one mapping. Gives back
    [(shown, saved)] of those that differ. `some`: those that have one, where the field gets the others. `theirs`: the form shows the field's own list. Call
    controller.follow first, and ask `unsure` before either."""
    shown = conditions.options_of(field)
    found, moved, _ = _moves(plan, field, values, some, theirs)
    changed = {k: v for k, v in found.items() if k != v}
    if theirs and values:
        field["options"] = [value if value == label else {"value": value, "label": label} for value, label in values]
    elif changed:
        field["options"] = [{"label": o["label"], "value": found[str(o["value"])]} if str(o["value"]) in changed else (o["label"] if o["label"] == o["value"] else o) for o in shown]
    for condition, value in moved:
        condition["value"] = value
    return list(changed.items())


def not_sure(name: str, left: list) -> str:
    return f"{name} has no one choice that is surely the same for " + "; ".join(f"the rule on {at}, which looks for {value!r}" for at, value in left[:5])


def said(changed: list) -> str:
    return "; ".join(f"{shown!r} is saved as {value!r}" for shown, value in changed)
