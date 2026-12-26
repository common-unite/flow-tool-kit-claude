"""What a yes writes, as one digest: the id of every question that writes is made of it (issues 779 and 784).

A question's id was made of its words. A new email's question names the email and not its text, and a form's names its sections and not each setting, so another design had the same question and the same id:
a yes to the first one wrote the second. So a yes answers one question, and the question is what would be written: any change to it is another question, with another id.

    writes(state)          everything a yes to this file's question writes, and in which org and as whom
    digest(state)          the same, short
    stamp(state, told)     puts the id on the question that is open in this file, made of the digest, its words and its turn. told: the answers this chat was given to earlier questions
    put_right(value, was)  the same words with the id that stands now, for what a step had said with the one before it
    of_canvas(plan)        the id of a canvas's own "Shall I build it?", made of the design as it was drawn
    canvas_asks(at, ids)   the draw printed those questions just now. canvas_asked(at, id): when it last did, None when that is not known

Which question the person was asked last is kept beside the chat's session, by the file that holds the answers (Asked). It imports nothing of any skill. Python 3 standard library only.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import re

SENT = ("step", "kind", "object", "method", "path", "body", "params")  # of a request: what reaches the org
CHANGED = "If you saw an earlier draft of this, it has changed: look at the "  # no script knows whether a question was sent: true on a first one too (issue 803)
LINES = {True: f"{CHANGED}preview before you answer.", False: f"{CHANGED}canvas before you answer."}  # of an email, and of anything else
OWN_MARK = re.compile(r"(Made from chat), [0-9a-f]{8}\.")  # on a permission set (chatbuild): which run wrote it down, another one each time the same design is made ready
NOT_DESIGN = ("build", "canvas_url", "ledger")  # of a plan: what the scripts note in it, which changes nothing on the form


def _short(value, most: int = 16) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:most]


def of_design(plan: dict | None) -> str:
    return _short({k: v for k, v in (plan or {}).items() if k not in NOT_DESIGN})


def writes(state: dict) -> dict:
    done, check = state.get("done") or [], state.get("namespace_check") or {}
    left = [r for r in state.get("requests") or [] if r.get("kind") != "read" and r.get("step") not in done]
    return {"org": [check.get("org_id"), state.get("org")], "user": [state.get("asked_as") or state.get("signed_in"), (state.get("from_library") or {}).get("me")],
            "requests": [{k: r[k] for k in SENT if k in r} for r in left], "covers": (state.get("whole") or {}).get("covers"),
            "design": of_design(state["as_planned"]) if state.get("as_planned") else None,
            **({"full": state["full"]} if state.get("full") else {})}  # the list with every name and value, where the question shows a short one (issue 821)


def digest(state: dict) -> str:
    return _short(OWN_MARK.sub(r"\1.", json.dumps(writes(state), sort_keys=True, default=str, ensure_ascii=False)))


def is_open(state: dict) -> bool:
    asked = state.get("question")
    return isinstance(asked, dict) and bool(asked.get("id")) and not asked.get("answered")


def question_id(of: str, asked: dict, closed: int) -> str:
    return "q" + _short([of, asked.get("turn"), closed, asked.get("text")], 6)


def stamp(state: dict, closed: int = 0) -> tuple[str, str] | None:
    """(the id it had, the one it has) of the open question, None when no question is open."""
    if not is_open(state):
        return None
    asked = state["question"]
    was, asked["of"] = asked["id"], digest(state)
    asked["id"] = question_id(asked["of"], asked, closed)
    return was, asked["id"]


def put_right(value, was: str, now: str):
    if was == now:
        return value
    if isinstance(value, dict):
        return {k: put_right(v, was, now) for k, v in value.items()}
    if isinstance(value, list):
        return [put_right(v, was, now) for v in value]
    return value.replace(was, now) if isinstance(value, str) else value


def without_line(text) -> str:
    """The question's own words, without the line that says the draft is another one."""
    return "\n".join(x for x in str(text or "").split("\n") if x not in LINES.values())


