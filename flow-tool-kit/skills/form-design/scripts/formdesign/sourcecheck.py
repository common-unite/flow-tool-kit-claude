"""The source check: plan.json compared with the source the person gave, as form-migrate read it (ir.json).

Every other check compares the plan, the canvas and the built form with each other, so a source that was misread, or a
plan that drifted from it, passed them all (issue 423). This one reads the two sides and says where they
differ, one finding per line:

    DIFFERENCE  the reply states it under "Differences from your original", or the plan is fixed first; never silent
    NOTE        a difference the plan already records with its reason, or one a look allows: said when the person would see it

What is compared: the questions (missing, left out, invented), the pages and sections (count, order, numbers, titles),
each choice list (count, wording, order), the required marks in both directions, two questions saving to one field, the
show and hide rules, and the features a source has (save and resume, repeating blocks, uploads).

The look decides how structure counts. "original" keeps the source's pages and sections, so a difference there is a
DIFFERENCE; "optimised" regroups on purpose, so the same finding is a NOTE. Content (a question missing or invented, a
choice list, a required mark, a shared field, a rule, a feature) is a DIFFERENCE with either look.

KNOWN is the one list of the changes every web form makes and every reply lists anyway (the Address component, a date
asked as Month, Day and Year, the signature pad, separate boxes as one question, a guardian's own section). They are
recognised and counted, never flagged.

A difference the person wants is recorded where the plan already records such things: `required_change` on the
question, `keep_pages` on the plan, a `dropped` entry with its reason, an approved addition or suggestion, or an entry
of `changes_from_source` that carries the finding's code in `difference` ("sections.numbering", or with its question,
"choices.wording:tfa_12"). A recorded difference is a NOTE that says so.

The check reads only. It trusts ir.json as the source's read: what form-migrate itself misread is not seen here, and a
part its coverage marks unread is said to be uncompared, never taken as the same. Python 3 standard library only.
"""
from __future__ import annotations

import difflib
import html
import re
from dataclasses import dataclass

from . import planrules, requiredness, suggestions

# "DIFFERENCE", never "ERROR": a draw's ERROR lines stop it, and these never do
ERROR, NOTE = "DIFFERENCE", "NOTE"

# The changes every web form makes, in one place: (code, how the reply already words it). Recognised, never flagged.
KNOWN = (
    ("address", "address lines asked with the Address component"),
    ("date", "Month, Day and Year asked as one date"),
    ("signature", "a signature line asked with the signature pad, its printed name and its date"),
    ("boxes", "separate check boxes of one question asked as one question"),
    ("guardian", "a parent or guardian signing in a section of their own"),
)
KNOWN_WORDS = dict(KNOWN)

