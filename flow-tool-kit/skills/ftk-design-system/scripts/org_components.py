#!/usr/bin/env python3
"""The customer's component library: a design system of the org's own Form Components, one per customer across its
production and every sandbox, drawn with FlowToolKit Forms.

Never automatic: a first pull and a refresh run only when the person asks (references/org-components.md).

One library per customer (issue 403): keyed on the My Domain name production and every sandbox share (org-catalog's
occustomer.py), plus the Organization Id of production once production is read. A refresh reads only the connected
environment and adds and merges: it never removes a component, and each one notes the environment it was last read in.
    python3 org_components.py customer raw.json [--library <folder>] [--my-domain <address>] [--customer <name>]
        # after the org row is read: "This is Example Garden Club's uat sandbox (My
        # Domain example-garden); using Example Garden Club's component library." Exit 3 another
        # customer, 4 ask the person (no My Domain read): run again with --my-domain or --customer

Reading the org (a Salesforce connector in chat, read only). The component and metadata lists are paged; each object's
fields are one EntityParticle query (it ignores LIMIT and takes only = comparisons); each object's picklist choices are one
PicklistValueInfo query, split in halves only when the connector refuses or cuts it (or its URL would pass 16,384 bytes):
    python3 org_components.py next-queries raw.json [--library <folder>]   # the queries still needed, as JSON; [] when done
    python3 org_components.py add raw.json --key <key> --records-file rows.json   # or --error "<message>"
    python3 org_components.py build raw.json --out <folder> [--library <folder>] [--my-domain <address>] [--customer <name>]
        [--kit-version V] [--forms-files copy|none]
--library is the library as it is now (its project/org-components.json and project/fields.json, read from the artifact):
with it the build is a refresh, reads only the record components changed since, and writes only the files that changed.

After a build creates components or fields in the org (no org read):
    python3 org_components.py add-built built.json --org <the org's Id> --library <folder> --out <folder>

Using the library:
    python3 org_components.py age --library <folder>                       # "Your org's library was last synced 4 weeks ago."
    python3 org_components.py probe-queries --library <folder>             # the change probe, one round
    python3 org_components.py probe --library <folder> --result components=c.json --result fields:Contact=f.json
    python3 org_components.py find --library <folder> ["address"] [--object Contact] [--limit 12]
    python3 org_components.py closest --library <folder> --ask "<question>" --ask "<question>" [--object Contact]   # or --block <component.json>
    python3 org_components.py as-catalog-raw --library <folder> --raw <org-catalog raw.json>   # fields.json for the field read
    python3 org_components.py link-canvas <canvas.json> --library <folder> [--url <library link>]

Every build writes <out>/publish.json: the files to publish (`write`, paths as the artifact holds them) and to delete
(`remove`: only a card this step moved to a new folder; a component is never removed). Python 3 standard library only; reads
configuration, never a respondent's answers.
"""
from __future__ import annotations

import argparse
import hashlib
import unicodedata
import urllib.parse
import json
import os
import pathlib
import re
import sys
from datetime import datetime, timedelta, timezone

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import builderrequest  # noqa: E402
import picklistvalues  # noqa: E402  the PicklistValueInfo query and its URL budget, one copy shared with build-template
import orgdraw  # noqa: E402
import askedbefore  # noqa: E402  what each form a build made asks
import orgrows  # noqa: E402  what a build asks of the org, kept here so that no form chat reads it (issue 753)
import org_principles  # noqa: E402
import orgprinciples  # noqa: E402
import savedanswers  # noqa: E402  a round's answers as a chat saves them
import savedlibrary  # noqa: E402  the library as the working folder holds it now, and the plans matched against an older one
import workplace  # noqa: E402  files the publish tool can take
import siblings  # noqa: E402

sys.path.insert(0, siblings.find(str(HERE.parent), "org-catalog", subdir="scripts", markers=["ocbuild.py"], env="ORG_CATALOG_SCRIPTS"))
import ocbuild  # noqa: E402
import occustomer  # noqa: E402
import ocmatch  # noqa: E402
import ocqueries  # noqa: E402
from ocutil import NS, SUBMISSION, canonical_object, ns, parse_json, plain, records, soql_list, val  # noqa: E402

ADDED_BY = "ftk-design-system org components"
ROW_FORM_VIA = ("table form", "bulk table form")
INDEX, FIELDS, DS, README = "project/org-components.json", "project/fields.json", "project/design-system.json", "project/README.md"
REFRESH_QUESTION = "Do you want to refresh your component library?"
JSON_CHUNK = 5
# A GET carries its URL and headers in at most 16,384 bytes: a choices query's encoded SOQL stays under this, room left
URL_BUDGET = picklistvalues.URL_BUDGET
# The publish tool refused "components/<Purpose>/<long API name>/README.md" ("Couldn't save README.md"): every path the
# library writes stays at most PATH_MAX characters, a component's folder at most FOLDER_MAX, letters, digits and _ only
PATH_MAX, FOLDER_MAX = 64, 32
COMPONENTS_DIR = "project/components/"
# FlowToolKit Forms' files a library carries with --forms-files copy, as the Design System type loads them
FORMS_FILES = ("components/bundle.js", "components/bundle.css", "components/lib/", "tokens.css")
GENERATED = re.compile(r"(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{15,}")
PLACE_CODES = re.compile(r"(State|Country)Code$")
_FTK = {q["key"]: q for q in ocqueries.FTK}
ORG = dict(ocqueries.FIRST[0])
MY_DOMAIN = next(dict(q) for q in ocqueries.FIRST if q["key"] == "my_domain")  # which customer: a user's photo link
RECORD_TYPES = dict(_FTK["record_types"])
PAGED = [
    {"key": "components", "order": "Id", "size": 200, "why": "every Form Component record, without its JSON (read in chunks after)",
     "soql": f"SELECT Id, Name, RecordTypeId, {NS}QualifiedApiName__c, {NS}VersionId__c, {NS}Version__c, {NS}Label__c, "
             f"{NS}ObjectApiName__c, {NS}type__c, {NS}Active__c, {NS}Description__c, {NS}Folder__c, {NS}Tags__c, LastModifiedDate "
             f"FROM {NS}Form_Component__c"},
]
# The metadata reads take org-catalog's columns, never its first page's SOQL: that already ends in ORDER BY ... LIMIT, and a
# second ORDER BY is refused, which once left every library with the first page only (#396). Custom metadata pages by
# OFFSET ("offset"), never a cursor: an Id compare returns nothing there and a name compare loses rows (#396)
# A section's and a field's settings come in its own row: read beside it they were every row a second time (issue 770)
PAGED += [{**_FTK[key], "soql": f"SELECT {', '.join([_FTK[key]['select'], *(NS + c for c in own)])} FROM {_FTK[key]['from']}", "order": _FTK[key]["order"], "size": size}
          for key, size, own in (("forms_mdt", 200, ()), ("sections_mdt", 100, ("config__c",)), ("fields_mdt", 50, ("config__c", "required__c")))]
OFFSET_MAX, PARTITION_FORMS = ocqueries.OFFSET_MAX, ocqueries.PARTITION_FORMS
PAGING_ERROR = re.compile(r"ORDER BY|LIMIT|OFFSET|unexpected token|not supported|MALFORMED_QUERY", re.I)
# Flow Tool Kit 5.10 or later (builderrequest.available, the version the packages read gives): the component rows and the
# record components' designs come from Builder Request formCatalog pages, CATALOG_PAGE a page (a test org: 211
# components in 10 calls at 50, 43 at 5), and the probe's count from COUNT. Below 5.10, or with the version unknown, today's
# queries run unchanged. The fields, choices, Form__mdt rows and the design principles' reads are the same on both paths.
PACKAGES = next(dict(q) for q in ocqueries.CONVERSION if q["key"] == "packages")
CATALOG, CATALOG_PAGE = "catalog", 50
# "last" is a reserved word in SOQL, refused as an alias: the count names its newest change "latest"
COUNT = {"key": "components_count", "soql": f"SELECT COUNT(Id) n, MAX(LastModifiedDate) latest FROM {NS}Form_Component__c",
         "why": "how many Form Component rows and their last change, for the change probe"}
