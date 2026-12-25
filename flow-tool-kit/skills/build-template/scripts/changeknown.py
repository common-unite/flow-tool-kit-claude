"""What a change to a built form knows without the org (issue 761).

A change of one help text read the org 14 times before its question: every field of the form, its choices, who opens it, what a site's guest sees, the form's own record and its heading style. The canvas has all
of it: it holds the design the form was built from, and the last build's own mark on each page and section says that this is what it built. So the org is asked for what neither the canvas nor the org's component
library can hold: which org this is, when each page and section last changed, and the records this change writes, as they are now.

    of            what is known for this plan: the design before the change (canvasnow's canvas-before.json), as far as it is what the last build made. None: a plan that does not say, read as before
    facts         the org's part of the change (orgfacts.Facts): a question the form asks already is answered from the design. What the change relies on from now on, and the form did not (a field, a
                  list's choices, a component, a picture), is the org's own to say, before the question: a library of last year gave a choice the org no longer has. Who opens a field is the library's
    from_library  that last part, said with the library's age, never as what the org has now
    same_form     nothing the change says goes on the form's own record: it is neither read nor written
    same_look     its look is as it was: no theme, no style and no header component is read

A new question is looked up as before. Python 3 standard library only.
"""
from __future__ import annotations

import copy
import json
import pathlib
import re

import asbuilt
import changecanvas
import chatbuild as cb
import guestread
import header
import onlyasked
import orgfacts
import picklists
import recordcomponents
from sforg import BuildError

N = cb.N
# What a draw or a change keeps for itself in a plan, and what is on the pages: none of it is on the form's own record
NOT_THE_FORM = {"pages", "components", "build", "ledger", "spec", "notes", "questions", "decisions", "dropped", "gaps", "principles", "keep", "canvas_url", "left_off", "library_matches", "brand_board", "intake", "drawn", "asked", "pictures_not_found",
                "asked_pages", "changes_from_source", "corrected", "page_split", "unsettled_rules", "suggestions"}
LOOK = ("Theme__c", "Style_Overrides__c", "FormQualifiedApiName_Header__c", "banner")
OWN_READS = (cb.TEMPLATE, cb.PAGE, cb.SECTION, "Organization", "User")  # the org's own answer, whatever a library says


def _digest(value) -> str:
    return asbuilt.digest(value)


def _object(name) -> str:
    return guestread.object_of(name or "Form_Submission__c", None)


def _name(field: dict) -> str:
    return str(field.get("field") or "").strip().replace("*__", N)


def form_part(plan: dict) -> dict:
    """What of a design the form's own record is made from: everything but its pages, and which questions those ask, in their order."""
    of = {c.get("key"): {k: v for k, v in c.items() if k not in ("built_shape", "library_match", "reason")} for c in plan.get("components") or [] if isinstance(c, dict)}
    pages = [[[of.get(s.get("component")), s.get("object"), s.get("component_type"), [[f.get("object"), _name(f), f.get("control")] for f in s.get("fields") or []]] for s in p.get("sections") or []]
             for p in plan.get("pages") or []]
    return {"plan": {k: v for k, v in plan.items() if k not in NOT_THE_FORM}, "pages": pages}


def _look(plan: dict) -> dict:
    template = plan.get("template") or {}
    return {"template": {k: template.get(k) for k in LOOK}, **{k: v for k, v in plan.items() if k in ("banner", "style", "styleTokens", "assets", "images", "images_from_kit", "header")}}


