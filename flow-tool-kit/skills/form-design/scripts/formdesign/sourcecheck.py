"""The source check: plan.json compared with the source the person gave, as form-migrate read it (ir.json).

Every other check compares the plan, the canvas and the built form with each other, so a source that was misread, or a
plan that drifted from it, passed them all (issue 423). This one reads the two sides and says where they
differ, one finding per line:

    DIFFERENCE  the reply states it under "Differences from your original", or the plan is fixed first; never silent
    NOTE        a difference the plan already records with its reason, or one a look allows: said when the person would see it

What is compared: the questions (missing, left out, invented, their labels, the kind of control, their order and the
section each sits in), the pages and sections (count, order, numbers, titles, a subtitle of the run's own), each choice
list (count, wording, order, in the words the source prints), the required marks in both directions, each format check (issue 544), two questions saving
to one field, the show and hide rules in both directions (a rule left out, and a rule that hides a question the source
always shows), and the features a source has (save and resume, repeating blocks, uploads).

The look decides how structure counts. "original" keeps the source's pages and sections, so a difference there is a
DIFFERENCE; "optimised" regroups on purpose, so the same finding is a NOTE. Content (a question missing or invented, a
choice list, a required mark, a shared field, a rule, a feature) is a DIFFERENCE with either look.

Nothing is exempt by name (issue 452). What the plan may do differently comes from three short lists in
original.py, and from nowhere else: COMPONENTS, what the design system defines (an address is the Address component with
its five parts, an agreement line the consent card, a signature line the signature pad: the component and the look are
the design system's, the content the source's), PATTERNS, the design system's common sections that give another person's
details their shape (an emergency contact on Contact 2, references as one Repeater; issue 456), and WEB, what an online
form cannot do the source's way (one date for Month, Day and Year; the boxes of one question as one question; a number for
a page the source does not name). Each is recognised, counted and said once as how Flow Tool Kit asks that item. What
counts as a part of a common section (the signature's Printed Name, Date and pad, the guardian's own three, the emergency
contact's Contact 2 parts, a section that repeats) is read from the design system's common sections
(design-system/patterns/, through ../../shared/lib/patterns.py), never from a list of its own (issue 456). They never cover
content: a question, a label, a choice, a required mark, a title or a question's section that differs is a difference
whatever control asks it.

A finding a script can decide carries its fix as `edits` (the --edits shape): original.enforce applies those on every
draw, before the canvas, and the rest are corrected by the same turn (references/correcting.md).

A difference the person wants is recorded where the plan already records such things: `required_change` or `label_change` on the
question, an addition asked for by name (`additions`), `keep_pages` on the plan, a `dropped` entry with its reason, an approved addition or suggestion, or an entry
of `changes_from_source` that carries the finding's code in `difference` ("sections.numbering", or with its question,
"choices.wording:tfa_12"). A recorded difference is a NOTE that says so.

The check reads only. It trusts ir.json as the source's read: what form-migrate itself misread is not seen here, and a
part its coverage marks unread is said to be uncompared, never taken as the same. Python 3 standard library only.
"""
from __future__ import annotations

import difflib
import html
import pathlib
import re
import sys
from dataclasses import dataclass

from . import askedfor, grouprules, original, planrules, requiredness, suggestions

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import patterns  # noqa: E402  the design system's common sections (design-system/patterns/)

# "DIFFERENCE", never "ERROR": a draw's ERROR lines stop it, and these never do
ERROR, NOTE = "DIFFERENCE", "NOTE"

# What the plan may do differently, and how the reply says it once: the design system's components and common sections,
# and what an online form forces (original.COMPONENTS, original.PATTERNS and original.WEB). There is no other list, and
# no skip by name in the comparison.
KNOWN = tuple(original.SAID.items())
ADDRESS_PARTS = original.COMPONENTS["address"][3]  # the parts the Address component carries by its own definition

NOT_ASKED = ("hidden", "submit", "button", "reset", "image", "password")  # as starter_plan.NOT_ASKED: never a question
REPEATING = planrules.REPEATING
CHOICE_CONTROLS = ("Picklist", "MultiPicklist")
UPLOAD_CONTROLS = ("FileUpload", "ImageUpload")
NO_CHOICES_OF_ITS_OWN = ("Address", "DateInput")  # the Address component's own state list; the month list of one date (WEB, date)
# The kind of answer a control takes: what the source decides. Which control of a kind is drawn is the design system's.
FAMILY = {"TextInput": "text", "FormattedInput": "text", "NumberInput": "text", "TextArea": "text", "RichTextInput": "text",
          "DateInput": "date", "Picklist": "one choice", "MultiPicklist": "several choices", "Checkbox": "a check box",
          "FileUpload": "a file", "ImageUpload": "a file", "SignaturePad": "a signature", "Address": "an address"}
TWO_CHOICES = ("picklist", "radio", "radiobuttons")  # a Checkbox drawn as two labelled choices asks one choice
# The headings a person reads. Title__c is the section record's own name, written on every section and shown nowhere.
TITLE_KEYS = ("Header_Title__c", "inner_title", "Divider_Title__c")


def parts_of(pattern: str, variant: str | None = None) -> set:
    """The field names of a common section's parts (or of one of its variants), from the design system's patterns."""
    return {str(f.get("field")) for f in patterns.parts(pattern, variant) if f.get("field")}


# A signature is Printed Name, Date and the pad; a guardian signs on their own three. planrules' names only when the
# design system's patterns are not beside the skill.
GUARDIAN_FIELDS = parts_of("signature", "guardian") or set(planrules.GUARDIAN_FIELDS.values())
SIGNATURE_FIELDS = (parts_of("signature") or set(planrules.SIGNATURE_FIELDS.values())) | GUARDIAN_FIELDS
# The known change a common section's own parts are counted as (original.PATTERNS, and the components it is)
PATTERN_KNOWN = {**{p: code for code, entry in original.PATTERNS.items() for p in entry[0]},
                 "signature": "signature", "address": "address"}
UNREAD = ("not_captured", "unknown")
# A section's printed number: "2 Address", "2. Address", "Section 2: Address"
DASHES = chr(0x2013) + chr(0x2014) + "-"  # written by number, as sectiontitles.py does
NUMBERED = re.compile(r"^\s*(?:(?:section|part|step)\s+)?(\d{1,3})\s*[.):" + DASHES + r"]?\s+(?=\S)(.*)$", re.I | re.S)
GENERIC_PAGE = re.compile(r"^(?:page|step)?\s*\d*$", re.I)
# A required mark the source prints beside the words, which a fillable box's own flag can miss
PRINTED_REQUIRED = re.compile(r"(?:^\s*\*|\*\s*:?\s*$|\(\s*required\s*\)|\brequired\s*$)", re.I)
SHOWN = 5  # names listed in one finding before "and N more"
CLOSE = 0.6  # how alike two choices are before one is taken as the other reworded


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str   # what kind of difference: "choices.wording"
    text: str   # the difference in plain words, for the reply
    about: str = ""  # the source id or name it is about, when one question or field
    fix: str = ""    # how the plan is fixed, when one edit does it
    edits: tuple = ()  # the fix as --edits, when a script can decide it: original.enforce applies it on every draw

    @property
    def key(self) -> str:
        return f"{self.code}:{self.about}" if self.about else self.code

    def line(self) -> str:
        return f"{self.severity} {self.key}: {self.text}" + (f" | fix: {self.fix}" if self.fix else "")


# ---------------------------------------------------------------- words
def text_of(value) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).split())


def same(value) -> str:
    """How two texts are compared: no markup, one space, no closing colon, no case."""
    return text_of(value).rstrip(":").strip().casefold()


