"""A show/hide rule as Flow Tool Kit reads it (issue 830): how its numbered conditions are joined, and what each condition asks.

A rule that mixes "and" and "or" holds its logic as text over its conditions' numbers. The package reads AND(1,OR(2,3)) and nothing else: of
"1 AND (2 OR 3)" it takes the first number and lets go of the rest, so a section showed for condition 1 alone. Both are read here, and only the
package's is ever written.

    read, met       the logic as a tree, and what it comes to for the conditions' results
    packaged        the logic as the package reads it. LogicError when it cannot be read or names a condition that is not there
    tidy            the same where a check says it another time: as it was given when it cannot be read
    problem         why a plan's logic cannot be built, or None; unread: the conditions whose value no reader can compare
    works           whether the package reads this text as it stands
    fitted          a plan's rule with each condition asked the way its question saves its answer: what every place that writes or says a rule goes by
    written, asked  a plan's rule in the operators the package has, and back in the plan's own words. "Does not include" (EXCLUDES) is the plan's: the
                    package has no such operator, so it is INCLUDES turned over, NOT(1). Never DOESNOTCONTAIN, which looks for the words inside every choice
    numbered        a question's own rule in a component's JSON, with its conditions numbered so that the package tells them apart
    held            a rule of a record (Conditional_Logic__c, Payment_Conditions__c) or of a component's JSON, in the plan's shape
    stored, stored_problem, broken, mends     whether the package reads such a rule, what is wrong with it, and the same rule put right

The package's readers, in Flow Tool Kit 5.11: conditionalLogicEvaluator (pages and sections), paymentConditionEvaluator (the payment step), flowForm's
handleCustomLogic (a question's rule, and one on a part of a component) and FormConditionalLogic_Utility (the PDF). flowForm puts each condition's result in
the text number by number, so 1 is also found in 10: with ten conditions or more its rule never holds. There the conditions are numbered from 10, each as long as
the next. Salesforce Flow's own logic (flowsection.py) and the filter of a site's query (repeaterquery.py) are read by others, and are written 1 AND (2 OR 3).
Python 3 standard library only.
"""
from __future__ import annotations

import json
import re

EXAMPLE = "AND(1,OR(2,3))"
PACKAGE = ("==", "!=", "<", ">", "<=", ">=", "CONTAINS", "DOESNOTCONTAIN", "INCLUDES", "TRUE", "FALSE", "BLANK", "NOTBLANK", "CHANGED")  # any other is never true
COMPARE = ("<", ">", "<=", ">=")
CHOSEN = ("radio", "radiobuttons", "picklist")  # a checkbox field asked as two choices: blank until one is chosen. A box nobody touched is blank too, and reads as not ticked
COMPARABLE = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)|\d{4}-\d\d-\d\d(T.*)?|\d\d:\d\d(:\d\d.*)?|(TODAY|NOW)\(.*\)", re.I)
STORED = {"Conditional_Logic__c": "the rule for when it shows", "Payment_Conditions__c": "the rule for when the payment is asked"}  # the fields that hold a page's, a section's and the payment step's rule
MARK = re.compile(r"\d+|AND|OR|NOT|[(),]|\S")  # the last is what logic never holds


class LogicError(ValueError):
    """Logic that cannot be read, or that names a condition the rule does not have."""


def read(text):
    """A condition's number, ("and" | "or", [parts]) or ("not", part). AND(1,OR(2,3)) and 1 AND (2 OR 3) are the same tree; "and" goes before "or"."""
    marks = MARK.findall(str(text or "").upper())
    wrong = LogicError(f"the logic {str(text or '')!r} cannot be read: write it as {EXAMPLE}, with the numbers of the rule's conditions")

    def take(expected=None):
        if not marks or expected and marks[0] != expected:
            raise wrong
        return marks.pop(0)

    def one():
        mark = take()
        if mark in ("AND", "OR"):
            take("(")
            parts = [either()]
            while marks[:1] == [","]:
                take()
                parts.append(either())
            take(")")
            return _join(mark.lower(), parts)
        if mark == "NOT":
            return ("not", one())
        if mark == "(":
            inner = either()
            take(")")
            return inner
        if not mark.isdigit() or int(mark) < 1:
            raise wrong
        return int(mark)

    def both():
        parts = [one()]
        while marks[:1] == ["AND"]:
            take()
            parts.append(one())
        return _join("and", parts)

    def either():
        parts = [both()]
        while marks[:1] == ["OR"]:
            take()
            parts.append(both())
        return _join("or", parts)

    tree = either()
    if marks:
        raise wrong
    return tree


