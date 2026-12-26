"""The field ladder: every question proposed as a new Form Submission field goes on the first rung that holds it.

1. A packaged named field for the same thing (Preferred Days, Preferred Times, the Contact 2 block, Agree/Consent): one the
   meaning check (../../shared/lib/fieldmeaning.py) finds means the same, or a choice field whose own values hold every option
   of the question and whose name shares a word with it. A choice question goes on one only when its values hold every option.
   In a section that is a common section (its `common_section` mark) the parts are settled before anything else: a question
   whose own words say it is a part takes the catalog's field for it (patterns.claims; File Upload 1, then the next of the
   family) when its type and values hold it, and no other question takes that field ("Date of event" beside the signature
   date, "Work phone" beside "Phone": issue 719).
2. A packaged generic slot of the question's type that this form does not use yet: Text, Long Text, Number, Yes/No,
   Boolean, Date or URL Question. An email or phone question takes a Text Question.
3. Only then a new field. A new field for every question fills an org's 500-field limit within a few forms.

Before that, a run of separate check boxes that are the choices of one question becomes one multi-select question and one
field: the days of the week always, and any other run whose boxes name the same question in `choice_of`. A shared
"Question: choice" label alone never joins boxes, and a consent, agreement, waiver, policy or acknowledgement box is never
joined. Its other boxes go in `dropped` with the reason, and with a source form the change is listed in
`changes_from_source` (kind web): the form still shows a box for each choice.

A parent or guardian's own field (Guardian_Signature__c and the rest, planrules.ROLE_FIELDS) is never moved: it is new by
design, so the guardian never writes a slot another question or the respondent uses. A field the question's
`meaning_check.rejected` names is never used for it, so the designer's stated reason wins (any slot
named there keeps it off the slots). A question on a person who is neither the respondent nor the second contact (a
reference, a doctor, an employer) never goes on a Contact 1 or Contact 2 field, and one about a referrer, a reference or
another organization never on the applicant's own name, email, phone or Company (shared/lib/otherparty.py). The fields come from the package's own list
(form-migrate's form-submission-fields.json); without it nothing moves. draw_plan.py runs this before its other rules, so
plan.json always holds the result. It is a design step: a plan with a `build` record (fields written or created, a template
built) and build-template's own redraw (draw_plan.py --keep-fields) move nothing, because those fields may exist already. Python 3 standard library only.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys

from . import controller, fieldfit, peoplerows, planrules, samechoice

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import apiname  # noqa: E402
import fieldmeaning as fm  # noqa: E402
import otherparty  # noqa: E402
import patterns  # noqa: E402  the common sections and the packaged field of each part

N = fm.N
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAY = {**{d.lower(): d for d in DAYS}, **{d.lower()[:3]: d for d in DAYS}, "tues": "Tuesday", "thur": "Thursday", "thurs": "Thursday"}
# A box that records someone's agreement: never one choice among others, so never joined to another box
AGREEMENT = re.compile(r"\b(?:consent\w*|agree\w*|waiver\w*|waive|polic(?:y|ies)|acknowledg\w*|attest\w*|release|terms)\b", re.I)
# Someone the form asks about who is neither the respondent (Contact 1) nor the second contact (Contact 2)
THIRD_PARTY = re.compile(r"\b(?:references?|referees?|doctors?|physicians?|employers?|supervisors?|teachers?|pastors?)\b", re.I)
# A box named for its question and a day ("Available Monday"), as a fillable PDF names each box
DAY_END = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\W*$", re.I)
CATALOG_TYPES = {"LongTextArea": "Long Text Area", "Html": "Rich Text Area", "MultiselectPicklist": "Picklist (Multi-Select)",
                 "TextArea": "Text Area", "DateTime": "Date/Time", "Url": "URL"}
CHOICE_TYPES = {"Picklist": "Picklist", "MultiPicklist": "MultiselectPicklist"}
SLOT_KIND = {"email": "text", "phone": "text"}
# A text box that names no subject of its own ("Other:", "If other, please specify"): it means the "Other" of the choice
# question it belongs to, so it goes on that question's packaged Other field (Gender Identity's is Contact1_Gender_Other__c)
# and never on another one's (Contact1_Other_Race__c)
BARE_OTHER = re.compile(r"^\W*(if\s+)?other\b[\s\W]*((please\s+)?(specify|describe|explain)\W*)?$|^\W*please\s+(specify|describe|explain)\W*$", re.I)


def catalog() -> dict:
    """The package's Form Submission fields in org-catalog's shape, so the meaning check reads them without an org."""
    fields = {r["name"]: {"label": html.unescape(r.get("label") or ""), "type": CATALOG_TYPES.get(r.get("type"), r.get("type"))}
              for r in fieldfit.packaged_rows()}
    return {"fields_index": {fm.SUBMISSION: {"read": bool(fields), "fields": fields}}}


def on_submission(field: dict, section: dict, components: dict) -> bool:
    component = components.get(section.get("component")) or {}
    return fm.canonical(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c") == fm.SUBMISSION


def options(field: dict) -> list[str]:
    return [str(o.get("value", o.get("label")) if isinstance(o, dict) else o) for o in field.get("options") or []]


def used_names(plan: dict) -> set[str]:
    """Every field name the plan uses, in a question, a rule, a mapping or a link parameter: a packaged field holds one answer."""
    said = {**plan, "library_matches": None, "components": [{k: v for k, v in c.items() if k not in SUGGESTED} for c in plan.get("components") or []]}
    return set(re.findall(r"[A-Za-z][A-Za-z0-9_]*__c", json.dumps(said).replace(N, "").replace("*__", "")))


SUGGESTED = ("library_match", "library_closest")  # a component only suggested holds no answer yet (issue 729)


def suggested_names(plan: dict) -> dict[str, set]:
    """{packaged field: the components it is suggested with}: kept free for that section's own questions, never for another's. An About
    you whose suggestion held the respondent's name, email and phone lost those very fields to generic Text Questions."""
    out: dict = {}
    for c in plan.get("components") or []:
        for name in used_names({"components": [{k: v for k, v in (c.get("library_match") or {}).items() if k in ("holds", "submission_map")}]}):
            out.setdefault(name, set()).add(c.get("key"))
    return out


