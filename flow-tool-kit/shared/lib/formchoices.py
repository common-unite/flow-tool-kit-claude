"""Form Builder JSON from choices: the only way the plugin writes a form component, a template section's form or a header.

The model (or a skill's script) gives only the choices: the component's name, label, object and description, its
sections (type, title, settings), each section's fields (field, type, label, required, read only, widths, display
settings, rule) and the rules (label, AND / OR / custom logic, display, conditions). The Python Form Builder
(formbuilder.py) makes every key, name and default, action by action, exactly as the Flow Tool Kit Form Builder does:

    from formchoices import build_component
    form = build_component({
        "name": "RCG_VA7k2m_contact", "label": "Contact details", "object": "Contact",
        "description": "Collects the person's name and email.", "category": "Component(s)",
        "sections": [{"type": "input", "title": "Your details",
                      "fields": [{"field": "FirstName", "type": "string", "label": "First name", "required": True},
                                 {"field": "Email", "type": "email", "widths": ["6", "12", "12"], "rule": "has_name"}]}],
        "rules": [{"key": "has_name", "label": "Show email", "conditions": [
            {"field": "FirstName", "type": "string", "operator": "NOTBLANK"}]}]})

    python3 formchoices.py <choices.json> [--out <component.json>]

What comes out is what the Form Builder hands its save: every key by its original API name (FlowToolKit__...), the
defaults written explicitly (false, "", null and "SHOW" included), the display keys (sectionClass, fieldClass, large...),
a field's fieldName__c as Object.Field with its describe in fieldName__r, and names from the form's tag:
<tag>_FS / _FF<position> / _FL / _FC<count> + base-25 clock + counter (+ the user Id's tail). config__c is never written,
and no key is dropped because a metadata type lacks it. The clock is fixed per component name, so a rebuild gives the
same names.

Choices the builder does not make on its own:

- the component's name (the Form Builder makes one from the object; the plugin names it for its purpose), its
  ObjectApiName__c, and form settings by their API names ("form": {"Submission_Field_Map__c": ...});
- a never-saved piece the builder marks deleted is left out: the save skips Delete__c pieces, the import has no delete;
- a plain checkbox is never required: Salesforce never requires a boolean, so required is only a display choice, kept
  only when booleanType__c shows it as something else than a checkbox (picklist, radio, radiobuttons, attestation).
  The dropped flag is named in `notes`.

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cardstop  # noqa: E402  no component asks for a card's details (issue 743)
import rulelogic  # noqa: E402  the logic of a rule that mixes "and" and "or", as the package reads it (issue 830)
from formbuilder import FormBuilder, UNDEFINED, USER_VALIDATIONS, _clone  # noqa: E402

__all__ = ["build_component", "extend_component", "copy_component", "choice_from_field", "with_namespace", "field_name", "package_key", "plain_checkbox", "ChoiceError",
           "SECTION_ACTIONS"]

NS = "FlowToolKit__"
STAR = "*__"
CLOCK_START = 1_700_000_000_000  # milliseconds: a clock in late 2023, so a name reads like one the Form Builder made
CLOCK_SPAN = 100_000_000_000
# Insert New Section's types, by action and by the sectionType__c they make
SECTION_ACTIONS = {"inputSection": "input", "addressSection": "address", "likertSection": "likert", "formComponent": "formComponent",
                   "imageSection": "image", "richTextSection": "richText", "accordionSection": "accordion",
                   "carouselSection": "carousel", "flowScreen": "flowScreen", "lwcSection": "lwcSection",
                   "dividerSection": "divider", "illustrationSection": "illustration", "bannerSection": "banner",
                   "recordCardSection": "recordCard", "tableSection": "table"}
PLAIN_BOOLEAN = {None, "", "default", "checkbox", "standard"}
FIELD_KEYS = {"field", "type", "label", "required", "read_only", "widths", "settings", "rule", "schema_label"}
SECTION_KEYS = {"type", "title", "settings", "fields", "rule", "frame"}
RULE_KEYS = {"key", "label", "type", "custom", "display", "conditions"}
FORM_KEYS = {"name", "label", "object", "type", "description", "category", "folder", "tags", "form", "sections", "rules"}


class ChoiceError(ValueError):
    """A choice the builder cannot make: named, so the model fixes the choice and never the JSON."""


def package_key(key: str) -> str:
    """A setting's API name as the Form Builder writes it: *__x and bare x__c become FlowToolKit__x; display keys
    (isInputSection, sectionClass) and Label stay as they are."""
    if key.startswith(STAR):
        return NS + key[len(STAR):]
    if key.startswith(NS) or not (key.endswith("__c") or key.endswith("__r")):
        return key
    return NS + key


def field_name(node: dict) -> str:
    """The field a section field or a condition binds, as the package reads it: fieldName__r.QualifiedApiName, else
    fieldName__c without the Form Builder's Object. prefix. Works on *__ and FlowToolKit__ keys alike."""
    ref = next((v for k, v in node.items() if k.endswith("fieldName__r")), None)
    if isinstance(ref, dict) and ref.get("QualifiedApiName"):
        return str(ref["QualifiedApiName"])
    value = next((v for k, v in node.items() if k.endswith("fieldName__c")), None)
    if not isinstance(value, str):
        return ""
    obj = next((v for k, v in node.items() if k.endswith("Object__c") and not k.endswith("Form_Object__c")), None)
    if isinstance(obj, str) and value.startswith(obj + "."):
        return value[len(obj) + 1:]
    return value


