"""What a yes writes, as one digest: the id of every question that writes is made of it (issues 779 and 784).

A question's id was made of its words. A new email's question names the email and not its text, and a form's names its sections and not each setting, so another design had the same question and the same id:
a yes to the first one wrote the second. So a yes answers one question, and the question is what would be written: any change to it is another question, with another id.

    writes(state)          everything a yes to this file's question writes, and in which org and as whom
    digest(state)          the same, short
    stamp(state, told)     puts the id on the question that is open in this file, made of the digest, its words and its turn. told: the answers this chat was given to earlier questions
    put_right(value, was)  the same words with the id that stands now, for what a step had said with the one before it
    Asked                  beside the chat's session: what else they said to the question that is open, and what the draft before it wrote

It imports nothing of any skill. Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re

SENT = ("step", "kind", "object", "method", "path", "body", "params")  # of a request: what reaches the org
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
            "design": of_design(state["as_planned"]) if state.get("as_planned") else None}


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


NAMED = re.compile(r'(the \w+) ("[^"]*")( in .*)')


def _renamed(names: list, was: dict, now: dict) -> list:
    """The same, with a thing that has another name now said once: its old name is gone and its new one came, in one place."""
    out = list(names)
    ends = {n: m for n in names if (n in was) != (n in now) and (m := NAMED.fullmatch(n))}
    for old, a in ends.items():
        same = [n for n, b in ends.items() if (a[1], a[3]) == (b[1], b[3])]
        if old in was and len(same) == 2 and (new := next((n for n in same if n in now), None)):
            out[out.index(new)] = f"{a[1]} {a[2]} is now {ends[new][2]}"
            out.remove(old)
    return out


class Asked:
    """For each kind of change in an org: the replies after which the question that is open was asked again, and what the last draft in the same words wrote."""

    def __init__(self, file):
        self.file = pathlib.Path(file)

    def _all(self) -> dict:
        try:
            held = json.loads(self.file.read_text(encoding="utf-8"))
            return held if isinstance(held, dict) else {}
        except (OSError, ValueError):
            return {}

    def _put(self, key: str, row: dict | None) -> None:
        held = {k: v for k, v in self._all().items() if k != key}
        try:
            self.file.parent.mkdir(exist_ok=True)
            self.file.write_text(json.dumps({**held, **({key: row} if row else {})}), encoding="utf-8")
        except OSError:
            pass  # not known

    @staticmethod
    def of_what(state: dict) -> str:
        return f"{(state.get('namespace_check') or {}).get('org_id')} {state.get('change') or 'form'}"

    def beside(self, state: dict, *words: str) -> list[str]:
        """The replies this very question was asked again after: nothing of them is written by a yes to it. The first reply after a redraw may be the one it was drawn for, so it is none of them."""
        key, of = self.of_what(state), digest(state)
        row = self._all().get(key) or {}
        if words and row.get("of") not in (None, of):
            self._put(key, {"of": of, "beside": [], "before": [*(row.get("before") or []), *(row.get("beside") or []), *words]})
            return []
        said = row.get("beside") or [] if row.get("of") == of else []
        if words:
            said = [*said, *(x for x in words if x not in (row.get("before") or []))]
            self._put(key, {**row, "of": of, "beside": said})
        return said

    def changed(self, state: dict, words: str, parts: dict) -> str:
        """The line above this question when the draft before it had the same words and wrote something else, which nobody could see: it names what. "" for every other one, and the same draft once more
        says what it said the first time. words: this one's own. parts: {what a person calls each thing it writes: its value, short}."""
        key, of = f"last {self.of_what(state)} {_short(words)}", digest(state)  # by its words: a step's file is sealed before its question is whole too
        if self.of_what(state) not in self._all():
            self._put(self.of_what(state), {"of": of})  # the first of its kind is the one they are asked
        row = self._all().get(key) or {}
        if row.get("of") == of:
            return str(row.get("says") or "")
        says = ""
        if row:
            then = row.get("parts") or {}
            names = _renamed([k for k in {**parts, **then} if parts.get(k) != then.get(k)], then, parts)  # none: the design has another note, and what is written is the same
            names = [*names[:5], f"{len(names) - 5} more"] if len(names) > 6 else names
            says = f"Changed since I first wrote this: {', '.join(names)}.\n" if names else ""  # true of a draft they saw, and of one that was put right before anybody did (issue 830)
        self._put(key, {"of": of, "parts": parts, "says": says})
        return says

    def over(self, state: dict, done: bool = True) -> None:
        """It had its yes or its no. done: a yes, or a question nobody is asked: what is asked next is no draft of it."""
        what = self.of_what(state)
        for key in [k for k in self._all() if k == what or done and k.startswith(f"last {what} ")]:
            self._put(key, None)
