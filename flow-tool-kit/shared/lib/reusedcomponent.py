"""A component a form reuses, as the partner reads it and as the form really shows it (issue 674).

A reused component goes on the form whole: its own fields, labels and required flags, whatever the section was drawn with.
form-design's match keeps what it holds (library_match.holds); `take` writes that on the plan's section once the reuse is
chosen, so the canvas, the build question and the read-back all speak of the same questions. `differences` compares the
section with what the org itself says of the component.

One copy, used by form-design (the match, the canvas) and build-template (the answer, the read-back). Python 3 standard
library only.
"""
from __future__ import annotations

import copy
import re

N = "FlowToolKit__"
# A name Form Builder made (Form_ab12cd_ef34gh, Acco_bil2g79ff_bil2g7ba13h06o3l01GXNeAAO): it says nothing to a person
MACHINE_NAME = re.compile(r"^(?:FlowToolKit__)?(?:Form_(?=\w*\d)[a-z0-9]{6,}_\w{6,}|[A-Z][a-z]{1,3}_[a-z0-9]{8,}_\w{12,})$")


def bare(name) -> str:
    return str(name or "").replace("*__", N).removeprefix(N)


def label(row: dict) -> str:
    """Its own label, else its name in words; never a name only a machine reads."""
    if row.get("label"):
        return str(row["label"])
    name = str(row.get("name") or "")
    return "form component" if not name or MACHINE_NAME.match(name) else re.sub(r"__c$", "", bare(name)).replace("_", " ")


def called(row: dict, asked: bool = False) -> str:
    """The component and whose it is: the org's own, or one the package ships. `asked`: the words of the reuse question, which the
    person says back in the yes, so where it comes from is a sentence of its own there."""
    if not row.get("packaged"):
        return f"your {label(row)}"
    return f"the {label(row)} component" + ("" if asked else " (comes with Flow Tool Kit)")


def named(names) -> str:
    names = [str(n) for n in names]
    return f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else "".join(names)


def adds_words(adds) -> str:
    """The questions a reuse adds, each with whether people have to answer it when that is known; "" for none."""
    said = {True: " (required)", False: " (optional)"}
    return named(f"{a.get('label') or bare(a.get('field'))}{said.get(a.get('required'), '')}" for a in adds or [])


def _follow(plan: dict, entry: dict, old: str, new: str) -> None:
    """Every rule, payment line and link parameter that reads this question reads its new field."""
    sid, field = entry.get("source_id"), bare(old)
    alone = not any(bare(f.get("field")) == field for p in plan.get("pages") or [] for s in p.get("sections") or []
                    for f in s.get("fields") or [] if f is not entry)

    def walk(node):
        if isinstance(node, dict):
            if "control" not in node and bare(node.get("field")) == field and (node["source_id"] == sid if node.get("source_id") else alone):
                node["field"] = new
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    for part in ("pages", "payment", "url_parameters"):
        walk(plan.get(part))


def take(plan: dict, component: dict, section: dict, holds: dict) -> None:
    """The section's questions become the component's own: its fields, labels and required flags, in place. A whole name the
    component asks as First and Last becomes those two. What it asks besides goes in component["adds"], named and never drawn as
    a question of the design. The form's help text goes: the component shows its own."""
    fields = section.get("fields") or []
    for question in (holds or {}).get("questions") or []:
        sid = question.get("source_id")
        at = next((i for i, f in enumerate(fields) if (f.get("source_id") == sid if sid else bare(f.get("field")) == bare(question.get("field")))), None)
        if at is None or not question.get("to"):
            continue
        entry = fields[at]
        for n, own in enumerate(question["to"]):
            if n:
                entry = copy.deepcopy(fields[at])
                entry.pop("source_id", None)
                fields.insert(at + n, entry)
            old = entry.get("field")
            for key in ("new_field", "meaning_check", "help"):
                entry.pop(key, None)
            if not n and old and bare(old) != bare(own["field"]):
                _follow(plan, entry, old, own["field"])
            entry.update(field=own["field"], label=own["label"], placement="the reused component's own question")
            if "required" in own:
                entry["required"] = own["required"]
    adds = [{k: a[k] for k in ("field", "label", "required") if k in a} for a in (holds or {}).get("adds") or []]
    component.pop("adds", None)
    if adds:
        component["adds"] = adds


def differences(section: dict, component: dict, real: list) -> list[str]:
    """What the org's component has and the plan's section does not say, one line each; [] when they agree. `real`: its
    questions as the org gives them, {"field", "label" (None when it uses the field's own), "required"}."""
    mapped = {bare(k).lower(): bare(v).lower() for k, v in ((component.get("catalog_match") or {}).get("submission_map") or {}).items()}
    planned = {mapped.get(key, key): f for f in [*(section.get("fields") or []), *(component.get("adds") or [])]
               if (key := bare(f.get("field")).lower()) not in ("", "id")}  # a mapped component's own fields are its object's
    theirs = {bare(f["field"]).lower(): f for f in real if bare(f.get("field")).lower() not in ("", "id")}
    out = []
    for key, f in theirs.items():
        said = f.get("label") or bare(f["field"]).removesuffix("__c").replace("_", " ")
        if key not in planned:
            out.append(f"it also asks {said}{' (required)' if f.get('required') else ''}")
            continue
        plan_label = str(planned[key].get("label") or "")
        if f.get("label") and "{{" not in f["label"] and " ".join(f["label"].split()).casefold() != " ".join(plan_label.split()).casefold():
            out.append(f"“{plan_label}” reads “{f['label']}” there")
        if "required" in planned[key] and bool(planned[key]["required"]) != bool(f.get("required")):
            out.append(f"{plan_label or said} is {'required' if f.get('required') else 'optional'} there, and {'required' if planned[key]['required'] else 'optional'} in the design")
    out += [f"it does not ask {planned[k].get('label') or k}" for k in planned if k not in theirs]
    return out
