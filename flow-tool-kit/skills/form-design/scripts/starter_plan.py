#!/usr/bin/env python3
"""Write a starter plan.json from a form's source, so the first canvas is drawn within a minute and Claude edits a plan
instead of writing one.

    python3 starter_plan.py _forms/<slug> [--look original|optimised] [--name TEXT] [--kind KIND] [--edition paid|free]
                            [--org-id 00D...] [--words "<the person's words>"] [--force]

Reads `_forms/<slug>/ir.json` (form-migrate's, or brief mode's) and `mappings.json` beside it when form-migrate wrote one.
Writes `_forms/<slug>/plan.json`: every question in the source's order, in its own section and page, with a control, a
variant, widths at three sizes, a Salesforce target (the field form-migrate proposed, else a proposed new Form Submission
field that the draw moves to a packaged field when one holds it), the source's required flags and show/hide rules kept as
they are, a confirmation message with a placeholder contact, and the defaults taken listed as assumptions. The form-type
rules (row, buttons, page times, spacing, tokens) are then written by draw_plan.py, as for any plan, so nothing here
repeats them.

Nothing is read from the org and no catalog is needed: every component is marked `reason: "no catalog"`, and the later
publishes add the reuse questions and the catalog's choices. A plan.json that exists is never overwritten without --force,
because it holds what Claude and the person already decided.

--look is the person's answer to "look like your original, or optimised for Flow Tool Kit?": required for a source form
(the drawing stops on a source form whose look was not asked), not asked for a brief.

Then draw it in the same command:
    python3 starter_plan.py _forms/<slug> --look original && python3 draw_plan.py _forms/<slug>/plan.json --mode chat

Exit codes: 0 written, 1 refused (the reason is printed), 2 the source could not be read.
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from formdesign import agerule, conditions as rulewords, commonshape, consistency, fieldfit, ladder, original as originalrule, planrules, starterlook, suggestions  # noqa: E402
import canvas_state  # noqa: E402  this org's entry in the project config
import draw_plan  # noqa: E402  the project config, found as the draw finds it
import addressparts  # noqa: E402  on the path through draw_plan
import buildlist  # noqa: E402  who fills the form in, from the person's words
import apiname  # noqa: E402  a name Salesforce takes, made from the form's or a question's words
import fieldmeaning  # noqa: E402
import pagewords  # noqa: E402  the packaged footer
import siblings  # noqa: E402
import rulelogic  # noqa: E402  the logic of a rule that mixes "and" and "or", as the package reads it (issue 830)
import otherparty  # noqa: E402  whose answer a question asks for (issue 666)
import patterns  # noqa: E402  the design system's common sections: the signature's parts, in order


NO_CATALOG = "no catalog"
# Questions the source holds that a respondent never answers
NOT_ASKED = ("hidden", "submit", "button", "reset", "image", "password")
CHOICE = ("choice-group", "select", "radio", "multiselect")
# (control, variant) by the source's input type; a choice question is decided below by its options
CONTROLS = {
    "email": ("FormattedInput", "email"),
    "tel": ("FormattedInput", "phone"),
    "url": ("FormattedInput", "url"),
    "number": ("NumberInput", "standard"),
    "date": ("DateInput", "standard"),
    "datetime": ("DateInput", "standard"),
    "datetime-local": ("DateInput", "standard"),
    "textarea": ("TextArea", "standard"),
    "file": ("FileUpload", "standard"),
    "signature": ("SignaturePad", "standard"),
}
# Widths at large, medium and small, by control: the house widths (form-house-rules.md, Controls and widths)
WIDTHS = {"TextArea": [12, 12, 12], "Picklist": [12, 12, 12], "MultiPicklist": [12, 12, 12], "Checkbox": [12, 12, 12],
          "FileUpload": [12, 12, 12], "SignaturePad": [12, 12, 12], "FormattedInput": [6, 6, 12], "DateInput": [4, 6, 12],
          "NumberInput": [4, 6, 12], "TextInput": [6, 6, 12]}
KINDS = ("registration", "application", "survey", "intake", "consent", "request", "donation", "feedback", "other")
CONTACT_PLACEHOLDER = "[program contact]"
# A signer's printed name says "print" ("Printed Name", "Print name"): a bare "Reference 1 Name" is another question
PRINTED = re.compile(r"\bprint(ed)?\b.*\bname\b|\bname\b.*\(print(ed)?\)", re.I)
# The packaged field's type, when form-migrate placed the question on one
FIELD_TYPES = {"Email": ("FormattedInput", "email"), "Phone": ("FormattedInput", "phone"), "Date": ("DateInput", "standard")}
WEEKDAY = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b\W*$", re.I)


def read_unsure(ir: dict, folder: pathlib.Path) -> str:
    """The one thing a fillable PDF's read is unsure of and nobody answered: form-migrate's own gate (plan_form.py), on every surface.
    A sure read waits for nobody: the first canvas is its check (issue 726)."""
    try:
        sys.path.insert(0, siblings.find(str(HERE.parent), "form-migrate", "scripts", markers=["plan_form.py"]))
        import plan_form  # noqa: E402
    except (siblings.NotFound, ImportError):
        raise SystemExit("Stopped: form-migrate was not found beside this skill, so a fillable PDF's read cannot be checked. "
                         "Install the whole Flow Tool Kit plugin. Nothing was written.")
    return plan_form.unsure_of(str(folder), ir)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:60] or "form"


def api_name(label: str, used: set) -> str:
    """A proposed custom field's API name from the question's words: at most 40 characters before __c, unique in the plan."""
    words = re.findall(r"[A-Za-z0-9]+", label or "") or ["Question"]
    base = "_".join(w[:1].upper() + w[1:].lower() for w in words)
    base = fieldmeaning.answer_name(apiname.make(base, "Q", 36))
    name, n = base, 2
    while name.lower() in used:
        name, n = f"{base[:33]}_{n}", n + 1
    used.add(name.lower())
    return f"{name}__c"


def option_labels(field: dict) -> list[str]:
    out = []
    for option in field.get("options") or []:
        label = option.get("label") or option.get("value") if isinstance(option, dict) else option
        if label not in (None, ""):
            out.append(str(label).strip())
    return out


def plan_options(field: dict) -> list:
    """A question's choices as the plan holds them: the stored value, and beside it the words the source prints for the
    choice when they say more ({"label", "value"}: a fillable PDF's "No, I am 16 or 17 (a parent or guardian co-signs
    below)" on the box whose value is "No"). A choice's wording is kept as written, in either look (#419)."""
    out = []
    for option in field.get("options") or []:
        value = option.get("label") or option.get("value") if isinstance(option, dict) else option
        if value in (None, ""):
            continue
        value = str(value).strip()
        printed = str(option.get("label_as_printed") or "").strip() if isinstance(option, dict) else ""
        out.append({"label": printed, "value": value} if printed and printed != value else value)
    return out


# A choice control's own instruction: the control already shows it (checkboxes take several, a choice takes one)
OWN_INSTRUCTION = {"MultiPicklist": re.compile(r"(please\s+)?(check|select|choose|pick|tick|mark)\s+(all|any|as many as)\s+(that|which)?\s*apply"),
                   "Picklist": re.compile(r"(please\s+)?(check|select|choose|pick|tick|mark)\s+(only\s+)?one")}


def restates(help_text: str, label: str, control: str | None) -> bool:
    """Whether a question's helper text adds nothing: it repeats the label, or it is only the control's own instruction
    ("Check all that apply." under checkboxes). Issue 472: the PDF's "Check all that apply." showed under the days'
    checkboxes. Any other helper keeps the source's words."""
    def plain(text):
        return " ".join(re.findall(r"[a-z0-9']+", str(text or "").lower()))
    said = plain(help_text)
    if not said or said == plain(label):
        return True
    own = OWN_INSTRUCTION.get(control or "")
    return bool(own and own.fullmatch(said))


def control_for(field: dict, mapped_name: str | None = None) -> tuple[str, str]:
    kind = (field.get("input_type") or field.get("tag") or "text").lower()
    options = option_labels(field)
    if kind == "checkbox":
        return ("MultiPicklist", "multiselectcheckbox") if len(options) > 1 else ("Checkbox", "standard")
    checks = "checkbox" in " ".join(map(str, field.get("validation") or [])) or field.get("multiple")
    if kind in ("multiselect", "checkbox-group") or (kind == "choice-group" and checks and len(options) > 1):
        return "MultiPicklist", "multiselectcheckbox"
    if kind in CHOICE and len(options) == 1:  # one box to tick: an agreement or a yes
        return "Checkbox", "standard"
    if kind in CHOICE or (kind == "text" and options):
        return ("Picklist", "radio") if len(options) <= 5 else ("Picklist", "standard")
    if kind == "text" and field.get("source_kind") != "signature":
        typed = packaged_type(mapped_name) or consistency.typed(field)
        if typed:
            return typed
    return CONTROLS.get(kind, ("TextInput", "standard"))


def packaged_type(name: str | None) -> tuple[str, str] | None:
    """The control a packaged Form Submission field's own type gives (an Email, Phone or Date field), or None."""
    if not name:
        return None
    from formdesign import fieldfit  # noqa: E402  the package's own field list
    row = next((r for r in fieldfit.packaged_rows() if r.get("name") == name), None)
    return FIELD_TYPES.get((row or {}).get("type"))


def targets(folder: pathlib.Path) -> dict:
    """(field, new) form-migrate proposed for each source id (mappings.json): an existing or packaged field, or a field to
    create, kept as new so the draw's field ladder still moves it to a packaged one when one holds it."""
    path = folder / "mappings.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    out = {}
    for row in (data.get("rows") if isinstance(data, dict) else data) or []:
        name = str(row.get("Form Submission Field Name") or "").strip()
        new = bool(re.search(r"\b(create|new)\b", str(row.get("Disposition") or ""), re.I))
        # An address part alone is the Address component's business (all five parts): left to the later pass
        if row.get("Field ID") and re.fullmatch(r"[A-Za-z0-9_]+__c", name) and not addressparts.loose_part({"field": name}):
            out[row["Field ID"]] = (name, new)
    return out


