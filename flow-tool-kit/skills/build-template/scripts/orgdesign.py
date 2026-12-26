"""The design after the org's own answers (issue 734): what orgfacts.py read is put on the plan before the canvas is drawn, and said in the
reply before the question, so the build has nothing left to tell once it is approved.

    settle    the plan as this org makes it: a planned field that is there already is used and not made again (under another name when its type
              cannot hold the answer), one the plan counted on and the org does not have is new, a choice a list lacks is named, and a component
              offered for a section asks what the org's own version of it asks. What was found goes in plan["intake"]["org_read"]
    said      those findings as the reply's lines: finished sentences, each one a statement

Python 3 standard library only. Reads no org: every answer comes from the facts."""
from __future__ import annotations

import collections
import importlib
import json
import re
import sys

import buildlist
import chatbuild as cb
import guestread
import newfields
import orgfacts
import orgsets
import picklists
import recordcomponents
import reusedcomponent
import samefield
import siblings
from addressparts import permission_field
from sforg import BuildError

N = "FlowToolKit__"
# A field's own data type in the org, by the type the build would give a new one. Text fits in a long text field, never the other way round
HOLDS = {"Text": {"string", "textarea"}, "LongTextArea": {"textarea"}, "Html": {"textarea"}, "Picklist": {"picklist", "combobox"}, "MultiselectPicklist": {"multipicklist"},
         "Checkbox": {"boolean"}, "Number": {"double", "int", "currency", "percent"}, "Currency": {"currency", "double"}, "Date": {"date"}, "DateTime": {"datetime"},
         "Time": {"time"}, "Email": {"email"}, "Phone": {"phone"}, "Url": {"url"}}
LISTS = {"picklist", "multipicklist", "combobox"}
KINDS = {"multipicklist": "several answers", "picklist": "one answer from a list", "combobox": "one answer from a list", "boolean": "yes or no", "double": "a number", "int": "a number",
         "currency": "an amount of money", "percent": "a percentage", "date": "a date", "datetime": "a date and time", "time": "a time", "reference": "another record", "email": "an email address",
         "phone": "a phone number", "url": "a link"}
NAMED = 5  # questions named one by one in the reply; the rest are counted
SHOWN = 6  # choices of a list a line names


def _label(field: dict) -> str:
    return newfields.question_label(field).rstrip(" :*")


def _fields(plan: dict):
    components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                name = str(field.get("field") or "")
                if name and name != "Id":
                    yield field, field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c"


def alone(plan: dict, field: dict) -> bool:
    """Whether this question can be told from every other by its object and its source id, and is the only one on its field: then an offer for it is for it alone."""
    on = next((guestread.object_of(of, None) for f, of in _fields(plan) if f is field), "")
    here = [f for f, of in _fields(plan) if guestread.object_of(of, None) == on]
    return bool(field.get("source_id")) and sum(f.get("source_id") == field["source_id"] for f in here) == 1 and sum(str(f["field"]) == str(field["field"]) for f in here) == 1


def _choices(facts, obj: str, name: str) -> list[tuple]:
    import picklistvalues
    rows = facts.answer(picklistvalues.soql(obj, [name])) or []
    return [(str(r.get("Value")), str(r.get("Label") or r.get("Value"))) for r in rows]


def _lacks(plan: dict, field: dict, offered: list) -> dict | None:
    """The choices its field does not have in any words that are surely the same ("Youth S" for "Youth Small", issue 741): None when it has each of them. A rule that could not
    follow counts as none of them there, so the field is not taken."""
    same = design("samechoice")
    found = same.of(field, offered)
    if any(k != v for k, v in found.items()) and same.unsure(plan, field, offered, some=True):
        return {"missing": [v for v, _ in picklists.planned(field)], "shows_all": True}
    missing = [v for v, _ in picklists.planned(field) if v not in found and v not in {value for value, _ in offered}]
    return {"missing": missing, "shows_all": not found} if missing else None


def _same_choices(plan: dict, field: dict, offered: list) -> dict | None:
    """Its field's own values go behind the question's words, on it and in every rule; what the field lacks comes back."""
    same = design("samechoice")
    if gap := _lacks(plan, field, offered):
        if gap["shows_all"]:
            return picklists.gap(picklists.planned(field), offered)
    changed = same.settle(plan, field, offered, some=True)
    if changed:
        plan.setdefault("decisions", []).append({"what": f"{_label(field)!r} saves in the org's own field: {same.said(changed)}", "why": "The field's own values say the same in other words, and the form shows yours"})
    return gap


def design(name: str):
    """One of form-design's modules: `controller`, which question a rule reads, and `samechoice`, which choices are the same. Both skills go by those alone (issues 741 and 748)."""
    folder = str(siblings.find(__file__.rsplit("/scripts/", 1)[0], "form-design", subdir="scripts", markers=["formdesign/samechoice.py"]))
    if folder not in sys.path:
        sys.path.append(folder)
    return importlib.import_module(f"formdesign.{name}")


def _rename(plan: dict, field: dict, of: str, obj: str, new: str, namespace: str | None) -> None:
    """The field takes the next free name, with every rule, amount and link that reads it on its own object. Another object's field of this name keeps it."""
    old = str(field["field"])
    for other in [f for f, on in _fields(plan) if str(f["field"]) == old and guestread.object_of(on, namespace) == obj]:
        other["field"] = new
        design("controller").follow(plan, other, old)


