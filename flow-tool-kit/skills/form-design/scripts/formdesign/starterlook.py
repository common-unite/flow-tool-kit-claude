"""The starter plan's finished look: a first canvas that already reads like a designed form.

starter_plan.py calls `finish` on the pages it built from the source, before the draw:

- **Page names** are the source's own page labels; a source with none (or one that is only the form's title or a number)
  gets a name from its sections ("Application", "Experience and Agreement"), never the form's title and never "continued".
- **Sections** are numbered once across the form ("1 About You"; a title that already carries a number keeps it) and get a
  `utility:` icon by what they ask (form-type-rules: icons are always utility icons, never the same on neighboring sections).
- **Choices:** a short set (planrules.short_set: six or fewer options of a few words) sits side by side (`columns` `auto`); a single box whose
  words agree, confirm or name a consent, policy, waiver or terms ("I agree", "Background Check Consent", "Read Child Safety
  Policy") is the consent checkbox (`attestation`, the words as its statement), never the toggle.
- **An address** asked in two or more questions inside a bigger block gets its own framed section right after the block.
- **The banner** carries the source's own heading words (`source.header`: organization, tagline, label, and a stated time
  such as "About 10 minutes"), on the original look too, since they are the source's words.

Icon names are SLDS 2.30.7 utility icons the Forms kit ships (design-system/components/lib/slds-icons-2.30.7.js).
Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import re
import sys

from . import planrules

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import patterns  # noqa: E402  the design system's common sections (design-system/patterns/)

# The common section a sure match names, as this page's kind; a pattern with no kind here falls back to the words below
PATTERN_KINDS = {"signature": "agreement", "consents": "agreement", "emergency_contact": "emergency",
                 "references": "references", "address": "address", "availability": "availability",
                 "organization": "organization", "contact": "person", "optional_identity": "person"}

# (kind, words in the title or the questions, icons: the first, then one for a neighbor that has it). First match wins,
# so an emergency contact or a reference is not taken for the respondent's own details.
SECTION_KINDS = (
    ("agreement", r"\b(agree|agreement|consent|certify|waiver|release|signature|sign|policy|terms|acknowledg\w*)\b",
     ("utility:signature", "utility:task")),
    ("emergency", r"\bemergency\b", ("utility:call", "utility:contact_request")),
    ("references", r"\breferences?\b", ("utility:people", "utility:groups")),
    ("address", r"\b(address|street|city|zip|postal|county)\b", ("utility:location", "utility:home")),
    ("availability", r"\b(availab\w*|days?|times?|schedule|shifts?|when|weekdays?|weekends?|hours)\b", ("utility:event", "utility:clock")),
    ("help", r"\b(help|interests?|roles?|skills?|volunteer\w*|support|ways)\b", ("utility:like", "utility:heart")),
    ("experience", r"\b(experience|education|school|training|background|qualifications?|employment|work history)\b",
     ("utility:education", "utility:knowledge_base")),
    ("organization", r"\b(organi[sz]ation|company|business|agency|employer)\b", ("utility:company", "utility:groups")),
    ("person", r"\b(about you|your details|name|e-?mail|phone|birth|contact|applicant|personal)\b", ("utility:user", "utility:contact_request")),
)
OTHER_ICONS = ("utility:description", "utility:note")
FALLBACK_TITLES = ("your details", "more details")  # the starter's own, when the source names no section
KIND_WORDS = {"registration": "Registration", "application": "Application", "survey": "Survey", "intake": "Intake",
              "consent": "Consent", "request": "Request", "donation": "Donation", "feedback": "Feedback"}
NUMBERED = re.compile(r"^\s*(\d+[.):]?\s|(section|part|step)\s+\d+\b)", re.I)
CONSENT = re.compile(r"^\s*(i|we)\s+(agree|have read|understand|consent|certify|confirm|acknowledge|accept)\b|"
                     r"\b(consent\w*|agree\w*|waiver|polic(y|ies)|acknowledg\w*|attest\w*|terms)\b", re.I)
ADDRESS_PART = re.compile(r"\b(street|address( line)?|city|town|state|province|zip|postal|post code|country)\b", re.I)
TIME = re.compile(r"\b(about|around|approximately|roughly)?\s*(\d+|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|"
                  r"thirty)(\s*(-|to)\s*\d+)?\s+minutes?\b", re.I)


def _norm(text) -> str:
    return " ".join(str(text or "").lower().split())


def _words(section: dict) -> str:
    return " ".join([str(section.get("Header_Title__c") or "")] + [str(f.get("label") or "") for f in section.get("fields") or []])


def kind_of(section: dict) -> tuple[str, tuple]:
    """A section's kind: the common section it surely is (patterns.best_section), else by its title, else by its
    questions (the kind most of them name)."""
    kind = PATTERN_KINDS.get(patterns.best_section(section) or "")
    if kind:
        return kind, next(icons for k, _, icons in SECTION_KINDS if k == kind)
    title = str(section.get("Header_Title__c") or "")
    if _norm(title) not in FALLBACK_TITLES:
        for kind, words, icons in SECTION_KINDS:
            if re.search(words, title, re.I):
                return kind, icons
    counts = {}
    for f in section.get("fields") or []:
        for n, (kind, words, icons) in enumerate(SECTION_KINDS):
            if re.search(words, str(f.get("label") or ""), re.I):
                counts[n] = counts.get(n, 0) + 1
                break
    if counts:
        best = max(counts, key=lambda n: (counts[n], -n))
        return SECTION_KINDS[best][0], SECTION_KINDS[best][2]
    return "other", OTHER_ICONS


def kind_word(kind: str, form_name: str) -> str:
    """The form's kind as a page name ("Application"), from --kind or the form's own name."""
    if kind in KIND_WORDS:
        return KIND_WORDS[kind]
    return next((word for key, word in KIND_WORDS.items() if re.search(rf"\b{key}\b", form_name or "", re.I)), "")


def _plain_title(title) -> str:
    return re.sub(r"^\s*\d+[.):]?\s+", "", str(title or "")).strip()


def page_name(page: dict, index: int, source_label, form_name: str, word: str) -> str:
    """The source's page label when it is a real one; otherwise a name from the page's sections. Never the form's title."""
    label = str(source_label or "").strip()
    if label and _norm(label) != _norm(form_name) and not re.fullmatch(r"(p(age)?[\s_-]*)?\d+", label, re.I):
        return label[:80]
    names = list(dict.fromkeys(t for t in (_plain_title(s.get("Header_Title__c")) for s in page["sections"])
                               if t and _norm(t) not in FALLBACK_TITLES and _norm(t) != _norm(form_name)))
    if index == 0 and word and len(names) != 1:
        return word
    if len(names) == 1:
        return names[0][:80]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"[:80]
    if names:
        return f"{names[0]} and {names[-1]}"[:80]
    return word or ("Your details" if index == 0 else "More details")