def with_line(text, email: bool) -> str:
    """The same words, with that line right above the one that asks."""
    *above, last = without_line(text).split("\n")
    return "\n".join([*above, LINES[email], last])


def of_canvas(plan: dict | None) -> str | None:
    return "c" + of_design(plan)[:6] if plan else None


ASKED_FILE = "canvas-asked.json"


def canvas_asks(folder, ids: list) -> None:
    """Kept beside the plan, by the draw that prints the question: a refusal closes what was asked before it, and never this one (issue 821)."""
    at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    (pathlib.Path(folder) / ASKED_FILE).write_text(json.dumps({x: at for x in ids if x}), encoding="utf-8")


def canvas_asked(folder, question: str | None) -> datetime.datetime | None:
    try:
        at = datetime.datetime.fromisoformat(json.loads((pathlib.Path(folder) / ASKED_FILE).read_text(encoding="utf-8"))[question])
        return at if at.tzinfo else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


class Asked:
    """Which question the person was last asked, for each kind of change in an org: its digest, the replies that came before it was, and the ones the one line was about. A redraw is no asking: their
    reply may be older than it, so the next reply that is no plain yes gets the new question whole (`same` is False), and never the one line."""

    def __init__(self, file):
        self.file = pathlib.Path(file)

    def _all(self) -> dict:
        try:
            held = json.loads(self.file.read_text(encoding="utf-8"))
            return held if isinstance(held, dict) else {}
        except (OSError, ValueError):
            return {}

    def _put(self, state: dict, row: dict | None, key: str | None = None) -> None:
        held = {k: v for k, v in self._all().items() if k != (key or self.of_what(state))}
        try:
            self.file.parent.mkdir(exist_ok=True)
            self.file.write_text(json.dumps({**held, **({key or self.of_what(state): row} if row else {})}), encoding="utf-8")
        except OSError:
            pass  # not known: the question is asked whole

    @staticmethod
    def of_what(state: dict) -> str:
        return f"{(state.get('namespace_check') or {}).get('org_id')} {state.get('change') or 'form'}"

    def drawn(self, state: dict) -> None:
        """A question is written: the first of its kind is the one they are asked."""
        if is_open(state) and not self._all().get(self.of_what(state)):
            self.put(state)

    def put(self, state: dict, *before: str) -> None:
        """This question, whole, is what they are asked now. before: the replies that came before it."""
        row = self._all().get(self.of_what(state)) or {}
        self._put(state, {"of": digest(state), "before": [*(row.get("before") or []), *before], "beside": []})

    def same(self, state: dict, words: str) -> bool:
        """Whether this file writes what they were last asked about, and this reply is to that."""
        row = self._all().get(self.of_what(state)) or {}
        return row.get("of") == digest(state) and words not in (row.get("before") or [])

    def beside(self, state: dict, *words: str) -> list[str]:
        """The replies the one line was about, for this very question: nothing of them is written by a yes to it."""
        row = self._all().get(self.of_what(state)) or {}
        if row.get("of") != digest(state):
            return []
        if words:
            row["beside"] = [*(row.get("beside") or []), *words]
            self._put(state, row)
        return list(row.get("beside") or [])

    def changed(self, state: dict, words: str) -> bool:
        """Whether the question before this one had the same words and wrote something else, which nobody can see from the question. words: this one's own, without that line. The same draft once more
        says what it said the first time."""
        key, of = f"last {self.of_what(state)}", digest(state)
        mark, row = _short(words), self._all().get(key) or {}
        said = row.get("changed", False) if row.get("of") == of and row.get("words") == mark else bool(row) and row.get("of") != of and row.get("words") == mark
        if row != (now := {"of": of, "words": mark, "changed": said}):
            self._put(state, now, key)
        return said

    def over(self, state: dict, done: bool = True) -> None:
        """It had its yes or its no. done: a yes, or a question nobody is asked: what is asked next is no draft of it."""
        self._put(state, None)
        if done:
            self._put(state, None, f"last {self.of_what(state)}")
