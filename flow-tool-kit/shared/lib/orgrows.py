"""What a build needs to know of an org, kept in the org's component library, so that no form chat reads the org (issue 753).

A chat read the org a second time because its answers were not saved, made a field the org had, and said a field was missing because an old list
said so. The library is the one place the org is read into (org_components.py: the first pull and a refresh). Here is what that read collects for a build,
beside the fields and the components, and the answers it gives to the build's own questions:

    READS     the queries of the sync, each with its key; `collect` keeps their rows
    FILES     where they are kept, a file for each part of the org's picture: its forms, its styles, who may see and fill in what, what somebody not signed in sees, and what else
              is set up. Each has the same shape ("tables"), so a file of another kind can stand beside them
    Library   answers a query from the library's files, with the rows the org would give. A query about something the library does not hold raises NotHeld:
              nothing is guessed, and nobody reads the org for it: the person is told how old the library is and offered a resync
    made      what a build created, put into the same files as it is created

The queries are SOQL as the build writes it: one table, conditions joined with AND, OR and NOT, =, !=, IN, LIKE and one level of a query in an IN, COUNT and GROUP BY.
Python 3 standard library only.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re

import headings

N = "FlowToolKit__"
FORMS, STYLES, ACCESS, GUESTS, SETUP = (f"project/org-{x}.json" for x in ("forms", "styles", "access", "guests", "setup"))
INDEX, FIELDS = "project/org-components.json", "project/fields.json"
PACKAGE = tuple(N + x for x in ("Form_Template__c", "Form_Template_Page__c", "Form_Template_Page_Section__c"))
SUBMISSION = N + "Form_Submission__c"
SET_COLUMNS = ("Id", "Name", "Label", "Description", "NamespacePrefix", "IsOwnedByProfile", "Type", "LicenseId", "PermissionSetGroupId", "HasActivationRequired", "CreatedById")
THEME, DEFAULTS, PAGES = f"{N}Form_Theme__mdt", f"{N}Form_Style_Defaults__c", "org_pages"
FILES = {FORMS: (N + "Form_Template__c",), STYLES: (THEME, DEFAULTS), ACCESS: ("PermissionSet", "opens", "User"), GUESTS: ("Site", "PermissionSetAssignment", "guest opens"),
         SETUP: ("package", N + "Form_Component__c", N + "Form_Field__mdt", "UserPermissionAccess", "ContentAsset", "FlowDefinitionView", "LightningComponentBundle")}
SHUT = "Flow Tool Kit keeps an org's Form Style defaults to itself, so no read from outside the package answers"

# {key: (the table it fills, the query, whether it is a Tooling query, page size or None)}
READS = {
    **{f"org_fields:{obj}": ("package", f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}'", False, None) for obj in PACKAGE},
    "org_sets": ("PermissionSet", f"SELECT {', '.join(SET_COLUMNS)} FROM PermissionSet WHERE IsOwnedByProfile = false", False, 1000),
    "org_guest_sets": ("PermissionSetAssignment", "SELECT AssigneeId, PermissionSetId FROM PermissionSetAssignment WHERE Assignee.UserType = 'Guest'", False, None),
    "org_sites": ("Site", "SELECT MasterLabel, GuestUserId FROM Site WHERE Status = 'Active' AND GuestUserId != null", False, None),
    "org_me": ("UserPermissionAccess", "SELECT Id, PermissionsViewSetup FROM UserPermissionAccess", False, None),
    "org_forms": (N + "Form_Template__c", f"SELECT Id, Name, {N}IsActive__c, {N}Theme__c FROM {N}Form_Template__c", False, 1000),
    PAGES: ("pages", f"SELECT Id, {N}Form_Template__c, {N}Page_Label__c, {N}Position__c FROM {N}Form_Template_Page__c", False, 1000),
    "org_assets": ("ContentAsset", "SELECT Id, DeveloperName, NamespacePrefix, IsVisibleByExternalUsers FROM ContentAsset", False, 500),
    "org_flows": ("FlowDefinitionView", "SELECT ApiName, NamespacePrefix, IsActive FROM FlowDefinitionView", False, None),
    "org_lwcs": ("LightningComponentBundle", "SELECT DeveloperName, NamespacePrefix FROM LightningComponentBundle", True, None),
    "org_themes": (THEME, f"SELECT QualifiedApiName, {', '.join(N + f for f in headings.THEME_FIELDS)} FROM {THEME}", False, None),
}
OPENS, GUEST_OPENS, ME, STYLE = "org_opens", "org_guest_opens", "org_user", "org_style"  # these wait for an answer: the objects the components use, which account this is, and whose org
PAGE = 1000


class NotHeld(LookupError):
    """The library does not hold what was asked."""


def opens_soql(objects, guest: bool = False) -> str:
    """Who opens each field of these objects: the sets nobody's profile owns, or the profiles of the sites' guests."""
    # Salesforce's own standard sets open no field of the org's own, and their rows' Ids follow no order a page could go on from
    whose = "Parent.IsOwnedByProfile = true AND Parent.Profile.UserType = 'Guest'" if guest else "Parent.IsOwnedByProfile = false AND Parent.IsCustom = true"
    listed = ", ".join(f"'{o}'" for o in sorted(objects))
    return f"SELECT Id, Field, ParentId, PermissionsEdit FROM FieldPermissions WHERE PermissionsRead = true AND {whose} AND SobjectType IN ({listed})"


def style_soql(org) -> str | None:
    """The org's own Form Style defaults, whichever tokens its version has: only in the org the package is made in. None in every other, where the setting is shut (SHUT)."""
    return f"SELECT SetupOwnerId, FIELDS(CUSTOM) FROM {DEFAULTS} WHERE SetupOwnerId = '{part(org, 'Id')}' LIMIT 1" if headings.styles_open(part(org, "NamespacePrefix")) else None


