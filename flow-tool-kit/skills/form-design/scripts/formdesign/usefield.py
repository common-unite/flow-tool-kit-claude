"""The person's yes to a field the org already has, put on the plan by one command (issue 741).

    draw_plan.py <plan.json> --use-field "camp_weeks=Camp_Weeks__c"
    draw_plan.py <plan.json> --use-field "camp_weeks=new"             the other way: they want a new field, though the org has one (issue 753)

A live chat was told its camp weeks would get a second field beside the org's own, the person said to use the one that is there, and the
chat wrote seven edits by hand: the field, its choices, its rules, its note, each its own chance to be refused. Here the question takes the
field, its choices take the field's own values behind the words the form shows, and every rule and amount follows. Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import re

import fieldmeaning

from . import askedfor, conditions, controller, edits, fieldfit, fieldnames, ladder, orgread, samechoice

CHOICES = ("Picklist", "MultiPicklist")
FIELD_FACTS = ("field_type", "field_values", "record_type_values", "restricted", "value_set")  # what a question keeps of the field it saves in
KINDS = {"picklist": "Picklist", "boolean": "Checkbox", "checkbox": "Checkbox", "string": "Text", "text": "Text", "textarea": "TextArea", "longtextarea": "LongTextArea",
         "longtext": "LongTextArea", "richtextarea": "Html", "richtext": "Html", "html": "Html", "double": "Number", "int": "Number", "integer": "Number", "number": "Number",
         "currency": "Currency", "percent": "Percent", "date": "Date", "datetime": "DateTime", "time": "Time", "email": "Email", "phone": "Phone", "url": "Url",
         "reference": "Lookup", "lookup": "Lookup", "masterdetail": "Lookup"}
LONG = {"TextArea", "LongTextArea", "Html"}
TYPED = {"Text", "Email", "Phone", "Url", *LONG}
SAVES = {"TextInput": TYPED, "TextArea": TYPED, "FormattedInput": TYPED, "RichTextInput": LONG, "SignaturePad": LONG, "NumberInput": {"Number", "Currency", "Percent"},
         "Checkbox": {"Checkbox"}, "Lookup": {"Lookup"}, "DateInput": {"Date", "DateTime", "Time"}}  # a choice question has its own rule
ASKED = {"Picklist": "a question with choices of its own", "MultiPicklist": "a question with choices of its own", "NumberInput": "a number", "DateInput": "a date", "Checkbox": "a box to tick",
         "Lookup": "a record to pick", "SignaturePad": "a signature", **dict.fromkeys(("TextInput", "TextArea", "FormattedInput", "RichTextInput"), "typed freely")}
PLACED = ("submission:", "source-object:", "mapped:")


def _plain(text) -> str:
    return " ".join(str(text or "").casefold().split()).rstrip(" :*?")


def _question(plan: dict, ref: str) -> tuple[dict, dict]:
    held = [(s, f) for _, s, f in conditions.iter_fields(plan) if f.get("field")]
    hits = [x for x in held if str(x[1].get("source_id")) == ref] or [x for x in held if _plain(x[1].get("label")) == _plain(ref)]
    if len(hits) != 1:
        ids = ", ".join(str(f.get("source_id") or f.get("field")) for _, f in (hits or held)[:20])
        raise edits.EditError(f"--use-field: {ref!r} is {'the words of ' + str(len(hits)) if hits else 'not one of the'} questions: name it by its id ({ids})")
    return hits[0]


def _kind(said) -> str:
    """A field's type as a plan writes it (`field_type`): the org says "multipicklist", its library "Picklist (Multi-Select)". "" when it says none we know."""
    said = str(said or "").casefold()
    if re.match(r"formula|roll|summary|auto", said):
        return "Calculated"
    return "MultiselectPicklist" if "multi" in said else KINDS.get(re.sub(r"\(.*|[^a-z]", "", said), "")