# A section the source does not name: a page's only section titled as the page ("Page 2", a fillable PDF's), a number, or
# the starter's own fallback. Its questions are grouped by what they ask, so the first draw has real sections.
GENERIC = re.compile(r"(p(age)?[\s_-]*)?\d+", re.I)
# What a question asks, for grouping, first match wins: someone else's details before the respondent's, experience before
# the ways to help ("volunteer experience" is experience)
FIELD_KINDS = ("emergency", "references", "organization", "person", "availability", "experience", "help", "agreement")
TITLES = {"person": "About You", "address": "Address", "availability": "Availability", "experience": "Experience",
          "help": "How You Can Help", "emergency": "Emergency Contact", "references": "References", "organization": "Organization",
          "agreement": "Agreement", "signature": "Signature", "guardian": "Parent or Guardian Signature", "more": "More About You",
          "closing": "Anything Else"}
# Kinds that are one group when they sit side by side and one of them is short: a shift, the ways to help and a reminder
# are one part of the form, never three
FAMILIES = ({"availability", "help"},)
SHORT = 2
OTHER_PEOPLE = ("emergency", "references", "guardian")
PEOPLE_PATTERNS = {"emergency": "emergency_contact", "references": "references"}  # the common section each kind is
SIGNS = re.compile(r"\b(signature|signed|sign here|e-?signature)\b", re.I)


def generic(title, page_label) -> bool:
    title = _norm(title)
    return not title or bool(GENERIC.fullmatch(title)) or title in FALLBACK_TITLES or title == _norm(page_label)


def field_kind(field: dict, signer: dict | None) -> str | None:
    """What one question asks, as a section's kind; None when its words say nothing (it joins the question before it)."""
    label = str(field.get("label") or "")
    if signer:
        return "guardian" if signer.get("who") == "guardian" else "signature"
    if field.get("control") == "Checkbox" and (CONSENT.search(label) or re.search(SECTION_KINDS[0][1], label, re.I)):
        return "agreement"
    if SIGNS.search(label):
        return "signature"
    if field.get("control") in ("TextInput", "Picklist") and ADDRESS_PART.search(label) and not re.search(r"e-?mail|web", label, re.I):
        return "address"
    kinds = {kind: words for kind, words, _ in SECTION_KINDS}
    return next((kind for kind in FIELD_KINDS if re.search(kinds[kind], label, re.I)), None)


