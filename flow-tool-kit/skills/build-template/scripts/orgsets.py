"""The permission sets an org already has, judged from the org and from nothing else, for chat (newfields.py --chat).

free       the API name and label of a new set, both held by no set in the org, and by no package's either.
found      the sets that answer to a form's own name or label.
judge      whether one of them can be given from chat, as it is: read whole, it opens Read and Edit on fields this form asks and
           nothing else, it is one set of the org's own, of no group and with no license, and no guest user has it. Whatever it
           cannot read, or cannot read whole, is a set that is not given. Nothing here changes a set.

A set's whole record is about 400 permissions, so nobody writes it out to answer a read. Its definition's XML holds only what the set
opens, is broken when it is cut off, and is held against the org's own lists of the same. Python 3 standard library only.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import apiname  # on the path through whoever imports this: a name Salesforce takes

XMLNS = "http://soap.sforce.com/2006/04/metadata"
LIMIT = 80  # Salesforce's own, for a permission set's API name and for its label
TRIES = 6
API_NAME = re.compile(r"^[A-Za-z](?:_?[A-Za-z0-9])*$")
ROW = ("Id", "Name", "Label", "Description", "NamespacePrefix", "IsOwnedByProfile", "Type", "LicenseId", "PermissionSetGroupId", "HasActivationRequired", "CreatedById")
# Asked of the org as one query, whatever its definition says: the permissions that open everything
NONE_OF = ("PermissionsModifyAllData", "PermissionsViewAllData", "PermissionsManageUsers", "PermissionsCustomizeApplication", "PermissionsAuthorApex")
ELSE = {"objectPermissions": "access to records", "userPermissions": "system permissions", "classAccesses": "Apex classes", "flowAccesses": "flows", "pageAccesses": "pages",
        "tabSettings": "tabs", "applicationVisibilities": "apps", "recordTypeVisibilities": "record types", "customPermissions": "custom permissions", "license": "a license",
        "userLicense": "a license"}


class NotThisOne(ValueError):
    """A set that is not given from chat, and why, in the person's words."""


def candidates(form: str, name: str) -> list[tuple[str, str]]:
    """(API name, label) in the order they are tried. A name or label longer than Salesforce takes loses the end of the form's name,
    never the words that say what it is or its number."""
    name = apiname.make(name, limit=10 ** 4)  # cut below, with the words that say what it is kept
    form = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", form)).strip()
    out = []
    for n in range(1, TRIES + 1):
        end, words = f"_{n}" if n > 1 else "", " Form Fields" + (f" {n}" if n > 1 else "")
        base = name if len(name) + len(end) <= LIMIT else name.removesuffix("_Form_Fields")[:LIMIT - len("_Form_Fields") - len(end)].rstrip("_") + "_Form_Fields"
        out.append((base + end, form[:LIMIT - len(words)].rstrip() + words))
    return out


def check_name(name: str) -> None:
    if len(name) > LIMIT or not API_NAME.match(name):
        raise ValueError(f"{name!r} is not an API name Salesforce takes: letters, numbers and single underscores, a letter first, {LIMIT} characters at most")


TAKEN = f"SELECT {', '.join(ROW)} FROM PermissionSet WHERE Name IN ("


def taken_soql(pairs: list[tuple[str, str]]) -> str:
    from sforg import quoted
    return f"{TAKEN}{quoted([n for n, _ in pairs])}) OR Label IN ({quoted([label for _, label in pairs])})"


def same_text(a, b) -> bool:
    return str(a or "").casefold() == str(b or "").casefold()


def answers_to(row: dict, pair: tuple[str, str]) -> bool:
    return same_text(row.get("Name"), pair[0]) or same_text(row.get("Label"), pair[1])


def whole_rows(rows: list[dict]) -> list[dict]:
    if not all(r.get("Id") and r.get("Name") and all(k in r for k in ROW) for r in rows):
        raise ValueError("the permission sets of that name could not be read whole, so nothing is asked and nothing is written. Read them again")
    return rows


