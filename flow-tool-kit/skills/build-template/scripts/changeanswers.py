"""The answers of one change's reads, saved by one command as they come (issue 740, for changeform.py).

    changeform.py _forms/<slug>/plan.json --answers - <<'ROWS'
    r313a71f6 /<the folder the app names>/toolu_...-76b2551b.txt     the file the app saved the answer in; a * may stand for a part of its name
    r6d6da0fb {"status_code":200,"body":{...}}                       a short answer, as it came
    ROWS

A chat saved them by hand: long answers with cp, short ones typed again, and in its next change it copied six files of the change before, because they "came back
identical". A copy looks new, whatever its age (its time is the copy's), so the age a file has says nothing: which answer is given for which read is recorded here.
Each read has one accepted answer, the first that came. At the next edit of the same change one kind stands, and only while it is proved (issue 779): the whole of a page or a section, read by its Id, whose
time the list of the form's pages and sections, read again with every ask, still gives, and which the read right before the write compares once more (unmoved.py). An answer of another org stands for none of this one's, whatever Ids and times they
share, as a sandbox does with the org it was copied from. Which org it is, what a component asks, a
list's values, a field, who may see it: nothing compares those again, so each ask reads them anew.

    what was accepted stays: the same again is passed over, another is refused, and nothing is written over
    what was refused stays refused, whoever gives it again and beside what: a file given for another read, one kept in the form's own folder, one from before its record moved or before this chat's change
    a new answer to a read is taken only when the command asked for that read again: its record moved (`stale`), the last change is in the org (`over`), or the first one could not be used

No error says anything of what was given: an answer of the org can hold people's data. It names the line, or the read. Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import glob
import hashlib
import json
import os
import pathlib
import re
import shutil
import time

import savedanswers

STATE = "change-reads.json"  # beside plan.json: what was asked, what was taken for it, and what the reply opens with
ROWS = "org-rows"
KEY = re.compile(r"r[0-9a-f]{8}\b")
RECORDS = tuple(f"FlowToolKit__{x}__c" for x in ("Form_Template", "Form_Template_Page", "Form_Template_Page_Section"))  # what a change writes: each row has the time it last changed


class ToFix(ValueError):
    """What is still needed before the next step: said, and no failure."""


def state(plan: pathlib.Path) -> dict:
    try:
        held = json.loads((plan.parent / STATE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def keep(plan: pathlib.Path, held: dict) -> None:
    (plan.parent / STATE).write_text(json.dumps(held, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def fresh(plan: pathlib.Path, more: list) -> None:
    """A new change: nothing that was answered before it stands for its reads, and what was given or refused before it is never one of its answers."""
    shutil.rmtree(plan.parent / ROWS, ignore_errors=True)
    held = state(plan)
    keep(plan, {"used": held.get("used") or {}, "refused": held.get("refused") or {}, "opening": held.get("opening") or [], "more": more, "since": {"*": time.time()}, **({"other": held["other"]} if held.get("other") else {})})


def _by_id(read: dict) -> bool:
    return _table(read) in RECORDS and bool(BY_ID.search(str((read or {}).get("soql") or "")))


def go_on(plan: pathlib.Path, more: list, built: str, again: bool = False) -> None:
    """Another edit of a change that is not in the org yet: the pages and sections that were read whole are kept, to be proved (`stale`). built: what the last build left in the plan; another build since is
    another org to read. again: they ask for another look, and that reads all of it."""
    held = state(plan)
    if not held.get("since") or held.get("built") not in (None, built) or again:
        fresh(plan, more)
        return keep(plan, {**state(plan), "built": built})
    every = {**(held.get("every") or {}), **{r["key"]: r for r in held.get("reads") or []}}
    org = {k: v for k, v in (held.get("saved") or {}).items() if _by_id(every.get(k))}
    of = _org(plan, held) or held.get("org") or ""
    dropped = [k for k in held.get("saved") or {} if k not in org and KEY.fullmatch(k)]
    for key in dropped:
        (plan.parent / ROWS / savedanswers.file_name(key)).unlink(missing_ok=True)
    keep(plan, {**{k: held[k] for k in ("used", "refused", "opening", "other", "at", "asks", "stopped") if k in held}, "more": more, "built": built, "saved": org, "every": every, "carried": list(org), "org": of,
                "since": {**(held.get("since") or {}), **dict.fromkeys(dropped, time.time())}})


def _table(read: dict) -> str:
    return (str((read or {}).get("soql") or "").split(" FROM ", 1) + [""])[1].split(" ")[0]


def _org(plan: pathlib.Path, held: dict) -> str:
    """The org that gave this ask's answers; "" while its own row is not here."""
    import chatbuild
    every = {**(held.get("every") or {}), **{r["key"]: r for r in held.get("reads") or []}}
    for key in held.get("saved") or {}:
        if _table(every.get(key)) == "Organization" and (data := accepted(plan, key)) is not None:
            with contextlib.suppress(ValueError, chatbuild.BuildError):
                return str(next(iter(chatbuild.answer_rows(json.loads(data.decode("utf-8-sig")))), {}).get("Id") or "")[:15]
    return ""


