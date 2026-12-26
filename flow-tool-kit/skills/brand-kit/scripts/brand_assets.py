#!/usr/bin/env python3
"""Download the picked images, ready to load into the org, and write review copies for a design canvas.

    python3 brand_assets.py _brand/<slug> [--file logo=path/to/logo.png ...]

Reads brand-kit.json (what each picture is for) and picked-files.json (each role's address on the site), both written
by brandkit.py confirm, and writes into the brand folder:

- assets/<role>.<ext>: the file to load into the org. A WebP or GIF becomes PNG or JPEG, because the Flow Tool Kit image
  picker lists only PNG, JPG and SVG files; anything wider than 2000px is scaled down to 2000px.
- canvas/<role>.<ext>: the copy a review canvas uploads. The banner is cropped to 3:1 around its focal point (the kit's
  bannerFocal, x,y from the top left, 0 to 1, else a little above the middle), so a cover crop never cuts
  through the subject. An SVG whose fills are CSS classes gets them written inline, because some viewers strip <style>
  and the logo would draw black.
- assets/manifest.json: per role the file, its source address, MD5 (the org's file checksum, used to find a copy already
  in the org), size, and the name it would take in an org that does not have it yet.

--file role=path uses a file the person supplied (an upload in chat, a file from the organization) for a picture that cannot be read
from where the draft said (HTTP 403 from bot protection), and only then: another picture is a change, with a draft of its own. What was
read for each picture is kept in the receipt, and brand_system.py build publishes that and nothing else.

Pillow (pip install pillow) converts, scales and crops. Without it, PNG, JPEG and SVG files are kept as they are, the
banner is not cropped, and a WebP or GIF is reported for conversion before it is loaded.
"""
import argparse
import hashlib
import io
import json
import pathlib
import re
import sys
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # found under python3 -I too
import brandkit  # noqa: E402
import brandvalues  # noqa: E402
import kitroute  # noqa: E402
import picturecheck  # noqa: E402
from webfetch import POLITE, NetworkUnavailable, egress_steps  # noqa: E402

MAX_WIDTH = 2000
PICKER_TYPES = (".png", ".jpg", ".jpeg", ".svg")


def role_file(role):
    """logoAlternate -> logo-alternate, photos/harvest-day -> photos/harvest-day."""
    return role if role.startswith("photos/") else re.sub(r"(?<!^)([A-Z])", r"-\1", role).lower()


def inline_svg_fills(svg):
    """CSS class fills and strokes (.cls-1{fill:#2f6b3a}) written onto each element; the <style> dropped."""
    rules = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", " ".join(re.findall(r"<style[^>]*>(.*?)</style>", svg, re.S))):
        props = dict((k.strip(), v.strip()) for k, v in re.findall(r"([\w-]+)\s*:\s*([^;]+)", body))
        for sel in selectors.split(","):
            m = re.fullmatch(r"\s*\.([\w-]+)\s*", sel)
            if m:
                rules.setdefault(m.group(1), {}).update(props)
    svg = re.sub(r"<style[^>]*>.*?</style>", "", svg, flags=re.S)
    svg = re.sub(r"<defs>\s*</defs>", "", svg)

    def apply(m):
        attrs = "".join(f' {k}="{v}"' for cls in m.group(2).split() for k, v in rules.get(cls, {}).items()
                        if k in ("fill", "stroke", "stroke-width", "opacity", "fill-opacity", "fill-rule"))
        return f"{m.group(1)}{attrs}"
    return re.sub(r'(<[a-zA-Z]+[^>]*?)\sclass="([^"]+)"', apply, svg)


def crop_box(width, height, focal=None, ratio=3.0):
    """(left, top, right, bottom) of the ratio:1 crop around the focal point; None when the image is already that wide."""
    if not width or not height or width / height >= ratio:
        return None
    fx, fy = focal or (0.5, 0.4)
    crop_height = int(width / ratio)
    top = int(min(max(fy * height - crop_height / 2, 0), height - crop_height))
    return 0, top, width, top + crop_height


def prepare(data, ext, banner=False, focal=None):
    """(file bytes, ext, canvas bytes, canvas ext, notes) for one image."""
    notes = []
    if ext == ".svg":
        text = data.decode("utf-8", "replace")
        canvas = inline_svg_fills(text) if "<style" in text else text
        if canvas != text and picturecheck.svg_problem(canvas.encode("utf-8")):
            canvas = text
        if canvas != text:
            notes.append("CSS fills written inline in the canvas copy")
        return data, ext, canvas.encode("utf-8"), ext, notes
    try:
        from PIL import Image
    except ImportError:
        if ext not in PICKER_TYPES:
            notes.append(f"{ext} is not listed by the image picker: install Pillow (pip install pillow) and run again, or convert it to PNG")
        if banner:
            notes.append("banner not cropped for the canvas (Pillow not installed)")
        return data, ext, data, ext, notes
    image = Image.open(io.BytesIO(data))
    transparent = image.mode in ("RGBA", "LA", "P") or "transparency" in image.info
    out_ext = ext if ext in PICKER_TYPES else (".png" if transparent else ".jpg")
    if out_ext != ext:
        notes.append(f"converted {ext} to {out_ext}: the image picker lists PNG, JPG and SVG only")
    if image.width > MAX_WIDTH:
        image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)))
        notes.append(f"scaled to {MAX_WIDTH}px wide")

    def save(img, extension):
        buffer = io.BytesIO()
        if extension == ".png":
            img.convert("RGBA" if transparent else "RGB").save(buffer, "PNG", optimize=True)
        else:
            img.convert("RGB").save(buffer, "JPEG", quality=85)
        return buffer.getvalue()

    unchanged = out_ext == ext and not any(n.startswith("scaled") for n in notes)
    file_bytes = data if unchanged else save(image, out_ext)
    canvas_bytes = file_bytes
    if banner:
        box = crop_box(image.width, image.height, focal)
        if box:
            canvas_bytes = save(image.crop(box), out_ext)
            notes.append(f"canvas copy cropped to 3:1 at y {box[1]} of {image.height}")
    return file_bytes, out_ext, canvas_bytes, out_ext, notes


