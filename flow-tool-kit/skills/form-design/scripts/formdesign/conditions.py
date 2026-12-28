"""Show/hide rules as plan.json writes them, and what the canvas says about each one.

A rule is the structured shape the build reads (../../shared/standards/plan-pages-fields.md, `condition`):

    {"label": "Volunteering chosen", "show_when": "<source text>", "object": "Form_Submission__c", "mode": "showWhen",
     "type": "OR", "conditions": [{"field": "Interest__c", "operator": "==", "value": "Volunteering", "source_id": "q7"}]}

`type` is AND, OR or CUSTOM (then `custom` holds the logic over their numbers, "AND(1,OR(2,3))"). One condition per allowed value.
"""
from __future__ import annotations

import re

from . import built, controller
import rulelogic  # noqa: E402  the shared lib, on the path through built

NO_VALUE = ("TRUE", "FALSE", "BLANK", "NOTBLANK")
OPERATORS = ("==", "!=", "CONTAINS", "INCLUDES", "EXCLUDES", "<", ">", "<=", ">=") + NO_VALUE
LABEL_MAX = 40
AGE_WORDS = {"<": "less than", "<=": "at most", ">": "more than", ">=": "at least"}


def options_of(field: dict) -> list[dict]:
    """A field's choices as [{"label", "value"}], whether the plan wrote strings or objects."""
    out = []
    for option in field.get("options") or []:
        if isinstance(option, dict):
            value = option.get("value", option.get("label"))
            out.append({"label": option.get("label", value), "value": value})
        else:
            out.append({"label": option, "value": option})
    return out


def stored_value(field: dict | None, shown):
    """What the question's field holds for a choice in the words the form shows: what a rule compares, whoever writes it and whenever (issue 741)."""
    return next((o["value"] for o in options_of(field or {}) if str(o["label"]) == str(shown)), shown)


def iter_fields(plan: dict):
    """Every field on every page: (page, section, field)."""
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for field in section.get("fields") or []:
                yield page, section, field


def by_source_id(plan: dict) -> dict:
    """The first plan field (or repeater column) placed from each source question, by its source id."""
    found = {}
    for _, _, field in iter_fields(plan):
        if field.get("source_id"):
            found.setdefault(field["source_id"], field)
        for column in (field.get("repeater") or {}).get("columns") or []:
            if column.get("source_id"):
                found.setdefault(column["source_id"], column)
    return found


def field_index(plan: dict) -> dict:
    """Controlling fields by API name and by source id, so a rule can name its question in plain words."""
    index = {}
    for _, _, field in iter_fields(plan):
        for key in (field.get("field"), field.get("source_id")):
            if key:
                index.setdefault(key, field)
        if field.get("field"):
            for obj in controller.objects(plan, field):
                index.setdefault((obj, field["field"]), field)
    return index


def iter_rules(plan: dict):
    """Every rule in the plan: (where, rule). Page, section, field and component rules all count."""
    for p, page in enumerate(plan.get("pages") or [], 1):
        if page.get("condition"):
            yield f"page {p}", page["condition"]
        for s, section in enumerate(page.get("sections") or [], 1):
            if section.get("condition"):
                yield f"page {p} section {s}", section["condition"]
            for field in section.get("fields") or []:
                for key in ("condition", "component_rule"):
                    if field.get(key):
                        yield f"page {p} section {s} field {field.get('label', '')!r}", field[key]


def shared(plan: dict) -> int:
    """How many sections only carry on the rule of the section right above them: one group of the source's questions under one rule, in as many boxes as it takes (a parent's date and signature)."""
    test = lambda s: [(c.get("field"), c.get("operator"), str(c.get("value"))) for c in (s.get("condition") or {}).get("conditions") or []]  # noqa: E731
    pairs = [(a, b) for page in plan.get("pages") or [] for a, b in zip(page.get("sections") or [], (page.get("sections") or [])[1:])]
    return sum(1 for a, b in pairs if (a.get("condition") or {}).get("conditions") and test(a) == test(b))


def iter_required(plan: dict):
    """Every required-when rule: (where, field, rule). Only a question holds one (`required_when`): the package's
    question Display setting has "Require when conditions are met"; a section's and a page's show or hide only."""
    for p, page in enumerate(plan.get("pages") or [], 1):
        for s, section in enumerate(page.get("sections") or [], 1):
            for field in section.get("fields") or []:
                if field.get("required_when"):
                    yield f"page {p} section {s} field {field.get('label', '')!r}", field, field["required_when"]


