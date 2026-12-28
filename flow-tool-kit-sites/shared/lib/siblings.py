"""Find another skill of the same plugin, whatever its folder is called where the plugin is installed.

A skill that uses a sibling skill's files in place (never a copy) finds the sibling's folder with ``find``. The
places the plugin runs name the skill folders differently:

* Claude Code and claude.ai chat with plugins: ``<plugins folder>/<skill>/``, for example ``.../form-migrate/``;
* claude.ai chat in some organizations: ``/mnt/skills/plugins/<plugin name>:<skill>/``, for example
  ``.../flow-tool-kit:form-migrate/``, where the plugin name is whatever the plugin was uploaded as.

So a sibling is the folder in the same parent named ``<skill>`` or ``<anything>:<skill>``. When several match, the
one with this skill's own plugin prefix wins, then the plain name, then the rest in name order. An environment
variable, when the caller names one and it is set, is tried first and points straight at the folder wanted.

    import siblings
    scripts = siblings.find(SKILL_DIR, "form-migrate", subdir="scripts",
                            markers=["formassembly_api.py"], env="FORM_MIGRATE_SCRIPTS")

From a shell, in a skill folder, it prints the sibling's folder (this file is in the plugin's one shared folder):

    python3 ../../shared/lib/siblings.py build-form-component --subdir scripts

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys


class NotFound(Exception):
    """No folder for the sibling skill: the message says where it looked and how to fix it."""


def _prefix(folder_name: str) -> str | None:
    return folder_name.rsplit(":", 1)[0] if ":" in folder_name else None


def candidates(skill_dir: str, name: str) -> list[str]:
    """The sibling folders named ``name`` or ``<anything>:name`` beside skill_dir, best first."""
    skill_dir = os.path.abspath(skill_dir)
    parent = os.path.dirname(skill_dir)
    own_prefix = _prefix(os.path.basename(skill_dir))
    try:
        entries = sorted(os.listdir(parent))
    except OSError:
        return []
    found = [e for e in entries if (e == name or e.rsplit(":", 1)[-1] == name and ":" in e)
             and os.path.isdir(os.path.join(parent, e))]

    def rank(entry: str) -> tuple:
        return (0 if own_prefix is not None and _prefix(entry) == own_prefix else 1 if entry == name else 2, entry)

    return [os.path.join(parent, e) for e in sorted(found, key=rank)]


def find(skill_dir: str, name: str, subdir: str = "", markers: list[str] | tuple = (), env: str | None = None) -> str:
    """The folder ``subdir`` of the sibling skill ``name`` that holds every one of ``markers``.

    ``env``, when set in the environment, names that folder directly and is tried first."""
    tried = []
    places = []
    if env and os.environ.get(env):
        places.append(os.environ[env])
    places += [os.path.join(c, subdir) if subdir else c for c in candidates(skill_dir, name)]
    for place in places:
        if os.path.isdir(place) and all(os.path.exists(os.path.join(place, m)) for m in markers):
            return os.path.abspath(place)
        tried.append(place)
    parent = os.path.dirname(os.path.abspath(skill_dir))
    looked = ", ".join(tried) if tried else "no folder named %s or <plugin>:%s in %s" % (name, name, parent)
    hint = " or set %s to its %s folder" % (env, subdir or "skill") if env else ""
    raise NotFound("The %s skill was not found beside this one (looked at: %s). Install the whole Flow Tool Kit "
                   "plugin, which ships %s with this skill%s." % (name, looked, name, hint))


def version_line(root: str | None = None) -> str:
    """The plugin's name and version in one short line, said once in a chat's first reply: a round nobody could tie to a release was
    tested on the wrong one (issue 705). root: the plugin's folder; by default the one this shared folder is in."""
    root = root or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        with open(os.path.join(root, ".claude-plugin", "plugin.json"), encoding="utf-8") as handle:
            own = json.load(handle)
        return "%s, version %s." % (own.get("displayName") or own["name"], own["version"])
    except (OSError, ValueError, KeyError):
        return "Flow Tool Kit, version not known: its plugin.json is not here."