def regroup(page: dict, page_label, signers: dict) -> None:
    """A section the source does not name is split by what its questions ask: About You, Address, Availability, Experience,
    Agreement, the respondent's signature and a parent or guardian's, in the source's order (#408): an address, an
    agreement or a signature stays where it was asked. Neighbouring kinds of one family join when one is short (a shift,
    the ways to help and a reminder are one part); an open question after an agreement or a signature is its own closing
    part, never inside it; and no two sections on the page share a title. `signers` is form-migrate's signature mark by
    source id ({"part", "who"}). A section the source names is kept as it is."""
    out, made = [], []
    for section in page["sections"]:
        if (not generic(section.get("Header_Title__c"), page_label) or len(section["fields"]) < 2
                or section.get("inner_type") == "likertSection"  # a Likert matrix is one component, never split (issue 562)
                or any(f.get("control") == "Address" for f in section["fields"])):  # an address is one component, never split
            out.append(section)
            continue
        runs: list = []
        for field in section["fields"]:
            kind = field_kind(field, signers.get(field.get("source_id")))
            if kind is None and runs and runs[-1][0] in ("agreement", "signature", "guardian") and _open(field):
                kind = "closing"  # "Anything else we should know?" after an agreement or a signature: never inside it
            elif kind is None and runs and _their_part(field, runs[-1][0]):
                kind = runs[-1][0]  # "Relationship" after an emergency contact's name is theirs (a part of the common section)
            elif kind is None:  # words that say nothing join the question before, never someone else's details
                kind = runs[-1][0] if runs and runs[-1][0] not in OTHER_PEOPLE else ("more" if runs else "person")
            if runs and runs[-1][0] == kind:
                runs[-1][1].append(field)
            else:
                runs.append((kind, [field]))
        runs = _families(runs)
        rest = {k: v for k, v in section.items() if k not in ("fields", "Header_Title__c", "_key")}
        pieces = [{**rest, "_key": section.get("_key"), "Header_Title__c": TITLES[kind], "fields": fields} for kind, fields in runs]
        out += pieces
        made += pieces
    page["sections"] = out
    distinct(out, made)


def _their_part(field: dict, kind: str) -> bool:
    """True when a question whose words name no kind ("Relationship", "How do they know you?") is one of the parts of the
    other person's common section asked just before it (issue 456: the emergency contact on Contact 2, references)."""
    pattern = PEOPLE_PATTERNS.get(kind)
    return bool(pattern and patterns.part_of(field.get("label")) != "name" and patterns.assign_parts(pattern, [field.get("label")])[0])


def _open(field: dict) -> bool:
    """An open question: long text, or words that ask ("Anything else?"); never a date or a signature's own part."""
    return field.get("control") in ("TextArea", "RichText") or str(field.get("label") or "").strip().endswith("?")


def _families(runs: list) -> list:
    """Neighbouring runs of one family join when one of them is short; the group takes the kind most of it asks."""
    out: list = []
    for kind, fields in runs:
        if out:
            last_kind, last = out[-1]
            same = last_kind == kind or any({last_kind, kind} <= family for family in FAMILIES)
            if same and (last_kind == kind or min(len(last), len(fields)) <= SHORT):
                tally = {}  # the group's kind: its most asked, the first on a tie
                for f_kind, f_fields in ((last_kind, last), (kind, fields)):
                    tally[f_kind] = tally.get(f_kind, 0) + len(f_fields)
                best = max(tally, key=lambda k: (tally[k], k == last_kind))
                out[-1] = (best, last + fields)
                continue
        out.append((kind, fields))
    return out


def distinct(sections: list, made: list) -> None:
    """No two sections on a page share a title: a later one the starter named says it is more ("More About You",
    "Availability, part 2"). A title the source gave is never changed."""
    seen: dict = {}
    for section in sections:
        title = str(section.get("Header_Title__c") or "")
        if not title:
            continue
        n = seen[_norm(title)] = seen.get(_norm(title), 0) + 1
        if n > 1 and any(section is m for m in made):
            new = "More About You" if title == TITLES["person"] and "more about you" not in seen else f"{title}, part {n}"
            section["Header_Title__c"] = new
            seen[_norm(new)] = seen.get(_norm(new), 0) + 1


