"""What a run prints "for the reply" above it, as lines of the reply itself (issue 798, item 2).

The reply check held only the lines between THE REPLY and its end, and a draw printed more for the person outside them: what the canvas cannot show, what was corrected, the
differences left, the known changes, an edit left out, a spec line read another way, the assumptions, a picture refused. One of them was left out of a reply, and the reply was READY.
Each is a statement of its own here, so it is in the reply, in the check, and in a change's reply only while it is new. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re

from . import askedfor, asboard, closing, correcting, edits, planrules, sourcecheck, suggestions

LEFT = "left-out.json"
MARK = re.compile(r"[:,]?\s*(?:name it with your assumptions|say (?:so|what changed) with the draft)\b.*$", re.I)
AT_LINE = re.compile(r"^line [\d, and]+: ")


def _sentence(text: str) -> str:
    text = str(text).strip().rstrip(" .;,")
    return f"{text[:1].upper()}{text[1:]}."


def _fixed(plan: dict) -> list[str]:
    return list(dict.fromkeys(_sentence(c["what"]) for c in plan.get("corrected") or [] if isinstance(c, dict) and c.get("what")))


def corrected(plan: dict) -> list[str]:
    """Each as the check found it, so the words say what it was, not what it is now."""
    found = _fixed(plan)
    if len(found) > closing.FEW:
        return [f"{len(found)} differences from your original were corrected before this canvas was drawn: {closing.LISTED} each, as it was."]
    return [f"Corrected to match your original before this canvas was drawn. It was: {x}" for x in found]


def _compared(plan: dict, ir: dict | None) -> tuple:
    """(what differs, the known changes), None and None when nothing could be compared."""
    if not planrules.has_source_form(plan) or not ir:
        return None, None
    try:
        return sourcecheck.compare(plan, ir)
    except Exception:  # as sourcecheck.said: a read the check cannot follow never stops a draw, and claims nothing
        return None, None


def compared(plan: dict, ir: dict | None, state: dict | None) -> list[str]:
    """The differences left when the correcting stops, or that nothing was compared."""
    if not planrules.has_source_form(plan):
        return []
    findings, _ = _compared(plan, ir)
    if findings is None:
        return ["I could not compare this form with your original, so I do not say that it matches."]
    left = [f"Different from your original: {f.text.strip().rstrip('.')}." for f in findings if f.severity == sourcecheck.ERROR]
    return left if (state or {}).get("verdict") != correcting.CORRECT else []


def known(plan: dict, ir: dict | None) -> list[str]:
    """What an online form asks its own way, counted when there are many: the board lists each (`listed`)."""
    found = sourcecheck.recognised(_compared(plan, ir)[1] or {}, ir)
    office = [x for x in found if x.startswith("The office-use box")]  # a part left out is named, never counted (issue 474)
    found = [x for x in found if x not in office]
    return office + found if len(found) <= closing.FEW else office + [f"{len(found)} parts of your original are asked the way Flow Tool Kit asks them: {closing.LISTED} each."]


def listed(plan: dict, ir: dict | None) -> list[tuple[str, list[str]]]:
    """For the notes board, what the lines above only count."""
    if closing.in_org(plan):
        return []
    rows = (("Corrected to match your original, each as it was", _fixed(plan)), ("Asked the way Flow Tool Kit asks it", sourcecheck.recognised(_compared(plan, ir)[1] or {}, ir)))
    return [(heading, found) for heading, found in rows if len(found) > closing.FEW]


def spec_lines(plan: dict) -> list[str]:
    """A line of the spec that was read another way, or a setting nobody gave, each marked for the person by the run that wrote it."""
    said = [str(x) for x in (plan.get("spec") or {}).get("repaired") or []]
    return [_sentence(MARK.sub("", AT_LINE.sub("", x))) for x in said if MARK.search(x)]


def assumed(plan: dict) -> list[str]:
    """In the notes board's words, but for the request in them: a statement of the reply asks nothing (closing.py)."""
    return [_sentence(re.sub(r", unless you tell me (?:one|the address) is optional", "; what you want optional becomes optional when you name it", x))
            for x in (planrules.signature_assumption(plan), planrules.address_assumption(plan)) if x]


def not_drawable(plan: dict) -> list[str]:
    odd = [s for s in plan.get("suggestions") or [] if suggestions.unknown(s)]
    names = [str(s.get("title") or s.get("name") or s.get("kind") or "one") if isinstance(s, dict) else str(s) for s in odd]
    return [f"A suggestion noted for this form, “{name}”, is not one the canvas can show, so it is not on it." for name in names]


def canvas(project: pathlib.Path, kept: list) -> list[str]:
    return [f"{asboard.said(row)}. {row['waits'].rstrip('.')}." if row.get("waits") else f"Set in the design, though the canvas has no way to show it: {asboard.said(row)}."
            for row in asboard.not_shown(project, kept)]


def pictures(refused: list) -> list[str]:
    return [f"A picture is left out: {_sentence(line)}" for line in refused]


def _named(plan: dict, edit: dict) -> str:
    """The part an edit names, as the person knows it, and what of it: never the value the edit holds."""
    try:
        trail = edits.locate(plan, edit)[1]
    except edits.EditError:
        return "one part of the form"
    part = next((askedfor._name(what, p) for holder, _ in reversed(trail) for what, _, p in askedfor.parts(plan) if p is holder), "")
    key = trail[-1][1]
    what = asboard.NAMES.get(key, "") if "set" in edit else ""
    return (f"“{part}”" + (f", {what}" if what else "")) if part else "one part of the form"


def hold(folder: pathlib.Path, plan: dict, works: list, without: list) -> None:
    """The edits a refused run left out of the list it wrote, by name, for the draw that is made from that list."""
    (folder / LEFT).write_text(json.dumps({"works": works, "names": list(dict.fromkeys(_named(plan, e) for e in without))}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def take(folder: pathlib.Path, plan: dict, given: list) -> None:
    """On the plan when these edits are that very list; a list that corrects what was left out, or any later change, leaves nothing to say."""
    plan.pop("left_out", None)
    try:
        held = json.loads((folder / LEFT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if held.get("works") == given and held.get("names"):
        plan["left_out"] = held["names"]


def left_out(plan: dict) -> list[str]:
    return [f"One change is not made, because a check of the design refuses it: {name}." for name in plan.get("left_out") or []]


def lines(plan: dict, ir: dict | None, state: dict | None) -> list[str]:
    """What was not done, or read another way."""
    return [*left_out(plan), *compared(plan, ir, state), *spec_lines(plan), *not_drawable(plan)]


def last(plan: dict, ir: dict | None) -> list[str]:
    """What is as it should be and still said: after what the person decides on."""
    return [*corrected(plan), *known(plan, ir), *assumed(plan)] if not closing.in_org(plan) else []
