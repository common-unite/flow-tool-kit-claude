"""The canvas a changed form is on, with every other form it holds (issue 740, for changeform.py).

A change was drawn and published with its own form's plan alone, and the canvas lost the others: its settings file listed one. A change removes nothing it was not asked
to remove. So the canvas's own list of its forms is kept beside the plan, each form's design with it as the canvas has it, and all of them are drawn together; the others'
designs go back in as they were. The list is the canvas's own, read just now, wherever that is known: another chat, or another change in this one, may have been there since.
Which canvas that is, the person says, and never an address inside a plan. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import time

import sentstate

SETTINGS = "ftk-settings.json"
KEPT = "canvas-forms"  # in design/: the canvas's settings and every plan in it, as the canvas has them
NOW = "canvas-now"  # in design/: what was read from the canvas for this change
MINE = "this-form.json"  # in KEPT: the short name this form has on that canvas
BEFORE = "canvas-before.json"  # beside plan.json: this form as it was before a change that is not published yet
SENT = "canvas-sent.json"  # in _forms/: which of these plans gave out a publish of which canvas last, and what it then holds


def same(a: str | None, b: str | None) -> bool:
    """Whether two links are of one canvas."""
    last = lambda x: (re.findall(r"[\w-]{12,}", str(x or "").split("?")[0].split("#")[0]) or [str(x or "")])[-1]  # noqa: E731
    return bool(a and b) and last(a) == last(b)


def _json(path: pathlib.Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(path: pathlib.Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def record(plan: dict) -> str:
    return str((plan.get("build") or {}).get("template_id") or "")[:15]


def _forms(plan: pathlib.Path) -> pathlib.Path | None:
    return plan.parents[1] if len(plan.parents) > 1 and plan.parents[1].name == "_forms" else None


def _settings(path: pathlib.Path, cs) -> dict | None:
    """A canvas's settings file, when it says which forms the canvas holds."""
    state = _json(path)
    try:
        cs.check_state(state)
    except (cs.Unreadable, AttributeError):
        return None
    return state


# ---------------------------------------------------------------- what the canvas has
def keep(plan: pathlib.Path, slug: str, state: dict, plans: list) -> None:
    """The canvas's own settings and plans, [(entry, plan)], beside this plan of it."""
    folder = plan.parent / "design" / KEPT
    shutil.rmtree(folder, ignore_errors=True)
    _write(folder / SETTINGS, state)
    _write(folder / MINE, {"slug": slug})
    for entry, one in plans:
        _write(folder / entry["file"], one)


def begin(plan: pathlib.Path, before: dict, cs) -> None:
    """Before a change is drawn: this form as the canvas has it, and, where this chat drew the canvas itself, the forms it drew on it. That draw replaces both."""
    design = plan.parent / "design"
    if not (plan.parent / BEFORE).is_file():
        _write(plan.parent / BEFORE, before)
    if not before.get("canvas_url") or (design / KEPT / SETTINGS).is_file():
        return
    here = [design, *(sorted((_forms(plan) or plan.parent).glob("*/design")) if _forms(plan) else [])]
    drawn = [d for d in dict.fromkeys(here) if any(same(_json(d / f).get("canvas"), before["canvas_url"]) for f in (sentstate.STATE, sentstate.PENDING))]
    for one in sorted(drawn, key=lambda d: (d / "project" / SETTINGS).stat().st_mtime if (d / "project" / SETTINGS).is_file() else 0, reverse=True):
        state = _settings(one / "project" / SETTINGS, cs)
        plans = [(e, _json(one / "project" / e["file"])) for e in state["plans"]] if state else []
        mine = next((e["slug"] for e, p in plans if record(p) == record(before)), None)
        if mine:
            return keep(plan, mine, state, plans)


def behind(plan: str | None) -> bool:
    """Whether the design has a change that its canvas does not show yet: of a form that is there, or of one whose first build stopped part way and was put right (issue 830)."""
    return bool(plan) and (pathlib.Path(plan).parent / BEFORE).is_file()


def forget(plan: pathlib.Path) -> None:
    """Another canvas from here on: nothing that is known of the one before is of it."""
    for folder in (KEPT, NOW):
        shutil.rmtree(plan.parent / "design" / folder, ignore_errors=True)


