#!/usr/bin/env python3
"""Expand a compact spec (references/spec.md) and the source's ir.json into the full plan.json, then draw it.

    python3 spec_plan.py _forms/<slug> --spec FILE|- [--shell | --next [N]] [--published all|N] [--mode chat|code] [--no-draw] [--force]

Chat writes only what needs judgement: the pages and sections with their titles, each question as one line (its source
id, and a control, a field, required or a show rule only when the source does not settle it), repeat groups, signers,
the look and the objects. Everything else is derived the way the starter plan derives it (starter_plan.build: widths,
the Address component, Month, Day and Year as one date, the signature blocks, a guardian's own section and age rule,
separate boxes as one multi-select, the confirmation message and email, the house defaults consistency.py applies) from
ir.json and plan_form.py's mappings.json, then the normal strict draw runs (draw_plan.py).

A spec that leaves out something it must say (a question neither placed nor dropped, a section with no title, a repeat
group with no choice, the source's signers, the look, the objects, what the look for a brand kit found, a show rule the
source gives only in words) is refused
with one ERROR line per missing piece, and nothing is written or drawn: never a silent guess.

--shell: the first canvas, from the page and section lines alone (each section either titled as the source titles one,
or with its first question listed): the questions not listed yet fill each section in the source's order, every check
runs, and draw_plan.py --shell draws the headers only. The full spec then replaces plan.json and draws with --next.

--rematch <library folder>, with no --spec: plan.json as it is now, its edits and answers kept, matched again against the
refreshed component library (issue 668). org_components.py build and the build's dry run do it by themselves.

Exit codes: 0 written (and drawn), 1 refused (every reason printed), 2 the source could not be read.
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import difflib
import io
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import draw_plan  # noqa: E402
import starter_plan  # noqa: E402
import canvas_state  # noqa: E402
from formdesign import dslimits, agerule, billingkept, checks, conditions, controller, corrected, fieldfit, fieldnames, firstdraw, ladder, nearfield, pastlimit, payamount, planrules, samechoice, sourceref, specrepair, subject  # noqa: E402
from formdesign import original as originalrule  # noqa: E402
from formdesign.corrected import ask, cut, near, refuse, word  # noqa: E402  each refusal with the lines that put it right (issue 741)
from formdesign.placing import place_on_objects, respread, split_off  # noqa: E402,F401  one section saves to one record

_SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import addressparts  # noqa: E402  which rows are one address, one copy for every skill
import stopfirst  # noqa: E402  why it stopped, in the first line
import fieldmeaning  # noqa: E402  an object's name as it is compared
import askedbefore  # noqa: E402  what the forms built here ask, and where each answer saves
import brandlook  # noqa: E402  whose look a form has
import chatcreates  # noqa: E402  a field that lacks some of a question's choices
import buildlist  # noqa: E402  who fills the form in
import availability  # noqa: E402  the window's rules (issue 544), one copy shared with build-template
import orgprinciples  # noqa: E402
import reusedcomponent  # noqa: E402  a reused component as the form really shows it (issue 674)
import orgrows  # noqa: E402
import savedlibrary  # noqa: E402  the saved component library, and whether a plan was matched against an older one
import otherparty  # noqa: E402  whose answer a question asks for (issue 666)
import patterns  # noqa: E402  a numbered copy's question as one row asks it (row_label)

SPEC_FILE = "spec.txt"
HEAD = ("form", "kind", "look", "objects", "signers", "submit", "contact", "library", "brand", "organization", "add", "payment", "prefill", "open",
        "branding", "principles", "org", "site", "build", "who")
# The build line of a person who wants the design alone, matched whole: "yes, design then build" and "now, in the sandbox, not production" want the build, and were read as no (issue 770)
DESIGN_ONLY = re.compile(r"^\s*(?:(?:no|none|not|not (?:yet|now|today|here)|later|maybe later|design|(?:just |only )?(?:the |a )?(?:design|canvas|draft)(?: only| alone| first)?|(?:do not|don.t|no) build(?: it)?(?: yet| now)?|"
                         r"nothing(?: yet)?)[\s,;:.]*)+$", re.I)
# What the one look at this Claude account's artifacts found, for the brand kit question or offer the draw prints
NO_KIT = ("none", "none found", "no kit")
NOT_LISTED = ("unlisted", "not listed", "not possible", "cannot list")
OWNERS = ("own", "shared", "unknown")
NO_BRAND_LINE = ("no brand line: write what the one look at this Claude account's artifacts found, so the run prints the brand kit "
                 "question or offer for the first canvas's reply: \"brand: none\" (the list was read and holds no \"<Organization> brand\"), "
                 "\"brand: unlisted\" (this session cannot list them; never write none for a list that was not read), or each kit as "
                 "\"brand: <its title> | own, shared or unknown | <its link>\", several with \";\" between them")
BRAND_WAYS = ([("head", "brand", "none")], [("head", "brand", "unlisted")])  # what the list held is the chat's to say
CONTROL_WORDS = dslimits.CONTROL_WORDS
CHOICE_CONTROLS = ("Picklist", "MultiPicklist")
# The rarer words (references/spec-more.md): a lookup or Record Picker question, and a section drawn as a placeholder that
# build-flow-section or build-custom-lwc builds after the template (plan-pages-fields.md, Component_Type__c)
LOOKUPS = {"lookup": "standard", "picker": "recordpicker"}
PLACEHOLDERS = {"flow": ("Flow", "FlowApiName__c", "flow-section", "build-flow-section"),
                "lwc": ("Lightning Web Component", "lwcComponentName__c", "custom-lwc", "build-custom-lwc")}
SIGNERS = {"respondent": "respondent", "applicant": "respondent", "guardian": "guardian", "parent": "guardian"}
# A library component is suggested for a section only on a strong overlap in meaning (org-catalog's ocmatch.meaning: the
# same field, or a field on the same object asking the same thing): every question of the section is held by the
# component, so a reused section never loses a question, and the score (the smaller of the share of questions held and
# the share of the component's fields used) is at least AUTO_REUSE. 0.8 lets a component carry at most one field in five the source
# does not ask (named on its LIBRARY line); anything looser is not suggested. A suggestion is reused only on a yes.
AUTO_REUSE = reusedcomponent.STRONG
# A control's answer saves into an existing field of these types only (words of fields.json's type, lower case)
FIELD_TYPES = {"TextInput": ("text", "string"), "TextArea": ("textarea", "text area", "long text", "rich text"),
               "FormattedInput": ("text", "string", "email", "phone", "url"), "NumberInput": ("number", "currency", "percent", "double", "int"),
               "DateInput": ("date",), "Checkbox": ("checkbox", "boolean"), "Picklist": ("picklist",), "MultiPicklist": ("multi",),
               "Address": ("text", "string"),  # each part of an address is a field of its own (Billing_City__c)
               "SignaturePad": ("textarea", "long text")}  # a drawn signature is far longer than 255 characters
WHEN = re.compile(r"^show when\s+(.+?)\s*(!=|=)\s*(.+)$", re.I)


class Spec:
    def __init__(self):
        self.head: dict = {}
        self.pages: list = []  # [{"title", "button", "line", "sections": [{"title", "line", "opts", "questions": [q]}]}]
        self.drops: list = []  # [(ref, reason, line)]
        self.errors: list = []
        self.said: list = []  # what was put right by the run (specrepair)
        self.open_rules: list = []  # [(what, which, label, rule)]: a rule left out because it reads a value nobody answers (specrepair.hidden)
        self.payment = None  # "always", or a show rule's (question, operator, value)
        self.prefill: list = []  # [(parameter, question)]

    def sections(self):
        return [s for p in self.pages for s in p["sections"]]


def parse(text: str) -> Spec:
    """The spec's lines, as written; what they mean is checked against the source in expand()."""
    spec = Spec()
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, colon, rest = line.partition(":")
        key = key.strip().lower()
        parts = [p.strip() for p in (rest if key in HEAD + ("page", "section", "drop") and colon else line).split("|")]
        if key in HEAD and colon:
            spec.head[key] = rest.strip()
        elif key == "page" and colon:
            page = {"title": parts[0], "button": "", "line": n, "sections": []}
            for said in parts[1:]:
                if said.lower().startswith("button "):
                    page["button"] = said[7:].strip()
                elif said.lower().startswith("show when"):
                    page["rule"] = said
                    page["when"] = parse_when(said, n, spec.errors)  # a page rule: the page shows only while it holds
                else:
                    spec.errors.append(refuse(f"line {n}: {said!r} is not a page setting (button <label>, show when <q> = <value>)", corrected.setting(n, said, (), ("button", "show"))))
            spec.pages.append(page)
        elif key == "section" and colon:
            if not spec.pages:
                spec.said.append(f"line {n}: a section before any page line: it starts the first page")
                spec.pages.append({"title": "", "button": "", "line": n, "sections": []})
            spec.pages[-1]["sections"].append({"title": parts[0], "line": n, "opts": parts[1:], "questions": []})
        elif key == "drop" and colon:
            spec.drops.append((parts[0], " | ".join(parts[1:]).strip(), n))
        else:
            if not spec.pages or not spec.pages[-1]["sections"]:
                if colon and re.fullmatch(r"[a-z_]+", key):  # a head line this spec has no word for, never a question
                    meant = near(key, HEAD)
                    spec.errors.append(refuse(f"line {n}: {key!r} is not a head line: one of {', '.join(HEAD)}", [cut(n), *([corrected.head(meant, rest.strip())] if meant and meant not in spec.head else [])]))
                    continue
                spec.said.append(f"line {n}: {parts[0]!r} comes before any section line: it starts the page's first section")
                if not spec.pages:
                    spec.pages.append({"title": "", "button": "", "line": n, "sections": []})
                spec.pages[-1]["sections"].append({"title": "", "line": n, "opts": [], "questions": []})
            spec.pages[-1]["sections"][-1]["questions"].append({"ref": parts[0], "opts": parts[1:], "line": n})
    return spec


def brand_record(head: dict, errors: list) -> dict | None:
    """intake.brand from the spec's brand line (and organization line): what the account's list showed, as the brand kit
    standard writes it (A new design with no brand named). None, with the error, when the line says none of its three forms.
    Titles are data: kept as written, and brandlook decides which is a kit."""
    said = str(head.get("brand") or "").strip()
    record: dict = {"answer": "", "yes": ""}
    if head.get("organization"):
        record["organization"] = head["organization"].strip()
    if said.lower() in NOT_LISTED:
        return {"looked": "not possible", **record}
    if said.lower() in NO_KIT:
        return {"looked": "account", "found": [], **record}
    found = []
    for kit in (k.strip() for k in said.split(";") if k.strip()):
        title, owner, link = ([p.strip() for p in kit.split("|")] + ["", ""])[:3]
        who, _, by = owner.partition(" by ")
        if (who.strip().lower() or "unknown") not in OWNERS:
            right = "own" if re.search(r"\b(mine|my|ours|our|own)\b", owner, re.I) else near(owner, OWNERS) or "unknown"
            errors.append(refuse(f"brand: {owner!r} is not whose the kit is: write own, shared (shared by <name>) or unknown", [corrected.head(
                "brand", said.replace(f"{kit}", " | ".join(x for x in (title, right, link) if x), 1))]))
            continue
        found.append({"title": title, "owner": who.strip().lower() or "unknown", "by": by.strip(), "link": link})
    if not found and not errors:
        errors.append(refuse(NO_BRAND_LINE, *BRAND_WAYS))
    return {"looked": "account", "found": found, **record} if found else None


