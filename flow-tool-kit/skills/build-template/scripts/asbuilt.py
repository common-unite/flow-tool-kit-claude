"""An update that reads the org once and writes only what changes (issue 723).

A change of one button's words read the form's template, pages and sections twice (a narrow read, then the rest of each record), saved every page and section
again as it already was, and read them all back. Three things end that:

    a full read      each record is read once, with every field the update may send (fields_for)
    what was built   a build that was compared leaves, in the plan, each record's SystemModstamp and a short digest of what it wrote (keep). A record that is still
                     as that build left it, and that the design still says the same of, is not read at all (stubs, filled)
    only_changes     an update whose every field is in the org already is not sent, and one that is sent holds the fields that differ and no others

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json

import chatbuild as cb
import madesofar

N = cb.N
OVER = f"{N}Form_Template_Page__r"
TOP = f"{N}Form_Template__r"
# What a build sends beside the texts: read with the first read, so nothing is read for it again. A field an org lacks is left out, and one missing here costs one more read
SENDS = {
    cb.TEMPLATE: """Name Send_Confirmation__c Theme__c Style_Overrides__c IsActive__c Submit_Button_Label__c Next_Button_Label__c Previous_Button_Label__c Save_Button_Label__c Allow_Save_Progress__c
        Enable_Autosave__c Show_Review_Page__c Progress_Type__c Conversion_Type__c Prefill_Flow_Api_Name__c URL_Parameter_Mapping__c Payment_Required__c Payment_Conditions__c
        FormQualifiedApiName_Header__c Form_Banner_Image__c Form_Tile_Image__c Logo_Override__c Submission_Map__c Email_Template_Name_Confirmation__c
        Email_Template_Name_Resume_Form__c Email_Template_Name_Saved__c Email_Template_Name_Start_Form__c Display_Section_Navigation__c SystemModstamp""".split(),
    cb.PAGE: "ExternalId__c Page_Label__c Position__c Show_Header__c Conditional_Logic__c Header_Icon_Name__c SystemModstamp".split(),
    cb.SECTION: """Position__c Title__c FormConfigJSON__c Form_Template_Page__c Component_Type__c FormQualifiedApiName__c Form_Component__c Header_Title__c Header_Subtitle__c Header_Icon_Name__c
        Header_Style__c Section_Frame__c Show_Header__c Conditional_Logic__c Section_Tag__c Component_Section_Text__c FlowApiName__c lwcComponentName__c Top_Margin__c Bottom_Margin__c
        Section_Width__c SystemModstamp""".split(),
}


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:10]


def fields_for(obj: str, plan: dict, known: set) -> list[str]:
    """Every field an update of this record may send, or say something of, that the org has."""
    holders = [plan.get("template") or {}] if obj == cb.TEMPLATE else plan.get("pages") or [] if obj == cb.PAGE else [s for p in plan.get("pages") or [] for s in p.get("sections") or []]
    named = {k.removeprefix(N) for h in holders for k in h if str(k).endswith("__c")}
    wrote = (plan.get("build") or {}).get("wrote")
    texts = {k for x in wrote.values() if isinstance(x, dict) for k in x.get("texts") or ()} if isinstance(wrote, dict) and wrote else set(cb.TEXTS[obj])
    sent = {k.removeprefix(N) for k in ((plan.get("build") or {}).get("has") or {}).get(obj) or ()}  # what the last build sent beside those (issue 740: a page's heading style was one more read)
    wanted = {*SENDS[obj], *named, *sent, *(texts & set(cb.TEXTS[obj])), *(k for k in cb.CLEARED.get(obj, ()))}
    # Name and SystemModstamp are standard: they are on every object
    return ["Id", *sorted({N + k for k in wanted if k.endswith("__c") and N + k in known} | {k for k in wanted if not k.endswith("__c")})]


# ---------------------------------------------------------------- what a build leaves in the plan
def of_plan(plan: dict, section: dict) -> str:
    """What the design says of one section: its own words, and its component's."""
    return digest([section, next(({k: v for k, v in c.items() if k != "built_shape"} for c in plan.get("components") or [] if c.get("key") and c.get("key") == section.get("component")), None)])


