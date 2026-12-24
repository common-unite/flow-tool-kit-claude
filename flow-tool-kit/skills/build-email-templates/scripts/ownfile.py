"""The files these scripts write, and the proof that one is theirs: the content's own digest inside it (issue 732). A file that lacks the proof, or was changed since, is
somebody's: it is never written over, whatever its name and whatever keys it has. Python 3 standard library only."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import zipfile

MARK = "written_by_these_scripts"


def digest(value: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in value.items() if k != MARK}, sort_keys=True, ensure_ascii=False).encode("utf-8", "surrogatepass")).hexdigest()


def marked(value: dict) -> dict:
    return {**{k: v for k, v in value.items() if k != MARK}, MARK: digest(value)}


def ours_text(text: str | None) -> bool:
    try:
        said = json.loads(text or "")
    except ValueError:
        return False
    if not isinstance(said, dict):
        return False
    if MARK in said:
        return said[MARK] == digest(said)
    return "plan" not in said and isinstance(said.get("seal"), dict) and said["seal"].get("of") == _sealed(said)  # a file of requests carries chatbuild's own seal


def _sealed(said: dict) -> str | None:
    try:
        import chatbuild  # build-template's, which every command that writes such a file has found
        return chatbuild.digest(said)
    except (ImportError, KeyError, TypeError, AttributeError):
        return None


def _parts(z: zipfile.ZipFile) -> str:
    return hashlib.sha256(json.dumps([[n, hashlib.sha256(z.read(n)).hexdigest()] for n in sorted(z.namelist())]).encode()).hexdigest()


def ours(path) -> bool:
    """Whether what is at this path is a file these scripts wrote, as they wrote it."""
    at = pathlib.Path(path)
    if at.is_symlink() or not at.is_file():
        return False
    try:
        if zipfile.is_zipfile(at):
            with zipfile.ZipFile(at) as z:
                return z.comment == f"{MARK} {_parts(z)}".encode()
        return ours_text(at.read_text(encoding="utf-8"))
    except (OSError, ValueError, zipfile.BadZipFile):
        return False


def free(path) -> bool:
    """Whether a file may be written there: nothing is, or one of these scripts' own."""
    return not os.path.lexists(path) or ours(path)


def hold(path) -> pathlib.Path:
    if not free(path):
        raise ValueError(f"{path} is there already and is not a file these scripts wrote, or it was changed since: nothing was written over it. Give another name")
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    return pathlib.Path(path)


def put(path, value: dict) -> None:
    """Every JSON file of chatemail.py: over its own alone, and with its proof in it. A sealed file of requests has one already."""
    hold(path).write_text(json.dumps(value if "seal" in value else marked(value), indent=1, ensure_ascii=False), encoding="utf-8")


def zipped(path, files: dict) -> None:
    with zipfile.ZipFile(hold(path), "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    with zipfile.ZipFile(path, "a") as z:
        z.comment = f"{MARK} {_parts(z)}".encode()