def _plain(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().strip("\"'").rstrip(":").strip().casefold()


def row_held(reason: str, field: dict, spec, placed: dict, by_id: dict, titled: dict | None = None) -> str | None:
    """The source id of the question a Repeater or Table section of the spec asks for this dropped question's row, or None:
    the reason names the section by its title, and the section lists the same question for its first row ("Reference 2
    Name" is the row's "Reference 1 Name"). Issue 626: words such as "Repeater" or "asked in" were taken as the evidence.
    `titled`: the shell's source sections by title, whose questions a title-only shell section takes later."""
    said = f" {_plain(reason)} "
    row = _plain(patterns.row_label(field.get("label")))
    for section in spec.sections():
        title = _plain(section["title"])
        if not title or section["settings"].get("repeat") not in ("repeater", "table") or not re.search(rf"(?<!\w){re.escape(title)}(?!\w)", said):
            continue
        ids = [i for i, (where, _, _) in placed.items() if where is section] + list((titled or {}).get(title) or [])
        for i in ids:
            if i != field.get("id") and same_row(_plain(patterns.row_label((by_id.get(i) or {}).get("label"))), row):
                return i
    return None


def same_row(one: str, other: str) -> bool:
    """One row's question by its label: equal, or one the other's column header ("Relationship" under References is the
    "Reference Relationship" of the next block, as a PDF read labels them)."""
    return bool(one and other) and (one == other or one.endswith(" " + other) or other.endswith(" " + one))


def asked_fields(ir: dict, dates: dict) -> list:
    """The source's questions a respondent answers, as the starter keeps them: no hidden or system value, no unlabelled
    box, and of a Month, Day and Year trio only the first (the one date question)."""
    out = []
    for f in ir.get("fields") or []:
        kind = (f.get("input_type") or f.get("tag") or "").lower()
        group = dates.get(f.get("id"))
        if kind in starter_plan.NOT_ASKED or f.get("present_in_rendered_form") is False or not str(f.get("label") or "").strip():
            continue
        if group and f.get("id") != group.anchor:
            continue
        out.append(f)
    return out


def resolve(ref: str, fields: list, dates: dict) -> tuple[dict | None, str]:
    """The source question a spec line names: its source id, else its label as the source prints it (one match only)."""
    by_id = {str(f.get("id")): f for f in fields}
    key = ref.strip().strip("\"'")
    if key in by_id:
        return by_id[key], ""
    group = dates.get(key)
    if group and group.anchor in by_id:
        return by_id[group.anchor], ""
    hits = [f for f in fields if _plain(f.get("label")) == _plain(key) or _plain(f.get("label_as_printed")) == _plain(key)]
    if len(hits) == 1:
        return hits[0], ""
    if hits:
        return None, f"{ref!r} is the label of {len(hits)} questions ({', '.join(str(h.get('id')) for h in hits)}): use the source id"
    return sourceref.guessed(ref, fields)  # an id written before the read was seen (issue 729)


def source_signers(ir: dict, asked: list) -> dict:
    """{who: the source id that signs}: form-migrate's signature marks, else a signing question by its words."""
    out = {}
    for f in ir.get("fields") or []:
        mark = f.get("signature")
        if isinstance(mark, dict) and mark.get("part") == "pad":
            out.setdefault(mark.get("who") or "respondent", f.get("id"))
    if not out:
        for f in asked:
            kind = (f.get("input_type") or f.get("tag") or "").lower()
            if kind != "checkbox" and planrules.SIGNATURE_WORDS.search(f"{f.get('id') or ''} {f.get('label') or ''}".replace("_", " ")):
                out.setdefault("respondent", f.get("id"))
    return out


def parse_when(word: str, line: int, errors: list):
    m = WHEN.match(word)
    if not m:
        right = corrected.rule(word) or corrected.rule(re.sub(r"^show when\b", "when", word, flags=re.I))
        errors.append(refuse(f"line {line}: {word!r}: write a show rule as \"show when <question> = <value>\"", [corrected.word(line, word, right)] if right and WHEN.match(right) else []))
        return None
    return m.group(1).strip(), m.group(2), m.group(3).strip()


def window(head: dict, errors: list) -> dict:
    """The template's availability window from "open: <start> to <close> | <the person's words>" ("from <start>" or "until
    <close>" for one end), each a date and time with its zone. Only the person's words set one (availability.py)."""
    said = str(head.get("open") or "").strip()
    if not said:
        return {}
    dates, _, words = (x.strip() for x in said.partition("|"))
    found = re.fullmatch(r"(?:from\s+)?(\S+)\s+to\s+(\S+)|from\s+(\S+)|until\s+(\S+)", dates, re.I)
    keys = {}
    if found:
        start, close = found.group(1) or found.group(3), found.group(2) or found.group(4)
        keys = {k: v for k, v in (("Start_Date__c", start), ("Close_Date__c", close)) if v}
    if not keys or any(availability.when(v) is None for v in keys.values()) or not words:
        errors.append(f"open: {said!r}: write \"open: <start> to <close> | <the person's words>\" (or from <start>, until <close>), "
                      "each a date and time with its zone, such as 2027-01-15T09:00-05:00")
        return {}
    return {**keys, "window_from": f"said: {words}"}


def payment_and_prefill(head: dict, errors: list) -> tuple:
    """(payment, prefill) from the head lines: payment "always" or "when <q> = <value>" (the template's Payment Required and
    Payment Conditions); prefill "<param> <q>" pairs, ";" between them (URL Parameter Mapping: a link fills the question)."""
    payment = None
    said = str(head.get("payment") or "").strip()
    if said.lower() in ("always", "yes", "every submission"):
        payment = "always"
    elif said.lower() == "later":
        payment = "later"
    elif said.lower().startswith("when "):
        payment, right = parse_when("show " + said, 0, bad := []), corrected.rule(said)
        errors += [refuse(f"payment: {said!r}: write \"payment: when <question> = <value>\"", [corrected.head("payment", right[5:])] if right else []) for _ in bad]
    elif said:
        right = corrected.rule(said)
        errors.append(refuse(f"payment: {said!r}: write \"payment: always\", \"payment: when <question> = <value>\" or \"payment: later\"", [corrected.head("payment", right[5:] if right else "always")]))
    prefill = []
    pairs = [x.strip() for x in str(head.get("prefill") or "").split(";") if x.strip()]
    for pair in pairs:
        param, _, ref = pair.replace("=", " ").partition(" ")
        if param == "sourceId" or param not in checks.URL_PARAMETERS or not ref.strip():
            meant = near(param, [x for x in checks.URL_PARAMETERS if x != "sourceId"]) if ref.strip() and param != "sourceId" else None
            errors.append(refuse(f"prefill: {pair!r}: write \"<parameter> <question>\", the parameter one of {', '.join(checks.URL_PARAMETERS)} "
                                 "(never sourceId or a resume link: the form reads those by itself)", [prefill_as(pairs, pair, f"{meant} {ref.strip()}" if meant else None)]))
            continue
        if param in [x for x, _ in prefill]:
            errors.append(refuse(f"prefill: {param} fills two questions: one parameter, one question", [prefill_as(pairs, pair, None)], [prefill_as(
                pairs, next(x for x in pairs if x.replace("=", " ").partition(" ")[0] == param), None)]))
            continue
        prefill.append((param, ref.strip()))
    return payment, prefill


def prefill_as(pairs: list, pair: str, right: str | None) -> tuple:
    """The prefill line with this pair written right, or without it."""
    left = [right if p == pair else p for p in pairs if p != pair or right]
    return corrected.head("prefill", "; ".join(left) or None)


SETTINGS = (f"A question takes: a control ({', '.join(CONTROL_WORDS)}, or <Control>/<variant>), req, opt, always, show when <question> = <value>, field <ApiName>, new [<ApiName>], label <text>, "
            "options A; B; C, statement <a consent's words>, lookup <Object>, picker <Object>, filter <Field> = <value>, asked \"<their words>\"")


def question_opts(q: dict, errors: list) -> dict:
    """A question line's settings: control, field, req or opt, a show rule or always, label, options."""
    out: dict = {}
    for word in q["opts"]:
        low = word.lower()
        if low in ("req", "required"):
            out["required"] = True
        elif low in ("opt", "optional"):
            out["required"] = False
        elif low in CONTROL_WORDS:
            out["control"] = CONTROL_WORDS[low]
        elif len(low.split()) == 2 and low.split()[0] in LOOKUPS:
            out["control"] = ("Lookup", LOOKUPS[low.split()[0]])
            out["lookup"] = word.split()[1]  # the object it searches, as an API name (Account, Program__c)
        elif re.fullmatch(r"[A-Za-z]+/[A-Za-z]+", word):
            out["control"] = tuple(word.split("/"))
        elif low.startswith("field "):
            out["field"] = word[6:].strip()
        elif low == "new" or low.startswith("new "):
            out["new"] = word[4:].strip() if len(word) > 3 else ""
        elif low.startswith("show when"):
            out["when"] = parse_when(word, q["line"], errors)
        elif low == "always":
            out["when"] = "always"
        elif low.startswith("label "):
            out["label"] = word[6:].strip()
        elif low == "asked" or low.startswith("asked "):
            out["asked_for"] = word[5:].strip().strip("\"“”").strip() or True  # the person asked for this control, in these words of the request (pastlimit.py)
        elif low.startswith("statement "):
            out["statement"] = word[10:].strip().strip("\"“”").strip()  # what a consent says, in the words the person gave
        elif low.startswith("options "):
            out["options"] = [o.strip() for o in word[8:].split(";") if o.strip()]
        elif low.startswith("filter "):
            # A Record Picker's filter (recordPickerConfig__c): "Type = School; BillingState = {{state}}", each one must hold
            pairs = [[x.strip() for x in part.split("=", 1)] for part in word[7:].split(";") if part.strip()]
            if not pairs or any(len(pair) != 2 or not re.fullmatch(r"[A-Za-z][\w.]*", pair[0]) or not pair[1] for pair in pairs):
                right = [re.match(r"\s*([A-Za-z][\w.]*)\s*(?:=|:|\bis\b|\bequals\b)\s*(.+)$", part) for part in word[7:].split(";") if part.strip()]
                errors.append(refuse(f"line {q['line']}: {word!r}: write \"filter <Field> = <value>\", \"; \" between two", [corrected.word(
                    q["line"], word, "filter " + "; ".join(f"{m[1]} = {m[2].strip()}" for m in right) if right and all(right) else None)]))
            else:
                out["filter"] = pairs
        else:
            errors.append(refuse(f"line {q['line']}: {word!r} is not a question setting. {SETTINGS}", corrected.setting(
                q["line"], word, [*CONTROL_WORDS, "required", "optional", "always", "new"], ("label", "options", "field", "filter", "lookup", "picker", "new", "asked", "statement"))))
    return out


def common_word(section: dict) -> str:
    return next(o for o in section["opts"] if o.lower().split()[:1] == ["common"])


def from_catalog(spec, ir: dict, asked: list, dates: dict) -> None:
    """A section line that says `common <name> [<variant>]` lists its questions by that one word (issue 719): the source's section
    of its title, else the one section of the source that is that common section, else (a source with no headings) what
    follows the first question listed under it, up to the next one the spec lists. Only what differs is a line under it; a question
    listed or dropped anywhere else in the spec stays there. The source decides the questions, their words and their order."""
    named = [(s, o.split()[1:]) for s in spec.sections() for o in s["opts"] if o.lower().split()[:1] == ["common"]]
    if not named:
        return
    nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}
    brief = ((ir.get("source") or {}).get("platform") or "") == "brief"
    groups: dict = {}  # the source's own sections: {key: [question]}
    for f in asked:
        groups.setdefault(starter_plan.place_of(f, nodes)[0], []).append(f)
    title_of = {key: str(starter_plan.title_of(nodes.get(key)) or "").strip() for key in groups}
    said = [q["ref"] for s in spec.sections() for q in s["questions"]] + [ref for ref, _, _ in spec.drops]
    taken = {f.get("id") for f in (resolve(ref, asked, dates)[0] for ref in said) if f}
    used: set = set()
    listed = {id(s): {f.get("id") for f in (resolve(q["ref"], asked, dates)[0] for q in s["questions"]) if f} for s, _ in named}
    carved = sourceref.carve(named, groups, title_of, taken, brief, {k for k in groups if (nodes.get(k) or {}).get("tag") == "page"}, listed)  # asked under another heading: found by its questions (issue 729)

    def participant(key) -> bool:  # said by name, or one of two people on the form, so a word that may be either ("Student") is enough (issue 741)
        asks = {"Header_Title__c": title_of[key], "fields": groups[key]}
        return patterns.takes_part(asks) or patterns.takes_part(asks, perhaps=True)
    readers = []  # [(section, known, words, kinds, is_it)]: each common line that can be read
    for section, words in named:
        known = patterns.section(words[0].lower()) if words else None
        kinds = patterns.consent_kinds(words)  # "consents photo" (issue 729)
        words = words[:1] if kinds else words
        variants = [v["id"] for v in (known or {}).get("variants") or []]
        if known is None or len(words) > 2 or words[1:] and words[1].lower() not in variants:
            meant = known["id"] if known else near("_".join(words), [s["id"] for s in patterns.sections()]) or (near(words[0], [s["id"] for s in patterns.sections()]) if words else None)
            which = near(words[1], variants) if known and words[1:] else None
            spec.errors.append(refuse(f"line {section['line']}: common {' '.join(words)!r} is not a common section" + (
                f" with that variant ({', '.join(variants) or 'it has none'})" if known else f": {', '.join(s['id'] for s in patterns.sections())}"),
                [word(section["line"], common_word(section), f"common {meant}{' ' + which if which else ''}" if meant else None)]))
            continue
        want = (known["id"], words[1].lower() if words[1:] else None)

        def is_it(key, want=want, kinds=kinds) -> bool:
            asks = {"Header_Title__c": title_of[key], "fields": groups[key], "component_type": "Repeater" if (nodes.get(key) or {}).get("repeat") else None}
            if want == ("second_person", "participant"):
                return participant(key)
            if kinds and set().union(*(patterns.consents_asked(f.get("label")) for f in groups[key])) != set(kinds):
                return False
            return patterns.best_section(asks) == want[0] and (want[1] in (None, "second_address") or patterns.variant_of(want[0], asks) == want[1])
        readers.append((section, known, words, kinds, is_it))

    def is_its_kind(section, known, words) -> list:
        """`common signature guardian` over the source's one plain "Signature", or `common contact` over its "Parent or guardian": the spec's own word says whose it is, so the source's title need not.
        One that another line of the spec reads stays that line's."""
        reads = "second_person" if known["id"] == "contact" else known["id"] if words[1:] == ["guardian"] else None
        others = [r[4] for r in readers if r[0] is not section]
        return [key for key in groups if reads and key not in used and heads(key) and patterns.best_section({"Header_Title__c": title_of[key], "fields": groups[key]}) == reads and not any(other(key) for other in others)]

    def heads(key) -> bool:  # a whole page of a source is never taken for one section on its questions alone: a described form's pages are its sections
        return brief or (nodes.get(key) or {}).get("tag") != "page"

    def titled(section, key) -> bool:
        return bool(section["title"]) and _plain(_unnumbered(title_of[key])) == _plain(_unnumbered(section["title"]))

    def takes(section, is_it) -> list:
        free = [key for key in groups if key not in used]
        return [key for key in free if titled(section, key)] or [key for key in free if heads(key) and is_it(key)]
    first_of = {}
    for section, _, _, _, is_it in readers:
        lines = [(resolve(q["ref"], asked, dates)[0], q) for q in section["questions"]]
        first_of[id(section)] = (lines, next((f for f, _ in lines if f), None))
    # The lines only one section answers to are settled first: a camper's line that leaves the parent's as the only one left (issue 741)
    several = {id(r[0]): hits for r in readers if id(r[0]) not in carved and len(hits := takes(r[0], r[4])) > 1}
    # A participant's question typed under the respondent's line is the participant's: it goes with that section, which another line takes
    for section, known, *_ in readers:
        for q in [q for q in section["questions"] if known["id"] == "contact" and not q["opts"]] if id(section) in several else []:
            field = resolve(q["ref"], asked, dates)[0]
            key = starter_plan.place_of(field, nodes)[0] if field else None
            if key in groups and participant(key) and any(r[4](key) for r in readers if r[0] is not section and r[1]["id"] != "contact"):
                section["questions"].remove(q)
                taken.discard(field.get("id"))
                left = [(f, line) for f, line in first_of[id(section)][0] if line is not q]
                first_of[id(section)] = (left, next((f for f, _ in left if f), None))
                spec.said.append(f"line {q['line']}: {str(field.get('label')).strip()!r} ({field.get('id')}) is asked in the source's {title_of[key]!r}, so it is on that section, not on the respondent's")
    for section, known, words, kinds, is_it in sorted(readers, key=lambda r: id(r[0]) in several):
        hits = [""] if id(section) in carved else takes(section, is_it) or is_its_kind(section, known, [w.lower() for w in words])
        (lines, first), fill = first_of[id(section)], carved.get(id(section))
        home = starter_plan.place_of(first, nodes)[0] if first else None
        usual = hits
        if len(hits) > 1:  # the section its own line starts, else the first the source asks that no other line of the spec is
            theirs = [s for s in spec.sections() if s is not section]
            usual = [key for key in hits if not any(titled(s, key) for s in theirs) and not (known["id"] == "contact" and participant(key))] or hits
            hits = [home] if home in usual else usual[:1]
        if id(section) in several and hits and hits[0]:
            others = [title_of[k] for k in several[id(section)] if k != hits[0]]
            whose = "the person who fills in the form is asked there" if known["id"] == "contact" and hits[0] == usual[0] else "its first question is listed there" if hits[0] == home else "the first the source asks"
            spec.said.append(f"line {section['line']}: common {' '.join(words)} is the source's {title_of[hits[0]]!r}: {whose}, and {' and '.join(map(repr, others))} {'is a section' if len(others) == 1 else 'are sections'} of {'its' if len(others) == 1 else 'their'} own")
        on_page = first and (nodes.get(home) or {}).get("tag") == "page"
        if first and not kinds and (not hits or fill is not None and on_page):  # a source with no section headings (a PDF's pages): from the first question listed to the next one listed
            mine = {f.get("id") for f in [*(f for f, _ in lines if f), *(fill or [])]}
            hits, fill = [""], list(fill or [])
            for f in asked[asked.index(first):]:
                if f.get("id") in taken and f.get("id") not in mine or starter_plan.place_of(f, nodes)[0] != home:
                    break
                fill += [f] if f not in fill else []
        if not hits:
            section["opts"] = [o for o in section["opts"] if o != common_word(section)]
            section["title"] = section["title"] or (known["title"] if first else "")
            spec.said.append(f"line {section['line']}: common {' '.join(words)}: nothing the source asks reads as that, so {'the section is its own questions' if first else 'it is left out'}")
            continue
        key = hits[0]
        if fill is None:
            used.add(key)
        section["title"] = section["title"] or title_of.get(key) or known["title"]
        order = [f.get("id") for f in asked]
        lines += [(f, {"ref": str(f.get("id")), "opts": [], "line": section["line"]}) for f in (fill if fill is not None else groups[key]) if f.get("id") not in taken or id(section) in carved and f.get("id") not in listed[id(section)]]
        lines.sort(key=lambda x: order.index(x[0].get("id")) if x[0] else len(order))
        section["questions"] = [q for _, q in lines]


def section_opts(section: dict, errors: list) -> dict:
    out: dict = {}
    for word in section["opts"]:
        low = word.lower()
        first = low.split()[0] if low.split() else ""
        # "repeater | min 2 | add Another dose" is "repeater min 2 add Another dose": how a chat wrote it the first time, twice (issue 770)
        apart = first in ("min", "max") and re.fullmatch(r"(?:(?:min|max)\s+\d+[\s,]*)+(?:add\s+.+)?", low) or first == "add" and len(word.split()) > 1
        if first in ("repeater", "table") or apart:
            if not apart:
                out["repeat"] = first
            elif not any(w.lower().split()[:1] == ["common"] for w in section["opts"]):
                out.setdefault("repeat", "repeater")
            for m in re.finditer(r"\b(min|max)\s+(\d+)", word, re.I):
                out[m.group(1).lower()] = int(m.group(2))
            add = re.search(r"\badd\s+(.+)$", word, re.I)
            if add:
                out["add"] = add.group(1).strip()
        elif low == "once":
            out["repeat"] = "once"
        elif first == "common":
            pass  # read before the questions are placed (from_catalog)
        elif low.startswith("show when"):
            out["when"] = parse_when(word, section["line"], errors)
        elif low.startswith("reuse "):
            out["reuse"] = word[6:].strip()
        elif low == "always":
            out["always"] = True  # as on a question: no rule for the section, or for a question in it that has none of its own here (issue 769)
        elif low == "new":
            out["new"] = True  # never matched to a library component: the person undid the match, or wants it new
        elif first in ("likert", "matrix"):
            out["likert"] = "Number" if "number" in low.split()[1:] else "Picklist"
        elif first in PLACEHOLDERS and len(word.split()) > 1:  # its name when it has one, else what it does: nobody has to name a flow to draw a form (issue 753)
            named = re.fullmatch(r"(?:c:)?\w+", word.split()[1]) if len(word.split()) == 2 else None
            out["placeholder"] = (first, word.split()[1] if named else "")
            out.setdefault("does", "" if named else word.split(None, 1)[1].strip())
        elif first in ("does", "looks", "updates") and len(word.split()) > 1:
            out[first] = word.split(None, 1)[1].strip()
        else:
            errors.append(refuse(f"line {section['line']}: {word!r} is not a section setting (repeater, table, once, show when, always, reuse, new, "
                                 "likert, flow <what it does, or its name>, lwc <the same>, does, looks, updates)", corrected.setting(section["line"], word, ("repeater", "table", "once", "new", "likert"), ("reuse", "common", "flow", "lwc", "does", "looks", "updates"))))
    return out


def ancestors(node_id, nodes: dict) -> list:
    out, seen = [], set()
    while node_id in nodes and node_id not in seen:
        seen.add(node_id)
        out.append(node_id)
        node_id = nodes[node_id].get("parent_id")
    return out


def _unnumbered(title: str) -> str:
    """A section title without the number printed before it ("2 Address", "2. Address")."""
    return re.sub(r"^\d+[.)]?\s+", "", str(title or "").strip())


def source_repeats(asked: list, nodes: dict) -> dict:
    """{source node: [question ids]}: each block the source repeats and what it asks, for the check and the repair alike. A block that
    only repeats one field is not one."""
    out: dict = {}
    for f in asked:
        node = next((n for n in ancestors(f.get("section_id") or f.get("section_path"), nodes)
                     if nodes[n].get("repeat") and not nodes[n].get("repeats_field")), None)
        if node is not None:
            out.setdefault(node, []).append(f.get("id"))
    return out


def source_sections(ir: dict, asked: list) -> dict:
    """{title, as compared: [source ids]}: each titled source section's questions, for a shell section listed by title only."""
    nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}
    out: dict = {}
    for f in asked:
        key, _ = starter_plan.place_of(f, nodes)
        title = starter_plan.title_of(nodes.get(key))
        if title and (nodes.get(key) or {}).get("tag") != "page":
            out.setdefault(_plain(title), []).append(f.get("id"))
    return out


