#!/usr/bin/env python3
"""Pictures on a Design canvas or in a brand kit, the documented way, and none over 1 MB (issue 492).

One step for every skill that places a picture (form-design, brand-kit, the Sites canvases), and one check after the last
publish. The rules it follows, as the documentation says them:

- claude-artifacts connector guide, topic pages: a page runs under a content security policy, "Images and media: data: and
  blob: URIs. A remote image does not load", blocked with no error on the page; a page published from files may load its
  own files by relative path. So a remote address is never a picture source (`remote`).
- Design canvas type SKILL.md, Creating, step 3: "Every asset FILE (png/jpg/gif/webp/svg ...): upload it, then the reply's
  url (/_blob/<id>) goes VERBATIM where the file is named: <img src>, url(...) in a <helmet><style> rule (never inline
  style=...) ... Never a data: URI or filename in the html." "Uploaded SVG: <img>/url() only." "A changed file is a new
  upload." So every picture is uploaded (`prepare`, `calls`), its url recorded (`record`) and named only there (`check`).
- Design canvas type SKILL.md, step 4: a design system's files reach a canvas only by its install, and another artifact's
  uploaded pictures are copied with copy_asset ("copy_from, or asset: true with from_url and asset_ids"). So a brand kit's
  pictures reach a canvas by one copy call from the kit, never by the kit's own blob url or the website's address.
- The owner's decision (issue 492, Q63): every picture placed in a canvas or brand kit is 1 MB or smaller, resized or
  compressed before it is uploaded, and the check refuses anything over 1 MB (`fit`, `MAX_BYTES`).

    python3 canvasimages.py fit <file> --out <folder> [--name <name>]     one picture made 1 MB or smaller
    python3 canvasimages.py check <folder> [--blobs blobs.json]           the read-back check: PASS, or one line each

`check` reads the canvas's own files as read back after the publish (project/canvas.json and every project/<board>.dc.html,
saved under <folder> at their canvas paths) and the canvas's record of its uploads and copies (blobs.json).

Pillow shrinks and converts when it is installed (as brand-kit's brand_assets.py uses it). Without it a picture already 1 MB
or smaller is kept as it is and a larger one is refused with its own line: nothing over 1 MB is ever uploaded.
Python 3 standard library otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import pathlib
import re
import sys

import workplace

MAX_BYTES = 1_000_000  # 1 MB, decimal, so the cap holds however a megabyte is counted (issue 492, Q63)
UPLOADS_PER_CALL = 25  # upload_asset, and chat's Artifact publish with asset: true and file_paths
COPIES_PER_CALL = 10  # copy_asset ids
STEP = 0.85  # each resize takes the longest side down by 15%
SMALLEST = 64  # px: a picture that does not fit at this size is refused, never drawn as a speck
JPEG_QUALITIES = (85, 75, 65, 55, 45)
BLOB = re.compile(r"^/_blob/[A-Za-z0-9_-]+$")
BLOB_ANY = re.compile(r"/_blob/[A-Za-z0-9_-]+")


class Refused(ValueError):
    """A picture that cannot go on a canvas, said in one line."""


def remote(src) -> bool:
    """A web address: the page's content security policy blocks it with no error (connector guide, topic pages)."""
    s = str(src or "").strip().lower()
    return s.startswith(("http://", "https://", "//"))


