"""The one read of the org beside the first draw, and what the canvas and the reply take from it (issue 734).

The builder owns all of it: which reads (orgfacts.py), what they change on the plan and how it is said (orgdesign.py). Here is only when the draw
asks for them, how they are printed for chat, and what happens when they cannot be made: the canvas is never held for an org that does not answer.

    wanted    the reads to print, as lines: a first chat draw of forms whose org the spec names, once
    take      their answers, put on every plan before the plans are checked and drawn

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import json
import pathlib

from . import closing, firstdraw
import savedanswers  # noqa: E402
import buildlist  # noqa: E402

ROWS = "org-rows.json"
NONE = "none"
HOW = ("ORG READS, read only, in {org}: {n} queries, sent in the same message as {beside}, as parallel calls (Headless 360: dispatch_readonly, GET, the query as `q`, to "
       f"{closing.QUERY}, or to {closing.QUERY.replace('/query', '/tooling/query')} where a line says tooling). Save every answer whole, as it came, under its key in one file, {{file}}; one that "
       "is refused is saved as it came too:")


def builder(name: str):
    """One of build-template's modules, or None when that skill is not beside this one."""
    if buildlist.builder(closing.SKILL) is None:
        return None
    return buildlist.builder(closing.SKILL, name)


def asked(plan: dict) -> bool:
    """Whether this plan already holds what the org said, or that it could not be read."""
    return bool((plan.get("intake") or {}).get("org_read"))


def wanted(triples: list, org: str, beside: str) -> tuple[list[str], str]:
    """(the lines, the file their answers go in); nothing when a form is in the org already, or it was read. org: the one named, "" for whichever is connected."""
    facts = builder("orgfacts")
    fresh = [(plan, base) for _, plan, base in triples if not closing.in_org(plan) and not asked(plan)]
    if facts is None or not fresh:
        return [], ""
    reads: list = []
    for _, base in fresh:  # each form's build finds them beside its own plan
        reads = facts.batch([plan for plan, _ in fresh], base)
    where = fresh[0][1] / ROWS
    return [HOW.format(org=org or "the org that is connected", n=len(reads), beside=beside, file=where),
            *(f"  {r['key']}{' tooling' if '/tooling/' in r['path'] else ''}: {r['soql']}" for r in reads)], str(where)


def not_its_library(plans: list, given: str) -> str:
    """Why nothing is drawn: a form for the connected org was given the component library of another one, and the org has answered now (issue 748). Read before anything is
    written, so the plan, the answers kept beside it and the canvas stay as they are. "" when each library is that org's own, or no answer says which org it is."""
    facts = builder("orgfacts")
    try:
        rows = {} if given == NONE or facts is None else savedanswers.saved(given)
    except ValueError:
        return ""  # take says it, and stops too
    for path, plan in plans:
        found = None if closing.in_org(plan) or not rows else facts.answering(path.parent, rows)
        wrong = firstdraw.other_library(plan, path.parent, *found) if found else ""
        if wrong:
            return f"{path}: {wrong}"
    return ""


def take(plans: list, given: str, audiences) -> list[str]:
    """The answers in that file on every plan; the lines the run prints. `given` is "none" when there is no connector or no read could be made."""
    facts, design = builder("orgfacts"), builder("orgdesign")
    out = []
    try:
        rows = {} if given == NONE else savedanswers.saved(given)
    except ValueError as error:
        raise SystemExit(f"Stopped: {error}. Nothing was drawn; --org-rows none draws without the org.")
    for path, plan in plans:
        if closing.in_org(plan) or facts is None or design is None:
            continue
        lacking = facts.keep(path.parent, rows) if rows else ["every read"]
        found = facts.load(path.parent) if not lacking else None
        try:
            if found is None:
                raise ValueError(f"{len(lacking)} of the answers are not in the file")
            line, trial = firstdraw.org_line(path.parent), copy.deepcopy(plan)  # a read refused half way leaves the design as it was
            read = design.settle(trial, found, audiences(plan), firstdraw.answers_to(line, found.organization(), found.address()))
            plan.clear()
            plan.update(trial)
            if read.get("other"):
                out.append(f"{path}: the org that answered, {read['name']}, is not matched to the org the spec names. Only when the person says it is the one they mean: put its Id, "
                           f"{read['org_id']}, on the org: line of {path.parent / 'spec.txt'} and run this same command again.")
        except (ValueError, KeyError, IndexError, facts.cb.BuildError) as why:  # the org did not answer: said, and nothing waits for it
            plan.setdefault("intake", {})["org_read"] = {"not_read": True}
            out.append(f"{path}: drawn without the org's answers ({why})")
    return out


def lines(plan: dict, folder: pathlib.Path) -> list[str]:
    design = builder("orgdesign")
    return design.said(plan, firstdraw.asked_org(firstdraw.org_line(folder))[0]) if design and asked(plan) and not closing.in_org(plan) else []


def says(plan: dict) -> str | None:
    """The org the build's question names, from its own answer; "" when the connector reaches another org; None when it was not read."""
    read = (plan.get("intake") or {}).get("org_read") or {}
    if not read.get("name"):
        return None
    return "" if read.get("other") else f"{read['name']} ({'a sandbox or scratch org' if read['sandbox'] else 'production'})"
