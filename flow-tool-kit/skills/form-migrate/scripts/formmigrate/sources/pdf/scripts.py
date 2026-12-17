"""A fillable PDF's JavaScript, read into show and hide rules, required toggles, calculations and number formats.

Acrobat keeps a form's logic in JavaScript actions on its fields (Keystroke, Format, Validate, Calculate, Mouse Up) and
in the document (document-level scripts, the open action). ``widgets.read`` collects each one as
``{"field": <full name or "">, "trigger": <name>, "js": <text>}``; :func:`read` recognises the patterns authoring tools
and people write most:

    show and hide   getField("X").display = display.hidden / display.visible (noView, noPrint), .hidden = true/false
    required        getField("X").required = true / false
    the condition   if (...) {...} else {...}, or a ternary; on the field's own value (event.value, event.target),
                    another field's value (getField("Y").value == "Yes", valueAsString, < > <= >=, "" for blank),
                    a check box (isBoxChecked(0), value "Off"); several joined by && or by || (one kind)
    calculations    AFSimple_Calculate("SUM" | "PRD" | "AVG" | "MIN" | "MAX", [...]), simplified field notation
                    (BVCALC ... EVCALC), and event.value = arithmetic over getField(...).value
    formats         AFNumber_, AFPercent_, AFDate_, AFTime_ and AFSpecial_ Format and Keystroke: the answer's type
    patterns        AFSpecial_ Format and Keystroke (ZIP, ZIP+4, Social Security number) and AFSpecial_KeystrokeEx masks:
                    the field's format check, as fieldformat writes it

Each rule is ``{"targets", "action", "when", "logic", "source"}``: ``action`` is ``show`` or ``require``, ``when`` the
conditions it holds on (each ``{"pdf", "op", "value"}``, op one of == != < > <= >= checked unchecked blank notblank) and
``logic`` AND or OR. A rule the PDF writes as hide is its show rule with the condition turned round. A script none of
this reads is returned whole in ``unread``, never dropped: the read names it and the design asks about it.

Python standard library only; nothing here runs the script.
"""
from __future__ import annotations

import re

from ... import fieldformat

_STRING = r"""(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')"""
_GET = re.compile(r"(?:(?:this|event\.target\.doc|event\.source\.doc|doc)\s*\.\s*)?getField\s*\(\s*(" + _STRING + r")\s*\)")
_ALIAS = re.compile(r"\bvar\s+([A-Za-z_$][\w$]*)\s*=\s*(F\[\"[^\"]*\"\])\s*;")
_FIELD = r'F\["(?P<{0}>[^"]*)"\]'
_VALUE = r"(?:\.(?:value|valueAsString|rawValue))"
_LITERAL = r"(?P<lit>" + _STRING + r"|-?\d+(?:\.\d+)?)"
_OP = r"(?P<op>===|!==|==|!=|<=|>=|<|>)"
_COMPARE = re.compile(r"^" + _FIELD.format("name") + _VALUE + r"\s*" + _OP + r"\s*" + _LITERAL + r"$")
_COMPARE_BACK = re.compile(r"^" + _LITERAL + r"\s*" + _OP + r"\s*" + _FIELD.format("name") + _VALUE + r"$")
_CHECKED = re.compile(r"^(?P<neg>!\s*)?" + _FIELD.format("name") + r"\.isBoxChecked\(\s*\d+\s*\)$")
_SET = re.compile(r"^" + _FIELD.format("target") + r"\.(?P<prop>display|hidden|required)\s*=\s*(?P<rhs>.+)$", re.S)
_TERNARY = re.compile(r"^(?P<cond>.+?)\s*\?\s*(?P<yes>[\w.]+)\s*:\s*(?P<no>[\w.]+)$", re.S)
_BVCALC = re.compile(r"BVCALC(?P<expr>.*?)EVCALC", re.S)
_SIMPLE = re.compile(r"AFSimple_Calculate\(\s*(" + _STRING + r")\s*,\s*(?:new\s+Array\s*\((?P<a>[^)]*)\)|\[(?P<b>[^\]]*)\])\s*\)")
_EVENT_VALUE = re.compile(r"^event\.value\s*=\s*(?P<rhs>.+)$", re.S)
_NUMERIC = re.compile(r"(?:AFMakeNumber|Number|parseFloat|parseInt)\s*\(\s*(F\[\"[^\"]*\"\]" + _VALUE + r")\s*\)")
_ARITHMETIC = re.compile(r"^[\s\d.+\-*/()]*$")
_FORMAT = re.compile(r"^(?P<kind>AFNumber|AFPercent|AFDate|AFTime|AFSpecial|AFRange)_(?:Format|Keystroke|FormatEx|KeystrokeEx|Validate)"
                     r"\s*\((?P<args>[^)]*)\)$")