def kind(data: bytes) -> str | None:
    """The extension the bytes themselves say: .png, .jpg, .gif, .webp, .svg, or None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    head = data[:1024].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if head.startswith(b"<svg") or (head.startswith((b"<?xml", b"<!--", b"<!doctype svg")) and b"<svg" in data[:4096].lower()):
        return ".svg"
    return None


def mb(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB"


def _pillow():
    try:
        from PIL import Image
    except ImportError:
        return None
    return Image


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", str(name)).strip("-") or "picture"


def _encode(Image, frame, fmt: str):
    """Each encoding to try at one size, smallest-effort first."""
    if fmt == "JPEG":
        rgb = frame.convert("RGB")
        for q in JPEG_QUALITIES:
            buf = io.BytesIO()
            rgb.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
            yield buf.getvalue()
        return
    keep = frame if frame.mode in ("RGBA", "RGB", "LA", "L", "P") else frame.convert("RGBA")
    buf = io.BytesIO()
    keep.save(buf, "PNG", optimize=True)
    yield buf.getvalue()
    buf = io.BytesIO()
    quant = keep.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE)
    quant.save(buf, "PNG", optimize=True)
    yield buf.getvalue()


def _shrink(Image, data: bytes, ext: str, name: str, max_bytes: int) -> tuple[bytes, str]:
    """The picture at its own size first, then its longest side down in steps, recompressed, until it is max_bytes or less.
    Never larger than it was: nothing is upscaled. The aspect ratio is kept."""
    try:
        img = Image.open(io.BytesIO(data))
        img.load()  # a GIF: its first frame
    except Exception as error:  # Pillow's own for a damaged file or a kind it was built without
        raise Refused(f"{name}: the picture cannot be read ({error}); give a PNG or JPEG of it")
    alpha = img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    fmt = {".jpg": "JPEG", ".png": "PNG"}.get(ext) or ("PNG" if alpha else "JPEG")  # WebP and GIF become PNG or JPEG
    out_ext = ".jpg" if fmt == "JPEG" else ".png"
    w, h = img.size
    scale = 1.0
    while True:
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        frame = img if scale == 1.0 else img.resize(size, Image.LANCZOS)
        for out in _encode(Image, frame, fmt):
            if len(out) <= max_bytes:
                return out, out_ext
        if max(size) <= SMALLEST:
            raise Refused(f"{name}: it does not fit in {mb(max_bytes)} even at {size[0]} by {size[1]}px; give a smaller copy")
        scale *= STEP


def fit(source, out_dir, name: str, max_bytes: int = MAX_BYTES) -> dict:
    """One picture, ready to upload: {"name", "file", "size", "sha1", "kind", "note"}, written to out_dir as <name><ext>.

    Refused (one line): a remote address, a file that is not there or not a picture, an SVG over max_bytes, and a larger
    picture with no Pillow to shrink it. A PNG or JPEG of max_bytes or less is kept byte for byte; a WebP or GIF becomes
    PNG (with transparency) or JPEG, as brand-kit's brand_assets.py converts them; a larger PNG, JPEG, WebP or GIF is
    recompressed and resized until it fits."""
    if remote(source):
        raise Refused(f"{name}: {source} is a web address, and a canvas never loads a remote picture (the page's content security "
                      "policy blocks it, with no error); download it and give the file")
    path = pathlib.Path(str(source))
    if not path.is_file():
        raise Refused(f"{name}: {source} is not a file here")
    data = path.read_bytes()
    ext = kind(data)
    if ext is None:
        raise Refused(f"{name}: {path.name} is not a PNG, JPEG, GIF, WebP or SVG picture; give a PNG of it")
    note = None
    if ext == ".svg":
        if len(data) > max_bytes:
            raise Refused(f"{name}: the SVG {path.name} is {mb(len(data))}, over the {mb(max_bytes)} a canvas picture may be; give a "
                          "smaller SVG or a PNG of it")
    elif len(data) > max_bytes or ext in (".webp", ".gif"):
        Image = _pillow()
        if Image is None:
            if len(data) > max_bytes:
                raise Refused(f"{name}: {path.name} is {mb(len(data))}, over the {mb(max_bytes)} a canvas picture may be, and Pillow "
                              "(pip install pillow) is not here to shrink it; give a copy of 1 MB or less")
            note = f"{name}: kept as {ext[1:].upper()}, as Pillow is not here to convert it"
        else:
            before = len(data)
            data, new_ext = _shrink(Image, data, ext, name, max_bytes)
            if before > max_bytes:
                note = f"{name}: {mb(before)} made {mb(len(data))} to fit the 1 MB picture limit"
            elif new_ext != ext:
                note = f"{name}: converted {ext[1:].upper()} to {new_ext[1:].upper()}"
            ext = new_ext
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / (_safe(name) + ext)
    target.write_bytes(data)
    return {"name": name, "file": str(target.resolve()), "size": len(data), "sha1": hashlib.sha1(data).hexdigest(),
            "kind": ext, "note": note}


# ---- the upload and copy lists ------------------------------------------------------------------------------------------

def _entry(recorded: dict, key: str) -> dict:
    entry = recorded.get(key) or {}
    return entry if isinstance(entry, dict) else {"url": entry}


def prepare(pictures: dict, out_dir, recorded: dict | None = None, copies: dict | None = None) -> dict:
    """What a canvas still needs for its pictures.

    pictures: {name: local file} to upload (a web address is refused). copies: {name: {"from": <the kit's link>, "id": <its
    asset id>, "size": bytes}} for pictures that already are assets of another artifact (a brand kit): copied, never
    uploaded again. recorded: the canvas's blobs.json, {name: {"url", "sha1", "size", "via", ...}}.

    Returns {"urls": {name: /_blob/ url ready to draw}, "upload": [{name, file, sha1, size}], "copy": [{name, from, id,
    size}], "refused": [line], "notes": [line]}. A picture still to upload or copy has no url: the board draws its place."""
    recorded, copies = recorded or {}, copies or {}
    out = {"urls": {}, "upload": [], "copy": [], "refused": [], "notes": []}
    for name, c in sorted(copies.items()):
        size = c.get("size")
        if isinstance(size, int) and size > MAX_BYTES:
            out["refused"].append(f"{name}: the brand kit's picture is {mb(size)}, over 1 MB; refresh the brand kit, which makes "
                                  "every picture 1 MB or smaller")
            continue
        entry = _entry(recorded, name)
        if entry.get("url") and entry.get("via") == "copy" and entry.get("from_id") == c.get("id"):
            out["urls"][name] = entry["url"]
        else:
            out["copy"].append({"name": name, "from": c.get("from"), "id": str(c.get("id") or "").removeprefix("/_blob/"),
                                "size": size})
    for name, source in sorted(pictures.items()):
        if name in copies:
            continue
        try:
            got = fit(source, out_dir, name)
        except Refused as refused:
            out["refused"].append(str(refused))
            continue
        if got["note"]:
            out["notes"].append(got["note"])
        entry = _entry(recorded, name)
        if entry.get("url") and entry.get("sha1") in (None, got["sha1"]) and entry.get("via") != "copy":
            out["urls"][name] = entry["url"]
        else:  # new, or changed since its upload: a changed file is a new upload (Design SKILL.md, step 3)
            out["upload"].append({k: got[k] for k in ("name", "file", "sha1", "size")})
    return out


def write_pending(path, result: dict, canvas: str | None) -> dict:
    """uploads.json: the pictures still to upload and to copy, which `record` matches each returned url against."""
    files = result["upload"]
    data = {"canvas": canvas, "files": files, "copies": result["copy"],
            "file_paths": [[u["file"] for u in files[i:i + UPLOADS_PER_CALL]] for i in range(0, len(files), UPLOADS_PER_CALL)]}
    pathlib.Path(path).write_text(json.dumps(data, indent=1) + "\n")
    return data


UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
COPY_ARGS_MAX = 800  # copy_asset: all of a call's arguments, as JSON, at most 800 bytes


def slug_of(value: str | None) -> str | None:
    """The artifact's slug (its UUID) when the value is one; None for a claude.ai link or nothing, which is not a slug."""
    return value if value and UUID.fullmatch(str(value).strip()) else None


