"""FormAssembly source adapter.

Three exports, none optional, each carrying something the others do not:

    aliases.html    the resolver - section paths, field ids, and every option id
                    with its label. Nothing else can resolve an option id, and
                    both connector formulas and form conditions reference option
                    ids directly.
    form.html       the rendered form - section tree, input types, validation,
                    dependent picklists, conditional logic, images, and any
                    custom injected JavaScript.
    connector.html  the Salesforce connector - object graph, execution order,
                    matching predicates, skip conditions, field mappings, and
                    connector-level options. This is the migration spec.

Usage::

    from formmigrate.sources.formassembly import adapter
    document = adapter.build_from_files("_forms/formassembly-1234567/",
                                        form_id="1234567", connector_id="7654321")

Assemble the three FormAssembly exports into the shared IR.

FormAssembly is the richest source this skill reads: it is the only common
platform that publishes its Salesforce connector, and the connector is not an
obstacle - **it is the specification**, carrying the object graph, execution
order, matching predicates, skip conditions, and field mappings.

That makes it the reference adapter. A new source implements the same
``build(...) -> dict`` shape; the parts it cannot supply it declares in
``coverage`` rather than leaving silently empty.
"""

from __future__ import annotations

import re

from ... import ir


def build(
    alias_export,
    form_model,
    connector_model=None,
    form_id: str = "",
    connector_id: str = "",
    form_name: str = "",
    source_url: str = "",
) -> dict:
    """Combine the parsed FormAssembly inputs into one IR document.

    ``connector_model`` is optional only because a form is occasionally exported
    before its connector is available. When it is absent the connector aspect is
    declared ``not_captured`` - an acknowledged hole - never ``none_exist``,
    because a FormAssembly form that writes to Salesforce definitely has one.
    """
    document = ir.new_document(
        platform="formassembly",
        form_id=form_id,
        connector_id=connector_id,
        form_name=form_name,
        source_url=source_url,
        coverage={
            "structure": "parsed",
            "fields": "parsed",
            "options": "parsed",
            "validation": "parsed",
            "conditions": "parsed",
            "connector": "parsed" if connector_model is not None else "not_captured",
            "images": "parsed",
            "custom_scripts": "parsed",
        },
    )

    document["form"]["section_paths"] = list(alias_export.section_paths)
    document["fields"] = _build_fields(alias_export, form_model)
    if connector_model is None:  # a connector names its sources by label, a blank one included
        _name_unlabelled(document["fields"], form_model)
    document["structure"] = _build_structure(form_model)
    document["conditions"] = _build_conditions(form_model)
    # A matrix of statements under one row of answer columns is one Likert matrix, each statement still its own question
    for matrix in form_model.matrices:
        ir.mark_likert(document, matrix["id"], matrix["rows"], matrix["columns"], parent_id=matrix["section"])
    document["dependent_picklists"] = form_model.dependent_picklists()
    # Every htmlSection text block with its tfa_ id, so each one stays on the rebuilt form.
    document["form"]["content_blocks"] = [
        {"id": block["id"], "section": block["section"], "title": "", "text": block["text"],
         **({"links": block["links"]} if block.get("links") else {})}
        for block in form_model.text_blocks
    ]
    # form-design holds every one of these to the plan: kept, or named with its reason (issue 656)
    document["form"]["seen_text"] = _seen_text(document, form_model)
    # The same list the PDF read writes (issue 652): words the page shows that no question, section or page of the form holds
    if form_model.outside_text:
        document["form"]["left_out_text"] = [
            {"text": text, "reason": "a code block beside the form shows it (such as a payment provider's seal), never the form itself"}
            for text in dict.fromkeys(form_model.outside_text)]
    if form_model.save_and_resume:
        document["form"]["save_and_resume"] = True
    document["images"] = list(form_model.images)
    document["custom_scripts"] = [
        {"index": index, "length": len(body), "body": body}
        for index, body in enumerate(form_model.custom_scripts)
    ]
    if connector_model is not None:
        document["connector"] = _build_connector(connector_model, alias_export)

    mismatches = price_mismatches(document["fields"])
    if mismatches:
        document["form"]["price_mismatches"] = mismatches
    document["findings"] = _collect_findings(alias_export, form_model, connector_model, mismatches)

    # finalize resolves condition references and derives branch analysis against
    # the alias export, which is the only thing that can turn a tfa_ id into a
    # business label.
    return ir.finalize(document, resolver=alias_export)