def says(plan: dict) -> dict:
    """{a request's step: what the design says of that page or section}."""
    out = {}
    for n, page in enumerate(plan.get("pages") or [], 1):
        out[f"page:{n}"] = digest({k: v for k, v in page.items() if k != "sections"})
        out.update({f"page:{n}/section:{m}": of_plan(plan, s) for m, s in enumerate(page.get("sections") or [], 1)})
    return out


def bodies(plan: dict, pages: list, sections: list, left_out) -> dict:
    """{a request's step: (its object, what is written)}, before anything is trimmed. None when a section is left out: it moves the places of the ones after it."""
    out, rest = {}, list(sections)
    for n, page in enumerate(plan.get("pages") or [] if not left_out else [], 1):
        out[f"page:{n}"] = (cb.PAGE, pages[n - 1])
        out.update({f"page:{n}/section:{m}": (cb.SECTION, rest.pop(0)[1]) for m, _ in enumerate(page.get("sections") or [], 1)})
    return out


def signed(said: dict, written: dict) -> dict:
    return {step: [said[step], digest(body)] for step, (_, body) in written.items() if step in said}


def keep(state: dict, plan: dict) -> None:
    """After a check that passed: each page and section with when it last changed, so the next change reads only what is not as it is now. One whose time nobody read (a form built from the library), or that
    holds something this design does not say (onlyasked.py), has none: it is read whole by the next change, and all else that change needs is known (issue 779)."""
    before, now = (plan.get("build") or {}).get("as_built") or {}, {}
    listed = {k: v for kind in ("page", "section") for k, v in ((state.get("listed") or {}).get(kind) or {}).items()}
    for step, said in (state.get("signed") or {}).items():
        record = str(state["ids"].get(step) or "")[:15]
        stamp = listed.get(record) or ((state.get("compared") or {}).get(step) or {}).get("stamp") or (state.get("as_read") or {}).get(record) or (before.get(record) or [None])[0]
        if record:
            now[record] = ["" if record in (state.get("differs") or ()) else stamp or "", *said, "section" if "/section:" in step else "page"]
    if now:
        plan.setdefault("build", {})["as_built"] = now


class Fields(set):
    """The fields an org has on one of the package's objects, that remembers which were asked about. From the plan (kept): what the last build found, and a name it
    never asked about is read, never guessed."""

    def __init__(self, names=(), reader=None, obj: str = "", lacking=()):
        super().__init__(names)
        self.asked, self.reader, self.obj, self.lacking = set(), reader, obj, set(lacking)

    def __contains__(self, name) -> bool:
        self.asked.add(name)
        if set.__contains__(self, name) or self.reader is None or name in self.lacking:
            return set.__contains__(self, name)
        found = self.reader.listed(self.obj)
        if found:  # the whole list is here now
            self.update(found)
            self.reader = None
            return set.__contains__(self, name)
        return True  # asked for: the run stops for that read before anything is said


def familiar(obj: str) -> set:
    return {N + k for k in (*SENDS[obj], *cb.TEXTS[obj], *cb.CLEARED.get(obj, ())) if k.endswith("__c")}


def leaves(reader) -> dict:
    """What the plan keeps of the package's own fields a build found, for the next change in the same org: the few no build asks about by itself, and the ones the
    org lacks. Never what it found about the org's own fields, their choices, who may see them, or a theme: an administrator changes those (issue 740)."""
    out = {"has": {}, "lacks": {}, "hidden": {obj: sorted(k for k in found if not set.__contains__(reader.package.get(obj) or set(), k)) for obj, found in reader.came.items() if found}}
    for obj, fields in reader.package.items():
        out["has"][obj] = sorted(k for k in fields.asked - familiar(obj) if set.__contains__(fields, k))
        out["lacks"][obj] = sorted(k for k in fields.asked | familiar(obj) if not set.__contains__(fields, k))
    return out


def kept_org(plan: dict) -> dict | None:
    """The org the last build of this form was made in, as its row: every read of a change goes out with the one that says which org this is, not after it
    (issue 740). Another org's answer, once it is here, is the one that counts."""
    build = plan.get("build") or {}
    check = build.get("namespace_check") or {}
    if not build.get("template_id") or not isinstance(build.get("lacks"), dict) or not check.get("org_id") or "namespace" not in check:
        return None
    return {"Id": check["org_id"], "Name": check.get("name"), "NamespacePrefix": check["namespace"]}