def _copy_batches(slug: str, source: str, ids: list) -> list[dict]:
    """copy_asset calls of at most COPIES_PER_CALL ids and COPY_ARGS_MAX bytes of arguments each."""
    out, batch = [], []
    for asset in ids:
        trial = {"slug": slug, "from": source, "ids": batch + [asset]}
        if batch and (len(batch) >= COPIES_PER_CALL or len(json.dumps(trial)) > COPY_ARGS_MAX):
            out.append({"slug": slug, "from": source, "ids": batch})
            batch = []
        batch.append(asset)
    if batch:
        out.append({"slug": slug, "from": source, "ids": batch})
    return out


def calls(result: dict, canvas: str | None, mode: str, record_command: str) -> list[str]:
    """The calls that bring the pictures in, one line each: every upload in one call (25 files a call), then every copy
    from one kit in one call (10 ids and 800 bytes of arguments a call), so the person is asked once for the uploads and once
    for the copies of a canvas. Then the one command that records the urls.

    chat: the Artifact tool's own form (url, asset: true). code: the artifacts connector's upload_asset and copy_asset, whose
    slug and from are artifact slugs (UUIDs), never a claude.ai link: a link or no slug is first turned into its slug with a
    get_artifact call, and the calls name it by a placeholder until then."""
    lines = []
    ups, copies = [{**u, "file": workplace.attachable_file(u["file"])} for u in result.get("upload") or []], result.get("copy") or []
    if not ups and not copies:
        return lines
    if mode == "chat":
        target = canvas or "<the canvas URL>"
        for i in range(0, len(ups), UPLOADS_PER_CALL):
            call = {"action": "publish", "url": target, "asset": True, "file_paths": [u["file"] for u in ups[i:i + UPLOADS_PER_CALL]]}
            lines.append("PICTURES: Artifact " + json.dumps(call))
        by_kit: dict = {}
        for c in copies:
            by_kit.setdefault(c["from"], []).append(c["id"])
        for source, ids in by_kit.items():
            for i in range(0, len(ids), COPIES_PER_CALL):
                lines.append("PICTURES: Artifact " + json.dumps({"action": "publish", "url": target, "asset": True,
                                                                 "from_url": source, "asset_ids": ids[i:i + COPIES_PER_CALL]}))
    else:
        slug = slug_of(canvas)
        if not slug:
            slug = "<the canvas slug>"
            lines.append("PICTURES: first get_artifact " + json.dumps({"slug": canvas or "<the canvas link>"})
                         + ": its slug (the UUID) goes where <the canvas slug> stands; a claude.ai link is not a slug")
        sources = {}
        for c in copies:
            if c["from"] not in sources:
                sources[c["from"]] = slug_of(c["from"]) or f"<the brand kit slug {len(sources) + 1}>"
                if not slug_of(c["from"]):
                    lines.append("PICTURES: first get_artifact " + json.dumps({"slug": c["from"]})
                                 + f": its slug (the UUID) goes where {sources[c['from']]} stands")
        for i in range(0, len(ups), UPLOADS_PER_CALL):
            call = {"slug": slug, "files": [{"name": pathlib.Path(u["file"]).name, "path": u["file"]} for u in ups[i:i + UPLOADS_PER_CALL]]}
            lines.append("PICTURES: upload_asset " + json.dumps(call))
        by_kit = {}
        for c in copies:
            by_kit.setdefault(sources[c["from"]], []).append(c["id"])
        for source, ids in by_kit.items():
            for call in _copy_batches(slug, source, ids):
                lines.append("PICTURES: copy_asset " + json.dumps(call))
    names = [u["name"] for u in ups] + [c["name"] for c in copies]
    lines.append("PICTURES: then record each url the replies gave, by name (a copy by its id), in one command: "
                 + record_command + " '" + json.dumps({n: "/_blob/<id>" for n in names}) + "'")
    return lines