def expand(text: str, folder: pathlib.Path, ir: dict, shell: bool = False, edition: str | None = None,
           org_id: str | None = None, config: dict | None = None) -> tuple[dict | None, list]:
    """(plan, errors). The plan is None when any error is found. config: the project's settings, for a kit saved as this org's choice."""
    spec = parse(text)
    dates = starter_plan.date_groups(ir)
    asked = asked_fields(ir, dates)
    from_catalog(spec, ir, asked, dates)
    nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}
    for line in billingkept.keep(spec, asked, dates, resolve, lambda f: starter_plan.place_of(f, nodes)[0], lambda key: starter_plan.title_of(nodes.get(key)), nodes):
        print(line)  # what the payment step does not take stays, with no failed step (issue 734)
    head = spec.head
    brief = ((ir.get("source") or {}).get("platform") or "") == "brief"
    look = head.get("look", "").lower().replace("optimized", "optimised")
    said, put_back = specrepair.apply(sys.modules[__name__], spec, ir, asked, dates, look, brief, shell)  # what the source answers itself (issue 741)
    said = spec.said + said
    errors = list(spec.errors)
    branding, _, brand_asked = head.get("branding", "").strip().partition(" ")  # "asked Riverbend Gardens": the brand the request names (issue 726)
    branding = branding.lower().rstrip(",:")
    no_brand = f"{branding} {brand_asked}".strip().lower() == firstdraw.NO_BRAND  # their answer to which brand
    branding = "" if branding in ("none", "no") else branding if branding else "asked" if firstdraw.asks_theirs(ir) else ""
    if branding and branding not in firstdraw.ASKED:
        meant = near(branding, firstdraw.ASKED)
        errors.append(refuse(f"branding: {branding!r} is not one of {', '.join(firstdraw.ASKED)}: asked when the request asks for their brand, with the brand's name after it when it names one, "
                      "organization when it names who the form is for, saved for the choice this org's settings hold", *(
            [[corrected.head("branding", f"{meant} {brand_asked}".strip())]] if meant else [[corrected.head("branding", "asked " + head["branding"].strip())], [corrected.head("branding", "organization")]])))
    if not brief and look not in ("original", "optimised"):
        errors.append(refuse("no look line: write \"look: original\" or \"look: optimised\", the person's answer to the look question",
                             [corrected.head("look", "original")], [corrected.head("look", "optimised")]))
    brand = None
    if "brand" in head:
        brand = brand_record(head, errors)
    elif not shell:
        errors.append(refuse(NO_BRAND_LINE, *BRAND_WAYS))
    kind = head.get("kind", "other").lower() or "other"
    if kind not in starter_plan.KINDS:
        errors.append(refuse(f"kind {kind!r}: one of {', '.join(starter_plan.KINDS)}", [corrected.head("kind", near(kind, starter_plan.KINDS) or "other")]))
    if not spec.pages:
        errors.append(refuse("no page line: write \"page: <title>\", then its \"section: <title>\" lines", [corrected.end(*laid_out(ir, asked, head))]))
    elif look == "original" and not brief and not shell:  # a shell may draw its first pages before the rest exist
        # The original look keeps the source's pages (issue 461: a two-page FormAssembly form was written as one page, and the
        # reply then called the original "one scrolling page"; the text the second page held moved with it)
        source_pages = [n for n in ir.get("structure") or [] if n.get("tag") == "page"]
        if len(source_pages) > 1 and len(spec.pages) != len(source_pages):
            names = ", ".join(repr(starter_plan.title_of(n) or f"Page {i}") for i, n in enumerate(source_pages, 1))
            theirs = on_their_pages(spec, ir, asked, dates, source_pages)
            errors.append(refuse(f"the source has {len(source_pages)} pages ({names}) and the spec {len(spec.pages)}: the original look keeps "
                                 "the source's pages, so write one \"page:\" line for each, in its order, each with its own sections"
                                 + ("" if theirs else ". Questions under different page rules or buttons are on one page of the source, or a common section is on two: which rule, button or "
                                    "part each page has is the spec's to say"), [corrected.body(*theirs)] if theirs else []))
    # A bare "section:" (no title) leaves the grouping to the run, only where the person named no sections: a brief, or a
    # source with no titled sections of its own. The run groups its questions (starterlook.regroup) and the org's rows per
    # section guides the groups (consistency.follow_rows); a section the person or the source named never splits
    # With the original look a bare "section:" is the source's own: questions it asks outside any titled section stay there,
    # untitled (the source check says so when a question was moved out of a section the source titles)
    def section_named(section) -> list:
        own = [t for f in (resolve(q["ref"], asked, dates)[0] for q in section["questions"]) if f and (t := starter_plan.title_of(nodes.get(starter_plan.place_of(f, nodes)[0])))]
        return [corrected.ref(section["line"], _unnumbered(own[0]) if own else "Your answers")] if section["questions"] else [cut(section["line"])]
    run_groups = brief or look == "original" or not source_sections(ir, asked_fields(ir, starter_plan.date_groups(ir)))
    additions = [w.strip().lower().replace(" ", "_") for w in re.split(r"[,;]", head.get("add", "")) if w.strip()]
    for name in additions:
        if name not in originalrule.ADDITIONS:
            meant = near(name, originalrule.ADDITIONS)
            errors.append(refuse(f"add: {name!r} is not something the original look can add: one of {', '.join(originalrule.ADDITIONS)}",
                                 [corrected.head("add", ", ".join(dict.fromkeys(a if a != name else meant for a in additions if a != name or meant)) or None)]))
    for i, page in enumerate(spec.pages, 1):
        if not page["title"]:
            errors.append(refuse(f"page {i} (line {page['line']}) has no title: write it after \"page:\"", [corrected.ref(page["line"], f"Page {i}")]))
        if not page["sections"]:
            errors.append(refuse(f"page {i} {page['title']!r} has no section line", [cut(page["line"])] if len(spec.pages) > 1 else [corrected.end(*laid_out(ir, asked, head)[1:])]))
        for section in page["sections"]:
            if not section["title"] and not run_groups:
                errors.append(refuse(f"line {section['line']}: a section with no title: write the title the source prints after \"section:\"", section_named(section)))
            elif planrules.looks_like_id(section["title"]):
                errors.append(refuse(f"line {section['line']}: {section['title']!r} is an id, not a title: write the title the source prints", section_named(section)))

    asked_ids = [f.get("id") for f in asked]
    named_already = {f.get("id") for f in (resolve(q["ref"], asked, dates)[0] for s in spec.sections() for q in s["questions"]) if f} - set(put_back)  # one a repair put back may be what the line meant

    def meant_by(ref: str) -> list:
        """The questions a line that names none, or more than one, can only mean: each that its words are the label of, else the closest by id or label."""
        key = _plain(ref.strip().strip("\"'"))
        same = [f for f in asked if key in (_plain(f.get("label")), _plain(f.get("label_as_printed")))]
        if same:
            return [str(f.get("id")) for f in same if f.get("id") not in named_already] or [str(same[0].get("id"))]
        said = {str(x): str(f.get("id")) for f in reversed(asked) for x in (f.get("id"), f.get("label")) if x and f.get("id") not in named_already}
        hit = near(ref, said) or near(ref.replace("_", " "), said)
        return [said[hit]] if hit else []

    def elsewhere(field_id) -> list:
        """The question in a section of the source's own title, on the page of the question before it that everyone sees."""
        before = asked_ids[:asked_ids.index(field_id)]
        pages = [p for i in reversed(before) for p in spec.pages if any(q["ref"] == str(i) or (resolve(q["ref"], asked, dates)[0] or {}).get("id") == i for s in p["sections"] for q in s["questions"])]
        page = next((p for p in [*pages, *spec.pages] if not p.get("when")), None)
        title = _unnumbered(starter_plan.title_of(nodes.get(starter_plan.place_of(by_id[field_id], nodes)[0])) or str(by_id[field_id].get("label") or "More").strip())
        return [corrected.own(page["line"], title, field_id)] if page else [corrected.end("page: " + title, "section: " + title, str(field_id))]
    by_id = {f.get("id"): f for f in ir.get("fields") or []}

    # Each question line, and each drop, to its source question
    placed: dict = {}  # source id: (section, question line, its settings)
    for section in spec.sections():
        section["settings"] = section_opts(section, errors)
        for q in section["questions"]:
            field, why = resolve(q["ref"], asked, dates)
            if field is None:
                errors.append(refuse(f"line {q['line']}: {why}", *([[corrected.ref(q["line"], i)] for i in meant_by(q["ref"])] or [[cut(q["line"])]])))
                continue
            ref_id = str(q["ref"]).strip().strip("\"'")
            if dates.get(ref_id) and ref_id != dates[ref_id].anchor:
                continue  # a Month, Day or Year part: its date question is the anchor's line
            if field.get("id") in placed:
                errors.append(refuse(f"line {q['line']}: {field.get('id')} is listed twice (also line {placed[field.get('id')][1]['line']})",
                                     [cut(q["line"])], [cut(placed[field.get("id")][1]["line"])]))
                continue
            placed[field.get("id")] = (section, q, question_opts(q, errors))
    dropped: dict = {}
    refused: set = set()  # a drop line refused below, named once
    paying = planrules.in_payment(ir) if spec.drops else set()
    left_to_person = lambda f, why: str(f.get("id")) in paying and planrules.PAY.search(why) and not planrules.surely_ordinary(f)  # noqa: E731  the reply names it (planrules.not_carried)
    shell_titled = source_sections(ir, asked) if shell else None  # a shell section listed by title takes these later
    for ref, reason, line in spec.drops:
        group = dates.get(ref.strip().strip("\"'"))
        if group and ref.strip().strip("\"'") != group.anchor:
            continue  # a Month, Day or Year part folds into its date question (plan_form's DATES line says to drop it)
        field, why = resolve(ref, asked, dates)
        if field is None and any(str(f.get("id")) == ref.strip() for f in ir.get("fields") or []):
            continue  # a hidden or system value: the run leaves it out itself, so naming it is no mistake
        if field is None:
            errors.append(refuse(f"line {line}: {why}", [cut(line)]))
        elif not reason:
            errors.append(refuse(f"line {line}: drop {field.get('id')} with its reason: \"drop: {field.get('id')} | <why>\"",
                                 [word(line, None, "Taken by the payment step")] if planrules.is_card_detail(field) else [cut(line)]))
        elif field.get("id") in placed:
            errors.append(refuse(f"line {line}: {field.get('id')} is both dropped and listed under a section", [cut(line)], [cut(placed[field.get("id")][1]["line"])]))
        elif (row := row_held(reason, field, spec, placed, by_id, shell_titled)) is None and not planrules.is_card_detail(field) and not left_to_person(field, reason):
            # Drop nothing (issue 622): every question here is one a person sees, a conditional one included. A Repeater's
            # other row names the section that asks it, checked here, never taken from the reason's words (issue 626)
            refused.add(field.get("id"))
            errors.append(refuse(f"line {line}: {field.get('id')} {str(field.get('label') or '').strip()!r} is a question the person sees in the "
                          "source, so it is never dropped: list it under its section, with \"show when <q> = <value>\" when the rule's "
                          "question is on the form, else \"always\" (the run records the old rule as a decision). Another row of a "
                          "Repeater or Table names that section by its title, which lists the same question for its first row", [cut(line), *elsewhere(field.get("id"))]))
        else:
            dropped[field.get("id")] = {"reason": reason, **({"row_of": row} if row else {})}
    folded = {i: g for i, g in dates.items() if i != g.anchor}
    dropped.update({i: dict(dropped[g.anchor]) for i, g in folded.items() if g.anchor in dropped})  # a date's parts go with it

    # Every show rule names a question on the form and one of its choices, checked now so one run lists every error
    rules = [(placed[i][2].get("when"), placed[i][1]["line"], placed[i][1]["opts"], "always") for i in placed]
    rules += [(s["settings"].get("when"), s["line"], s["opts"], None) for s in spec.sections()]
    rules += [(page.get("when"), page["line"], [page["rule"]] if page.get("rule") else [], None) for page in spec.pages]
    payment, prefill = spec.payment, spec.prefill = payment_and_prefill(head, errors)
    rules.append((payment, "payment", [], None))
    cards = [by_id[i] for i in dropped if i in by_id and not dropped[i].get("row_of")
             and (planrules.is_card_detail(by_id[i]) or left_to_person(by_id[i], dropped[i]["reason"]))]
    if cards and not payment:
        errors.append(refuse(f"drop: {', '.join(str(f.get('id')) for f in cards)}: card details leave the form only for the payment step, and the "
                      "spec has none: add \"payment: always\", \"payment: when <q> = <value>\", or \"payment: later\" when the person leaves it for later (said on "
                      "the notes board, on no page)", [corrected.head("payment", "always")], *([[corrected.head("payment", their_rule)]] if (their_rule := card_rule(ir, cards, nodes)) else []),
                             [corrected.head("payment", "later")]))
    for param, ref in prefill:
        field, why = resolve(ref, asked, dates)
        if field is None or field.get("id") in dropped:
            meant = meant_by(ref) if field is None else []
            errors.append(refuse(f"prefill: {param} {ref!r}: " + (why or "that question is dropped"),
                                 *([[corrected.head("prefill", "; ".join(f"{p} {i if x == ref else x}" for p, x in prefill))] for i in meant]
                                   or [[corrected.head("prefill", "; ".join(f"{p} {x}" for p, x in prefill if x != ref) or None)]])))
    for when, line, opts, instead in rules:
        if not isinstance(when, tuple):
            continue
        field, why = resolve(when[0], asked, dates)
        typed = next((o for o in opts if parse_when(o, 0, []) == when), None)

        def written(ref, value) -> list:
            """The rule with this question and this choice; None: without the rule, which for a question is "always"."""
            if ref is None:
                return [corrected.head("payment", "always")] if line == "payment" else [word(line, typed, instead)]
            return [corrected.head("payment", f"when {ref} {when[1]} {value}")] if line == "payment" else [word(line, typed, f"show when {ref} {when[1]} {value}")]
        if field is None or field.get("id") in dropped:
            key = str(when[0]).strip().strip("\"'")
            if field is None and any(key == str(f.get("id")) or _plain(f.get("label")) == _plain(key) for f in ir.get("fields") or [] if f.get("id") not in dates):
                why = "a hidden value of the source, which nobody answers on the form, so no rule can read it: write \"always\", or a rule on a question people see"
            hidden = "a hidden value" in (why or "")
            near_by = {str(f.get("id")): f for f in asked}
            meant = [] if field is not None or hidden else [str(near_by[i].get("id")) for i in (meant_by(when[0]) or [
                str(f.get("id")) for f in asked if near(when[0], [str(f.get("id")), str(f.get("label"))])][:1])]
            errors.append((ask if meant else refuse)(f"line {line}: show when {when[0]!r}: " + (why or "that question is dropped"), *([written(i, when[2]) for i in meant] or [written(None, None)])))
            continue
        options = starter_plan.option_labels(field)
        values, missing = picked(when[2], options) if options else ([when[2]], [])
        if missing:
            errors.append(ask(not_picked(line, when[0], when[2], missing, options), *(written(when[0], v) for v in meant_choices(when[2], missing, options))))
        elif values != [when[2]] and any(v not in values for v in _either(when[2])):
            said.append(f"{f'line {line}' if isinstance(line, int) else line}: show when {when[0]} {when[1]} {when[2]!r} is {' or '.join(map(repr, values))}, as {_said_name(field)} offers it")

    if shell:
        # The shell: a section with no question listed takes the source's section of the same title; every question still
        # unlisted joins the section of the listed question before it in the source's order
        titled = source_sections(ir, asked)
        for section in spec.sections():
            if section["questions"] or not section["title"]:
                continue
            ids = [i for i in titled.get(_plain(section["title"]), []) if i not in placed and i not in dropped]
            if not ids:
                meant = near(section["title"], [t for t, held in titled.items() if any(i not in placed and i not in dropped for i in held)])
                own_words = next((starter_plan.title_of(n) for n in nodes.values() if meant and _plain(starter_plan.title_of(n)) == meant), None)
                errors.append(refuse(f"line {section['line']}: section {section['title']!r}: the source has no section of that title, so list "
                                     "its first question under it", [corrected.ref(section["line"], own_words)] if own_words else [cut(section["line"])]))
            for i in ids:
                placed[i] = (section, {"ref": i, "opts": [], "line": section["line"]}, {})
        last = next((placed[i][0] for i in asked_ids if i in placed), None)
        for i in asked_ids:
            if i in placed:
                last = placed[i][0]
            elif i not in dropped and last is not None:
                placed[i] = (last, {"ref": i, "opts": [], "line": last["line"]}, {})
    else:
        for i in asked_ids:
            if i not in placed and i not in dropped and i not in refused:
                card = planrules.is_card_detail(by_id[i])
                errors.append(refuse(f"{i} {str(by_id[i].get('label') or '').strip()!r} is on no section and not dropped: list it under its "
                                     "section" + (f", or write \"drop: {i} | <why>\" with the payment step" if card else ""),
                                     [corrected.end(f"drop: {i} | Taken by the payment step"), *([] if head.get("payment") else [corrected.head("payment", "always")])] if card else elsewhere(i)))
        for section in spec.sections():
            if not section["questions"]:
                errors.append(refuse(f"line {section['line']}: section {section['title'] or '(no title)'!r} lists no question", [cut(section["line"])]))

    # The source's repeat groups: each one the spec places needs its choice (a Repeater, a Table, or asked once)
    nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}
    repeat_of: dict = {}  # spec section id: the source group it repeats
    for node_id, ids in source_repeats(asked, nodes).items():
        ids = [i for i in ids if i in placed]
        if len(ids) < 2:
            continue
        sections = {id(placed[i][0]): placed[i][0] for i in ids}
        for section in sections.values():
            if not section["settings"].get("repeat") and not shell:
                beside = [i for i in placed if placed[i][0] is section and i not in ids]
                lines_of = {i: placed[i][1]["line"] for i in beside}
                away = [e for i in beside for e in (cut(lines_of[i]), corrected.own(section["line"], f"About {section['title']}" if section["title"] else "Your details", " | ".join([str(placed[i][1]["ref"]), *placed[i][1]["opts"]])))]
                errors.append(refuse(f"line {section['line']}: section {section['title']!r} holds {', '.join(ids)}, which the source repeats "
                                     f"({nodes[node_id].get('repeat_label') or 'add another'}): add \"| repeater\", \"| table\" or \"| once\""
                                     + (f", and give {', '.join(beside)}, asked once, a section of its own" if beside else ""),
                                     [word(section["line"], None, "repeater"), *away], [word(section["line"], None, "once")]))
            repeat_of[id(section)] = nodes[node_id]

    library = None
    unused = ""
    unresolved, org_kind = False, ""
    head["org"], asked = firstdraw.asked_org(head.get("org"))
    if head["org"]:  # before its edition, library or saved brand is taken: the config's only org may be another one (issue 717)
        saved_as = head.get("library") or firstdraw.LIBRARY
        read = read_library(saved_as, folder, []) if saved_as.lower() != "none" else None
        org_id, known_here = firstdraw.resolve(head["org"], config, (read or {}).get("index"))
        unresolved, org_kind = not known_here, firstdraw.org_kind(head["org"], (read or {}).get("index"), org_id) if asked or org_id else ""  # a connector's own name asks for no kind
        edition = None if unresolved else canvas_state.org_entry(config or {}, {"intake": {"org_id": org_id}})[1].get("edition")
    if "library" not in head:  # the one that was read, only when it is the intended org's (issue 717)
        head["library"], unused = firstdraw.library_line(folder, [head.get("organization"), head.get("org")], config, org_id, bool(head["org"]) and not asked)
    if head["library"].startswith(firstdraw.UNSURE):
        errors.append(corrected.ask(f"the component library that is here, {unused}, is not known to be the connected org's: nothing in the request names that org. Loaded for that org, from the "
                                    "person's own artifacts: say so with the library line. Another customer's: none", [corrected.head("library", head["library"].removeprefix(firstdraw.UNSURE))], [corrected.head("library", "none")]))
        head["library"] = unused = ""
    if head["library"].lower() == "none":
        head["library"] = ""
    if not head["library"] and (reused := [(s["line"], o) for s in spec.sections() if s["settings"].get("reuse") for o in s["opts"] if o.lower().startswith("reuse ")]):
        here = firstdraw.savedlibrary.read(firstdraw.place(folder, firstdraw.LIBRARY))
        errors.append(refuse("reuse needs the linked component library: add \"library: <its folder>\"" + ("" if here else "; none is loaded here, so without one the section is built new"),
                             [corrected.head("library", firstdraw.LIBRARY)] if here else [word(line, o) for line, o in reused]))
    elif head["library"]:
        library = read_library(head.get("library"), folder, errors, org_id)
        if library is not None and (why := firstdraw.not_theirs(library["index"], [head.get("organization"), head.get("org")], config, org_id)):
            errors.append(refuse(f"library: {why}", [corrected.head("library", "none")]))
        known = {c.get("name"): c for c in library_rows(library)}
        for s in spec.sections():
            name = s["settings"].get("reuse")
            if name and library is not None and name not in known:
                typed, meant = next(o for o in s["opts"] if o.lower().startswith("reuse ")), near(name, known)
                errors.append(refuse(f"line {s['line']}: reuse {name!r}: the linked component library has no component of that name", [word(s["line"], typed, f"reuse {meant}" if meant else None)]))
            if name and s["settings"].get("new"):
                errors.append(refuse(f"line {s['line']}: reuse and new on one section: keep the one the person chose", *(
                    [word(s["line"], o)] for o in s["opts"] if o.lower() == "new" or o.lower().startswith("reuse "))))
    if errors:
        return None, errors

    # The source, reshaped by the spec: its pages and sections, its order, its words; then the starter's derivation
    work = copy.deepcopy(ir)
    structure, owner = [], {}
    # With the original look a section's title is the source's own, as printed: a number the source prints comes with it,
    # and none is added (a spec that writes "About You" for the source's "1 About You" gets the source's)
    printed = {}
    for n in (ir.get("structure") or []) if look == "original" else []:
        title = starter_plan.title_of(n)
        if title and n.get("tag") != "page":
            printed.setdefault(_plain(_unnumbered(title)), title)
    for p, page in enumerate(spec.pages):
        structure.append({"id": f"spec-p{p + 1}", "tag": "page", "label": page["title"]})
        for section in page["sections"]:
            sid = f"spec-s{len(owner) + 1}"
            owner[id(section)] = sid
            title = printed.get(_plain(_unnumbered(section["title"])), section["title"]) if section["title"] else ""
            node = {"id": sid, "tag": "section", "parent_id": f"spec-p{p + 1}", "label": title}
            if not section["title"]:
                node["grouped_by_run"] = True  # the person named no section here: the run groups its questions
            named = next((o.lower().split()[1:] for o in section["opts"] if o.lower().split()[:1] == ["common"]), [])
            if named:  # whose answers these are is the spec's word, kept for each later read of the plan (patterns.named_as)
                node["common_said"] = " ".join(named[:1] if patterns.consent_kinds(named) else named)
            settings = section["settings"]
            if settings.get("repeat") in ("repeater", "table"):
                group = repeat_of.get(id(section)) or {}
                node.update(repeat=True, repeat_label=settings.get("add") or group.get("repeat_label") or "Add another")
                if not group:  # the spec's word, not a block the source repeats: a common section keeps its own rows (issue 477)
                    node["repeat_by_spec"] = {"add": settings.get("add")}
            structure.append(node)
    page_of = {}
    for p, page in enumerate(spec.pages):
        for section in page["sections"]:
            page_of[owner[id(section)]] = f"spec-p{p + 1}"
    where = {i: owner[id(placed[i][0])] for i in placed}

    def mapped(node_id):
        """A source node's place in the spec: the spec section of the first question under it, else its parent's."""
        for i in asked_ids:
            if i in where and node_id in ancestors(by_id[i].get("section_id") or by_id[i].get("section_path"), nodes):
                return where[i] if nodes[node_id].get("tag") != "page" or brief and sourceref.one_of_many(node_id, where, page_of, by_id) else page_of[where[i]]
        parent = (nodes.get(node_id) or {}).get("parent_id")
        return mapped(parent) if parent in nodes else None

    for block in (work.get("form") or {}).get("content_blocks") or []:
        rule = starter_plan.text_rule(block, ir, nodes)  # read before the text moves: the spec's sections hold no rule of the source's
        if rule:
            block["rule"] = rule
        if block.get("section") in nodes:
            block["section"] = mapped(block["section"])
    # A rule on a whole source page (a Google Form's page branching, issue 463) follows it to the one spec page that holds
    # that page's questions and no other: a page the spec split or merged keeps no rule, and the source check names it
    for rule in work.get("conditions") or []:
        key = rule.get("element_id")
        if rule.get("governs") != "section" or (nodes.get(key) or {}).get("tag") != "page":
            continue
        under = {i for i in where if key in ancestors(by_id[i].get("section_id") or by_id[i].get("section_path"), nodes)}
        spec_pages = {page_of[where[i]] for i in under}
        one = next(iter(spec_pages)) if len(spec_pages) == 1 else None
        rule["element_id"] = one if one and all(i in under for i in where if page_of[where[i]] == one) else None
    # A spec section of exactly one source Likert matrix's rows (form-migrate's likert_id) is drawn as that matrix: the
    # starter keeps it one section, never regrouped by what its rows ask (issue 562)
    likert = {}
    for sid in set(where.values()):
        marks = {(by_id.get(i) or {}).get("likert_id") for i in where if where[i] == sid}
        rows = [i for i in where if where[i] == sid]
        source = nodes.get(next(iter(marks))) if len(marks) == 1 and len(rows) > 1 else None
        if isinstance((source or {}).get("likert"), dict):
            likert[sid] = source["likert"]
    for node in structure:
        if node["id"] in likert and not node.get("repeat"):
            node["likert"] = likert[node["id"]]
    work["structure"] = structure
    work["source_headings"] = bool(printed)  # whether the source prints section headings: the spec's own titles are not the source's
    # The spec's order; a shell keeps the source's order inside each section
    order = sorted(placed, key=lambda i: (list(owner).index(id(placed[i][0])), 0 if shell else [id(q) for q in placed[i][0]["questions"]].index(id(placed[i][1])),
                                          asked_ids.index(i)))
    fields = []
    for i in order:
        f = dict(by_id[i], section_id=where[i], section_path=where[i])  # the source given is never changed
        if f.get("likert_id"):
            f["likert_id"] = where[i]  # the matrix is its spec section now (likert, above)
        settings = placed[i][2]
        if "required" in settings:
            f["required"] = settings["required"]
        if settings.get("label") and not (i in dates and dates[i].anchor == i):
            f["label"] = f["label_as_printed"] = settings["label"]  # a date's own words come from its group (Date of Birth)
        fields.append(f)
        fields += [dict(by_id[j], section_id=where[i], section_path=where[i]) for j in folded if folded[j].anchor == i]
    rest = [f for f in ir.get("fields") or [] if f.get("id") not in placed and f.get("id") not in dropped and f.get("id") not in folded]
    work["fields"] = [*fields, *(dict(f, section_id=None, section_path=None) for f in rest)]
    # The read's own sections, dropped questions included: the blocks the source prints are counted from it (issue 481:
    # one reference block listed, the other dropped, drew a References Repeater with no row)
    work["read_fields"] = [{"id": f.get("id"), "label": f.get("label"), "section_id": f.get("section_id") or f.get("section_path")}
                           for f in ir.get("fields") or []]
    plan = starter_plan.build(work, folder, look or None, head.get("form") or None, kind, edition, org_id, named_sections=True,
                              additions=additions or None)
    if brand:
        if branding == "asked" and brand_asked.strip(" ,:\"'"):
            brand["asked_for"] = brand_asked.strip(" ,:\"'")
        brand.update({"answer": "none", "yes": "asked"} if no_brand else {})
        plan["intake"]["brand"] = brand  # what was really looked at: the draw prints the kit's question, or the offer to make one
    done = finish(plan, spec, placed, dropped, repeat_of, owner, by_id, head, library, shell, put_back, said, ir)
    if done[0]:
        starter_plan.commonshape.mark(done[0])  # read again: the spec's own controls and rows are on the sections now (issue 719)
        build_in = firstdraw.build_in((library or {}).get("index"), config, org_id)
        if org_kind:
            done[0]["intake"]["org_kind"] = org_kind
        if unresolved:  # no other org's settings are this form's (canvas_state.org_entry), and the reply says it is not checked (firstdraw.not_checked)
            done[0]["intake"]["org_unresolved"] = True
        elif build_in and build_in["name"]:
            done[0]["intake"]["build_in"] = {k: v for k, v in build_in.items() if k != "says"}  # never its connector: the canvas carries the plan
        if unused:
            done[0].setdefault("library_matches", []).append({"kind": "unused", "auto": True, "asked": False, "line": unused})
        starter_plan.note_foot_contacts(done[0], ir)  # the spec's own contact decides what the confirmation names
        saved = brandlook.saved_kit(config or {}, done[0])
        wrong = firstdraw.brand(done[0], folder, branding, saved)  # their kit, on from the first draw (issue 717)
        firstdraw.record(done[0], folder, branding, saved, head.get("principles", "").strip().lower() == "none")
        wrong += [] if wrong else firstdraw.problems(done[0])
        if wrong:
            return None, wrong
        if said:
            done[0]["spec"]["repaired"] = said
    return done