def _join(word: str, parts: list):
    flat = [x for p in parts for x in (p[1] if isinstance(p, tuple) and p[0] == word else [p])]
    return flat[0] if len(flat) == 1 else (word, flat)


def numbers(tree) -> set:
    if isinstance(tree, int):
        return {tree}
    return numbers(tree[1]) if tree[0] == "not" else set().union(*map(numbers, tree[1]))


def _written(tree, number=str) -> str:
    if isinstance(tree, int):
        return number(tree)
    parts = [tree[1]] if tree[0] == "not" else tree[1]
    return f"{tree[0].upper()}({','.join(_written(p, number) for p in parts)})"


def _whole(tree, number=str) -> str:
    return f"AND({number(tree)})" if isinstance(tree, int) else _written(tree, number)  # flowForm reads no number that stands alone


def packaged(text, count: int | None = None) -> str:
    """The logic as the package reads it. count: how many conditions the rule has."""
    tree = read(text)
    beyond = sorted(n for n in numbers(tree) if count is not None and n > count)
    if beyond:
        raise LogicError(f"the logic {str(text)!r} names condition {' and '.join(map(str, beyond))}, and the rule has {count} condition{'' if count == 1 else 's'}")
    return _whole(tree)


def tidy(text, count: int | None = None) -> str:
    try:
        return packaged(text, count)
    except LogicError:
        return str(text or "")


def in_words(text) -> str:
    """The logic as a person reads it, "1 and (2 or 3)": what is sent is written as a formula (packaged). Logic that cannot be read stays as it was given."""
    def say(tree, inside=True) -> str:
        if isinstance(tree, int):
            return str(tree)
        said = f"not {say(tree[1])}" if tree[0] == "not" else f" {tree[0]} ".join(map(say, tree[1]))
        return f"({said})" if inside and tree[0] != "not" else said
    try:
        return say(read(text), False)
    except LogicError:
        return str(text or "")


def problem(rule: dict) -> str | None:
    """Why the logic of a plan's rule cannot be built. A rule that is all "and" or all "or" needs none."""
    if str(rule.get("type") or "AND").upper() != "CUSTOM":
        return None
    if not rule.get("custom"):
        return f"a CUSTOM rule needs its logic in custom, for example \"{EXAMPLE}\""
    try:
        packaged(rule["custom"], len(rule.get("conditions") or []))
    except LogicError as wrong:
        return str(wrong)
    return None


FITS = "rules_fit"  # in the plan's `build`: every rule was written by a release that writes what the package reads


def was_unread(rule: dict) -> bool:
    """Whether releases up to 2.2.118 wrote this rule of a plan in a way the package does not read: "and" and "or" mixed, or "does not include"."""
    return bool(rule.get("custom")) and str(rule.get("type") or "").upper() == "CUSTOM" and not works(rule["custom"]) or any(c.get("operator") == "EXCLUDES" for c in rule.get("conditions") or [])


def too_many(rule: dict) -> str | None:
    """Why a mixed rule cannot be in a metadata component: the package numbers its conditions 1 and up as it reads them, whatever they were given (numbered)."""
    count = len(rule.get("conditions") or [])
    if count < 10 or not (str(rule.get("type") or "").upper() == "CUSTOM" or any(c.get("operator") == "EXCLUDES" for c in rule["conditions"])):
        return None
    return (f"a rule in a metadata component that mixes \"and\" and \"or\", or asks for an answer that does not include a choice, holds 9 conditions at most, and this one has {count}: Flow Tool Kit finds condition 1 in condition 10 too, "
            "so what it controls never shows. Put the rule on the form's page section, or use a record component")