# TEST ONLY: the gate override names live in builderrequest (one definition for every skill)
FORCE_VERSION, FORCE_NAMESPACE = builderrequest.FORCE_VERSION, builderrequest.FORCE_NAMESPACE


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(path, default=None):
    p = pathlib.Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def dump(path: pathlib.Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def clean(row: dict) -> dict:
    return {k: (clean(v) if isinstance(v, dict) else v) for k, v in row.items() if k != "attributes"}


# ---- reading: paged queries ------------------------------------------------------------------------------------------

merged = org_principles.rows  # every row of one paged read: the unpaged key or its pages base@1, base@2 ...


def drop_key(key: str) -> str:
    """The read a dropped column belongs to: a paged read by its key, every JSON chunk and every choices read together."""
    head = key.split(":")[0]
    return head if head in ("json", "values") else key.split("@")[0].split("~")[0]


def with_drops(raw: dict, q: dict) -> str:
    soql = q["soql"]
    for column in (raw.get("dropped") or {}).get(drop_key(q["key"]), []):
        soql = ocqueries.without_missing_column(soql, f"No such column '{column}'") or soql
    return soql


def page_query(raw: dict, q: dict) -> dict | None:
    """The next page still to run for a paged read, or None when it is complete (or failed for good)."""
    queries, base = raw.get("queries") or {}, q["key"]
    soql = with_drops(raw, q)
    if base in queries:
        return None
    n, after = 1, None
    while f"{base}@{n}" in queries:
        entry = queries[f"{base}@{n}"]
        if "error" in entry:
            if n == 1 and PAGING_ERROR.search(str(entry["error"])):  # this object takes no paging: read it whole, once
                return {"key": base, "soql": soql, "why": q.get("why", ""), "optional": q.get("optional", False)}
            return None
        rows = entry.get("records") or []
        if len(rows) < q["size"]:
            return None
        after, n = val(rows[-1], q["order"]), n + 1
    where = f"{q['order']} > '{after}'" if after else ""
    if where:
        soql += (" AND " if " WHERE " in soql else " WHERE ") + where
    return {"key": f"{base}@{n}", "soql": f"{soql} ORDER BY {q['order']} LIMIT {q['size']}", "why": q.get("why", ""),
            "optional": q.get("optional", False)}


def _offset_pages(raw: dict, q: dict, key: str, soql: str) -> tuple[dict | None, bool]:
    """The next OFFSET page of one custom metadata read (key: the read, or one partition of it), and whether it passed
    OFFSET_MAX. ORDER BY Id LIMIT n OFFSET k is exact on custom metadata, where a cursor is not (#396)."""
    queries, n, offset = raw.get("queries") or {}, 1, 0
    while f"{key}@{n}" in queries:
        entry = queries[f"{key}@{n}"]
        got = len(entry.get("records") or [])
        if "error" in entry or got < q["size"]:
            return None, False
        offset, n = offset + got, n + 1
        if offset > OFFSET_MAX:
            return None, True
    return {"key": f"{key}@{n}", "soql": f"{soql} ORDER BY Id LIMIT {q['size']}" + (f" OFFSET {offset}" if offset else ""),
            "why": q.get("why", ""), "optional": q.get("optional", False)}, False


def pages(raw: dict, q: dict) -> list:
    """Every page of a paged read that can run now; [] when it is complete (or failed for good). A custom metadata read past
    OFFSET_MAX goes on by parent form, PARTITION_FORMS forms a query (keys <read>~<n>@<page>), once the forms read is done."""
    if not q.get("offset"):
        return [p for p in [page_query(raw, q)] if p]
    queries, base, soql = raw.get("queries") or {}, q["key"], with_drops(raw, q)
    if base in queries:
        return []
    first = queries.get(f"{base}@1") or {}
    if "error" in first and PAGING_ERROR.search(str(first["error"])):  # this object takes no paging: read it whole, once
        return [{"key": base, "soql": soql, "why": q.get("why", ""), "optional": q.get("optional", False)}]
    page, passed = _offset_pages(raw, q, base, soql)
    if not passed or not q.get("parent"):
        return [page] if page else []
    if pages(raw, PAGED[1]):
        return []  # the forms read names the partitions: it finishes first
    names = sorted({str(val(r, "QualifiedApiName")) for r in merged(raw, "forms_mdt") if val(r, "QualifiedApiName")})
    out = []
    for i in range(0, len(names), PARTITION_FORMS):
        where = f"{q['parent']} IN ({soql_list(names[i:i + PARTITION_FORMS])})"
        part, _ = _offset_pages(raw, q, f"{base}~{i // PARTITION_FORMS}", soql + (" AND " if " WHERE " in soql else " WHERE ") + where)
        out += [part] if part else []
    return out


def done(raw: dict, q: dict) -> bool:
    return not pages(raw, q)


def chosen_rows(rows: list) -> dict:
    """The row ocbuild draws for each record component name: active first, then the highest version."""
    by_name = {}
    for row in rows:
        by_name.setdefault(val(row, f"{NS}QualifiedApiName__c") or row.get("Name"), []).append(row)
    return {name: sorted(rs, key=lambda r: (bool(val(r, f"{NS}Active__c")), val(r, f"{NS}Version__c") or 0))[-1] for name, rs in by_name.items()}


def json_read(raw: dict) -> tuple[set, set]:
    """(Ids whose JSON was read, Ids whose JSON read failed alone)."""
    ok, failed = set(), set()
    for key, entry in (raw.get("queries") or {}).items():
        if key.startswith("json:"):
            ids = set(key[5:].split(","))
            if "error" in entry:
                failed |= ids if len(ids) == 1 else set()
            else:
                ok |= ids
    return ok, failed


def meta_names(raw: dict) -> set:
    """Every metadata component's name (Form__mdt), with and without the package prefix."""
    out = set()
    for r in merged(raw, "forms_mdt"):
        name = str(val(r, "QualifiedApiName") or "")
        out |= {name, re.sub("^" + NS, "", name)} if name else set()
    return out


def is_tracking(row: dict, types: dict, metas: set) -> bool:
    """A Form Component row that only tracks a metadata component (record type Metadata_Component). The record type comes
    from the row (RecordTypeId, read against RecordType) and, when the org gives none, from a Form__mdt of the same name."""
    kind = ocbuild.record_type(row, types)
    if kind:
        return kind == "Metadata_Component"
    name = str(val(row, f"{NS}QualifiedApiName__c") or "")
    return bool(name) and (name in metas or re.sub("^" + NS, "", name) in metas)


def kinds(raw: dict) -> tuple[dict, set]:
    return {str(r.get("Id")): val(r, "DeveloperName") for r in records(raw, "record_types") if r.get("Id")}, meta_names(raw)


def to_read(raw: dict, index: dict) -> list:
    """Record components whose JSON is needed: new, or changed in the org since the library's own copy."""
    known = {c["name"]: c for c in (index or {}).get("components") or [] if c.get("kind") == "record"}
    types, metas = kinds(raw)
    out = []
    for name, row in sorted(chosen_rows(merged(raw, "components")).items(), key=lambda i: str(i[0])):
        if is_tracking(row, types, metas):
            continue
        had = known.get(name)
        # A row from before the mapped mark and its lookup field is read once more, so it gains them and its field names
        if not had or had.get("id") != row.get("Id") or had.get("last_change") != val(row, "LastModifiedDate") or "mapped" not in had or "lookup_field" not in had:
            out.append(row["Id"])
    return out


def objects_in(components: list) -> set:
    out = {SUBMISSION}
    for c in components:
        if c.get("object"):
            out.add(c["object"])
        out.update(f["object"] for f in c.get("fields") or [] if f.get("object"))
    return out


def field_query(obj: str) -> dict:
    """One object's fields in one query: EntityParticle ignores LIMIT and takes only = comparisons (Tooling API guide)."""
    return {"key": f"fields:{obj}", "optional": obj != SUBMISSION,
            "soql": f"SELECT QualifiedApiName, Label, DataType, InlineHelpText, FieldDefinitionId, FieldDefinition.QualifiedApiName, IsPermissionable FROM EntityParticle "
                    f"WHERE EntityDefinition.QualifiedApiName = '{obj}'",
            "why": f"every {obj} field: label, type and help text, for the field dictionary"}


def values_soql(obj: str, names: list) -> str:
    return picklistvalues.soql(obj, names)  # PicklistValueInfo returns only active values, so IsActive is not read


def url_fits(soql: str) -> bool:
    return picklistvalues.fits(soql, URL_BUDGET)


def value_queries(raw: dict, obj: str) -> list:
    """The choices of every non-place picklist field of one object: one query. A query refused or cut off is put back with
    --error, and its fields are asked again in halves; a field refused alone stays without choices."""
    rows = merged(raw, f"fields:{obj}")
    names = sorted(val(r, "QualifiedApiName") for r in rows if "picklist" in str(val(r, "DataType") or "").lower()
                   and not PLACE_CODES.search(str(val(r, "QualifiedApiName"))))
    prefix, runs = f"values:{obj}:", {}
    for key, e in (raw.get("queries") or {}).items():
        if key.startswith(prefix):
            items = key[len(prefix):].split(",")
            for item in items:
                runs.setdefault(item, []).append(("error" not in e, len(items)))
    todo = []
    for name in names:
        tried = runs.get(name) or []
        if not any(ok for ok, _ in tried) and not any(n == 1 for _, n in tried):
            todo.append((name, min([max(1, n // 2) for _, n in tried] or [len(names)])))
    chunks, current, cap = [], [], None
    for name, c in todo:
        if current and (len(current) >= min(c, cap) or not url_fits(values_soql(obj, current + [name]))):
            chunks.append(current)
            current, cap = [], None
        current.append(name)
        cap = min(c, cap or c)
    if current:
        chunks.append(current)
    return [{"key": prefix + ",".join(chunk), "optional": True, "soql": values_soql(obj, chunk),
             "why": f"the choices of {len(chunk)} {obj} picklist field(s)"} for chunk in chunks]


ALWAYS = {"Contact"}  # who the person is: nearly every form reads or creates one, whether or not a component of the org's uses it (issue 753)


def also_read(raw: dict) -> set:
    return ALWAYS | set(raw.get("also") or [])


def listed_objects(raw: dict) -> set:
    """The objects known from the component lists alone, so their fields are read while the form JSON is."""
    types, metas = kinds(raw)
    out = {SUBMISSION}
    for row in merged(raw, "components"):
        if not is_tracking(row, types, metas) and val(row, f"{NS}ObjectApiName__c"):
            out.add(canonical_object(val(row, f"{NS}ObjectApiName__c")))
    for row in merged(raw, "forms_mdt"):
        if val(row, f"{NS}Form_Object__r.{NS}Object__r.QualifiedApiName"):
            out.add(canonical_object(val(row, f"{NS}Form_Object__r.{NS}Object__r.QualifiedApiName")))
    return out


def object_queries(raw: dict, objects) -> list:
    queries, todo = raw.get("queries") or {}, []
    for obj in sorted(objects):
        if f"fields:{obj}" not in queries and not any(k.startswith(f"fields:{obj}@") for k in queries):
            todo.append(field_query(obj))
        else:
            todo += value_queries(raw, obj)
    return todo


def next_queries(raw: dict, index: dict | None = None) -> list:
    """Every query that can run now, sent together as one round. [] means the read is complete."""
    gate = builder_path(raw)
    raw, catalog = catalog_reads(raw, index)
    queries = raw.get("queries") or {}
    todo = [q for q in (ORG, MY_DOMAIN, RECORD_TYPES) if q["key"] not in queries]
    if "packages" not in queries and not forced_version():
        todo.append(PACKAGES)  # the gate: Flow Tool Kit's version says which way the components are read
    # On the 5.10 path the components come from formCatalog; until the version is known, today's first page goes out as well
    pending = [p for q in PAGED for p in pages(raw, q) if not (gate and q is PAGED[0])] + catalog
    # The design principles' reads (metadata settings, the active templates' own sections) run beside the rest
    todo += pending + [p for q in org_principles.READS if not org_principles.held(raw, q["key"]) for p in org_principles.at_once(raw, {**q, "soql": with_drops(raw, q)}, pages)] + answer_queries(raw)
    listed = catalog_done(raw) if gate else done(raw, PAGED[0])
    if not listed or not done(raw, PAGED[1]) or "record_types" not in queries:
        return todo
    read, failed = json_read(raw)
    wanted = [i for i in to_read(raw, index) if i not in read and i not in failed]
    retried = {i for k, e in queries.items() if k.startswith("json:") and "error" in e and "," in k for i in k[5:].split(",")}
    singles = [i for i in wanted if i in retried]  # a chunk that failed (too large, cut off) is read one component at a time
    rest = [i for i in wanted if i not in retried]
    for i in singles:
        todo.append(json_chunk([i], raw))
    for i in range(0, len(rest), JSON_CHUNK):
        todo.append(json_chunk(rest[i:i + JSON_CHUNK], raw))
    objects = listed_objects(raw) | set(((index or {}).get("objects") or [])) | also_read(raw)
    if pending or wanted:
        return todo + object_queries(raw, objects)
    components, _ = parsed(raw, index, {})
    objects |= objects_in(components)
    return todo + object_queries(raw, objects) + opens_queries(raw, objects) + package_queries(raw, objects)


# ---- reading: what a form's build asks of the org (issue 753) --------------------------------------------------------

def answer_queries(raw: dict) -> list:
    """The reads that depend on nothing: names a build must not take twice, the sites' guests, the themes, the account the connector runs as."""
    queries, out = raw.get("queries") or {}, []
    for key, (_, soql, tooling, size) in orgrows.READS.items():
        if key.startswith("org_fields:"):
            continue  # package_queries
        q = {"key": key, "soql": soql, "why": "what a form's build asks of the org, so that no form chat reads it", "optional": True, **({"tooling": True} if tooling else {})}
        out += pages(raw, {**q, "order": "Id", "size": size}) if size else [] if key in queries else [{**q, "soql": with_drops(raw, q)}]
    who = orgrows.me_soql(records(raw, "org_me"))
    style = orgrows.style_soql((records(raw, "org") or [{}])[0])
    if style and orgrows.STYLE not in queries:
        out.append({"key": orgrows.STYLE, "soql": style, "why": "the org's own Form Style defaults", "optional": True})
    if who and orgrows.ME not in queries:
        out.append({"key": orgrows.ME, "soql": who, "why": "the account this connector runs as: a form's new permission set is given to it, by name", "optional": True})
    return out


def package_queries(raw: dict, objects) -> list:
    """The names of Flow Tool Kit's own fields, of an object whose fields the library does not read whole (that read names them all: orgrows.package_fields)."""
    queries = raw.get("queries") or {}
    return [{"key": key, "soql": soql, "why": "which fields this version of Flow Tool Kit has", "optional": False} for key, (table, soql, *_) in orgrows.READS.items()
            if table == "package" and key not in queries and (key.split(":", 1)[1] not in objects or "error" in (queries.get("fields:" + key.split(":", 1)[1]) or {}))]


def opens_queries(raw: dict, objects) -> list:
    """Who opens each field, once every object is known."""
    return [p for key, guest in ((orgrows.OPENS, False), (orgrows.GUEST_OPENS, True))
            for p in pages(raw, {"key": key, "soql": orgrows.opens_soql(objects, guest), "order": "Id", "size": orgrows.PAGE, "optional": True,
                                 "why": "which permission sets open each field" if not guest else "which fields a site's guest user sees"})]


def answers_doc(raw: dict, objects, stamp: str) -> dict:
    """The org's picture beside its fields and components (orgrows.FILES)."""
    queries = raw.get("queries") or {}
    error = lambda key: next((str(e["error"]) for k, e in queries.items() if k.split("@")[0] == key and "error" in e and not (k.endswith("@1") and key in queries)), None)  # noqa: E731
    types, metas = kinds(raw)
    components = [(r.get("Id"), val(r, f"{NS}QualifiedApiName__c"), not is_tracking(r, types, metas)) for r in chosen_rows(merged(raw, "components")).values()]
    asked = orgrows.asks(merged(raw, "fields_mdt"), org_principles.settings(raw, org_principles.FIELD_CONFIG))
    return orgrows.collect(lambda key: merged(raw, key) or orgrows.package_fields(key, lambda k: merged(raw, k)), error, objects, val((records(raw, "org") or [{}])[0], "NamespacePrefix"), components, asked, stamp)


# ---- reading: Builder Request's formCatalog (Flow Tool Kit 5.10 or later) ---------------------------------------------

def forced_version() -> str | None:
    """TEST ONLY: the version FORCE_VERSION names, so a package dev org (no installed package row) can prove both paths."""
    return os.environ.get(FORCE_VERSION) or None


def builder_path(raw: dict) -> bool | None:
    """True: the components come from formCatalog pages; False: today's queries; None: the version read is still out."""
    if (raw.get("builder_request") or {}).get("missing"):
        return False
    if forced_version():
        return builderrequest.available(forced_version())
    entry = (raw.get("queries") or {}).get("packages")
    if entry is None:
        return None
    return "error" not in entry and builderrequest.available(ocbuild.package(raw)["version"])


def action_namespace(raw: dict) -> str:
    """The action's namespace: the installed package's own prefix, as the version read returned it."""
    return ocbuild.package(raw)["namespace"] if ocbuild.package(raw)["version"] else os.environ.get(FORCE_NAMESPACE, NS[:-2])


def catalog_pages(raw: dict) -> list:
    queries = raw.get("queries") or {}
    return [queries[f"{CATALOG}@{n}"] for n in range(1, len(queries) + 2) if f"{CATALOG}@{n}" in queries]


def this_environment(raw: dict, index: dict | None) -> dict | None:
    """The library's entry for the connected org, when it was read before (by Organization Id)."""
    org_id = str((records(raw, "org") or [{}])[0].get("Id") or "")[:15]
    return next((e for e in environments_after(index or {}, None, "") if org_id and str(e.get("org_id") or "")[:15] == org_id), None)


def changed_since(raw: dict, index: dict | None) -> str | None:
    """A refresh of an environment read before asks only what changed since its last read, a day earlier to be safe (the
    stamp is taken after the read, and a component read again unchanged is not drawn again)."""
    env = this_environment(raw, index)
    if not env or not env.get("last_refresh"):
        return None
    then = datetime.strptime(env["last_refresh"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc) - timedelta(days=1)
    return then.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def catalog_query(raw: dict, index: dict | None) -> dict | None:
    """The next formCatalog page to send as one dispatch, or None when the read is complete or was refused."""
    pages_ = catalog_pages(raw)
    if index is not None and "org" not in (raw.get("queries") or {}):
        return None  # a refresh needs the org row first: it says which environment, and so what changed since
    request = {"pageSize": CATALOG_PAGE, "offset": 0}
    since = changed_since(raw, index)
    if since:
        request["changedSince"] = since
    done_ = [p for p in pages_ if "page" in p]
    if pages_ and "error" in pages_[-1] and pages_[-1].get("code") != builderrequest.RESEND:
        return None
    if done_:
        last = done_[-1]["page"]
        if last.get("nextOffset") is None:
            return None
        request.update(offset=last["nextOffset"], asOf=done_[0]["page"].get("asOf") or done_[0]["page"].get("serverTime"))
    one = [("formCatalog", request)]
    return {"key": f"{CATALOG}@{len(done_) + 1}", "builder_request": {"operation": "formCatalog", "request": request},
            "dispatch": {"method": "POST", "url": builderrequest.action_path(action_namespace(raw)), "body": builderrequest.body(one)},
            "why": "one page of the Form Components with their designs (Builder Request formCatalog)"}


def catalog_done(raw: dict) -> bool:
    pages_ = catalog_pages(raw)
    return bool(pages_) and "page" in pages_[-1] and pages_[-1]["page"].get("nextOffset") is None


def catalog_stop(raw: dict) -> str:
    """The one line a refused formCatalog page says; '' when none was refused."""
    for p in catalog_pages(raw):
        if "error" in p and p.get("code") != builderrequest.RESEND:
            return builderrequest.stop_text(builderrequest.Result(False, p.get("code"), p["error"], None, "formCatalog"))
    return ""


def add_catalog(raw: dict, key: str, answer) -> str:
    """One formCatalog page: the action's answer as the connector returned it, or builderrequest.py call's report."""
    if isinstance(answer, dict) and isinstance(answer.get("results"), list) and "operation" in answer:
        results = [builderrequest.Result(r.get("ok"), r.get("code"), r.get("message"), r.get("data"), "formCatalog") for r in answer["results"]]
    else:
        results = builderrequest.parse(answer, [("formCatalog", {})])
    result = results[0] if results else builderrequest.Result(False, "FAILED", "no answer", None, "formCatalog")
    queries = raw.setdefault("queries", {})
    if result.ok:
        queries[key] = {"page": result.data or {}}
        return f"{key}: {len((result.data or {}).get('components') or [])} components"
    if result.code == "FAILED" and re.match(r"(NOT_FOUND|INVALID_TYPE)\b", result.message or ""):
        raw["builder_request"] = {"missing": True}  # the org has no Builder Request action: today's queries run instead
        for k in [k for k in queries if k.startswith(CATALOG + "@")]:
            del queries[k]
        return f"{key}: the org has no Builder Request action, so the components are read the older way. {builderrequest.SLOWER}"
    queries[key] = {"error": result.message or result.code, "code": result.code}
    return f"{key}: " + builderrequest.stop_text(result)


def rest_time(value) -> str | None:
    """formCatalog's 2026-12-17T19:32:30.000Z as the query API writes it, 2026-12-17T19:32:30.000+0000."""
    return re.sub(r"Z$", "+0000", value) if isinstance(value, str) else value


def catalog_row(c: dict, type_ids: dict) -> dict:
    """A formCatalog component as the row today's components read returns (its auto-number Name aside)."""
    design = parse_json(c.get("formConfigJson") or "") or {}
    kind = "Metadata_Component" if c.get("kind") == "metadata" else "Record_Component"
    version = c.get("version") if c.get("version") is not None else val(design, "Version__c")
    return {"Id": c.get("id"), "RecordTypeId": type_ids.get(kind), f"{NS}QualifiedApiName__c": c.get("qualifiedApiName"),
            f"{NS}VersionId__c": c.get("versionId"), f"{NS}Version__c": version, f"{NS}Label__c": c.get("label"),
            f"{NS}ObjectApiName__c": c.get("objectApiName"), f"{NS}type__c": c.get("type"), f"{NS}Active__c": bool(val(design, "Active__c")),
            f"{NS}Description__c": c.get("description"), f"{NS}Folder__c": c.get("folder"), f"{NS}Tags__c": c.get("tags"),
            "LastModifiedDate": rest_time(c.get("lastModifiedDate")), "RecordType": {"DeveloperName": kind}}


def kept_rows(raw: dict, index: dict | None) -> list:
    """A refresh that asked only what changed: the library's own rows for the rest, as this environment last read them."""
    env = this_environment(raw, index)
    if not env or not changed_since(raw, index):
        return []
    out = []
    for e in (index or {}).get("components") or []:
        if e.get("added_by") != ADDED_BY:
            continue
        if e.get("kind") == "metadata":  # its last change, for a metadata component the Form__mdt read finds again
            out.append({"Id": None, f"{NS}QualifiedApiName__c": e["name"], "LastModifiedDate": e.get("last_change"),
                        "RecordType": {"DeveloperName": "Metadata_Component"}})
        elif e.get("id") and e.get("last_read_in", env.get("name")) == env.get("name"):
            out.append({"Id": e["id"], f"{NS}QualifiedApiName__c": e["name"], f"{NS}ObjectApiName__c": e.get("object"),
                        f"{NS}Active__c": bool(e.get("active")), "LastModifiedDate": e.get("last_change"),
                        "RecordType": {"DeveloperName": "Record_Component"}})
    return out


def from_catalog(raw: dict, index: dict | None) -> dict:
    """raw.json with the formCatalog pages in today's shape: the components read's rows, and a json:<Id> row for each record
    component the build reads (the same ones to_read picks), so every later step runs as it does on today's path."""
    type_ids = {val(r, "DeveloperName"): r.get("Id") for r in records(raw, "record_types")}
    components = [c for p in catalog_pages(raw) for c in (p.get("page") or {}).get("components") or []]
    rows = {c.get("id"): catalog_row(c, type_ids) for c in components}
    returned = {r[f"{NS}QualifiedApiName__c"] for r in rows.values()}
    kept = [r for r in kept_rows(raw, index) if r["Id"] not in rows and r[f"{NS}QualifiedApiName__c"] not in returned]
    queries = {k: v for k, v in (raw.get("queries") or {}).items() if k.split("@")[0] != "components"}
    queries["components"] = {"records": sorted(kept, key=lambda r: str(r["Id"] or "")) + sorted(rows.values(), key=lambda r: str(r["Id"]))}
    out = {**raw, "queries": queries}
    wanted = set(to_read(out, index))
    for c in components:
        design = parse_json(c.get("formConfigJson") or "") or {}
        mapping = val(design, "Submission_Field_Map__c")
        if c.get("id") in wanted and not (c.get("hasSubmissionMap") and not mapping):  # a map the design lacks: read by Id
            queries[f"json:{c['id']}"] = {"records": [{"Id": c["id"], f"{NS}FormConfigJSON__c": c.get("formConfigJson"),
                                                         f"{NS}Submission_Field_Map__c": ns(mapping) or None}]}
    return out


def counted(raw: dict) -> dict | None:
    """What COUNT says, from the first round's own list when that has every row; None when it has not (issue 770: it was asked again)."""
    first = (raw.get("queries") or {}).get("components@1") or {}
    rows = first.get("records") or []
    if "records" not in first or "error" in first or len(rows) >= PAGED[0]["size"]:
        return None
    return {"n": len(rows), "latest": max((val(r, "LastModifiedDate") or "" for r in rows), default="")}


def catalog_reads(raw: dict, index: dict | None) -> tuple[dict, list]:
    """(raw.json as the build reads it, the Builder Request reads still to send). Off the 5.10 path: (raw, [])."""
    if not builder_path(raw):
        return raw, []
    todo = [q for q in [catalog_query(raw, index)] if q]
    if "components_count" not in (raw.get("queries") or {}) and counted(raw) is None:
        todo.append(COUNT)
    return (from_catalog(raw, index) if catalog_done(raw) else raw), todo


def json_chunk(ids: list, raw: dict | None = None) -> dict:
    q = {"key": "json:" + ",".join(ids), "why": f"the form JSON of {len(ids)} record component(s)",
         "soql": f"SELECT Id, {NS}FormConfigJSON__c, {NS}Submission_Field_Map__c FROM {NS}Form_Component__c WHERE Id IN ({soql_list(ids)})"}
    return {**q, "soql": with_drops(raw or {}, q)}


def add(raw: dict, key: str, rows=None, error: str | None = None) -> str:
    """Put one result into raw.json. A column an older package lacks is dropped and the read asked again."""
    raw.setdefault("queries", {})
    if error is not None:
        base = drop_key(key)
        found = ocqueries.MISSING_COLUMN.search(error)
        if found:
            dropped = raw.setdefault("dropped", {}).setdefault(base, [])
            if found.group(1) not in dropped:
                dropped.append(found.group(1))
                return f"{key}: column {found.group(1)} is not in this org's package; asked again without it"
        raw["queries"][key] = {"error": error}
        return f"{key}: error kept"
    try:
        rows = savedanswers.rows(rows)
    except savedanswers.Refused as why:
        return add(raw, key, error=str(why))
    except savedanswers.Unknown as why:
        return f"{key}: NOT put in, and still to run: {why}"
    raw["queries"][key] = {"records": rows}
    return f"{key}: {len(rows)} rows"


# ---- one sync, from its first question to its library (issue 753) ----------------------------------------------------
# A second sync in one folder found the first one's answers, asked nothing, and dated them as read now

LONGEST_SYNC = 24 * 3600


def moment(stamp) -> float:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def begun(raw: dict) -> dict:
    """The raw file of the sync that is under way: itself, or, when it was built, is a day old or does not say when it began, a new one with no answer in it."""
    if raw.get("started") and not raw.get("built") and moment(now()) - moment(raw["started"]) < LONGEST_SYNC:
        return raw
    return {**({"also": raw["also"]} if raw.get("also") else {}), "started": now()}


def read_at(raw: dict, path) -> str:
    """The date of what this sync read: when it began, which none of its answers is older than."""
    return raw.get("started") or datetime.fromtimestamp(pathlib.Path(path).stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---- building --------------------------------------------------------------------------------------------------------

def as_catalog_raw(raw: dict) -> dict:
    """The rows in the shape org-catalog's ocbuild reads, so components are parsed exactly as the catalog parses them."""
    rows = merged(raw, "components")
    texts = {}
    for key, entry in (raw.get("queries") or {}).items():
        if key.startswith("json:"):
            for r in entry.get("records") or []:
                texts[r.get("Id")] = r
    types, metas = kinds(raw)
    kind = lambda r: {"RecordType": {"DeveloperName": "Metadata_Component" if is_tracking(r, types, metas) else "Record_Component"}}
    full = [{**r, **{k: v for k, v in (texts.get(r.get("Id")) or {}).items() if k != "attributes"}, **kind(r)} for r in rows]
    out = {"queries": {"components": {"records": full}, "forms_mdt": {"records": merged(raw, "forms_mdt")},
                       "sections_mdt": {"records": merged(raw, "sections_mdt")}, "fields_mdt": {"records": merged(raw, "fields_mdt")},
                       # A metadata component's own words on its sections and questions are in its settings, which the slim
                       # rows above leave out: without them every generic question reads "Text Question 7" (issue 652)
                       "mdt_sections:settings": {"records": org_principles.settings(raw, org_principles.SECTION_CONFIG)},
                       "mdt_fields:settings": {"records": org_principles.settings(raw, org_principles.FIELD_CONFIG)}}}
    for obj in sorted({k.split(":", 1)[1].split("@")[0] for k in raw.get("queries") or {} if k.startswith("fields:")}):
        out["queries"][f"fields:{obj}"] = {"records": [{"QualifiedApiName": val(r, "QualifiedApiName"), "Label": val(r, "Label"),
                                                            "DataType": val(r, "DataType"), "DurableId": val(r, "FieldDefinitionId") or val(r, "DurableId")}
                                                           for r in merged(raw, f"fields:{obj}")]}
    return out


def parsed(raw: dict, index: dict | None, fields_doc: dict) -> tuple[list, dict]:
    """(components read now, as ocbuild parses them, each with its source checksum; problems). Packaged ones are left out."""
    cat = as_catalog_raw(raw)
    by_object, durable, _ = ocbuild.field_index(cat)
    problems = []
    every = ocbuild.metadata_components(cat, by_object, durable, problems)
    meta = [c for c in every if not c.get("packaged")]
    names = {c["name"] for c in every}  # a packaged form's tracking row is no component of its own either
    tracking = {val(r, f"{NS}QualifiedApiName__c"): val(r, "LastModifiedDate") for r in cat["queries"]["components"]["records"]
                if val(r, "RecordType.DeveloperName") == "Metadata_Component"}
    read, _ = json_read(raw)
    if index is not None:  # a refresh: only the record components re-read now; the rest stay as the library holds them
        keep = set(read)
        cat["queries"]["components"]["records"] = [r for r in cat["queries"]["components"]["records"]
                                                   if r.get("Id") in keep or val(r, "RecordType.DeveloperName") == "Metadata_Component"]
    recs, _ = ocbuild.record_components(cat, by_object, names, problems)
    recs = [c for c in recs if c["kind"] == "record"]  # a tracking row whose form was not read has nothing to draw
    sources = {}
    for row in cat["queries"]["components"]["records"]:
        sources.setdefault(val(row, f"{NS}QualifiedApiName__c") or row.get("Name"), []).append(clean(row))
    # A record component's checksum leaves out its auto-number Name and empty columns: formCatalog returns neither
    same = lambda rows: [{k: v for k, v in r.items() if k != "Name" and v is not None} for r in rows]
    for c in recs:
        if not real_label(c.get("label"), c["name"]):
            row = next((r for r in sources.get(c["name"]) or [] if r.get("Id") == c.get("id")), {})
            root = parse_json(ns(val(row, f"{NS}FormConfigJSON__c") or "")) or {}
            c["label"] = next((x for x in (val(root, "Label__c"), val(root, "MasterLabel")) if real_label(x, c["name"])), c.get("label"))
    forms = {val(r, "QualifiedApiName"): r for r in merged(raw, "forms_mdt")}
    settings = {k: ocbuild.keyed_rows(cat, k, "QualifiedApiName") for k in ("mdt_sections", "mdt_fields")}
    for c in meta:
        bare = re.sub(r"^" + NS, "", c["name"])
        own = {k: [r for r in merged(raw, k) if val(r, f"{NS}Form__r.QualifiedApiName") == c["name"]] for k in ("sections_mdt", "fields_mdt")}
        read_now = [settings[k][val(r, "QualifiedApiName")] for k, rows in (("mdt_sections", own["sections_mdt"]), ("mdt_fields", own["fields_mdt"]))
                    for r in rows if val(r, "QualifiedApiName") in settings[k]]
        c["labels_read"] = all(ocbuild.has_column(r, f"{NS}config__c") or val(r, "QualifiedApiName") in settings["mdt_fields"] for r in own["fields_mdt"])
        c["last_change"] = tracking.get(c["name"]) or tracking.get(bare)
        c["checksum"] = digest([clean(forms.get(c["name"]) or {})] + sorted((clean(r) for r in own["sections_mdt"] + own["fields_mdt"] + read_now),
                                                                              key=lambda r: json.dumps(r, sort_keys=True)))
    for c in recs:
        c["labels_read"] = True  # a record component's JSON holds its own words
        c["last_change"] = c.get("modified")
        c["checksum"] = digest(same(sources.get(c["name"]) or []))
    return meta + recs, problems


def record_sources(raw: dict) -> list:
    """The active record components whose JSON this read holds, as the design principles measure them."""
    rows = {r.get("Id"): r for r in as_catalog_raw(raw)["queries"]["components"]["records"]}
    types, metas = kinds(raw)
    out = []
    for name, row in sorted(chosen_rows(merged(raw, "components")).items(), key=lambda i: str(i[0])):
        full = rows.get(row.get("Id")) or {}
        root = parse_json(ns(val(full, f"{NS}FormConfigJSON__c") or ""))
        if is_tracking(row, types, metas) or not root or not val(row, f"{NS}Active__c"):
            continue
        obj = canonical_object(val(row, f"{NS}ObjectApiName__c") or SUBMISSION)
        label = display_label({"name": name, "label": val(row, f"{NS}Label__c") or val(root, "Label__c"), "sections": [], "object": obj})
        out.append({"id": f"record:{name}", "label": label, "kind": "record", "object": obj, "root": root})
    return out


def design_principles(raw: dict, lib: dict, fdoc: dict, org: dict, out: pathlib.Path) -> list:
    """project/design-principles.json and DESIGN-PRINCIPLES.md (org_principles.py): measured over the record components read
    now, every metadata component and the active templates' own sections; a refresh keeps the record components the org did
    not change as the library has them. Returns the files written, none when nothing they say changed."""
    fields_doc = {"objects": {**((lib.get("fields") or {}).get("objects") or {}), **fdoc}}
    sources = org_principles.measure(record_sources(raw), org_principles.metadata_roots(raw), org_principles.template_groups(raw), fields_doc)
    keep = {f"record:{n}" for n in lib.get("unchanged") or []}
    old = lib.get("principles")
    doc = org_principles.principles(org_principles.merge(old, sources, keep), org, f"{org.get('name') or 'Your org'} design principles",
                                    org_principles.not_read(raw))
    same = lambda d: {k: v for k, v in (d or {}).items() if k != "generated_at"}
    if old and same(old) == same(doc):
        return []
    return org_principles.write(doc, out)


def real_label(text, name) -> bool:
    """A label a person wrote: not empty, not the API name, not a generated name such as Faiheknd9g4W000008PXY1QAO."""
    t = plain(str(text or ""))
    return bool(t) and t not in (str(name), re.sub("^" + NS, "", str(name))) and not GENERATED.fullmatch(t)


def display_label(c: dict) -> str:
    """The card's name: the component's label; else its API name in words; else its first section, or its object."""
    if real_label(c.get("label"), c["name"]):
        return plain(c["label"])
    bare = re.sub("^" + NS, "", str(c["name"]))
    if not GENERATED.fullmatch(bare):
        return re.sub(r"[_\s]+", " ", bare).strip() or "Component"
    section = next((plain(s.get("title")) for s in c.get("sections") or [] if plain(s.get("title") or "")), "")
    obj = re.sub(r"__c$", "", re.sub("^" + NS, "", c.get("object") or SUBMISSION)).replace("_", " ")
    return section or f"{obj} component"


def folder_name(label: str) -> str:
    """A label as a short, safe folder name: its words joined, letters and digits only, at most FOLDER_MAX."""
    text = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode()
    return "".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", text))[:FOLDER_MAX] or "Component"


def place(label: str, taken: set) -> str:
    """components/<Folder>, one folder deep, unique (ignoring case) among the paths taken."""
    base = folder_name(label)
    folder, n = base, 1
    while (COMPONENTS_DIR + folder).lower() in taken:
        n += 1
        folder = base[:FOLDER_MAX - len(f"_{n}")] + f"_{n}"
    return COMPONENTS_DIR + folder


def entry(c: dict, controls: list, kit, label: str, path: str) -> dict:
    """The component's index row. `mapped` marks a Form Template Mapping to Form Submission fields (the valuable ones for
    form templates), `submission_map` is that map (Form Submission field: the component's own field), `lookup_field` the
    Form Submission lookup the mapping applies to (ALL: every conversion) and `field_names` its fields as Object.Field, so a
    form's sections are matched against it before drawing (form-design's spec_plan.py), with `field_labels` the label the
    component puts on each field (`labels_read`: its own settings were read for them). `row_forms` are the components it
    places as a Table's row form: assemble() marks those `repeats`."""
    smap = dict((c.get("submission_map") or {}).get("fields") or {})
    lookup = (c.get("submission_map") or {}).get("lookup_field") if smap else None
    org_tags = list(c.get("tags") or [])
    folder = orgdraw.purpose({**c, "org_folder": c.get("folder")}, controls)
    _, built, _, _ = kit
    fieldmap = built._load()[0]
    features = fieldmap.feature_tags([{"control": x} for x in controls]) if fieldmap and hasattr(fieldmap, "feature_tags") else []
    tags = list(dict.fromkeys(org_tags + [folder] + features))
    return {"name": c["name"], "label": label, "kind": c["kind"], "object": c.get("object"),
            "objects": sorted({f["object"] for f in c.get("fields") or [] if f.get("object")}), "folder": folder,
            "org_folder": c.get("folder"), "tags": tags, "description": plain(c.get("description") or ""), "active": bool(c.get("active")),
            "path": path, "fields": len(c.get("fields") or []), "sections": [s.get("title") for s in c.get("sections") or [] if s.get("title")],
            "uses": sorted({u["component"] for u in c.get("uses") or []}), "id": c.get("id"), "last_change": c.get("last_change"),
            "mapped": bool(smap), "submission_map": smap, "lookup_field": lookup,
            "row_forms": sorted({u["component"] for u in c.get("uses") or [] if u.get("via") in ROW_FORM_VIA}),
            "field_names": sorted({f"{f['object']}.{f['field']}" for f in c.get("fields") or [] if f.get("object") and f.get("field")}),
            # the component's own label on each field (its customLabel), so a generic Text Question still says what it asks
            "field_labels": {f"{f['object']}.{f['field']}": plain(f["label"]) for f in c.get("fields") or []
                             if f.get("object") and f.get("field") and f.get("label") and plain(f["label"]) != f["field"]},
            # the component's own settings were read, so a generic field still named "Text Question 7" really has no words of its own
            "labels_read": bool(c.get("labels_read")),
            "required_fields": sorted({f"{f['object']}.{f['field']}" for f in c.get("fields") or [] if f.get("required") and f.get("object") and f.get("field")}),
            "checksum": c["checksum"], "added_by": ADDED_BY}


def field_doc(raw: dict, previous: dict, objects: list) -> dict:
    """fields.json: per object, every field's label, type, help text and active choices; an object not read keeps its old entry."""
    out = {}
    for obj in objects:
        rows = merged(raw, f"fields:{obj}")
        if not rows:
            if obj in (previous.get("objects") or {}):
                out[obj] = previous["objects"][obj]
            continue
        values = {}
        for key in raw.get("queries") or {}:
            if key.startswith(f"values:{obj}:"):
                for r in records(raw, key):
                    v, label = val(r, "Value"), val(r, "Label")
                    values.setdefault(val(r, "EntityParticle.QualifiedApiName"), []).append(v if v == label else {"value": v, "label": label})
        fields = {}
        for r in sorted(rows, key=lambda r: str(val(r, "QualifiedApiName"))):
            name = val(r, "QualifiedApiName")
            item = {"label": val(r, "Label"), "type": val(r, "DataType")}
            if val(r, "InlineHelpText"):
                item["help"] = val(r, "InlineHelpText")
            if val(r, "FieldDefinition.QualifiedApiName") not in (None, name):
                item["of"] = val(r, "FieldDefinition.QualifiedApiName")  # a part of an address or a name: access is given to the whole
            if val(r, "IsPermissionable") in (False, "false"):
                item["closed"] = True  # everyone has it
            if name in values:
                item["values"] = values[name]
            elif PLACE_CODES.search(str(name)) and "picklist" in str(item["type"]).lower():
                item["values"] = "the org's state and country list"
            fields[name] = item
        out[obj] = {"fields": fields, "checksum": digest(fields)}
    return out


def namespace(org_name: str) -> str:
    letters = "".join(w[0] for w in re.findall(r"[A-Za-z0-9]+", org_name or "")).upper()[:6]
    letters = letters if letters and letters[0].isalpha() else "ORG" + letters
    return letters + "O" if letters in ("FTK", "SB") else letters


def library_name(org_name: str) -> str:
    return f"{org_name or 'Your org'} component library"


def read_library(folder, newest: bool = False) -> dict:
    """The library as it is now: {index, fields, ds}, from a folder holding project/ or being it. newest: with the files of a refresh
    this chat already wrote over it (savedlibrary.py); a refresh itself reads the folder alone, so it can run and publish again."""
    if not folder:
        return {"index": None, "fields": {}, "ds": {}, "principles": None}
    base = pathlib.Path(folder)
    base = base.parent if base.name == "project" else base
    found = savedlibrary.read(base) if newest else None
    if found:
        return {"index": found["index"], "fields": found["fields"],
                "ds": next((ds for f in found["folders"] if (ds := load(f / DS))), {}),
                "principles": next((p for f in found["folders"] if (p := orgprinciples.load(f))), None)}
    return {"index": load(base / INDEX), "fields": load(base / FIELDS, {}) or {}, "ds": load(base / DS, {}) or {},
            "principles": orgprinciples.load(base)}


def environments_after(old_index: dict, env: dict | None, stamp: str) -> list:
    """The environments read, with env (this read) added or brought up to date. A library from before environments
    gains its own org as the first one."""
    envs = [dict(e) for e in old_index.get("environments") or []]
    old_org = old_index.get("org") or {}
    if not envs and old_org.get("id"):
        envs = [{"name": "Earlier org", "org_id": old_org["id"], "my_domain": None, "is_sandbox": None,
                 "last_refresh": old_index.get("last_refresh")}]
    if env:
        here = {"name": env["name"], "org_id": env["org_id"], "my_domain": env.get("my_domain"), "is_sandbox": env.get("is_sandbox"),
                "last_refresh": stamp}
        same = [i for i, e in enumerate(envs) if str(e.get("org_id") or "")[:15] == str(env["org_id"] or "")[:15]]
        if same:
            envs[same[0]] = {**envs[same[0]], **{k: v for k, v in here.items() if v is not None}}
        else:
            envs.append(here)
    return envs


def assemble(components: list, field_objects: dict, lib: dict, org: dict, out: pathlib.Path, refresh: bool,
             env: dict | None, kit_version: str | None, problems: list, forms_files: str = "copy", read: str | None = None, more: bool = False) -> dict:
    """Write every changed file into out/ and out/publish.json. refresh: a read of the connected environment `env`
    (its last_refresh, `read`: when its answers were asked for; nothing is removed); otherwise components and fields a build just created, added to the library as it is. more: files beside these change too (a form, a permission set), so the index goes with them (issue 770: a build that made no component listed an index nobody had written)."""
    kit = orgdraw.renderer()
    stamp = now()
    old_index = lib["index"] or {}
    old_entries = {c["name"]: c for c in old_index.get("components") or []}
    old_fields = lib["fields"] or {}
    fobjects = dict(old_fields.get("objects") or {})
    changed_objects = {o for o, d in field_objects.items() if (fobjects.get(o) or {}).get("checksum") != d.get("checksum")}
    fobjects.update(field_objects)
    fields_doc = {"v": 1, "org": org, "objects": dict(sorted(fobjects.items()))}
    write, remove, entries = [], [], dict(old_entries)
    rebuilt = {c["name"] for c in components}
    kept = [e for n, e in old_entries.items() if n not in rebuilt]
    taken = {str(e.get("path") or "").lower() for e in kept}
    labels = {str(e.get("label") or "").lower() for e in kept}
    copied = forms_files == "copy"
    for c in sorted(components, key=lambda c: (display_label(c).lower(), str(c["name"]))):
        label = title = display_label(c)
        n = 1
        while title.lower() in labels:
            n += 1
            title = f"{label} ({n})"
        labels.add(title.lower())
        tree, controls, height = orgdraw.drawn(c, fields_doc, kit)
        e = entry(c, controls, kit, title, place(label, taken))
        taken.add(e["path"].lower())
        old = old_entries.get(c["name"])
        touched = set(e["objects"]) & changed_objects
        if old and old.get("path") != e["path"] and old.get("added_by") == ADDED_BY:
            remove += [f"{old['path']}/README.md", f"{old['path']}/preview.html"]
        # A card from before the lookup field is drawn once more, so a mapped one says so on its card
        # so is one whose questions are read with other words now, with nothing changed in the org (issue 668)
        reworded = old and (old.get("field_labels") or {}) != e["field_labels"]
        if not old or old.get("checksum") != e["checksum"] or touched or old.get("path") != e["path"] or "lookup_field" not in old or reworded:
            card = {**c, **{k: v for k, v in e.items() if k not in ("fields", "submission_map", "uses")},
                    "lookup_field": e["lookup_field"]}  # the card keeps the parsed lists
            for name, text in (("README.md", orgdraw.readme(card, fields_doc)), ("preview.html", orgdraw.preview_html(card, tree, height, kit, copied))):
                (out / e["path"]).mkdir(parents=True, exist_ok=True)
                (out / e["path"] / name).write_text(text, encoding="utf-8")
                write.append(f"{e['path']}/{name}")
        entries[c["name"]] = e
    # A component another one places as its Table's row form is a repeat component: only a Repeater or Table section reuses it
    # Read from every row in the library, so the mark holds when the Table's own component was not rebuilt in this run;
    # a row from before `row_forms` cannot say, so until it is read again an earlier mark stays
    row_forms = {n for e in entries.values() for n in e.get("row_forms") or []}
    unsure = any("row_forms" not in e for e in entries.values())
    for name, e in entries.items():
        if name in row_forms or (unsure and (old_entries.get(name) or {}).get("repeats")):
            e["repeats"] = True
        else:
            e.pop("repeats", None)
    environments = environments_after(old_index, env if refresh else None, read or stamp)
    if refresh and env:  # never removed: a component this environment lacks keeps its card and the environment it was last read in
        first = environments[0]["name"] if not old_index.get("environments") and environments else None
        seen = {c["name"] for c in components} | set(lib.get("unchanged") or [])
        for name, e in entries.items():
            if name in seen:
                e["last_read_in"] = env["name"]
            elif first and "last_read_in" not in e and name in old_entries:
                e["last_read_in"] = first
    customer = occustomer.stamp(old_index.get("customer"), env) if refresh and env else old_index.get("customer")
    name = org.get("name") or (old_index.get("org") or {}).get("name") or ""
    title = library_name(name)
    created = old_index.get("created_at") or stamp
    last_refresh = (read or stamp) if refresh else old_index.get("last_refresh")
    forms = forms_stamp(kit_version) if copied else {"mode": "none"}
    if forms != old_index.get("forms_files"):
        for rel in forms.get("files") or []:
            target = out / "project" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((forms_root() / rel).read_bytes())
            write.append(f"project/{rel}")
    index = {"v": 1, "title": title, "namespace": old_index.get("namespace") or namespace(name), "org": org, "customer": customer,
             "environments": environments, "builds_on": orgdraw.FORMS_TITLE,
             "forms_files": forms, "created_at": created, "last_refresh": last_refresh, "last_change": stamp, "added_by": ADDED_BY,
             "objects": sorted(fobjects), "probe": lib.get("probe") or old_index.get("probe") or {},
             "components": sorted(entries.values(), key=lambda c: (c["folder"], c["label"].lower())), "problems": problems}
    if changed_objects or not lib["fields"]:
        dump(out / FIELDS, fields_doc)
        write.append(FIELDS)
    if write or remove or refresh or more:
        dump(out / INDEX, index)
        write.append(INDEX)
        dump(out / DS, design_system(index, lib["ds"], kit_version))
        write.append(DS)
    long = [p for p in write + remove if len(p) > PATH_MAX]
    if long:
        raise SystemExit(f"Stopped: {len(long)} path(s) over {PATH_MAX} characters, which the publish tool refuses: {long[0]}")
    text = project_readme(index)
    # Rewritten only when what it says changed: the library's name, customer or environments, or which components are mapped
    if not old_index or readme_says(old_index) != readme_says(index) or mapped_lines(old_index) != mapped_lines(index):
        (out / README).parent.mkdir(parents=True, exist_ok=True)
        (out / README).write_text(text, encoding="utf-8")
        write.append(README)
    result = {"library": title, "org": org, "last_refresh": last_refresh, "write": sorted(set(write)), "remove": sorted(set(remove) - set(write)),
              "components": len(entries), "problems": problems}
    dump(out / "publish.json", result)
    return result


def plugin_version() -> str | None:
    """The plugin's own version (.claude-plugin/plugin.json); its kits.json copy when the skill stands alone."""
    for folder in list(HERE.parents)[:4]:
        found = load(folder / ".claude-plugin" / "plugin.json")
        if found and found.get("version"):
            return found["version"]
    return (load(HERE.parent / "kits.json", {}) or {}).get("plugin_version")


def forms_root() -> pathlib.Path:
    return pathlib.Path(siblings.find_forms(str(HERE.parent)))


def forms_stamp(version: str | None) -> dict:
    """The FlowToolKit Forms files a library copies (FORMS_FILES), with the version and checksum they were copied at."""
    root, files = forms_root(), []
    for rel in FORMS_FILES:
        if rel.endswith("/"):
            files += sorted(f.relative_to(root).as_posix() for f in (root / rel).rglob("*") if f.is_file() and not f.name.startswith("."))
        elif (root / rel).is_file():
            files.append(rel)
        else:
            raise SystemExit(f"Stopped: FlowToolKit Forms has no {rel} in {root}: update the plugin as a whole")
    sha = hashlib.sha256()
    for rel in files:
        sha.update(rel.encode() + b"\t" + hashlib.sha256((root / rel).read_bytes()).hexdigest().encode() + b"\n")
    return {"mode": "copy", "version": version or plugin_version(), "sha256": sha.hexdigest()[:16], "files": files}


def design_system(index: dict, old: dict, kit_version: str | None) -> dict:
    kit_version = kit_version or plugin_version()
    forms = {"title": orgdraw.FORMS_TITLE, "namespace": orgdraw.FORMS_NAMESPACE, **({"version": kit_version} if kit_version else {})}
    copied = (index.get("forms_files") or {}).get("mode") == "copy"
    # With Forms' bundle copied in, the Design System type loads it under Forms' own namespace and libraries
    forms_ds = (load(forms_root() / "design-system.json", {}) or {}) if copied else {}
    return {**{k: v for k, v in (old or {}).items() if k not in ("designSystems",)}, "v": 3, "layout": "files",
            "createdOnFiles": (old or {}).get("createdOnFiles") or {"v": 1, "at": index["created_at"]},
            "title": index["title"], "namespace": forms_ds.get("namespace") or index["namespace"], "libraries": forms_ds.get("libraries") or [],
            "sections": (old or {}).get("sections") or {},
            "groups": (old or {}).get("groups") or [], "assetGroups": {}, "blobs": {}, "docs": (old or {}).get("docs") or {"sections": []},
            "buildsOn": forms, "designSystems": [forms], "org": index["org"], "lastRefresh": index["last_refresh"],
            "lastChange": {"by": "Flow Tool Kit", "at": index["last_change"], "via": "flow-tool-kit plugin",
                           "note": "The org's own Form Components, drawn with FlowToolKit Forms"}}


def mapped_lines(index: dict) -> list:
    """The mapped components, named in the library's README: the Design System type orders cards by folder, never by value."""
    rows = [c for c in index.get("components") or [] if c.get("mapped")]
    if not rows:
        return []
    return ["- Mapped to Form Submission, the first to reuse in a form template: "
            + "; ".join(f"{c['label']} (`{c['name']}`, {len(c.get('submission_map') or {})} fields)" for c in rows) + "."]


def readme_says(index: dict) -> tuple:
    return (index.get("title"), (index.get("customer") or {}).get("my_domain_name"),
            [(e.get("name"), e.get("org_id")) for e in index.get("environments") or []])


def project_readme(index: dict) -> str:
    org = index.get("org") or {}
    domain = (index.get("customer") or {}).get("my_domain_name")
    envs = ", ".join(f"{e.get('name')} (Id {e.get('org_id')})" for e in index.get("environments") or []) or f"Id {org.get('id') or ''}"
    return "\n".join([
        f"# {index['title']}", "",
        f"The Form Components of {org.get('name') or 'the customer'}'s Salesforce orgs" + (f" (My Domain {domain})" if domain else "")
        + f", one library for production and every sandbox; read so far from {envs}. Each is drawn with {orgdraw.FORMS_TITLE}. "
        + (f"Its previews run on a copy of {orgdraw.FORMS_TITLE}' bundle, tokens and libraries (`components/bundle.js`, `components/lib/`)."
           if (index.get("forms_files") or {}).get("mode") == "copy" else
           f"It builds on {orgdraw.FORMS_TITLE} (linked beside it, never copied here) and holds no kit files of its own."), "",
        "## Finding a component", "",
        "- `org-components.json` is the index: each component's name, kind (record or metadata), form object, purpose folder, the org's "
        "own folder, tags, description, last change in the org and checksum, its fields (`field_names`, with their labels in `field_labels`), and `mapped` when it has a "
        "Form Template Mapping to Form Submission fields (`submission_map`, and `lookup_field`, the Form Submission lookup it "
        "applies to): those are the ones to reuse in form templates. Read it first, never every card.",
        *mapped_lines(index),
        "- `components/<Component>/` holds its README (fields, sections, the components placed inside) and its preview; the folder "
        "is named from its label, and the preview's `@dsCard` group is its purpose folder.",
        "- `fields.json` is the field dictionary: Form Submission and every object the components use (API name, label, help "
        "text, data type, choices). Read it instead of reading the org's fields; the build still confirms a field in the org before it writes.",
        "- `DESIGN-PRINCIPLES.md` says how this org designs its forms (field display, layout, headers and sections, labels, help "
        "text), each with its evidence; `design-principles.json` is the same for form-design, which follows the clear ones.", "",
        "## Keeping it current", "",
        "`last_refresh` in the index is when it was last read from an org; `environments` lists each one read (name, Organization "
        "Id, My Domain, sandbox or not, its last refresh) and each component's `last_read_in` the one it was last read in. A refresh "
        "runs only when the person asks (\"refresh my component library\"), reads only the connected environment, and adds and "
        "merges: nothing is removed. Components and fields a build creates are added at once, without a refresh.", ""])


# ---- commands --------------------------------------------------------------------------------------------------------

def which_customer(raw: dict, index: dict | None, my_domain=None, customer=None) -> tuple[int, str, dict]:
    """(exit code, the one line, the connected environment): 0 this customer's library (or a first pull with the customer
    known), 3 another customer's library, 4 ask the person which customer this is. The My Domain comes from the read's
    `my_domain` rows first, then --my-domain, then --customer (occustomer.py)."""
    row = (records(raw, "org") or [{}])[0]
    env = occustomer.environment(row, my_domain, customer, records(raw, "my_domain"))
    index = index or {}
    environments = environments_after(index, None, "")
    env = occustomer.recall(env, index.get("customer"), environments)
    confirmed = bool(customer) and occustomer.customer_name(customer) == env["customer"]
    verdict, line = occustomer.match(index.get("customer"), environments, env, val(row, "Name") or "", confirmed)
    return {"same": 0, "new environment": 0, "other": 3, "ask": 4}[verdict], line, env


def matched_again(library, out: pathlib.Path) -> list[str]:
    """A refresh reaches the forms being designed in the same command (issue 668: its match was run again in a throwaway copy, and the
    real plan kept what the old library knew): every plan in the working folder that was matched against an older copy of this library
    is matched again in place, and every older copy of it there says where its newest files are. What was said, one line each."""
    savedlibrary.mark(library, out)
    title, said, base = (load(out / INDEX) or {}).get("title"), [], savedlibrary.base_of(library).resolve()
    plans = [p.resolve() for root in (base, base.parent, base.parent.parent, pathlib.Path.cwd()) for p in sorted(root.glob("_forms/*/plan.json"))]
    for path in dict.fromkeys(plans):
        plan = load(path)
        if not isinstance(plan, dict):
            continue
        for place in savedlibrary.places(path, plan):
            there = load(place / INDEX) or {}
            if place != out.resolve() and there.get("title") == title and savedlibrary.known(there) & savedlibrary.known(load(out / INDEX)):
                savedlibrary.mark(place, out)
        saved = savedlibrary.newer(path, plan)
        if saved is None:
            continue
        done, words = savedlibrary.match_again(HERE.parent, path, saved["folder"])
        said.append(words + ("\nA build question asked before this refresh is asked again: run its dry run again." if (plan.get("build") or {}) else "")
                    if done else f"NOT matched again: {path}, which still holds what the older library knew: {words}")
    return said


def cmd_build(args) -> int:
    raw = load(args.raw, {})
    lib = read_library(args.library)
    stop = catalog_stop(raw) if builder_path(raw) else ""
    if stop:
        print(stop + " Nothing was written.")
        return 1
    pending = next_queries(raw, lib["index"])
    if pending:
        print(f"Stopped: {len(pending)} queries still to run (next-queries). Nothing was written.")
        return 1
    gate = builder_path(raw)
    listed = counted(raw)
    raw, _ = catalog_reads(raw, lib["index"])
    org_row = (records(raw, "org") or [{}])[0]
    org = {"id": org_row.get("Id") or (lib["index"] or {}).get("org", {}).get("id"), "name": val(org_row, "Name") or ""}
    code, line, env = which_customer(raw, lib["index"], args.my_domain, args.customer)
    print(line)
    if code:
        return code
    components, problems = parsed(raw, lib["index"], lib["fields"])
    bases = {"org"} | {q["key"] for q in PAGED}  # record_types is optional: a row's form name stands in for it
    failed = sorted(k for k, e in (raw.get("queries") or {}).items() if k.split("@")[0].split("~")[0] in bases and "error" in e
                    and not (k.endswith("@1") and k.split("@")[0] in (raw.get("queries") or {})))  # a page that fell back to one whole read
    problems += [f"the read {k} failed, so what it would have read keeps its last card" for k in failed]
    if len(merged(raw, "forms_mdt")) > OFFSET_MAX:
        problems.append(f"more than {OFFSET_MAX:,} metadata components: SOQL's OFFSET stops there, so some may be missing")
    if lib["index"] is not None:  # a refresh: keep a record component the org did not change; a metadata one by its checksum
        unchanged = set()
        current = chosen_rows(merged(raw, "components"))
        read, _ = json_read(raw)
        types, metas = kinds(raw)
        for name, row in current.items():
            if not is_tracking(row, types, metas) and row.get("Id") not in read:
                unchanged.add(name)
        lib["unchanged"] = sorted(unchanged)
    objects = sorted(objects_in(components) | set((lib["index"] or {}).get("objects") or []) | also_read(raw))
    fdoc = field_doc(raw, lib["fields"], objects)
    rows = merged(raw, "components")
    count = (records(raw, "components_count") or [listed])[0] if gate else None  # formCatalog lists no older metadata versions
    lib["probe"] = {"components": {"n": len(rows), "last": max((val(r, "LastModifiedDate") or "" for r in rows), default="")}
                    if count is None else {"n": val(count, "n") if val(count, "n") is not None else val(count, "expr0"),
                                           "last": val(count, "latest") or val(count, "expr1") or ""},
                    "fields": {o: digest(sorted(n.lower() for n in fdoc[o]["fields"])) for o in fdoc}}
    result = assemble(components, fdoc, lib, org, pathlib.Path(args.out), True, env, args.kit_version, problems, args.forms_files, read_at(raw, args.raw))
    principles = design_principles(raw, lib, fdoc, org, pathlib.Path(args.out)) or []
    answers = answers_doc(raw, objects, result["last_refresh"])
    if args.library and orgrows.N + "Form_Template__c" in answers["tables"]:  # what each form a build made asks is in no read of the org
        earlier = askedbefore.load((savedlibrary.read(args.library) or {}).get("folders"))
        answers["tables"][orgrows.N + "Form_Template__c"] = askedbefore.carried(answers["tables"][orgrows.N + "Form_Template__c"], earlier)
    result["write"] = sorted(set(result["write"]) | set(principles) | put_answers(pathlib.Path(args.out), answers))
    if args.library:
        result["write"] = sorted({*result["write"], *savedlibrary.undone(args.library, args.out, result["write"])})
        savedlibrary.whole(args.out, result["write"], [args.library])
    dump(pathlib.Path(args.out) / "publish.json", result)
    print(json.dumps({k: result[k] for k in ("library", "last_refresh", "components", "problems")}, indent=1))
    moved = f" and remove {len(result['remove'])} moved card file(s)" if result["remove"] else ""
    print(f"Publish {len(result['write'])} file(s){moved}: {pathlib.Path(workplace.attachable(args.out)) / 'publish.json'}")
    for line in matched_again(args.library, pathlib.Path(args.out)) if args.library else []:
        print(line)
    dump(pathlib.Path(args.raw), {**load(args.raw, {}), "built": now()})
    return 0


def put_answers(out: pathlib.Path, answers: dict, before: dict | None = None) -> set:
    """Each part of the org's picture in its own file, those that say something new since `before`; the files written."""
    old, written = orgrows.split(before) if before else {}, set()
    for path, doc in orgrows.split(answers).items():
        if doc != old.get(path):
            (out / path).parent.mkdir(parents=True, exist_ok=True)
            (out / path).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
            written.add(path)
    return written


def cmd_add_built(args) -> int:
    """Components and fields a build just created, added to the library as it is: no org read, no removal."""
    lib = read_library(args.library, newest=True)
    if lib["index"] is None:
        print("No component library for this org yet: nothing to add. Offer the first pull instead (references/org-components.md).")
        return 2
    if not savedlibrary.of_org(lib["index"], args.org):
        print(f"{savedlibrary.of_another(lib['index'])} ({args.org}), so nothing was put into it: a resync with this org brings in what was built.")
        return 3
    built = load(args.built, {})
    raw = {"queries": {"components": {"records": built.get("components") or []}}}
    for key in ("forms_mdt", "sections_mdt", "fields_mdt"):
        raw["queries"][key] = {"records": built.get(key) or []}
    for row in built.get("components") or []:
        raw["queries"][f"json:{row.get('Id')}"] = {"records": [row]}
    for obj, fields in (built.get("fields") or {}).items():
        obj = canonical_object(obj)
        old = (((lib["fields"].get("objects") or {}).get(obj) or {}).get("fields") or {})
        rows = [{"QualifiedApiName": n, "Label": f.get("label"), "DataType": f.get("type"), "InlineHelpText": f.get("help"), "FieldDefinition": {"QualifiedApiName": f.get("of")},
                 "IsPermissionable": not f.get("closed")} for n, f in old.items()]
        rows = [r for r in rows if r["QualifiedApiName"] not in {ns(f.get("QualifiedApiName") or f.get("name")) for f in fields}]
        rows += [{"QualifiedApiName": ns(f.get("QualifiedApiName") or f.get("name")), "Label": f.get("Label") or f.get("label"),
                  "DataType": f.get("DataType") or f.get("type"), "InlineHelpText": f.get("InlineHelpText") or f.get("help")} for f in fields]
        raw["queries"][f"fields:{obj}"] = {"records": rows}
        values = [{"EntityParticle": {"QualifiedApiName": n}, "Value": v if isinstance(v, str) else v.get("value"),
                   "Label": v if isinstance(v, str) else v.get("label")} for n, f in old.items() for v in f.get("values") or [] if isinstance(f.get("values"), list)]
        values += [{"EntityParticle": {"QualifiedApiName": ns(f.get("QualifiedApiName") or f.get("name"))}, "Value": v if isinstance(v, str) else v.get("value"),
                    "Label": v if isinstance(v, str) else v.get("label")} for f in fields for v in f.get("values") or []]
        raw["queries"][f"values:{obj}:1"] = {"records": values}
    before = lib["fields"].get("objects") or {}
    components, problems = parsed(raw, None, lib["fields"])
    new_objects = sorted(objects_in(components) | {canonical_object(o) for o in built.get("fields") or {}})
    fdoc = field_doc(raw, lib["fields"], [o for o in new_objects if o in {canonical_object(x) for x in built.get("fields") or {}}])
    for obj, entry in fdoc.items():
        if obj not in before or orgrows.in_part(before[obj]):  # no sync read it: what is not listed is not known, until one does
            entry["partial"] = True
    org = (lib["index"] or {}).get("org") or {}
    held = orgrows.load((savedlibrary.read(args.library) or {}).get("folders") or [])
    more = bool(held and any(built.get(k) for k in ("forms", "sets", "opens", "components", "forms_mdt")))
    result = assemble(components, fdoc, lib, org, pathlib.Path(args.out), False, None, args.kit_version, problems, args.forms_files, more=more)
    if more:
        result["write"] = sorted({*result["write"], *put_answers(pathlib.Path(args.out), orgrows.made(held.held, built), held.held)})
        dump(pathlib.Path(args.out) / "publish.json", result)
    print(f"Added {len(components)} component(s) and the fields of {len(fdoc)} object(s). Publish {len(result['write'])} file(s): "
          f"{pathlib.Path(args.out) / 'publish.json'}")
    savedlibrary.whole(args.out, result["write"], (savedlibrary.read(args.library) or {}).get("folders") or [])
    savedlibrary.mark(args.library, args.out)
    return 0


def age_text(last: str | None, at: datetime | None = None) -> str:
    return orgrows.synced(last, at)


def add_answers(raw: dict, given: dict, index: dict | None) -> list[str]:
    """The answers of one round, each under its query's key, put in together. What is still to run is printed after them, so an answer that came is never asked for again."""
    out = []
    for q in next_queries(raw, index):
        answer = given.get(q["key"])
        if answer is None:
            continue
        if q["key"].startswith(CATALOG + "@"):
            out.append(add_catalog(raw, q["key"], answer))
            continue
        out.append(add(raw, q["key"], answer))
    return out


def probe_queries(index: dict) -> list:
    out = [dict(ocqueries.PROBE[0])]
    for obj in index.get("objects") or []:
        out.append({"key": f"fields:{obj}", "optional": True, "soql": f"SELECT QualifiedApiName FROM EntityParticle WHERE EntityDefinition.QualifiedApiName = '{obj}'",
                    "why": f"has a {obj} field been added or deleted since the last refresh?"})
    return out


def probe(index: dict, results: dict) -> list:
    """What changed since the last refresh, as lines; [] when nothing the probe can see did."""
    base, out = index.get("probe") or {}, []
    rows = results.get("components") or []
    row = rows[0] if rows else {}
    n, last = val(row, "n") if val(row, "n") is not None else val(row, "expr0"), val(row, "latest") or val(row, "last") or val(row, "expr1")
    was = base.get("components") or {}
    if rows and (n != was.get("n") or str(last or "")[:19] != str(was.get("last") or "")[:19]):
        out.append(f"Form Components: {was.get('n')} then, {n} now; last change {was.get('last')} then, {last} now")
    for obj, sig in (base.get("fields") or {}).items():
        if f"fields:{obj}" in results and digest(sorted(str(val(r, "QualifiedApiName")).lower() for r in results[f"fields:{obj}"])) != sig:
            out.append(f"{obj}: a field was added or deleted")
    return out


def rows_of(path: str) -> list:
    """The rows of one saved answer; a file that is not there, or holds none that can be told, is an error and never no rows."""
    try:
        return savedanswers.rows(json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig")))
    except savedanswers.Refused:
        raise
    except (OSError, ValueError) as error:
        raise SystemExit(f"Stopped: the answer in {path} is not taken ({savedanswers.what(error)}). Nothing was put in.") from None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("next-queries")
    p.add_argument("raw")
    p.add_argument("--library")
    p.add_argument("--object", action="append", default=[], help="an object the form asks about, read too when no component uses it")
    p = sub.add_parser("add")
    p.add_argument("raw")
    p.add_argument("--key")
    p.add_argument("--answers", help="a whole round at once: a folder with a file for each key, one JSON file by key, or - with each key's own line on the input")
    p.add_argument("--library")
    p.add_argument("--records-file")
    p.add_argument("--error")
    customer_help = {"my_domain": "the connected org's address (sf org display's Instance Url, or a Salesforce page's address "
                                  "the person pasted): its My Domain name says which customer it is",
                     "customer": "the customer's My Domain name the person confirmed, when no address can be read"}
    p = sub.add_parser("customer")
    p.add_argument("raw")
    p.add_argument("--library")
    for name in ("build", "add-built"):
        p = sub.add_parser(name)
        p.add_argument("built" if name == "add-built" else "raw")
        p.add_argument("--out", required=True)
        p.add_argument("--library", required=name == "add-built")
        if name == "add-built":
            p.add_argument("--org", required=True, metavar="ID", help="the org it was made in: a library last synced with another one does not take it")
        p.add_argument("--kit-version")
        p.add_argument("--forms-files", choices=("copy", "none"), default="copy",
                       help="copy: FlowToolKit Forms' bundle, tokens and libraries go into the library, so its previews run (default)")
    for p in (sub.choices["customer"], sub.choices["build"]):
        p.add_argument("--my-domain", help=customer_help["my_domain"])
        p.add_argument("--customer", help=customer_help["customer"])
    for name in ("age", "probe-queries", "probe", "find", "closest", "as-catalog-raw", "link-canvas"):
        p = sub.add_parser(name)
        if name == "link-canvas":
            p.add_argument("canvas")
            p.add_argument("--url")
        p.add_argument("--library", required=True)
        if name == "probe":
            p.add_argument("--result", action="append", default=[], help="key=rows.json, one per probe query")
        if name == "closest":
            p.add_argument("--ask", action="append", default=[], help="one question of the block, once for each")
            p.add_argument("--block", help="the block's component JSON, instead of --ask")
            p.add_argument("--object", help="the object the answers are saved on (default Form Submission)")
        if name == "find":
            p.add_argument("words", nargs="?", default="")
            p.add_argument("--object")
            p.add_argument("--limit", type=int, default=12)
        if name == "as-catalog-raw":
            p.add_argument("--raw", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "next-queries":
        raw = begun(load(args.raw, {}))
        if args.object:
            raw["also"] = sorted({*(raw.get("also") or []), *map(canonical_object, args.object)})
        dump(pathlib.Path(args.raw), raw)
        print(json.dumps(next_queries(raw, read_library(args.library)["index"]), indent=1))
        return 0
    if args.cmd == "add":
        raw = load(args.raw, {})
        if not args.key and not args.answers:
            ap.error("add takes --answers, or one --key")
        if args.key and not args.records_file and args.error is None:
            ap.error("add --key takes --records-file, or --error")
        if raw.get("built"):
            print("Stopped: this sync is finished and its library is built. next-queries starts a new one, which asks for everything again. Nothing was put in.")
            return 1
        since = moment(raw["started"]) if raw.get("started") else 0
        if args.records_file and pathlib.Path(args.records_file).exists() and pathlib.Path(args.records_file).stat().st_mtime < since:
            print(f"Stopped: {args.records_file} was saved before this sync began, so it holds an older answer. Nothing was put in: run {args.key} again.")
            return 1
        if args.answers:
            index = read_library(args.library)["index"]
            asked = {q["key"]: q.get("soql") or q["key"] for q in next_queries(raw, index)}
            try:
                given = savedanswers.typed(sys.stdin.read(), asked, since) if args.answers == "-" else savedanswers.saved(args.answers, asked)
                if args.answers != "-":  # an answers folder of an earlier sync answers nothing of this one
                    given = {k: v for k, v in given.items() if k not in asked or savedanswers.saved_at(args.answers, k) >= since}
            except ValueError as error:
                print(f"Stopped: {error}. Nothing was put in.")
                return 1
            print("\n".join(add_answers(raw, given, index)))
            dump(pathlib.Path(args.raw), raw)
            left = next_queries(raw, index)
            print("All in: build the library now." if not left else f"{len(left)} still to run, in one message. An answer that is in is never asked for again:\n" + json.dumps(left, indent=1))
            return 0
        if args.key.startswith(CATALOG + "@"):  # one formCatalog page: the action's answer as it came back
            print(add_catalog(raw, args.key, load(args.records_file) if args.records_file else [{"errorCode": "FAILED", "message": args.error or ""}]))
        else:
            try:
                print(add(raw, args.key, rows_of(args.records_file) if args.records_file else [], args.error))
            except savedanswers.Refused as why:
                print(add(raw, args.key, error=str(why)))
        dump(pathlib.Path(args.raw), raw)
        return 0
    if args.cmd == "customer":
        code, line, _ = which_customer(load(args.raw, {}), read_library(args.library)["index"], args.my_domain, args.customer)
        print(line)
        return code
    if args.cmd == "build":
        return cmd_build(args)
    if args.cmd == "add-built":
        return cmd_add_built(args)
    lib = read_library(args.library, newest=True)
    index = lib["index"]
    if index is None:
        print("No component library found in that folder (project/org-components.json).")
        return 2
    if args.cmd == "age":
        print(age_text(index.get("last_refresh")))
    elif args.cmd == "probe-queries":
        print(json.dumps(probe_queries(index), indent=1))
    elif args.cmd == "probe":
        try:
            changes = probe(index, {k: rows_of(v) for k, v in (r.split("=", 1) for r in args.result)})
        except savedanswers.Refused as why:
            print(f"The probe could not be read: {why}")
            return 1
        print("\n".join(changes + [REFRESH_QUESTION]) if changes else "No change the probe can see since the last refresh.")
        return 2 if changes else 0
    elif args.cmd == "find":
        print(siblings.version_line())  # said once in this chat's first reply (issue 793)
        words = [w.lower() for w in args.words.split()]
        hits = []
        # Mapped components first: their Form Template Mapping makes them the valuable ones for form templates
        for c in sorted(index.get("components") or [], key=lambda c: not c.get("mapped")):
            text = " ".join(str(c.get(k) or "") for k in ("name", "label", "description", "folder", "org_folder", "object")).lower() + " " + " ".join(c.get("tags") or []).lower()
            if (not words or all(w in text for w in words)) and (not args.object or canonical_object(args.object) in [c.get("object")] + c.get("objects", [])):
                hits.append(c)
        for c in hits[:args.limit]:
            print(f"{c['folder']}/{c['name']} ({c['kind']}, {c.get('object')}): {c['label']}; {c['fields']} fields; tags {', '.join(c['tags'])}"
                  + ("; mapped to Form Submission" + (f" (lookup {c['lookup_field']})" if c.get("lookup_field") not in (None, "ALL") else "")
                     if c.get("mapped") else ""))
        print(f"{len(hits)} of {len(index.get('components') or [])} components match."
              + ("" if hits or not words else " That is these words only, never an answer about a block of questions: closest names the nearest components, with their scores."))
    elif args.cmd == "closest":
        return closest(index, lib["fields"], args)
    elif args.cmd == "as-catalog-raw":
        raw = load(args.raw, {"queries": {}})
        for obj, d in ((lib["fields"] or {}).get("objects") or {}).items():
            raw.setdefault("queries", {})[f"fields:{obj}"] = {"records": [{"QualifiedApiName": n, "Label": f.get("label"), "DataType": f.get("type")}
                                                                          for n, f in d["fields"].items()], "from": "component library fields.json"}
        dump(pathlib.Path(args.raw), raw)
        print(f"Put the fields of {len((lib['fields'] or {}).get('objects') or {})} object(s) into {args.raw}: org-catalog skips their field read.")
    elif args.cmd == "link-canvas":
        return link_canvas(pathlib.Path(args.canvas), index, args.url)
    return 0


def closest(index: dict, fields: dict | None, args) -> int:
    """The nearest components to a block about to be built, by label and score, whatever the score (issue 679: chat said none of the
    org's 20 components asks these questions, and named none of them)."""
    if args.block:
        block = load(args.block, {})
        root = ns(json.dumps(block))
        obj = canonical_object(args.object or val(block, "ObjectApiName__c") or SUBMISSION)
        design, _, _ = ocbuild.json_fields(json.loads(root), obj, {})
    else:
        obj = canonical_object(args.object or SUBMISSION)
        design = [{"object": obj, "field": None, "label": q} for q in args.ask]
    if not design:
        print("Give the block's questions: --ask \"<question>\" once for each, or --block <the component's JSON>.")
        return 2
    found = ocmatch.closest(design, ocmatch.library_components(index, fields))
    if not found:
        print("The component library lists no component with its fields, so there is nothing to compare.")
        return 0
    print(f"The closest of the org's {len(index.get('components') or [])} components to these {len(design)} question(s), by score (1.0 asks exactly these):")
    for row, fit in found:
        print(f"- {row['label']} ({row['name']}, {row['kind']}), score {fit['score']}: asks {fit['held']} of the {fit['asked']}"
              + (f" ({', '.join(str(p['design']) for p in fit['pairs'])})" if fit["pairs"] else "") + f"; {len(fit['unused'])} of its {fit['fields']} fields are not asked here")
    print("Say these by label and score before the block is designed, with your recommendation: reuse, extend or new.")
    return 0


def link_canvas(path: pathlib.Path, index: dict, url: str | None) -> int:
    """Link the library on a canvas beside FlowToolKit Forms (the canvas keeps every system it does not draw itself)."""
    canvas = load(path, {})
    systems = [s for s in canvas.get("designSystems") or [] if s.get("namespace") != index["namespace"]]
    if len(systems) >= 4:
        print("Not linked: a canvas holds four design systems at most, and this one has four.")
        return 2
    system = {"title": index["title"], "namespace": index["namespace"], "version": index.get("last_refresh"), "copiedAt": now()}
    if url:
        system["artifact"] = url
    canvas["designSystems"] = systems + [system]
    dump(path, canvas)
    print(f"Linked {index['title']} beside {', '.join(s.get('title', '') for s in systems) or 'nothing else'} on {path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
