"""What a Design canvas already holds, so a redraw publishes only the files that changed.

Used by form-design (draw_plan.py) and design-to-blocks (build_site_review.py). Two files in the canvas working folder
(design/), never published:

- `publish-pending.json`, written by every draw: the digest of each file the canvas holds once the printed calls are made,
  the calls themselves, and the canvas they go to.
- `publish-state.json`, the files confirmed on the canvas: their digest, and the canvas. It changes only on a confirmation
  (`--published all|N`, given on the next draw when the calls of the last one went through), and only for the calls
  confirmed, so a failed or partial publish never counts as sent, and a file of a call nobody confirmed is sent again.

A file is sent when its digest differs from the confirmed one, or none was confirmed: so the design system files (the
bundle, its CSS, the icon file, the illustrations and the tokens) go on the first publish and again only when the kit's
own files change, and an unchanged board is never sent twice. A removal is always sent. canvas.json goes in the last call
of every publish that sends anything, so the canvas opens on a complete set; when nothing changed, there is no call. A
different canvas, a state written for another one, or --full sends everything.

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import time

import workplace

PENDING = "publish-pending.json"
STATE = "publish-state.json"
CANVAS = "project/canvas.json"
REMOVED = "publish-removed.json"  # the boards a draw nobody was given the calls of took away
PAGE = re.compile(r"(.+)-p\d+(?:-part\d+)?\.dc\.html$")
PART = re.compile(r"(.+)-part\d+\.dc\.html$")


def digest(design: pathlib.Path, path: str, source) -> str:
    """A local file by its bytes; a server-side copy (Claude Code: {"artifact", "path"}) by what it copies."""
    if isinstance(source, dict):
        return "copy:" + hashlib.sha1(json.dumps(source, sort_keys=True).encode()).hexdigest()
    file = design / source
    return hashlib.sha1(file.read_bytes()).hexdigest() if file.is_file() else "missing"


def _read(path: pathlib.Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def sent(design: pathlib.Path, canvas_url: str | None, full: bool = False) -> dict:
    """The digests confirmed on this canvas, by path; empty (send everything) on --full or for another canvas."""
    state = _read(design / STATE)
    if full or not state:
        return {}
    if canvas_url and state.get("canvas") and state["canvas"] != canvas_url:
        return {}
    asked = unanswered(design)
    return {path: d for path, d in (state.get("files") or {}).items() if path not in asked}


def unanswered(design: pathlib.Path) -> set:
    """The files of publish calls that were printed and never confirmed: the canvas may hold the old one or the new one, so each is sent again (issue 740: a label
    changed and changed back in one chat stayed changed on the canvas, because the publish in between was never counted)."""
    return {path for call in _read(design / PENDING).get("calls") or [] for path in [*(call.get("send") or []), *(call.get("remove") or [])]}


def left_over(design: pathlib.Path, stale: list, written: list, handed: bool) -> list:
    """Every board to take off the canvas: this draw's own, those of a draw whose calls nobody was given, those whose removal nobody confirmed, and the pages and parts
    of these same forms that are known to be on the canvas and are drawn no more (issue 740: a board an edit removed was deleted here by the draw before
    the question, and stayed on the canvas). Another form's boards are left alone."""
    kept = _read(design / REMOVED).get("boards") or []
    calls, known = _read(design / PENDING).get("calls") or [], set(_read(design / STATE).get("files") or {})
    asked = {p[len("project/"):] for c in calls for p in c.get("remove") or [] if p.startswith("project/") and p.endswith(".dc.html")}
    there = {p[len("project/"):] for p in known | {p for c in calls for p in c.get("send") or []} if p.startswith("project/") and p.endswith(".dc.html")}
    forms = {m[1] for name in written if (m := PAGE.match(name))}
    gone = {name for name in there if (m := PAGE.match(name)) and m[1] in forms or (p := PART.match(name)) and f"{p[1]}.dc.html" in written}
    out = sorted((set(stale) | set(kept) | asked | gone) - set(written))
    if handed:
        (design / REMOVED).unlink(missing_ok=True)  # publish-pending.json has them from here
    elif extra := sorted((set(stale) | set(kept)) - set(written)):
        (design / REMOVED).write_text(json.dumps({"boards": extra}) + "\n")
    return out