def clip(value, limit: int = 70) -> str:
    words = text_of(value)
    return words if len(words) <= limit else words[:limit - 3].rstrip() + "..."


def listed(names: list, limit: int = SHOWN) -> str:
    names = [repr(clip(n)) for n in names]
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


REQUIRED_MARK = re.compile(r"\s*\*+\s*$")  # a mark beside the words is the required mark, not a word


def shared_words(labels: list) -> str:
    """The words every label opens with, "" when they share none (or one of them is nothing else)."""
    words = [str(label).split() for label in labels]
    shared = []
    for column in zip(*words):
        if len({w.lower() for w in column}) != 1:
            break
        shared.append(column[0])
    return " ".join(shared) if shared and not any(map(planrules.own_question, labels)) and len(words) > 1 and all(len(w) > len(shared) for w in words) else ""


def numbered(title) -> tuple[int | None, str]:
    """(the number a title prints, its words): "2 Address" is (2, "Address"); a badge and "Section 1" both come off."""
    number, words = None, text_of(title)
    for _ in range(2):
        found = NUMBERED.match(words)
        if not found:
            break
        number = int(found[1]) if number is None else number
        words = found[2]
    return number, words


# ---------------------------------------------------------------- the source, as form-migrate read it
class Source:
    """The read's questions, sections, pages, rules and features, each asked once."""

    def __init__(self, ir: dict):
        self.ir = ir
        self.info = ir.get("source") or {}
        self.platform = str(self.info.get("platform") or "").lower()
        self.coverage = self.info.get("coverage") or {}
        self.nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}
        self.every = {str(f.get("id")): f for f in ir.get("fields") or [] if f.get("id") is not None}
        self.asked = [f for f in planrules.source_questions(ir)
                      if str(f.get("input_type") or f.get("tag") or "").lower() not in NOT_ASKED]
        self.ids = [str(f.get("id")) for f in self.asked]
        self.by_id = {str(f.get("id")): f for f in self.asked}
        self.dates = self._dates()
        self.sections, self.section_of = self._sections()
        self.pages = planrules.source_pages(ir, self.platform)
        # A PDF read from its fill boxes alone holds the page each box is on and no heading (planrules.source_places): its
        # sections are not known, which is not the same as a source that prints none
        self.frames_unread = not self.sections and bool(self.asked) and all(
            str(f.get("tag") or "") == "pdf-widget" for f in self.asked)
        import starter_plan  # a page's title as the plan reads it: its label, else an id that is words

        self.page_titles = [t for t in (text_of(starter_plan.title_of(n)) for n in self.nodes.values() if n.get("tag") == "page")
                            if t and not GENERIC_PAGE.match(t) and not planrules.looks_like_id(t)]
        # Save and resume as every reader records it (form.save_and_resume, written only when the source has it)
        self.saves = bool((ir.get("form") or {}).get("save_and_resume"))

    def unread(self, aspect: str) -> bool:
        return self.coverage.get(aspect) in UNREAD

    def label(self, source_id: str) -> str:
        field = self.every.get(str(source_id)) or {}
        return clip(field.get("label_as_printed") or field.get("label") or source_id)

    def kind(self, source_id: str) -> str:
        field = self.every.get(str(source_id)) or {}
        return str(field.get("input_type") or field.get("tag") or "").lower()

    def above(self, field: dict) -> list:
        """The structure a question sits in, nearest first: its group, its section, its page."""
        node_id = field.get("section_id") if field.get("section_id") in self.nodes else field.get("section_path")
        out, seen = [], set()
        while node_id in self.nodes and node_id not in seen:
            seen.add(node_id)
            out.append(node_id)
            node_id = self.nodes[node_id].get("parent_id")
        return out

    def governed(self, element_id) -> list[str]:
        """The questions a rule or a repeat on this element covers: the question itself, or every question inside it."""
        if str(element_id) in self.by_id:
            return [str(element_id)]
        return [i for i, f in self.by_id.items() if element_id in self.above(f)]

    def _dates(self) -> dict:
        """{a folded date part: the question that asks the date}, from form-migrate's own date reader (starter_plan)."""
        import starter_plan  # here, so reading this module costs a draw nothing

        return {str(i): str(group.anchor) for i, group in starter_plan.date_groups(self.ir).items() if str(i) != str(group.anchor)}

    def _sections(self) -> tuple[list, dict]:
        """([{title, number, words, ids}] for each titled section in the source's order, {source id: its section or None}),
        placed the way the starter plan places a question: its nearest titled section, never a page or a layout group."""
        import starter_plan

        found, order, where = {}, [], {}
        for f in self.asked:
            key, _ = starter_plan.place_of(f, self.nodes)
            node = self.nodes.get(key)
            title = starter_plan.title_of(node) if node and node.get("tag") != "page" else ""
            if not title:
                where[str(f.get("id"))] = None
                continue
            if key not in found:
                number, words = numbered(title)
                found[key] = {"title": text_of(title), "number": number, "words": words, "ids": []}
                order.append(found[key])
            found[key]["ids"].append(str(f.get("id")))
            where[str(f.get("id"))] = found[key]
        return order, where


# ---------------------------------------------------------------- the plan
def title_of(section: dict) -> str:
    """The heading a section shows, "" when it shows none (an address or the rest of a section, asked in place)."""
    if section.get("Show_Header__c") is False:
        return ""
    return next((text_of(section[k]) for k in TITLE_KEYS if text_of(section.get(k))), "")


def bare(name) -> str:
    return str(name or "").removeprefix("FlowToolKit__")


def choices(value) -> list[str]:
    out = [text_of(o.get("label") or o.get("value")) if isinstance(o, dict) else text_of(o) for o in value or []]
    return [o for o in out if o]


def printed_choices(value) -> list[str]:
    """A source question's choices in the words the source prints for each, where the read kept them beside the stored
    value (a fillable PDF's box "No" printed "No, I am 16 or 17 ..."): the words a person reads, as starter_plan.plan_options
    writes them on the plan."""
    out = [text_of(o.get("label_as_printed") or o.get("label") or o.get("value")) if isinstance(o, dict) else text_of(o)
           for o in value or []]
    return [o for o in out if o]


class Plan:
    """The plan's sections and questions, each with where it sits."""

    def __init__(self, plan: dict):
        self.plan = plan
        self.sections = []  # (page index, section, title)
        self.fields = []    # (section, field)
        self.placed = {}    # source id: (section, field or repeater column)
        self.at = {}        # id(section): its path in the plan, for a fix
        self.page = {}      # id(section): its page
        for p, page in enumerate(planrules.pages(plan)):
            for n, section in enumerate(page.get("sections") or []):
                self.sections.append((p, section, "" if section.get("continues") else title_of(section)))  # a box that goes on with the one above it (placing.boxes)
                self.at[id(section)] = f"pages[{p}].sections[{n}]"
                self.page[id(section)] = page
                for field in section.get("fields") or []:
                    self.fields.append((section, field))
                    for entry in [field, *((field.get("repeater") or {}).get("columns") or [])]:
                        if entry.get("source_id"):
                            self.placed.setdefault(str(entry["source_id"]), (section, entry))
        self.dropped = {str(d.get("source_id")): d for d in plan.get("dropped") or [] if isinstance(d, dict) and d.get("source_id")}
        self.stated = {str(c["difference"]): c for c in plan.get("changes_from_source") or []
                       if isinstance(c, dict) and str(c.get("difference") or "").strip()}
        self.approved = planrules.approved_additions(plan)
        self.components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}

    def repeats(self, section: dict, field: dict | None = None) -> bool:
        return (section.get("component_type") in REPEATING or section.get("Component_Type__c") in REPEATING
                or bool(field is not None and field.get("repeater")))

    def has(self, control: str) -> bool:
        return any(f.get("control") == control for _, f in self.fields)

    def lands_on(self, section: dict, field: dict) -> tuple | None:
        """Where a question's answer is saved: the Form Submission field its section maps it to, else its own field. Each row
        of a Repeater or Table is a record of its own, so its questions only meet each other."""
        name = str(field.get("field") or "")
        if not name or bare(name) == "Id":
            return None
        mapped = (((self.components.get(section.get("component")) or {}).get("form_template_mapping") or {}).get("fields") or {}).get(name)
        if mapped:
            return (None, "Form_Submission__c", bare(mapped))
        obj = bare(field.get("object") or section.get("object") or "Form_Submission__c")
        return (id(section) if self.repeats(section) else None, obj, bare(name))


