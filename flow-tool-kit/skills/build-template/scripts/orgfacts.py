"""What a build learns from the org that can change what the person approves, read once, before the canvas is drawn (issue 734).

A design was approved, and only then did the build learn that two of its three "new" fields were there already, which questions a guest cannot
see and what a reused component leaves optional: 103 reads after the yes, and two more yeses. Now one batch of reads goes out beside the first
draw. The canvas is drawn from its answers, the reply says them, and the build uses the same answers after the yes.

    batch     the reads, each about every object and every question at once, all sent in one message. What each one covers is kept in
              org-facts.json beside the plan
    keep      the answers, into that file
    Facts     answers the build's own narrow questions (which of these fields are on this object, who opens them) from those rows, and only
              for what the reads covered: anything else is asked of the org as before
    wrote     what the build itself made since (a field, its permission set), laid over the answers, so it is never read to be told of it

The answers stand for chatbuild.SETTLED_FOR. Older ones are one batch again, never used. One thing is the org's own answer after every yes: which
org it is (checked). It then stands for what the steps of that yes work out, never for a change: before its first one, each step reads which
org it writes to (chatbuild.give). Whether a form has this name was said before the yes, so it is not read a second time (issue 743). Python 3 standard library only. Changes nothing in the org.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import time

import chatbuild as cb
import guestread
import newfields
import orgsets
import picklistvalues
import savedanswers
from addressparts import permission_field
from sforg import BuildError, quoted

STORE = "org-facts.json"
N = "FlowToolKit__"
ADDRESS = "SELECT FullPhotoUrl FROM User WHERE IsActive = true AND UserType = 'Standard' LIMIT 1"  # the catalog's own read of the org's My Domain (orgreads/ocqueries.py)
NEXT_NAMES = 3  # how many of a new field's next names are read with it
VIEW_SETUP = "SELECT PermissionsViewSetup FROM UserPermissionAccess"
CHOICES = {"RadioGroup", "Select", "ButtonGroup", "MultiSelect", "CheckboxGroup", "Picklist", "MultiPicklist", "Combobox"}
REFUSED = ("Save the answer as it came and go on: the reply then says this was not checked. A refusal of this read stops nothing.")
FORMS = f"SELECT Id FROM {cb.TEMPLATE} WHERE Name = "  # the build's own words for it


def developer(name: str) -> str:
    """A field's name with no prefix and no ending: the same whatever namespace the org gave it, which is not known before the first read. The org
    names every part of an address or a name by the whole field's (MailingCity answers to MailingAddress)."""
    bare = str(name).replace("*__", "")
    bare = re.sub(r"__c$", "", bare)
    return bare.split("__", 1)[1] if "__" in bare else bare


def _objects(plan: dict):
    """(object as stored without the org's namespace, the holder of a field name) for everything on the plan that names one."""
    components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}
    for page in plan.get("pages") or []:
        for section in [page, *(page.get("sections") or [])]:
            component = components.get(section.get("component")) or {}
            of = component.get("object") or section.get("object") or "Form_Submission__c"
            for field in section.get("fields") or []:
                yield guestread.object_of(field.get("object") or of, None), field
                for column in (field.get("repeater") or {}).get("columns") or []:
                    yield guestread.object_of(column.get("object") or field.get("object") or of, None), column
            for holder in [section, *(section.get("fields") or [])]:
                for rule in (holder.get("condition") or {}, holder.get("required_when") or {}):
                    for c in rule.get("conditions") or []:
                        yield guestread.object_of(rule.get("object") or "Form_Submission__c", None), {"field": c.get("field")}
    for parameter in plan.get("url_parameters") or []:
        yield cb.SUBMISSION, {"field": parameter.get("field")}
    for match in plan.get("library_matches") or []:  # a field of nearly the same name, which only a saved library knows: the org says what it is now (issue 753)
        if isinstance(match, dict) and match.get("kind") == "near" and match.get("field"):
            yield guestread.object_of(match.get("object") or "Form_Submission__c", None), {"field": match["field"], "options": True}
    lists = {f.get("source_id"): f["options"] for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if f.get("source_id") and f.get("options")}
    for c in components.values():  # a component offered for a section asks fields of its own
        holds = (c.get("library_match") or {}).get("holds") or {}
        own = [(x, lists.get(q.get("source_id"))) for q in holds.get("questions") or [] for x in q.get("to") or []] + [(x, None) for x in (holds.get("adds") or []) + (c.get("adds") or [])]
        for x, options in own:  # a list question's own choices are read on the component's field too
            yield guestread.object_of(x.get("object") or "Form_Submission__c", None), {"field": x.get("field"), **({"options": options} if options else {})}


