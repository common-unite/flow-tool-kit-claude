"""Nobody's work is written over: what a change is about to write is as it was when the question was asked, or nothing is written (issue 761, the review of it).

A change sends a section's whole form, so an administrator's edit made between the question and the yes was lost, and the reply said that all was as designed. Each record was read before the question,
with its SystemModstamp. After the yes and before the first write, in the message that asks which org this is, one read gets that stamp again for every record that will be written. One that moved, or is
not there any more, stops the whole change: nothing is written, the person hears which, and is offered another look.

It stands for the one write right after it, and for no longer than a run of the commands takes (AT_ONCE): a chat was left for an hour between the two, and the edit made meanwhile was lost. So a pause,
an answer that never came, a second write and a new yes each have it read again (due). The same holds for a definition that is sent back whole.

    due       whether it has to be read again before this change goes out
    watch     that read, as the first request of the file
    ahead     the same one, before the first write of a step of its own (a new field)
    as_asked  that step's file, held to the records as the question had them
    moved     what the answer says. A record this very file has written since is its own, and is not compared; one the package saved because of our own write is read whole first (renumbered.py)
    stop      what the person is told, and the way on

Python 3 standard library only.
"""
from __future__ import annotations

import datetime
import pathlib
import shlex

import chatbuild as cb
import madesofar
import renumbered
import onequestion

N = "FlowToolKit__"
STEP, KEY, EVERY = "unmoved", "unmoved", "every_one"
AT_ONCE = datetime.timedelta(seconds=60)  # `sent` and `next` are one run of the printed command
NOW_ONLY = "Send it now, as the very next call. After a pause, or once anything else came in between, do not send it: chatbuild.py next <this file> looks again first."
WHAT = "Checking that nobody changed what this change writes since I asked"
PAGE_OF, TOP_OF = f"{N}Form_Template_Page__", f"{N}Form_Template__"


def _short(value) -> str:
    return str(value or "")[:15]


def _get(row, *path):
    for key in path:
        row = row.get(key) if isinstance(row, dict) else None
    return row


def _by_id(obj: str, records: list) -> str:
    return f"SELECT Id, SystemModstamp FROM {obj} WHERE Id IN ({cb.quoted(sorted(records))})"


def stamps(rows: list) -> dict:
    """{a record: when it last changed}, of these rows and of what each of them is on."""
    out: dict = {}
    for row in rows:
        page = _get(row, PAGE_OF + "r")
        for record, stamp in ((row.get(TOP_OF + "c"), _get(row, TOP_OF + "r", "SystemModstamp")), (row.get("Id"), row.get("SystemModstamp")), (row.get(PAGE_OF + "c"), _get(page, "SystemModstamp")), (_get(page, TOP_OF + "c"), _get(page, TOP_OF + "r", "SystemModstamp"))):
            if record and stamp:
                out.setdefault(_short(record), str(stamp))
    return out


def pages_soql(template: str) -> str:
    """Every page of the form, one with nothing on it too, with the form's own time."""
    return f"SELECT Id, SystemModstamp, {TOP_OF}c, {TOP_OF}r.SystemModstamp FROM {cb.PAGE} WHERE {TOP_OF}c = '{template}'"


def _reads(written: dict, there: dict, template: str) -> list[tuple[str, list, list | None]]:
    """[(a read, the records it answers for, every record it has to bring)]. The form's sections and its pages, all of them: one that somebody added since, or took off, is seen as one that was changed is."""
    of = {obj: [i for i, o in written.items() if o == obj] for obj in cb.PACKAGE}
    if not template or not there:
        return [(_by_id(obj, records), records, None) for obj, records in of.items() if records]
    over = f"{PAGE_OF}r.{TOP_OF}c"
    return [(pages_soql(template), [*of[cb.PAGE], *of[cb.TEMPLATE]], [_short(r["Id"]) for r in there.get("pages") or []]),  # first: a page that is gone took its sections with it
            (f"SELECT Id, SystemModstamp, {PAGE_OF}c FROM {cb.SECTION} WHERE {over} = '{template}'", of[cb.SECTION], [_short(r["Id"]) for r in there.get("sections") or []])]


def watch(requests: list, ids: dict, rows: list, there: dict, reader) -> list[dict]:
    """there: the form's pages and sections, as the question had them. The read, before every request. rows: the records as they were read before the question; one that came without its stamp is asked for it now, before the question too (reader.needs)."""
    writes = [r for r in requests if r["kind"] == "update" and not r.get("fix") and r["step"] in ids]
    held, by_record = stamps(rows), {ids[r["step"]]: r for r in writes}
    for obj in cb.PACKAGE:
        if lacking := [i for i, r in by_record.items() if r["object"] == obj and _short(i) not in held]:
            held.update(stamps(reader.query(_by_id(obj, lacking))))
    if reader.needs or not writes and not (ids.get("template") and any(r["kind"] != "read" for r in requests)):
        return []
    return [{**cb.read(STEP if n == 1 else f"{STEP}:{n}", soql, STEP, "What this change writes is as it was when I asked."), "what": WHAT,
             KEY: {_short(i): {"stamp": held.get(_short(i), ""), "of": by_record[i]["step"], "what": cb.title(by_record[i])} for i in records}, **({EVERY: every} if every is not None else {})}
            for n, (soql, records, every) in enumerate(_reads({i: r["object"] for i, r in by_record.items()}, there, ids.get("template", "")), 1)]


def watched(state: dict) -> set:
    """The changes that write over a record somebody else may be working on."""
    return {x["of"] for r in state["requests"] for x in (r.get(KEY) or {}).values()}


