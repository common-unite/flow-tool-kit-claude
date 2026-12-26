"""The progressive first canvas in chat: a shell first, then the sections, a few at a time, each one finished.

draw_plan.py --shell draws every board with each section as a shell: its header and frame as the plan has them and one
quiet "Building this section..." line in place of its questions. A shell is never checked, so it never fails. Each
draw_plan.py --next draws the next 2 or 3 sections in full, top to bottom. A section a check names (an error that says
`pages[p].sections[s]`) stays a shell while the later sections go on; its errors print under "Fix, then run --next again:", and it
is drawn on the --next that carries their fixes. sentstate sends only the boards that changed, so each publish is one page board
and the canvas files.

What has been drawn is kept in the canvas folder (progress.json). A plain draw draws everything and removes it.
Python 3 standard library only.
"""
from __future__ import annotations

import copy
import json
import pathlib
import re

from .closing import REPLY

BATCH = 3
FILE = "progress.json"
BUILDING = '<p style="color: #706e6b">Building this section...</p>'
PLACE = re.compile(r"pages\[(\d+)\]\.sections\[(\d+)\]")
# What a shell keeps of its section: the header and the frame, never the questions, a body of its own or its show rule (which
# names a question that may still be a shell, so it would be redrawn when that one is)
SHELL_DROPS = ("fields", "rich_text", "rich_text_collapsed", "rich_text_variant", "component_type", "repeater_design", "source_table",
               "table", "repeater", "condition")


def sections(plan: dict) -> list[tuple[int, int]]:
    return [(p, s) for p, page in enumerate(plan.get("pages") or []) for s, _ in enumerate(page.get("sections") or [])]


def failing(errors: list[str]) -> dict:
    """{(page, section): [errors]} for the errors that name one section."""
    out: dict = {}
    for e in errors:
        for m in PLACE.finditer(e):
            out.setdefault((int(m.group(1)), int(m.group(2))), []).append(e)
    return out


def passing(plan: dict, errors: list[str]) -> list[tuple[int, int]]:
    """Every section no error names: what a first draw with errors draws in full."""
    held = failing(errors)
    return [place for place in sections(plan) if place not in held]


def shell(section: dict) -> dict:
    kept = {k: v for k, v in section.items() if k not in SHELL_DROPS}
    return {**kept, "fields": [], "rich_text": BUILDING}


def view(plan: dict, drawn: list) -> dict:
    """The plan as the canvas shows it now: every section not drawn yet is its shell."""
    done = {tuple(d) for d in drawn}
    shown = copy.deepcopy(plan)
    for p, page in enumerate(shown.get("pages") or []):
        page["sections"] = [s if (p, i) in done else shell(s) for i, s in enumerate(page.get("sections") or [])]
    return shown


def _read(out: pathlib.Path) -> dict:
    try:
        data = json.loads((out / FILE).read_text())
    except (OSError, ValueError):
        return {"drawn": []}
    return data if isinstance(data, dict) else {"drawn": []}


def batch_size(waiting: int, count: int | None) -> int:
    """2 or 3 a batch: 3, unless 4 are left (two of 2, never 3 and then 1 alone). --next N asks for N."""
    if count:
        return count
    return 2 if waiting == 4 else BATCH


def advance(out: pathlib.Path, plan: dict, errors: list[str], count: int | None, start: bool) -> dict:
    """Record and return this draw's step: {"drawn", "added", "held", "left", "total"}. --shell starts again with none drawn;
    --next adds the next 2 or 3 sections that no error names."""
    state = {"drawn": []} if start else _read(out)
    drawn = [tuple(d) for d in state.get("drawn") or [] if tuple(d) in set(sections(plan))]
    held = failing(errors)
    added = []
    if not start:
        waiting = [place for place in sections(plan) if place not in drawn and place not in held]
        added = waiting[:batch_size(len(waiting), count)]
    drawn += added
    out.mkdir(parents=True, exist_ok=True)
    (out / FILE).write_text(json.dumps({"drawn": [list(d) for d in drawn]}) + "\n")
    left = [p for p in sections(plan) if p not in drawn]
    return {"drawn": drawn, "added": added, "held": {k: v for k, v in held.items() if k in left}, "left": left,
            "total": len(sections(plan)), "shell": start}


def clear(out: pathlib.Path) -> None:
    (out / FILE).unlink(missing_ok=True)


def done(step: dict) -> bool:
    return not step["shell"] and not step["left"]


# A printed command names its script in full: the page that is read may be another skill's (issue 718)
SCRIPTS = pathlib.Path(__file__).resolve().parents[1]

# The reply's last line, printed last (issue 481: the plain description's reply ended on its ask, with no canvas link at all)
LINK = "The reply's last line, as it is, after everything else it says"


def say(step: dict, plan_path: pathlib.Path, canvas_url: str | None = None, closing: list | None = None) -> list[str]:
    """The run's last lines: the errors of a section kept as a shell, then what to do next, in one of two exact phrases. With
    every section drawn, the reply's closing lines (closing.lines: its one ask, the rest as statements) come right before the
    canvas link line, so the printed order is the reply's (issue 488)."""
    lines = []
    if step["held"] and not step["shell"]:
        lines.append("Fix, then run --next again:")
        for (p, s), errors in step["held"].items():
            lines += [f"  {e}" for e in errors]
    again = f"python3 {SCRIPTS}/draw_plan.py {plan_path} --mode chat --published all --next"
    if done(step):
        # The brief run's last reply had no canvas link in its text (issue 467): the line that ends the draw says it
        lines.append(f"All sections drawn ({step['total']} of {step['total']}). Publish these calls; then the design notes and assumptions, "
                     "then the component library check, never an org query first. The reply's text ends with the canvas link, its "
                     "URL written out, in every reply that ends a draw or a redraw.")
        lines += list(closing or [])
        if REPLY not in (closing or []):  # the finished reply ends on the link itself
            lines.append(f"{LINK}: Your canvas: {canvas_url or '<the canvas URL, written out>'}")
        return lines
    names = ", ".join(f"pages[{p}].sections[{s}]" for p, s in step["held"])
    drawn = f"{len(step['drawn'])} of {step['total']} section(s) drawn"
    if names and not step["shell"]:
        drawn += f"; still a shell until fixed: {names} (put the fixes in --edits - on that --next)"
    lines.append(f"Publish these calls, then run --next, with no text between: {again} ({drawn})")
    return lines