BY_ID = re.compile(r" WHERE Id IN \([^()]*\)$")


def stale(plan: pathlib.Path, rows_of, stamps, at_the_end: bool = False) -> bool:
    """Drops each kept answer whose record the reads of this ask do not say to be as it was, so it is read again; whether there was one. rows_of: an answer's rows (chatbuild.answer_rows); stamps: {a record:
    when it last changed} of rows (unmoved.stamps). at_the_end: nothing more is read, so what nothing proved goes too."""
    held, saved = state(plan), {}
    every = {**(held.get("every") or {}), **{r["key"]: r for r in held.get("reads") or []}}
    carried = [k for k in held.get("carried") or [] if k in (held.get("saved") or {})]
    if not carried:
        return False
    for key in held.get("saved") or {}:
        if _table(every.get(key)) in RECORDS and (data := accepted(plan, key)) is not None:
            with contextlib.suppress(ValueError):  # an answer that is none is said by the run that uses it
                saved[key] = rows_of(json.loads(data.decode("utf-8-sig")))
    fresh = {}
    for key, rows in saved.items():
        fresh.update(stamps(rows) if key not in carried else {})
    now = _org(plan, held)
    if not fresh and not at_the_end:
        return False
    gone = [k for k in carried if not now or now != held.get("org") or not saved.get(k) or any(not x.get("SystemModstamp") or fresh.get(str(x.get("Id"))[:15]) != x["SystemModstamp"] for x in saved[k])]
    for key in gone:
        (plan.parent / ROWS / savedanswers.file_name(key)).unlink(missing_ok=True)
    keep(plan, {**held, "saved": {k: v for k, v in held["saved"].items() if k not in gone}, "carried": [] if at_the_end else [k for k in carried if k not in gone],
                "since": {**(held.get("since") or {}), **dict.fromkeys(gone, time.time())}})
    return bool(gone)


def names(plan: pathlib.Path) -> list:
    held = state(plan)
    return [*(held.get("keys") or []), *(held.get("files") or {})]


def reads_of(plan: pathlib.Path, names) -> list:
    """The reads of these names, whole, whichever round of the change printed them."""
    held = state(plan)
    every = {**(held.get("every") or {}), **{r["key"]: r for r in held.get("reads") or []}}
    return [every[n] for n in names if n in every]