def pixel_size(data, ext):
    if ext == ".svg":
        return 0, 0
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as image:
            return image.size
    except Exception:
        from site_crawl import image_size
        return image_size(data)


def store(folder, kit, role, data, source, focal=None):
    """Write one picture's file and its canvas copy into the brand folder; its manifest entry."""
    why = picturecheck.problem(data)
    if why:
        raise ValueError(f"{role}: {why}")
    ext = picturecheck.content_kind(data)  # what the bytes say, never what the name or the site says
    try:
        file_bytes, out_ext, canvas_bytes, canvas_ext, notes = prepare(data, ext, banner=role == "banner", focal=focal)
    except Exception as error:  # Pillow has its own for a damaged file, a huge one and a kind it was built without
        raise ValueError(f"{role}: this picture can't be opened ({str(error)[:80]}). Send a PNG of it") from error
    stem = role_file(role)
    for directory in ("assets", "canvas"):
        parent = folder / directory / pathlib.Path(stem).parent
        parent.mkdir(parents=True, exist_ok=True)
        for old in parent.glob(pathlib.Path(stem).name + ".*"):
            old.unlink()
    (folder / "assets" / (stem + out_ext)).write_bytes(file_bytes)
    (folder / "canvas" / (stem + canvas_ext)).write_bytes(canvas_bytes)
    width, height = pixel_size(file_bytes, out_ext)
    return {"file": stem + out_ext, "canvas": "../canvas/" + stem + canvas_ext, "source": source,
            "md5": hashlib.md5(file_bytes).hexdigest(), "width": width, "height": height,
            "assetName": brandkit.image_name(kit, role), **({"notes": notes} if notes else {})}


class GivenInstead(Exception):
    """The person's file takes this picture's place: it could not be read from where the draft said."""


