#!/usr/bin/env python3
"""Claude Code, after a canvas's dry run passed: is everything the plan names in the org canvas_org.py just read? (issue 109)

    python3 canvas_ready.py <project root> --form <slug> [--new "<section>" ...]

A dry run reads no org, so it passes a plan that names a field or a component the org does not have. This reads the catalog that
flow-tool-kit.json names for the plan's org, the one canvas_org.py collected, and puts the build's own rules to it: which fields the build writes,
how the org may spell them, which components it reuses and whether a new field means the same as one the org has. All of them are build-template's functions, called here
and never copied. A new field that may mean the same as one the org has is said, and stops nothing here: the new fields' own step waits for that answer. It passes: what the build will create is printed, counted (form-design's canvas_holds.py). --new: the same sections given to the dry run.

It says what it cannot know from a catalog: a flow and a custom component are looked for by the build itself, and so are a field's choices.

Exit codes: 0 everything named is there; 1 something is not, each named in a line; 2 no plan, no passed dry run or no catalog to check against.
Python 3 standard library only. It reads files in the project folder, contacts no org and writes nothing.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

SKILL = pathlib.Path(__file__).resolve().parents[1]
_SHARED_LIB = SKILL.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import siblings  # noqa: E402

AGAIN = "Run the org step (canvas_org.py) again, then this."


class CatalogOrg:
    """The org as the catalog holds it, for the build's own checks: its fields by object, and its Form Components as the rows they query."""

    def __init__(self, catalog: dict, prefix: str, record: str):
        self.index, self.unread, self.prefix = catalog.get("fields_index") or {}, set(), prefix
        self.record = record
        self.components = catalog.get("components") or []

    def fields(self, obj: str) -> set[str]:
        held = self.index.get(obj) or {}
        if not held.get("read"):
            self.unread.add(obj)
        return set(held.get("fields") or {})

    def query(self, soql: str) -> list[dict]:
        if f"FROM {self.prefix}Form_Component__c" in soql:
            return [{"Id": None, self.prefix + "QualifiedApiName__c": c["name"], "RecordType": {"DeveloperName": self.record}}
                    for c in self.components if c.get("kind") == "record"]
        if f"FROM {self.prefix}Form__mdt" in soql:
            return [{"QualifiedApiName": c["name"]} for c in self.components if c.get("kind") != "record"]
        raise LookupError(soql)  # a read the catalog cannot answer is never taken as "it is there"


def problems(plan: dict, where: pathlib.Path, new: list[str]) -> tuple[list[str], list[str]]:
    """([each thing the plan names that the catalog's org does not have, in a line], [each new field that may mean the same as one the org has])."""
    folder = siblings.find(str(SKILL), "build-template", subdir="scripts", markers=["buildtemplate.py"])
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import buildtemplate as build
    catalog = json.loads(where.read_text(encoding="utf-8"))
    plan, _ = build.with_defaults(json.loads(json.dumps(plan)), new)  # the matches a plain yes reuses, as the build takes them
    build.apiname.mend_plan(plan)
    org = CatalogOrg(catalog, build.N, build.recordcomponents.RECORD)
    called, names = (catalog.get("org") or {}).get("name") or "the org", build.Names(org)
    names.namespace = (catalog.get("org") or {}).get("namespace") or None
    components = {c["key"]: c for c in plan.get("components") or [] if c.get("key")}
    out, lacking = [], {}
    for at, obj, field in build.written_fields(plan, components, names):
        there = names.exists(obj, field["field"])
        if not there and obj not in org.unread and not field.get("new_field"):
            lacking.setdefault(f"{obj}.{field['field']}", (field.get("label") or field["field"], at))
    out += [f"The fields of {obj} were not read from {called}, or it has no such object, so what the form saves there is not checked." for obj in sorted(org.unread)]
    out += [f"{label} ({at}) saves in {name}, which {called} does not have, and the plan does not mark it as a field to create." for name, (label, at) in lacking.items()]
    head = build.header_choice(plan)
    wanted = {c["name"]: f"component {c['key']}" for c in components.values() if c.get("name") and c.get("decision") in (*build.REFERENCED, "extend")}
    if head["mode"] == "named" and head.get("name"):
        wanted.setdefault(head["name"], "the form's header")
    kinds = build.recordcomponents.component_kinds(org, list(wanted)) if wanted else {}
    out += [f"The plan uses the form component {name} ({what}), which {called} does not have." for name, what in wanted.items() if name.removesuffix("_v0") not in kinds]
    return out, build.newfields.meaning_problems(plan, where)[1]


def catalog_of(root: pathlib.Path, plan: dict, plan_path: pathlib.Path) -> pathlib.Path | None:
    """The catalog the build itself takes for this plan's org."""
    folder = siblings.find(str(SKILL), "build-template", subdir="scripts", markers=["newfields.py"])
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import newfields
    return newfields.find_catalog(plan, plan_path, str(root / "flow-tool-kit.json"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", help="the project folder: the one with _forms/ in it")
    ap.add_argument("--form", required=True, help="the form's folder name under _forms/")
    ap.add_argument("--new", action="append", default=[], help="a section the dry run was told to build new")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root).resolve()
    path = root / "_forms" / args.form / "plan.json"
    try:
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        print(f"No plan to check at {path}.")
        return 2
    where = catalog_of(root, plan, path)
    if where is None:
        print(f"Nothing here says what the org has, so the plan is not checked and nothing is ready to build. {AGAIN}")
        return 2
    found, unanswered = problems(plan, where, args.new)
    if found:
        print("Not ready to build. Say each line; correct the plan or have the missing part made, then run the org step and this again:")
        for line in found:
            print(f"  - {line}")
        return 1
    holds = pathlib.Path(siblings.find(str(SKILL), "form-design", subdir="scripts", markers=["canvas_holds.py"])) / "canvas_holds.py"
    said = subprocess.run([sys.executable, str(holds), str(path), "--dry-run", str(path.with_name("dry-run.json"))], capture_output=True, text=True)
    print((said.stdout + said.stderr).rstrip())
    if said.returncode:
        return 2
    print("Every field and form component the plan uses is in the org that was just read. A flow, a custom component and each field's choices are checked by the build itself.")
    if unanswered:
        print("(Not for the reply. The new fields' own step stops until the plan answers each of these: "
              + " ".join(unanswered) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