def _asked(held, obj: str, names: list, design):
    """The org's rows of these fields; None when its library does not hold that object's."""
    try:
        return held.particles(obj, names)
    except design.BuildError:
        return None


def _offers(plan: dict, base: pathlib.Path, obj: str, name: str) -> tuple[str, dict]:
    """(the field's name as the org writes it, what is known of it): the org's own answer, else the library's, both as the plan keeps them on a question
    (FIELD_FACTS); else {"package": True}, the package's own list, which every check reads by the field's name."""
    facts, design = orgread.builder("orgfacts"), orgread.builder("orgdesign")
    held = facts.load(base) if facts else None
    space = held.organization().get("NamespacePrefix") if held else None
    of = design.guestread.object_of(obj, space) if held and design else ""
    rows = _asked(held, of, sorted(design.cb.spellings(name, space)), design) if of else None
    listed = ((fieldnames._library(plan, base).get("objects") or {}))
    known = next((d.get("fields") or {} for o, d in listed.items() if fieldmeaning.object_key(o) == fieldmeaning.object_key(obj)), {})
    found = next((n for n in known if n.casefold() == name.casefold()), None)
    info = {}
    if rows:
        info = {"type": rows[0].get("type"), "values": [{"value": v, "label": label} for v, label in design._choices(held, of, rows[0]["name"])]}
    elif found:
        name, info = found, known[found]
    if not info:
        own = fieldfit.known({"field": name}, obj)
        return name, {"package": True, "values": own.get("values") or [], "field_type": own.get("type") or ""}
    values = info.get("values") or []
    return name, {"values": values, "field_type": _kind(info.get("type")), "field_values": [str(v.get("value")) if isinstance(v, dict) else str(v) for v in values],
                  **{k: info[k] for k in ("record_type_values", "restricted", "value_set") if info.get(k) is not None}}


def _unfit(field: dict, kind: str) -> str:
    """Why a field of this type cannot save the question's answer, or ""."""
    control = field.get("control")
    if control in CHOICES:
        return "" if not kind or "Picklist" in kind else f"holds no list of choices ({kind})"
    if kind == "Calculated":
        return "" if field.get("read_only") else "is worked out by the org, so no answer saves in it"
    takes = SAVES.get(control)
    return f"is a {kind} field" if kind and takes and kind not in takes else ""


def anew(plan: dict, base: pathlib.Path, ref: str) -> list[str]:
    """The person said to make a new field for a question that saves in the org's own: it takes the name that was planned for it, or the next one that is free there."""
    section, field = _question(plan, ref)
    label, old = str(field.get("label") or "").strip(), str(field["field"])
    if field.get("new_field"):
        return [f"{label!r} gets a new field already, {old}"]
    read = (plan.get("intake") or {}).get("org_read") or {}
    row = next((r for r in read.get("took") or [] if r[3].get("source_id") and r[3]["source_id"] == field.get("source_id")), None)
    if row is None:
        raise edits.EditError(f"--use-field: {label!r} was not put on {old} for a new field, so no name is kept for one. Give it one with --edits (field, new_field true)")
    facts, design = orgread.builder("orgfacts"), orgread.builder("orgdesign")
    held, obj = facts.as_read(base), design.guestread.object_of(field.get("object") or row[3].get("object"), None)
    free = [x for x in (row[2], *facts.free_names(plan, obj, row[2])) if held and _asked(held, obj, sorted(design.cb.spellings(x)), design) == []]
    name = (free or [row[2]])[0]
    askedfor.leave_for(plan, askedfor.field_id(field), name)
    for key in ("add_values", *FIELD_FACTS):
        field.pop(key, None)
    field.update(field=name, new_field=True, status="verify", placement="submission: a new field, taken over the org's own")
    controller.follow(plan, field, old)
    read["took"].remove(row)
    read["access_unread"] = [r for r in read.get("access_unread") or [] if r[1].rsplit(".", 1)[-1] != old]
    if isinstance(read.get("guests"), dict) and isinstance(read["guests"].get("new"), list):
        read["guests"]["new"].append(label.rstrip(" :*"))
    plan.setdefault("spec", {}).setdefault("new_fields", []).append(field["source_id"])  # their own no: no later match takes it back
    plan.setdefault("decisions", []).append({"what": f"{label!r} gets a field of its own, {name}, beside the org's {old}", "why": "A new one was named for it"})
    return [f"{label!r} gets a new field, {name}, and the org's {old} stays as it is"]


