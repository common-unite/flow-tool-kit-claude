"""The rendered check: what the built form draws for a signed-out visitor, compared with the plan, page by page.

    python3 rendered.py <plan.json> --org <alias> [--url <the form's public address>]

A real build runs it last (buildtemplate.py). No renderer of its own: sf-guest-audit's guest_pass.cjs opens and walks the
form (rendered_pass.cjs reads each screen inside it), the shared render_check.cjs (this skill's own ../../shared/browser/ copy,
the same file build-site-pages runs) opens the same address at desktop and phone width, and form-design's check_render.cjs opens the review page. Nothing is submitted, every request that would
save is refused, and it never signs in. `passed` only when everything was seen and matched; a difference is `failed`, named;
what could not be opened is `not verified`, with the Preview Form steps. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import copy
import datetime
import html
import itertools
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))  # found under python3 -I too
_SHARED_LIB = SKILL_DIR.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import headings  # noqa: E402  how the package draws a heading, and the limit its words need
import placeholders  # noqa: E402  the words still in brackets on the form
import pagewords  # noqa: E402  the words it shows around a page's sections, and the footer
import siblings  # noqa: E402

import fieldmap  # noqa: E402
from sforg import BuildError, Org  # noqa: E402

N = "FlowToolKit__"
PREVIEW = ("Check it in Preview Form before you share it: open every page, check each question's choices and amounts, answer each "
           "controlling question both ways, and on a public form open it signed out.")
CHECK_IT = f"{PREVIEW} Nothing here has checked what the form draws."
GUEST_PASS = ("sf-guest-audit", "guest_pass.cjs", "SF_GUEST_AUDIT_SCRIPTS")
WIDTHS = _SHARED_LIB.parent / "browser" / "render_check.cjs"  # the plugin's shared copy (build-site-pages runs its own plugin's)
DRAWING = ("form-design", "check_render.cjs", "FORM_DESIGN_SCRIPTS")
SECONDS = 240  # the whole walk; what does not fit is reported as not verified
MAX_WALKS = 8
OPPOSITE = {"==": "!=", "!=": "==", "TRUE": "FALSE", "FALSE": "TRUE", "BLANK": "NOTBLANK", "NOTBLANK": "BLANK", "CONTAINS": "EXCLUDES",
            "INCLUDES": "EXCLUDES", "EXCLUDES": "INCLUDES", "<": ">=", ">": "<=", "<=": ">", ">=": "<"}
NO_ADDRESS_ROWS = ("Street", "City", "State", "PostalCode", "Country", "Province")


def bare(name) -> str:
    return re.sub(r"^(\*__|FlowToolKit__)", "", str(name or ""))


def plain(text) -> str:
    """Words as a person reads them: no tags, entities, extra spaces or curly quotes, lower case."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))
    return " ".join(text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').split()).lower()


def hexed(value) -> str | None:
    """A browser's rgb(20, 80, 110) as #14506e; None for anything else."""
    found = re.fullmatch(r"rgb\((\d+), (\d+), (\d+)\)", str(value or ""))
    return "#" + "".join(f"{int(part):02x}" for part in found.groups()) if found else None


def spelled(value) -> str:
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


# ---------------------------------------------------------------- what the plan says each page draws
def choices(field: dict) -> list[tuple[str, str]]:
    """(value, label) of each planned choice, in order; a preset amount is its number."""
    presets = (field.get("config") or {}).get("presets")
    if field.get("variant") == "presetamounts" and presets:
        return [(spelled(p), "") for p in presets]
    if field.get("control") not in ("Picklist", "MultiPicklist"):
        return []
    return [(str(o.get("value", o.get("label"))), str(o.get("label", o.get("value")))) if isinstance(o, dict) else (str(o), str(o))
            for o in field.get("options") or []]


def expected(plan: dict) -> list[dict]:
    """Each page with its sections and questions, and every rule that governs each (page, section, field)."""
    left = plan.get("build", {}).get("left_out") or {}
    gone = {bare(f) for f in left.get("fields") or []}
    asked = [bare(f.get("field")) for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or []]
    mapped: dict = {}  # a rule reads the Form Submission field a Contact or Account question is mapped to
    for component in plan.get("components") or []:
        for source, target in ((component.get("form_template_mapping") or {}).get("fields") or {}).items():
            if asked.count(bare(source)) == 1 and bare(target) not in asked:
                mapped[bare(target)] = bare(source)
    parked = {p.get("label") for p in left.get("rules") or [] if isinstance(p, dict)}

    def rule(condition):
        if not condition or not condition.get("conditions") or condition.get("label") in parked:
            return []
        return [{**condition, "conditions": [{**c, "field": mapped.get(bare(c.get("field")), c.get("field"))} for c in condition["conditions"]]}]

    pages, foot = [], (pagewords.footer(plan, {}) or {}).get("text")
    for page in plan.get("pages") or []:
        out = {"label": page.get("Page_Label__c") or "", "button": page.get("Button_Label__c") or "Continue", "rules": rule(page.get("condition")),
               "words": [*pagewords.around(page, pagewords.ABOVE + pagewords.BELOW), *([(pagewords.FOOTER_TEXT, foot)] if pagewords.plain(foot) else [])],
               "sections": [], "questions": []}
        for section in page.get("sections") or []:
            kind = section.get("Component_Type__c") or section.get("component_type") or section.get("inner_type") or ""
            title = section.get("Header_Title__c") if section.get("Show_Header__c") is not False else None
            spot = section.get("Header_Title__c") or section.get("Title__c") or "a section without a title"
            rules = out["rules"] + rule(section.get("condition"))
            out["sections"].append({"title": title, "spot": spot, "kind": kind, "rules": rules, "mapped": section.get("component"),
                                    "fields": section.get("fields") or []})
            if kind in ("Flow", "Lightning Web Component"):
                continue
            for field in (f for part in fieldmap.section_parts(section) for f in part.get("fields") or []):
                variant = field.get("variant")
                if not field.get("field") or bare(field["field"]) in gone or (field.get("control") == "Address" and variant in NO_ADDRESS_ROWS):
                    continue
                own = rule(field.get("condition"))
                out["questions"].append({
                    "name": bare(field["field"]), "label": field.get("label") or "", "section": spot, "kind": kind, "control": field.get("control"),
                    "address": field.get("control") == "Address", "hidden_label": bool(field.get("label_hidden")), "variant": variant,
                    "choices": choices(field), "amounts": variant == "presetamounts" and bool((field.get("config") or {}).get("presets")),
                    "other": variant == "presetamounts" and bool((field.get("config") or {}).get("allowCustom")),
                    "new": field.get("new_field") is True, "statement": field.get("attestation_text") or "", "in_table": field.get("in_table") is not False,
                    "rules": rules + [r for r in own if r not in rules]})
        pages.append(out)
    return pages


# ---------------------------------------------------------------- rules: what they say now, and the answers that walk them
def measured(value) -> float | None:
    """A number, or a date (as a rule stores it, or as the form shows it) as days, for < and >."""
    text = str(value if value is not None else "").replace(",", "").replace("$", "").strip()
    try:
        return float(text)
    except ValueError:
        pass
    for shape in ("%Y-%m-%d", "%b %d %Y", "%m/%d/%Y"):
        try:
            return float(datetime.datetime.strptime(text, shape).toordinal())
        except ValueError:
            continue
    return None


def holds(condition: dict, answers: dict):
    """True, False, or None when the form does not hold the answer it reads (a link, a prefill, a calculated field)."""
    name = bare(condition.get("field"))
    if name not in answers:
        return None
    have, operator, want = answers[name], condition.get("operator"), str(condition.get("value") if condition.get("value") is not None else "")
    listed = [str(h) for h in have] if isinstance(have, list) else ([str(have)] if have not in (None, "", False) else [])
    if operator in ("TRUE", "FALSE"):
        return (have is True or listed == ["true"]) == (operator == "TRUE")
    if operator in ("BLANK", "NOTBLANK"):
        return (not listed) == (operator == "BLANK")
    if operator in ("==", "INCLUDES", "CONTAINS"):
        return want in listed if operator != "CONTAINS" else any(want in item for item in listed)
    if operator in ("!=", "EXCLUDES"):
        return want not in listed
    number, limit = (measured(listed[0]) if listed else None), measured(want)
    if number is None or limit is None:
        return None if listed else False
    return {"<": number < limit, ">": number > limit, "<=": number <= limit, ">=": number >= limit}.get(operator)


def custom(tokens: list[str], results: list):
    """A rule's own logic, "(1 OR 2) AND NOT 3", over its conditions' results; None when it cannot be read."""
    tokens = list(tokens)

    def term():
        token = tokens.pop(0)
        if token == "NOT":
            return not term()
        if token == "(":
            value = either()
            tokens.remove(")")
            return value
        return bool(results[int(token) - 1])

    def both():
        value = term()
        while tokens[:1] == ["AND"]:
            tokens.pop(0)
            value = term() and value
        return value

    def either():
        value = both()
        while tokens[:1] == ["OR"]:
            tokens.pop(0)
            value = both() or value
        return value

    try:
        value = either()
    except (IndexError, ValueError):
        return None
    return None if tokens else value


def combined(results: list, rule: dict):
    kind = str(rule.get("type") or "AND").upper()
    if kind == "CUSTOM":
        if None in results:
            return None
        return custom(re.findall(r"\d+|AND|OR|NOT|[()]", str(rule.get("custom") or "").upper()), results)
    if kind == "OR":
        return True if True in results else None if None in results else False
    return False if False in results else None if None in results else True


def shows(rules: list, answers: dict):
    """Whether something under these rules shows: every rule must let it."""
    results = []
    for rule in rules:
        met = combined([holds(c, answers) for c in rule["conditions"]], rule)
        results.append(met if met is None or rule.get("mode") != "hideWhen" else not met)
    return False if False in results else None if None in results else True


def _value(condition: dict, question: dict | None):
    """An answer that makes one condition true, or () when there is none."""
    operator, want = condition.get("operator"), condition.get("value")
    offered = [v for v, _ in (question or {}).get("choices") or []]
    many = (question or {}).get("control") == "MultiPicklist"
    if operator in ("TRUE", "FALSE"):
        return operator == "TRUE"
    if operator == "BLANK":
        return None
    if operator == "NOTBLANK":
        first = offered[0] if offered else True
        return [first] if many else first
    if operator in ("==", "INCLUDES", "CONTAINS"):
        return [str(want)] if many else str(want)
    if operator in ("!=", "EXCLUDES"):
        rest = [o for o in offered if o != str(want)]
        return [] if many else (rest[0] if rest else None if offered else "Guest Check")
    limit, step = measured(want), {"<": -1, ">": 1}.get(operator, 0)
    if limit is None:
        return ()
    if re.fullmatch(r"\d{4}-\d\d-\d\d", str(want)):
        return datetime.date.fromordinal(int(limit) + step).strftime("%b %d, %Y")
    return spelled(limit + step)


def solutions(rule: dict, wanted: bool, questions: dict) -> list[dict]:
    """The fewest-answer ways to make this rule's conditions come out `wanted`, best first."""
    conditions = rule["conditions"]
    if rule.get("mode") == "hideWhen":
        wanted = not wanted
    found = []
    for truth in sorted(itertools.product((True, False), repeat=len(conditions)), key=sum, reverse=wanted) if len(conditions) <= 6 else []:
        if combined(list(truth), rule) is not wanted:
            continue
        answers: dict = {}
        for condition, true in zip(conditions, truth):
            name, operator = bare(condition.get("field")), condition.get("operator")
            value = _value(condition if true else {**condition, "operator": OPPOSITE.get(operator, operator)}, questions.get(name))
            if name not in questions or value == ():
                break
            answers.setdefault(name, value)
        else:
            if all(holds(c, answers) is t for c, t in zip(conditions, truth)) and answers not in found:
                found.append(answers)
    return found


def walks(pages: list[dict]) -> list[dict]:
    """The sets of answers that take each rule both ways, merged wherever they agree."""
    questions = {q["name"]: q for p in pages for q in p["questions"] if not q["address"] and q["kind"] not in ("Repeater", "Table")}
    rules = {json.dumps(r, sort_keys=True): r for p in pages for r in p["rules"] + [x for s in p["sections"] for x in s["rules"]]
             + [x for q in p["questions"] for x in q["rules"]]}

    def reach(answers: dict, depth: int = 0) -> dict | None:  # the question answered must itself show
        out = dict(answers)
        for name in list(answers):
            for rule in questions[name]["rules"] if depth < 4 else []:
                way = next((w for w in solutions(rule, True, questions) if all(out.get(k, v) == v for k, v in w.items())), None)
                if way is None:
                    return None
                way = reach(way, depth + 1)
                if way is None:
                    return None
                out = {**way, **out}
        return out

    sets: list[dict] = []
    for wanted in (True, False):
        for rule in rules.values():
            ways = [w for w in (reach(s) for s in solutions(rule, wanted, questions)) if w]
            if not ways:
                continue
            for have in sets:
                way = next((w for w in ways if all(have.get(k, v) == v for k, v in w.items())), None)
                if way is not None:
                    have.update(way)
                    break
            else:
                sets.append(dict(ways[0]))
    return sets[:MAX_WALKS] or [{}]


# ---------------------------------------------------------------- what was read, against what was planned
def answers_on(screen: dict, questions: dict) -> dict:
    """The live answers on a screen, as the rules read them."""
    out = {}
    for field in screen.get("fields") or []:
        name = bare(field["name"])
        question, picks = questions.get(name) or {}, field.get("choices") or []
        if picks and len(picks) == 1 and "checkbox" in field.get("kinds", []):
            out[name] = bool(picks[0]["checked"])
        elif picks:
            on = [p["value"] for p in picks if p["checked"]]
            out[name] = on if question.get("control") == "MultiPicklist" else (on[0] if on else None)
        elif field.get("offered") is not None:
            out[name] = [c["value"] for c in field.get("chosen") or []]
        elif field.get("combo") is not None:
            out[name] = next((o["value"] for o in field.get("options") or [] if o["value"] and o["label"] == field["combo"]), None)
        else:
            out[name] = field.get("value") or None
    return out


def drawn_choices(field: dict) -> list[tuple[str, str]]:
    picks = field.get("choices") or field.get("offered") or [o for o in field.get("options") or [] if o.get("value")]
    return [(str(p.get("value") or ""), str(p.get("label") or "")) for p in picks]


def choice_problem(question: dict, field: dict) -> str | None:
    planned, live = question["choices"], drawn_choices(field)
    if not planned:
        return None
    if question["amounts"]:
        buttons = [v for v, _ in live if v != "__other__"]
        if not buttons:
            return f"no amount buttons (planned {', '.join('$' + v for v, _ in planned)})"
        if [plain(b) for b in buttons] != [plain(v) for v, _ in planned]:
            return f"its amount buttons are {', '.join(buttons)} (planned {', '.join(v for v, _ in planned)})"
        return "no button for another amount" if question["other"] and "__other__" not in [v for v, _ in live] else None
    if (field.get("combo") is not None and field.get("options") is None) or field.get("chosen"):
        return None  # a list that did not open is listed as not seen; a dual list was compared before its items were moved
    if len(live) == len(planned) and all(plain(a) in (plain(v), plain(w)) and plain(b) in (plain(v), plain(w), "")
                                         for (v, w), (a, b) in zip(planned, live)):
        return None
    if [plain(label) for _, label in live] == [plain(label) for _, label in planned]:
        wrong = [f"{a} (planned {v})" for (v, _), (a, _) in zip(planned, live) if plain(a) != plain(v)]
        return f"its choices store other values: {', '.join(wrong)}"
    return (f"its choices are {', '.join(label or value for value, label in live) or 'none'} "
            f"(planned {', '.join(label for _, label in planned)})")


def label_problem(question: dict, field: dict) -> str | None:
    wanted = plain(question["label"])
    if question["hidden_label"] or not wanted or "{" in question["label"] or question["label"] == question["name"]:
        return None
    if plain(field.get("label")) == wanted or wanted in plain(field.get("text")):
        return None
    statement = plain(question["statement"])
    if statement and "{" not in statement and statement in plain(field.get("text")):
        return None
    return f"its label is \"{field.get('label') or 'blank'}\""


class Findings:
    def __init__(self):
        self.problems: list[str] = []
        self.unseen: list[str] = []
        self.opened: set[int] = set()
        self.seen: set = set()
        self.ways: dict = {}
        self.rules = 0

    def problem(self, text: str) -> None:
        if text not in self.problems:
            self.problems.append(text)

    def way(self, rules: list, answers: dict) -> None:
        for rule in rules:
            met = combined([holds(c, answers) for c in rule["conditions"]], rule)
            if met is not None:
                self.ways.setdefault(json.dumps(rule, sort_keys=True), set()).add(met)


def which_page(screen: dict, pages: list[dict], after: int) -> int | None:
    names = {bare(f["name"]) for f in screen.get("fields") or []}
    said = {plain(t) for t in screen.get("text") or []}
    scored = []
    for i, page in enumerate(pages):
        if i <= after:
            continue
        labels = {plain(q["label"]) for q in page["questions"]} | {plain(s["title"]) for s in page["sections"] if s["title"]} | {plain(page["label"])}
        score = 2 * len(names & {q["name"] for q in page["questions"]}) + len(said & (labels - {""}))
        if score:
            scored.append((score, -i))
    return -max(scored)[1] if scored else None


def compare_screen(page: dict, screen: dict, answers: dict, find: Findings) -> None:
    """One drawn page against its plan. A question is matched by its field, then its label."""
    spot = f"page {page['label']}"
    text = plain(" ".join(screen.get("text") or []))
    left = list(screen.get("fields") or [])
    for key, words in page["words"]:  # a page whose words hold a merge field says something else on each submission
        if "{" not in words and plain(words) not in text:
            find.problem(f"{spot}: {'the footer' if key == pagewords.FOOTER_TEXT else key} does not show (\"{pagewords.plain(words)[:80]}\")")
    for box in screen.get("boxes") or []:
        find.problem(f"{spot}: the form shows \"{box}\"")
    for section in page["sections"]:
        wanted = shows(section["rules"], answers)
        find.way(section["rules"], answers)
        title = plain(section["title"])
        if wanted is True and title and "{" not in title and title not in text:
            find.problem(f"{spot}: the section \"{section['title']}\" does not show")
    for heading in screen.get("headings") or []:
        color, behind = hexed(heading.get("color")), hexed(heading.get("behind"))
        measured = headings.ratio(color, behind)
        limit = headings.need(float(heading.get("size") or 0), float(heading.get("weight") or 400))
        if measured is not None and measured < limit:
            find.problem(f"{spot}: the heading \"{heading.get('text')}\" cannot be read: {color} on {behind}, {measured:.2f}:1 (WCAG AA needs {limit:g}:1)")
    addresses = len(screen.get("addresses") or [])
    for question in page["questions"]:
        wanted, label = shows(question["rules"], answers), question["label"] or question["name"]
        find.way(question["rules"], answers)
        key = (page["label"], question["section"], question["name"], label)
        if question["kind"] == "likertSection":
            if wanted is True:
                find.seen.add(key)
                if plain(label) not in text:
                    find.problem(f"{spot}, {question['section']}: the row \"{label}\" does not show")
            continue
        if question["address"]:
            if wanted is True:
                find.seen.add(key)
                if addresses < 1:
                    find.problem(f"{spot}, {question['section']}: the address \"{label}\" does not show")
                addresses -= 1
            continue
        same = [f for f in left if bare(f["name"]) == question["name"]]
        field = next((f for f in same if not label_problem(question, f)), same[0] if same else None)
        if field is None and question["kind"] == "Table":
            if wanted is True and question["in_table"]:
                find.seen.add(key)
                if not any(plain(h) in plain(label) or plain(label) in plain(h) for h in screen.get("headers") or []):
                    find.problem(f"{spot}, {question['section']}: the column \"{label}\" does not show")
            find.unseen.append(f"{spot}: the questions in the add and edit window of \"{question['section']}\"")
            continue
        if field is None and question["kind"] == "Repeater":  # its rows may start empty, and the check opens no row
            find.unseen.append(f"{spot}: the questions in the rows of \"{question['section']}\"")
            continue
        if field is None:
            if wanted is True:
                find.seen.add(key)
                find.problem(f"{spot}, {question['section']}: the question \"{label}\" does not show" + (
                    f" when {rule_words(question['rules'])}" if question["rules"] else "") + f" ({question['name']}" + (
                    ", a new field: the site's guest user needs its permission set)" if question["new"] else ")"))
            elif wanted is False:
                find.seen.add(key)
            continue
        if question["kind"] != "Repeater":
            left.remove(field)
        if wanted is False:
            find.problem(f"{spot}, {question['section']}: the question \"{label}\" shows although its rule ({rule_words(question['rules'])}) is not met")
            continue
        find.seen.add(key)
        for wrong in (label_problem(question, field), choice_problem(question, field)):
            if wrong:
                find.problem(f"{spot}, {question['section']}: \"{label}\": {wrong}")
        if question["choices"] and field.get("combo") is not None and field.get("options") is None:
            find.unseen.append(f"{spot}: the choices of \"{label}\" (its list did not open)")


def rule_words(rules: list) -> str:
    return "; ".join(str(r.get("show_when") or r.get("label") or "its rule") for r in rules)


def pass_over(skipped: list[dict], pages: list[dict], answers: dict, find: Findings) -> None:
    """Pages the form went past: right when the page's rule hides it, wrong when nothing does."""
    for page in skipped:
        find.way(page["rules"], answers)
        showing = shows(page["rules"], answers)
        if showing is True:
            find.problem(f"page {page['label']}: it does not open" + (f" when {rule_words(page['rules'])}" if page["rules"] else ""))
        elif showing is False:
            find.opened.add(pages.index(page))


def judge(pages: list[dict], forms: list[dict], find: Findings | None = None) -> Findings:
    """Every pass, against the plan."""
    find = find or Findings()
    questions = {q["name"]: q for p in pages for q in p["questions"]}
    for form in forms:
        for text in form.get("invalid") or []:
            find.problem(f"a section names a component a signed-out visitor cannot open: \"{text}\". Check its name, that it is active, "
                         "and the guest's sharing rule on Form Component")
        answers: dict = {name: None for name in questions}  # nothing answered yet is blank
        at, page_at, where = None, -1, None
        for screen in form.get("screens") or []:
            if screen["at"] != at:
                at = screen["at"]
                found = which_page(screen, pages, page_at)
                if found is None:
                    find.problem(f"a page opened that matches no page of the plan: \"{' / '.join((screen.get('text') or [])[:6])}\"")
                    break
                if not form.get("open"):
                    pass_over(pages[page_at + 1:found], pages, answers, find)
                    if shows(pages[found]["rules"], answers) is False:
                        find.problem(f"page {pages[found]['label']}: it opens although its rule ({rule_words(pages[found]['rules'])}) is not met")
                page_at, where = found, pages[found]
                find.opened.add(found)
                find.way(where["rules"], answers)
            answers.update(answers_on(screen, questions))
            for question in where["questions"]:  # a question that is not drawn holds no answer
                if not any(bare(f["name"]) == question["name"] for f in screen.get("fields") or []):
                    answers[question["name"]] = None
            compare_screen(where, screen, answers, find)
        stopped = form.get("stopped") or ""
        if not stopped or stopped.startswith("stopped at the last page"):
            if not form.get("open") and not form.get("read_only"):
                pass_over(pages[page_at + 1:], pages, answers, find)
        else:
            find.unseen.append(f"after {where['label'] if where else 'opening it'}: {stopped}")
        if form.get("cannot"):
            find.unseen.append("answering " + ", ".join(dict.fromkeys(form["cannot"])))
        if form.get("refused"):
            find.unseen.append(f"the form tried to save ({form['refused']} request(s)); the check refused it, so what comes after was not seen")
    for i, page in enumerate(pages):
        if i not in find.opened:
            find.unseen.append(f"page {page['label']} did not open in the check")
        for section in page["sections"]:
            if section["kind"] in ("Flow", "Lightning Web Component"):
                find.unseen.append(f"page {page['label']}: what is inside \"{section['spot']}\" (a {section['kind']} section)")
        if i in find.opened:
            for q in page["questions"]:
                if (page["label"], q["section"], q["name"], q["label"] or q["name"]) not in find.seen and q["kind"] != "Repeater" and (
                        q["kind"] != "Table" or q["in_table"]):
                    find.unseen.append(f"page {page['label']}: the question \"{q['label'] or q['name']}\" (its rule was never met in the check)")
    every = {json.dumps(r, sort_keys=True): r for p in pages for r in p["rules"] + [x for s in p["sections"] for x in s["rules"]]
             + [x for q in p["questions"] for x in q["rules"]]}
    for key, rule in every.items():
        if find.ways.get(key, set()) != {True, False}:
            find.unseen.append(f"the rule \"{rule.get('label') or rule_words([rule])}\" both ways")
    find.rules = len(every)
    find.unseen = list(dict.fromkeys(find.unseen))
    return find


# ---------------------------------------------------------------- running the three renderers
def tool(which: tuple) -> pathlib.Path:
    skill, script, env = which
    return pathlib.Path(siblings.find(str(SKILL_DIR), skill, subdir="scripts", markers=[script], env=env)) / script


def node(arguments: list[str], seconds: int) -> subprocess.CompletedProcess:
    return subprocess.run(["node", *arguments], capture_output=True, text=True, timeout=seconds)


def run_passes(forms: list[dict], seconds: int = SECONDS) -> list[dict]:
    """Every pass through guest_pass.cjs, read screen by screen. Raises BuildError when no headless browser is here."""
    if not shutil.which("node"):
        raise BuildError("Node is not installed here, so there is no headless browser")
    with tempfile.TemporaryDirectory() as folder:
        plan, out = pathlib.Path(folder) / "pass.json", pathlib.Path(folder) / "screens.json"
        plan.write_text(json.dumps({"forms": forms, "seconds": seconds}))
        try:
            done = node([str(SKILL_DIR / "scripts" / "rendered_pass.cjs"), str(tool(GUEST_PASS)), str(plan), str(out)], seconds + 120)
        except subprocess.TimeoutExpired:
            raise BuildError("the headless browser did not finish in time")
        except siblings.NotFound as why:
            raise BuildError(str(why))
        if not out.exists():
            raise BuildError(((done.stderr or done.stdout).strip().splitlines() or ["the headless browser did not start"])[-1][:300])
        return json.loads(out.read_text())["forms"]


def addresses(org, template_id: str) -> list[str]:
    """Where a signed-out visitor could open this form: each active site's form page, then the embed page."""
    pages, embeds = [], []
    rows = org.query("SELECT Domain.Domain, PathPrefix, Site.SiteType FROM DomainSite WHERE Site.Status = 'Active'")
    for row in rows:
        base = f"https://{(row.get('Domain') or {}).get('Domain')}{(row.get('PathPrefix') or '/').rstrip('/')}"
        if (row.get("Site") or {}).get("SiteType") == "ChatterNetworkPicasso":
            pages.append(f"{base}/form-template/{template_id}")
        else:
            embeds.append(f"{base}/apex/{N}EmbedForm?componentType=formTemplate&recordId={template_id}")
    return (sorted(set(pages)) + sorted(set(embeds)))[:8]


def sandbox(org) -> bool:
    row = (org.query("SELECT IsSandbox, OrganizationType FROM Organization") or [{}])[0]
    return bool(row.get("IsSandbox")) or row.get("OrganizationType") == "Developer Edition"


def shows_form(form: dict) -> bool:
    return any(s.get("page") or s.get("stages") for s in form.get("screens") or [])


def widths(url: str, find: Findings) -> None:
    """The same address at desktop and phone width, through render_check.cjs."""
    try:
        if not WIDTHS.is_file():
            raise OSError("render_check.cjs is missing from the plugin's shared/browser/ folder: reinstall the plugin")
        done = node([str(WIDTHS), url], 180)
    except (subprocess.TimeoutExpired, OSError) as why:
        find.unseen.append(f"desktop and phone width ({str(why)[:120]})")
        return
    rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in (done.stdout or "").splitlines() if line.startswith("| http")]
    if not rows:
        find.unseen.append("desktop and phone width (render_check.cjs gave no result)")
    for row in rows:
        width, status, sideways, broken, empty = row[1], row[3], row[4], row[5], row[9]
        if status != "200":
            find.unseen.append(f"{width} px wide (the page answered {status})")
        for count, what in ((sideways, "px of sideways scroll"), (broken, "broken image(s)"), (empty, "empty component(s)")):
            if count.isdigit() and int(count) > (1 if "scroll" in what else 0):
                find.problem(f"at {width} px wide: {count} {what}")


