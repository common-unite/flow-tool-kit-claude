#!/usr/bin/env python3
"""Say why a published review canvas opens too small to see: read its canvas.json back and measure it.

    python3 check_canvas.py <canvas.json> [--panel 700x800]

Give it the canvas's own project/canvas.json, read back from the canvas (the publish tool's read of that file) and
saved as it came, not the local copy the run wrote: whatever was put on the canvas after the drawing is only in the
published one. It prints how large the canvas is, the zoom a view of that size opens it at, which boards or notes set
its four edges, and every board or note the drawing would have stopped on (too far from the rest, too large, or with no
place). Exit 0 with "The places are not the cause" when nothing is out of place: a canvas that still opened at 1% is
then the viewer's doing. Exit 1 naming each board or note that is the cause. Exit 2 when the file cannot be read.
Changes nothing.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from formdesign import publish  # noqa: E402


def check(canvas: dict, panel: tuple = publish.PANEL) -> tuple[int, list[str]]:
    boards_at = canvas.get("boards") if isinstance(canvas.get("boards"), dict) else {}
    notes = canvas.get("notes") if isinstance(canvas.get("notes"), dict) else {}
    lines = [f"{len(boards_at)} board(s) and {len(notes)} note(s); " + publish.extent_line(boards_at, notes, panel)]
    found = publish.place_problems(boards_at, notes)
    if found:
        lines.append("The cause: " + str(len(found)) + " board(s) or note(s) a canvas cannot show:")
        lines += [f"  {line}" for line in found]
        lines.append("Move or delete each one on the canvas (a note a person put there is theirs: ask first), or draw the form again.")
        return 1, lines
    wide, tall, _ = publish.extent(boards_at, notes)
    lines.append(f"The places are not the cause: every board and note is within {wide:g} by {tall:g}px. A canvas that opened at 1% "
                 "with this canvas.json was zoomed out by the viewer: zoom to fit in the canvas view, and report it with this output.")
    return 0, lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("canvas", help="the canvas's project/canvas.json, read back from the published canvas")
    ap.add_argument("--panel", default=f"{publish.PANEL[0]}x{publish.PANEL[1]}", help="the view's size in px, WIDTHxHEIGHT")
    args = ap.parse_args(argv)
    try:
        canvas = json.loads(pathlib.Path(args.canvas).read_text(encoding="utf-8-sig"))
        panel = tuple(int(n) for n in args.panel.lower().split("x"))
        assert len(panel) == 2 and min(panel) > 0
    except (OSError, ValueError, AssertionError) as exc:
        print(f"Stopped: {args.canvas} or --panel {args.panel} cannot be read ({exc}). Save the canvas's project/canvas.json as it came, "
              "and give the view's size as WIDTHxHEIGHT.")
        return 2
    if not isinstance(canvas, dict):
        print(f"Stopped: {args.canvas} is not a canvas: it holds a {type(canvas).__name__}.")
        return 2
    code, lines = check(canvas, panel)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