SUBMISSION_NAMES = {"form_submission", "form_submission__c", "flowtoolkit__form_submission__c"}
WRITES = {"create", "update", "upsert", "write", "insert"}
PERSON_WORDS = re.compile(r"\b(first name|last name|full name|your name|e-?mail)\b", re.I)
ORGANIZATION_WORDS = re.compile(r"\b(organi[sz]ation|company|business|agency|employer)( name)?\b", re.I)


def target_objects(ir: dict, folder: pathlib.Path) -> tuple[list[str], str]:
    """The objects the form creates or updates (plan.json intake.objects, after Form_Submission), and where they came from:
    form-migrate's mappings (Target Object), else the source's own connector (its steps that write a record). ([], "")
    when neither names one."""
    path = folder / "mappings.json"
    if path.exists():
        data = json.loads(path.read_text())
        named = {o.strip() for row in (data.get("rows") if isinstance(data, dict) else data) or []
                 for o in str(row.get("Target Object") or "").split(",") if o.strip()}
        named = sorted(o for o in named if o.lower() not in SUBMISSION_NAMES)
        if named:
            return named, "form-migrate's mappings"
    nodes = ((ir.get("connector") or {}).get("nodes")) or []
    written = set()
    for node in nodes.values() if isinstance(nodes, dict) else nodes:
        action = str(node.get("action") or "write").lower()
        lookup = node.get("lookup") or {}
        upserts = action == "lookup" and node.get("mappings") and re.search(r"create|update", f"{lookup.get('on_no_match')} {lookup.get('on_one_match')}", re.I)
        if node.get("sobject") and (action in WRITES or upserts):
            written.add(str(node["sobject"]))
    named = sorted(o for o in written if o.lower() not in SUBMISSION_NAMES)
    return (named, "the source's connector") if named else ([], "")


def suggested_objects(ir: dict) -> tuple[list[str], str]:
    """With no source naming them: the objects the form's questions point to, as a suggestion only, with the reason."""
    labels = " ".join(str(f.get("label") or "") for f in ir.get("fields") or [])
    out, why = [], []
    if PERSON_WORDS.search(labels):
        out.append("Contact")
        why.append("it asks a person's name or email")
    if ORGANIZATION_WORDS.search(labels):
        out.append("Account")
        why.append("it asks about an organization")
    return out, " and ".join(why)


def condition_for(field: dict, rules: dict, by_option: dict, placed: dict, entries: dict | None = None,
                  hidden: set = frozenset()) -> dict | None:
    """The source's show/hide rule on this question, as the plan writes one, when it reads a single choice of a question
    already placed; anything else stays in the rule's words for Claude to finish (show_when) and is listed."""
    rule = rules.get(field.get("id"))
    if not rule:
        return None
    coded = when_condition(rule, placed)
    if coded:
        return coded
    if (rule.get("tree") or {}).get("op") or (entries or {}).get(by_option.get((rule.get("tree") or {}).get("ref"), ("",))[0], {}).get("control") == "DateInput":  # several choices, or "not": "Morning or Evening" was refused until the chat retyped it (issue 717)
        coded = page_condition(seen_part(rule, by_option, hidden), by_option, {i: e for i, e in (entries or {}).items() if i in placed})
        if coded:
            return coded
    refs = rule.get("references") or []
    words = rule.get("reads_as") or rule.get("expression") or ""
    if len(refs) == 1 and refs[0] in by_option and by_option[refs[0]][0] in placed:
        owner, value = by_option[refs[0]]
        operator, saved = compared((entries or {}).get(owner) or {}, value)
        return {"label": short_rule(f"{value} chosen"), "show_when": f"{owner} = {value}", "object": "Form_Submission__c", "mode": "showWhen",
                "type": "AND", "conditions": [{"field": placed[owner], "operator": operator, "value": saved, "source_id": owner}]}
    return {"label": "Shown by the source's rule", "show_when": words or json.dumps(rule.get("tree") or refs)}


def seen_part(rule: dict, by_option: dict, hidden: set) -> dict:
    """The rule without the choices of a hidden value in an "or": nobody can choose one, so the rest is what a person's answers can do.
    hiddenrules.py names the part left out on every draw. A rule on hidden values alone, or an "and" with one, stays whole."""
    tree = rule.get("tree") or {}
    if tree.get("op") != "or":
        return rule
    kept = [p for p in tree.get("operands") or [] if not (isinstance(p, dict) and by_option.get(p.get("ref"), ("",))[0] in hidden)]
    return {**rule, "tree": {**tree, "operands": kept}} if kept else rule


def compared(controller: dict, value: str, equal: bool = True) -> tuple[str, str]:
    """(operator, value) for one choice of a question, as the question saves it: a question of several choices holds the
    choice among others (INCLUDES), never only that one; a single box saves true, whatever words stand beside it (issue 656). A
    field may hold its own value for the choice's words (issue 741)."""
    value = rulewords.stored_value(controller, value)
    if controller.get("control") == "MultiPicklist":
        return "INCLUDES" if equal else "EXCLUDES", value
    return "==" if equal else "!=", "true" if controller.get("control") == "Checkbox" else value


def in_view(controller: dict, value: str) -> str:
    """The choice as a rule's own words say it: as the form shows it, a single box as ticked."""
    return "true" if controller.get("control") == "Checkbox" else value


def short_rule(label: str) -> str:
    """A rule's name in the 40 characters the package holds."""
    return label if len(label) <= 40 else "Shown by the answer chosen"


def when_condition(rule: dict, placed: dict) -> dict | None:
    """A rule the read gives as conditions already (a fillable PDF's script, issue 536: ``when``, each {source_id, operator,
    value}, and ``logic``) in the plan's shape, when every question it reads is placed; a question of several boxes reads
    INCLUDES and EXCLUDES. None otherwise, so the rule's words are kept."""
    when = rule.get("when") or []
    if not when or any(w.get("source_id") not in placed for w in when):
        return None
    conditions = [{"field": placed[w["source_id"]], "operator": w["operator"], "source_id": w["source_id"],
                   **({"value": w["value"]} if w.get("value") is not None else {})} for w in when]
    said = (" and " if rule.get("logic") == "AND" else " or ").join(
        f"{w['source_id']} {w['operator']}" + (f" {w['value']}" if w.get("value") is not None else "") for w in when)
    values = [str(w.get("value")) for w in when if w.get("value") is not None]
    label = f"{' or '.join(values)} chosen" if values and all(w["operator"] in ("==", "INCLUDES") for w in when) else "Shown by the source's script"
    return {"label": label if len(label) <= 40 else "Shown by the source's script", "show_when": said, "object": "Form_Submission__c",
            "mode": "showWhen", "type": "AND" if rule.get("logic") == "AND" or len(when) == 1 else "OR", "conditions": conditions}


def required_when(ir: dict, entries: dict, placed: dict) -> None:
    """A source's required toggle (a fillable PDF's script, action "require") as the question's `required_when` (issue
    549): the package's question Display "Require when conditions are met". Only on a question that has no show rule (the
    package holds one rule per question) and is not required on every submission, once every question the rule reads is
    placed; any other toggle stays a line on the For you to decide board (boards.script_notes)."""
    for rule in ir.get("conditions") or []:
        entry = entries.get(rule.get("element_id"))
        if rule.get("action") != "require" or not entry or entry.get("condition") or entry.get("required"):
            continue
        coded = when_condition(rule, placed)
        if coded:
            label = coded["label"] if coded["label"] != "Shown by the source's script" else "Required by the source's script"
            entry["required_when"] = {**coded, "label": label, "mode": "requiredWhen"}


def option_owners(ir: dict) -> dict:
    """{option id: (its question's id, its words)}: what a source's rule on a choice reads."""
    out = {option["id"]: (field.get("id"), str(option.get("label") or option.get("value") or "").strip())
           for field in ir.get("fields") or [] for option in field.get("options") or [] if isinstance(option, dict) and option.get("id")}
    # Written in a description's own words: an age on a date question, or a choice of the question in other capitals. Any other words are no answer it can have: the question alone, so the rule is said as not kept (issue 796)
    known = {str(f.get("id")): f for f in ir.get("fields") or []}
    for ref in (ref for c in ir.get("conditions") or [] for ref in map(str, c.get("references") or []) if "::" in ref and ref not in out):
        sid, _, words = ref.partition("::")
        field = known.get(sid) or {}
        choice = next((mine for i, mine in out.items() if mine[0] == field.get("id") and mine[1].casefold() == words.strip().casefold()), None) if field else None
        if field:
            out[ref] = choice or (field.get("id"), words.strip() if field.get("input_type") == "date" and agerule.compared(words) else "")
    return out