class Known:
    """The design as the last build made it, beside the design with the change."""

    awaited = False  # the library's files are read in this very round, so what it may hold is not asked of the org yet

    def __init__(self, plan: dict, before: dict, library=None):
        self.plan, self.before, self.library = plan, before, library
        build = plan["build"]
        self.org_id, self.by_the_library = str(build["namespace_check"]["org_id"])[:15], False
        names = lambda p: {str(c["name"]) for c in p.get("components") or [] if c.get("name")}  # noqa: E731
        pictures = lambda p: {str(v) for v in header.planned_images(p).values()}  # noqa: E731
        self.relies = {t for t, new in ((N + "Form_Component__c", names(plan) - names(before)), (N + "Form_Field__mdt", names(plan) - names(before)), ("ContentAsset", pictures(plan) - pictures(before))) if new}
        self.namespace = build["namespace_check"].get("namespace")
        drawn = before.get("build") or {}
        # A plan whose last build did not say what it made of the form's own record (before issue 761) can hold a change of it that was drawn and never built: that record is read
        self.same_form = _digest(form_part(plan)) == _digest(form_part(before)) == build.get("form_as_built")
        self.same_look = _digest(_look(plan)) == _digest(_look(before))
        self.told = build.get("told") if isinstance(build.get("told"), list) else []
        self.was = self._built(before, {str(k[1]) for k in (drawn.get("as_built") or {}).values()})
        self.stored = {str(x) for x in build.get("stored") or []}
        self.fields = self._fields()
        self.narrow = self._narrow()
        asked = [(o, f) for o, f in orgfacts._objects(self.narrow) if _name(f)]
        self.new = bool(asked)
        # The org's library holds these too: a new question's field, the components the form names, and its pictures
        self.in_the_library = self.new or any(c.get("name") and c.get("decision") not in (None, "form-only") for c in plan.get("components") or []) or any(not header.is_link(v) for v in header.planned_images(plan).values())
        self.other_choices = {(o, x) for o, f in asked for x in cb.spellings(_name(f), self.namespace) if x in (self.fields.get(o) or {})}  # its field is there, and its list is read
        self.adds = any(not {(o, x) for x in cb.spellings(_name(f), self.namespace)} & self.other_choices for o, f in asked)

    @staticmethod
    def _built(before: dict, made: set) -> dict:
        """The part of the design before the change that the last build made: a page or a section drawn since, and not built, says nothing of the org."""
        said, pages, used = asbuilt.says(before), [], set()
        for n, page in enumerate(before.get("pages") or [], 1):
            sections = [s for m, s in enumerate(page.get("sections") or [], 1) if said[f"page:{n}/section:{m}"] in made]
            used |= {s.get("component") for s in sections}
            pages.append({**({k: v for k, v in page.items() if k != "sections"} if said[f"page:{n}"] in made else {}), "sections": sections})
        return {"pages": pages, "components": [{k: v for k, v in c.items() if k not in ("library_match", "adds")} for c in before.get("components") or [] if c.get("key") in used]}

    def _as_stored(self, obj: str, field: dict) -> str | None:
        """The field's name as the org has it; None when nothing here says which of two it is: an org can have Status__c of its own beside Flow Tool Kit's."""
        name = _name(field)
        if not name.endswith("__c") or name.startswith(N):
            return name or None
        found = [x for x in cb.spellings(name, self.namespace) if f"{obj}.{x}" in self.stored]
        if found:
            return next((x for x in found if not x.startswith(N)), found[0])  # a bare name is the org's own when it has one
        own = f"{self.namespace}__{name}" if self.namespace and name.count("__") == 1 else name
        return own if field.get("new_field") or not obj.startswith(N) else None

    def _fields(self) -> dict:
        """{object: {field as stored: its choices}} of what the form asks and its rules read, as the last build left it."""
        out: dict = {}
        asked = [*orgfacts._objects(self.was), *((o, f) for o, f in orgfacts._objects(self.before) if any(f"{o}.{x}" in self.stored for x in cb.spellings(_name(f), self.namespace)))]
        for obj, field in asked:
            name = self._as_stored(obj, field)
            if name:
                choices = out.setdefault(obj, {}).setdefault(name, [])
                choices += [x for x in ((v, label or v) for v, label in picklists.planned(field)) if x not in choices]
        return out

    def there(self, obj: str, field: dict) -> bool:
        """Whether the form asked this before the change, with these choices."""
        name = _name(field)
        if not name:
            return True
        held = self.fields.get(obj) or {}
        known = next((held[x] for x in ([name] if not name.endswith("__c") or name.startswith(N) else sorted(cb.spellings(name, self.namespace), key=lambda x: x.startswith(N))) if x in held), None)
        return known is not None and {v for v, _ in picklists.planned(field)} <= {v for v, _ in known}

    def _narrow(self) -> dict:
        """The design with what the org or its library has to be asked about, and nothing else: the questions the form did not ask, or asks with other choices, and what a new rule reads."""
        of = {c.get("key"): c for c in self.plan.get("components") or [] if isinstance(c, dict)}
        was = {_digest(c) for c in self.before.get("components") or []}
        offered = lambda c: (c.get("key"), (c.get("library_match") or {}).get("name"))  # noqa: E731  a component that was offered for a section before is no news, however a draw words it (issue 779)
        was_offered = {offered(c) for c in self.before.get("components") or []}
        new = lambda section: any(not self.there(o, f) for o, f in orgfacts._objects({"pages": [{"sections": [section]}], "components": [{k: v for k, v in x.items() if k != "library_match"} for x in of.values()]}))  # noqa: E731

        def rules(holder: dict) -> dict:
            """Its rules, where one reads a field the form did not have."""
            return {k: holder[k] for k in ("condition", "required_when") if holder.get(k) and any(
                not self.there(_object((holder[k]).get("object")), {"field": c.get("field")}) for c in holder[k].get("conditions") or [])}
        pages = []
        for page in self.plan.get("pages") or []:
            sections = []
            for s in page.get("sections") or []:
                plain = {k: v for k, v in s.items() if k not in ("condition", "required_when", "fields")}
                asked = [{**{k: v for k, v in f.items() if k not in ("condition", "required_when")}, **rules(f)} for f in s.get("fields") or []]
                asked = [f for f in asked if new({**plain, "fields": [f]})]
                if asked or rules(s):
                    sections.append({**plain, **rules(s), "fields": asked})
            if sections or rules(page):
                pages.append({**rules(page), "sections": sections})
        used = {s.get("component") for p in pages for s in p["sections"]}
        return {"pages": pages, "components": [c for c in self.plan.get("components") or [] if c.get("key") in used and _digest(c) not in was or c.get("library_match") and offered(c) not in was_offered],
                "url_parameters": [x for x in self.plan.get("url_parameters") or [] if x not in (self.before.get("url_parameters") or []) and not self.there(cb.SUBMISSION, {"field": x.get("field")})],
                "library_matches": [x for x in self.plan.get("library_matches") or [] if x not in (self.before.get("library_matches") or [])]}

    def touched(self) -> dict:
        """{object: the package's fields that this change says something of and the last build did not find}: an upgrade since can have brought them."""
        def said(plan: dict) -> dict:
            pages = plan.get("pages") or []
            return {cb.TEMPLATE: [plan.get("template") or {}], cb.PAGE: [{k: v for k, v in p.items() if k != "sections"} for p in pages], cb.SECTION: [s for p in pages for s in p.get("sections") or []]}
        now, was, build, out = said(self.plan), said(self.before), self.plan["build"], {}
        for obj in cb.PACKAGE:
            old = {_digest([k, v]) for x in was[obj] for k, v in x.items()}
            keys = {N + k.replace("*__", "") for x in now[obj] for k, v in x.items() if _digest([k, v]) not in old}
            if found := sorted(keys & {*((build.get("lacks") or {}).get(obj) or ()), *((build.get("hidden") or {}).get(obj) or ())}):
                out[obj] = found
        return out

    def answer(self, soql: str, tooling: bool = False) -> list | None:
        """What needs no read of the org: nobody new is asked anything, so who is signed out is not asked either; and what the org's library holds."""
        if not self.adds and soql in (guestread.SITES, orgfacts.VIEW_SETUP):
            return []
        table = soql.split(" FROM ", 1)[-1].split()[0]
        if table in OWN_READS or table in self.relies or table in ("EntityParticle", "FieldDefinition", "PicklistValueInfo"):
            return None  # never what a library said of it once
        if self.library is None:
            return [] if self.awaited else None
        import fromlibrary
        try:
            rows = self.library.answer(soql, tooling)
        except fromlibrary.orgrows.NotHeld:
            return None
        if not rows and table == N + "Form_Field__mdt":  # a component of the org's own records asks nothing there, and the library says it has it
            asked = orgfacts._names(soql, N + "Form__r.QualifiedApiName")
            there = {str(orgfacts._of(r, N + "QualifiedApiName__c")) for r in (self.library.held.get("tables") or {}).get(N + "Form_Component__c") or []}
            return [] if asked and set(asked) <= there else None
        return rows if rows and "errorCode" not in rows[0] else None  # what it lacks or could not read, the org is asked


