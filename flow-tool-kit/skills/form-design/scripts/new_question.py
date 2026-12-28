#!/usr/bin/env python3
"""A question added to a form that is drawn already: its field, control and place, worked out as the first draw works them out (issue 779).

    new_question.py <plan.json> --add - <<'ADD'
    [{"section": "pages[0].sections[0]", "add": {"label": "Date of birth", "type": "date", "after": "Email", "required": false}}]
    ADD

A live chat had to find by itself which field a date of birth saves in, what control draws it and that its section passes the answer on to the Form Submission; it missed the last one, asked for a yes, and
asked again. Here the question is planned alone, by the same two commands that plan a whole form (first_pass.py, spec_plan.py), and what comes out is a list of edits for draw_plan.py --edits, as JSON,
with every other edit that was given beside it. What cannot be placed is said, on exit 2, with what there is. Nothing is written. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import re
import subprocess
import sys
import tempfile

from formdesign import dslimits, edits, fieldfit, ladder, placing

import savedlibrary

HERE = pathlib.Path(__file__).resolve().parent
N = "FlowToolKit__"
TYPES = ("text", "textarea", "email", "tel", "date", "number", "currency", "select", "radio", "checkbox")
CHOICES = ("select", "radio")
FORM = '{"section": "<its section\'s title>", "add": {"label": "<its words>", "type": "<%s>", "after": "<the question above it>", "required": false}}, with "options": [...] for a select or a radio' % "|".join(TYPES)


class Unplaced(Exception):
    """What is missing, in words a chat can act on."""


def _plain(text) -> str:
    return " ".join(re.findall(r"\w+", str(text or "").casefold()))


def _bare(name) -> str:
    return str(name or "").replace("*__", "").removeprefix(N)


def library(plan: dict, folder: pathlib.Path) -> tuple[pathlib.Path | None, dict]:
    """(where this chat keeps the library of the form's org, its fields by object), or (None, {})."""
    org = ((plan.get("build") or {}).get("namespace_check") or {}).get("org_id") or (plan.get("intake") or {}).get("org_id")
    for at in [*savedlibrary.places(folder / "plan.json", plan), folder / "library"]:
        held = savedlibrary.read(at)
        if held and savedlibrary.of_org(held["index"], org):
            return at, {_bare(o): d.get("fields") or {} for o, d in ((held["fields"] or {}).get("objects") or {}).items()}
    return None, {}


def its_choices(ask: dict, obj: str, fields: dict) -> list[str]:
    """The choices of a question that was asked for by its words alone: those of the one field there is for it already, in the form's org, else in Flow Tool Kit. [] with none, or with two that differ.
    A chat read three scripts and the library's own file to write 44 languages (issue 826)."""
    packaged = [fieldfit.choices(r) for r in fieldfit.packaged_rows() if r.get("type") == "Picklist" and _plain(r.get("label")) == _plain(ask.get("label"))]
    org = [[(str(v.get("value")), str(v.get("label") or v.get("value"))) if isinstance(v, dict) else (str(v), str(v)) for v in f.get("values") or []]
           for o in dict.fromkeys((obj, "Form_Submission__c")) for f in (fields.get(o) or {}).values() if f.get("type") == "picklist" and _plain(f.get("label")) == _plain(ask.get("label"))]
    for lists in ([x for x in org if x], packaged):
        if lists:
            mine = next((x for x in packaged if set(x) == set(lists[0])), lists[0])  # in the package's own order, when it is its list
            shown = [label for _, label in mine] if len(set(map(frozenset, lists))) == 1 else []
            return [*(x for x in shown if x != "Other"), *(x for x in shown if x == "Other")]
    return []


def planned(plan: dict, ask: dict, title: str, folder: pathlib.Path, saved: pathlib.Path | None = None) -> tuple[dict, dict]:
    """(the question as a plan has it, its component), planned alone, beside the form so the same component library is found."""
    asked = {k: ask[k] for k in ("label", "type", "required", "options", "help") if ask.get(k) is not None}
    objects = [str(x) for x in (plan.get("intake") or {}).get("objects") or []] or ["Form_Submission"]
    capture = {"platform": "brief", "form_name": "One question", "description": "One question", "coverage": {"conditions": "none_exist"}, "pages": [{"name": "Page", "fields": [{"required": False, **asked}]}]}
    with tempfile.TemporaryDirectory(prefix=".one-question-", dir=folder.parent) as made:
        here = pathlib.Path(made)

        def run(script: str, *args, text: str) -> None:
            done = subprocess.run([sys.executable, str(HERE / script), str(here), *args, "-"], input=text, capture_output=True, text=True, cwd=str(pathlib.Path.cwd()))
            if done.returncode:
                why = [x.strip() for x in (done.stdout + done.stderr).splitlines() if x.strip().startswith(("ERROR", "STOP", "error"))]
                raise Unplaced(f"\"{ask['label']}\" could not be planned: {why[0] if why else 'its type or its choices are not clear'}")
        run("first_pass.py", "--capture", text=json.dumps(capture))
        source = next(f["id"] for f in json.loads((here / "ir.json").read_text(encoding="utf-8"))["fields"])
        org = str((plan.get("intake") or {}).get("org") or "")
        run("spec_plan.py", "--spec", text="\n".join(["form: One question", "kind: other", *([f"org: {org}"] if org else []), *([f"library: {saved}", *([] if (saved / "project" / "design-principles.json").is_file() else ["principles: none"])] if saved else []), f"objects: {', '.join(objects)}", "branding: no", "brand: none", "", "page: Page",
                                                                    f"section: {title or 'Questions'}", str(source)]))
        small = json.loads((here / "plan.json").read_text(encoding="utf-8"))
    section = next(s for p in small["pages"] for s in p["sections"] if s.get("fields"))
    return section["fields"][0], next((c for c in small["components"] if c.get("key") == section.get("component")), {})


def added(plan: dict, ask: dict, folder: pathlib.Path) -> dict:
    """The plan with it."""
    label = str(ask.get("label") or "").strip()
    if not label:
        raise Unplaced("the question has no words: add \"label\"")
    if ask.get("type") not in TYPES:
        raise Unplaced(f"\"{label}\": say what kind of answer it takes, \"type\": one of {', '.join(TYPES)}")
    new = copy.deepcopy(plan)
    _, trail = edits.locate(new, {"at": ask["section"], "set": None})
    holder, at = trail[-1]
    section, page = holder[at], next(p for p in new["pages"] if any(s is holder[at] for s in p.get("sections") or []))
    title = section.get("Header_Title__c") or section.get("Title__c")
    comp = next((c for c in new.get("components") or [] if c.get("key") and c.get("key") == section.get("component")), None)
    if comp is None or comp.get("decision") not in ("form-only", None) or section.get("Component_Type__c") in ("Repeater", "Table") or not isinstance(section.get("fields"), list):
        raise Unplaced(f"\"{title}\" shows a component of its own, so a question is not added to it from here. Ask whether it goes in another section, or on every form that uses that component")
    fields = section["fields"]
    if any(_plain(f.get("label")) == _plain(label) for f in fields):
        raise Unplaced(f"\"{title}\" asks \"{label}\" already, so nothing is added")
    places = [i for i, f in enumerate(fields) if _plain(f.get("label")) == _plain(ask.get("after"))]
    if ask.get("after") and len(places) != 1:
        raise Unplaced(f"\"{title}\" has {'more than one question' if places else 'no question'} called \"{ask['after']}\" to put it after. It asks: {', '.join(str(f.get('label')) for f in fields if f.get('label'))}")
    here = str(comp.get("object") or section.get("object") or "Form_Submission__c")
    saved, has = library(plan, folder)
    if ask["type"] in CHOICES and not ask.get("options"):
        ask = {**ask, "options": its_choices(ask, _bare(here), has)}
        if not ask["options"]:
            raise Unplaced(f"\"{label}\" needs its choices, and no field of the org or of Flow Tool Kit has them already: add \"options\": [\"...\", \"...\"] beside its label")
    field, own = planned(plan, ask, str(title or ""), folder, saved)
    if ask["type"] in CHOICES and field.get("control") == "Picklist":
        field["variant"] = "radio" if ask["type"] == "radio" else dslimits.LONG_LIST  # as it was asked: no habit of the org and no default turns one into the other
    there = str(field.get("object") or "Form_Submission__c")
    mapped = ((own.get("form_template_mapping") or {}).get("fields") or {}).get(field.get("field"))
    if _bare(there) != _bare(here) and mapped and _bare(here) == "Form_Submission__c":  # the section saves on the Form Submission, and so does this answer
        field.update(object=here, field=mapped, placement="submission: the packaged field for it")
        there, mapped = here, None
    used = ladder.used_names({"pages": plan.get("pages"), "components": plan.get("components")})
    if ladder.fm.ANY_SLOT.match(_bare(field.get("field"))) and _bare(field["field"]) in used and (free := ladder.slot(field, used, set())):
        field.update(field=free[0], placement=f"submission: {free[1]}")  # planned alone it took the first general question field, and this form uses that one
    if not field.get("new_field") and _bare(field.get("field")) in ladder.used_names({"pages": plan.get("pages")}):
        holds = next((f for p in plan["pages"] for s in p.get("sections") or [] for f in s.get("fields") or [] if _bare(f.get("field")) == _bare(field["field"]) and _bare(f.get("object")) == _bare(there)), None)
        if holds:
            raise Unplaced(f"\"{label}\" would save in {_bare(field['field'])}, which holds the answer to \"{holds.get('label')}\" already. Ask whether it is the same question, or a new field is made for it")
    known, name, n = {f.get("source_id") for p in plan["pages"] for s in p.get("sections") or [] for f in s.get("fields") or []}, str(field["source_id"]), 2
    while field["source_id"] in known:
        field["source_id"], n = f"{name}_{n}", n + 1
    field["added"] = True
    fields.insert(places[0] + 1 if places else len(fields), field)
    if _bare(there) == _bare(here):
        if mapped:
            mapping = comp.setdefault("form_template_mapping", {"apply_to": "all records", "fields": {}})
            mapping.setdefault("fields", {})[field["field"]] = mapped
    else:
        box = placing.split_off(new, page, section, comp, here)
        if box is None:
            raise Unplaced(f"\"{title}\" saves to {_bare(here)} and \"{label}\" to {_bare(there)}, and one section saves to one record. Ask for a section it can go in")
        theirs = next(c for c in new["components"] if c.get("key") == box["component"])
        for key in [k for k in theirs if k.startswith("library_") or k in ("catalog_match", "asked")]:
            del theirs[key]  # what fits the section above it was never found for this question
    new.setdefault("changes_from_source", []).append({"change": f"{label} is asked {'after ' + str(ask['after']) if ask.get('after') else 'at the end of ' + str(title)}", "why": "The person asked for it", "kind": "design",
                                                      "source_id": field["source_id"], "approved": True})
    return new


def as_edits(plan: dict, asks: list, folder: pathlib.Path) -> list:
    """The same list, each {"section", "add"} in it worked out. Those come last, on the plan with every other edit on it."""
    plain = [x for x in asks if "add" not in x]
    was = edits.apply(plan, plain)[0] if plain else plan
    new = was
    for ask in asks:
        if "add" in ask:
            where = ask.get("section") or ask.get("at")
            if not where or not isinstance(ask["add"], dict):
                raise Unplaced(f"A new question is written like this: {FORM}")
            new = added(new, {**ask["add"], "section": where}, folder)
    pages = [{"at": f"pages[{n}].sections", "set": page["sections"]} for n, page in enumerate(new["pages"]) if page["sections"] != was["pages"][n]["sections"]]
    return [*plain, *pages, *({"at": k, "set": new[k]} for k in ("components", "changes_from_source") if new.get(k) != was.get(k))]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plan")
    ap.add_argument("--add", required=True, help="the question, as JSON; - reads it from the command's input")
    args = ap.parse_args(argv)
    path = pathlib.Path(args.plan).resolve()
    try:
        asks = json.loads(sys.stdin.read() if args.add == "-" else pathlib.Path(args.add).read_text(encoding="utf-8"))
        found = as_edits(json.loads(path.read_text(encoding="utf-8")), asks if isinstance(asks, list) else [asks], path.parent)
    except (Unplaced, edits.EditError) as why:
        print(why)
        return 2
    except Exception as why:  # noqa: BLE001 - a chat reads what is printed here, and nothing it could do about our own fault is in a list of our files (issue 826)
        print(f"It could not be placed as it is written ({type(why).__name__}: {why}). A new question is written like this: {FORM}")
        return 2
    print(json.dumps(found, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