def plain_checkbox(data_type, settings: dict | None) -> bool:
    """True for a boolean shown as a checkbox (no booleanType__c, or default / checkbox)."""
    if str(data_type or "").lower() != "boolean":
        return False
    shown = next((v for k, v in (settings or {}).items() if k.endswith("booleanType__c")), None)
    return shown in PLAIN_BOOLEAN


def _object(name: str) -> str:
    name = (name or "").replace(STAR, NS)
    return name


def _field(name: str) -> str:
    return (name or "").replace(STAR, NS)


def _clock(name: str) -> int:
    return CLOCK_START + int(hashlib.sha1(name.encode()).hexdigest(), 16) % CLOCK_SPAN


def _form_object_option(obj: str) -> dict:
    """The builder's object option for an object: the Form Object the package names <namespace>__<object>. Its record
    Id is the org's and is left out; the import resolves the org's own Form Object by the object."""
    developer = obj[len(NS):] if obj.startswith(NS) else obj
    developer = developer[:-3] if developer.endswith("__c") else developer
    label = developer.replace("_", " ")
    return {"value": obj, "label": label, "Label": label, "QualifiedApiName": NS + developer, "FlowToolKit__Object__c": obj,
            "FlowToolKit__Object__r": {"Label": label, "QualifiedApiName": obj, "DeveloperName": developer}}


def _row(name: str, data_type: str | None, label: str | None) -> dict:
    """A field option (getFormFieldOptions' row) for a field the org was not read for: its name, data type and label."""
    plain = name[len(NS):] if name.startswith(NS) else name
    schema = label or (plain[:-3] if plain.endswith("__c") else plain).replace("_", " ")
    kind = (data_type or "string").lower()
    return {"label": f"{schema} ({name} - {kind})", "schemaLabel": schema, "value": name, "type": kind, "required": False,
            "IsCustom": name.endswith("__c")}


def _check_keys(node: dict, allowed: set, where: str) -> None:
    extra = sorted(set(node) - allowed)
    if extra:
        raise ChoiceError(f"{where}: {', '.join(extra)} is not a choice; allowed: {', '.join(sorted(allowed))}")