def _open(state: dict) -> bool:
    """Whether a change was handed out and nobody knows yet whether it went through: that is looked for first."""
    return bool(state.get("out") or state.get("unclear") or any((state.get(k) or {}).get(x) for k in ("batch", "together") for x in ("out", "unclear", "looks", "failed")))


def _stands(state: dict, request: dict) -> bool:
    """Whether what a read of this kind (chatbuild.AGAINST) found still counts, now that the next change goes out."""
    at = (state.get("against_at") or {}).get(request["step"])
    if KEY in request:
        if all(r["step"] in state["done"] for r in state["requests"] if r["kind"] != "read") if EVERY in request else all(x["of"] in state["done"] for x in request[KEY].values()):
            return True  # all it watches is written
        return bool(at) and cb.now() - datetime.datetime.fromisoformat(at) <= AT_ONCE
    after = request.get("until") or next((r["step"] for r in state["requests"][state["requests"].index(request) + 1:] if r["kind"] != "read"), None)
    if not at or after in state["done"]:
        return True  # chatbuild.just_read keeps the age of those a file came with
    return cb.now() - datetime.datetime.fromisoformat(at) <= (AT_ONCE if {"expects_whole", "expects_xml"} & set(request) else cb.JUST_READ)


def due(state: dict, request: dict | None) -> bool:
    """Whether what this file rests on is read again before this change, which is then the next step of the file."""
    if not request or request["kind"] == "read" or _open(state):
        return False
    reads = [r for r in state["requests"] if set(cb.AGAINST) & set(r) and r["step"] in state["done"]]
    old = [r["step"] for r in reads if not _stands(state, r)]
    if not old and any(KEY in r and any(x["of"] not in state["done"] for x in r[KEY].values()) for r in reads) and not cb.org_is_read(state):
        old = [r["step"] for r in reads if KEY in r]  # the org's own read comes in between
    if old and not any(KEY in r for r in reads if r["step"] in old) and not cb.org_is_read(state):
        return False  # which org this is comes first, and then these are due; a record's own read goes out with it, in one message
    state["done"] = [s for s in state["done"] if s not in old]
    return bool(old)


def read(state: dict, step: str) -> None:
    state.setdefault("against_at", {})[step] = cb.now().isoformat()


def used(state: dict) -> None:
    """A change was handed out: what was read before it stands for no other."""
    for r in state["requests"]:
        if KEY in r:
            (state.get("against_at") or {}).pop(r["step"], None)


def ahead(old: dict) -> list[dict]:
    """The same read for a step that writes before the form does, from the file whose yes it goes by."""
    return [r for r in old.get("requests") or [] if KEY in r]


def as_asked(new: dict, old: dict) -> None:
    """The form's own step reads the form again when the new fields took long, so each record is held to what it was at the question whose yes this goes by, never to what it is by then."""
    then = {i: x["stamp"] for r in ahead(old) for i, x in r[KEY].items() if x["of"] not in old["done"]}
    for request in ahead(new):
        for record, x in request[KEY].items():
            x["stamp"] = then.get(record, x["stamp"])


def moved(state: dict, request: dict, found: list) -> list[str]:
    now, was = stamps(found), state.get("as_it_was") or {}
    moved_now = [r for r, x in request[KEY].items() if x["of"] not in state["done"] and (not x["stamp"] or now.get(r) != x["stamp"])]
    ours = [r for r in moved_now if r in now and r in renumbered.saved_again(state, was)] if was and moved_now else []
    state["moved"] = [r for r in moved_now if r not in ours]
    out = [f"{request[KEY][r]['what']} {'was changed' if r in now else 'is not there any more'}" for r in state["moved"]]
    if EVERY in request:
        kind = "page" if f" FROM {cb.PAGE} " in str(request.get("soql")) else "section"
        there = {_short(r.get("Id")) for r in found}
        added = there - set(request[EVERY]) - {_short(i) for i in state["ids"].values()}
        added -= renumbered.came_with(state, added, found) if kind == "section" else set()
        gone = set(request[EVERY]) - there - set(state["moved"])
        out += [f"{len(x)} {kind}{'s' if len(x) != 1 else ''} {'were' if len(x) != 1 else 'was'} {what}" for x, what in ((added, "added to it"), (gone, "taken off it")) if x]
        state["moved"] = [*state["moved"], *sorted(added | gone)]
    if ours and not out:
        renumbered.look(state, ours, now, was)
    return out


def stop(state: dict, what: list) -> dict:
    """No yes to that question can be carried out any more. The form is looked at again, and what the change does to it now is asked anew."""
    there = madesofar.kinds(state, True)
    line = onequestion.put(["Your form changed in your org after I asked, so I stopped before I wrote over anybody's work.", *(f"- {x}" for x in what), f"Made before that, under your yes: {there}." if there else "Nothing was written.",
                            f"Not made: {madesofar.kinds(state, False)}."], "look", "at it again, and show you what this change does to it now")["text"]
    state["stuck"] = line
    state.pop("yes", None)
    plan = pathlib.Path(str(state.get("plan") or "plan.json"))
    again = f"python3 {shlex.quote(str(pathlib.Path(__file__).resolve().with_name('changeform.py')))} {shlex.quote(str(plan))} --again"
    state["look_again"] = f"Nothing is sent. Say this line, whole, and end the turn: {line}\nOn their yes to another look: {again}, which reads the form as it is now and prints its new question"
    return {"tell_them": line, "next": state["look_again"]}

