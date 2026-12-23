"""The active values of picklist fields, read through PicklistValueInfo: one query shape, kept in one place (critic round 1 on 2.2.72).

    import picklistvalues
    for names in picklistvalues.batches(obj, names):
        soql = picklistvalues.soql(obj, names)

PicklistValueInfo returns only active values, field-wide: a record type's own list is the UI API's (build-template's picklists.py), which
a connector query cannot read. Every query stays inside the encoded URL a connector read takes (URL_BUDGET): `batches` splits a long field
list so each one fits. Used by ftk-design-system (org_components.py, the component library's choices) and build-template (chat's check of
the planned choices). Python 3 standard library only.
"""
from __future__ import annotations

import urllib.parse

URL_BUDGET = 12000  # the encoded SOQL a connector read takes, with room for its own address


def in_list(values) -> str:
    """A SOQL IN list of quoted strings."""
    return ", ".join("'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'" for v in values)


def soql(obj: str, names) -> str:
    """The values and labels of these fields of obj (EntityParticle.QualifiedApiName, Value, Label)."""
    return (f"SELECT EntityParticle.QualifiedApiName, Value, Label FROM PicklistValueInfo "
            f"WHERE EntityParticle.EntityDefinition.QualifiedApiName = '{obj}' AND EntityParticle.QualifiedApiName IN ({in_list(names)})")


def fits(text: str, budget: int = URL_BUDGET) -> bool:
    return len(urllib.parse.quote(text, safe="")) <= budget


def batches(obj: str, names, budget: int = URL_BUDGET) -> list[list[str]]:
    """The field names in order, split so each batch's query fits the budget. A name too long to fit with any other goes alone."""
    out: list[list[str]] = []
    for name in names:
        if out and fits(soql(obj, out[-1] + [name]), budget):
            out[-1].append(name)
        else:
            out.append([name])
    return out
