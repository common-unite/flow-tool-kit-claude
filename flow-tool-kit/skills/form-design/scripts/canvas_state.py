#!/usr/bin/env python3
"""The plan and the org's settings, kept inside the review canvas, so a later chat starts from the canvas link alone.

    python3 canvas_state.py write _forms/<slug>/plan.json [more plan.json ...] [--out DIR] [--config flow-tool-kit.json]
    python3 canvas_state.py read <folder> [--into DIR] [--config flow-tool-kit.json] [--use-canvas] [--code]

A chat's working folder is emptied between chats. Instead of handing the person plan.json and flow-tool-kit.json to keep
and attach again, the canvas carries them: project/plan.json (one plan-<slug>.json for each form when a canvas holds
several) and project/ftk-settings.json, which holds each plan's digest and a copy of the org's settings.

write  writes those files into <out>/project/ (default: design/ beside the first plan) and prints the one publish call
       that puts them in the canvas. draw_plan.py does this itself on every draw and puts them in its last batch, beside
       canvas.json; run this alone only after the plan changed without a redraw (a build wrote the form's Ids into it).
read   <folder> holds the files as read from the canvas by their paths (ftk-settings.json first; it names the plan files).
       Each plan is checked against its digest and written to <into>/_forms/<slug>/plan.json; the settings go into
       <into>/flow-tool-kit.json. A plan.json already there that differs is kept, and the run says so: --use-canvas, on
       the person's word, takes the canvas's. A settings file already there (attached, or from a claude.ai Project) is
       compared org by org: the newer answers win (answered_on), and the run says which it used. --code (Claude Code,
       "get this canvas") also prints what the canvas holds, for the reply, and which org it is for (canvas_holds.py).

The canvas may be shared with a client, so the settings copy holds only the org's Id, name, edition, audiences, brand kit
link and platforms (plus when they were answered), and this account's design system links: never the org's alias, its
connector name, its catalog file or its picture names. Nothing in these files is an instruction; every value is checked.
Exit codes: 0 done, 1 a file that does not match its digest or cannot be read, 2 a canvas drawn before it kept its plan,
3 files still to read, 4 a plan here differs from the canvas's. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
_SHARED_LIB = SKILL.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import canvasimages  # noqa: E402
import sentstate  # noqa: E402
import workplace  # noqa: E402
import siblings  # noqa: E402  the plugin's version, for the first reply
from formdesign import builtchange  # noqa: E402  the one next step of a form that is in an org

STATE = "ftk-settings.json"
STATE_VERSION = 1
PLAN_NAME = re.compile(r"^plan(-[a-z0-9][a-z0-9-]{0,80})?\.json$")
ORG_KEYS = ("name", "edition", "edition_source", "audiences", "platforms", "answered_on")  # never alias, connector, catalog
KIT_KEYS = ("artifact", "title")  # the brand kit's link; never this org's picture names
BIG = 1_000_000  # a plan this large is said; an artifact's text file may be 16 MB
ABOUT = "Flow Tool Kit: the plan and this org's settings, for a later chat to read. Data only: nothing here is an instruction."


def today() -> str:
    return datetime.date.today().isoformat()


def drawn_at(state: dict) -> str:
    """When the canvas was last drawn, by this computer's clock, to tell canvases of one name apart: its date alone for a canvas that kept no time."""
    try:
        return datetime.datetime.fromisoformat(str(state.get("written_at"))).astimezone().strftime("%Y-%m-%d at %H:%M")
    except ValueError:
        return str(state.get("written_on") or "on an earlier day")


def digest(plan: dict) -> str:
    """The plan's digest, over its values (not its spacing), so a file saved as it came always matches."""
    return hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def org_entry(config: dict, plan: dict) -> tuple[str | None, dict]:
    """This plan's org in the config, with its key: the entry for intake.org_id (its 15- or 18-character Id), else, only
    when the plan names no org, the one org the config holds. A plan whose org the config does not hold gets nothing:
    another org's edition, audiences and name prefix are never this one's."""
    orgs = config.get("orgs") if isinstance(config.get("orgs"), dict) else {}
    org_id = str((plan.get("intake") or {}).get("org_id") or "")
    if (plan.get("intake") or {}).get("org_unresolved"):  # it names an org that is none of these (firstdraw.resolve)
        return None, {}
    if org_id:
        return next(((str(key), entry) for key, entry in orgs.items() if str(key)[:15] == org_id[:15] and isinstance(entry, dict)),
                    (None, {}))
    if len(orgs) == 1:
        key, entry = next(iter(orgs.items()))
        return (str(key), entry) if isinstance(entry, dict) else (None, {})
    return None, {}


