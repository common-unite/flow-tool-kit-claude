#!/usr/bin/env python3
"""Claude Code, after canvas_state.py read --code: the org a restored plan is built in, read once, and what its component library lacks (issue 109).

    python3 canvas_org.py <project root> --form <slug> [--org <org-alias>]

It takes the org from the plan and from this project: the alias recorded for that org's Id, else the project's own default org. It never lists
every org the person is signed in to. Then org-catalog reads that org (the inventory, and every field of the objects the form saves to), and the
org-components library saved in <project root>/_library is compared with it. In Claude Code the org is the truth: the build's catalog is what the
org has now, and a library that lacks a field or a component of it is said to be behind. What a reused component asks still comes from the
library the design was matched against, so a component only the org has is not suggested before a refresh.

The catalog is always this run's own: it is read afresh into a folder of its own for that org, and while a read has not succeeded the project names no catalog for the
org, so an earlier one is never built from. An org the person confirmed with --org for a canvas that names none is written into the plan.

Exit codes: 0 ready for the dry run; 2 no plan there; 3 the org cannot be settled, and the printed line says what to do; 1 the org could not be read.
Python 3 standard library only; the Salesforce CLI (`sf`). It writes only in the project folder and changes nothing in the org.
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
import fieldmeaning  # noqa: E402
import savedlibrary  # noqa: E402
import siblings  # noqa: E402

NO_LIBRARY = "I found no component library for this org, so I read its components and fields from the org."
FEW, PART = 5, "the component "


def load(path: pathlib.Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def same(one, two) -> bool:
    return bool(one and two) and str(one)[:15] == str(two)[:15]


def sf(root: pathlib.Path, *args: str):
    """The CLI's result, or None. Its raw answer is never printed: `org display` holds a sign-in token."""
    try:
        done = subprocess.run(["sf", *args, "--json"], capture_output=True, text=True, timeout=300, cwd=root)
        data = json.loads(done.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return data.get("result") if done.returncode == 0 else None


def tool(skill: str, script: str, *args: str, root: pathlib.Path) -> subprocess.CompletedProcess:
    """Another skill's own command, run in the project root."""
    folder = siblings.find(str(SKILL), skill, subdir="scripts", markers=[script])
    return subprocess.run([sys.executable, str(pathlib.Path(folder) / script), *args], capture_output=True, text=True, cwd=root)


def settle(root: pathlib.Path, plan: dict, config: dict, asked: str | None) -> tuple[str | None, str | None, str]:
    """(alias, Id, the line that says what to do when there is none)."""
    intake = plan.get("intake") or {}
    wanted = None if intake.get("org_unresolved") else intake.get("org_id")
    name = (intake.get("org_read") or {}).get("name") or (intake.get("build_in") or {}).get("name") or "the org this form was designed for"
    alias = asked or next((o.get("alias") for key, o in (config.get("orgs") or {}).items() if same(key, wanted) and isinstance(o, dict)), None)
    if not alias:
        found = sf(root, "config", "get", "target-org") or []
        alias = next((row.get("value") for row in found if isinstance(row, dict) and row.get("value")), None)
    here = sf(root, "org", "display", "--target-org", alias) if alias else None
    if not here:
        return None, None, (f"{alias} did not answer" if alias else "This project has no default org") + (
            f". Ask the person for the alias they use for {name}, or to sign in to it with `sf org login web --alias <org-alias>`, then run this again with --org <org-alias>.")
    if wanted and not same(here.get("id"), wanted):
        return None, None, (f"{alias} is another org, not {name} (Id {wanted}). Ask the person for the alias they use for that one, or to sign in to it with "
                            "`sf org login web --alias <org-alias>`, then run this again with --org <org-alias>.")
    if not wanted and not asked:
        return None, None, f"The canvas names no org. This project's default is {alias}: ask whether to build there, and on a yes run this again with --org {alias}."
    return alias, here.get("id"), ""


def objects(plan: dict) -> list[str]:
    """The objects the form saves to, as org-catalog names them, so only their fields are read."""
    folder = siblings.find(str(SKILL), "org-catalog", subdir="scripts", markers=["catalog.py"])
    if folder not in sys.path:
        sys.path.append(folder)
    import catalog
    return catalog.plan_objects(plan)


def library_of(root: pathlib.Path, org: dict) -> tuple[dict, dict] | None:
    """(index, fields) of the saved library when it is this org's, or the same customer's."""
    here = savedlibrary.read(root / "_library")  # with the files of a refresh noted beside it, and by the one reader every design has
    if not here:
        return None
    index = here["index"]
    places = [*(index.get("environments") or []), {"org_id": (index.get("org") or {}).get("id")}]
    customer = (index.get("customer") or {}).get("my_domain_name")
    if not any(same(e.get("org_id"), org.get("id")) for e in places) and not (customer and customer == org.get("customer")):
        return None
    return index, here["fields"].get("objects") or {}


def behind(catalog: dict, index: dict, fields: dict) -> list[str]:
    """What the org has that its library lacks: its own fields on the objects both hold, and its own components."""
    out = []
    for obj, now in (catalog.get("fields_index") or {}).items():
        held = {n.lower() for n in (fields.get(obj) or {}).get("fields") or {}}
        if held and now.get("read"):
            out += [f"{f.get('label') or n} ({fieldmeaning.bare(obj)}.{n})" for n, f in (now.get("fields") or {}).items() if n.endswith("__c") and n.lower() not in held]
    known = {str(c.get("name")).lower() for c in index.get("components") or []}
    return out + [PART + f"{c.get('label') or c['name']}" for c in catalog.get("components") or [] if not c.get("packaged") and str(c.get("name")).lower() not in known]


def bind(path: pathlib.Path, plan: dict, org: dict) -> None:
    """The org the person confirmed, on a plan that named none (or one nobody could tell): every later step takes the org's settings and catalog by it."""
    intake = plan.setdefault("intake", {})
    if intake.get("org_id") and not intake.get("org_unresolved"):
        return
    intake.pop("org_unresolved", None)
    intake["org_id"], intake["build_in"] = org["id"], {"name": str(org.get("name") or ""), **({} if org.get("is_sandbox") else {"production": True})}
    path.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def prepare(root: pathlib.Path, slug: str, asked: str | None) -> int:
    path, config_path = root / "_forms" / slug / "plan.json", root / "flow-tool-kit.json"
    plan = load(path)
    if not plan:
        print(f"No plan at {path}: run canvas_state.py read first, and give the form's folder name under _forms/.")
        return 2
    alias, org_id, why = settle(root, plan, load(config_path), asked)
    if not alias:
        intake = plan.get("intake") or {}
        held = next((o for key, o in (load(config_path).get("orgs") or {}).items() if same(key, intake.get("org_id")) and isinstance(o, dict)), {})
        if held.get("catalog"):  # an earlier read of an org that is not reached now is not built from
            tool("ftk-start", "ftk_config.py", "--config", str(config_path), "set-org", intake["org_id"], "--catalog", "", root=root)
        print(why)
        return 3
    settings = ["--config", str(config_path), "set-org", org_id, "--alias", alias]
    where = root / "ftk-catalog" / f"build-{str(org_id)[:15]}" / "catalog.json"  # this command's own file, so what is in it is what this run read
    done = tool("ftk-start", "ftk_config.py", *settings, "--catalog", "", root=root)
    where.unlink(missing_ok=True)
    if not done.returncode:
        done = tool("org-catalog", "catalog.py", "collect", "--target-org", alias, "--config", str(config_path), "--fields", ",".join(objects(plan)),
                    "--refresh", "--out", str(where.parent), root=root)
    catalog = load(where)
    if done.returncode or catalog.get("status") != "ok" or not same((catalog.get("org") or {}).get("id"), org_id):
        why = catalog.get("status_note") if catalog.get("status") in ("partial", "no package") else ((done.stderr or "").strip().splitlines() or [""])[-1][:400] if done.returncode else ""
        print(f"The org could not be read, so nothing is ready to build{': ' + why.rstrip('.') if why else ''}. Check that {alias} is the right alias, sign in to it again with "
              f"`sf org login web --alias {alias}`, then run this again. An earlier read of the org is not used.")
        return 1
    bind(path, plan, catalog["org"])
    tool("ftk-start", "ftk_config.py", *settings, "--catalog", str(where), root=root)
    print(f"The org to build in: {(catalog.get('org') or {}).get('name')}, {alias}. Its components and fields were read from it: {where}")
    library = library_of(root, catalog.get("org") or {})
    if library is None:
        if (root / "_library" / "project" / "org-components.json").exists():
            print("The library in _library/ is another customer's, so it is not used: empty that folder.")
        print(f'For the reply: "{NO_LIBRARY}"')
        return 0
    age = tool("ftk-design-system", "org_components.py", "age", "--library", str(root / "_library"), root=root).stdout.strip()
    other = savedlibrary.elsewhere(library[0], org_id)
    lacks = [] if other else behind(catalog, *library)  # what another of the customer's orgs has says nothing of what this one lacks
    print(f'For the reply, about the component library: "{age}"')
    if other:
        print(f'"{other}. The build goes by the fields your org has now."')
    if lacks:
        more = f", and {len(lacks) - FEW} more" if len(lacks) > FEW else ""
        parts = " A component it lacks can be suggested for a form only after a refresh." if any(x.startswith(PART) for x in lacks) else ""
        print(f'"Your component library is behind your org: it does not have {", ".join(lacks[:FEW])}{more}. The build goes by the fields your org has now.{parts}"')
        print('The last line of the reply, once, after what the build will create; the build does not wait for its answer: "Do you want to refresh your component library?"')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", help="the project folder: the one with _forms/ in it")
    ap.add_argument("--form", required=True, help="the form's folder name under _forms/")
    ap.add_argument("--org", help="the org alias the person named")
    args = ap.parse_args(argv)
    return prepare(pathlib.Path(args.root).resolve(), args.form, args.org)


if __name__ == "__main__":
    sys.exit(main())
