"""Write the canvas: one .dc.html per artboard, canvas.json, the publish batches, the image uploads and the fallback page.

The Design canvas loads the FlowToolKit Forms design system from `project/ds/ftk/` inside the canvas, five files:

- Claude Code copies them server side from the person's own copy of the design system when flow-tool-kit.json has its link
  ({"artifact": <link>, "path": ...} in the files map), up to 255 files a call; with no link it writes them from the kit the
  plugin ships, as chat does, so a canvas never waits for a design system install;
- chat publishes local files only, written from the kit the plugin ships (its design-system folder), at most 16 files a
  call. Chat can copy from another artifact, but each copy asks the person for permission, so its batches and its printed
  calls never name one (CHAT_FILES).

Images: Claude Code uploads each one to the canvas (uploads.json, then blobs.json). Chat uploads nothing: the run writes every
image into the canvas folder itself and lists it in the batches as a local file, a package photo at the path the design
system keeps it (project/ds/ftk/assets/...), as the Design type installs a design system's images, and the organization's own
images and source screenshots under project/images/. An upload is a separate claude.ai permission prompt in chat, and the
package photo exists only in the plugin's synced folder, which the person must never be asked to change. A canvas file is
swapped in only where an artboard names it as an <img src>, and only up to CANVAS_FILE_MAX, so chat draws every picture as
a plain <img> (bannerhtml) and leaves a larger one out.

When the account has no Design type, review.html is one self-contained page with the same components, built from the
kit (React, bundle.js, bundle.css and only the icons the boards use).
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import mimetypes
import pathlib
import re
import shutil
from datetime import datetime, timezone

from . import boards, built, nodes, sentstate

DS_NAMESPACE = "ftk"
# Canvas path -> path inside the person's design system (project/..., as ftk-start installs it); the same file in the
# plugin's design-system/ folder is that path without project/ (PUBLISHED)
DS_FILES = {
    "project/ds/ftk/components/bundle.css": "project/components/bundle.css",
    "project/ds/ftk/components/bundle.js": "project/components/bundle.js",
    "project/ds/ftk/components/lib/slds-icons-2.30.7.js": "project/components/lib/slds-icons-2.30.7.js",
    "project/ds/ftk/components/lib/ftk-illustrations.js": "project/components/lib/ftk-illustrations.js",
    "project/ds/ftk/tokens.json": "project/tokens.json",
    "project/ds/ftk/tokens.css": "project/tokens.css",  # the kit's variables: styles the components with no design system linked
}
REACT_FILES = ("components/lib/react.production.min.js", "components/lib/react-dom.production.min.js")
PACKAGE_BANNER = {"asset": "FlowToolKit__Background_Forest_Sunbeams", "path": "assets/Backgrounds/Background_Forest_Sunbeams.jpg"}
PUBLISHED = "project/"  # an installed design system keeps each kit file under project/; the plugin's design-system/ has none
BATCH = {"code": 255, "chat": 16}
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
# Chat: where the run writes the images, below the canvas folder (design/)
OWN_IMAGES = "project/images"
KIT_IMAGES = f"project/ds/{DS_NAMESPACE}/assets"
CANVAS_FILE_MAX = 2 * 1024 * 1024  # a Design canvas skips a picture file over this, so it would draw broken
CHAT_FILES = ("Every file in these calls is a local file the run wrote: publish each one as it is. Copy none from another artifact, the "
              "person's installed design system included, even when the bytes are identical: a copy asks the person for permission and "
              "the reply stops there. These files are the design system's install, so skip that step of the Design type's instructions.")

HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="./support.js"></script>
<link rel="stylesheet" href="ds/ftk/tokens.css">
<link rel="stylesheet" href="ds/ftk/components/bundle.css">
<script src="ds/ftk/components/lib/slds-icons-2.30.7.js"></script>
<script src="ds/ftk/components/lib/ftk-illustrations.js"></script>
<script src="ds/ftk/components/bundle.js"></script>
</head>
<body>
<x-dc>
<helmet>
{fonts}<style>{css}</style>
</helmet>
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha1(path: pathlib.Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def pixel_size(path: pathlib.Path) -> tuple:
    """(width, height) of a PNG or JPEG from its header; (0, 0) when unknown."""
    data = path.read_bytes()[:262144]
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    i = 2
    while data[:2] == b"\xff\xd8" and i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker, length = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + (0 if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 else length)
    return 0, 0


# ---------------------------------------------------------------- images
def banner_said(plan: dict) -> str:
    """The look line's banner sentence when the canvas draws Flow Tool Kit's own photo, as the form shows it with no banner
    picture of its own (build-template header.py, pictures: "none"). The reply said "the standard blue look" over a forest
    photo (issue 469): the line says what is drawn."""
    state = "shown" if built.missing() else built.pictures(plan)["banner"]
    if state == "none":
        return " Its banner shows Flow Tool Kit's own photo (sunlight through a forest), as the form does with no banner picture of its own."
    if state == "not built":
        return " Its banner shows Flow Tool Kit's own photo (sunlight through a forest) until this form's banner picture is loaded into your org."
    return ""


def local_images(plans: list, kit: pathlib.Path | None) -> dict:
    """Every image the canvas draws, as local files: the plan's logo and banner (images.*, relative to the plan), each form's
    source screenshot (source.screenshot) keyed source-<slug>, and the package banner photo when no plan has a banner."""
    files = {}
    state = lambda plan: "shown" if built.missing() else built.pictures(plan)["banner"]
    for slug, plan, base in plans:
        for key, rel in (plan.get("images") or {}).items():
            if key == "banner" and state(plan) != "shown":
                continue  # the form does not show it, so nothing draws it
            path = (base / rel) if rel else None
            if path and path.exists() and path.suffix.lower() in IMAGE_EXT:
                files.setdefault(key, path)
        shot = (plan.get("source") or {}).get("screenshot")
        if shot and (base / shot).exists():
            files[f"source-{slug}"] = base / shot
    own = "banner" in files
    states = [state(plan) for _, plan, _ in plans]
    off = bool(states) and all(s == "off" for s in states)  # no form shows a banner picture (the original look, #419): none is sent
    if (not own and not off or any(s in ("none", "not built") for s in states)) and kit and (kit / PACKAGE_BANNER["path"]).exists():
        files["package-banner" if own else "banner"] = kit / PACKAGE_BANNER["path"]
    return files


def canvas_urls(design: pathlib.Path, files: dict) -> tuple[dict, list]:
    """(urls, pending): each image's canvas upload url from design/blobs.json, and the images still to upload (new, or
    changed since their upload). A pending image is drawn as a labelled placeholder or left off, never with an empty src."""
    path = design / "blobs.json"
    recorded = json.loads(path.read_text()) if path.exists() else {}
    urls, pending = {}, []
    for key, file in files.items():
        entry = recorded.get(key) or {}
        url, digest = (entry.get("url"), entry.get("sha1")) if isinstance(entry, dict) else (entry, None)
        if url and (digest is None or digest == sha1(file)):
            urls[key] = url
        else:
            pending.append({"name": key, "file": str(file.resolve()), "sha1": sha1(file)})
    return urls, pending


def canvas_files(files: dict, kit: pathlib.Path | None) -> tuple[dict, dict, dict]:
    """Chat: every image as a file of the canvas, so nothing is uploaded and nothing waits for a second run.

    Returns (urls, placed, too_big): each image's url relative to an artboard (artboards sit in project/), and {canvas path: local
    file} for publish_batches to copy into the canvas folder and list. A file of the kit (the package photo) lands where the
    design system keeps it, project/ds/ftk/<its path below project/>, as the Design type installs a design system's images;
    the organization's own images and source screenshots land in project/images/<key><ext>. {key: bytes} of too_big are the
    images over CANVAS_FILE_MAX: left out, so each board draws what it draws without one, never a broken picture."""
    urls, placed, too_big = {}, {}, {}
    own = kit.resolve() if kit else None
    for key, file in files.items():
        source = file.resolve()
        if source.stat().st_size > CANVAS_FILE_MAX:
            too_big[key] = source.stat().st_size
            continue
        if own and source.is_relative_to(own) and source.relative_to(own).parts[0] == "assets":
            path = f"project/ds/{DS_NAMESPACE}/{source.relative_to(own).as_posix()}"
        else:
            path = f"{OWN_IMAGES}/{re.sub(r'[^A-Za-z0-9_-]+', '-', key).strip('-') or 'image'}{file.suffix.lower()}"
        placed[path] = source
        urls[key] = path[len("project/"):]
    return urls, placed, too_big


IMAGE_REF = "fdimg:"


def data_urls(files: dict) -> dict:
    """The same images inlined once, for the self-contained page: {key: data url}. The boards refer to each as fdimg:<key>."""
    out = {}
    for key, file in files.items():
        kind = mimetypes.guess_type(str(file))[0] or "image/png"
        out[key] = f"data:{kind};base64," + base64.b64encode(file.read_bytes()).decode()
    return out


def image_refs(files: dict) -> dict:
    return {key: IMAGE_REF + key for key in files}


# ---------------------------------------------------------------- canvas files
def dc_html(board: dict, style: dict, fonts_href: str | None) -> str:
    vals = nodes.Vals()
    markup = nodes.to_dc(board["tree"], vals)
    fonts = f'<link rel="stylesheet" href="{nodes.esc(fonts_href)}">\n' if fonts_href else ""
    props = {"brand": {"editor": "color", "default": style["brand"], "options": [style["brand"], style["heading_color"], style["accent"]], "section": "Brand"},
             "$preview": {"width": board["w"], "height": board["h"]}}
    data_props = json.dumps(props).replace("&", "&amp;").replace("'", "&#39;")
    script = (f"<script type=\"text/x-dc\" data-dc-script data-props='{data_props}'>\n"
              "class Component extends DCLogic {\n  renderVals() {\n"
              f"    const brand = this.props.brand ?? {json.dumps(style['brand'])};\n"
              f"    return {{ ...{json.dumps(vals.values, ensure_ascii=False)}, brand }};\n  }}\n}}\n</script>\n</body>\n</html>\n")
    return HEAD.format(title=nodes.esc(board["title"]), fonts=fonts, css=boards.page_css(style)) + markup + "\n</x-dc>\n" + script


def layout(groups: list) -> tuple[dict, list, dict]:
    """Canvas positions. Single-page forms side by side in the first row; each multi-page form its own row (source, stages,
    pages, review); then confirmations, emails and the field audit. The brand board sits left of everything."""
    frames, order, notes = {}, [], {}

    def put(board, x, y):
        frames[board["name"]] = {"x": x, "y": y, "w": board["w"], "h": board["h"], "title": board["title"],
                                 **({"is_interactive": True} if board.get("interactive") else {})}
        order.append(board["name"])
        return x + board["w"] + 80

    singles = [g for g in groups if g["kind"] == "single"]
    multis = [g for g in groups if g["kind"] == "multi"]
    brand = next((g for g in groups if g["kind"] == "brand"), None)
    tail = next((g for g in groups if g["kind"] == "tail"), None)
    if brand:
        put(brand["boards"][0], -1720, 0)
    x, row_h = 0, 0
    for g in singles:
        x0 = x
        for b in g["boards"]:
            x = put(b, x, 0)
        h = max(b["h"] for b in g["boards"])
        if g.get("notes"):
            notes[f"n_{g['slug'].replace('-', '_')}"] = {"x": x0, "y": h + 40, "text": g["notes"], "w": 1100, "fill": "orange"}
        board = g.get("notes_board")  # what the person has to decide, under the form it is about
        if board:
            put(board, x0, h + 80)
        row_h = max(row_h, h + (520 if g.get("notes") else 0) + (board["h"] + 80 if board else 0))
        x += 100
    if singles:
        notes["t_single"] = {"x": 0, "y": -420, "text": "Single-page forms", "kind": "title1", "maxW": max(x - 80, 400)}
    y = (row_h + 520) if singles else 0
    for g in multis:
        notes[f"t_{g['slug'].replace('-', '_')}"] = {"x": 0, "y": y - 420, "text": g["title"], "kind": "title1", "maxW": 5800}
        x = 0
        for b in g["boards"]:
            x = put(b, x, y)
        if g.get("notes"):
            notes[f"n_{g['slug'].replace('-', '_')}"] = {"x": x, "y": y, "text": g["notes"], "w": 900, "fill": "orange"}
        if g.get("notes_board"):  # what the person has to decide, beside the pages it is about
            put(g["notes_board"], x, y)
        y += max(max(b["h"] for b in g["boards"]), 1300) + 520
    if tail:
        notes["t_end"] = {"x": 0, "y": y - 420, "text": "Confirmations, emails and field audit", "kind": "title1", "maxW": 3900}
        conf = [b for b in tail["boards"] if b["name"] == "Confirmations.dc.html"]
        emails = [b for b in tail["boards"] if b["name"].startswith("Emails")]
        audit = [b for b in tail["boards"] if b["name"].startswith("FieldAudit")]
        ey = y
        for b in conf + emails:
            put(b, 0, ey)
            ey += b["h"] + 120
        ax = 2280
        for b in audit:
            ax = put(b, ax, y)
    return frames, order, notes


REACH = 50000  # how far a board or a note may be from the rest: past it a canvas opens at 1 or 2%, a speck
MARGIN = 2000  # beyond the room this run's own boards need (room), because a canvas of many forms is that large with nothing out of place
NOTE_LINE, NOTE_CHAR, NOTE_NARROW = 28, 9, 200  # a note's text: px a line and a character, and the narrowest note that is measured


def _note_height(text, wide: float) -> int:
    return NOTE_LINE * sum(max(1, math.ceil(len(line) * NOTE_CHAR / max(wide, NOTE_NARROW))) for line in str(text or "").split("\n"))


def _note_width(item: dict):
    """A note's own width. `maxW` is not one: it is where a title wraps, so the title is as wide as its words, up to it."""
    if item.get("w") is not None:
        return item["w"]
    most = item.get("maxW", 0)
    words = NOTE_CHAR * max(len(line) for line in str(item.get("text") or "").split("\n"))
    return min(words, most) if _number(most) else most


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def room(groups: list) -> tuple[int, int]:
    """(across, down): how far this run's boards reach with each in its place, added up from their sizes alone. Never from the
    places `layout` gave them, which are what it is there to check."""
    across = lambda boards_: sum(b["w"] + 80 for b in boards_)
    singles, multis, tails = ([g for g in groups if g["kind"] == kind] for kind in ("single", "multi", "tail"))
    brands = [b for g in groups if g["kind"] == "brand" for b in g["boards"]]
    tail = [b for g in tails for b in g["boards"]]
    audits = [b for b in tail if b["name"].startswith("FieldAudit")]
    wide = max([sum(across(g["boards"]) + 100 for g in singles), 2280 + across(audits), *(across(g["boards"]) + 900 for g in multis)])
    tall = (max((b["h"] for g in singles for b in g["boards"]), default=0) + 1040 + sum(max([1300, *(b["h"] for b in g["boards"])]) + 520 for g in multis)
            + max(sum(b["h"] + 120 for b in tail if b not in audits), max((b["h"] for b in audits), default=0)))
    return wide + across(brands), tall


