"""A source's field format check, read into the one shape the IR carries: ``fields[].format``.

    {"pattern": "<a pattern Flow Tool Kit applies as written>", "message": "<the words shown when it fails>" or None,
     "source": "<the source's own text: the regular expression or the Acrobat call>"}

Flow Tool Kit's Field Format (``validationFormat__c``) is matched whole, ``^(?:pattern)$``, with the browser's ``v`` flag,
and a pattern that flag will not compile is skipped on the live form. So a source's regular expression is rewritten here
once, to the same match in ``v`` syntax: inside a character class ``( ) [ ] { } / |`` and the doubled punctuators are
escaped, and a ``-`` that is no range; outside one, an escape ``u`` mode refuses (``\\-``, ``\\:``) becomes the
character and a lone ``{`` ``}`` ``]`` is escaped. The source's text stays in ``source``.

Read here: a FormAssembly ``validate-custom /regex/`` class, and a fillable PDF's AFSpecial_Format and
AFSpecial_Keystroke (0 ZIP code, 1 ZIP+4, 3 Social Security number; 2, a phone number, is the phone control's own mask)
and AFSpecial_KeystrokeEx masks (9 a digit, A a letter, O a letter or digit, X any character, ``||`` between
alternatives). A case-insensitive regular expression is not read: the package's patterns have no flags.

Python 3 standard library only.
"""
from __future__ import annotations

import re

SYNTAX = set("^$\\.*+?()[]{}|/")  # what u mode lets an escape stand for outside a class
CLASS_ESCAPE = set("()[]{}/|-&!#%,:;<=>@`~$.*+?^")  # each may be escaped inside a v class, and these must be

SPECIAL = {"0": (r"\d{5}", "Enter a 5-digit ZIP code."),
           "1": (r"\d{5}-?\d{4}", "Enter a ZIP+4 code, such as 12345-6789."),
           "3": (r"\d{3}-?\d{2}-?\d{4}", "Enter a Social Security number as ###-##-####.")}
MASK = {"9": r"\d", "A": r"\p{L}", "O": r"[\p{L}\d]", "X": "."}


def _atoms(text: str, i: int) -> tuple[list[str], int]:
    """The atoms of a character class starting just after its ``[``, and the index after its ``]``."""
    atoms = []
    while i < len(text) and text[i] != "]":
        if text[i] == "\\" and i + 1 < len(text):
            atoms.append(text[i:i + 2])
            i += 2
        else:
            atoms.append(text[i])
            i += 1
    return atoms, i + 1


def _class(atoms: list[str]) -> str:
    out, negate = [], bool(atoms) and atoms[0] == "^"
    body = atoms[1:] if negate else atoms
    for n, atom in enumerate(body):
        if len(atom) == 2:  # an escape: \- \. \d stay; one v refuses is the plain character, escaped when it must be
            c = atom[1]
            out.append(atom if c.isalnum() or c in CLASS_ESCAPE or c == "\\" else c)
        elif atom == "-" and 0 < n < len(body) - 1 and body[n - 1] != "-" and body[n + 1] != "-":
            out.append("-")  # a range between two characters
        elif atom in CLASS_ESCAPE:
            out.append("\\" + atom)
        else:
            out.append(atom)
    return "[" + ("^" if negate else "") + "".join(out) + "]"


def v_safe(pattern: str) -> str:
    """The same match, written so the browser's ``v`` flag compiles it."""
    out, i = [], 0
    while i < len(pattern):
        c = pattern[i]
        if c == "\\" and i + 1 < len(pattern):
            nxt = pattern[i + 1]
            out.append(pattern[i:i + 2] if nxt.isalnum() or nxt in SYNTAX else nxt)
            i += 2
        elif c == "[":
            atoms, i = _atoms(pattern, i + 1)
            out.append(_class(atoms))
        elif c == "{" and re.match(r"\{\d+(,\d*)?\}", pattern[i:]):
            quantifier = re.match(r"\{\d+(,\d*)?\}", pattern[i:]).group(0)
            out.append(quantifier)
            i += len(quantifier)
        elif c in "{}]":  # lone, which u mode refuses
            out.append("\\" + c)
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def from_regex(text: str, message: str | None = None) -> dict | None:
    """A ``/pattern/flags`` or bare regular expression as the IR's format; None for a blank one or a case-insensitive one."""
    raw = (text or "").strip()
    found = re.fullmatch(r"/(.*)/([a-z]*)", raw, re.S)
    body, flags = (found.group(1), found.group(2)) if found else (raw, "")
    if not body or "i" in flags:
        return None
    return {"pattern": v_safe(body), "message": message, "source": raw}


def from_special(kind: str, source: str) -> dict | None:
    """AFSpecial_Format or AFSpecial_Keystroke's argument as the IR's format; None for a phone number or one not known."""
    if kind not in SPECIAL:
        return None
    pattern, message = SPECIAL[kind]
    return {"pattern": pattern, "message": message, "source": source}


def from_mask(mask: str, source: str) -> dict | None:
    """An AFSpecial_KeystrokeEx mask as the IR's format, its message the mask shown with # for each digit."""
    choices = [m for m in (mask or "").split("||") if m]
    if not choices:
        return None
    parts = ["".join(MASK.get(c) or v_safe(re.escape(c)) for c in m) for m in choices]
    pattern = parts[0] if len(parts) == 1 else "(?:" + "|".join(parts) + ")"
    shown = " or ".join(m.replace("9", "#") for m in choices)
    return {"pattern": pattern, "message": f"Use the format {shown}.", "source": source}