def read_library(path, folder: pathlib.Path, errors: list, org_id: str | None = None) -> dict | None:
    """The org component library from the spec's library line: {index: org-components.json, fields: fields.json or {}}.
    A relative folder is the form's own, else the current folder's, else the one that holds _forms/. A library from before the mapped mark loads the same."""
    places = [pathlib.Path(path)] if pathlib.Path(path).is_absolute() else [folder / path, pathlib.Path(path), savedlibrary.home(folder / "plan.json") / path]
    for base in places:
        found = savedlibrary.read(base)  # with the files of a refresh noted beside it (issue 668)
        if found is None:
            continue
        principles = next((p for p in map(orgprinciples.load, found["folders"]) if p), None)
        other = savedlibrary.elsewhere(found["index"], org_id)  # what another org's forms ask says nothing of this one's
        return {"index": found["index"], "fields": found["fields"], "principles": principles, "asked": {} if other else askedbefore.asked_as(askedbefore.load(found["folders"])),
                "folder": savedlibrary.called(folder / "plan.json", base)}
    errors.append(refuse(f"library {path!r}: no project/org-components.json there", [corrected.head("library", firstdraw.LIBRARY if firstdraw.savedlibrary.read(
        firstdraw.place(folder, firstdraw.LIBRARY)) else "none")]))
    return None


PACKAGED = json.loads((HERE / "formdesign" / "packagedcomponents.json").read_text())["components"]
PACKAGED_FLOOR = 0.5  # a packaged component that adds more than it holds is no better than the section itself


def library_rows(library) -> list:
    """The components a form can reuse: the org's own, as its saved library lists them, then the ones the Flow Tool Kit package
    ships, which every org with it has and no saved library lists (issue 674: the packaged Address was never offered). The
    org's own come first, so one that fits as well is the one offered."""
    own = ((library or {}).get("index") or {}).get("components") or []
    names = {c.get("name") for c in own}
    return [*own, *(c for c in PACKAGED if c["name"] not in names)]


def reuse(component: dict, known: dict, why: str, question: str) -> None:
    """A plan component made a reuse of the library component the spec's `reuse` line names, the way a catalog match is
    recorded (catalog_match and the reuse question, recommended reuse and unanswered until the person says). A match the
    run finds on its own is only a suggestion (library_sections), asked by name at build time."""
    key = component["key"]
    component.clear()
    component.update(key=key, decision="reuse", name=known["name"], object=known.get("object") or "Form_Submission__c",
                     shape=known.get("kind") or "record", reason="Catalog match: " + why,
                     catalog_match={"name": known["name"], **({"label": known["label"]} if known.get("label") else {}), "why": why},
                     asked={"question": question, "recommended": "reuse", "answer": ""})


def _same_question(entry: dict, settings: dict, info: dict, name: str) -> str | None:
    """Why an org field asks this question: its label is the question's words, the chat's or the source's, or those words
    as a field's 40-character label cuts them ("Is any member of your household a"). None when it does not."""
    label = _plain(info.get("label"))
    if len(label.split()) < 2 or not _one_turn(entry, settings, info):
        return None
    asked = [str(w) for w in (entry.get("label"), settings.get("asked")) if w]
    if settings.get("other_party"):  # another party's question: a field named for that party, never one that names nobody (issue 666)
        found = any(otherparty.same(settings["other_party"], w, f"{info.get('label')} {name.replace('_', ' ')}") for w in asked)
        return f"the same question about the {settings['other_party']}" if found else None
    if any(_plain(w) == label for w in asked):
        return "the same label"
    if starter_plan.dateparts() is None:
        return None
    from formmigrate.fieldplan import _short_label  # the one rule that cut the org's label

    return "the same question, its label cut short" if any(_plain(_short_label(w.strip(" :*"))) == label or fieldmeaning.cut_off(w, info.get("label")) is not None for w in asked) else None


def _about(entry: dict, settings: dict, info: dict) -> bool:
    """Whether the field's own label is about this question: each of its words that carry a meaning is in it, and it has one."""
    label = fieldmeaning.label_words(info.get("label")) - fieldmeaning.FILLER
    return bool(label) and any(label <= fieldmeaning.label_words(w) for w in (entry.get("label"), settings.get("asked")) if w)


def _asked_before(entry: dict, settings: dict, words: list | None) -> str | None:
    """Why a field may ask this question: another form of the org asked it there in these very words, whole. "If yes, please explain" is asked of anything, so the field is taken only when its label
    is about the question too (`_about`), and is offered otherwise: another form's allergy details were taken for an answer about something else (issue 770)."""
    mine = {_plain(w) for w in (entry.get("label"), settings.get("asked")) if w and len(_plain(w).split()) > 2}
    return "another form asks the same question there" if not settings.get("other_party") and mine & {_plain(w) for w in words or []} else None


def _one_turn(entry: dict, settings: dict, info: dict) -> bool:
    """Whether nothing in the field's label makes it another question's: "Row 1" is not where "Row 2" saves (issue 753)."""
    return not info.get("label") or all(fieldmeaning.one_turn(w, info["label"]) for w in (entry.get("label"), settings.get("asked")) if w)


# A value the form shows and nobody types takes the control of the field it reads
SHOWN_AS = (("currency", ("NumberInput", "currency")), ("percent", ("NumberInput", "percent")), ("double", ("NumberInput", "standard")),
            ("number", ("NumberInput", "standard")), ("int", ("NumberInput", "standard")), ("date", ("DateInput", "standard")))


def _shown_as(entry: dict, info: dict) -> tuple | None:
    kind = str(info.get("type") or "").lower()
    if not entry.get("read_only") or entry.get("control") != "TextInput":
        return None
    return next((control for word, control in SHOWN_AS if kind.startswith(word) and kind != "datetime"), None)


def _follow_type(entry: dict, info: dict) -> None:
    control = _shown_as(entry, info)
    if control:
        entry.update(control=control[0], variant=control[1])


def _own_name(plan: dict, entry: dict, held: str, known: dict, used: set, obj: str, sid, why: str = "another question here saves on it") -> dict:
    """A question whose name the org has, on a field that is another question's, takes the next free name."""
    taken = {n.lower() for n in known} | {f for o, f in used if o == obj} | {
        str(f.get("field") or "").lower() for _, s in plan_sections(plan) for f in s["fields"] if f is not entry}
    n = 2
    while f"{held[:-3]}_{n}__c".lower() in taken:
        n += 1
    old, name = entry["field"], f"{held[:-3]}_{n}__c"
    entry["field"] = name
    controller.follow(plan, entry, old)
    return {"kind": "field", "auto": True, "source_id": sid, "field": name, "object": entry.get("object"), "why": why,
            "line": f"LIBRARY: {sid or 'the added line'} {entry.get('label')!r} needs a new field, {name}: the org's {old} is there, but {why}"}


_object = fieldmeaning.object_key  # one rule for whether two names are the same object


