"""What org-catalog reads. One list for every runner: the Salesforce CLI (catalog.py collect) and a Salesforce connector
in chat (catalog.py next-queries, then the connector runs each query and the rows go into raw.json).

Three reads, at three times:
- The first read (FIRST_READ): a slim inventory. The org and its namespace, which platforms are there, every Form
  Component (metadata and record) with its name, object, description, filing, version, use count and last change, the
  metadata components' sections and fields (names and labels), every Form Template with its theme and its page and
  section counts, and the org's look (Form Style defaults and Form Themes). No form JSON and no config__c body: in a
  well-used org they weigh tens of megabytes, and a connector tool result in chat holds about 150,000 characters. Every
  query that can return thousands of rows is paged (ORDER BY its key, LIMIT, then key > the last one) so each page stays
  well under that; counts come from aggregate queries. Custom metadata (the __mdt reads) is paged by OFFSET instead, its
  rows counted once by Id: an Id compare returns nothing there and a name compare loses rows (#396). OFFSET stops at
  2,000, so a read past it goes on by parent form, PARTITION_FORMS forms at a time.
- The detail read (next_queries(raw, detail=[...], templates=[...])): the full JSON, only for the components named (the
  ones chosen for reuse, style examples) and, at the field read, the components on the form's target objects that are
  used most; where each of those is used; and the pages and sections (with their JSON) of the templates named. One round,
  by Id IN (...), chunked so each result stays under about 100,000 characters.
- The field read (next_queries(raw, fields=[...])), once the form's target objects are known (intake.objects):
  FieldDefinition for Form Submission and those objects only (one IN query), the installed packages, the conversion flows
  and defaults, and person accounts, with the detail of the components on those objects. No other object's fields are
  ever read.

next_queries(raw) returns the queries still to run given what raw.json already holds; a runner calls it until it returns [].
store() puts one result (or one page of a paged query) into raw.json.

Every query reads configuration only: components, templates, field definitions and style settings. None reads a Form
Submission or any other record a respondent created.
"""
from __future__ import annotations

import re

from ocutil import NS, SUBMISSION, bare, canonical_object, failed, ran, records, soql_list, val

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
    # A standard User field whose address carries the org's My Domain (https://<my-domain>[--<sandbox>][.sandbox|.scratch]
    # .file.force.com/...): production and every sandbox of one customer share that name (org-catalog's occustomer.py).
    # No user Id is known at the first read, so any active internal user's link serves; nothing else of the user is read
    {"key": "my_domain", "optional": True,
     "soql": "SELECT FullPhotoUrl FROM User WHERE IsActive = true AND UserType = 'Standard' LIMIT 1",
     "why": "the org's My Domain name, so production and its sandboxes share one catalog and one component library"},
    {"key": "platform_objects",
     "soql": "SELECT QualifiedApiName, NamespacePrefix FROM EntityDefinition WHERE QualifiedApiName IN ("
             + soql_list(PLATFORM_OBJECTS) + ")",
     "why": "Flow Tool Kit, Outbound Funds, Nonprofit Cloud and NPSP present or not"},
]

# Page sizes. A connector tool result in claude.ai chat holds about 150,000 characters, so a page of the first read aims
# at PAGE_CHARS and a detail chunk at DETAIL_CHARS. The Salesforce CLI has no such cap (CLI_PAGE_CHARS). An aggregate
# query returns at most 2,000 groups in one batch; a plain query is kept to ROWS_MAX rows a page.
PAGE_CHARS = 80_000
DETAIL_CHARS = 90_000
CLI_PAGE_CHARS = 10 ** 9
GROUPS_MAX = 2000
ROWS_MAX = 50_000
PAGE_RETRIES = 3  # a page refused (too large for the connector, say) is asked again at half the size, this many times