def page_condition(rule: dict, by_option: dict, entries: dict) -> dict | None:
    """The source's rule on a whole page (a Google Form's "go to section" branching, read by form-migrate as the section's
    condition over every path that reaches it), as a page rule in the plan's rule shape (plan-pages-fields.md, Rules): Flow Tool
    Kit has no "go to page", so the page is shown only when an answer that leads to it is chosen. One condition per
    choice, joined by OR (or AND, or a single NOT, as the read's tree says); two controlling questions are one condition
    per question and choice. Mixed logic is a CUSTOM rule (issue 726). A choice of a question not on the form gives None: the source
    check then names the rule for the person (rule.missing), never a guess."""
    tree = rule.get("tree") or {}
    op = tree.get("op")
    leaves = tree.get("operands") if op in ("or", "and") else [tree]
    found = []
    for leaf in leaves or []:
        negated = isinstance(leaf, dict) and leaf.get("op") == "not"
        leaf = leaf.get("operand") if negated else leaf
        ref = leaf.get("ref") if isinstance(leaf, dict) else None
        if isinstance(leaf, dict) and leaf.get("op"):
            return mixed_condition(tree, by_option, entries)
        if ref not in by_option or by_option[ref][0] not in entries or not by_option[ref][1]:
            return None
        if entries[by_option[ref][0]].get("control") == "DateInput":
            return mixed_condition(tree, by_option, entries)  # an age is two conditions
        found.append((negated, *by_option[ref]))
    if not found:
        return None
    if len(found) > 1 and any(negated for negated, _, _ in found):
        return mixed_condition(tree, by_option, entries)
    written, words = [], []
    for negated, owner, value in found:
        controller = entries[owner]
        operator, saved = compared(controller, value, not negated)
        written.append({"field": controller["field"], "operator": operator, "value": saved, "source_id": owner})
        words.append(f"{owner} {'!=' if negated else '='} {in_view(controller, value)}")
    joiner = " and " if op == "and" else " or "
    label = f"{joiner.join(value for _, _, value in found)} {'not chosen' if found[0][0] else 'chosen'}"
    return {"label": label if len(label) <= 40 else "Shown by the answers that lead here",
            "show_when": joiner.join(words),
            "object": "Form_Submission__c", "mode": "showWhen", "type": "AND" if op == "and" or len(found) == 1 else "OR",
            "conditions": written}


def mixed_condition(tree: dict, by_option: dict, entries: dict) -> dict | None:
    """A rule that joins "and", "or" and "not", with the package's own custom logic over its conditions: AND(1,OR(2,3)). A "not" is
    written into its condition, or turned over the group it stands before. None when a choice it reads is not on the form."""
    written, words, ages = [], [], []

    def walk(node, negated: bool, inside: bool) -> str:
        if node.get("op") == "not":
            return walk(node["operand"], not negated, inside)
        if node.get("op") in ("and", "or"):
            join = " AND " if (node["op"] == "and") != negated else " OR "
            parts = [walk(part, negated, True) for part in node["operands"]]
            return f"({join.join(parts)})" if inside and len(parts) > 1 else join.join(parts)
        owner, value = by_option[node["ref"]]
        if entries[owner].get("control") == "DateInput":
            op, years = agerule.compared(value) or {}[value]  # words that give no age: a KeyError, and no rule
            first = len(written) + 1
            written.extend(agerule.tests(owner, op, years, not negated))
            words.extend([f"{owner} is answered", f"{owner} {'!=' if negated else '='} {value}"])
            ages.append(agerule.named(agerule.TURNED[op] if negated else op, years))
            return f"({first} AND {first + 1})" if inside else f"{first} AND {first + 1}"
        if not value:
            raise KeyError(node["ref"])  # words that are no choice of it: no rule
        operator, saved = compared(entries[owner], value, not negated)
        written.append({"field": entries[owner]["field"], "operator": operator, "value": saved, "source_id": owner})
        words.append(f"{owner} {'!=' if negated else '='} {in_view(entries[owner], value)}")
        return str(len(written))

    try:
        logic = walk(tree, False, False)
    except (KeyError, TypeError, AttributeError):
        return None
    if ages and len(written) == 2:  # one age and nothing beside it
        return {"label": ages[0], "show_when": words[1], "object": "Form_Submission__c", "mode": "showWhen", "conditions": written, "type": "AND"}
    joins = {j for j in ("AND", "OR") if j in logic}
    said = re.sub(r"\d+", lambda n: words[int(n[0]) - 1], logic).replace(" AND ", " and ").replace(" OR ", " or ")
    return {"label": "Shown by the answers chosen", "show_when": said, "object": "Form_Submission__c", "mode": "showWhen",
            "conditions": written, **({"type": "CUSTOM", "custom": rulelogic.packaged(logic)} if len(joins) > 1 else {"type": joins.pop() if joins else "AND"})}


def page_of(structure: list) -> dict:
    """Each structure id's page: the page it is, or the page above it."""
    nodes = {n.get("id"): n for n in structure if n.get("id") is not None}

    def up(node_id, seen=()):
        node = nodes.get(node_id)
        if node is None or node_id in seen:
            return None
        if node.get("tag") == "page":
            return node_id
        return up(node.get("parent_id"), (*seen, node_id))

    return {node_id: up(node_id) for node_id in nodes}


NOT_SECTIONS = ("page", "content", "form")  # a page, a text block and a corpus's form are never a question's section
REPEAT_MAX = 99  # a Repeater's maximum when the source states none (repeating-rows: room for as many as they need)


def title_of(node: dict | None) -> str:
    """A structure node's title as the respondent reads it: its label, else an id that is words (a Google Forms section's
    title is its id). Never a source's id ("tfa_193"): a layout group has no title of its own."""
    if not node:
        return ""
    for text in (node.get("label"), node.get("id") if not node.get("label") else None):
        text = str(text or "").strip()
        if text and not planrules.looks_like_id(text):
            return text
    return ""


def place_of(field: dict, nodes: dict) -> tuple[str, str | None]:
    """(section key, repeat key) for a question: its nearest titled section, walking up from the group it sits in, else its
    page; and the group that repeats, when the question is in one (a one-question repeat stays a question)."""
    node_id = field.get("section_id") if field.get("section_id") in nodes else field.get("section_path")
    repeat, seen = None, set()
    while node_id in nodes and node_id not in seen:
        seen.add(node_id)
        node = nodes[node_id]
        if node.get("tag") == "page":
            return node_id, repeat
        if repeat is None and node.get("repeat") and not node.get("repeats_field"):
            repeat = node_id
        if node.get("tag") not in NOT_SECTIONS and title_of(node):
            return node_id, repeat
        node_id = node.get("parent_id")
    return field.get("section_id") or field.get("section_path") or "", repeat


def dateparts():
    """form-migrate's date reader (formmigrate.dateparts), the one place a date asked as Month, Day and Year lists is found
    and asked as one date question, or None when form-migrate is not beside this skill."""
    try:
        sys.path.insert(0, siblings.find(str(HERE.parent), "form-migrate", "scripts", markers=["plan_form.py"]))
        from formmigrate import dateparts as module  # noqa: E402
    except (siblings.NotFound, ImportError):
        return None
    return module


def date_groups(ir: dict) -> dict:
    """{source id: its date group}: the first of a Month, Day and Year trio is asked as one date question, the others fold in."""
    module = dateparts()
    source, by_id = {f.get("id"): f.get("label") for f in ir.get("read_fields") or []}, {f.get("id"): f for f in ir.get("fields") or []}
    return {i: group for group in (module.groups(ir) if module else []) for i in group.ids  # three a spec only words as a date are no date of the source's
            if module.one_date([{**by_id[x], "label": source.get(x) or by_id[x].get("label")} for x in group.ids])}


def is_one_date(question: dict, parts: list) -> bool:
    """Whether build folded these source questions into this one: they are one date by the date reader's own rule, wherever a spec put them (the first is the
    question itself), and it asks for the date now, not for its Month."""
    module = dateparts()
    if module is None or question.get("options") or (question.get("control") != "DateInput" and module.asks_a_part(question)):
        return False
    return module.one_date(parts)


def text_rule(block: dict, ir: dict, nodes: dict) -> dict | None:
    """The source's show rule on a text of its own: the nearest rule around it (its own, or its group's) that covers no
    question a person sees. None when the text follows its questions' rule or has none. Read on the source's own
    structure (spec_plan.expand stamps it before it moves the text), so a text shown for one answer never always shows
    (issue 656)."""
    rules = {r.get("element_id"): r for r in ir.get("conditions") or [] if r.get("action") != "require"}
    node_id, seen = block.get("id") if block.get("id") in rules else block.get("section"), set()
    while node_id is not None and node_id not in seen:
        seen.add(node_id)
        if node_id in rules:
            return None if any(planrules.seen_in_source(f) and node_id in above(f, nodes) for f in ir.get("fields") or []) else rules[node_id]
        node_id = block.get("section") if node_id == block.get("id") else (nodes.get(node_id) or {}).get("parent_id")
    return None


def above(field: dict, nodes: dict) -> list:
    """The structure ids a question sits in, nearest first."""
    node_id = field.get("section_id") if field.get("section_id") in nodes else field.get("section_path")
    out = []
    while node_id in nodes and node_id not in out:
        out.append(node_id)
        node_id = nodes[node_id].get("parent_id")
    return out


def ruled_texts(ir: dict, nodes: dict, pages: list, pages_by_id: dict, by_option: dict, entries: dict) -> None:
    """Each text with a rule of its own as its own section right after the one it stands in, with that rule: the package
    shows and hides a section, never a line in it. A rule this form cannot read (a hidden value) leaves the text out, and
    sourcetext.py names it with the reason."""
    for block in (ir.get("form") or {}).get("content_blocks") or []:
        rule = block.get("rule") or text_rule(block, ir, nodes)
        coded = page_condition(rule, by_option, entries) if rule else None
        if not coded or not str(block.get("text") or "").strip():
            continue
        key, _ = place_of({"section_id": block.get("section")}, nodes)
        words = block_html(block)
        section = {"_key": (key, block.get("id") or "text"), "Header_Title__c": "", "rich_text": words, "rich_text_source": words,
                   "condition": coded, "fields": []}
        spot = next(((page, s + 1) for page in pages for s in reversed(range(len(page["sections"]))) if page["sections"][s]["_key"][0] == key), None)
        page, at = spot or (next((p for p in pages if p["_key"] in (key, pages_by_id.get(key))), pages[-1]), 0)
        page["sections"].insert(at, section)


def block_html(block: dict) -> str:
    """One text block as rich text, its links kept as links: read as plain words, a policy's link was lost (issue 656)."""
    return f"<p>{linked(str(block.get('text') or '').strip(), block.get('links'))}</p>"