def me_soql(rows) -> str | None:
    """The account the connector runs as: that read's own row has the user's Id, with a prefix of its own."""
    found = str(next((part(r, "Id") for r in rows or []), "") or "")
    return f"SELECT Id, Name, Username, UserType, IsActive FROM User WHERE Id = '005{found[3:]}'" if len(found) in (15, 18) else None


def part(row, path: str):
    """A row's value at a path, whether the answer is nested or flat."""
    if not isinstance(row, dict):
        return None
    if path in row:
        return row[path]
    head, _, rest = path.partition(".")
    return part(row.get(head), rest) if rest else None


def in_part(entry) -> bool:
    """An object of fields.json that no sync read: it holds what the builds added to it and nothing else. What it lists is there; of anything else on that object nothing is known, never that it is not
    there (issue 770: one new Contact field, and every other field of Contact was drawn as new)."""
    return isinstance(entry, dict) and bool(entry.get("partial"))


def marked(fields: dict, objects) -> dict:
    """fields.json with that mark on every object the library's own list (`objects`, what its last sync read) lacks. A release before the mark put one added field there with none, and those libraries
    are in people's accounts: until a resync, each other field of that object was "not there". objects: None when the library keeps no such list; then nothing is known against what it says."""
    held = (fields or {}).get("objects")
    if objects is None or not isinstance(held, dict):
        return fields or {}
    return {**fields, "objects": {o: {**e, "partial": True} if isinstance(e, dict) and o not in objects else e for o, e in held.items()}}


def clean(row):
    return {k: clean(v) for k, v in row.items() if k != "attributes"} if isinstance(row, dict) else row


def asks(fields_rows, settings_rows) -> list[dict]:
    """What each metadata component asks, from the two reads the library makes of it already: the fields' rows and their settings. Of the settings only what a build says is kept: the label, and
    how wide the question is (issue 816)."""
    settings = {str(part(r, "QualifiedApiName")): r for r in settings_rows}
    out = []
    for r in fields_rows:
        own = settings.get(str(part(r, "QualifiedApiName"))) or {}
        try:
            config = json.loads(part(own, N + "config__c") or "{}") or {}
            said = {k: config[k] for k in (N + "customLabel__c", N + "widthLarge__c") if config.get(k)}
        except (ValueError, AttributeError):
            said = {}
        out.append({N + "Form__r": {"QualifiedApiName": part(r, N + "Form__r.QualifiedApiName")}, N + "fieldName__r": {"QualifiedApiName": part(r, N + "fieldName__r.QualifiedApiName")},
                    N + "required__c": part(own, N + "required__c") in (True, "true"), N + "Delete__c": part(r, N + "Delete__c") in (True, "true"),
                    N + "config__c": json.dumps(said) if said else None, N + "position__c": part(r, N + "position__c")})
    return out