def drawing(folder: pathlib.Path, review: dict | None, find: Findings) -> None:
    """The review page the form was approved on: drawn from this plan, and it opens clean (check_render.cjs)."""
    if not (folder / "design" / "review.html").exists():
        return
    if review and not review.get("redrawn"):
        find.problem(review.get("say") or "The review page is older than this build")
        return
    try:
        done = node([str(tool(DRAWING)), str(folder / "design")], 180)
    except (siblings.NotFound, subprocess.TimeoutExpired, OSError) as why:
        find.unseen.append(f"the review page ({str(why)[:120]})")
        return
    for line in (done.stdout or "").splitlines():
        if line.startswith(("FIX ", "console error: ")):
            find.problem("the review page: " + line.removeprefix("FIX ").strip())
    if done.returncode not in (0, 1):
        find.unseen.append("the review page (check_render.cjs did not run)")


# ---------------------------------------------------------------- the verdict
def not_verified(why: str) -> dict:
    return {"status": "not verified", "problems": [], "not_verified": [why], "say": f"Not verified: {why}. {CHECK_IT}"}


def verdict(find: Findings, pages: list[dict], url: str) -> dict:
    asked = sum(len(p["questions"]) for p in pages)
    out = {"url": url, "problems": find.problems, "not_verified": find.unseen}
    if find.problems:
        count = len(find.problems)
        return {"status": "failed", **out, "say": f"Rendered check FAILED: the form that opens is not the approved design ({count} "
                f"difference{'s' if count != 1 else ''}). It is not done until these are fixed and the check passes."}
    if find.unseen:
        return {"status": "not verified", **out, "say": f"Not verified in full: {len(find.unseen)} thing{'s' if len(find.unseen) != 1 else ''} "
                f"could not be checked: {'; '.join(find.unseen[:12])}{' and more (rendered.md)' if len(find.unseen) > 12 else ''}. What opened "
                f"matches the approved design. {PREVIEW}"}
    return {"status": "passed", **out, "say": f"Rendered check passed: opened signed out, {asked} question{'s' if asked != 1 else ''} on {len(pages)} "
            f"page{'s' if len(pages) != 1 else ''} show as approved" + (f", {find.rules} rule{'s' if find.rules != 1 else ''} walked both ways" if find.rules else "") +
            ", at desktop and phone width."}