def form_problems(groups: list) -> list[str]:
    """One form whose own boards make a row past REACH: `room` grows with it, so it is stopped by itself."""
    out = []
    for g in groups:
        wide = sum(b["w"] + 80 for b in g["boards"]) if g["kind"] in ("single", "multi") else 0
        if wide > REACH:
            out.append(f"the form {g['title']!r}: its {len(g['boards'])} boards make a row of {wide}px, so the canvas would open too far out to see anything "
                       f"(the limit for one form is {REACH})")
    return out


def place_problems(boards_at: dict, notes: dict, space: tuple = (0, 0)) -> list[str]:
    """Every board or note a canvas cannot show: a place or a size that is not a number, a board with no size, anything over
    the cap, or a place so far from the rest that the canvas opens zoomed out to a speck. A person's own note counts too. The
    run's own notes (a title, the design notes) are measured for their place only: nobody could shorten what the run writes.

    space: `room` of this run. How far is too far is that much and a margin each way, and never under REACH."""
    out, spots = [], []
    reach = [max(REACH, n + MARGIN) for n in space]
    items = [("board", k, v) for k, v in boards_at.items()] + [("note", k, v) for k, v in notes.items()]
    for kind, name, item in items:
        item = item if isinstance(item, dict) else {}
        drawn_here = kind == "board" or re.match(r"^(t|n)_", name)
        called = f"{kind} {name}" if drawn_here else f"the note a person put on the canvas ({str(item.get('text') or name)[:60]!r})"
        x, y, wide, tall = (item.get(k) for k in ("x", "y", "w", "h"))
        if kind == "note":
            wide = _note_width(item)
            tall = _note_height(item.get("text"), wide) if tall is None and _number(wide) else tall
        if not all(_number(n) for n in (x, y, wide, tall)):
            out.append(f"{called}: its place or size is not a number (x, y, width, height: {x!r}, {y!r}, {wide!r}, {tall!r})")
            continue
        if (kind == "board" or not drawn_here) and (min(wide, tall) < (1 if kind == "board" else 0) or max(wide, tall) > boards.CAP):
            out.append(f"{called}: it is {wide:g} by {tall:g}px, and a canvas shows up to {boards.CAP} by {boards.CAP}" + (": shorten it" if kind == "note" else ""))
        spots.append((called, x, y, x + wide, y + tall))
    _, home_x, home_y, *_ = min(spots, key=lambda s: abs(s[1]) + abs(s[2]), default=("", 0, 0))
    for called, x, y, right, bottom in spots:
        for far, most in ((max(abs(x - home_x), abs(right - home_x)), reach[0]), (max(abs(y - home_y), abs(bottom - home_y)), reach[1])):
            if far > most:
                out.append(f"{called}: it is at {x:g}, {y:g}, {far:g}px from the rest, so the canvas would open too far out to see anything (the limit is {most})")
                break
    return out