def free_names(plan: dict, obj: str, name: str, namespace: str | None = None) -> list[str]:
    """The next names for a field, numbered, that nothing on the plan already uses on that object (issue 734: a question was moved onto another one's field)."""
    same = lambda o: newfields.object_name(str(o).removeprefix(f"{namespace}__") if namespace else o)  # noqa: E731
    taken = {developer(f.get("field")).casefold() for o, f in _objects(plan) if f.get("field") and same(o) == same(obj)}
    base, out = developer(name), []
    for n in range(2, 100):
        one = f"{base[:40 - len(f'_{n}')]}_{n}"  # a field's name holds 40 characters
        if one.casefold() not in taken:
            out.append(f"{one}__c")
        if len(out) == NEXT_NAMES:
            break
    return out


def scope(plans: list) -> dict:
    """Everything the reads have to cover, for every form on the canvas."""
    fields, choices, components, forms, sets, themes = {}, {}, set(), set(), [], set()
    import headings
    for plan in plans:
        for obj, field in _objects(plan):
            name = str(field.get("field") or "").strip()
            if not re.fullmatch(r"[\w*]+", name):
                continue
            fields.setdefault(obj, set()).add(name.replace("*__", N))
            if field.get("new_field"):
                fields[obj].update(free_names(plan, obj, name))  # the next ones, when a field of another type has this one
            if field.get("options") or field.get("control") in CHOICES:
                choices.setdefault(obj, set()).add(name.replace("*__", N))
        for c in plan.get("components") or []:
            for name in (c.get("name") if c.get("decision") == "reuse" else None, (c.get("library_match") or {}).get("name")):
                if name:
                    components.add(str(name).removesuffix("_v0"))
        form = str((plan.get("template") or {}).get("Name") or "").strip()
        if form:
            forms.add(form)
        if newfields.new_fields(plan):
            pairs = newfields.set_pairs(plan, None)
            more = [newfields.set_pairs({"template": {"Name": x}}, None)[0] for x in numbered(form)] if form else []  # its set's name when the form takes the next number
            every = orgsets.taken_soql([*pairs, *more])
            sets.append(every if picklistvalues.fits(every) else orgsets.taken_soql(pairs))
        themes.add(headings.theme_query(str((plan.get("template") or {}).get("Theme__c") or headings.DEFAULT_THEME)))
    return {"fields": {o: sorted(f) for o, f in fields.items()}, "choices": {o: sorted(f) for o, f in choices.items()},
            "components": sorted(components), "forms": sorted(forms), "exact": [*dict.fromkeys(sets), *sorted(themes)]}


def numbered(form: str) -> list[str]:
    """The names a form can take when its own is taken in the org, in order: read beside it, so the draw settles it with no question (issue 748)."""
    return [f"{form[:76].rstrip()} {n}" for n in range(2, 10)]


def _parts(values: list, soql) -> list[list]:
    """The values split so that each part's query fits the address a connector takes (picklistvalues.URL_BUDGET)."""
    out: list[list] = []
    for value in values:
        if out and picklistvalues.fits(soql(out[-1] + [value])):
            out[-1].append(value)
        else:
            out.append([value])
    return out