def linked(text: str, links: list | None) -> str:
    """The text escaped for HTML, with each of the source's links around its own words: where the reader found it (``at``),
    else the first place no other link holds, so two "Read more" links each keep their own address (issue 670)."""
    spots: list = []
    for link in links or []:
        words = str(link.get("text") or "")
        places = [link["at"]] if isinstance(link.get("at"), int) else []
        places += [m.start() for m in re.finditer(re.escape(words), text)] if words else []
        at = next((p for p in places if words and text.startswith(words, p) and all(p + len(words) <= a or p >= b for a, b, _ in spots)), None)
        if at is not None:
            spots.append((at, at + len(words), str(link.get("url") or "")))
    out, done = "", 0
    for start, end, url in sorted(spots):
        out += f'{html.escape(text[done:start], quote=False)}<a href="{html.escape(url)}" target="_blank">{html.escape(text[start:end], quote=False)}</a>'
        done = end
    return out + html.escape(text[done:], quote=False)


# The words beside one box that say only yes: the box says that itself. Any other words are part of the question
ONLY_YES = re.compile(r"^\W*(yes|on|true|ok|x|check(ed)?|tick(ed)?|select(ed)?)?\W*$", re.I)


def box_words(field: dict, entry: dict, original: bool) -> None:
    """The words a source prints beside a single box, kept (issue 656: "Check to copy address" and "I certify that ..." were
    lost, a yes or no question having no choice list). A statement the person agrees to is the consent's statement; other
    words are the question's help. A link in the question's own words stays a link in a consent's statement."""
    if field.get("statement"):  # the words the person gave for a consent in their description (first_pass.py)
        entry.update(control="Checkbox", variant="attestation", attestation_text=str(field["statement"]), widths=list(WIDTHS["Checkbox"]))
        return
    if entry.get("control") != "Checkbox":
        return
    words = (option_labels(field) or [""])[0]
    links = next((o.get("links") for o in field.get("options") or [] if isinstance(o, dict)), None)  # a link in the box's own words
    statement = (len(words.split()) > 5 or links) and starterlook.CONSENT.search(words)
    if statement:
        entry.update(variant="attestation", attestation_text=linked(words, links))
    elif not ONLY_YES.match(words) and words.casefold() != str(entry.get("label") or "").casefold() and not entry.get("help"):
        entry["help"] = words
        if original:
            entry["help_source"] = words
    if field.get("links") and not statement and starterlook.CONSENT.search(str(entry.get("label") or "")):
        entry.update(variant="attestation", attestation_text=linked(str(entry["label"]), field["links"]))


LISTS_GONE = "The address pick lists are gone: "


def list_changes(ir: dict, fields: list) -> list:
    """The pick lists an address's parts had in the source, named: the Address component asks each part as typed words or
    its own state list, so a list of the cities served no longer limits the answer (issue 656)."""
    of = {f.get("id"): f for f in ir.get("fields") or []}
    lists: dict = {}
    for f in fields:
        source = of.get(f.get("source_id")) or {}
        if f.get("control") == "Address" and len(source.get("options") or []) > 1:
            lists.setdefault(str(source.get("label") or "").strip(" :*"), []).append(len(source["options"]))
    if not lists:
        return []
    said = ", ".join(f"{label} ({n} choices)" for n, label in sorted(((max(counts), label) for label, counts in lists.items()), key=lambda x: -x[0]))
    return [{"change": f"{LISTS_GONE}{said}",
             "why": "the Address component finds the address by search, so an address outside those lists can be entered too", "kind": "web", "said_first": True}]


def section_words(ir: dict, nodes: dict, skip: set) -> dict:
    """{section key: [the source's text blocks in it]}: a text block in a section, or in a group inside it, stays with that
    section. `skip` holds the words already used (a date's own heading, "Date of Birth:")."""
    out = {}
    for block in (ir.get("form") or {}).get("content_blocks") or []:
        text = str(block.get("text") or "").strip()
        if not text or text.strip(" :") in skip or block.get("rule") or text_rule(block, ir, nodes):
            continue  # a text with a rule of its own is its own section, or named as left out (ruled_texts)
        key, _ = place_of({"section_id": block.get("section")}, nodes)
        if (nodes.get(key) or {}).get("tag") != "page":  # a page's own words are its intro (Details__c), never a section's
            out.setdefault(key, []).append(block)
    return out


def put_words(section: dict, blocks: list, original: bool) -> None:
    """The source's own words in a section: one short line is its subtitle, anything longer, or with a link, its text."""
    if not blocks:
        return
    texts = [str(b["text"]).strip() for b in blocks]
    if len(texts) == 1 and not blocks[0].get("links") and len(texts[0]) <= 140 and len(re.findall(r"[.!?](\s|$)", texts[0])) <= 1:
        section["Header_Subtitle__c"] = texts[0]
        if original:
            section["subtitle_source"] = texts[0]
        return
    section["rich_text"] = "".join(map(block_html, blocks))


def info_pages(ir: dict, pages: list, page_titles: dict, pages_by_id: dict, seen: set) -> list:
    """A page with no questions (an information or instructions page) built from the source's own text blocks on it, in
    the source's page order: one section holding the words as rich text, as the worked example draws its information page,
    titled only by a block's own title that is not the page's (issue 496). Returns the titles of the pages with no
    questions and no words, the only ones still asked for. `seen`: the pages a question was placed on."""
    page_keys = list(page_titles)
    texts: dict = {}
    for block in (ir.get("form") or {}).get("content_blocks") or []:
        text = str(block.get("text") or "").strip()
        key = pages_by_id.get(block.get("section"))
        if text and key in page_keys and key not in seen:
            # Its links stay links, as a section's text keeps them (issue 677)
            texts.setdefault(key, []).append((str(block.get("title") or "").strip(), linked(str(block["text"]), block.get("links"))))
    empty = []
    for key in page_keys:
        if key in seen:
            continue
        if key not in texts:
            empty.append(str(page_titles[key]))
            continue
        title = next((t for t, _ in texts[key] if t and t.lower() != str(page_titles[key]).lower()), "")
        words = "".join(f"<p>{t.strip()}</p>" for _, block in texts[key] for t in re.split(r"\n\s*\n", block) if t.strip())
        page = {"_key": key, "Page_Label__c": str(page_titles[key])[:80], "info": True,
                "sections": [{"_key": (key, None), "Header_Title__c": title[:80], "rich_text": words, "rich_text_source": words,
                              "fields": []}]}  # rich_text_source: the source's own words, so the intro minimum is not asked
        order = page_keys.index(key)
        later = [i for i, p in enumerate(pages) if p["_key"] in page_keys and page_keys.index(p["_key"]) > order]
        pages.insert(later[0] if later else len(pages), page)
    return empty


def fit_values(entry: dict, adds: list) -> None:
    """A packaged choice field form-migrate proposed that lacks some of the question's choices gets them added (add_values,
    said as an assumption); one that offers none of them, or a scale, is a new field instead (the field-fit rule)."""
    from formdesign import fieldfit  # noqa: E402  the package's own field list
    known = fieldfit.packaged().get(fieldfit.bare(entry.get("field")).lower()) if not entry.get("new_field") else None
    values = {str(v).casefold() for v in (known or {}).get("values") or []}
    missing = [o for o in ladder.options(entry) if o.casefold() not in values]
    if not values or not missing:
        return
    if len(missing) == len(entry["options"]) or fieldfit.SCALE.match(fieldfit.bare(entry["field"])):
        entry.update(field=api_name(entry["label"], set()), new_field=True, status="verify",
                     placement="submission: a new field, the proposed one offers none of its choices")
        return
    entry["add_values"] = missing
    adds.append(f"{entry['label']!r} offers {', '.join(missing)}, not in the list its field ({fieldfit.bare(entry['field'])}) comes with")


def repeater(section: dict, node: dict) -> None:
    """A section the source repeats ("Add another school") is a Repeater section: every question of a row on the page, with
    a minimum of 1 and, with no limit stated, a maximum of 99 (repeating-rows). The look's Table choice comes later."""
    section.update(component_type="Repeater", Min__c=1, Max__c=REPEAT_MAX, Enable_New_Action__c=True)
    if node.get("repeat_label"):
        section["New_Action_Button_Label__c"] = str(node["repeat_label"])[:80]
    if (((node.get("section") or {}).get("actions") or {}).get("delete") or {}).get("enabled") is False:  # a Form Template whose rows nobody can remove
        section["Enable_Delete_Action__c"] = False
    if node.get("repeat_by_spec"):  # a spec's "| repeater" on a block the source asks once: commonshape.apply reads it
        section["repeat_by_spec"] = node["repeat_by_spec"]


def likert_section(section: dict, node: dict) -> None:
    """A Likert matrix form-migrate marked (ir.mark_likert): a likert section, its rows the statements, each a radio choice
    on the shared columns (plan-pages-fields.md, inner_type; spec_plan's "| likert"). Every statement stays one question."""
    section["inner_type"] = "likertSection"
    section["likert_columns"] = list(node["likert"].get("columns") or [])


def likert_rows(pages: list) -> None:
    """Each likert section's rows asked on its one scale: Picklist radio, the columns as the choices."""
    for page in pages:
        for section in page["sections"]:
            columns = section.pop("likert_columns", None)
            if section.get("inner_type") != "likertSection" or columns is None:
                continue
            for row in section["fields"]:
                row.update(control="Picklist", variant="radio", options=row.get("options") or list(columns), widths=list(WIDTHS["Picklist"]))


PART_CONTROLS = {"pad": "SignaturePad", "print": "TextInput", "date": "DateInput"}
PART_LABELS = {"print": "Printed name", "date": "Date"}