PANEL = (700, 800)  # about the size of the canvas view in claude.ai's side panel, in px


def spots(boards_at: dict, notes: dict) -> list[tuple]:
    """(called, left, top, right, bottom) of every board and note whose place and size are numbers, measured the way
    place_problems measures them. A note's height is worked out from its text when it has none."""
    out = []
    for kind, items in (("board", boards_at), ("note", notes)):
        for name, item in (items or {}).items():
            item = item if isinstance(item, dict) else {}
            x, y, wide, tall = (item.get(k) for k in ("x", "y", "w", "h"))
            if kind == "note":
                wide = _note_width(item)
                tall = _note_height(item.get("text"), wide) if tall is None and _number(wide) else tall
            if all(_number(n) for n in (x, y, wide, tall)):
                out.append((f"{kind} {name}", x, y, x + wide, y + tall))
    return out


def extent(boards_at: dict, notes: dict) -> tuple:
    """(width, height, the items at each edge): the box every board and note fits in, and which ones set its four edges
    (left, top, right, bottom), so a canvas that opens small says what made it so."""
    found = spots(boards_at, notes)
    if not found:
        return 0, 0, {}
    edges = {"left": min(found, key=lambda s: s[1]), "top": min(found, key=lambda s: s[2]),
             "right": max(found, key=lambda s: s[3]), "bottom": max(found, key=lambda s: s[4])}
    return edges["right"][3] - edges["left"][1], edges["bottom"][4] - edges["top"][2], {k: v[0] for k, v in edges.items()}