NOT_ASKED = ("hidden", "submit", "button", "reset", "image", "password")  # as starter_plan.NOT_ASKED: never a question
REPEATING = planrules.REPEATING
CHOICE_CONTROLS = ("Picklist", "MultiPicklist")
UPLOAD_CONTROLS = ("FileUpload", "ImageUpload")
NO_CHOICES_OF_ITS_OWN = ("Address", "DateInput")  # a state list inside an address, a month list inside a date
# The headings a person reads. Title__c is the section record's own name, written on every section and shown nowhere.
TITLE_KEYS = ("Header_Title__c", "inner_title", "Divider_Title__c")
SIGNATURE_FIELDS = set(planrules.SIGNATURE_FIELDS.values()) | set(planrules.GUARDIAN_FIELDS.values())
GUARDIAN_FIELDS = set(planrules.GUARDIAN_FIELDS.values())
UNREAD = ("not_captured", "unknown")
# A section's printed number: "2 Address", "2. Address", "Section 2: Address"
DASHES = chr(0x2013) + chr(0x2014) + "-"  # written by number, as sectiontitles.py does
NUMBERED = re.compile(r"^\s*(?:(?:section|part|step)\s+)?(\d{1,3})\s*[.):" + DASHES + r"]?\s+(?=\S)(.*)$", re.I | re.S)
GENERIC_PAGE = re.compile(r"^(?:page|step)?\s*\d*$", re.I)
# A required mark the source prints beside the words, which a fillable box's own flag can miss
PRINTED_REQUIRED = re.compile(r"(?:^\s*\*|\*\s*:?\s*$|\(\s*required\s*\)|\brequired\s*$)", re.I)
ADDRESS_WORDS = re.compile(r"\b(address|street|apt|apartment|suite|unit|city|town|state|province|zip|postal|postcode|country)\b", re.I)
SHOWN = 5  # names listed in one finding before "and N more"
CLOSE = 0.6  # how alike two choices are before one is taken as the other reworded


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str   # what kind of difference: "choices.wording"
    text: str   # the difference in plain words, for the reply
    about: str = ""  # the source id or name it is about, when one question or field
    fix: str = ""    # how the plan is fixed, when one edit does it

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
        self.page_titles = [t for t in (text_of(n.get("label")) for n in self.nodes.values() if n.get("tag") == "page")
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


class Plan:
    """The plan's sections and questions, each with where it sits."""

    def __init__(self, plan: dict):
        self.plan = plan
        self.sections = []  # (page index, section, title)
        self.fields = []    # (section, field)
        self.placed = {}    # source id: (section, field or repeater column)
        for p, page in enumerate(planrules.pages(plan)):
            for section in page.get("sections") or []:
                self.sections.append((p, section, title_of(section)))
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
        self.findings: list[Finding] = []
        self.known: dict[str, int] = {}

    # -- reporting
    def add(self, severity: str, code: str, text: str, about: str = "", fix: str = "") -> None:
        finding = Finding(severity, code, text, str(about or ""), fix)
        said = self.form.stated.get(finding.key) or self.form.stated.get(code)
        if severity == ERROR and said:
            finding = Finding(NOTE, code, f"{text} Recorded in the plan: {clip(said.get('change') or said.get('why'), 120)}", finding.about)
        self.findings.append(finding)

    def structure(self, code: str, text: str, about: str = "", fix: str = "") -> None:
        """A difference in pages or sections: the original look keeps them, the optimised look regroups on purpose."""
        self.add(ERROR if self.original else NOTE, code, text, about, fix)

    def recognise(self, code: str, count: int = 1) -> None:
        self.known[code] = self.known.get(code, 0) + count

    def run(self) -> list[Finding]:
        for part in (self.questions, self.pages, self.sections, self.choice_lists, self.required_marks, self.shared_fields,
                     self.rules, self.features):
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
            if control == "Address":
                addresses += 0 if planrules.is_address_part(field) else 1
                continue  # the Address component and its parts
            if sid and (sid in source.every or any(sid.startswith(known + "_") for known in source.every)):
                if control == "SignaturePad":
                    self.recognise("signature")
                continue
            name = bare(field.get("field"))
            if not sid and name in SIGNATURE_FIELDS and self.signs(section):
                continue  # the printed name or date of a signature the source has
            if sid in form.approved or id(field) in asking.get("approved", ()):
                self.add(NOTE, "question.added", f"Added on the person's word: {label!r}.", sid or name)
            elif id(field) in asking.get("proposed", ()):
                continue  # a suggestion nobody answered is drawn as one, outside the form, and asked with the draft
            else:
                self.add(ERROR, "question.invented", f"The form asks {label!r}, which the original does not.", sid or name,
                         "take it out; or, once the person agrees, record it in changes_from_source with approved true")
        if addresses:
            self.recognise("address", addresses)

    def folded(self, sid: str) -> str | None:
        """The known change a left-out source question went into, or None when it is simply left out."""
        source, form = self.source, self.form
        if source.dates.get(sid) in form.placed:
            return "date"
        field = source.every.get(sid) or {}
        if isinstance(field.get("signature"), dict) and (form.has("SignaturePad")):
            return "signature"
        label = same(field.get("label_as_printed") or field.get("label"))
        if source.kind(sid) == "checkbox":
            for _, other in form.fields:
                if other.get("control") in CHOICE_CONTROLS and source.kind(str(other.get("source_id") or "")) == "checkbox" \
                        and any(same(option) and same(option) in label for option in choices(other.get("options"))):
                    return "boxes"
        if form.has("Address") and ADDRESS_WORDS.search(label):
            return "address"
        return None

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

    # -- pages and sections
    def pages(self) -> None:
        source, plan = self.source, self.form.plan
        pages = planrules.pages(plan)
        for p, page in enumerate(pages):
            if planrules.looks_like_id(page.get("Page_Label__c")):
                self.add(ERROR, "page.title.id", f"Page {p + 1} is named with the source's id, {text_of(page.get('Page_Label__c'))!r}, not words.", str(p + 1))
        if source.pages and len(pages) != source.pages:
            words = f"The original has {source.pages} page(s); the form has {len(pages)}."
            if text_of(plan.get("keep_pages")):
                self.add(NOTE, "pages.count", f"{words} Recorded in the plan: {clip(plan.get('keep_pages'), 120)}")
            else:
                self.structure("pages.count", words, fix="keep the original's pages, or record the person's reason in keep_pages")
        named = [text_of(page.get("Page_Label__c")) for page in pages if text_of(page.get("Page_Label__c"))
                 and not planrules.looks_like_id(page.get("Page_Label__c"))]
        own = [n for n in named if same(n) not in {same(t) for t in source.page_titles}]
        if own and source.page_titles:
            self.structure("page.title", f"Page name(s) {listed(own)} are not the original's, which names its pages {listed(source.page_titles)}.")
        elif own:
            self.add(NOTE, "page.titles.own", f"The original names no pages, so the page name(s) are the form's own: {listed(own)}.")

    def sections(self) -> None:
        source, form = self.source, self.form
        by_words = {}
        for entry in source.sections:
            by_words.setdefault(same(entry["words"]), entry)
        matched, unmatched, own, counted = [], [], [], 0
        for p, section, title in form.sections:
            fields = section.get("fields") or []
            if planrules.looks_like_id(title):
                self.add(ERROR, "section.title.id", f"A section on page {p + 1} is titled with the source's id, {title!r}, not words.", title)
            number, words = numbered(title)
            entry = by_words.get(same(words)) if title else None
            if entry is not None:
                counted += 1
                matched.append((entry, number, title))
                continue
            if fields and all(f.get("control") == "Address" for f in fields):
                if self.original and source.sections:
                    home = self.homes(fields)
                    self.add(NOTE, "section.own.address", f"The address is in a section of its own{f', {title!r}' if title else ''}"
                             + (f"; the original asks it under {listed(home)}." if home else "."), title)
                continue
            if self.guardian_only(fields):
                self.recognise("guardian")
                continue
            if not title and len(self.homes(fields)) == 1:
                continue  # the rest of a source section, after an address asked in its place: no section of its own
            counted += 1
            if title and not planrules.looks_like_id(title):
                (unmatched if source.sections else own).append((section, title))
        if own:
            self.add(NOTE, "section.titles.own", f"The original prints no section titles, so the section title(s) are the form's own: {listed([t for _, t in own])}.")
        if not source.sections:
            return
        seen = {id(entry) for entry, _, _ in matched}
        left = [entry for entry in source.sections if id(entry) not in seen and any(i in form.placed for i in entry["ids"])]
        for section, title in unmatched:
            home = self.homes(section.get("fields") or [])
            renamed = next((e for e in left if [e["title"]] == home), None)
            if renamed is not None:
                left.remove(renamed)
                self.structure("section.title", f"The section title {title!r} is not the original's, which prints {renamed['title']!r}.", title)
            elif home:
                self.structure("section.invented", f"The section {title!r} is not a section of the original, which asks its questions under {listed(home)}.", title)
            else:
                self.structure("section.invented", f"The section {title!r} is not a section of the original and holds none of its questions.", title)
        for entry in left:
            now = list(dict.fromkeys(title_of(form.placed[i][0]) or "an untitled section" for i in entry["ids"] if i in form.placed))
            self.structure("section.missing", f"The original's section {entry['title']!r} is not a section of the form; its questions are under {listed(now)}.",
                           entry["title"])
        if counted != len(source.sections):
            self.structure("sections.count", f"The original has {len(source.sections)} section(s); the form has {counted}"
                           + (" (not counting an address or a guardian in a section of their own)." if counted != len(form.sections) else "."))
        order = [source.sections.index(entry) for entry, _, _ in matched]
        if order != sorted(order):
            self.structure("sections.order", "The sections are not in the original's order, which is "
                           f"{listed([e['title'] for e in source.sections], 12)}.")
        shifted = [f"{entry['words']!r} is {entry['number']} there and {number if number is not None else 'not numbered'} here"
                   for entry, number, _ in matched if entry["number"] is not None and number != entry["number"]]
        if shifted:
            self.structure("sections.numbering", "Section numbers differ from the original: " + "; ".join(shifted[:SHOWN])
                           + (f"; and {len(shifted) - SHOWN} more" if len(shifted) > SHOWN else "") + ".",
                           fix="write each section's title with the original's own number")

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
            wanted = choices(source.by_id[sid].get("options"))
            if len(wanted) < 2 or sid not in form.placed:
                continue
            _, field = form.placed[sid]
            control, label = field.get("control"), source.label(sid)
            if control in NO_CHOICES_OF_ITS_OWN:
                continue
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
                     "write each choice in the original's own words")
        if left_w or left_g:
            parts = ([f"missing {listed(left_w)}"] if left_w else []) + ([f"added {listed(left_g)}"] if left_g else [])
            self.add(ERROR, "choices.count", f"{label!r} has {len(wanted)} choice(s) on the original and {len(got)} on the form: {'; '.join(parts)}.", sid)
        if not (reworded or left_w or left_g):
            self.add(ERROR, "choices.order", f"{label!r}: the choices are in a different order; the original's is {listed(wanted, 12)}.", sid)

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
            if source.kind(sid) == "checkbox" and field.get("control") in CHOICE_CONTROLS:
                continue  # one box of several: the question they became has no mark of its own to compare
            now = bool(field.get("required"))
            if now == wanted:
                continue
            label = source.label(sid)
            words = f"{label!r} is {requiredness.word(wanted)} on the original and {requiredness.word(now)} on the form"
            if text_of(field.get("required_change")):
                self.add(NOTE, "required", f"{words}. Recorded in the plan: {clip(field.get('required_change'), 120)}", sid)
            elif field.get("control") == "SignaturePad" and now and not requiredness.says_optional(asked):
                continue  # a signature is required: the assumption every draft lists
            else:
                self.add(ERROR, "required", words + (" (the original prints the mark beside the words)." if printed and asked.get("required") is not True else "."),
                         sid, f"set field[{sid}].required to {str(wanted).lower()}, or record the person's reason in required_change")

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
        compared = 0
        for rule in source.ir.get("conditions") or []:
            placed = [i for i in source.governed(rule.get("element_id")) if i in form.placed]
            if not placed:
                continue  # it governs nothing the form asks
            compared += 1
            if any(form.placed[i][1].get("condition") or form.placed[i][0].get("condition") for i in placed):
                continue
            when = clip(rule.get("reads_as") or rule.get("expression") or "a rule the read kept only as a tree", 110)
            self.add(ERROR, "rule.missing", f"The original shows {listed([source.label(i) for i in placed], 3)} only when {when}; the form always shows it.",
                     str(rule.get("element_id")), "write the question's show rule, or record why it is always shown")
        mine = sum(1 for _, f in form.fields if f.get("condition")) + sum(1 for _, s, _ in form.sections if s.get("condition"))
        if mine < compared:
            self.add(NOTE, "rules.count", f"The original has {compared} show and hide rule(s) on these questions; the form has {mine}.")

    # -- what the source lets people do
    def features(self) -> None:
        source, form = self.source, self.form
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


def recognised(known: dict) -> str:
    return "; ".join(f"{KNOWN_WORDS[code]} ({known[code]})" for code, _ in KNOWN if known.get(code))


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
    kept = f" Known changes recognised, said with the assumptions as always: {recognised(known)}." if known else ""
    if not findings:
        return [f"{indent}differences from your original: none found against the source's read.{kept}"]
    look = "the original look keeps the source's pages and sections" if planrules.fidelity(plan) != "optimised" else \
        "the optimised look regroups on purpose, so pages and sections are notes"
    lines = [f"{indent}differences from your original, against the source's read ({errors} to fix or state, {len(findings) - errors} to note; {look}):"]
    lines += [f"{indent}  {finding.line()}" for finding in findings]
    lines.append(f"{indent}  The reply has a short \"Differences from your original\" list, in plain words with no code"
                 + (": every DIFFERENCE line is either fixed first (--edits, then this draw again) or said there, never left out; a difference the "
                    "person asked for is recorded in changes_from_source with \"difference\": \"<the line's code>\"" if errors else "")
                 + ". A NOTE is said there when the person would see it on the form." + kept)
    return lines