def met(text, results: list):
    """True or False for the conditions' results in their order; None when the logic cannot be read, or names one that is not there."""
    def holds(tree):
        if isinstance(tree, int):
            return bool(results[tree - 1])
        return not holds(tree[1]) if tree[0] == "not" else (all if tree[0] == "and" else any)([holds(p) for p in tree[1]])
    try:
        return holds(read(text))
    except (LogicError, IndexError):
        return None


def works(text) -> bool:
    """Whether the package reads this text as it stands."""
    calls = re.sub(r"\s+", "", str(text or "")).upper()
    try:
        read(calls)
    except LogicError:
        return False
    if calls.isdigit():  # flowForm reads no number that stands alone
        return False
    while (inner := re.sub(r"(?:AND|OR)\(\d+(?:,\d+)*\)|NOT\(\d+\)", "1", calls)) != calls:
        calls = inner
    return calls.isdigit()


# ---------------------------------------------------------------- a rule inside a component's JSON
def _key(node: dict, name: str) -> str | None:
    return next((k for k in node if re.sub(r"^(\*__|FlowToolKit__)", "", str(k)) == name), None)


def numbered(rule: dict, from_one: bool = False) -> dict:
    """The rule (a node of conditionalLogic__r, changed in place) with its logic as the package reads it and its conditions numbered 1 and up, or from 10 when a mixed
    rule has ten or more. from_one: as Form Builder numbers them, which is how it has to be opened: it numbers the conditions again and leaves the logic."""
    kind, logic, rows = (_key(rule, k) for k in ("conditionType__c", "customLogic__c", "conditions__r"))
    conditions = rule.get(rows) or [] if rows else []
    if kind and any(c.get(_key(c, "operation__c")) == "EXCLUDES" for c in conditions):
        logic = logic or kind.replace("conditionType", "customLogic")
        try:
            now = written(held(rule))
        except LogicError:
            return rule
        rule.update({kind: now["type"], logic: now["custom"]})
        for n, (c, asks) in enumerate(zip(conditions, now["conditions"]), 1):
            c.update({_key(c, "operation__c"): asks["operator"], _key(c, "position__c") or "*__position__c": n})
    if not kind or not logic or str(rule[kind]).upper() != "CUSTOM" or not conditions:
        return rule
    places = [_key(c, "position__c") for c in conditions]
    try:
        tree, was = read(rule[logic]), [int(c[k]) for c, k in zip(conditions, places)]
    except (LogicError, KeyError, TypeError, ValueError):
        return rule
    count, first = len(conditions), 1
    while not from_one and count > 9 and len(str(first)) != len(str(first + count - 1)):
        first = first * 10
    now = {n: first + place for place, n in enumerate(sorted(was))}
    if len(now) != count or not numbers(tree) <= set(now):
        return rule
    for condition, key, n in zip(conditions, places, was):
        condition[key] = now[n]
    rule[logic] = _whole(tree, lambda n: str(now[n]))
    return rule


# ---------------------------------------------------------------- what a condition asks, and how its question saves the answer
def _yes(controller: dict, value) -> bool | None:
    """Whether the words beside a checkbox field's answer mean yes."""
    pair = [x.strip().lower() for x in str((controller.get("config") or {}).get("booleanPicklistTypeOverride__c") or "Yes/No").split("/")]
    said = str(value).strip().lower()
    if said in ("false", "no", "unchecked", "not checked", *pair[1:]):
        return False
    return True if said in ("true", "yes", "checked", pair[0]) or controller.get("variant") not in CHOSEN else None  # one box: any other words beside it mean ticked


