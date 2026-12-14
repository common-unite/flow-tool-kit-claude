#!/usr/bin/env python3
"""Compare a form's plan with the source the person gave, and say where they differ.

    python3 source_check.py _forms/<slug> [--json]

Reads plan.json and the source's read beside it (form-migrate's ir.json) and prints one line per difference: a question missing, left out or invented; pages and sections (count, order,
numbers, titles); a choice list (count, wording, order); a required mark, either way; two questions saving to one
field; a show or hide rule with no counterpart; save and resume, a repeating block or an upload the form lost.

    DIFFERENCE  fixed in the plan, or said in the reply under "Differences from your original"; never silent
    NOTE        already recorded in the plan with its reason, or allowed by the look: said when the person would see it

Every draw that ends a form prints the same lines (draw_plan.py), so a chat never runs this by hand; it is here for a
plan checked on its own and for the tests. The rules, the known changes it recognises and how a wanted difference is
recorded are in formdesign/sourcecheck.py. Reads only.

Exit codes: 0 no DIFFERENCE line, 1 at least one, 2 the plan or the source's read could not be read.
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from formdesign import planrules, sourcecheck  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("form", help="the form's folder, or its plan.json")
    ap.add_argument("--json", action="store_true", help="print the findings as JSON")
    args = ap.parse_args(argv)
    path = pathlib.Path(args.form)
    path = path if path.name.endswith(".json") else path / "plan.json"
    try:
        plan = json.loads(path.read_text())
        ir = planrules.load_ir(plan, path.parent)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not planrules.has_source_form(plan):
        print("Nothing to compare: this form was designed from a brief, with no source form.")
        return 0
    if not ir:
        print(f"error: the source's read (ir.json) is not beside {path}", file=sys.stderr)
        return 2
    if args.json:
        findings, known = sourcecheck.compare(plan, ir)
        from formdesign import correcting

        loop = correcting.load(path.parent)
        print(json.dumps({"findings": [{"severity": f.severity, "code": f.code, "about": f.about, "text": f.text, "fix": f.fix,
                                        "edits": list(f.edits)} for f in findings], "known": known,
                          "corrected": list(plan.get("corrected") or []),
                          "loop": {k: loop.get(k) for k in ("verdict", "rounds", "why", "first_canvas_at", "finished_at") if k in loop}},
                         indent=1, ensure_ascii=False))
    else:
        findings = None
        lines = sourcecheck.said(plan, ir)
        print("\n".join(lines))
    errors = [f for f in findings if f.severity == sourcecheck.ERROR] if findings is not None else [x for x in lines if x.lstrip().startswith(sourcecheck.ERROR + " ")]
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
