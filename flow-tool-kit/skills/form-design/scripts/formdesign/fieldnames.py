"""Every question's field is one the org has, settled before the canvas (issue 729).

A package field written without its prefix ("Photo_Video_Consent__c") was drawn as it stood and refused only after the
person's yes. Here a name the package has gets its prefix, unless the org has a field of its own by that name, and a name
neither has is refused with what to write. `fields` is the library's fields.json; with none, only the package's names are known.
Python 3 standard library only.
"""
from __future__ import annotations

import functools
import pathlib

import fieldmeaning
import savedlibrary

from . import conditions, controller, fieldfit

N = "FlowToolKit__"
OWN = "submission: the org's own field, the spec's pick"


@functools.lru_cache(maxsize=1)
def package() -> dict:
    """{a package field's name in lower case, without its prefix: the name with it}."""
    return {str(r["name"]).removeprefix(N).lower(): N + str(r["name"]).removeprefix(N) for r in fieldfit.packaged_rows()}


def known(fields: dict | None, obj: str | None = None) -> dict | None:
    """{lower-case name: name} of the object's fields in the library; None when the library never read that object."""
    objects = {fieldmeaning.object_key(o): d.get("fields") for o, d in ((fields or {}).get("objects") or {}).items()}
    found = objects.get(fieldmeaning.object_key(obj))
    return {n.lower(): n for n in found} if isinstance(found, dict) and found else None


def settled(name: str, fields: dict | None, obj: str | None = None) -> tuple[str, str, bool]:
    """(the field's full name, "" or why no such field is there, whether anything could say so)."""
    here = known(fields, obj)
    if here and name.lower() in here:
        return here[name.lower()], "", True
    if fieldmeaning.object_key(obj) == fieldmeaning.object_key(None):
        full = package().get(name.removeprefix(N).lower())
        if full:
            return full, "", True
        if name.startswith(N) and package():
            return name, f"the package has no field {name}", True
    elif "__" not in name and not str(obj).endswith("__c"):
        return name, "", False  # a standard field of a standard object: the library lists what it asked for, never all of them (issue 743)
    return (name, f"the org has no field {name}", True) if here else (name, "", False)


def _named(plan: dict):
    """Each question of the main record, a row's columns too, on a field it names as one that is there: not new, and not
    a reused component's. What its placement says of the org is not asked: an edit changes the name and leaves those words."""
    if (plan.get("build") or {}).get("template_id"):
        return  # a form in the org: its fields are the org's, a new one no library lists yet
    components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}
    for section, f in ((s, x) for _, s, q in conditions.iter_fields(plan) for x in [q, *((q.get("repeater") or {}).get("columns") or [])] if isinstance(x, dict)):
        on = f.get("object") or (components.get(section.get("component")) or {}).get("object") or section.get("object")  # where the build looks (newfields.new_fields)
        name, where = str(f.get("field") or ""), str(f.get("placement") or "")
        if (name.endswith("__c") and not f.get("new_field") and f.get("status") != "gap"
                and fieldmeaning.object_key(on) == fieldmeaning.object_key(None) and "component's own" not in where):
            yield f


def _loose(plan: dict) -> list:
    """Those written without a prefix."""
    return [f for f in _named(plan) if not str(f["field"]).startswith((N, "*__"))]


def apply(plan: dict, base: pathlib.Path) -> list[str]:
    """Each package field an edit wrote without its prefix, given it, with every rule that reads it. What changed, one line each."""
    out, fields = [], None
    for f in _loose(plan):
        fields = _library(plan, base) if fields is None else fields
        full, wrong, _ = settled(f["field"], fields)
        if full == f["field"] or wrong:
            continue
        old, f["field"] = f["field"], full
        controller.follow(plan, f, old)
        out.append(f"{f.get('label')!r}: {old} is the package's {full}")
    return out


def problems(plan: dict, base: pathlib.Path) -> list[str]:
    """What no draw goes on with: a question on a field the org does not have, and a question with no words."""
    out, fields = [], None
    decided = {g.get("field") for g in plan.get("gaps") or [] if isinstance(g, dict)}  # a lookup to create in Setup is on the decide board
    for f in _named(plan):
        if f["field"] in decided:
            continue
        fields = _library(plan, base) if fields is None else fields
        _, wrong, _ = settled(f["field"].replace("*__", N), fields)
        if wrong:
            out.append(f"{f.get('label')!r}: {wrong}: name one it has, or make it new (new_field true)")
    for page, section, f in conditions.iter_fields(plan):
        if f.get("source_id") and f.get("control") not in (None, "Address") and not str(f.get("label") or "").strip():
            out.append(f"field[{f['source_id']}] has no label: the question's words are always there (label_hidden true hides them)")
    return out


def unchecked(plan: dict, base: pathlib.Path) -> list[str]:
    """The reply's line on fields nothing here could check: a name the package does not have, with no library loaded. Nothing once the
    org itself was asked, or could not be: the reply's lines about the org say which fields are there (orgdesign.said, issue 734)."""
    if (plan.get("intake") or {}).get("org_read"):
        return []
    fields = _library(plan, base)
    names = [f["field"] for f in _loose(plan) if not settled(f["field"], fields)[2]]
    if not names:
        return []
    one = len(set(names)) == 1
    return [f"I could not check that your org has the field{'' if one else 's'} {', '.join(dict.fromkeys(names))}, because no component library is loaded. "
            f"The build reads your org first and tells you if {'it is' if one else 'any is'} missing."]


def _library(plan: dict, base: pathlib.Path) -> dict:
    """The field list of the library this plan was matched against, never another org's beside it, with what the org itself answered over it."""
    if not ((plan.get("intake") or {}).get("library") or {}).get("folder"):
        return {}
    return answered((savedlibrary.read(savedlibrary.places(pathlib.Path(base) / "plan.json", plan)[0]) or {}).get("fields") or {}, plan, base)


def answered(fields: dict, plan: dict, base: pathlib.Path) -> dict:
    """The saved list with the org's own answers over it, which are newer (issue 748: Grade__c was in the answers, the saved list was older than the field, and the draw
    said the org has none). An object the list does not have stays out of it: the answers hold the fields this form asks for, never all of an object's."""
    from . import orgread
    read, facts = (plan.get("intake") or {}).get("org_read") or {}, orgread.builder("orgfacts")
    held = facts.as_read(base) if facts and read.get("org_id") and not read.get("other") else None
    if not held or str(held.organization().get("Id"))[:15] != str(read["org_id"])[:15]:
        return fields
    there = held.every_field()
    out = {**fields, "objects": dict(fields.get("objects") or {})}
    for name, listed in out["objects"].items():
        for obj, new in there.items():
            if fieldmeaning.object_key(obj) == fieldmeaning.object_key(name) and isinstance(listed.get("fields"), dict) and listed["fields"]:
                out["objects"][name] = {**listed, "fields": {**listed["fields"], **{n: {**(listed["fields"].get(n) or {"label": n.removesuffix("__c").replace("_", " ")}), **f} for n, f in new.items()}}}
    return out