def _rows(choices: dict, given: list | None) -> list:
    """The field options: the org's rows when given, plus a row for each chosen field they lack whose type the choice
    names. With the org's rows and no type, a field they lack stays unknown, as in the Form Builder (the Id describe)."""
    rows = {r["value"]: r for r in given or [] if isinstance(r, dict) and r.get("value")}
    out = list(rows.values())

    def need(name, data_type, label=None):
        name = _field(name)
        if given is not None and not data_type:
            return
        if name and name not in rows and name not in USER_VALIDATIONS:
            rows[name] = _row(name, data_type, label)
            out.append(rows[name])
    for section in choices.get("sections") or []:
        for f in section.get("fields") or []:
            need(f.get("field"), f.get("type"), f.get("schema_label"))
    for rule in choices.get("rules") or []:
        for c in rule.get("conditions") or []:
            need(c.get("field"), c.get("type"))
    return out


def _live(items: list) -> list:
    return [i for i in items or [] if i.get("FlowToolKit__Delete__c") is not True]


def _drop_unsaved_deletes(form: dict) -> None:
    form["FlowToolKit__sections__r"] = [s for s in form.get("FlowToolKit__sections__r") or []
                                        if s.get("Id") or s.get("FlowToolKit__Delete__c") is not True]
    for section in form["FlowToolKit__sections__r"]:
        section["FlowToolKit__fields__r"] = [f for f in section.get("FlowToolKit__fields__r") or []
                                             if f.get("Id") or f.get("FlowToolKit__Delete__c") is not True]
    for rule in form.get("FlowToolKit__conditionalLogic__r") or []:
        rule["FlowToolKit__conditions__r"] = [c for c in rule.get("FlowToolKit__conditions__r") or []
                                              if c.get("Id") or c.get("FlowToolKit__Delete__c") is not True]