def use_kept(plan: dict, check: dict, reader) -> bool:
    """The package's own fields as the last build in this org found them, so they are not listed again. False for a plan of an older build or of another org:
    then they are read. The org's own fields are read for every change: they can be gone since."""
    build = plan.get("build") or {}
    if not isinstance(build.get("lacks"), dict) or (build.get("namespace_check") or {}).get("org_id") != check["org_id"]:
        return False
    has = build.get("has") or {}
    for obj in cb.PACKAGE:
        lacking = set(build["lacks"].get(obj) or ())
        reader.package[obj] = Fields((familiar(obj) | set(has.get(obj) or ())) - lacking, reader, obj, lacking)
    return True


def upgraded(plan: dict, reader) -> None:
    """A field Flow Tool Kit lacked at the last build and the org has now, after an upgrade: that object's fields are listed again. The change's own read of its
    fields looks for them (orgfacts.of_a_change), so nothing is read for it otherwise. One the list did not give the last builder is listed again with
    the first reads of every change: another person builds now, or somebody gave this one access since (issue 740)."""
    build = plan.get("build") or {}
    touched = reader.known.touched() if reader.known else None  # a change that is planned from the canvas looks only for what it sets itself (issue 761)
    for obj in [k for k, names in (build.get("hidden") or {}).items() if names and k in reader.package]:
        if touched is not None and obj not in touched:
            reader.came[obj] = set(build["hidden"][obj])
        elif found := reader.listed(obj):
            reader.package[obj] = Fields(found)
    for obj, lacking in (build.get("lacks") if touched is None else touched).items():
        reader.came[obj] = {r["name"] for r in (reader.facts.particles(obj, lacking) if reader.facts and lacking else None) or []}
        if reader.came[obj] - set((build.get("hidden") or {}).get(obj) or ()):
            reader.package[obj] = Fields(reader.listed(obj))


def _asked(f: dict, s: dict, of: dict, resolve, namespace: str | None) -> tuple[str, str]:
    """A question of the plan as (object, field), the field the build writes: an org can have Status__c of its own beside Flow Tool Kit's."""
    import formchange
    obj = f.get("object") or (of.get(s.get("component")) or {}).get("object") or s.get("object") or cb.SUBMISSION
    return formchange.plain_object(obj, namespace), formchange.plain_field(resolve(obj, str(f.get("field") or "")), namespace)


# ---------------------------------------------------------------- the next change
OBJECTS = {"pages": cb.PAGE, "sections": cb.SECTION}


def stamps_soql(template_id: str) -> str:
    """Each section and its page, with when each last changed: one read for the whole form. The component named on each section comes with it: Flow Tool Kit fills its default
    in on a save, which no build wrote, so a change to another section never offered to clear it (issue 740)."""
    return f"SELECT Id, SystemModstamp, {N}Form_Template_Page__c, {N}FormQualifiedApiName__c, {OVER}.SystemModstamp FROM {cb.SECTION} WHERE {OVER}.{TOP}.Id = '{template_id}'"