def _fit(c: dict, controller: dict, payment: bool) -> dict:
    op, control = c.get("operator") or "==", controller.get("control")
    turn = {"==": "!=", "!=": "==", "INCLUDES": "!=", "EXCLUDES": "=="}
    if control == "MultiPicklist" and op in ("==", "!=") and ";" not in str(c.get("value")):  # its answer holds every choice made, never only this one
        return {**c, "operator": "INCLUDES" if op == "==" else "EXCLUDES"}
    if control == "Checkbox":
        chosen = controller.get("variant") in CHOSEN
        if op in turn:
            yes, equal = _yes(controller, c.get("value")), op in ("==", "INCLUDES")
            if yes is None:
                return c
            if not yes and not chosen or payment:
                return {**c, "operator": "TRUE" if yes == equal else "FALSE", "value": None}
            return {**c, "operator": "==" if equal else "!=", "value": "true" if yes else "false"}
        if op in ("BLANK", "NOTBLANK") and not chosen:
            return {**c, "operator": "FALSE" if op == "BLANK" else "TRUE", "value": None}
        if op == "FALSE" and chosen and not payment:  # the package's FALSE holds before anybody chose
            return {**c, "operator": "==", "value": "false"}
    if control == "Picklist":
        if op in ("TRUE", "FALSE"):  # Yes and No as two choices of a picklist save their words
            options = [o if isinstance(o, dict) else {"label": o} for o in controller.get("options") or []]
            saved = next((o.get("value", o.get("label")) for o in options if str(o.get("label", o.get("value"))).strip().lower() == ("yes" if op == "TRUE" else "no")), None)
            return c if saved is None else {**c, "operator": "==", "value": saved}
        if op in ("INCLUDES", "EXCLUDES") and payment:  # the payment step takes them for a question of several answers alone
            return {**c, "operator": "==" if op == "INCLUDES" else "!="}
    if op in COMPARE and str(controller.get("variant") or "").lower() == "time":
        return {**c, "fieldType": "Time"}  # a page's rule knows a date by its value, and a time only by this
    return c


def fitted(rule: dict, controller, payment: bool = False) -> dict:
    """The rule with each condition asked the way its question saves its answer. controller(condition): the plan's question it reads, or None. payment: the payment
    step's own reader, which takes for each kind of field only the operators Form Builder offers for it."""
    def one(c):
        if c.get("operator") in COMPARE and re.fullmatch(r"\$?\s*[\d,]+(\.\d+)?", str(c.get("value")).strip()):
            c = {**c, "value": re.sub(r"[$,\s]", "", str(c["value"]))} if re.search(r"[$,]", str(c["value"])) else c
        return _fit(c, controller(c) or {}, payment)
    return {**rule, "conditions": [one(c) for c in rule.get("conditions") or []]}


def unread(rule: dict) -> list:
    """The conditions no reader can compare: "less than" what is neither a number nor a date never holds."""
    return [f"the condition on {c.get('field')} compares with {str(c['value'])!r}, and \"{c['operator']}\" reads a number (18) or a date (2026-05-31)" for c in rule.get("conditions") or []
            if c.get("operator") in COMPARE and c.get("value") not in (None, "") and not COMPARABLE.fullmatch(re.sub(r"^\$|,", "", str(c["value"]).strip()))]


def _turned(tree, over: set):
    """The tree with each of these conditions turned over, and nothing turned twice."""
    if isinstance(tree, int):
        return ("not", tree) if tree in over else tree
    if tree[0] == "not":
        inside = _turned(tree[1], over)
        return inside[1] if isinstance(inside, tuple) and inside[0] == "not" else ("not", inside)
    return (tree[0], [_turned(p, over) for p in tree[1]])


def _tree(rule: dict):
    kind, count = str(rule.get("type") or "AND").upper(), len(rule.get("conditions") or [])
    if kind == "CUSTOM" and rule.get("custom"):
        return read(packaged(rule["custom"], count))
    return 1 if count == 1 else ("or" if kind == "OR" else "and", list(range(1, count + 1)))