def build_component(choices: dict, field_options: list | None = None, user_id: str = "", clock: int | None = None,
                    notes: list | None = None, base: dict | None = None, flow_definitions: list | None = None,
                    default_question_types: dict | None = None) -> dict:
    """The component the choices describe, made by the Python Form Builder's actions.

    field_options  the object's field rows (Utilities.getFormFieldOptions) when the org was read; a field without a
                   row gets one from its choice (field, type, schema_label)
    user_id        the running user's Id: its tail completes each 40-character name, as in the Form Builder
    clock          the session clock in milliseconds; by default fixed by the component's name
    notes          a list that receives each choice the builder did not take, in words
    base           a saved component to open (load_form) and add to, instead of a new form: a section choice with a
                   `name` is that section of it; its own pieces are kept as they are
    flow_definitions, default_question_types   what the Form Builder reads from the org for a Flow Screen section and for
                   a Form Submission field's Question Type, when known
    """
    _check_keys(choices, FORM_KEYS, "component")
    name = choices.get("name") or (base or {}).get("QualifiedApiName")
    if not name:
        raise ChoiceError("component: name is required (the component's API name, for its purpose)")
    obj = _object(choices.get("object") or "")
    if not obj and base:
        obj = _object(base.get("FlowToolKit__ObjectApiName__c") or ((base.get("FlowToolKit__Form_Object__r") or {})
                                                                       .get("FlowToolKit__Object__r") or {}).get("QualifiedApiName") or "")
    if not obj:
        raise ChoiceError("component: object is required (the object its fields belong to)")
    table = (choices.get("type") or (base or {}).get("FlowToolKit__type__c") or "form") == "table"
    notes = notes if notes is not None else []
    builder = FormBuilder(user_id=user_id, object_api_name=obj, clock=_clock(name) if clock is None else clock,
                          field_options=_rows(choices, field_options), object_options=[_form_object_option(obj)],
                          table_builder=table, flow_definitions=flow_definitions, default_question_types=default_question_types)
    if base is not None:
        builder.load_form(base)
        for rule in builder.form.get("FlowToolKit__conditionalLogic__r") or []:
            rulelogic.numbered(rule, from_one=True)
        builder.form.setdefault("FlowToolKit__conditionalLogic__r", [])
    else:
        builder.new_form()
        builder.form["FlowToolKit__conditionalLogic__r"] = []
        builder.form["FlowToolKit__ObjectApiName__c"] = obj
        builder.set_form_label(choices.get("label") or name)
        builder.name_form(name)
    if base is not None and choices.get("name") and choices["name"] != base.get("QualifiedApiName"):
        raise ChoiceError("component: an opened component keeps its name; copy it under a new name with extend")
    form = builder.form
    if base is not None and choices.get("label"):
        builder.set_form_label(choices["label"])
    if choices.get("description") is not None:
        builder.set_form_description(choices["description"])
    if choices.get("category") is not None:
        builder.set_category_tag(choices["category"])
    if choices.get("folder") is not None or choices.get("tags") is not None:
        builder.set_filing(choices.get("folder", form.get("FlowToolKit__Folder__c")), choices.get("tags", form.get("FlowToolKit__Tags__c")))
    for key, value in (choices.get("form") or {}).items():
        if package_key(key) in ("FlowToolKit__config__c",):
            raise ChoiceError("component: config__c is never written; the save writes it")
        form[package_key(key)] = value

    assignments: list = []  # (section, field or None, rule key, where): rules are assigned once they exist
    first_default = base is None
    last = _live(form["FlowToolKit__sections__r"])[-1]["QualifiedApiName"] if _live(form["FlowToolKit__sections__r"]) else None
    default_name = last if first_default else None
    for n, spec in enumerate(choices.get("sections") or []):
        where = f"sections[{n}]"
        _check_keys(spec, SECTION_KEYS | {"name"}, where)
        section = _open_section(builder, spec) if base is not None and spec.get("name") else None
        if section is None:
            action = SECTION_ACTIONS.get(spec.get("type") or "", spec.get("type") or ("table" if table else "input"))
            default = builder.section(default_name) if default_name else None
            if default is not None and action == ("table" if table else "input"):
                section = default  # the new form's own section is the first one, as the Form Builder opens it
            else:
                section = builder.add_section(action, after=last)
                if section is None:
                    raise ChoiceError(f"{where}: {spec.get('type')!r} is not a section type")
                if default is not None:  # the first section is another type: the unsaved default section goes
                    form["FlowToolKit__sections__r"].remove(default)
                    builder._sort_sections(form["FlowToolKit__sections__r"], True)
            default_name = None
        sname = section["QualifiedApiName"]
        last = sname
        if spec.get("title") is not None:
            builder.set_section_parameter(sname, "FlowToolKit__title__c", spec["title"])
        frame = spec.get("frame") or next((v for k, v in (spec.get("settings") or {}).items() if k.endswith("sectionTheme__c")), None)
        for key, value in (spec.get("settings") or {}).items():
            key = package_key(key)
            if key == "FlowToolKit__config__c":
                raise ChoiceError(f"{where}: config__c is never written; the save writes it")
            if key != "FlowToolKit__sectionTheme__c":
                builder.set_section_parameter(sname, key, value)
        if frame:
            builder.set_section_frame(sname, frame)
        _section_fields(builder, section, spec.get("fields") or [], assignments, where, notes)
        if spec.get("rule"):
            assignments.append((sname, None, spec["rule"], where))
    rules = {}
    for n, rule in enumerate(choices.get("rules") or []):
        rules[rule.get("key") or f"rule{n + 1}"] = _add_rule(builder, rule, f"rules[{n}]")
    for sname, fname, key, where in assignments:
        if fname is None:
            builder.assign_section_rule(sname, _rule_name(rules, key, where))
        else:
            builder.assign_field_rule(sname, fname, _rule_name(rules, key, where))
    builder.conditions()
    out = builder.to_json()
    _drop_unsaved_deletes(out)
    for rule in out.get("FlowToolKit__conditionalLogic__r") or []:
        rulelogic.numbered(rule)
    return out


