"""Shared Form Components as records, through Flow Tool Kit's FormComponentImport.createRecordComponent (5.3 and later).

build-template creates every record component a plan owns (a promoted `shared-record`, an `extend` copy, the banner
headers it needs) BEFORE it touches the template, so a failed create stops the build with the package's own error text
and no template change. Sections then point at the component in component mode with its `_v0` name (a record
component's version 0); a metadata component keeps its plain name. Standard library only.

The method is all or nothing, and calling it again with the same API name replaces the component's contents in place
(same Id), so a rebuild updates every template that uses the component. references/record-components.md has the detail.
"""
from __future__ import annotations

import json

from sforg import quoted

import reusedcomponent  # the shared lib, on the path through sforg

N = "FlowToolKit__"
STAR = "*__"
RECORD = "Record_Component"
APEX_CHUNK = 2000  # characters per Apex string literal piece; the pieces are joined in Apex


def versioned_name(name: str, kind: str) -> str:
    """The name a page section or header field uses: a record component's version 0 carries `_v0`, a metadata one never."""
    if kind == "record":
        return name if name.endswith("_v0") else f"{name}_v0"
    return name


def component_reference(name: str, kind: str, obj: str, component_id: str | None = None) -> dict:
    """The page-section fields that put a section in component mode."""
    qualified = versioned_name(name, kind)
    record = {N + "FormConfigJSON__c": json.dumps({"formSelectionMode": "component", "object": obj, "formQualifiedApiName": qualified}),
              N + "FormQualifiedApiName__c": qualified}
    if kind == "record" and component_id:
        record[N + "Form_Component__c"] = component_id
    return record


def apex_string(text: str, chunk: int = APEX_CHUNK) -> str:
    """An Apex expression whose value is `text`: escaped single-quoted pieces joined with +, so no one literal is huge.

    The text is cut before escaping, so an escape pair is never split across two pieces."""
    pieces = [text[i:i + chunk] for i in range(0, len(text), chunk)] or [""]
    escape = lambda s: s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r")
    return "\n    + ".join(f"'{escape(p)}'" for p in pieces)


def create_code(component_json: dict, namespace_prefix: str = "FlowToolKit.") -> str:
    """Anonymous Apex that creates or updates one record component and prints its Id."""
    body = apex_string(json.dumps(component_json, ensure_ascii=True))
    return (f"String componentJson = {body};\n"
            f"Id componentId = {namespace_prefix}FormComponentImport.createRecordComponent(componentJson);\n"
            "System.debug(LoggingLevel.ERROR, 'COMPONENT_ID=' + componentId);\n")


def import_available(org) -> bool:
    """FormComponentImport is in Flow Tool Kit 5.3 and later; an older org cannot create record components."""
    try:
        return bool(org.query("SELECT Id FROM ApexClass WHERE NamespacePrefix = 'FlowToolKit' AND Name = 'FormComponentImport'"))
    except Exception:  # noqa: BLE001 - an org that refuses the read is tried, and the call's own error is reported
        return True


def component_rows(org, names) -> list[dict]:
    names = sorted({n[:-3] if n.endswith("_v0") else n for n in names if n})
    if not names:
        return []
    return org.query(f"SELECT Id, {N}QualifiedApiName__c, {N}FormConfigJSON__c, {N}Version__c, {N}ObjectApiName__c, {N}Active__c, RecordType.DeveloperName "
                     f"FROM {N}Form_Component__c WHERE {N}QualifiedApiName__c IN ({quoted(names)})")


def component_kinds(org, names) -> dict:
    """{name: ("record" | "metadata", record Id or None)} for the components that exist in the org.

    A metadata component has a row per version; one Record_Component row makes the name a record component."""
    kinds: dict = {}
    for row in component_rows(org, names):
        name = row.get(N + "QualifiedApiName__c")
        if (row.get("RecordType") or {}).get("DeveloperName") == RECORD:
            kinds[name] = ("record", row["Id"])
        else:
            kinds.setdefault(name, ("metadata", None))
    rest = sorted({n.removesuffix("_v0") for n in names if n} - set(kinds))
    if rest:  # a form the package ships, or one deployed as metadata, may have no Form Component record (issue 674)
        for row in org.query(f"SELECT QualifiedApiName FROM {N}Form__mdt WHERE QualifiedApiName IN ({quoted(rest)})"):
            kinds.setdefault(row["QualifiedApiName"], ("metadata", None))
    return kinds