def record(blobs_path, pending_path, returned) -> list[str]:
    """Write each returned /_blob/ url into blobs.json with what was uploaded or copied (sha1, size, where from). `returned`, a dict or
    its JSON, maps a name in uploads.json, the file uploaded or its file name, or a copied asset's id, to the url the reply gave."""
    pending = json.loads(pathlib.Path(pending_path).read_text()) if pathlib.Path(pending_path).is_file() else {}
    names = [x["name"] for x in [*(pending.get("files") or []), *(pending.get("copies") or [])]]
    shape = "It takes " + json.dumps({n: f"/_blob/<the id its call returned{' for it' if len(names) > 1 else ''}>" for n in names or ["<a picture's name>"]}) + ", in single quotes"
    if isinstance(returned, str):
        try:
            returned = json.loads(returned)
        except ValueError:
            raise Refused(f"what the PICTURES calls returned could not be read as JSON. {shape}") from None
    if not isinstance(returned, dict):
        raise Refused(f"what the PICTURES calls returned is one object. {shape}")
    by = {}
    for u in pending.get("files") or []:
        by.update({u["name"]: u, u["file"]: u, pathlib.Path(u["file"]).name: u})
    for c in pending.get("copies") or []:
        by.update({c["name"]: c, c["id"]: c, "/_blob/" + c["id"]: c})
    blobs_file = pathlib.Path(blobs_path)
    blobs = json.loads(blobs_file.read_text()) if blobs_file.is_file() else {}
    done = []
    for key, url in returned.items():
        if not BLOB.match(str(url)):
            raise Refused(f"{key}: {url!r} is not a /_blob/<id> url; give each url exactly as the reply returned it. {shape}")
        item = by.get(key) or by.get(pathlib.Path(str(key)).name)
        if not item:
            raise Refused(f"{key} is no picture this design waits for. {shape if names else 'It waits for none: run the draw again without --record-blobs'}")
        copied = "id" in item
        blobs[item["name"]] = {"url": url, "size": item.get("size"), "via": "copy" if copied else "upload",
                               **({"from": item.get("from"), "from_id": item["id"]} if copied else {"sha1": item.get("sha1")})}
        done.append(item["name"])
    if done:  # none recorded: every picture was refused, and its place is drawn
        blobs_file.write_text(json.dumps(blobs, indent=1) + "\n")
    return done


