"""A change writes what the person's ask names, and nothing else (issue 779).

An update writes the form as its design has it. The design and the live form are never quite the same: somebody changed a section in Salesforce, a newer version of this plugin writes a section's internal
label another way, the canvas was drawn before an email had its name. So a change of one question wrote five sections, and put an administrator's edits back. Three things are held beside each other here:
the design before the ask, the design with it, and the record as the org has it. What the first two say alike was not asked for, and stays as the org has it.

    begin      the design before the ask and what the ask names, kept until the change is in the org (`over`)
    of         those two, for this plan
    baseline   {a record's Id: what the design before the ask would write on it}, made by the same code that makes the real one
    narrow     the requests with only what was asked in them, and the ones as they were
    apart      what the live form says otherwise and this leaves alone, for the one place where the question lists it
    merged     a section's stored form with the ask's changes on it, one by one

What cannot be told apart for sure (two questions on one field on one side only, a section that changes its kind) is written whole, as before, and the question lists each thing it changes.
Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import copy
import functools
import json
import pathlib
import re

import asbuilt
import changecanvas
import chatbuild as cb
import componentnow
import formchange
import onequestion
import rulelogic
import settingwords
from changewords import later

N = cb.N
FILE = "change-asked.json"  # beside plan.json
OFFERED = "change-copy-offered.json"  # beside it: what was asked of a shared question, and the design before the copy
HEAD = "Different on your live form, and not changed (from what its design has to what is live):"
# A section's form carries names of its own, which show in Form Builder's lists and nowhere on the form: an older one stays (issue 779: four sections were written for that alone)
INTERNAL = {"Label", "Description", "Folder", "Tags", "QualifiedApiName", "DeveloperName", "CategoryTag", "Id", "_Id", "Has_Submission_Map"}
KEEP = {"source_id", "component", "field", "object", "key", "control", "variant"}  # which question it is, not what it says


class Unsure(Exception):
    """The three cannot be laid beside each other part by part."""


# ---------------------------------------------------------------- what was asked
NEW, OFF, PLACE, HOLDS = "+", "-", "@", "+in"  # what an ask does to a part beside a setting of it: it comes, it goes, it stands elsewhere, something is put in it
WHOLE = {NEW, OFF, PLACE, HOLDS}
HOLDERS = ("sections", "fields")  # what is in them is asks of its own
MENDED = "put_right"  # in the requests file: [record, title] of each rule the plugin puts right beside what was asked
WAY_OUT = "Never send a request of this file by itself, or one of your own: the canvas, the library and the reply would not follow. A part that is not wanted is left out before the yes: changeform.py <plan> --without \"<its name>\""
SO = "is_so"  # in the requests file: the asks the live form is as already

SWITCHES = {"as_drawn", "Enable_New_Action__c", "Enable_Delete_Action__c", "Enable_Edit_Action__c"}  # on where the design says nothing (fieldmap.OWN_BOX, repeating.row_defaults)


def _parts(plan: dict):
    """((what it is, how it is known), the part, its addresses). A name that several parts share, as the questions the design adds all have one source_id, names none of them: such a part goes by where it
    is (issue 779: "Printed name" was asked for, and its answer was read from "Signature"). A page is known by the first section only it has, and never by its number, which another page put before it
    changes; so is a section with no component of its own, by its place among those of its page."""
    pages = plan.get("pages") or []
    sections = [s for p in pages for s in p.get("sections") or []]
    ids, of = [f.get("source_id") for s in sections for f in s.get("fields") or []], [s.get("component") for s in sections]
    on = lambda x: (x[0].get("field"), x[1].get("component"))  # noqa: E731
    every, called = [on((f, s)) for s in sections for f in s.get("fields") or []], [p.get("Page_Label__c") for p in pages]
    alone = lambda s: bool(s.get("component")) and of.count(s["component"]) == 1  # noqa: E731
    yield ("form", ""), plan.get("template") or {}, ("template",)
    for p, page in enumerate(pages):
        label, first = page.get("Page_Label__c"), next((s["component"] for s in page.get("sections") or [] if alone(s)), None)
        this, n = f"with {first}" if first else f"called {label}" if label and called.count(label) == 1 else str(p), 0
        yield ("page", this), page, (f"pages[{p}]",)
        for s, section in enumerate(page.get("sections") or []):
            n += not alone(section)
            here = section["component"] if alone(section) else f"{this}.{n}"
            yield ("section", here), section, (f"pages[{p}].sections[{s}]",)
            for f, field in enumerate(section.get("fields") or []):
                own, at = field.get("source_id") and ids.count(field["source_id"]) == 1, f"pages[{p}].sections[{s}].fields[{f}]"
                known = field["source_id"] if own else "/".join(map(str, on((field, section)))) if field.get("field") and every.count(on((field, section))) == 1 else f"{here}.{f}"
                yield ("question", known), field, (f"field[{field['source_id']}]", at) if own else (at,)


def _form(plan: dict) -> str:
    return str((plan.get("build") or {}).get("template_id") or "")[:15]


def _file(plan_path) -> pathlib.Path:
    return pathlib.Path(plan_path).resolve().parent / FILE


def _keep(plan_path, kept: dict) -> None:
    _file(plan_path).write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")


def _places(plan: dict) -> dict:
    """{a part: (what holds it, its place there)}"""
    known = {id(part): name for name, part, _ in _parts(plan)}
    out = {}
    for page in plan.get("pages") or []:
        out[known[id(page)]] = (("form", ""), [known[id(x)] for x in plan["pages"]])
        for s in page.get("sections") or []:
            out[known[id(s)]] = (known[id(page)], [known[id(x)] for x in page["sections"]])
            out.update({known[id(f)]: (known[id(s)], [known[id(x)] for x in s["fields"]]) for f in s.get("fields") or []})
    return out


def _between(before: dict, after: dict) -> list:
    """What makes the second design of the first, as asks: each setting that differs, each part that came, went or moved, whatever kind of edit did it (issue 779: only `set` counted, so a question that was
    added stood on the list without its rule, and its section, drawn and never built, was not missed)."""
    a, b, was, now = {k: p for k, p, _ in _parts(before)}, {k: p for k, p, _ in _parts(after)}, _places(before), _places(after)
    out = [[*known, OFF] for known in a if known not in b]
    for known, part in b.items():
        if known not in a:
            out.append([*known, NEW])
            continue
        out += [[*known, key] for key in dict.fromkeys((*a[known], *part)) if key not in HOLDERS and a[known].get(key) != part.get(key)]
        if known in now and (was[known][0] != now[known][0] or [x for x in was[known][1] if x in now[known][1]] != [x for x in now[known][1] if x in was[known][1]]):
            out.append([*known, PLACE])
    kinds = [{c.get("key"): c for c in p.get("components") or [] if c.get("key")} for p in (before, after)]
    return out + [["section", key, "its component"] for key, c in kinds[1].items() if key in kinds[0] and c != kinds[0][key] and ("section", key) in b]


def recorded(plan_path, before: dict, edits: list, typed: list | None = None) -> list:
    """[[an edit as it was asked, its asks]], in their order. typed: the edits before each new question in them was worked out (new_question.py), which comes after the others."""
    apply, native = __import__("orgdesign").design("edits").apply, __import__("orgdesign").design("changes").native  # a move and a rule are said in a word, as the draw takes them
    news, out, plan = [x for x in typed or [] if later(x)], [], before
    for edit in edits[:len(edits) if not news else sum(not later(x) for x in typed)]:
        after, at = apply(plan, native(plan, [edit], pathlib.Path(plan_path).resolve().parent))[0], {a: known for known, _, addresses in _parts(plan) for a in addresses}
        holder, _, key = str(edit.get("at") or "").rpartition(".")
        asks = [[*at[holder], key]] if "set" in edit and holder in at and key not in HOLDERS else []  # a setting that is so in the design already may be otherwise in the org
        out.append([edit, [*asks, *(x for x in _between(plan, after) if x not in asks)]])
        plan = after
    if news:
        after = apply(before, edits)[0]
        parts, at = {k: p for k, p, _ in _parts(after)}, {a: known for known, _, addresses in _parts(plan) for a in addresses}
        rest = _between(plan, after)
        for edit in news:
            if "add" in edit:
                mine = [x for x in rest if x[0] == "question" and x[2] == NEW and parts[tuple(x[:2])].get("label") == edit["add"].get("label")]
                out.append([edit, [[*at[edit["section"]], HOLDS], *mine]])
                continue
            page = next((p for p in after["pages"] if edit.get("new_page") and p.get("Page_Label__c") == str(edit["new_page"]).strip()), {})
            its = [id(x) for x in (page, *(y for s in page.get("sections") or [] for y in (s, *(s.get("fields") or []))))]
            out.append([edit, [x for x in rest if (x[2] == NEW and id(parts[tuple(x[:2])]) in its if page else x[2] == PLACE and x[0] == "page")]])
        out[-1][1] += [x for x in rest if not any(x in asks for _, asks in out)]
    return out


def begin(plan_path, before: dict, edits: list, typed: list | None = None) -> None:
    """edits: addressed. What was asked is kept until the change is over, whatever of it was written by then: after a stop part way, the rest is still what they asked for (issue 779). An edit that cannot be
    applied is no ask: the draw says so, and changes nothing."""
    kept = changecanvas._json(_file(plan_path))
    if not kept.get("asks") or _form(kept.get("plan") or {}) != _form(before):
        kept = {**{k: kept[k] for k in ("declined", "leave") if k in kept}, "plan": before, "asks": []}
    try:
        new = recorded(plan_path, before, edits, typed)
    except ValueError:
        return
    kept["edits"] = [*(kept.get("edits") or []), *new]
    kept["asks"] += [x for _, asks in new for x in asks if x not in kept["asks"]]
    _keep(plan_path, kept)


def _set_back(plan_path, plan: dict, kept: dict) -> None:
    """The design as it was before what was asked, with the build's own record as it is now."""
    path = pathlib.Path(plan_path)
    now = changecanvas._json(path)
    path.write_text(json.dumps({**plan, **{k: now[k] for k in ("build", "canvas_url") if k in now}}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    _keep(plan_path, {**kept, "plan": plan, "asks": [], "edits": []})


def dropped(plan_path, requests: dict, at_the_no: bool = False) -> bool:
    """After a no to the change: the design is what it was before it, so the next ask does not carry it again. Once for each no, at the no itself, and the next ask says so once. requests: the file whose question had it."""
    kept, asked = changecanvas._json(_file(plan_path)), (requests.get("question") or {}).get("id")
    if not at_the_no and requests.get("declined") and kept.get("declined") == asked and kept.get("not_said"):
        _keep(plan_path, {k: v for k, v in kept.items() if k != "not_said"})
        return True
    if not requests.get("declined") or kept.get("declined") == asked or not kept.get("asks") or not kept.get("plan"):
        return False
    _set_back(plan_path, kept["plan"], {**_left(kept), "declined": asked, **({"not_said": True} if at_the_no else {})})
    return True


def without_those(plan_path, asks: list) -> list | None:
    """Their no to what a part of the change needs (`_needs`): the design as before the change, and the edits that are left to make again, in their order. None: one of them would name another part by now, so
    they are asked for again."""
    kept = changecanvas._json(_file(plan_path))
    out, left = [tuple(x) for x in asks], []
    for edit, its in kept.get("edits") or []:
        came = {x[:2] for x in out if x[2] == NEW}
        (out.extend(map(tuple, its)) if any(tuple(x) in out or tuple(x[:2]) in came for x in its) else left.append([edit, its]))
    plain = [e for e, _ in left if not later(e)]
    try:
        same = [its for _, its in recorded(plan_path, kept["plan"], plain)] == [its for e, its in left if not later(e)]
        at = {a: known for known, _, addresses in _parts(kept["plan"]) for a in addresses}
        same = same and all([*at.get(e["section"], ()), HOLDS] in its for e, its in left if "add" in e)
    except (ValueError, KeyError):
        same = False
    _set_back(plan_path, kept["plan"], {k: kept[k] for k in ("also", "declined", "leave") if k in kept})
    return [e for e, _ in left] if same else None


def touches(plan_path, plan: dict, edits: list, asks: list) -> bool:
    """Whether these edits are about the very parts those asks are on: then they put them right, and nothing is taken out for them."""
    try:
        return any(x[:2] in [a[:2] for a in asks] for _, its in recorded(plan_path, plan, [e for e in edits if not later(e)]) for x in its)
    except ValueError:
        return True


def as_edits(plan_path, plan: dict) -> list:
    """Each setting this change named so far, in every command of it, as the design has it now, with its ask."""
    asks = [tuple(x) for x in changecanvas._json(_file(plan_path)).get("asks") or []]
    return [{"at": f"{addresses[0]}.{key}", "set": part.get(key), "ask": [*known, key]} for known, part, addresses in _parts(plan) for *who, key in asks if tuple(who) == known and key not in WHOLE]


def written(plan_path) -> None:
    """All of it is in the org, as designed: the design as it is now is what the next ask is held to. A copy of a shared component is this form's own from here: what is done to the component later
    neither reaches the form nor holds it (issue 779: every later ask was held to what the component asked when the copy was offered)."""
    path = pathlib.Path(str(plan_path or "")).resolve()
    now = changecanvas._json(path) if plan_path and path.is_file() else {}
    if any(isinstance(c, dict) and c.get("copied_from") for c in now.get("components") or []):
        path.write_text(json.dumps({**now, "components": [{k: v for k, v in c.items() if k != "copied_from"} for c in now["components"]]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if now:
        (path.parent / OFFERED).unlink(missing_ok=True)
    if plan_path and path.is_file() and (path.parent / FILE).is_file():
        _keep(path, {**_left(changecanvas._json(path.parent / FILE)), "plan": changecanvas._json(path), "asks": []})


def build_too(plan_path, parts: list) -> None:
    """Their yes to what a change needs and the live form lacks: it is asked for from here on."""
    if kept := changecanvas._json(_file(plan_path)):
        _keep(plan_path, {**kept, "also": [*(kept.get("also") or []), *(p for p in parts if p not in (kept.get("also") or []))]})


def _names(name: str) -> set:
    """What a part may be called by a name as the question's list has it: all of it, what it has in quotes, or the last of the places it says."""
    said = re.sub(r"\bpage (\d+) of \d+", r"page \1", re.sub(r" \(section [^)]*\)", "", " ".join(name.split()).casefold())).strip(" :.")
    return {said, *re.findall(r'"([^"]+)"', said), said.rsplit(", ", 1)[-1]} - {""}


def repairs(state: dict) -> list:
    """(its record, where it is by its last name, the questions it is on) of each rule the plugin puts right beside what was asked."""
    out = []
    for record, title in state.get(MENDED) or []:
        place = re.sub(r" \(section [^)]*\)", "", title)
        on = [q for x in state.get("updated") or [] if x.startswith(f"- {place}: ") for bit in x.split("; ") if rulelogic.RIGHTS in bit for q in re.findall(r'"([^"]+)"', bit)]
        out.append((record, place.rsplit(", ", 1)[-1], on))
    return out


def on_the_list(state: dict) -> list[str]:
    """What each part of a change is called, for the command that leaves one out: what the plugin put right, then what was asked."""
    plan_path, names = state["plan"], [x for _, place, on in repairs(state) for x in (*on, place)]
    kept, now = changecanvas._json(_file(plan_path)), changecanvas._json(pathlib.Path(plan_path))
    parts = {known: part for plan in (kept.get("plan") or {}, now) for known, part, _ in _parts(plan)}
    for *who, key in (x for _, its in kept.get("edits") or [] for x in its if x[2] not in (PLACE, HOLDS)):
        part = parts.get(tuple(who)) or {}
        names.append(settingwords.called(key) if who[0] == "form" else str(part.get("label") or part.get("Header_Title__c") or part.get("Title__c") or part.get("Page_Label__c") or ""))
    names += [str(e.get("page")) for e, _ in kept.get("edits") or [] if e.get("page")]
    return [x for x in dict.fromkeys(names) if x]


def meant(state: dict, words: str) -> str | None:
    """None for a build that is no change asked with changeform.py. The part of the change an answer names ("yes, but leave the garden address rule alone"), or the ones there are to pick from. It writes a command, and decides nothing."""
    of = lambda x: set(re.findall(r"\w+", x.casefold()))  # noqa: E731
    if not state.get("plan") or not changecanvas._json(_file(state["plan"])).get("edits"):
        return None
    names = on_the_list(state)
    said = [x for x in names if of(x) and of(x) <= of(words)]
    said = [x for x in said if not any(of(x) < of(y) for y in said)]
    return f'"{said[0]}"' if len(said) == 1 else f'"<its name: {", ".join(names[:8])}>"'


def leave(plan_path, name: str, state: dict) -> bool:
    """A rule the plugin puts right with this change, named by the person as one to leave as it is on the form."""
    kept = changecanvas._json(_file(plan_path))
    said = _names(name) | {_bare_name(name)}
    records = [record for record, place, on in repairs(state) if said & {x.casefold() for x in (place, *on)} and record not in (kept.get("leave") or [])]
    if records:
        _keep(plan_path, {**kept, "leave": [*(kept.get("leave") or []), *records]})
    return bool(records)


def _bare_name(name: str) -> str:
    """"the rule of Garden address" and "the Garden address rule" are both said of Garden address."""
    return re.sub(r"^(?:the )?(?:rule (?:of|on|for) )?(?:the )?|(?: rule)$", "", " ".join(name.split()).casefold())


def _left(kept: dict) -> dict:
    """What they said to leave as it is stays so for as long as this chat goes on, whatever becomes of the change it was said in."""
    return {"leave": kept["leave"]} if kept.get("leave") else {}


def about(plan_path, name: str) -> list:
    """What was asked in this change of the parts of that name: the page, section or question it says."""
    kept, said = changecanvas._json(_file(plan_path)), _names(name)
    form = lambda plan: plan.get("template") or {}  # noqa: E731
    was, now = form(kept.get("plan") or {}), form(changecanvas._json(pathlib.Path(plan_path)))
    settings = [x for _, its in kept.get("edits") or [] for x in its if x[0] == "form" and _is_called(said, x[2], was.get(x[2]), now.get(x[2]))]
    called = {known for plan in (kept.get("plan") or {}, changecanvas._json(pathlib.Path(plan_path))) for known, part, _ in _parts(plan)
              if said & {str(part.get(k) or "").strip().casefold() for k in ("label", "Header_Title__c", "Title__c", "Page_Label__c")}}
    return settings or [x for _, its in kept.get("edits") or [] for x in its if tuple(x[:2]) in called]


def _is_called(said: set, key: str, *values) -> bool:
    """Whether a setting of the form is meant: by what the question calls it, by its own name or a part of that ("the submit button"), or by its words before or after."""
    words = lambda x: set(re.findall(r"\w+", x.casefold())) - {"the", "its", "a", "of", "form"}  # noqa: E731
    names = [words(settingwords.called(key)), words(settingwords.spaced(settingwords.bare(key)))]
    return any(x in [str(v or "").strip().casefold() for v in values] or (of := words(x)) and any(of <= those for those in names) for x in said)


def over(plan_path) -> None:
    if left := _left(changecanvas._json(_file(plan_path))):
        _keep(plan_path, left)
    else:
        _file(plan_path).unlink(missing_ok=True)


def design_before(plan: dict, folder) -> dict | None:
    """The design as it was before the ask, while no other build of this form was made since."""
    kept = changecanvas._json(pathlib.Path(folder) / FILE)
    return without(kept["plan"], kept.get("also") or []) if kept.get("plan") and _form(plan) and _form(kept["plan"]) == _form(plan) else None


def of(plan: dict, folder) -> dict | None:
    """The design before the ask, with everything the ask names made another: a part that is to be so, and is in the design, is still written where the org has it otherwise."""
    before = design_before(plan, folder)
    if before is None:
        return None
    before = without(copy.deepcopy(before), HELD or [])
    asks = {tuple(x) for x in changecanvas._json(pathlib.Path(folder) / FILE).get("asks") or []}
    now = {known: part for known, part, _ in _parts(plan)}
    for known, part, _ in list(_parts(before)):
        for *who, key in asks:
            if tuple(who) == known and key in SWITCHES and known in now and part.get(key) is None:
                part[key] = not now[known].get(key)  # the design said nothing, and is built as the design says now: only the live form has it otherwise (issue 810)
            elif tuple(who) == known and key not in KEEP | WHOLE and known in now and _alike(now[known].get(key), part.get(key)):
                _otherwise(before, part, key)
    before["build"] = copy.deepcopy(plan.get("build") or {})
    return before


def _alike(a, b) -> bool:
    return a == b or a in (None, "", [], {}) and b in (None, "", [], {})


def _otherwise(plan: dict, part: dict, key: str) -> None:
    """The setting as something it is not: none where there is one, one where there is none, so that what they asked for is written wherever the org has it otherwise."""
    value = part.get(key)
    if key == "required" or isinstance(value, bool):
        part[key] = not value
    elif key == "condition" and not value:
        other = next((f for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if f.get("field") and f is not part and not any(f is x for x in part.get("fields") or [])), None)
        if other:
            part[key] = {"label": "before", "object": other.get("object") or "Form_Submission__c", "mode": "showWhen", "type": "AND", "conditions": [{"field": other["field"], "operator": "==", "value": "before"}]}
    elif isinstance(value, list) and value:
        part[key] = value[:-1]
    elif isinstance(value, dict) and value:
        part.pop(key)
    elif isinstance(value, str) or key.endswith("__c") or key in ("label", "help"):
        part[key] = f"{value or ''} (before)".strip()


def emptied(plan: dict, folder, left_out, ids: dict, empty: dict, texts: dict, requests: list) -> None:
    """A text they asked to take off is taken off, whoever wrote it: the rule that keeps a text the design does not have is for one nobody spoke of. empty, texts: chatbuild.what_becomes, changed here."""
    asks, steps = [tuple(x) for x in changecanvas._json(pathlib.Path(folder) / FILE).get("asks") or []], {id(plan.get("template")): "template"}
    for n, page in enumerate(plan.get("pages") or [], 1):
        steps[id(page)] = f"page:{n}"
        steps.update({id(s): f"page:{n}/section:{m}" for m, s in enumerate([s for k, s in enumerate(page.get("sections") or [], 1) if f"p{n}.s{k}" not in left_out], 1)})
    by_step = {r["step"]: r for r in requests if r["kind"] == "update" and r.get("object") in cb.TEXTS}
    for known, part, _ in _parts(plan):
        step = steps.get(id(part))
        for *who, key in asks if step in by_step and step in ids else ():
            if tuple(who) == known and key in cb.TEXTS[by_step[step]["object"]] and cb.blank(part.get(key)):
                empty.setdefault(ids[step], set()).add(key)
                line = f"{cb.title(by_step[step])}: its {cb.named_plainly(key)}"
                for kind in ("changed", "unsaid"):
                    texts[kind] = [x for x in texts[kind] if x != line]


def _so_already(build, run, settings: dict, facts: dict, plan: dict, whole: list, ids: dict, rows: list, folder) -> list:
    """The asks the live form is as already, each held to its record: the design with that one setting otherwise is what this one is compared with, and all that differs is what the org has (issue 779: the
    design was compared with the edit, and a line somebody had written over in Salesforce was "there already")."""
    out, held, now = [], cb.held_rows(rows), {known: part for known, part, _ in _parts(plan)}
    for ask in changecanvas._json(pathlib.Path(folder) / FILE).get("asks") or []:
        if ask[2] in KEEP | WHOLE or tuple(ask[:2]) not in now:
            continue
        other = copy.deepcopy(plan)
        _otherwise(other, next(part for known, part, _ in _parts(other) if known == tuple(ask[:2])), ask[2])
        of = baseline(build, other, run, settings, facts)
        sent = [(r, cb.fill(r["body"], ids), cb.row_of(held, ids[r["step"]])) for r in narrow(whole, ids, rows, of[0]) if r["kind"] == "update" and not r.get("fix") and r["body"] and str(ids.get(r["step"]))[:15] in of[0]] if of else []
        if sent and all(k in row and cb.same_field(r["object"], k, v, row[k]) for r, body, row in sent for k, v in body.items()):
            out.append(ask)
    return out


def same_message(before: dict | None, plan: dict) -> bool:
    """Whether the ask leaves the thank-you message, and whether an email goes out, as they were: then nothing about them is news."""
    said = lambda p: [(p.get("template") or {}).get(k) for k in ("Confirmation_Page_Message__c", "Send_Confirmation__c")]  # noqa: E731
    return before is not None and said(before) == said(plan)


# ---------------------------------------------------------------- what the design has and the live form does not
HELD: list | None = None  # the parts left out of the second pass


class Unbuilt(Exception):
    """parts: [["question" | "section" | "page", how it is known]], drawn and never built. needs: what is asked and cannot be without some of them, or None."""

    def __init__(self, parts: list, needs: dict | None):
        super().__init__("not on the live form")
        self.parts, self.needs = parts, needs


def _reads(rule) -> set:
    return {formchange.plain_field(str(c.get("field")), None) for c in (rule or {}).get("conditions") or [] if isinstance(c, dict) and c.get("field")} if isinstance(rule, dict) else set()


def without(plan: dict, parts: list) -> dict:
    """The plan with none of these parts, and with no rule that reads a question of theirs."""
    parts = [tuple(x) for x in parts]
    if not parts:
        return plan
    gone = [part for known, part, _ in _parts(plan) if known in parts]
    is_gone = lambda x: any(x is g for g in gone)  # noqa: E731
    out, left = [], set()
    for page in plan.get("pages") or []:
        kept = []
        for s in page.get("sections") or []:
            fields = [f for f in s.get("fields") or [] if not (is_gone(page) or is_gone(s) or is_gone(f))]
            left |= {formchange.plain_field(str(f.get("field")), None) for f in s.get("fields") or [] if f.get("field") and not any(f is x for x in fields)}
            if not is_gone(s):
                kept.append({**s, "fields": fields} if "fields" in s else s)
        if not is_gone(page):
            out.append({**page, "sections": kept} if "sections" in page else page)
    left -= {formchange.plain_field(str(f.get("field")), None) for p in out for s in p.get("sections") or [] for f in s.get("fields") or [] if f.get("field")}
    bare = lambda x: {k: v for k, v in x.items() if k != "condition" or not _reads(v) & left}  # noqa: E731
    used = {s.get("component") for p in out for s in p.get("sections") or []}
    was = {s.get("component") for p in plan.get("pages") or [] for s in p.get("sections") or []}
    return {**plan, "pages": [bare({**p, **({"sections": [bare({**s, **({"fields": [bare(f) for f in s["fields"]]} if s.get("fields") else {})}) for s in p["sections"]]} if p.get("sections") else {})}) for p in out],
            **({"components": [c for c in plan["components"] if c.get("key") in used or c.get("key") not in was]} if plan.get("components") else {})}


def _unbuilt(before: dict, whole: list, ids: dict, rows: list, mine: dict, run, namespace: str | None) -> list:
    """The parts of the design before the ask that the live form does not have. whole: that design's own requests; mine: {a request's step: what is written there}."""
    steps, held, out = {}, cb.held_rows(rows), []
    components = {c.get("key"): c for c in before.get("components") or []}
    known = {id(part): name for name, part, _ in _parts(before)}
    for n, page in enumerate(before.get("pages") or [], 1):
        steps[f"page:{n}"] = (page, None)
        for m, section in enumerate([s for k, s in enumerate(page.get("sections") or [], 1) if f"p{n}.s{k}" not in run.parts_left_out], 1):
            steps[f"page:{n}/section:{m}"] = (page, section)
    for r in whole:
        page, section = steps.get(r["step"]) or (None, None)
        if page is None:
            continue
        part = section or page
        if r["kind"] == "create" or r["step"] not in ids:
            if known[id(page)] not in out:
                out.append(known[id(part)])
            continue
        live, was = cb.row_of(held, ids[r["step"]]).get(formchange.FORM), mine.get(r["step"], {}).get(formchange.FORM)
        if section and not cb.blank(live) and not cb.blank(was):
            missing = formchange.asked_on(was, namespace) - formchange.asked_on(live, namespace)
            out += [known[id(f)] for f in section.get("fields") or [] if f.get("field") and asbuilt._asked(f, section, components, run.written_as, namespace) in missing]
    return [list(x) for x in out]


def _titled(plan: dict, part: tuple) -> tuple[str, str]:
    """(where it is, what it is), as the person knows them."""
    pages = plan.get("pages") or []
    for n, page in enumerate(pages, 1):
        here = f"Page {n} of {len(pages)}, {page.get('Page_Label__c')}"
        asks = lambda s: ", ".join(f'"{f.get("label") or f.get("field")}"' for f in s.get("fields") or [])  # noqa: E731
        for known, one, _ in _parts(plan):
            if known != part:
                continue
            if one is page:
                return here, "the whole page, with " + (", ".join(x for s in page.get("sections") or [] if (x := asks(s))) or "no question")
            for s in page.get("sections") or []:
                title = s.get("Header_Title__c") or s.get("Title__c") or "a section"
                if one is s:
                    return here, f'the section "{title}"' + (f", which asks {asks(s)}" if asks(s) else "")
                if any(one is f for f in s.get("fields") or []):
                    return f"{here}, {title}", f'the question "{one.get("label") or one.get("field")}"'
    return "The form", "a part of it"


def _needs(plan: dict, folder, parts: list) -> dict | None:
    """What the ask names, reads or stands in of these parts: {"text": the one question, "parts": what a yes to it builds too, "asks": what a no takes out}."""
    asks = [tuple(x) for x in changecanvas._json(pathlib.Path(folder) / FILE).get("asks") or []]
    parts, wanted, why, theirs = [tuple(x) for x in parts], [], [], []
    by_known = {known: part for known, part, _ in _parts(plan)}
    called = lambda x: f'"{x.get("label") or x.get("Header_Title__c") or x.get("Title__c") or x.get("Page_Label__c")}"'  # noqa: E731
    inside: dict = {}  # a question's field: the part that brings it
    for known in parts:
        part = by_known.get(known) or {}
        fields = [part] if known[0] == "question" else [f for s in ([part] if known[0] == "section" else part.get("sections") or []) for f in s.get("fields") or []]
        for f in fields:
            inside.setdefault(formchange.plain_field(str(f.get("field")), None), (known, f))
        for name, one in by_known.items():
            if one is part or any(one is f for f in fields) or known[0] == "page" and any(one is s for s in part.get("sections") or []):
                if mine := [a for a in asks if a[:2] == name]:
                    wanted += [known] * (known not in wanted)
                    theirs += mine
                    why.append(f"What you asked to {'add is in' if any(a[2] in (NEW, HOLDS) for a in mine) else 'change is on'} {_titled(plan, known)[1]}, which is in the design and not on your live form")
    for *who, key in asks:
        one = by_known.get(tuple(who)) or {}
        for field in sorted(_reads(one.get("condition"))) if key in ("condition", NEW, PLACE) else []:
            if field in inside:
                known, asked = inside[field]
                wanted += [known] * (known not in wanted)
                theirs.append((*who, key))
                why.append(f'The rule for when {called(one)} shows reads the question "{asked.get("label") or asked.get("field")}", which is in the design and not on your live form')
    if not wanted:
        return None
    too = "; ".join(f"{what} ({where})" for where, what in (_titled(plan, x) for x in wanted))
    return {"text": onequestion.put(["I wrote nothing yet.", *(f"{x}." for x in dict.fromkeys(why)), f"Without it this {'part of the change' if any(a not in theirs for a in asks) else 'change'} cannot work. It needs {too}."],
                                    "build", "that too, in the same change")["text"],
            "parts": [list(x) for x in wanted], "asks": [list(x) for x in dict.fromkeys(theirs)]}


def as_live(build):
    """buildtemplate.build, of the design as far as the live form has it: what was drawn and never built is neither made nor asked about by a change that does not name it (issue 779)."""
    @functools.wraps(build)
    def run(plan, *args, **more):
        global HELD
        try:
            return build(plan, *args, **more)
        except componentnow.Moved as other:
            return {"build_mode": "records", "component_moved": str(other), "next": "nothing is written: the copy is offered again, of what the component asks now"}
        except Unbuilt as found:
            if found.needs:
                return {"build_mode": "records", "needs": found.needs, "next": "nothing is written: say needs, and end the turn"}
            HELD = found.parts
            try:
                return run({**without(copy.deepcopy(plan), HELD), "build": plan.setdefault("build", {})}, *args, **more)
            finally:
                HELD = None
    return run


# ---------------------------------------------------------------- the same build, of the design before
LEARNED = ("kinds", "designs", "untagged", "prefill_state", "picklist_values", "picklists_read", "banner_there", "parts_missing", "parts_left_out", "long_text", "payment_waits", "pending")  # what a run learned from the org


def like(run, other) -> None:
    for name in LEARNED:
        setattr(run, name, copy.copy(getattr(other, name)))


def baseline(build, before: dict, run, settings: dict, facts: dict) -> tuple | None:
    """({a record: what that design says of it}, its requests by step, those requests, the Ids). build: buildtemplate.build. None when the design before cannot be built as it was: then the whole of the new one is compared, as before."""
    unknown, known, template_id = list(run.names.unknown), facts["known"], before["build"]["template_id"]
    try:
        with contextlib.redirect_stdout(None):
            template, pages, sections = build(before, None, dry_run=True, chat={}, settings={**settings, "as_before": (run, copy.deepcopy({k: v for k, v in facts.items() if k != "existing"}))})
    except cb.BuildError:
        return None
    finally:
        run.names.unknown[:] = unknown
    by_page = [(page, [record for key, record in sections if key == page[N + "ExternalId__c"]]) for page in pages]
    requests, ids, _ = cb.build_requests({k: v for k, v in template.items() if not k.startswith(N) or k in known[cb.TEMPLATE]}, by_page, known, {"template": template_id}, facts["existing"], plan=before)
    filled = {r["step"]: cb.fill(r["body"], ids) for r in requests if r["kind"] == "update" and not r.get("fix") and r["step"] in ids}
    return {str(ids[step])[:15]: body for step, body in filled.items()}, filled, [r for r in requests if r["kind"] != "read" and not r.get("fix")], ids


# ---------------------------------------------------------------- a section's form, part by part
def _plain(value):
    return formchange._plain(value, formchange._made_up(value))


def _key(node: dict, bare: str) -> str | None:
    return next((k for k in node if cb.bare_key(k) == bare), None)


def _get(node: dict, bare: str):
    key = _key(node, bare)
    return node[key] if key else None


def _open(value) -> dict:
    found = cb.opened_json(value)
    if not isinstance(found, dict):
        raise Unsure
    return found


def _three(live, was, now, skip=()):
    """`live` with what differs between `was` and `now` on it. JSON kept as text stays text."""
    a, b, c = (cb.opened_json(x) for x in (live, was, now))
    if _plain(b) == _plain(c):
        return live
    if not all(isinstance(x, dict) for x in (a, b, c)):
        return now
    out = dict(a)
    for bare in dict.fromkeys(cb.bare_key(k) for k in (*b, *c)):
        if bare in skip or _plain(_get(b, bare)) == _plain(_get(c, bare)):
            continue
        mine, its = _key(out, bare), _key(c, bare)
        if its is None:
            out.pop(mine, None)
        elif mine is None or _key(b, bare) is None:
            out.pop(mine, None)
            out[mine or its] = c[its]
        else:
            out[mine] = _three(out[mine], _get(b, bare), c[its])
    return json.dumps(out, ensure_ascii=False, separators=(",", ":")) if isinstance(live, str) else out


def _named(fields: list) -> dict:
    """{(the field, which of those on that field): the question}, in their order."""
    out: dict = {}
    for q in fields:
        name, n = formchange._field(q), 1
        while (name, n) in out:
            n += 1
        out[(name, n)] = q
    return out


class _Rules:
    """The rules of the three forms. A part keeps the org's own rule while the ask leaves it alone, and else takes the new one whole."""

    def __init__(self, live: dict, was: dict, now: dict):
        self.of = [{str(_get(r, "QualifiedApiName")): r for r in _get(form, "conditionalLogic") or [] if isinstance(r, dict)} for form in (live, was, now)]
        self.out, self.gone = dict(self.of[0]), set()

    def _rule(self, side: int, part: dict):
        name = _get(part, "conditionalLogic")
        rule = self.of[side].get(str(name)) if isinstance(name, str) else name
        return {k: v for k, v in _plain(rule).items() if k not in formchange.NO_NEWS} if isinstance(rule, dict) else None

    def new(self, part: dict) -> dict:
        name = _get(part, "conditionalLogic")
        if isinstance(name, str) and name in self.of[2]:
            self.out[name] = self.of[2][name]
        return part

    def part(self, live: dict, was: dict, now: dict, skip=()) -> dict:
        out = _three(live, was, now, {"conditionalLogic", "QualifiedApiName", "DeveloperName", "position", "fields", *skip})
        if self._rule(1, was) != self._rule(2, now):
            mine, its = _key(out, "conditionalLogic"), _key(now, "conditionalLogic")
            self.gone |= {str(out.pop(mine))} if mine else set()
            if its and now[its]:
                out[mine or its] = now[its]
                self.new(now)
        return out

    def left(self, form: dict) -> list:
        text = json.dumps({k: v for k, v in form.items() if cb.bare_key(k) != "conditionalLogic"}, ensure_ascii=False)
        return [r for name, r in self.out.items() if name not in self.gone or f'"{name}"' in text]


def _questions(live: list, was: list, now: list, rules: _Rules) -> list:
    a, b, c = _named(live), _named(was), _named(now)
    for name in {n for n, _ in (*b, *c)}:  # two questions on one field, and the org has another number of them: which is which is not sure
        many = {sum(k[0] == name for k in x) for x in (a, b)}
        if len(many) > 1 and max(many) > 1:
            raise Unsure
    out: dict = {}
    for key, q in a.items():
        if key in b and key not in c:
            continue  # the ask takes it off
        out[key] = rules.part(q, b.get(key, {}), c[key]) if key in c else q
    order = list(c)
    for key in order:
        if key in out:
            continue
        if key in b:
            if _plain(b[key]) != _plain(c[key]):
                raise Unsure  # the ask changes a question that somebody took off the live form
            continue
        before = next((k for k in reversed(order[:order.index(key)]) if k in out), None)
        rows = list(out.items())
        at = next((i for i, (k, _) in enumerate(rows) if k == before), -1) + 1
        out = dict([*rows[:at], (key, rules.new(c[key])), *rows[at:]])
    both = [k for k in b if k in c]
    if both != [k for k in c if k in b]:  # the ask puts them in another order
        moved = iter([k for k in order if k in out])
        out = {k: out[k] for k in [next(moved) if k in c else k for k in out]}
    return [{**q, **({at: n} if (at := _key(q, "position")) else {})} for n, q in enumerate(out.values(), 1)]


def _shown(value):
    """A section's form without its internal names, for what a person is told of it."""
    form = cb.opened_json(cb.whole_form(value))
    inner = cb.opened_json(form.get("formJsonConfig")) if isinstance(form, dict) else None
    if not isinstance(inner, dict):
        return value
    bare = lambda node: {k: v for k, v in node.items() if cb.bare_key(k) not in INTERNAL - {"QualifiedApiName"}}  # noqa: E731
    return {**form, "formJsonConfig": {k: [bare(s) for s in v] if cb.bare_key(k) == "sections" and isinstance(v, list) else v for k, v in bare(inner).items()}}


def merged(live, was, now):
    """The section's FormConfigJSON__c. Raises Unsure."""
    outer = [_open(x) for x in (live, was, now)]
    if any(x.get("formSelectionMode") != "custom" for x in outer) or len({formchange.plain_object(x.get("object"), None) for x in outer}) != 1:
        raise Unsure
    inner = [_open(x.get("formJsonConfig")) for x in outer]
    rules = _Rules(*inner)
    parts = [_get(x, "sections") for x in inner]
    if not all(isinstance(x, list) for x in parts) or len({len(x) for x in parts}) != 1:
        raise Unsure
    form = _three(*inner, INTERNAL | {"sections", "conditionalLogic"})
    done = []
    for a, b, c in zip(*parts):
        section = rules.part(a, b, c, INTERNAL)
        section[_key(section, "fields") or _key(c, "fields")] = _questions(*((_get(x, "fields") or []) for x in (a, b, c)), rules)
        done.append(section)
    form[_key(form, "sections")] = done
    if _key(form, "conditionalLogic") or rules.out:
        form[_key(form, "conditionalLogic") or _key(inner[2], "conditionalLogic")] = rules.left(form)
    return json.dumps({**outer[0], "formJsonConfig": json.dumps(form, ensure_ascii=False, separators=(",", ":")) if isinstance(outer[0]["formJsonConfig"], str) else form}, ensure_ascii=False)


# ---------------------------------------------------------------- the requests
def narrow(requests: list, ids: dict, rows: list, before: dict | None) -> list:
    """The updates with only what the ask changes in them."""
    if before is None:
        return requests
    held, out = cb.held_rows(rows), []
    for r in requests:
        record = str(ids.get(r["step"]) or "")[:15]
        if r["kind"] != "update" or r.get("fix") or record not in before:
            out.append(r)
            continue
        was, row, body = before[record], cb.row_of(held, ids[r["step"]]), {}
        for key, value in r["body"].items():
            now = cb.fill({key: value}, ids)[key]
            if cb.same_field(r["object"], key, now, was.get(key)) or cb.blank(now) and cb.blank(was.get(key)):
                continue
            if key == formchange.FORM and not cb.blank(now) and not cb.blank(was.get(key)):
                if _plain(cb.whole_form(now)) == _plain(cb.whole_form(was[key])):
                    continue
                with contextlib.suppress(Unsure):
                    value = merged(row.get(key), was[key], now)
            body[key] = value
        out.append({**r, "body": body})
    return out


def _rules_right(live, design):
    """A section's FormConfigJSON__c with the rules of its questions put right, or None when none has to be."""
    try:
        outer = _open(live)
        form, wanted = _open(outer.get("formJsonConfig")), _open(_open(design).get("formJsonConfig"))
    except Unsure:
        return None
    was = _get(form, "conditionalLogic") or []
    now = rulelogic.put_right(was, _get(wanted, "conditionalLogic") or [])
    if now == was:
        return None
    form[_key(form, "conditionalLogic")] = now
    return json.dumps({**outer, "formJsonConfig": json.dumps(form, ensure_ascii=False, separators=(",", ":")) if isinstance(outer["formJsonConfig"], str) else form}, ensure_ascii=False)


def put_right(sent: list, whole: list, ids: dict, rows: list, leave: list) -> list:
    """A rule the org has as designed, in logic the package does not read (a build up to 2.2.118 wrote it so), goes with the change: the question names it (issue 830)."""
    held, by_step, out = cb.held_rows(rows), {r["step"]: r for r in whole}, []
    for r in sent:
        if r["kind"] == "update" and not r.get("fix") and r["step"] in ids and str(ids[r["step"]])[:15] not in leave:
            row, full = cb.row_of(held, ids[r["step"]]), by_step[r["step"]]["body"]
            r = {**r, "body": {**r["body"], **{k: v for k, v in full.items() if k.removeprefix(N) in rulelogic.STORED and rulelogic.mends(row.get(k), v, k)}}}
            if formchange.FORM in full and (form := _rules_right(r["body"].get(formchange.FORM, row.get(formchange.FORM)), full[formchange.FORM])):
                r["body"][formchange.FORM] = form
        out.append(r)
    return out


def requests(build, run, settings: dict, facts: dict, whole: list, ids: dict, rows: list, texts: dict, plan: dict, folder) -> tuple[list, list[str], list[str]]:
    """(what is sent, the question's lines of what is left alone, the records those are on). texts: what the question says it empties, less what is not sent."""
    of = baseline(build, run.asked, run, settings, facts) if getattr(run, "asked", None) else None
    if of is None:
        return whole, [], []
    was, by_step, its, its_ids = of
    if HELD is None and (parts := _unbuilt(run.asked, its, its_ids, rows, by_step, run, facts["check"]["namespace"])):
        raise Unbuilt(parts, _needs(plan, folder, parts))
    asked = narrow(whole, ids, rows, was)
    leave = changecanvas._json(pathlib.Path(folder) / FILE).get("leave") or []
    sent = put_right(asked, whole, ids, rows, leave)
    facts[MENDED] = [[str(ids[r["step"]])[:15], cb.title(r)] for r, before in zip(sent, asked) if r.get("body") != before.get("body")]
    empties = {f"{cb.title(r)}: its {cb.named_plainly(k)}" for r in sent if r["kind"] == "update" for k, v in r["body"].items() if cb.blank(v)}
    for kind in ("emptied", "unsaid_emptied", "unnamed"):
        texts[kind] = [x for x in texts[kind] if x in empties]
    facts[SO] = _so_already(build, run, settings, facts, plan, whole, ids, rows, folder)
    left, records = apart(whole, ids, rows, put_right(sent, whole, ids, rows, []) if leave else sent)  # a rule they said to leave is no news to them
    records += [x for x in leave if x not in records]
    if HELD:
        design = changecanvas._json(pathlib.Path(folder) / "plan.json")
        left += [f"- {where}: {what}{',' if ', w' in what else ''} is in its design and not on your live form, and I do not build it with this change." for where, what in (_titled(design, tuple(x)) for x in HELD if any(known == tuple(x) for known, *_ in _parts(design)))]
    return sent, [HEAD, *left] if left else [], records


def as_it_will_be(by_page: list, requests: list, ids: dict, rows: list) -> list:
    """by_page with each record as the org has it once the change is made: what is sent, on what is there. What the design says otherwise and nobody asked for is not written, so nothing may say it is so."""
    held, sent = cb.held_rows(rows), {r["step"]: cb.fill(r["body"], ids) for r in requests if r["kind"] == "update" and not r.get("fix") and r["step"] in ids}

    def one(step: str, record: dict) -> dict:
        row = cb.row_of(held, ids[step]) if step in ids else {}
        return {**record, **{k: row[k] for k in record if k in row}, **sent.get(step, {})} if row else record
    return [(one(f"page:{n}", page), [one(f"page:{n}/section:{m}", s) for m, s in enumerate(sections, 1)]) for n, (page, sections) in enumerate(by_page, 1)]


def leaves(facts: dict, same: list) -> dict:
    """What the next change goes by: when each record was changed last that was read and is as the design has it, and the ones that are not, which it reads."""
    held = cb.held_rows([x for kind in (facts.get("existing") or {}).values() for x in kind])
    return {"as_read": {str(x["id"])[:15]: stamp for x in same if (stamp := cb.row_of(held, x["id"]).get("SystemModstamp"))}, "differs": facts.get("differs") or [], SO: facts.get(SO) or [], MENDED: facts.get(MENDED) or [], "to_leave_a_part_out": WAY_OUT}


def apart(whole: list, ids: dict, rows: list, narrowed: list) -> tuple[list[str], list[str]]:
    """(the lines of what the live form says otherwise and nobody asked about, the records it is on). whole: the requests as the design has them."""
    by_step, held = {r["step"]: r for r in narrowed}, cb.held_rows(rows)
    after, design = [], []
    for r in whole:
        if r["kind"] != "update" or r.get("fix") or r["step"] not in by_step or r["step"] not in ids:
            continue
        row, full = {**cb.row_of(held, ids[r["step"]]), **cb.fill(by_step[r["step"]]["body"], ids)}, cb.fill(r["body"], ids)
        body, asked = ({k: _shown(x[k]) if k == formchange.FORM else x[k] for k in full if k in row} for x in (row, full))
        if formchange.FORM in body and _plain(body[formchange.FORM]) == _plain(asked[formchange.FORM]):
            body[formchange.FORM] = asked[formchange.FORM]
        if any(not cb.same_field(r["object"], k, body[k], asked[k]) for k in body):
            after.append({**r, "body": body})
            design.append({"Id": ids[r["step"]], **asked})
    if not after:
        return [], []
    said = formchange.lines(after, ids, design)
    return [x for x in said[1:-1] if x != formchange.SAVED_BEFORE], [str(r["Id"])[:15] for r in design]