def existing(plan: dict, said: dict, template_id: str, known: dict, reader) -> dict:
    """The form's pages and sections as the org has them. One that is as the last build left it, and as the design has it, is a stub: its Id and its step."""
    import formchange
    import unmoved
    build, stubs, named = plan.get("build") or {}, {"pages": [], "sections": []}, {}
    was = build.get("as_built") if isinstance(build.get("as_built"), dict) else {}
    was = was if any(x[0] for x in was.values()) else {}  # with no time at all there is nothing to compare: each is read whole, once
    whole = lambda obj, only: f"SELECT {', '.join(fields_for(obj, plan, known[obj]))} FROM {obj} WHERE Id IN ({cb.quoted(sorted(only))})"  # noqa: E731
    first, ahead = {}, {}  # what the design says another thing of: read whole with the first reads, not after them (issue 740)
    if was:
        design: dict = {}
        for step, of in said.items():
            design.setdefault(of, []).append(step)
        wrote = build.get("wrote") if isinstance(build.get("wrote"), dict) else {}
        for record, kept in was.items():
            full, w = next(((k, x) for k, x in wrote.items() if k[:15] == record and isinstance(x, dict)), (record, None))
            kind = kept[3] if len(kept) > 3 else ("page" if w.get("of") else "section") if w else None  # a build before issue 740 kept none: a page by its key
            if kind and (not kept[0] or len(design.get(kept[1]) or []) != 1):
                first.setdefault(f"{kind}s", []).append(full)
        ahead = {what: reader.query(whole(OBJECTS[what], only)) for what, only in sorted(first.items())}
        rows, there, named_on = reader.query(stamps_soql(template_id)), {}, {}
        pages = reader.query(unmoved.pages_soql(template_id))  # one with nothing on it is on no section's row (issue 779)
        if reader.needs:
            return {"pages": [], "sections": []}
        for r in rows:
            page = str(r.get(N + "Form_Template_Page__c"))
            there[str(r["Id"])[:15]] = (r["Id"], cb.stamp_of(r), page)
            named_on[r["Id"]] = r.get(formchange.COMPONENT)
            there[page[:15]] = (page, cb.stamp_of(r.get(OVER)), None)
        there.update({str(r["Id"])[:15]: (r["Id"], cb.stamp_of(r), None) for r in pages})
        if set(there) == set(was):  # nothing was added or taken away since
            for key, (record, stamp, page) in there.items():
                steps = design.get(was[key][1]) or []
                if stamp == was[key][0] and len(steps) == 1:
                    stubs["sections" if page else "pages"].append({"Id": record, "SystemModstamp": stamp, "stub": steps[0], "holds": was[key][2], **({N + "Form_Template_Page__c": page} if page else {}),
                                                                       **({formchange.COMPONENT: named_on[record]} if named_on.get(record) == formchange.DEFAULT_COMPONENT else {})})
                elif key not in {str(r.get("Id"))[:15] for r in ahead.get("sections" if page else "pages") or ()}:  # somebody changed it since
                    named.setdefault("sections" if page else "pages", []).append(record)
        else:
            was, first, ahead = {}, {}, {}
    out = {}
    for what, obj, over in (("pages", cb.PAGE, f"{N}Form_Template__c"), ("sections", cb.SECTION, f"{OVER}.{N}Form_Template__c")):
        only = named.get(what) or []
        rows = [*(ahead.get(what) or [])]
        if only or not was:
            rows += reader.query(whole(obj, only) if was else f"SELECT {', '.join(fields_for(obj, plan, known[obj]))} FROM {obj} WHERE {over} = '{template_id}'")
        if not reader.needs and was and only and {x[:15] for x in only} - {str(r.get("Id"))[:15] for r in rows}:
            raise cb.BuildError(f"The read of {len(only)} of the form's {what} came back without {'it' if len(only) == 1 else 'all of them'}, so this update cannot say what it changes. Nothing was "
                                "written. Run that read again and save every row it gives (no access to the record, or an empty answer, is said to the person as it is).")
        out[what] = [*stubs[what], *rows]
    return out


def filled(there: dict, plan: dict, written: dict, known: dict, reader) -> dict:
    """The stubs as whole rows: what the last build wrote is what this one would write. One that would be written another way after all (a newer version of this
    skill) is read."""
    out = {}
    for what, obj in (("pages", cb.PAGE), ("sections", cb.SECTION)):
        out[what], unlike = [], []
        for row in there[what]:
            if "stub" not in row:
                out[what].append(row)
            elif row["stub"] in written and digest(written[row["stub"]][1]) == row["holds"]:
                body = cb.cleared(obj, cb.worded(obj, written[row["stub"]][1]), known[obj], set(cb.TEXTS[obj]))
                out[what].append({**{k: None for k in fields_for(obj, plan, known[obj])}, **body, **{k: v for k, v in row.items() if k not in ("stub", "holds")}})
            else:
                unlike.append(row["Id"])
        if unlike:
            out[what] += reader.query(f"SELECT {', '.join(fields_for(obj, plan, known[obj]))} FROM {obj} WHERE Id IN ({cb.quoted(sorted(unlike))})")
    return out