def _other_kind(field: dict, held: str) -> bool:
    """Whether a field that is there keeps another kind of answer than its question asks: one of a list on a field that takes several, a date on a number. Text holds any
    answer, and a text question fits a field for an address, a phone or a link."""
    try:
        kind = newfields.control_type(field)[0]
    except ValueError:
        return False  # no field of its own: a row, a part of an address
    fits = HOLDS.get(kind, set()) | {"string", "textarea"} | ({"email", "phone", "url", "encryptedstring", "address", "id"} if kind in ("Text", "LongTextArea", "Email", "Phone", "Url") else set())
    return bool(held and kind in HOLDS and held not in fits)


def _kinds(field: dict, held: str, found: dict) -> None:
    """Said before the yes (issue 743: "which site?" was drawn as one choice on a field that takes several, without a word)."""
    row = [_label(field), str(field["field"]).replace("*__", ""), KINDS.get(held, held)]
    if _other_kind(field, held) and row not in found["kinds"]:
        found["kinds"].append(row)


def _choices_there(plan: dict, field: dict, facts, obj: str, name: str, found: dict) -> None:
    """The choices its field does not offer, on the question: none of them there is the same finding as one that is not."""
    offered = _choices(facts, obj, name)
    gap = _same_choices(plan, field, offered) if offered else None
    if gap:
        field["add_values"] = gap["missing"]
    elif offered:
        field.pop("add_values", None)
    elif not field.get("add_values"):
        _unread(field, name, found)


def _unread(field: dict, name: str, found: dict) -> None:
    """A field whose choices no read gave, the question's own or the one a reuse moves it to."""
    if (row := [_label(field), name.replace("*__", "")]) not in found["unread"]:
        found["unread"].append(row)


def _same_question(plan: dict, field: dict, of: str, obj: str, facts, kind: str, found: dict, party: str | None, only: str = "") -> str:
    """The org's own field for a question marked new, whatever name was picked for the new one (issue 753). "take": the question saves there now, with every rule that reads it;
    "offer": it keeps its new field and the reply names the one that is there; "" when the org has none."""
    hit = samefield.find(plan, field, obj, facts, HOLDS.get(kind, set()), design("samechoice"), party) if kind else None
    if hit is None:
        return ""
    way, name, info = hit
    way = "offer" if samefield.said_new(plan, field) else way
    if only and way != only:
        return ""
    now, new = str(field["field"]), str(field["field"]).replace("*__", "")
    source = {"object": guestread.object_of(of, None), "source_id": field["source_id"]} if alone(plan, field) else {}
    if way == "offer":
        yours = [x or v for v, x in picklists.planned(field)]
        found["renamed"].append([_label(field), name, new, {"asks": facts.own(obj)[name]["label"], "why": info["why"] or ("has other choices" if info.get("has") else ""), **({"has": info["has"], "yours": yours} if info.get("has") else {}), **source}])
        return "offer"
    field.pop("new_field"), field.pop("meaning_check", None)
    field.update(field=name, status="supported", placement=f"{'submission' if obj == cb.SUBMISSION else 'source-object'}: the org's own field, which {info['why']}")
    design("controller").follow(plan, field, now)
    if picklists.is_choice(field):
        _same_choices(plan, field, facts.own(obj)[name]["values"])
    found["took"].append([_label(field), name, new, {"why": info["why"], **source}])
    if facts.opened([f"{obj}.{name}"]) is None:
        found["access_unread"].append([_label(field), f"{obj}.{name}"])
    return "take"


def _saved_on(plan: dict, field: dict, obj: str, name: str, namespace: str | None) -> bool:
    """Whether another question of this form saves to that field, or is to make one of its name: two on one field, and the last answer replaces the other (issue 753)."""
    bare = orgfacts.developer(name).casefold()
    return bare in samefield.promised(plan, field, obj) or any(f is not field and guestread.object_of(of, namespace) == obj and orgfacts.developer(str(f["field"])).casefold() == bare for f, of in _fields(plan))


def _one_taker(plan: dict, namespace: str | None, found: dict) -> None:
    """A yes can put one question on an offered field: one that another question took since, or that is offered to two, is only named to the others."""
    on = {f.get("source_id"): f for f, _ in _fields(plan)}
    given: set = set()
    for row in found["renamed"]:
        offer = row[3] if len(row) > 3 else {}
        if offer.get("source_id"):
            key = (offer["object"], orgfacts.developer(row[1]).casefold())
            if key in given or _saved_on(plan, on.get(offer["source_id"]), offer["object"], row[1], namespace):
                offer.pop("source_id"), offer.pop("object")
            given.add(key)