def forget(design: pathlib.Path, paths) -> None:
    """These files are not known to be on the canvas any more: something else was given out to be published in their place."""
    state, pending = _read(design / STATE), _read(design / PENDING)
    for name, held in ((STATE, state), (PENDING, pending)):
        if held:
            (design / name).write_text(json.dumps({**held, "files": {p: d for p, d in (held.get("files") or {}).items() if p not in paths}}, indent=1) + "\n")


def adopt(design: pathlib.Path, files: dict, canvas_url: str | None) -> None:
    """What the canvas itself says it holds, read from it just now: this stands in place of everything recorded here, the calls still unanswered included."""
    design.mkdir(parents=True, exist_ok=True)
    (design / STATE).write_text(json.dumps({"canvas": canvas_url, "files": files, "read_at": time.time()}, indent=1) + "\n")
    (design / PENDING).unlink(missing_ok=True)


def just_read(design: pathlib.Path, within: float = 1800) -> bool:
    """Whether the canvas was read (adopt) and nothing was given out to be published on it since."""
    at = _read(design / STATE).get("read_at")
    return isinstance(at, (int, float)) and 0 <= time.time() - at < within


def unchanged(design: pathlib.Path, entries: list, confirmed: dict) -> tuple[list, list, dict]:
    """(to send, kept on the canvas, every file's digest once sent) from the full list of (path, source) entries."""
    send, kept, digests = [], [], {}
    for path, source in entries:
        if source is None:
            send.append((path, source))
            continue
        digests[path] = digest(design, path, source)
        if path != CANVAS and digests[path] != "missing" and confirmed.get(path) == digests[path]:
            kept.append(path)
        else:
            send.append((path, source))
    return send, kept, digests


def batch(design: pathlib.Path, entries: list, last: dict, size: int, confirmed: dict | None,
          canvas_url: str | None, ahead: dict | None = None, handed: bool = True) -> tuple[list, list]:
    """(the publish calls as `files` maps, the paths kept on the canvas) for the (path, source) `entries`, at most `size`
    files a call. `last` (canvas.json, and any file that must arrive with it) closes the last call of every publish that
    sends anything; nothing changed at all means no call. ahead: files that go in the first call too when there are several: until the last
    one is there, the canvas says of itself that nothing on it is known (canvas_state). Writes publish-pending.json for the next draw's --published; handed: False for a draw
    whose calls nobody is given to make, which leaves the record of what the canvas holds as it is."""
    last = {**last, CANVAS: CANVAS}
    entries, kept, digests = unchanged(design, list(entries) + list(last.items()), confirmed or {})
    last = dict(e for e in entries if e[0] in last)
    entries = [e for e in entries if e[0] not in last]
    if not entries and list(last) == [CANVAS] and (confirmed or {}).get(CANVAS) == digests.get(CANVAS):
        last = {}  # nothing changed at all: no publish

    def split(first: dict) -> list:
        room, out, rest = size - len(first), [], list(entries)
        out.append({**first, **dict(rest[:room])})
        out += [dict(rest[i:i + size]) for i in range(room, len(rest), size)]
        if last and len(out[-1]) + len(last) > size:
            out.append({})
        out[-1].update(last)
        return [b for b in out if b]

    batches = split({})
    if ahead and len(batches) > 1:
        batches = split(ahead)
    if handed:
        state = _read(design / STATE)
        if state:  # the files of the last calls, never confirmed, are not known to be on the canvas any more; and what was read from it is from before these
            (design / STATE).write_text(json.dumps({"canvas": state.get("canvas"), "files": sent(design, None)}, indent=1) + "\n")
        write_pending(design, batches, digests, canvas_url)
    return batches, sorted(kept)


LIVE = ("Where the call takes a base_version, read the canvas's live version just before it and give that one. An answer that no file differs from the live version is no failure: send the same "
        "call once more with the version it names as live, and say nothing of it.")