def free(pairs: list[tuple[str, str]], rows: list[dict]) -> tuple[str, str]:
    """The first pair no set in the org has, its name and its label both. A package's set counts: Salesforce may refuse its label too."""
    for pair in pairs:
        if not any(answers_to(r, pair) for r in whole_rows(rows)):
            return pair
    raise ValueError(f"your org has permission sets named {pairs[0][0]}, and {TRIES - 1} more after it, so I have no free name. Choose another with the person (--permission-set)")


def title(row: dict) -> str:
    return f"{row.get('Label')} ({row.get('Name')})"


def full_name(row: dict) -> str:
    """The name its definition is asked for by: the prefix the org's own row has, and then its name. Asked without it, Salesforce says it
    cannot find the set (chat run of 2026-12-01), though the row's Name has none."""
    return f"{row['NamespacePrefix']}__{row['Name']}" if row["NamespacePrefix"] else row["Name"]


def local(name: str, namespace: str | None) -> str:
    """An object's or field's name without the org's own prefix: a definition and a list do not spell it the same way."""
    return ".".join(part.removeprefix(f"{namespace}__") if namespace else part for part in str(name).split("."))


def own_field(name: str) -> bool:
    """A custom field of the org's own, by its local name: not a standard one, and not a package's."""
    return bool(re.fullmatch(r"[A-Za-z]\w*?__c", name)) and name.count("__") == 1


# What chat itself may have added to its own set beside the fields: access to a flow or an Apex class, each after its own yes
GRANTS, GRANTED = {"classAccesses", "flowAccesses"}, ("ApexClass", "Flow", "FlowDefinition")


def in_definition(xml: str, row: dict, grants: bool = False) -> dict:
    """{field: (readable, editable)} from a definition that opens fields and nothing else. Anything it cannot read whole is a stop."""
    cannot = "its definition could not be read whole"
    if re.search(r"<!(?:DOCTYPE|ENTITY|\[CDATA\[)|<!--", xml, re.I):
        raise NotThisOne(cannot)
    try:
        top = ET.fromstring(xml.encode("utf-8"))
    except (ET.ParseError, ValueError):
        raise NotThisOne(cannot) from None
    at = "{" + XMLNS + "}"
    found, words = {}, lambda text: re.sub(r"\s+", " ", str(text or "")).strip()
    kinds = {child.tag.removeprefix(at) for child in top}
    more = kinds - {"label", "description", "hasActivationRequired", "fieldPermissions", "fullName"} - (GRANTS if grants else set())
    if more:
        raise NotThisOne(f"it opens more than fields ({', '.join(sorted({ELSE.get(k, k) for k in more}))})")
    if top.tag != at + "PermissionSet" or words(top.findtext(at + "label")) != words(row["Label"]) or words(top.findtext(at + "description")) != words(row["Description"]) \
            or top.findtext(at + "hasActivationRequired", "false").strip() != "false":
        raise NotThisOne(cannot)
    for part in top.findall(at + "fieldPermissions"):
        values = {c.tag.removeprefix(at): (c.text or "").strip() for c in part}
        if set(values) != {"field", "readable", "editable"} or len(part) != 3 or values["field"] in found:
            raise NotThisOne(cannot)
        found[values["field"]] = (values["readable"] == "true", values["editable"] == "true")
    return found


def by_id(set_id: str) -> str:
    return f"SELECT {', '.join(ROW)} FROM PermissionSet WHERE Id = '{set_id}'"