def _fits(entry: dict, info: dict) -> bool:
    """An existing field takes the question's answer: a type the control saves into, and every choice among its values."""
    kind = str(info.get("type") or "").lower()
    control = entry.get("control")
    if _shown_as(entry, info):
        return True
    if control not in FIELD_TYPES or not any(w in kind for w in FIELD_TYPES[control]):
        return False
    if control == "Picklist" and "multi" in kind:
        return False
    if control in CHOICE_CONTROLS:
        values = info.get("values")
        if not isinstance(values, list):
            return False
        return samechoice.takes(entry, values)  # the stored values, whatever words the choice shows
    return True


def existing_fields(plan: dict, placed: dict, fields_doc: dict, asked: dict | None = None) -> list:
    """A new field the plan proposes that the library's fields.json already has on that object (the same API name, else
    the same label of two words or more, one field only), and that fits the question, is used instead of a new one. A field
    the plan adds itself (a signature's printed name) has no source question and is found by its API name alone. This is the
    check the build makes, made before the canvas, so no canvas calls a field new that the build finds (issue 652).
    `new <Name>` on the question line is checked too, its name and its question: the org had 15 of the 18 fields a chat
    named that way (issue 656). A packaged field that lacks some of the question's choices gives way to the org's own field with the
    same label and every choice, so nobody is asked about a gap the library already answers (issue 717). A bare `new` is the person's own no to a match, so only a name the org has is used then.
    asked: {object: {field: [the words forms built here asked it in]}}: the same question in another form saves in the same field, whatever that field's label says (issue 770)."""
    words_of = {(_object(o), n): said for o, fs in (asked or {}).items() for n, said in fs.items()}
    objects = {_object(o): {n: i for n, i in (d.get("fields") or {}).items() if not fieldmeaning.plumbing(n)} for o, d in (fields_doc.get("objects") or {}).items()}
    used = {(_object(f.get("object")), str(f.get("field") or "").lower()) for _, s in plan_sections(plan) for f in s["fields"]
            if not f.get("new_field")}
    out, near = [], []
    for _, section in plan_sections(plan):
        for entry in section["fields"]:
            sid = entry.get("source_id")
            if chatcreates.lacking(entry) and sid in placed:
                line = _whole_list(plan, entry, objects.get(_object(entry.get("object"))) or {}, used, sid)
                out += [line] if line else []
                continue
            if not entry.get("new_field") or (sid and sid not in placed):
                continue
            settings = placed[sid][2] if sid else {}
            refused = settings.get("new") == ""  # a bare "new": the spec's own pick, whatever asks the same
            obj = _object(entry.get("object"))
            known = objects.get(obj) or {}
            name = next((n for n in known if n.lower() == str(entry.get("field") or "").lower()), None)
            why, offer = "the same API name", None
            held = name
            cut = {n for n, i in known.items() if nearfield.cut_unsure(plan, entry, settings, i, words_of.get((obj, n)))}
            if name in cut and not refused and (obj, name.lower()) not in used and _fits(entry, known[name]):  # a new one, and the one offer line (issue 779)
                _own_name(plan, entry, held, known, used, obj, sid)
                near.append((entry, obj, known, sid, held))
                continue
            other = bool(name) and not _one_turn(entry, settings, known[name])
            if name and (other or (obj, name.lower()) in used or not _fits(entry, known[name]) or samechoice.unsure(plan, entry, known[name].get("values") or [])):
                name = None
            if name is None and sid and not refused:
                hits = {n: said for n, info in known.items() if (said := _same_question(entry, settings, info, n) or _asked_before(entry, settings, words_of.get((obj, n)))) and _fits(entry, info) and not samechoice.unsure(plan, entry, info.get("values") or [])}
                name, why = next(iter(hits.items())) if len(hits) == 1 else (None, "")
                if name and (name in cut or not _same_question(entry, settings, known[name], name) and not _about(entry, settings, known[name])):
                    name, offer = None, name
            if name is None or (obj, name.lower()) in used:
                if held and (obj, held.lower()) in used:
                    out.append(_own_name(plan, entry, held, known, used, obj, sid))
                elif held and other:
                    out.append(_own_name(plan, entry, held, known, used, obj, sid, f"it is labelled {known[held]['label']!r}, which is another question"))
                elif not refused:
                    near.append((entry, obj, known, sid, offer))
                continue
            used.add((obj, name.lower()))
            _follow_type(entry, known[name])
            planned = str(entry.get("field") or "").replace("*__", "") if entry.get("new_field") else ""
            for key in ("new_field", "meaning_check"):
                entry.pop(key, None)
            where = "submission" if obj == _object(None) else "source-object"
            old = entry.get("field")
            entry.update(field=name, status="supported", placement=f"{where}: the org's existing field, from the component library")
            if old and old != name:  # every rule, payment line and link parameter follows the question to its field
                controller.follow(plan, entry, old)
            words = samechoice.settle(plan, entry, known[name].get("values")) if entry.get("control") in CHOICE_CONTROLS else []
            line = (f"LIBRARY: {sid or 'the added line'} {entry.get('label')!r} uses the org's existing field {entry.get('object') or 'Form_Submission__c'}."
                    f"{name} ({why}), no new field" + (f"; {samechoice.said(words)}" if words else ""))
            out.append({"kind": "field", "auto": True, "source_id": sid, "field": name, "object": entry.get("object"), "why": why, "line": line, **({"planned": planned} if planned else {})})
    for entry, obj, known, sid, offer in near:  # once every question has its field: one that holds another answer is never offered
        said = nearfield.asked_there(entry, offer, sid, _same_question(entry, placed[sid][2] if sid else {}, known[offer], offer) is not None) if offer and (obj, offer.lower()) not in used else nearfield.said(entry, {n: i for n, i in known.items() if (obj, n.lower()) not in used}, sid, _fits)
        used |= {(obj, m["field"].lower()) for m in said}
        out += said
    return out


def held_values(library, entry: dict) -> list:
    """What the field a question names offers: the library's own reading of the org, else the package's list."""
    objects = {_object(o): d.get("fields") or {} for o, d in (((library or {}).get("fields") or {}).get("objects") or {}).items()}
    known = objects.get(_object(entry.get("object"))) or {}
    info = next((i for n, i in known.items() if n.lower() == str(entry.get("field")).lower()), None)
    return (info or {}).get("values") or fieldfit.known(entry, entry.get("object")).get("values") or []


def _whole_list(plan: dict, entry: dict, known: dict, used: set, sid: str) -> dict | None:
    """The one field of the org that asks the same thing and offers every choice, in place of a field that lacks some."""
    obj, old = _object(entry.get("object")), str(entry["field"])
    def stored(info):
        return [str(v if isinstance(v, str) else v.get("value")) for v in info.get("values") or []]
    # Every choice is one the field has, by what it stores or by what it shows: a list of codes gets the codes behind the question's words (issue 753)
    hits = [n for n, info in known.items() if n.lower() != old.lower() and _plain(info.get("label")) == _plain(entry.get("label"))
            and _fits(entry, info) and not samechoice.unsure(plan, entry, info["values"])]
    if len(hits) != 1 or (obj, hits[0].lower()) in used:
        return None
    name, lacked = hits[0], entry.pop("add_values")
    used.add((obj, name.lower()))
    entry.update(field=name, status="supported", field_values=stored(known[name]),
                 placement=f"{'submission' if obj == _object(None) else 'source-object'}: the org's existing field, from the component library")
    controller.follow(plan, entry, old)
    samechoice.settle(plan, entry, known[name]["values"])
    gone = f"{entry.get('label')!r} offers {', '.join(map(str, lacked))}, not in the list its field"
    plan["decisions"] = [d for d in plan.get("decisions") or [] if not str(d.get("what")).startswith(gone)]
    return {"kind": "field", "auto": True, "source_id": sid, "field": name, "object": entry.get("object"), "why": "the same label and every choice",
            "line": f"LIBRARY: {sid} {entry.get('label')!r} uses the org's existing field {entry.get('object') or 'Form_Submission__c'}.{name} "
                    "(the same label and every choice), no choice to add"}


def missing_lookup(entry: dict, library) -> dict | None:
    """A lookup question whose field the org's read (the library's fields.json) does not list on its object: one line for
    the For you to decide board (issue 562), since the build cannot create a lookup field. None with no read of that object."""
    objects = {_object(o): d.get("fields") for o, d in (((library or {}).get("fields") or {}).get("objects") or {}).items()}
    known = objects.get(_object(entry.get("object")))
    name = str(entry.get("field") or "")
    if not isinstance(known, dict) or {_object(n) for n in known} & {_object(name)} or any(orgrows.in_part(d) for o, d in library["fields"]["objects"].items() if _object(o) == _object(entry.get("object"))):
        return None  # never read, read and there, or an object of which the library holds only what was built
    # In words: the board leaves out a line holding an API name (boards.WORKINGS)
    def plain(api):
        return re.sub(r"__c$", "", str(api).removeprefix("FlowToolKit__")).replace("_", " ")

    target = (entry.get("config") or {}).get("objectLabel") or "its object"
    return {"feature": f"the lookup field for “{entry.get('label')}”",
            "needed": f"this org has no {plain(name)} lookup field on {plain(entry.get('object') or 'Form_Submission__c')}; "
                      f"create it in Setup as a lookup to {target} "
                      "before the build, which cannot create one",
            "evidence": "the org read's fields (the library's fields.json)", "field": name}


def plan_sections(plan: dict):
    return [(page, section) for page in plan["pages"] for section in page["sections"]]


def matcher():
    """org-catalog's section match (ocmatch: the share of fields two sections hold), found beside this skill; None without it."""
    _SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
    _SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
    sys.path.insert(0, str(_SHARED_LIB))
    import siblings  # noqa: E402
    try:
        sys.path.insert(0, siblings.find(str(HERE.parent), "org-catalog", subdir="scripts", markers=["ocmatch.py"], env="ORG_CATALOG_SCRIPTS"))
    except siblings.NotFound:
        return None
    import ocmatch  # noqa: E402
    return ocmatch


named = reusedcomponent.named


def extras(row: dict, fit: dict, candidate: dict, asked: list) -> str:
    """What reusing a component changes on this form, in sentences for the partner; empty when it changes nothing: how much of it the
    section uses, the questions it words differently, the ones it requires or leaves optional where this form does not, and the ones it
    adds (issue 668: a reuse made three questions required that the original left optional, and nobody had said so). An added field is
    never a reason to refuse a component that holds every question. What the package allows (cUnite_FormBuilder, checked for issue 652):
    a section shows a reused component whole, with no setting on the section that hides one of its fields; one that is not required can
    be left blank; hiding it is a change to the component itself, for every form that uses it. `asked`: the section's own questions."""
    says, extra, one = [], [str(x) for x in fit["unused"]], len(fit["unused"]) == 1
    if fit["score"] < 1:
        says.append(f"It holds all {fit['asked']} of this section's questions with {fit['used']} of its {fit['fields']} fields (match {round(fit['score'] * 100)}%).")
    words = [(p["design"], p["component"]) for p in fit["pairs"] if [_plain(p["design"])] != [_plain(c) for c in p["component"]]]
    if words:
        says.append("It words " + "; ".join(f"{q} as {named(c)}" for q, c in words) + ".")
    known = bool(row.get("labels_read")) and "required_fields" in row
    if known:
        must = {f["label"] for f in candidate["fields"] if f"{f['object']}.{f['field']}" in row["required_fields"]}
        here = {str(f.get("label") or f.get("field")): bool(f.get("required")) for f in asked}
        harder = [c for p in fit["pairs"] if not here.get(str(p["design"])) for c in p["component"] if c in must]
        softer = [c for p in fit["pairs"] if here.get(str(p["design"])) for c in p["component"] if c not in must]
        if harder:
            says.append(f"It makes {named(harder)} required; built new, {'it' if len(harder) == 1 else 'they'} would be optional.")
        if softer:
            says.append(f"It leaves {named(softer)} optional; built new, {'it' if len(softer) == 1 else 'they'} would be required.")
    else:
        says.append("Your library does not say which of its questions are required.")
    if extra:
        adds = f"It also asks {named(extra)}"
        it, them = ("it", "is") if one else ("them", "are")
        forced = [n for n in extra if known and n in must]
        if not known:
            says.append(adds + ", which people can leave blank unless the component requires it.")
        elif forced:
            says.append(adds + f"; {named(forced)} {'is' if len(forced) == 1 else 'are'} required there, so everyone would have to answer "
                        f"{'it' if len(forced) == 1 else 'them'}.")
        else:
            says.append(adds + f", which {them} optional: people can leave {it} blank. Hiding {it} would change the component on every form that uses it.")
    return " ".join(says)


def candidate_of(row: dict, library: dict) -> dict:
    """A library row as the matcher reads a component: its fields with the component's own labels, when the library carries them."""
    return matcher().library_candidate(row, library.get("fields"))


def design_of(section: dict) -> list:
    return [{"object": f.get("object") or "Form_Submission__c", "field": None if f.get("new_field") else f.get("field"), "label": f.get("label")}
            for f in section["fields"]]


def show_reused(plan: dict, library: dict, ocmatch) -> list:
    """Each section the spec reuses a component for is drawn with what that component holds, and a question it does not ask is said
    (issue 674). One LIBRARY line per section where the two differ."""
    known, out = {c.get("name"): c for c in library_rows(library)}, []
    for _, section in plan_sections(plan):
        component = next((c for c in plan["components"] if c.get("key") == section.get("component")), {})
        row = known.get(component.get("name"))
        if component.get("decision") != "reuse" or not row or not row.get("field_names"):
            continue
        candidate, design = candidate_of(row, library), design_of(section)
        fit = ocmatch.meaning(design, candidate["fields"])
        says = extras(row, dict(fit, score=1), candidate, section["fields"]) if fit["held"] else ""
        lacks = f"It does not ask {named(fit['missing'])}." if fit["missing"] else ""
        kept = [f for f, d in zip(section["fields"], design) if ocmatch.answers([d])]
        reusedcomponent.take(plan, component, section, holds(row, fit, candidate, kept))
        if says or lacks:
            title = section.get("Header_Title__c") or "an untitled section"
            out.append({"kind": "reused", "auto": True, "section": title, "component": row["name"],
                        "line": f"LIBRARY: {title!r} reuses {reusedcomponent.called(row)}. " + " ".join(x for x in (says, lacks) if x) + " Say so with the draft."})
    return out


def packaged_no(row: dict, fit: dict, candidate: dict) -> str | None:
    """Why a packaged component that holds every question is only named, not offered: the package's own is nobody's choice for this
    org, so it is offered where it fits closely, or adds only questions people can leave blank."""
    forced = [f["label"] for f in candidate["fields"] if f["label"] in fit["unused"] and f"{f['object']}.{f['field']}" in row["required_fields"]]
    if forced:
        return f"it requires {named(forced)}, which this form does not ask"
    return None if fit["score"] >= PACKAGED_FLOOR else f"it adds {named(fit['unused'])}, which this form does not ask"


def holds(row: dict, fit: dict, candidate: dict, asked: list) -> dict:
    """What the component really holds for this section, so the plan and the canvas show it once it is reused (issue 674: the
    canvas showed a required Relationship and long labels, and the component on the form had neither): each question's own field,
    label and required flag there, and the questions it adds. `required` is left out when the library never read it."""
    known = bool(row.get("labels_read")) and "required_fields" in row

    # An address's row decides for all its parts (addressparts): required there is every part required on the form (issue 705)
    whole = {n.rsplit(".", 1)[0] for n in row["required_fields"] if re.search(r"\.(?:Id|\w*Address)$", n)} if known else set()

    def own(field):
        must = f"{field['object']}.{field['field']}" in row["required_fields"] or (
            field["object"] in whole and bool(addressparts.loose_part({"field": field["field"]}))) if known else None
        return {"object": field["object"], "field": field["field"], "label": field["label"], **({"required": must} if known else {})}
    used = {id(f) for held in fit["on"] for f in held}
    return {"questions": [{"source_id": q.get("source_id"), "field": q.get("field"), "to": [own(f) for f in held]} for q, held in zip(asked, fit["on"])],
            "adds": [own(f) for f in candidate["fields"] if id(f) not in used and f["field"] != "Id"]}