def rejected(field: dict) -> set[str]:
    return {fm.bare(r.get("field")) for r in (field.get("meaning_check") or {}).get("rejected") or [] if isinstance(r, dict) and r.get("field")}


# ---------------------------------------------------------------- one question for a run of check boxes
def box_key(field: dict):
    """What ties a check box to the others of its question, or None. Only the designer's own `choice_of` or a day name ties
    boxes: a shared "Consent: ..." shape never does, and a consent, agreement, waiver, policy or acknowledgement box stays
    its own question, each with its own answer."""
    if field.get("control") != "Checkbox" or not field.get("new_field") or field.get("variant") == "attestation":
        return None
    label = str(field.get("label") or "").strip()
    if AGREEMENT.search(f"{label} {field.get('choice_of') or ''}"):
        return None
    if field.get("choice_of"):
        return ("question", str(field["choice_of"]).strip())
    if DAY.get(label.rstrip(":.").lower()) or DAY_END.search(label):
        return ("days", "Days available")
    return None


def choice(field: dict) -> str:
    """The box's choice: a day's name, or its label without the question it repeats ("Roles: Math tutor" is Math tutor)."""
    label = str(field.get("label") or "").strip()
    asked = str(field.get("choice_of") or "").strip()
    if asked and label.lower().startswith(asked.lower().rstrip("?:") + ":"):
        return label.split(":", 1)[1].strip()
    if asked and label.lower().startswith(asked.lower().rstrip("?:") + " "):  # "Role Book Drives": the box's own words
        return label[len(asked.rstrip("?:")):].strip()
    day = DAY_END.search(label)
    return DAY.get(label.rstrip(":.").lower()) or (DAY.get(day.group(1).lower()) if day else None) or label