def _release(name: str) -> tuple | None:
    return tuple(int(x) for x in name.split(".")) if name.replace(".", "").isdigit() and "." in name else None


def newer_version(folder: str | None = None, root: str | None = None) -> str:
    """One line for the person when this chat and the plugin's files are of two versions, else "" (issue 440). Two things can be seen, and nothing else is claimed:
    in Claude Code each version has a folder of its own, so a newer one stands beside this one; in chat, `folder` is the working folder, where the version that wrote there before is kept."""
    root = root or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    mine = version_line(root).rstrip(".").rpartition(" ")[2]
    if _release(mine) is None:
        return ""
    if os.path.basename(root) == mine:
        beside = [v for v in (os.listdir(os.path.dirname(root))) if (_release(v) or ()) > _release(mine) and os.path.isfile(os.path.join(os.path.dirname(root), v, ".claude-plugin", "plugin.json"))]
        if beside:
            return "This chat runs version %s of the Flow Tool Kit plugin, and version %s is on this computer. A new chat runs the newer one." % (mine, max(beside, key=_release))
    if not folder:
        return ""
    kept, before = os.path.join(str(folder), "plugin-version.txt"), ""
    try:
        with open(kept, encoding="utf-8") as handle:
            before = handle.read().strip()
    except OSError:
        pass
    if before != mine:
        try:
            os.makedirs(str(folder), exist_ok=True)
            with open(kept, "w", encoding="utf-8") as handle:
                handle.write(mine + "\n")
        except OSError:
            pass  # a folder that cannot be written never stops a command
    if _release(before) is None or before == mine:
        return ""
    return "The Flow Tool Kit plugin went from version %s to %s while this chat was open. A new chat that starts with this canvas's link runs the new one from its first step." % (before, mine)


# ---- the plugin's design system: its own design-system/ folder, beside its skills/ ----
# Each plugin keeps exactly one design system there (the layout Claude Desktop reads as a plugin design system):
# FlowToolKit Forms in Flow Tool Kit, FlowToolKit Site Blocks in Flow Tool Kit (Sites). Found from any skill folder:
# $FTK_DESIGN_SYSTEM_DIR, else <skill>/../../design-system, else, where skills sit side by side as <plugin>:<skill>
# folders, a sibling <plugin>:design-system or design-system folder. An account's copy publishes each file under
# project/, and kits.json checksums it as project/<its path here> (kit_files).
FORMS_ENV = "FTK_DESIGN_SYSTEM_DIR"
FORMS_FOLDER = "design-system"
FORMS_MARKERS = ("README.md", "design-system.json")
KITS_MARKER = "kits.json"  # beside the kits: each kit's version and checksum, in the skill that holds the files about them
KITS_HOMES = ("ftk-design-system", "sites-start")  # that skill in Flow Tool Kit, and in Flow Tool Kit (Sites)
_SKIP = {"__pycache__", ".DS_Store"}


def forms_places(skill_dir: str | None) -> list[str]:
    """Where the Forms folder may be, best first."""
    places = [os.environ[FORMS_ENV]] if os.environ.get(FORMS_ENV) else []
    if skill_dir:
        skill = os.path.abspath(str(skill_dir))
        parent = os.path.dirname(skill)
        places.append(os.path.join(os.path.dirname(parent), FORMS_FOLDER))
        prefix = _prefix(os.path.basename(skill))
        if prefix is not None:
            places.append(os.path.join(parent, prefix + ":" + FORMS_FOLDER))
        places.append(os.path.join(parent, FORMS_FOLDER))
    return places


def forms_dir(skill_dir: str | None) -> str | None:
    """The plugin's design-system/ folder (FlowToolKit Forms in Flow Tool Kit, Site Blocks in Flow Tool Kit (Sites)), or
    None when it is not there."""
    for place in forms_places(skill_dir):
        if os.path.isdir(place) and all(os.path.exists(os.path.join(place, m)) for m in FORMS_MARKERS):
            return os.path.normpath(os.path.abspath(place))
    return None