def opens_at(width: float, height: float, panel: tuple = PANEL) -> float:
    """The zoom, in percent, at which a view of `panel` px fits a canvas of width by height: what the person first sees."""
    if width <= 0 or height <= 0:
        return 100.0
    return round(min(100.0, 100 * min(panel[0] / width, panel[1] / height)), 1)


def extent_line(boards_at: dict, notes: dict, panel: tuple = PANEL) -> str:
    wide, tall, edges = extent(boards_at, notes)
    return (f"the canvas is {wide:g} by {tall:g}px, so a view of {panel[0]} by {panel[1]}px opens it at about {opens_at(wide, tall, panel):g}%"
            + (f"; its edges are set by {edges['left']} (left), {edges['top']} (top), {edges['right']} (right) and {edges['bottom']} (bottom)"
               if edges else ""))


def shipped_version(kits: pathlib.Path | None) -> str | None:
    """The FlowToolKit Forms version this plugin ships: kits.json in the folder given (draw_plan.find_kits). None when it
    is not there."""
    try:
        return json.loads((kits / "kits.json").read_text())["kits"]["ftk-forms"]["version"] if kits else None
    except (OSError, ValueError, KeyError):
        return None


def server_side(mode: str, ds: dict) -> bool:
    """Claude Code with a design system link copies the five files from that copy; everything else writes them from the kit."""
    return mode == "code" and bool(ds.get("url"))


