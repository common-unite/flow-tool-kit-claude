"""The reads an answer that names a component needs, made before the question (issue 705), so the question that answer brings is asked with no read of its own. A yes never names one: what they
name in place of a yes goes in with --reuse, and the question it prints lists it (issue 779). Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import copy
import io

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
