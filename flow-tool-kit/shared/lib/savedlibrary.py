"""The org's component library as the working folder holds it now, and whether a plan was matched against an older one (issue 668).

A form's plan is matched against a saved copy of the library (org-components.json and fields.json). Two things went wrong live: the
library was refreshed into a new folder and the plan kept its old match, and the match was run again in a throwaway copy, so the
build question said a component did not fit that did. So:

    refresh   org_components.py build writes the changed files to --out and notes them beside the library it read (mark); every
              reader of that folder then reads the newest files (read). The library's own files are never overwritten, so the
              same refresh can run, and publish, again
    match     spec_plan.py writes the library's stamp into the plan (stamp: intake.library)
    compare   newer finds the saved library of the same title around a plan and says whether it is newer than that stamp;
              match_again runs spec_plan.py --rematch on that very plan file

    of_org    whether what it says is of one org, the one every path that reads or writes it is about: a change made in a sandbox went into the picture of production (issue 761)
    whose     known, same and verified say whether a library is the one a plan is for: a working folder can hold another customer's, and a
              title can be shared by two (issue 753)
    whole     a folder of changed files gets the rest of the library beside them, so nothing older is read in its place

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys

import orgrows
import siblings

INDEX, FIELDS, NOTE = "project/org-components.json", "project/fields.json", "refreshed.json"
HOPS = 5  # a refresh of a refresh in one chat


def _load(path: pathlib.Path) -> dict | None:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def base_of(folder) -> pathlib.Path:
    base = pathlib.Path(folder)
    return base.parent if base.name == "project" else base


def changed(index: dict | None) -> str:
    """When the library last changed (UTC, as the index writes it): its last refresh, or what a build added since."""
    return max(str((index or {}).get(k) or "") for k in ("last_refresh", "last_change"))


def read(folder) -> dict | None:
    """{index, fields, folders} of a library folder, the files of the refreshes noted beside it over its own; None with no index."""
    base = base_of(folder)
    index, fields, folders = _load(base / INDEX), _load(base / FIELDS), [base]
    if index is None:
        return None
    for _ in range(HOPS):
        note = _load(folders[0] / NOTE)
        newer = pathlib.Path(str(note.get("files"))) if note else None
        found = _load(newer / INDEX) if newer else None
        if found is None or newer in folders or found.get("title") != index.get("title") or changed(found) < changed(index):
            break  # none noted, a folder since emptied, or a library read again after that refresh
        index, fields, folders = found, _load(newer / FIELDS) or fields, [newer, *folders]
    return {"index": index, "fields": orgrows.marked(fields or {}, _objects(folders)), "folders": folders}


def _objects(folders) -> list | None:
    """The objects the last sync read, by the library's own list."""
    return next((doc["objects"] for f in folders for part in orgrows.FILES if isinstance((doc := _load(f / part) or {}).get("objects"), list)), None)


def parts(folder) -> set[str]:
    """The files of the library in one folder that are read from it, by their path."""
    return {f"project/{p.name}" for p in (base_of(folder) / "project").glob("*.json")}


def whole(out, written, folders) -> None:
    """Every part `out` did not just write, as `folders` (newest first) hold it: a folder used before, or one that says only what changed, gives no older part."""
    out, folders = pathlib.Path(out).resolve(), [base_of(f).resolve() for f in folders]
    for path in {p for f in folders for p in parts(f)} - set(written):
        source = next(f for f in folders if (f / path).exists())
        if source != out:
            (out / path).parent.mkdir(parents=True, exist_ok=True)
            (out / path).write_bytes((source / path).read_bytes())


def undone(base, out, written) -> list[str]:
    """What an earlier sync or build published and this one, compared with `base`, has as `base` has it: published again, or the artifact keeps the older change."""
    base, out = base_of(base).resolve(), pathlib.Path(out).resolve()
    again = {p for f in (read(base) or {"folders": []})["folders"] if f.resolve() not in (base, out) for p in (_load(f / "publish.json") or {}).get("write") or []}
    again = sorted(p for p in again - set(written) if (base / p).is_file())
    for path in again:
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        (out / path).write_bytes((base / path).read_bytes())
    return again


def free(home, name: str) -> pathlib.Path:
    """A folder of this name that holds nothing yet: name, name-2, name-3."""
    n, home = 1, pathlib.Path(home)
    while (at := home / (name if n == 1 else f"{name}-{n}")).exists():
        n += 1
    return at


