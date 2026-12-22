#!/usr/bin/env python3
"""Report the design-system kits this plugin ships, decide whether to install, update or leave the person's copy, and
prepare a kit for publishing to their Design System artifact.

    python3 ds_install.py status [--config flow-tool-kit.json]
    python3 ds_install.py decide --kit ftk-forms [--listing <file> | --no-listing] [--config flow-tool-kit.json] [--wanted]
                                 [--verdict current|older|not-checked]
    python3 ds_install.py prepare --kit ftk-forms --out <dir> [--surface code|chat] [--update <link> [--existing <file>]]
    python3 ds_install.py prepare --kit site-blocks --kits-dir <sites-start> --out <dir> --forms-url <FlowToolKit Forms link>

decide settles one kit: a canvas never needs a design system, so nothing is installed unless the
person wants to use the design system themselves (--wanted), and a copy that exists is updated in place, never a second
one. Its copies are the link in flow-tool-kit.json and the --listing entries (the person's artifacts, saved as a JSON
list of {"url", "title", "type", "updated_at"}) titled FlowToolKit Forms (or FlowToolKit Site Blocks), of the Design
System type when the entry names a type, and with that kit's namespace (FTK or SB, from its project/design-system.json)
when the entry carries one. Several: the newest is used and the rest are named, never deleted. It prints the action
(nothing, ask-link, install, check, reuse or update), the copy to use and the line to tell the person.

prepare --update <link> plans the same files for publishing into that existing artifact, same link; --existing (the
copy's own file list, one path per line) adds the files the kit no longer has, to remove in the first call.

Each plugin ships its one design system in its own design-system/ folder (the plugin design system Claude Desktop
reads): FlowToolKit Forms in Flow Tool Kit, FlowToolKit Site Blocks in Flow Tool Kit (Sites). Beside it, one skill holds
kits.json, the kit's version and content checksum: ftk-design-system here, sites-start in Flow Tool Kit (Sites). Nothing
is downloaded or attached. Both are found with ../../shared/lib/siblings.py: the kits.json skill as `ftk-design-system/` or
`<plugin>:ftk-design-system/` (--kits-dir or $FTK_DESIGN_SYSTEMS_DIR points at another one, such as the sites-start
skill for Site Blocks), the design-system folder from it with forms_dir ($FTK_DESIGN_SYSTEM_DIR points at another one).

status prints, per kit, the version this plugin ships, whether its files match kits.json, and the kit_version saved in
flow-tool-kit.json for the person's installed design system, with what to do when that one is older.

prepare copies the kit's files into <dir>/project/ (each plugin's design-system/ folder holds every file its kit
publishes, the libraries and package photos included), fills in the link to the person's FlowToolKit Forms system where Site Blocks
needs it, stamps the index (project/design-system.json) with the time of this install, and writes
<dir>/install-plan.json: the files to send, in batches the Artifact tool accepts (255 paths a call from Claude Code, 16
from chat), each batch under 15 MiB, with the index alone in the last call, and the kit_version to save in
flow-tool-kit.json. The skill folder may be read-only: files are copied by content, never with their permissions.

Every file, images included, is published at its path under project/: the components' previews and the Site Blocks
bundle load pictures by those relative paths.

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(SKILL_DIR)), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path.insert(0, _SHARED_LIB)
import siblings  # noqa: E402

LIBRARY = "ftk-design-system"
KITS_ENV = "FTK_DESIGN_SYSTEMS_DIR"
CONFIG_KEYS = {"ftk-forms": "forms", "site-blocks": "site_blocks"}
KITS = {"ftk-forms": "FlowToolKit Forms", "site-blocks": "FlowToolKit Site Blocks"}
PLUGINS = {"ftk-forms": "Flow Tool Kit", "site-blocks": "Flow Tool Kit (Sites)"}  # the plugin that ships each kit
HOMES = {"ftk-forms": "ftk-design-system", "site-blocks": "sites-start"}  # the skill that holds its kits.json
FORMS_URL_PLACEHOLDER = "__FTK_FORMS_DESIGN_SYSTEM_URL__"
INDEX = "project/design-system.json"
TEXT_EXT = {".md", ".html", ".js", ".css", ".json", ".ts", ".txt"}
BATCH = {"code": 255, "chat": 16}
MAX_FILE = 15 * 1024 * 1024
MAX_CALL = 15 * 1024 * 1024


class InstallError(ValueError):
    """A kit or option that cannot be installed as given."""


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def kits_root(given: str | None = None, skill_dir: str = SKILL_DIR) -> str:
    """The folder holding kits.json: --kits-dir, else $FTK_DESIGN_SYSTEMS_DIR, else the ftk-design-system skill beside
    this one, in any install layout. The kit's design-system/ folder is found from it (forms_dir)."""
    if given:
        return os.path.abspath(given)
    try:
        return siblings.kits_home(skill_dir, env=KITS_ENV)
    except siblings.NotFound as missing:
        raise InstallError(str(missing))