def listed(plan: pathlib.Path, cs) -> dict | None:
    """The canvas's settings, as it was read for this change, else as it was known here."""
    design = plan.parent / "design"
    return _settings(design / NOW / SETTINGS, cs) or _settings(design / KEPT / SETTINGS, cs)


def _by_digest(plan: pathlib.Path, wanted: set, cs) -> dict:
    """{digest: the design} of what is here already: a file whose digest the canvas's list names is that very design, wherever it was kept."""
    design, forms, found = plan.parent / "design", _forms(plan), {}
    places = [*(design / NOW).glob("plan*.json"), *(design / KEPT).glob("plan*.json")]
    if forms:
        places += [*forms.glob(f"*/design/{KEPT}/plan*.json"), *forms.glob("*/design/project/plan*.json"), *(forms.parent / "_canvas").glob("**/plan*.json")]
    for path in places:
        if not wanted - set(found):
            break
        one = _json(path)
        found.setdefault(cs.digest(one), one)
    return {d: p for d, p in found.items() if d in wanted}


def forms(plan: pathlib.Path, now: dict, cs) -> tuple[list, dict]:
    """([(entry, the design as the canvas has it, or None for the form of this change)], {what a read is called: where it goes} of each design that has to be read), in the
    canvas's order. An empty list: the canvas holds no other form."""
    state = listed(plan, cs)
    if not state:
        return [], {}
    entries, slug = state["plans"], _json(plan.parent / "design" / KEPT / MINE).get("slug")
    have = _by_digest(plan, {e["digest"] for e in entries}, cs)
    mine = next((e for e in entries if e["slug"] == slug), None) or next((e for e in entries if e["digest"] in have and record(have[e["digest"]]) == record(now)), None)
    mine = mine or next((e for e in entries if e["slug"] == now.get("slug") and e["digest"] not in have), None)
    out = [(e, None if e is mine else have.get(e["digest"])) for e in entries]
    if len(out) == 1 and mine:
        return [], {}
    missing = {f"form{n}": plan.parent / "design" / NOW / e["file"] for n, (e, one) in enumerate(out, 1) if e is not mine and one is None}
    return [*out, *([] if mine else [({"slug": now.get("slug") or plan.parent.name, "file": ""}, None)])], missing


def as_was(plan: pathlib.Path, cs) -> list[pathlib.Path]:
    """A file of each design as the canvas has it, this form's own among them, for where its pictures stand on its boards."""
    held, folder = _settings(plan.parent / "design" / KEPT / SETTINGS, cs), plan.parent / "design" / KEPT
    slug = _json(folder / MINE).get("slug")
    if not held or not all((folder / e["file"]).is_file() for e in held["plans"]):
        return [plan.parent / BEFORE] if (plan.parent / BEFORE).is_file() else [plan]
    out = []
    for n, entry in enumerate(held["plans"]):
        if entry["slug"] == slug:  # its pictures are named from its own folder
            shutil.copyfile(folder / entry["file"], plan.parent / BEFORE)
            out.append(plan.parent / BEFORE)
        else:
            out.append(_scratch(folder, f"was{n}", entry, _json(folder / entry["file"])))
    return out


def _scratch(folder: pathlib.Path, name: str, entry: dict, one: dict) -> pathlib.Path:
    file = folder / name / entry["slug"] / "plan.json"
    _write(file, one)
    return file


# ---------------------------------------------------------------- the draw of all of them
def to_draw(plan: pathlib.Path, url: str, together: list, cs) -> tuple[list, list]:
    """(the plans' files in the canvas's order, the draw's own settings where these need them). The others are drawn from a copy that names this canvas: the draw writes in it."""
    folder, files = plan.parent / "design" / KEPT, []
    for n, (entry, one) in enumerate(together):
        files.append(plan if one is None else _scratch(folder, f"draw{n}", entry, {**one, "canvas_url": url}))
    pictures = cs.checked_holds((listed(plan, cs) or {}).get("holds"))["pictures"]
    blobs = plan.parent / "design" / "blobs.json"
    if set(pictures) - set(_json(blobs)):
        _write(blobs, {**pictures, **_json(blobs)})
    path = next((p / "flow-tool-kit.json" for p in plan.parents if (p / "flow-tool-kit.json").is_file()), None)
    config = _json(path) if path else {}
    known = {str(k)[:15] for k in config.get("orgs") or {}}
    more = {k: v for k, v in ((listed(plan, cs) or {}).get("orgs") or {}).items() if str(k)[:15] not in known}
    if not more:
        return files, []
    _write(folder / "flow-tool-kit.json", cs.merge_settings({"orgs": more}, config)[0])  # another form's org, for this canvas's own settings and for nothing else
    return files, ["--config", str(folder / "flow-tool-kit.json")]