SHOWN = {"display.visible": True, "display.noPrint": True, "display.hidden": False, "display.noView": False}
FLIP = {"==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">", "checked": "unchecked", "unchecked": "checked",
        "blank": "notblank", "notblank": "blank"}
OPERATIONS = {"SUM": " + ", "PRD": " * ", "AVG": " + ", "MIN": ", ", "MAX": ", "}


class Unread(ValueError):
    """The script holds something this reader does not follow; it is kept whole."""


def _unquote(text: str) -> str:
    return re.sub(r"\\(.)", r"\1", text[1:-1])


def _strip_comments(js: str) -> str:
    out, i, quote = [], 0, None
    while i < len(js):
        c = js[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < len(js):
                out.append(js[i + 1])
                i += 1
            elif c == quote:
                quote = None
        elif c in "\"'":
            quote = c
            out.append(c)
        elif js.startswith("//", i):
            while i < len(js) and js[i] not in "\r\n":
                i += 1
            continue
        elif js.startswith("/*", i):
            end = js.find("*/", i + 2)
            i = len(js) if end < 0 else end + 2
            out.append(" ")
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def canonical(js: str, own: str) -> str:
    """The script with comments gone, every field reference written F["<name>"] (aliases and event.target included)."""
    text = _strip_comments(js)
    text = _GET.sub(lambda m: 'F["' + _unquote(m.group(1)).replace('"', "'") + '"]', text)
    text = re.sub(r"\bevent\.target\b(?!\.doc)", 'F["' + own + '"]', text)
    for alias, ref in dict(_ALIAS.findall(text)).items():
        text = re.sub(r"\b" + re.escape(alias) + r"\b(?=\s*\.)", lambda _m, r=ref: r, text)
    text = _ALIAS.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def _balanced(text: str, start: int, open_: str, close: str) -> int:
    """The index just after the bracket that closes the one at ``start``."""
    depth, quote, i = 0, None, start
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c == open_:
            depth += 1
        elif c == close:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise Unread("unbalanced brackets")


def _statement_end(text: str, i: int) -> int:
    depth, quote = 0, None
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ";" and depth == 0:
            return i
        i += 1
    return len(text)


def statements(text: str) -> list:
    """``("if", cond, then, else)`` and ``("do", statement)`` items, in order."""
    items, i = [], 0
    while i < len(text):
        while i < len(text) and text[i] in " ;":
            i += 1
        if i >= len(text):
            break
        item, i = _one(text, i)
        items.append(item)
    return items


def _one(text: str, i: int):
    found = re.compile(r"if\s*\(").match(text, i)
    if not found:
        end = _statement_end(text, i)
        return ("do", text[i:end].strip()), end + 1
    open_at = found.end() - 1
    close = _balanced(text, open_at, "(", ")")
    cond = text[open_at + 1:close - 1].strip()
    then, i = _block(text, close)
    other = []
    rest = re.compile(r"\s*else\b\s*").match(text, i)
    if rest:
        i = rest.end()
        if re.compile(r"if\s*\(").match(text, i):
            item, i = _one(text, i)
            other = [item]
        else:
            other, i = _block(text, i)
    return ("if", cond, then, other), i


def _block(text: str, i: int):
    while i < len(text) and text[i] == " ":
        i += 1
    if i < len(text) and text[i] == "{":
        end = _balanced(text, i, "{", "}")
        return statements(text[i + 1:end - 1]), end
    item, end = _one(text, i)
    return [item], end


def _strip_parens(text: str) -> str:
    text = text.strip()
    while text.startswith("(") and _balanced(text, 0, "(", ")") == len(text):
        text = text[1:-1].strip()
    return text


def _split_top(text: str, joiner: str) -> list[str]:
    parts, depth, quote, start, i = [], 0, None, 0, 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif depth == 0 and text.startswith(joiner, i):
            parts.append(text[start:i])
            start = i + len(joiner)
            i += len(joiner)
            continue
        i += 1
    return parts + [text[start:]]


def condition(text: str, own: str) -> tuple[list[dict], str]:
    """``([{"pdf", "op", "value"}, ...], "AND" | "OR")`` for a condition this reader follows; raises Unread otherwise."""
    text = _strip_parens(re.sub(r"\bevent\.value\b", 'F["' + own + '"].value', text))
    ands, ors = _split_top(text, "&&"), _split_top(text, "||")
    if len(ands) > 1 and len(ors) > 1:
        raise Unread("mixed && and ||")
    parts, logic = (ands, "AND") if len(ands) > 1 else (ors, "OR")
    return [_leaf(_strip_parens(part)) for part in parts], logic


def _leaf(text: str) -> dict:
    found = _CHECKED.match(text)
    if found:
        return {"pdf": found["name"], "op": "unchecked" if found["neg"] else "checked", "value": None}
    found = _COMPARE.match(text) or _COMPARE_BACK.match(text)
    if not found:
        raise Unread(f"condition not read: {text[:60]}")
    op = found["op"].replace("===", "==").replace("!==", "!=")
    if _COMPARE_BACK.match(text) and op in ("<", ">", "<=", ">="):
        op = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}[op]
    literal = found["lit"]
    value = _unquote(literal) if literal[:1] in "\"'" else literal
    if value == "" and op in ("==", "!="):
        return {"pdf": found["name"], "op": "blank" if op == "==" else "notblank", "value": None}
    return {"pdf": found["name"], "op": op, "value": value}