def _copy_tree(src: str, dst: str) -> None:
    """Copy file contents only (copyfile, not copy2): the kit may be mounted read-only, and copied permission bits would
    make the stamped index and the filled-in Forms link unwritable."""
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "__pycache__"]
        for name in filenames:
            if name.startswith("."):
                continue
            source = os.path.join(dirpath, name)
            target = os.path.join(dst, os.path.relpath(source, src))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(source, target)


def _files(root: str) -> list[str]:
    found = []
    for dirpath, _dirs, filenames in os.walk(os.path.join(root, "project")):
        for name in filenames:
            found.append(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
    return sorted(found)


def batches(paths: list[str], root: str, per_call: int) -> list[list[str]]:
    """Group paths into calls of at most per_call paths and MAX_CALL bytes."""
    out, current, size = [], [], 0
    for path in paths:
        bytes_ = os.path.getsize(os.path.join(root, path))
        if bytes_ > MAX_FILE:
            raise InstallError(f"{path} is {bytes_} bytes; a design system file must be 15 MiB or less")
        if current and (len(current) >= per_call or size + bytes_ > MAX_CALL):
            out.append(current)
            current, size = [], 0
        current.append(path)
        size += bytes_
    if current:
        out.append(current)
    return out


def load_meta(kits_dir: str) -> dict:
    """kits.json beside the kits: each kit's version and content checksum."""
    path = os.path.join(kits_dir, "kits.json")
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as exc:
        raise InstallError(f"Cannot read the kits' kits.json at {path}: {exc}")


def kit_dir(kits_dir: str, kit: str) -> str | None:
    """The folder holding the kit's files: the design-system/ folder of the plugin whose kits.json is in kits_dir."""
    return siblings.forms_dir(kits_dir)


def _kit_hashes(kits_dir: str, kit: str) -> dict:
    """{path as an account's copy publishes it: sha256} for every file of the kit, the paths kits.json checksums."""
    hashes = {}
    for path, full in siblings.kit_files(kits_dir, kit).items():
        with open(full, "rb") as handle:
            hashes[path] = hashlib.sha256(handle.read()).hexdigest()
    return hashes


def kit_intact(kits_dir: str, kit: str, entry: dict) -> bool:
    """True when the kit's files hash to kits.json's content checksum (sha256 over sorted 'path<TAB>sha256' lines)."""
    hashes = _kit_hashes(kits_dir, kit)
    if not hashes:
        return False
    lines = "".join(f"{p}\t{hashes[p]}\n" for p in sorted(hashes))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest() == entry.get("content_sha256")


def status(kits_dir: str | None = None, config: str | None = None, meta: dict | None = None) -> list[dict]:
    """One row per kit: the version this plugin ships, whether its files are whole, and the installed design system's."""
    kits_dir = kits_root(kits_dir)
    meta = meta or load_meta(kits_dir)
    systems = {}
    if config and os.path.isfile(config):
        with open(config, encoding="utf-8") as handle:
            systems = (json.load(handle).get("design_systems") or {})
    rows = []
    for kit, entry in meta["kits"].items():
        installed = systems.get(CONFIG_KEYS[kit]) or {}
        row = {"kit": kit, "ships": entry["version"], "path": kit_dir(kits_dir, kit),
               "installed": installed.get("kit_version") if installed.get("url") else None,
               "installed_url": installed.get("url")}
        row["bundled"] = ("ok" if kit_intact(kits_dir, kit, entry) else
                          f"damaged: its files differ from kits.json; reinstall or update the {PLUGINS.get(kit, 'Flow Tool Kit')} plugin")
        row["design_system"] = ("not installed" if not row["installed_url"] else
                                "ok" if row["installed"] == row["ships"] else
                                f"installed {row['installed'] or 'unknown version'}, plugin ships {row['ships']}: "
                                "offer to update it in place, same link (decide), never a second copy")
        rows.append(row)
    return rows


DESIGN_SYSTEM_TYPE = "design system"
NAMESPACES = {"ftk-forms": "FTK", "site-blocks": "SB"}
VERDICTS = ("current", "older", "not-checked")
TIME_KEYS = ("updated_at", "updatedAt", "modified_at", "created_at", "createdAt")


def _words(value) -> str:
    return " ".join(str(value or "").replace("-", " ").replace("_", " ").replace("/", " ").casefold().split())


def _link(item: dict) -> str | None:
    return item.get("url") or item.get("link") or item.get("id")


def _when(item: dict) -> str:
    """The entry's newest known time, as ISO text (compares in order); an entry with none sorts as the oldest."""
    return next((str(item[k]) for k in TIME_KEYS if item.get(k)), "")


def is_copy(kit: str, item: dict) -> bool:
    """A listed artifact is this kit's copy: its title, and its type and namespace when the entry names them."""
    if not isinstance(item, dict) or not _link(item) or _words(item.get("title")) != _words(KITS[kit]):
        return False
    kind = _words(item.get("type") or item.get("type_slug") or item.get("type_url"))
    if kind and DESIGN_SYSTEM_TYPE not in kind:
        return False  # a canvas (Design type) titled the same is not the design system
    return not item.get("namespace") or str(item["namespace"]).upper() == NAMESPACES[kit]


def decide(kit: str, listing: list | None = None, config_url: str | None = None, wanted: bool = False,
           verdict: str | None = None) -> dict:
    """What to do about one kit's design system in the person's account. listing None: the account could not be listed.

    Never a second copy: a copy found by link or listing is checked, then reused or updated in place. An install only when
    the person wants to use the design system themselves and none exists. A canvas needs none of it."""
    if kit not in KITS:
        raise InstallError(f"Unknown kit {kit!r}; use one of {', '.join(KITS)}")
    if verdict is not None and verdict not in VERDICTS:
        raise InstallError(f"verdict must be one of {', '.join(VERDICTS)}")
    title = KITS[kit]
    found = sorted((i for i in listing or [] if is_copy(kit, i)), key=_when, reverse=True)
    links = list(dict.fromkeys(_link(i) for i in found))
    if config_url and config_url not in links:
        links.append(config_url)  # saved earlier: renamed, or not in this listing; still a copy, never a reason to install
    use, others = (links[0] if links else None), links[1:]
    row = {"kit": kit, "title": title, "use": use, "others": others}
    if not wanted:
        return {**row, "action": "nothing",
                "say": "" if not links else f"Your {title} design system stays as it is: the canvas carries this plugin's own files."}
    if not links:
        if listing is None:
            return {**row, "action": "ask-link",
                    "say": f"I can't see your claude.ai artifacts from this session, so I can't check for an existing copy myself."}
        return {**row, "action": "install", "say": f"You have no {title} design system yet, so I'll install one."}
    several = (f" You have {len(links)} copies; I'm using the newest, {use}. The others stay as they are: "
               + ", ".join(others) + ". Say which to delete, by link, and I'll delete only those.") if others else ""
    if verdict is None:
        return {**row, "action": "check", "say": f"Checking your {title} design system, {use}, against this plugin's files." + several}
    if verdict == "current":
        return {**row, "action": "reuse", "say": f"Your {title} design system is current: {use}." + several}
    return {**row, "action": "update",
            "say": f"Your {title} design system is older than this plugin's, so I'll update it in place: same link, {use}." + several}


def read_existing(path: str) -> list[str]:
    """The copy's own file list: one path per line, or a JSON list. Paths are kept as published (project/...)."""
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    try:
        items = json.loads(text)
    except ValueError:
        items = text.splitlines()
    return sorted({str(p).strip().lstrip("/") for p in items if str(p).strip()})


def prepare(kit: str, out: str, kits_dir: str | None = None, surface: str = "code",
            forms_url: str | None = None, title: str | None = None, meta: dict | None = None,
            update: str | None = None, existing: list | None = None) -> dict:
    if kit not in KITS:
        raise InstallError(f"Unknown kit {kit!r}; use one of {', '.join(KITS)}")
    if surface not in BATCH:
        raise InstallError("surface must be code or chat")
    kits_dir = kits_root(kits_dir)
    if meta is None and os.path.isfile(os.path.join(kits_dir, "kits.json")):
        meta = load_meta(kits_dir)
    if meta is not None and kit not in (meta.get("kits") or {}):
        raise InstallError(f"{KITS[kit]} is not the design system this plugin ships: {KITS[kit]} ships in "
                           f"{PLUGINS[kit]}; pass that plugin's {HOMES[kit]} skill folder as --kits-dir")
    own = kit_dir(kits_dir, kit)
    if not own or not os.path.isdir(own):
        raise InstallError(f"Kit files not found for {kit}: install the whole {PLUGINS[kit]} plugin, which ships it in "
                           f"its design-system folder, or pass --kits-dir")
    kit_version = ((meta or {}).get("kits") or {}).get(kit, {}).get("version")
    project = os.path.join(out, "project")
    if os.path.exists(project):
        raise InstallError(f"{project} already exists; use an empty folder")

    _copy_tree(own, project)

    placeholders = []
    for path in _files(out):
        if os.path.splitext(path)[1] not in TEXT_EXT:
            continue
        full = os.path.join(out, path)
        with open(full, encoding="utf-8") as handle:
            text = handle.read()
        if FORMS_URL_PLACEHOLDER in text:
            placeholders.append(path)
            with open(full, "w", encoding="utf-8") as handle:
                handle.write(text.replace(FORMS_URL_PLACEHOLDER, forms_url or ""))
    if placeholders and not forms_url:
        raise InstallError(
            f"{kit} links to the person's FlowToolKit Forms system: install Forms first and pass --forms-url"
        )

    with open(os.path.join(out, INDEX), encoding="utf-8") as handle:
        index = json.load(handle)
    paths = [p for p in _files(out) if p != INDEX]
    extra = {
        "kit_version": kit_version,
        "files": len(paths) + 1,
        "bytes": sum(os.path.getsize(os.path.join(out, p)) for p in paths + [INDEX]),
        "batches": batches(paths, out, BATCH[surface]),
    }
    if update:  # the same artifact, same link: publish into it, and remove what the kit no longer has
        shipped = set(paths) | {INDEX}
        extra.update({"action": "update", "artifact": update,
                      "remove": None if existing is None else [p for p in existing if p.startswith("project/") and p not in shipped]})
    else:
        extra["action"] = "install"
    return _finish(kit, out, index, title, surface, placeholders, extra)


def _finish(kit: str, out: str, index: dict, title: str | None, surface: str, placeholders: list, extra: dict) -> dict:
    """Stamp and write the index, then write install-plan.json."""
    index_path = os.path.join(out, INDEX)
    stamp = now()
    index["createdOnFiles"] = {"v": 1, "at": stamp}
    index.pop("convertedFrom", None)
    index["title"] = title or KITS[kit]
    done = "Updated {} in place" if extra.get("action") == "update" else "Installed {}"
    index["lastChange"] = {"by": "Claude", "at": stamp, "via": "Claude Code" if surface == "code" else "claude.ai chat",
                           "note": done.format(index["title"]) + " from the Flow Tool Kit plugin"}
    with open(index_path, "w", encoding="utf-8") as handle:
        json.dump(index, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    plan = {
        "kit": kit,
        "title": index["title"],
        "surface": surface,
        "root": os.path.abspath(out),
        **extra,
        "last_call": [INDEX],
        "forms_url_filled_in": placeholders,
    }
    with open(os.path.join(out, "install-plan.json"), "w", encoding="utf-8") as handle:
        json.dump(plan, handle, indent=2)
        handle.write("\n")
    return plan


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--config", default="flow-tool-kit.json")
    s.add_argument("--kits-dir", help="the skill folder holding kits.json (default: the ftk-design-system skill; "
                                      "Flow Tool Kit (Sites)' sites-start for Site Blocks)")
    d = sub.add_parser("decide")
    d.add_argument("--kit", required=True, choices=sorted(KITS))
    d.add_argument("--listing", help="the person's artifacts, saved as a JSON list of {url, title, type, updated_at}")
    d.add_argument("--no-listing", action="store_true", help="the account could not be listed in this session")
    d.add_argument("--config", default="flow-tool-kit.json")
    d.add_argument("--wanted", action="store_true", help="the person wants to use the design system themselves")
    d.add_argument("--verdict", choices=VERDICTS, help="check_copy.py's verdict on the copy decide named")
    p = sub.add_parser("prepare")
    p.add_argument("--kit", required=True, choices=sorted(KITS))
    p.add_argument("--out", required=True, help="an empty folder; chat: the system's own folder")
    p.add_argument("--surface", default="code", choices=sorted(BATCH))
    p.add_argument("--forms-url", help="the person's FlowToolKit Forms link (Site Blocks needs it)")
    p.add_argument("--title")
    p.add_argument("--kits-dir", help="the skill folder holding kits.json (default: the ftk-design-system skill; "
                                      "Flow Tool Kit (Sites)' sites-start for Site Blocks)")
    p.add_argument("--update", metavar="LINK", help="the existing copy to update in place (same link), from decide")
    p.add_argument("--existing", help="the existing copy's file list, one path per line, to remove what the kit no longer has")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "status":
            for row in status(a.kits_dir, a.config):
                print(f"{row['kit']}: plugin ships {row['ships']}; bundled kit {row['bundled']}; "
                      f"design system {row['design_system']}")
            return 0
        if a.cmd == "decide":
            return _print_decision(a)
        plan = prepare(a.kit, a.out, a.kits_dir, a.surface, a.forms_url, a.title, update=a.update,
                       existing=read_existing(a.existing) if a.existing else None)
    except (InstallError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    where = f"into {plan['artifact']} (same link)" if plan["action"] == "update" else "to a new artifact"
    print(f"{plan['title']}: {plan['files']} files, {plan['bytes'] // 1024} KB, {where}, "
          f"{len(plan['batches'])} call(s) then the index, kit {plan.get('kit_version') or 'unstamped'}. "
          f"Plan: {os.path.join(a.out, 'install-plan.json')}")
    if plan["action"] == "update":
        print("remove in the first call: " + (", ".join(plan["remove"]) or "nothing") if plan["remove"] is not None else
              "files the kit no longer has: not checked (no --existing), so none are removed")
    return 0


def _print_decision(a) -> int:
    if a.listing and a.no_listing:
        raise InstallError("give --listing or --no-listing, not both")
    listing = None
    if a.listing:
        with open(a.listing, encoding="utf-8") as handle:
            listing = json.load(handle)
        if isinstance(listing, dict):
            listing = listing.get("artifacts") or listing.get("items") or []
    # no --listing: treated as not listed, so a missing listing can never lead to a second copy
    url = None
    if a.config and os.path.isfile(a.config):
        with open(a.config, encoding="utf-8") as handle:
            url = ((json.load(handle).get("design_systems") or {}).get(CONFIG_KEYS[a.kit]) or {}).get("url")
    row = decide(a.kit, listing, url, a.wanted, a.verdict)
    print(f"action: {row['action']}")
    if row["use"]:
        print(f"use: {row['use']}")
    if row["others"]:
        print("others, kept: " + ", ".join(row["others"]))
    if row["say"]:
        print("say: " + row["say"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