def signers_of(section: dict, marks: dict) -> dict:
    """{who: {part: field}} for a section's signature questions: form-migrate's marks (fields[].signature, part and who) when
    the source has them, else the respondent's by the words (the signing question, a printed name and a date beside it)."""
    fields = section["fields"]
    if marks:
        out: dict = {}
        for f in fields:
            mark = marks.get(f.get("source_id"))
            if mark and mark.get("part") in PART_CONTROLS:
                out.setdefault(mark.get("who") or "respondent", {}).setdefault(mark["part"], f)
        return out
    sign = next((f for f in fields if f.get("control") != "Checkbox" and planrules.SIGNATURE_WORDS.search(
        f"{f.get('source_id') or ''} {f.get('label') or ''}".replace("_", " "))), None)
    if sign is None:
        return {}
    parts = {"pad": sign}
    for f in fields:
        if f is sign:
            continue
        if "print" not in parts and f.get("control") == "TextInput" and PRINTED.search(f.get("label") or ""):
            parts["print"] = f
        elif "date" not in parts and (f.get("control") == "DateInput" or re.search(r"\bdate\b", str(f.get("label") or ""), re.I)):
            parts["date"] = f
    return {"respondent": parts}


def read_labels(ir: dict) -> dict:
    """{source id: the label the reader gave it}, whatever words a spec or the look shows for it."""
    return {f.get("id"): f.get("label") for f in ir.get("read_fields") or ir.get("fields") or []}


def printed_copies(ir: dict, section: dict) -> int:
    """How many numbered copies of one block ("Reference 1 ...", "Reference 2 ...") the source prints in the source
    section(s) this section's questions come from, listed in the spec or not; 0 when the read says no section."""
    ids = {str(f.get("source_id") or "") for f in section.get("fields") or []} - {""}
    read = ir.get("read_fields") or ir.get("fields") or []  # spec_plan keeps the read's own sections in read_fields
    homes = {f.get("section_id") or f.get("section_path") for f in read if str(f.get("id")) in ids} - {None}
    labels = [f.get("label") for f in read if (f.get("section_id") or f.get("section_path")) in homes]
    return len(patterns.copies(labels)) if labels else 0


def signature_parts(guardian: bool = False) -> dict:
    """{part: field} of the common signature, Printed Name, Date and the pad in that order (design-system/patterns/
    common-sections.json, the guardian's own variant for a parent or guardian); planrules' names when it is not there."""
    names = patterns.field_names("signature", "guardian" if guardian else None)
    if set(names) == set(PART_CONTROLS):
        return names
    return dict(planrules.GUARDIAN_FIELDS if guardian else planrules.SIGNATURE_FIELDS)


def signature(section: dict, marks: dict) -> None:
    """A source that signs is Flow Tool Kit's built-in signature, all three parts in one section (planrules,
    signature_problems): the signing question becomes the pad, a printed name and a date beside it take theirs, and a part
    the source does not ask is added, so the first draw passes. A parent or guardian who signs beside the respondent signs
    on fields of their own, new ones named for the role (planrules.GUARDIAN_FIELDS), never the respondent's: two questions
    on one field and the second signer replaces the first one's answer. A trained common-form pattern of the design
    system, in either look (issue 452)."""
    fields = section["fields"]
    for who, parts in signers_of(section, marks).items():
        sign = parts.get("pad")
        if sign is None:  # a printed name or date whose signature is elsewhere keeps the field form-migrate proposed
            continue
        guardian = who == "guardian"
        names = signature_parts(guardian)
        for part, name in names.items():
            entry = parts.get(part)
            if entry is None:  # a printed name goes before the pad, a date after the signer's last part
                # The respondent signs: every part required, the signature's assumption; a guardian keeps the source's flag
                entry = {"label": PART_LABELS[part], "object": "Form_Submission__c", "required": bool(sign.get("required")) or not guardian}
                at = fields.index(sign) if part == "print" else max(fields.index(f) for f in parts.values()) + 1
                fields.insert(at, entry)
                parts[part] = entry
            for key in ("new_field", "meaning_check"):
                entry.pop(key, None)
            entry.update(control=PART_CONTROLS[part], variant="standard", widths=list(WIDTHS[PART_CONTROLS[part]]))
            if guardian:
                entry.update(field=name, new_field=True, status="verify",
                             placement="submission: a new field for the parent or guardian's own signature, named for the role")
            else:
                entry.update(field=f"FlowToolKit__{name}", placement="submission: the packaged signature", status="supported")


def fit_rows(section: dict) -> None:
    """With the original look, the questions the source prints on one line (source_row) share one grid row: their large
    widths add up to 12 (planrules.row_problems). Known-length answers keep their width and free text takes the rest."""
    runs: list = []
    for f in section["fields"]:
        row = f.get("source_row")
        if f.get("control") == "Address" or row is None:
            runs.append([])
            continue
        if runs and runs[-1] and runs[-1][0].get("source_row") == row:
            runs[-1].append(f)
        else:
            runs.append([f])
    for run in (r for r in runs if r):
        if len(run) == 1:
            run[0]["widths"][0] = 12
            continue
        free = [f for f in run if f.get("control") in ("TextInput", "TextArea") or f.get("variant") == "email"] or [run[-1]]
        total = sum(f["widths"][0] for f in run)
        if total > 12:
            share = 12 // len(run)
            for f in run:
                f["widths"][0] = share
            total = share * len(run)
        free[-1]["widths"][0] += 12 - total


def box_runs(section: dict) -> None:
    """Separate check boxes that are the choices of one question ("Role One-on-One Tutor", "Role Book Drives", as a fillable
    PDF names each box) carry `choice_of`, the words they share, so the ladder's merge makes them one multi-select. A day
    run needs none: a box ending in a day name is a day. A consent, agreement or policy box is its own question,
    and so is a box whose words are a whole question or sentence (planrules.own_question)."""
    fields, i = section["fields"], 0
    while i < len(fields):
        first = fields[i]
        words = str(first.get("label") or "").split()
        if first.get("control") != "Checkbox" or first.get("variant") == "attestation" or len(words) < 2 or WEEKDAY.search(first["label"]) or planrules.own_question(first["label"]):
            i += 1
            continue
        run = [first]
        while (i + len(run) < len(fields) and fields[i + len(run)].get("control") == "Checkbox"
               and fields[i + len(run)].get("variant") != "attestation" and not planrules.own_question(fields[i + len(run)].get("label"))
               and str(fields[i + len(run)].get("label") or "").split()[:1] == words[:1]
               and len(str(fields[i + len(run)].get("label") or "").split()) > 1):
            run.append(fields[i + len(run)])
        if len(run) > 1:
            for f in run:
                f["choice_of"] = words[0]
        i += len(run)


def emails(name: str, pages: list) -> dict:
    """A confirmation email when the form collects an email address (every form gets one then); none otherwise."""
    asks_email = any(f.get("variant") == "email" for page in pages for s in page["sections"] for f in s["fields"])
    if not asks_email:
        return {}
    slug = " ".join(w.capitalize() for w in apiname.words(name))
    return {"confirmation": {"name": apiname.make(slug, ending="_Confirmation", limit=73), "subject": f"Thank you for your {name.lower()}",
                             "heading": "Thank you", "body": ["We have your answers and will be in touch soon about the next step.",
                                                              f"Questions? Contact {CONTACT_PLACEHOLDER}."]}}


def confirmation(name: str, original: bool = False) -> str:
    """The confirmation message. With the original look it says only what is known: thanks, the form, and who to ask (no
    next step or promise the source does not make)."""
    style = 'style="font-size: 16px; line-height: 1.5"'
    if original:
        return (f"<p {style}>Thank you. Your {name} is in, and we are glad you took the time to send it.</p>"
                f"<p {style}>If you have a question about it, contact {CONTACT_PLACEHOLDER}.</p>")
    return (f"<p {style}>Thank you. Your {name} is in, and we are glad you took the time to send it.</p>"
            f"<p {style}>Every answer helps us get things right for you. We will review it and be in touch soon about the next step. If you have a question before then, "
            f"contact {CONTACT_PLACEHOLDER} and we will help.</p>")


CONTACT = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\(?\b\d{3}\)?[\s.-]?\d{3}[\s.-]\d{4}\b")


def source_contact(ir: dict) -> str:
    """The contact the source prints (an email and a phone number in its footer or its own words), for the confirmation's
    "[program contact]": issue 472, the PDF's footer gave both and the reply still asked who the contact is. "" when the
    source prints none, and then the placeholder stays and is asked."""
    form = ir.get("form") or {}
    found = [str(c) for c in form.get("contacts") or []]
    for text in [form.get("footer_text"), *(b.get("text") for b in form.get("content_blocks") or [])]:
        found += [c for c in CONTACT.findall(re.sub(r"<[^>]+>", " ", str(text or ""))) if c not in found]
    email = next((c for c in found if "@" in c), None)
    phone = next((c for c in found if "@" not in c), None)
    return " or ".join(c for c in (email, phone) if c)


def page_foot(ir: dict) -> dict:
    """The line the source prints at the foot of every page (an address, a funder, a copyright line) is the form's own footer: the
    packaged footer component, which the canvas draws and the build writes. The read held it and no plan did (issue 668)."""
    text = " ".join(str((ir.get("form") or {}).get("footer_text") or "").split())
    return {pagewords.FOOTER_FORM: pagewords.PACKAGED_FOOTER, pagewords.FOOTER_TEXT: f"<p>{html.escape(text, quote=False)}</p>"} if text else {}


FOOT_CONTACT = "printed at the foot of a page"


def foot_contacts(plan: dict, ir: dict) -> list[dict]:
    """An email or phone number a page prints at its foot that is not in the form's footer (only what every page prints there is), and where it
    went, for the canvas notes (issue 693: page 1's email was in the confirmation alone, and nothing said so)."""
    form, said = ir.get("form") or {}, str((plan.get("template") or {}).get("Confirmation_Page_Message__c") or "")
    return [{"change": f"“{c}”, {FOOT_CONTACT}, is " + ("in the confirmation message, not in the form's footer" if c in said else "left out"),
             "why": "only the line every page prints at its foot becomes the form's footer", "kind": "web"}
            for c in map(str, form.get("contacts") or []) if c not in str(form.get("footer_text") or "")]