def library_sections(plan: dict, placed: dict, library: dict, ocmatch) -> list:
    """Each section whose questions a library component holds in meaning (ocmatch.meaning, every question held) gets it as a
    suggestion (library_match, with its score); the section stays new until the person says reuse in the build question. One at
    AUTO_REUSE comes first, a mapped one first among those; else the closest one that only asks more, named with its score and
    those fields: extra fields are the person's to weigh, never a reason for the plugin to leave it out (issue 668). Never a section
    the spec decided (reuse or new) or the person answered, and never a Table's row form for a section
    that does not repeat; a Repeater or Table section takes a single block as its row (issue 635). One component may be
    suggested for several sections: a Repeater's or Table's rows are their own child submissions. Never where its own fields
    are asked, or already filled by the same component, in another section of the main submission (two addresses on one set
    of Contact fields: one would write over the other). Every section that is not suggested one keeps its closest candidate
    this form can still use, its score and why not (library_closest); one it cannot use here is named only when no other is
    close (issue 652: a component suggested elsewhere hid the next best one)."""
    aims = {_object(o) for o in (plan.get("intake") or {}).get("objects") or []} | {_object(None)}
    rows = []
    for row in library_rows(library):
        if not row.get("field_names") or row.get("active") is False or _object(row.get("object")) not in aims:
            continue  # an older library row lists no fields; a component on an object the form does not write is not reused
        rows.append((row, candidate_of(row, library)))
    components = {c.get("key"): c for c in plan.get("components") or []}
    repeats = lambda section: (section.get("component_type") or section.get("Component_Type__c")) in ("Repeater", "Table")
    keys = {id(s): {ocmatch.field_key(f) for f in ocmatch.answers(design_of(s))} - {None} for _, s in plan_sections(plan) if not repeats(s)}
    out, taken, order = [], {}, [id(s) for _, s in plan_sections(plan)]
    for _, section in plan_sections(plan):  # a reuse decided already holds its fields, so it is offered nowhere else
        decided = components.get(section.get("component")) or {}
        if decided.get("decision") == "reuse" and decided.get("name") and not repeats(section):
            taken[decided["name"]] = str(section.get("Header_Title__c") or "another section")
    # A component that fits closely takes its section before one that only asks more is looked for elsewhere
    for section, floor in [(s, floor) for floor in (AUTO_REUSE, reusedcomponent.WORTH) for _, s in plan_sections(plan)]:
        first = next((f.get("source_id") for f in section["fields"] if f.get("source_id") in placed), None)
        component = components.get(section.get("component"))
        if first is None or component is None or component.get("decision") == "reuse" or component.get("library_match"):
            continue
        settings = placed[first][0]["settings"]
        if settings.get("reuse") or settings.get("new"):
            continue
        repeat = repeats(section)
        design = design_of(section)
        if not ocmatch.answers(design):
            continue
        title = str(section.get("Header_Title__c") or f"{placed[first][0]['title']} ({next(f.get('label') for f in section['fields'] if f.get('source_id') == first)})")
        elsewhere = set() if repeat else set().union(set(), *(k for i, k in keys.items() if i != id(section)))
        best, closest = None, None
        for row, candidate in rows:
            for view, fields in ocmatch.component_views(candidate, {}):
                fit = ocmatch.meaning(design, fields)
                if not subject.same(section, row.get("label") or row["name"], row.get("object"), fields, fit["score"]):
                    continue  # the same questions about someone or something else: never offered, never named as close (issue 729)
                if not fit["held"] or row.get("packaged") and fit["missing"]:
                    continue  # a packaged one that lacks a question is no news: only the org's own near miss is named
                no, usable = None, False
                if row.get("repeats") and not repeat:
                    no = "it is a Table's row form and this section does not repeat"
                elif not repeat and row["name"] in taken:
                    no = f"it is suggested for {taken[row['name']]}, and a second one there would write over its answers"
                elif {ocmatch.field_key(f) for f in candidate["fields"]} & elsewhere:
                    no = "another section of this form asks its fields"
                elif fit["missing"]:
                    usable, no = True, f"it does not ask {named(fit['missing'])}"
                elif fit["score"] < floor:
                    continue  # looked at again once every close fit is placed
                elif row.get("packaged") and (never := packaged_no(row, fit, candidate)):
                    usable, no = True, never
                rank = (fit["score"] >= AUTO_REUSE, bool(row.get("mapped")), fit["score"], -len(fit["unused"]))
                if no is None and (best is None or rank > best[0]):
                    best = (rank, row, view, fit, candidate)
                near = (usable, fit["score"], fit["held"])
                if no is not None and (closest is None or near > closest[0]):
                    closest = (near, fit, row, no)
        if best is None:
            if closest and floor != AUTO_REUSE:
                _, fit, row, no = closest
                component["library_closest"] = {"name": row["name"], "label": row.get("label") or row["name"], **({"packaged": True} if row.get("packaged") else {}), "score": fit["score"],
                                                "overlap": f"{fit['held']} of {fit['asked']} questions, {fit['used']} of its {fit['fields']} fields",
                                                "why_not": no}
            continue
        _, row, view, fit, candidate = best
        if not repeat:
            taken[row["name"]] = title
        asked = fit["asked"]
        why = f"it holds all {asked} of this section's questions" + (" through its Form Template Mapping" if view == "mapped" else "")
        moved = [p for p in fit["pairs"] if [str(p["design"]).casefold()] != [str(c).casefold() for c in p["component"]]]
        if moved:
            why += " (" + ", ".join(f"{p['design']} as {' and '.join(map(str, p['component']))}" for p in moved) + ")"
        if fit["unused"]:
            why += f", and adds {', '.join(map(str, fit['unused']))} that the source does not ask"
        mapped = bool(row.get("mapped"))
        label, whose = reusedcomponent.label(row), reusedcomponent.called(row, asked=True)
        # A suggestion, never a silent swap (issue 545): the section stays new, the canvas names the component, and
        # build-template's one build question names it: a strong one is reused on a plain yes, any other built new (issue 693)
        component["library_match"] = {
            "name": row["name"], "label": label, "object": row.get("object") or "Form_Submission__c", "shape": row.get("kind") or "record",
            "why": why, "mapped": mapped, **({"submission_map": row["submission_map"], "lookup_field": row.get("lookup_field") or "ALL"} if mapped else {}),
            "overlap": f"{asked} of {fit['fields']}", "score": fit["score"], "section": title, "question": " ".join(x for x in (f"Reuse {whose} for {title}?", "It comes with Flow Tool Kit." if row.get("packaged") else "", extras(row, fit, candidate, section["fields"])) if x), "answer": "",
            **({"packaged": True} if row.get("packaged") else {}),
            "holds": holds(row, fit, candidate, [f for f, d in zip(section["fields"], design) if ocmatch.answers([d])]) if view == "own" else {}}
        line = (f"LIBRARY: section {title!r} could reuse {row['name']} ({label}), score {fit['score']} ({reusedcomponent.percent(fit)}): {why}; "
                + ("mapped to Form Submission" if mapped else "not mapped") + ". Drawn as a suggestion and asked by name in the build "
                + ("question, which reuses it unless they say to build it new: recommend it, with its score. " if reusedcomponent.by_default(component["library_match"])
                   else "question; built new without a yes: name it, with its score. ")
                + f"It stays as drawn until they answer; only their no takes it out (\"section: {placed[first][0]['title']} | new\")")
        out.append({"at": order.index(id(section)), "kind": "section", "auto": True, "asked": True, "section": title, "component": row["name"], "mapped": mapped, "why": why,
                    "score": fit["score"], "line": line})
    out.sort(key=lambda m: m.pop("at"))  # in the form's order, whichever was placed first
    return out


def record_reuse(plan: dict, title: str) -> None:
    """Every component the library was checked against says so, in place of the starter's "no catalog" (issue 620: chat said
    it used the saved library while every component still said no catalog, and build-template could not tell)."""
    for c in plan.get("components") or []:
        if c.get("reason") != starter_plan.NO_CATALOG:
            continue
        match, near = c.get("library_match") or {}, c.get("library_closest") or {}
        if match.get("name"):
            c["reason"] = f"library: {match['name']} suggested, asked by name in the build question"
            continue
        c["reason"] = f"library: checked against {title or 'the component library'}, no component holds this section"
        if near.get("name"):  # what it looked at and why it said no (issue 635)
            c["reason"] += (f"; closest: {near['label']} ({near['name']}), {near['overlap']}, score {near['score']}, "
                            f"not used because {near['why_not']}")


def stale_library(plan: dict, library: dict, ocmatch) -> list:
    """A library saved before its components carried their own field labels (issue 635), or whose generic questions still say
    only the org's field name (issue 652: "Text Question 7", saved without the metadata components' own settings), matches on
    the org's words alone, so a section can miss a component that asks the same thing. Never silent: one LIBRARY line names
    how many components lack them and asks for a refresh before the build question, and the plan records it. A component
    whose settings were read (`labels_read`) and give the question no words of its own is not stale. Which packaged fields say
    nothing of what they ask is the matcher's own rule (ocmatch.GENERIC_SLOT)."""
    rows = [r for r in (library.get("index") or {}).get("components") or [] if r.get("field_names") and r.get("active") is not False]
    fields_doc = (library.get("fields") or {}).get("objects") or {}

    def unnamed(row):
        own = row.get("field_labels") or {}
        for text in row["field_names"]:
            obj, _, name = str(text).rpartition(".")
            if ocmatch.GENERIC_SLOT.match(name.removeprefix("FlowToolKit__")):
                org = (((fields_doc.get(obj) or {}).get("fields") or {}).get(name) or {}).get("label")
                if _plain(own.get(text)) in ("", _plain(org), _plain(re.sub(r"__c$", "", name.removeprefix("FlowToolKit__")).replace("_", " "))):
                    return True
        return False
    old = sorted(str(r.get("name")) for r in rows if not r.get("field_labels")
                 or r.get("kind") == "metadata" and not r.get("labels_read") and unnamed(r))
    if not old:
        return []
    title = (library.get("index") or {}).get("title") or "the component library"
    plan.setdefault("intake", {})["library_stale"] = {"components": old, "why": "saved without the components' own field labels"}
    line = (f"LIBRARY: {title} is out of date: {len(old)} of its {len(rows)} components carry no field labels ({', '.join(old[:8])}"
            f"{', ...' if len(old) > 8 else ''}), so they were matched on the org's field names alone and a section may miss one that "
            "asks the same thing. Say so once, and offer to refresh the library (ftk-design-system org-components, \"Refresh my "
            "component library\"), which matches this plan again by itself; never call a section unmatched on this library without saying it")
    return [{"kind": "stale", "auto": True, "asked": False, "components": old, "line": line}]


def match_library(plan: dict, placed: dict, library: dict, ocmatch=None) -> bool:
    """Before drawing, with no line from chat: the library's existing fields for new ones, then its components for whole
    sections, as suggestions. Every match is one LIBRARY line and one entry of plan.library_matches; nothing is reused silently.
    True when the components were compared (org-catalog's matcher was found); False leaves every section unchecked."""
    matches = existing_fields(plan, placed, library.get("fields") or {}, library.get("asked"))
    ocmatch = matcher() if ocmatch is None else ocmatch
    if ocmatch:
        matches += show_reused(plan, library, ocmatch) + library_sections(plan, placed, library, ocmatch)
        matches += stale_library(plan, library, ocmatch)
    if matches:
        plan["library_matches"] = matches
    return bool(ocmatch)