# ---- the read-back check ------------------------------------------------------------------------------------------------

TAG = re.compile(r"<([A-Za-z][A-Za-z0-9:-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.S)
ATTR = re.compile(r"([^\s=>/]+)(?:\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+))?", re.S)
STYLE_BLOCK = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)
CSS_URL = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.S | re.I)
PICTURE_ATTRS = {("img", "src"), ("img", "srcset"), ("source", "srcset"), ("source", "src"), ("video", "poster"),
                 ("image", "href"), ("image", "xlink:href"), ("input", "src")}
PICTURE_FILE = re.compile(r"\.(png|jpe?g|gif|webp|svg|avif|bmp|ico)(\?.*)?$", re.I)
PICTURE_PATH = re.compile(r"(?:https?:)?[^\s,.][^\s,]*\.(png|jpe?g|gif|webp|svg|avif)(\?\S*)?", re.I)  # a picture's address, not a list of types


def _attrs(text: str) -> dict:
    out = {}
    for m in ATTR.finditer(text or ""):
        value = m.group(2)
        if value and value[0] in "\"'":
            value = value[1:-1]
        out[m.group(1).lower()] = html.unescape(value or "")
    return out


def _srcset(value: str) -> list[str]:
    return [part.strip().split()[0] for part in value.split(",") if part.strip()] if value else []


def _ref_problem(where: str, how: str, src: str, known: dict | None) -> str | None:
    src = src.strip()
    if not src or src.startswith("#") or "{{" in src:  # an SVG fragment (url(#id)) or a value bound at render time
        return None
    if remote(src):
        return f"{where}: {how} names the remote address {src[:80]}, which the page's content security policy blocks with no error"
    if src.lower().startswith("data:"):
        return f"{where}: {how} is a data: URI; a canvas picture is an upload, named by its /_blob/ url"
    if src.lower().startswith("blob:"):
        return f"{where}: {how} is a browser blob: address, which lasts only for one page; upload the picture"
    m = BLOB_ANY.search(src)
    if m and src.startswith("/_blob/"):
        blob = m.group(0)
        if known is not None and blob not in known:
            return f"{where}: {how} names {blob}, which is not one of this canvas's uploads or copies (blobs.json)"
        size = (known or {}).get(blob)
        if isinstance(size, int) and size > MAX_BYTES:
            return f"{where}: {how} names {blob}, a picture of {mb(size)}, over 1 MB"
        return None
    return f"{where}: {how} names the file {src[:80]}; a canvas shows a picture only by its upload url (/_blob/<id>)"


def check_markup(where: str, text: str, known: dict | None) -> list[str]:
    """One .dc.html: every picture is a known /_blob/ url in an <img> (or srcset, poster, SVG image) or in a url() of a
    <style> rule; never a remote address, a file name, a data: URI, an inline style url() or a picture given to a component."""
    out = []
    for m in TAG.finditer(text):
        tag, attrs = m.group(1).lower(), _attrs(m.group(2))
        for name, value in attrs.items():
            if (tag, name) in PICTURE_ATTRS:
                for src in (_srcset(value) if name == "srcset" else [value]):
                    out.append(_ref_problem(where, f"<{tag} {name}>", src, known))
            elif name == "style":
                for u in CSS_URL.finditer(value):
                    if not u.group(2).strip().startswith("#"):
                        out.append(f"{where}: an inline style url({u.group(2).strip()[:80]}) on <{tag}>; a picture goes in an <img src> or "
                                   "a <helmet><style> rule, never inline style=\"...\"")
            elif tag == "x-import" and (BLOB_ANY.search(value) or value.lower().startswith("data:image")
                                        or PICTURE_PATH.fullmatch(value.strip())):
                out.append(f"{where}: the picture {value[:80]} is given to a component (<x-import {name}>), which draws it as an inline "
                           "style url(); draw it as an <img src>")
    for block in STYLE_BLOCK.finditer(text):
        for u in CSS_URL.finditer(block.group(1)):
            out.append(_ref_problem(where, "a <style> url()", u.group(2), known))
    return [line for line in out if line]


