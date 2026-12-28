"""What one yes has made so far, in all its files (issue 761, the review of it).

A change with a new field has a file for each step: the fields, who may use them, the form. A stop in the third said "I wrote nothing", with the field, its permission set and that set's assignment
in the org. Each file's own changes are kept beside the plan as they are made, in the words the person knows, so every stop names all of it, the next question too, until the form is as designed.

Python 3 standard library only.
"""
from __future__ import annotations

import collections
import json
import pathlib

import onequestion  # the shared folder is on the path: chatbuild puts it there

FILE = "made-so-far.json"


def _at(plan) -> pathlib.Path | None:
    path = pathlib.Path(str(plan or ""))
    return path.parent / FILE if plan and path.is_file() else None


def _held(plan) -> list[dict]:
    at = _at(plan)
    try:
        held = json.loads(at.read_text(encoding="utf-8")) if at else []
        return [x for x in held if isinstance(x, dict) and isinstance(x.get("made"), list)] if isinstance(held, list) else []
    except (OSError, ValueError):
        return []


def _mine(state: dict) -> dict:
    return {"yes": state.get("root"), "step": state.get("change") or "form"}


def own(state: dict) -> list[str]:
    import chatbuild as cb
    return [cb.title(r) for r in state.get("requests") or [] if r.get("kind") != "read" and r["step"] in (state.get("done") or [])]


def keep(state: dict) -> None:
    """After every step of a file: what it has made. One with nothing left to make, and no step after it, is done."""
    at, made = _at(state.get("plan")), own(state)
    if state.get("as_designed"):
        if at and at.is_file():
            at.unlink()
        return
    if made and not state.get("part_of_a_whole") and "build_mode" not in state and not left(state):
        made = []
        if at and at.is_file():
            at.write_text(json.dumps([x for x in _held(state["plan"]) if x.get("yes") != state.get("root")], indent=1, ensure_ascii=False), encoding="utf-8")
    if at and made and state.get("root"):
        held = _held(state["plan"])
        now = [x for x in held if {k: x.get(k) for k in ("yes", "step")} != _mine(state)] + [{**_mine(state), "made": made, "changes": [x for x in state.get("updated") or [] if isinstance(x, str)], "plan_is": _design(state["plan"])}]
        if now != held:
            at.write_text(json.dumps(now, indent=1, ensure_ascii=False), encoding="utf-8")


def before(plan) -> list[str]:
    """What is in the org of a build or a change that never came to its end."""
    return list(dict.fromkeys(str(m) for x in _held(plan) for m in x["made"]))


def _design(plan) -> str:
    import chatbuild as cb
    return cb.bound_to(json.loads(pathlib.Path(str(plan)).read_text(encoding="utf-8")))


def changes(plan) -> list[str]:
    """What the change that was stopped does, in its question's own lines, while the design is still the one they were said of. After another edit, "it becomes required" may be what they took back:
    the look then finds nothing to write, and it is not so in the org."""
    held = _held(plan)
    now = _design(plan) if held else None
    return list(dict.fromkeys(str(x) for one in held if one.get("plan_is") == now for x in one.get("changes") or []))


def made(state: dict) -> list[str]:
    others = [str(m) for x in _held(state.get("plan")) if {k: x.get(k) for k in ("yes", "step")} != _mine(state) for m in x["made"]]
    return list(dict.fromkeys([*others, *own(state)]))


def said(state: dict, none: str = "Nothing was written") -> str:
    """The sentence every stop has: all that is there, or that nothing is."""
    there = made(state)
    return f"In the org now: {'; '.join(there)}." if there else f"{none}."


def left(state: dict, but=()) -> list[str]:
    """What is not made: the rest of this file, and what the steps after it were to make."""
    import chatbuild as cb
    return list(dict.fromkeys([*(cb.title(r) for r in state["requests"] if r["kind"] != "read" and r["step"] not in [*state["done"], *but]), *(state.get("then") or [])]))


