"""What the first command of a change is given, a line for each thing (issue 740, for changeform.py --form "<name>" --edits -).

    canvas https://claude.ai/artifact/<id>        the design canvas; its two files under it
    settings <its project/ftk-settings.json: the file the app saved it in, or the answer as it came>
    plan <its project/plan.json, the same way>
    edit {"question": "Grade", "required": false}

An edit goes by the words on the form, so nobody has to see the plan first to know an address: the name of a question, a section or a page, and what it becomes.
Two things of one name are asked about, never picked. Python 3 standard library only.
"""
from __future__ import annotations

import copy
import json
import pathlib
import re

import changeanswers
import changefind
import pageedits  # the shared folder is on the path through changefind

ToFix = changeanswers.ToFix
LINES = ("canvas", "settings", "plan", "edit")
# What a person calls each setting, and the key it has in the plan
SETS = {"question": {"label": "label", "required": "required", "options": "options", "help": "help", "as_drawn": "as_drawn"},
        "section": {"title": "Header_Title__c", "subtitle": "Header_Subtitle__c", "remove_rows": "Enable_Delete_Action__c", "add_rows": "Enable_New_Action__c"},
        "page": {"name": "Page_Label__c", "button": "Button_Label__c", "description": "Description__c"},
        "form": {"button": "Submit_Button_Label__c", "thank_you": "Confirmation_Page_Message__c", "subtitle": "Form_Template_Subtitle__c"}}
ROWS = {"Enable_Delete_Action__c": "remove", "Enable_New_Action__c": "add"}
TYPES = 'text, textarea, email, tel, date, number, currency, checkbox, or select or radio with "options": [...]'
SHAPE = """edit {"question": "<its label>", "label": "<new words>"}     (or "required": true or false, "options": [...], "help": "...")
edit {"question": "<its label>", "after": "<the question it goes right after>"}     (a move; "after": null puts it first in its section)
edit {"section": "<its title>", "add": {"label": "Date of birth", "type": "date", "after": "Email", "required": false}}     (a new question: its field, control and place in the submission are worked out here;
     "type": <TYPES>, left out when they named none: a field that is there already has them)
<PAGES>
edit {"question": "Signature", "as_drawn": true}     (a signature, picture or file question that is a plain text box on the live form gets its own box: a signature is drawn by hand)
edit {"section": "<its title>", "remove_rows": true}     (or "add_rows"; false takes it away: whether people can remove or add a row of a repeating section)
edit {"section": "<its title>", "to_page": "<a page>"}     (a section moves to the end of that page; or "after": "<the section it goes right after>")
edit {"section": "<its title>", "title": "..."}     edit {"page": "<its name>", "name": "..."}     edit {"form": true, "button": "..."}""".replace("<TYPES>", TYPES).replace("<PAGES>", pageedits.shapes("edit "))


def shape_for(edit) -> str:
    """The lines there are for what an edit tried: for a whole page, a question, a section or the form; else all of them."""
    if pageedits.tried(edit):
        return pageedits.shapes("edit ", TYPES) + '\nedit {"page": "<its name>", "name": "..."}'
    kind = next((k for k in SETS if isinstance(edit, dict) and k in edit), None)
    lines = [x for x in SHAPE.split("\n") if kind and f'{{"{kind}":' in x or kind == "section" and x.startswith("     ")]
    return "\n".join(lines) or SHAPE