# ---------------------------------------------------------------- the comparison
class Check:
    def __init__(self, plan: dict, ir: dict):
        self.source, self.form = Source(ir), Plan(plan)
        self.original = planrules.fidelity(plan) != "optimised"  # no answer yet is held to the original
        self.asked = original.additions(plan)  # what the person asked for by name
        self.findings: list[Finding] = []
        self.known: dict[str, int] = {}

    # -- reporting
    def add(self, severity: str, code: str, text: str, about: str = "", fix: str = "", edits: list | None = None,
            addition: str = "", asked: bool = False) -> None:
        """One finding. `asked`: this page's or section's own difference is what the person changed on the drawn design (askedfor.py). A difference the plan records (changes_from_source `difference`), or an addition the person asked
        for by name (`additions`), is a NOTE that says so: it is never corrected back."""
        finding = Finding(severity, code, text, str(about or ""), fix, tuple(edits or ()))
        said = self.form.stated.get(finding.key) or self.form.stated.get(code)
        if severity == ERROR and said:
            finding = Finding(NOTE, code, f"{text} Recorded in the plan: {clip(said.get('change') or said.get('why'), 120)}", finding.about)
        elif severity == ERROR and (asked or askedfor.explains(self.form.plan, code, finding.about)):
            finding = Finding(NOTE, code, f"{text} Changed on the person's word.", finding.about)
        elif severity == ERROR and addition and addition in self.asked:
            finding = Finding(NOTE, code, f"{text} Added on the person's word ({original.ADDITIONS[addition]}).", finding.about)
        self.findings.append(finding)

    def structure(self, code: str, text: str, about: str = "", fix: str = "", edits: list | None = None, addition: str = "", asked: bool = False) -> None:
        """A difference in pages or sections: the original look keeps them, the optimised look regroups on purpose."""
        self.add(ERROR if self.original else NOTE, code, text, about, fix, edits if self.original else None, addition, asked)

    def by_whom(self, items: list, theirs):
        """(the ones that are nobody's word, False) and (the ones the person changed, True), each only when it holds any: one change never excuses another."""
        for asked in (False, True):
            some = [x for x in items if bool(theirs(x)) is asked]
            if some:
                yield some, asked

    def titled_by_person(self, section: dict) -> dict | None:
        return askedfor.row(self.form.plan, "section", askedfor.section_id(section), "Header_Title__c")

    def person_made(self, section: dict) -> bool:
        """The person named this section or made it: that it is not one of the original's is their word."""
        order = askedfor.row(self.form.plan, "section", askedfor.section_id(section), "order") or {}
        return bool(self.titled_by_person(section) or order.get("made"))

    def person_took(self, entry: dict) -> bool:
        """The original's section is gone because the person renamed or hid the title it had, or moved every one of its questions elsewhere."""
        words, plan = same(entry["words"]), self.form.plan
        for _, section, _ in self.form.sections:
            hid = askedfor.row(plan, "section", askedfor.section_id(section), "Show_Header__c")
            if hid and hid["value"] is False and same(numbered(str(section.get("Header_Title__c") or ""))[1]) == words:
                return True
        if any(r["what"] == "section" and r["key"] == "Header_Title__c" and same(numbered(str(r.get("was") or ""))[1]) == words for r in askedfor.rows(plan)):
            return True
        return {i for i in entry["ids"] if i in self.form.placed} <= askedfor.moved(plan, "field")

    def recognise(self, code: str, count: int = 1) -> None:
        """One more use of something original.COMPONENTS or original.WEB names: counted and said once, never a finding."""
        assert code in original.SAID, code
        self.known[code] = self.known.get(code, 0) + count

    def run(self) -> list[Finding]:
        for part in (self.questions, self.labels, self.controls, self.order, self.pages, self.sections, self.choice_lists,
                     self.required_marks, self.formats, self.shared_fields, self.rules, self.features):
            part()
        return self.findings

    # -- questions
    def questions(self) -> None:
        source, form = self.source, self.form
        if source.unread("fields"):
            self.add(NOTE, "questions.unread", "The original's questions could not all be read, so a question it asks may be missing here unseen.")
        for sid in source.ids:
            if sid in form.placed:
                continue
            label, drop = source.label(sid), form.dropped.get(sid)
            if drop is None:
                self.add(ERROR, "question.missing", f"The original asks {label!r}; the form does not ask it and the plan does not say why.", sid,
                         "place it, or list it in dropped with the reason")
                continue
            known = self.folded(sid)
            if known:
                self.recognise(known)
            elif not text_of(drop.get("reason")):
                self.add(ERROR, "question.dropped", f"The original asks {label!r}; the form leaves it out with no reason given.", sid,
                         "give the reason in its dropped entry, or place it")
            else:
                self.add(NOTE, "question.dropped", f"Left out: {label!r} ({clip(drop.get('reason'), 110)}).", sid)
        asking = self.suggested()
        addresses = 0
        for section, field in form.fields:
            sid, label, control = str(field.get("source_id") or ""), clip(field.get("label") or field.get("field")), field.get("control")
            known = self.own_part(section, field)
            if known:
                self.recognise(known)  # a single Name line asked as First and Last on Contact 2 (original.PATTERNS, commonshape.py)
                continue
            if sid and (sid in source.every or any(sid.startswith(known + "_") for known in source.every)):
                addresses += 1 if control == "Address" and not planrules.is_address_part(field) else 0
                continue
            name = bare(field.get("field"))
            if control == "Address" and field.get("variant") in ADDRESS_PARTS and self.in_address(section, field):
                continue  # a part the Address component carries by its own definition (Country; the Street line of the row's question)
            if name in SIGNATURE_FIELDS and self.signs(section):
                continue  # a printed name or date of the signature section, a trained pattern (original.COMPONENTS, signature)
            if sid in form.approved or id(field) in asking.get("approved", ()):
                self.add(NOTE, "question.added", f"Added on the person's word: {label!r}.", sid or name)
            elif id(field) in asking.get("proposed", ()):
                continue  # a suggestion nobody answered is drawn as one, outside the form, and asked with the draft
            else:
                self.add(ERROR, "question.invented", f"The form asks {label!r}, which the original does not.", sid or name,
                         "take it out; or, once the person agrees, record it in changes_from_source with approved true")
        if addresses:
            self.recognise("address", addresses)

    def in_address(self, section: dict, field: dict) -> bool:
        """True for a part of an address whose row asks a question of the source: the component's own part, never a
        question on its own."""
        for kind, run in planrules.addressparts.groups(section.get("fields") or []):
            if kind == "address" and any(f is field for f in run):
                row = next((f for f in run if not planrules.is_address_part(f)), None)
                return row is not None and str(row.get("source_id") or "") in self.source.every
        return False

    def folded(self, sid: str) -> str | None:
        """The known change a left-out source question went into, or None when it is simply left out."""
        source, form = self.source, self.form
        if source.dates.get(sid) in form.placed:
            return "date"
        if "Repeater" in str((form.dropped.get(sid) or {}).get("reason") or ""):
            for _, section, _ in form.sections:  # a later numbered copy, asked as another row of a common section that repeats
                if (patterns.section(section.get("common_section")) or {}).get("repeat") and form.repeats(section):
                    return PATTERN_KNOWN.get(section["common_section"], "people")
        field = source.every.get(sid) or {}
        label = same(field.get("label_as_printed") or field.get("label"))
        if source.kind(sid) == "checkbox":
            for _, other in form.fields:
                if other.get("control") in CHOICE_CONTROLS and source.kind(str(other.get("source_id") or "")) == "checkbox" \
                        and any(same(option) and same(option) in label for option in choices(other.get("options"))):
                    return "boxes"
        return None

    def own_part(self, section: dict, field: dict) -> str | None:
        """The known change for a question the common shape split off a source question ("<id>#last"): the source question
        is placed, and the field is one of the parts of the common section the plan section is. Else None."""
        sid, pattern = str(field.get("source_id") or ""), section.get("common_section")
        base = sid.split("#", 1)[0]
        if "#" not in sid or base not in self.form.placed or bare(field.get("field")) not in parts_of(str(pattern or "")):
            return None
        return PATTERN_KNOWN.get(pattern)

    @staticmethod
    def common_part(section: dict, field: dict) -> bool:
        """True for a question on one of the parts of the design system's common section its plan section is, one of
        original.PATTERNS (an emergency contact, references): the pattern gives that part its field and control."""
        pattern = str(section.get("common_section") or "")
        return any(pattern in entry[0] for entry in original.PATTERNS.values()) and bare(field.get("field")) in parts_of(pattern)

    def signs(self, section: dict) -> bool:
        """True when this section holds a signature the source asks for."""
        return any(f.get("control") == "SignaturePad" and str(f.get("source_id") or "") in self.source.every for f in section.get("fields") or [])

    def suggested(self) -> dict:
        """{"approved" or "proposed": the ids of the questions a suggestion put in the form}."""
        held, out = suggestions.held(self.form.plan), {}
        for _, section, _ in self.form.sections:
            for kind, status in held.items():
                if status != "declined":
                    out.setdefault(status, set()).update(id(f) for f in suggestions._asking(section, kind))
        return out

    # -- each question's words, its kind of control and its place
    def boxes(self, sid: str, field: dict) -> bool:
        """True when a source check box was placed as one question of several boxes (WEB, boxes)."""
        return self.source.kind(sid) == "checkbox" and field.get("control") in CHOICE_CONTROLS

    def labels(self) -> None:
        """A question keeps the words the source prints for it, with either look; and a label never only repeats the
        heading of the section it sits in, unless the source prints both."""
        source, form = self.source, self.form
        boxed: set = set()
        for sid in source.ids:
            if sid not in form.placed:
                continue
            section, field = form.placed[sid]
            asked = source.by_id[sid]
            printed = text_of(asked.get("label_as_printed") or asked.get("label")).rstrip(":").strip()
            mine = text_of(field.get("label"))
            hidden = bool(field.get("label_hidden"))
            if asked.get("label_source") == "section_heading":  # the source prints no words for it: the reader named it for its section
                if not hidden and same(mine) == same(title_of(section) and numbered(title_of(section))[1]):
                    self.add(ERROR, "label.heading", f"{mine!r} is printed once on the original, as its section's heading; the form shows it "
                             "again as the question's label.", sid, "hide the label (label_hidden true)",
                             [{"at": f"field[{sid}].label_hidden", "set": True}])
                continue
            if self.boxes(sid, field):
                # The boxes of one question (WEB, boxes): the question's words are the words the boxes share on the source
                # ("Available Monday", "Available Tuesday": Available), and with none it shows no label. Said once per question
                if id(field) in boxed or not self.original or text_of(field.get("label_change")):
                    continue
                boxed.add(id(field))
                own = str(field.get("source_id") or sid)
                offered = [same(o) for o in choices(field.get("options")) if same(o)]
                group = [i for i in source.ids if source.kind(i) == "checkbox" and (
                    (i in form.placed and form.placed[i][1] is field) or (i not in form.placed and any(
                        o in same(source.by_id[i].get("label_as_printed") or source.by_id[i].get("label")) for o in offered)))]
                words = shared_words([text_of(source.by_id[i].get("label_as_printed") or source.by_id[i].get("label")) for i in group])
                if words and same(mine) != same(words):
                    self.add(ERROR, "label", f"The check boxes of one question are asked under {mine!r}; the original prints {words!r} on each.", own,
                             "use the words the boxes share on the original", [{"at": f"field[{own}].label", "set": words}])
                elif not words and not hidden and mine:
                    self.add(ERROR, "label", f"The check boxes of one question are asked under {mine!r}, words the original does not print.", own,
                             "show the boxes with no label (label_hidden true)", [{"at": f"field[{own}].label_hidden", "set": True}])
                continue
            printed = REQUIRED_MARK.sub("", printed).strip()
            if not printed or same(mine) == same(printed) or text_of(field.get("label_change")) or sid in source.dates.values():
                continue
            self.add(ERROR, "label", f"The original prints {clip(printed)!r}; the form asks it as {clip(mine)!r}.", sid,
                     "write the original's own words, or record the person's reason in label_change",
                     [{"at": f"field[{sid}].label", "set": printed}])

    def family(self, control, variant=None) -> str:
        if control == "Checkbox" and str(variant or "") in TWO_CHOICES:
            return FAMILY["Picklist"]
        return FAMILY.get(control, str(control or "a question with no control"))

    def controls(self) -> None:
        """The kind of answer a question takes is the source's: a line to type on, one choice, several, a check box, a
        date, a file, a signature. Which control of that kind is drawn is the design system's (original.COMPONENTS)."""
        import starter_plan  # here, as the source's sections are read

        source, form = self.source, self.form
        for sid in source.ids:
            if sid not in form.placed:
                continue
            section, field = form.placed[sid]
            asked, control = source.by_id[sid], field.get("control")
            if "control" not in field or (field.get("repeater") and control == "Repeater"):
                continue  # a repeater's column, or a question with no control yet: the draw's own checks say so
            if self.common_part(section, field):
                continue  # the control a common section gives its part (original.PATTERNS: Contact 2's Relationship picklist)
            signs = (asked.get("signature") or {}).get("part") == "pad" if isinstance(asked.get("signature"), dict) else False
            wanted = "a signature" if signs else self.family(*starter_plan.control_for(asked))
            got = self.family(control, field.get("variant"))
            if control == "SignaturePad" and (signs or planrules.SIGNATURE_WORDS.search(f"{sid} {source.label(sid)}".replace("_", " "))):
                self.recognise("signature")
                continue
            if control == "Checkbox" and field.get("variant") == "attestation" and wanted in (FAMILY["Checkbox"], FAMILY["Picklist"]):
                self.recognise("consent")
                continue
            if got == wanted or (control == "Address" and wanted == "text"):
                continue  # an address line asked with the Address component (counted with its row)
            if wanted == FAMILY["FileUpload"] or (choices(asked.get("options")) and not choices(field.get("options"))):
                continue  # said by its own line: an upload asked as text, a choice question asked without its choices
            if self.boxes(sid, field) or sid in source.dates.values() and control == "DateInput":
                continue  # the boxes of one question, or one date for three lists: recognised where they fold
            if wanted == FAMILY["Picklist"] and got == FAMILY["Checkbox"] and len(choices(asked.get("options"))) <= 2:
                continue  # one box for a yes: the same answer
            if field.get("ux_only"):
                continue  # the second address's switch (WEB, second_address)
            self.add(ERROR, "control", f"{source.label(sid)!r} takes {wanted} on the original; the form asks it as {got} ({control}).", sid,
                     "ask it with a control of the original's kind, or record the person's reason in changes_from_source")

    def order(self) -> None:
        """With the original look the questions of a section come in the source's order. A section that moved, or a
        question asked in another section, is said by its own line (sections.order, question.section)."""
        if not self.original or self.source.frames_unread:
            return  # fill boxes come in the order the PDF lists them, which is not always the order the page prints
        source, form = self.source, self.form
        rank = {sid: n for n, sid in enumerate(source.ids)}
        seen: dict = {}
        # The box split off under a section, whose answers go to another record, is said by containment, not as an order
        split = {str(f.get("source_id") or "") for _, section, _ in form.sections if section.get("continues") for f in section.get("fields") or []}
        for _, field in form.fields:
            for entry in [field, *((field.get("repeater") or {}).get("columns") or [])]:
                sid = str(entry.get("source_id") or "")
                if bare(entry.get("field")) in SIGNATURE_FIELDS:
                    continue  # Printed Name, Date and the pad come in the signature pattern's order (original.COMPONENTS)
                home = id(source.section_of.get(sid))
                if sid in rank and sid not in split and sid not in seen.setdefault(home, []):
                    seen[home].append(sid)
        late = [(before, sid) for ids in seen.values() for n, sid in enumerate(ids) for before in ids[:n] if rank[before] > rank[sid]]
        for pairs, asked in self.by_whom(late, lambda pair: askedfor.turned(form.plan, "field", pair[1], pair[0])):
            sid = pairs[0][1]
            before = max((b for b, i in pairs if i == sid), key=rank.get)
            self.structure("questions.order", f"{source.label(sid)!r} comes after {source.label(before)!r} on the form; the original "
                           "asks it before.", sid, "put the questions in the original's order", asked=asked)

    # -- pages and sections
    def pages(self) -> None:
        source, plan = self.source, self.form.plan
        pages = planrules.pages(plan)
        named_by_person = lambda page: askedfor.row(plan, "page", askedfor.page_id(page), "Page_Label__c") is not None  # noqa: E731
        for p, page in enumerate(pages):
            if planrules.looks_like_id(page.get("Page_Label__c")):
                self.add(ERROR, "page.title.id", f"Page {p + 1} is named with the source's id, {text_of(page.get('Page_Label__c'))!r}, not words.", str(p + 1), asked=named_by_person(page))
        if source.pages and len(pages) != source.pages:
            words = f"The original has {source.pages} page(s); the form has {len(pages)}."
            if text_of(plan.get("keep_pages")):
                self.add(NOTE, "pages.count", f"{words} Recorded in the plan: {clip(plan.get('keep_pages'), 120)}")
            else:
                self.structure("pages.count", words, fix="keep the original's pages, or record the person's reason in keep_pages",
                               asked=plan.get("asked_pages") == {"was": source.pages, "now": len(pages)})
        named = [text_of(page.get("Page_Label__c")) for page in pages if text_of(page.get("Page_Label__c"))
                 and not planrules.looks_like_id(page.get("Page_Label__c"))]
        own = [n for n in named if same(n) not in {same(t) for t in source.page_titles}]
        theirs = {text_of(page.get("Page_Label__c")) for page in pages if named_by_person(page)}
        if own and source.page_titles:
            for some, asked in self.by_whom(own, theirs.__contains__):
                self.structure("page.title", f"Page name(s) {listed(some)} are not the original's, which names its pages {listed(source.page_titles)}.", asked=asked)
        elif own and all(planrules.GENERIC_PAGE.match(n) for n in own):
            self.recognise("pages", len(own))  # a page the source does not name is called by its number
        elif own and len(pages) > 1:  # a one-page form shows its page's name nowhere
            for some, asked in self.by_whom(own, theirs.__contains__):
                self.structure("page.titles.own", f"The original names no pages; the page name(s) {listed(some)} are the form's own.",
                               fix="name each page by its number (Page 1), or record the person's words in changes_from_source",
                               edits=[{"at": f"pages[{p}].Page_Label__c", "set": f"Page {p + 1}"} for p, page in enumerate(pages)
                                      if text_of(page.get("Page_Label__c")) in some], asked=asked)

    def sections(self) -> None:
        """Every section the form shows is a section of the source, with the source's title, number and place, and every
        question sits in the section the source asks it in. No section is passed over by what it holds: an address, a
        signer or the rest of a split section is compared like any other."""
        source, form = self.source, self.form
        by_words = {}
        for entry in source.sections:
            by_words.setdefault(same(entry["words"]), entry)
        matched, unmatched, own = [], [], []
        for p, section, title in form.sections:
            if self.guardian_only(section.get("fields") or []):
                continue  # a parent or guardian co-signs in a section of their own: the signature pattern (original.COMPONENTS)
            if planrules.looks_like_id(title):
                self.add(ERROR, "section.title.id", f"A section on page {p + 1} is titled with the source's id, {title!r}, not words.", title,
                         asked=self.titled_by_person(section) is not None)
            number, words = numbered(title)
            entry = by_words.get(same(words)) if title else None
            if entry is not None:
                matched.append((entry, number, title, section))
            elif title and not planrules.looks_like_id(title):
                (unmatched if source.sections else own).append((section, title))
            shown = text_of(section.get("Header_Subtitle__c")) if title else ""
            if shown and same(shown) != same(section.get("subtitle_source")):  # the original look adds none (Q58, issue 486)
                self.structure("section.subtitle", f"Under {title!r} the form prints {clip(shown)!r}, words the original does not have.", title,
                               "take the subtitle out", [{"at": f"{form.at[id(section)]}.Header_Subtitle__c", "remove": True}],
                               asked=askedfor.row(form.plan, "section", askedfor.section_id(section), "Header_Subtitle__c") is not None)
        if own and source.frames_unread:
            self.add(NOTE, "section.titles.own", "The read of the original holds its fill boxes and no headings, so the section title(s) "
                     f"{listed([t for _, t in own])} are not compared: they are the titles the page shows, as the spec wrote them.")
        elif own:
            # A page the original prints no headings on is grouped by what it asks (grouped_by_run): a trained pattern, in
            # either look (issue 452). Any other title of the form's own is a difference
            grouped = [t for s, t in own if s.get("grouped_by_run")]
            invented = [(s, t) for s, t in own if not s.get("grouped_by_run")]
            if grouped:
                self.add(NOTE, "section.titles.grouped", f"The original prints no section titles; the form groups its questions by what they "
                         f"ask, under {listed(grouped)}, as every Flow Tool Kit form does.")
            for some, asked in self.by_whom(invented, lambda x: self.person_made(x[0])):
                self.structure("section.titles.own", f"The original prints no section titles; the section title(s) {listed([t for _, t in some])} "
                               "are the form's own.", fix="show the questions with no section title, as the original does", asked=asked)
        seen = {id(entry) for entry, _, _, _ in matched}
        left = [entry for entry in source.sections if id(entry) not in seen and any(i in form.placed for i in entry["ids"])]
        # A section only named otherwise still holds the original's questions: one that left it is said, never covered by the new name (issue 754)
        named = {}
        for section, title in unmatched:
            entry = next((e for e in left if [e["title"]] == self.homes(section.get("fields") or [])), None)
            if entry is not None:
                named.setdefault(entry["title"], title)
        self.containment({entry["title"] for entry in left} - set(named), named)
        if not source.sections:
            return
        whose = []  # of each section that is not the original's, and each of the original's that is gone: whether the person did that
        for section, title in unmatched:
            home = self.homes(section.get("fields") or [])
            renamed = next((e for e in left if [e["title"]] == home), None)
            if renamed is not None:
                left.remove(renamed)
                self.structure("section.title", f"The section title {title!r} is not the original's, which prints {renamed['title']!r}.", title,
                               "write the original's title", [{"at": f"{form.at[id(section)]}.Header_Title__c", "set": renamed["title"]}],
                               asked=self.titled_by_person(section) is not None)
                continue
            whose.append(self.person_made(section))
            if home:
                self.structure("section.invented", f"The section {title!r} is not a section of the original, which asks its questions under {listed(home)}.",
                               title, asked=whose[-1])
            else:
                self.structure("section.invented", f"The section {title!r} is not a section of the original and holds none of its questions.", title, asked=whose[-1])
        for entry in left:
            whose.append(self.person_took(entry))
            now = list(dict.fromkeys(title_of(form.placed[i][0]) or "an untitled section" for i in entry["ids"] if i in form.placed))
            self.structure("section.missing", f"The original's section {entry['title']!r} is not a section of the form; its questions are under {listed(now)}.",
                           entry["title"], asked=whose[-1])
        titled = sum(1 for _, section, title in form.sections if title and not self.guardian_only(section.get("fields") or []))
        if titled != len(source.sections):
            self.structure("sections.count", f"The original has {len(source.sections)} section(s); the form has {titled}.", asked=bool(whose) and all(whose))
        order = [(source.sections.index(entry), askedfor.section_id(section)) for entry, _, _, section in matched]
        late = [(a[1], b[1]) for n, b in enumerate(order) for a in order[:n] if a[0] > b[0]]
        for _, asked in self.by_whom(late, lambda pair: askedfor.turned(form.plan, "section", pair[1], pair[0])):
            self.structure("sections.order", "The sections are not in the original's order, which is "
                           f"{listed([e['title'] for e in source.sections], 12)}.", asked=asked)
        shifted = [(entry, number, section) for entry, number, title, section in matched if number != entry["number"]]
        for shifted, asked in self.by_whom(shifted, lambda x: self.titled_by_person(x[2])):
            said = [f"{entry['words']!r} is {entry['number'] if entry['number'] is not None else 'not numbered'} there and "
                    f"{number if number is not None else 'not numbered'} here" for entry, number, _ in shifted]
            self.structure("sections.numbering", "Section numbers differ from the original: " + "; ".join(said[:SHOWN])
                           + (f"; and {len(said) - SHOWN} more" if len(said) > SHOWN else "") + ".",
                           fix="write each section's title as the original prints it, with its number or with none",
                           edits=[{"at": f"{form.at[id(section)]}.Header_Title__c", "set": entry["title"]} for entry, _, section in shifted],
                           addition="section_numbers" if all(entry["number"] is None for entry, _, _ in shifted) else "", asked=asked)

    def containment(self, gone: set, named: dict | None = None) -> None:
        """Each question sits in the section the source asks it in: one finding for each run of questions that left theirs
        (a question after an address left outside its section's box, a signer moved to a section of their own). A source
        section the form does not have at all (`gone`) is said by its own line, once. `named`: the form's own title of a section that is there under another."""
        source, form = self.source, self.form
        # An address shown by a rule is its own section right under the one the source asks it in: the package shows and
        # hides a section, never a part of one (original.COMPONENTS, address). It is still that section's question
        under, above = {}, {}
        for p, section, title in form.sections:
            fields = section.get("fields") or []
            if title:
                above[p] = title
            elif section.get("continues") and above.get(p):  # one section saves to one record: the rest is right under it (WEB)
                under[id(section)] = above[p]
                self.recognise("one_record")
            elif section.get("condition") and fields and all(f.get("control") == "Address" for f in fields) and above.get(p):
                under[id(section)] = above[p]
        moved: dict = {}
        for sid in source.ids:
            if sid not in form.placed:
                continue
            section = form.placed[sid][0]
            there, here = source.section_of.get(sid), numbered(under.get(id(section)) or title_of(section))[1]
            theirs = numbered((named or {}).get(there["title"], there["title"]))[1] if there else ""
            if same(theirs) != same(here):
                moved.setdefault((there["title"] if there else "", title_of(section)), []).append(sid)
        for (there, here), ids in moved.items():
            if all(form.placed[i][1].get("ux_only") for i in ids):
                self.recognise("second_address")  # the switch between the two addresses, in its own untitled section (WEB)
                continue
            if (not there and not source.sections) or there in gone:
                continue  # the source prints no section at all (said once, as the form's own titles), or the form lacks this one
            if all((source.every.get(i, {}).get("signature") or {}).get("who") == "guardian" for i in ids):
                continue  # a guardian's parts in the guardian's own section: the signature pattern (original.COMPONENTS)
            was = f"under {there!r}" if there else "outside any titled section"
            now = f"under {here!r}" if here else "in a part with no title"
            for some, asked in self.by_whom(ids, askedfor.moved(form.plan, "field").__contains__):
                self.structure("question.section", f"The original asks {listed([source.label(i) for i in some], 3)} {was}; the form asks "
                               f"{'it' if len(some) == 1 else 'them'} {now}.", some[0], "put the question(s) back in the original's section", asked=asked)

    def homes(self, fields: list) -> list[str]:
        """The source sections a plan section's questions come from, by title, in the source's order."""
        found = [self.source.section_of.get(str(f.get("source_id"))) for f in fields if f.get("source_id")]
        return list(dict.fromkeys(entry["title"] for entry in found if entry))

    def guardian_only(self, fields: list) -> bool:
        """True for the section a parent or guardian signs in: only their signature block, nothing else."""
        mine = [f for f in fields if bare(f.get("field")) in GUARDIAN_FIELDS
                or ((self.source.every.get(str(f.get("source_id") or "")) or {}).get("signature") or {}).get("who") == "guardian"]
        return bool(fields) and len(mine) == len(fields)

    # -- choices
    def choice_lists(self) -> None:
        source, form = self.source, self.form
        if source.unread("options"):
            self.add(NOTE, "choices.unread", "The original's choice lists could not be read, so they are not compared.")
            return
        for sid in source.ids:
            wanted = printed_choices(source.by_id[sid].get("options"))
            if len(wanted) < 2 or sid not in form.placed:
                continue
            _, field = form.placed[sid]
            control, label = field.get("control"), source.label(sid)
            if control in NO_CHOICES_OF_ITS_OWN or field.get("ux_only"):
                continue  # the second address's switch is one tick box (WEB, second_address)
            got = choices(field.get("options"))
            if not got and control in CHOICE_CONTROLS:
                self.add(NOTE, "choices.unlisted", f"{label!r}: the plan lists no choices of its own (the field's values are used); "
                         f"the original offers {len(wanted)}: {listed(wanted)}.", sid)
                continue
            if not got:
                self.add(ERROR, "choices.dropped", f"{label!r} offers {len(wanted)} choices on the original ({listed(wanted)}); the form asks it "
                         "without them.", sid)
                continue
            self.compare(sid, label, wanted, got)

    def compare(self, sid: str, label: str, wanted: list, got: list) -> None:
        if [same(o) for o in wanted] == [same(o) for o in got]:
            return
        left_w = [o for o in wanted if same(o) not in {same(g) for g in got}]
        left_g = [o for o in got if same(o) not in {same(w) for w in wanted}]
        reworded = []
        for mine in list(left_g):
            theirs = max(left_w, key=lambda w: alike(w, mine), default=None)
            if theirs is not None and alike(theirs, mine) >= CLOSE:
                reworded.append((theirs, mine))
                left_w.remove(theirs)
                left_g.remove(mine)
        if reworded:
            said = "; ".join(f"{clip(w)!r} is {'shortened to' if len(m) < len(w) else 'written'} {clip(m)!r}" for w, m in reworded[:SHOWN])
            self.add(ERROR, "choices.wording", f"{label!r}: a choice does not read as the original prints it: {said}.", sid,
                     "write each choice in the original's own words", self.as_printed(sid))
        if left_w or left_g:
            parts = ([f"missing {listed(left_w)}"] if left_w else []) + ([f"added {listed(left_g)}"] if left_g else [])
            self.add(ERROR, "choices.count", f"{label!r} has {len(wanted)} choice(s) on the original and {len(got)} on the form: {'; '.join(parts)}.", sid)
        if not (reworded or left_w or left_g):
            self.add(ERROR, "choices.order", f"{label!r}: the choices are in a different order; the original's is {listed(wanted, 12)}.", sid,
                     "list the choices in the original's order", self.as_printed(sid))

    def as_printed(self, sid: str) -> list | None:
        """The edit that writes a question's choices as the source prints them, with the original look."""
        import starter_plan

        return [{"at": f"field[{sid}].options", "set": starter_plan.plan_options(self.source.by_id[sid])}] if self.original else None

    # -- required marks
    def required_marks(self) -> None:
        source, form = self.source, self.form
        if source.unread("validation"):
            self.add(NOTE, "required.unread", "The original's required marks could not be read, so they are not compared.")
        for sid in source.ids:
            if sid not in form.placed:
                continue
            asked, (_, field) = source.by_id[sid], form.placed[sid]
            printed = any(PRINTED_REQUIRED.search(text_of(asked.get(k))) for k in ("label", "label_as_printed"))
            wanted = True if printed else asked.get("required")
            if not isinstance(wanted, bool) or source.unread("validation") and not printed:
                continue  # the source does not say
            if self.boxes(sid, field):
                continue  # one box of several: the question they became has no mark of its own to compare
            if field.get("ux_only"):
                continue  # the second address's switch (issue 476): a checkbox only shows or hides, never required to tick
            if field.get("control") == "Address":
                # The Address component takes one required mark, its row's (the design system's Address: `required` for
                # every part; the package reads the row). It is the source's when any of the address's questions is required
                run = self.address_of(sid)
                marks = [source.by_id[i].get("required") for i in run if i in source.by_id]
                wanted = any(m is True for m in marks)
                if sid != run[0] or bool(field.get("required")) == wanted:
                    continue
            now = bool(field.get("required"))
            if now == wanted:
                continue
            if field.get("control") == "SignaturePad" and now and not requiredness.says_optional(asked):
                continue  # a signature is required, the signature pattern's assumption said with the draft (requiredness.py)
            label = source.label(sid)
            who, are = repr(label), "is"
            if field.get("control") == "Address" and wanted and asked.get("required") is not True:  # said of the parts it is true of
                parts = [repr(source.label(i)) for i in run if i in source.by_id and source.by_id[i].get("required") is True]
                who, are = f"{', '.join(parts[:-1])} and {parts[-1]}" if len(parts) > 1 else parts[0], "are" if len(parts) > 1 else "is"
            words = f"{who} {are} {requiredness.word(wanted)} on the original and {requiredness.word(now)} on the form"
            if text_of(field.get("required_change")):
                self.add(NOTE, "required", f"{words}. Recorded in the plan: {clip(field.get('required_change'), 120)}", sid)
            else:
                self.add(ERROR, "required", words + (" (the original prints the mark beside the words)." if printed and asked.get("required") is not True else "."),
                         sid, f"set field[{sid}].required to {str(wanted).lower()}, or record the person's reason in required_change",
                         [{"at": f"field[{sid}].required", "set": wanted}] if self.original else None)

    def formats(self) -> None:
        """A source's format check comes across as it is (availability.py); one the plan says is the source's must be there."""
        source, form = self.source, self.form
        for sid in source.ids:
            if sid not in form.placed:
                continue
            read = source.by_id[sid].get("format") or {}
            check = form.placed[sid][1].get("format_check")
            check = check if isinstance(check, dict) else {}
            wanted, got = read.get("pattern"), check.get("pattern")
            label = source.label(sid)
            if wanted and got != wanted:
                self.add(ERROR, "format", f"{label!r} checks its answer's format on the original ({clip(read.get('source'), 60)}); the form "
                         + ("checks another." if got else "does not."), sid, f"copy the read's format into field[{sid}].format_check",
                         [{"at": f"field[{sid}].format_check", "set": {"pattern": wanted, "message": read.get("message"), "from": "source"}}])
            elif got and not wanted and check.get("from") == "source":
                self.add(ERROR, "format.invented", f"{label!r} checks its answer's format on the form, which the original does not.", sid,
                         f"remove field[{sid}].format_check, or record the person's words in its from (said: ...)")

    def address_of(self, sid: str) -> list[str]:
        """The source ids of the address this question is a part of, its row's first."""
        section, field = self.form.placed[sid]
        for kind, run in planrules.addressparts.groups(section.get("fields") or []):
            if kind == "address" and any(f is field for f in run):
                ids = [str(f["source_id"]) for f in run if f.get("source_id")]
                row = next((str(f["source_id"]) for f in run if not planrules.is_address_part(f) and f.get("source_id")), None)
                return ([row] if row else []) + [i for i in ids if i != row]
        return [sid]

    # -- two questions, one field
    def shared_fields(self) -> None:
        asked = {}
        for section, field in self.form.fields:
            lands = self.form.lands_on(section, field)
            if lands:
                asked.setdefault(lands, []).append(clip(field.get("label") or field.get("field")))
        for (_, obj, name), labels in asked.items():
            if len(labels) > 1:
                self.add(ERROR, "field.shared", f"{listed(labels)} all save to {obj}.{name}, so the last answer replaces the others.", f"{obj}.{name}",
                         "give each question its own field")

    # -- show and hide rules
    def rules(self) -> None:
        source, form = self.source, self.form
        if source.unread("conditions"):
            self.add(NOTE, "rules.unread", "The original's show and hide rules could not be read, so they are not compared.")
            return
        hidden: dict = {}  # one line for each value nobody sees, whatever number of groups it decides
        for rule in source.ir.get("conditions") or []:
            if rule.get("action") == "require":
                continue  # a required toggle hides nothing; the For you to decide board names it
            placed = grouprules.waiting(rule, self)
            if not placed:
                continue  # it governs nothing the form asks, or each question it governs is shown by it
            when = clip(rule.get("reads_as") or rule.get("expression") or "a rule the read kept only as a tree", 110)
            if grouprules.unseen(rule, source.ir):  # no draw can carry it: the form has no such value (issue 726)
                hidden.setdefault(when, (str(rule.get("element_id")), {}))[1].update(dict.fromkeys(placed))
                continue
            shown = "shows it by another rule" if all(grouprules.held(self, i) for i in placed) else "always shows it"
            self.add(ERROR, "rule.missing", f"The original shows {listed([source.label(i) for i in placed], 3)} only when {when}; the form {shown}.",
                     str(rule.get("element_id")), "write the question's show rule, or record why it is always shown")
        for when, (key, ids) in hidden.items():
            self.add(NOTE, "rule.hidden", f"The form always shows {listed([source.label(i) for i in ids], 3)}; the original decides it by a value "
                     f"people never see ({when}).", key)
        # No count beside the rules: each one was compared above and a missing one is named. A count of the form's ruled
        # questions against the original's rules read "8 where your original had 9" with every rule drawn (issue 467)
        self.rules_added({i for rule in source.ir.get("conditions") or [] if rule.get("action") != "require"
                          for i in source.governed(rule.get("element_id"))})

    def rules_added(self, ruled: set) -> None:
        """The other direction: a question the original always shows is never hidden by a rule of the form's own, on the
        question, on its section or on its address (issue 452: the guardian's rule on a whole section hid the
        applicant's own agreement and signature). A rule the source states only in words (`source_stated`, a parent or
        guardian signing "if under 18") reaches that signer's own parts and nothing beside them."""
        source, form = self.source, self.form
        hidden: dict = {}
        for sid in source.ids:
            if sid not in form.placed or sid in ruled:
                continue
            section, field = form.placed[sid]
            rule = field.get("condition") or section.get("condition") or self.page_rule(sid) or self.row_rule(sid)
            if not isinstance(rule, dict) or (rule.get("source_stated") and self.guardians_part(sid, field)):
                continue
            hidden.setdefault(id(rule), (rule, []))[1].append(sid)
        for rule, ids in hidden.values():
            when = clip(rule.get("show_when") or rule.get("label") or "a rule", 80)
            self.add(ERROR, "rule.added", f"The form shows {listed([source.label(i) for i in ids], 3)} only when {when}; the original always "
                     f"shows {'it' if len(ids) == 1 else 'them'}.", ids[0], "take the rule off these questions (put it only on what the original shows by it)")

    def guardians_part(self, sid: str, field: dict) -> bool:
        """True for a part of a parent's or guardian's signature: the guardian's own field, or a source line that signs as one."""
        signs = (self.source.every.get(sid) or {}).get("signature")
        return bare(field.get("field")) in GUARDIAN_FIELDS or (isinstance(signs, dict) and signs.get("who") == "guardian")

    def page_rule(self, sid: str):
        """The show rule of the page a question is on: a source's page branching is the page's rule (issue 463)."""
        return (self.form.page.get(id(self.form.placed[sid][0])) or {}).get("condition")

    def row_rule(self, sid: str):
        """The show rule of the address a question is a part of: the Address component shows and hides as one, by its row."""
        row = self.address_of(sid)[:1]
        return self.form.placed[row[0]][1].get("condition") if row and row[0] in self.form.placed else None

    # -- what the source lets people do
    def features(self) -> None:
        source, form = self.source, self.form
        if (source.ir.get("form") or {}).get("office_use"):
            self.recognise("office")  # the office-use strip has no question: said as left out, never silent (issue 474)
        template = form.plan.get("template") or {}
        if source.saves and not template.get("Allow_Save_Progress__c"):
            self.add(ERROR, "feature.save", "The original lets people save their answers and come back later; Save Progress is off on the form.",
                     fix='set template.Allow_Save_Progress__c to true and append "Allow_Save_Progress__c" to keep')
        for node in source.nodes.values():
            if not node.get("repeat"):
                continue
            only = node.get("repeats_field")
            placed = [i for i in ([str(only)] if only else source.governed(node.get("id"))) if i in form.placed]
            if not placed or any(form.repeats(*form.placed[i]) for i in placed):
                continue
            if only:  # one repeated question stays a question (starter_plan.place_of): said, not an error
                self.add(NOTE, "feature.repeat", f"The original lets people give more than one {source.label(placed[0])!r}; the form asks it once.", placed[0])
            else:
                name = clip(node.get("label") or node.get("repeat_label") or source.label(placed[0]))
                self.add(ERROR, "feature.repeat", f"The original lets people add another {name!r} ({listed([source.label(i) for i in placed], 3)}); "
                         "the form asks it once.", str(node.get("id")), "make its section a Repeater or a Table")
        for sid in source.ids:
            if source.kind(sid) != "file" or sid not in form.placed:
                continue  # an upload left out is a question left out, said above
            control = form.placed[sid][1].get("control")
            if control not in UPLOAD_CONTROLS:
                self.add(ERROR, "feature.upload", f"{source.label(sid)!r} takes a file on the original; the form asks it as {control or 'a question with no control'}.",
                         sid, "make it a file upload")