def of(plan: dict, folder) -> Known | None:
    build = plan.get("build") or {}
    before = onlyasked.design_before(plan, folder) or changecanvas._json(pathlib.Path(folder) / changecanvas.BEFORE)
    was = before.get("build") or {}
    if not build.get("template_id") or build.get("chat_unfinished") or not asbuilt.kept_org(plan) or not isinstance(build.get("as_built"), dict) or not build["as_built"]:
        return None
    if changecanvas.record(before) != changecanvas.record(plan) or was.get("as_built") != build["as_built"]:  # built since, so that design is not what the form has
        return None
    import changelibrary
    held = changelibrary.load(plan, pathlib.Path(folder) / "plan.json")
    known = Known(plan, copy.deepcopy(before), held)
    known.awaited = held is None and changelibrary.awaited(pathlib.Path(folder) / "plan.json")
    return known


# ---------------------------------------------------------------- the org's part of the change
class Facts(orgfacts.Facts):
    """What was read for the new questions, and what the design knows of the others."""

    def __init__(self, held: dict, known: Known):
        super().__init__({**held, "made": {"fields": {f"{obj}.{name}": choices for obj, fields in known.fields.items() for name, choices in fields.items() if (obj, name) not in known.other_choices}}})
        self.of_the_form = known

    def _mine(self, full: str) -> bool:
        obj, _, name = str(full).partition(".")
        return any(name in (x, orgfacts.permission_field(x)) for x in self.of_the_form.fields.get(obj) or {})

    def choices(self, obj: str, soql: str) -> list | None:
        """The choices of the questions that were there, as the design has them, beside what was read of the others'."""
        mine = {n: c for n, c in (self.of_the_form.fields.get(obj) or {}).items() if (obj, n) not in self.of_the_form.other_choices}
        names = orgfacts._names(soql, "EntityParticle.QualifiedApiName")
        bare = {orgfacts.developer(n) for n in mine if n in names}
        rest = [n for n in names if n not in mine and orgfacts.developer(n) not in bare]
        rows = super().answer(re.sub(r"(AND EntityParticle\.QualifiedApiName IN )\([^)]*\)", lambda m: f"{m[1]}({cb.quoted(rest)})", soql), False) if rest else []
        return None if rows is None else [*({"EntityParticle": {"QualifiedApiName": n}, "Value": v, "Label": label} for n in names for v, label in mine.get(n) or []), *rows]

    def organization(self) -> dict:
        """The org of the last build: `facts` has checked that the one that answers is that one."""
        return {"Id": self.of_the_form.org_id, "NamespacePrefix": self.of_the_form.namespace}

    def answer(self, soql: str, tooling: bool = False) -> list | None:
        found = orgfacts.VALUES.match(soql)
        rows = self.choices(found[1], soql) if found else super().answer(soql, tooling)
        return rows if rows is not None or soql == cb.ORGANIZATION else self.of_the_form.answer(soql, tooling)

    def rows(self, kind: str, covered) -> list | None:
        if not self.of.get(kind):
            return [] if covered([]) or kind == "assigned" and not self.of_the_form.adds else None
        return super().rows(kind, covered)

    def known(self, fields, covers: list) -> bool:
        return super().known([f for f in fields if not self._mine(f)], covers)

    def objects(self, fields, covers: list) -> bool:
        return super().objects([f for f in fields if not self._mine(f)], covers)

    def particles(self, obj: str, names) -> list | None:
        """A field the form asks is there, and nothing is said of who opens it. Any other name is looked for in what was read."""
        held = self.of_the_form.fields.get(obj) or {}
        mine = [n for n in held if n in names]
        bare = {orgfacts.developer(n) for n in mine}
        rest = [n for n in names if n not in mine and orgfacts.developer(n) not in bare]  # another spelling of one that is there
        found = super().particles(obj, rest) if rest else []
        if found is None:
            return None
        return [*({"name": n, "of": n, "open": False, "type": ""} for n in mine), *(r for r in found if r["name"] not in held)]