def required_when_problems(plan: dict) -> list[str]:
    """What a required-when rule must be for the build to write it: a field rule of the usual shape, on a question that is
    not required on every submission and has no show rule of its own (the package holds one rule per question, with one
    Display: show, hide, require or disable). A required-when on a page or a section is refused: those only show or hide."""
    problems = []
    for p, page in enumerate(plan.get("pages") or [], 1):
        if page.get("required_when"):
            problems.append(f"page {p}: required_when goes on a question; a page rule only shows or hides the page")
        for s, section in enumerate(page.get("sections") or [], 1):
            if section.get("required_when"):
                problems.append(f"page {p} section {s}: required_when goes on a question; a section rule only shows or hides it")
    for where, field, rule in iter_required(plan):
        if not isinstance(rule, dict):
            problems.append(f"{where}: required_when is a rule ({{label, mode, type, conditions}}), not {type(rule).__name__}")
            continue
        if (rule.get("mode") or "requiredWhen") != "requiredWhen":
            problems.append(f"{where}: a required_when rule's mode is requiredWhen, not {rule.get('mode')!r}")
        problems += rule_problems(where, {**rule, "mode": "showWhen"})
        if field.get("required"):
            problems.append(f"{where}: required is true, so it is required on every submission; with required_when it is "
                            "required only when the rule holds: set required to false, or drop required_when")
        if field.get("condition") or field.get("component_rule"):
            problems.append(f"{where}: the question has a show rule and a required-when rule; the package holds one rule per "
                            "question, so leave the required-when for the person to decide (a line on the For you to decide board)")
    return problems


def describe_required(rule: dict | None, index: dict) -> str:
    """'Required when "Are you 18 or older?" is "No"', the tag the canvas puts above a required-when question."""
    if not rule:
        return ""
    text = describe({**rule, "mode": "showWhen"}, index, "field")
    return "Required when" + text.removeprefix("Shows when") if text.startswith("Shows when") else text


def _short(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3].rsplit(" ", 1)[0] + "..."


# The package's operators in words: for a number or text, and for a date
COMPARED = {"<": ("is less than", "is before"), ">": ("is more than", "is after"),
            "<=": ("is at most", "is on or before"), ">=": ("is at least", "is on or after")}
WORDS = {"CONTAINS": "contains", "INCLUDES": "includes", "EXCLUDES": "does not include"}
ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
CHOSEN_BOOLEANS = ("radio", "radiobuttons", "picklist")  # a checkbox drawn as two choices (booleanType__c)


def _bare(name) -> str:
    return str(name or "").replace("*__", "FlowToolKit__").removeprefix("FlowToolKit__")


def _controller(condition: dict, index: dict, on: str = "") -> dict | None:
    """The question a condition reads, said by the field the build writes: on the rule's own object first (controller.py), whichever way the plan
    spells the namespace. A source id stands in only when the condition has no field: a rule on a calculated field (an age) reads no question of the form."""
    obj, name = controller.split(condition.get("field"), on)
    if name:
        own = next((f for k, f in index.items() if isinstance(k, tuple) and controller.is_read({"field": condition["field"]}, None, [k[1]], frozenset({k[0]}), on)), None)
        if own:
            return own
        return next((index[k] for k in (name, _bare(name), "FlowToolKit__" + _bare(name)) if k in index), None)
    return index.get(condition.get("source_id"))


def _boolean_words(controller: dict | None) -> tuple[str, str]:
    if (controller or {}).get("control") == "Checkbox" and controller.get("variant") in CHOSEN_BOOLEANS:
        pair = str(built.keys(controller).get("booleanPicklistTypeOverride__c") or "Yes/No").split("/")
        if len(pair) == 2:
            return f"is “{pair[0]}”", f"is “{pair[1]}”"
    return "is checked", "is not checked"


def _date(value) -> str | None:
    found = ISO_DATE.match(str(value or ""))
    if not found or not 1 <= int(found[2]) <= 12:
        return None
    return f"{MONTHS[int(found[2]) - 1]} {int(found[3])}, {found[1]}"


def _value_label(controller: dict | None, value) -> str:
    for option in options_of(controller or {}):
        if str(option["value"]) == str(value):
            return str(option["label"])
    return _date(value) or str(value)


