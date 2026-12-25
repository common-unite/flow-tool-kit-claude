"""The answers a chat saved, for every command that takes them (--org-rows, --rows, --answers): one reader (issue 740).

    saved(path)                 one JSON file, {a key or step: its answer}, or a folder that holds each answer whole in a file of its own, as it came
    saved(path, keys=steps)     the same, for names a file name cannot hold ("page:2/compare" is page-2-compare.json)

    rows(answer)                the rows of one answer in any shape a connector gives them in, or Unknown

A path that cannot be read is an error that names it, never an empty answer: taken as empty, the org was asked again for what the chat had. No error here repeats a word of what was
given: it can hold a person's record (issue 753). Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import time


def file_name(key: str) -> str:
    """The name of the file one answer is saved in: its key or its step, with what a file name cannot hold as a dash."""
    return re.sub(r"[^\w.-]", "-", key) + ".json"


class Unknown(ValueError):
    """An answer in a shape nobody here knows: asked for again, never taken for no rows."""


class Refused(ValueError):
    """The org's own words for why it did not answer."""


SHAPES = "give the rows as a list, or whole as {\"records\": [...]}, or, when the org did not answer, refused: and why"


def rows(answer) -> list:
    """The rows of one answer: a list of them, {"records": [...]} (or "rows"), and either within "result" or "body", as each connector wraps them."""
    for _ in range(4):
        if isinstance(answer, dict):
            why = next((answer[k] for k in ("errorCode", "error") if answer.get(k)), None) or (answer.get("name") or "FAILED" if answer.get("status") not in (None, 0) and answer.get("message") else None)
            code = answer.get("status_code")
            inner = next((answer[k] for k in ("records", "rows", "result", "body") if isinstance(answer.get(k), (list, dict))), None)
            if why or isinstance(code, int) and code >= 400 and inner is None:
                raise Refused(f"{why if isinstance(why, str) else 'FAILED'}: {answer.get('message') or code or 'no reason was given'}")
            if isinstance(code, int) and code >= 400:
                try:
                    rows(inner)
                except Refused:
                    raise
                except Unknown:
                    pass
                raise Refused(f"FAILED: status {code}")
            if inner is None:
                raise Unknown(f"its answer is an object with no rows in it: {SHAPES}")
            answer = inner
            continue
        if isinstance(answer, list) and all(isinstance(x, dict) for x in answer):
            said = next((x for x in answer if x.get("errorCode")), None)
            if said:
                raise Refused(f"{said['errorCode']}: {said.get('message')}")
            return answer
        if isinstance(answer, str) and answer.strip() and not re.search(r"^\s*[\[{]|\{\s*\"|\"records\"", answer):
            raise Refused(answer.strip())  # the org's or the connector's words
        break
    raise Unknown(f"its answer is {'a list of something else than rows' if isinstance(answer, list) else 'cut off, or no rows at all'}: {SHAPES}")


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
        raise ValueError(f"the saved answers in {path} could not be read ({what(error)}). Nothing was done with them: give the file or the folder they are in") from None


def what(error: Exception) -> str:
    """An error without the text it was raised over: its kind, and where."""
    if isinstance(error, json.JSONDecodeError):
        return f"not whole JSON at line {error.lineno}, column {error.colno}"
    if isinstance(error, UnicodeError):
        return "not UTF-8 text"
    return str(error.strerror or type(error).__name__) if isinstance(error, OSError) else str(error)


def saved_at(path, key: str) -> float:
    """When one answer was saved: its own file's time in a folder, whose own time says only when something was last put in it; the file's, where one holds them all."""
    path = pathlib.Path(path)
    if path.is_dir():  # a file can keep the "@" of its key, which is read as well
        path = next((x for x in (path / file_name(key), path / f"{key}.json") if x.is_file()), path / file_name(key))
    return path.stat().st_mtime


def recent(path, within: float, keys=()) -> dict:
    """`saved`, without the answers of a folder that are older than `within` seconds: they are asked for again, and one read made since does not make them new."""
    now = time.time()
    return {k: v for k, v in saved(path, keys).items() if not pathlib.Path(path).is_dir() or now - saved_at(path, k) <= within}


def oldest(path) -> float:
    """When the first of them was saved."""
    path = pathlib.Path(path)
    return min([x.stat().st_mtime for x in path.iterdir() if x.is_file()], default=path.stat().st_mtime) if path.is_dir() else path.stat().st_mtime


REFUSED = re.compile(r"refused\b[ \t:,]*", re.I)


def typed(text: str, asked: dict, since: float = 0) -> dict:
    """The answers as a chat gives them in one command (issue 753: one whose connector gave them inline went looking for its own transcript, then sent fifteen reads again): each read's key,
    then the file its answer was saved in, or what came back, or its rows alone without their `attributes`, or `refused: why`. `asked`: {key: its query}. A read of one column can be
    given as a list of its values. A key with nothing after it has no answer yet and is left out. `since`: a file from before it is another read's answer, and is refused."""
    keys = "|".join([*map(re.escape, sorted(asked, key=len, reverse=True)), "r[0-9a-f]{8}"])
    marks, out = list(re.finditer(rf"^[ \t]*[\"']?({keys})[\"']?(?=[ \t:=]|$)[ \t]*[:=]?[ \t]*", text, re.M)), {}
    for mark, after in zip(marks, [*marks[1:], None]):
        key, said = mark[1], text[mark.end():after.start() if after else len(text)].strip().rstrip(",").strip()
        if key not in asked:  # a key alone, by its own pattern: no word of an answer
            raise ValueError(f"{key} is none of the reads that were asked for")
        if not said:
            continue
        if REFUSED.match(said):
            out[key] = [{"errorCode": "REFUSED", "message": REFUSED.sub("", said, count=1) or "refused"}]
            continue
        out[key] = _rows(key, _answer(key, said, since), asked[key])
    return out


def _answer(key: str, said: str, since: float = 0):
    inline = said[0] in "[{"
    if not inline:
        try:
            path = pathlib.Path(said.strip("\"'`")).expanduser()
            old, said = path.stat().st_mtime < since, path.read_text(encoding="utf-8-sig")
        except (OSError, ValueError) as error:
            raise ValueError(f"{key}: what follows it is no file that can be read ({what(error)}), and no answer either: it is neither JSON nor \"refused: why\"") from None
        if old:
            raise ValueError(f"{key}: the file it names was saved before this read of the org began, so it holds an older answer")
    try:
        return json.loads(said)
    except ValueError as error:
        start = min((said.index(c) for c in "[{" if c in said), default=-1)
        try:
            if start < 0:
                raise ValueError
            return json.JSONDecoder().raw_decode(said[start:])[0]  # a tool's own words before what it saved
        except ValueError:
            raise ValueError(f"{key}: its answer is {what(error)}") from None


def _rows(key: str, answer, soql: str):
    column = re.match(r"SELECT ([\w.]+) FROM ", soql)
    if isinstance(answer, list) and answer and all(isinstance(x, str) for x in answer):
        if not column:
            raise ValueError(f"{key}: a list of words is the answer to a read of one column alone, and this one reads more: {soql[:80]}")
        return [{column[1]: x} for x in answer]
    return answer