def nothing(form: str, same: list, notes: list) -> dict:
    """The report of an update with nothing to write: no question and no request, only what the person should know (issue 723)."""
    return {"build_mode": "records", "nothing_to_change": " ".join([f"Nothing to change: {form} in your org has all of it already, so I wrote nothing.", *notes]),
            "next": "say nothing_to_change and stop: there is no question to ask, no yes to use and nothing to send. If the person expected a change, it is not in the plan yet: make it in the design first"}


def went_on(report: dict, plan: dict, path, state: dict) -> dict:
    """`report` (nothing to write), unless a change was stopped part way and this look finds all of it in the org: then that change is finished as any other, its canvas, the library and its reply too.
    Live, a chat was told "Nothing to change" after such a stop, and neither the canvas nor the library ever got the question (issue 826)."""
    updated = madesofar.changes(path)
    if not updated:
        return report
    state = cb.sealed({**report, **state, "went_on": True, "updated": updated, "changes": updated, "plan": str(path), "done": ["looked"], "warnings": [], "follow_ups": [],
             "requests": [{"step": "looked", "kind": "read", "method": "GET", "path": "", "gives": "looked", "say": "The form was read whole, and it is as designed."}]})
    cb.ask_now(state, None)  # nothing is asked and nothing is written: this file has no yes of its own
    return state


def only_changes(requests: list, ids: dict, rows: list) -> tuple[list, list]:
    """(the requests, the records that stay as they are). An update keeps the fields that differ from the org's; one with none is not sent. With nothing made
    and nothing moved, each record written is read back once and nothing is counted. Nothing at all to change: no request at all."""
    held, writes, same = cb.held_rows(rows), [], []
    for r in (x for x in requests if x["kind"] != "read"):
        if r["kind"] != "update" or r.get("fix") or r["step"] not in ids:
            writes.append(r)
            continue
        row = cb.row_of(held, ids[r["step"]])
        body = {k: v for k, v in r["body"].items() if k not in row or not cb.same_field(r["object"], k, cb.fill({k: v}, ids)[k], row[k])}
        if body:
            writes.append({**r, "body": body})
        else:
            same.append({"what": {cb.PAGE: "page", cb.SECTION: "section"}.get(r["object"], "form"), "id": ids[r["step"]], "same": True})
    if not writes:
        return [], same
    quiet = all(r["kind"] == "update" and not r.get("fix") and cb.PLACE not in r["body"] for r in writes)
    template = [r for r in writes if r["object"] == cb.TEMPLATE]
    of = {obj: [r for r in writes if r["object"] == obj] for obj in (cb.PAGE, cb.SECTION)}
    plain = {obj: [r for r in rs if not r.get("fix")] for obj, rs in of.items()}
    first = [cb.compare(r, r["say"].rsplit(":", 1)[0]) for r in template]
    if quiet:
        return [*writes, *first, *(x for obj, rs in plain.items() if rs for x in cb.level_reads(obj, rs, f"level:{cb.LEVELS[obj]}", counts=False))], same
    made = [r for r in requests if r["step"] == "sections/made"]
    out = [*template, *first]
    out += of[cb.PAGE] + (cb.level_reads(cb.PAGE, plain[cb.PAGE], "level:page") if of[cb.PAGE] else []) + made
    out += of[cb.SECTION] + (cb.level_reads(cb.SECTION, plain[cb.SECTION], "level:section", listed_next=True) if plain[cb.SECTION] else [])
    return [*out, cb.listing("page"), cb.listing("section")], same


DEFAULT_LEFT = "Flow Tool Kit's default component"


def default_left(sections: list) -> list[str]:
    """The one line that offers to clear it, and what a yes runs."""
    return [f"One optional tidy-up, not done: Flow Tool Kit's default component is still set on {', '.join(sections)}. It never shows on the form. Say so if you want it cleared."] if sections else []


def leave_default(requests: list, ids: dict, rows: list) -> tuple[list, list]:
    """(the requests, the sections). Flow Tool Kit's default component on a section that asks its own questions shows nowhere, so an update nobody asked to clear
    it leaves it there, and offers to (issue 740)."""
    import formchange
    held, out, left = cb.held_rows(rows), [], []
    for r in requests:
        row = cb.row_of(held, ids[r["step"]]) if r["kind"] == "update" and r.get("object") == cb.SECTION and r["step"] in ids else {}
        if row.get(formchange.COMPONENT) == formchange.DEFAULT_COMPONENT and cb.blank((r["body"]).get(formchange.COMPONENT)) and formchange.COMPONENT in r["body"] \
                and formchange.own_questions(row.get(formchange.FORM)):
            r = {**r, "body": {k: v for k, v in r["body"].items() if k != formchange.COMPONENT}}
            left.append(row.get(formchange.TITLE) or row.get(N + "Header_Title__c") or cb.title(r))
        out.append(r)
    return out, left