def put_back(plan: pathlib.Path, together: list, cs) -> list[str]:
    """The others' designs as the canvas has them, in what the draw is about to publish: a draw brings a design up to date, and nobody asked for that here. Returns the names of
    the forms that would be missing from the canvas after it: none, or nothing is published."""
    design = plan.parent / "design"
    state = _json(design / "project" / SETTINGS)
    entries = state.get("plans") or []
    if len(entries) != len(together):
        return [str(e.get("name") or e["slug"]) for e, _ in together]
    for (was, one), entry in zip(together, entries):
        if one is not None:
            _write(design / "project" / entry["file"], one)
            entry.update(slug=was["slug"], name=was.get("name") or was["slug"], digest=cs.digest(one))
    for file in ("project/" + SETTINGS, "settings-first.json"):
        if (design / file).is_file():
            _write(design / file, {**_json(design / file), "plans": entries})
    pending = _json(design / sentstate.PENDING)
    ours = {f"project/{e['file']}" for e in entries} | {f"project/{SETTINGS}"}
    if pending:
        files = {p: sentstate.digest(design, p, p) if p in ours else d for p, d in (pending.get("files") or {}).items()}
        _write(design / sentstate.PENDING, {**pending, "files": files})
    return []


# ---------------------------------------------------------------- after a publish was given out
def sent(plan: pathlib.Path, url: str, cs) -> None:
    """What the canvas holds once the calls that were just printed are made: kept beside this plan, and beside every plan here that is on the same canvas."""
    design = plan.parent / "design"
    state = _settings(design / "project" / SETTINGS, cs)
    (plan.parent / BEFORE).unlink(missing_ok=True)
    if not state:
        return
    plans = [(e, _json(design / "project" / e["file"])) for e in state["plans"]]
    family = [p for p in (_forms(plan) or pathlib.Path("/nowhere")).glob("*/plan.json") if same(_json(p).get("canvas_url"), url)] if _forms(plan) else []
    for one in dict.fromkeys([plan, *family]):
        slug = next((e["slug"] for e, p in plans if record(p) == record(_json(one))), None)
        if slug:
            keep(one, slug, state, plans)
    if _forms(plan):
        every = _json(_forms(plan) / SENT)
        every = {k: v for k, v in every.items() if not same(k, url)}
        _write(_forms(plan) / SENT, {**every, url: {"at": time.time(), "by": plan.parent.name, "digests": sorted(e["digest"] for e in state["plans"])}})


def _last(plan: pathlib.Path, url: str | None) -> dict:
    folder = _forms(plan)
    return next((v for k, v in _json(folder / SENT).items() if same(k, url)), {}) if folder else {}


def moved_on(plan: pathlib.Path, url: str | None) -> bool:
    """Whether another form's change was given out to be published on this canvas after it was last read for this one."""
    last, design = _last(plan, url), plan.parent / "design"
    if not last or last.get("by") == plan.parent.name:
        return False
    now = design / NOW / SETTINGS
    read = max(now.stat().st_mtime if now.is_file() else 0, float(_json(design / sentstate.STATE).get("read_at") or 0))
    return read < float(last.get("at") or 0)


def older(plan: pathlib.Path, url: str | None, state: dict) -> pathlib.Path | None:
    """The plan here whose publish came after these files of the canvas were read, when one did: what it left there is what the canvas holds."""
    last = _last(plan, url)
    if not last or sorted(e["digest"] for e in state["plans"]) == last.get("digests"):
        return None
    return _forms(plan) / str(last.get("by")) / "plan.json"


def not_read(plan: pathlib.Path) -> None:
    """What this plan's canvas holds is not known from a read of it just now."""
    path = plan.parent / "design" / sentstate.STATE
    state = _json(path)
    if state:
        _write(path, {k: v for k, v in state.items() if k != "read_at"})