def is_choice(question: dict, first: dict, drop: dict, box: dict) -> bool:
    """Whether merge_runs made this box a choice of the question: the box's choice, in merge_runs' own words, is one the question offers now. Its record on the
    dropped entry (choice_of, with the label it read) says what it joined, and is believed only for what the source asks with a box, or as a yes or a no, on a question
    that takes several. An entry without that record (drawn before issue 743, or written by hand) is held to the source's own words: each box has a choice of its own."""
    import starter_plan  # here: it reads this module
    answers = lambda f: {" ".join(str(o).split()).casefold() for o in starter_plan.option_labels(f)}  # noqa: E731
    ticked = lambda f: starter_plan.control_for(f)[0] == "Checkbox" or bool(answers(f)) and answers(f) <= {"yes", "no", "true", "false"}  # noqa: E731
    if question.get("control") != "MultiPicklist" or not ticked(first) or not ticked(box):
        return False
    offered = [{" ".join(str(x).split()).casefold() for x in ((o.get("value"), o.get("label")) if isinstance(o, dict) else (o,)) if x} for o in question.get("options") or []]
    made = drop.get("choice_of")
    read = lambda f: {"control": "Checkbox", "new_field": True, "label": f.get("label"), "choice_of": made or question.get("label")}  # noqa: E731
    has = lambda f: bool(box_key(read(f))) and any(" ".join(choice(read(f)).split()).casefold() in o for o in offered)  # noqa: E731
    if made:
        return has(drop if drop.get("label") else box)
    return (has(first) and has(box) and choice(read(first)).casefold() != choice(read(box)).casefold())


def field_name(label: str) -> str:
    return (apiname.make(label, "Q", 37) if apiname.words(label) else "Choices") + "__c"


def merge_runs(plan: dict, ch: list) -> None:
    """Each run of two or more check boxes of one question, in one section, becomes one multi-select question."""
    text = json.dumps(plan)
    for p, page in enumerate(plan.get("pages") or []):
        for s, section in enumerate(page.get("sections") or []):
            fields, out, i = section.get("fields") or [], [], 0
            while i < len(fields):
                key = box_key(fields[i])
                run = [fields[i]]
                while key and i + len(run) < len(fields) and box_key(fields[i + len(run)]) == key:
                    run.append(fields[i + len(run)])
                ruled = any(text.count(f'"{f.get("field")}"') > 1 for f in run)  # a rule or mapping reads one box: kept as it is
                same_rule = len({json.dumps(f.get("condition"), sort_keys=True) for f in run}) == 1
                if len(run) < 2 or ruled or not same_rule:  # the whole run stays as it is, never a part of it merged
                    out += run
                    i += len(run)
                    continue
                label, choices = key[1], [choice(f) for f in run]
                merged = {k: v for k, v in run[0].items() if k in ("source_id", "object", "widths", "condition", "help", "sensitive")}
                if first := next((f["source_id"] for f in run if f.get("source_id")), None):
                    merged["source_id"] = first  # a box the draft added first names no question of the source
                merged.update(label=label, field=field_name(label), new_field=True, control="MultiPicklist", variant="multiselectcheckbox",
                              required=any(f.get("required") for f in run), options=choices, status="verify",
                              placement="submission: one multi-select for the choices the source prints as separate check boxes")
                out.append(merged)
                where = f"pages[{p}].sections[{s}]"
                ch.append(f"{where}: {len(run)} check boxes ({', '.join(choices)}) -> one multi-select question, {label!r}")
                plan.setdefault("dropped", []).extend(
                    {"source_id": f["source_id"], "label": f.get("label") or "", "asked_in": first, "choice_of": label,  # is_choice reads it back (issues 626, 743)
                     "reason": f"a choice of {label!r}: now one option of that multi-select question"}
                    for f in run if f.get("source_id") and f["source_id"] != first)
                for f in run:
                    forget(plan, f.get("field") or "")
                if planrules.has_source_form(plan):
                    plan.setdefault("changes_from_source", []).append(
                        {"change": f"The check boxes {', '.join(choices)} are one question, {label!r}, saved in one field",
                         "why": "each box is a choice of the same question; the form still shows a box for each, and one field per box would "
                                "add a field to the org for every choice", "kind": "web"})
                i += len(run)
            section["fields"] = out