def newly_asked(requests: list, ids: dict, rows: list, namespace: str | None = None, components=()) -> set[tuple[str, str]]:
    """{(object, field)} the form asks from now on and did not before: who may fill them in, and their choices, are said of these.
    components: the designs of the org's components its sections leave, whose questions were on the form."""
    import formchange
    held, now = cb.held_rows(rows), set()
    was = {x for design in components for x in formchange.asked_on(design, namespace)}
    for row in held.values():
        was |= formchange.asked_on(row.get(N + "FormConfigJSON__c"), namespace)
    for r in requests:
        if r["kind"] != "read" and r.get("object") == cb.SECTION:
            now |= formchange.asked_on(r["body"].get(N + "FormConfigJSON__c"), namespace)
    return now - was


def only_asking(plan: dict, new_fields: set, namespace: str | None = None, resolve=lambda obj, name: name) -> dict:
    """The plan with those questions alone, for what an update says of who may fill in the fields it adds."""
    of = {c.get("key"): c for c in plan.get("components") or []}
    return {**plan, "pages": [{**p, "sections": [{**s, "fields": [f for f in s.get("fields") or [] if _asked(f, s, of, resolve, namespace) in new_fields]} for s in p.get("sections") or []]} for p in plan.get("pages") or []]}


def texts_again(requests: list, ids: dict, rows: list) -> list:
    """After the yes and before the first write, one read for each kind of record of the texts this update empties: what they said when it was asked."""
    held, out = cb.held_rows(rows), []
    writes = [r for r in requests if r["kind"] != "read"]
    for obj in cb.PACKAGE:
        of = [(ids[r["step"]], [k for k in r["body"] if k.removeprefix(N) in cb.TEXTS[obj] and cb.blank(r["body"][k]) and cb.row_of(held, ids[r["step"]]).get(k)])
              for r in writes if r["object"] == obj and r["kind"] == "update" and r["step"] in ids]
        fields = sorted({k for _, ks in of for k in ks})
        records = [i for i, ks in of if ks]
        if records:
            soql = f"SELECT Id, {', '.join(fields)} FROM {obj} WHERE Id IN ({cb.quoted(records)})"
            found = [{"Id": cb.row_of(held, i).get("Id"), **{k: cb.row_of(held, i).get(k) for k in fields}} for i in records]
            out.append({**cb.read_again(f"texts:{len(out) + 1}", cb.get(soql), found, "The texts the design no longer has: read again."), "until": writes[0]["step"]})
    return out


def texts_of(requests: list) -> dict:
    """{a request's step: what the plan keeps of the texts it wrote}, from the whole records, before any is trimmed to what changes."""
    return {r["step"]: {"of": "template" if r["object"] == cb.TEMPLATE else r["body"].get(N + "ExternalId__c"), "texts": cb.texts_in(r["object"], r["body"])}
            for r in requests if r["kind"] != "read" and r.get("object") in cb.TEXTS and not r.get("fix")}


def about(changes: list, later: list, new_fields: set, pictures=()) -> list:
    """The follow-ups of an update that belong to it: a note on something the update does not touch was given when that was built."""
    said, out = "\n".join(changes), []
    for row in later:
        kind = row.get("follow_up")
        if kind in ("pictures to upload and assign", "turning the form's emails on", "questions a site's guest user cannot read", DEFAULT_LEFT):  # each says itself when it is news
            out.append(row)
        elif str(kind).startswith("a header that shows "):  # said once for a title (ownheader.later)
            out.append(row)
        elif kind in ("access to this form's own fields", "picklist values by record type", "guest access to this form's own fields"):
            out += [row] if new_fields else []
        elif any(str(n) and str(n) in said for n in row.get("names") or []) or kind == "what the reused components ask" and "component" in said:
            out.append(row)
    return out