def given(text: str, into: pathlib.Path, canvas_state) -> tuple[list, list]:
    """(the edits, the folder of each canvas whose files came with them). The files are saved as they came, each canvas in a folder named with the last part of its link and
    each plan under the name the canvas's own settings give it, found by its digest (canvas_state, form-design's reader): a form's own short name says nothing of that."""
    if text.lstrip()[:1] == "[":
        return shaped(_json(text, "the edits")), []
    edits, at, came = [], None, {}
    for name, words in changeanswers.pairs(text, list(LINES)):
        if name == "edit":
            one = _json(words, "an edit")
            edits += shaped(one if isinstance(one, list) else [one], len(edits))
        elif name == "canvas":
            link = re.search(r"(?:^|/)([\w-]{12,})(?=/?(?:[?#]\S*)?$)", words)
            if not link:
                raise ToFix("the canvas line: give the canvas's own link, as the account's list has it")
            at = into / link[1]
            came.setdefault(at, {"settings": None, "plans": []})
        elif at is None:
            raise ToFix(f"\"{name}\" comes under the canvas it is of: a line `canvas <its link>` first")
        else:
            data = _whole(words, name)
            came[at].update(settings=data) if name == "settings" else came[at]["plans"].append(data)
    for folder, one in came.items():
        _save(folder, one, canvas_state)
    return edits, list(came)


def shaped(edits: list, before: int = 0) -> list:
    """The edits, when each is one. What is none may be anything, an answer of the org too, and is never said back."""
    for n, one in enumerate(edits, before + 1):
        if not isinstance(one, dict) or not ("at" in one or pageedits.is_one(one) or any(k in one for k in SETS)):
            raise ToFix(f"Edit {n} is no edit of these shapes, or of an address of the form ({{\"at\": ..., \"set\": ...}}):\n{shape_for(one)}")
    return edits


def _whole(words: str, name: str) -> str:
    try:
        path = changeanswers._file(words)
        data = path.read_text(encoding="utf-8-sig") if path else words
    except UnicodeDecodeError:
        raise ToFix(f"the {name} line: its file is not the text the canvas holds") from None
    except ToFix as error:
        raise ToFix(f"the {name} line: {error}") from None
    if not isinstance(_json(data, f"the {name} line"), dict):
        raise ToFix(f"the {name} line is not the object the canvas holds. Give it again, whole")
    return data


def _save(folder: pathlib.Path, came: dict, canvas_state) -> None:
    """Put one canvas's files where canvas_state.held looks for them. Nothing is written when a plan is none of those the settings list."""
    settings = folder / changefind.SETTINGS
    text = came["settings"] or (settings.read_text(encoding="utf-8") if settings.is_file() else None)
    if not text:
        raise ToFix(f"canvas {folder.name} came with no settings line: give its project/{changefind.SETTINGS} too, which says what each of its plans is")
    try:
        listed = canvas_state.check_state(json.loads(text))
    except canvas_state.Unreadable:
        raise ToFix(f"the settings of canvas {folder.name} are not of a kind this plugin writes. Read project/{changefind.SETTINGS} of it again, and give it as it came") from None
    files: dict = {}
    for data in came["plans"]:
        mine = [x["file"] for x in listed if x["digest"] == canvas_state.digest(json.loads(data))]
        if not mine:
            raise ToFix(f"a plan given for canvas {folder.name} is none of those its settings list: a value differs, or it is another canvas's. Nothing was used. Read again, and give as it came: "
                        + ", ".join(f"project/{x['file']}" for x in listed))
        files.update(dict.fromkeys(mine, data))
    folder.mkdir(parents=True, exist_ok=True)
    settings.write_text(text, encoding="utf-8")
    for name, data in files.items():
        (folder / name).write_text(data, encoding="utf-8")


def _json(text: str, what: str):
    try:
        return json.loads(text)
    except ValueError as error:
        raise ToFix(f"{what} is cut off or not as it came ({changeanswers.where(error)}). Give it again, whole") from None


def _same(a, b) -> bool:
    return " ".join(changefind.words(a)) == " ".join(changefind.words(b))