# ---------------------------------------------------------------- the ladder
def owner(field: dict, before: list) -> str | None:
    """The words of the choice question a bare "Other" box belongs to: the one its show rule reads, else the question just
    before it that offers Other. None when there is none."""
    asked = [f for f in before if controller.reads(field.get("condition"), [f])] or [f for f in before[-1:] if any(re.match(r"\s*other\b", o, re.I) for o in options(f))]
    return str(asked[-1].get("label") or "") if asked else None


def other_field(field: dict, about: str | None, cat: dict, fits) -> tuple[str, str] | None:
    """Rung 1 for a bare "Other" box: the packaged Other field of the question it belongs to, or None."""
    if not about:
        return None
    found = fm.check(cat, fm.SUBMISSION, f"{about} Other", "", fm.plan_kind(field), None, None, ())
    words = fm.label_words(about)
    for entry in (found.get("choice") or []) + (found.get("candidates") or []):
        name = str(entry.get("field") or "")
        if name.startswith(N) and "Other" in name and words & fm.name_words(name) and fits(name):
            return name, f"the packaged {html.unescape(entry.get('label') or fm.bare(name))} field holds the Other answer to {about!r}"
    return None


def named(field: dict, cat: dict, used: set, refused: set, before: list = (), title: str = "", drafted: bool = False, row: bool | None = None) -> tuple[str, str] | None:
    """Rung 1: (packaged field, why) for a packaged named field that holds this question, or None. `before` is the questions
    above it in its section, which a bare "Other" box belongs to. `title` is its section's: a plain "Phone" under
    "Emergency Contact" is the second contact's (the Contact 2 block, form-type-rules), never the respondent's (#382).
    `row`: the section lists people, a row each, and each is their row's Contact 2; False when its rows are nobody's, None with no rows (issue 799).
    `drafted`: no source form asks this, so a long box the draft chose may be the short text its own field holds (issue 674)."""
    label, kind = str(field.get("label") or ""), fm.plan_kind(field)
    third = bool(THIRD_PARTY.search(label) or (THIRD_PARTY.search(title) and not fm.PERSON_TWO.search(label)))
    person = "2" if row or fm.PERSON_TWO.search(label) or (not third and fm.PERSON_TWO.search(title)) else None
    asked = options(field)
    fields = cat["fields_index"][fm.SUBMISSION]["fields"]
    values = {r["name"]: [str(v) for v in r.get("picklistValues") or []] for r in fieldfit.packaged_rows()}

    def fits(name: str) -> bool:
        if planrules.AGE.search(name):  # a formula on the birthdate: nobody can answer on it (issue 799)
            return False
        if fm.bare(name) in used or fm.bare(name) in refused or ((third or row is False) and fm.PERSON.match(fm.bare(name))):
            return False
        return not asked or samechoice.takes(field, values.get(name) or [])

    if BARE_OTHER.match(label):
        return other_field(field, owner(field, list(before)), cat, fits)
    found = fm.check(cat, fm.SUBMISSION, fm.PERSON_TWO.sub(" ", label) if person else label, "", kind, field.get("options"), person, used)
    if found["verdict"] == "reuse":
        choice_ = next((e for e in found["choice"] if e["origin"] == "packaged" and fits(e["field"])), None)
        if choice_:
            return choice_["field"], f"the packaged {choice_['label']} field means the same"
    if drafted and kind == "longtext" and field.get("control") == "TextArea":  # the one control change: a Text field holds 255 characters
        short = named({**field, "control": "TextInput", "variant": "standard"}, cat, used, refused, before, title, row=row)
        if short:
            return short[0], f"{short[1]}, in one line of up to 255 characters"
    wanted = CHOICE_TYPES.get(field.get("control"))
    if not wanted or len(asked) < 2 or {o.casefold() for o in asked} == {"yes", "no"}:
        return None
    words = fm.label_words(label)
    for r in fieldfit.packaged_rows():
        name = r["name"]
        if (r.get("type") != wanted or fm.SCALE.match(fm.bare(name)) or fm.ANY_SLOT.match(fm.bare(name)) or fm.PLUMBING_FAMILY.match(fm.bare(name))
                or fm.bare(name) in fm.PLUMBING or not fits(name)):
            continue
        who = fm.PERSON.match(fm.bare(name))
        if who and who.group(1) != fm.which_person(label, "", person):
            continue
        if words & (fm.label_words(html.unescape(r.get("label") or "")) | fm.name_words(name)):
            return name, f"the packaged {html.unescape(r.get('label') or '')} field offers every choice"
    return None