def _said(condition: dict, controller: dict | None) -> str:
    """One condition in words, with the operator and value the build writes."""
    op, value = condition["operator"], condition.get("value")
    yes, no = _boolean_words(controller)
    boolean = str(value).lower() if op in ("==", "!=") and not options_of(controller or {}) else ""
    if op == "TRUE" or (op, boolean) in (("==", "true"), ("!=", "false")):
        return yes
    if op == "FALSE" or (op, boolean) in (("==", "false"), ("!=", "true")):
        return no
    if op == "BLANK":
        return "is blank"
    if op == "NOTBLANK":
        return "is not blank"
    if op in COMPARED:
        date = _date(value)
        return f"{COMPARED[op][1 if date else 0]} {date or value}"
    return f"{WORDS.get(op) or ('is not' if op == '!=' else 'is')} “{_short(_value_label(controller, value), 40)}”"


def said(condition: dict, index: dict) -> str:
    """One condition of the plan in the tag's own words: 'includes “Gardening”', 'is at least 18'."""
    return _said(condition, _controller(condition, index))


def shown_value(condition: dict, index: dict) -> str:
    """The answer a condition compares, in the words the form shows."""
    return _value_label(_controller(condition, index), condition.get("value"))


def describe(rule: dict | None, index: dict, level: str = "section") -> str:
    """'Shows when "Interest" is "Volunteering" or "Mentoring"', the tag the canvas puts above a governed field or section.
    Its operators, values, logic and mode are the ones build-template writes (built.rule), not a second reading of the plan."""
    if not rule:
        return ""
    rule = rulelogic.fitted(rule, lambda c: _controller(c, index, rule.get("object") or ""))  # asked as its question saves its answer, which is how it is built
    written = built.rule(rule, level)
    opening = "Hides when" if written["mode"] == "hideWhen" else "Shows when"
    conds = rule.get("conditions") or []
    age = [c for c in conds if str(c.get("field") or "").endswith("_Age_Calculated__c")]
    compared = [c for c in age if c.get("operator") in AGE_WORDS]
    if len(compared) == 1 and len(age) == len(conds) and all(c is compared[0] or c.get("operator") == "NOTBLANK" for c in age):
        return f"{opening} Age (Calculated) is {AGE_WORDS[compared[0]['operator']]} {compared[0].get('value')}"
    joiner = " or " if written["type"] == "OR" else " and "
    parts: list = []
    for given, c in zip(rule.get("conditions") or [], written["conditions"]):
        asked = _controller(given, index, rule.get("object") or "")
        label = _short((asked or {}).get("label") or _bare(c["field"]).removesuffix("__c").replace("_", " ").strip() or "a question", 60)
        said = _said(c, asked)
        # Several values of one question read as one phrase: "is A or B"; "is none of A, B" when every one must hold
        same = next((p for p in parts if p["field"] == c["field"] and p["operator"] == c["operator"]), None)
        together = c["operator"] == "==" or (c["operator"] == "!=" and written["type"] == "AND")
        if same and together and written["type"] != "CUSTOM" and "“" in said and "“" in same["said"][0]:
            same["said"].append(said)
        else:
            parts.append({"field": c["field"], "operator": c["operator"], "label": label, "said": [said]})

    def phrase(part: dict) -> str:
        first, *rest = part["said"]
        if rest and part["operator"] == "!=":
            return f"“{part['label']}” is none of " + ", ".join(s.removeprefix("is not ") for s in part["said"])
        return f"“{part['label']}” " + joiner.join([first] + [s.removeprefix("is ") for s in rest])

    texts = [phrase(p) for p in parts]
    if not texts:
        return f"{opening} a rule is met"
    if written["type"] == "CUSTOM" and written["logic"]:
        return f"{opening} " + "; ".join(f"({n}) {t}" for n, t in enumerate(texts, 1)) + f"; logic {rulelogic.in_words(written['logic'])}"
    return f"{opening} " + (joiner + "when ").join(texts)


def rule_level(where: str) -> str:
    """The level of a rule iter_rules names: a field's rule is written into its component, the others onto their record."""
    return "field" if " field " in where else "section"


def alternatives(rule: dict | None):
    """(controlling field, [values]) when a rule shows its content for some answers to one question; None otherwise.

    Sections shown by different answers to one question are alternatives: a respondent sees one set, so only the
    longest set counts toward the time to complete."""
    if not rule:
        return None
    conds = rule.get("conditions") or []
    fields = {c.get("field") or c.get("source_id") for c in conds}
    if len(fields) != 1 or not conds or any(c.get("operator") not in ("==", "INCLUDES") for c in conds):
        return None
    if len(conds) > 1 and rule.get("type") != "OR":
        return None
    return fields.pop(), [str(c.get("value")) for c in conds]