IMPLIED = {"Site": {"Status": "Active"}, "PermissionSetAssignment": {"Assignee": {"UserType": "Guest"}}}  # what a read was held to, and its rows do not say


def with_pages(forms: list, pages: list, sections: list) -> list[dict]:
    """Each Form Template with its pages in order, and on each its sections in order: the title, the kind and the component each shows. Sections are read on active forms alone."""
    place = lambda r: float(part(r, N + "Position__c") or 0)  # noqa: E731
    on_page, on_form = {}, {}
    for s in sorted(sections, key=place):
        title = part(s, N + "Header_Title__c") or part(s, N + "Title__c")
        on_page.setdefault(str(part(s, N + "Form_Template_Page__c"))[:15], []).append(
            {"title": title, "kind": part(s, N + "Component_Type__c"), "component": part(s, N + "FormQualifiedApiName__c"), **({"questions": s["questions"]} if s.get("questions") else {})})
    for p in sorted(pages, key=place):
        on_form.setdefault(str(part(p, N + "Form_Template__c"))[:15], []).append({"label": part(p, N + "Page_Label__c"), "sections": on_page.get(str(p.get("Id"))[:15], [])})
    return [{**clean(f), "pages": on_form.get(str(f.get("Id"))[:15], [])} for f in forms]


def split(answers: dict) -> dict:
    """{file: its part}, every one with when it was read and what the org refused."""
    head = {k: answers.get(k) for k in ("v", "at", "namespace", "objects")}
    return {path: {**head, "refused": {k: v for k, v in (answers.get("refused") or {}).items() if k in tables}, "tables": {t: answers["tables"][t] for t in tables if t in answers["tables"]}}
            for path, tables in FILES.items()}


def joined(parts: list) -> dict:
    """The files as one again."""
    first = parts[0] if parts else {}
    return {**{k: first.get(k) for k in ("v", "at", "namespace", "objects")}, "refused": {k: v for p in parts for k, v in (p.get("refused") or {}).items()},
            "tables": {k: v for p in parts for k, v in (p.get("tables") or {}).items()}}


def package_fields(key: str, rows_of) -> list:
    """One of the package's own objects, from the read of all its fields: FieldDefinition lists the same names and one more, which every object has (checked in an org on 2026-12-24)."""
    kind, _, obj = key.partition(":")
    rows = rows_of("fields:" + obj) if kind == "org_fields" else []
    return [{"QualifiedApiName": part(r, "QualifiedApiName")} for r in rows] + [{"QualifiedApiName": "UserRecordAccessId"}] if rows else []


def collect(rows_of, error_of, objects, namespace, components, asked, stamp: str) -> dict:
    """What the sync's answers say, whole (split puts it into its files). rows_of(key): every row of a read, its pages together; error_of(key): what the org said when it refused one, or None.
    components: [(Id, name, whether it is a record component)]; asked: what the metadata ones ask (asks)."""
    tables, refused = {}, {}
    for key, (table, *_rest) in READS.items():
        if table == "package":
            tables.setdefault("package", {})[key.split(":", 1)[1]] = sorted(str(part(r, "QualifiedApiName")) for r in rows_of(key))
        elif key == PAGES:
            continue
        elif error_of(key):
            refused[table] = error_of(key)
        elif key == "org_forms":
            tables[table] = with_pages(rows_of(key), rows_of(PAGES), rows_of("template_sections"))
        else:
            tables[table] = [{**clean(r), **IMPLIED.get(table, {})} for r in rows_of(key)]
    tables[N + "Form_Field__mdt"] = asked
    tables[N + "Form_Component__c"] = [{"Id": i if record else None, N + "QualifiedApiName__c": name, "RecordType": {"DeveloperName": "Record_Component" if record else "Metadata_Component"}} for i, name, record in sorted(components, key=lambda c: str(c[1]))]
    tables["User"] = [clean(r) for r in rows_of(ME)]
    if error_of(STYLE) or not headings.styles_open(namespace):
        refused[DEFAULTS] = error_of(STYLE) or SHUT
    else:
        tables[DEFAULTS] = [{k: v for k, v in clean(r).items() if v is not None} for r in rows_of(STYLE)]
    for key, table in ((OPENS, "opens"), (GUEST_OPENS, "guest opens")):
        tables[table] = {}
        if error_of(key):
            refused[table] = error_of(key)
        for r in rows_of(key):
            obj, _, name = str(part(r, "Field")).partition(".")
            tables[table].setdefault(str(part(r, "ParentId")), {}).setdefault(obj, {"edit": [], "read": []})["edit" if part(r, "PermissionsEdit") in (True, "true") else "read"].append(name)
    return {"v": 1, "at": stamp, "namespace": namespace or None, "objects": sorted(objects), "tables": tables, "refused": refused}