def numbered(plan: dict, library, found: dict) -> None:
    """A new field named as one of the org's with a number behind it is never made without a word: the one that is there is offered, with what each of the two asks (issue 770: a second
    Row_Crop was drawn because the first one's label is cut short, and nobody was told). `found`: what `settle` left."""
    namespace, said = library.organization().get("NamespacePrefix"), {(r[0], r[2]) for r in found["renamed"]}
    for field, of in _fields(plan):
        new = str(field["field"]).replace("*__", "")
        count = re.fullmatch(r"(.*[^\W\d_])_?(\d+)__c", new)  # Row_Crop_2__c, and Row_Crop2__c
        if not field.get("new_field") or not count or (_label(field), new) in said or samefield.said_new(plan, field):
            continue
        obj = guestread.object_of(of, namespace)
        known = ((library.fields.get("objects") or {}).get(obj) or {}).get("fields") or {}
        base = count[1].casefold()
        there = next((n for n in known if (bare := orgfacts.developer(n).casefold()) == base or len(new) == 43 and len(bare) > len(base) and bare.startswith(base)), None)
        if there is None:
            continue
        info, kind = known[there], newfields.field_type(field)[0] if newfields.chat_creates(field) else ""
        if _saved_on(plan, field, obj, there, namespace):
            if count[2] in samefield.fieldmeaning.turns(_label(field)):
                continue  # row 2 beside row 1, each on its own field: nothing to say
            found["renamed"].append([_label(field), there, new, {"asks": info.get("label") or there, "why": "saves here already"}])
        elif str(info.get("type") or "").lower() not in HOLDS.get(kind, ()):
            found["renamed"].append([_label(field), there, new, {}])
        else:
            has = [v if isinstance(v, str) else v.get("label") or v.get("value") for v in info.get("values") or []]
            lists = {"has": has, "yours": [x or v for v, x in picklists.planned(field)]} if has and picklists.is_choice(field) else {}
            source = {"object": guestread.object_of(of, None), "source_id": field["source_id"]} if alone(plan, field) else {}
            found["renamed"].append([_label(field), there, new, {"asks": info.get("label") or there, "why": "has other choices" if lists else "seems to ask the same", **lists, **source}])
    _one_taker(plan, namespace, found)


def _near_again(plan: dict, facts, namespace: str | None, found: dict) -> None:
    """The fields of nearly the same name a saved library offered, as the org has them now: it is the newer of the two, so one that is gone, or that no longer holds what the line says of it, is
    not said (issue 753)."""
    on = {f.get("source_id"): (f, guestread.object_of(of, namespace)) for f, of in _fields(plan)}
    offered = {r[3].get("source_id") for r in found["renamed"]}
    kept = []
    for match in plan.get("library_matches") or []:
        if isinstance(match, dict) and match.get("kind") == "near":
            field, obj = on.get(match.get("source_id")) or ({}, "")
            if field and _saved_on(plan, field, obj, str(match.get("field")), namespace):
                continue
            rows = facts.particles(obj, sorted(cb.spellings(str(match.get("field")), namespace))) if field.get("new_field") and field.get("source_id") not in offered else []
            if rows == []:
                continue
            if rows and picklists.is_choice(field):
                holds = rows[0]["type"] in HOLDS.get(newfields.field_type(field)[0], ()) and design("samechoice").takes(field, _choices(facts, obj, rows[0]["name"]))
                if holds == ("cannot hold" in str(match.get("why"))):
                    continue
        kept.append(match)
    if "library_matches" in plan:
        plan["library_matches"] = kept


def _parties(plan: dict) -> dict:
    import otherparty
    try:
        return otherparty.of_plan(plan)
    except (KeyError, TypeError, AttributeError):  # a design with no titles to read it from
        return {}


def _planned_fields(plan: dict, facts, namespace: str | None, found: dict) -> None:
    parties = _parties(plan)
    for field, of in _fields(plan):
        obj, name = guestread.object_of(of, namespace), str(field["field"])
        rows = facts.particles(obj, sorted(cb.spellings(name, namespace)))
        if rows is None:
            continue  # not among what was read: the build asks for it
        if field.get("new_field"):
            kind = newfields.field_type(field)[0] if newfields.chat_creates(field) else ""
            if not rows:
                _same_question(plan, field, of, obj, facts, kind, found, parties.get(id(field)))
                continue
            offered = _choices(facts, obj, rows[0]["name"]) if picklists.is_choice(field) else []
            gap = _lacks(plan, field, offered) if offered else None
            fits = (not rows[0]["type"] or rows[0]["type"] in HOLDS.get(kind, ())) and not (gap and gap["shows_all"])
            fits = fits and not _saved_on(plan, field, obj, rows[0]["name"], namespace) and samefield.one_turn(plan, field, facts.own(obj).get(rows[0]["name"]))
            party = parties.get(id(field))
            if (gap or not fits) and _same_question(plan, field, of, obj, facts, kind, found, party, "take"):  # that name holds another answer, and the question has a field of its own there
                continue
            if fits:
                field.pop("new_field"), field.pop("meaning_check", None)
                found["there"].append([_label(field), name.replace("*__", "")])
                gap = _same_choices(plan, field, offered) if offered else None
                if gap:
                    field["add_values"] = gap["missing"]
                continue
            other = next((x for x in orgfacts.free_names(plan, obj, name, namespace) if facts.particles(obj, sorted(cb.spellings(x, namespace))) == []), None)  # read, and not there
            if other:
                same = rows[0]["type"] in HOLDS.get(kind, ()) and bool(gap)  # the same kind of answer under other choices: the person can still take it (yesgives)
                offer = {"has": [x for _, x in offered], "yours": [x or v for v, x in picklists.planned(field)]} if same else {}
                if same and alone(plan, field):
                    offer.update(object=guestread.object_of(of, None), source_id=field["source_id"])
                found["renamed"].append([_label(field), name.replace("*__", ""), other, offer])  # one shape for every reader
                _rename(plan, field, of, obj, other, namespace)
                if not offer:
                    _same_question(plan, field, of, obj, facts, kind, found, party, "offer")
        elif not rows:
            if orgsets.own_field(name.replace("*__", N)) and newfields.chat_creates(field):
                field["new_field"] = True
                found["made_new"].append([_label(field), name])
            else:
                found["lacking"].append([_label(field), name.replace("*__", N)])
        else:
            _kinds(field, rows[0]["type"], found)
            if picklists.is_choice(field) and rows[0]["type"] in LISTS:
                _choices_there(plan, field, facts, obj, rows[0]["name"], found)