def flip(when: list[dict], logic: str) -> tuple[list[dict], str]:
    """NOT (a AND b) is (NOT a) OR (NOT b)."""
    return [{**w, "op": FLIP[w["op"]]} for w in when], ("OR" if logic == "AND" else "AND")


def _state(prop: str, rhs: str) -> bool:
    """True when the assignment shows (display, hidden) or requires (required) the target."""
    rhs = rhs.strip()
    if prop == "display" and rhs in SHOWN:
        return SHOWN[rhs]
    if prop in ("hidden", "required") and rhs in ("true", "false"):
        return (rhs == "true") == (prop == "required")
    raise Unread(f"value not read: {rhs[:40]}")


def _effects(items: list, own: str, context=None) -> list[tuple]:
    """(target, action, on, context) for every assignment: on is True when it shows or requires."""
    out = []
    for item in items:
        if item[0] == "if":
            if context is not None:
                raise Unread("an if inside an if")
            when = condition(item[1], own)
            out += _effects(item[2], own, when)
            if item[3]:
                out += _effects(item[3], own, flip(*when))
            continue
        text = item[1]
        found = _SET.match(text)
        if not found:
            raise Unread(f"statement not read: {text[:60]}")
        action = "require" if found["prop"] == "required" else "show"
        ternary = _TERNARY.match(found["rhs"])
        if ternary:
            if context is not None:
                raise Unread("a ternary inside an if")
            when = condition(ternary["cond"], own)
            out.append((found["target"], action, _state(found["prop"], ternary["yes"]), when))
            out.append((found["target"], action, _state(found["prop"], ternary["no"]), flip(*when)))
        else:
            out.append((found["target"], action, _state(found["prop"], found["rhs"]), context))
    return out


def _rules(effects: list[tuple], js: str) -> list[dict]:
    """One rule per target and action: when it shows (or requires), the condition it is turned on under."""
    rules = []
    for target, action in dict.fromkeys((e[0], e[1]) for e in effects):
        mine = [e for e in effects if e[0] == target and e[1] == action and e[3] is not None]
        if not mine:
            continue  # set once, with no condition: the state the form opens in
        on = [e[3] for e in mine if e[2]]
        off = [e[3] for e in mine if not e[2]]
        when = on[0] if on else flip(*off[0])
        rules.append({"targets": [target], "action": action, "when": when[0], "logic": when[1], "source": js.strip()})
    return rules


