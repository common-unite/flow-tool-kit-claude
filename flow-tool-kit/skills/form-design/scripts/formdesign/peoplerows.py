"""Whose fields a person listed in a row answers on (issue 799).

Each row of a Repeater or a Table is a submission of its own under the main one, and the person it lists is that submission's Contact 2: Contact 1 is the form's main person. A household
member's date of birth and phone were put on the main person's fields, and would have been saved on the parent.

    asks_people(plan, section)   whether each of this section's rows is a person
    theirs(name)                 the row's own field for a person's field: Contact 1's name as Contact 2's
    taken(plan, section, used)   the fields in use for this section's questions: a person field another submission uses is free, on a row and on the form alike
    problems(plan)               each question of a row on a Contact 1 field, for the draw to refuse

Python 3 standard library only.
"""
from __future__ import annotations

import re

import checked
import patterns
import rowspec

REPEATING = ("Repeater", "Table")
MAIN = re.compile(r"^((?:[A-Za-z]\w*?__|\*__)?)Contact1_(?=\w+__c$)")  # whatever prefix the org gives the package's fields
NAMED = re.compile(r"\b(first|last|full|middle|given|family|preferred)[ -]?names?\b|\b(child|kid|student|member|guest|attendee|person|people|participant|camper|player|dependent|parent|guardian|adult|"
                   r"relative|volunteer|applicant|contact|spouse|sibling|teammate|employee)(['\u2019]s|s['\u2019])? names?\b", re.I)  # what only a person's row asks
PERSON = re.compile(r"^(?:[A-Za-z]\w*?__|\*__)?(Contact[12]_\w+__c)$")


def repeats(section: dict) -> bool:
    return section.get("component_type") in REPEATING or section.get("Component_Type__c") in REPEATING


def asks_people(plan: dict, section: dict) -> bool:
    if not repeats(section) or section.get("row_is") == "record":
        return False
    if any(NAMED.search(str(f.get("label") or "")) for f in checked.row_questions(section)):
        return True
    return section.get("common_section") in patterns.PEOPLE or rowspec.spec_of(plan, section)["row_is"] == "person"


def theirs(name: str) -> str:
    return MAIN.sub(r"\1Contact2_", str(name or ""))


def person(name: str) -> bool:
    return bool(PERSON.match(str(name or "")))


def _names(sections: list) -> set:
    return {hit[1] for s in sections for f in checked.row_questions(s) for hit in [PERSON.match(str(f.get("field") or ""))] if hit}


def taken(plan: dict, section: dict, used: set) -> set:
    sections = [s for page in plan.get("pages") or [] for s in page.get("sections") or []]
    ours = [section] if repeats(section) else [s for s in sections if not repeats(s)]
    return used - (_names([s for s in sections if not any(s is o for o in ours)]) - _names(ours))


def problems(plan: dict) -> list[str]:
    out = []
    for p, page in enumerate(plan.get("pages") or []):
        for s, section in enumerate(page.get("sections") or []):
            wrong = [f for f in checked.row_questions(section) if MAIN.match(str(f.get("field") or ""))] if repeats(section) else []
            if wrong:
                out.append(f"pages[{p}].sections[{s}] ({section.get('Header_Title__c') or section.get('Title__c') or 'no title'}): each row is a submission of its own, and the person it lists is "
                           "its Contact 2, never the form's main person: " + "; ".join(f"{f.get('label')!r} is on {f['field']}: set its field to {theirs(f['field'])}" for f in wrong))
    return out
