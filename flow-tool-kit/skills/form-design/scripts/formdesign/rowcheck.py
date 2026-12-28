"""A Repeater section is checked by the draw, with the same rules the build asks for (issue 726).

build-template builds a Repeater only with the record repeater.py's check leaves on it (shared/lib/checked.py). Nothing on the way to
the first canvas ran that check, so every form with repeating rows was refused after the person's yes, and the check then changed the
Add button's words the canvas had shown. The draw runs it last, on the section as it is drawn, and draws what it leaves:

    apply(plan)   (`only`: these sections of it, whose questions a reused component replaced) the row button takes a word the package's list holds, the check runs, and its record goes on the section. A section with
                  an error keeps no record: the build says what is wrong, as before. The lines say each change.

A Table is not here: its New and Edit window loads a second form by name, with every question of a row, and the build refuses one the org
lacks. A plan holds nothing of that form, so a record written here would say a check passed that never ran. The reply says what the Table
waits for before the yes instead (closing.tables).
"""
from __future__ import annotations

import re

from . import planrules  # it puts the shared lib on the path
import checked  # noqa: E402
import repeating  # noqa: E402
import rowspec  # noqa: E402  everything the check reads, for its record too

BY = "repeater.py"
OURS = ("add another", "add a reference")  # the words this skill puts there itself when nobody gave any
def label_of(name: str, words) -> str:
    """The word the button can have: the section editor offers only the package's own (repeating.SECTION_LABELS)."""
    offered = repeating.SECTION_LABELS[name]
    said = str(words or "").strip().lower()
    return next((w for w in offered if re.match(rf"{w}\b", said, re.I)), "Add" if name == "new" else offered[0])


def apply(plan: dict, only: list | None = None) -> list[str]:
    out = []
    for p, page in enumerate(plan.get("pages") or []):
        for s, section in enumerate(page.get("sections") or []):
            if only is not None and not any(section is x for x in only):
                continue
            if (section.get("Component_Type__c") or section.get("component_type")) != "Repeater" or checked.problem(section, BY, rowspec.basis(plan, section)) is None:
                continue
            where = f"pages[{p}].sections[{s}]"
            for name, (switch, label) in repeating.SECTION_ACTION_FIELDS.items():
                if section.get(switch) and section.get(label) and section[label] not in repeating.SECTION_LABELS[name]:
                    if name == "new" and str(section[label]).strip().lower() not in OURS:
                        plan.setdefault("changes_from_source", []).append({"change": f"The button that adds a row says \u201c{label_of(name, section[label])}\u201d, not \u201c{section[label]}\u201d",
                                                                           "why": f"Flow Tool Kit offers {', '.join(repeating.SECTION_LABELS[name])} for it, and no other words", "kind": "web", "said_first": not planrules.has_source_form(plan)})  # their own words, not a page's
                    out.append(f"{where}.{label}: {section[label]!r} is {label_of(name, section[label])!r}, a word this button can have")
                    section[label] = label_of(name, section[label])
            if repeating.errors(repeating.check_common(rowspec.spec_of(plan, section))):
                section.pop("checked", None)
                continue
            covers = {"Title__c", *rowspec.ROWS.values(), "Bottom_Margin__c", "Conversion_Rule__c", "Conversion_Map_Flow__c", "section_tag",
                      *(k for pair in repeating.SECTION_ACTION_FIELDS.values() for k in pair)}
            section["checked"] = checked.stamp(BY, {**{k: section[k] for k in sorted(covers) if section.get(k) is not None}, "row_spec": rowspec.spec_of(plan, section)})
            out.append(f"{where}.checked: the repeating rows' own rules hold ({BY})")
    return out
