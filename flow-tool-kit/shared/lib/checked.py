"""The record a specialist skill's check leaves in plan.json, and build-template's test of it.

build-template builds a Repeater or Table page section, and creates a new shared or extended record component, only
when the skill that owns its rules has checked it:

* a Repeater or Table section: ``build-repeater/scripts/repeater.py section <spec.json>`` or
  ``build-table/scripts/table.py section <spec.json>`` (plan format). Each runs its full check first and refuses a spec
  with errors, then writes the section's keys with ``checked`` among them. The keys go on the plan's section as written.
* a ``shared-new`` or ``extend`` component that build-template creates as a record component:
  ``build-form-component/scripts/component.py check-plan <plan.json> --component <key>``, which writes ``checked``
  onto that component's entry in plan.json when its checks pass.

``checked`` is ``{"by": <script>, "verdict": "pass", "keys": [...], "sha256": <fingerprint>}``. The fingerprint covers
exactly what was checked: a section's keys and their values (and, for rows the draw checked, rowspec.py's whole spec), or a component's entry and the fields of the design it is
built from. Change any of them and the record no longer matches, so the build refuses until the check runs again.

    import checked
    section_keys["checked"] = checked.stamp("table.py", section_keys)
    reason = checked.problem(section, "table.py")          # None when the record is there and still matches

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json
import re

PASS = "pass"
REPEATING = ("repeater.py", "table.py")
# Keys build-template itself writes back onto a component entry after a build, never part of what was checked
WRITTEN_BY_BUILD = ("checked", "built_name", "built_shape")


def bare(name) -> str:
    """A field's own name, with no namespace and no "*__" placeholder for one."""
    return re.sub(r"^(?:\*|[A-Za-z0-9]+)__(?=.+__c$)", "", str(name or ""))


def row_questions(section: dict) -> list:
    """The questions one row of a Repeater or Table section asks: the section's fields, else its repeater_design's columns."""
    fields = [f for f in section.get("fields") or [] if f.get("control") != "Address" or f.get("variant") == "Address"]  # its parts are its row's
    return fields or ((section.get("repeater_design") or {}).get("repeater") or {}).get("columns") or []


def fingerprint(value) -> str:
    """sha256 of the value as canonical JSON: key order and spacing never change it."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stamp(by: str, basis: dict) -> dict:
    """The record a passing check writes: which script, the keys it covered, and their fingerprint."""
    keys = sorted(k for k in basis if k != "checked")
    return {"by": by, "verdict": PASS, "keys": keys, "sha256": fingerprint({k: basis[k] for k in keys})}


def problem(entry: dict, by: str, basis: dict | None = None) -> str | None:
    """Why ``entry`` carries no current check by ``by``, or None when it does. ``basis`` is what the check covered
    (default: the entry itself, read at the keys the record names)."""
    record = entry.get("checked")
    if not isinstance(record, dict) or record.get("by") != by:
        return f"{by} has not checked it"
    if record.get("verdict") != PASS:
        return f"{by}'s check did not pass"
    basis = entry if basis is None else basis
    keys = record.get("keys")
    if not isinstance(keys, list) or not keys:
        return f"{by}'s record names no keys"
    missing = [k for k in keys if k not in basis]
    if missing:
        return f"it changed since {by} checked it ({', '.join(missing)} gone)"
    if fingerprint({k: basis[k] for k in keys}) != record.get("sha256"):
        return f"it changed since {by} checked it (one of {', '.join(keys)})"
    if by in REPEATING and str(entry.get("Conversion_Rule__c") or "").startswith("Contact1") and entry.get("row_is") != "record":
        # Checked before rows of people moved to Contact 2: refused, never changed here
        return (f"its rows convert on {entry['Conversion_Rule__c']}, the main person's rule, and {by} checked it before rows of people "
                "moved to Contact 2. Nothing was changed. In its spec say what one row is (row_is); for people set a Contact2 rule "
                "and put the row's questions on the Contact 2 fields. Records its rows already became stay as they are")
    if by in REPEATING and str(entry.get("Conversion_Rule__c") or "").startswith("Contact2") and entry.get("row_is") != "record" and "row_spec" not in keys:
        # A record its own script wrote covers the settings alone, so a question moved to the main person's field is looked for here (issue 726)
        moved = sorted({name for name in (bare(f.get("field")) for f in row_questions(entry)) if name.startswith("Contact1_")})
        if moved:
            return (f"its rows convert on {entry['Conversion_Rule__c']} and its questions save to {', '.join(moved)}, the main person's: put each on its "
                    "Contact 2 field, or the row converts without it")
    return None


def design_fields(design: dict) -> list:
    """The field API names a component is built from, in order, inner sections included."""
    out = []
    for part in [design] + list(design.get("inner_sections") or []):
        for field in part.get("fields") or []:
            if isinstance(field, dict) and field.get("field"):
                out.append(field["field"])
    return out


def component_design(plan: dict, component: dict) -> dict:
    """The section a component is built from: its own components[].section, else the first page section naming it."""
    if component.get("section"):
        return component["section"]
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            if section.get("component") == component.get("key"):
                return section
    return {}


def component_basis(plan: dict, component: dict) -> dict:
    """What component.py check-plan covers: the entry (less what a build writes back, and its design) and the fields of
    the design it is built from. Labels and rules are left out: build-template checks those on every build."""
    entry = {k: v for k, v in component.items() if k not in WRITTEN_BY_BUILD and k != "section"}
    return {"component": entry, "fields": design_fields(component_design(plan, component))}
