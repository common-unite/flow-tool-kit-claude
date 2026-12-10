#!/usr/bin/env python3
"""Chat's first pass, in one command, right after the person answers the look question: the read, the starter plan, the shell.

    python3 first_pass.py _forms/<slug> --look original|optimised [--read-confirmed "<their words>"] [--pdf <form.pdf>]
                          [--edition paid|free] [--org-id 00D...] [--name TEXT] [--kind KIND] [--kit <folder>]

1. The read, as chat ran it by hand: with --pdf and no ir.json yet, form-migrate's pdf reader writes ir.json. Then, with no
   mappings.json yet (or with --read-confirmed), form-migrate's plan_form.py writes the mappings; a fillable PDF's read
   stops there (exit 3) until --read-confirmed carries the person's answer to its READ line. A brief's ir.json is used as
   it is. Only plan_form's last line is printed, unless it stops.
2. starter_plan.py writes plan.json from them; a plan.json that exists is kept, as it holds decisions.
3. draw_plan.py --mode chat --shell draws the shell: the banner, the form's title, the page boards, and each section's
   header and frame with one "Building this section..." line, and writes the publish calls. A shell is never checked, so
   it never fails.

Then create the canvas, publish the calls, and run draw_plan.py --next (the run's last line gives the command) until it
says "All sections drawn". Exit codes: 3 the read waits for the person, 1 refused, 2 the source could not be read, else
draw_plan.py's. Python 3 standard library only (the pdf reader uses pypdf for a fillable PDF).
"""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
MIGRATE = HERE.parent.parent / "form-migrate" / "scripts"  # form-migrate, beside this skill
sys.path.insert(0, str(HERE))

import draw_plan  # noqa: E402
import starter_plan  # noqa: E402

SHARED = ("--edition", "--org-id")  # starter_plan.py's options that plan_form.py takes too


def take(argv: list, name: str) -> tuple[str | None, list]:
    """An option's value, and the arguments without it."""
    if name not in argv:
        return None, argv
    at = argv.index(name)
    return (argv[at + 1] if at + 1 < len(argv) else None), argv[:at] + argv[at + 2:]


def read_pdf(folder: pathlib.Path, pdf: str) -> int:
    """form-migrate's pdf reader, as chat ran it: the IR into ir.json. 3 when pypdf is needed, 2 when nothing could read it."""
    sys.path.insert(0, str(MIGRATE))
    from formmigrate.sources.pdf import adapter  # noqa: E402
    try:
        document = adapter.build_from_file(pdf, form_id=folder.name)
    except Exception as e:  # PypdfNeeded and PdfToolsMissing say what to do next
        print(f"STOP: {e}")
        return 3 if type(e).__name__ == "PypdfNeeded" else 2
    (folder / "ir.json").write_text(json.dumps(document, indent=2) + "\n")
    print(f"{folder / 'ir.json'}: written by form-migrate's pdf reader")
    return 0


def mappings(folder: pathlib.Path, confirmed: str | None, shared: list) -> int:
    """form-migrate's plan_form.py on the read: the mappings the starter plan takes its fields from."""
    sys.path.insert(0, str(MIGRATE))
    import plan_form  # noqa: E402
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = plan_form.main([str(folder), *shared, *(["--read-confirmed", confirmed] if confirmed else [])])
    lines = said.getvalue().strip().splitlines()
    print("\n".join(lines if code else lines[-1:]))
    return code


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    path = pathlib.Path(argv[0])
    folder = path.parent if path.name == "plan.json" else path
    kit, argv = take(argv, "--kit")
    pdf, argv = take(argv, "--pdf")
    confirmed, argv = take(argv, "--read-confirmed")
    shared = [x for name in SHARED if name in argv for x in (name, take(argv, name)[0] or "")]
    if pdf and not (folder / "ir.json").exists():
        folder.mkdir(parents=True, exist_ok=True)
        code = read_pdf(folder, pdf)
        if code:
            return code
    plan = folder / "plan.json"
    if plan.exists():
        print(f"{plan}: kept as it is (it holds decisions); drawing its shell.")
    else:
        source = folder / "ir.json"
        brief = source.exists() and (json.loads(source.read_text()).get("source") or {}).get("platform") == "brief"
        if source.exists() and not brief and (confirmed or not (folder / "mappings.json").exists()):
            code = mappings(folder, confirmed, shared)
            if code:
                return code
        code = starter_plan.main([str(folder), *argv[1:]])
        if code:
            return code
    return draw_plan.main([str(plan), "--mode", "chat", "--shell", *(["--kit", kit] if kit else [])])


if __name__ == "__main__":
    sys.exit(main())
