"""An org's design principles: what each one measures, when it is clear, and the FlowToolKit house default it stands in for.

One copy for the component library, which measures them over the org's components and Form Template sections
(ftk-design-system's org_principles.py, written into the library as project/design-principles.json and
project/DESIGN-PRINCIPLES.md), and for form-design, which follows the clear ones before the first draw (consistency.py).

A principle is clear when at least SHARE of its cases agree and there are at least MIN_CASES of them; otherwise it is "no
clear preference" and the house default stays. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re

SHARE, MIN_CASES = 0.6, 5
JSON_FILE, MD_FILE = "project/design-principles.json", "project/DESIGN-PRINCIPLES.md"
AREAS = ("Field display", "Layout", "Headers and sections", "Labels", "Help text")
WIDTH_KINDS = ("text", "email", "phone", "date", "number", "picklist", "multipicklist", "checkbox", "textarea")
KIND_WORDS = {"multipicklist": "multi-select", "textarea": "long text"}
TERMS = ("phone", "email", "first name", "last name", "birth date")  # an address part's key carries its address (term)

# key: (area, title, the house default in words). Every clear principle is followed by every new design (form-design's
# consistency.APPLIERS has one applier per key; a test fails when one is missing)
PRINCIPLES = {
    "display.picklist": ("Field display", "Single-choice picklists", "a radio list up to 5 choices, else a dropdown"),
    "display.multipicklist": ("Field display", "Multi-select picklists", "a checkbox group"),
    "display.checkbox": ("Field display", "Checkboxes", "a toggle; a consent is the consent card"),
    "display.typed": ("Field display", "Email, phone and date questions", "typed inputs for email, phone and date"),
    "layout.across": ("Layout", "Fields across a section", "text inputs 2 across, choices and long text full width"),
    "layout.rows": ("Layout", "Rows per section", "the sections the form names, however many rows"),
    **{f"layout.width.{k}": ("Layout", f"Width of {KIND_WORDS.get(k, k)} fields", "the house width for its kind") for k in WIDTH_KINDS},
    "headers.frame": ("Headers and sections", "Section frame", "box"),
    "headers.style": ("Headers and sections", "Section header style", "Title on Border"),
    "headers.show": ("Headers and sections", "Section headers", "shown on titled sections"),
    "headers.theme": ("Headers and sections", "Section theme inside components", "clean"),
    "headers.grouping": ("Headers and sections", "Grouping kind", "a closed accordion for a long text; no other grouping of its own"),
    "labels.source": ("Labels", "Field labels", "the source's own words"),
    "labels.variant": ("Labels", "Label placement", "above the field (standard)"),
    **{f"labels.wording.{t}": ("Labels", f"Wording for {t}", "the source's own words") for t in TERMS},
    "help.display": ("Help text", "Where help text shows", "below the field"),
    "help.placeholder": ("Help text", "Placeholders", "none, unless a label is hidden"),
    "help.prompt": ("Help text", "Prompts above the input", "none"),
    "help.density": ("Help text", "Rich text and helper text", "a one-line subtitle under each titled section"),
}
# The grouping kinds headers.grouping chooses among (a record card, banner, image or rich text block groups no questions)
GROUPING = ("accordion", "divider", "tab set", "carousel")
ROWS_MAX = {"1 to 3": 3, "4 to 6": 6}  # layout.rows: the most rows a section holds; "7 or more" sets no limit

# Values in plain words for people
NAMES = {
    "display.picklist": {"standard": "dropdown", "combobox": "dropdown", "radio": "radio list", "radiobuttons": "button group",
                         "separatedbuttons": "separated buttons", "surveybuttons": "survey buttons", "pathbuttons": "path buttons",
                         "iconbuttons": "icon buttons", "visualpicker": "visual picker"},
    "display.multipicklist": {"standard": "dual listbox", "multiselectcheckbox": "checkbox group", "multiselectbadge": "badges",
                              "selectallmultiselectcheckbox": "checkbox group with select all", "combobox": "dropdown",
                              "separatedbuttons": "separated buttons", "visualpicker": "visual picker"},
    "display.checkbox": {"default": "toggle", "checkbox": "checkbox", "picklist": "picklist", "radio": "yes/no radio",
                         "radiobuttons": "yes/no buttons", "attestation": "consent card"},
    "display.typed": {"typed": "typed inputs", "text": "plain text boxes"},
    "layout.across": {"1": "single column", "2": "2 across", "3": "3 across", "4": "4 across"},
    "headers.frame": {"box": "box", "shadow": "shadow", "clean": "no frame (clean)", "visualPicker": "visual picker"},
    "headers.style": {"classic": "standard (classic)", "classicSpread": "split (classic spread)", "card": "card", "outlined": "Title on Border",
                      "hero": "hero", "divider": "divider"},
    "headers.show": {"shown": "shown", "hidden": "hidden"},
    "headers.theme": {"clean": "clean", "box": "box", "shadow": "shadow", "visualPicker": "visual picker"},
    "headers.grouping": {"accordion": "accordion", "divider": "divider", "tab set": "tab set", "carousel": "carousel"},
    "layout.rows": {"1 to 3": "1 to 3 rows", "4 to 6": "4 to 6 rows", "7 or more": "7 or more rows"},
    "labels.source": {"field": "the field's own label", "own": "the form's own words"},
    "labels.variant": {"standard": "above the field", "label-hidden": "hidden", "none": "none", "label-inline": "inline", "label-stacked": "stacked",
                       "left": "left", "right": "right"},
    "help.display": {"Hover Bubble": "help bubble", "Below Label": "below the label", "Below Field": "below the field"},
    "help.placeholder": {"placeholder": "used", "none": "not used"},
    "help.prompt": {"prompt": "used", "none": "not used"},
    "help.density": {"rich": "rich-text heavy", "clean": "clean"},
}


def rows(widths: list) -> int:
    """The grid rows a section's fields take, by their large widths ("shrink" a full row): layout.rows counts these."""
    count, used = 0, 12
    for w in widths:
        w = 12 if w == "shrink" else max(1, min(12, int(float(w))))
        if used + w > 12:
            count, used = count + 1, 0
        used += w
    return count


