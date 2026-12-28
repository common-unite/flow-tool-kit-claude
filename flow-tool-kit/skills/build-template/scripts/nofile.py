"""A command given a file that is not there says which command writes it and what is there (issue 828): it ended in a traceback, and the chat looked in the script for the file's name.
Python 3 standard library only."""
from __future__ import annotations

import pathlib

HERE = pathlib.Path(__file__).resolve().parent


def _near(path: pathlib.Path, pattern: str) -> str:
    folder = next((p for p in (path.parent, *path.parents) if p.is_dir()), pathlib.Path("."))
    found = sorted((str(p) for p in folder.glob(pattern) if p.is_file() and p.parent.name != "project"), key=len)[:6]  # a canvas's own copy is no plan to work in
    return f" There is: {', '.join(found)}." if found else ""


def requests(path) -> str:
    """For a file of requests; "" when it is there."""
    path = pathlib.Path(path)
    return "" if path.is_file() else (f"there is no {path}. It is the file the dry run wrote with its --out, and nothing was sent or recorded.{_near(path, '*.json')} A form's: python3 "
                                      f"{HERE / 'buildtemplate.py'} <plan.json> --dry-run --chat --out {path}")


def plan(path) -> str:
    """For a form's plan; "" when it is there."""
    path = pathlib.Path(path)
    canvas_state = HERE.parents[1] / "form-design" / "scripts" / "canvas_state.py"
    return "" if path.is_file() else (f"there is no {path}.{_near(path, '**/plan.json')} A form drawn in another chat: read project/plan.json and project/ftk-settings.json of its canvas into one new folder "
                                      f"as they came, then python3 {canvas_state} read <that folder>, which writes the plan and says where")