# The type of packaged field each control saves on
PART_TYPES = {"Checkbox": {"Checkbox"}, "FileUpload": {"LongTextArea"}, "Picklist": {"Picklist"}, "MultiPicklist": {"MultiselectPicklist"},
              "TextInput": {"Text"}, "FormattedInput": {"Phone", "Email", "Url"}, "DateInput": {"Date"}, "SignaturePad": {"Html"}, "NumberInput": {"Number", "Currency"}}
LISTS_PEOPLE = ("household_members", "optional_identity")  # settled last: their first and last name are also the respondent's


def catalog_parts(plan: dict, components: dict, used: set, kept: dict | None = None) -> tuple[dict, dict]:
    """({question: (packaged field, why)}, {packaged field, with its section for a row's person: the question it is held for}) over every common section of the plan:
    each part goes to the question whose own words say it is that part (patterns.claims), and is held for it even when that
    question is saved elsewhere or its type does not fit, so a look-alike never takes it."""
    rows = {fm.bare(r["name"]): r for r in fieldfit.packaged_rows()}
    marked = [s for page in plan.get("pages") or [] for s in page.get("sections") or [] if s.get("common_section")
              and not (s["common_section"] == "signature" and s.get("common_variant") == "guardian")]
    own, held, second = {}, {}, second_contact(plan, rows)
    for section in sorted(marked, key=lambda s: s["common_section"] in LISTS_PEOPLE):
        pattern, title = section["common_section"], str(section.get("Header_Title__c") or "")
        fields = section.get("fields") or []
        theirs = {n for n, keys in (kept or {}).items() if section.get("component") not in keys}
        row, busy = peoplerows.asks_people(plan, section), peoplerows.taken(plan, section, used)
        theirs |= second if section.get("common_variant") != "participant" and not row else set()
        spot = lambda n: (id(section), n) if row and peoplerows.person(n) else n  # noqa: E731, B023  a row's person is that row's own
        for i, names in patterns.claims(pattern, fields, title, section.get("common_variant")).items():
            field = fields[i]
            if not on_submission(field, section, components):
                continue
            # A reference's phone is never the main submission's second contact: only its row's (commonshape.ROW_PLACEMENT)
            names = list(dict.fromkeys(map(peoplerows.theirs, names))) if row else names
            free = [n for n in names if n not in busy and n not in theirs and spot(n) not in held and n in rows and not (pattern == "references" and fm.PERSON.match(n))]
            fit = next((n for n in free if n not in rejected(field) and fits_part(field, rows[n])), None)
            if fit or free:
                held[spot(fit or free[0])] = id(field)
            if fit:
                own[id(field)] = (N + fit, f"the {(patterns.section(pattern) or {}).get('title')} common section's own field")
    return own, held


def second_contact(plan: dict, names) -> set:
    """The Contact 2 fields, kept for who takes part when the form asks one: a grandparent's phone is never the camper's."""
    from . import commonshape  # noqa: E402
    return {fm.bare(n) for n in names if fm.bare(n).startswith("Contact2_")} if commonshape.participants(plan) else set()


