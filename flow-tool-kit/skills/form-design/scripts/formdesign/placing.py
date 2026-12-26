"""A respondent's questions on the record they are about, and one section saving to one record (planrules.placement_problems).

spec_plan.py runs it on the plan it expands, and draw_plan.py on every design draw, right after the field ladder: what the
checks would refuse with one right answer is put right first (issue 741). Python 3 standard library only.
"""
from __future__ import annotations

import copy
import html
import re

from . import askedfor, controller, peoplerows, planrules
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
            if peoplerows.repeats(section):
                continue
            for obj in planrules.eligible_objects(plan):
                own = planrules.OWN_FIELDS[obj]
                hits = [f for f in section.get("fields") or [] if str(f.get("field") or "").removeprefix("FlowToolKit__") in own]
                if planrules.other_person(section, hits, others):
                    continue
                comp = components.get(section.get("component"))
                if not hits or comp is None or comp.get("object") not in (None, "", obj, "FlowToolKit__Form_Submission__c", "Form_Submission__c"):
                    continue
                if lone(section, hits):
                    section["held_together"] = [askedfor.field_id(f) for f in hits]
                    break
                rest = onto(plan, page, section, comp, obj, hits)
                if rest:
                    components[rest["component"]] = plan["components"][-1]
                    todo.append(rest)  # it may hold another object's questions (an organization's name beside the person's)
                    break


def lone(section: dict, hits: list) -> bool:
    """One question of this section would be left in an untitled box of its own by moving the others to their record (issue 776: Preferred Name under About You). The
    section stays whole then, on the Form Submission's own fields for that record, from which the conversion fills it (`together` does the same for a person's own grouping)."""
    if any(addressparts.plan_variant(f) for f in section.get("fields") or []):
        return False  # an address saves on the record it is mapped to, by its own row
    rest = [f for f in section.get("fields") or [] if f.get("field") and not any(f is h for h in hits) and not addressparts.plan_variant(f)]
    return len(rest) == 1 and len(hits) > 0 and str(rest[0].get("object") or "Form_Submission__c").removeprefix("FlowToolKit__") == "Form_Submission__c"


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
    if any(controller.reads(f.get("condition"), there) for here, there in ((rest, stays), (stays, rest)) for f in here):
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
                "one section saves to one record"})  # titled, and said again as it is, on each draw (boxes)
    return box


OWN_BOX = re.compile(r" sits? in (?:its|their) own box right under ")


GOES_ON = re.compile(r"(.+), continued(?: \d+)?")
OF_A_TITLE = ("Header_Title__c", "Header_Style__c", "Header_Icon_Name__c", "Header_Subtitle__c", "subtitle_by_run")


def _untitled(plan: dict, section: dict) -> bool:
    """Takes "About You, continued" off a box the run made (`continues`, or `goes_on`, a title specrepair.py gave): how a section was cut is nothing a visitor reads (issue 769). The section's own title stands once,
    over its first part, and the box has no header (design-system/components/Section/README.md: "`showHeader={false}` drops the header"; patterns/common-sections.json,
    second_address: "an untitled section of its own"). Its name for the admin (Title__c) stays. A section the source or the person named so is theirs, title, line and
    all, and so is a line somebody wrote under a box's title: it stays as the box's text."""
    if not (section.get("continues") or section.get("goes_on")) or not GOES_ON.fullmatch(str(section.get("Header_Title__c") or "")) or askedfor.holds(plan, "section", askedfor.section_id(section), "Header_Title__c"):
        return False
    section.setdefault("Title__c", section["Header_Title__c"])
    theirs = askedfor.holds(plan, "section", askedfor.section_id(section), "Header_Subtitle__c")  # the person's own line: asked_headers draws it
    line = "" if theirs else str(section.get("Header_Subtitle__c") or "").strip()
    if line and line != str(section.get("subtitle_by_run") or "").strip():
        section["rich_text"] = f"<p>{html.escape(line, quote=False)}</p>{section.get('rich_text') or ''}"
    for key in OF_A_TITLE:
        if not (theirs and key == "Header_Subtitle__c"):
            section.pop(key, None)
    section["Show_Header__c"] = False
    return True