def reads(plans: list, also: dict | None = None) -> list[dict]:
    """[{"kind", "soql", "tooling", "covers"}]: the batch. Every one can go out at once: none waits for another's answer. also: {object: more fields} to look for."""
    of = scope(plans)
    objects = sorted(of["fields"])
    here = sorted({*objects, *(o for o, fs in (also or {}).items() if fs)})
    names = sorted({developer(x) for fs in (also or {}).values() for x in fs} | {developer(x) for fs in of["fields"].values() for f in fs for x in (f, permission_field(f))})
    full = sorted({f"{obj}.{x}" for obj, fs in of["fields"].items() for f in fs for x in (f, permission_field(f)) if x != "Id"})
    # One object a read: every row would have to name its object, and the three lists together passed the size a chat takes in one answer
    out = [("exact", cb.ORGANIZATION, False, None), *(("exact", cb.listed_soql(obj), False, None) for obj in cb.PACKAGE)]
    on = lambda part: ("SELECT EntityDefinition.QualifiedApiName, QualifiedApiName, FieldDefinition.QualifiedApiName, IsPermissionable, DataType FROM EntityParticle WHERE "  # noqa: E731
                       f"EntityDefinition.QualifiedApiName IN ({quoted(here)}) AND DeveloperName IN ({quoted(part)})")
    import samefield  # here: it reads what this module holds
    # Who opens a field the org has for a question marked new, by the names a build gives one: which one it is, the same answers say (issue 753)
    full = sorted({*full, *(f"{obj}.{name}" for plan in plans for obj, field in samefield._new(plan) for name in samefield.names(plan, field))})
    opens = lambda part: ("SELECT Field, ParentId, PermissionsEdit FROM FieldPermissions WHERE PermissionsRead = true AND Parent.IsOwnedByProfile = false "  # noqa: E731
                          f"AND Field IN ({quoted(part)})")
    out += [("fields", on(part), True, {"objects": here, "names": part}) for part in _parts(names, on)]
    out += [("opens", opens(part), False, part) for part in _parts(full, opens)]
    # The sets by the objects they open, and a guest's own profile the same way: naming every field again made each of these as long as the one above
    out += [("sets", "SELECT ParentId, Parent.Name, Parent.Label, Parent.NamespacePrefix, Parent.Type, COUNT(Id) n FROM FieldPermissions WHERE Parent.IsOwnedByProfile = false "
             f"AND SobjectType IN ({quoted(objects)}) GROUP BY ParentId, Parent.Name, Parent.Label, Parent.NamespacePrefix, Parent.Type", False, objects),
            ("guests", "SELECT Field, ParentId FROM FieldPermissions WHERE PermissionsRead = true AND Parent.IsOwnedByProfile = true AND Parent.Profile.UserType = 'Guest' "
             f"AND SobjectType IN ({quoted(objects)})", False, objects)]
    out += [("exact", guestread.SITES, False, None),
            ("assigned", "SELECT AssigneeId, PermissionSetId FROM PermissionSetAssignment WHERE Assignee.UserType = 'Guest'", False, None),
            ("exact", VIEW_SETUP, False, None), ("exact", ADDRESS, False, None)]
    if of["choices"]:
        on_these, wanted = sorted(of["choices"]), sorted({s for fs in of["choices"].values() for f in fs for s in cb.spellings(f, None)})
        listed = lambda part: ("SELECT EntityParticle.EntityDefinition.QualifiedApiName, EntityParticle.QualifiedApiName, Value, Label FROM PicklistValueInfo WHERE "  # noqa: E731
                               f"EntityParticle.EntityDefinition.QualifiedApiName IN ({quoted(on_these)}) AND EntityParticle.QualifiedApiName IN ({quoted(part)})")
        out += [("values", listed(part), False, {"objects": on_these, "names": part}) for part in _parts(wanted, listed)]
    out += samefield.reads(plans, _parts)
    if of["components"]:
        form, field = N + "Form__r", N + "fieldName__r"
        out += [("kinds", f"SELECT Id, {N}QualifiedApiName__c, RecordType.DeveloperName FROM {N}Form_Component__c WHERE {N}QualifiedApiName__c IN ({quoted(of['components'])})", False, of["components"]),
                ("asks", f"SELECT {form}.QualifiedApiName, {field}.QualifiedApiName, {N}required__c, {N}Delete__c, {N}config__c FROM {N}Form_Field__mdt "
                 f"WHERE {form}.QualifiedApiName IN ({quoted(of['components'])}) ORDER BY {N}position__c", False, of["components"])]
    out += [("forms", f"SELECT Id, Name FROM {cb.TEMPLATE} WHERE Name IN ({quoted([*of['forms'], *(x for f in of['forms'] for x in numbered(f))])})", False, of["forms"])] if of["forms"] else []
    out += [("exact", soql, False, None) for soql in of["exact"]]
    return [{"kind": k, "soql": s, "tooling": t, "covers": c, "key": cb.row_key(("tooling " if t else "") + s)} for k, s, t, c in out]


def less(covers, kind: str, without: set, only: dict | None = None):
    """What an answer covers when these objects were not in it; None when nothing is left. only: {object: the names of it that were}, of one the library holds in part."""
    if not without or covers is None:
        return covers
    if isinstance(covers, dict):
        left = [o for o in covers["objects"] if o not in without]
        return {**covers, "objects": left, **({"only": only} if only else {})} if left or only else None
    if kind in ("opens", "sets", "guests"):
        return [c for c in covers if str(c).split(".", 1)[0] not in without] or None
    return covers


def covered(covers: list, obj: str, wanted: set) -> bool:
    """Whether these fields of this object were asked about, and answered."""
    here = [c for c in covers if obj in c["objects"]]
    return bool(here) and wanted <= {n for c in covers for n in c["names"]} or any(obj in (c.get("only") or {}) and wanted <= set(c["only"][obj]) for c in covers)