def settle_people(plan: dict, new: set = frozenset(), typed: set = frozenset()) -> None:
    """Who fills in the form and who takes part, on their packaged fields before anything reads them (issue 741): the parent's name was
    given its Contact 1 field only at the draw, after spec_plan.py had placed the respondent's questions on the Contact, and the draw
    was refused. `new`: the questions the spec wants on a new field; `typed`: those whose control or choices it types. The rest of the ladder runs at the draw, after the org's library."""
    if not fieldfit.packaged_rows() or plan.get("build"):
        return
    from . import commonshape  # noqa: E402
    commonshape.mark(plan)
    commonshape.free_second_contact(plan, typed)
    components = {c.get("key"): c for c in plan.get("components") or []}
    own, _ = catalog_parts(plan, components, used_names(plan))
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            if section.get("common_section") not in ("contact", "second_person"):
                continue
            for field in section.get("fields") or []:
                if id(field) not in own or not field.get("new_field") or field.get("source_id") in new:
                    continue
                old, (name, why) = field["field"], own[id(field)]
                for key in ("new_field", "meaning_check", "length"):
                    field.pop(key, None)
                field.update(field=name, placement=f"submission: {why}", status="supported")
                controller.follow(plan, field, old)
                forget(plan, old)


def fits_part(field: dict, row: dict) -> bool:
    """Whether the packaged field saves this question's answer: its type, and every choice it offers."""
    kind = {"phone": {"Phone"}, "email": {"Email"}, "url": {"Url"}}.get(field.get("variant")) if field.get("control") == "FormattedInput" else None
    offered = {str(v).casefold() for v in row.get("picklistValues") or []}
    return row.get("type") in (kind or PART_TYPES.get(field.get("control"), ())) and all(o.casefold() in offered for o in options(field))


def slot(field: dict, used: set, refused: set) -> tuple[str, str] | None:
    """Rung 2: (generic slot, why) for the first free packaged slot of the question's type, or None."""
    kind = fm.plan_kind(field)
    kind = SLOT_KIND.get(kind, kind)
    if kind not in fm.SLOTS or (field.get("control"), field.get("variant")) == ("NumberInput", "currency") or any(fm.ANY_SLOT.match(r) for r in refused):
        return None
    if kind == "yesno" and {o.casefold() for o in options(field)} != {"yes", "no"}:
        return None
    prefix = fm.SLOTS[kind]
    numbered = sorted((int(m.group(1)), r["name"]) for r in fieldfit.packaged_rows()
                      for m in [re.match(re.escape(N + prefix) + r"(\d+)__c$", r["name"])] if m)
    free = next((name for _, name in numbered if fm.bare(name) not in used), None)
    return (free, f"the packaged generic {fm.SLOT_NAMES[kind]} holds it, with the question's own words on the form") if free else None


def keep_fields(before: dict, plan: dict) -> None:
    """A packaged field that an edit took off one question is no reason to move another question onto it (issue 785: a field written on one question moved the one four pages on): each
    question that had a field of its own keeps it, on this draw and on every later one."""
    had = {id_: f.get("field") for id_, f in _by_source(before)}
    free = used_names(before) - used_names(plan)
    for ident, f in _by_source(plan) if free else ():
        if f.get("new_field") and had.get(ident) == f.get("field"):
            told = f.setdefault("meaning_check", {}).setdefault("rejected", [])
            told += [{"field": name, "why": "it was another question's when this one was given a field of its own"} for name in sorted(free - rejected(f))]


def _by_source(plan: dict) -> list:
    return [((str(f.get("source_id") or ""), f.get("field")), f) for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or []]


def forget(plan: dict, name: str) -> None:
    """A proposal to create a field that is no longer new is no longer a question."""
    if not name:
        return
    said = re.compile(rf"\b{re.escape(fm.bare(name).replace('*__', ''))}\b")
    if plan.get("questions"):
        plan["questions"] = [q for q in plan["questions"] if not said.search(json.dumps(q))]