def alike(theirs: str, mine: str) -> float:
    """How surely one choice is the other reworded: 1 when one is the other cut short at a word's end."""
    a, b = sorted((same(theirs), same(mine)), key=len)
    if a and b.startswith(a) and not b[len(a):len(a) + 1].isalnum():
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


# ---------------------------------------------------------------- what callers use
def compare(plan: dict, ir: dict) -> tuple[list[Finding], dict]:
    """(the findings, errors first in the order found; {known change: how many times it was recognised})."""
    check = Check(plan, ir)
    findings = check.run()
    return sorted(findings, key=lambda f: f.severity != ERROR), check.known


def recognised(known: dict, ir: dict | None = None) -> list[str]:
    """Each known change recognised, as the reply says it: one line each, so the office-use line keeps its parts (issue
    481: run together with counts, the reply said the box without them)."""
    return [original.said(code, ir) for code, _ in KNOWN if known.get(code)]


KNOWN_HEAD = "Known changes recognised, each said with the assumptions as it is, one line each:"


def round_of(plan: dict, ir: dict | None, base, pictures: bool = False) -> dict | None:
    """One round of the correcting loop for a form drawn to its end: the check's result, kept beside the plan with the
    loop's state (correcting.py). None for a brief, or a source this check cannot read."""
    from . import correcting

    if not planrules.has_source_form(plan) or not ir:
        return None
    try:
        findings, known = compare(plan, ir)
    except Exception:
        return None
    return correcting.step(base, plan, findings, known, pictures=pictures)


