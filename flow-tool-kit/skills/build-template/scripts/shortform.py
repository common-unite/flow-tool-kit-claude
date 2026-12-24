"""A section's own form in the short shape Form Builder itself saves, and back again (issue 671).

In claude.ai chat every character of a section's form is written by the model into a tool call. The Python Form Builder
gives the form as the open Form Builder holds it: each question carries its section, its form, its field's description,
its rule, every default and the classes it is drawn with. The package rebuilds all of that when it loads a form, and its
own save (Utilities_Form.queryFormComponent) leaves it out. So chat writes what that save writes.

    shorten(form)    the form without what the package puts back, for the write
    expand(form)     the form as the package holds it once loaded, from a short or a long one: what two forms are compared by
    wrapper(object, form)   FormConfigJSON__c of a section, short, with no spaces
    section_form(value)     what a section's FormConfigJSON__c says, whichever of the two shapes it is stored in, its own form opened
    opened(value)    a section's stored FormConfigJSON__c with the form inside it opened and expanded; None when it is no form

A key is left out only when the package was read to give the same form without it, both drawn and opened and saved in
Form Builder (flowFormBase.js joinFieldInfo, processSectionFields and resetDynamicWidth; Utilities.cls saveForm):

- put back on load: DeveloperName and value (the piece's own name), Form__c/r, Form_Section__c/r, Object__c/r when it is
  the form's object, fieldName__r (the field's description, from the org), conditionalLogic__r, fieldClass, sectionClass,
  sectionWidthClass, validForReview, large, medium, small;
- the same as the value when missing: LEFT_OUT below;
- read by nothing a section's form needs: _Id of a piece, and Label of a question or a condition (its words are customLabel__c;
  Form Builder's own save of a section drops both).

Kept although it is a default, because something reads it as it is stored: widthLarge__c (the PDF prints with it),
sectionMarginClass, sectionVerticalPadding, richTextClass and showRichText (only the open Form Builder works them out),
the is...Section flags, a section's Label (an address's message uses it), a condition's fieldName__r, Object__r and
conditionalLogic__r (a rule on a field this visitor cannot read is judged by them), and every setting not named here.

The names stay whole: they key the pieces, and the org has them unique.

The form is always written inside its wrapper, as Claude Code and Form Builder write it: a value with no wrapper loads and draws, but submitting it,
Convert to Metadata, the PDF, answer reporting, a Repeater, a Table and older package versions are not proven (issue 723). One is still read.
Python 3 standard library only.
"""
from __future__ import annotations

import copy
import json

from formbuilder import FormBuilder
from formchoices import with_namespace

NS, STAR = "FlowToolKit__", "*__"
SUBMISSION = NS + "Form_Submission__c"
SECTIONS, FIELDS, RULES, CONDITIONS = (NS + k for k in ("sections__r", "fields__r", "conditionalLogic__r", "conditions__r"))
FORM, OBJECT, OBJECT_REF, RULE = NS + "Form__r", NS + "Object__c", NS + "Object__r", NS + "conditionalLogic__c"
NAME, NAME_REF, FORM_OBJECT, API = NS + "fieldName__c", NS + "fieldName__r", NS + "Form_Object__r", "QualifiedApiName"

# What a piece is when the key is missing: exactly these values are left out, and expand puts them back
WIDTHS = {NS + "widthMedium__c": "12", NS + "widthSmall__c": "12"}
LEFT_OUT = {
    "form": {NS + "Theme__c": "", NS + "Theme__r": {}, NS + "Form_Managers__c": "", NS + "Delete__c": False, NS + "widthLarge__c": "12", **WIDTHS},
    "section": {NS + "Theme__c": "", NS + "Theme__r": {}, NS + "Delete__c": False, NS + "displayType__c": "SHOW", NS + "showHeader__c": False, RULE: "", **WIDTHS},
    "field": {RULE: "", NS + "Delete__c": False, NS + "readOnly__c": False, NS + "required__c": False, NS + "enableCustomLookup__c": False,
              NS + "displayType__c": "SHOW", NS + "labelVariant__c": "standard", NS + "reportingQuestionType__c": None, **WIDTHS},
    "rule": {NS + "Delete__c": False},
    "condition": {NS + "Delete__c": False},
}
SAME_AS_NAME = ("DeveloperName", "value")
DRAWN = {"form": ("large", "medium", "small"), "section": ("sectionClass", "sectionWidthClass", "validForReview"), "field": ("fieldClass",), "rule": (), "condition": ()}
PLACED = {"form": (), "section": (NS + "Form__c", FORM), "rule": (NS + "Form__c", FORM), "condition": (NS + "Form__c", FORM, RULE),
          "field": (NS + "Form__c", FORM, NS + "Form_Section__c", NS + "Form_Section__r")}
