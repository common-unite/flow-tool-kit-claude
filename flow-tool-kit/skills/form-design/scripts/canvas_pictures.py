#!/usr/bin/env python3
"""The pictures a canvas already has, for a plan that does not say where they are (issue 740).

    python3 canvas_pictures.py ask  <plan.json> <folder>     the boards to read out of the canvas, and what stands where on them
    python3 canvas_pictures.py take <plan.json> <folder>     the boards were read into that folder: each picture's address, recorded

A canvas drawn before it kept what it holds (canvas_state, `holds`) says nothing of its pictures, and a draw then asked for each of them again: a chat
told a person that their banner and logo had to be uploaded once more, while both were on the canvas. Its boards name them. The design the canvas was
drawn from, drawn again beside it, says where each picture stands (its element's class, and which one of that class it is), and the canvas's board has
the address at that very place. A picture that is not there, that a change replaced or that cannot be told from another stays one to bring in, and is named. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import pathlib
import re
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import canvas_state  # noqa: E402
import draw_plan  # noqa: E402  puts the shared folder on the path
import canvasimages  # noqa: E402

WANTED = "pictures.json"  # in the folder: each picture's board, its place there and what is said of the images of its kind, and the designs that say so
UPLOADS = "pictures-waiting.json"  # beside it: those pictures, as a draw lists them
MARK = "ftk-place-"
IMG = re.compile(r"<img\b[^>]*>")


def waiting(design: pathlib.Path) -> list[str]:
    """The pictures the last draw had no address for."""
    try:
        left = json.loads((design / "uploads.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [x["name"] for x in [*(left.get("files") or []), *(left.get("copies") or [])]]


def pictures(board: str) -> dict:
    """{(an image's class, which one of that class): (its address, what is said of it)}, every image of a class counted."""
    out, seen = {}, {}
    for tag in IMG.findall(board):
        of, src, alt = (re.search(rf'\b{k}="([^"]*)"', tag) for k in ("class", "src", "alt"))
        name = of[1] if of else ""
        seen[name] = seen.get(name, 0) + 1
        if name:
            out[f"{name} {seen[name]}"] = (src[1] if src else "", alt[1] if alt else "")
    return out


def places(board: str) -> dict:
    """{(an image's class, which one of that class): its address}."""
    return {at: url for at, (url, _) in pictures(board).items() if canvasimages.BLOB.match(url)}


def row(board: str, at: str) -> list:
    """What is said of each image of that place's class, in order: with the same row on both boards, a place is the same picture's."""
    return [said for one, (_, said) in pictures(board).items() if one.rpartition(" ")[0] == at.rpartition(" ")[0]]


def ask(plan: pathlib.Path, folder: pathlib.Path, changed=(), as_was=()) -> list[str]:
    """The boards to read, as few as name every picture. as_was: the designs the canvas was drawn from, each form of it: where a picture stands on the canvas they say, and never the
    design a change is in already, where two pictures may have traded places. They are drawn once to know what waits and once with a mark for each picture, beside the
    form's own drawing; nothing is published or recorded."""
    as_was = [pathlib.Path(x) for x in as_was] or [plan]
    if len(as_was) == 1 and not waiting(plan.parent / "design"):
        return []
    audits = {f: f.read_bytes() if f.is_file() else None for f in {x.parent / "field-audit.csv" for x in as_was}}
    held = {x: x.read_bytes() for x in as_was}
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as aside:
        aside = pathlib.Path(aside)
        if (plan.parent / "design" / "blobs.json").is_file():
            shutil.copyfile(plan.parent / "design" / "blobs.json", aside / "blobs.json")

        def draw(*more) -> bool:
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    return not draw_plan.main([*map(str, as_was), "--out", str(aside), "--mode", "chat", "--not-published", *more])
            except SystemExit:
                return False
        try:
            all_ = waiting(aside) if draw() else []
            names = [n for n in all_ if n not in changed]
            if names:  # the next draw has an address for each, and lists none
                shutil.copyfile(aside / "uploads.json", folder / UPLOADS)
            if not names or not draw("--record-blobs", json.dumps({n: f"/_blob/{MARK}{k}" for k, n in enumerate(all_)})):
                return []
            boards = {b.name: b.read_text(encoding="utf-8") for b in sorted((aside / "project").glob("*.dc.html"))}
        finally:
            for file, was in {**audits, **held}.items():
                file.write_bytes(was) if was is not None else file.unlink(missing_ok=True)
    stands = {name: {url: at for at, url in reversed(list(places(text).items()))} for name, text in boards.items()}
    left, wanted = {f"/_blob/{MARK}{k}": n for k, n in enumerate(all_) if n in names}, {}
    while left:
        best = max(stands, key=lambda b: len(set(stands[b]) & set(left)), default=None)
        if best is None or not set(stands[best]) & set(left):
            break
        for url in set(stands[best]) & set(left):
            wanted[left.pop(url)] = {"board": best, "at": stands[best][url], "row": row(boards[best], stands[best][url])}
    of = [canvas_state.digest(json.loads(x.read_text(encoding="utf-8"))) for x in as_was]
    (folder / WANTED).write_text(json.dumps({"of": of, "pictures": wanted}, indent=1) + "\n", encoding="utf-8")
    return sorted({w["board"] for w in wanted.values()})


def asked(folder: pathlib.Path) -> tuple[dict, list]:
    """({a picture's name: where it stands}, the digests of the designs that say so)."""
    try:
        held = json.loads((folder / WANTED).read_text(encoding="utf-8"))
        return held["pictures"], held["of"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}, []


def there(folder: pathlib.Path) -> dict:
    """{a picture's name: its address} of each that can be told on the canvas's own boards: the design that says where it stands is still the canvas's, and the images of its kind
    are on the board as that design has them."""
    wanted, of = asked(folder)
    if (folder / canvas_state.STATE).is_file():  # the canvas's own list, read with the boards
        try:
            now = {p["digest"] for p in canvas_state.check_state(canvas_state.load_json(folder / canvas_state.STATE, "The settings"))}
        except canvas_state.Unreadable:
            now = set(of)
        if set(of) - now:
            return {}  # it was drawn again since, from another design
    out = {}
    for name, where in wanted.items():
        board = (folder / where["board"]).read_text(encoding="utf-8") if (folder / where["board"]).is_file() else ""
        url = places(board).get(where["at"])
        if url and row(board, where["at"]) == where["row"]:
            out[name] = url
    return out


def pending(folder: pathlib.Path) -> list[str]:
    """The pictures that were looked for and cannot be told on the canvas's boards."""
    found = there(folder)
    return [n for n in asked(folder)[0] if n not in found]


def take(plan: pathlib.Path, folder: pathlib.Path) -> list[str]:
    """The pictures found on the canvas's own boards, recorded as an upload's or a copy's answer is."""
    found = there(folder)
    return canvasimages.record(plan.parent / "design" / "blobs.json", folder / UPLOADS, found) if found else []


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 3 or args[0] not in ("ask", "take"):
        print(__doc__)
        return 2
    plan, folder = pathlib.Path(args[1]).resolve(), pathlib.Path(args[2]).resolve()
    if args[0] == "take":
        print("\n".join(take(plan, folder)))
        if left := pending(folder):
            print(f"Not matched on the canvas's boards, so still to be brought in: {', '.join(left)}. Nothing there says which picture is which, and none was guessed.")
        return 0
    more = argparse.ArgumentParser()
    more.add_argument("changed", nargs="*")
    more.add_argument("--as-was", action="append", default=[])
    more = more.parse_intermixed_args(args[3:])
    print("\n".join(ask(plan, folder, more.changed, more.as_was)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