# ---------------------------------------------------------------- SOQL, as the build writes it
TOKEN = re.compile(r"\s*(?:('(?:[^'\\]|\\.)*')|(!=|<=|>=|=|<|>|\(|\)|,)|([^\s(),=!<>']+))")


class _Query:
    def __init__(self, soql: str):
        self.soql, self.tokens, at = soql, [], 0
        while at < len(soql.rstrip()):
            found = TOKEN.match(soql, at)
            if not found:
                raise NotHeld(f"a query of another shape ({soql[:80]})")
            self.tokens.append(("text", re.sub(r"\\(.)", r"\1", found[1][1:-1])) if found[1] is not None else ("word", found[2] or found[3]))
            at = found.end()
        self.at = 0
        self.read()

    def peek(self, *words) -> bool:
        kind, value = self.tokens[self.at] if self.at < len(self.tokens) else ("end", "")
        return kind == "word" and value.upper() in words

    def take(self, word: str | None = None):
        if self.at >= len(self.tokens) or word and not self.peek(word):
            raise NotHeld(f"a query of another shape ({self.soql[:80]})")
        self.at += 1
        return self.tokens[self.at - 1]

    def read(self):
        self.take("SELECT")
        self.columns = []
        while True:
            name = self.take()[1]
            if self.peek("("):
                self.take("(")
                inner = "" if self.peek(")") else self.take()[1]
                self.take(")")
                name = f"{name.upper()}({inner})"
            alias = name if self.peek(",", "FROM") else self.take()[1]
            self.columns.append((name, alias))
            if not self.peek(","):
                break
            self.take(",")
        self.take("FROM")
        self.table = self.take()[1]
        self.where = self.either() if self.peek("WHERE") and self.take() else None
        self.group = self.listed_words("GROUP") if self.peek("GROUP") else []
        self.order = self.listed_words("ORDER") if self.peek("ORDER") else []
        self.limit = int(self.take()[1]) if self.peek("LIMIT") and self.take() else None

    def listed_words(self, word: str) -> list:
        self.take(word)
        self.take("BY")
        out = []
        while True:
            name, down = self.take()[1], False
            while self.peek("ASC", "DESC", "NULLS", "LAST", "FIRST"):
                down = self.take()[1].upper() == "DESC" or down
            out.append((name, down))
            if not self.peek(","):
                return out
            self.take(",")

    def either(self):
        parts = [self.both()]
        while self.peek("OR") and self.take():
            parts.append(self.both())
        return parts[0] if len(parts) == 1 else ("or", parts)

    def both(self):
        parts = [self.one()]
        while self.peek("AND") and self.take():
            parts.append(self.one())
        return parts[0] if len(parts) == 1 else ("and", parts)

    def one(self):
        if self.peek("NOT") and self.take():
            return ("not", self.one())
        if self.peek("(") and self.take():
            inside = self.either()
            self.take(")")
            return inside
        column, op = self.take()[1], self.take()[1].upper()
        if op == "NOT":
            self.take("IN")
            return ("not", ("in", column, self.values()))
        if op == "IN":
            return ("in", column, self.values())
        return (op, column, self.value())

    def value(self):
        kind, value = self.take()
        if kind == "text":
            return value
        known = {"null": None, "true": True, "false": False}
        return known[value.lower()] if value.lower() in known else float(value) if re.fullmatch(r"-?\d+(\.\d+)?", value) else value

    def values(self):
        self.take("(")
        if self.peek("SELECT"):
            depth, start = 1, self.at
            while depth:
                depth += 1 if self.peek("(") else -1 if self.peek(")") else 0
                self.take()
            inside = object.__new__(_Query)
            inside.soql, inside.tokens, inside.at = self.soql, self.tokens[start:self.at - 1], 0
            inside.read()
            return inside
        out = []
        while not self.peek(")"):
            out.append(self.value())
            if self.peek(","):
                self.take(",")
        self.take(")")
        return out