def said(plan: dict, ir: dict | None, indent: str = "") -> list[str]:
    """The lines a run prints for the reply: the differences, what to do with them, and the known changes recognised.
    Nothing for a brief (no source to compare); one line when the source's read is not here."""
    if not planrules.has_source_form(plan):
        return []
    if not ir:
        return [f"{indent}differences from your original: not compared, because the source's read (ir.json) is not in this folder. "
                "Say nothing about how the form matches the original that this run did not print."]
    try:
        findings, known = compare(plan, ir)
    except Exception as exc:  # a read this check cannot follow never stops a draw: it says so, and claims nothing
        return [f"{indent}differences from your original: not compared, because the check could not follow the source's read "
                f"({type(exc).__name__}: {exc}). Say that the form was not compared with the original, never that it matches."]
    errors = sum(1 for f in findings if f.severity == ERROR)
    kept = [f"{indent}  {KNOWN_HEAD}"] + [f"{indent}    {line}" for line in recognised(known, ir)] if known else []
    if not findings:
        return [f"{indent}differences from your original: none found against the source's read."] + kept
    look = "the original look keeps the source's pages and sections" if planrules.fidelity(plan) != "optimised" else \
        "the optimised look regroups on purpose, so pages and sections are notes"
    lines = [f"{indent}differences from your original, against the source's read ({errors} to fix or state, {len(findings) - errors} to note; {look}):"]
    lines += [f"{indent}  {finding.line()}" for finding in findings]
    lines.append(f"{indent}  The reply has a short \"Differences from your original\" list, in plain words with no code"
                 + (": every DIFFERENCE line is either fixed first (--edits, then this draw again) or said there, never left out; a difference the "
                    "person asked for is recorded in changes_from_source with \"difference\": \"<the line's code>\"" if errors else "")
                 + ". A NOTE is said there when the person would see it on the form.")
    return lines + kept
