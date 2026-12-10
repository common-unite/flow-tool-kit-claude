"""What org-catalog reads. One list for every runner: the Salesforce CLI (catalog.py collect) and a Salesforce connector
in chat (catalog.py next-queries, then the connector runs each query and the rows go into raw.json).

Two reads, at two times:
- The first read (FIRST_READ, one round, every query sent together): the org and its namespace, which platforms are
  there, every Form Component, metadata and record, with its sections, fields and JSON, the templates they sit in, and the
  org's look (Form Style defaults and Form Themes). Enough for reuse questions and for a redraw that looks like the forms
  already built there.
- The field read (next_queries(raw, fields=[...])), once the form's target objects are known (the objects it creates or
  updates: intake.objects): FieldDefinition for Form Submission and those objects only (one IN query), the installed
  packages, the conversion flows and defaults, and person accounts, and the sections and fields of any record component on
  a target object whose JSON is blank. No other object's fields are ever read: a component on another object is listed
  for reuse from the first read, without its object's fields.

next_queries(raw) returns the queries still to run given what raw.json already holds; a runner calls it until it returns [].

Every query reads configuration only: components, templates, field definitions and style settings. None reads a Form
Submission or any other record a respondent created.
"""
from __future__ import annotations

import re

from ocutil import NS, SUBMISSION, canonical_object, failed, ran, records, soql_list, val

# Objects whose presence names a platform. EntityDefinition works through a plain SOQL connector, so this also
# detects Flow Tool Kit itself when the tooling API is not available.
PLATFORM_OBJECTS = {
    NS + "Form_Template__c": "flow_tool_kit",
    "outfunds__Funding_Request__c": "outbound_funds",
    "ProgramEnrollment": "nonprofit_cloud",
    "GiftTransaction": "nonprofit_cloud",
    "IndividualApplication": "nonprofit_cloud",
    "npsp__General_Accounting_Unit__c": "npsp",
    "npe5__Affiliation__c": "npsp_objects",
    "npe01__Contacts_And_Orgs_Settings__c": "npsp_objects",
    "PartyRelationshipGroup": "party_groups",
    "ContactContactRelation": "party_groups",
}

# A Form Theme's heading values, the same list as form-design's headings.py THEME_FIELDS (a test keeps the two equal)
THEME_FIELDS = ("headingBackgroundColor__c", "headingBackgroundGradient__c", "headingBackgroundImage__c", "sectionBackgroundColor__c",
                "sectionBackgroundImage__c", "formBackgroundColor__c", "formBackgroundImage__c", "headingFontColor__c",
                "headingSubtitleFontColor__c", "headingIconColor__c", "borderColor__c", "brandColor__c", "labelSize__c")

FIRST = [
    {"key": "org", "soql": "SELECT Id, Name, IsSandbox, OrganizationType, InstanceName, NamespacePrefix FROM Organization",
     "why": "which org this catalog describes"},
    {"key": "platform_objects",
     "soql": "SELECT QualifiedApiName, NamespacePrefix FROM EntityDefinition WHERE QualifiedApiName IN ("
             + soql_list(PLATFORM_OBJECTS) + ")",
     "why": "Flow Tool Kit, Outbound Funds, Nonprofit Cloud and NPSP present or not"},
]