def _open_section(builder: FormBuilder, spec: dict) -> dict | None:
    found = builder.section(spec["name"])
    if found is None:
        raise ChoiceError(f"section {spec['name']}: the opened component has no such section")
    return found


def _rule_name(rules: dict, key: str, where: str) -> str:
    if key not in rules:
        raise ChoiceError(f"{where}: rule {key!r} is not one of the component's rules ({', '.join(rules) or 'none'})")
    return rules[key]


def _section_fields(builder: FormBuilder, section: dict, specs: list, assignments: list, where: str, notes: list) -> None:
    sname = section["QualifiedApiName"]
    for i, spec in enumerate(specs):
        _check_keys(spec, FIELD_KEYS, f"{where}.fields[{i}]")
        if not spec.get("field"):
            raise ChoiceError(f"{where}.fields[{i}]: field is required (the field's API name)")
    wanted = [_field(s["field"]) for s in specs]
    if len(set(wanted)) != len(wanted):
        raise ChoiceError(f"{where}: a field is listed twice; a section binds each field once")
    if not specs:
        return
    if section.get("FlowToolKit__sectionType__c") == "addressSection":
        _address_fields(builder, section, wanted, where)
    else:
        existing = [field_name(f) for f in _live(section.get("FlowToolKit__fields__r"))]
        builder.set_section_fields(sname, existing + [w for w in wanted if w not in existing])
    by_field = {field_name(f): f for f in _live(section.get("FlowToolKit__fields__r"))}
    for i, spec in enumerate(specs):
        record = by_field[_field(spec["field"])]
        fname = record["QualifiedApiName"]
        settings = {package_key(k): v for k, v in (spec.get("settings") or {}).items()}
        if "FlowToolKit__config__c" in settings:
            raise ChoiceError(f"{where}.fields[{i}]: config__c is never written; the save writes it")
        if spec.get("label") is not None:
            settings.setdefault("FlowToolKit__customLabel__c", spec["label"])
        for key, value in settings.items():  # as the field editor sends them: a toggle as it is, a blank input as null
            if isinstance(value, bool):
                builder.toggle_field(sname, fname, key, value)
            elif isinstance(value, str):
                builder.edit_field(sname, fname, key, value)
            else:
                builder.set_field_parameter(sname, fname, key, value)
        for key, value in zip(("FlowToolKit__widthLarge__c", "FlowToolKit__widthMedium__c", "FlowToolKit__widthSmall__c"),
                              spec.get("widths") or []):
            builder.edit_field(sname, fname, key, str(value))
        data_type = spec.get("type") or (record.get("FlowToolKit__fieldName__r") or {}).get("DataType")
        if spec.get("required") is not None:
            required = bool(spec["required"])
            if required and plain_checkbox(data_type, settings):
                notes.append(f"{where}: {spec['field']} is a checkbox, so it is not marked required (Salesforce never requires a "
                             "boolean; show it as a picklist, radio or attestation to ask for an answer)")
                required = False
            builder.toggle_field(sname, fname, "FlowToolKit__required__c", required)
        if spec.get("read_only") is not None:
            builder.toggle_field(sname, fname, "FlowToolKit__readOnly__c", bool(spec["read_only"]))
        if spec.get("rule"):
            assignments.append((sname, fname, spec["rule"], f"{where}.fields[{i}]"))


