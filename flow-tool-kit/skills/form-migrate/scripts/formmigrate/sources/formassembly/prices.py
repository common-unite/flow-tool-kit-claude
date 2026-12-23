"""The parts of a page that hold a choice's price, and what each one holds (issues 656 and 705).

A FormAssembly page can hold a price three times: the choice's printed words ("Yellow ($15.00)"), the number the choice carries for the
form's calculations (its ``calcval-`` class), and a script of the page that writes an amount into a field when the choice is made. A number a
choice carries is no amount charged by itself: it is one only where a calculation reads it. So each part is said as what it is, and the
organization is asked only when they leave the price open. Scripts are read as text, never run. Python 3 standard library only.
"""
from __future__ import annotations

import re

_PRICE = re.compile(r"\$\s*(\d[\d,]*(?:\.\d+)?)")
_COMMENT = re.compile(r"/\*.*?\*/|(?<![:\"'\\])//[^\n]*", re.S)
_NUMBER = re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(\d+(?:\.\d+)?)\s*(?=[;,\n])")
_ELEMENT = r"""(?:document\.getElementById\(\s*['"]([\w-]+)['"]\s*\)|document\.querySelector\(\s*['"]\#([\w-]+)['"]\s*\)|\$\(\s*['"]\#([\w-]+)['"]\s*\)(?:\[0\])?)"""
_NAMED = re.compile(r"\b(?:const|let|var)?\s*([A-Za-z_$][\w$]*)\s*=\s*" + _ELEMENT + r"\s*(?=[;,\n])", re.X)
_WRITE = re.compile(r"(?:" + _ELEMENT + r"|\b([A-Za-z_$][\w$]*))\s*(?:\.value\s*([-+*/%]?)=(?!=)\s*|\.val\(\s*)([^;\n]+)", re.X)
_CLEARED = re.compile(r"""^(['"])\s*\1\s*\)?$""")
_CHOSEN = re.compile(r"(?:" + _ELEMENT + r"|\b([A-Za-z_$][\w$]*))\s*\.checked\s*=(?!=)\s*true\b", re.X)
_WHEN = re.compile(r"\bif\s*\(\s*(?:" + _ELEMENT + r"|([A-Za-z_$][\w$]*))\.checked(?:\s*={2,3}\s*true)?\s*\)\s*\{?\s*$", re.X)
_AMOUNT = re.compile(r"""^\(?\s*(?:['"]\$?(\d+(?:\.\d+)?)['"]|(\d+(?:\.\d+)?)|([A-Za-z_$][\w$]*))\s*\)?\s*(?:\.(?:toFixed|toString)\(\s*\d*\s*\))?\s*\)?$""")


def money(amount: float) -> str:
    return f"${amount:,.2f}"


def _block(body: str, at: int) -> tuple[str, str]:
    """The innermost { } around a place in a script, what happens together with it, and the script before it, where its if stands."""
    depth, start = 0, 0
    for i in range(at - 1, -1, -1):
        depth += {"}": 1, "{": -1}.get(body[i], 0)
        if depth < 0:
            start = i + 1
            break
    depth = 0
    for i in range(at, len(body)):
        depth += {"{": 1, "}": -1}.get(body[i], 0)
        if depth < 0:
            return body[start:i], body[:start]
    return body[start:], body[:start]


def script_writes(scripts) -> list[dict]:
    """Every amount a script of the page writes into a field: ``[{"field", "amount", "choice"}]``. ``choice`` is the one choice the
    script makes or checks in the same step ("yellow.checked = true; fee.value = 15", "if (yellow.checked) fee.value = 15"), None when it makes none or more than one. ``amount`` is None
    where the script works it out, or takes it from a name it sets twice: what the field then holds is not known. Emptying a field is no amount."""
    out = []
    for script in scripts or []:
        body = _COMMENT.sub("", str(script.get("body") if isinstance(script, dict) else script or ""))
        elements = {m[1]: m[2] or m[3] or m[4] for m in _NAMED.finditer(body)}
        numbers = {m[1]: float(m[2]) for m in _NUMBER.finditer(body) if len(re.findall(rf"\b{re.escape(m[1])}\s*[-+*/]?=(?!=)", body)) == 1}
        for m in _WRITE.finditer(body):
            field = m[1] or m[2] or m[3] or elements.get(m[4])
            value = None if m[5] else _AMOUNT.match(m[6].strip())
            if not field or _CLEARED.match(m[6].strip()):
                continue
            amount = None if not value else numbers.get(value[3]) if value[3] else float(value[1] or value[2])
            around, before = _block(body, m.start())
            made = list(_CHOSEN.finditer(around)) or [c for c in (_WHEN.search(body[:m.start()]) or _WHEN.search(before),) if c]
            chosen = {c[1] or c[2] or c[3] or elements.get(c[4]) for c in made}
            out.append({"field": field, "amount": amount, "choice": chosen.pop() if len(chosen) == 1 else None})
    return out


def _said(printed: float, carried: float, readers: list[str], written: dict[str, list[float]], worked_out: list[str]) -> str:
    """What each part holds, a sentence a part, none of them called the amount charged."""
    parts = [f"the words show {money(printed)}",
             f"the choice carries {carried:.2f} for the form's calculations, "
             + (f"which {' and '.join(repr(r) for r in readers)} read{'s' if len(readers) == 1 else ''}" if readers else "which no calculation on the page reads")]
    parts += [f"the page's own script writes {' or '.join(money(a) for a in amounts)} into {field!r} with that choice" for field, amounts in written.items()]
    parts += [f"the script also works out an amount for {field!r}, which can take its place" for field in worked_out]
    return "; ".join(parts)


def compare(fields: list[dict], scripts=()) -> tuple[list[dict], list[dict]]:
    """(to ask, settled) for each choice whose printed price is not the number it carries: ``{"source_id", "label", "choice", "printed",
    "counted", "said"}``. Settled: the page's script writes the printed price for that choice and works out no other for that field, and nothing
    on the page reads the other number. Anything else is the organization's to say, with every part named; nothing is copied in silence."""
    labels = {f["id"]: str(f.get("label") or f["id"]).strip().rstrip(":") for f in fields}
    choices = {o.get("id") for f in fields for o in f.get("options") or []}
    writes = [w for w in script_writes(scripts) if w["field"] not in choices]
    ask, settled = [], []
    for entry in fields:
        for option in entry.get("options") or []:
            shown = _PRICE.findall(str(option.get("label") or ""))
            try:
                carried = float(option["calc_value"])
                printed = float(shown[0].replace(",", "")) if len(shown) == 1 else None
            except (KeyError, ValueError):
                continue
            if printed is None or printed == carried:
                continue
            variable = option.get("calc_name") or entry.get("variable")
            readers = [labels[f["id"]] for f in fields if variable and re.search(rf"\b{re.escape(variable)}\b", str(f.get("calculation") or ""))]
            written: dict = {}
            for w in writes:
                if w["amount"] is not None and w["choice"] == option.get("id") and w["amount"] not in written.setdefault(labels.get(w["field"], w["field"]), []):
                    written[labels.get(w["field"], w["field"])].append(w["amount"])
            worked_out = [x for x in written if any(w["amount"] is None and labels.get(w["field"], w["field"]) == x and w["choice"] in (option.get("id"), None) for w in writes)]
            found = {"source_id": entry["id"], "label": entry["label"], "choice": option["label"], "printed": money(printed),
                     "counted": money(carried), "said": _said(printed, carried, readers, written, worked_out)}
            sure = not readers and written and not worked_out and all(amounts == [printed] for amounts in written.values())
            (settled if sure else ask).append(found)
    return ask, settled