def unread_problems(plan: dict) -> list[str]:
    """A rule that reads a field no question on the form fills: the question was removed, or moved to another field, and the
    rule stayed behind. The build stops partway on such a rule, so the design says it first. The package's calculated age
    is no question of the form, and a rule may read it."""
    index = field_index(plan)
    for _, _, field in iter_fields(plan):
        for column in (field.get("repeater") or {}).get("columns") or []:
            if column.get("field"):
                index.setdefault(column["field"], column)
    # A component the org already has (reuse, update) may hold questions the plan does not list: then the plan cannot say
    components = {c.get("key"): c for c in plan.get("components") or []}
    if any(not section.get("fields") and (components.get(section.get("component")) or {}).get("decision") in ("reuse", "update")
           for page in plan.get("pages") or [] for section in page.get("sections") or []):
        return []
    problems = []
    for where, rule in iter_rules(plan):
        for n, c in enumerate(rule.get("conditions") or [], 1):
            name = c.get("field")
            if not name or str(name).endswith("_Age_Calculated__c") or _controller(c, index, rule.get("object") or ""):
                continue
            problems.append(f"{where}: the rule {rule.get('label') or ''!r} reads {name} (condition {n}), which no question on this form "
                            "fills: the question was removed or moved to another field. Point the condition at the question's field, "
                            "or take the rule out")
    return problems


WEAK = {"a", "an", "the", "of", "from", "to", "on", "at", "for", "by", "with", "and", "or", "is", "are", "not", "no", "when", "if", "than", "your", "their", "its"}


def short_label(label: str) -> str:
    """A rule's name cut at a word, in the characters the package holds: never ending on a word that needs the next one."""
    if len(label) <= LABEL_MAX:
        return label
    words = label.split()
    while len(words) > 1 and (len(" ".join(words)) > LABEL_MAX or words[-1].lower().strip(",.;:") in WEAK):
        words.pop()
    return " ".join(words)[:LABEL_MAX].rstrip(" ,.;:")


def fit_labels(plan: dict) -> list[str]:
    """Each rule name over the limit, shortened in place, one line each: a length is never a reason for another run (issue 741)."""
    out = []
    payment = (plan.get("payment") or {}).get("condition") if isinstance(plan.get("payment"), dict) else None
    for where, rule in [*iter_rules(plan), *((where, rule) for where, _, rule in iter_required(plan)), ("the payment step", payment)]:
        if not isinstance(rule, dict):
            continue
        label = str(rule.get("label") or "")
        if len(label) > LABEL_MAX:
            rule["label"] = short_label(label)
            out.append(f"{where}: the rule's name {label!r} is over {LABEL_MAX} characters, so it reads {rule['label']!r}")
    return out


def rule_problems(where: str, rule: dict) -> list[str]:
    """What the build refuses: no label, a label over 40 characters, a condition without its field, operator or value. And
    what it cannot write: a field's rule goes in the component, which only ever shows the field, so it cannot hide one."""
    problems = []
    if rule.get("mode") == "hideWhen" and rule_level(where) == "field":
        problems.append(f"{where}: a field's rule is always built as show when; write the opposite condition, or put the hide rule on its section")
    label = rule.get("label")
    if not label:
        problems.append(f"{where}: rule has no label (Form Builder lists rules by it; name the purpose, such as 'Volunteering chosen')")
    elif len(label) > LABEL_MAX:
        problems.append(f"{where}: rule label {label!r} is over {LABEL_MAX} characters")
    elif "__c" in label:
        problems.append(f"{where}: rule label {label!r} is an API name; name the purpose in plain words")
    if rule.get("type") not in ("AND", "OR", "CUSTOM"):
        problems.append(f"{where}: rule type must be AND, OR or CUSTOM")
    if rulelogic.problem(rule):
        problems.append(f"{where}: {rulelogic.problem(rule)}")
    problems += [f"{where}: {x}" for x in rulelogic.unread(rule)]
    conds = rule.get("conditions") or []
    if not conds:
        problems.append(f"{where}: rule has no conditions")
    for n, c in enumerate(conds, 1):
        missing = [k for k in ("field", "operator") if not c.get(k)]
        if c.get("value") is None and c.get("operator") not in NO_VALUE:
            missing.append("value")
        if missing:
            problems.append(f"{where}: condition {n} is missing {', '.join(missing)}")
        if c.get("operator") and c["operator"] not in OPERATORS:
            problems.append(f"{where}: condition {n} operator {c['operator']!r} is not one the package evaluates ({', '.join(OPERATORS)})")
        if " | " in str(c.get("value", "")) or " & " in str(c.get("value", "")):
            problems.append(f"{where}: condition {n} value {c.get('value')!r} holds a second question; give it its own condition")
    return problems