def written(rule: dict, payment: bool = False) -> dict:
    """The plan's rule with only what the package reads in it. LogicError when its logic cannot be read. payment: the payment step's reader takes no "hide when",
    and true or false of a checkbox only as TRUE and FALSE."""
    conditions, over = [], set()
    for n, c in enumerate(rule.get("conditions") or [], 1):
        op, value = c.get("operator") or "==", str(c.get("value")).lower()
        if payment and op in ("==", "!=") and value in ("true", "false"):
            c = {**c, "operator": "TRUE" if (value == "true") == (op == "==") else "FALSE", "value": None}
        elif op == "EXCLUDES":
            over.add(n)
            c = {**c, "operator": "INCLUDES"}
        conditions.append(c)
    out, hides = {**rule, "conditions": conditions}, payment and rule.get("mode") == "hideWhen"
    if not over and not hides:
        return {**out, "custom": packaged(rule["custom"], len(conditions))} if str(rule.get("type") or "").upper() == "CUSTOM" and rule.get("custom") else out
    tree = _turned(_tree(rule), over)
    if hides:
        tree = tree[1] if isinstance(tree, tuple) and tree[0] == "not" else ("not", tree)
        out["mode"] = "showWhen"
    return {**out, "type": "CUSTOM", "custom": _whole(tree)}


def asked(rule: dict) -> dict:
    """The rule in the plan's words, whichever way it is written: an INCLUDES turned over is EXCLUDES, and logic that only joins every condition is AND or OR."""
    if str(rule.get("type") or "").upper() != "CUSTOM" or problem(rule):
        return rule
    tree, conditions = _tree(rule), rule["conditions"]

    def times(tree, n, over=False):
        if isinstance(tree, int):
            return [over] if tree == n else []
        return times(tree[1], n, True) if tree[0] == "not" else [x for p in tree[1] for x in times(p, n)]
    over = {n for n, c in enumerate(conditions, 1) if c.get("operator") == "INCLUDES" and times(tree, n) == [True]}
    tree = _turned(tree, over)
    out = {**rule, "conditions": [{**c, "operator": "EXCLUDES"} if n in over else c for n, c in enumerate(conditions, 1)]}
    every = list(range(1, len(conditions) + 1))
    if tree == 1 and len(every) == 1 or isinstance(tree, tuple) and tree[1] == every:
        return {**{k: v for k, v in out.items() if k != "custom"}, "type": "OR" if isinstance(tree, tuple) and tree[0] == "or" else "AND"}
    return {**out, "custom": _whole(tree)}


# ---------------------------------------------------------------- a rule as a record or a component's JSON holds it
def _opened(value) -> dict | None:
    try:
        rule = json.loads(value) if isinstance(value, str) else value
    except ValueError:
        return None
    return rule if isinstance(rule, dict) and any(isinstance(v, list) and v and all(isinstance(c, dict) for c in v) for v in (rule.get("conditions"), rule.get(_key(rule, "conditions__r")))) else None


def _get(node: dict, *names):
    return next((node[k] for k in (_key(node, n) for n in names) if k), None)


def held(value) -> dict | None:
    """Such a rule in the plan's shape (with a component's own keys, or bare ones as formchange compares them), its conditions numbered 1 and up in its logic; None for anything else."""
    rule = _opened(value)
    if rule is None:
        return None
    rows = _get(rule, "conditions", "conditions__r")
    out = {"mode": rule.get("ruleMode") or "showWhen", "type": str(_get(rule, "conditionType", "conditionType__c") or "AND").upper(), "custom": _get(rule, "customLogic", "customLogic__c"),
           "conditions": [{"field": re.sub(r"^(\*__|FlowToolKit__)", "", str(_get(c, "fieldApiName", "fieldName__c", "fieldName") or "")), "operator": _get(c, "operator", "operation__c", "operation"),
                           "value": _get(c, "value", "value__c")} for c in rows]}
    places = [_get(c, "position", "position__c") for c in rows]
    if out["type"] == "CUSTOM" and all(str(p).isdigit() for p in places) and len(set(map(int, places))) == len(places):
        now = {int(p): n for n, p in enumerate(places, 1)}
        try:
            tree = read(out["custom"])
            if numbers(tree) <= set(now):
                out["custom"] = _whole(tree, lambda n: str(now[n]))
        except LogicError:
            pass
    return out


