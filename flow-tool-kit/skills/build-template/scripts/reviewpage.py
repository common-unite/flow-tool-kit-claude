"""The review page beside the plan, kept at the plan that is built.

form-design draws design/review.html (and the canvas files in design/project/) from plan.json. A plan changed after the
drawing, then built, leaves a page that shows another form. So a real build of a drawn plan first runs form-design's own
draw_plan.py: the design check runs again and stops the build on an error, and the page is redrawn from the plan that is
about to be built. When it cannot be redrawn (form-design is not installed, or the canvas holds several forms), the build
goes on and both the report and the round trip say the page is older than the build.

Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
_SHARED_LIB = SKILL_DIR.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import siblings  # noqa: E402

from sforg import BuildError  # noqa: E402

ENV = "FORM_DESIGN_SCRIPTS"
STALE = "The review page is older than this build"


def other_forms(design: pathlib.Path, slug: str) -> list[str]:
    """The other forms on this canvas, by slug: redrawing one form alone would take them off it."""
    path = design / "project" / "canvas.json"
    try:
        boards = json.loads(path.read_text()).get("boards") or {}
    except (OSError, ValueError):
        return []
    slugs = {m.group(1) for name in boards for m in [re.match(r"(.+)-p\d+\b.*\.dc\.html$", name)] if m}
    return sorted(slugs - {slug})


def _stale(design: pathlib.Path, why: str) -> dict:
    return {"page": "design/review.html", "redrawn": False,
            "say": f"{STALE}: {why}. Redraw it with form-design's draw_plan.py and publish the canvas again before anyone reviews it."}


def redraw(plan_path: pathlib.Path, plan: dict, config: str | None = None) -> dict | None:
    """None when the plan has no drawn review page. Otherwise what happened to it, and the line the reply says. Raises
    BuildError with every design check error: nothing is built from a plan that fails the check it was approved under."""
    design = plan_path.resolve().parent / "design"
    page = design / "review.html"
    if not page.exists():
        return None
    others = other_forms(design, plan.get("slug") or plan_path.resolve().parent.name or "form")
    if others:
        return _stale(design, f"its canvas also holds {', '.join(others)}, so it was not redrawn from this plan alone")
    try:
        scripts = siblings.find(str(SKILL_DIR), "form-design", subdir="scripts", markers=["draw_plan.py"], env=ENV)
    except siblings.NotFound as why:
        return _stale(design, str(why))
    before = page.read_bytes()
    # --keep-fields: the build never moves a question to another field; where each answer goes was decided in the design
    command = [sys.executable, str(pathlib.Path(scripts) / "draw_plan.py"), str(plan_path), "--out", str(design), "--keep-fields"]
    done = subprocess.run(command + (["--config", config] if config else []), capture_output=True, text=True)
    lines = [line.strip() for line in (done.stdout or "").splitlines()]
    errors = [line.removeprefix("ERROR: ") for line in lines if line.startswith("ERROR: ")]
    if errors:
        raise BuildError("Not built: the plan no longer passes the design check, so it is not the design that was reviewed:\n  " +
                         "\n  ".join(errors) + "\nFix the plan, draw it, and build again.")
    if done.returncode not in (0, 3):  # 3: drawn, with no design system link for the canvas
        return _stale(design, "draw_plan.py could not redraw it (" + ((done.stderr or done.stdout).strip().splitlines() or ["no output"])[-1][:200] + ")")
    if page.read_bytes() == before:
        return {"page": "design/review.html", "redrawn": True, "changed": False, "say": "The review page was redrawn from this plan, and it is the same."}
    return {"page": "design/review.html", "redrawn": True, "changed": True,
            "say": "The review page was redrawn from this plan and it changed: publish the canvas again, and name what changed, "
                   "before anyone reviews the draft against it."}