# A paged query: {"select", "from", "where" (optional), "group" (aggregate), "order" (the key it pages by), "cursor" (the
# column of a row holding that key), "row_chars" (a generous size of one row as the Salesforce CLI returns it, with its
# attributes; tests/skills/org-catalog/test_first_read_sizes.py checks it against a large synthetic org)}. Its "soql" is
# the first page.
FTK = [
    {"key": "record_types", "optional": True,
     "soql": f"SELECT Id, DeveloperName FROM RecordType WHERE SobjectType = '{NS}Form_Component__c'",
     "why": "which Form Component rows are record components and which only track a metadata component"},
    {"key": "forms_mdt", "select": f"Id, QualifiedApiName, NamespacePrefix, MasterLabel, {NS}Active__c, {NS}type__c, {NS}Description__c, "
                                   f"{NS}Form_Object__r.{NS}Object__r.QualifiedApiName",
     "from": f"{NS}Form__mdt", "order": "Id", "cursor": "Id", "offset": True, "row_chars": 1200,
     "why": "metadata Form Components (their config is read in the detail read)"},
    {"key": "sections_mdt", "select": f"Id, QualifiedApiName, MasterLabel, {NS}Form__r.QualifiedApiName, {NS}formComponent__r.QualifiedApiName, "
                                      f"{NS}Default_Table_Form__r.QualifiedApiName, {NS}Default_Table_Form_bulk__r.QualifiedApiName, "
                                      f"{NS}position__c, {NS}Delete__c",
     "from": f"{NS}Form_Section__mdt", "order": "Id", "cursor": "Id", "offset": True, "parent": f"{NS}Form__r.QualifiedApiName", "row_chars": 1100,
     "why": "sections of metadata components, and the components placed inside them (table forms, bulk edit forms too)"},
    {"key": "fields_mdt", "select": f"Id, QualifiedApiName, MasterLabel, {NS}Form__r.QualifiedApiName, {NS}Form_Section__r.QualifiedApiName, "
                                    f"{NS}Object__r.QualifiedApiName, {NS}fieldName__c, {NS}fieldName__r.QualifiedApiName, "
                                    f"{NS}referenceFormComponent__r.QualifiedApiName, {NS}position__c, {NS}Delete__c",
     "from": f"{NS}Form_Field__mdt", "order": "Id", "cursor": "Id", "offset": True, "parent": f"{NS}Form__r.QualifiedApiName", "row_chars": 1600,
     "why": "fields of metadata components, names and labels (fieldName holds a field's durable Id; its relationship names the field)"},
    {"key": "components", "select": f"Id, RecordTypeId, {NS}QualifiedApiName__c, {NS}VersionId__c, {NS}Version__c, {NS}Label__c, "
                                    f"{NS}ObjectApiName__c, {NS}type__c, {NS}Active__c, {NS}Description__c, {NS}Folder__c, {NS}Tags__c, "
                                    f"{NS}Has_Submission_Map__c, LastModifiedDate",
     "from": f"{NS}Form_Component__c", "order": "Id", "cursor": "Id", "row_chars": 900,
     "why": "record Form Components: name, object, description, folder, tags and last change (their JSON is read in the detail read)"},
    {"key": "component_uses", "select": f"{NS}FormQualifiedApiName__c c, COUNT(Id) n, COUNT_DISTINCT({NS}Form_Template_Page__r.{NS}Form_Template__c) t",
     "from": f"{NS}Form_Template_Page_Section__c", "where": f"{NS}FormQualifiedApiName__c != null",
     "group": f"{NS}FormQualifiedApiName__c", "order": f"{NS}FormQualifiedApiName__c", "cursor": "c", "row_chars": 160,
     "why": "how many template sections, and on how many templates, name each component (its use count)"},
    {"key": "component_roles", "select": f"Id, {NS}Form_Template_Page__r.{NS}Form_Template__c, {NS}Alternate_FormQualifiedApiName__c, "
                                         f"{NS}Bulk_FormQualifiedApiName__c, {NS}Edit_FormQualifiedApiName__c",
     "from": f"{NS}Form_Template_Page_Section__c",
     "where": f"({NS}Alternate_FormQualifiedApiName__c != null OR {NS}Bulk_FormQualifiedApiName__c != null "
              f"OR {NS}Edit_FormQualifiedApiName__c != null)",
     "order": "Id", "cursor": "Id", "row_chars": 600,
     "why": "the template sections that use a component as their table form, bulk form or edit form"},
    {"key": "templates", "select": f"Id, Name, {NS}IsActive__c, {NS}FormQualifiedApiName_Header__c, {NS}FormQualifiedApiName_Footer__c, "
                                   f"{NS}Theme__c, LastModifiedDate",
     "from": f"{NS}Form_Template__c", "order": "Id", "cursor": "Id", "row_chars": 700,
     "why": "Form Templates: name, active, header, footer, theme and last change"},
    {"key": "template_pages", "select": f"{NS}Form_Template__c t, COUNT(Id) n", "from": f"{NS}Form_Template_Page__c",
     "group": f"{NS}Form_Template__c", "order": f"{NS}Form_Template__c", "cursor": "t", "row_chars": 120,
     "why": "how many pages each template has"},
    {"key": "template_sections", "select": f"{NS}Form_Template_Page__r.{NS}Form_Template__c t, COUNT(Id) n",
     "from": f"{NS}Form_Template_Page_Section__c", "group": f"{NS}Form_Template_Page__r.{NS}Form_Template__c",
     "order": f"{NS}Form_Template_Page__r.{NS}Form_Template__c", "cursor": "t", "row_chars": 120,
     "why": "how many sections each template has"},
    {"key": "template_logo", "optional": True,
     "soql": f"SELECT {NS}Logo__c FROM {NS}Form_Template__c WHERE {NS}Logo__c != null AND {NS}Logo_Override__c = null LIMIT 1",
     "why": "the logo a template shows without its own (the org's default logo)"},
    {"key": "style_defaults", "optional": True,
     "soql": f"SELECT SetupOwnerId, {NS}Color_Primary__c, {NS}Color_On_Primary__c, {NS}Font_Family__c, {NS}Font_Family_Heading__c, "
             f"{NS}Default_Logo__c, {NS}Default_Logo_Alt_Text__c FROM {NS}Form_Style_Defaults__c",
     "why": "the brand in the org's Form Style defaults (a protected setting: asked only in the org the package is made in)"},
    {"key": "themes", "optional": True,
     "soql": f"SELECT QualifiedApiName, NamespacePrefix, MasterLabel, {', '.join(NS + f for f in THEME_FIELDS)} FROM {NS}Form_Theme__mdt",
     "why": "the Form Themes, so a new form can wear the one the org's templates wear (public custom metadata)"},
]