def split_address(page: dict) -> None:
    """Two or more address questions inside a bigger block move into their own framed section right after it."""
    out = []
    for section in page["sections"]:
        fields = section["fields"]
        parts = [f for f in fields if f.get("control") in ("TextInput", "Picklist") and ADDRESS_PART.search(str(f.get("label") or ''))
                 and not re.search(r"e-?mail|web", str(f.get("label") or ""), re.I)]
        if len(parts) >= 2 and len(parts) < len(fields) and kind_of(section)[0] != "address":
            section["fields"] = [f for f in fields if f not in parts]
            out += [section, {**{k: v for k, v in section.items() if k not in ("fields", "Header_Title__c", "Header_Subtitle__c")},
                              "Header_Title__c": "Address", "fields": parts}]
        else:
            out.append(section)
    page["sections"] = out


def choices(field: dict) -> None:
    """Short choice sets side by side; an agreement's single box as the consent checkbox."""
    options = field.get("options") or []
    if (field.get("control"), field.get("variant")) in (("Picklist", "radio"), ("MultiPicklist", "multiselectcheckbox")) \
            and 1 < len(options) <= planrules.SHORT_SET \
            and all(len(str(o.get("label", o.get("value")) if isinstance(o, dict) else o)) <= planrules.SHORT_LABEL for o in options):
        field["columns"] = "auto"
    if field.get("control") == "Checkbox" and CONSENT.search(str(field.get("label") or "")):
        field["variant"] = "attestation"
        field.setdefault("attestation_text", field["label"])  # a statement the source prints beside the box is kept


def header_words(ir: dict, form_name: str) -> tuple[dict, dict]:
    """(source.header, template.banner) from the heading the source prints at the top (ir.json source.header or
    form.header): the organization, tagline and label, and the time it states, word for word."""
    given = (ir.get("source") or {}).get("header") or (ir.get("form") or {}).get("header") or {}
    if not isinstance(given, dict):
        return {}, {}
    head = {k: given[k] for k in ("organization", "tagline", "label", "logo") if given.get(k)}
    said = " ".join(str(given.get(k) or "") for k in ("time", "tagline", "label", "organization"))
    found = TIME.search(said)
    time = str(given.get("time") or (found.group(0).strip() if found else "")).strip()
    tags = [str(head[k]) for k in ("organization",) if head.get(k)]
    if head.get("label") and _norm(head["label"]) != _norm(form_name) and not head.get("tagline"):
        subtitle = str(head["label"])
    else:
        subtitle = str(head.get("tagline") or "")
        if head.get("label") and _norm(head["label"]) != _norm(form_name):
            tags.append(str(head["label"]))
    if time:
        tags.append(time[:1].upper() + time[1:])
    banner = {k: v for k, v in (("subtitle", subtitle), ("tags", "; ".join(tags))) if v}
    return head, banner


def source_page_name(index: int, source_label, form_name: str) -> str:
    """A page's name with the original look: the source's own when it names its pages, else the page's number ("Page 1"),
    said once in the reply (original.WEB, pages)."""
    label = str(source_label or "").strip()
    return label[:80] if label and not planrules.looks_like_id(label) else f"Page {index + 1}"


def finish(pages: list, page_labels: list, form_name: str, kind: str, original: bool = False, may_add=None) -> None:
    """Page names, numbered sections with icons, choice layout and the address section, in place. With the original look
    no section the source lacks is made and no words are put beside a title: no number the source does not print and no
    page name of the run's own (#419, issue 452). The icon stays: it is the design system's section header
    (Section, House default for form conversions), a look and not a word of the form. `may_add` is the one switch
    (original.py): it says which additions the person asked for anyway."""
    may_add = may_add or (lambda name: not original)
    word = kind_word(kind, form_name)
    for page in pages:
        if not original:
            split_address(page)
    # A source that numbers its own sections keeps its numbers, and the starter adds none of its own beside them
    numbered = any(NUMBERED.match(str(s.get("Header_Title__c") or "")) for page in pages for s in page["sections"])
    used, number, last_icon = set(), 0, None
    for p, page in enumerate(pages):
        name = source_page_name(p, page_labels[p], form_name) if original else page_name(page, p, page_labels[p], form_name, word)
        if _norm(name) in used:
            name = f"{name}, part {p + 1}"
        used.add(_norm(name))
        page["Page_Label__c"] = name
        for section in page["sections"]:
            title = str(section.get("Header_Title__c") or "")
            number += 1 if title else 0  # a section with no title of its own (a question that leads into an address) takes no number
            if title and not numbered and not NUMBERED.match(title) and may_add("section_numbers"):
                section["Header_Title__c"] = f"{number} {title}"[:80]
            if title or not original:  # an untitled section draws no header, so no icon
                icons = kind_of(section)[1]
                icon = icons[1] if icons[0] == last_icon else icons[0]
                section["Header_Icon_Name__c"] = last_icon = icon
            for field in section["fields"]:
                choices(field)