def use(plan: dict, base: pathlib.Path, said: str) -> list[str]:
    """Puts the named field on the question, in place; what it did, one line each. EditError when that field cannot hold the answer."""
    ref, _, name = (x.strip() for x in said.partition("="))
    if not ref or not name:
        raise edits.EditError(f"--use-field {said!r}: write \"<question id>=<Field__c>\"")
    if name.casefold() == "new":
        return anew(plan, base, ref)
    section, field = _question(plan, ref)
    component = next((c for c in plan.get("components") or [] if c.get("key") == section.get("component")), {})
    obj = field.get("object") or component.get("object") or "Form_Submission__c"
    name, wrong, _ = fieldnames.settled(name, None, obj)
    if wrong:
        raise edits.EditError(f"--use-field: {wrong}")
    other = next((f for _, _, f in conditions.iter_fields(plan) if f is not field and ladder.same_field(str(f.get("field") or ""), name)
                  and fieldmeaning.object_key(f.get("object")) == fieldmeaning.object_key(field.get("object"))), None)
    if other:
        raise edits.EditError(f"--use-field: {other.get('label')!r} on this form saves in {name} already, and a field holds one answer")
    name, facts = _offers(plan, base, obj, name)
    values, kind = facts["values"], facts["field_type"]
    several = kind == "MultiselectPicklist"
    label = str(field.get("label") or "").strip()
    lacking: list = []
    if why := _unfit(field, kind):
        raise edits.EditError(f"--use-field: {name} {why}, and {label!r} is {ASKED.get(field.get('control'), 'another kind of question')}: it keeps the field it has")
    if field.get("control") in CHOICES:
        if kind and several != (field.get("control") == "MultiPicklist"):
            raise edits.EditError(f"--use-field: {name} holds {'several choices' if several else 'one choice'}, and {label!r} asks for "
                                  f"{'one' if several else 'several'}: it keeps its new field")
        found = samechoice.of(field, values)
        lacking = [o for o in ladder.options(field) if values and o not in found]
        if lacking and len(lacking) == len(ladder.options(field)):
            raise edits.EditError(f"--use-field: {name} offers none of the choices of {label!r}, so it holds another answer: it keeps its new field")
        if values and (left := samechoice.unsure(plan, field, values, some=True)):
            raise edits.EditError(f"--use-field: {samechoice.not_sure(name, left)}. Ask which of its choices each should look for, and change the rule first")
    askedfor.leave_for(plan, askedfor.field_id(field), name)
    old = str(field["field"])
    for key in ("new_field", "meaning_check", "add_values", "length", *FIELD_FACTS):  # what is known of the field it had, not of this one
        field.pop(key, None)
    on = "submission" if fieldmeaning.object_key(obj) == fieldmeaning.object_key(None) else "source-object"
    field.update(field=name, status="supported", placement=f"{on}: the org's own field, named for this question")
    if not facts.get("package"):
        field.update({k: facts[k] for k in FIELD_FACTS if facts.get(k) not in (None, "", []) and not (k == "field_type" and kind == "Calculated")})
    controller.follow(plan, field, old)
    ladder.forget(plan, old)
    out = [f"{label!r} saves in the org's own {name}, no new field"]
    if field.get("control") in CHOICES and values:
        changed = samechoice.settle(plan, field, values, some=True)
        if changed:
            out.append(samechoice.said(changed))
        if lacking:
            field["add_values"] = lacking
            out.append(f"{name} does not offer {', '.join(map(repr, lacking))} yet: the form shows them once the field has them")
    read = (plan.get("intake") or {}).get("org_read") or {}
    if read.get("renamed"):
        read["renamed"] = [r for r in read["renamed"] if not (r[0] == label.rstrip(" :*") and r[1] == name)]  # [the question, the org's field, the new field, the offer or {}]
    if isinstance(read.get("guests"), dict) and label.rstrip(" :*") in (read["guests"].get("new") or []):
        read["guests"]["new"].remove(label.rstrip(" :*"))
    plan["library_matches"] = [m for m in plan.get("library_matches") or [] if not (m.get("kind") == "near" and m.get("source_id") == field.get("source_id"))]
    plan.setdefault("decisions", []).append({"what": f"{label!r} saves in the org's own {name}", "why": "That field was named for this question"})
    return out