def _reused_fields(plan: dict, facts, namespace: str | None, found: dict) -> None:
    """The same two checks on the questions a reuse moves to a component's own fields: what it changes is said with the rest."""
    shown = reusedcomponent.as_reused(plan)
    if shown is plan:
        return
    keep = lambda f, of: (f.get("source_id"), guestread.object_of(of, namespace), str(f["field"]))  # noqa: E731  the same name on another object is another field
    before = {keep(f, of) for f, of in _fields(plan)}
    for field, of in _fields(shown):
        if keep(field, of) in before:
            continue
        obj = guestread.object_of(of, namespace)
        rows = facts.particles(obj, sorted(cb.spellings(str(field["field"]), namespace)))
        if not rows:
            continue
        _kinds(field, rows[0]["type"], found)
        if picklists.is_choice(field) and rows[0]["type"] in LISTS:
            offered = _choices(facts, obj, rows[0]["name"])
            gap = picklists.gap(picklists.planned(field), offered) if offered else None
            if gap:
                found["reuse_lacks"].append([_label(field), str(field["field"]).replace("*__", ""), gap["missing"]])
            elif not offered:
                _unread(field, str(field["field"]), found)


def _own(name) -> tuple[bool, str]:
    """A field of one component, all on its one object, as two are compared: Flow Tool Kit's own and the org's of the same name are two fields."""
    return str(name).replace("*__", N).startswith(N), reusedcomponent.bare(name).lower()


def _component_asks(plan: dict, facts) -> None:
    """What each offered component asks, as this org has it: the plan had it from the package's own list or a library read earlier."""
    matches = [c["library_match"] for c in plan.get("components") or [] if (c.get("library_match") or {}).get("holds")]
    reader = cb.RowsOrg()
    reader.facts = facts
    asks = recordcomponents.metadata_fields(reader, [m["name"] for m in matches]) if matches else {}
    for match in matches if not reader.needs else []:
        real = {_own(f["field"]): f for f in asks.get(str(match["name"]).removesuffix("_v0")) or []}
        if not real:
            continue
        held, holds = set(), match["holds"]
        for own in [x for q in holds.get("questions") or [] for x in q.get("to") or []]:
            theirs = real.get(_own(own.get("field")))
            if theirs:
                held.add(_own(own["field"]))
                own["required"] = theirs["required"]
                if theirs.get("width"):
                    own["width"] = theirs["width"]  # so the canvas draws it (issue 816)
                if theirs["label"] and "{{" not in theirs["label"]:
                    own["label"] = theirs["label"]
        before = {_own(a.get("field")): a for a in holds.get("adds") or []}
        holds["adds"] = [{**before.get(k, {"field": f["field"], "label": f["label"] or reusedcomponent.bare(f["field"]).removesuffix("__c").replace("_", " ")}), "required": f["required"]}
                         for k, f in real.items() if k not in held]


