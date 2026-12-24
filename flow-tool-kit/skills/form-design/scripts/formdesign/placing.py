"""A respondent's questions on the record they are about, and one section saving to one record (planrules.placement_problems).

spec_plan.py runs it on the plan it expands, and draw_plan.py on every design draw, right after the field ladder: what the
checks would refuse with one right answer is put right first (issue 741). Python 3 standard library only.
"""
from __future__ import annotations

import copy
import re

from . import planrules
import addressparts  # noqa: E402  the shared lib, on the path through planrules
import otherparty  # noqa: E402


def _starter():
    import starter_plan  # noqa: E402  it imports this package, so only when a row is widened again
    return starter_plan


def place_on_objects(plan: dict) -> None:
    """The mapping preference (planrules.placement_problems): a respondent's question about a known object (intake.objects)
    is asked on that object, with Form Template Mapping to the packaged Form Submission field it stands for, as a chat-written
    plan does. A second person's block (an emergency contact, a reference) and a Repeater or Table row stay as they are.
    One section saves to one object, so the questions that stay on Form Submission move to a box of their own right under it
    here, before the first canvas, never at the build (issue 652: the split came after the yes and needed a second one)."""
    if (plan.get("build") or {}).get("template_id"):
        return
    components = {c.get("key"): c for c in plan.get("components") or []}
    others = otherparty.of_plan(plan)
    for page in plan["pages"]:
        for section in (todo := list(page["sections"])):
            if section.get("Component_Type__c") in ("Repeater", "Table"):
                continue
            for obj in planrules.eligible_objects(plan):
                own = planrules.OWN_FIELDS[obj]
                hits = [f for f in section.get("fields") or [] if str(f.get("field") or "").removeprefix("FlowToolKit__") in own]
                if planrules.other_person(section, hits, others):
                    continue
                comp = components.get(section.get("component"))
                if not hits or comp is None or comp.get("object") not in (None, "", obj, "FlowToolKit__Form_Submission__c", "Form_Submission__c"):
                    continue
                rest = onto(plan, page, section, comp, obj, hits)
                if rest:
                    components[rest["component"]] = plan["components"][-1]
                    todo.append(rest)  # it may hold another object's questions (an organization's name beside the person's)
                    break


def onto(plan: dict, page: dict, section: dict, comp: dict, obj: str, asked: list) -> dict | None:
    """One section's questions `asked`, moved to `obj` with their Form Template Mapping; the box the rest of it moved to, or None."""
    mapping = comp.setdefault("form_template_mapping", {"apply_to": "all records", "fields": {}})
    mapping.setdefault("fields", {})
    comp["object"] = obj
    for f in asked:
        packaged = str(f["field"])
        target = planrules.OWN_FIELDS[obj][packaged.removeprefix("FlowToolKit__")]
        mapping["fields"][target] = packaged if packaged.startswith("FlowToolKit__") else "FlowToolKit__" + packaged
        f["object"], f["field"] = obj, target
        f["placement"] = f"mapped: {obj} field, mapped to the packaged field it stands for"
    return split_off(plan, page, section, comp, obj)