def offers(plan: dict, path: pathlib.Path) -> list[str]:
    """The command for each field the org has that a question did not take, for when the person says to use it, and for each one it did take, for when they want a new one."""
    draw = f"python3 {pathlib.Path(__file__).resolve().parents[1] / 'draw_plan.py'} {path} --use-field"
    here = {f.get("source_id") for _, _, f in conditions.iter_fields(plan)}  # a question that left the form with its box is no question of this design now (issue 776)
    took = [(label, offer["source_id"]) for label, _, _, offer in ((plan.get("intake") or {}).get("org_read") or {}).get("took") or [] if offer.get("source_id") and offer["source_id"] in here]
    out = [f"IF THEY SAY TO MAKE A NEW FIELD for {took[0][0]!r}: {draw} \"{took[0][1]}=new\" --published all, with the draw's other options. Never edit the plan or the spec for it"] if took else []
    # One command and the ids: thirteen commands of one shape were a sixth of an output that was cut off before its reply (issue 785)
    out += ["  The same for another one, by its id: " + "; ".join(f"{label!r} {ident}" for label, ident in took[1:])] if took[1:] else []
    for label, was, now, offer in ((*r, {})[:4] for r in ((plan.get("intake") or {}).get("org_read") or {}).get("renamed") or []):
        field = next((f for _, _, f in conditions.iter_fields(plan) if offer.get("source_id") and f.get("source_id") == offer["source_id"] and str(f.get("field") or "").replace("*__", "") == now), None)
        if field:  # a field that holds another kind of answer is no offer
            out.append(f"IF THEY SAY TO USE THE ORG'S OWN {was} for {label!r}: {draw} "
                       f"\"{field['source_id']}={was}\" --published all, with the draw's other options. Never edit the plan or the spec for it")
    return out


def notes(plan: dict, edited: bool = False) -> list[str]:
    """A question's placement note in the form every reader takes: which record its field is on, then the reason as it was written.
    An edit that gave a question another field was refused for that word alone, a run after the person had answered (issue 741)."""
    out = []
    for note in plan.get("changes_from_source") or [] if edited else []:  # its kind left out: what a person asks of a drawn design is a choice of the design, never forced by the web (issue 769)
        if isinstance(note, dict) and not str(note.get("kind") or "").strip() and str(note.get("change") or "").strip():
            note["kind"] = "design"
            out.append(f"changes_from_source: {note['change']!r} is a design change")
    for _, section, field in conditions.iter_fields(plan):
        said = str(field.get("placement") or "").strip()
        if said.startswith(PLACED) or not field.get("field") or field.get("status") == "gap" or not said and not edited:
            continue
        obj = field.get("object") or next((c.get("object") for c in plan.get("components") or [] if c.get("key") == section.get("component")), None)
        on = "submission" if fieldmeaning.object_key(obj) == fieldmeaning.object_key(None) else "source-object"
        field["placement"] = f"{on}: {said or 'the field this design gives it'}"
        out.append(f"field[{field.get('source_id') or field.get('field')}].placement: {on}, then its reason as it was written")
    return out