def md5_of(path):
    try:
        return hashlib.md5(pathlib.Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def read_as(folder, entry):
    """The checksums of one picture's two files as they are here."""
    return {key: md5_of(pathlib.Path(folder) / "assets" / str(entry.get(key))) for key in ("file", "canvas")}


def as_it_was_read(folder, entry, got):
    """The picture's files are here, and are the ones that were read for it."""
    now = read_as(folder, entry)
    return bool(now["file"]) and (got is None or all(now[key] == got.get(key) for key in now))


def brandkit_receipt(folder):
    return kitroute.read_json(pathlib.Path(folder) / brandkit.RECEIPT)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder", help="the brand folder, _brand/<slug>")
    parser.add_argument("--file", action="append", default=[], help="role=path: the person's file for a picture that could not be read")
    parser.add_argument("--focal", help=argparse.SUPPRESS)  # a focal point is a pick (bannerFocal): another one than the kit's is refused, with the commands
    a = parser.parse_args(argv)
    folder = pathlib.Path(a.folder)
    kit = json.loads((folder / "brand-kit.json").read_text(encoding="utf-8"))
    picked_path = folder / "picked-files.json"
    picked = json.loads(picked_path.read_text(encoding="utf-8")) if picked_path.exists() else {}
    given = dict(item.split("=", 1) for item in a.file)
    focal = tuple(kit["bannerFocal"]) if kit.get("bannerFocal") else None
    roles = sorted(set(picked) | set(given))
    (folder / "assets").mkdir(exist_ok=True)
    (folder / "canvas").mkdir(exist_ok=True)
    manifest_path = folder / "assets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    problems = brandvalues.problems(kit)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    receipt = brandkit_receipt(folder)
    route = receipt.get("route") or [str(folder / "candidates.json"), str(folder / "picks.json")]
    a_change = lambda *sets: ("Pick it, then show the draft again:\n  " + kitroute.script("brandkit.py", "picks", route[0], "--out", route[1], *(f"--set={x}" for x in sets))
                              + "\n  " + kitroute.script("brandkit.py", "confirm", *route, *(receipt.get("answers") or [])))
    if a.focal and [float(v) for v in a.focal.split(",")] != list(focal or ()):
        print("Nothing is written: another focal point is another header than the one the draft listed. " + a_change(f"bannerFocal=[{a.focal}]"), file=sys.stderr)
        return 1
    if "files" in receipt and picked != receipt["files"]:
        print("Nothing is written: picked-files.json is not as the person's yes left it. " + "Show the draft again:\n  " + kitroute.script("brandkit.py", "confirm", *route, *(receipt.get("answers") or [])), file=sys.stderr)
        return 1
    unknown = [r for r in given if r not in (kit.get("images") or {})]
    if unknown:
        print(f"{', '.join(unknown)}: not in the kit the person confirmed ({', '.join(kit.get('images') or {}) or 'it has no picture'}). "
              + a_change(*(f"{role}={given[role]}" for role in unknown)), file=sys.stderr)
        return 1
    other = [r for r in given if r not in picked and md5_of(given[r]) != (kit["images"][r] or {}).get("md5")]
    if other:
        print(f"{', '.join(other)}: the kit has this picture already, and this file is another one. " + a_change(*(f"{role}={given[role]}" for role in other)), file=sys.stderr)
        return 1
    kept = [r for r, entry in (kit.get("images") or {}).items() if r not in roles and (entry or {}).get("md5")]
    for role in kept:  # an update leaves it in the design system as it is; an older file here is not that picture
        if (manifest.get(role) or {}).get("md5") not in (None, kit["images"][role]["md5"]):
            manifest.pop(role)
    if kept:
        print(f"kept as they are in the design system, nothing to download: {', '.join(kept)}")
    failed, unreachable = [], {}
    sums = receipt.get("sums") or {}  # the saved pictures' checksums, as the draft had them
    local = lambda role: role in picked and "://" not in str(picked[role])
    got, changes = dict(receipt.get("got") or {}), []
    read = {}
    for role in filter(local, roles):  # before anything is written: one saved picture may take another's place
        try:
            read[role] = pathlib.Path(picked[role]).read_bytes()
        except OSError as error:
            read[role] = error
    for role in roles:
        source, pick = picked.get(role) or given.get(role), [picked.get(role), sums.get(role)]
        there, crop = manifest.get(role) or {}, list(focal) if role == "banner" and focal else None
        if role not in given and there.get("for") == pick and there.get("focal") == crop and as_it_was_read(folder, there, got.get(role, {} if "files" in receipt else None)):
            print(f"{role}: assets/{there['file']}, here already")
            continue
        manifest.pop(role, None)  # an earlier file is not this pick's
        theirs = False
        try:
            if role not in picked:
                raise GivenInstead
            elif local(role):  # a picture of the saved kit, which kitroute.py gave by its file
                data = read[role]
                if isinstance(data, OSError):
                    raise data
                if sums.get(role) and hashlib.md5(data).hexdigest() != sums[role]:
                    raise ValueError("it is not the picture the saved kit has")
            else:
                data, _ = POLITE.body(picked[role])
            if role in given:
                store(folder, kit, role, data, source, focal)  # raises when it is no picture that can be used
                changes.append(role)
        except Exception as problem:
            error = problem
            if role in given:
                theirs, source = True, given[role]
                try:
                    data, error = pathlib.Path(source).read_bytes(), None
                except OSError as unread:
                    error = unread
        else:
            error = None
        if error is not None:
            failed.append(role)
            why = error.strerror if isinstance(error, OSError) and error.strerror else error
            print(f"{role}: {source} could not be read ({why}). Save the image and pass --file {role}=<path>:\n  " + kitroute.script("brand_assets.py", a.folder, "--file") + f" {role}=<path>")
            if isinstance(error, NetworkUnavailable) or getattr(error, "code", None) == 403:  # unreachable, or refused (a chat's egress, or bot protection)
                unreachable.setdefault(urllib.parse.urlsplit(str(source)).hostname or str(source), str(source))
            continue
        try:
            manifest[role] = entry = {**store(folder, kit, role, data, source, focal), "for": pick, **({"focal": crop} if crop else {})}
        except ValueError as error:
            failed.append(role)
            print(f"{error}. With a file:\n  " + kitroute.script("brand_assets.py", a.folder, "--file") + f" {role}=<path>")
            continue
        got[role] = {**read_as(folder, entry), **({"given": pathlib.Path(source).name} if theirs and role in picked else {})}
        notes = entry.get("notes")
        print(f"{role}: assets/{entry['file']} ({entry['width']}x{entry['height']}){' (' + '; '.join(notes) + ')' if notes else ''}")
    manifest_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    if receipt:
        (folder / brandkit.RECEIPT).write_text(json.dumps({**receipt, "got": got}, indent=1) + "\n", encoding="utf-8")
    print(f"{manifest_path}: {len(manifest)} files" + (f"; {len(failed)} could not be read: {', '.join(failed)}" if failed else ""))
    for url in unreachable.values():
        print(egress_steps(url))
    if changes:
        print(f"Not used: the file given for {', '.join(changes)}. That picture was read from where the draft said, and it is the one the person said yes to. " + a_change(*(f"{role}={given[role]}" for role in changes)), file=sys.stderr)
    return 1 if failed or changes else 0


if __name__ == "__main__":
    sys.exit(main())
