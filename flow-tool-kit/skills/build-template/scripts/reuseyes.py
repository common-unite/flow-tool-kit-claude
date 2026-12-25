"""The yes that names components to reuse settles them itself (issue 705). The question used to be written for the sections built new, and a yes
naming a component printed one more dry run that wrote other requests and moved the yes to them: a second command standing between a clear yes
and the build, and one that hands a yes from one file to another. Now everything that dry run reads is read before the question, and
`chatbuild.py yes` writes the requests the yes chose into the file the question is in. The checks are the same ones: the plan as it was
asked about, the org, and anything the question did not name, which is asked. Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import pathlib

from sforg import BuildError


def choices(names: list[str]) -> list[list[str]]:
    """The answers whose reads are made before the question: each component alone, and all of them."""
    names = list(dict.fromkeys(names))
    return [[n] for n in names] + ([names] if len(names) > 1 else [])


def reads_before(plan: dict, asks: list[dict], build, take) -> list[dict]:
    """The reads a yes that names a component needs and the question itself does not, so the yes needs no run of its own. `build` makes the
    report of a plan, `take` gives a plan the answers. A component that cannot be built as offered asks for nothing here: the yes says so."""
    out: dict = {}
    for names in choices([c["library_match"]["name"] for c in asks]):
        chosen = copy.deepcopy(plan)
        if take(chosen, names):
            continue
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                report = build(chosen)
        except BuildError:
            continue
        out.update({r["key"]: r for r in report.get("reads") or []})
    return list(out.values())


def settle(state: dict, file: str, seal) -> bool:
    """Whether the requests in `state` are now the ones its yes chose, written from the reads the question was made of. False: something they need was
    not read, and the caller prints the command that reads it."""
    import buildtemplate
    path, rows = pathlib.Path(file), state.get("rows_file")
    if not path.is_file() or not (state.get("from_library") or rows and pathlib.Path(rows).exists()) or not pathlib.Path(str(state.get("plan") or "")).is_file():
        return False
    plan = pathlib.Path(state["plan"])
    before, out = plan.read_text(encoding="utf-8"), path.with_name(path.stem + "-as-chosen.json")
    path.write_text(json.dumps(seal(state), indent=1, ensure_ascii=False), encoding="utf-8")  # the yes stands in the file from here
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            buildtemplate.main([state["plan"], "--dry-run", "--chat", *[str(x) for x in state.get("run_with") or []], *(["--org-rows", str(rows)] if rows else []), "--reuse", ",".join(state["reuse"]),
                                "--answered", str(path), "--out", str(out)])
        new = json.loads(out.read_text(encoding="utf-8"))
    except (BuildError, SystemExit, OSError, ValueError):
        new = {}
    finally:
        out.unlink(missing_ok=True)
    if not new.get("requests"):
        plan.write_text(before, encoding="utf-8")
        return False
    state.clear()
    state.update(new)
    return True
