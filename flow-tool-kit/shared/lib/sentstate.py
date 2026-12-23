"""What a Design canvas already holds, so a redraw publishes only the files that changed.

Used by form-design (draw_plan.py) and design-to-blocks (build_site_review.py). Two files in the canvas working folder
(design/), never published:

- `publish-pending.json`, written by every draw: the digest of each file the canvas holds once the printed calls are made,
  the calls themselves, and the canvas they go to.
- `publish-state.json`, the files confirmed on the canvas: their digest, and the canvas. It changes only on a confirmation
  (`--published all|N`, given on the next draw when the calls of the last one went through), and only for the calls
  confirmed, so a failed or partial publish never counts as sent.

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

PENDING = "publish-pending.json"
STATE = "publish-state.json"
CANVAS = "project/canvas.json"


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
    return dict(state.get("files") or {})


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
          canvas_url: str | None) -> tuple[list, list]:
    """(the publish calls as `files` maps, the paths kept on the canvas) for the (path, source) `entries`, at most `size`
    files a call. `last` (canvas.json, and any file that must arrive with it) closes the last call of every publish that
    sends anything; nothing changed at all means no call. Writes publish-pending.json for the next draw's --published."""
    last = {**last, CANVAS: CANVAS}
    entries, kept, digests = unchanged(design, list(entries) + list(last.items()), confirmed or {})
    last = dict(e for e in entries if e[0] in last)
    entries = [e for e in entries if e[0] not in last]
    if not entries and list(last) == [CANVAS] and (confirmed or {}).get(CANVAS) == digests.get(CANVAS):
        last = {}  # nothing changed at all: no publish
    batches = [dict(entries[i:i + size]) for i in range(0, len(entries), size)] or [{}]
    if last and len(batches[-1]) + len(last) > size:
        batches.append({})
    batches[-1].update(last)
    batches = [b for b in batches if b]
    write_pending(design, batches, digests, canvas_url)
    return batches, sorted(kept)


def call_lines(batches: list, kept: list, canvas_url: str | None, root: str, preface: str | None = None,
               redraw: str = "draw") -> list[str]:
    """The publish, call by call, for the run to print, so the batches file never has to be opened in chat. Every file is
    published at the path it has below the root. `redraw` names the next run in the --published line."""
    if not batches:
        return [f"Nothing changed since the last publish ({len(kept)} file(s) already on the canvas): make no publish call."]
    lines = ([preface] if preface else []) + [f"Publish to {canvas_url or 'the canvas (create it from the Design type first)'}, root {root}. "
                                              "Each call is one publish tool call whose files list is printed under it, as it is: "
                                              "no script, helper or loop of your own (issue 481)"]
    for n, files in enumerate(batches, 1):
        send = [path for path, source in files.items() if source is not None]
        gone = [path for path, source in files.items() if source is None]
        lines.append(f"  call {n}: {' '.join(send)}" + (f" ; remove: {' '.join(gone)}" if gone else ""))
        lines.append("    files: " + json.dumps([{"as": path, "path": f"{root.rstrip('/')}/{path}"} for path in send]))
    if kept:
        lines.append(f"{len(kept)} file(s) already on the canvas as they are now are not sent again (the design system files among them "
                     "when they are): publish only the calls above, adding to the canvas, never replacing it.")
    lines.append(f"When {'this call goes' if len(batches) == 1 else 'these calls go'} through, add --published all to the next {redraw} "
                 "(--published N when only the first N went through), so it sends only what changes after them.")
    return lines


def write_pending(design: pathlib.Path, batches: list, digests: dict, canvas_url: str | None) -> None:
    calls = [{"send": [p for p, s in files.items() if s is not None], "remove": [p for p, s in files.items() if s is None]}
             for files in batches if files]
    (design / PENDING).write_text(json.dumps({"canvas": canvas_url, "files": digests, "calls": calls}, indent=1) + "\n")


def complete(design: pathlib.Path) -> bool:
    """Whether every call of the last draw is confirmed: `confirm` removes the waiting file only after the last one."""
    return not (design / PENDING).exists() and bool(_read(design / STATE).get("files"))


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
    for call in made[:n]:
        for path in call.get("send") or []:
            if path in (pending.get("files") or {}):
                files[path] = pending["files"][path]
        for path in call.get("remove") or []:
            files.pop(path, None)
    (design / STATE).write_text(json.dumps({"canvas": canvas or state.get("canvas"), "files": files}, indent=1) + "\n")
    if n == len(made):
        (design / PENDING).unlink(missing_ok=True)
    return f"Recorded as on the canvas: {n} of {len(made)} publish call(s) of the last draw."