rename = controller.rename  # build-template's orgdesign.py takes it by this name
same_field = controller.same_field


def place(plan: dict) -> list[str]:
    """Merge the check box runs, then put each new Form Submission question on the first rung that holds it, in place.
    Returns what changed, one line each."""
    ch: list[str] = []
    cat = catalog()
    if not cat["fields_index"][fm.SUBMISSION]["read"] or plan.get("build"):  # handed to build-template: its fields may exist already
        return ch
    merge_runs(plan, ch)
    from . import commonshape  # noqa: E402  it reads the plan the way the starter leaves it
    commonshape.mark(plan)
    commonshape.free_second_contact(plan)
    components = {c.get("key"): c for c in plan.get("components") or []}
    used, kept = used_names(plan), suggested_names(plan)
    theirs = second_contact(plan, types := {name: info["type"] for name, info in cat["fields_index"][fm.SUBMISSION]["fields"].items()})
    others = otherparty.of_plan(plan)
    listed = {r["name"]: r.get("picklistValues") for r in fieldfit.packaged_rows()}
    drafted = not planrules.has_source_form(plan)
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for field in section.get("fields") or []:
                if id(field) in others and field.get("new_field"):
                    otherparty.reject(field, others[id(field)])
    own, held = catalog_parts(plan, components, used, kept)
    for p, page in enumerate(plan.get("pages") or []):
        for s, section in enumerate(page.get("sections") or []):
            row = peoplerows.asks_people(plan, section) if peoplerows.repeats(section) else None
            for i, field in enumerate(section.get("fields") or []):
                if not field.get("new_field") or not field.get("field") or not on_submission(field, section, components):
                    continue
                if fm.bare(field["field"]) in planrules.ROLE_FIELDS:  # the guardian's own field, named for the role: never moved
                    continue
                refused = rejected(field)
                spots = {n: who for n, who in held.items() if not (row and peoplerows.person(n))} | {n[1]: who for n, who in held.items() if n[0] == id(section)}
                taken = peoplerows.taken(plan, section, used) | {n for n, who in spots.items() if isinstance(n, str) and who != id(field)} | {n for n, keys in kept.items() if section.get("component") not in keys}  # another question's part
                if section.get("common_variant") != "participant" and not row:
                    taken |= theirs
                meant = named(field, cat, taken, refused, section["fields"][:i], str(section.get("Header_Title__c") or ""), drafted, row)
                mine = own.get(id(field))
                # A consent's packaged field of its own (the liability waiver's) says more than "I agree" does
                found = (meant or mine if section.get("common_section") == "consents" else mine or meant) or slot(field, taken, refused)
                if not found or samechoice.unsure(plan, field, listed.get(found[0]) or []):  # a rule on it could not follow
                    continue
                old, (new, why) = field["field"], found
                used.add(fm.bare(new))
                for key in ("new_field", "meaning_check", "length"):
                    field.pop(key, None)
                field.update(field=new, placement=f"submission: {why}")
                controller.follow(plan, field, old)
                words = samechoice.settle(plan, field, listed.get(new) or [])
                if words:  # the form shows the question's own words, and the field keeps its values
                    why += f"; {samechoice.said(words)}"
                    plan.setdefault("decisions", []).append({"what": f"{str(field.get('label') or '').strip()!r} saves in the packaged field: {samechoice.said(words)}",
                                                             "why": "The field's own values say the same in other words, so no new field is made"})
                if field.get("control") == "TextArea" and types.get(new) == "Text":
                    field.update(control="TextInput", variant="standard")
                if field.get("status") == "verify":
                    field["status"] = "supported"
                forget(plan, old)
                ch.append(f"pages[{p}].sections[{s}].fields[{i}].field: {json.dumps(old)} -> {json.dumps(new)} ({why})")
    if drafted:
        commonshape.rules(plan, ch)
    return ch
