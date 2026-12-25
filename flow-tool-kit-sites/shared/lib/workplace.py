"""Where a chat's own files go, so the publish tool can take them (issue 761).

A change was begun with a skill's own folder as the current one, as its page says ("from any skill's folder"), so the form's files were made inside the plugin, and the publish tool attaches nothing from
there: "only files this session is allowed to read can be attached". The first publish failed on the person's screen, and the chat copied the files out and published again. So:

    move          a command that makes files in the current folder makes them in the chat's working folder when the current one is the plugin's
    attachable    whoever prints a publish call: files that are inside the plugin all the same are copied out, and the call names the copies

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import os
import pathlib
import shutil
import tempfile

CHAT = "/home/claude"  # claude.ai chat's own working folder: every command starts there, and the publish tool reads it
SET = "FTK_WORK_FOLDER"  # another one, by name


def plugin() -> pathlib.Path:
    """The folder of the plugin this file is in (its shared/lib/)."""
    return pathlib.Path(__file__).resolve().parents[2]


def inside(path) -> bool:
    """Whether this is in the folder of a plugin: this one's, or another's that is installed beside it."""
    at = pathlib.Path(path).resolve()
    return any(p == plugin() or (p / ".claude-plugin" / "plugin.json").is_file() for p in (at, *at.parents))


def folder() -> pathlib.Path:
    """The first of these that can be written in and is not the plugin's."""
    for place in (os.environ.get(SET), CHAT):
        if place and os.path.isdir(place) and os.access(place, os.W_OK) and not inside(place):
            return pathlib.Path(place).resolve()
    place = pathlib.Path(tempfile.gettempdir()).resolve() / "flow-tool-kit-work"
    place.mkdir(parents=True, exist_ok=True)
    return place


def move(*given: str | None) -> list[str | None]:
    """Go to the working folder when the current one is the plugin's own. given: paths of the command, which stay what they were meant for: one that is there from here is given back whole."""
    if not inside(pathlib.Path.cwd()):
        return list(given)
    out = [str(pathlib.Path(x).resolve()) if x and x != "-" and pathlib.Path(x).exists() else x for x in given]
    os.chdir(folder())
    return out


def attachable(root, files=None) -> str:
    """The folder to publish these files from (all of them, with none named), each at the path it has below `root`: `root` itself, unless it is inside the plugin."""
    if not inside(root):
        return str(root)
    root = pathlib.Path(root).resolve()
    out = folder() / "_publish" / f"{root.parent.name}-{hashlib.sha1(str(root).encode()).hexdigest()[:8]}"
    for path in sorted(root.rglob("*")) if files is None else [root / f for f in files]:
        if path.is_file():
            target = out / path.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    return str(out)


def attachable_file(path) -> str:
    """The same for one file: a picture to upload."""
    path = pathlib.Path(path)
    return str(pathlib.Path(attachable(path.parent, [path.name])) / path.name) if inside(path) else str(path)