def plugin_version(kits: pathlib.Path | None) -> str | None:
    """The plugin version whose kit files these are: kits.json's plugin_version (build_kits.py writes it from plugin.json)."""
    try:
        return json.loads((kits / "kits.json").read_text()).get("plugin_version") if kits else None
    except (OSError, ValueError, AttributeError):
        return None


def drawn_version(mode: str, ds: dict, kits: pathlib.Path | None) -> str | None:
    """The version of the files the canvas draws with. Chat, and Claude Code with no design system link, write them from the
    plugin's kit, whatever the installed copy is, so the canvas names the installed plugin's version (a kit whose files last
    changed in an earlier release is still this release's kit); Claude Code with a link copies the copy's, so its recorded
    version is all there is."""
    return (None if server_side(mode, ds) else plugin_version(kits) or shipped_version(kits)) or ds.get("kit_version")


def write_canvas(design: pathlib.Path, all_boards: list, groups: list, style: dict, fonts_href: str | None,
                 ds: dict, measured: dict, title: str, version: str | None) -> dict:
    project = design / "project"
    project.mkdir(parents=True, exist_ok=True)
    for board in all_boards:
        h = min(boards.CAP, int(measured.get(board["name"]) or board["h"]))
        if h != board["h"]:
            board["h"] = h
            board["tree"]["p"]["style"] = re.sub(r"min-height: \d+px", f"min-height: {h}px", board["tree"]["p"].get("style", ""))
    over = {b["name"]: b["h"] for b in all_boards if b["h"] > boards.CAP or b["w"] > boards.CAP}
    if over:
        raise SystemExit(f"artboards over the canvas cap of {boards.CAP}px: {over}")
    frames, order, notes = layout(groups)
    canvas_path = project / "canvas.json"
    previous = json.loads(canvas_path.read_text()) if canvas_path.exists() else {}
    kept_notes = {k: v for k, v in (previous.get("notes") or {}).items() if not re.match(r"^(t|n)_", k)}  # notes people drew stay
    unseen = form_problems(groups) + place_problems(frames, {**kept_notes, **notes}, room(groups))
    if unseen:
        raise SystemExit("Stopped: the canvas could not show this, and nothing was drawn:\n  " + "\n  ".join(unseen) + "\nMove or delete such a note on "
                         "the canvas (and in design/project/canvas.json); draw fewer forms on one canvas when there are too many boards; a source picture many times taller than wide makes one board "
                         "for each piece of it, so leave it out (source.screenshot) or give one of the page.")
    written = set()
    for board in all_boards:
        (project / board["name"]).write_text(dc_html(board, style, fonts_href))
        written.add(board["name"])
    stale = sorted(p.name for p in project.glob("*.dc.html") if p.name not in written)
    for name in stale:
        (project / name).unlink()
    created = previous.get("createdOnFiles") or {"v": 1, "at": now()}
    systems = [s for s in previous.get("designSystems") or [] if s.get("namespace") != DS_NAMESPACE]
    old = next((s for s in previous.get("designSystems") or [] if s.get("namespace") == DS_NAMESPACE), {})
    system = {"title": ds.get("title") or "FlowToolKit Forms", "namespace": DS_NAMESPACE, "artifact": ds.get("url"),
              "version": version or old.get("version"), "copiedAt": old.get("copiedAt") or created["at"]}
    systems.append({k: v for k, v in system.items() if k != "artifact" or v})  # no link: the canvas names no design system artifact
    canvas = {**previous, "v": 3, "createdOnFiles": created, "title": previous.get("title") or title,
              "launch": previous.get("launch") or {"view": "canvas"}, "pages": previous.get("pages") or [], "boards": frames,
              "order": order, "notes": {**kept_notes, **notes}, "designSystems": systems}
    canvas_path.write_text(json.dumps(canvas, indent=1) + "\n")
    return {"written": sorted(written), "stale": stale, "extent": extent_line(frames, {**kept_notes, **notes})}


