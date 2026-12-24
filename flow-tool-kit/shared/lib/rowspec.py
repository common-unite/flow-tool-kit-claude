"""A page's repeating rows as the spec repeater.py checks: everything its check reads of a drawn section (issue 726).

The design checks the rows with it and the build asks whether that check still holds. The record's fingerprint covers this whole spec:
the row's questions, whether a row is a person, the look and the settings. With the settings alone in it, a question moved from the
Contact 2 fields to the main person's kept a passing record, and its rows would have converted without the answer.

    spec_of(plan, section)   the spec. A field is its own name with no namespace, so an org that stores one under its prefix changes nothing
    basis(plan, section)     what checked.stamp and checked.problem compare: the section with that spec beside its keys, as `row_spec`

Python 3 standard library only.
"""
from __future__ import annotations

import re

import checked
import originallook
import repeating

ROWS = {"min": "Min__c", "max": "Max__c"}
PERSON = re.compile(r"^(?:Contact\d_)?(?:First_?Name|Last_?Name|Name|Referral_Name)(?:__c)?$")
START_EMPTY = "nothing fills these rows before the person does"


def spec_of(plan: dict, section: dict) -> dict:
    """The drawn section as the spec repeater.py checks."""
    fields = checked.row_questions(section)
    # Said, or told by what the row asks. Rows that convert on a Contact rule are people unless the plan says they are not
    person = section.get("row_is") == "person" or section.get("row_is") != "record" and (
        section.get("common_section") == "references" or str(section.get("Conversion_Rule__c") or "").startswith("Contact")
        or any(PERSON.match(checked.bare(f.get("field"))) for f in fields))
    actions = {}
    for name, (switch, label) in repeating.SECTION_ACTION_FIELDS.items():
        if section.get(switch):
            actions[name] = section.get(label) or True
    title = str(section.get("Title__c") or section.get("Header_Title__c") or "")
    tag = section.get("section_tag") or section.get("Section_Tag__c")
    spec = {"kind": "repeater", "where": "section", "title": title, "component_shape": "json",
            "component_json": {"fields": [{"field": checked.bare(f.get("field")) or str(f.get("source_id") or f.get("label") or "")} for f in fields]}, "row_is": "person" if person else "record",
            "source_table": section.get("source_table") is True, "rows": {k: section[v] for k, v in ROWS.items() if section.get(v) is not None},
            "fields_per_row": len(fields), "look": "original" if originallook.is_original(plan) else "optimised", "actions": actions,
            "prefill": {"planned": True, "section_tag": tag} if tag else
                       {"planned": "none", "reason": START_EMPTY, "section_tag": repeating.propose_tag(title)}}
    if section.get("Conversion_Rule__c"):
        spec["conversion"] = {"rule": section["Conversion_Rule__c"], "map_flow": section.get("Conversion_Map_Flow__c") or "Default"}
    if section.get("Bottom_Margin__c"):
        spec["bottom_margin"] = section["Bottom_Margin__c"]
    return spec


def basis(plan: dict, section: dict) -> dict:
    return {**section, "row_spec": spec_of(plan, section)}