def _payment(key: str | None) -> bool:
    return str(key or "").endswith("Payment_Conditions__c")


def broken(value, key: str | None = None) -> bool:
    """Whether the package reads a stored rule otherwise than it says: logic or an operator it does not know, or what the payment step (key) does not take."""
    rule, own = _opened(value), held(value)
    if not own:
        return False
    logic, rows = _get(rule, "customLogic", "customLogic__c"), _get(rule, "conditions", "conditions__r")
    places = set() if any("fieldApiName" in c for c in rows) else {len(str(_get(c, "position", "position__c"))) for c in rows}  # a component's: 1 is also found in 10
    return (own["type"] == "CUSTOM" and bool(logic) and (not works(logic) or len(places) > 1) or any(c["operator"] == "EXCLUDES" for c in own["conditions"])
            or _payment(key) and (own["mode"] == "hideWhen" or any(c["operator"] in ("==", "!=") and str(c["value"]).lower() in ("true", "false") for c in own["conditions"])))


def stored(value, key: str | None = None):
    """A stored rule as the package reads it; anything else, one it reads already, and logic that cannot be read, as it is."""
    if not broken(value, key):
        return value
    rule = _opened(value)
    if "conditions" not in rule:
        return numbered(json.loads(json.dumps(rule)))
    try:
        now = written(held(rule), _payment(key))
    except LogicError:
        return value
    rule = {**rule, "conditionType": now["type"], "ruleMode": now["mode"],
            "conditions": [{**c, "operator": asks["operator"], "value": asks["value"], "position": n} for n, (c, asks) in enumerate(zip(rule["conditions"], now["conditions"]), 1)]}
    if now["type"] == "CUSTOM":
        rule["customLogic"] = now["custom"]
    return json.dumps(rule) if isinstance(value, str) else rule


def stored_problem(value) -> str | None:
    rule = held(value)
    if not rule:
        return None
    strange = next((c["operator"] for c in rule["conditions"] if c["operator"] not in (*PACKAGE, "EXCLUDES")), None)
    return f"the operator {strange!r} is not one Flow Tool Kit has" if strange else problem({**rule, "custom": _opened(value).get("customLogic")})


def _same(one, other, payment: bool) -> bool:
    """Whether two stored rules ask the same."""
    def said(value):
        rule = asked(written(held(value), payment))
        return rule["mode"], rule["type"] if len(rule["conditions"]) > 1 else "AND", rule.get("custom"), [(c["field"], c["operator"], str(c["value"] or "")) for c in rule["conditions"]]
    try:
        return bool(held(one) and held(other)) and said(one) == said(other)
    except LogicError:
        return False


def mends(live, new, key: str | None = None) -> bool:
    """Whether `new` is the very rule the org holds in `live`, there in a way the package does not read (every release up to 2.2.118 wrote it so)."""
    return broken(live, key) and not broken(new, key) and _same(live, new, _payment(key))


def put_right(live: list, new: list) -> list:
    """The rules of a component's JSON (conditionalLogic__r), each that the package does not read put right where the design (new) asks the same."""
    return [stored(r) if any(mends(r, n) for n in new) else r for r in live]


WRONG = {"Conditional_Logic__c": "it shows to the wrong people", "Payment_Conditions__c": "the payment is asked of the wrong people"}
RIGHTS = "now and this puts it right"


def mended(key: str = "Conditional_Logic__c") -> str:
    """The line of a change's question on such a rule, short enough to be said whole (onequestion.shorter). key: the field it is in."""
    return f"{WRONG[key]} {RIGHTS}"


def only_mended(line: str) -> bool:
    """Whether a line of the question says such a rule and nothing else: what the person asked stands before it."""
    return line.rstrip(".").endswith(RIGHTS) and "; " not in line


def is_right(line: str) -> str:
    """The same line once it is done."""
    return line.replace(f"wrong people {RIGHTS}", "right people now")