def _parts(plan: dict):
    """(kind, its name, where it stands, its address)"""
    ids = [f.get("source_id") for page in plan.get("pages") or [] for s in page.get("sections") or [] for f in s.get("fields") or []]  # questions can share one, such as those the design added
    for p, page in enumerate(plan.get("pages") or []):
        yield "page", page.get("Page_Label__c"), "", f"pages[{p}]", page
        for s, section in enumerate(page.get("sections") or []):
            title = section.get("Header_Title__c") or section.get("Title__c")
            yield "section", title, str(page.get("Page_Label__c")), f"pages[{p}].sections[{s}]", section
            for f, field in enumerate(section.get("fields") or []):
                yield ("question", field.get("label"), f"{page.get('Page_Label__c')}, {title}",
                       f"field[{field['source_id']}]" if field.get("source_id") and ids.count(field["source_id"]) == 1 else f"pages[{p}].sections[{s}].fields[{f}]", field)


def _closest(there: list, kind: str, name: str) -> str:
    """What the form does have, the ones with those words in them first: "Relationship" is "Relationship to You" to whoever reads the form."""
    said = set(changefind.words(name))
    near = [x for x in there if said and said & set(changefind.words(x[1]))]
    if len(near) == 1:
        return f". The closest is \"{near[0][1]}\" in {near[0][2]}: when that is the one they mean, the same command with that name" if near[0][2] else f". The closest is \"{near[0][1]}\""
    return f". Its {kind}s: " + ", ".join(f'"{x[1]}"' for x in (near or there)[:30] if x[1]) if there else ""


def _moved(plan: dict, edits: list) -> tuple[dict, list, list]:
    """(the plan with each question that moves in its new place, the edits that say so, the edits as they are left). Live, the chat read the scripts to find out how a move is written (issue 803)."""
    now, rest, touched = copy.deepcopy(plan), [], []
    for edit in edits:
        if not (isinstance(edit, dict) and "question" in edit and "after" in edit):
            rest.append(edit)
            continue
        where = []
        for name in [edit["question"], *([edit["after"]] if edit["after"] else [])]:
            found = [(p, s, f) for p, page in enumerate(now.get("pages") or []) for s, section in enumerate(page.get("sections") or []) for f, field in enumerate(section.get("fields") or [])
                     if _same(field.get("label"), name) and (not edit.get("in") or name != edit["question"] or set(changefind.words(edit["in"])) <= set(changefind.words(str(section.get("Header_Title__c") or section.get("Title__c")))))]
            if len(found) != 1:
                there = [x for x in _parts(now) if x[0] == "question"]
                raise ToFix(f"{len(found) or 'No'} question{'s' if len(found) > 1 else ''} called \"{name}\"" + (
                    ": " + "; ".join(f"one in {x[2]}" for x in there if _same(x[1], name)) + ". Ask which they mean, unless their words say it; then give its fields in their new order, by the section's address below"
                    if found else _closest(there, "question", str(name))))
            where.append(found[0])
        if len(where) == 2 and where[0] == where[1]:
            raise ToFix(f"\"{edit['question']}\" cannot go after itself: name the question it goes after")
        (p, s, f), sections = where[0], lambda at: now["pages"][at[0]]["sections"][at[1]]["fields"]  # noqa: E731
        field = sections(where[0]).pop(f)
        if edit["after"]:
            to = sections(where[1])
            to.insert(next(n for n, x in enumerate(to) if _same(x.get("label"), edit["after"])) + 1, field)
        else:
            sections(where[0]).insert(0, field)
        touched += [(p, s), where[-1][:2]]
        if left := {k: v for k, v in edit.items() if k != "after"}:
            rest += [left] if set(left) - {"question", "in"} else []
    return now, [{"at": f"pages[{p}].sections[{s}].fields", "set": copy.deepcopy(now["pages"][p]["sections"][s]["fields"])} for p, s in dict.fromkeys(touched)], rest