def mark(folder, out) -> None:
    """Note beside the library in `folder` that its newest files are in `out`. The note takes the place of the one before it, so the fields
    an earlier refresh found go with it when this one wrote none (issue 689)."""
    base, out = base_of(folder), pathlib.Path(out).resolve()
    if out != base.resolve():
        now = read(base)
        if now and now["fields"] and not (out / FIELDS).exists() and now["fields"] != _load(base / FIELDS):
            (out / FIELDS).parent.mkdir(parents=True, exist_ok=True)
            (out / FIELDS).write_text(json.dumps(now["fields"], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (base / NOTE).write_text(json.dumps({"files": str(out)}) + "\n", encoding="utf-8")


def stamp(library: dict) -> dict:
    """What a plan keeps of the library it was matched against: when it last changed, and a digest of what is matched."""
    index = library.get("index") or {}
    seen = [index.get("components") or [], (library.get("fields") or {}).get("objects") or {}]
    return {"changed": changed(index), "of": sorted(_digest(x) for x in known(index)), "digest": hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()[:16]}


def _digest(org_id: str) -> str:
    return hashlib.sha256(org_id.encode()).hexdigest()[:12]


def known(index: dict | None) -> set[str]:
    """The orgs a library was read from, by the 15 characters of each Id: its customer's production and sandboxes."""
    index = index or {}
    ids = [(index.get("org") or {}).get("id"), (index.get("customer") or {}).get("production_org_id"), *(e.get("org_id") for e in index.get("environments") or [])]
    return {str(x)[:15] for x in ids if x}


def of_org(index: dict | None, org_id) -> bool:
    """Whether what a library says is said of this org: its last sync read it. One library serves production and every sandbox, and what it holds is what the last of them had, so each path that takes
    an org's fields from it, or puts something made in an org into it, asks this first. A library that says no org, or an org nobody named, is no."""
    last = str(((index or {}).get("org") or {}).get("id") or "")[:15]
    return bool(last) and last == str(org_id or "")[:15]


def of_another(index: dict | None) -> str:
    """What is said when it is not."""
    return f"Your org's component library was last synced with {str(((index or {}).get('org') or {}).get('name') or 'another org')[:120]}, not with this org"


def elsewhere(index: dict | None, org_id) -> str:
    """That sentence, for a reader that may know which org a form is for (org_id). "" when it is that org, and when nobody named one: what is said is then of the org that was read last, by its name."""
    return "" if not org_id or of_org(index, org_id) else of_another(index)


def same(plan: dict, index: dict | None) -> bool:
    """Whether this is the library the plan was matched against: its title, and an org in common where both say which orgs."""
    met = (plan.get("intake") or {}).get("library") or {}
    mine, theirs = set(met.get("of") or []), {_digest(x) for x in known(index)}
    return bool(met.get("title")) and met["title"] == (index or {}).get("title") and (not mine or not theirs or bool(mine & theirs))


def verified(plan: dict, index: dict | None) -> bool:
    """Whether a library is this plan's: the one it was matched against, or, matched against none yet, one read from the very org the form is for. A library that is only
    in the folder never is."""
    intake = plan.get("intake") or {}
    if (intake.get("library") or {}).get("title"):
        return same(plan, index)
    return bool(intake.get("org_id")) and str(intake["org_id"])[:15] in known(index)


def home(plan_path: pathlib.Path) -> pathlib.Path:
    """The working folder a plan is in: the one that holds its _forms/, else the plan's own."""
    form = pathlib.Path(plan_path).resolve().parent
    return form.parent.parent if form.parent.name == "_forms" else form


def called(plan_path: pathlib.Path, folder) -> str:
    """A library folder as the plan names it: from its working folder, and "" outside it (the plan goes onto the canvas, a path on a
    person's machine never does)."""
    base = base_of(folder)
    for place in [base] if base.is_absolute() else [pathlib.Path(plan_path).resolve().parent / base, home(plan_path) / base, base]:
        if (place / INDEX).exists() and place.resolve().is_relative_to(home(plan_path)):
            return str(place.resolve().relative_to(home(plan_path)))
    return ""


def places(plan_path: pathlib.Path, plan: dict) -> list[pathlib.Path]:
    """The library folders a plan can mean: the one its spec named, and every one in the working folder that holds its _forms/."""
    root = home(plan_path)
    named = ((plan.get("intake") or {}).get("library") or {}).get("folder")
    found = [root / named] if named else []
    for pattern in (f"*/{INDEX}", f"*/*/{INDEX}"):
        found += [p.parent.parent for p in sorted(root.glob(pattern))]
    return list(dict.fromkeys(base_of(p).resolve() for p in found))


def newer(plan_path: pathlib.Path, plan: dict) -> dict | None:
    """The saved library, when this plan was matched against an older one: {folder, index, fields}. None when the plan met no library, is
    built already (a rebuild asks no reuse), the person said not now, or the newest saved copy is the one it was matched against."""
    intake = plan.get("intake") or {}
    met = intake.get("library")
    if not isinstance(met, dict) or not met.get("title") or intake.get("library_declined") or (plan.get("build") or {}).get("template_id"):
        return None
    saved = [(p, lib) for p in places(plan_path, plan) if (lib := read(p)) and same(plan, lib["index"])]
    if not saved:
        return None
    folder, library = max(saved, key=lambda x: (changed(x[1]["index"]), bool(x[1]["fields"])))  # a refresh's own folder may hold no fields.json
    now = stamp(library)
    if met.get("digest") == now["digest"] or met.get("changed") and now["changed"] <= met["changed"]:
        return None  # a plan from before the stamp cannot say, so it is matched again
    return {"folder": folder, **library}


def match_again(skill_dir, plan_path: pathlib.Path, folder) -> tuple[bool, str]:
    """spec_plan.py --rematch on this plan file, in place: (done, what it printed). Its command is in the words when it could not run."""
    try:
        script = pathlib.Path(siblings.find(str(skill_dir), "form-design", subdir="scripts", markers=["spec_plan.py"], env="FORM_DESIGN_SCRIPTS")) / "spec_plan.py"
    except siblings.NotFound as why:
        return False, str(why)
    command = [sys.executable, str(script), str(pathlib.Path(plan_path).resolve().parent), "--rematch", str(folder)]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode:
        return False, f"{(done.stderr or done.stdout).strip()[-400:]}\nRun: {' '.join(command)}"
    return True, done.stdout.strip()