def split_off(plan: dict, page: dict, section: dict, comp: dict, obj: str) -> dict | None:
    """The questions of a section now on `obj` that save somewhere else, moved to a box of their own right under it with the
    same frame and rule and no second title; None when there are none, or when a show rule ties the two together (that one
    is refused by planrules.mixed_object_problems, before the canvas)."""
    if comp.get("decision") == "reuse" or section.get("component_type") in ("Repeater", "Table") or section.get("inner_type"):
        return None
    ours = lambda f: str(f.get("object") or "Form_Submission__c") == obj
    address = any(ours(f) and addressparts.plan_variant(f) for f in section["fields"])  # its own row is always on the Id
    there = lambda f: ours(f) or not f.get("field") or address and addressparts.plan_variant(f)
    rest = [f for f in section["fields"] if not there(f)]
    stays = [f for f in section["fields"] if there(f)]
    if not rest or not stays:
        return None
    asked = lambda fields: {f.get("source_id") for f in fields} - {None}
    reads = lambda fields: {c.get("source_id") for f in fields for c in (f.get("condition") or {}).get("conditions") or []}
    if reads(rest) & asked(stays) or reads(stays) & asked(rest):
        return None
    keys, key, n = {c.get("key") for c in plan["components"]}, f"{comp['key']}b", 2
    while key in keys:
        key, n = f"{comp['key']}b{n}", n + 1
    title = str(section.get("Header_Title__c") or section.get("Title__c") or "this section")
    title = re.sub(r", continued(?: \d+)?$", "", title) if section.get("continues") else title  # a third box is not "continued, continued"
    names, name, k = {s.get("Title__c") for s in page["sections"]}, f"{title}, continued", 2
    while name in names:
        name, k = f"{title}, continued {k}", k + 1
    box = {"Title__c": name, "component": key, "Show_Header__c": False, "continues": comp["key"], "fields": rest,
           **{k: copy.deepcopy(section[k]) for k in ("Section_Frame__c", "Top_Margin__c", "Bottom_Margin__c", "condition") if section.get(k) is not None}}
    if box.get("Section_Frame__c") in (None, "clean"):
        box["outside_frame"] = "it saves to another record than the section above it"
    if section.get("rich_text") and planrules.asks_consent(box) and not planrules.asks_consent({"fields": stays}):
        box["rich_text"] = section.pop("rich_text")  # the words a person agrees to stay with their box or signature
    if planrules.is_original(plan):
        respread(stays, rest)
    section["fields"] = stays
    page["sections"].insert(next(i for i, s in enumerate(page["sections"]) if s is section) + 1, box)
    plan["components"].append({**{k: copy.deepcopy(v) for k, v in comp.items() if k not in ("form_template_mapping", "key")}, "key": key,
                               "object": "Form_Submission__c"})
    names = [str(f.get("label") or f.get("field")) for f in rest]
    said = f"{', '.join(names[:-1])} and {names[-1]} sit in their" if len(names) > 1 else f"{names[0]} sits in its"
    plan.setdefault("changes_from_source", []).append(
        {"change": f"{said} own box right under {title}", "kind": "web",
         "why": f"{title} saves to the {obj}, and {'these answers stay' if len(names) > 1 else 'this answer stays'} on the Form Submission: "
                "one section saves to one record"})
    return box


def respread(*boxes) -> None:
    """A source line whose questions now sit in two boxes fills its row in each (issue 668: First and Last Name kept the thirds they
    had beside Preferred Name, so the draw stopped on both boxes). Only such a line: every other keeps its widths."""
    lines = [{f.get("source_row") for f in fields} - {None} for fields in boxes]
    for row in set.intersection(*lines):
        for fields in boxes:
            run = [f for f in fields if f.get("source_row") == row and f.get("widths")]
            for f in run:
                f["widths"] = list(_starter().WIDTHS.get(f.get("control"), [12, 12, 12]))
            _starter().fit_rows({"fields": run})


SETTLED = ("reuse", "update", "extend", "shared-new", "flow-section", "custom-lwc")


def repair(plan: dict) -> list[str]:
    """What the placement checks would refuse with one right answer, put right on the draw (issue 741): the respondent's questions on
    the Contact or Account they are about, and a section whose every question saves to one other object saves there. A repair touches
    the one section its refusal names, and is kept only when it settles that refusal and leaves every other section and component as
    it was: a person's own choice, a built form, a component of the org and another person's answers stay. One line for each section,
    with each question it moved."""
    if (plan.get("build") or {}).get("template_id") or planrules.kept(plan, "submission_placement"):
        return []
    said, tried = [], set()
    while True:
        # Read again after each repair: a section split in two moves the ones under it
        named = [("moved", section, obj) for _, section, obj, _ in planrules.record_questions(plan)[0]]
        named += [("whole", section, None) for _, section, _, _, _, whole in planrules.other_objects(plan) if whole]
        todo = next(((kind, section, obj) for kind, section, obj in named if (kind, section.get("component"), obj) not in tried), None)
        if todo is None:
            return said
        tried.add((todo[0], todo[1].get("component"), todo[2]))
        trial = _one(plan, *todo)
        if trial is not None:
            line = _line(plan, trial, todo[1].get("component"))
            plan.clear()
            plan.update(trial)
            said.append(line)