FTK = [
    {"key": "forms_mdt",
     "soql": f"SELECT QualifiedApiName, NamespacePrefix, MasterLabel, {NS}Active__c, {NS}type__c, {NS}Description__c, "
             f"{NS}Form_Object__r.{NS}Object__r.QualifiedApiName, {NS}config__c FROM {NS}Form__mdt",
     "why": "metadata Form Components"},
    {"key": "sections_mdt",
     "soql": f"SELECT QualifiedApiName, MasterLabel, {NS}Form__r.QualifiedApiName, {NS}formComponent__r.QualifiedApiName, "
             f"{NS}Default_Table_Form__r.QualifiedApiName, {NS}Default_Table_Form_bulk__r.QualifiedApiName, {NS}position__c, {NS}Delete__c, "
             f"{NS}config__c FROM {NS}Form_Section__mdt",
     "why": "sections of metadata components, and the components placed inside them (table forms, bulk edit forms too)"},
    {"key": "fields_mdt",
     "soql": f"SELECT QualifiedApiName, MasterLabel, {NS}Form__r.QualifiedApiName, {NS}Form_Section__r.QualifiedApiName, "
             f"{NS}Object__r.QualifiedApiName, {NS}fieldName__c, {NS}fieldName__r.QualifiedApiName, {NS}referenceFormComponent__r.QualifiedApiName, "
             f"{NS}position__c, "
             f"{NS}Delete__c, {NS}config__c FROM {NS}Form_Field__mdt",
     "why": "fields of metadata components (fieldName holds a field's durable Id; its relationship names the field, with no field read)"},
    {"key": "components",
     "soql": f"SELECT Id, Name, RecordType.DeveloperName, {NS}QualifiedApiName__c, {NS}VersionId__c, {NS}Version__c, {NS}Label__c, "
             f"{NS}ObjectApiName__c, {NS}type__c, {NS}Active__c, {NS}Description__c, {NS}Folder__c, {NS}Tags__c, {NS}Has_Submission_Map__c, "
             f"{NS}Submission_Field_Map__c, {NS}FormConfigJSON__c, LastModifiedDate FROM {NS}Form_Component__c",
     "why": "record Form Components, with their JSON, Form Template Mapping, folder and tags"},
    {"key": "templates",
     "soql": f"SELECT Id, Name, {NS}IsActive__c, {NS}FormQualifiedApiName_Header__c, {NS}FormQualifiedApiName_Footer__c, "
             f"{NS}Logo__c, {NS}Logo_Override__c, {NS}Theme__c, LastModifiedDate FROM {NS}Form_Template__c",
     "why": "Form Templates"},
    {"key": "pages",
     "soql": f"SELECT Id, Name, {NS}Form_Template__c, {NS}Position__c, {NS}Page_Label__c, {NS}Page_Title__c FROM {NS}Form_Template_Page__c",
     "why": "template pages"},
    {"key": "page_sections",
     "soql": f"SELECT Id, Name, {NS}Form_Template_Page__c, {NS}Position__c, {NS}Title__c, {NS}Header_Title__c, {NS}Component_Type__c, "
             f"{NS}FormQualifiedApiName__c, {NS}FormConfigJSON__c, {NS}Form_Component__c, {NS}Alternate_FormQualifiedApiName__c, "
             f"{NS}Bulk_FormQualifiedApiName__c, {NS}Edit_FormQualifiedApiName__c, {NS}FlowApiName__c, {NS}lwcComponentName__c "
             f"FROM {NS}Form_Template_Page_Section__c",
     "why": "page sections: which component each one shows, or its own JSON"},
    {"key": "style_defaults", "optional": True,
     "soql": f"SELECT SetupOwnerId, {NS}Color_Primary__c, {NS}Color_On_Primary__c, {NS}Font_Family__c, {NS}Font_Family_Heading__c, "
             f"{NS}Default_Logo__c, {NS}Default_Logo_Alt_Text__c FROM {NS}Form_Style_Defaults__c",
     "why": "the brand in the org's Form Style defaults (a protected setting: an installed package may refuse this read)"},
    {"key": "themes", "optional": True,
     "soql": f"SELECT QualifiedApiName, NamespacePrefix, MasterLabel, {', '.join(NS + f for f in THEME_FIELDS)} FROM {NS}Form_Theme__mdt",
     "why": "the Form Themes, so a new form can wear the one the org's templates wear (public custom metadata)"},
]

# The first read: one round, every query sent together. The package reads need no answer from the first two: in an org
# without Flow Tool Kit they fail, and the catalog says "no package".
FIRST_READ = FIRST + FTK