def _build_fields(alias_export, form_model) -> list[dict]:
    """One entry per form field, with options and whatever the form declares."""
    entries = []
    for alias_id, field in alias_export.fields.items():
        rendered = form_model.inputs.get(alias_id)
        entries.append(
            {
                "id": alias_id,
                "label": field.label,
                "section_path": field.section_path,
                "section_id": rendered.section_id if rendered else None,
                # A question in a hidden section holds a value nobody filling in the form sees (issue 656): no question
                "input_type": ("hidden" if rendered.hidden else rendered.input_type) if rendered else None,
                "tag": rendered.tag if rendered else None,
                "required": rendered.required if rendered else None,
                "validation": rendered.validation if rendered else [],
                "default_value": rendered.default_value if rendered else None,
                "present_in_rendered_form": rendered is not None,
                "calculation": rendered.calculation if rendered else None,
                "variable": rendered.variable if rendered else None,
                "options": [
                    {"id": option.alias_id, "label": option.label, **_choice_value(form_model, option),
                     **({"links": form_model.label_links[option.alias_id]} if form_model.label_links.get(option.alias_id) else {})}
                    for option in field.options
                ],
                **({"read_only": True} if rendered and rendered.read_only and not rendered.hidden else {}),
                **({"links": form_model.label_links[alias_id]} if form_model.label_links.get(alias_id) else {}),
                # The field's custom validation (fieldformat): the pattern the rebuilt field checks
                **({"format": rendered.format} if rendered and rendered.format else {}),
                # Check boxes under one question: pick several, never one
                **({"multiple": True} if _boxes(form_model, field) else {}),
            }
        )
    return entries


def _name_unlabelled(fields: list[dict], form_model) -> None:
    """A choice question with no label of its own is read by the words beside it (issue 656): one box by its own words
    ("Hispanic"), several choices by their section's title, when no other question there lacks one. Blank, it was dropped."""
    blank = [f for f in fields if not (f["label"] or "").strip() and f["options"] and f["input_type"] != "hidden"]
    for entry in blank:
        if len(entry["options"]) == 1:
            entry.update(label=entry["options"][0]["label"], label_source="choice")
            continue
        node = form_model.sections.get(entry["section_id"])
        while node is not None and not node.label:
            node = form_model.sections.get(node.parent_id)
        if node is not None and not node.page and sum(f["section_id"] == entry["section_id"] and len(f["options"]) > 1 for f in blank) == 1:
            entry.update(label=node.label, label_source="section_heading")


def _choice_value(form_model, option) -> dict:
    """What a choice counts as in the form's own calculations, when the page says it."""
    value = getattr(form_model.inputs.get(option.alias_id), "choice_value", None)
    return {"calc_value": value} if value else {}


_PRICE = re.compile(r"\$\s*(\d[\d,]*(?:\.\d+)?)")


def price_mismatches(fields: list[dict]) -> list[dict]:
    """Each choice whose printed price is not what the form counts it as ("Yellow ($15.00)" counted as 12.00): ``[{"source_id",
    "label", "choice", "printed", "counted"}]``. Which one is right is the organization's to say, never copied in silence."""
    out = []
    for entry in fields:
        for option in entry.get("options") or []:
            printed = _PRICE.findall(str(option.get("label") or ""))
            try:
                counted = float(option["calc_value"])
                price = float(printed[0].replace(",", "")) if len(printed) == 1 else None
            except (KeyError, ValueError):
                continue
            if price is not None and price != counted:
                out.append({"source_id": entry["id"], "label": entry["label"], "choice": option["label"],
                            "printed": f"${price:,.2f}", "counted": f"${counted:,.2f}"})
    return out


def _seen_text(document: dict, form_model) -> list[dict]:
    """The words a person reads on the page beside its questions: each page's and section's title, each text, and the words
    beside a single box ("Yes, I agree"), which a yes or no question has no list to show: ``[{"kind", "id", "text"}]``."""
    out = []
    for section in form_model.sections.values():
        if section.label and not section.hidden:
            out.append({"kind": "page title" if section.page else "section title", "id": section.element_id, "text": section.label})
    out += [{"kind": "text", "id": b["id"], "text": b["text"]} for b in document["form"]["content_blocks"]]
    for entry in document["fields"]:
        if entry["input_type"] == "hidden":
            continue
        if len(entry["options"]) == 1 and entry["tag"] != "select" and entry["options"][0]["label"]:
            out.append({"kind": "choice", "id": entry["id"], "text": entry["options"][0]["label"]})
        for words in (entry, *entry["options"]):  # a link in a choice's own words too (issue 670)
            out += [{"kind": "link", "id": entry["id"], "text": link["text"], "url": link["url"]} for link in words.get("links") or []]
    return out


def _boxes(form_model, field) -> bool:
    """True when a question's choices are check boxes (two or more), so the respondent picks several."""
    kinds = [getattr(form_model.inputs.get(option.alias_id), "input_type", None) for option in field.options]
    return len(kinds) > 1 and all(kind == "checkbox" for kind in kinds)