def _address_fields(builder: FormBuilder, section: dict, wanted: list, where: str) -> None:
    """An address section comes with its six parts (getNewAddressSection); each part the choices name another field for
    is pointed at it with Change Field, as a Form Builder user does. The parts follow the order Address, Street, City,
    State, PostalCode, Country; a part left out is removed."""
    sname = section["QualifiedApiName"]
    parts = _live(section.get("FlowToolKit__fields__r"))
    if len(wanted) > len(parts):
        raise ChoiceError(f"{where}: an address section holds six parts at most (Address, Street, City, State, PostalCode, Country)")
    for part, name in zip(parts, wanted):
        if field_name(part) != name:
            builder.swap_field(sname, part["QualifiedApiName"], name)
    for part in parts[len(wanted):]:
        if field_name(part) in wanted:
            # A new address section on an object with no address of its own puts every part on Id, and Form Builder's remove
            # takes a field by its API name, so it would take the kept Address row too: only this part goes (an address with
            # no Country, issue 632)
            part["FlowToolKit__Delete__c"] = True
        else:
            builder.remove_field(sname, part["QualifiedApiName"])


def _add_rule(builder: FormBuilder, spec: dict, where: str) -> str:
    _check_keys(spec, RULE_KEYS, where)
    conditions = spec.get("conditions") or []
    if not conditions:
        raise ChoiceError(f"{where}: a rule needs at least one condition")
    try:
        spec = rulelogic.written(spec)
    except rulelogic.LogicError as wrong:
        raise ChoiceError(f"{where}: {wrong}") from None
    conditions = spec["conditions"]
    rule = builder.add_rule()
    rname = rule["QualifiedApiName"]
    for _ in conditions[1:]:
        builder.add_condition(rname)
    if spec.get("label"):
        builder.set_rule_parameter(rname, "Label", spec["label"])
    for n, (condition, record) in enumerate(zip(conditions, rule["FlowToolKit__conditions__r"])):
        cname = record["QualifiedApiName"]
        builder.set_condition_field(rname, cname, _field(condition["field"]))
        if condition.get("operator"):
            builder.set_condition_operator(rname, cname, condition["operator"])
        if condition.get("value") is not None:
            value = condition["value"]
            builder.set_condition_value(rname, cname, value if isinstance(value, str) else json.dumps(value).strip('"'))
    builder.conditions()  # the Conditions tab numbers the conditions before the logic reads them
    kind = (spec.get("type") or "AND").upper()
    if kind not in ("AND", "OR", "CUSTOM"):
        raise ChoiceError(f"{where}: type is AND, OR or CUSTOM, not {spec.get('type')!r}")
    if kind != "AND" or spec.get("custom"):
        builder.set_rule_condition_type(rname, "CUSTOM" if spec.get("custom") else kind)
    if spec.get("custom"):
        builder.set_rule_custom_logic(rname, rulelogic.packaged(spec["custom"]))
        if builder.rule(rname).get("formvalidity"):
            raise ChoiceError(f"{where}: {builder.rule(rname)['formvalidity']}")
    if spec.get("display"):
        builder.set_rule_parameter(rname, "FlowToolKit__displayType__c", spec["display"])
    return rname


def with_namespace(node):
    """A component written with the *__ token (an export, a plugin file) in the keys the Form Builder holds: every *__
    key becomes FlowToolKit__; values are left as they are (the package rewrites *__ in values itself)."""
    if isinstance(node, dict):
        return {package_key(k) if k.startswith(STAR) else k: with_namespace(v) for k, v in node.items()}
    if isinstance(node, list):
        return [with_namespace(item) for item in node]
    return node


# a section field's keys that say where it sits, not how it asks: the builder writes them for the field's new place
PLACE_KEYS = {"Id", "_Id", "DeveloperName", "QualifiedApiName", "value", "Label", "hide", "fieldClass", "_displayDisabled", "attributes",
              "position__c", "Form_Section__c", "Form_Section__r", "Form__c", "Form__r", "Object__c", "Object__r", "fieldName__c",
              "fieldName__r", "Delete__c", "conditionalLogic__c", "conditionalLogic__r", "Version__c", "VersionId__c",
              "required__c", "readOnly__c", "widthLarge__c", "widthMedium__c", "widthSmall__c", "config__c", "formvalidity"}


