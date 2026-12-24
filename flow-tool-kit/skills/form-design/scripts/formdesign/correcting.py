"""The correcting loop's own state: what each round of the source check found, when to go on and when to stop
(issue 452; issue 423, Q30).

The first canvas is fast: every difference a script can decide is corrected before it is drawn (original.enforce). What
is left is corrected in the same turn: the draw that ends a form prints its DIFFERENCE lines, the turn corrects them
through the plan's own edit route (draw_plan.py --edits, which redraws only the boards that changed) and that draw
checks again. `step` is run by each of those draws. It counts the rounds and says one of:

    clean     nothing is left: the reply says what was corrected
    correct   differences are left and the last round fixed something (or this is the first): correct them now
    stop      a round fixed nothing (a true loop), or the safety ceiling of original.ROUNDS was reached: stop
              correcting, and ask the person about what is left, in the reply's one question

There is no cap below the ceiling: a form that needs four rounds gets four. The state is one small file beside the plan
(source-check.json), which is also the machine-readable result of the last check: its findings with each one's fix as
--edits where a script can decide it, the known changes recognised, what was corrected, the rounds used and the times
of the first and the finished canvas, for the run report.

Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import time

from . import original, sourcecheck

NAME = "source-check.json"
CLEAN, CORRECT, STOP = "clean", "correct", "stop"


def load(base: pathlib.Path) -> dict:
    try:
        state = json.loads((base / NAME).read_text())
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def mark_first_canvas(base: pathlib.Path, now: float | None = None) -> None:
    """The first time anything of this form is drawn for the person (the shell, or the first sections)."""
    state = load(base)
    if not state.get("first_canvas_at"):
        state["first_canvas_at"] = round(now if now is not None else time.time(), 1)
        _write(base, state)


def step(base: pathlib.Path, plan: dict, findings: list, known: dict, now: float | None = None, pictures: bool = False) -> dict:
    """Record one round of the check and return the state, with its verdict. A round is one draw that ended a form and
    was checked; a draw that finds the same differences as the round before it fixed nothing. One that only brings
    the pictures in (`pictures`) corrected nothing on purpose, so it is no round (issue 726)."""
    now = now if now is not None else time.time()
    state = load(base)
    left = sorted(f.key for f in findings if f.severity == sourcecheck.ERROR)
    history = [list(x) for x in state.get("history") or []]
    if (pictures or state.get("verdict") in (CLEAN, STOP)) and history and history[-1] == left:
        pass  # the same finished form drawn again (a restyle, a publish that was cut): not another round
    else:
        history.append(left)
    rounds = len(history)
    if not left:
        verdict = CLEAN
    elif rounds >= 2 and history[-2] == left:
        verdict, why = STOP, "the last round of corrections fixed nothing"
    elif rounds >= original.ROUNDS:
        verdict, why = STOP, f"{original.ROUNDS} rounds of corrections is the ceiling"
    else:
        verdict = CORRECT
    state.update({
        "verdict": verdict, "rounds": rounds, "history": history, "left": left,
        "findings": [{"severity": f.severity, "code": f.code, "about": f.about, "text": f.text, "fix": f.fix, "edits": list(f.edits)}
                     for f in findings],
        "known": known, "corrected": list(plan.get("corrected") or []),
    })
    state.pop("why", None)
    if verdict == STOP:
        state["why"] = why
    state.setdefault("first_canvas_at", round(now, 1))
    if verdict in (CLEAN, STOP):
        state["finished_at"] = round(now, 1)
    else:
        state.pop("finished_at", None)
    _write(base, state)
    return state


def lines(state: dict, indent: str = "") -> list[str]:
    """What the run prints for the turn: what to do next, and the run report's line when the form is finished."""
    verdict, rounds, left = state.get("verdict"), state.get("rounds") or 0, len(state.get("left") or [])
    out = []
    fixed = [c.get("what") for c in state.get("corrected") or [] if c.get("what")]
    if fixed:
        out.append(f"{indent}corrected to match your original before this draw ({len(fixed)}). Say each in the reply in plain words, "
                   "under \"Corrected to match your original\": " + " | ".join(fixed))
    if verdict == CORRECT:
        out.append(f"{indent}Round {rounds}: {left} difference(s) left. Correct them now, in this same turn, before any reply: one "
                   "--edits command with every fix (references/correcting.md), which redraws only the boards that changed and "
                   "checks again. Go on until this line says clean or stop; there is no round to save.")
    elif verdict == STOP:
        out.append(f"{indent}Stop correcting: {state.get('why')}. The {left} difference(s) left are the person's to decide: say each "
                   "in plain words and ask about them in the reply's one question.")
    if verdict in (CLEAN, STOP):
        took = state.get("finished_at", 0) - state.get("first_canvas_at", 0)
        out.append(f"{indent}run report: first canvas drawn, the finished canvas {max(0, round(took))} s after it; "
                   f"{rounds} round(s) of the check; {len(fixed)} corrected; {left} left for the person.")
    return out


def _write(base: pathlib.Path, state: dict) -> None:
    try:
        (base / NAME).write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")
    except OSError:
        pass  # a folder that cannot be written never stops a draw