def finish(plan: dict, spec: Spec, placed: dict, dropped: dict, repeat_of: dict, owner: dict, by_id: dict, head: dict,
           library, shell: bool, put_back: set = frozenset(), said: list | None = None, ir: dict | None = None) -> tuple[dict | None, list]:
    """The spec's choices the source cannot make, on the derived plan: controls, fields, show rules, Table, reuse, the
    objects, the buttons and the contact. A rule the source gives only in words is refused unless the spec says it."""
    errors: list = []
    brief = str((plan.get("source") or {}).get("platform") or "").lower() == "brief"
    entries = {f.get("source_id"): (s, f) for page in plan["pages"] for s in page["sections"] for f in s["fields"] if f.get("source_id")}
    for i, drop in dropped.items():
        plan["dropped"].append({"source_id": i, **drop})
    for i, (section, q, settings) in placed.items():
        _, entry = entries.get(i, (None, None))
        if entry is None:
            continue
        settings["asked"] = str((by_id.get(i) or {}).get("label") or "")  # the source's own words, whatever label the spec writes
        settings["other_party"] = (by_id.get(i) or {}).get("other_party")
        if settings.get("options"):
            entry["options"] = settings["options"]
        if settings.get("control"):
            control, variant = settings["control"]
            if control in CHOICE_CONTROLS and not entry.get("options"):
                options = starter_plan.plan_options(by_id.get(i) or {})
                if not options:
                    typed = next((o for o in q["opts"] if CONTROL_WORDS.get(o.lower()) == (control, variant) or o == f"{control}/{variant}"), None)
                    errors.append(refuse(f"line {q['line']}: {i} as {control} needs its choices: add \"| options A; B; C\"; the source gives none, so without them it is typed freely",
                                         [word(q["line"], typed, "text")]))
                    continue
                entry["options"] = options
            entry.update(control=control, variant=variant, widths=list(starter_plan.WIDTHS.get(control, [12, 12, 12])))
            if control not in CHOICE_CONTROLS:
                entry.pop("options", None)
            if (control, variant) == ("Checkbox", "attestation") and not entry.get("attestation_text"):
                entry["attestation_text"] = starter_plan.linked(str(entry["label"]), (by_id.get(i) or {}).get("links"))
            line = pastlimit.mark(plan, entry, settings.get("asked_for"), ir)
            if line:
                (said if said is not None else []).append(f"line {q['line']}: {line}")
        if settings.get("statement"):
            entry.update(control="Checkbox", variant="attestation", attestation_text=settings["statement"], widths=list(starter_plan.WIDTHS.get("Checkbox", [12, 12, 12])))
            entry.pop("options", None)
        if settings.get("field"):
            for key in ("new_field", "meaning_check"):
                entry.pop(key, None)
            obj, _, own = settings["field"].partition(".")
            packaged = next((n for n, target in planrules.OWN_FIELDS.get(obj, {}).items() if target == own), None)
            asks = entries[i][0]
            if packaged and (asks.get("common_section") in ("second_person", "emergency_contact", "references") or patterns.takes_part(asks, perhaps=True) or planrules.other_person(asks, [entry], {})):
                errors.append(refuse(f"line {q['line']}: {i}: {settings['field']} is the field of the person who fills in the form, and {asks.get('Header_Title__c') or 'this section'!r} "
                              "asks about someone else: leave the field out, and the run gives it that person's own", [word(q["line"], f"field {settings['field']}")]))
                continue
            if packaged:  # "Contact.FirstName": the form reaches it through the packaged field it stands for, never by that name here (issue 741)
                (said if said is not None else []).append(f"line {q['line']}: {_said_name(by_id.get(i) or entry)}: {settings['field']} is reached through its packaged field, {packaged}")
                settings["field"] = fieldnames.N + packaged
            name, wrong, sure = fieldnames.settled(settings["field"], (library or {}).get("fields"), entry.get("object"))
            if wrong and not settings.get("lookup"):  # a lookup the org lacks is a line on the decide board (missing_lookup)
                meant = near(settings["field"], [*(fieldnames.known((library or {}).get("fields"), entry.get("object")) or {}).values(), *fieldnames.package().values()], 0.85)
                errors.append(refuse(f"line {q['line']}: {i}: {wrong}: name one it has, or write \"| new\"", [word(q["line"], next(
                    o for o in q["opts"] if o.lower().startswith("field ")), f"field {meant}" if meant else "new")]))
            old = str(entry.get("field") or "")
            entry.update(field=name, placement=fieldnames.OWN if sure and not name.startswith(fieldnames.N) else starter_plan.commonshape.PICKED, status="supported")
            controller.follow(plan, entry, old)
            if entry.get("control") in CHOICE_CONTROLS and (same := samechoice.settle(plan, entry, held_values(library, entry))):
                (said if said is not None else []).append(f"line {q['line']}: {_said_name(by_id.get(i) or entry)}: {name} holds these choices in its own words: {samechoice.said(same)}")
        elif "new" in settings:
            old = str(entry.get("field") or "")
            entry.update(field=settings["new"] or starter_plan.api_name(entry["label"], set()), new_field=True, status="verify",
                         placement="submission: a new field, the spec's pick")
            controller.follow(plan, entry, old)
        if settings.get("lookup"):
            entry.setdefault("config", {}).update(referenceTo=settings["lookup"], objectLabel=settings["lookup"].removesuffix("__c").replace("_", " "))
            if entry.get("new_field") or not settings.get("field"):
                typed = next(o for o in q["opts"] if o.lower().split()[0] in LOOKUPS and o.split()[1:] == [settings["lookup"]])
                errors.append(refuse(f"line {q['line']}: {i} as a lookup saves into a lookup field to {settings['lookup']} the org already has: "
                                     "add \"| field <ApiName>\" (a new field cannot be a lookup); with none there, it is typed", [word(q["line"], typed, "text"), *(
                                         word(q["line"], o) for o in q["opts"] if o.lower().startswith("filter "))]))
            elif missing_lookup(entry, library):
                plan.setdefault("gaps", []).append(missing_lookup(entry, library))
        if settings.get("filter"):
            if entry.get("variant") != "recordpicker":
                typed = next(o for o in q["opts"] if o.lower().startswith("filter "))
                errors.append(refuse(f"line {q['line']}: {i}: a filter is a Record Picker's: write \"| picker <Object>\" with it", *([[word(
                    q["line"], f"lookup {settings['lookup']}", f"picker {settings['lookup']}")]] if settings.get("lookup") else []), [word(q["line"], typed)]))
            else:  # the standard record picker's shape, which build-template writes as the field's recordPickerConfig__c
                criteria = [{"fieldPath": name, "operator": "eq", "value": value} for name, value in settings["filter"]]
                entry.setdefault("config", {})["recordPickerConfig__c"] = json.dumps({"filter": {"criteria": criteria}}, separators=(",", ":"))
        if brief and settings.get("required") is not None and settings["required"] != bool((by_id.get(i) or {}).get("required")) and not str(entry.get("required_change") or "").strip():
            # A description gives no flag: the read's own came from the common section, so the spec's is the design's choice, and no original is contradicted (issue 769)
            entry["required_change"] = "the description does not say, so this is the design's own choice"
            (said if said is not None else []).append(f"line {q['line']}: {_said_name(by_id.get(i) or entry)} is {'required' if settings['required'] else 'optional'}, which the description does not say: name it with your assumptions")
        in_words_only = entry.get("condition") and "conditions" not in entry["condition"]
        when = settings.get("when") or ("always" if section["settings"].get("always") and in_words_only else None)  # a rule the run can carry stays
        if i in put_back and not when and entry.get("condition") and "conditions" not in entry["condition"]:
            # Put back by the run, its rule only in the source's words: asked of everyone until the person says, never as if the spec chose it
            unsettled(plan, "question", i, entry.get("label"), entry.pop("condition").get("show_when"))
        elif when == "always":
            old = entry.pop("condition", None)
            if old and not shell:  # kept and asked of everyone, never dropped (issue 622): the old rule is a decision
                plan.setdefault("decisions", []).append(
                    {"what": f"{entry.get('label')!r} ({i}) is asked of everyone; the source showed it only when "
                             f"{old.get('show_when') or 'its rule held'}",
                     "why": "The spec wrote \"always\": a question the person sees is never dropped, even when its rule cannot be "
                            "carried (such as one on a value the old prefill set)"})
        elif when:
            rule = condition(when, entries, q["line"], errors)
            if rule:
                entry["condition"] = rule
        elif not shell and entry.get("condition") and "conditions" not in entry["condition"]:
            errors.append(refuse(f"line {q['line']}: {i}'s show rule is in the source's words only ({entry['condition'].get('show_when')!r}): "
                                 "write \"show when <question> = <value>\", or \"always\"", [word(q["line"], None, in_words(entry["condition"].get("show_when"), i, by_id.values()) or "always")]))
    for section in spec.sections():
        # A spec section that lists exactly one source Likert matrix's rows (form-migrate's likert_id) keeps it as one
        marks = [(by_id.get(i) or {}).get("likert_id") for i, (s, _, _) in placed.items() if s is section]
        if len(marks) > 1 and len(set(marks)) == 1 and marks[0] and "placeholder" not in section["settings"]:
            section["settings"].setdefault("likert", "Picklist")
    for section in spec.sections():
        settings = section["settings"]
        first = next((i for i, (s, _, _) in placed.items() if s is section), None)
        built = entries.get(first, (None, None))[0]
        if built is None:
            continue
        if section.get("goes_on"):
            built["goes_on"] = True
        if settings.get("when"):
            rule = condition(settings["when"], entries, section["line"], errors)
            if rule:
                built["condition"] = rule
        elif settings.get("always"):
            built.pop("condition", None)
        if built.get("common_section") == "references" and settings.get("repeat") in ("table", "once"):
            # The common section's control is final in both looks (Q52): a Table drew "0 of 0" in its place (issue 477). The spec asked for
            # another in words, so it is told, never overruled in silence (issue 741)
            typed = next((o for o in section["opts"] if o.lower().split()[:1] == [settings["repeat"]]), None)
            errors.append(refuse(f"line {section['line']}: {section['title'] or 'References'!r} is the References common section, one Repeater, a row "
                          f"per reference ({built.get('Min__c')} to {built.get('Max__c')} rows): write the line with no \"| {settings['repeat']}\"", [word(section["line"], typed)]))
            settings.pop("repeat")
        if settings.get("likert"):
            # A Likert matrix: the rows are the section's questions, the scale is the first row's options (plan-pages-fields.md, inner_type)
            built["inner_type"] = "likertSection"
            if settings["likert"] == "Number":
                built["Likert_Mode__c"] = "Number"
            rows = built["fields"]
            scale = next((r.get("options") for r in rows if r.get("options")), None)
            if not scale and settings["likert"] != "Number":
                typed = next((o for o in section["opts"] if o.lower().split()[:1] in (["likert"], ["matrix"])), None)
                errors.append(refuse(f"line {section['line']}: likert section {section['title']!r}: its rows share one scale and the source gives "
                                     "none: add \"| options A; B; C\" to the first row; without it each row is a question of its own", [word(section["line"], typed)]))
            for row in rows:
                if settings["likert"] != "Number":
                    row.update(control="Picklist", variant="radio", options=row.get("options") or scale)
        if settings.get("placeholder"):
            kind, name = settings["placeholder"]
            ctype, key, decision, builder = PLACEHOLDERS[kind]
            built.update({"Component_Type__c": ctype, **({key: name} if name else {})})
            component = next((c for c in plan["components"] if c.get("key") == built.get("component")), None)
            if component is not None:
                for stored in ("shape", "shape_asked"):  # how a component's questions are stored: a Flow or LWC stores none
                    component.pop(stored, None)
                component.update(decision=decision, build=builder, reason=f"the spec's {'Flow Section' if kind == 'flow' else 'custom LWC'} "
                                 f"{name + ', ' if name else ''}built by {builder} after the template",
                                 **{at: settings[said] for said, at in (("does", "what_it_does"), ("looks", "looks_like"), ("updates", "updates")) if settings.get(said)})
        if settings.get("repeat") == "table":
            built["component_type"] = "Table"
        if settings.get("repeat") in ("repeater", "table"):
            for key, plan_key in (("min", "Min__c"), ("max", "Max__c")):
                if key in settings:
                    built[plan_key] = settings[key]
                    if built.get("common_rows"):
                        built["common_rows"][plan_key] = settings[key]  # the person's own numbers for the rows
            if (repeat_of.get(id(section)) or {}).get("source_table"):
                built["source_table"] = True
        if settings.get("reuse"):
            known = {c.get("name"): c for c in library_rows(library)}[settings["reuse"]]
            component = next(c for c in plan["components"] if c["key"] == built["component"])
            reuse(component, known, "the spec's pick from the org's component library",
                  f"Reuse {known.get('label') or known['name']} as is, extend it, or build new?")
    for p, page in enumerate(spec.pages):
        if page["button"] and p < len(plan["pages"]):
            plan["pages"][p]["Button_Label__c"] = page["button"]
        if page.get("when") and p < len(plan["pages"]):
            rule = condition(page["when"], entries, page["line"], errors)  # a page rule: shown only while it holds
            if rule:
                plan["pages"][p]["condition"] = rule
    if not any(isinstance(e.get("condition"), dict) and "conditions" not in e["condition"] for _, e in entries.values()):
        plan["questions"] = [q for q in plan["questions"] if not q.get("ask", "").startswith("Show/hide rules kept in the source's words")]
    for i, (_, entry) in entries.items():  # a rule names its question's field as the spec left it
        for rule in controller.reading(plan["pages"], i, [], frozenset()):
            rule["field"] = entry.get("field")
    if DESIGN_ONLY.match(spec.head.get("build") or ""):  # they want the design alone, so no reply says how to have it built (issue 770)
        plan["intake"]["design_only"] = True
    if spec.head.get("site"):  # where the form goes, which only Claude Code puts it on (tocreate.handed)
        plan["intake"]["site"] = spec.head["site"].strip()
    if spec.head.get("who"):  # who fills it in, in the person's words; a description says it itself (starter_plan)
        plan["intake"]["audience"] = said_by = buildlist.audience_in(spec.head["who"]) or spec.head["who"].strip()
        if not buildlist.who({"intake": {"audience": said_by}}):
            errors.append(refuse(f"who: {said_by!r} does not say whether they are signed in: write \"signed-in people\", \"members\", \"staff\" or \"the public\" when the person said it, else take the line out",
                                 [corrected.head("who", None)]))
    if spec.payment:
        plan["payment"] = {"required": False, "later": True} if spec.payment == "later" else {"required": True}
        if spec.payment not in ("always", "later"):
            rule = condition(spec.payment, entries, "payment", errors)
            if rule:
                plan["payment"]["condition"] = dict(rule, label=rule["label"][:40])
    for what, which, label, rule in spec.open_rules:
        if what == "question":
            built, key = entries.get(which, (None, None))[1], which
        elif what == "section":
            first = next((i for i, (s, _, _) in placed.items() if s is which), None)
            built = entries.get(first, (None, None))[0]
            key = (built or {}).get("component")
        else:
            key = next((n for n, page in enumerate(spec.pages) if page is which), None)
            built = plan["pages"][key] if key is not None and len(plan["pages"]) == len(spec.pages) else None
        if built is not None and "conditions" not in (built.get("condition") or {}) and not any(r["what"] == what and r["which"] == key for r in plan.get("unsettled_rules") or []):
            built.pop("condition", None)
            unsettled(plan, what, key, label, rule)
    shown_for_now(plan, said if said is not None else [])
    for param, ref in spec.prefill:
        hit = entries.get(ref) or next((v for v in entries.values() if _plain(v[1].get("label")) == _plain(ref)), None)
        field = (hit or (None, {}))[1]
        if str(field.get("object") or "Form_Submission__c").removeprefix("FlowToolKit__") != "Form_Submission__c" or not field.get("field"):
            errors.append(refuse(f"prefill: {param} {ref!r}: a link fills a Form Submission field, and this question saves on "
                                 f"{field.get('object') or 'no field'}: give it \"| field <Form Submission field>\" or leave it out",
                                 [corrected.head("prefill", "; ".join(f"{p} {x}" for p, x in spec.prefill if x != ref) or None)]))
            continue
        plan.setdefault("url_parameters", []).append({"param": param, "field": field["field"], "source_id": field.get("source_id")})
    template = plan["template"]
    template.update(window(head, errors))  # the availability window, only in the person's words (issue 544)
    if head.get("submit"):
        template["Submit_Button_Label__c"] = head["submit"]
    if head.get("contact"):
        # The spec's contact wins over the one the source prints (starter_plan.source_contact)
        starter_plan.fill_contact(plan, head["contact"], plan["intake"].get("contact") or starter_plan.CONTACT_PLACEHOLDER)
        plan["intake"]["contact"] = head["contact"]
    if head.get("objects"):
        objects = [o.strip() for o in re.split(r"[,;]", head["objects"]) if o.strip()]
        objects = ["Form_Submission", *(o for o in objects if re.sub(r"(__c)$", "", o, flags=re.I).lower() != "form_submission")]
        plan["intake"]["objects"] = objects
        plan["questions"] = [q for q in plan["questions"] if not q.get("ask", "").startswith("Which Salesforce records")]
        plan["decisions"] = [d for d in plan["decisions"] if "(intake.objects)" not in d.get("what", "")]
        plan["decisions"].append({"what": f"The form creates or updates {', '.join(objects)} (intake.objects)", "why": "The spec's objects line"})
    plan["decisions"][0] = {"what": "Plan expanded from the compact spec: its pages, sections, titles and choices; the rest derived from the source",
                            "why": "Chat writes only what needs judgement; spec_plan.py derives widths, blocks, emails and defaults"}
    ladder.settle_people(plan, {i for i, (_, _, s) in placed.items() if "new" in s}, {i for i, (_, _, s) in placed.items() if s.keys() & {"control", "options"}})  # the parent's own fields before their object: at the draw they came too late (issue 741)
    place_on_objects(plan)
    if library is not None and library.get("principles") is not None:
        # The org's design principles, followed from the first draw (the shell's headers too) by consistency.py
        plan["principles"] = orgprinciples.for_plan(library["principles"], ((library.get("index") or {}).get("title")))
    if library is not None:
        # The reuse check ran, matches or none: build-template's chat dry run stops a build whose design never met the
        # org's own components (issue 613: every section built with "no catalog" while the org had 21)
        index = library.get("index") or {}
        title = index.get("title") or str(head.get("library") or "")
        objects = (library.get("fields") or {}).get("objects")
        # fields: whether its field dictionary came too, so new field counts are called checked only then (planrules)
        plan["intake"]["library"] = {"title": title, "components": len(index.get("components") or []),
                                     "fields": bool(objects) and isinstance(objects, dict), "folder": library.get("folder") or "",
                                     **savedlibrary.stamp(library)}
    if library is not None and not shell:
        # Recorded as checked only when the components were compared: without org-catalog's matcher every section keeps
        # "no catalog", so build-template's reuse stop still applies (issue 626)
        compared = match_library(plan, placed, library)
        plan["intake"]["library"]["components_checked"] = compared
        if compared:
            record_reuse(plan, plan["intake"]["library"]["title"])
    if not shell:
        payamount.settle(plan)  # after the library: on the fields the questions really save to
    plan["spec"] = {"file": SPEC_FILE, "shell": shell, **said_new(plan, placed)}
    if errors:
        return None, errors
    return plan, []


def unsettled(plan: dict, what: str, which, label, words) -> None:
    """A question, section or page shown to everyone only because its rule could not be written: nobody chose that, so it is recorded
    apart from the spec's own "always", said by the run and said in the reply (closing.open_rules)."""
    plan.setdefault("unsettled_rules", []).append({"what": what, "which": which, "label": str(label or "").strip(), "source_rule": str(words or "its rule held").strip()})


def shown_for_now(plan: dict, said: list) -> None:
    """One line, and one decision, for each rule nobody could write, with every question it was on."""
    rules: dict = {}
    for r in plan.get("unsettled_rules") or []:
        rules.setdefault(r["source_rule"], []).append(f"{r['label']!r}" + (f" ({r['which']})" if r["what"] == "question" else ""))
    for words, names in rules.items():
        line = f"{', '.join(names)} {'is' if len(names) == 1 else 'are'} shown to everyone for now: the source shows {'it' if len(names) == 1 else 'them'} only when {words}"
        said.append(f"{line}, and no rule could be written from that. A part nobody types in shows once it is filled in instead. The reply or its board says which")
        plan.setdefault("decisions", []).append({"what": line, "why": "Its rule could not be written, and nobody chose this: the reply says it and the person decides"})


def said_new(plan: dict, placed: dict) -> dict:
    """What the spec wants new, kept in the plan so a later match (rematch) leaves it alone: the sections (by component) and the
    questions with a bare `new`, and the source's words for a question the spec words another way."""
    sections = [s["component"] for _, s in plan_sections(plan) if s.get("component") and any(
        placed[f["source_id"]][0]["settings"].get("new") for f in s["fields"][:1] if f.get("source_id") in placed)]
    labels = {f.get("source_id"): f.get("label") for _, s in plan_sections(plan) for f in s["fields"] if f.get("new_field")}
    found = {"new_sections": sections, "new_fields": [i for i, (_, _, settings) in placed.items() if settings.get("new") == "" and i in labels],
             "asked": {i: settings["asked"] for i, (_, _, settings) in placed.items()
                       if settings.get("asked") and i in labels and _plain(settings["asked"]) != _plain(labels[i])}}
    return {k: v for k, v in found.items() if v}


def rematch(plan: dict, library: dict) -> list | None:
    """The plan as it is now, its edits and answers kept, matched against the library as it is now (issue 668): a refresh after the
    canvas had its match run in a throwaway copy, and the build asked what the old library knew. Every section nobody has answered is
    matched again and a proposed new field the org has since is that field. The LIBRARY lines; None without org-catalog's matcher."""
    said, intake = plan.get("spec") or {}, plan.setdefault("intake", {})
    components = {c.get("key"): c for c in plan.get("components") or []}
    for c in components.values():
        c.pop("library_closest", None)
        if c.get("library_match") and not c["library_match"].get("answer"):
            c.pop("library_match")
        if str(c.get("reason") or "").startswith("library:") and not c.get("library_match"):
            c["reason"] = starter_plan.NO_CATALOG
    placed, others = {}, otherparty.of_plan(plan)
    for _, section in plan_sections(plan):
        new = section.get("component") in (said.get("new_sections") or [])
        line = {"title": str(section.get("Header_Title__c") or section.get("Title__c") or ""), "settings": {"new": True} if new else {}}
        for f in section.get("fields") or []:
            sid = f.get("source_id")
            if sid:
                placed[sid] = (line, {}, {"asked": (said.get("asked") or {}).get(sid) or "", "other_party": others.get(id(f)), **({"new": ""} if sid in (said.get("new_fields") or []) else {})})
    kept = [m for m in plan.pop("library_matches", None) or [] if m.get("kind") == "field"]
    intake.pop("library_stale", None)
    if not match_library(plan, placed, library):
        return None
    found = plan.pop("library_matches", None) or []
    if kept or found:
        plan["library_matches"] = kept + found
    index, objects = library["index"], library["fields"].get("objects")
    intake["library"] = {"title": index.get("title") or "", "components": len(index.get("components") or []), "fields": bool(objects) and isinstance(objects, dict),
                         "folder": library.get("folder") or "", **savedlibrary.stamp(library), "components_checked": True}
    record_reuse(plan, intake["library"]["title"])
    return [m["line"] for m in found]


def picked(value: str, options: list) -> tuple[list, list]:
    """(the choices a rule's value names, those that name none or could be more than one): each written exactly as the question
    offers it first, else in other words by the rewrites samechoice names and no other ("A" and "a" are two, never folded)."""
    exact, parts = set(options), _either(value)
    if value in exact:
        return [value], []
    if all(v in exact for v in parts):
        return list(dict.fromkeys(parts)), []
    if len(whole := samechoice.meant(value, options)) == 1:
        return whole, []
    found = {v: samechoice.meant(v, options) for v in parts}
    return list(dict.fromkeys(hit[0] for hit in found.values() if len(hit) == 1)), [v for v, hit in found.items() if len(hit) != 1]


def _either(value: str) -> list:
    """"A or B" as its choices."""
    return [v.strip() for v in re.split(r"\s+or\s+", value)]


def _said_name(field: dict) -> str:
    return f"{str(field.get('label') or '').strip()!r} ({field.get('id')})"


def not_picked(line, ref: str, value: str, missing: list, options: list) -> str:
    several = [v for v in missing if len(samechoice.meant(v, options)) > 1]
    why = "could be more than one of its choices" if several else "is not one of its choices"
    return f"line {line}: show when {ref} = {value!r}: {', '.join(map(repr, several or missing))} {why} ({'; '.join(options)}): write it exactly as it is offered"


CLOSEST = 12  # how many choices a refusal prints as lines; the message names them all


def meant_choices(value: str, missing: list, options: list) -> list:
    """Ways to write a rule's value with choices the question offers, to choose from: those the first unknown value could be, else its closest. Each is a guess
    about what an answer means, so none is ever applied (issue 741), and never every pair of them: the message names the rest."""
    part = missing[0]
    found = samechoice.meant(part, options) or sorted(options, key=lambda o: -difflib.SequenceMatcher(None, _plain(o), _plain(part)).ratio())[:CLOSEST]
    return [o if part == value else " or ".join(o if v == part else v for v in _either(value)) for o in found]


def _rule_as(line, when: tuple, value: str | None) -> list:
    if line == "payment":
        return [corrected.head("payment", f"when {when[0]} {when[1]} {value}" if value else "always")]
    return [word(line, f"show when {when[0]} {when[1]} {when[2]}", f"show when {when[0]} {when[1]} {value}" if value else None)]