def _plain(value):
    return value.casefold() if isinstance(value, str) else {"true": True, "false": False}.get(value, value) if not isinstance(value, bool) else value


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return str(a).lower() == str(b).lower()
    if isinstance(a, str) and isinstance(b, str) and re.fullmatch(r"\w{18}", a + "xxx"[:18 - len(a)] if len(a) == 15 else a) and re.fullmatch(r"\w{15}(\w{3})?", b) and a[:3].isalnum() and any(c.isdigit() for c in a[:5]):
        return a[:15] == b[:15]  # an Id, in its short or its long form
    return _plain(a) == _plain(b)


def _wanted(where, column: str) -> list | None:
    """The values a condition holds a column to; None when it holds it to none."""
    if not where:
        return None
    if where[0] == "and":
        return next((v for v in (_wanted(w, column) for w in where[1]) if v is not None), None)
    if where[0] == "in" and where[1] == column and isinstance(where[2], list):
        return where[2]
    return [where[2]] if where[0] == "=" and where[1] == column else None


class Library:
    """One component library's files, asked in the build's own words."""

    whole, of = True, None
    lacks: set | None = None  # while a design is asked (`part`): the objects an answer is without. None: the question is not answered (NotHeld)

    def __init__(self, index: dict, fields: dict, answers: dict):
        self.index, self.fields, self.held = index, marked(fields or {}, answers.get("objects")), answers
        self.tables = answers.get("tables") or {}

    # ------------------------------------------------ which org, and how old
    def organization(self) -> dict:
        org, here = self.index.get("org") or {}, self.environment()
        return {"Id": here.get("org_id") or org.get("id"), "Name": org.get("name"), "IsSandbox": bool(here.get("is_sandbox")), "NamespacePrefix": self.held.get("namespace") or None}

    def environment(self) -> dict:
        """The environment a build from it is for: the one the form names (`of`, its Id) when the library was read there too, else the one it was last read in."""
        org = str(self.of or (self.index.get("org") or {}).get("id") or "")[:15]
        return next((e for e in self.index.get("environments") or [] if str(e.get("org_id") or "")[:15] == org), {})

    def me(self) -> dict | None:
        """The account the last sync ran as: a new permission set is given to it, by its record."""
        return next((u for u in self.tables.get("User") or [] if u.get("IsActive") in (True, "true")), None)

    def objects(self) -> set[str]:
        return set((self.fields.get("objects") or {}))

    # ------------------------------------------------ the rows of a table
    def _fields_on(self, where, column: str) -> list[tuple[str, str, dict]]:
        objects = _wanted(where, column)
        known = self.fields.get("objects") or {}
        packaged = self.tables.get("package") or {}
        for obj in objects or []:
            if obj not in packaged and (obj not in known or in_part(known[obj]) and not self._listed(where, known[obj].get("fields") or {})):
                self._without(obj, f"the fields of {obj}")
        out = [(obj, name, f) for obj in (objects if objects is not None else sorted(known)) if obj in known for name, f in (known[obj].get("fields") or {}).items()]
        return out + [(obj, name, {}) for obj in objects or [] if obj not in known for name in packaged.get(obj) or []]

    @staticmethod
    def _listed(where, fields: dict) -> bool:
        """Whether every field that is asked for by its name is one of these."""
        asked = next((x for x in (_wanted(where, c) for c in ("QualifiedApiName", "EntityParticle.QualifiedApiName")) if x is not None), None)
        return asked is not None and {str(x).casefold() for x in asked} <= {n.casefold() for n in fields}

    def known_of(self, obj: str) -> list[str]:
        """The names an object held in part does answer for, with and without their endings. [] for any other: it answers for all or for none."""
        entry = (self.fields.get("objects") or {}).get(obj)
        names = [*(entry.get("fields") or {})] if in_part(entry) else []
        return sorted({*names, *(re.sub(r"__c$", "", n).split("__", 1)[-1] if n.endswith("__c") else n for n in names)})

    def _particles(self, where) -> list[dict]:
        out = []
        for obj, name, f in self._fields_on(where, "EntityDefinition.QualifiedApiName"):
            of = f.get("of") or name
            out.append({"EntityDefinition": {"QualifiedApiName": obj}, "QualifiedApiName": name, "FieldDefinition": {"QualifiedApiName": of}, "IsPermissionable": not f.get("closed"),
                        "DataType": f.get("type"), "Label": f.get("label"), "DeveloperName": re.sub(r"__c$", "", of).split("__", 1)[-1] if of.endswith("__c") else of,
                        "NamespacePrefix": name.split("__")[0] if name.count("__") > 1 else None, "Description": f.get("description")})
        return out

    def _definitions(self, where) -> list[dict]:
        objects, packaged = _wanted(where, "EntityDefinition.QualifiedApiName") or [], self.tables.get("package") or {}
        if objects and all(o in packaged for o in objects):  # listed whole, as this very table lists them
            return [{"EntityDefinition": {"QualifiedApiName": o}, "QualifiedApiName": n} for o in objects for n in packaged[o]]
        rows, out = self._particles(where), {}
        for r in rows:
            of = r["FieldDefinition"]["QualifiedApiName"]
            out[(r["EntityDefinition"]["QualifiedApiName"], of)] = {**r, "QualifiedApiName": of}
        return list(out.values())

    def _choices(self, where) -> list[dict]:
        out = []
        for obj, name, f in self._fields_on(where, "EntityParticle.EntityDefinition.QualifiedApiName"):
            if not isinstance(f.get("values"), list):
                continue
            at = {"EntityDefinition": {"QualifiedApiName": obj}, "QualifiedApiName": name, "Label": f.get("label"), "DataType": f.get("type"),
                  "NamespacePrefix": name.split("__")[0] if name.count("__") > 1 else None}
            out += [{"EntityParticle": at, "Value": v if isinstance(v, str) else v.get("value"), "Label": v if isinstance(v, str) else v.get("label"), "IsActive": True} for v in f["values"]]
        return out

    def _opens(self, where) -> list[dict]:
        objects = _wanted(where, "SobjectType")
        fields = _wanted(where, "Field") or []
        for obj in {*(objects or []), *(str(f).split(".", 1)[0] for f in fields)}:
            if obj not in (self.held.get("objects") or []):
                self._without(obj, f"who opens the fields of {obj}")
        sets = {str(s.get("Id"))[:15]: s for s in self.tables.get("PermissionSet") or []}
        out = []
        for guest, parent, held in [(g, p, h) for g, t in ((False, "opens"), (True, "guest opens")) for p, h in (self.tables.get(t) or {}).items()]:
            row = {**sets.get(parent[:15], {}), "IsOwnedByProfile": guest, "Profile": {"UserType": "Guest" if guest else None}}
            for obj, kinds in held.items():
                out += [{"Field": f"{obj}.{name}", "SobjectType": obj, "ParentId": parent, "Parent": row, "PermissionsRead": True, "PermissionsEdit": kind == "edit"}
                        for kind in ("edit", "read") for name in kinds.get(kind) or []]
        return out

    def _without(self, obj: str, what: str) -> None:
        if self.lacks is None:
            raise NotHeld(what)
        self.lacks.add(obj)

    def _rows(self, query: _Query) -> list[dict]:
        made = {"EntityParticle": self._particles, "FieldDefinition": self._definitions, "PicklistValueInfo": self._choices, "FieldPermissions": self._opens,
                "Organization": lambda _: [self.organization()]}
        if query.table in made:
            return made[query.table](query.where)
        if query.table == "User" and [c for c, _ in query.columns] == ["FullPhotoUrl"]:  # which My Domain this is
            return [{"FullPhotoUrl": f"https://{self.environment().get('my_domain') or ''}/", "IsActive": True, "UserType": "Standard"}]
        if query.table == "User":
            rows = self.tables.get("User") or []
            wanted = _wanted(query.where, "Id")
            if wanted is None or not all(any(_same(r.get("Id"), w) for r in rows) for w in wanted):
                raise NotHeld("other people's user records")
            return rows
        if query.table not in self.tables:
            raise NotHeld(query.table)
        return self.tables[query.table]

    # ------------------------------------------------ the answer
    def part(self, soql: str, tooling: bool = False) -> tuple[list[dict], set[str]]:
        """(the rows, the objects it does not hold): what is here for the others is their whole answer (issue 770: a library with no Contact answered nothing at all). A build asks `answer`,
        which gives a whole answer or none."""
        self.lacks = set()
        try:
            return self.answer(soql, tooling), self.lacks
        finally:
            self.lacks = None

    def answer(self, soql: str, tooling: bool = False) -> list[dict]:
        """The rows the org would give; a read the sync was refused is refused here in the org's own words."""
        query = _Query(soql)
        refused = self.held.get("refused") or {}
        said = refused.get(query.table) or (query.table == "FieldPermissions" and refused.get("guest opens" if "UserType = 'Guest'" in soql else "opens"))
        if said:
            return [{"errorCode": "INSUFFICIENT_ACCESS", "message": str(said)}]
        rows = [r for r in self._rows(query) if self._holds(query.where, r)]
        for column, down in reversed(query.order):
            rows.sort(key=lambda r: ((v := part(r, column)) is None, str(v) if not isinstance(v, (int, float)) else f"{float(v):020.4f}"), reverse=down)
        if any(name.startswith("COUNT(") for name, _ in query.columns) or query.group:
            groups: dict = {}
            for r in rows:
                groups.setdefault(tuple(json.dumps(part(r, c)) for c, _ in query.group), []).append(r)
            rows = [{(alias if alias != name else name.rsplit(".", 1)[-1]): len(of) if name.startswith("COUNT(") else part(of[0], name) for name, alias in query.columns} for of in groups.values()]  # a grouped column comes under its last name
        else:
            for name, _ in query.columns:
                if rows and all(part(r, name) is None and not self._has(r, name) for r in rows):
                    raise NotHeld(f"{name} of {query.table}")
            rows = [self._shaped(r, [name for name, _ in query.columns]) for r in rows]
        return rows[:query.limit] if query.limit is not None else rows

    @staticmethod
    def _has(row: dict, path: str) -> bool:
        """Whether the row was read with that column, empty or not."""
        head, _, rest = path.partition(".")
        return path in row or head in row and (not rest or row[head] is None or isinstance(row[head], dict) and Library._has(row[head], rest))

    @staticmethod
    def _shaped(row: dict, names: list[str]) -> dict:
        out: dict = {}
        for name in names:
            keys, node = name.split("."), out
            for key in keys[:-1]:
                node = node.setdefault(key, {})
            node[keys[-1]] = part(row, name)
        return out

    def _holds(self, where, row) -> bool:
        if where is None:
            return True
        op = where[0]
        if op in ("and", "or"):
            return (all if op == "and" else any)(self._holds(w, row) for w in where[1])
        if op == "not":
            return not self._holds(where[1], row)
        column, wanted = where[1], where[2]
        if not self._has(row, column):
            raise NotHeld(f"{column} of what was asked")
        value = part(row, column)
        if op == "in":
            if isinstance(wanted, _Query):
                inside = wanted
                wanted = [part(r, inside.columns[0][0]) for r in self._rows(inside) if self._holds(inside.where, r)]
            return any(_same(value, w) for w in wanted)
        if op == "=":
            return _same(value, wanted)
        if op == "!=":
            return not _same(value, wanted)
        if op == "LIKE":
            return bool(re.fullmatch("".join(".*" if c == "%" else "." if c == "_" else re.escape(c) for c in str(wanted)), str(value or ""), re.I | re.S))
        raise NotHeld(f"a comparison with {op}")