UNREAD = {"form": (), "section": ("_Id",), "field": ("_Id", "Label"), "rule": ("_Id",), "condition": ("_Id", "Label")}
# Settings that are JSON text of their own, which the package reads as JSON: its spaces say nothing
JSON_TEXT = {NS + k for k in ("Submission_Field_Map__c", "Banner__c", "Record_Card__c", "picklistOptionSettings__c", "picklistOptionScores__c", "picklistOptionLabels__c")}


def packed(value) -> str:
    """JSON with no spaces between its parts, and each letter as itself."""
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _tight(value):
    """A JSON text without the spaces Python wrote in it; any other text as it is."""
    if isinstance(value, str) and value[:1] in ("{", "["):
        try:
            read = json.loads(value)
        except ValueError:
            return value
        if value in (json.dumps(read), json.dumps(read, ensure_ascii=False)):
            return packed(read)
    return value


def _named(ref) -> str:
    return str(ref.get(API) or "") if isinstance(ref, dict) else ""


def _object_of(form: dict) -> str:
    return form.get(NS + "ObjectApiName__c") or _named((form.get(FORM_OBJECT) or {}).get(OBJECT_REF)) if isinstance(form.get(FORM_OBJECT) or {}, dict) else ""


def _same(a, b) -> bool:
    return type(a) is type(b) and a == b


def _shorter(kind: str, node: dict, obj: str) -> dict:
    out = {k: _tight(v) if k in JSON_TEXT else v for k, v in node.items()}
    for key in SAME_AS_NAME:
        if key in out and out[key] == out.get(API):
            del out[key]
    for key in (*DRAWN[kind], *PLACED[kind], *UNREAD[kind]):
        out.pop(key, None)
    for key, value in LEFT_OUT[kind].items():
        if key in out and _same(out[key], value):
            del out[key]
    if kind in ("section", "field") and out.get(RULE) and _named(out.get(RULES)) == out[RULE]:
        del out[RULES]
    if kind in ("field", "condition") and _named(out.get(NAME_REF)):
        ref = out[NAME_REF]
        out[NAME] = ref[API]
        if kind == "field":
            del out[NAME_REF]
        else:
            out[NAME_REF] = {k: ref[k] for k in (API, "DataType") if ref.get(k)}
        if _named(out.get(OBJECT_REF)) == (out.get(OBJECT) or obj):
            if kind == "field":
                del out[OBJECT_REF]
            else:
                out[OBJECT_REF] = {API: out[OBJECT_REF][API]}
            if out.get(OBJECT) == obj:
                del out[OBJECT]
    if kind == "condition" and _named(out.get(RULES)):
        out[RULES] = {API: out[RULES][API]}
    if kind == "form" and _named(out.get(FORM_OBJECT)) and out.get(NS + "ObjectApiName__c"):
        out[FORM_OBJECT] = {API: out[FORM_OBJECT][API]}  # the object itself is ObjectApiName__c
    return out


def _each(form: dict, change) -> dict:
    """The form with `change(kind, piece)` made of the form, its sections, their questions, its rules and their conditions."""
    out = change("form", form)
    if isinstance(out.get(SECTIONS), list):
        out[SECTIONS] = [change("section", s) for s in out[SECTIONS]]
        for section in out[SECTIONS]:
            if isinstance(section.get(FIELDS), list):
                section[FIELDS] = [change("field", f) for f in section[FIELDS]]
    if isinstance(out.get(RULES), list):
        out[RULES] = [change("rule", r) for r in out[RULES]]
        for rule in out[RULES]:
            if isinstance(rule.get(CONDITIONS), list):
                rule[CONDITIONS] = [change("condition", c) for c in rule[CONDITIONS]]
    return out