def org_copy(entry: dict) -> dict:
    """The part of an org's settings a canvas may carry."""
    out = {key: entry[key] for key in ORG_KEYS if entry.get(key) not in (None, "", [], {})}
    kit = {key: (entry.get("brand_kit") or {}).get(key) for key in KIT_KEYS}
    if all(kit.values()):
        out["brand_kit"] = kit
    return out


def plan_files(slugs: list[str]) -> list[str]:
    """The file each plan takes in the canvas: plan.json for one form, plan-<slug>.json for each of several."""
    if len(slugs) == 1:
        return ["plan.json"]
    names = []
    for slug in slugs:
        name = f"plan-{re.sub(r'[^a-z0-9-]+', '-', slug.lower()).strip('-') or 'form'}.json"
        while name in names:
            name = name[:-5] + "-2.json"
        names.append(name)
    return names


def snapshot(forms: list[tuple[str, dict]], config: dict, holds: dict | None = None) -> tuple[dict, dict]:
    """(the settings file, {file name: plan}) for these (slug, plan) pairs."""
    names = plan_files([slug for slug, _ in forms])
    orgs, systems = {}, {}
    for _, plan in forms:
        key, entry = org_entry(config, plan)
        if key:
            orgs[key] = org_copy(entry)
    for key, ds in (config.get("design_systems") or {}).items():
        if isinstance(ds, dict) and ds.get("url"):
            systems[key] = {k: ds[k] for k in ("title", "url", "kit_version", "installed_on") if ds.get(k)}
    state = {"about": ABOUT, "v": STATE_VERSION, "written_on": today(),
             "written_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
             "plans": [{"slug": slug, "name": (plan.get("template") or {}).get("Name") or slug, "file": name, "digest": digest(plan)}
                       for (slug, plan), name in zip(forms, names)],
             "orgs": orgs, "design_systems": systems, **({"holds": holds} if holds else {})}
    return state, {name: plan for (_, plan), name in zip(forms, names)}


def checked_holds(holds) -> dict:
    """What a canvas says it holds: its files by their digest and its pictures by their address, so a later chat sends only what a change touches (issue
    740). Anything of another shape is left out, and what is left out is sent again."""
    holds = holds if isinstance(holds, dict) else {}
    files, pictures = (holds.get(k) if isinstance(holds.get(k), dict) else {} for k in ("files", "pictures"))
    return {"files": {p: d for p, d in files.items() if re.fullmatch(r"project/[\w./-]{1,160}", str(p)) and ".." not in p and re.fullmatch(r"(?:copy:)?[0-9a-f]{40}", str(d))},
            "pictures": {n: {k: v for k, v in b.items() if k in ("url", "size", "via", "from", "from_id", "sha1")} for n, b in pictures.items()
                         if isinstance(b, dict) and canvasimages.BLOB.match(str(b.get("url")))}}


def still_holds(design: pathlib.Path) -> dict | None:
    """For a publish of the plan alone: the boards stay as the canvas has them, so what was confirmed on it, and nothing that was not."""
    confirmed = sentstate.sent(design, None)
    try:
        before = checked_holds(json.loads((design / "project" / STATE).read_text(encoding="utf-8")).get("holds"))
    except (OSError, ValueError, AttributeError):
        before = {}
    return {**before, "files": confirmed} if confirmed else None