def _local(key: str) -> str:
    for prefix in (STAR, NS):
        if key.startswith(prefix):
            return key[len(prefix):]
    return key


def choice_from_field(node: dict) -> dict:
    """A section field of another component (its JSON) as a field choice, so it is added by the builder like any other:
    its field, required, read only, widths and every setting it carries by its API name."""
    get = lambda name: next((v for k, v in node.items() if _local(k) == name), None)  # noqa: E731
    reference = get("fieldName__r") if isinstance(get("fieldName__r"), dict) else {}
    choice = {"field": field_name(node), "settings": {package_key(k): v for k, v in node.items()
                                                      if _local(k) not in PLACE_KEYS and v not in ("", None)}}  # blank: the builder's own default
    if reference.get("DataType") or reference.get("type"):
        choice["type"] = reference.get("DataType") or reference.get("type")
    if get("required__c") is not None:
        choice["required"] = bool(get("required__c"))
    if get("readOnly__c") is not None:
        choice["read_only"] = bool(get("readOnly__c"))
    widths = [get(k) for k in ("widthLarge__c", "widthMedium__c", "widthSmall__c")]
    if all(w is not None for w in widths):
        choice["widths"] = [str(w) for w in widths]
    return choice


def _opened(original: dict) -> dict:
    """A saved or exported component as the builder opens it: FlowToolKit__ keys, and each field bound in fieldName__r."""
    base = with_namespace(json.loads(json.dumps(original)))
    rules = {r.get("QualifiedApiName") for r in base.get("FlowToolKit__conditionalLogic__r") or []}
    for section in base.get("FlowToolKit__sections__r") or []:
        for piece in [section] + list(section.get("FlowToolKit__fields__r") or []):
            logic = piece.get("FlowToolKit__conditionalLogic__c")
            if logic in rules and not isinstance(piece.get("FlowToolKit__conditionalLogic__r"), dict):
                piece["FlowToolKit__conditionalLogic__r"] = {"QualifiedApiName": logic}  # as a saved form opens, rule attached
        for f in section.get("FlowToolKit__fields__r") or []:
            if not isinstance(f.get("FlowToolKit__fieldName__r"), dict):  # a plugin-written field binds by fieldName__c only
                f["FlowToolKit__fieldName__r"] = {"QualifiedApiName": field_name(f)}
    return base


def copy_component(original: dict, new_name: str, user_id: str = "") -> dict:
    """Clone Form under new_name: every rule, condition, section and field named again from the new form's tag, the
    save's version keys left for the save to write. A copied piece's conditionalLogic__c is pointed at its renamed
    rule, which cloneForm renames only in conditionalLogic__r: the import links a piece to its rule by
    conditionalLogic__c."""
    base = _opened(original)
    obj = _object(base.get("FlowToolKit__ObjectApiName__c") or ((base.get("FlowToolKit__Form_Object__r") or {})
                                                                .get("FlowToolKit__Object__r") or {}).get("QualifiedApiName") or "")
    cloner = FormBuilder(user_id=user_id, object_api_name=obj or None, clock=_clock(new_name))
    cloner.load_form(base)
    copy = cloner.clone_form(new_name)
    renamed = {r["QualifiedApiName"] for r in copy.get("FlowToolKit__conditionalLogic__r") or []}
    for section in copy.get("FlowToolKit__sections__r") or []:
        for piece in [section] + list(section.get("FlowToolKit__fields__r") or []):
            ref = (piece.get("FlowToolKit__conditionalLogic__r") or {}).get("QualifiedApiName")
            if ref:
                piece["FlowToolKit__conditionalLogic__c"] = ref
            elif piece.get("FlowToolKit__conditionalLogic__c") and piece["FlowToolKit__conditionalLogic__c"] not in renamed:
                piece["FlowToolKit__conditionalLogic__c"] = ""

    def drop_versions(node):
        if isinstance(node, dict):
            for key in [k for k in node if _local(k) in ("Version__c", "VersionId__c")]:
                del node[key]
            for value in node.values():
                drop_versions(value)
        elif isinstance(node, list):
            for item in node:
                drop_versions(item)
    copy = _clone(copy)  # the JSON the save receives: undefined keys left out
    drop_versions(copy)
    return copy