def passes(pages: list[dict], url: str, stages: bool, read_only: bool) -> list[dict]:
    sets = walks(pages)
    if stages:  # each stage opens from the overview on its own, so no pass ever saves
        return [{"name": f"{p['label']} {i + 1}", "url": url, "advance": 0, "open": p["label"], "answers": s, "readOnly": read_only}
                for p in pages for i, s in enumerate(sets[:3])]
    onward = sorted({p["button"] for p in pages[:-1]} & {"Continue", "Learn More", "Get Started", "Start Step"})
    return [{"name": f"walk {i + 1}", "url": url, "advance": 0 if read_only else len(pages) - 1, "answers": s, "readOnly": read_only, "next": onward}
            for i, s in enumerate(sets[:1] if read_only else sets)]


def check(plan: dict, org, audiences: list | None, folder: pathlib.Path, url: str | None = None) -> dict:
    """Open the built form and compare it. Never raises: what stops it is a `not verified` with the reason first."""
    try:
        return _check(plan, org, audiences, folder, url)
    except BuildError as why:
        return not_verified(str(why).rstrip("."))
    except Exception as why:  # noqa: BLE001 - the draft is built: a check that breaks is told, and never hides the build's report
        return not_verified(f"the check itself stopped ({type(why).__name__}: {str(why)[:160]})")


