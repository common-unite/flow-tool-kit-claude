#!/usr/bin/env python3
"""Chat's read in one command, right after the person answers the look question: the source's read and its mappings.

    python3 first_pass.py _forms/<slug> [--pdf <form.pdf>] [--read-confirmed "<their words>"] [--edition paid|free] [--org-id 00D...]

1. With --pdf and no ir.json yet, form-migrate's pdf reader writes ir.json, as chat ran it by hand.
2. With no mappings.json yet (or with --read-confirmed), form-migrate's plan_form.py writes the mappings and its lines are
   printed (the READ line; TITLES, REPEATS, DATES and MULTI lines the plan follows; the count); a fillable PDF's read stops there (exit 3)
   until --read-confirmed carries the person's answer to its READ line. A brief's ir.json is used as it is.

It never writes plan.json, and nobody writes it by hand in chat: the chat reads one page, references/spec.md, prints the
source (source_brief.py) and writes the short spec that spec_plan.py expands into plan.json and draws
(references/chat.md, Few steps). main() returns 3 when the read waits for the person, 2 when the source could not be
read, else plan_form.py's; the command exits 0 on a wait, whose STOP line is the answer (a non-zero exit shows as "Failed"). Python 3 standard library only (the pdf reader uses pypdf for a fillable PDF).
"""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
MIGRATE = HERE.parent.parent / "form-migrate" / "scripts"  # form-migrate, beside this skill

SHARED = ("--edition", "--org-id")  # the options passed on to plan_form.py
# The read's last line: the spec path and nothing wider. It names the one page a chat reads before the first canvas and
# the two commands that follow; the rule pages are for a refused draw only (tests/skills/form-design/test_reading_diet.py)
NEXT = ("Next, in chat: read one page, references/spec.md (no rule page: those are for a refused draw), print the source with "
        "python3 {here}/source_brief.py {folder}/ir.json, then draw the shell with python3 {here}/spec_plan.py {folder} --spec - --shell. "
        "Never write plan.json by hand: the spec is expanded into it.")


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
    """form-migrate's plan_form.py on the read: the mappings the plan takes its fields from, every line printed."""
    sys.path.insert(0, str(MIGRATE))
    import plan_form  # noqa: E402
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = plan_form.main([str(folder), *shared, *(["--read-confirmed", confirmed] if confirmed else [])])
    print(said.getvalue().strip())
    return code


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    path = pathlib.Path(argv[0])
    folder = path.parent if path.name == "plan.json" else path
    pdf, argv = take(argv, "--pdf")
    confirmed, argv = take(argv, "--read-confirmed")
    _, argv = take(argv, "--look")  # the look goes in the spec's look line (intake.source_fidelity)
    shared = [x for name in SHARED if name in argv for x in (name, take(argv, name)[0] or "")]
    if pdf and not (folder / "ir.json").exists():
        folder.mkdir(parents=True, exist_ok=True)
        code = read_pdf(folder, pdf)
        if code:
            return code
    source = folder / "ir.json"
    if not source.exists():
        print(f"STOP: {source} is not written yet: give the upload with --pdf, or read the source with form-migrate first.")
        return 2
    brief = (json.loads(source.read_text()).get("source") or {}).get("platform") == "brief"
    if not brief and (confirmed or not (folder / "mappings.json").exists()):
        code = mappings(folder, confirmed, shared)
        if code:
            return code
    print(f"Read done: {source}" + ("" if brief else f" and {folder / 'mappings.json'}") + ". " + NEXT.format(here=HERE, folder=folder))
    return 0


WAIT = 3  # main()'s answer when the read waits for the person (a confirmation or the pypdf install): its STOP line says so


if __name__ == "__main__":
    # At the command line a wait exits 0: its STOP line is the answer, and a non-zero exit showed in chat as a "Failed"
    # step (issues 461 and 467). Only a source that could not be read exits non-zero
    code = main()
    sys.exit(0 if code == WAIT else code)