def note_foot_contacts(plan: dict, ir: dict) -> None:
    """Those lines on the plan, written anew: what the confirmation says can change after the starter plan."""
    kept = [c for c in plan.get("changes_from_source") or [] if FOOT_CONTACT not in str((c or {}).get("change"))]
    if kept != (plan.get("changes_from_source") or []) or foot_contacts(plan, ir):
        plan["changes_from_source"] = kept + foot_contacts(plan, ir)


def fill_contact(plan: dict, contact: str, old: str = CONTACT_PLACEHOLDER) -> None:
    """The confirmation and the emails name `contact` in place of `old`, and its question is no longer asked."""
    template = plan["template"]
    template["Confirmation_Page_Message__c"] = template["Confirmation_Page_Message__c"].replace(old, contact)
    for email in (plan.get("emails") or {}).values():
        email["body"] = [line.replace(old, contact) for line in email.get("body") or []]
    plan["questions"] = [q for q in plan["questions"] if q.get("placeholder") != old and CONTACT_PLACEHOLDER not in q.get("ask", "")]


def source_text(ir: dict) -> str:
    """The source's own words (labels, help, text blocks), read for what it says about the people it asks after."""
    texts = [str(b.get("text") or "") for b in (ir.get("form") or {}).get("content_blocks") or []]
    texts += [f"{f.get('label') or ''} {f.get('help_text') or ''}" for f in ir.get("fields") or []]
    return " ".join(texts)