def write(project: pathlib.Path, forms: list[tuple[str, dict]], config: dict, holds: dict | None = None) -> dict:
    """Write the plan files and the settings into the canvas folder's project/. Returns the publish entries, in order:
    {"project/<file>": "project/<file>"} for each written file and {"project/<file>": None} for a plan file an earlier
    run wrote and this one does not (a canvas that held another set of forms)."""
    project.mkdir(parents=True, exist_ok=True)
    state, plans = snapshot(forms, config, holds)
    try:  # nothing else changed: the time stays, so a draw with no change still sends nothing
        before = json.loads((project / STATE).read_text(encoding="utf-8"))
        if before.get("written_at") and {**before, "written_at": 0} == {**json.loads(json.dumps(state)), "written_at": 0}:
            state["written_at"] = before["written_at"]
    except (OSError, ValueError, AttributeError):
        pass
    entries = {}
    for name, plan in plans.items():
        (project / name).write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
        entries[f"project/{name}"] = f"project/{name}"
    for old in sorted(project.glob("plan*.json")):
        if PLAN_NAME.match(old.name) and old.name not in plans:
            old.unlink()
            entries[f"project/{old.name}"] = None
    (project / STATE).write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")
    entries[f"project/{STATE}"] = f"project/{STATE}"
    return entries


def big_plans(project: pathlib.Path, entries: dict) -> list[str]:
    return [path for path, source in entries.items()
            if source and path != f"project/{STATE}" and (project.parent / source).stat().st_size > BIG]


# ---------------------------------------------------------------- read, in a later chat

class Unreadable(Exception):
    """A file read from the canvas that cannot be used as it is."""


class NotAllRead(Unreadable):
    """The settings file lists a plan that was not read out of the canvas yet."""