# The field read's other reads: what a conversion plan needs, read with the fields at the mapping step
CONVERSION = [
    {"key": "packages", "tooling": True, "optional": True,
     "soql": "SELECT SubscriberPackage.NamespacePrefix, SubscriberPackage.Name, SubscriberPackageVersion.MajorVersion, "
             "SubscriberPackageVersion.MinorVersion, SubscriberPackageVersion.PatchVersion, SubscriberPackageVersion.BuildNumber "
             "FROM InstalledSubscriberPackage",
     "why": "the installed Flow Tool Kit version"},
    {"key": "conversion_flows", "optional": True,
     "soql": "SELECT ApiName, NamespacePrefix, IsActive FROM FlowDefinitionView WHERE ApiName IN "
             "('NPSP_Utility_Upsert_Affiliation', 'NPC_Utility_Upsert_Party_Relationship_Group')",
     "why": "whether the Flow Tool Kit NPSP or Nonprofit Cloud extension's flows are in the org (the extensions share the package namespace)"},
    {"key": "conversion_defaults", "optional": True,
     "soql": f"SELECT DeveloperName, {NS}Flow_API_Name__c FROM {NS}Form_Template_Conversion_Mapping_Default__mdt "
             "WHERE DeveloperName IN ('Controller', 'Account', 'Primary_Contact', 'Alternate_Contact')",
     "why": "which flows every template on Default runs: an extension is wired in when the Controller names its flow"},
    {"key": "person_accounts", "optional": True,
     "soql": "SELECT Id FROM RecordType WHERE SobjectType = 'Account' AND IsPersonType = true LIMIT 1",
     "why": "person accounts on or off (Nonprofit Cloud forms convert to them)"},
]


# One quick change probe before a fresh catalog is reused, two queries sent together: the count and the last change of the
# Form Component records (a metadata component keeps a tracking row there too) and of the Form Templates. Compared with the
# same values the catalog was built from (the components and templates reads).
PROBE = [{"key": "components", "soql": f"SELECT COUNT(Id) n, MAX(LastModifiedDate) last FROM {NS}Form_Component__c",
          "why": "has any Form Component been added, changed or deleted since the catalog was taken?"},
         {"key": "templates", "soql": f"SELECT COUNT(Id) n, MAX(LastModifiedDate) last FROM {NS}Form_Template__c",
          "why": "has any Form Template been added, changed or deleted since the catalog was taken?"}]


MISSING_COLUMN = re.compile(r"No such column '([A-Za-z0-9_.]+)'")


def without_missing_column(soql, error):
    """The same query without the column an older Flow Tool Kit version does not have yet (the error names it), or
    None when the error is something else. A newer field missing from an older package is normal, not a failure."""
    found = MISSING_COLUMN.search(str(error or ""))
    if not found:
        return None
    column = found.group(1)
    head, sep, tail = soql.partition(" FROM ")
    if not sep or not head.upper().startswith("SELECT "):
        return None
    columns = [c.strip() for c in head[len("SELECT "):].split(",")]
    kept = [c for c in columns if c.lower() != column.lower() and not c.lower().endswith("." + column.lower())]
    if len(kept) == len(columns) or not kept:
        return None
    return "SELECT " + ", ".join(kept) + sep + tail


def _components_without_json(raw, objects):
    """Record components on these objects with a blank JSON field. A Metadata Component row only tracks a metadata form,
    whose fields come from Form_Field__mdt, so it is left out."""
    wanted = {canonical_object(o) for o in objects}
    return sorted({row["Id"] for row in records(raw, "components")
                   if row.get("Id") and val(row, "RecordType.DeveloperName") != "Metadata_Component"
                   and not (val(row, f"{NS}FormConfigJSON__c") or "").strip()
                   and canonical_object(val(row, f"{NS}ObjectApiName__c") or SUBMISSION) in wanted})


def detail_read(raw):
    """The record components whose child rows were read, by Id ("*" for a read of every one, from an older raw.json)."""
    out = set()
    for key in raw.get("queries") or {}:
        if key == "component_fields" and ran(raw, key):
            out.add("*")
        elif key.startswith("component_fields:") and ran(raw, key):
            out.update(key.split(":", 1)[1].split(","))
    return out


def ftk_present(raw):
    names = {val(r, "QualifiedApiName") for r in records(raw, "platform_objects")}
    return NS + "Form_Template__c" in names


def field_objects(raw, objects):
    """The objects a field read covers: Form Submission and the form's target objects named, never any other."""
    return sorted({SUBMISSION} | {canonical_object(str(name).strip()) for name in objects or [] if str(name).strip()})


