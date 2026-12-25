"""What the design suggested adding, and nobody took (issues 126, 542, 779 and 793).

Nothing that was suggested is ever built without a yes to it. A build that stopped there and told the chat to ask had the chat write "declined" by itself, twice, which nobody had said. So there is
nothing to answer before a build: what has no answer is not built, the build's question names it in one line, and it stays offered in the design. An answer is recorded by form-design's draw_plan.py
alone, with the person's words (suggestions.answered). Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import sys

import siblings
from sforg import BuildError

SUGGESTED = {"signature": "the built-in signature", "certify": "one I certify statement", "county": "County in its own section"}
NO_ANSWER = ("", "proposed", "suggested", "open")  # nobody was asked, or nobody answered


def _design():
    """form-design's own reading of which questions a suggestion adds: one copy."""
    folder = siblings.find(str(pathlib.Path(__file__).resolve().parents[1]), "form-design", subdir="scripts", markers=["formdesign/suggestions.py"])
    if folder not in sys.path:
        sys.path.append(folder)
    from formdesign import suggestions
    return suggestions


def _found(folder: pathlib.Path | None) -> list[str]:
    """The kinds the reader of the source suggested (ir.json), which a plan nobody drew again may lack."""
    try:
        held = json.loads((folder / "ir.json").read_text(encoding="utf-8")) if folder else None
    except (OSError, ValueError):
        return []
    rows = held.get("findings") if isinstance(held, dict) else None
    return [f["kind"] for f in rows or [] if isinstance(f, dict) and f.get("source") == "suggestion" and f.get("kind")]


def _open(plan: dict) -> list[dict]:
    """The ones with no answer, each once. Any other word may be an answer, "accepted" say, and which one is not guessed: it stops."""
    rows = {(s["kind"], str(s.get("title") or s.get("section")) if s["kind"] == "section" else ""): s for s in plan.get("suggestions") or [] if isinstance(s, dict) and s.get("kind")}
    rows = [(s, str(s.get("status") or "").strip()) for s in rows.values()]
    if strange := [f"{_name(s)} has the status \"{status}\"" for s, status in rows if status.lower() not in ("approved", "declined", *NO_ANSWER)]:
        raise BuildError(f"In the plan's suggestions, {'; '.join(strange)}. That is neither approved nor declined, so nothing was written. Put it back to proposed, or, when the person answered, record "
                         "approved or declined with form-design's draw_plan.py --edits and --their-words, then run this again.")
    return [s for s, status in rows if status.lower() in NO_ANSWER]


def _name(s: dict) -> str:
    return str(s.get("title") or s.get("section")) if s["kind"] == "section" else SUGGESTED.get(s["kind"], str(s["kind"]))


def take_out(plan: dict, folder: pathlib.Path | None = None) -> bool:
    """Before a new form is built: what the reader suggested is offered in the plan, and a question that only an unanswered suggestion put on a page is off it. Whether the plan changed."""
    held = {s.get("kind") for s in plan.get("suggestions") or [] if isinstance(s, dict)}
    new = [{"kind": k, "status": "proposed"} for k in dict.fromkeys(_found(folder)) if k not in held]
    if new:
        plan["suggestions"] = [*(plan.get("suggestions") or []), *new]
    if not _open(plan):
        return bool(new)
    off = _design().unanswered(plan)
    for page in plan.get("pages") or [] if off else []:
        for section in list(page.get("sections") or []):
            left = [f for f in section.get("fields") or [] if id(f) not in off]
            if len(left) < len(section.get("fields") or []):
                section["fields"] = left
                if not left:
                    page["sections"].remove(section)
    if off:
        plan["pages"] = [p for p in plan["pages"] if p.get("sections")]
    return bool(new or off)


def not_built(plan: dict) -> list[str]:
    """The names of what was suggested, has no answer and is on no page. A section the pages have is named by the question itself, and so is what the source asks."""
    waiting = _open(plan)
    if not waiting:
        return []
    design = _design()
    drawn = design._titles(plan)
    return [_name(s) for s in waiting if not (str(s.get("title") or "").strip().lower() in drawn if s["kind"] == "section" else s["kind"] in design.KINDS and design._there(plan, s["kind"]))]


def said(plan: dict) -> list[str]:
    """The question's own line of them. Nothing is recorded: they stay offered."""
    names = not_built(plan)
    if not names:
        return []
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return [f"Not included: {listed}. " + ("It was suggested and nobody asked for it." if len(names) == 1 else "They were suggested and nobody asked for them.")]