def _shown(plan: dict, namespace: str | None) -> dict:
    """{object.field: the question as the reply names it}: its label, with its section where two questions have the same one."""
    asked = {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for field, of in _fields({**plan, "pages": [{"sections": [section]}]}):
                name = _key(guestread.object_of(of, namespace), field["field"], namespace)
                asked.setdefault(name, (_label(field), str(section.get("Title__c") or section.get("Header_Title__c") or "").strip()))
    many = collections.Counter(label for label, _ in asked.values())
    out = {n: f"{label} (in {where or n.rsplit('.', 1)[1]})" if many[label] > 1 else label for n, (label, where) in asked.items()}
    many = collections.Counter(out.values())
    out = {n: f"{x} ({n.rsplit('.', 1)[1]})" if many[x] > 1 else x for n, x in out.items()}
    for n in list(out):  # an address part's access is its whole field's
        out.setdefault(".".join([n.rsplit(".", 1)[0], permission_field(n.rsplit(".", 1)[1])]), out[n])
    return out


def _key(obj: str, field: str, namespace: str | None) -> str:
    return orgsets.local(f"{obj}.{str(field).replace('*__', N)}", namespace)


def _by_set(rows: list, shown: dict) -> tuple[list, list]:
    """([[label, API name, [questions]]], [questions no set opens]): the fewest sets that open them all, each question under one of them. rows: [(object.field, the
    sets that open it)], since two questions can have one label."""
    left, out = dict(rows), []
    while any(left.values()):
        sets = sorted({s for names in left.values() for s in names})
        best = max(sets, key=lambda s: (sum(s in names for names in left.values()), -sets.index(s)))
        mine = [q for q, names in left.items() if best in names]
        out.append([best[0], best[1], [shown.get(q, q) for q in mine]])
        left = {q: names for q, names in left.items() if q not in mine}
    return out, [shown.get(q, q) for q in left]


def _not_held(plan: dict, facts, namespace: str | None, found: dict) -> set[str]:
    """The questions on an object the library does not hold, named for the reply: whatever else it holds is used (issue 770). Their names are returned as `_shown` has them."""
    rows, names, shut, here = {obj: [obj, [], []] for obj in sorted(facts.lacks)}, set(), [], set()
    for field, of in _fields(plan):
        obj = guestread.object_of(of, namespace)
        if obj in rows and facts.particles(obj, sorted(cb.spellings(str(field["field"]), namespace))):  # one of the few the library holds there
            here.add(obj)
            continue
        if obj in rows:
            rows[obj][1 if field.get("new_field") else 2].append(_label(field))
        if obj in rows or obj in facts.shut:
            names.add(_key(obj, field["field"], namespace))
            shut += [_label(field)] if obj not in rows and _label(field) not in shut else []
    if shut and facts.holds("sets"):
        found["access_shut"] = shut
    if left := [r for obj, r in rows.items() if r[1] or r[2] or obj not in here]:
        found["not_held"] = left
    if not facts.holds("forms") and (plan.get("template") or {}).get("Name"):
        found["forms_unread"] = True
    return names


def _free_name(plan: dict, facts, found: dict) -> None:
    """A name another form in the org has: this one takes the next number, said in a line of its own, and nothing is asked (issue 748: the org held pairs of one name)."""
    form, there = str((plan.get("template") or {}).get("Name") or ""), {n.casefold() for n in facts.forms()}
    free = next((x for x in orgfacts.numbered(form) if x.casefold() not in there), None) if form.casefold() in there else None
    found["same_name"] = form.casefold() in there and free is None
    before = ((plan.get("intake") or {}).get("org_read") or {}).get("name_taken")  # drawn again from the same answers
    if free:
        plan["template"]["Name"], found["name_taken"] = free, form
    elif before and form in orgfacts.numbered(before):
        found["name_taken"] = before


def _free_set(plan: dict, facts, found: dict) -> None:
    """The permission set's name before the yes is the one that is built: the first the org has none of (issue 748: X was promised, taken, and X_2 made)."""
    if newfields.new_fields(plan):
        for pair in newfields.set_pairs(plan, None):
            rows = facts.answer(orgsets.taken_soql([pair]))
            if rows == []:
                found["permission_set"] = {"form": (plan.get("template") or {}).get("Name"), "name": pair[0]}
            if not rows:  # free, or not read
                return


def _other_choices(offer: dict) -> str:
    """"other choices (Eastside, Westside; yours: Northrup Park)": what is true of it, never another kind of answer (issue 748)."""
    cut = lambda names: ", ".join(names[:SHOWN]) + (f" and {len(names) - SHOWN} more" if len(names) > SHOWN else "")  # noqa: E731
    return f"other choices ({cut(offer['has'])}; yours: {cut(offer['yours'])})" if offer.get("has") else "other choices"


def _own_field(label: str, was: str, now: str, offer: dict) -> str:
    """Why a question gets a field of its own, though the org has one of that name."""
    if "why" in offer:  # found by its label or its choices, under another name (issue 753)
        other = offer.get("asks") and samefield._plain(offer["asks"]) != samefield._plain(label)  # both questions' words, side by side (issue 770)
        there = f"Your org already has a field for \"{label}\"" + (f", labelled \"{offer['asks']}\"" if other else "") + f": {was}"
        if offer["why"] == "saves here already":
            return f"{there}, and another question of this form saves there, so this form makes a new one, {now}."
        why = "seems to ask the same" if other and offer["why"] == "asks the same" else offer["why"]
        choices = " " + (f"has {_other_choices(offer)}" if why == "has other choices" else why) if why else ""
        return f"{there}{',' if choices else ''}{' which' + choices if choices else ''}. This form makes a new one, {now}." + (
            f" A yes that says to reuse {was} takes that field instead." if offer.get("source_id") else "")
    if not offer:
        return f"Your org's field {was} holds another kind of answer, so {label} gets its own new field, {now}."
    return f"Your org's field {was} has {_other_choices(offer)}, so {label} gets its own new field, {now}." + (
        f" A yes that says to reuse {was} takes that field, with its own choices, instead. To use it with your choices added to it, say so and I draw the form that way first."
        if offer.get("source_id") else "")


def settle(plan: dict, facts, audiences=None, same_org: bool = False) -> dict:
    """Put what the org answered on the plan, and what was found in plan["intake"]["org_read"]. same_org: this is the org the request names, where
    nothing on file told which one that is (intake.org_unresolved)."""
    row, intake = facts.organization(), plan.setdefault("intake", {})
    check = cb.checked_org(row)
    sandbox = row.get("IsSandbox") in (True, "true")
    found = {"org_id": row["Id"], "name": str(row.get("Name") or ""), "sandbox": sandbox, "at": facts.at}
    named = str(intake.get("org_id") or "")
    by_id = named[:15] == str(row["Id"])[:15] if named else None
    if by_id is False or intake.get("org_unresolved") and not (by_id or same_org) or intake.get("org_kind") == ("production" if sandbox else "sandbox"):
        intake["org_read"] = {**found, "other": True}  # the connector reaches another org than the one the form is for: nothing of it is used
        return intake["org_read"]
    before = intake.get("org_read") or {}
    intake.pop("org_unresolved", None)
    intake["org_id"], intake["build_in"] = row["Id"], {"name": found["name"], **({} if sandbox else {"production": True})}
    found.update(there=[], took=[], access_unread=[], renamed=[], made_new=[], lacking=[], kinds=[], unread=[], reuse_lacks=[])
    here = {(f.get("source_id"), str(f["field"])) for f, _ in _fields(plan) if not f.get("new_field")}  # drawn again from the same answers: what was taken then is said again
    found["took"] = [r for r in before.get("took") or [] if (r[3].get("source_id"), r[1]) in here]
    found["access_unread"] = [r for r in before.get("access_unread") or [] if any(r[1].endswith("." + t[1]) for t in found["took"])]
    _planned_fields(plan, facts, check["namespace"], found)
    _one_taker(plan, check["namespace"], found)
    _near_again(plan, facts, check["namespace"], found)
    _component_asks(plan, facts)
    _reused_fields(plan, facts, check["namespace"], found)
    _free_name(plan, facts, found)
    _free_set(plan, facts, found)
    if any(facts.looked(kind) is None for kind in ("alike", "holding", "named")):
        found["unlooked"] = True
    found["styles_shut"] = check["namespace"] != N.removesuffix("__")
    shown, reader = reusedcomponent.as_reused(plan), cb.RowsOrg()
    reader.facts = facts
    unread = {_key(guestread.object_of(o, check["namespace"]), n, check["namespace"]) for _, where in found["access_unread"] for o, n in [where.rsplit(".", 1)]}
    unread |= _not_held(shown, facts, check["namespace"], found)
    if unread:  # who opens these was not read: the others are said, and these are named (issue 753)
        shown = json.loads(json.dumps(shown))
        for page in shown.get("pages") or []:
            for section in page.get("sections") or []:
                section["fields"] = [f for f in section.get("fields") or [] if not any(
                    f is g and _key(guestread.object_of(of, check["namespace"]), g["field"], check["namespace"]) in unread for g, of in _fields({**shown, "pages": [{"sections": [section]}]}))]
    own = {name for name, _ in newfields.asked_fields(shown, check["namespace"]).items()}
    guests = guestread.check(shown, check["namespace"], reader, audiences)
    if reader.needs:
        guests = None
    called = _shown(shown, check["namespace"])
    new = {_key(guestread.object_of(obj, check["namespace"]), f["field"], check["namespace"]): _label(f) for obj, f in newfields.new_fields(shown)}
    made = [called.get(name, label) for name, label in new.items()]
    if guests is None:
        found["guests"] = None
        if not facts.holds("sets"):
            found["access_not_held"] = True
    elif guests["sites"]:
        on: dict = {}
        for h in guests["hidden"]:  # the questions one group of sites hides, together: a site is never told of what another one hides
            on.setdefault(tuple(sorted(set(h["sites"]))), []).append((_key(h["object"], h["field"], check["namespace"]), h["sets"]))
        found["guests"] = {"sites": sorted({name for name, _ in guests["sites"]}), "new": made, "facts": guestread.facts(guests),
                           "groups": [dict(zip(("sites", "sets", "none"), (list(sites), *_by_set(rows, called)))) for sites, rows in sorted(on.items())]}
    if (guests or {}).get("sites") == [] or guests is None:  # nobody signed out: who else needs which set
        fields = {n: label for n, label in newfields.asked_fields(shown, check["namespace"]).items() if n in own and n not in new}
        by_field = newfields.own_by_object(shown, check["namespace"])
        try:
            opened = facts.opened([f for fs in by_field.values() for f in fs]) if by_field else []
        except BuildError:
            opened = None
        if opened is not None:
            rows = []
            for n in fields:
                rows.append((n, sorted({(str(s.get("Label") or s.get("Name")), (f"{s['NamespacePrefix']}__" if s.get("NamespacePrefix") else "") + str(s.get("Name")))
                                            for f, s, edit in opened if edit and orgsets.local(f, check["namespace"]) == n and s.get("Type") in (None, "Regular")})))
            sets, none = _by_set(rows, called)
            found["opens"] = {"sets": sets, "none": none}
    intake["org_read"] = found
    return found


def _named(labels: list) -> str:
    """The first of them, and how many more there are."""
    clean = [str(x).rstrip(" :*") for x in labels]
    if len(clean) > NAMED:
        return ", ".join(clean[:NAMED]) + f" and {len(clean) - NAMED} more"
    return reusedcomponent.named(clean)


def _opening(sets: list, none: list) -> str:
    out = [f"{label} opens {'it' if len(sets) == 1 and not none and len(names) == 1 else str(len(names))} ({_named(names)})" for label, _, names in sets]
    if none:
        out.append(f"no permission set of your own opens {_named(none)} yet (one that came with a package may)")
    return "; ".join(out)


def _guest_line(group: dict) -> str:
    sets, none, new = (group[k] for k in ("sets", "none", "new"))
    line = _guest_head(group) + "."
    if sets or none:
        words = _opening(sets, none)
        line += f" {words if sets else words[0].upper() + words[1:]}."
    return line + (f" The set this build makes opens {_named(new)}." if new else "")


def _guest_groups(guests: dict) -> list[dict]:
    groups = [{**g, "new": guests["new"] if g["sites"] == guests["sites"] else []} for g in guests["groups"]]
    if guests["new"] and not any(g["new"] for g in groups):  # hidden everywhere until the build's own set is given
        groups.append({"sites": guests["sites"], "sets": [], "none": [], "new": guests["new"]})
    return groups


def _guest_short(group: dict) -> str:
    """The same said whole in one sentence: how many questions, on which sites, and what opens them."""
    return f"{_guest_head(group)}: {LISTED} each set and what it opens. {OPENS_ALL}"


def _guest_head(group: dict) -> str:
    many = sum(len(names) for *_, names in group["sets"]) + len(group["none"]) + len(group["new"])
    return (f"On {reusedcomponent.named(group['sites'])}, people who are not signed in will not see {many} question{'' if many == 1 else 's'} until the site's guest user is given, in Setup, "
            "permission sets that open them")


def _lacking(obj: str, new: list, others: list) -> str:
    """"The library does not hold your org's Contact fields yet, so ...": what it lacks, and which questions of this form that touches."""
    name = re.sub(r"__c$", "", obj).split("__")[-1].replace("_", " ")
    parts = [f"{f'{len(new)} questions there ({_named(new)}) are' if len(new) > 1 else f'the question {_named(new)} there is'} drawn as new until a resync"] if new else []
    parts += [f"{f'{len(others)} questions there ({_named(others)}) are' if len(others) > 1 else f'the question {_named(others)} there is'} not checked against your org until a resync"] if others else []
    return f"The library does not hold your org's {name} fields yet, so " + (", and ".join(parts) or "what this form uses there is not checked against your org until a resync") + "."


def said(plan: dict, asked_for: str = "") -> list[str]:
    """What the org's library says of this form, a line for each question it is about: what a yes covers. [] when it was not read. asked_for: the org, in the request's words."""
    return [line for _, line in _rows(plan, asked_for)]


MANY = 2  # from this many questions of one kind on, the reply says how many and the notes board lists them (issue 785: ten lines of one shape, and the chat sent a short reply of its own)
LISTED = buildlist.LISTED
OPENS_ALL = "Each set opens all it holds to anyone not signed in."
SHORT = {  # the reply's one line for a kind of which there are several, true of each of them. {n}: how many
    "took": "{n} questions save in fields your org already has, so no new field is made for them: " + LISTED + " each with its field, and says which can have a new one instead.",
    "renamed": "{n} questions get a new field of their own, though your org has one that is close or has the same name: " + LISTED + " each, with why, and what to say where your org's field can be used instead.",
    "kinds": "{n} questions save in fields of your org that take another kind of answer than this design asks for: " + LISTED + " each. The answers save there unless you say to make a new field for one.",
    "reuse_lacks": "{n} questions save in fields that do not offer every choice of the form, so the form cannot show those: " + LISTED + " them. Say to build that section new to keep every choice.",
}


HEADINGS = {"renamed": "New fields, though your org has one that is close", "kinds": "Fields of your org that take another kind of answer", "reuse_lacks": "Choices a component's own field does not offer",
         "guests": "Who can see each question when nobody is signed in", "opens": "Permission sets for whoever fills in the form"}


def _took(plan: dict) -> list:
    """The questions put on a field the org has, never one that left the form (issue 776)."""
    on_it = {f.get("source_id") for f, _ in _fields(plan)}
    return [r for r in ((plan.get("intake") or {}).get("org_read") or {}).get("took") or [] if not r[3].get("source_id") or r[3]["source_id"] in on_it]


def short(plan: dict, asked_for: str = "") -> tuple[list[str], list[tuple[str, list[str]]]]:
    """(the reply's lines about the org, what the notes board lists for them: (a heading, its lines)): one line for each kind there is more than one question of, and each question's own line on the
    board. One that stands alone is said as it is, and so is what has no kind."""
    lines, listed, kinds, read = [], [], {}, (plan.get("intake") or {}).get("org_read") or {}
    for n, (kind, line) in enumerate(_rows(plan, asked_for)):
        kinds.setdefault({"": n, "there": "took"}.get(kind, kind), []).append((kind, line))
    for kind, found in kinds.items():
        count = len(found) + sum(len(read["there"]) - 1 for k, _ in found if k == "there")
        if kind == "guests" and any(len(g["sets"]) + len(g["none"]) > 1 for g in read["guests"]["groups"]):
            now = [_guest_short(g) for g in _guest_groups(read["guests"])]
        elif kind == "opens" and len(read["opens"]["sets"]) + bool(read["opens"]["none"]) > 1:
            now = [f"Whoever fills in the form needs permission sets for the fields your org already had, given in Setup: {LISTED} each with what it opens."]
        elif kind in SHORT and (len(found) >= MANY or count > NAMED):
            now = [SHORT[kind].format(n=count)]
        else:
            lines += [line for _, line in found]
            continue
        lines += now
        if kind == "took":  # each on one line of the board: the question, its field, why
            there = [f"{label}: {name}" for label, name in read.get("there") or []]
            took = [f"{label}: {name}, which {offer['why']}" for label, name, _, offer in _took(plan)]
            listed += [("Saved in fields your org already has. Say which should have a new field of its own instead, and I change the design first", took)] if took else []
            listed += [("Saved in fields your org already has, by the same name" if took else "Saved in fields your org already has", there)] if there else []
        else:
            listed.append((HEADINGS[kind], [line for _, line in found]))
    return lines, listed


def _rows(plan: dict, asked_for: str) -> list[tuple[str, str]]:
    """(its kind, a line), in the order the reply says them. A kind with no name of its own is "", and every line of those is said."""
    read = (plan.get("intake") or {}).get("org_read") or {}
    form = str((plan.get("template") or {}).get("Name") or "").strip()
    if read.get("not_read"):
        return [("", "Your org's component library could not answer for this form, so which fields are there already, who can see each question and whether a form has this name are not checked yet. A resync comes before the build.")]
    if not read.get("name"):
        return []
    if read.get("other"):
        return [("", f"{f'You named {asked_for}' if asked_for else 'This design is set up for another org'}; your org's library was synced with {read['name']} ({'a sandbox or scratch org' if read['sandbox'] else 'production'}). I could not match the two, so nothing "
                f"here was checked against it, and nothing is built until the library is synced with the org you mean, or you tell me that {read['name']} is that org.")]
    out: list = []
    add = lambda *lines, kind="": out.extend((kind, x) for x in lines)  # noqa: E731
    add(*([buildlist.SAME_NAME.format(form=form)] if read.get("same_name") else []), *(x for x in [buildlist.name_line(plan)] if x))
    if read.get("there"):
        one = len(read["there"]) == 1
        add(f"{'This question uses a field' if one else 'These questions use fields'} your org already has, so {'it is' if one else 'they are'} not made again: "
                   + "; ".join(f"{label} ({name})" for label, name in read["there"]) + ".", kind="there")
    add(*[f"Your org already has a field for \"{label}\": {name}, which {offer['why']}. The answers save there and no new field is made. Say to make a new field for it and I change the design first."
            for label, name, _, offer in _took(plan)], kind="took")
    add(*[_lacking(*row) for row in read.get("not_held") or []], kind="not_held")
    if read.get("forms_unread"):
        add("The library does not list your org's forms yet, so I could not check whether one is already named " + (form or "as this one") + ".")
    if read.get("access_shut"):
        add(f"The library does not hold who can see {_named(read['access_shut'])} yet, so that is not checked until a resync.")
    if read.get("access_unread") and not read.get("access_not_held"):
        add("Who can see these was not read, and the build checks it before its first change: " + "; ".join(f"{label} ({name.rsplit('.', 1)[1]})" for label, name in read["access_unread"]) + ".")
    if read.get("unlooked"):
        add("The library does not hold every object this form saves to, so I could not look for a field your org may already have for each new question: check the new fields named here before you say yes.")
    add(*[_own_field(*(*r, {})[:4]) for r in read.get("renamed") or []], kind="renamed")
    if read.get("made_new"):
        add("Not in your org, though your component library lists it, so it is made new: " + "; ".join(f"{label} ({name})" for label, name in read["made_new"]) + ".")
    if read.get("lacking"):
        add("Your org does not have, or this connection cannot see: " + "; ".join(f"{label} ({name})" for label, name in read["lacking"])
                   + ". The build stops on that until the question has a field that is there.")
    add(*[f"{label}: your org's field {name} takes {held}, and this design asks the question another way. The answers save there unless you say to make a new field for it." for label, name, held in read.get("kinds") or []], kind="kinds")
    if read.get("unread"):
        add("The library does not say which choices these fields offer, so one that is missing there would not show on the form: " + "; ".join(f"{label} ({name})" for label, name in read["unread"]) + ".")
    add(*[f"{label}: the component's own field ({name}) does not offer {', '.join(map(str, missing))}, so the form cannot show {'it' if len(missing) == 1 else 'them'}. Say to build that section new to keep every choice."
            for label, name, missing in read.get("reuse_lacks") or []], kind="reuse_lacks")
    guests = read.get("guests", {})
    if guests is None and read.get("access_not_held"):
        add("The library does not hold who can see which field yet, so I could not check whether people who are not signed in will see each question.")
    elif guests is None:
        add("Whether people who are not signed in can see each question was not checked: this connection cannot read who sees which field (it needs View Setup and Configuration).")
    elif guests.get("sites"):
        lines = [_guest_line(g) for g in _guest_groups(guests)]
        add(*lines[:-1], *(f"{x} {OPENS_ALL}" for x in lines[-1:]), kind="guests")
    if read.get("opens") and (read["opens"]["sets"] or read["opens"]["none"]):
        add(f"Whoever fills in the form needs a permission set for the fields your org already had, given in Setup: {_opening(read['opens']['sets'], read['opens']['none'])}.", kind="opens")
    if read.get("styles_shut"):
        add("For any style this design does not set, the form takes your org's own Form Style, which cannot be read from here, so a color, a text size or a border may differ from the canvas.")
    return out
