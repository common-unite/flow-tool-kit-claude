"""What a person calls each thing a yes writes (issue 826): when a second draft of a question has the same words and writes something else, the question names what is new. A color, a width or a help text
stands in no line of it, and one asked again in the very same words looked like the same one. Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json
import re

import chatbuild as cb
import onequestion

NAMES = {"HtmlValue": "text", "Body": "text", "Subject": "subject", "Style_Overrides": "colors and styles", "Metadata": "settings", "xmlRep": "settings"}


def _where(title: str) -> str:
    """The thing a change is in, as it stands in the middle of a line."""
    said = onequestion.named(title)
    return re.sub(r"^The (?=[a-z])", "the ", said)


def _short(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:12]


def _called(key: str) -> str:
    bare = cb.bare_key(key)
    return NAMES.get(bare) or cb.named_plainly(key)


def _of(request: dict) -> dict:
    """{what is written: its value, short}, of one record."""
    out: dict = {}
    for key, value in (request.get("body") or {}).items():
        if key.endswith("FormConfigJSON__c"):
            found, rest = {}, []
            cb.parts_of(cb.whole_form(value), found, rest)
            for (kind, *_), part in found.items():
                name = f"{cb.said_of(kind, part)} in "
                out[name] = _short([out.get(name), part])
            out["the settings of "] = _short(rest)
        else:
            out[f"the {_called(key)} of "] = _short(value)
    return out


def _left(state: dict) -> list[dict]:
    return [r for r in state.get("requests") or [] if r.get("kind") != "read" and r.get("step") not in (state.get("done") or [])]


def between(old: dict, new: dict) -> list[str]:
    """What a yes to the new file writes in another way than one to the old file: each record that is new, and of any other what changed on it."""
    was, out = {r.get("step"): r for r in _left(old)}, []
    for r in _left(new):
        where, then = _where(cb.title(r)), _of(was[r["step"]]) if r.get("step") in was else None
        out += [where] if then is None else [k + where for k, v in _of(r).items() if then.get(k) != v]
    return out


def parts(state: dict) -> dict:
    """{its name: its value, short} for everything a yes to this file's question writes from here."""
    out: dict = {}
    covers = (state.get("whole") or {}).get("covers") or {}
    for r in _left(state):
        if covers and str((r.get("body") or {}).get("type")) in ("CustomField", "PermissionSet"):
            continue  # named below, by what the whole build covers
        where = _where(cb.title(r))
        for key, value in _of(r).items():
            out[key + where] = _short([out.get(key + where), value])
    out.update({f"the new field {onequestion.named(name.split('.', 1)[-1])}": _short(value) for name, value in (covers.get("fields") or {}).items()})
    out.update({name: _short(covers.get(key)) for key, name in (("set", "the permission set"), ("people", "who gets the permission set")) if covers})
    out["who it is made as"] = _short([(state.get("from_library") or {}).get("me"), state.get("asked_as") or state.get("signed_in")])
    return out