def quote(value):
    return soql_list([value])


def page_limit(query, errors=0, page_chars=PAGE_CHARS):
    """Rows a page of this query asks for: as many as fit in page_chars, halved for each page refused."""
    cap = GROUPS_MAX if query.get("group") else ROWS_MAX
    return max(1, min(cap, page_chars // query["row_chars"]) // (2 ** errors))


OFFSET_MAX = 2000      # SOQL's largest OFFSET
PARTITION_FORMS = 25   # parent forms per query once a custom metadata read passes OFFSET_MAX


def page_soql(query, cursor=None, limit=None, offset=None, within=None):
    """One page of a paged query: rows after cursor (by the query's order), at most limit of them. An OFFSET query (custom
    metadata) skips offset rows instead, and within names the parent forms of one partition."""
    after = f"{query['order']} > {quote(cursor)}" if cursor and not query.get("offset") else None
    parents = f"{query['parent']} IN ({soql_list(within)})" if within else None
    where = [w for w in (query.get("where"), after, parents) if w]
    return (f"SELECT {query['select']} FROM {query['from']}" + (" WHERE " + " AND ".join(where) if where else "")
            + (f" GROUP BY {query['group']}" if query.get("group") else "")
            + f" ORDER BY {query['order']} LIMIT {limit or page_limit(query)}" + (f" OFFSET {offset}" if offset else ""))


def form_chunks(raw):
    """The parent forms in chunks of PARTITION_FORMS, once the forms read is complete; None while it is not."""
    if pending(raw, "forms_mdt"):
        return None
    names = sorted({str(val(r, "QualifiedApiName")) for r in records(raw, "forms_mdt") if val(r, "QualifiedApiName")})
    return [names[i:i + PARTITION_FORMS] for i in range(0, len(names), PARTITION_FORMS)]


for _query in FTK:
    if "select" in _query:
        _query["soql"] = page_soql(_query)

# The first read: every query sent together in its first round; a paged query whose page came back full asks for its next
# page in the next round. The package reads need no answer from the first two: in an org without Flow Tool Kit they fail,
# and the catalog says "no package".
FIRST_READ = FIRST + FTK
PAGED = {q["key"]: q for q in FIRST_READ if "select" in q}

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
PROBE = [{"key": "components", "soql": f"SELECT COUNT(Id) n, MAX(LastModifiedDate) latest FROM {NS}Form_Component__c",
          "why": "has any Form Component been added, changed or deleted since the catalog was taken?"},
         {"key": "templates", "soql": f"SELECT COUNT(Id) n, MAX(LastModifiedDate) latest FROM {NS}Form_Template__c",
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


# ---- paging ----------------------------------------------------------------------------------------------------------

USES_SELECT = (f"Id, {NS}Form_Template_Page__r.{NS}Form_Template__c, {NS}Form_Template_Page__r.{NS}Position__c, {NS}Position__c, "
               f"{NS}Title__c, {NS}Header_Title__c, {NS}Component_Type__c, {NS}FormQualifiedApiName__c, "
               f"{NS}Alternate_FormQualifiedApiName__c, {NS}Bulk_FormQualifiedApiName__c, {NS}Edit_FormQualifiedApiName__c")
USE_COLUMNS = ("FormQualifiedApiName__c", "Alternate_FormQualifiedApiName__c", "Bulk_FormQualifiedApiName__c", "Edit_FormQualifiedApiName__c")


def uses_query(names):
    """Where the components with these names are used: every template section that names one (paged, light columns)."""
    listed = soql_list(names)
    return {"key": "uses:" + ",".join(names), "optional": True, "select": USES_SELECT, "from": f"{NS}Form_Template_Page_Section__c",
            "where": "(" + " OR ".join(f"{NS}{c} IN ({listed})" for c in USE_COLUMNS) + ")",
            "order": "Id", "cursor": "Id", "row_chars": 800,
            "why": "the template sections that name the components read in detail (where each is used)"}


def paged_query(key):
    """The paged query behind a key of raw.json, or None for a query that is not paged."""
    if key in PAGED:
        return PAGED[key]
    if key.startswith("uses:"):
        return uses_query(key.split(":", 1)[1].split(","))
    return None


def pending(raw, key):
    """True while a query still has to run: never run, or a paged query whose last page came back full or was refused."""
    entry = (raw.get("queries") or {}).get(key)
    return not ran(raw, key) or (isinstance(entry, dict) and bool(entry.get("more")))


def page_of(query, raw, page_chars=PAGE_CHARS):
    """The next page of a paged query, as a query to send: {key, soql, optional, why, page, limit}. None while a custom
    metadata read waits for the forms read to name its partitions."""
    entry = (raw.get("queries") or {}).get(query["key"]) or {}
    limit = page_limit(query, entry.get("page_errors", 0), page_chars)
    out = {k: v for k, v in query.items() if k in ("key", "optional", "tooling", "why")}
    within = None
    if query.get("offset") and entry.get("part") is not None:
        chunks = form_chunks(raw)
        if chunks is None:
            return None
        within = chunks[entry["part"]] if entry["part"] < len(chunks) else []
    return dict(out, soql=page_soql(query, entry.get("cursor"), limit, entry.get("offset"), within), page=entry.get("pages", 0) + 1, limit=limit)


def _next_offset(raw, query, old, got, limit):
    """Where an OFFSET read goes after a page of got rows: {offset, part, more, truncated}. A full page moves the offset on;
    past OFFSET_MAX the read goes on by parent form (from the first partition), or stops (truncated) when it has none.
    A partition that is done moves to the next one."""
    part, offset = old.get("part"), int(old.get("offset") or 0)
    state = {k: old[k] for k in ("part", "offset", "truncated") if k in old}
    if got >= limit:
        if offset + got <= OFFSET_MAX:
            return dict(state, offset=offset + got, more=True)
        if part is None and query.get("parent"):
            return dict(state, part=0, offset=0, more=True)
        state["truncated"] = True
    if part is None:
        return dict(state, more=False)
    chunks = form_chunks(raw) or []
    return dict(state, part=part + 1, offset=0, more=part + 1 < len(chunks))


def store(raw, key, entry, page_chars=PAGE_CHARS):
    """Put one query's result into raw.json. A page of a paged query is added to the rows already there (a page added
    twice counts once), and the query stays pending while a page comes back full; a refused page is asked again at half
    the size, PAGE_RETRIES times, before the query counts as failed (keeping the rows read). The rows of an IN field read
    go under each object's own fields:<object> key; rows that do not say their object are an error, so each object is then
    read on its own (never an empty object)."""
    queries = raw.setdefault("queries", {})
    query = paged_query(key)
    if query is not None:
        old = queries.get(key) if isinstance(queries.get(key), dict) else {}
        rows = list(old.get("records") or [])
        if "error" in entry:
            errors = old.get("page_errors", 0) + 1
            if errors < PAGE_RETRIES:
                queries[key] = dict(old, records=rows, more=True, page_errors=errors)
            else:
                queries[key] = {k: v for k, v in dict(old, error=entry["error"], partial=bool(rows)).items()
                                if k not in ("more", "page_errors")}
                if not rows:
                    queries[key].pop("records", None)
            return
        limit = page_limit(query, old.get("page_errors", 0), page_chars)
        seen = {str(val(r, query["cursor"])) for r in rows}
        new = [r for r in entry.get("records") or [] if str(val(r, query["cursor"])) not in seen]
        rows += new
        out = dict(old, records=rows, pages=old.get("pages", 0) + 1, more=len(entry.get("records") or []) >= limit)
        if query.get("offset"):
            out.update(_next_offset(raw, query, old, len(entry.get("records") or []), limit))
        out.pop("page_errors", None)
        if new:
            out["cursor"] = val(new[-1], query["cursor"])
        if entry.get("dropped_columns"):
            out["dropped_columns"] = sorted(set(old.get("dropped_columns") or []) | set(entry["dropped_columns"]))
        if not out["more"]:
            out.pop("more")
        queries[key] = out
        return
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


# ---- the detail read ---------------------------------------------------------------------------------------------------

DETAIL_PER_OBJECT = 8       # at the field read: the components on each target object used most, read in detail
COMPONENT_JSON_CHARS = 16000  # one component's JSON and map as a result carries them (a large component's, to be safe)
SECTION_JSON_CHARS = 8000     # one template section with its JSON, on average over a template's sections, to be safe
MDT_FORMS_PER_CHUNK = 6      # metadata components whose config bodies are read together


def component_rows(raw):
    """{Id: row} of the record Form Components the first read listed (a metadata component's tracking row too)."""
    return {row["Id"]: row for row in records(raw, "components") if row.get("Id")}


def _detail_keys(raw, prefix):
    """{item: [(ok, size of its chunk)]}: every chunk of this detail read already run, per Id or name it held."""
    out = {}
    for key in raw.get("queries") or {}:
        if key.startswith(prefix + ":") and ran(raw, key):
            items = key.split(":", 1)[1].split(",")
            for item in items:
                out.setdefault(item, []).append((not failed(raw, key), len(items)))
    return out


def read_in_detail(raw, prefix):
    """The Ids or names a detail read of this kind (detail, mdt_forms, tpl_sections, uses) holds, read without an error."""
    return {item for item, runs in _detail_keys(raw, prefix).items() if any(ok for ok, _ in runs)}


def _chunks(items, size_of, budget, raw, prefix):
    """Items not read yet, in chunks whose estimated size stays under budget. An item whose chunk was refused goes in a
    chunk half that size; one refused alone stays refused (the catalog says so)."""
    runs = _detail_keys(raw, prefix)
    todo, chunks, current, used, current_cap = [], [], [], 0, None
    for item in items:
        tried = runs.get(item) or []
        if any(ok for ok, _ in tried) or any(n == 1 for _, n in tried):
            continue
        cap = min([max(1, n // 2) for _, n in tried] or [10 ** 6])
        todo.append((item, cap))
    for item, cap in todo:
        size = size_of(item)
        if current and (used + size > budget or len(current) >= min(cap, current_cap or cap)):
            chunks.append(current)
            current, used, current_cap = [], 0, None
        current.append(item)
        used += size
        current_cap = min(cap, current_cap or cap)
    if current:
        chunks.append(current)
    return chunks


def _counts(raw, key):
    return {str(val(r, "t")): int(val(r, "n") or 0) for r in records(raw, key) if val(r, "t")}


def use_counts(raw):
    """{name as a section names it: templates naming it}, from the first read's aggregate."""
    return {str(val(r, "c")): int(val(r, "t") or val(r, "n") or 0) for r in records(raw, "component_uses") if val(r, "c")}


def names_of(row):
    """Every name a template section may use for this component row: its name and version Id, with and without the
    package prefix."""
    out = set()
    qualified = val(row, f"{NS}QualifiedApiName__c")
    for value in (qualified, f"{qualified}_v0" if qualified else None, val(row, f"{NS}VersionId__c"), val(row, "QualifiedApiName")):
        if value:
            out |= {str(value), bare(str(value)), NS + bare(str(value))}
    return out


def _resolve(raw, wanted):
    """Names, labels or Ids of components as a person or a match names them: (record component Ids, metadata names)."""
    rows = component_rows(raw)
    mdt = {val(r, "QualifiedApiName"): r for r in records(raw, "forms_mdt") if val(r, "QualifiedApiName")}
    ids, names = [], []
    for token in (str(w).strip() for w in wanted or [] if str(w).strip()):
        low = bare(token).lower()
        for name, row in mdt.items():
            if low in (bare(name).lower(), str(val(row, "MasterLabel") or "").lower()) and name not in names:
                names.append(name)
        if token in rows:
            hits = [token]
        else:
            hits = [i for i, r in rows.items()
                    if low in {bare(str(n)).lower() for n in names_of(r)} | {str(val(r, f"{NS}Label__c") or "").lower()}]
        for i in hits:
            if bare(str(val(rows[i], f"{NS}QualifiedApiName__c") or "")) not in {bare(n) for n in mdt} and i not in ids:
                ids.append(i)
    return ids, names


def target_components(raw, objects):
    """The components on these objects that are used most (then changed last), DETAIL_PER_OBJECT per object."""
    uses = use_counts(raw)
    wanted = {canonical_object(o) for o in objects or []}
    out = []
    for obj in sorted(wanted):
        found = []
        for i, row in component_rows(raw).items():
            if canonical_object(val(row, f"{NS}ObjectApiName__c") or SUBMISSION) == obj:
                found.append((-sum(uses.get(n, 0) for n in names_of(row)), str(val(row, "LastModifiedDate") or ""), i))
        for name, row in ((val(r, "QualifiedApiName"), r) for r in records(raw, "forms_mdt")):
            if name and canonical_object(val(row, f"{NS}Form_Object__r.{NS}Object__r.QualifiedApiName") or "") == obj:
                found.append((-sum(uses.get(n, 0) for n in names_of(row)), "", name))
        found.sort(key=lambda f: f[1], reverse=True)  # changed last first, then (a stable sort) used most first
        found.sort(key=lambda f: f[0])
        out += [f[2] for f in found[:DETAIL_PER_OBJECT]]
    return out


def detail_queries(raw, components=None, templates=None, budget=DETAIL_CHARS, page_chars=PAGE_CHARS):
    """The detail read still to run for these components (record Ids or metadata names) and templates (Ids): each
    record component's JSON and map, each metadata component's config bodies, where each is used, and each template's
    pages and sections with their JSON. Chunked so a result stays under budget."""
    out = []
    rows = component_rows(raw)
    forms = {val(r, "QualifiedApiName"): r for r in records(raw, "forms_mdt") if val(r, "QualifiedApiName")}
    # An older full read already holds every JSON, config and template section: nothing more to read for those
    ids = [c for c in components or [] if c in rows and not _has(rows[c], f"{NS}FormConfigJSON__c")]
    names = [c for c in components or [] if c in forms and not _has(forms[c], f"{NS}config__c")]
    if ran(raw, "pages") and ran(raw, "page_sections"):
        templates = []
    for chunk in _chunks(ids, lambda _: COMPONENT_JSON_CHARS, budget, raw, "detail"):
        out.append({"key": "detail:" + ",".join(chunk), "optional": True,
                    "soql": f"SELECT Id, {NS}FormConfigJSON__c, {NS}Submission_Field_Map__c FROM {NS}Form_Component__c "
                            f"WHERE Id IN ({soql_list(chunk)})",
                    "why": "the JSON and Form Template Mapping of the record components read in detail"})
    for chunk in _chunks(names, lambda _: budget // MDT_FORMS_PER_CHUNK, budget, raw, "mdt_forms"):
        listed = soql_list(chunk)
        joined = ",".join(chunk)
        out.append({"key": "mdt_forms:" + joined, "optional": True,
                    "soql": f"SELECT QualifiedApiName, {NS}config__c FROM {NS}Form__mdt WHERE QualifiedApiName IN ({listed})",
                    "why": "the config of the metadata components read in detail (folder, tags, Form Template Mapping)"})
        out.append({"key": "mdt_sections:" + joined, "optional": True,
                    "soql": f"SELECT QualifiedApiName, {NS}config__c FROM {NS}Form_Section__mdt WHERE {NS}Form__r.QualifiedApiName IN ({listed})",
                    "why": "their sections' config (titles and section types)"})
        out.append({"key": "mdt_fields:" + joined, "optional": True,
                    "soql": f"SELECT QualifiedApiName, {NS}config__c FROM {NS}Form_Field__mdt WHERE {NS}Form__r.QualifiedApiName IN ({listed})",
                    "why": "their fields' config (the label each field shows)"})
    wanted = sorted({n for i in ids for n in names_of(rows[i])} | {n for name in names for n in names_of({"QualifiedApiName": name})})
    done_uses = read_in_detail(raw, "uses")
    for chunk in _chunks([n for n in wanted if n not in done_uses], lambda _: 1, 60, raw, "uses"):
        query = uses_query(chunk)
        if pending(raw, query["key"]):
            out.append(page_of(query, raw, page_chars))
    for key in raw.get("queries") or {}:  # a where-used read whose next page is due
        if key.startswith("uses:") and pending(raw, key) and key not in {q["key"] for q in out}:
            out.append(page_of(uses_query(key.split(":", 1)[1].split(",")), raw, page_chars))
    sections = _counts(raw, "template_sections")
    for chunk in _chunks(list(templates or []), lambda t: 500 + sections.get(t, 3) * SECTION_JSON_CHARS, budget, raw, "tpl_sections"):
        listed = soql_list(chunk)
        joined = ",".join(chunk)
        out.append({"key": "tpl_pages:" + joined, "optional": True,
                    "soql": f"SELECT Id, Name, {NS}Form_Template__c, {NS}Position__c, {NS}Page_Label__c, {NS}Page_Title__c "
                            f"FROM {NS}Form_Template_Page__c WHERE {NS}Form_Template__c IN ({listed})",
                    "why": "the pages of the templates read in detail"})
        out.append({"key": "tpl_sections:" + joined, "optional": True,
                    "soql": f"SELECT Id, Name, {NS}Form_Template_Page__c, {NS}Position__c, {NS}Title__c, {NS}Header_Title__c, "
                            f"{NS}Component_Type__c, {NS}FormQualifiedApiName__c, {NS}FormConfigJSON__c, {NS}Form_Component__c, "
                            f"{NS}Alternate_FormQualifiedApiName__c, {NS}Bulk_FormQualifiedApiName__c, {NS}Edit_FormQualifiedApiName__c, "
                            f"{NS}FlowApiName__c, {NS}lwcComponentName__c FROM {NS}Form_Template_Page_Section__c "
                            f"WHERE {NS}Form_Template_Page__r.{NS}Form_Template__c IN ({listed})",
                    "why": "the sections of the templates read in detail, with their JSON"})
    return out


def _has(row, column):
    return any(k.lower() == column.lower() for k in row or {})


def resolve_templates(raw, wanted):
    """Template Ids from names or Ids; "all" is every template (consolidating sections reads them all)."""
    rows = records(raw, "templates")
    out = []
    tokens = [str(w).strip() for w in wanted or [] if str(w).strip()]
    if any(t.lower() == "all" for t in tokens):
        return [row["Id"] for row in rows if row.get("Id")]
    for token in tokens:
        for row in rows:
            if token in (row.get("Id"), str(row.get("Id") or "")[:15]) or token.lower() == str(val(row, "Name") or "").lower():
                if row["Id"] not in out:
                    out.append(row["Id"])
    return out


def chosen(raw, fields=None, detail=None):
    """The components the detail read covers: those named, then (at the field read) the ones on the target objects used most."""
    ids, names = _resolve(raw, detail)
    picked = ids + names
    if fields is not None:
        picked += [c for c in target_components(raw, field_objects(raw, fields)) if c not in picked]
    return picked


def styles_open(raw):
    """Whether this org answers for its Form Style defaults: only the one Flow Tool Kit is made in. Everywhere else the read failed on the person's screen (issue 740)."""
    return val((records(raw, "org") or [{}])[0], "NamespacePrefix") == NS.removesuffix("__")


def next_queries(raw, fields=None, detail=None, templates=None, page_chars=PAGE_CHARS, budget=DETAIL_CHARS):
    """The queries raw.json still needs, each {key, soql, tooling, optional, why} (a paged one also {page, limit}).
    [] means the reads are complete.

    With nothing else: the first read (its next pages once a page came back full). With fields (the form's target
    objects): the field read for those objects too, with the detail of the components on them used most. With detail
    (component names, labels or Ids) or templates (template names or Ids): their detail read. The field and detail reads
    go in the same round as whatever of the first read is still missing; the detail needs the first read's list, so it
    follows once that is complete."""
    no_package = ran(raw, "platform_objects") and not failed(raw, "platform_objects") and not ftk_present(raw)
    first = []
    for query in (FIRST if no_package else FIRST_READ):
        if pending(raw, query["key"]) and (query["key"] != "style_defaults" or styles_open(raw)):
            first.append(page_of(query, raw, page_chars) if query["key"] in PAGED else dict(query))
    first = [q for q in first if q is not None]  # a custom metadata read waiting for the forms read's partitions
    later = field_queries(raw, fields) if fields is not None else []
    if not first and ftk_present(raw) and (fields is not None or detail or templates):
        later += detail_queries(raw, chosen(raw, fields, detail), resolve_templates(raw, templates), budget, page_chars)
    return first + later