def facts(plan: dict, reader) -> orgfacts.Facts:
    """orgfacts.of_a_change, for the questions that are new. An org's own answer that says it is another one takes all of it back: then everything is read."""
    known = reader.known
    row = reader.saved.get(cb.row_key(cb.ORGANIZATION))
    if known and row is not None and orgfacts._org_of(row) != known.org_id:
        known = reader.known = None
    if not known:
        return orgfacts.of_a_change(plan, reader)
    touched, kinds = known.touched(), (*(("fields",) if known.adds or known.touched() else ()), *(("values",) if known.new else ()), *(orgfacts.MAY_BE_REFUSED if known.adds else ()))
    asked = [r for r in orgfacts.reads([known.narrow], touched) if r["kind"] in kinds or known.adds and r["soql"] in (orgfacts.VIEW_SETUP, guestread.SITES)] if known.new or touched else []
    reader.facts, rows = None, {}
    for r in asked:
        relied_on = touched or r["kind"] in ("fields", "values")
        held = None if relied_on else known.answer(r["soql"], r["tooling"])
        if held is not None:
            rows[r["key"]] = held
            known.by_the_library = known.by_the_library or known.library is not None and r["kind"] in ("opens", "sets")
            continue
        if known.awaited and not relied_on:
            rows[r["key"]] = []
            continue
        try:
            got = reader.ask(r["soql"], r["tooling"])
        except BuildError as refused:  # whoever asks for it says so
            got = [{"errorCode": "REFUSED", "message": str(refused)}]
        rows[r["key"]] = reader.saved.get(r["key"], got)
    for need in reader.needs:
        if any(need["key"] == r["key"] and (r["kind"] in orgfacts.MAY_BE_REFUSED or r["soql"] in (orgfacts.VIEW_SETUP, guestread.SITES)) for r in asked):
            need["if_refused"] = orgfacts.REFUSED
    return Facts({"asked": asked, "rows": rows}, known)