KINDS = {"CustomField": ("the new field", "new fields"), "PermissionSet": ("the permission set", "permission sets"), "FieldPermissions": ("access to a new field", "accesses to new fields"),
         "PermissionSetAssignment": ("the permission set for 1 person", "the permission set for {} people"), "EmailTemplate": ("the email", "emails"),
         "FlowToolKit__Form_Template__c": ("the form", "forms"), "FlowToolKit__Form_Template_Page__c": ("1 page", "pages"), "FlowToolKit__Form_Template_Page_Section__c": ("1 section", "sections")}


def kinds(state: dict, made_: bool) -> str:
    """What is in the org by now, or what is not, by kind: a stop's question says the kinds, and never a line for each of forty sections (issue 441)."""
    import chatbuild as cb
    writes = [r for r in state.get("requests") or [] if r.get("kind") != "read" and not r.get("fix") and (r["step"] in (state.get("done") or [])) == made_]
    count, out = collections.Counter(), {}
    for r in writes:
        kind = r.get("object") or r.get("type")
        count[kind if kind in KINDS else cb.title(r)] += 1
    for kind, n in count.items():
        one, many = KINDS.get(kind, (kind, kind))
        out[one if n == 1 else (many if "{}" in many else "{} " + many).format(n) if kind in KINDS else kind] = None
    mine = {cb.title(r) for r in writes}
    others = [x for x in made(state) if x not in mine] if made_ else state.get("then") or []
    small = _small(others)
    return onequestion.listed([*small, *out] if made_ else [*out, *small])


def _small(titles) -> list[str]:
    return [x[:1].lower() + x[1:] if x.startswith(("The ", "Page ", "Giving ", "Access ")) else x for x in titles]


def whole(state: dict, out):
    """Every stop that asks nothing, whichever step wrote it, says all that is in the org by then and what is not: what its own words leave out is put after them. One that asks says it itself (chatbuild.asks)."""
    text = out.get("tell_them") if isinstance(out, dict) else None
    if not isinstance(text, str) or out.get("question") or text.endswith("?") or not state.get("says_who") or not state.get("root"):
        return out
    there, rest = [x for x in made(state) if x not in text], left(state)
    more = f" Made already: {'; '.join(there)}." if there else ""
    if rest and not any(x in text for x in rest) and (there or own(state)):
        more += f" Not made: {kinds(state, False)}."
    if not more:
        return out
    new = text.rstrip() + more
    for holder, key in ((state, "stuck"), (state, "look_again"), (out, "next")):
        if isinstance(holder.get(key), str):
            holder[key] = holder[key].replace(text, new)
    return {**out, "tell_them": new}


def finished(state: dict) -> None:
    """The form is as designed: nothing of it is half done any more."""
    state["as_designed"] = True
    keep(state)


def line(plan) -> str:
    """For the question asked after a stop: what is in the org of it already."""
    there = before(plan)
    return f"Made already, before I stopped: {onequestion.listed(_small(there))}. This goes on from there and makes none of it again." if there else ""


def then(old: dict, change: str | None) -> list[str]:
    """What the steps after this one make, for its file: `old`, the question whose yes all of them go by."""
    import chatbuild as cb
    covers = (old.get("whole") or {}).get("covers") or {}
    of, access = covers.get("set") or {}, []
    if covers.get("fields"):
        access = [f"{'Access in' if 'id' in of else 'The permission set'} {of.get('label') or of.get('name')}"] + ([] if "id" in of or not covers.get("people") else ["Giving it to who the question named"])
    writes = [r for r in old.get("requests") or [] if r["kind"] != "read"]
    form = ["The form itself, with its pages and sections"] if any(r["step"] == "template" and r["kind"] == "create" for r in writes) else [cb.title(r) for r in writes]
    return [*(access if change == "fields" else access[1:] if change == "access" and covers.get("people") != "the account this chat is connected with" else []), *form] if change in ("fields", "access", "assign") else []