def card_rule(ir: dict, cards: list, nodes: dict) -> str | None:
    """The source's own rule on when a card is paid, as a payment line, when it reads one choice."""
    owners = starter_plan.option_owners(ir)
    around = {i for f in cards for i in (f.get("id"), *ancestors(f.get("section_id") or f.get("section_path"), nodes))}
    for c in ir.get("conditions") or []:
        ref, choice = owners.get((c.get("tree") or {}).get("ref"), (None, ""))
        if c.get("element_id") in around and c.get("action") != "require" and ref and choice:
            return f"when {ref} = {choice}"
    return None


def in_words(said, asked_here, fields) -> str | None:
    """A rule the source gives in words as a spec writes one, when they are one question's label and one of its choices: 'I am a: is "Member"'."""
    m = re.fullmatch(r"\s*(.+?)\s+is\s+[\"\u201c'](.+?)[\"\u201d']\s*\.?\s*", str(said or ""), re.I)
    hits = [f for f in fields if m and f.get("id") != asked_here and _plain(f.get("label")) == _plain(m[1])]
    choice = samechoice.meant(m[2], [str(x.get("label") or x.get("value") or "").strip() if isinstance(x, dict) else str(x) for f in hits[:1] for x in f.get("options") or []]) if hits else []
    return f"show when {hits[0].get('id')} = {choice[0]}" if len(hits) == 1 and len(choice) == 1 else None


def laid_out(ir: dict, asked: list, head: dict) -> list:
    """The source's own sections and questions as a spec's lines, on one page."""
    nodes, out, last = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}, [f"page: {head.get('form') or 'Your form'}"], object()
    for f in asked:
        key = starter_plan.place_of(f, nodes)[0]
        if key != last:
            out.append(f"section: {_unnumbered(starter_plan.title_of(nodes.get(key)) or 'Your answers')}")
            last = key
        out.append(str(f.get("id")))
    return out


def on_their_pages(spec, ir: dict, asked: list, dates: dict, pages: list) -> list | None:
    """The spec's own sections and lines, each question on the page the source asks it, each page with the rule and the button it was given. None where that
    is the person's to say: a page of the source whose questions had two rules, or two buttons, or a common section cut in two."""
    nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}

    def on(f):
        key = f.get("section_id") or f.get("section_path")
        return next((n for n in [key, *ancestors(key, nodes)] if (nodes.get(n) or {}).get("tag") == "page"), pages[0].get("id"))
    held: dict = {p.get("id"): [] for p in pages}  # {source page: [(the spec's page, its section, the questions of it that go there)]}
    for page in spec.pages:
        for section in page["sections"]:
            parts: dict = {}
            for q in section["questions"]:
                field = resolve(q["ref"], asked, dates)[0]
                if field:
                    parts.setdefault(on(field), []).append(q)
            if len(parts) != 1 and any(o.lower().startswith("common ") for o in section["opts"]):
                return None
            for where, questions in parts.items():
                held[where].append((page, section, questions))
    out, buttons = [], {}
    for page in spec.pages:
        last = [i for i, rows in held.items() if any(p is page for p, _, _ in rows)][-1:]
        if page["button"]:
            if not last or buttons.setdefault(last[0], page["button"]) != page["button"]:
                return None
    for i, node in enumerate(pages, 1):
        rows = held[node.get("id")]
        rules = {p.get("rule") for p, _, _ in rows}
        if len(rules) > 1:
            return None
        out.append(" | ".join([f"page: {starter_plan.title_of(node) or f'Page {i}'}", *(x for x in rules if x), *([f"button {buttons[node.get('id')]}"] if node.get("id") in buttons else [])]))
        for _, section, questions in rows:
            out += [" | ".join([f"section: {section['title']}".rstrip(), *section["opts"]]), *(" | ".join([str(q["ref"]), *q["opts"]]) for q in questions)]
    return out + [f"drop: {ref}" + (f" | {reason}" if reason else "") for ref, reason, _ in spec.drops]


def condition(when: tuple, entries: dict, line: int, errors: list) -> dict | None:
    """A show rule on a question already on the form, its value one of that question's choices."""
    ref, op, value = when
    hit = entries.get(ref) or next((v for k, v in entries.items() if _plain(v[1].get("label")) == _plain(ref)), None)
    if hit is None:
        errors.append(refuse(f"line {line}: show when {ref!r}: no question of that id or label is on the form", _rule_as(line, when, None)))
        return None
    controller = hit[1]
    if controller.get("control") == "DateInput" and not re.search(r"\d", value):
        errors.append(refuse(f"line {line}: show when {ref!r} = {value!r}: that gives no age. Write \"show when {ref} = under <the age they gave>\"; when they gave none, take the rule out and ask "
                             "them for the age", _rule_as(line, when, None)))
        return None
    if age := agerule.of(controller, value):  # "Date of Birth = under 18" (issue 796)
        sid, turned = controller.get("source_id"), op != "="
        return {"label": agerule.named(agerule.TURNED[age[0]] if turned else age[0], age[1]), "show_when": f"{sid} {op} {value}", "object": "Form_Submission__c", "mode": "showWhen", "type": "AND",
                "conditions": agerule.tests(sid, *age, not turned)}
    # A rule is written and checked in the words the form shows; the field's own value for each goes in last (issue 741)
    saved = {o["label"]: o["value"] for o in reversed(conditions.options_of(controller))}
    options, stored = list(reversed(saved)), ladder.options(controller)
    values, said = [value], value
    if options and value not in options:
        values, missing = picked(value, options)
        if missing and options != stored and not picked(value, stored)[1]:  # a rule the source gave with the value itself
            values, missing = [next(o for o in options if saved[o] == v) for v in picked(value, stored)[0]], []
        if missing:
            errors.append(ask(not_picked(line, ref, value, missing, options), *(_rule_as(line, when, v) for v in meant_choices(value, missing, options))))
            return None
        said = " or ".join(values)
    if controller.get("control") == "Checkbox":
        # One box saves true or false: any words beside it ("Check to copy address") mean it is ticked
        values = [str(v.lower() not in ("false", "no", "unchecked", "not checked", "not ticked")).lower() for v in values]
    sid = controller.get("source_id")
    many = controller.get("control") == "MultiPicklist"  # it holds the choice among others, never only that one (issue 656)
    operator = ("INCLUDES" if many else "==") if op == "=" else ("EXCLUDES" if many else "!=")
    label = f"{' or '.join(values)} {'chosen' if op == '=' else 'not chosen'}"
    return {"label": label if len(label) <= 40 else starter_plan.short_rule(label), "show_when": f"{sid} {op} {said}",
            "object": controller.get("object") or "Form_Submission__c", "mode": "showWhen", "type": "OR" if len(values) > 1 and op == "=" else "AND",
            "conditions": [{"field": controller.get("field"), "operator": operator, "value": saved.get(v, v), "source_id": sid} for v in values]}


def matched(plan: dict, library: dict) -> list | None:
    """rematch, on a form drawn before its org's library was known to be its own: the org's design principles come with it."""
    first = not (plan.get("intake") or {}).get("library")
    lines = rematch(plan, library)
    if first and lines is not None and library.get("principles") is not None:
        plan["principles"] = orgprinciples.for_plan(library["principles"], ((library.get("index") or {}).get("title")))
    return lines


def only_library(folder: pathlib.Path, text: str) -> str:
    """The library a spec adds to a form already drawn when that line is all it changes, else "": matched on the plan as it is, never drawn from the spec again."""
    head = lambda t: [line for line in (raw.strip() for raw in t.splitlines()) if line]  # noqa: E731
    try:
        before, plan = head((folder / SPEC_FILE).read_text()), json.loads((folder / "plan.json").read_text())
    except (OSError, ValueError):
        return ""
    named = [line.partition(":")[2].strip() for line in head(text) if line.lower().startswith("library:")]
    rest = lambda lines: [line for line in lines if not line.lower().startswith("library:")]  # noqa: E731
    drawn = (plan.get("ledger") or {}).get("first_draw") and not (plan.get("spec") or {}).get("shell") and not (plan.get("build") or {}).get("template_id")  # built: nothing is matched, so nothing is recorded
    return named[0] if drawn and len(named) == 1 and named[0].lower() != "none" and rest(head(text)) == rest(before) and named != [
        line.partition(":")[2].strip() for line in before if line.lower().startswith("library:")] else ""


def another(plan: dict, index: dict, folder: pathlib.Path) -> str:
    """Why a library is not this drawn form's own: the plan was matched against another customer's, or the org it is for is none the library was read from."""
    intake = plan.get("intake") or {}
    if (intake.get("library") or {}).get("of"):
        return "" if savedlibrary.same(plan, {**index, "title": intake["library"].get("title")}) else f"{str(index.get('title'))[:120]} is not the library this form was drawn from"
    return firstdraw.not_theirs(index, [spec_head(folder, "organization"), spec_head(folder, "org")], draw_plan.find_config(folder, None)[0], intake.get("org_id"))


def spec_head(folder: pathlib.Path, key: str) -> str:
    """A head line of the spec a form was drawn from."""
    try:
        lines = (folder / SPEC_FILE).read_text().splitlines()
    except OSError:
        return ""
    return next((line.partition(":")[2].strip() for line in lines if line.lower().startswith(f"{key}:")), "")


def match_again(path: pathlib.Path, folder: str) -> int:
    """--rematch: plan.json itself, in place, with no spec and no redraw (the canvas shows the same questions; the build question asks)."""
    errors: list = []
    try:
        plan = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    library = read_library(folder, path.parent, errors, (plan.get("intake") or {}).get("org_id"))
    if library is None:
        print(f"Stopped: {errors[0]}. Nothing was written.", file=sys.stderr)
        return 1
    if (plan.get("build") or {}).get("template_id"):
        print(f"{path}: this form is built, so its sections stay as they are. Nothing was written.")
        return 0
    if why := another(plan, library["index"], path.parent):
        print(f"Stopped: {why}. A form is never matched against another customer's library. Nothing was written.", file=sys.stderr)
        return 1
    lines = matched(plan, library)
    if lines is None:
        print("Stopped: org-catalog's matcher was not found beside this skill. Nothing was written.", file=sys.stderr)
        return 1
    path.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
    print(f"{path.resolve()}: matched again against {plan['intake']['library']['title']}, as it was on {plan['intake']['library']['changed'] or 'an unknown day'}")
    print("\n".join(lines) or "LIBRARY: no component of it holds a section of this form")
    return 0


def kept(plan: pathlib.Path, spec: pathlib.Path) -> dict:
    """{file: what it held} of a form already drawn, {} of one that is not: its plan is what the first draw's errors are fixed in."""
    try:
        drawn = (json.loads(plan.read_text()).get("ledger") or {}).get("first_draw")
    except (OSError, ValueError, AttributeError):
        return {}
    return {path: path.read_bytes() for path in (plan, spec) if path.exists()} if drawn else {}


def drawn_or_back(draw: list, before: dict) -> int:
    """draw_plan.main, and on a refusal the drawn form's plan and spec as they were: a spec that cannot be drawn replaces neither (issue 741)."""
    code = 1
    try:
        code = draw_plan.main(draw)
    finally:
        if code == 1 and before:
            for path, held in before.items():
                path.write_bytes(held)
            print("The plan and the spec are the drawn form's, as they were before this run: put the errors above right in the spec and run it again.")
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("form", help="the form's folder (holding ir.json)")
    ap.add_argument("--spec", help="the compact spec: a file, or - for the command's input")
    ap.add_argument("--rematch", metavar="LIBRARY", help="no spec: this plan as it is, matched again against the refreshed component library in that "
                                                         "folder (org_components.py build and the build's dry run do it by themselves)")
    ap.add_argument("--their-words", metavar="TEXT", help="a changed spec once the form is drawn: what the person asked for, in their words")
    ap.add_argument("--shell", action="store_true", help="the first canvas from the page and section lines: draw_plan.py --shell")
    ap.add_argument("--next", nargs="?", const=0, type=int, metavar="N", help="draw the next sections: draw_plan.py --next")
    ap.add_argument("--published", help="the last draw's calls that went through (all or N), passed to draw_plan.py")
    ap.add_argument("--mode", choices=("chat", "code"), default="chat")
    ap.add_argument("--no-draw", action="store_true", help="write plan.json only")
    ap.add_argument("--force", action="store_true", help="replace a plan.json that no spec wrote (it holds decisions: only on the person's word)")
    args = ap.parse_args(argv)
    folder = pathlib.Path(args.form)
    folder = folder.parent if folder.name in ("ir.json", "plan.json") else folder
    if args.rematch:
        return match_again(folder / "plan.json", args.rematch)
    if not args.spec:
        ap.error("--spec is required")
    if not (folder / "ir.json").is_file():
        print(f"STOP: {firstdraw.no_read(folder)}", file=sys.stderr)
        return 2
    try:
        ir = json.loads((folder / "ir.json").read_text())
        text = sys.stdin.read() if args.spec == "-" else pathlib.Path(args.spec).read_text()
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    out = folder / "plan.json"
    fixed = folder / corrected.FILE
    if fixed.exists() and not (args.spec != "-" and pathlib.Path(args.spec).resolve() == fixed.resolve()):
        fixed.unlink()  # an earlier run's: a corrected spec is only ever this run's
    if out.exists() and not args.force:
        try:
            ours = "spec" in json.loads(out.read_text())
        except ValueError:
            ours = False
        if not ours:
            print(f"Stopped: {out} was not written from a spec and holds decisions already made; run with --force only on the person's "
                  "word. Nothing was written.")
            return 1
    before = kept(out, folder / SPEC_FILE)
    added = "" if args.shell or args.next is not None or args.force else only_library(folder, text)
    if added:
        code = match_again(out, added)
        if code:
            return code
        plan = json.loads(out.read_text())
        plan["spec"]["digest"] = firstdraw.spec_digest(text)
        (folder / SPEC_FILE).write_text(text if text.endswith("\n") else text + "\n")
        out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
        return 0 if args.no_draw else drawn_or_back([str(out), "--mode", args.mode, *(["--published", args.published] if args.published else [])], before)
    again = "" if args.shell or args.next is not None or args.force else firstdraw.second(folder, text, args.their_words)
    if again:
        print(again)
        return 1
    doubt = starter_plan.read_unsure(ir, folder)
    if doubt:
        print(f"Stopped: the PDF's read is unsure of one thing, asked before the canvas: {doubt} Their answer goes in with first_pass.py "
              "--read-confirmed. Nothing was written.")
        return 1
    config, _ = draw_plan.find_config(folder, None)
    org_id, entry = canvas_state.org_entry(config, {"intake": {}})
    try:
        plan, errors = expand(text, folder, ir, shell=args.shell, edition=entry.get("edition"), org_id=org_id, config=config)
    except ValueError as exc:
        plan, errors = None, [str(exc)]
    if errors:
        def again(words: str) -> list:
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    return expand(words, folder, ir, shell=args.shell, edition=entry.get("edition"), org_id=org_id, config=config)[1]
                except ValueError as exc:
                    return [str(exc)]
        right, done, left = corrected.settle(text, errors, again)
        put = {str(e): [f"FIX: {line}" for line in lines] for e, lines in reversed(done)}
        for e in [*errors, *(e for e, _ in done if str(e) not in map(str, errors))]:
            print(f"  ERROR: spec: {e}")
            for line in put.get(str(e)) or ([] if right and str(e) not in map(str, left) else corrected.said(text, e)):
                print(f"    {line}")
        if right:
            path = fixed
            path.write_text(right)
            print("Stopped. Nothing was written or drawn but the corrected spec.")
            print(f"CORRECTED: {path} is this spec with every FIX above" + (", checked: run this same command with --spec on that file." if not left else
                  ". Before you run this same command with --spec on that file, settle these in it:"))
            for e in left:
                print(f"  {e}")
                for line in corrected.said(right, e):
                    print(f"    {line}")
        else:
            print("Stopped: fix every line above in the spec and run again. Nothing was written or drawn.")
        return 1
    plan["spec"]["digest"] = firstdraw.spec_digest(text)
    stays = pastlimit.carry(json.loads(before[out]), plan, args.their_words) if out in before else []
    (folder / SPEC_FILE).write_text(text if text.endswith("\n") else text + "\n")
    out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
    count = sum(len(s["fields"]) for p in plan["pages"] for s in p["sections"])
    print(f"{out}: plan written from the {'shell ' if args.shell else ''}spec: {len(plan['pages'])} page(s), "
          f"{sum(len(p['sections']) for p in plan['pages'])} section(s), {count} question(s), {len(plan['dropped'])} dropped")
    for line in stays:
        print(f"KEPT: {line}. Another control they asked for in its place goes in with draw_plan.py --edits and --their-words")
    for line in plan["spec"].get("repaired") or []:
        print(f"{specrepair.SAID}: {line}")
    if plan["spec"].get("repaired"):
        print("Nothing above needs another run: the plan holds it, and what the person should know is in the reply.")
    for match in plan.get("library_matches") or []:
        if match.get("kind") != "near" or args.mode != "chat":  # in chat the org says first what a nearly same field is now, and the reply says it from there (issue 753)
            print(match["line"])
    org = plan.get("principles")
    if org:
        print(f"PRINCIPLES: the draw follows {len(org['clear'])} clear design principle(s) of {org.get('library')}; the house default "
              f"stays for {len(org['unclear'])} with no clear preference (the canvas notes name each one used)")
    if args.no_draw:
        return 0
    draw = [str(out), "--mode", args.mode]
    if args.published:
        draw += ["--published", args.published]
    if args.shell:
        draw.append("--shell")
    elif args.next is not None:
        draw += ["--next"] + ([str(args.next)] if args.next else [])
    return drawn_or_back(draw, before)


if __name__ == "__main__":
    sys.exit(stopfirst.run(main))