def calculation(js: str, target: str) -> dict | None:
    """``{"pdf": target, "inputs": [names], "expression": "<names joined by operators>", "operation"}`` or None."""
    simple = _SIMPLE.search(js)
    if simple:
        operation = _unquote(simple.group(1)).upper()
        inputs = [_unquote(s) for s in re.findall(_STRING, simple["a"] or simple["b"] or "")]
        if operation not in OPERATIONS or not inputs:
            return None
        joined = OPERATIONS[operation].join(f"{{{n}}}" for n in inputs)
        expression = {"AVG": f"({joined}) / {len(inputs)}", "MIN": f"MIN({joined})", "MAX": f"MAX({joined})"}.get(operation, joined)
        return {"pdf": target, "inputs": inputs, "expression": expression, "operation": operation}
    notation = _BVCALC.search(js)
    if notation:
        expr = notation["expr"].strip()
        names = re.findall(r"(?:\\.|[A-Za-z_])(?:\\.|[\w.])*", expr)
        inputs = [re.sub(r"\\(.)", r"\1", n) for n in names]
        rest = expr
        for name in sorted(names, key=len, reverse=True):
            rest = rest.replace(name, " ")
        if not inputs or not _ARITHMETIC.match(rest):
            return None
        for raw, name in sorted(zip(names, inputs), key=lambda p: len(p[0]), reverse=True):
            expr = expr.replace(raw, f"{{{name}}}")
        return {"pdf": target, "inputs": list(dict.fromkeys(inputs)), "expression": " ".join(expr.split()), "operation": "notation"}
    text = canonical(js, target).rstrip(";").strip()
    assigned = _EVENT_VALUE.match(text)
    if not assigned or ";" in assigned["rhs"]:
        return None
    rhs = _NUMERIC.sub(r"\1", assigned["rhs"])
    inputs = re.findall(_FIELD.format("n") + _VALUE, rhs)
    expression = re.sub(_FIELD.format("n") + _VALUE, lambda m: "{" + m["n"] + "}", rhs)
    if not inputs or not _ARITHMETIC.match(re.sub(r"\{[^}]*\}", " ", expression)):
        return None
    return {"pdf": target, "inputs": list(dict.fromkeys(inputs)), "expression": " ".join(expression.split()), "operation": "arithmetic"}


def number_format(js: str) -> str | None:
    """The answer type an Acrobat format or keystroke call gives the field: integer, number, currency, date or phone;
    "" for one that sets no type (a time, a range check); None when the script is no such call."""
    calls = [c.strip() for c in _strip_comments(js).strip().rstrip(";").split(";") if c.strip()]
    if not calls:
        return None
    kinds = []
    for call in calls:
        found = _FORMAT.match(call)
        if not found:
            return None
        args = [a.strip() for a in found["args"].split(",")]
        kind = found["kind"]
        if kind == "AFNumber":
            currency = len(args) > 4 and args[4] not in ('""', "''", "")
            kinds.append("currency" if currency else "integer" if args[0] == "0" else "number")
        elif kind == "AFPercent":
            kinds.append("number")
        elif kind == "AFDate":
            kinds.append("date")
        elif kind == "AFSpecial":
            kinds.append("phone" if args[:1] == ["2"] else "")
        else:
            kinds.append("")
    return next((k for k in kinds if k), "")


def pattern(js: str) -> dict | None:
    """The format check an AFSpecial_ call sets (fieldformat's shape), or None: a phone number, a type, or no such call."""
    for call in [c.strip() for c in _strip_comments(js).strip().rstrip(";").split(";") if c.strip()]:
        found = _FORMAT.match(call)
        if not found or found["kind"] != "AFSpecial":
            continue
        arg = found["args"].split(",")[0].strip()
        if call.startswith("AFSpecial_KeystrokeEx") or call.startswith("AFSpecial_FormatEx"):
            return fieldformat.from_mask(_unquote(arg), call) if arg[:1] in "\"'" else None
        return fieldformat.from_special(arg.strip("\"'"), call)
    return None


def read(actions: list[dict]) -> dict:
    """``{"rules", "calculations", "formats", "patterns", "unread"}`` from ``widgets.read``'s actions."""
    rules, calculations, formats, patterns, unread, seen = [], [], {}, {}, [], set()
    for action in actions:
        js, own, trigger = action.get("js") or "", action.get("field") or "", action.get("trigger") or ""
        if not js.strip() or (own, trigger, js.strip()) in seen:
            continue  # a radio group's buttons each carry the group's one script
        seen.add((own, trigger, js.strip()))
        if trigger in ("Format", "Keystroke", "Validate"):
            kind = number_format(js)
            if kind is not None:
                if kind:
                    formats.setdefault(own, kind)
                found = pattern(js)
                if found:
                    patterns.setdefault(own, found)
                continue
        if trigger == "Calculate":
            found = calculation(js, own)
            if found:
                calculations.append({**found, "source": js.strip()})
                continue
        try:
            effects = _effects(statements(canonical(js, own)), own)
            if not effects:
                raise Unread("no statement")
            rules += [{**rule, "field": own, "trigger": trigger} for rule in _rules(effects, js)]
        except Unread:
            unread.append(action)
    return {"rules": rules, "calculations": calculations, "formats": formats, "patterns": patterns, "unread": unread}
