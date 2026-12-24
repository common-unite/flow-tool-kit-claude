"""The answers a chat saved, for every command that takes them (--org-rows, --rows, --answers): one reader (issue 740).

    saved(path)                 one JSON file, {a key or step: its answer}, or a folder that holds each answer whole in a file of its own, as it came
    saved(path, keys=steps)     the same, for names a file name cannot hold ("page:2/compare" is page-2-compare.json)

A path that cannot be read is an error that names it, never an empty answer: taken as empty, the org was asked again for what the chat had. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import time


def file_name(key: str) -> str:
    """The name of the file one answer is saved in: its key or its step, with what a file name cannot hold as a dash."""
    return re.sub(r"[^\w.-]", "-", key) + ".json"


def saved(path, keys=()) -> dict:
    path = pathlib.Path(path)
    try:
        if not path.is_dir():
            answers = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(answers, dict):
                raise ValueError("it is not one JSON object with each answer under its key")
            return answers
        called, out = {file_name(k)[:-5]: k for k in keys}, {}
        for file in sorted(x for x in path.iterdir() if x.is_file() and not x.name.startswith(".")):
            text = file.read_text(encoding="utf-8-sig")
            try:
                answer = json.loads(text)
            except ValueError:  # words that are no JSON are an answer too, and never taken for rows
                answer = text
            out[called.get(file.stem, file.stem)] = answer
        return out
    except (OSError, ValueError) as error:
        raise ValueError(f"the saved answers in {path} could not be read ({error}). Nothing was done with them: give the file or the folder they are in") from None


def saved_at(path, key: str) -> float:
    """When one answer was saved: its own file's time in a folder, whose own time says only when something was last put in it; the file's, where one holds them all."""
    path = pathlib.Path(path)
    return (path / file_name(key) if path.is_dir() else path).stat().st_mtime


def recent(path, within: float, keys=()) -> dict:
    """`saved`, without the answers of a folder that are older than `within` seconds: they are asked for again, and one read made since does not make them new."""
    now = time.time()
    return {k: v for k, v in saved(path, keys).items() if not pathlib.Path(path).is_dir() or now - saved_at(path, k) <= within}


def oldest(path) -> float:
    """When the first of them was saved."""
    path = pathlib.Path(path)
    return min([x.stat().st_mtime for x in path.iterdir() if x.is_file()], default=path.stat().st_mtime) if path.is_dir() else path.stat().st_mtime