def asked_headers(plan: dict) -> list[str]:
    """A title or a subtitle the person asks for on a box the run made is drawn (issue 769: the box has its header off, so the ask was kept and never seen). A title
    turns the header on; a subtitle with no title to stand under is the box's text, and goes back under the title once there is one. Only their own "hide the header" keeps both away."""
    lines = []
    for section in (s for p in planrules.pages(plan) for s in p.get("sections") or [] if not planrules.is_built(plan) and (s.get("continues") or s.get("goes_on"))):
        title, line, show = (askedfor.row(plan, "section", askedfor.section_id(section), k) for k in ("Header_Title__c", "Header_Subtitle__c", "Show_Header__c"))
        off = show is not None and show["value"] is False
        before, was = (section.get("rich_text"), bool(title and title.get("hidden")), bool(line and line.get("hidden"))), section.pop("subtitle_as_text", None)
        if was and str(section.get("rich_text") or "").startswith(was):
            section["rich_text"] = section["rich_text"][len(was):]
            if not section["rich_text"]:
                section.pop("rich_text")
        if title and title["value"] and not off and (section.get("Show_Header__c") is False or not section.get("Header_Title__c")):
            section.update(Header_Title__c=title["value"], Show_Header__c=True)
            lines.append(f"{title['value']}: its header shows, with the title an edit gave it")
        titled = section.get("Header_Title__c") and section.get("Show_Header__c") is not False
        if line and line["value"] and not off and not titled:
            section["subtitle_as_text"] = f"<p>{html.escape(str(line['value']), quote=False)}</p>"
            section["rich_text"] = section["subtitle_as_text"] + str(section.get("rich_text") or "")
        for row in (title, line):
            if row and not off:
                row.pop("hidden", None)
        if before != (section.get("rich_text"), bool(title and title.get("hidden")), bool(line and line.get("hidden"))):
            lines.append(f"{askedfor.title_of(section)}: the title or subtitle an edit gave it shows")
    return lines


def boxes(plan: dict) -> list[str]:
    """Every box that goes on with the section above it, as it is on this draw: with no title of its own (`_untitled`), and said once with the questions it holds now
    (issue 754: a note went on saying where a question was before it was moved)."""
    if planrules.is_built(plan):
        return []
    components, homes, now = {c.get("key"): c for c in plan.get("components") or []}, {}, []
    lines = []
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            if not planrules.is_original(plan) and _untitled(plan, section):
                lines.append(f"{section['Title__c']}: no title, for the section's own stands once")
            homes[section.get("component")] = section
            home = homes.get(section["continues"]) if section.get("continues") else None
            if home is None or not section.get("fields"):
                continue
            while home.get("continues") in homes and home.get("continues") != home.get("component"):
                home = homes[home["continues"]]  # a third box goes on with the first
            title = str(home.get("Header_Title__c") or home.get("Title__c") or "this section").rstrip(" :*")
            if not planrules.is_original(plan) and section.get("Section_Frame__c") in (None, "clean") and home.get("Section_Frame__c") not in (None, "clean") \
                    and not askedfor.holds(plan, "section", askedfor.section_id(section), "Section_Frame__c"):
                section["Section_Frame__c"] = home["Section_Frame__c"]  # one section in two frames of the same kind, never questions that stand outside
                section.pop("outside_frame", None)
                lines.append(f"{section.get('Title__c') or title}: in a frame like {title}'s")
            names = [str(f.get("label") or f.get("field")).rstrip(" :*") for f in section["fields"] if not addressparts.plan_variant(f) or addressparts.plan_variant(f) == "Address"]
            one, obj = len(names) == 1, _name((components.get(home.get("component")) or {}).get("object"))
            said = f"{names[0]} sits in its" if one else f"{', '.join(names[:-1])} and {names[-1]} sit in their"
            now.append({"change": f"{said} own box right under {title}", "kind": "web",
                        "why": f"{title} saves to the {obj}, and {'this answer stays' if one else 'these answers stay'} on the Form Submission: one section saves to one record"})
    before = plan.get("changes_from_source") or []
    kept = [c for c in before if not (isinstance(c, dict) and OWN_BOX.search(str(c.get("change") or "")))]
    if kept + now != before and (now or len(kept) != len(before)):
        at = next((n for n, c in enumerate(before) if isinstance(c, dict) and OWN_BOX.search(str(c.get("change") or ""))), len(kept))
        plan["changes_from_source"] = kept[:at] + now + kept[at:]
        if plan["changes_from_source"] != before:
            lines.append("the notes say which questions sit in a box of their own now")
    return lines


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