def from_library(reader) -> list[str]:
    """What the question says of a line the library answered: whose it is, and how old."""
    known = reader.known
    if not known or not known.by_the_library:
        return []
    import orgrows
    when = orgrows.age(known.library.index.get("last_refresh"))
    return [f"Who can see and fill that in is from your org library, {'synced ' + when if when else 'which was never synced with your org'}."]


def same_form(reader) -> bool:
    return bool(reader.known and reader.known.same_form)


def same_look(reader) -> bool:
    return bool(reader.known and reader.known.same_look)


def there(reader, found: dict) -> bool:
    """Whether the form is in the org still: its record says so, or, when that is not read, its pages and sections do."""
    return bool(found["template"] or same_form(reader) and (found["existing"]["pages"] or found["existing"]["sections"]))


def banner(reader, found: dict, name: str) -> bool:
    """Whether the org has its own banner component: the form shows it, or does not, and its look is as it was."""
    return same_form(reader) or any(r.get(N + "FormQualifiedApiName_Header__c") == recordcomponents.versioned_name(name, "record") for r in found["template"])


def as_it_is(reader, found: dict, template_id: str, written: dict) -> None:
    """The form's own record, which this change does not touch, as this build would write it: nothing of it differs, so nothing of it is sent."""
    if same_form(reader) and not found["template"]:
        known = found["known"][cb.TEMPLATE]
        found["template"] = [{**{k: None for k in asbuilt.fields_for(cb.TEMPLATE, reader.known.plan, known)}, **cb.write("template", cb.TEMPLATE, cb.worded(cb.TEMPLATE, written), "", "template")["body"], "Id": template_id}]


def looked_at(reader, same: list) -> list:
    """The records that were compared: the form's own is not one of them when nothing was read of it."""
    return [x for x in same if not (same_form(reader) and x["what"] == "form")]


def leaves(reader, plan: dict) -> dict:
    """What the plan keeps for the next change, beside asbuilt.leaves: the form's fields as the org spells them, and the notes that were given before."""
    out = {"stored": sorted(f"{obj}.{x}" for obj, names in reader.own.items() for x in names), "form_as_built": _digest(form_part(plan))}
    return out


def told(reader, now: list) -> list:
    return sorted({*(reader.known.told if reader.known else []), *now})