def find_forms(skill_dir: str | None) -> str:
    """forms_dir, or NotFound with a plain message naming the folder."""
    found = forms_dir(skill_dir)
    if found:
        return found
    raise NotFound("The plugin's design system folder, design-system/ beside the plugin's skills/, was not found "
                   "(looked at: %s). Install the whole Flow Tool Kit plugin, or set %s to that folder."
                   % (", ".join(forms_places(skill_dir)) or "nothing", FORMS_ENV))


def _walk(root: str, prefix: str) -> dict:
    found = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP and not d.startswith("."))
        for name in sorted(filenames):
            if name in _SKIP or name.startswith(".") or name.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, name)
            found[prefix + os.path.relpath(full, root).replace(os.sep, "/")] = full
    return found


def kits_home(skill_dir: str, env: str | None = None) -> str:
    """The skill folder holding kits.json for this plugin's design system: skill_dir itself when it holds one, else a
    sibling ftk-design-system or sites-start, this skill's own plugin first (where claude.ai mounts every plugin's skills
    side by side, the other plugin's is never taken while this one's is there). ``env`` names that folder directly."""
    if env and os.environ.get(env):
        return os.path.abspath(os.environ[env])
    skill = os.path.abspath(skill_dir)
    if os.path.isfile(os.path.join(skill, KITS_MARKER)):
        return skill
    own = _prefix(os.path.basename(skill))
    found = [c for name in KITS_HOMES for c in candidates(skill, name) if os.path.isfile(os.path.join(c, KITS_MARKER))]

    def rank(folder: str) -> int:
        prefix = _prefix(os.path.basename(folder))
        return 0 if own is not None and prefix == own else 1 if prefix is None else 2

    if found:
        return sorted(found, key=rank)[0]
    raise NotFound("The skill that holds this plugin's kits.json (%s) was not found beside this one (looked in %s). "
                   "Install the whole Flow Tool Kit plugin%s." % (" or ".join(KITS_HOMES), os.path.dirname(skill),
                                                                  " or set %s to that folder" % env if env else ""))


def kit_files(kits_dir: str | None, kit: str = "") -> dict:
    """{path as an account's copy publishes it: file} for the design system of the plugin whose kits.json is in kits_dir,
    the paths kits.json checksums: every file of the plugin's design-system/ folder, as project/<its path>. A plugin
    ships one kit, so ``kit`` names it only for the caller. {} when the folder is not there."""
    root = forms_dir(kits_dir)
    return _walk(root, "project/") if root else {}


def main(argv=None) -> int:
    """Print the sibling's folder: a skill of the plugin whose shared/lib/ holds this file, unless --skill names the
    skill to look beside."""
    ap = argparse.ArgumentParser(description="Print the folder of another skill of the same plugin.")
    ap.add_argument("--version", action="version", version=version_line(), help="the plugin's name and version, for a chat's first reply")
    ap.add_argument("name", help="the sibling skill, such as build-form-component, or design-system for the plugin's "
                                 "design system folder")
    ap.add_argument("--subdir", default="", help="a folder inside it, such as scripts")
    ap.add_argument("--marker", action="append", default=[], help="a file or folder that must be there (repeatable)")
    ap.add_argument("--skill", help="this skill's folder (default: any skill of the plugin that holds this file)")
    args = ap.parse_args(argv)
    # This file is <plugin>/shared/lib/siblings.py: the plugin's skills sit in <plugin>/skills/, and a sibling is looked
    # for beside the skill named, so any name inside skills/ stands for "a skill of this plugin".
    plugin = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    skill = args.skill or os.path.join(plugin, "skills", "a-skill")
    try:
        print(find_forms(skill) if args.name == FORMS_FOLDER else
              find(skill, args.name, subdir=args.subdir, markers=args.marker))
    except NotFound as missing:
        print(missing, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