def together(before: dict, plan: dict) -> list[str]:
    """Questions the person put in one section stay in it, whatever record each was on (issue 754). A chat asked for two people's phones on one row was
    refused twice, and once drew them and took them apart again. One section saves to one record, so the questions there that went straight to a
    Contact or an Account are asked on the packaged Form Submission field each was mapped to, from which the conversion fills that same record.
    They are the respondent's as they were, whatever the section is now called (`held_together`, planrules.record_questions)."""
    if planrules.is_built(plan):
        return []
    said, components = [], {c.get("key"): c for c in plan.get("components") or []}
    was: dict = {}  # each question's packaged field before the edits: its own, or the one its section maps it to
    maps = {c.get("key"): (c.get("form_template_mapping") or {}).get("fields") or {} for c in before.get("components") or []}
    for page in planrules.pages(before):
        for section in page.get("sections") or []:
            for f in section.get("fields") or []:
                was[askedfor.field_id(f)] = (section.get("component"), maps.get(section.get("component"), {}).get(f.get("field")) or f.get("field"))
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            comp = components.get(section.get("component"))
            if comp is None or comp.get("decision") in SETTLED or not askedfor.grouped(plan, section):
                continue
            fields, own = section.get("fields") or [], _name(comp.get("object"))
            mixed = {_name(f.get("object") or own) for f in fields if f.get("field")} != {own}
            here = (comp.get("form_template_mapping") or {}).get("fields") or {}
            moved = []
            for f in fields:
                home, packaged = was.get(askedfor.field_id(f), (None, None))
                direct = _name(f.get("object") or "Form_Submission__c") != "Form_Submission__c"
                if direct and not mixed and home != comp.get("key") and packaged != f.get("field"):  # the same record, so its map comes with it
                    comp.setdefault("form_template_mapping", {"apply_to": "all records"}).setdefault("fields", {})[f["field"]] = packaged
                if direct and mixed and packaged and packaged != f.get("field"):
                    here.pop(f["field"], None)
                    f.update(object="Form_Submission__c", field=packaged, placement="submission: the packaged field it was mapped to, beside a question an edit put there")
                    moved.append(str(f.get("label") or packaged).strip(" :*"))
            if mixed and all(_name(f.get("object") or "Form_Submission__c") == "Form_Submission__c" for f in fields if f.get("field")):
                comp["object"] = "Form_Submission__c"
                comp.pop("form_template_mapping", None)
            held = [askedfor.field_id(f) for f in fields if was.get(askedfor.field_id(f), (None, None))[1] == f.get("field")]
            if held:
                section["held_together"] = held
            if moved:
                names = f"{', '.join(moved[:-1])} and {moved[-1]}" if len(moved) > 1 else moved[0]
                one = len(moved) == 1
                change = (f"{askedfor.title_of(section)} holds questions about more than one record now, so the {'answer' if one else 'answers'} to {names} "
                          f"{'is' if one else 'are'} saved on the form submission first, and the conversion fills the record from there")
                plan.setdefault("changes_from_source", []).append({"change": change, "kind": "web", "why": "one section saves to one record", "always_shown": True})
                said.append(f"{', '.join(moved)}: on the Form Submission field each was mapped to, in {askedfor.title_of(section)}")
    return said


def _name(obj) -> str:
    return str(obj or "Form_Submission__c").removeprefix("FlowToolKit__")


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
    regroup(plan)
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


def regroup(plan: dict) -> None:
    """A section kept whole for its one question that had no field yet (`lone`), which the field ladder has since put on the respondent's own too: a date of birth under About you stopped the
    first draw (issue 799). When all of it is on that record's own fields it moves there whole; when something else is asked in it as well, it stays whole as it is."""
    for obj in planrules.eligible_objects(plan):
        for _, section, on, asked in planrules.record_questions(plan)[0]:
            if on != obj or not section.get("held_together"):
                continue
            own = [f for f in section["fields"] if str(f.get("field") or "").removeprefix("FlowToolKit__") in planrules.OWN_FIELDS[obj]]
            if len(own) == len([f for f in section["fields"] if f.get("field")]):
                section.pop("held_together")
            else:
                section["held_together"] += [askedfor.field_id(f) for f in asked]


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