def _one(plan: dict, kind: str, section: dict, obj: str | None) -> dict | None:
    """A copy of the plan with this one refusal put right, or None when it has no answer here or something else would change."""
    key = section.get("component")
    if not key or sum(s.get("component") == key for p in plan["pages"] for s in p["sections"]) != 1:
        return None  # two sections on one component: its object is not this section's alone
    trial = copy.deepcopy(plan)
    page, mine = next((p, s) for p in trial["pages"] for s in p["sections"] if s.get("component") == key)
    comp = next((c for c in trial.get("components") or [] if c.get("key") == key), None)
    if comp is None or comp.get("decision") in SETTLED:
        return None
    if kind == "whole":
        comp["object"] = next(f["object"] for f in mine["fields"] if f.get("object"))
    else:
        if comp.get("object") not in (None, "", obj, "FlowToolKit__Form_Submission__c", "Form_Submission__c"):
            return None
        onto(trial, page, mine, comp, obj, next(asked for _, s, o, asked in planrules.record_questions(trial)[0] if s is mine and o == obj))
    refused = lambda p: planrules.placement_problems(p)[0] + planrules.mixed_object_problems(p)[0]  # noqa: E731
    return trial if len(refused(trial)) < len(refused(plan)) and beside(plan, plan, key) == beside(trial, plan, key) else None


def beside(plan: dict, before: dict, key: str) -> dict:
    """The plan without one section, its component, the boxes `before` did not have and what is said of the split: all its repair leaves alone."""
    own = {key} | {c.get("key") for c in plan.get("components") or []} - {c.get("key") for c in before.get("components") or []}
    return {**plan, "changes_from_source": (plan.get("changes_from_source") or [])[:len(before.get("changes_from_source") or [])],
            "pages": [{**p, "sections": [s for s in p["sections"] if s.get("component") not in own]} for p in plan["pages"]],
            "components": [c for c in plan.get("components") or [] if c.get("key") not in own]}


def _line(before: dict, after: dict, key: str) -> str:
    """What one repair changed, each question by its name and where it saves now."""
    places = lambda plan: {str(f.get("source_id") or f.get("label")): (s, f) for p in plan["pages"] for s in p["sections"]  # noqa: E731
                           if key in (s.get("component"), s.get("continues")) for f in s.get("fields") or []}
    was, now = places(before), places(after)
    title = next(str(s.get("Header_Title__c") or s.get("Title__c") or "a section") for p in before["pages"] for s in p["sections"] if s.get("component") == key)
    objects = [next((c.get("object") or "Form_Submission__c" for c in plan["components"] if c.get("key") == key), "") for plan in (before, after)]
    moved = [f"{f.get('label')!r} to {f['object']}.{f['field']}" for i, (_, f) in now.items() if (f.get("object"), f.get("field")) != tuple(was[i][1].get(k) for k in ("object", "field"))]
    apart = [repr(f.get("label")) for i, (s, f) in now.items() if s.get("component") != key and was[i][0].get("component") == key]
    said = [f"{title!r} saves to {objects[1]} (it was {objects[0]})"] if objects[0] != objects[1] else []
    said += [f"moved with its Form Template Mapping: {', '.join(moved)}"] if moved else []
    said += [f"in a box of their own right under it, where they saved before: {', '.join(apart)}"] if apart else []
    return (f"{title!r}: " if objects[0] == objects[1] else "") + "; ".join(said)