def _metadata_rows(org, names) -> dict:
    """{name: [(a field, its stored settings, whether it has to be answered)]} of the metadata components among these, in the form's order."""
    names = sorted({n.removesuffix("_v0") for n in names if n})
    out: dict = {}
    if not names:
        return out
    form, field = N + "Form__r", N + "fieldName__r"
    for row in org.query(f"SELECT {form}.QualifiedApiName, {field}.QualifiedApiName, {N}required__c, {N}Delete__c, {N}config__c FROM {N}Form_Field__mdt "
                         f"WHERE {form}.QualifiedApiName IN ({quoted(names)}) ORDER BY {N}position__c"):
        name, api = ((row.get(x) or {}).get("QualifiedApiName") or row.get(x + ".QualifiedApiName") for x in (form, field))
        try:
            config = json.loads(row.get(N + "config__c") or "{}")
        except ValueError:
            config = {}
        if not name or row.get(N + "Delete__c"):
            continue
        asked = out.setdefault(name, [])  # known, even when every field is hidden plumbing
        if api and api != "Id":
            asked.append((api, config, bool(row.get(N + "required__c"))))
    return out


def metadata_fields(org, names) -> dict:
    """{name: [{"field", "label" (None when it shows the field's own), "required", "width" (reusedcomponent.width)}]} of the metadata components among these, as
    the org has them now: what a reused component really asks (issue 674). A record component is not in this read."""
    return {name: [{"field": api, "label": config.get(N + "customLabel__c") or None, "required": required, "width": reusedcomponent.width(config)} for api, config, required in rows]
            for name, rows in _metadata_rows(org, names).items()}


def metadata_designs(org, names) -> dict:
    """{name: {"fields": [each question's settings]}} of the metadata components among these, from the same read, to be compared question by question."""
    return {name: {N + "sections__r": [{N + "fields__r": [{**config, N + "fieldName__c": api, N + "required__c": required} for api, config, required in rows]}]}
            for name, rows in _metadata_rows(org, names).items() if rows}


def inactive(org, names) -> list[str]:
    """The record components among these that are not active: the form cannot draw one for a guest ("Form Name is Not
    Valid", Form Load Error), because a guest sharing rule shares only active components."""
    return sorted({row[N + "QualifiedApiName__c"] for row in component_rows(org, names)
                   if (row.get("RecordType") or {}).get("DeveloperName") == RECORD and row.get(N + "Active__c") is False})


def design_row(rows: list[dict]) -> dict | None:
    """The one of a component's rows that says what it asks now: its newest version that holds a design, the record's own before any other. An older one is never
    looked at for what the newest left out: that was removed."""
    return newest([r for r in rows if r.get(N + "FormConfigJSON__c")])


def newest(rows: list[dict]) -> dict | None:
    return max(rows, default=None, key=lambda r: ((r.get("RecordType") or {}).get("DeveloperName") == RECORD, float(r.get(N + "Version__c") or 0)))


def component_design(org, name: str) -> dict | None:
    """The stored design of an existing component (design_row), as the JSON root Form Builder keeps, or None."""
    row = design_row(component_rows(org, [name]))
    if not row:
        return None
    try:
        return json.loads(row[N + "FormConfigJSON__c"])
    except ValueError:
        return None


def logic_count(config_json: str | None) -> int:
    """Rules in a stored component JSON (FormConfigJSON__c), whatever the key prefix."""
    try:
        root = json.loads(config_json or "{}")
    except ValueError:
        return 0
    return sum(len(v or []) for k, v in root.items() if k.endswith("conditionalLogic__r") and isinstance(v, list))


def create_components(org, specs: list[dict], namespace_prefix: str = "FlowToolKit.") -> dict:
    """Create or update each record component in order; stop at the first failure with the package's message.

    specs: [{"name", "json"}]. Returns {name: {"id", "rules"}} read back from the org after the calls, so nothing depends
    on parsing the debug log. Raises RuntimeError naming the component and the package's error text."""
    for spec in specs:
        try:
            org.apex(create_code(spec["json"], namespace_prefix))
        except Exception as error:  # the Org raises BuildError; this module stays free of buildtemplate imports
            raise RuntimeError(f"Form Component {spec['name']} was not created, so no template was changed. {error}") from error
    if not specs:
        return {}
    names = [s["name"] for s in specs]
    rows = [r for r in component_rows(org, names) if (r.get("RecordType") or {}).get("DeveloperName") == RECORD]
    found = {r[N + "QualifiedApiName__c"]: r for r in rows}
    missing = [n for n in names if n not in found]
    if missing:
        raise RuntimeError(f"Form Components not found after the create call: {missing}; no template was changed.")
    return {n: {"id": found[n]["Id"], "rules": logic_count(found[n].get(N + "FormConfigJSON__c"))} for n in names}


def import_file_text(component_json: dict) -> str:
    """The JSON to paste into the Form Component Import button, where no Apex can run."""
    return json.dumps(component_json, indent=2, ensure_ascii=False)