def asked(plan: pathlib.Path, reads: list, files: dict) -> None:
    """These reads were printed now, and only for them is a new answer taken. files: {what an answer is called: where it goes} for what is read from the canvas beside them."""
    held, new, now = state(plan), [*(r["key"] for r in reads), *files], time.time()
    tries, since = {**(held.get("tries") or {})}, {**(held.get("since") or {})}
    for r in reads:
        if r["key"] in (held.get("saved") or {}):  # its answer came, and it is asked for all the same: once more, and never for ever
            tries[r["key"]], since[r["key"]] = tries.get(r["key"], 0) + 1, now
    if stuck := [r for r in reads if tries.get(r["key"], 0) > 1]:
        raise ToFix(f"Read {', '.join(r['key'] for r in stuck)} came back twice with nothing in it that can be used, so it is not asked for again, and nothing was changed. Say in one line that the org did not "
                    "give what this needs, with what its answer said in plain words, and end the turn")
    for r in reads:
        (plan.parent / ROWS / savedanswers.file_name(r["key"])).unlink(missing_ok=True)
    keep(plan, {**held, "keys": [r["key"] for r in reads], "reads": reads, "tries": tries, "since": since,
                "every": {**(held.get("every") or {}), **{r["key"]: r for r in [*(held.get("reads") or []), *reads]}}, "files": {**(held.get("files") or {}), **{k: str(v) for k, v in files.items()}}, "at": {**(held.get("at") or {}), **dict.fromkeys(new, now)},
                "saved": {k: v for k, v in (held.get("saved") or {}).items() if k not in new}, "without": [k for k in held.get("without") or [] if k not in new], "pending": True})


def settled(plan: pathlib.Path) -> None:
    """Every read has its answer and the question is there: the steps after its yes make reads of their own."""
    keep(plan, {**state(plan), "pending": False})


def stopped(plan: pathlib.Path, unusable: list = ()) -> None:
    """What the org said does not let the change go on: a look that is asked for again reads it anew. unusable: the reads whose answer was no answer; the next edit asks for them again."""
    held = state(plan)
    for key in unusable:
        (plan.parent / ROWS / savedanswers.file_name(key)).unlink(missing_ok=True)
    keep(plan, {**held, "stopped": True, "saved": {k: v for k, v in (held.get("saved") or {}).items() if k not in unusable}})


def over(plan: pathlib.Path) -> None:
    """The change is in the org: no read of it waits, and no answer of it stands for a later change: its records moved, and which org answers is asked for every change."""
    import onlyasked
    onlyasked.over(plan)
    held = state(plan)
    fresh(plan, [])
    keep(plan, {**state(plan), "files": held.get("files") or {}, "without": held.get("without") or [], "saved": {k: v for k, v in (held.get("saved") or {}).items() if k in (held.get("files") or {})}})


