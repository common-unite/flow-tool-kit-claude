"""What the builds made that a component library's artifact may not hold yet, for each library on its own (issue 753).

One working folder can hold two libraries: two customers', or a library read again into a folder of its own. All of them wrote their update into one folder, so one customer's files stood where another's
publish calls pointed. And a publish that could not be made was forgotten: the next build compared with the newer files here, and what the artifact lacked was never sent again. So:

    folder    the one folder of this library's updates, by its title and the orgs it was read from
    begin     before a build writes: what the library's files are now, so what changed is known even when the writing stops half way
    owed      every file the artifact is not known to hold as it is here, whichever build changed it
    sent      those a build's own calls published, as they were then: one that changed since is still owed
    wait, go_on, waiting    the builds whose closing words wait for their publish

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json
import pathlib

import savedlibrary
import sentstate

NAME, WHOSE, OWED, BEFORE = "_library-update", "whose.json", "owed.json", "before.json"


def _load(path: pathlib.Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def _save(path: pathlib.Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def all_in(home) -> list[pathlib.Path]:
    return sorted(p for p in pathlib.Path(home).glob(NAME + "*") if p.is_dir())


def folder(home, title: str, orgs: list, of) -> pathlib.Path:
    """The folder of the library with this title that was read from these orgs, made when there is none. A library that says no org is known by its own folder alone."""
    home, mine = pathlib.Path(home).resolve(), {str(x)[:15] for x in orgs}
    at = "" if mine else str(savedlibrary.base_of(of).resolve())
    for place in all_in(home):
        whose = _load(place / WHOSE)
        if whose.get("title") == title and (mine & set(whose.get("orgs") or []) if mine else whose.get("at") == at):
            if mine - set(whose["orgs"]):  # synced with another of its environments since: known by each of them
                _save(place / WHOSE, {**whose, "orgs": sorted(mine | set(whose["orgs"]))})
            return place
    place = home / f"{NAME}-{hashlib.sha256(json.dumps([title, sorted(mine), at]).encode()).hexdigest()[:10]}"
    _save(place / WHOSE, {"title": title, "orgs": sorted(mine), "at": at})
    return place


def _now(library) -> dict:
    """{a file of the library: its digest}, each from the newest folder that holds it."""
    out = {}
    for at in (savedlibrary.read(library) or {}).get("folders") or []:
        for path in savedlibrary.parts(at):
            out.setdefault(path, sentstate.digest(at, path, path))
    return out


def _written(out: pathlib.Path) -> set:
    return {str(x) for x in _load(out / "publish.json").get("write") or []}


def begin(out: pathlib.Path, library) -> None:
    if (out / BEFORE).is_file():  # the last build's writing never ended: what it changed is owed too
        _save(out / OWED, {"files": sorted({*(_load(out / OWED).get("files") or []), *_written(out)})})
    else:
        _save(out / BEFORE, {"files": _now(library)})
    (out / "publish.json").unlink(missing_ok=True)


def owed(out: pathlib.Path) -> list[str]:
    """After the writing: what was owed, what it lists, and what is another file than before."""
    before = _load(out / BEFORE).get("files")
    changed = {p for p in savedlibrary.parts(out) if sentstate.digest(out, p, p) != before.get(p)} if isinstance(before, dict) else set()
    files = sorted(p for p in {*(_load(out / OWED).get("files") or []), *_written(out), *changed} if (out / p).is_file())
    _save(out / OWED, {"files": files})
    (out / BEFORE).unlink(missing_ok=True)
    return files


def sent(out: pathlib.Path, files: dict) -> None:
    """files: {path: its digest when the calls were given out}."""
    _save(out / OWED, {"files": [p for p in _load(out / OWED).get("files") or [] if p not in files or sentstate.digest(out, p, p) != files[p]]})


def wait(out: pathlib.Path, form: str) -> None:
    _save(out / sentstate.PENDING, {"forms": sorted({*(_load(out / sentstate.PENDING).get("forms") or []), form})})


def go_on(out: pathlib.Path, form: str) -> None:
    left = [x for x in _load(out / sentstate.PENDING).get("forms") or [] if x != form]
    if left:
        _save(out / sentstate.PENDING, {"forms": left})
    else:
        (out / sentstate.PENDING).unlink(missing_ok=True)


def waiting(home, form) -> pathlib.Path | None:
    """The folder whose files this form's build has still to publish."""
    form = str(pathlib.Path(form).resolve())
    return next((p for p in all_in(home) if form in (_load(p / sentstate.PENDING).get("forms") or [])), None)
