"""One change in the org from claude.ai chat, written as the requests file build-template's chatbuild.py gives out: the reads
first (the org's namespace before any other), then one question of its own, then the requests, each read back by its Id.

    import chatchange
    chatchange.run("chataccess", SKILL_DIR, lambda cb: cb.route_on("Access to a flow"), "giving access to a flow", args, make)

``make(read, org, cb)`` returns the change. ``read(soql, tooling=False)`` is one narrow read: its rows, or nothing yet, when the
run stops and prints every read it still needs. ``org`` says which org it is (``words`` for the question, ``namespace``, ``id``),
finds the permission set chat made for a plan (``known_set``), and reads what the question rests on (``rest``, through Tooling with
``tooling=True``), which is read again after the yes and before the change. ``named`` keeps the rows a name means (a package's apart). ``cb`` is chatbuild. A change is {"change", "question"
(``org.asked(text, shall)``), "requests", "yes_to": the words its
own yes may use, as chatbuild reads them, "next" when its answers are recorded another way than NEXT says, "also" (what else is printed
with the question) and "keep" (what else the file holds, sealed with it)} or {"nothing_to_do"}. A route the org connector standard marks ``not yet`` writes nothing: ``on(cb)`` says
whether the change's own is on, and ``make`` raises NotYet for another. ``args.reads_with``: a reader of its own, made from chatbuild's. Nothing here reaches an org. Python 3 standard library only.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

import savedanswers
import siblings

NEXT = ("ask it, as written, in its own message, and end the turn; on the yes, build-template's chatbuild.py: yes with this question's id, then next, one request at "
        "a time: the read of the org goes back with next --org, every other answer with sent; then reads and check. Nothing is called done before the check passes")


class Waiting(Exception):
    """A read is not answered yet."""


class NotYet(Exception):
    """A route that is off: said plainly, and nothing is written."""


class Org:
    def __init__(self, words: str, check: dict, reader, cb):
        self.words, self.namespace, self.id = words, check["namespace"], check["org_id"]
        self.check, self.reader, self.cb, self.rested = check, reader, cb, []

    def asked(self, text: str, shall: str, names: str = "") -> dict:
        """The whole question, with its id: what it is about, one line on names where it makes something with one, and the one thing
        to say yes to."""
        return self.cb.question("\n".join(filter(None, [text, names, shall])))

    def rest(self, soql: str, tooling: bool = False) -> list[dict]:
        """A read the question rests on: read again after the yes, before the change. Anything else there then is a stop."""
        found = self.reader.ask(soql, tooling)
        if self.reader.needs:
            raise Waiting
        self.rested.append((soql, found, tooling))
        return found

    def again(self) -> list[dict]:
        return [self.cb.read_again(f"again:{n}", self.cb.get(soql, tooling), rows, "What I asked about: read again.")
                for n, (soql, rows, tooling) in enumerate(self.rested, 1)]

    def known_set(self, plan: dict) -> dict | None:
        """The permission set chat made for this plan in this org, by the plan's own sealed record and the org's answer, or None."""
        found = self.cb.known_set(plan, self.check, self.reader)
        if self.reader.needs:
            raise Waiting
        return found


def chatbuild(skill_dir):
    """build-template's chatbuild module, from that skill of the same plugin."""
    folder = siblings.find(str(skill_dir), "build-template", subdir="scripts", markers=["chatbuild.py"])
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import chatbuild as found
    return found


def named(rows: list[dict], name: str, namespace: str | None) -> list[dict]:
    """The rows this name means: a name with a prefix is that namespace's, one without is the org's own."""
    prefix = name.rpartition("__")[0]
    return [r for r in rows if (r.get("NamespacePrefix") == prefix if prefix else r.get("NamespacePrefix") in (None, "", namespace))]


def quoted(values) -> str:
    return ", ".join("'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'" for v in values)


def create(cb, step: str, obj: str, body: dict, say: str, look: str) -> dict:
    """One create. ``look`` is the query that says whether it is there, for an answer that may have worked."""
    return {"step": step, "kind": "create", "object": obj, "method": "POST", "path": f"{cb.API}/sobjects/{obj}",
            "body": body, "waits_for": [], "say": say, "look": {"by": "name", "soql": look}}


def arguments(parser) -> None:
    parser.add_argument("--rows", help="what came back for each read, by its key: one JSON file, or a folder with a file for each")
    parser.add_argument("--connector", help="the connector's name, as the chat shows it")
    parser.add_argument("--out", required=True, help="the requests file to write, for chatbuild.py")


def print_reads(reader) -> int:
    print(json.dumps({"reads": reader.needs, "next": "run each through the connector, save what came back under its key in one JSON file, and run "
                      "this again with --rows <that file>; repeat while it prints reads"}, indent=1))
    return 0


def saved(args) -> dict:
    """What came back for each read: the file given, or what the script holds of this chat's own (`held_rows`), which has that file in it."""
    if getattr(args, "held_rows", None) is not None:
        return dict(args.held_rows)
    return savedanswers.saved(args.rows) if args.rows else {}


def write(path, value) -> None:
    out = pathlib.Path(path)
    os.makedirs(out.parent, exist_ok=True)
    out.write_text(json.dumps(value, indent=1, ensure_ascii=False), encoding="utf-8")


def run(tool: str, skill_dir, on, what: str, args, make) -> int:
    """Print the reads still needed, or write the requests file and print its question. Exits with one line when it cannot."""
    try:
        cb = chatbuild(skill_dir)
    except siblings.NotFound as missing:
        sys.exit(f"{tool}: {missing}")
    try:
        if not on(cb):
            sys.exit(f"{tool}: Not from chat yet: {what}. Nothing was written.")
        reader = (getattr(args, "reads_with", None) or cb.RowsOrg)(saved(args))
        try:
            row = cb.organization(reader)
            if row is None:
                raise Waiting
            check = cb.checked_org(row)

            def read(soql: str, tooling: bool = False) -> list[dict]:
                found = reader.ask(soql, tooling)
                if reader.needs:
                    raise Waiting
                return found

            org = Org(cb.org_words(row, args.connector), check, reader, cb)
            change = make(read, org, cb)
        except Waiting:
            return print_reads(reader)
    except NotYet as off:
        sys.exit(f"{tool}: Not from chat yet: {off}. Nothing was written.")
    except (cb.BuildError, OSError, ValueError, KeyError) as error:
        sys.exit(f"{tool}: {error}")
    if change.get("nothing_to_do"):
        print(json.dumps({k: change[k] for k in ("nothing_to_do", "hand_over", "next") if change.get(k)}, indent=1, ensure_ascii=False))
        return 0
    ask = change["question"]["text"]
    state = cb.sealed({"change": change["change"], "org": cb.org_words(row, args.connector), "namespace_check": check,
                       "requests": [*org.again(), *change["requests"]], "ids": change.get("ids") or {}, "done": [],
                       "ask": ask, "question": change["question"], "yes_to": change["yes_to"], **(change.get("keep") or {})})
    write(args.out, state)
    said = {"ask": ask, "question": state["question"]["id"], "requests": len(state["requests"]), "next": change.get("next") or NEXT}
    print(json.dumps({**(change.get("also") or {}), **said, **({"say_beside_it": change["beside"]} if change.get("beside") else {}),
                      **({"when_the_connector_asks": change["connector"]} if change.get("connector") else {})}, indent=1, ensure_ascii=False))
    return 0
