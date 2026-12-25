"""What a component of the org asks right now, read from the org before a copy of it is offered (issue 770, the review of it).

A copy was made from the org library's row of the component, so a question the component gained since the last sync was left out of the copy without a word. A copy is a write, so what it is made from
is the org itself. Two reads, in one message: the component's questions as metadata, each with its field's own label and type, and its record, which holds the design of one that is no metadata (or whose
metadata is not there). Nothing is written to either. A component neither of them says is not known, and no copy of it is offered: what the library says of it is never taken instead.

Python 3 standard library only.
"""
from __future__ import annotations

import json
import re

import chatbuild as cb
import recordcomponents

N = cb.N
OF = {"form": N + "Form__r", "field": N + "fieldName__r", "object": N + "Object__r", "section": N + "Form_Section__r"}


def bare(name) -> str:
    return re.sub(r"_v\d+$", "", str(name or ""))


def _soql(names: list) -> tuple[str, str]:
    listed = recordcomponents.quoted(sorted({bare(n) for n in names}))
    form, field, section = OF["form"], OF["field"], OF["section"]
    return (f"SELECT MasterLabel, {form}.QualifiedApiName, {field}.QualifiedApiName, {field}.DataType, {field}.Label, {OF['object']}.QualifiedApiName, {N}required__c, {N}Delete__c, {N}conditionalLogic__c, "
            f"{section}.{N}conditionalLogic__c, {section}.{N}Delete__c, {N}config__c FROM {N}Form_Field__mdt WHERE {form}.QualifiedApiName IN ({listed}) ORDER BY {N}position__c",
            f"SELECT Id, {N}QualifiedApiName__c, {N}FormConfigJSON__c, {N}Version__c, {N}ObjectApiName__c, {N}Active__c, {N}Submission_Field_Map__c, RecordType.DeveloperName FROM {N}Form_Component__c "
            f"WHERE {N}QualifiedApiName__c IN ({listed})")


def reads(names: list) -> list[dict]:
    return [{"key": cb.row_key(q), "method": "GET", **cb.apart(cb.get(q))} for q in _soql(names)]


def _at(row: dict, of: str, what: str):
    return (row.get(OF[of]) or {}).get(what) if isinstance(row.get(OF[of]), dict) else row.get(f"{OF[of]}.{what}")


def _json(text) -> dict:
    try:
        held = json.loads(str(text or "{}").replace("*__", N))
    except ValueError:
        return {}
    return held if isinstance(held, dict) else {}


def _question(settings: dict, field, obj, label, kind, required, rule) -> dict:
    """label: what the person sees, None when only the field itself says it."""
    return {"field": str(field or ""), "object": str(obj or ""), "label": str(settings.get(N + "customLabel__c") or label or "") or None, "type": kind, "required": bool(required), "rule": bool(rule)}


def _metadata(rows: list) -> list[dict]:
    out = []
    for r in rows:
        if r.get(N + "Delete__c") or _at(r, "section", N + "Delete__c") or _at(r, "field", "QualifiedApiName") == "Id":
            continue
        own = _json(r.get(N + "config__c"))
        field = _at(r, "field", "QualifiedApiName")
        out.append(_question(own, field, _at(r, "object", "QualifiedApiName") or own.get(N + "Object__c"), _at(r, "field", "Label") if field else r.get("MasterLabel"), _at(r, "field", "DataType"),
                             r.get(N + "required__c"), r.get(N + "conditionalLogic__c") or own.get(N + "conditionalLogic__c") or _at(r, "section", N + "conditionalLogic__c")))
    return out


def _record(row: dict) -> list[dict] | None:
    design = _json(row.get(N + "FormConfigJSON__c"))
    if not isinstance(design.get(N + "sections__r"), list):
        return None
    return [_question(f, f.get(N + "fieldName__c"), f.get(N + "Object__c") or row.get(N + "ObjectApiName__c"), None if f.get(N + "fieldName__c") else f.get("Label") or f.get("MasterLabel"), None,
                      f.get(N + "required__c"), f.get(N + "conditionalLogic__c") or s.get(N + "conditionalLogic__c"))
            for s in design[N + "sections__r"] if not s.get(N + "Delete__c") for f in s.get(N + "fields__r") or [] if not f.get(N + "Delete__c") and f.get(N + "fieldName__c") != "Id"]


class Moved(cb.BuildError):
    """The component asks something else than what the copy was offered from."""


def once_more(plan: dict, reader, requests: list, by_step: dict) -> list[dict]:
    """A copy of a component for one form (sharedquestion.copy) is a copy of what the org says it asks: read for this ask, held to what the person was told, and read once more right before it is written. Only while its section is still to be written: one that is on the form is the form's own, whatever is done to the component since."""
    import sharedquestion
    first = next((r["step"] for r in requests if r["kind"] != "read"), None)
    still = [by_step[r["step"]][0].get("key") for r in requests if r["kind"] in ("create", "update") and not r.get("fix") and r["step"] in by_step and {N + "FormConfigJSON__c", N + "FormQualifiedApiName__c"} & set(r["body"])]
    of = {c["copied_from"]["name"]: c["copied_from"].get("asks") for c in plan.get("components") or [] if isinstance(c.get("copied_from"), dict) and c.get("decision") == "form-only" and c.get("key") in still}
    out: list = []
    for name, asks in sorted(of.items()) if first else []:
        found = {q: reader.query(q) for q in _soql([name])}
        if reader.needs:
            continue
        if sharedquestion.asks_digest(taken([name], lambda key: found[next(q for q in found if cb.row_key(q) == key)]), name) != asks:
            raise Moved(bare(name).replace("_", " "))
        out += [{**cb.read_again(f"component:{len(out) + n}", cb.get(q), rows, f"Looking once more at what {bare(name).replace('_', ' ')} asks."), "until": first} for n, (q, rows) in enumerate(found.items(), 1)]
    return out


def taken(names: list, answer) -> dict:
    """{name: {"asks": its questions, "map": the Form Submission's field each of its own is copied to}}. A name that is not in it could not be read. answer: a read's key -> what came back, None for nothing."""
    try:
        fields, records = (cb.answer_rows(answer(cb.row_key(q))) for q in _soql(names))
    except cb.BuildError:
        return {}
    out = {}
    for name in names:
        rows = [r for r in records if r.get(N + "QualifiedApiName__c") == bare(name)]
        version = int((re.search(r"_v(\d+)$", str(name)) or [0, 0])[1])
        row = next((r for r in rows if version and float(r.get(N + "Version__c") or 0) == version), None) or recordcomponents.design_row(rows)
        own = _metadata([r for r in fields if _at(r, "form", "QualifiedApiName") == bare(name)])
        is_record = bool(row) and ((row.get("RecordType") or {}).get("DeveloperName") == recordcomponents.RECORD or version)
        asks = (_record(row) if row and (is_record or not own) else None) if is_record or not own else own
        if asks:
            out[name] = {"asks": asks, "map": {str(k): str(v) for k, v in (_json((row or {}).get(N + "Submission_Field_Map__c")).get("fields") or {}).items()}}
    return out
