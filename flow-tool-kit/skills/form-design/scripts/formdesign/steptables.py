"""A table of limits in a source page's own script, and a limit in it that goes the wrong way (issue 712).

A membership form's script held one row of limits for each household size and picked a card by them. One card's top limit went down where
every other limit goes up, and the reply said it was another card's: worked out by eye. Here the script itself says whose limit each
column is: the column the script compares with is named by the words that branch writes ("Yellow Card ($15.00)").

    lines(ir)  # ["In your original's own table, Yellow Card's top limit goes down from 110,500 (Household size 7) to 108,900 (Household size 8) ..."]

Only a table whose columns the script itself names is spoken of; nothing is guessed. Python 3 standard library only.
"""
from __future__ import annotations

import re

TABLE = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*\{((?:\s*['\"]?\d+['\"]?\s*:\s*\[[\d.,\s]+\]\s*,?)+)\s*\}")
ROW = re.compile(r"['\"]?(\d+)['\"]?\s*:\s*\[([\d.,\s]+)\]")
TEXT = re.compile(r"'([^'\n]*)'|\"([^\"\n]*)\"")


def _number(value: float) -> str:
    return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}"


def _columns(body: str, table: str) -> tuple[dict, str]:
    """({column: whose top limit it is}, the variable that picks the row), read from `x = table[row]` and each `<= x[n]` branch."""
    pick = re.search(rf"\b(\w+)\s*=\s*{re.escape(table)}\s*\[\s*(\w+)\s*\]", body)
    if not pick:
        return {}, ""
    names: dict = {}
    for m in re.finditer(rf"\bif\s*\(([^{{}}]*<=\s*{re.escape(pick[1])}\s*\[\s*(\d+)\s*\][^{{}}]*)\)\s*\{{([^{{}}]*)\}}", body):
        said = [a or b for a, b in TEXT.findall(m[3])]
        said = [s for s in said if re.search(r"[A-Za-z]{3}", s) and not re.fullmatch(r"tfa_\d+", s)]
        if said:
            whole = re.sub(r"\s*\([^()]*\$[^()]*\)\s*$", "", max(said, key=len)).strip()
            names[int(m[2])] = None if int(m[2]) in names and names[int(m[2])] != whole else whole
    return {k: v for k, v in names.items() if v}, pick[2]


def _row_words(body: str, row: str, labels: dict) -> str:
    """What the rows count: the question whose answer picks one, else the script's own word for it."""
    source = re.search(rf"\b{re.escape(row)}\s*=\s*[^;]*?\b(\w+)\s*\.\s*value", body)
    held = re.search(rf"\b{re.escape(source[1])}\s*=\s*document\.getElementById\(\s*['\"]([^'\"]+)['\"]", body) if source else None
    return str(labels.get(held[1]) or "").strip(" :*?") if held and labels.get(held[1]) else row


def lines(ir: dict | None) -> list[tuple[str, str]]:
    """(each slip in a table of the original's own, the same in the reply's few words)."""
    labels = {str(f.get("id")): f.get("label") for f in (ir or {}).get("fields") or []}
    out = []
    for script in (ir or {}).get("custom_scripts") or []:
        body = str((script.get("body") if isinstance(script, dict) else script) or "")
        for name, inner in TABLE.findall(body):
            rows = [(int(k), [float(v) for v in re.findall(r"\d+(?:\.\d+)?", values)]) for k, values in ROW.findall(inner)]
            columns, row = _columns(body, name)
            if len(rows) < 4:
                continue
            words = _row_words(body, row, labels)
            for n, whose in sorted(columns.items()):
                held = [(k, v[n]) for k, v in sorted(rows) if len(v) > n]
                down = [(a, b) for a, b in zip(held, held[1:]) if b[1] < a[1]]
                if len(down) == 1 and len(held) >= 4:  # one step the wrong way in a list that otherwise rises: a slip worth asking about
                    (at, was), (then, now) = down[0]
                    out.append((f"In your original's own table, {whose}'s top limit goes down from {_number(was)} ({words}: {at}) to {_number(now)} ({words}: {then}), "
                               "where it goes up everywhere else. It is kept as your original has it: check that it is right.",
                                f"Check your original's own table: {whose}'s limit goes down once, where it goes up everywhere else."))
    return out
