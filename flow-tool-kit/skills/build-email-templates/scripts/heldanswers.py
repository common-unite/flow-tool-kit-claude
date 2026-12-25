"""What this chat has read of the org, and how old each answer is: kept beside the emails' file, used again for an hour before a question, and as old as when it was first seen, however it is
handed in again (issue 762: answers from hours before were stamped with now, and a yes wrote over an email that another form named since). Used by chatemail.py. Python 3 standard library only."""
from __future__ import annotations

import hashlib
import json
import pathlib
import time

import orgread
import ownfile

QUERIES = "chatemail_queries"  # the queries one email file asked for, beside it
OLD = 0  # when an answer came of which nobody knows when: before everything, so what rests on it is read again before a write
KEEPS_FOR = 60 * 60  # seconds an answer of the org is used again in this chat, before the question. After the yes the org is read again whatever is kept


def of_ours(path: pathlib.Path) -> bool:
    try:
        said = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(said, dict) and QUERIES in said


def kept_files(folder: pathlib.Path) -> list[pathlib.Path]:
    return [p for p in sorted(folder.glob("*-queries*.json")) if ownfile.ours(p) and of_ours(p)]


def answers_kept(cb, kept: pathlib.Path, args, given: dict, read: list) -> tuple[list, dict, dict]:
    """(the queries this chat made before, their answers, when each came: of two answers to one read the newer is used; `read`: the files this run was given, which are none of these): so a run that comes with the newest answers alone, or writes to another file, reads
    nothing twice (issue 732: the org, the form, its fields and the emails' names each were). Of one connector and one org, for an hour, until something is sent:
    a file that does not say which org it is of, or says two, is not used. --fresh drops them all once, at its first run, and keeps what its own runs collect."""
    files, now, queries = {}, org_in(cb, given), []
    for path in (p for p in kept_files(kept.parent) if p.resolve() not in read):
        said = json.loads(path.read_text(encoding="utf-8"))
        queries += [x for x in said[QUERIES] if isinstance(x, list) and len(x) == 2 and x not in queries]  # what was asked: of use only with an answer to it
        answers, since = said.get("answers"), said.get("since")
        whose = org_in(cb, answers) if isinstance(answers, dict) else None
        if (whose and whose == said.get("org") and isinstance(since, (int, float)) and 0 <= time.time() - since < KEEPS_FOR and isinstance(said.get("at") or {}, dict)
                and not (said.get("connector") and args.connector and said["connector"] != args.connector)):
            files[path] = said
    own = files.get(kept)
    if getattr(args, "fresh", False):
        files = {kept: own} if own and own.get("fresh") else {}
        own = files.get(kept)
    orgs = {x["org"] for x in files.values()}
    now = now or (own["org"] if own else next(iter(orgs)) if len(orgs) == 1 else None)  # which org these are for is not known where two are left
    stored, when = {}, {}
    for said in files.values():
        for k, v in said["answers"].items() if said["org"] == now else ():
            at = (said.get("at") or {}).get(k, said["since"])
            if k not in when or at > when[k]:
                stored[k], when[k] = v, at
    return queries, stored, when


def org_in(cb, answers: dict) -> str | None:
    """The org these answers are of, by the read of its own record; None where that is not among them."""
    row = answers.get(cb.row_key(cb.ORGANIZATION))
    return next((str(r["Id"])[:15] for r in orgread.read(cb, row, cb.ORGANIZATION) if r.get("Id")), None) if row is not None and answered(cb, row, cb.ORGANIZATION) else None


def fresh_goes_on(cb, kept: pathlib.Path, args) -> bool:
    """Whether this run is a later one of a --fresh that is under way: it comes with answers, and the first run said so in the file. The first run takes no answers
    it is given: they are from before."""
    if not (args.rows or getattr(args, "row", None)) or not kept.exists():
        return False
    said = json.loads(kept.read_text(encoding="utf-8"))
    return bool(said.get("fresh")) and isinstance(said.get("since"), (int, float)) and 0 <= time.time() - said["since"] < KEEPS_FOR


def mark_of(cb, key: str, answer) -> str:
    """One answer to one read, the same however it is handed in: by its rows."""
    try:
        rows = sorted(json.dumps({k: v for k, v in r.items() if k != "attributes"}, sort_keys=True) for r in orgread.read(cb, answer))
    except cb.BuildError:
        rows = [json.dumps(answer, sort_keys=True)]
    return f"{key}:{digest_of(rows)}"


def first_in(folder: pathlib.Path) -> dict:
    """{one answer: when it was first seen here}, from every file of this chat, those too that are used no more."""
    out: dict = {}
    for path in kept_files(folder):
        for k, at in (json.loads(path.read_text(encoding="utf-8")).get("first") or {}).items():
            out[k] = min(at, out.get(k, at))
    return out


def asked_in(folder: pathlib.Path) -> dict:
    """{a read: when it was first asked for and not answered yet}, from every file of this chat."""
    out: dict = {}
    for path in kept_files(folder):
        for k, at in (json.loads(path.read_text(encoding="utf-8")).get("asked") or {}).items():
            out[k] = min(at, out.get(k, at))
    return out


def first_seen(cb, kept: pathlib.Path, args, given: dict, files: dict) -> dict:
    """The same with the answers of this run (`files`: the file of each that has one of its own). One nobody has seen before is as old as the file it came in, never newer: a file that was put aside for hours is hours old (issue 762: old answers handed
    in again were stamped with now, and another form's email was written over). One nobody has seen and no run of this chat asked for is OLD, whatever its file says: old answers put in a new file had
    the new file's time. One that was asked for is as old as the first time it was, at the latest."""
    first, now = first_in(kept.parent), time.time()

    def written(path) -> float:
        try:
            return min(now, pathlib.Path(path).expanduser().stat().st_mtime)
        except (OSError, TypeError):
            return now
    came, asked = {key: written(file) for key, file in files.items()}, asked_in(kept.parent)
    for k, v in given.items():
        at = came.get(k) if k in came else written(args.rows) if args.rows else now
        mark = mark_of(cb, k, v)
        first[mark] = min(at, first[mark] if mark in first else asked.get(k, OLD))
    return first


def digest_of(answer) -> str:
    return hashlib.sha256(json.dumps(answer, sort_keys=True).encode()).hexdigest()[:16]


def answered(cb, answer, soql: str = "") -> bool:
    try:
        orgread.read(cb, answer, soql)
    except cb.BuildError:
        return False
    return True


def in_row(row: dict, column: str):
    for part in column.split("."):
        row = (row or {}).get(part)
    return row