# ---------------------------------------------------------------- what a build made, put in as it is made
def made(answers: dict, what: dict) -> dict:
    """The kept answers with what a build just created. what: {"forms": [{"Id", "Name"}], "sets": [a PermissionSet's row], "opens": {set Id: ["Object.Field"]}, "components" and
    "forms_mdt" and "fields_mdt": the rows of a component}. Nothing is taken out but an earlier row of the same component."""
    out = json.loads(json.dumps(answers))
    tables = out.setdefault("tables", {})
    for table, rows in ((N + "Form_Template__c", what.get("forms") or []), ("PermissionSet", what.get("sets") or [])):
        there = tables.setdefault(table, [])
        for row in rows:
            earlier = next((r for r in there if _same(r.get("Id"), row.get("Id"))), None)
            if earlier is not None:
                earlier.update(row)  # a build that stopped half-way, and went on
            else:
                there.append({**({c: None for c in SET_COLUMNS} if table == "PermissionSet" else {}), **row})
    names = {str(part(r, N + "QualifiedApiName__c")): r.get("Id") for r in what.get("components") or []}
    names.update({str(part(r, "QualifiedApiName")): None for r in what.get("forms_mdt") or []})
    if names:
        table = tables.setdefault(N + "Form_Component__c", [])
        table[:] = [r for r in table if part(r, N + "QualifiedApiName__c") not in names] + [
            {"Id": i, N + "QualifiedApiName__c": name, "RecordType": {"DeveloperName": "Record_Component" if i else "Metadata_Component"}} for name, i in sorted(names.items())]
        asked = tables.setdefault(N + "Form_Field__mdt", [])
        asked[:] = [r for r in asked if part(r, N + "Form__r.QualifiedApiName") not in names] + asks(what.get("fields_mdt") or [], what.get("fields_mdt") or [])
    for parent, fields in (what.get("opens") or {}).items():
        held = tables.setdefault("opens", {}).setdefault(parent, {})
        for field in fields:
            obj, _, name = field.partition(".")
            kinds = held.setdefault(obj, {"edit": [], "read": []})
            if name not in kinds["edit"]:
                kinds["edit"].append(name)
    return out