def build(ir: dict, folder: pathlib.Path, look: str | None, name: str | None, kind: str, edition: str | None,
          org_id: str | None, named_sections: bool = False, additions: list | None = None, person_words: str = "") -> dict:
    """The plan from ir.json. `named_sections`: every section is already titled by the person's spec (spec_plan.py), so
    the grouping of a section the source does not name is not run. `person_words`: the person's own words about the form (a
    brief's description), read for whether an emergency contact or references become Contact records."""
    source = ir.get("source") or {}
    form_name = name or source.get("form_name") or (ir.get("form") or {}).get("name") or "Form"
    brief = (source.get("platform") or "") == "brief"
    # A brief's description, kept in ir.json (issue 469), is the person's words wherever the run is: spec_plan passes none
    asked_words = " ".join(w for w in (str(source.get("description") or "") if brief else "", person_words) if w)
    may_add = originalrule.adds(look, source.get("platform"), additions)  # the one switch (formdesign/original.py)
    original = originalrule.adds_nothing({"source": {"platform": source.get("platform") or "source"},
                                          "intake": {"source_fidelity": look}})  # the source's words only: no line of the run's own
    mapped = targets(folder)
    structure = ir.get("structure") or []
    # A source that prints section headings keeps them with the original look, and adds none (issue 452, defect e)
    headings = original and (ir["source_headings"] if "source_headings" in ir else
                             any(n.get("tag") == "section" and title_of(n) for n in structure))
    nodes = {n.get("id"): n for n in structure if n.get("id") is not None}
    pages_by_id = page_of(structure)
    page_titles = {n.get("id"): title_of(n) for n in structure if n.get("tag") == "page"}
    dates = date_groups(ir)
    repeats: list = []
    rules = {r.get("element_id"): r for r in ir.get("conditions") or []
             if r.get("governs", "field") == "field" and r.get("action") != "require"}
    by_option = option_owners(ir)
    hidden = {f.get("id") for f in ir.get("fields") or [] if not planrules.seen_in_source(f)}
    used: set = set()
    placed: dict = {}
    entries: dict = {}  # source id: its question on the plan, for a page's rule
    pages: list = []
    dropped: list = []
    shown_by_words: list = []
    adds: list = []
    no_choices: list = []
    seen_pages: set = set()
    people: list = []
    people_changes: list = []
    for field in ir.get("fields") or []:
        group = dates.get(field.get("id"))
        if group and field.get("id") != group.anchor:
            dropped.append({"source_id": field.get("id"), "asked_in": group.anchor,  # the date question that asks it (issue 626)
                            "reason": f"Asked with the one {group.title} question (Month, Day and Year are one date)"})
            continue
        if group:
            field = dateparts().as_date_question(field, group)
        kind_of = (field.get("input_type") or field.get("tag") or "").lower()
        if kind_of in NOT_ASKED or field.get("present_in_rendered_form") is False:
            dropped.append({"source_id": field.get("id"), "reason": "Not a question the respondent answers (a hidden or system value)"})
            continue
        if not (field.get("label") or "").strip():
            dropped.append({"source_id": field.get("id"), "reason": "No label in the source, so no question to ask"})
            continue
        section_key, repeat_key = place_of(field, nodes)
        own = title_of(nodes.get(section_key))
        # A Likert matrix form-migrate marked (fields[].likert_id) is its own section, titled by its words, else its section's
        likert = field.get("likert_id") if (nodes.get(field.get("likert_id")) or {}).get("likert") and not repeat_key else None
        if likert:
            # (a spec's section that is the matrix has only its own label: an untitled one has no id for a title)
            section_key, own = likert, str(nodes[likert].get("label") or "").strip() or (own if section_key != likert else "")
        page_key = pages_by_id.get(section_key) or pages_by_id.get(field.get("section_path")) or (page_titles and next(iter(page_titles))) or ""
        seen_pages.add(page_key)
        if not pages or pages[-1]["_key"] != page_key:
            pages.append({"_key": page_key, "Page_Label__c": str(page_titles.get(page_key) or "")[:80],
                          "sections": []})
        page = pages[-1]
        if not page["sections"] or page["sections"][-1]["_key"] != (section_key, repeat_key):
            # The section's own heading, never an id, and never the page's: the page's title already shows right above it
            # (the page header or the banner), so a section named for its page would say it twice
            by_run = bool((nodes.get(section_key) or {}).get("grouped_by_run"))  # a spec section the person left untitled
            title = ("" if likert and not own and original else  # a matrix the source names nowhere adds no title of the run's
                     "" if headings and by_run else "Your details" if by_run else own
                     or ("" if headings else "Your details" if not page["sections"] else "More details"))
            page["sections"].append({"_key": (section_key, repeat_key), "Header_Title__c": str(title)[:80], "fields": []})
            if said := (nodes.get(section_key) or {}).get("common_said"):
                page["sections"][-1]["common_said"] = said
            if likert:
                likert_section(page["sections"][-1], nodes[likert])
            elif by_run or (not named_sections and not own and not page_titles.get(page_key)):
                page["sections"][-1]["grouped_by_run"] = True  # no section of the source's own: the org's rows per section may regroup it
            if repeat_key:
                repeater(page["sections"][-1], nodes[repeat_key])
                repeats.append((page["sections"][-1]["Header_Title__c"], nodes[repeat_key]))
        control, variant = control_for(field, (mapped.get(field.get("id")) or ("",))[0])
        options = option_labels(field)
        if control in ("Picklist", "MultiPicklist") and not options:
            control, variant = "TextInput", "standard"
            no_choices.append(repr(str(field.get("label") or "").strip()))  # the person reads words, never a source id (issue 461)
        target = mapped.get(field.get("id"))
        # A question keeps the words the source prints beside it (form-migrate's label_as_printed), in either look (issue 729),
        # "(optional)" and all, only a closing colon dropped; else the reader's label (a fillable PDF's tooltip)
        printed = str(field.get("label_as_printed") or "").strip().rstrip(":").strip()
        entry = {"source_id": field.get("id"), "label": printed or field["label"].strip(),
                 "object": "Form_Submission__c", **({"as_asked": True} if (ir.get("source") or {}).get("as_asked") else {})}  # words a person gave for a question of a drawn form: no habit of the org rewords them
        if target and not target[1] and fieldfit.misfit(control, target[0]):
            target = None  # words typed freely never save on a picklist or a lookup: a new field, or the org's own (issue 656)
        if target and not target[1]:
            entry.update(field=target[0], placement="submission: the field form-migrate proposed", status="supported")
        elif target:
            used.add(target[0][:-3].lower())
            entry.update(field=target[0], new_field=True, placement="submission: the new field form-migrate proposed", status="verify")
        else:
            entry.update(field=api_name(field["label"], used), new_field=True,
                         placement="submission: proposed new field until the field ladder or the catalog places it", status="verify")
        if field.get("other_party") and entry.get("new_field"):  # a referrer's, never the applicant's Company or Email (issue 666)
            otherparty.reject(entry, field["other_party"])
        entry.update(control=control, variant=variant, widths=list(WIDTHS.get(control, [12, 12, 12])), required=bool(field.get("required")))
        if options and control in ("Picklist", "MultiPicklist"):
            entry["options"] = plan_options(field)  # each choice in the source's own words
            fit_values(entry, adds)
        if field.get("help_text") and not restates(str(field["help_text"]), entry["label"], control):
            entry["help"] = str(field["help_text"])
            if original:  # the source's own words, so the original look keeps them
                entry["help_source"] = entry["help"]
        if (field.get("format") or {}).get("pattern"):  # the source's format check comes across as it is (availability.py)
            entry["format_check"] = {"pattern": field["format"]["pattern"], "message": field["format"].get("message"), "from": "source"}
        if field.get("read_only"):  # shown, never typed into: the build writes the question's Read Only (issue 656)
            entry["read_only"] = True
        if field.get("label_source") != "choice" or any(isinstance(o, dict) and o.get("links") for o in field.get("options") or []):
            box_words(field, entry, original)
        if field.get("sensitive"):  # form-migrate's mark goes with the question to the build (sensitive.py)
            entry["sensitive"] = {"category": field["sensitive"].get("category")}
        row = field.get("source_row", field.get("row"))  # the line the source prints it on, from the reader's positions
        if original and row not in (None, ""):
            entry["source_row"] = row
        if group:
            entry["label_change"] = f"The source asks {group.question}; a date picker asks it once"
        rule = condition_for(field, rules, by_option, placed, entries, hidden)
        if rule:
            entry["condition"] = rule
            if "conditions" not in rule:
                shown_by_words.append(repr(str(field.get("label") or "").strip()))  # issue 461: the board showed "tfa_978"
        placed[field.get("id")] = entry["field"]
        entries[field.get("id")] = entry
        page["sections"][-1]["fields"].append(entry)
    required_when(ir, entries, placed)
    likert_rows(pages)
    # A rule the source puts on a whole page (a Google Form's "go to section" branching) is that page's rule: it was read
    # and never carried, so both looks always showed the page (issue 463)
    page_rules = {r.get("element_id"): r for r in ir.get("conditions") or []
                  if r.get("governs") == "section" and (nodes.get(r.get("element_id")) or {}).get("tag") == "page"}
    for page in pages:
        rule = page_condition(page_rules[page["_key"]], by_option, entries) if page["_key"] in page_rules else None
        if rule:
            page["condition"] = rule
    marks = {f.get("id"): f["signature"] for f in ir.get("fields") or [] if isinstance(f.get("signature"), dict)}
    # The source's own words in each section ("Please enter your legal name..."); a date's heading is its question's label
    words = section_words(ir, nodes, {g.context for g in dates.values() if g.context})
    for page in pages:
        for section in page["sections"]:
            # A group that repeats inside a section leaves the words to the section; a section that itself repeats (a spec's
            # "section: References | repeater") keeps its own: "Two people who are not family..." was dropped (issue 465)
            if section["_key"][1] in (None, section["_key"][0]):
                put_words(section, words.pop(section["_key"][0], []), original)
    # Each address is the Address component in its own section before the sections are numbered: a second address on the
    # other packaged address fields, a question that leads into it titled for it (consistency.py, which every draw runs).
    # With the original look it has no title of its own under a section the source names, so the source's numbers stay
    consistency.address_blocks({"pages": pages, "components": []}, split=True, original=original)
    for page in pages:
        # A section the source does not name (a fillable PDF's "Page 2") is grouped by what its questions ask, in either
        # look: the signature, the guardian's, the consents and the other common-form sections are a trained pattern
        # (issue 452); a source that prints its headings keeps them, with no number added (starterlook.finish)
        if headings:
            pass  # the original look of a source that prints its headings: a question asked straight on a page stays untitled
        elif not named_sections:
            starterlook.regroup(page, page_titles.get(page["_key"]), marks)
        else:  # a spec: only the sections it left to the run are grouped by what their questions ask
            grouped, made = [], []
            for section in page["sections"]:
                one = {"sections": [section]}
                if section.get("grouped_by_run"):
                    starterlook.regroup(one, None, marks)
                    made += one["sections"]
                grouped += one["sections"]
            page["sections"] = grouped
            starterlook.distinct(grouped, made)
        # An emergency contact on Contact 2 and references as one Repeater, in both looks (common sections, Q52). The
        # blocks the source prints are counted from the read, so a spec that lists one and drops the other still gets a
        # row for each (issue 481). Questions asked of a form that is drawn already stay the ones they are, in the person's words (issue 830: "Emergency contact phone" became "Phone")
        for section in page["sections"]:
            section["source_copies"] = printed_copies(ir, section)
        found, folded, said = commonshape.apply([page], asked_words, None if brief else read_labels(ir)) if not source.get("as_asked") else ([], [], [])
        for section in page["sections"]:
            section.pop("source_copies", None)
        people += [p for p in found if p not in people]
        dropped += folded
        people_changes += said
        for section in page["sections"]:
            signature(section, marks)
        for section in page["sections"]:
            box_runs(section)
        if original:
            for section in page["sections"]:
                fit_rows(section)
    # A brief draws only what its description asks: an "I certify" statement it does not ask for is never drawn (issue 477:
    # a capture's statement was drawn as a required consent card) nor offered on its own (Q59, issue 487: a signature the
    # description asks covers it; one that signs nowhere gets form-migrate's one question, suggestions.QUESTION)
    if brief and not suggestions.ASKED.search(str(source.get("description") or "")):
        for page in pages:
            for section in page["sections"]:
                for entry in [f for f in section["fields"] if suggestions.certifies(f)]:
                    section["fields"].remove(entry)
                    dropped.append({"source_id": entry.get("source_id"), "reason": suggestions.UNASKED})
            page["sections"] = [s for s in page["sections"] if s["fields"]]
        pages[:] = [page for page in pages if page["sections"]]
    # A second address used only when it is different: its own section after the first, the one plain question between
    # them, the section rule on the second (issue 476, Q54; the design system's address variant second_address)
    consistency.second_address({"pages": pages, "components": []}, original)
    # A page with no questions whose words the source holds is drawn from them, in its place; only one with no words is
    # asked about (issue 496: the worked example's information page was left out and its words asked for again)
    empty = info_pages(ir, pages, page_titles, pages_by_id, seen_pages)
    # Page names, numbered sections with icons, short choices side by side, consents, the address section
    # With the original look a page is named by the source's own words only: a page the read gives no label has none
    printed = {n.get("id"): n.get("label") for n in structure if n.get("tag") == "page"} if original else page_titles
    ruled_texts(ir, nodes, pages, pages_by_id, by_option, entries)
    starterlook.finish(pages, [printed.get(page["_key"]) for page in pages], form_name, kind, original, may_add)
    # A row of boxes the source names only by its section's heading: the heading is printed once, so the question under it
    # shows no label that says it again (the PDF reader's label_source; issue 452)
    by_heading = {f.get("id") for f in ir.get("fields") or [] if f.get("label_source") == "section_heading"}
    for page in pages:
        for section in page["sections"]:
            def bare(text):
                return re.sub(r"^\d+[.)]?\s+", "", str(text or "").strip()).strip().lower()

            title = bare(section.get("Header_Title__c"))
            for entry in section["fields"]:
                if entry.get("source_id") in by_heading and title and bare(entry.get("label")) == title:
                    entry["label_hidden"] = True
    head, banner = starterlook.header_words(ir, form_name)
    if not pages:
        raise ValueError("the source has no question a respondent answers, so there is nothing to draw")
    intros: dict = {}
    for b in (ir.get("form") or {}).get("content_blocks") or []:
        if b.get("section") in page_titles and str(b.get("text") or "").strip() and not (b.get("rule") or text_rule(b, ir, nodes)):
            intros.setdefault(b["section"], []).append(b)
    components = []
    for p, page in enumerate(pages):
        key = page.pop("_key")
        intro = None if page.pop("info", False) else intros.get(key)  # an information page's words are its section's text
        if intro:  # the source's own words above the page's questions: on the page itself and in the stages overview
            page["Description__c"] = page["description_source"] = " ".join(str(b["text"]).strip() for b in intro)
            page["Details__c"] = "".join(map(block_html, intro))
        # No intro of the run's own: the generic line it wrote on every page added nothing (issue 481, the class of the
        # section filler, Q56); a page shows the source's or the person's words, or none (consistency.PAGE_FILLER)
        page["Button_Label__c"] = "Continue"
        for s, section in enumerate(page["sections"]):
            section.pop("_key", None)
            if not original and section.get("Header_Title__c") and not section.get("Header_Subtitle__c"):
                # A subtitle that gives the section its context, never the filler (issue 476, Q56): the common section's,
                # else a line from its questions; the source's own words under a heading were put there first (put_words).
                # Whenever the build is optimised for Flow Tool Kit (a brief, or a source with the optimised look); the
                # original look ("keep it like the source") shows only the source's own subtitles (Q58, issue 486)
                line = consistency.subtitle_for(section, kind)
                if line:
                    section.update(Header_Subtitle__c=line, subtitle_by_run=line)
            if not section["fields"]:
                continue  # an information page's words are text on the page, no component (the worked example's page 1)
            key = f"p{p + 1}s{s + 1}"
            section["component"] = key
            # The shape is the default taken on a single first form, never a question (the component shapes standard)
            components.append({"key": key, "decision": "form-only", "object": "Form_Submission__c", "reason": NO_CATALOG, "shape": "json",
                               "shape_asked": {"question": "", "recommended": "json", "answer": "json"}})
    # Never the bracketed placeholder in words the person reads (issue 488 item 4): the question names what is missing
    questions = [{"ask": "Who answers questions about this form? The confirmation names no contact until you tell me.",
                  "why": "The source names no contact", "placeholder": CONTACT_PLACEHOLDER}]
    if no_choices:
        questions.append({"ask": f"The source gives no choices for {', '.join(map(str, no_choices))}, so each is a text box for now; what are the choices?",
                          "why": "A choice question needs its choices"})
    if empty:  # a page with no questions and no words in the read (info_pages): only its words are asked for
        questions.append({"ask": f"The source's page(s) {', '.join(empty)} have no questions and the read holds none of their words; "
                                 "paste their words to add them.",
                          "why": "A page with no questions and no words is left out of the starter"})
    if shown_by_words:
        questions.append({"ask": f"Show/hide rules kept in the source's words on {', '.join(map(str, shown_by_words))}; check each on the canvas.",
                          "why": "A rule on more than one choice is finished by hand"})
    for wrong in (ir.get("form") or {}).get("price_mismatches") or []:  # never copied in silence (issue 656)
        questions.append({"ask": f"Which price is right for {wrong['choice']!r}? On the original page, "
                                 + (wrong.get("said") or f"the words show {wrong['printed']} and the choice carries {wrong['counted']}") + ".",
                          "why": "The page holds two amounts and does not settle which one is charged"})
    known, said_by = target_objects(ir, folder)
    decisions = [{"what": f"The price of {right['choice']!r} is {right['printed']}", "why": f"On the original page, {right['said']}"}
                 for right in (ir.get("form") or {}).get("prices_settled") or []]
    if known:
        decisions.append({"what": f"The form creates or updates {', '.join(known)} (intake.objects)", "why": f"Named by {said_by}"})
    else:
        guess, because = suggested_objects(ir)
        offer = (f"I suggest {' and '.join(guess)}, because {because}" if guess else "I suggest Form Submission only, because no question "
                 "points to another record")
        # One question in the first canvas's reply; the canvas never waits for it. Its answer goes into intake.objects, and
        # only those objects' fields are read (org-catalog's field read), with their components put first for reuse
        questions.append({"ask": f"Which Salesforce records should this form create or update? {offer}; or name others (Account, "
                                 "Contact, Case, your own object).",
                          "why": "The source names no Salesforce object; the fields read and the components offered for reuse follow the answer",
                          "suggested": guess or ["Form_Submission"]})
    # A source that lets people save and come back keeps it (#419): Save Progress on, kept over the form-type row's default
    saves = bool((ir.get("form") or {}).get("save_and_resume"))
    if saves:
        decisions.append({"what": "Save Progress is on (Allow_Save_Progress__c, kept)", "why": "The source offers save and resume"})
    intake = {"audience": buildlist.audience_in(source.get("description")), "edition": edition or "free", "catalog": "", "objects": ["Form_Submission", *known],
              "build": "Form Template", "starter": True,
              "gap": {"asked": [], "defaults_taken": ["confirmation", "emails", *([] if saves else ["save_progress"]), "header"]}}
    if org_id:
        intake["org_id"] = org_id
    if not brief:
        intake["source_fidelity"] = look
    plan = {
        "plan_version": "1",
        "slug": slugify(form_name) if not folder.name else folder.name,
        "form_kind": kind,
        "source": {"ir": "ir.json", "platform": source.get("platform"), "form_id": source.get("form_id") or "",
                   "form_name": form_name, "url": source.get("source_url") or "", **({"header": head} if head else {}),
                   **({"description": str(source["description"])} if brief and source.get("description") else {})},
        "intake": intake,
        "template": {"Name": form_name, "Submit_Button_Label__c": "Submit", "Confirmation_Page_Message__c": confirmation(form_name.lower(), original),
                     **({"Allow_Save_Progress__c": True} if saves else {}), **({"banner": banner} if banner else {}), **page_foot(ir)},
        "components": components,
        "pages": pages,
        "emails": emails(form_name, pages),
        "questions": questions,
        "notes": [],
        "dropped": dropped,
        "gaps": [],
        "decisions": [{"what": "Starter plan written from the source by the script: every question kept in its order, page and section",
                       "why": "The first canvas comes first; the catalog's reuse questions and the rest follow on the next publish"},
                      {"what": "New sections are built just for this form (shape json); they can be shared later",
                       "why": "The default on a single first form (the component shapes standard)"},
                      *decisions],
        "keep": ["Allow_Save_Progress__c"] if saves else [],
        **({"additions": [a for a in additions if a in originalrule.ADDITIONS]} if additions else {}),
    }
    printed = source_contact(ir)
    if printed:  # the source's own contact fills the placeholder: only a source that prints none is asked
        fill_contact(plan, printed)
        plan["intake"]["contact"] = printed
        plan["decisions"].append({"what": f"The confirmation and the emails name {printed} for questions",
                                  "why": "The source prints it"})
    # The house defaults every draw applies (consistency.py): the address, the signature blocks, the guardian's section and
    # rule. Then separate boxes of one question become one multi-select, so the first draw shows the question as built
    consistency.apply(plan, ir, split=True)
    ladder.merge_runs(plan, [])
    commonshape.mark(plan)  # each section that surely is a common section says so (issue 719); the front door's ledger reads it
    for line in adds:
        plan["decisions"].append({"what": line, "why": "The packaged field has the question's other choices. The form shows a missing one only once the field has it: from chat it goes in through Setup, or the question gets a new field or a text answer; Claude Code can add it to the field after its own yes"})
    for title, node in repeats:
        plan["decisions"].append({"what": f"{title} is a Repeater: each row asks every question on the page, with room for as many as they need "
                                          f"(maximum {REPEAT_MAX}); a Table would show one line each and open a window",
                                  "why": f"The source repeats it ({node.get('repeat_label') or 'add another'}) and prints no table"})
    if people:  # Contact records or answers on the submission: decided at the build, never on the canvas (Q52)
        plan["contact_records"] = patterns.record_plan(people, "" if brief else source_text(ir), person_words)
    if not brief:  # what the online form changes from the source, kind web (the original look's fidelity rule)
        plan.setdefault("changes_from_source", []).extend(people_changes)
        fields = [f for page in pages for section in page["sections"] for f in section["fields"]]
        for group in {id(g): g for g in dates.values()}.values():
            plan.setdefault("changes_from_source", []).append(
                {"change": f"{group.question} is one date question", "why": "a date picker asks a date once, and saves it to one date field",
                 "kind": "web", "source_id": group.anchor})
        if any(f.get("control") == "Address" for f in fields):
            plan.setdefault("changes_from_source", []).append(
                {"change": "The address is Flow Tool Kit's Address component: one address with its street, city, state and ZIP",
                 "why": "every address is the Address component, with search, the original look included", "kind": "web"})
            plan["changes_from_source"] += list_changes(ir, fields)
        if any(f.get("control") == "SignaturePad" for f in fields):
            plan.setdefault("changes_from_source", []).append(
                {"change": "Each signature line is the built-in signature: a signature pad, a printed name and a date",
                 "why": "an online form signs on a signature pad", "kind": "web"})
        office = (ir.get("form") or {}).get("office_use")
        if office:  # plan-format.md, changes_from_source: "the office-use strip is removed", named (issue 474)
            parts = ", ".join(office.get("parts") or [])
            plan.setdefault("changes_from_source", []).append(
                {"change": "The office-use box is left out" + (f" ({parts})" if parts else ""),
                 "why": "staff fill it in after the form comes in, never the person filling in the form", "kind": "web"})
        for text in (ir.get("form") or {}).get("left_out_text") or []:  # every visible text is kept or named (issue 652)
            plan.setdefault("changes_from_source", []).append(
                {"change": f"“{text['text']}” is left out", "why": text["reason"], "kind": "web",
                 **({"page": text["page"]} if text.get("page") else {})})  # a web form's text has no printed page
    note_foot_contacts(plan, ir)
    if not plan["emails"]:
        plan["no_email_reason"] = "The form collects no email address"
    return plan


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("form", help="the form's folder (holding ir.json), or its ir.json")
    ap.add_argument("--look", choices=("original", "optimised"), help="the person's answer: look like the original, or optimised")
    ap.add_argument("--name", help="the form's name (default: the source's)")
    ap.add_argument("--kind", choices=KINDS, default="other", help="the form's kind, when the source or the request says it")
    ap.add_argument("--edition", choices=("paid", "free"), help="the org's edition (default: the one flow-tool-kit.json holds for this org, else free, the rules every org has)")
    ap.add_argument("--org-id", help="the org's Id (default: the one org flow-tool-kit.json holds)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing plan.json (it holds decisions: only on the person's word)")
    ap.add_argument("--add", default="", help="with the original look, what the person asked to add by name, comma-separated: "
                    + ", ".join(originalrule.ADDITIONS))
    ap.add_argument("--words", default="", help="the person's own words about the form (a brief's description), read for whether "
                                                "an emergency contact or references become Contact records")
    args = ap.parse_args(argv)
    path = pathlib.Path(args.form)
    ir_path = path / "ir.json" if path.is_dir() else path
    folder = ir_path.parent
    try:
        ir = json.loads(ir_path.read_text())
    except (OSError, ValueError) as exc:
        print(f"error: {ir_path} could not be read: {exc}", file=sys.stderr)
        return 2
    out = folder / "plan.json"
    if out.exists() and not args.force:
        print(f"Stopped: {out} exists and holds decisions already made. Draw it as it is; nothing was written.")
        return 1
    brief = ((ir.get("source") or {}).get("platform") or "") == "brief"
    doubt = read_unsure(ir, folder)
    if doubt:
        print(f"Stopped: the PDF's read is unsure of one thing, asked before the canvas: {doubt} Their answer goes in with form-migrate's "
              "plan_form.py --read-confirmed. Nothing was written.")
        return 1
    if not brief and not args.look:
        print("Stopped: a source form's look is the person's answer, asked before drawing: \"Do you want the form to look like your "
              "original, or optimised for Flow Tool Kit?\" Run again with --look original or --look optimised. Nothing was written.")
        return 1
    config, _ = draw_plan.find_config(folder, None)
    org_id, entry = canvas_state.org_entry(config, {"intake": {"org_id": args.org_id}})
    try:
        additions = [w.strip() for w in args.add.split(",") if w.strip()]
        unknown = [w for w in additions if w not in originalrule.ADDITIONS]
        if unknown:
            print(f"error: --add {', '.join(unknown)}: not something the original look can add ({', '.join(originalrule.ADDITIONS)})", file=sys.stderr)
            return 2
        plan = build(ir, folder, args.look, args.name, args.kind, args.edition or entry.get("edition"), args.org_id or org_id,
                     additions=additions or None, person_words=args.words)
    except ValueError as exc:
        print(f"Stopped: {exc}. Nothing was written.")
        return 1
    out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
    count = sum(len(s["fields"]) for p in plan["pages"] for s in p["sections"])
    print(f"{out}: starter plan written: {len(plan['pages'])} page(s), {count} question(s), {len(plan['dropped'])} dropped. "
          "Draw it now; the catalog and the rules come after the first canvas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