def _check(plan: dict, org, audiences: list | None, folder: pathlib.Path, url: str | None) -> dict:
    template_id = (plan.get("build") or {}).get("template_id")
    if org is None or not template_id:
        return not_verified("no org is connected, so the form was not opened")
    url = url or (plan.get("build") or {}).get("form_url")
    if audiences and "guest" not in audiences:
        return not_verified("this form is not public, and the check opens a form only signed out (it never signs in)")
    if not sandbox(org):
        return not_verified("this is not a sandbox or scratch org, and the check opens a form only there")
    tried = []
    if not url:
        found = addresses(org, template_id)
        if not found:
            return not_verified("the org has no active site, so there is no public page to open the form on")
        for batch in (found[:4], found[4:]):
            tried += run_passes([{"name": u, "url": u, "advance": 0, "readOnly": True} for u in batch], 120) if batch and not url else []
            url = next((f["url"] for f in tried if shows_form(f)), None)
        if not url:
            return not_verified("no public page opened the form signed out (tried " + ", ".join(
                f"{f['url'].split('/', 3)[-1].split('?')[0]}: {f.get('status') or f.get('stopped') or 'no answer'}" for f in tried) +
                "). Give the form's own address with --url once it has one")
    pages = expected(plan)
    template = plan.get("template") or {}
    find = Findings()
    with concurrent.futures.ThreadPoolExecutor() as beside:  # the other two renderers look while the form is walked
        others = [beside.submit(widths, url, find), beside.submit(drawing, folder, (plan.get("build") or {}).get("review_page"), find)]
        forms = run_passes(passes(pages, url, bool(template.get("Stages_Mode__c")), template.get("Enable_Autosave__c") is True))
        for other in others:
            other.result()
    if not any(shows_form(f) for f in forms):
        return {**not_verified(f"the form did not open signed out at {url} "
                               f"({next((f['stopped'] for f in forms if f.get('stopped')), None) or 'nothing was drawn'})"), "url": url}
    return verdict(judge(pages, forms, find), pages, url)