def load(folders) -> Library | None:
    """The library in these folders, newest first (savedlibrary.read); None when there is none. One made before the org's picture was kept beside its components answers a design from its
    fields; `whole` says whether a build finds all it asks."""
    found = {}
    for path in (INDEX, FIELDS, *FILES):
        for folder in folders:
            try:
                doc = json.loads((pathlib.Path(folder) / path).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(doc, dict):
                found[path] = doc
                break
    if INDEX not in found:
        return None
    library = Library(found[INDEX], found.get(FIELDS) or {}, joined([found[p] for p in FILES if p in found]))
    library.whole = {FIELDS, *FILES} <= set(found)
    return library


def age(last: str | None, at: datetime.datetime | None = None) -> str:
    """How long ago, in a person's words: "a week ago"."""
    try:
        then = datetime.datetime.strptime(str(last)[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return ""
    minutes = max(0, int(((at or datetime.datetime.now(datetime.timezone.utc)) - then).total_seconds() // 60))
    days = minutes // 1440
    if minutes < 60:
        return "less than an hour ago"
    if days < 1:
        return "an hour ago" if minutes < 120 else f"{minutes // 60} hours ago"
    for size, one in ((365, "a year"), (30, "a month"), (7, "a week"), (1, "a day")):
        if days >= size:
            n = days // size
            return f"{one} ago" if n == 1 else f"{n} {one.split()[1]}s ago"
    return ""


RESYNC = "A resync reads your org again, whenever you want one."
OFFER = "Say \u201cresync\u201d and I read your org again first; a plain yes answers the question at the end."  # a statement: the build is the reply's one question (issue 779)


def synced(last: str | None, at: datetime.datetime | None = None) -> str:
    """The one sentence about a library's age, said in every form chat."""
    when = age(last, at)
    return f"Your org's library was last synced {when}." if when else "Your org's library has never been synced with your org."