def _walk(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _walk(v, key)
    elif isinstance(value, str):
        yield key, value


def check_index(where: str, text: str) -> list[str]:
    """canvas.json: no picture by a remote address or a data: URI. A person's own dropped picture is theirs, so a /_blob/ url
    here is not matched against this run's uploads."""
    try:
        data = json.loads(text)
    except ValueError:
        return [f"{where}: not JSON, so the canvas cannot open it"]
    out = []
    for key, value in _walk(data):
        if key.lower() in ("src", "url", "image", "href", "poster") and (remote(value) and PICTURE_FILE.search(value)
                                                                         or value.lower().startswith("data:image")):
            out.append(f"{where}: {key} is {value[:80]}; a canvas picture is an upload, named by its /_blob/ url")
    return out


def known_blobs(blobs: dict | None) -> dict | None:
    """{"/_blob/<id>": size} from a blobs.json; None when there is no record to match against."""
    if blobs is None:
        return None
    out = {}
    for entry in blobs.values():
        entry = entry if isinstance(entry, dict) else {"url": entry}
        m = BLOB_ANY.search(str(entry.get("url") or ""))
        if m:
            out[m.group(0)] = entry.get("size")
    return out


def check(files: dict, blobs: dict | None) -> list[str]:
    """The read-back check over the canvas's files ({canvas path: text}): one line for each picture that will not load, or
    that is over 1 MB. blobs: the canvas's blobs.json (None: the upload list is not matched)."""
    known = known_blobs(blobs)
    out = []
    for path, text in sorted(files.items()):
        if path.endswith(".dc.html") and "/ds/" not in path:
            out += check_markup(path, text, known)
        elif path.endswith("canvas.json"):
            out += check_index(path, text)
    for blob, size in sorted((known or {}).items()):
        if isinstance(size, int) and size > MAX_BYTES:
            out.append(f"blobs.json: {blob} is {mb(size)}, over 1 MB; upload a copy of 1 MB or less")
    return list(dict.fromkeys(out))


def read_folder(folder) -> dict:
    """{canvas path: text} of every canvas.json and .dc.html under folder, at the path it has below it."""
    root = pathlib.Path(folder)
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(root.rglob("*")) if p.is_file() and (p.name == "canvas.json" or p.name.endswith(".dc.html"))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fit", help="make one picture 1 MB or smaller")
    f.add_argument("file")
    f.add_argument("--out", required=True)
    f.add_argument("--name")
    c = sub.add_parser("check", help="the read-back check of a published canvas's files")
    c.add_argument("folder")
    c.add_argument("--blobs", help="the canvas's blobs.json (its uploads and copies)")
    a = ap.parse_args(argv)
    if a.cmd == "fit":
        try:
            got = fit(a.file, a.out, a.name or pathlib.Path(a.file).stem)
        except Refused as refused:
            print(f"REFUSED: {refused}")
            return 1
        print(json.dumps(got, indent=1))
        return 0
    files = read_folder(a.folder)
    if not files:
        print(f"REFUSED: no canvas.json or .dc.html under {a.folder}: read the canvas's files back first")
        return 1
    blobs = json.loads(pathlib.Path(a.blobs).read_text()) if a.blobs and pathlib.Path(a.blobs).is_file() else None
    lines = check(files, blobs)
    for line in lines:
        print(f"REFUSED: {line}")
    if not lines:
        print(f"PASS: {len(files)} canvas file(s), every picture an upload of this canvas, 1 MB or smaller")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