def name(key: str, value) -> str:
    if value is None:
        return ""
    if key.startswith("layout.width."):
        return f"width {value} of 12"
    return NAMES.get(key, {}).get(str(value), str(value))


def decide(key: str, counts: dict) -> dict:
    """The principle a tally gives: its top value, n of N, and whether it is clear."""
    counts = {str(k): int(v) for k, v in (counts or {}).items() if v}
    total = sum(counts.values())
    top = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if counts else None
    n = counts.get(top, 0) if top is not None else 0
    share = round(n / total, 2) if total else 0.0
    clear = total >= MIN_CASES and n / total >= SHARE if total else False
    return {"choice": top if clear else None, "top": top, "n": n, "N": total, "share": share, "clear": bool(clear),
            "counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))}


def info(key: str) -> tuple:
    if key not in PRINCIPLES and key.startswith("labels.wording."):  # an address part, named with its address
        return ("Labels", f"Wording for {key[len('labels.wording.'):]}", "the source's own words")
    return PRINCIPLES.get(key) or ("Labels", key, "the house default")


def known(key: str) -> bool:
    """A principle a drawing follows: one of PRINCIPLES or an org's wording. An old library's headers.kinds count is not."""
    return key in PRINCIPLES or key.startswith("labels.wording.")


def counts_text(key: str, counts: dict, limit: int = 4) -> str:
    return "; ".join(f"{name(key, v)}: {n}" for v, n in list(counts.items())[:limit])


def line(key: str, p: dict) -> str:
    """One line for people: the preference and its evidence, or no clear preference and the house default kept."""
    area, title, house = info(key)
    examples = "; e.g. " + ", ".join(p.get("examples") or []) if p.get("examples") else ""
    if not p.get("N"):
        return f"{title}: nothing to measure; the house default stays: {house}."
    if p.get("clear"):
        return f"{title}: {name(key, p['choice'])}, {p['n']} of {p['N']} cases ({round(p['share'] * 100)}%){examples}."
    return (f"{title}: no clear preference over {p['N']} case{'s' if p['N'] != 1 else ''} ({counts_text(key, p.get('counts') or {})}); "
            f"the house default stays: {house}.")


def short(key: str, p: dict) -> str:
    """The same principle in a few words, for a canvas note."""
    return f"{info(key)[1]}: {name(key, p.get('choice'))} ({p.get('n')} of {p.get('N')})"


def load(folder) -> dict | None:
    """design-principles.json from a library folder (holding project/, or being it); None when there is none."""
    base = pathlib.Path(folder)
    base = base.parent if base.name == "project" else base
    try:
        doc = json.loads((base / JSON_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def for_plan(doc: dict, library: str | None = None) -> dict:
    """What a plan keeps of the principles: the clear ones a drawing follows, and the titles of those with no clear preference."""
    clear, unclear = {}, []
    for key, p in (doc.get("principles") or {}).items():
        if not isinstance(p, dict) or not known(key):
            continue
        if p.get("clear") and p.get("choice") is not None:
            clear[key] = {k: p.get(k) for k in ("choice", "n", "N", "share")}
        elif p.get("N"):
            unclear.append(info(key)[1])
    return {"library": library or doc.get("title"), "measured_at": doc.get("generated_at"), "clear": clear, "unclear": sorted(unclear),
            "applied": []}


# Wording is counted only on the field that is that thing: a person's phone or email (never a *Type picklist, an opt-out
# or another object's phone, such as Account Phone), by its type and its API name; never a label that holds a merge token
PERSON_OBJECTS = ("contact", "lead", "form_submission__c")
TOKEN = re.compile(r"\{\{.*?\}\}")
NOT_THE_VALUE = {"type", "opt", "out", "optout", "verified", "bounced", "reason", "preferred", "preference", "method", "consent", "status",
                 "country", "geocode", "accuracy", "label"}
NAME_WORDS = (("first name", ("first", "name"), ("text",)), ("last name", ("last", "name"), ("text",)),
              ("birth date", ("birth", "date"), ("date", "datetime")))
ADDRESS_PARTS = (("street", ("street",), ("text", "textarea")), ("city", ("city",), ("text",)),
                 ("state", ("state", "province"), ("text", "picklist")), ("postal code", ("postal", "zip", "postcode"), ("text",)))


def api_words(field_name) -> list:
    """An API name as lower-case words: FlowToolKit__Contact1_Phone_Type__c is contact1 phone type, MailingStreet mailing street."""
    bare = re.sub(r"^(FlowToolKit__|\*__)", "", str(field_name or ""))
    bare = re.sub(r"^[A-Za-z0-9_]+?__(?=\w+__c$)", "", bare)  # another package's prefix (npsp__Home_City__c); never an address's own name
    bare = re.sub(r"__(c|s|pc)$", "", bare)
    return [w.lower() for part in re.split(r"_+", bare) for w in re.findall(r"[A-Z]+(?![a-z])\d*|[A-Z]?[a-z]+\d*|\d+", part)]


def term(field_name, label, kind=None, obj=None) -> str | None:
    """The common field a question is, or None. Phone, email, first and last name and birth date only on a person's own field
    of that type (Contact, Lead, Form Submission). An address part is named with its address, the words before the part in
    the API name ("mailing street", "garden street", plain "street" for Lead.Street): a garden's street is another address
    than the mailing one, so each is its own wording principle. A label that is or holds a merge token ({{...}}) is never one."""
    if TOKEN.search(str(label or "")):
        return None
    words = api_words(field_name)
    if not words or NOT_THE_VALUE & set(words):
        return None
    joined = "".join(words)
    person = obj is None or re.sub(r"^(flowtoolkit__|\*__)", "", str(obj).lower()) in PERSON_OBJECTS
    if {"phone", "mobile"} & set(words) or "phone" in joined:
        return "phone" if person and kind in ("phone", "text") else None
    if "email" in joined:
        return "email" if person and kind in ("email", "text") else None
    for t, parts, kinds in NAME_WORDS:
        if "".join(parts) in joined or (t == "birth date" and "dateofbirth" in joined):
            return t if person and kind in kinds else None
    for t, parts, kinds in ADDRESS_PARTS:
        at = next((i for i, w in enumerate(words) if w in parts), None)
        if at is not None:
            if kind not in kinds:
                return None
            name = [w for w in words[:at] if w != "address" and not re.fullmatch(r"contact\d*", w)]
            return " ".join(name + [t])
    return None
