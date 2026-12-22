#!/usr/bin/env python3
"""Say whether a person's installed copy of a Flow Tool Kit design system is the one this plugin ships, from its files.

    python3 check_copy.py --kit ftk-forms                                        the files to read from each copy
    python3 check_copy.py --kit ftk-forms --copy <folder> [--copy <folder> ...]  compare what was read
    python3 check_copy.py --kit site-blocks --kits-dir <sites-start> [...]       the same for Flow Tool Kit (Sites)

A copy's title, date, README and tokens prove nothing: an older copy can share them all and still draw with an older
component bundle. Read the listed files of each copy (one Artifact read with all the paths, saved below a folder of its
own, at their published paths), then compare. Every file found in the folder is compared by its sha256, so a full read
of the copy gives a full check.

Verdicts, one line per copy:
    current      every listed file was read, and every file read is the shipped one. The kit_version to save is printed
    older        a file differs from the shipped one (an older install, or one changed by hand). No kit_version is printed
    not checked  nothing differs, but a listed file was not read. No kit_version is printed

kit_version goes into flow-tool-kit.json only when this prints it. Exit codes: 0 a copy is current, 1 none is, 2 the
check could not run. Reads only. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
_SHARED_LIB = SKILL.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import siblings  # noqa: E402

KITS_ENV = "FTK_DESIGN_SYSTEMS_DIR"
INDEX = "project/design-system.json"      # stamped with the time of each install, so it never matches
FORMS_URL = b"__FTK_FORMS_DESIGN_SYSTEM_URL__"  # filled in with the person's Forms link when Site Blocks is installed
CONFIG_KEY = {"ftk-forms": "forms", "site-blocks": "site_blocks"}


class CheckError(ValueError):
    """The shipped kit cannot be compared with."""


def find_kits(given: str | None) -> pathlib.Path:
    """The folder holding kits.json: --kits-dir (Flow Tool Kit (Sites)' sites-start skill for Site Blocks), else the
    ftk-design-system skill beside this one in any install layout. The kit is the design-system/ folder of the plugin
    whose kits.json that is, found from it (siblings.forms_dir)."""
    if given:
        return pathlib.Path(given)
    try:
        return pathlib.Path(siblings.kits_home(str(SKILL), env=KITS_ENV))
    except siblings.NotFound as missing:
        raise CheckError(str(missing))


def tree(folder: pathlib.Path) -> dict:
    """Every file below folder, by its path there."""
    return {p.relative_to(folder).as_posix(): p for p in sorted(folder.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and not any(part.startswith(".") for part in p.relative_to(folder).parts)}


def kit_tree(kits: pathlib.Path, kit: str) -> dict:
    """Every file of the plugin's own kit, by the path an install publishes it at (project/...)."""
    return {p: pathlib.Path(f) for p, f in siblings.kit_files(str(kits), kit).items()}


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kit_meta(kits: pathlib.Path, kit: str) -> dict:
    """The kit's entry in kits.json, once its files are known to be the ones kits.json describes."""
    try:
        entries = json.loads((kits / "kits.json").read_text())["kits"]
    except (OSError, ValueError, KeyError) as exc:
        raise CheckError(f"the kits' kits.json could not be read in {kits}: {exc}")
    if kit not in entries:
        raise CheckError(f"{kits / 'kits.json'} names no {kit}: each plugin ships one design system (Site Blocks in Flow "
                         "Tool Kit (Sites)); pass the folder of the skill that holds its kits.json as --kits-dir")
    entry = entries[kit]
    files = kit_tree(kits, kit)
    if not files:
        raise CheckError(f"the plugin's own {kit} files were not found: update or reinstall the Flow Tool Kit plugin first")
    lines = "".join(f"{path}\t{sha256(full)}\n" for path, full in sorted(files.items()))
    if hashlib.sha256(lines.encode()).hexdigest() != entry.get("content_sha256"):
        raise CheckError(f"the plugin's own {kit} files differ from kits.json: update or reinstall the Flow Tool Kit plugin first")
    return entry


def shipped(kits: pathlib.Path, kit: str) -> dict:
    """The files an install of this kit publishes, by their published path."""
    files = {p: f for p, f in kit_tree(kits, kit).items() if p.startswith("project/")}
    files.pop(INDEX, None)
    return files


def listed(files: dict) -> list[str]:
    """What every design draws with and is written from: the files at the top of the system, its component bundle and its
    libraries. A card or a photo is compared when it was read, and never has to be."""
    return [p for p in files if p.rsplit("/", 1)[0] in ("project", "project/components", "project/components/lib")]


def same(ours: pathlib.Path, theirs: pathlib.Path) -> bool:
    a, b = ours.read_bytes(), theirs.read_bytes()
    if a == b or FORMS_URL not in a:
        return a == b
    parts = a.split(FORMS_URL)
    if len(b) < len(a) - len(FORMS_URL) * (len(parts) - 1) or not (b.startswith(parts[0]) and b.endswith(parts[-1])):
        return False
    # The link is the same wherever it was filled in: read it from the first place, then compare the whole file
    end = b.find(parts[1], len(parts[0])) if parts[1] else len(b)
    return end >= 0 and a.replace(FORMS_URL, b[len(parts[0]):end]) == b


def compare(files: dict, copy: pathlib.Path) -> dict:
    read = {p: f for p, f in tree(copy).items() if p in files}
    differ = [p for p, f in read.items() if not same(files[p], f)]
    unread = [p for p in listed(files) if p not in read]
    verdict = "older" if differ else "not checked" if unread else "current"
    return {"copy": str(copy), "verdict": verdict, "read": len(read), "of": len(files), "differ": differ, "unread": unread}


def named(paths: list, most: int = 8) -> str:
    return ", ".join(paths[:most]) + (f" and {len(paths) - most} more" if len(paths) > most else "")


def line(row: dict, title: str, version: str) -> str:
    count = f"{row['read']} of {row['of']} files compared"
    if row["verdict"] == "current":
        return f"{row['copy']}: current, {title} {version} ({count}, all the same). kit_version to save: {version}"
    if row["verdict"] == "older":
        return (f"{row['copy']}: older or changed, not {title} {version} ({count}, {len(row['differ'])} differ: {named(row['differ'])}). "
                "Save no kit_version. Offer to install the shipped one")
    return (f"{row['copy']}: not checked ({count}, not read: {named(row['unread'])}). Never call it current and save no kit_version; "
            "read those files and run this again")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kit", required=True, choices=sorted(CONFIG_KEY))
    ap.add_argument("--copy", action="append", default=[], help="a folder holding one copy's files at their published paths; repeat for more copies")
    ap.add_argument("--kits-dir", help="the skill folder holding kits.json (default: the plugin's ftk-design-system skill; "
                                       "Flow Tool Kit (Sites)' sites-start for Site Blocks)")
    args = ap.parse_args(argv)
    try:
        kits = find_kits(args.kits_dir)
        entry = kit_meta(kits, args.kit)
        files = shipped(kits, args.kit)
        missing = [c for c in args.copy if not pathlib.Path(c).is_dir()]
        if missing:
            raise CheckError("no such folder: " + ", ".join(missing))
    except CheckError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    title, version = entry["title"], entry["version"]
    if not args.copy:
        print(f"This plugin ships {title} {version}. Read these from each copy, in one call, into a folder of its own:")
        print("\n".join(listed(files)))
        return 0
    rows = [compare(files, pathlib.Path(c)) for c in args.copy]
    for row in rows:
        print(line(row, title, version))
    current = [r for r in rows if r["verdict"] == "current"]
    if len(rows) > 1:
        print(f"{len(current)} of {len(rows)} copies current. Tell the person which, by link, and offer to tidy up the rest; delete none "
              "without a yes that names it.")
    return 0 if current else 1


if __name__ == "__main__":
    sys.exit(main())