def _digest(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def pairs(text: str, names: list) -> list[tuple[str, str]]:
    """[(which read, what was given for it)]: one starts at a line that begins with its name, and an answer may go over several lines."""
    out: list = []
    starts = re.compile(r"^\s*(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")[ \t:=]+(?=\S)") if names else None
    for n, line in enumerate(text.splitlines(), 1):
        found = starts.match(line) if starts else None
        if found:
            out.append([found[1], line[found.end():]])
        elif KEY.match(line):
            raise ToFix(f"{KEY.match(line)[0]} (line {n}) is no read of this change that was printed last. Give only those: {', '.join(names)}")
        elif out:
            out[-1][1] += "\n" + line
        elif line.strip():
            raise ToFix(f"Line {n} is not under any read that was printed. Begin each line with the read's own key, then its answer or the file the app saved it in. The keys: {', '.join(names)}")
    return [(k, v.strip()) for k, v in out]


def _file(given: str) -> pathlib.Path | None:
    """The file these words name; None when they are an answer themselves."""
    given = given.strip().strip("'\"")
    if "\n" in given or given[:1] in "{[" or not (given[:1] in "/~." or "/" in given and " " not in given):
        return None
    if "*" in given:
        found = sorted(glob.glob(os.path.expanduser(given)))
        if len(found) != 1:
            raise ToFix(f"what was given for it names {'no file' if not found else f'{len(found)} files'}: give the whole path the app printed")
        return pathlib.Path(found[0])
    path = pathlib.Path(given).expanduser()
    if not path.is_file():
        raise ToFix("what was given for it is not a file here: give the whole path the app printed, or the answer itself")
    return path


def where(error: ValueError) -> str:
    """Where a JSON text breaks, and nothing of what it says."""
    return f"line {error.lineno}, character {error.colno}" if isinstance(error, json.JSONDecodeError) else "its letters cannot be read"


def _same(data: bytes, was: bytes) -> bool:
    """Whether an answer is the very one that was taken: a file and the same rows typed out are one answer."""
    if data == was:
        return True
    try:
        return json.loads(data.decode("utf-8-sig")) == json.loads(was.decode("utf-8-sig"))
    except ValueError:
        return data.strip() == was.strip()


def _kinds(data: bytes) -> set:
    """The kinds of record an answer holds, as far as it says; empty when it says none."""
    try:
        body = json.loads(data.decode("utf-8-sig"))
    except ValueError:
        return set()
    body = body.get("body", body) if isinstance(body, dict) else body
    rows = body.get("records") if isinstance(body, dict) else body
    return {str(x["attributes"].get("type")) for x in rows if isinstance(x, dict) and isinstance(x.get("attributes"), dict) and x["attributes"].get("type")} - {"AggregateResult"} if isinstance(rows, list) else set()


CLOSE = 1.0  # seconds: how far a file's own clock may be behind this command's


class _Taking:
    """What was given for the reads of one change, one after the other."""

    def __init__(self, plan: pathlib.Path):
        self.plan, self.held = plan, state(plan)
        self.keys, self.files = self.held.get("keys") or [], self.held.get("files") or {}
        self.saved, self.without = dict(self.held.get("saved") or {}), set(self.held.get("without") or [])
        used = self.held.get("used") or {}  # {a file: the read it answered}
        self.used, self.refused = dict(used if isinstance(used, dict) else dict.fromkeys(used)), dict(self.held.get("refused") or {})  # refused: {a file: what was in it}
        self.every = {**(self.held.get("every") or {}), **{r["key"]: r for r in self.held.get("reads") or []}}

    def place(self, name: str) -> pathlib.Path:
        return pathlib.Path(self.files[name]) if name in self.files else self.plan.parent / ROWS / savedanswers.file_name(name)

    def accepted(self, name: str) -> bytes | None:
        """The answer that was taken, while what is there is still that very one."""
        try:
            data = self.place(name).read_bytes() if name in self.saved else None
        except OSError:
            return None
        return data if data is not None and _digest(data) == self.saved[name] else None

    def ask_again(self) -> list[str]:
        """The answers that are not there any more as they were taken: another was put in their place, or they are gone. Each is asked for again, and nothing that came before that answers it."""
        again = [n for n in self.saved if self.accepted(n) is None]
        for name in again:
            self.place(name).unlink(missing_ok=True)
            del self.saved[name]
        self.keys = [*self.keys, *(n for n in again if n not in self.files and n not in self.keys)]
        if again:
            self.held = {**self.held, "keys": self.keys, "reads": reads_of(self.plan, self.keys), "since": {**(self.held.get("since") or {}), **dict.fromkeys(again, time.time())}, "pending": True}
        return again

    def why_not(self, name: str, path: pathlib.Path, data: bytes) -> str | None:
        """Why this file is no answer to a read that was just printed. A file that was refused once is remembered, and so is what was in it."""
        whole = str(path.resolve())
        since, table = self.held.get("since") or {}, _table(self.every.get(name))
        at = max(float(since.get(x) or 0) for x in ("*", name, table))  # its record moved then, or this chat's change began
        old = name not in self.files and path.stat().st_mtime < at - (0 if whole in self.used else CLOSE)  # one that was taken before gets no leeway
        if whole in self.used and (self.used[whole] != name or old or name in self.files):
            return "it was given for an earlier read, and an answer is taken once"
        if self.plan.parent.resolve() in path.resolve().parents:
            return "it was kept here from before, and only what came back for this read answers it"
        if self.refused.get(whole) == _digest(data):
            return "it was refused before, and it is the same file"
        if old:
            self.refused[whole] = _digest(data)
            return "it is from before that record last changed, or from before this change"
        if table and (kinds := _kinds(data)) and kinds != {table}:
            return "it is the answer to another read"
        return None

    def one(self, name: str, words: str) -> str | None:
        """Take one answer; why not, when it is none."""
        path = _file(words)
        if name in self.files and words.casefold() == "none":  # that file of the canvas cannot be read: the draw goes on without it
            self.without |= {name} - set(self.saved)
            return None
        data = path.read_bytes() if path else words.encode("utf-8")
        was = self.accepted(name)
        if was is not None:
            self.used.update({str(path.resolve()): name} if path else {})  # it is this read's, and answers no other
            if _same(data, was):
                return None  # given again beside the ones that were missing
            return "it has its answer already, and that one stands: another is taken only when this command asks for the read again"
        why = self.why_not(name, path, data) if path else None
        if why:
            return f"{path.name} was not taken, because {why}"
        if not data.strip():
            return "there is nothing in it"
        if name in self.files or words[:1] in "{[" and not path:
            try:
                json.loads(data.decode("utf-8-sig")) if not str(self.files.get(name, "")).endswith(".html") else None
            except ValueError as error:
                return f"it is cut off or not as it came ({where(error)})"
        self.place(name).parent.mkdir(parents=True, exist_ok=True)
        self.place(name).write_bytes(data)
        self.saved[name] = _digest(data)
        self.used.update({str(path.resolve()): name} if path else {})
        return None

    def late(self, words: str) -> str:
        """What was given in the command that finds an answer changed: it came before the read is asked for again."""
        path = _file(words)
        if path:
            self.refused[str(path.resolve())] = _digest(path.read_bytes())
        return "the answer that was taken for it was changed or taken away since, so this read is made again, and what came before that does not answer it"

    def left(self) -> list[str]:
        return [k for k in dict.fromkeys([*self.keys, *self.files]) if k not in self.without and self.accepted(k) is None]

    def keep(self) -> None:
        keep(self.plan, {**self.held, "saved": self.saved, "without": sorted(self.without), "used": self.used, "refused": self.refused})


def take(plan: pathlib.Path, text: str) -> tuple[list[str], list[str]]:
    """Save what was given, each under the read it answers. Returns (the reads that have no answer yet, why each one that was refused was): the others stay saved."""
    now = _Taking(plan)
    if not now.keys and not now.files:
        raise ToFix("No read is waiting for an answer here: the change comes first (--edits)")
    wrong, again = [], now.ask_again()
    for name, words in pairs(text, [*dict.fromkeys([*now.keys, *now.files, *now.saved, *now.every])]):
        try:
            why = now.one(name, words) if name not in again else now.late(words)
        except ToFix as error:
            why = str(error)
        wrong += [f"- {name}: {why}."] if why else []
    now.keep()
    return now.left(), wrong


def accepted(plan: pathlib.Path, name: str) -> bytes | None:
    """The answer that was taken for this read, and only while it is still that one."""
    return _Taking(plan).accepted(name)


def spoiled(plan: pathlib.Path) -> list[str]:
    """The reads to ask for again, as their accepted answers are not there any more as they came."""
    now = _Taking(plan)
    again = now.ask_again()
    if again:
        now.keep()
    return again


def by_hand(plan: pathlib.Path, rows) -> list[str]:
    """The reads whose answers were put in this folder, or in one file of them all, past `take`: a copy of an older one looks as new as any. While reads of the change wait for
    their answers nothing else is let in, a read that is asked for only in a later round included."""
    held, given = state(plan), pathlib.Path(rows) if rows else None
    keys = [*dict.fromkeys([*(held.get("keys") or []), *(held.get("saved") or {})])]
    if not held.get("keys") or not given or not given.exists() or given.is_file() and not held.get("pending"):
        return []
    now = _Taking(plan)
    if given.is_dir():
        there = {x.stem: x.read_bytes() for x in given.iterdir() if x.is_file() and x.suffix == ".json"}
    else:
        try:
            there = {str(k): json.dumps(v).encode() for k, v in savedanswers.saved(given).items()}
        except ValueError:
            return []  # it is said where it is read
    looked_at = [k for k in there if KEY.fullmatch(k)] if held.get("pending") else [k for k in keys if k in there]
    return [k for k in looked_at if (was := now.accepted(k)) is None or not _same(there[k], was)]