def _build_structure(form_model) -> list[dict]:
    """Section tree, in document order, with layout preserved, in the keys every reader writes (the PDF reader's too):
    ``tag`` "page" for each page of the form (``label`` its own legend, else "Page N"), "section" for a section with a
    legend (``label`` the legend), and "group" for a layout group the respondent sees no title on (no ``label``: a
    reader takes the title from the section above it, never the id). ``element`` keeps the HTML tag."""
    nodes, pages = [], 0
    for section in form_model.sections.values():
        if section.page:
            pages += 1
        tag = "page" if section.page else "section" if section.label else "group"
        label = section.label or (f"Page {pages}" if section.page else None)
        nodes.append({
            "id": section.element_id,
            "tag": tag,
            **({"label": label} if label else {}),
            "element": section.tag,
            "layout": section.layout,
            "parent_id": section.parent_id,
            "has_condition": section.condition is not None,
            "repeat": section.repeat,
            "repeat_label": section.repeat_label,
            # A one-question repeat names the question it repeats.
            **({"repeats_field": section.repeats_field} if section.repeats_field else {}),
        })
    return nodes


def _build_conditions(form_model) -> list[dict]:
    """Every conditional rule and its tree.

    References, unresolved references, and the readable rendering are filled in
    by ``ir.finalize``, so every source resolves them the same way.
    """
    return [
        {
            "element_id": rule.element_id,
            "governs": rule.governs,
            "tag": rule.tag,
            "expression": rule.expression,
            "tree": rule.tree,
            "references": [],
            "unresolved_references": [],
        }
        for rule in form_model.conditional_rules()
    ]


def _build_connector(connector_model, alias_export) -> dict:
    """Connector nodes in execution order, plus options and declared fields."""
    nodes = []
    for node in connector_model.ordered_nodes():
        nodes.append(
            {
                "node_id": node.node_id,
                "order_path": node.order_path,
                "action": node.action,
                "sobject": node.sobject,
                "parent_node_id": node.parent_node_id,
                "comment": node.comment,
                "skip_if": node.skip_if,
                "skip_if_tokens": ir.resolve_tokens(node.skip_if, alias_export),
                "lookup": _build_lookup(node.lookup),
                "mappings": [
                    {
                        "target_field_label": mapping.target_field_label,
                        "source_kind": mapping.source_kind,
                        "source_value": mapping.source_value,
                        "source_node_path": mapping.source_node_path,
                        "formula_tokens": ir.resolve_tokens(
                            mapping.source_value, alias_export
                        )
                        if mapping.source_kind == "formula"
                        else [],
                    }
                    for mapping in node.mappings
                ],
            }
        )

    return {
        "nodes": nodes,
        "options": dict(connector_model.options),
        "declared_target_fields": list(connector_model.declared_target_fields),
        "branches": [],
    }


def _build_lookup(lookup) -> dict | None:
    if lookup is None:
        return None
    return {
        "number": lookup.number,
        "on_no_match": lookup.on_no_match,
        "on_one_match": lookup.on_one_match,
        "on_multiple_matches": lookup.on_multiple_matches,
        "predicate": _predicate_to_dict(lookup.predicate),
    }


def _predicate_to_dict(predicate) -> dict | None:
    if predicate is None:
        return None
    if predicate.is_group:
        return {
            "operator": predicate.operator,
            "operands": [_predicate_to_dict(child) for child in predicate.operands],
        }
    return {
        "left_field": predicate.left_field,
        "comparison": predicate.comparison,
        "right_kind": predicate.right_kind,
        "right_value": predicate.right_value,
    }


def _collect_findings(alias_export, form_model, connector_model, mismatches=()) -> list[dict]:
    """All findings, tagged by which input produced them."""
    findings = []
    sources = [("aliases", alias_export.findings), ("form", form_model.findings)]
    if connector_model is not None:
        sources.append(("connector", connector_model.findings))
    else:
        findings.append(
            {
                "source": "adapter",
                "message": "No connector export supplied. The object graph, "
                "matching rules and field mappings are UNKNOWN, not absent - "
                "the Field Plan cannot propose targets without it.",
            }
        )
    for source, items in sources:
        findings.extend({"source": source, "message": message} for message in items)
    findings.extend({"source": "price", "message": f"“{m['choice']}” counts as {m['counted']} in the form's calculation: ask "
                     "which amount is charged; never copy either without asking."} for m in mismatches)
    return findings


def build_from_files(
    directory: str,
    form_id: str = "",
    connector_id: str = "",
    form_name: str = "",
    source_url: str = "",
) -> dict:
    """Parse ``aliases.html``, ``form.html`` and ``connector.html`` from a folder.

    Public-only path: with no ``aliases.html`` (a prospect's public form, no account access), the aliases are built
    from the rendered page itself (``page_aliases``), and the IR's findings say so. The connector is then
    ``not_captured``: unknown, never absent."""
    import os

    from . import aliases as aliases_module
    from . import connector as connector_module
    from . import form as form_module
    from . import page_aliases

    connector_path = os.path.join(directory, "connector.html")
    aliases_path = os.path.join(directory, "aliases.html")
    form_path = os.path.join(directory, "form.html")
    return build(
        aliases_module.parse_file(aliases_path) if os.path.exists(aliases_path) else page_aliases.parse_file(form_path),
        form_module.parse_file(form_path),
        connector_module.parse_file(connector_path)
        if os.path.exists(connector_path)
        else None,
        form_id=form_id,
        connector_id=connector_id,
        form_name=form_name,
        source_url=source_url,
    )
