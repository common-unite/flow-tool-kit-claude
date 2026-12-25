"""What the first command of a change is given, a line for each thing (issue 740, for changeform.py --form "<name>" --edits -).

    canvas https://claude.ai/artifact/<id>        the design canvas; its two files under it
    settings <its project/ftk-settings.json: the file the app saved it in, or the answer as it came>
    plan <its project/plan.json, the same way>
    edit {"question": "Grade", "required": false}

An edit goes by the words on the form, so nobody has to see the plan first to know an address: the name of a question, a section or a page, and what it becomes.
Two things of one name are asked about, never picked. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re

import changeanswers
import changefind

ToFix = changeanswers.ToFix
LINES = ("canvas", "settings", "plan", "edit")
# What a person calls each setting, and the key it has in the plan
SETS = {"question": {"label": "label", "required": "required", "options": "options", "help": "help"},
        "section": {"title": "Header_Title__c", "subtitle": "Header_Subtitle__c"},
        "page": {"name": "Page_Label__c", "button": "Button_Label__c", "description": "Description__c"},
        "form": {"button": "Submit_Button_Label__c", "thank_you": "Confirmation_Page_Message__c", "subtitle": "Form_Template_Subtitle__c"}}
SHAPE = """edit {"question": "<its label>", "label": "<new words>"}     (or "required": true or false, "options": [...], "help": "...")
edit {"section": "<its title>", "title": "..."}     edit {"page": "<its name>", "name": "..."}     edit {"form": true, "button": "..."}"""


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
        if not isinstance(one, dict) or not ("at" in one or any(k in one for k in SETS)):
            raise ToFix(f"Edit {n} is no edit of these shapes, or of an address of the form ({{\"at\": ..., \"set\": ...}}):\n{SHAPE}")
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
    for p, page in enumerate(plan.get("pages") or []):
        yield "page", page.get("Page_Label__c"), "", f"pages[{p}]", page
        for s, section in enumerate(page.get("sections") or []):
            title = section.get("Header_Title__c") or section.get("Title__c")
            yield "section", title, str(page.get("Page_Label__c")), f"pages[{p}].sections[{s}]", section
            for f, field in enumerate(section.get("fields") or []):
                yield ("question", field.get("label"), f"{page.get('Page_Label__c')}, {title}",
                       f"field[{field['source_id']}]" if field.get("source_id") else f"pages[{p}].sections[{s}].fields[{f}]", field)


def addressed(plan: dict, edits: list) -> list:
    """The same edits, each at its address in the plan. One that names nothing on the form, or two things, is said with what there is."""
    out, wrong = [], []
    for n, edit in enumerate(edits, 1):
        if isinstance(edit, dict) and "at" in edit:
            out.append(edit)
            continue
        kind = next((k for k in SETS if isinstance(edit, dict) and k in edit), None)
        sets = {k: v for k, v in edit.items() if k not in (kind, "in")} if kind else {}
        if not sets or set(sets) - set(SETS[kind]):
            wrong.append(f"Edit {n} is no edit of these shapes, or of an address below:\n{SHAPE}")
            continue
        if kind == "form":
            out += [{"at": f"template.{SETS[kind][k]}", "set": v} for k, v in sets.items()]
            continue
        found = [x for x in _parts(plan) if x[0] == kind and _same(x[1], edit[kind]) and (not edit.get("in") or set(changefind.words(edit["in"])) <= set(changefind.words(x[2])))]
        if len(found) != 1:
            wrong.append(f"{len(found) or 'No'} {kind}{'' if len(found) == 1 else 's'} called \"{edit[kind]}\"" + (
                ": " + "; ".join(f"one in {x[2]}, {x[3]}" for x in found) + ". Ask which they mean, unless their words say it; then add \"in\": \"<its section>\" to the edit" if found else ""))
            continue
        _, _, _, at, there = found[0]
        for k, v in sets.items():
            key = "Title__c" if (kind, k) == ("section", "title") and not there.get("Header_Title__c") else SETS[kind][k]
            out.append({"at": f"{at}.{key}", "set": v})
    if wrong:
        raise ToFix("\n".join(wrong))
    return out


# ---------------------------------------------------------------- what is so already
SAID = {"required": "becomes", "help": "help text", "options": "choice", "label": "label"}  # how the list of what changes names each setting of a question


def already(plan: dict, edits: list) -> list:
    """[{"line", "of", "as"}] for each edit that asks for what the form has: a chat had to say that by itself (issue 761). edits: addressed."""
    parts, out = {x[3]: x for x in _parts(plan)}, []
    for edit in edits:
        at, _, key = str(edit.get("at") or "").rpartition(".") if isinstance(edit, dict) and "set" in edit else ("", "", "")
        kind, name, _, _, there = parts.get(at) or (("form", "", "", at, plan.get("template") or {}) if at == "template" else (None,) * 5)
        called = {v: k for k, v in SETS.get(kind, {}).items()}.get(key)
        if not called or there.get(key) != edit["set"] and not (key == "required" and bool(there.get(key)) == bool(edit["set"])):
            continue
        what = {"question": f'The question "{name}"', "section": f'The section "{name}"', "page": f'The page "{name}"', "form": "The form"}[kind]
        has = f"is {'required' if edit['set'] else 'optional'} already" if key == "required" else f"has that {'title' if called == 'title' else {'help': 'help text', 'options': 'list of choices', 'button': 'button label', 'thank_you': 'thank-you message'}.get(called, called)} already"
        out.append({"line": f"{what} {has}, so that part needs no change.", "of": name, "as": SAID.get(called, "")})
    return out


def still(rows: list, ask: str) -> list[str]:
    """Those lines, but none about what the question lists as a change after all: somebody changed it in the org since."""
    changes = [x for x in ask.split("\n") if x.startswith("- ") and " of " in x or x.startswith("- The form itself")]
    return [" ".join(r["line"] for r in rows if not any((not r["of"] or f'"{r["of"]}"' in x or r["of"] in x) and r["as"] in x for x in changes))] if rows else []
