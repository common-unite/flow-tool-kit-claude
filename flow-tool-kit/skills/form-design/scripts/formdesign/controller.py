"""Which question a rule looks at: the one answer for whatever renames a rule's field, rewrites its value or says what it reads (issue 741).

A condition names its question by the source id. One without an id names it by its field, on the object its rule is written for ("Phone" on the
Contact is not the submission's "Phone"), and a packaged field is another field than a new one of the same name. The rename followed both and the
values only the first, so a rule went to the new field with a value that field never holds, and its question never showed. Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import fieldmeaning as fm  # noqa: E402

PARTS = ("pages", "payment", "url_parameters")  # where a plan reads a question


def _packaged(name: str) -> bool:
    return name.replace("*__", fm.N).startswith(fm.N)


def same_field(a, b) -> bool:
    a, b = str(a or ""), str(b or "")
    return fm.bare(a) == fm.bare(b) and _packaged(a) == _packaged(b)


def split(name, on="") -> tuple[str, str]:
    """(the object, the field) of a name as a rule writes it: "Contact.Phone", or "Phone" on the rule's own object."""
    obj, dot, field = str(name or "").rpartition(".")
    return (obj, field) if dot else (on or "", field)


def keys(obj) -> frozenset:
    """An object's name, or several as `objects` gives them, as they are compared."""
    return obj if isinstance(obj, frozenset) else frozenset({fm.object_key(obj)})


def _placed(plan: dict):
    """(field, the object it saves on) of every question and repeater column."""
    of = {c.get("key"): c.get("object") for c in plan.get("components") or [] if isinstance(c, dict)}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for field in section.get("fields") or []:
                for f in (field, *((field.get("repeater") or {}).get("columns") or [])):
                    yield f, f.get("object") or of.get(section.get("component")) or section.get("object")


def objects(plan: dict, field: dict, name=None) -> frozenset:
    """The objects a rule may name for this question: its own. One that gets its object from its section's component is also what a rule with no object
    of its own means, when no question of the submission has that field."""
    mine = next((obj for f, obj in _placed(plan) if f is field), field.get("object"))
    if field.get("object") or fm.object_key(mine) == fm.object_key(None):
        return keys(mine)
    name = name or field.get("field")
    taken = any(f is not field and fm.object_key(obj) == fm.object_key(None) and same_field(f.get("field"), name) for f, obj in _placed(plan))
    return keys(mine) if taken else keys(mine) | keys(None)


def is_read(condition: dict, sid, names, objs: frozenset, on="") -> bool:
    """Whether a condition, amount or link parameter reads the question of this source id, saved in one of `names` on one of `objs`."""
    if condition.get("source_id"):
        return bool(sid) and str(condition["source_id"]) == str(sid)
    obj, name = split(condition.get("field"), on)
    return bool(name) and fm.object_key(obj) in objs and any(same_field(name, n) for n in names)


def reading(node, sid, names, objs: frozenset, on=""):
    """Every condition, amount and link parameter under `node` that reads this one question. A question is never one itself."""
    if isinstance(node, list):
        for v in node:
            yield from reading(v, sid, names, objs, on)
    elif isinstance(node, dict):
        on = "" if "control" in node else node.get("object") or on  # a question's object is not that of the rule on it
        if "control" not in node and is_read(node, sid, names, objs, on):
            yield node
        for v in node.values():
            yield from reading(v, sid, names, objs, on)


def where(plan: dict, condition: dict) -> str:
    """The question, section or page a condition stands on, as a person knows it; "the payment" for that rule."""
    def look(node, at):
        if node is condition:
            return at
        if isinstance(node, dict):
            name = node.get("label") if "control" in node else node.get("Header_Title__c") or node.get("Page_Label__c") or node.get("Title__c") or node.get("title")
            at = str(name).rstrip(" :*") if name and "conditions" not in node else at
        return next((x for v in (node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()) if (x := look(v, at))), "")
    return look(plan.get("payment"), "the payment") or look(plan.get("pages"), "the form")


def question(plan: dict, condition: dict, on="") -> dict | None:
    """The question a condition reads, or None: a calculated field is no question of the form."""
    return next((f for f, _ in _placed(plan) if is_read(condition, f.get("source_id"), [f.get("field")], objects(plan, f), on)), None)


def reads(rule: dict | None, fields: list) -> bool:
    """Whether a rule reads one of these questions, whichever record they save on. A question the plan added has no source id: its field says it."""
    held = [c for c in (rule or {}).get("conditions") or [] if isinstance(c, dict)]
    return any(is_read(c if f.get("source_id") else {"field": c.get("field")}, f.get("source_id"), [f.get("field")], keys(split(c.get("field"))[0]))
               for c in held for f in fields)


def follow(plan: dict, field: dict, old: str) -> None:
    """A question took another field: every rule, amount and link parameter that read it on the old one reads it on this one."""
    objs = objects(plan, field, old)
    for part in PARTS:
        rename(plan.get(part), old, field["field"], field.get("source_id"), objs)


def rename(node, old: str, new: str, sid=None, obj=None) -> None:
    """What reads this one question goes with it to its field: the question itself is the caller's to change (issue 717, second review; issue 729)."""
    for c in list(reading(node, sid, [old], keys(obj))):
        if isinstance(c.get("field"), str):
            prefix, dot, _ = c["field"].rpartition(".")
            c["field"] = prefix + dot + new