def lines(result: dict) -> list[str]:
    out = [result["say"]]
    if result.get("problems"):
        out += [""] + [f"- {p}" for p in result["problems"]]
        out += ["", "A question missing signed out usually means the site's guest user cannot read its field: assign the permission set "
                    "(flow-access-fix), then run the check again. Otherwise fix the plan and rebuild; never patch the form by hand."]
    if result.get("not_verified"):
        out += ["", "Not verified:", ""] + [f"- {p}" for p in result["not_verified"]]
    if result.get("status") == "failed":
        out += ["", PREVIEW]
    return out


def record(path: pathlib.Path, plan: dict, result: dict) -> None:
    """The result on the plan (the round trip says it) and in rendered.md beside it, its first line the verdict."""
    build = plan.setdefault("build", {})
    build["rendered"] = {**{k: result[k] for k in ("status", "say", "problems", "not_verified") if k in result},
                         "checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    if result.get("url") and result["status"] != "not verified":
        build["form_url"] = result["url"]
    path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    (path.parent / "rendered.md").write_text("\n".join(lines(result)) + "\n")


def say(plan: dict) -> str:
    """The line every reply says about this draft: the check's own, or the Preview Form steps while it has not run."""
    return ((plan.get("build") or {}).get("rendered") or {}).get("say") or CHECK_IT


def after_build(path: pathlib.Path, plan: dict, org, settings: dict, report: dict, url: str | None = None) -> dict:
    """The check at the end of a build: its verdict leads the report, and the Preview Form line stays unless it passed."""
    result = check(copy.deepcopy(plan), org, settings.get("audiences"), path.parent, url)
    record(path, plan, result)
    report.pop("before_you_share_it", None)
    waiting = placeholders.after(plan)  # said first: the form shows them to everyone who opens it (issue 740)
    out = {**({"placeholders": waiting} if waiting else {}), "result": result["say"], "rendered": {k: v for k, v in result.items() if k != "say"}, **report}
    if result["status"] != "passed":
        out["before_you_share_it"] = PREVIEW
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Compare what the built form draws with plan.json")
    parser.add_argument("plan")
    parser.add_argument("--org")
    parser.add_argument("--config", help="flow-tool-kit.json (default: found beside the plan or in a folder above it)")
    parser.add_argument("--url", help="the form's own public address, when it has one")
    args = parser.parse_args(argv)
    import buildtemplate as bt
    path = pathlib.Path(args.plan)
    plan = json.loads(path.read_text())
    settings = bt.org_settings(plan, bt.find_config(path, args.config))
    try:
        org = Org(args.org)
    except BuildError as why:
        result = not_verified(str(why).rstrip("."))
    else:
        result = check(plan, org, settings["audiences"], path.parent, args.url)
    record(path, plan, result)
    print("\n".join(lines(result)))
    return 1 if result["status"] == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