def extend_component(original: dict, new_name: str, added: list, label: str | None = None, description: str | None = None,
                     field_options: list | None = None, user_id: str = "", notes: list | None = None) -> dict:
    """The new version an extend answer asks for: copy_component under new_name, then the added fields at the end of its
    last input section. `added` holds field choices (as in build_component), or another component's field JSON, which
    is read as choices (choice_from_field). The original is never changed."""
    import re
    old = original.get("QualifiedApiName") or ""
    if not new_name or not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", new_name) or "__" in new_name or new_name.endswith("_"):
        raise ChoiceError("the new version needs its own API name: letters, digits and single underscores")
    if new_name.lower() == old.lower():
        raise ChoiceError(f"extend builds a new version under its own name; {new_name} is the original. Changing the original "
                          "is 'update the shared component', its own question")
    if not added:
        raise ChoiceError("extend adds at least one field")
    copy = copy_component(original, new_name, user_id)
    inputs = [x for x in _live(copy.get("FlowToolKit__sections__r")) if (x.get("FlowToolKit__sectionType__c") or "inputSection") == "inputSection"]
    if not inputs:
        raise ChoiceError(f"{old} has no input section to add fields to")
    target = inputs[-1]
    have = {field_name(f) for f in _live(target.get("FlowToolKit__fields__r"))}
    choices = [a if "field" in a else choice_from_field(a) for a in added]
    new, seen = [], set(have)
    for choice in choices:
        name = _field(choice.get("field") or "")
        if name and name not in seen:
            seen.add(name)
            new.append(choice)
    if not new:
        raise ChoiceError("every added field is already on the component; reuse it instead")
    words = ", ".join(str(a.get("label") or (a.get("settings") or {}).get("FlowToolKit__customLabel__c") or a.get("field")) for a in new)
    original_label = original.get("Label") or old
    copy["FlowToolKit__Active__c"] = True  # the new version is this form's, whatever the original is
    return build_component({"label": label or f"{original_label} with {words}",
                            "description": description if description is not None else (
                                f"A version of {original_label} with {words} added. The original component is unchanged, so "
                                "the templates that use it keep it."),
                            "sections": [{"name": target["QualifiedApiName"], "fields": new}]},
                           field_options=field_options, user_id=user_id, clock=_clock(new_name) + 1, notes=notes, base=copy)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build a Form Builder component from its choices, through the Python Form Builder")
    parser.add_argument("choices", help="the choices JSON (name, label, object, description, sections, rules)")
    parser.add_argument("--fields", help="the object's field rows (Utilities.getFormFieldOptions) as JSON, when the org was read")
    parser.add_argument("--user-id", default="", help="the running user's Id, whose tail completes each name")
    parser.add_argument("--out", help="write the component JSON here (else it is printed)")
    args = parser.parse_args(argv)
    choices = json.loads(pathlib.Path(args.choices).read_text())
    rows = json.loads(pathlib.Path(args.fields).read_text()) if args.fields else None
    notes: list = []
    try:
        component = build_component(choices, field_options=rows, user_id=args.user_id, notes=notes)
    except ChoiceError as error:
        print(f"formchoices: {error}", file=sys.stderr)
        return 1
    if found := cardstop.problems(component):
        print("formchoices: " + "; ".join(found), file=sys.stderr)
        return 1
    text = json.dumps(component, indent=2, ensure_ascii=False)
    if args.out:
        pathlib.Path(args.out).write_text(text + "\n")
        print(f"formchoices: wrote {args.out}")
    else:
        print(text)
    for note in notes:
        print(f"note: {note}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