def shorten(form: dict) -> dict:
    """The form as it is written: nothing in it that the package puts back. Its keys are *__, as Form Builder's own save has them."""
    form = with_namespace(copy.deepcopy(form))
    obj = _object_of(form)
    return json.loads(packed(_each(form, lambda kind, node: _shorter(kind, node, obj))).replace(NS, STAR))


def expand(form: dict, drawn: bool = True) -> dict:
    """The form as the package holds it once it is loaded, whether it is stored short or long: joined to its object, every value that
    may be missing said, and (drawn) the classes it is drawn with worked out from its widths. What nothing reads is not in it."""
    form = json.loads(packed(form).replace(STAR, NS))
    obj = _object_of(form)
    form = _each(form, lambda kind, node: _shorter(kind, node, obj))

    def fuller(kind: str, node: dict) -> dict:
        node = {**node, **{k: copy.deepcopy(v) for k, v in LEFT_OUT[kind].items() if k not in node}}
        if node.get(API):
            node = {**node, **{k: node[API] for k in SAME_AS_NAME if k not in node}}
        if kind in ("field", "condition") and node.get(NAME):
            node[OBJECT] = node.get(OBJECT) or obj
            node[OBJECT_REF] = node.get(OBJECT_REF) or {API: node[OBJECT]}
            node[NAME_REF] = node.get(NAME_REF) or {API: node[NAME]}
        if kind in ("section", "field") and node.get(RULE) and RULES not in node:
            node[RULES] = {API: node[RULE]}
        if kind != "form":
            node[FORM] = {API: form.get(API)}
        return node

    out = _each(form, fuller)
    if isinstance(out.get(SECTIONS), list):
        for section in out[SECTIONS]:
            for field in section.get(FIELDS) or []:
                field[NS + "Form_Section__c"], field[NS + "Form_Section__r"] = section.get(API), {API: section.get(API)}
        out = FormBuilder().load_form(out) if drawn else out
    if _named(out.get(FORM_OBJECT)):
        out[FORM_OBJECT] = {API: out[FORM_OBJECT][API], OBJECT_REF: {API: obj}}
    return out


def filed(form: dict) -> dict:
    """The form with the four settings Form Builder's Settings tab shows. The package never fills in one that is missing: the tab shows it blank, and a save keeps it so (issue 723)."""
    own = {k.replace(STAR, NS) for k in form}
    usual = {"Description__c": str(form.get("Label") or ""), "Folder__c": "", "Tags__c": "", "CategoryTag__c": "Component(s)"}
    return {**form, **{NS + k: v for k, v in usual.items() if NS + k not in own}}


def wrapper(obj: str, form: dict) -> str:
    """FormConfigJSON__c of a section that holds its own form."""
    return stored(obj, shorten(form))


def stored(obj: str, short: dict) -> str:
    """A form already short, as a section stores it: JSON text inside the wrapper that names its object."""
    return packed({"formSelectionMode": "custom", "object": obj, "formJsonConfig": packed(short)})


def section_form(value) -> dict:
    """What a section's FormConfigJSON__c says: {"formSelectionMode", "object", "formJsonConfig": its own form, opened}. {} when it says nothing."""
    whole = json.loads(value) if isinstance(value, str) and value.strip() else {}
    if not isinstance(whole, dict):
        return {}
    if "formSelectionMode" not in whole and (SECTIONS in whole or SECTIONS.replace(NS, STAR) in whole):
        return {"formSelectionMode": "custom", "object": SUBMISSION, "formJsonConfig": whole}
    inner = whole.get("formJsonConfig")
    return {**whole, "formJsonConfig": json.loads(inner)} if isinstance(inner, str) and inner.strip() else whole


def opened(value) -> dict | None:
    """What a section's FormConfigJSON__c holds, its own form opened and expanded, so a short one and a long one of the
    same form are equal, in the wrapper or not; the drawing classes follow from the widths and are not compared twice."""
    try:
        whole = section_form(value)
        inner = whole.get("formJsonConfig")
        return {**whole, "formJsonConfig": expand(inner, drawn=False)} if isinstance(inner, dict) else None
    except (ValueError, TypeError, AttributeError, KeyError):
        return None