def publish_batches(design: pathlib.Path, written: list, stale: list, mode: str, ds: dict, kit: pathlib.Path | None,
                    images: dict | None = None, state: dict | None = None, confirmed: dict | None = None,
                    canvas_url: str | None = None) -> dict:
    """design/publish-batches.json: the publish as `files` maps (root design/), in order, each within the mode's per-call limit.

    code with a design system link: its files copied server side from the person's own artifact. chat, and code with no
    link: its files written from the kit, copied first into design/project/ds/ftk/. Chat also copies every image of `images`
    (canvas_files) into the canvas folder and lists it the same way; an image an earlier run placed and this one does not is removed. Only the run reads the plugin's
    files: everything it writes is under design/. canvas.json goes in the last batch, so the canvas opens on a complete set,
    and `state` (canvas_state.write: the plan files and ftk-settings.json) goes in that batch with it, so a later chat never
    reads a canvas without them.

    `confirmed` (sentstate.sent: the files confirmed on this canvas by their digest) leaves out every file the canvas
    already holds as it is now, the design system files included, so a redraw sends only what changed; canvas.json still
    closes every publish that sends anything. design/publish-pending.json records what these calls send, for the next
    draw's --published."""
    entries = [(f"project/{name}", f"project/{name}") for name in written]
    if server_side(mode, ds):
        entries += [(path, {"artifact": ds["url"], "path": src}) for path, src in DS_FILES.items()]
    else:  # chat, or Claude Code with no design system link: the kit's own files, so no install is ever needed for a canvas
        if not kit:
            raise SystemExit("the design system files are written from the kit, and it was not found: it ships as the plugin's design-system folder, so install the whole Flow Tool Kit plugin, or pass --kit")
        for path, src in DS_FILES.items():
            target = design / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(kit / src[len(PUBLISHED):], target)
            entries.append((path, path))
    if mode == "chat":
        images = images or {}
        for path, source in sorted(images.items()):
            target = design / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            entries.append((path, path))
        for folder in (OWN_IMAGES, KIT_IMAGES):
            for old in sorted((design / folder).rglob("*")) if (design / folder).is_dir() else []:
                path = old.relative_to(design).as_posix()
                if old.is_file() and path not in images:
                    old.unlink()
                    entries.append((path, None))
    entries += [(f"project/{name}", None) for name in stale]
    size = BATCH[mode]
    last = {**(state or {}), sentstate.CANVAS: sentstate.CANVAS}
    if len(last) > size:
        raise SystemExit(f"Stopped: one canvas holds the plans of at most {size - 2} forms, so a later chat can read them all in its "
                         "last publish call. Draw fewer forms on one canvas.")
    batches, kept = sentstate.batch(design, entries, last, size, confirmed, canvas_url)
    out = {"mode": mode, "root": str(design), "per_call": BATCH[mode], "batches": batches, "unchanged": kept}
    if server_side(mode, ds):
        out["design_system"] = ds.get("url")
    elif mode == "chat":
        out["note"] = CHAT_FILES  # and no link to the design system: nothing here is copied from it
    (design / "publish-batches.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def call_lines(out: dict, canvas_url: str | None) -> list[str]:
    """The publish, call by call, for the run to print: publish-batches.json never has to be opened in chat. Every file is
    published at the path it has below the root."""
    return sentstate.call_lines(out["batches"], out.get("unchanged") or [], canvas_url, out["root"], CHAT_FILES)


def write_uploads(design: pathlib.Path, pending: list, canvas_url: str | None) -> list:
    """Claude Code: design/uploads.json, the images still to upload as canvas assets."""
    paths = [p["file"] for p in pending]
    (design / "uploads.json").write_text(json.dumps({"canvas": canvas_url, "files": pending,
                                                     "file_paths": [paths[i:i + 25] for i in range(0, len(paths), 25)]}, indent=1) + "\n")
    return pending


# ---------------------------------------------------------------- the fallback page
STANDALONE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{fonts}<style>{tokens}</style>
<style>{bundle_css}</style>
<style>{css}
.fd-board{{margin:0 0 48px}}.fd-board>h2{{font:600 16px/1.4 Arial,sans-serif;color:#353535;margin:0 16px 8px}}
.fd-scroll{{overflow-x:auto;padding:0 16px}}.fd-root{{display:inline-block}}
.fd-banner{{font:14px/1.5 Arial,sans-serif;background:#fff8c4;padding:10px 16px;margin:0 0 24px}}</style>
<script>{react}</script>
<script>{react_dom}</script>
<script>window.SLDSIcons={icons};var IMAGES={images};</script>
<script>{bundle_js}</script>
</head>
<body>
<p class="fd-banner">Review page for {title_text}. The same FlowToolKit Forms components as the design canvas, in one self-contained file:
every branch is drawn and marked, nothing here is the live form.</p>
<div id="boards"></div>
<script>
var BOARDS = {boards};
var F = window.FTK, h = React.createElement;
function styleObj(s) {{ var o = {{}}; (s || '').split(';').forEach(function (d) {{ var i = d.indexOf(':'); if (i < 0) return;
  var k = d.slice(0, i).trim(), v = d.slice(i + 1).trim(); if (!k) return;
  o[k.indexOf('--') === 0 ? k : k.replace(/-([a-z])/g, function (_, c) {{ return c.toUpperCase(); }})] = v; }}); return o; }}
function img(s) {{ return typeof s === 'string' ? s.replace(/fdimg:([A-Za-z0-9_-]+)/g, function (m, k) {{ return IMAGES[k] || ''; }}) : s; }}
function build(n, key) {{
  if (typeof n === 'string') return n;
  if (n.raw !== undefined) return h('div', {{ key: key, style: {{ display: 'contents' }}, dangerouslySetInnerHTML: {{ __html: img(n.raw) }} }});
  var p = Object.assign({{ key: key }}, n.p), kids = (n.c || []).map(build);
  Object.keys(p).forEach(function (k) {{ p[k] = img(p[k]); }});
  if (n.t.indexOf('FTK.') === 0) {{ var C = F[n.t.slice(4)]; if (!C) return h('div', {{ key: key, style: {{ color: '#b3261e' }} }}, 'Unknown component ' + n.t);
    return h.apply(null, [C, p].concat(kids)); }}
  if (p.style) p.style = styleObj(p.style); if (p['class']) {{ p.className = p['class']; delete p['class']; }}
  return h.apply(null, [n.t, p].concat(kids));
}}
var root = document.getElementById('boards');
BOARDS.forEach(function (b, i) {{
  var sec = document.createElement('section'); sec.className = 'fd-board'; sec.setAttribute('data-board', b.name);
  sec.innerHTML = '<h2></h2><div class="fd-scroll"><div class="fd-root"></div></div>';
  sec.querySelector('h2').textContent = b.title + ' (' + b.w + ' x ' + b.h + ')';
  root.appendChild(sec);
  ReactDOM.createRoot(sec.querySelector('.fd-root')).render(build(b.tree, 'b' + i));
}});
</script>
</body>
</html>
"""


def icon_subset(kit: pathlib.Path, wanted: set) -> str:
    """Only the icons the boards use, plus every utility icon the components draw on their own."""
    text = (kit / "components/lib/slds-icons-2.30.7.js").read_text()
    lib = json.loads(text[text.index("window.SLDSIcons=") + len("window.SLDSIcons="):].rstrip().rstrip(";"))
    bundle = (kit / "components/bundle.js").read_text()
    wanted = set(wanted) | set(re.findall(r"utility:[a-z0-9_]+", bundle))
    return json.dumps({k: v for k, v in lib.items() if k in wanted}, separators=(",", ":"))


def tokens_css(kit: pathlib.Path) -> str:
    """The design system's base tokens as CSS variables (on the canvas the Design runtime defines them from tokens.json)."""
    data = json.loads((kit / "tokens.json").read_text())
    decls = []
    for group in ("color", "spacing", "radius", "sizing", "shadow"):
        for token in (data.get(group) or {}).get("tokens") or []:
            if token.get("name") and token.get("value") is not None:
                decls.append(f"--{token['name']}:{token['value']}")
    for name, family in ((data.get("type") or {}).get("families") or {}).items():
        decls.append(f"--font-{name}:{family}")
    return ":root{" + ";".join(decls) + "}"


def write_standalone(path: pathlib.Path, all_boards: list, style: dict, fonts_href: str | None, kit: pathlib.Path, title: str,
                     images: dict | None = None) -> int:
    trees = [{"name": b["name"], "title": b["title"], "w": b["w"], "h": b["h"], "tree": nodes.to_react(b["tree"], style["brand"])} for b in all_boards]
    icons = set()
    for b in all_boards:
        icons |= nodes.icons_used(b["tree"])
    script_safe = lambda s: s.replace("</script", "<\\/script")
    page = STANDALONE.format(
        title=nodes.esc(title), title_text=nodes.esc(title),
        fonts=f'<link rel="stylesheet" href="{nodes.esc(fonts_href)}">\n' if fonts_href else "",
        bundle_css=(kit / "components/bundle.css").read_text().replace("</style", "<\\/style"),
        css=boards.page_css(style), tokens=tokens_css(kit),
        react=script_safe((kit / REACT_FILES[0]).read_text()), react_dom=script_safe((kit / REACT_FILES[1]).read_text()),
        icons=script_safe(icon_subset(kit, icons)), bundle_js=script_safe((kit / "components/bundle.js").read_text()),
        images=script_safe(json.dumps(images or {})), boards=script_safe(json.dumps(trees, ensure_ascii=False)))
    path.write_text(page)
    return len(page.encode())