def judge(rows: list[dict], allowed: dict, needed: dict, check: dict, reader, opens: dict, grants: bool = False) -> dict | None:
    """{"row", "lines", "people", "reads", "xml"}: the one set that can be given, what it opens, who has it, and the reads it rests on,
    to be made again after the yes. NotThisOne with the reason when none can. None while a read is missing.
    allowed: {object.field: question} of the form's own fields; needed: those of them the set has to open. grants: chat's own set, before
    anything is added to it: it may hold a flow or a class chat gave access to, and who has it and its groups are newfields.holders' to say."""
    import chatbuild as cb
    namespace = check["namespace"]
    own = [r for r in whole_rows(rows) if r["NamespacePrefix"] in (None, namespace) and r["IsOwnedByProfile"] is False]
    if not own:
        raise NotThisOne(f"{title(rows[0])} is " + ("a package's" if rows[0]["NamespacePrefix"] not in (None, namespace) else "a profile's"))
    if len(own) > 1:
        raise NotThisOne(f"{len(own)} permission sets answer to this form's name ({'; '.join(sorted(map(title, own)))}), and I can't tell which one is meant")
    row = own[0]
    if row["Type"] != "Regular" or row["PermissionSetGroupId"] or row["LicenseId"] or row["HasActivationRequired"] is not False or not cb.RECORD_ID.match(str(row["Id"])):
        raise NotThisOne("it is " + ("a permission set group's" if row["PermissionSetGroupId"] or row["Type"] == "Group" else "tied to a license" if row["LicenseId"] else
                                     "one that has to be switched on in a session" if row["HasActivationRequired"] is not False or row["Type"] == "Session" else
                                     "not an ordinary permission set"))
    sid = row["Id"]
    soql = {"people": f"SELECT AssigneeId, Assignee.Name, Assignee.Username, Assignee.UserType FROM PermissionSetAssignment WHERE PermissionSetId = '{sid}'",
            "groups": f"SELECT Id FROM PermissionSetGroupComponent WHERE PermissionSetId = '{sid}'",
            "none_of": f"SELECT Id FROM PermissionSet WHERE Id = '{sid}' AND " + " AND ".join(f"{p} = false" for p in NONE_OF),
            **{k: v.replace("{id}", sid) for k, v in opens.items()}}
    got = {k: reader.query(v) for k, v in soql.items()}
    xml = reader.definition("PermissionSet", full_name(row))
    if reader.needs:
        return None
    if got["groups"] and not grants:
        raise NotThisOne("it is inside a permission set group")
    if not grants and any(str((p.get("Assignee") or {}).get("UserType") or "Guest") == "Guest" or not p.get("AssigneeId") for p in got["people"]):
        raise NotThisOne("someone who is not signed in has it, or who has it could not be read")
    if [str(r.get("Id"))[:15] for r in got["none_of"]] != [sid[:15]]:
        raise NotThisOne("it opens system permissions")
    for kind, words in (("objects", "access to records"), ("entities", "flows, classes, apps or other setup"), ("tabs", "tabs")):
        if [r for r in got[kind] if not (grants and kind == "entities" and r.get("SetupEntityType") in GRANTED)]:
            raise NotThisOne(f"it opens more than fields ({words})")
    said = {local(k, namespace): v for k, v in in_definition(xml[0]["xmlRep"], row, grants).items()}
    listed = {}
    for r in got["fields"]:
        if not all(k in r for k in ("Field", "PermissionsRead", "PermissionsEdit")):
            raise NotThisOne("what it opens could not be read whole")
        listed[local(r["Field"], namespace)] = (r["PermissionsRead"] is True, r["PermissionsEdit"] is True)
    if said != listed or len(listed) != len(got["fields"]):
        raise NotThisOne("what it opens was answered in two different ways, so it could not be read whole")
    if not listed:
        raise NotThisOne("it opens nothing")
    other = sorted(f for f in listed if f not in allowed)
    if other:
        raise NotThisOne(f"it opens {', '.join(other)}, which {'is not a field' if len(other) == 1 else 'are not fields'} of your org's own that this form asks")
    half = sorted(f for f, can in listed.items() if can != (True, True))
    if half:
        raise NotThisOne(f"it does not let people both see and change {', '.join(half)}")
    short = sorted(label for f, label in needed.items() if f not in listed)
    if short:
        raise NotThisOne(f"it does not open {', '.join(short)}, which this form needs")
    spelled = {local(r["Field"], namespace): r["Field"] for r in got["fields"]}
    return {"row": row, "lines": [f"see and change {spelled[f]}: {allowed[f]}" for f in sorted(listed)], "opens": set(listed), "people": got["people"], "xml": xml[0]["xmlRep"],
            "reads": [(k, cb.get(v), got[k]) for k, v in soql.items()]}