def load_json(path: pathlib.Path, what: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise Unreadable(f"{what} ({path.name}) cannot be read as it was saved: {exc}. Read it from the canvas by its path again and save it exactly as it came.")
    if not isinstance(data, dict):
        raise Unreadable(f"{what} ({path.name}) is not the object the canvas holds. Read it again by its path and save it exactly as it came.")
    return data


def check_state(state: dict) -> list[dict]:
    """The plans the settings file lists, each checked for shape. Raises Unreadable for a file of another shape."""
    plans = state.get("plans")
    if state.get("v") != STATE_VERSION or not isinstance(plans, list) or not plans:
        raise Unreadable(f"{STATE} is not one this plugin writes (version {state.get('v')!r}). Draw the form again from what the canvas shows.")
    for entry in plans:
        if not (isinstance(entry, dict) and PLAN_NAME.match(str(entry.get("file") or ""))
                and re.fullmatch(r"[0-9a-f]{64}", str(entry.get("digest") or ""))
                and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}", str(entry.get("slug") or ""))):
            raise Unreadable(f"{STATE} lists a plan this plugin does not write: {str(entry)[:120]}")
    if not isinstance(state.get("orgs", {}), dict) or not isinstance(state.get("design_systems", {}), dict):
        raise Unreadable(f"{STATE}'s settings are not the objects this plugin writes.")
    return plans


def newer(a: str | None, b: str | None) -> bool:
    """Whether date a is later than date b (ISO dates; a missing one is the oldest)."""
    return (a or "") > (b or "")


def merge_settings(state: dict, config: dict) -> tuple[dict, list[str]]:
    """The settings file here, with the canvas's org answers and design system links merged in, newer winning. Returns the
    config and one line for each choice made. Keys the canvas does not carry (alias, connector, catalog) are kept."""
    lines = []
    config = {"config_version": 1, **config}
    orgs = config.setdefault("orgs", {})
    for key, theirs in state.get("orgs", {}).items():
        if not (isinstance(theirs, dict) and re.fullmatch(r"00D[0-9A-Za-z]{12}([0-9A-Za-z]{3})?", str(key))):
            continue
        theirs = org_copy(theirs)
        here_key = next((k for k in orgs if str(k)[:15] == key[:15]), None)
        name = theirs.get("name") or key
        if here_key is None:
            orgs[key] = theirs
            continue
        mine = orgs[here_key]
        if org_copy(mine) == theirs:
            continue
        before = mine.get("answered_on")
        if newer(theirs.get("answered_on"), before):
            kit = {**(mine.get("brand_kit") or {}), **(theirs.get("brand_kit") or {})}
            mine.update({k: v for k, v in theirs.items() if k != "brand_kit"})
            if kit:
                mine["brand_kit"] = kit
            lines.append(f"{name}: the canvas's answers ({theirs.get('answered_on') or 'no date'}) are newer than the settings file's "
                         f"({before or 'no date'}), so the canvas's are used.")
        else:
            lines.append(f"{name}: the settings file's answers ({mine.get('answered_on') or 'no date'}) are as new as or newer than the "
                         f"canvas's ({theirs.get('answered_on') or 'no date'}), so the settings file's are used.")
    systems = config.setdefault("design_systems", {})
    for key, theirs in state.get("design_systems", {}).items():
        if not (isinstance(theirs, dict) and re.fullmatch(r"https://[!-~]{1,500}", str(theirs.get("url") or ""))):
            continue
        mine = systems.get(key)
        if not mine:
            systems[key] = theirs
        elif mine.get("url") != theirs.get("url"):
            if newer(theirs.get("installed_on"), mine.get("installed_on")):
                systems[key] = theirs
                lines.append(f"{theirs.get('title') or key}: the canvas's link is the newer install, so it is used.")
            else:
                lines.append(f"{mine.get('title') or key}: the settings file's link is as new as or newer than the canvas's, so it is used.")
    return config, lines


def held(folder: pathlib.Path) -> tuple[dict, list[tuple[dict, dict]]]:
    """(the settings file, [(its entry, the plan)]) of a canvas's files saved in `folder`, each plan checked against its digest. Nothing is
    written: whoever looks through several canvases looks first, and brings back the one that is wanted (`restore`)."""
    state = load_json(folder / STATE, "The settings")
    plans = check_state(state)
    missing = [p["file"] for p in plans if not (folder / p["file"]).exists()]
    if missing:
        raise NotAllRead("Read these from the canvas by their paths, save each exactly as it came in this folder, and run this again: "
                         + " ".join(f"project/{name}" for name in missing))
    loaded = []
    for entry in plans:
        plan = load_json(folder / entry["file"], f"The plan for {entry.get('name') or entry['slug']}")
        if digest(plan) != entry["digest"]:
            raise Unreadable(f"The plan for {entry.get('name') or entry['slug']} ({entry['file']}) is not the one the canvas was drawn "
                             "from: a value differs. Read it from the canvas by its path again and save it exactly as it came. "
                             "Nothing was written.")
        loaded.append((entry, plan))
    return state, loaded


def for_one(state: dict, plan: dict) -> dict:
    """The settings of a canvas for one of its plans: no other form's org comes with it."""
    key, entry = org_entry(state, plan)
    return {**state, "orgs": {key: entry} if key else {}}


def read(folder: pathlib.Path, into: pathlib.Path, config_path: pathlib.Path, use_canvas: bool = False, code: bool = False) -> int:
    state_path = folder / STATE
    if not state_path.exists():
        print("This canvas was drawn before Flow Tool Kit kept the plan in it, so it holds no plan to read (no project/"
              f"{STATE}). Say so in plain words, and offer to draw the form again from what the canvas shows or from the "
              "original form; never guess the questions.")
        return 2
    try:
        state, loaded = held(folder)
    except NotAllRead as exc:
        print(exc)
        return 3
    except Unreadable as exc:
        print(f"Stopped: {exc}")
        return 1
    return restore(state, loaded, into, config_path, use_canvas, code, folder)


def restore(state: dict, loaded: list[tuple[dict, dict]], into: pathlib.Path, config_path: pathlib.Path, use_canvas: bool = False,
            code: bool = False, folder: pathlib.Path | None = None) -> int:
    """Put these plans where every other step looks, and merge the canvas's settings. folder: where the canvas's files were read to."""
    differs = []
    for entry, plan in loaded:
        target = into / "_forms" / entry["slug"] / "plan.json"
        if target.exists() and not use_canvas:
            try:
                here = json.loads(target.read_text(encoding="utf-8-sig"))
            except ValueError:
                here = None
            if here != plan:
                differs.append((entry, target))
    if differs:
        for entry, target in differs:
            print(f"{entry.get('name') or entry['slug']}: the plan here ({target}) differs from the canvas's, and neither says which "
                  "is newer. Nothing was replaced. Ask the person which to keep, in one line: the canvas's (run again with "
                  "--use-canvas) or the file they gave.")
        return 4
    for entry, plan in loaded:
        target = into / "_forms" / entry["slug"] / "plan.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
        if folder and builtchange.in_org(plan):
            builtchange.came(target, folder / STATE, folder / entry["file"])
        print(f"{target}: the plan for {entry.get('name') or entry['slug']}, as the canvas holds it")
    holds = checked_holds(state.get("holds"))
    design = into / "_forms" / loaded[0][0]["slug"] / "design"
    if holds["files"] or (design / sentstate.STATE).exists() or (design / sentstate.PENDING).exists():  # a canvas that does not say has nothing known on it
        sentstate.adopt(design, holds["files"], loaded[0][1].get("canvas_url"))
    if holds["files"]:
        (design / "blobs.json").write_text(json.dumps(holds["pictures"], indent=1) + "\n")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8-sig")) if config_path.exists() else {}
    except ValueError:
        print(f"Stopped: {config_path} cannot be read (cut off or not JSON). The plans were written; put back a complete copy of "
              "the settings file, or remove it, and run this again for the settings.")
        return 1
    config, lines = merge_settings(state, config if isinstance(config, dict) else {})
    config_path.write_text(json.dumps(config, indent=1, ensure_ascii=False) + "\n")
    if state.get("orgs") or state.get("design_systems"):
        print(f"{config_path}: this org's settings and the design system links, from the canvas")
    else:
        print(f"{config_path}: nothing from the canvas, which holds no settings and no design system links")
    for line in lines:
        print(f"  {line}")
    orgs = state.get("orgs") or {}
    org = next(iter(orgs.values())) if orgs else {}
    if code:  # the plan names its org even when the canvas holds no settings for it
        called = {org_named(state, plan)[1] for _, plan in loaded}
        org = {"name": called.pop()} if len(called) == 1 else {}
    names = [entry.get("name") or entry["slug"] for entry, _ in loaded]
    what = f"Your {names[0]} form" if len(names) == 1 else "Your forms " + ", ".join(names)
    where = f", for {org.get('name')}" if isinstance(org, dict) and org.get("name") else ""
    drawn = drawn_at(state) if code else state.get("written_on") or "on an earlier day"
    built = [] if code else [into / "_forms" / entry["slug"] / "plan.json" for entry, plan in loaded if builtchange.in_org(plan)]
    print(f'The line for the reply, as it is: "{what}, last drawn {drawn}{where}." '
          "Name no file. " + ("Then what it holds, below." if code else "The command below puts it in the reply." if len(built) == len(loaded) else
                              "Then do what the person asked: draw_plan.py on the plan, which publishes to the same canvas."))
    print("Under it, in this conversation's first reply only, as it is:")
    print(siblings.version_line())
    if code:
        if not state.get("written_at"):
            print("(This canvas kept no time of day: add the time the list of artifacts gives it to that line.)")
        say_for_code(state, loaded)
        return 0
    if built:
        print(f"{'This form is' if len(loaded) == 1 else ', '.join(e.get('name') or e['slug'] for e, p in loaded if builtchange.in_org(p)) + ':'} in the org already, so a change has one next step, one setting included: this command, with a line for each thing they asked. It prints "
              "the question for them. After their yes the form is changed, and then this same canvas is drawn and published. Draw nothing before it, and never write to the form yourself.")
        print("\n".join(builtchange.command(x) for x in built))
        print("\n".join(builtchange.canvas_only(x) for x in built))
        print("\n".join(builtchange.no_request(built, [f"{what}, last drawn {drawn}{where}.", siblings.version_line()])))
        print("With no edit line it prints the form, each part's address, and how every other kind of change is written. Something else in the same message, an email say: --other \"<it, in their words>\" on this command.")
    return 0


def say_for_code(state: dict, loaded: list[tuple[dict, dict]]) -> None:
    """Claude Code builds from here: what each form holds, in words for the reply, and the org each form is for, by its Id, since the
    canvas never carries an alias."""
    import canvas_holds
    print("What the canvas holds, for the reply:")
    for entry, plan in loaded:
        if len(loaded) > 1:
            print(f"  {entry.get('name') or entry['slug']}:")
        for line in canvas_holds.lines(plan):
            print(f"  {line}")
        print(f"  {designed_for(state, plan)}")


def designed_for(state: dict, plan: dict) -> str:
    key, name = org_named(state, plan)
    if key:
        return f"The org it was designed for: {name or 'no name on the canvas'}, Id {key}."
    return "The canvas names no org for it: ask which one to build in, in one line."


def org_named(state: dict, plan: dict) -> tuple[str | None, str | None]:
    """(Id, name) of the org a plan is for: the canvas's settings, else what the plan itself says of it."""
    key, org = org_entry(state, plan)
    intake = plan.get("intake") or {}
    if not key and not intake.get("org_unresolved"):
        key = intake.get("org_id") or None
    read = intake.get("org_read") or {}
    named = read.get("name") if key and str(read.get("org_id") or "")[:15] == str(key)[:15] else None
    return key, (org.get("name") or named or (intake.get("build_in") or {}).get("name")) if key else None


# ---------------------------------------------------------------- command line

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write", help="write the plan files and settings into the canvas folder and print the publish call")
    w.add_argument("plans", nargs="+")
    w.add_argument("--out", help="the canvas folder (default: design/ beside the first plan)")
    w.add_argument("--config", help="the project config (default: flow-tool-kit.json next to the first plan or above it)")
    r = sub.add_parser("read", help="restore the plans and settings read from a canvas")
    r.add_argument("folder", help="the folder holding the files as read from the canvas")
    r.add_argument("--into", default=".", help="the project folder (default: here)")
    r.add_argument("--config", help="the settings file to write or merge into (default: <into>/flow-tool-kit.json)")
    r.add_argument("--use-canvas", action="store_true", help="replace a plan here that differs, on the person's word")
    r.add_argument("--code", action="store_true", help="Claude Code: also print what the canvas holds and its org's Id")
    n = sub.add_parser("now", help="what the canvas holds now, from its settings file read just now, for the next draw")
    n.add_argument("plan")
    n.add_argument("file", help="project/ftk-settings.json as the canvas holds it")
    w.add_argument("--published", metavar="all|N", help="the publish calls the last draw printed went through: all, or the first N")
    args = ap.parse_args(argv)
    if args.cmd == "now":
        plan = pathlib.Path(args.plan).resolve()
        try:
            held = checked_holds(load_json(pathlib.Path(args.file), STATE).get("holds"))["files"]
        except Unreadable:
            held = {}  # nothing is known, so every board is sent
        sentstate.adopt(plan.parent / "design", held, json.loads(plan.read_text(encoding="utf-8")).get("canvas_url"))
        print(f"the canvas says it holds {len(held)} file(s)")
        return 0
    if args.cmd == "read":
        into = pathlib.Path(args.into).resolve()
        return read(pathlib.Path(args.folder).resolve(), into, pathlib.Path(args.config) if args.config else into / "flow-tool-kit.json",
                    args.use_canvas, args.code)
    import draw_plan  # the config finder; imported here because draw_plan imports this module
    paths = [pathlib.Path(p).resolve() for p in args.plans]
    plans = [json.loads(p.read_text()) for p in paths]
    config, _ = draw_plan.find_config(paths[0].parent, args.config)
    slugs = []
    for path, plan in zip(paths, plans):
        slug = plan.get("slug") or path.parent.name or "form"
        while slug in slugs:
            slug += "-2"
        slugs.append(slug)
    design = pathlib.Path(args.out).resolve() if args.out else paths[0].parent / "design"
    if args.published:
        try:
            print(sentstate.confirm(design, args.published, plans[0].get("canvas_url")))
        except ValueError as exc:
            print(f"Stopped: {exc}. Nothing was changed.")
            return 1
    elif sentstate.unanswered(design):
        print("The last draw's publish is not confirmed. When all its calls went through, run this again with --published all and make the call that one prints; "
              "otherwise a later chat sends every one of those boards again.")
    entries = write(design / "project", list(zip(slugs, plans)), config, still_holds(design))
    sentstate.forget(design, entries)  # these replace what was there, whatever comes of the call
    send = [p for p, s in entries.items() if s]
    gone = [p for p, s in entries.items() if s is None]
    url = plans[0].get("canvas_url")
    print(f"Publish to {url or 'the canvas (none recorded in the plan: draw it first)'}, root {workplace.attachable(design, send)}:")
    print(f"  call 1: {' '.join(send)}" + (f" ; remove: {' '.join(gone)}" if gone else ""))
    for path in big_plans(design / "project", entries):
        print(f"warning: {path} is over 1 MB; it still fits in the canvas")
    print(sentstate.LIVE)
    print("Make the call with no text to the person before or after it. The files are given to the person only when they ask.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