def _section_moves(plan: dict, edit: dict) -> dict:
    """A section that goes to another page, or after another section, as the design takes a move."""
    def the_one(kind: str, name) -> str:
        there = [x for x in _parts(plan) if x[0] == kind]
        found = [x for x in there if x[3] == name or _same(x[1], name)]
        if len(found) != 1:
            raise ToFix(f"{len(found) or 'No'} {kind}{'s' if len(found) > 1 else ''} called \"{name}\"" + (": " + "; ".join(f"{x[3]}{f' on {x[2]}' if x[2] else ''}" for x in found) + ". Give the one they mean by that address" if found else _closest(there, kind, str(name))))
        return found[0][3]
    at = the_one("section", edit["section"])
    if edit.get("after"):
        return {"at": at, "after": the_one("section", edit["after"])}
    page = the_one("page", edit["to_page"]) if "to_page" in edit else at.partition(".")[0]
    its = len(plan["pages"][int(re.search(r"\d+", page)[0])].get("sections") or [])
    return {"at": at, "after": f"{page}.sections[{its - 1}]" if its and "to_page" in edit else page}


def later(edit: dict) -> bool:
    """A line that new_question.py works out, after every setting that is changed: a new question, a new page, or a page that moves."""
    return "add" in edit or pageedits.is_one(edit)


def loose(page) -> bool:
    """A page put in by hand whose questions are only words, with no field and no control."""
    return isinstance(page, dict) and not all(isinstance(f, dict) and f.get("control") for s in page.get("sections") or [{}] for f in (s.get("fields") if isinstance(s, dict) else None) or [None])


def addressed(plan: dict, edits: list) -> list:
    """The same edits, each at its address in the plan. One that names nothing on the form, or two things, is said with what there is."""
    plan, out, edits = _moved(plan, edits)
    wrong, goes = [], []
    for n, edit in enumerate(edits, 1):
        if pageedits.is_one(edit):
            try:
                pageedits.check(plan, edit)
            except pageedits.Wrong as error:
                wrong.append(f"Edit {n}: {error}")
            out.append(edit)
            continue
        if isinstance(edit, dict) and "section" in edit and set(edit) & {"to_page", "after"} and "add" not in edit:
            try:
                goes.append(_section_moves(plan, edit))
            except ToFix as error:
                wrong.append(f"Edit {n}: {error}")
            edit = {k: v for k, v in edit.items() if k not in ("to_page", "after")}
            if not set(edit) - {"section", "in"}:
                continue
        if pageedits.tried(edit) and (set(edit) - {"at", "set", "append", "remove", "after", "add", "show_when", *SETS, *SETS["page"]} or loose(edit.get("append"))):
            wrong.append(f"Edit {n}: a page is added or moved like this:\n{shape_for(edit)}")
            continue
        if isinstance(edit, dict) and "at" in edit:
            out.append({"section": edit["at"], "add": edit["add"]} if "add" in edit else edit)
            continue
        kind = next((k for k in SETS if isinstance(edit, dict) and k in edit), None)
        sets = {k: v for k, v in edit.items() if k not in (kind, "in")} if kind else {}
        if not sets or set(sets) - {*SETS[kind], *(("add",) if kind == "section" else ())}:
            wrong.append(f"Edit {n} is no edit of these shapes, or of an address below:\n{shape_for(edit)}")
            continue
        if "as_drawn" in sets and sets["as_drawn"] is not True:
            wrong.append(f'Edit {n}: "as_drawn" is only ever true')
            continue
        if kind == "form":
            out += [{"at": f"template.{SETS[kind][k]}", "set": v} for k, v in sets.items()]
            continue
        there = [x for x in _parts(plan) if x[0] == kind and (not edit.get("in") or set(changefind.words(edit["in"])) <= set(changefind.words(x[2])))]
        found = [x for x in there if x[3] == edit[kind]] or [x for x in there if _same(x[1], edit[kind])]  # by its address, or by its name
        if len(found) != 1:
            wrong.append(f"{len(found) or 'No'} {kind}{'s' if len(found) > 1 else ''} called \"{edit[kind]}\"" + (
                ": " + "; ".join(f"one in {x[2]}, {x[3]}" for x in found) + ". Ask which they mean, unless their words say it; then add \"in\": \"<its section>\" to the edit" if found else _closest(there, kind, edit[kind])))
            continue
        _, _, _, at, there = found[0]
        if "add" in sets:
            if not isinstance(sets["add"], dict):
                wrong.append(f"Edit {n}: \"add\" holds the question: {{\"label\": ..., \"type\": ...}}")
                continue
            out.append({"section": at, "add": sets.pop("add")})
        for k, v in sets.items():
            key = "Title__c" if (kind, k) == ("section", "title") and not there.get("Header_Title__c") else SETS[kind][k]
            out.append({"at": f"{at}.{key}", "set": v})
    if wrong:
        raise ToFix("\n".join(wrong))
    return [*(x for x in out if not later(x)), *goes, *filter(later, out)]  # an address counts sections, so none moves before the rest is said of it


