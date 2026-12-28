"""What a run prints "for the reply" above it, as lines of the reply itself (issue 798, item 2).

The reply check held only the lines between THE REPLY and its end, and a draw printed more for the person outside them: what the canvas cannot show, what was corrected, the
differences left, the known changes, an edit left out, a spec line read another way, the assumptions, a picture refused. One of them was left out of a reply, and the reply was READY.
Each is a statement of its own here, so it is in the reply, in the check, and in a change's reply only while it is new. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re

from . import askedfor, asboard, closing, edits, planrules, sourcecheck, suggestions
import reusedcomponent  # noqa: E402  names in one phrase
from .closing import FOR_REPLY, Line

LEFT = "left-out.json"
MARK = re.compile(r"[:,]?\s*(?:name it with your assumptions|say (?:so|what changed) with the draft)\b.*$", re.I)
AT_LINE = re.compile(r"^line [\d, and]+: ")


def _sentence(text: str) -> str:
    text = str(text).strip().rstrip(" .;,")
    return f"{text[:1].upper()}{text[1:]}."


def _fixed(plan: dict) -> list[str]:
    return list(dict.fromkeys(_sentence(c["what"]) for c in plan.get("corrected") or [] if isinstance(c, dict) and c.get("what")))


def _few_words(text: str, most: int = 24) -> str | None:
    """A line that is short enough for the reply as it is."""
    return text if len(text.split()) <= most else None


def _compared(plan: dict, ir: dict | None) -> tuple:
    """(what differs, the known changes), None and None when nothing could be compared."""
    if not planrules.has_source_form(plan) or not ir:
        return None, None
    try:
        return sourcecheck.compare(plan, ir)
    except Exception:  # as sourcecheck.said: a read the check cannot follow never stops a draw, and claims nothing
        return None, None


def compared(plan: dict, ir: dict | None) -> list[Line]:
    """The differences left when the correcting stops, or that nothing was compared."""
    if not planrules.has_source_form(plan):
        return []
    findings, _ = _compared(plan, ir)
    if findings is None:
        return [Line(FOR_REPLY, "I could not compare this form with your original, so I do not say that it matches.", "I could not compare this form with your original, so please check it against yours.", closing.LOST)]
    left = [f"Different from your original: {f.text.strip().rstrip('.')}." for f in findings if f.severity == sourcecheck.ERROR]
    words = ["\u201c{}\u201d is \u201c{}\u201d".format(*w) for f in findings if f.severity == sourcecheck.ERROR for w in re.findall(r"^The original prints '(.+)'; the form asks it as '(.+)'", f.text.strip())]
    many = (f"{len(left)} questions have other words than in your original: {reusedcomponent.some(words)}." if len(words) == len(left)
            else f"{len(left)} things are different from your original.")
    return [Line(FOR_REPLY, x, len(left) == 1 and _few_words(x) or (many if len(left) > 1 else "One thing is different from your original."), closing.LOST, None) for x in left]


def known(plan: dict, ir: dict | None) -> list[Line]:
    """What an online form asks its own way; a part left out is said in the reply (issue 474)."""
    return [Line(FOR_REPLY, x, *(("The office-use box is left out, because your staff fill it in after the form comes in.", closing.LOST) if x.startswith("The office-use box") else ()),
                 board="Asked the way Flow Tool Kit asks it") for x in sourcecheck.recognised(_compared(plan, ir)[1] or {}, ir)]


def spec_lines(plan: dict) -> list[Line]:
    """A line of the spec that was read another way, or a setting nobody gave, each marked for the person by the run that wrote it."""
    said = [str(x) for x in (plan.get("spec") or {}).get("repaired") or []]
    lines_ = [_sentence(MARK.sub("", AT_LINE.sub("", x))) for x in said if MARK.search(x)]
    many = f"{len(lines_)} settings are my choice, because you did not say."
    return [Line(FOR_REPLY, x, many if len(lines_) > 1 else _few_words(x) or "One setting is my choice, because you did not say.", closing.ASSUMED) for x in lines_]


def assumed(plan: dict) -> list[Line]:
    """In the notes board's words, but for the request in them: a statement of the reply asks nothing (closing.py)."""
    sign, address = planrules.signature_assumption(plan), planrules.address_assumption(plan)
    must = [*(["the signature"] if sign else []), *(["every part of the address"] if address.startswith("The address is required") else [])]
    short = f"I assumed that {' and '.join(must)} must be filled in." if must else None
    return [Line(FOR_REPLY, _sentence(re.sub(r", unless you tell me (?:one|the address) is optional", "; what you want optional becomes optional when you name it", x)), short, closing.MAY, None) for x in (sign, address) if x]