def fields_query(objects):
    """FieldDefinition for one object, or for several in one IN query (its key names them all; store() splits the rows)."""
    if len(objects) == 1:
        return {"key": "fields:" + objects[0], "tooling": True, "optional": objects[0] != SUBMISSION,
                "soql": f"SELECT QualifiedApiName, Label, DataType, DurableId FROM FieldDefinition "
                        f"WHERE EntityDefinition.QualifiedApiName = '{objects[0]}'",
                "why": f"every {objects[0]} field, including ones the running user cannot read"}
    return {"key": "fields_in:" + ",".join(objects), "tooling": True,
            "soql": "SELECT EntityDefinition.QualifiedApiName, QualifiedApiName, Label, DataType, DurableId FROM FieldDefinition "
                    f"WHERE EntityDefinition.QualifiedApiName IN ({soql_list(objects)})",
            "why": "every field of " + ", ".join(objects) + ", including ones the running user cannot read, in one read"}


def field_queries(raw, objects):
    """The field read still to run for these objects: the conversion reads, then the field definitions in one IN query.
    An IN query that failed falls back to one query per object."""
    todo = [q for q in CONVERSION if not ran(raw, q["key"])]
    pending = [o for o in field_objects(raw, objects) if not ran(raw, "fields:" + o)]
    if not pending:
        return todo
    split_failed = any(k.startswith("fields_in:") and failed(raw, k) for k in (raw.get("queries") or {}))
    return todo + ([fields_query([o]) for o in pending] if split_failed else [fields_query(pending)])


def store(raw, key, entry):
    """Put one query's result into raw.json. The rows of an IN field read go under each object's own fields:<object> key;
    rows that do not say their object are an error, so each object is then read on its own (never an empty object)."""
    queries = raw.setdefault("queries", {})
    if not key.startswith("fields_in:") or "records" not in entry:
        queries[key] = entry
        return
    objects = key.split(":", 1)[1].split(",")
    by_name = {o.lower(): o for o in objects}
    split = {o: [] for o in objects}
    for row in entry["records"]:
        obj = by_name.get(str(val(row, "EntityDefinition.QualifiedApiName") or "").lower())
        if obj:
            split[obj].append(row)
    if entry["records"] and not any(split.values()):
        queries[key] = {"error": "the rows do not name the object each field is on (EntityDefinition.QualifiedApiName)"}
        return
    extra = {"dropped_columns": entry["dropped_columns"]} if entry.get("dropped_columns") else {}
    for obj, rows in split.items():
        queries["fields:" + obj] = {"records": rows, **extra}


def follow_ups(raw, objects):
    """The full detail of the record components on the target objects whose JSON is blank (their field and section rows),
    read with the field read. Every other component's detail is in the first read already."""
    later = []
    done = detail_read(raw)
    missing = [i for i in _components_without_json(raw, objects) if i not in done] if "*" not in done else []
    if missing:
        ids = ",".join(missing)
        later.append({"key": "component_fields:" + ids, "optional": True,
                      "soql": f"SELECT {NS}Form_Component__c, {NS}fieldName__c, {NS}Object__c, {NS}customLabel__c, {NS}position__c, "
                              f"{NS}referenceFormComponent__c, {NS}Form_Component_Section__r.{NS}position__c, "
                              f"{NS}Form_Component_Section__r.{NS}title__c FROM {NS}Form_Component_Field__c "
                              f"WHERE {NS}Form_Component__c IN ({soql_list(missing)})",
                      "why": "fields of record components on the form's objects whose JSON is blank"})
        later.append({"key": "component_sections:" + ids, "optional": True,
                      "soql": f"SELECT {NS}Form_Component__c, {NS}formComponent__c, {NS}Default_Table_Form__c, {NS}Default_Table_Form_bulk__c, "
                              f"{NS}title__c, {NS}position__c FROM {NS}Form_Component_Section__c WHERE {NS}Form_Component__c IN ({soql_list(missing)})",
                      "why": "components placed inside record components on the form's objects whose JSON is blank"})
    return later


def next_queries(raw, fields=None):
    """The queries raw.json still needs, each {key, soql, tooling, optional, why}. [] means the reads are complete.

    With no fields: the first read, one round. With fields (the form's target objects): the field read for those objects
    too, sent in the same round as whatever of the first read is still missing, with the detail of the record components
    on them whose JSON is blank."""
    no_package = ran(raw, "platform_objects") and not failed(raw, "platform_objects") and not ftk_present(raw)
    first = [q for q in (FIRST if no_package else FIRST_READ) if not ran(raw, q["key"])]
    if fields is None:
        return first
    if first:
        return first + field_queries(raw, fields)
    return field_queries(raw, fields) + (follow_ups(raw, field_objects(raw, fields)) if ftk_present(raw) else [])