# ---------------------------------------------------------------- what is so already
def already(plan: dict, edits: list) -> list:
    """[{"line", "ask"}] for each edit whose words the design has: said only when the live form has them too (still). edits: addressed (onlyasked.as_edits)."""
    parts, out = {x[3]: x for x in _parts(plan)}, []
    for edit in edits:
        at, _, key = str(edit.get("at") or "").rpartition(".") if isinstance(edit, dict) and "set" in edit else ("", "", "")
        kind, name, _, _, there = parts.get(at) or (("form", "", "", at, plan.get("template") or {}) if at == "template" else (None,) * 5)
        called = {v: k for k, v in SETS.get(kind, {}).items()}.get(key)
        if not called or there.get(key) != edit["set"] and not (key == "required" and bool(there.get(key)) == bool(edit["set"])):
            continue
        noun = "title" if called == "title" else {"help": "help text", "options": "list of choices", "button": "button label", "thank_you": "thank-you message"}.get(called, called)
        what = {"question": f'The question "{name}"', "section": f'The section "{name}"', "page": f'The page "{name}"', "form": "The form"}[kind]
        if key in ROWS:
            out.append({"line": f"{what} {'lets' if edit['set'] else 'does not let'} people {ROWS[key]} a row already, so that part needs no change.", "ask": edit.get("ask")})
            continue
        if key == "as_drawn":
            out.append({"line": f"{what} has its own box already, so that part needs no change.", "ask": edit.get("ask")})
            continue
        has = f"is {'required' if edit['set'] else 'optional'} already" if key == "required" else f"has that {noun} already" if edit["set"] else f"has no {noun} already"
        out.append({"line": f"{what} {has}, so that part needs no change.", "ask": edit.get("ask")})
    return out


def not_so(plan: dict, edits: list) -> list[str]:
    """What was asked for and the design does not say, after the draw: a rule of the design has the last word, and the person hears it rather than miss it (issue 779)."""
    parts, out = {x[3]: x for x in _parts(plan)}, []
    for edit in edits:
        at, _, key = str(edit.get("at") or "").rpartition(".") if "set" in edit else ("", "", "")
        kind, name, _, _, there = parts.get(at) or (("form", "", "", at, plan.get("template") or {}) if at == "template" else (None,) * 5)
        called = {v: k for k, v in SETS.get(kind, {}).items()}.get(key)
        if called and there.get(key) != edit["set"] and not (key == "required" and bool(there.get(key)) == bool(edit["set"])):
            out.append(f"Not done as you asked: the {called.replace('_', ' ')} of {'the form' if kind == 'form' else f'the {kind} ' + chr(34) + str(name) + chr(34)} stays as it is.")
    return out


def still(rows: list, so: list) -> list[str]:
    """Those lines, each only where the live row says the same (onlyasked.SO)."""
    lines = [r["line"] for r in rows if r.get("ask") in so]
    return [" ".join(lines)] if lines else []