def not_drawable(plan: dict) -> list[Line]:
    odd = [s for s in plan.get("suggestions") or [] if suggestions.unknown(s)]
    names = [str(s.get("title") or s.get("name") or s.get("kind") or "one") if isinstance(s, dict) else str(s) for s in odd]
    return [Line(FOR_REPLY, x, x, closing.NOT_DONE) for x in (f"“{name}” is not something the canvas can show, so it is not on it." for name in names)]


def canvas(project: pathlib.Path, kept: list) -> list[Line]:
    """Each by its name: the board is drawn before this is known, so nothing of it can be left for the board."""
    rows = asboard.not_shown(project, kept)
    short = f"This is set, though the canvas cannot show it: {'; '.join(dict.fromkeys(asboard.said(row) for row in rows if not row.get('waits')))}."
    waits = [f"{asboard.said(row)}. {row['waits'].rstrip('.')}." for row in rows if row.get("waits")]
    return [*(Line(FOR_REPLY, x, x, closing.NOT_DONE, None) for x in waits),
            *(Line(FOR_REPLY, f"Set in the design, though the canvas has no way to show it: {asboard.said(row)}.", short, closing.NOT_DONE, None) for row in rows if not row.get("waits"))]


def pictures(refused: list) -> list[Line]:
    """By their names, as above."""
    names = [f"\u201c{line.partition(':')[0].strip()}\u201d" for line in refused]
    short = f"{'A picture is' if len(refused) == 1 else f'{len(refused)} pictures are'} left out, because the canvas could not take {'it' if len(refused) == 1 else 'them'}: {reusedcomponent.some(names)}."
    return [Line(FOR_REPLY, f"A picture is left out: {_sentence(line)}", short, closing.LOST, None) for line in refused]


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


def left_out(plan: dict) -> list[Line]:
    names = plan.get("left_out") or []
    short = f"Not changed, because the form would not work with it: {reusedcomponent.some(names)}."
    return [Line(FOR_REPLY, f"One change is not made, because a check of the design refuses it: {name}.", short, closing.NOT_DONE) for name in names]


# How a review works, beside what waits in it: a comment sent on its own draws the canvas again each time and can bring a card to allow it, and nobody but the person looks at a canvas in chat (issues 246 and 446)
REVIEW = ("I have not looked at this canvas myself, so it waits for your look. Pin a comment on each thing you want changed, and one message in the chat, such as “apply my comments”, applies them all. "
          "A comment you send to Claude from the canvas draws the canvas again by itself, and can bring a card that asks you to allow a publish.")


def lines(plan: dict, ir: dict | None) -> list[Line]:
    """What was not done, or read another way, then what is as it should be: `corrected` as the check found it, so the words say what it was."""
    out = [*left_out(plan), *compared(plan, ir), *spec_lines(plan), *not_drawable(plan)]
    return out if closing.in_org(plan) else [*out, *(Line(FOR_REPLY, x, board="Corrected to match your original, each as it was") for x in _fixed(plan)), *known(plan, ir), *assumed(plan), Line(FOR_REPLY, REVIEW, board="How to review")]