def call_lines(batches: list, kept: list, canvas_url: str | None, root: str, preface: str | None = None,
               redraw: str = "draw") -> list[str]:
    """The publish, call by call, for the run to print, so the batches file never has to be opened in chat. Every file is
    published at the path it has below the root. `redraw` names the next run in the --published line."""
    if not batches:
        return [f"Nothing changed since the last publish ({len(kept)} file(s) already on the canvas): make no publish call."]
    root = workplace.attachable(root, [source if isinstance(source, str) else path for files in batches for path, source in files.items() if source is not None])
    lines = ([preface] if preface else []) + [f"Publish to {canvas_url or 'the canvas (create it from the Design type first)'}, root {root}. "
                                              "Each call is one publish tool call whose files list is printed under it, as it is: "
                                              "no script, helper or loop of your own (issue 481)" + (". In this order: when one fails, stop there, because the last says that all of them are on the canvas" if len(batches) > 1 else "")]
    for n, files in enumerate(batches, 1):
        send = [path for path, source in files.items() if source is not None]
        gone = [path for path, source in files.items() if source is None]
        lines.append(f"  call {n}: {' '.join(send)}" + (f" ; remove: {' '.join(gone)}" if gone else ""))
        lines.append("    files: " + json.dumps([{"as": path, "path": f"{root.rstrip('/')}/{files[path] if isinstance(files[path], str) else path}"} for path in send]))
    if kept:
        lines.append(f"{len(kept)} file(s) already on the canvas as they are now are not sent again (the design system files among them "
                     "when they are): publish only the calls above, adding to the canvas, never replacing it.")
    if canvas_url or kept:  # made before: another save can stand between, and the refusal that follows was shown to the person as a failure (issue 753)
        lines.append(LIVE)
    lines.append(f"When {'this call goes' if len(batches) == 1 else 'these calls go'} through, add --published all to the next {redraw} "
                 "(--published N when only the first N went through), so it sends only what changes after them.")
    return lines


def write_pending(design: pathlib.Path, batches: list, digests: dict, canvas_url: str | None) -> None:
    calls = [{"send": [p for p, s in files.items() if s is not None], "remove": [p for p, s in files.items() if s is None]}
             for files in batches if files]
    (design / PENDING).write_text(json.dumps({"canvas": canvas_url, "files": digests, "calls": calls}, indent=1) + "\n")


def confirm(design: pathlib.Path, calls: str, canvas_url: str | None) -> str:
    """Record the calls of the last draw that went through: "all", or the first N in order. Returns the line to print."""
    pending = _read(design / PENDING)
    if not pending:
        return "Nothing to confirm: no publish is waiting (the files are sent as for a first publish)."
    made = pending.get("calls") or []
    if calls == "all":
        n = len(made)
    elif str(calls).isdigit() and int(calls) <= len(made):
        n = int(calls)
    else:
        raise ValueError(f"--published takes all or a number of calls up to {len(made)}, not {calls!r}")
    canvas = canvas_url or pending.get("canvas")
    state = _read(design / STATE)
    files = dict(state.get("files") or {}) if not (canvas and state.get("canvas") and state["canvas"] != canvas) else {}
    later = {path for call in made[n:] for path in call.get("send") or []}  # sent once more in a call that did not go through: not as it will be yet
    for call in made[:n]:
        for path in call.get("send") or []:
            if path in (pending.get("files") or {}) and path not in later:
                files[path] = pending["files"][path]
        for path in call.get("remove") or []:
            files.pop(path, None)
    (design / STATE).write_text(json.dumps({"canvas": canvas or state.get("canvas"), "files": files}, indent=1) + "\n")
    if n == len(made):
        (design / PENDING).unlink(missing_ok=True)
    else:
        (design / PENDING).write_text(json.dumps({**pending, "calls": made[n:]}, indent=1) + "\n")
    return f"Recorded as on the canvas: {n} of {len(made)} publish call(s) of the last draw."