MAY_BE_REFUSED = {"opens", "sets", "guests", "assigned"}


def _load(folder) -> dict:
    try:
        held = json.loads((pathlib.Path(folder) / STORE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def _save(folder, held: dict) -> None:
    (pathlib.Path(folder) / STORE).write_text(json.dumps(held, ensure_ascii=False), encoding="utf-8")


def batch(plans: list, folder) -> list[dict]:
    """The reads as chat sends them, all in one message; what they cover is kept beside the plan."""
    asked, reader = reads(plans), cb.RowsOrg()
    for r in asked:
        reader.ask(r["soql"], r["tooling"])
    for need, r in zip(reader.needs, asked):
        if r["kind"] in MAY_BE_REFUSED or r["soql"] in (VIEW_SETUP, guestread.SITES):
            need["if_refused"] = REFUSED
    _save(folder, {"asked": asked})
    return reader.needs


def of_a_change(plan: dict, reader) -> Facts:
    """What an administrator can change on a built form's fields between two builds: that each is there, its choices, who may see and fill it in, and what an active
    site's guest can. Read for a rebuild whose plan does not say what the last build made (changeknown.py answers the others, issue 761), in one batch with the form's own records, never taken from the last build or from what was read with the design
    (issue 740). The same read looks for the fields the package lacked at the last build (asbuilt.upgraded). While an answer is not here yet its rows are empty and reader.needs says so."""
    asked = [r for r in reads([plan], (plan.get("build") or {}).get("lacks")) if r["kind"] in ("fields", "values", *MAY_BE_REFUSED) or r["soql"] in (cb.ORGANIZATION, VIEW_SETUP, guestread.SITES)]
    reader.facts, rows = None, {}
    for r in asked:
        try:
            reader.ask(r["soql"], r["tooling"])  # one that is here already is marked as what the question rests on
        except BuildError:  # refused: whoever asks for it says so
            pass
        rows[r["key"]] = reader.saved.get(r["key"], [])
    for need in reader.needs:
        if any(need["key"] == r["key"] and (r["kind"] in MAY_BE_REFUSED or r["soql"] in (VIEW_SETUP, guestread.SITES)) for r in asked):
            need["if_refused"] = REFUSED
    return Facts({"asked": asked, "rows": rows})


def keep(folder, rows: dict) -> list[str]:
    """The answers, into the file beside the plan. What came back for no key is returned, by what it was to say."""
    held = _load(folder)
    asked = held.get("asked") or []
    lacking = [r["kind"] for r in asked if r["key"] not in rows]
    if asked and not lacking:
        _save(folder, {"asked": asked, "rows": {r["key"]: rows[r["key"]] for r in asked}, "at": cb.now().isoformat(), "made": held.get("made") or {},
                       **{k: held[k] for k in ("lacks", "shut") if held.get(k)}})
    return lacking


def answering(folder, rows: dict) -> tuple[dict, str] | None:
    """(the org's own row, its address) in answers that are not kept yet; None when they do not say which org it is. Writes nothing."""
    held = _load(folder)
    try:
        found = Facts({"asked": [r for r in held.get("asked") or [] if r["key"] in rows and r["kind"] == "exact"], "rows": rows})
        return found.organization(), found.address()
    except (BuildError, KeyError, IndexError, TypeError):
        return None


def _of_yes(state: dict | None) -> str:
    """The mark chatbuild binds its own read of the org to: this chat, the question, its yes and the org's Id. "" where there is no yes."""
    try:
        return cb.org_mark(state) if state and state.get("yes_id") else ""
    except (KeyError, TypeError):
        return ""


def _standing(held: dict, mark: str) -> dict:
    """{query: rows}: which org answers, read after the very yes with this mark."""
    said = held.get("checked") or {}
    try:
        return said["rows"] if mark and mark in said["for"] and cb.now() - datetime.datetime.fromisoformat(said["at"]) <= cb.SETTLED_FOR else {}
    except (KeyError, TypeError, ValueError):
        return {}


def checked(folder, state: dict, rows: str | None = None) -> bool:
    """After a yes (the file that has it): which org answers was read just now (`rows`, that run's file of answers), and stands
    for what the steps that yes starts work out, never for their changes (chatbuild.give). Whether it stands, for that yes and that org alone."""
    held, mark = _load(folder), _of_yes(state)
    if not held.get("rows") or not mark:
        return False
    if rows:
        now = cb.saved_answers(rows).get(cb.row_key(cb.ORGANIZATION))
        at = cb.now() - datetime.timedelta(seconds=max(0, time.time() - savedanswers.saved_at(rows, cb.row_key(cb.ORGANIZATION)))) if now is not None else None
        if at and cb.now() - at <= cb.JUST_READ and _org_of(now) == str(state["namespace_check"]["org_id"])[:15]:
            held["checked"] = {"at": at.isoformat(), "for": [mark], "rows": {cb.ORGANIZATION: now}}
            _save(folder, held)
    return cb.ORGANIZATION in _standing(held, mark)


def _org_of(rows) -> str:
    try:
        return str(cb.answer_rows(rows)[0]["Id"])[:15]
    except (BuildError, KeyError, IndexError, TypeError):
        return ""


def same_yes(folder, old: dict, new: dict) -> None:
    """The question written again with the reuse its yes named holds that yes on: what stood for the one stands for the other."""
    held = _load(folder)
    if _standing(held, _of_yes(old)) and _of_yes(new):
        held["checked"]["for"].append(_of_yes(new))
        _save(folder, held)


def unchecked(folder) -> None:
    """A question is about to be asked: after its yes the org says again which one it is."""
    held = _load(folder)
    if held.pop("checked", None):
        _save(folder, held)


def load(folder, answered: str | None = None):
    """The answers that still stand, or None. answered: the file whose yes started this step, whose own read of the org stands for it too."""
    held = _load(folder)
    try:
        fresh = bool(held.get("rows")) and cb.now() - datetime.datetime.fromisoformat(held["at"]) <= cb.SETTLED_FOR
    except (KeyError, TypeError, ValueError):
        return None
    if not fresh:
        return None
    try:
        state = cb.load(pathlib.Path(answered)) if answered else None
    except (BuildError, OSError, ValueError):
        state = None
    return Facts(held, _standing(held, _of_yes(state)))


def as_read(folder):
    """The answers the canvas and its reply were made from, however long ago: what an offer in that reply rested on (issue 748). Never what a change rests on: that is `load`."""
    held = _load(folder)
    return Facts(held) if held.get("rows") else None


def _of(row: dict, path: str):
    return guestread.part(row, path)


def _names(soql: str, column: str) -> list[str]:
    found = re.search(re.escape(column) + r" IN \(((?:'(?:[^'\\]|\\.)*'(?:, ?)?)+)\)", soql)
    return [re.sub(r"\\(.)", r"\1", x) for x in re.findall(r"'((?:[^'\\]|\\.)*)'", found[1])] if found else []


ONE = r"EntityDefinition\.QualifiedApiName = '(\w+)'"
OF_ONE = re.compile(rf"^SELECT QualifiedApiName FROM (?:FieldDefinition|EntityParticle) WHERE {ONE} AND QualifiedApiName IN \([^)]*\)$")
PERMISSIONABLE = re.compile(rf"^SELECT QualifiedApiName, FieldDefinition\.QualifiedApiName FROM EntityParticle WHERE {ONE} AND IsPermissionable = true ")
OPENED = re.compile(r"^SELECT Field, Parent\.Name, .* FROM FieldPermissions WHERE SobjectType = '(\w+)' AND PermissionsRead = true AND Parent\.IsOwnedByProfile = false ")
COUNTED = re.compile(r"^SELECT ParentId, Parent\.Label, Parent\.Name, COUNT\(Id\) n FROM FieldPermissions WHERE SobjectType = '(\w+)' AND Parent\.IsOwnedByProfile = false AND PermissionsEdit = true ")
GUESTS = re.compile(r"^SELECT Field, ParentId FROM FieldPermissions WHERE SobjectType = '(\w+)' AND PermissionsRead = true AND Field IN .* AND ParentId IN \(SELECT PermissionSetId ")
VALUES = re.compile(r"^SELECT EntityParticle\.QualifiedApiName, Value, Label FROM PicklistValueInfo WHERE EntityParticle\.EntityDefinition\.QualifiedApiName = '(\w+)' ")


class Facts:
    """The saved answers, asked in the build's own narrow words. None for whatever they do not cover, which is then asked of the org."""

    def __init__(self, held: dict, standing: dict | None = None):
        self.standing = standing or {}
        self.held, self.of, self.at = held, {}, held.get("at")
        self.made = held.get("made") or {}
        self.lacks, self.shut = set(held.get("lacks") or []), set(held.get("shut") or [])  # objects whose fields, and who opens them, the library these came from does not hold (issue 770)
        self.exact = {}
        for r in held["asked"]:
            if r["kind"] == "exact":
                self.exact[(r["soql"], r["tooling"])] = held["rows"][r["key"]]
            else:
                self.of.setdefault(r["kind"], []).append((r["covers"], held["rows"][r["key"]]))

    def rows(self, kind: str, covered) -> list[dict] | None:
        """The rows of a kind, when what is asked was covered by its reads together. A refused read is the org's answer, as it was given."""
        parts = self.of.get(kind) or []
        if not parts or not covered([c for c, _ in parts]):
            return None
        return [r for _, rows in parts for r in cb.answer_rows(rows)]

    def organization(self) -> dict:
        return cb.answer_rows(self.exact[(cb.ORGANIZATION, False)])[0]

    def address(self) -> str:
        """The org's My Domain address: which sandbox of a customer this is stands nowhere else. "" when no answer holds one."""
        try:
            return str(next((r.get("FullPhotoUrl") or "" for r in cb.answer_rows(self.exact[(ADDRESS, False)])), ""))
        except (BuildError, KeyError):
            return ""

    def of_this(self, saved: dict) -> bool:
        """Whether the org that answers now is the one these came from. An answer read since says; with none, nothing says otherwise yet."""
        now = saved.get(cb.row_key(cb.ORGANIZATION))
        try:
            return now is None or _org_of(now) == str(self.organization()["Id"])[:15] != ""
        except (BuildError, KeyError, IndexError, TypeError):
            return False

    def forms(self) -> list[str]:
        return [str(r.get("Name")) for r in self.rows("forms", bool) or []]

    def holds(self, kind: str) -> bool:
        """Whether there is an answer of this kind at all."""
        return bool(self.of.get(kind))

    def particles(self, obj: str, names) -> list[dict] | None:
        """[{name, of, open, type}] of these fields that are on the object, those this build made included."""
        wanted = {developer(permission_field(n)) for n in names}
        wanted -= {developer(n) for n in self.own(obj)}
        rows = self.rows("fields", lambda cs: covered(cs, obj, wanted))
        if rows is None:
            return None
        found = [{"name": str(_of(r, "QualifiedApiName")), "of": str(_of(r, "FieldDefinition.QualifiedApiName") or permission_field(str(_of(r, "QualifiedApiName")))),
                  "open": _of(r, "IsPermissionable") in (True, "true"), "type": str(_of(r, "DataType") or "").lower()} for r in rows if _of(r, "EntityDefinition.QualifiedApiName") == obj]
        found += [{"name": n, "of": n, "open": i["open"], "type": i["type"]} for n, i in self.own(obj).items() if n not in {r["name"] for r in found}]
        found += [{"name": f.split(".", 1)[1], "of": f.split(".", 1)[1], "open": True, "type": ""} for f in self.made.get("fields") or {} if f.split(".", 1)[0] == obj]
        return [r for r in found if {r["name"], r["of"]} & set(names)]

    def looked(self, kind: str) -> list[dict] | None:
        """The rows of a look for the org's own fields; None when the org refused it, which stops nothing (samefield.unread says so)."""
        try:
            return self.rows(kind, bool) or []
        except BuildError:
            return None

    def own(self, obj: str) -> dict:
        """{field: {"label", "type", "open", "values": [(value, label)], "whole"}} of the org's own fields that the labels and the choices of new questions found (samefield.reads). `whole`: every
        choice it has is here; else only those the questions ask for."""
        out: dict = {}
        for kind, at in (("alike", "EntityParticle."), ("holding", "EntityParticle."), ("named", "")):
            for r in self.looked(kind) or []:
                prefix = str(self.organization().get("NamespacePrefix") or "") + "__"
                name = str(_of(r, at + "QualifiedApiName")).removeprefix(prefix)
                if _of(r, at + "EntityDefinition.QualifiedApiName") != obj or not name.endswith("__c") or name.count("__") != 1:
                    continue  # another object's, a standard field, or another package's
                info = out.setdefault(name, {"label": str(_of(r, at + "Label") or ""), "type": str(_of(r, at + "DataType") or "").lower(), "open": _of(r, "IsPermissionable") not in (False, "false"),
                                             "values": [], "whole": kind == "alike"})
                choice = (str(r.get("Value")), str(r.get("Label") or r.get("Value")))
                if at and choice not in info["values"]:
                    info["values"].append(choice)
        return out

    def every_field(self) -> dict:
        """{object: {field: {"type", "values"}}} of every field the org answered with, whatever was asked."""
        out: dict = {}
        for r in self.rows("fields", bool) or []:
            out.setdefault(str(_of(r, "EntityDefinition.QualifiedApiName")), {})[str(_of(r, "QualifiedApiName"))] = {"type": str(_of(r, "DataType") or "").lower()}
        for r in self.rows("values", bool) or []:
            field = out.get(str(_of(r, "EntityParticle.EntityDefinition.QualifiedApiName")), {}).get(str(_of(r, "EntityParticle.QualifiedApiName")))
            if field:
                field.setdefault("values", []).append(str(r.get("Value")))
        for obj in {str(_of(r, at + "EntityDefinition.QualifiedApiName")) for kind, at in (("alike", "EntityParticle."), ("holding", "EntityParticle."), ("named", "")) for r in self.looked(kind) or []}:
            for name, info in self.own(obj).items():
                out.setdefault(obj, {}).setdefault(name, {"type": info["type"], "label": info["label"], **({"values": [v for v, _ in info["values"]]} if info["whole"] else {})})
        return out

    def known(self, fields, covers: list) -> bool:
        """Whether the reads of who opens a field cover these. Nobody is given a record's Id: everyone has it."""
        return {f.casefold() for f in fields if not f.endswith(".Id")} <= {f.casefold() for c in [*covers, self.made.get("fields") or {}] for f in c}

    def objects(self, fields, covers: list) -> bool:
        return {f.split(".", 1)[0] for f in fields} <= {o for c in covers for o in c}

    def opened(self, fields) -> list[tuple] | None:
        """[(field, the set's row, whether it opens it to fill in)] for every set of nobody's profile that opens one of these."""
        rows, sets = self.rows("opens", lambda cs: self.known(fields, cs)), self.rows("sets", lambda cs: self.objects(fields, cs))
        if rows is None or sets is None:
            return None
        by_id = {str(s.get("ParentId"))[:15]: {k: _of(s, k) if k in s else _of(s, f"Parent.{k}") for k in ("Name", "Label", "NamespacePrefix", "Type")} for s in sets}
        out = [(str(r.get("Field")), {**by_id[str(r.get("ParentId"))[:15]], "Id": r.get("ParentId")}, r.get("PermissionsEdit") in (True, "true")) for r in rows
               if r.get("Field") in fields and str(r.get("ParentId"))[:15] in by_id]
        made = self.made.get("set")
        return out + ([(f, made, True) for f in made.get("opens") or [] if f in fields] if made else [])

    def answer(self, soql: str, tooling: bool = False) -> list[dict] | None:
        """The rows the org would give, from what is here, in the shape the question asked for them."""
        if soql == cb.ORGANIZATION:  # the org's own answer, after every yes
            return cb.answer_rows(self.standing[soql]) if soql in self.standing else None
        if soql.startswith(FORMS):
            wanted = {n.casefold() for n in _names("Name IN (" + soql[len(FORMS):] + ")", "Name")}
            rows = self.rows("forms", lambda cs: wanted and wanted <= {n.casefold() for c in cs for n in c})
            return rows if rows is None else [{"Id": r.get("Id")} for r in rows if str(r.get("Name")).casefold() in wanted]
        if (soql, tooling) in self.exact:
            return cb.answer_rows(self.exact[(soql, tooling)])
        if soql.startswith(orgsets.TAKEN):  # read in one with the names the form's next numbers would give it
            names, labels = _names(soql, "Name"), _names(soql, "Label")
            held = next((s for s, _ in self.exact if s.startswith(orgsets.TAKEN) and set(names) <= set(_names(s, "Name")) and set(labels) <= set(_names(s, "Label"))), None)
            return None if held is None else [r for r in cb.answer_rows(self.exact[(held, False)]) if any(orgsets.same_text(r.get("Name"), n) for n in names)
                                              or any(orgsets.same_text(r.get("Label"), x) for x in labels)]
        found = OF_ONE.match(soql) or PERMISSIONABLE.match(soql)
        if found:
            names = _names(soql, "AND QualifiedApiName")
            rows = self.particles(found[1], names)
            if rows is None:
                return None
            if soql.startswith("SELECT QualifiedApiName FROM"):
                return [{"QualifiedApiName": n} for n in sorted({x for r in rows for x in (r["name"], r["of"])} & set(names))]
            return [{"QualifiedApiName": r["name"], "FieldDefinition": {"QualifiedApiName": r["of"]}} for r in rows if r["open"] and r["name"] in names]
        found = OPENED.match(soql)
        if found:
            rows = self.opened(_names(soql, "Field"))
            return rows if rows is None else [{"Field": f, "Parent": {k: s.get(k) for k in ("Name", "Label", "NamespacePrefix", "Type")}} for f, s, _ in rows]
        found = COUNTED.match(soql)
        if found:
            rows, counted = self.opened(_names(soql, "Field")), {}
            for f, s, edit in rows or []:
                if edit:
                    counted.setdefault(str(s["Id"]), {"ParentId": s["Id"], "Label": s.get("Label"), "Name": s.get("Name"), "n": 0})["n"] += 1
            return None if rows is None else list(counted.values())
        found = GUESTS.match(soql)
        if found:
            names = set(_names(soql, "Field"))
            rows, sets = self.rows("guests", lambda cs: self.objects(names, cs)), self.rows("opens", lambda cs: self.known(names, cs))
            return None if rows is None or sets is None else [{"Field": r.get("Field"), "ParentId": r.get("ParentId")} for r in [*rows, *sets] if r.get("Field") in names]
        if soql.startswith("SELECT AssigneeId, PermissionSetId FROM PermissionSetAssignment WHERE AssigneeId IN (") and soql.count(" WHERE ") == 1:
            rows, who = self.rows("assigned", bool), {x[:15] for x in _names(soql, "AssigneeId")}
            return rows if rows is None else [r for r in rows if str(r.get("AssigneeId"))[:15] in who]
        found = VALUES.match(soql)
        if found and not self.made.get("value"):  # a choice this build added: the org says the list as it is now
            names = set(_names(soql, "EntityParticle.QualifiedApiName"))
            mine = {f.split(".", 1)[1]: v for f, v in (self.made.get("fields") or {}).items() if f.split(".", 1)[0] == found[1]}
            own = {n: i["values"] for n, i in self.own(found[1]).items() if n in names and i["whole"]}
            rest = names - set(mine) - set(own)
            rows = self.rows("values", lambda cs: covered(cs, found[1], rest)) if rest else []
            if rows is None:
                return None
            mine.update({n: vs for n, vs in own.items() if n not in mine and not any(_of(r, "EntityParticle.QualifiedApiName") == n for r in rows)})
            return [{"EntityParticle": {"QualifiedApiName": _of(r, "EntityParticle.QualifiedApiName")}, "Value": r.get("Value"), "Label": r.get("Label")} for r in rows
                    if _of(r, "EntityParticle.EntityDefinition.QualifiedApiName") == found[1] and _of(r, "EntityParticle.QualifiedApiName") in names] + \
                   [{"EntityParticle": {"QualifiedApiName": n}, "Value": v[0], "Label": v[1]} for n in sorted(names & set(mine)) for v in [x if isinstance(x, tuple) else (x, x) for x in mine[n]]]
        for kind, start, column in (("kinds", f"SELECT Id, {N}QualifiedApiName__c, RecordType.DeveloperName FROM {N}Form_Component__c WHERE ", f"{N}QualifiedApiName__c"),
                                    ("asks", f"SELECT {N}Form__r.QualifiedApiName, {N}fieldName__r.QualifiedApiName, ", f"{N}Form__r.QualifiedApiName")):
            if soql.startswith(start) and _names(soql, column):
                names = set(_names(soql, column))
                rows = self.rows(kind, lambda cs: names <= {n for c in cs for n in c})
                return rows if rows is None else [r for r in rows if _of(r, column) in names]
        return None


def wrote(folder, state: dict) -> None:
    """What a step of this build made, after the org's own answer for it passed: the saved answers are given with it from here on."""
    held = _load(folder)
    if not held.get("rows"):
        return
    made = held.setdefault("made", {})
    if state.get("change") == "fields":
        for r in state["requests"]:
            if r["kind"] == "create" and r["step"] in state["done"]:
                full = state["ids"].get(r["step"] + "/name") or r["body"]["fullName"]
                made.setdefault("fields", {})[full] = r.get("values") or []
    elif state.get("change") == "access" and state["ids"].get("set"):
        row = state.get("set_row") or state.get("set_record") or {}
        made["set"] = {"Id": state["ids"]["set"], "Name": state.get("permission_set"), "Label": row.get("Label") or state.get("set_label"), "NamespacePrefix": row.get("NamespacePrefix"),
                       "Type": "Regular", "opens": sorted({*(made.get("set") or {}).get("opens", []), *(r["body"]["Field"] for r in state["requests"] if r.get("object") == "FieldPermissions")})}
    elif state.get("change") == "value":
        made["value"] = True
    else:
        return
    _save(folder, held)
