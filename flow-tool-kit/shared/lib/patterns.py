"""Common sections and common forms: match a section, or a short description, to the trained shapes we build with.

The shapes live in the plugin's design system, design-system/patterns/ (common-sections.json, common-forms.json),
generated from the Flow Tool Kit form catalog by the repository's tools/gen_common_patterns.py. They are a reference,
never a form to paste in (patterns/README.md):

- the source or the person's request decides which questions exist, their wording and their order;
- a common section supplies the shape and parts of a section the source or request actually has (a signature is
  Printed Name, Date and the pad, in that order, in both looks);
- a common form only suggests sections the person may want, offered as suggestions, never added silently.

So every answer here is a list of candidates, each with a confidence and what it suggests, never a finished form.

    import patterns
    patterns.match_section({"Header_Title__c": "Emergency contact", "fields": [{"label": "Name"}, {"label": "Phone"}]})
    patterns.nearest_forms("A youth camp registration with a parent or guardian and photo consent")
    patterns.parts("signature")             # [{"field": "Electronic_Signature_Print__c", ...}, ...] in order
    patterns.parts("signature", "guardian") # the guardian's own three

    patterns.brief_start("A volunteer application with an emergency contact and two references")  # ftk-start brief mode
    patterns.assign_parts("emergency_contact", ["Name", "Relationship", "Phone"])  # Name splits into First and Last
    patterns.record_plan(["references"], source_text="We call references")  # plan.contact_records, read at the build

From a shell: python3 ../../shared/lib/patterns.py "a food pantry intake with household members"
              python3 ../../shared/lib/patterns.py --brief "<the person's description>"

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import difflib
import functools
import json
import os
import pathlib
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siblings  # noqa: E402

FOLDER = "patterns"
ENV = "FTK_PATTERNS_DIR"
# A section match at or above this is the section's shape; below it, only a hint
SURE = 0.6
# A common form this close to what the description is about is near; under it, no form is
NEAR = 1.2
WORD = re.compile(r"[a-z0-9]+")
STOP = {"a", "an", "and", "the", "of", "for", "to", "our", "your", "with", "they", "their", "at", "in", "on", "or", "if",
        "is", "are", "be", "this", "that", "it", "we", "us", "can", "who", "what", "which", "end", "form", "details",
        "people", "someone", "small", "short", "plus", "also", "any", "each", "every", "from", "by", "as", "so", "do"}
# Words a part's label shares with most requests, never a sign the request asks that part ("you", "other")
GENERIC = {"you", "how", "other", "more", "know", "like", "need", "needs"}


def _skill_dir() -> str:
    """A skill of the plugin whose shared/lib/ holds this file (in the repository: shared/lib, beside no skill)."""
    # This file is <plugin>/shared/lib/patterns.py: any name inside <plugin>/skills/ stands for a skill of this plugin
    plugin = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(plugin, "skills", "a-skill")


def folder() -> str | None:
    """The design system's patterns/ folder: $FTK_PATTERNS_DIR, else the plugin's design-system/patterns/."""
    if os.environ.get(ENV) and os.path.isdir(os.environ[ENV]):
        return os.environ[ENV]
    ds = siblings.forms_dir(_skill_dir())
    if ds is None:  # in the repository, shared/lib is beside flow-tool-kit/
        repo = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "flow-tool-kit")
        ds = siblings.forms_dir(os.path.join(repo, "skills", "form-design"))
    if ds and os.path.isdir(os.path.join(ds, FOLDER)):
        return os.path.join(ds, FOLDER)
    return None


@functools.lru_cache(maxsize=None)
def _load(name: str) -> dict:
    where = folder()
    if where is None:
        return {}
    with open(os.path.join(where, name), encoding="utf-8") as handle:
        return json.load(handle)


def sections() -> list[dict]:
    """Every common section shape (common-sections.json), or [] when the design system is not there."""
    return list(_load("common-sections.json").get("sections") or [])


def forms() -> list[dict]:
    """Every common form (common-forms.json), or [] when the design system is not there."""
    return list(_load("common-forms.json").get("forms") or [])


def section(pattern_id: str) -> dict | None:
    return next((s for s in sections() if s["id"] == pattern_id), None)


def parts(pattern_id: str, variant: str | None = None) -> list[dict]:
    """The parts of a common section in order, or of one of its variants (a guardian, a second address)."""
    shape = section(pattern_id) or {}
    if variant:
        found = next((v for v in shape.get("variants") or [] if v.get("id") == variant), None)
        return list((found or {}).get("fields") or [])
    return list(shape.get("fields") or [])


def subtitle(pattern_id: str, variant: str | None = None, kind: str | None = None) -> str:
    """A common section's short subtitle, or its variant's (issue 476, Q56); "" when the design system is not there.
    `kind`: the form's kind (plan form_kind); a section whose words depend on it (an organization on a registration, an
    application or an intake) takes that kind's line, any other kind the neutral one (issue 497)."""
    shape = section(pattern_id) or {}
    if variant:
        shape = next((v for v in shape.get("variants") or [] if v.get("id") == variant), {})
    own = next((k.get("subtitle") for k in shape.get("subtitle_by_kind") or [] if k.get("kind") == str(kind or "").lower()), "")
    return str(own or shape.get("subtitle") or "")


def targets(obj: str, by_conversion: bool = False) -> dict:
    """{packaged Form Submission field: the field it stands for on this object} (Contact, Account or Lead), from the catalog:
    each part's `maps_to`, then `other_fields`. `by_conversion`: only those the packaged conversion steps read themselves; the
    rest (`map_only`) are carried by a Form Template Mapping."""
    every = [p for s in sections() for shape in (s, *(s.get("variants") or [])) for p in shape.get("fields") or []]
    return {p["field"]: p["maps_to"][obj] for p in [*every, *(_load("common-sections.json").get("other_fields") or [])]
            if obj in (p.get("maps_to") or {}) and not (by_conversion and p.get("map_only"))}


def whole_parts(pattern_id: str, variant: str | None = None) -> list[dict]:
    """The parts as one block asks them, each once: a row that lists people keeps one person's name, the row's own (Contact 1);
    an address is required, or not, as one, because the package takes every part's flag from its row (addressparts.py). A variant
    with no questions of its own (another person or place, asked the same way) has its common section's."""
    own = parts(pattern_id, variant)
    out: dict = {}
    for part in own if own and all(p.get("control") for p in own) else parts(pattern_id):
        held = out.get(part["label"])
        if held is None or not held["field"].startswith("Contact1_") and part["field"].startswith("Contact1_"):
            out[part["label"]] = dict(part)
    found = list(out.values())
    if pattern_id == "address":
        needed = any(p.get("required") for p in found)
        for part in found:
            part["required"] = needed
    return found


RULE_KEYS = ("condition", "required_when")  # a part's rules: when it shows, or when it must be answered


# The guardian's own signature and a participant's grade: the package has no field for them, so they are new by design
_NOT_PACKAGED = re.compile(r"^(Guardian_|Grade__c$)")


def api_name(field: str) -> str:
    """A part's field as the org names it: the package's under its namespace, a guardian's own signature plain, Id as it is."""
    return field if field == "Id" or _NOT_PACKAGED.match(field) else "FlowToolKit__" + field


def field_names(pattern_id: str, variant: str | None = None) -> dict:
    """{part: field} for a signature's parts ("print", "date", "pad"), in the pattern's order; {} when not there."""
    names = {}
    for f in parts(pattern_id, variant):
        control = f.get("control")
        key = {"SignaturePad": "pad", "DateInput": "date", "TextInput": "print"}.get(control)
        if key:
            names[key] = f["field"]
    return names


def _words(text) -> set:
    return {w for w in WORD.findall(str(text or "").lower()) if w not in STOP}


def _has(text: str, phrase: str) -> bool:
    return re.search(r"\b" + re.escape(phrase.lower()), text) is not None


# --- What makes a section a common section (issue 719): the evidence of its shape, never one shared word -----------------
# "Household Size and Income", "Your Membership Type" and "Household Phone" were all sure Household members, from one word.
# A question is a part of a shape when its label, its packaged field's own name or its control says so. A section is the
# shape when its title names the shape as a whole phrase and enough of its questions are parts (`named`: how many, what
# share), or on a stronger match of parts alone (`alone`). `core`: one of these parts must be there. `exact`: a section
# titled only the shape's name, every question a part of it, needs one part. `full`: this many different parts are the whole
# shape, whatever else the section asks beside them.
_ORG = r"(organi[sz]ation|company|business|agency|non-?profit|employer)"
_NOT_A_PERSON = re.compile(r"\b(school|project|event|programs?|product|team|church|pet|dog|cat|animal|street|file|user|course|class|"
                           + _ORG[1:-1] + r")\b", re.I)
_PERSON = {"first": r"\b(first|given)\b.*\bname\b", "last": r"\b(last|sur|family)\s*name\b", "name": r"\bname\b",
           "how": r"\bhow\b.*\bknow|\bcapacity\b", "relationship": r"\brelation(ship)?\b",
           "phone": r"\b(phone|cell|mobile|telephone)\b", "email": r"\be-?mail\b",
           "age": r"\b(age|age range|birth\w*|date of birth|dob)\b(?!.*\b(or older|or over)\b)"}
_NAMES = ("first", "last", "name")
# The package's own scale questions (Usefulness Question 1), a rating whatever their words
_SCALES = (r"(agreement|satisfaction|frequency|importance|likelihood|confidence|ease|usefulness|familiarity|expectations|change|scale)")
_STATEMENT = (r"^\s*(i|we)\s+(have\s+read|hereby|agree|understand|consent|acknowledge|accept|give|grant|"
              r"authori[sz]e|allow|release|permit)\b")
_PLACE_END = r"(\s*(/|or|,|\()\s*[\w /)]*)?\s*[*:]?\s*$"
EVIDENCE = {
    "signature": {"title": r"\bsignatures?\b|^sign$|\bsign (here|below|and date)\b",
                  "parts": {"date": r"\bdate\b", "pad": r"\bsignatures?\b|\bsign here\b", "print": r"\bname\b"},
                  "core": ("pad",), "named": (1, 0.5), "alone": (2, 0.5), "full": (3, 0.25)},
    "contact": {"title": r"\babout (you|yourself|me)\b|\byour (details|info\w*)\b|\bcontact (details|info\w*)\b|^((main|primary|your) )?contacts?$|"
                         r"\b(applicant|participant|registrant)\b|\bpersonal (details|info\w*)\b|\bwho you are\b",
                "parts": {**{k: v for k, v in _PERSON.items() if k not in ("how", "relationship")}, "pronouns": r"\bpronouns\b"},
                "core": _NAMES, "named": (2, 0.5), "alone": (2, 0.6), "full": (4, 0.4)},
    "emergency_contact": {"title": r"\bemergency contacts?\b|\bin an emergency\b|\bin case of emergency\b|^emergency( and \w+)?$", "exact": True,
                          "parts": {k: v for k, v in _PERSON.items() if k not in ("how", "age")},
                          "core": _NAMES, "named": (2, 0.34), "alone": (2, 0.6), "about": r"\bemergency\b"},
    "second_person": {"title": r"\b(parents?|guardians?|spouse|caregivers?|second (person|adult)|(your|approving) (manager|supervisor|partner))\b",
                      "parts": {k: v for k, v in _PERSON.items() if k not in ("how", "age")},
                      "core": _NAMES, "named": (2, 0.5), "alone": (2, 0.6), "full": (3, 0.4), "about": r"\b(parent|guardian|spouse|contact2)\b|^their\b"},
    "address": {"title": r"\baddress(es)?\b|\bwhere you live\b|^location$", "exact": True,
                "parts": {"street": r"^(?!.*\b(e-?mail|web|ip|same|different)\b).*\b(street|address|address line)\b",
                          "city": r"\b(city|town)\b" + _PLACE_END, "state": r"\b(state|province)\b" + _PLACE_END,
                          "postal": r"\b(zip|postal|post ?code)\b", "country": r"\bcountry\b" + _PLACE_END, "county": r"\bcounty\b" + _PLACE_END},
                "core": ("street", "city"), "named": (2, 0.5), "alone": (3, 0.6)},
    "consents": {"title": r"\b(consents?|waivers?|permissions?|releases?|polic(y|ies)|terms|agreements?|rules)\b",
                 "parts": {"statement": _STATEMENT, "topic": r"\b(consent|waiver|release|permission|acknowledge\w*|terms (of|and))\b|"
                                                             r"\bpolic(y|ies)\b(?!\s*(number|holder|no\b))",
                           # the shape's own rule: "a Yes/No question where the answer can be No" ("May we use photos of you?")
                           "asks": r"\bmay (we|our \w+|the \w+) \w+|\bagreed that\b"},
                 "each": True, "named": (1, 0.5), "alone": (2, 0.5)},
    "references": {"title": r"\b(references?|referees?)\b(?!\s*(number|code|id)\b)", "exact": True,
                   "parts": {k: v for k, v in _PERSON.items() if k != "age"},
                   "core": _NAMES, "named": (2, 0.5), "alone": (2, 0.6), "about": r"\brefer(ence|ee|ral)\b"},
    "household_members": {"title": r"\b(household|famil(y|ies)|who lives|members|others in|guests|attendees|children|dependents)\b|\bwho is (coming|joining)\b",
                          "parts": {k: _PERSON[k] for k in ("first", "last", "name", "relationship", "age", "phone", "email")},
                          "core": _NAMES, "named": (2, 0.5), "alone": (2, 0.5)},
    "optional_identity": {"title": r"\banonym\w*|\bwant (a reply|us to follow up)\b|\bshare your name\b|\bhear back\b", "exact": True,
                          "parts": {"anonymous": r"\banonym\w*", **{k: _PERSON[k] for k in ("first", "last", "name", "phone", "email")}},
                          "named": (2, 0.5), "alone": (2, 0.6)},
    "food_and_access": {"title": r"\b(dietary|food (and|needs|allerg\w*)|accessibility|(and|your) access|access needs)\b",
                        "parts": {"diet": r"\b(diet\w*|allerg\w*|food (needs|preferences?|restrictions?))\b",
                                  "access": r"\baccessib\w*|\baccess (needs|detail)\b|\bwheelchair\b|\bmobility needs\b|\baccommodations?\b"},
                        "each": True, "named": (1, 0.5), "alone": (2, 0.6)},
    "availability": {"title": r"\bavailab\w*|\bwhen (can you|you can)\b|\bdays and times\b|\b(your|weekly) schedule\b|\bshifts\b", "exact": True,
                     "parts": {"days": r"\b(which|what|preferred|best) days?\b|\bdays? (available|you|that|work)|\bdays$|"
                                       r"^(mon|tues|wednes|thurs|fri|satur|sun)day\b|\bweek(day|end)s?\b|"
                                       r"^(jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]* \d{1,2}( (to|and) [\w ]*\d{1,2})?$",
                               "times": r"\btimes? of (the )?day\b|\b(mornings?|afternoons?|evenings?)\b|\bavailab\w*|\bhours (a|per) week\b|"
                                        r"\b(preferred|what|which|best) (times?|shifts?)\b"},
                     "each": True, "named": (1, 0.5), "alone": (2, 0.6)},
    "organization": {"title": r"\b(organi[sz]ation|company|business|agency)\b",
                     "parts": {"org": r"\b" + _ORG + r"\b.*\bname\b|\bname of\b.*\b" + _ORG + r"\b|^" + _ORG + r"\s*\*?$|^legal name$",
                               "website": r"\bweb ?site\b", "revenue": r"\b(revenue|annual budget|operating budget)\b",
                               "employees": r"\bemployees\b|\bstaff size\b", "industry": r"\b(industry|sector)\b", "ein": r"\b(ein|tax id)\b",
                               "reach": r"\b" + _ORG + r"\b.*\b(phone|e-?mail|type|mission|size)\b"},
                     "core": ("org",), "named": (2, 0.5), "alone": (2, 0.75)},
    "files": {"title": r"\b(documents?|files|uploads?|attachments?|receipts)\b",
              "parts": {"file": r"\b(upload\w*|attach\w*)\b", "document": r"\b(documents?|files?|resume|transcript|receipts?|certificate|letter)\b"},
              "each": True, "named": (1, 0.5), "alone": (2, 0.6)},
    "survey_ratings": {"title": r"\bratings?\b|\brate\b|\bsatisfaction\b|\brecommend\b|\bhow did we do\b|\bfeedback\b",
                       "parts": {"rating": r"^\s*rate\b|\bwould you rate\b|\bratings?\b|\bsatisfi\w+|\bhow likely\b|"
                                           r"\brecommend (us|it|this|our|to)\b|\b0 to 10\b|\b1 to 5\b|\b" + _SCALES + r" question\b"},
                       "each": True, "named": (1, 0.5), "alone": (2, 0.6)},
}
EVIDENCE = {pid: {**e, "title": re.compile(e["title"], re.I), "parts": {k: re.compile(v, re.I) for k, v in e["parts"].items()},
                  "about": re.compile(e["about"], re.I) if e.get("about") else None} for pid, e in EVIDENCE.items()}
# Someone who is not the person filling in the form: their name and phone are never About you
_SOMEONE_ELSE = re.compile(r"\b(emergency|references?|referees?|parents?|guardians?|spouse|manager|supervisor|recommender|physician|doctor|"
                           r"dentist|veterinarian|landlord|teacher|employer|caregivers?|contact2)\b", re.I)
_THEIRS = re.compile(r"^(their|contact2)\b", re.I)
_NUMBER = re.compile(r"^\s*(?:(?:section|part|step)\s+)?\d+[.):]?\s+", re.I)
_PACKAGED = re.compile(r"^(FlowToolKit__|\*__)")
_CONSENT_FIELD = re.compile(r"^(FlowToolKit__|\*__)\w*(Consent|Waiver|Agreement)__c$")
# A statement answered on a scale is a rating, whatever its words ("The materials were clear": Strongly agree to Strongly disagree)
_SCALE = re.compile(r"\b(strongly (dis)?agree|(very|somewhat) (dis)?satisfied|very (un)?likely)\b", re.I)
# A group of people who do not share a home: "Everyone who lives in your home" is never said over it
_HOME = re.compile(r"\b(household|famil(y|ies)|who lives|home|dependents|children)\b", re.I)


def _title_of(sec: dict) -> str:
    """The section's title without the number the starter prints before it ("5 Emergency Contact")."""
    return _NUMBER.sub("", str(sec.get("Header_Title__c") or sec.get("Title__c") or sec.get("title") or "")).strip()


def _questions(sec: dict) -> tuple[list[dict], bool]:
    """(the section's questions, a table's columns as questions; whether the section asks them once per row)."""
    out, repeats = [], str(sec.get("component_type") or sec.get("Component_Type__c") or "") in ("Repeater", "Table") or bool(sec.get("repeat"))
    for f in sec.get("fields") or []:
        columns = (f.get("repeater") or {}).get("columns") if isinstance(f.get("repeater"), dict) else None
        repeats = repeats or bool(columns)
        out += [c for c in columns if isinstance(c, dict)] if columns else [] if f.get("ux_only") else [f]
    blocks = [len(c) for c in copies([f.get("label") for f in out])]  # "Member 1 Name, Member 1 Age, Member 2 Name, ..."
    return out, repeats or len(blocks) > 1 and min(blocks) > 1 and len(set(blocks)) == 1


def _said_by(field: dict) -> list[str]:
    """What names a question's part: its label, and its packaged field's own name in words ("Contact1_First_Name__c")."""
    name = str(field.get("field") or "")
    said = [str(field.get("label") or "")]
    if _PACKAGED.match(name):
        said.append(re.sub(r"\s+", " ", re.sub(r"__c$", "", _PACKAGED.sub("", name)).replace("_", " ")).strip())
    return said


def _part(pid: str, field: dict) -> str | None:
    """The part of this common section one question is, or None."""
    control, kind = str(field.get("control") or ""), str(field.get("input_type") or "").lower()
    if pid == "signature" and (control == "SignaturePad" or kind == "signature"):
        return "pad"
    if pid == "files" and (control in ("FileUpload", "ImageUpload") or kind == "file"):
        return "file"
    if control == "Address" and pid != "address":
        return None
    options = [str(o.get("label") or o.get("value") or "") if isinstance(o, dict) else str(o) for o in field.get("options") or []]
    scale = bool(_SCALE.search(" | ".join(options)))
    if pid == "consents" and (scale or control in ("MultiPicklist", "NumberInput") or len(options) > 3):
        return None  # "I agree that my shifts start on time" on a scale is a rating, never a consent
    if pid == "survey_ratings" and scale:
        return "rating"
    if pid == "contact" and any(_THEIRS.search(text) for text in _said_by(field)):
        return None  # a question about the other person beside the respondent's own
    for text in _said_by(field):
        for part, words in EVIDENCE[pid]["parts"].items():
            if words.search(text) and not (part in _PERSON and _NOT_A_PERSON.search(text)):
                return part
    return "street" if control == "Address" else None  # an address row, whatever its words


# --- Which question is which part (issue 719): the section's match is never permission to place a question on a packaged field.
# A question is a part only when its own words say so and nothing in them says something else: "Work phone", "County", "Date of
# event" and "Billing city" hold a part's word and are another question. `need` names the part; every other word must be one of
# its `words`, the section's own person or place, or a word that means nothing here. Two questions for one part: the better
# evidence wins, then the first asked, and the other is no part at all.
_FILLER = STOP | set("you do does is are have has any my me what which please enter provide type give optional required mm dd yyyy yy "
                     "xxx xxxx 000 0000 s".split())
_WHO = set("applicant participant registrant respondent volunteer member student camper client attendee parent guardian caregiver spouse "
           "partner manager supervisor child guest signer person donor employee resident".split())
_WHERE = set("home mailing billing shipping residential current permanent office organization company business school".split())
_PLAIN = {"applicant", "participant", "registrant", "respondent", "person", "signer", "home", "mailing", "residential", "current", "permanent"}
_AROUND = {"contact": "contact primary main personal", "optional_identity": "contact", "emergency_contact": "emergency contact contacts person",
           "second_person": "their them they contact person", "references": "reference references referee referees their person",
           "household_members": "household family member members person guest attendee child dependent their", "signature": "signature signed"}
_ASKS = {k: (re.compile(need, re.I), set(words.split())) for k, (need, words) in {
    "first": (r"\b(first|given)\b", "first given name legal"), "last": (r"\b(last|surname|family name)\b", "last surname family name legal"),
    "name": (r"\bnames?\b", "name names full first last legal"),
    "how": (r"\bhow\b.*\bknow|\bcapacity\b|\brelation(ship)?\b", "how they know known relationship relation to person this capacity"),
    "relationship": (r"\brelation(ship)?\b", "relationship relation to participant applicant child camper student minor member person"),
    "phone": (r"\b(tele)?phone\b|\btel\b", "phone telephone tel number no"), "email": (r"\be-?mail\b", "email e mail address"),
    "age": (r"\bage\b", "age range group"), "birth": (r"\bbirth(date|day)?\b|\bdob\b", "date birth birthdate birthday dob"),
    "grade": (r"\bgrades?\b", "grade level year school current entering in this fall"),
    "street": (r"\bstreet\b|\baddress( line)?\b", "street address line"), "city": (r"\b(city|town)\b", "city town"),
    "state": (r"\b(state|province)\b", "state province region"), "postal": (r"\b(zip|postal|post ?code)\b", "zip postal post code postcode"),
    "country": (r"\bcountry\b", "country"),
    "print": (r"\bname\b", "print printed name full legal"), "date": (r"\bdate\b", "date signed signature today todays"),
    "pad": (r"\bsign(ature)?\b", "signature sign here electronic draw"),
    "anonymous": (r"\banonym", "keep answers answer response responses report anonymous anonymously stay remain submit i want would like prefer wish be make this name"),
    "diet": (r"\b(diet\w*|food|allerg\w*)\b", "dietary diet food needs need restrictions restriction requirements requirement preferences special allergies allergy"),
    "diet_other": (r"(?=.*\b(other|specify|describe)\b).*\b(diet\w*|food|allerg\w*)\b",
                   "other specify describe dietary diet food needs need restrictions restriction requirements preferences allergies allergy"),
    "access": (r"\baccess(ibility)?\b|\baccommodations?\b", "access accessibility needs need detail details accommodation accommodations requirements requirement mobility describe"),
    "days": (r"\bdays?\b", "days day available availability preferred best can could volunteer help work works come attend join week"),
    "times": (r"\btimes?\b", "times time day best preferred available availability can could volunteer help work works come attend join"),
    "org": (r"\bname\b|^" + _ORG + r"$", "legal name organization organisation company business agency nonprofit non profit"),
    "industry": (r"\b(industry|sector)\b", "industry sector"), "employees": (r"\bemployees\b|\bstaff\b", "employees employee staff number how many size total"),
    "website": (r"\bweb ?site\b", "website web site url address"), "revenue": (r"\brevenue\b", "annual revenue total yearly"),
}.items()}
# The packaged field each part of a common section saves on
_PART_OF_FIELD = (("Contact._First_Name", "first"), ("Contact._Last_Name", "last"), ("Referral_Name", "name"), ("Text_Question_3", "how"),
                  ("Relationship", "relationship"), ("Grade", "grade"), ("Contact._Phone", "phone"), ("Contact._Email", "email"), ("Age_Range", "age"), ("Birthdate", "birth"),
                  ("Street", "street"), ("City", "city"), ("State_Province", "state"), ("Postal_Code", "postal"), ("Country", "country"),
                  ("Signature_Print", "print"), ("Signature_Date", "date"), ("Electronic_Signature__c", "pad"), ("Anonymous", "anonymous"),
                  ("Restrictions_Other", "diet_other"), ("Dietary_Restrictions", "diet"), ("Accessibility_Detail", "access"),
                  ("Preferred_Days", "days"), ("Preferred_Times", "times"), ("Company", "org"), ("Industry", "industry"),
                  ("Number_of_Employees", "employees"), ("Website", "website"), ("Annual_Revenue", "revenue"), ("Photo_Video", "photo"),
                  ("Agree_Consent", "agree"), ("File_Upload", "file"), ("Rating_", "rating"), ("Scale_Question", "scale"))
# A consent to be in pictures: never a photo ID, and never a word about something else in the same form
_PICTURES = re.compile(r"\b(photo(s|graph\w*)?(?!\s?-?id\b)(?! identification)|videos?|images?|pictures?|(?<!social )media)\b", re.I)
_LIABILITY = re.compile(r"\b(releases?|waivers?) (of|from) (all )?liability\b|\bliability\b(\W+(waiver|release|consent|agreement|form)s?)*", re.I)
_FEE_WAIVER = re.compile(r"\b(fee|tuition|cost|charge|application)s? waivers?\b", re.I)  # money, never a consent
_ASKED_ABOUT = re.compile(r"^\s*(is|are|was|were|do|does|did|have you|has)\b", re.I)
FAMILIES = {"file": [f"File_Upload_{n}__c" for n in range(1, 6)], "rating": [f"Rating_{n}__c" for n in range(1, 6)]}


# The packaged field each kind of consent saves on: one decision for a question on a form and for a reusable block (issue 719)
CONSENT_FIELDS = {"agree": "Agree_Consent__c", "photo": "Photo_Video_Consent__c", "waiver": "Liability_Waiver_Agreement__c"}
WAIVER_PART = {"field": CONSENT_FIELDS["waiver"], "label": "Liability waiver", "control": "Checkbox", "variant": "attestation",
               "widths": [12, 12, 12], "required": True}


def _consent_of(field: dict) -> tuple[str, int] | None:
    """("photo" or "agree", how plainly it says so) for a box that records a consent, or None."""
    label = str(field.get("label") or "")
    if field.get("control") != "Checkbox" or _ASKED_ABOUT.search(label) or not _part("consents", field):
        return None
    if _PICTURES.search(label):
        return None if re.search(r"\bpolic(y|ies)\b", label, re.I) or _LIABILITY.search(label) else ("photo", 2)
    if _LIABILITY.search(label):
        return "waiver", 2
    if _FEE_WAIVER.search(label):
        return None
    return "agree", 3 if label.strip().lower() == "i agree" else 2 if re.search(r"\bi (hereby )?(agree|consent|accept)\b", label, re.I) else 1


def evidence(pattern_id: str, part: str, field: dict, title: str = "") -> int:
    """How plainly a question says it is this part of the common section: 0 not at all, 1 with its person or place named
    ("Emergency contact phone"), 2 in the part's own words, 3 the catalog's own label."""
    label = str(field.get("label") or "")
    if part in CONSENT_FIELDS:
        found = _consent_of(field)
        return found[1] if found and found[0] == part else 0
    if part == "file":
        return 2 if field.get("control") == "FileUpload" else 0
    if part in ("rating", "scale"):
        likely = bool(re.search(r"\bhow likely\b|\brecommend\b", label, re.I))
        return (3 if likely == (part == "scale") else 1) if _part("survey_ratings", field) else 0
    need, words = _ASKS[part]
    said = [w for w in WORD.findall(re.sub(r"['\u2019]s\b", "", label.lower())) if not w.isdigit()]
    if not need.search(" ".join(said)) and not need.search(label):
        return 0
    if part == "diet" and _ASKS["diet_other"][0].search(label):
        return 0
    own = words | _FILLER - ({"my", "me"} if pattern_id in ("emergency_contact", "second_person", "references") else set())
    rest = [w for w in said if w not in own]
    named = set(WORD.findall(title.lower())) & (_WHO | _WHERE)
    around = set(_AROUND.get(pattern_id, "").split()) | (named or _PLAIN & (_WHERE if pattern_id == "address" else _WHO))
    if any(w not in around for w in rest):
        return 0
    return 1 if rest else 3 if any(label.strip().lower() == str(p.get("label") or "").lower() for p in parts(pattern_id)) else 2


# The person someone else fills in the form for (issue 741): one child, camper or dependent, by a word that is never the one who fills it in, or
# (`perhaps`) a word that may be either, sure only beside a parent's or the respondent's own section (form-design's commonshape.mark)
_TAKES_PART = re.compile(r"\b(campers?|child|kid|son|daughter|dependent|minor)\b(?!\s+(care|safety|protection|abuse|support))", re.I)
_MAY_TAKE_PART = re.compile(r"\b(students?|athlete|player|youth|swimmer|dancer|mentee|scout|participants?|attendee)\b", re.I)


def named_as(sec: dict) -> list[str]:
    """[the common section, its variant] a spec's own line gave this section (`common_said`, "common contact" under the title Parent), [] when none did. Its word is final: read by the title, whoever
    fills in the form was taken for the second person, and their answers were saved as that person's."""
    return str((sec or {}).get("common_said") or "").split()


def takes_part(sec: dict, perhaps: bool = False) -> bool:
    """Whether a section asks who takes part, not who fills in the form: a name beside a birthdate, an age or a grade, under a title or
    labels that say so. Several people in rows are household members; a phone or an email with no such title is someone to reach."""
    if named_as(sec):
        return named_as(sec) == ["second_person", "participant"]
    fields, repeats = _questions(sec)
    title, asks = _title_of(sec), [str(f.get("label") or "") for f in fields]
    if repeats or not fields or _SOMEONE_ELSE.search(title):
        return False
    said = _MAY_TAKE_PART if perhaps else _TAKES_PART
    kinds = [next((k for k in ("birth", "age", "grade") if _ASKS[k][0].search(a)), None) or next((k for k in _NAMES if EVIDENCE["contact"]["parts"][k].search(a)
             and not _NOT_A_PERSON.search(a) and not _SOMEONE_ELSE.search(a)), None) for a in asks]
    parts_ = [k for k in kinds if k]
    if not set(parts_) & set(_NAMES) or not set(parts_) - set(_NAMES) or len(parts_) * 2 < len(asks):
        return False
    theirs = sum(bool(k and said.search(a)) for k, a in zip(kinds, asks))
    reach = any(re.search(r"\b(phone|e-?mail|mobile|cell)\b", a, re.I) for a in asks)
    return bool(said.search(title)) and not reach or theirs >= 2


def _best(scores: list) -> dict:
    """{question's index: part} from (score, index, part): the better evidence first, then the first asked; each once."""
    out: dict = {}
    for score, i, part in sorted(scores, key=lambda s: (-s[0], s[1])):
        if score > 0 and i not in out and (part in FAMILIES or part not in out.values()):
            out[i] = part
    return out


def claims(pattern_id: str, fields: list, title: str = "", variant: str | None = None) -> dict:
    """{question's index: the packaged fields of the part it is, the first to try first} for the questions of one common
    section, each on its own evidence. A question that is not here is no part, however well its section matches, and may not take
    a field that is."""
    by_part: dict = {}
    for p in parts(pattern_id, variant if variant == "participant" else None):
        part = next((part for name, part in _PART_OF_FIELD if re.search(name, p["field"])), None)
        if part:
            by_part.setdefault(part, []).append(p["field"])
    if pattern_id == "consents":
        by_part = {part: [name] for part, name in CONSENT_FIELDS.items()}
    found = _best([(evidence(pattern_id, part, f, title), i, part) for i, f in enumerate(fields) for part in by_part])
    return {i: FAMILIES.get(part) or sorted(by_part[part]) for i, part in found.items()}


def _match(pid: str, title: str, fields: list, repeats: bool) -> tuple[bool, float]:
    """(whether the section surely is this common section, its confidence)."""
    shape = EVIDENCE[pid]
    if pid in ("contact", "second_person", "household_members", "emergency_contact") and takes_part({"title": title, "fields": fields, "repeat": repeats}):
        return pid == "second_person", 0.95 if pid == "second_person" else SURE - 0.05
    asked = [_part(pid, f) for f in fields]
    if pid != "address":  # an address asked among a person's questions is one question of theirs, never five
        where = [i for i, f in enumerate(fields) if _part("address", f)]
        asked = [p for i, p in enumerate(asked) if i not in where[1:]] if len(where) > 2 else asked
    hits = [p for p in asked if p]
    share = len(hits) / len(asked) if asked else 0.0
    count = len(hits) if shape.get("each") else len(set(hits))
    named = bool(shape["title"].search(title))
    hint = round(min(SURE - 0.05, (0.3 if named else 0.0) + 0.25 * share), 2)
    said = [" ".join(_said_by(f)) for f, p in zip(fields, (_part(pid, f) for f in fields)) if p]
    if not hits or shape.get("core") and not set(hits) & set(shape["core"]):
        return False, hint
    alone = True
    theirs = sum(bool(_THEIRS.search(s)) for f in fields for s in _said_by(f)[1:])
    health = bool(re.search(r"\b(health|safety|medical)\b", title, re.I)) and theirs >= 2  # "Health and safety", on Contact 2
    if pid == "emergency_contact" and health:
        named = True
    elif pid == "second_person" and (health or re.search(r"\bemergency\b", title, re.I)):
        return False, hint
    if pid == "contact":
        if repeats or _SOMEONE_ELSE.search(title) or 2 * sum(bool(_SOMEONE_ELSE.search(s)) for s in said) >= len(said) \
                or any(re.search(r"\banonym", str(f.get("label") or ""), re.I) for f in fields):
            return False, hint
        alone = bool({"phone", "email"} & set(hits))  # a name alone, under no title, is anybody's
    elif pid == "household_members":  # people, one row each: a name and how old they are or who they are
        if not {"relationship", "age"} & set(hits) or _SOMEONE_ELSE.search(title) or not (
                repeats or named and not {"phone", "email"} & set(hits)):
            return False, hint
    elif pid == "optional_identity":
        alone = "anonymous" in hits
    elif pid in ("organization", "second_person") and repeats:
        return False, hint
    elif pid == "consents" and ("statement" in hits or any(_CONSENT_FIELD.search(str(f.get("field") or "")) for f in fields)):
        count += 1  # "I agree to the rules", or a packaged consent field, is a whole consent, not a word of one
    elif pid in ("signature", "files") and any(f.get("control") in ("SignaturePad", "FileUpload") for f in fields):
        count += 1  # the control is the shape itself
    if shape["about"] is not None:  # another person, under no title that says so: the questions themselves must
        alone = sum(bool(shape["about"].search(s)) for s in said) >= 2
    whole = shape.get("exact") and named and share == 1.0 and len(_words(title)) <= 2
    sure = named and (count >= shape["named"][0] or bool(whole)) and share >= shape["named"][1] \
        or alone and count >= shape["alone"][0] and share >= shape["alone"][1] \
        or alone and "full" in shape and len(set(hits)) >= shape["full"][0] and share >= shape["full"][1]
    return sure, round(SURE + 0.2 * share + (0.2 if named else 0.0), 2) if sure else hint


def match_section(sec: dict) -> list[dict]:
    """Candidate common sections for one section (its Header_Title__c or title, its fields, whether it repeats), best first:
    [{"pattern", "confidence" 0 to 1, "parts": the pattern's parts in order, "title"}]. At SURE or above the section is the
    shape, on the evidence of EVIDENCE; below it is only a hint. Never rewrites the section: the caller decides."""
    title = _title_of(sec)
    fields, repeats = _questions(sec)
    out = []
    for shape in sections():
        score = _match(shape["id"], title, fields, repeats)[1] if shape["id"] in EVIDENCE else 0.0
        if score > 0:
            out.append({"pattern": shape["id"], "confidence": score, "title": shape.get("title"),
                        "parts": [p.get("label") for p in shape.get("fields") or []]})
    order = [s["id"] for s in sections()]
    out.sort(key=lambda c: (-c["confidence"], order.index(c["pattern"])))
    return out


def best_section(sec: dict, at_least: float = SURE) -> str | None:
    """The common section this section is: the one its spec named, else when the match is sure enough; else None."""
    if named_as(sec):
        return named_as(sec)[0]
    found = match_section(sec)
    return found[0]["pattern"] if found and found[0]["confidence"] >= at_least else None


def variant_of(pattern_id: str, sec: dict, before: tuple | list = ()) -> str | None:
    """The variant of its common section this section is: the guardian's signature or details, the second address of a form
    (`before`: the common sections already found on it); None: the plain shape."""
    if named_as(sec)[:1] == [pattern_id] and named_as(sec)[1:]:
        return named_as(sec)[1]
    fields, _ = _questions(sec)
    said = " ".join([_title_of(sec), *(s for f in fields for s in _said_by(f))])
    found = {"signature": "guardian" if re.search(r"\b(parent|guardian)\b", said, re.I) else None,
             "second_person": "participant" if takes_part(sec) else "guardian" if re.search(r"\b(parent|guardian)\b", said, re.I) else None,
             "address": "second_address" if "address" in before else None}.get(pattern_id)
    return found if found and any(v.get("id") == found for v in (section(pattern_id) or {}).get("variants") or []) else None


def subtitle_fits(pattern_id: str, sec: dict) -> bool:
    """Whether the common section's own subtitle is true of this section: "Everyone who lives in your home" is not over a
    list of guests, nor "The parent or guardian" over a manager (a wrong subtitle is worse than none, issue 497)."""
    if pattern_id == "household_members":
        return bool(_HOME.search(" ".join([_title_of(sec), *(str(f.get("label") or "") for f in _questions(sec)[0])])))
    return pattern_id != "second_person" or variant_of(pattern_id, sec) in ("guardian", "participant")


# How a person names each common section in a description or as a block: a phrase of its own, never one shared word ("our
# team" is no list of people, "household income" no Household members; issue 719). The first that fits names a block.
ASKED_AS = tuple((pid, re.compile(words, re.I)) for pid, words in (
    ("signature", r"\bsignatures?\b|\bsign[- ]?off\b|\b(they|to|must|and|then|please) sign\b(?![- ]?(up|in|on)\b)|\bsigned\b(?![- ]?(up|in|on)\b)|\bsigns? (at|it|the|here|below)\b"),
    ("emergency_contact", r"\bemergency (contacts?|details|info\w*)\b|\b(in an|in case of) emergency\b"),
    ("references", r"\breferences?\b(?! (number|code|id)\b)|\breferees?\b"),
    ("household_members", r"\b(household|family|group|team) members?\b(?! (survey|feedback|form)\b)|\bmembers of (the|their|your|a) (household|family|group|team)\b|"
                          r"\b(people|everyone|who lives|who else is|others) (in|with) (the|your|their|a|them|you|our)\b( (household|home|family|group|party))?|"
                          r"\bthe household\b(?! (income|size|phone|address)\b)|\b(each|every|their|any|bringing) guests?\b|\btheir (family|children|kids)\b"),
    ("optional_identity", r"\banonym\w+\b|\bwant a reply\b"),
    ("second_person", r"\b(parents?|guardians?)\b(?! (signature|teacher)\b)|\bsecond person\b|\b(their|a|the) (spouse|partner|manager)\b(?! (organi|agenc))"),
    ("consents", r"\bconsents?\b|\bwaivers?\b|\bpermissions?\b|\b(photo|video|image|liability|media|medical) release\b|\bpolicy agreements?\b|"
                 r"\bagree(ing|s)? to (the|our|a)\b|\b(our|the|safety|company) polic(y|ies)\b"),
    ("food_and_access", r"\b(dietary|food) (and access|needs|requirements|restrictions|allerg\w*)\b|\baccess(ibility)? needs\b|\baccessibility\b|\bfood and access\b|\ballerg(y|ies)\b|\bdietary\b"),
    ("availability", r"\bavailab(le|ility)\b|\bdays and times\b|\b(which|what) (days|shifts|times)\b|\bwhen (they|you) can\b"),
    ("files", r"\b(file|document) uploads?\b|\b(supporting )?(documents|files|attachments)\b|\buploads?\b|\bupload(ing)?\b"),
    ("survey_ratings", r"\bratings?\b|\brating questions?\b|\bfeedback\b|\bsatisfaction\b|\brate (the|our|their|your|us|each)\b|\bhow likely\b"),
    ("address", r"\b(?<!email )(?<!web )(?<!ip )address(es)?\b|\bwhere (they|you) live\b"),
    ("organization", r"^\W*(an? |the |our |your )?(organi[sz]ation|company|business)( (details|info\w*|block|section|profile))?\W*$|"
                     r"\b(organi[sz]ation|company|business|agency)('s)? (details|info\w*|profile|name)\b"),
    ("contact", r"\bcontact (details|info\w*|block)\b|\babout (you|them|the applicant)\b|^\W*(an? |the )?(personal|applicant|participant|camper|client|their|your)('s)? (details|info\w*)\W*$|"
                r"\b(their|your|the applicant's)? ?name[, ]+(and )?(email|phone)\b"),
))


def asked_sections(description: str) -> list[str]:
    """The common sections a plain description names ("an emergency contact", "a signature"), in the order it names them.
    When it lists them after a colon ("A food pantry intake: the client, the household, dietary needs"), a section the
    list names takes its place in the list, not the place of a word in the form's own name before it."""
    text = str(description or "")
    head = text.find(":")
    found = []
    for pid, said in ASKED_AS:
        places = [m.start() for m in said.finditer(text)]
        if places and section(pid):
            listed = [p for p in places if head >= 0 and p > head]
            found.append((min(listed or places), pid))
    return [pid for _, pid in sorted(found)]


# What a description is about, against what a common form is about (issue 719): a garden workshop registration landed first on
# New Hire Onboarding because both named the same sections. A form's kind (a registration, a survey) and the words for how a
# template is built (its tags Stages, Upload, Photo) never make it near on their own; what it is for does.
KINDS = {"registration": "join", "register": "join", "application": "join", "apply": "join", "signup": "join", "enrollment": "join",
         "enroll": "join", "request": "ask", "survey": "say", "feedback": "say", "questionnaire": "say", "evaluation": "say"}
BUILT_WITH = {"repeater", "stage", "upload", "conditional", "analytic", "card", "photo", "signature", "campaign", "lead", "account",
              "case", "contact", "internal", "public", "review", "branching", "url", "prefill", "toggle", "preset", "slider", "stepper",
              "address", "visual", "picker", "amount", "my", "detail", "new", "form", "general", "update", "customer", "people"}
# Words many requests share: they count, less than a form's own subject
FAINT = {"program", "group", "team", "product", "support", "data", "space", "portal", "service", "guardian", "household"}
# A description's word for a subject the common forms name another way
MEANS = {"workshop": ("event",), "class": ("event",), "seminar": ("event",), "conference": ("event",), "gala": ("event",), "retreat": ("event",),
         "camp": ("event", "youth"), "festival": ("event",), "hike": ("event",), "tour": ("event",), "webinar": ("event",), "attendee": ("event",),
         "camper": ("youth",), "teen": ("youth",), "volunteering": ("volunteer",), "hiring": ("job",), "employment": ("job",),
         "donor": ("donation",), "gift": ("donation",), "member": ("membership",), "rsvps": ("rsvp",), "nominate": ("nomination",),
         "supplier": ("vendor",), "client": ("intake",), "onboard": ("onboarding",), "funding": ("grant",), "employee": ("employee",)}
_HEAD = re.compile(r"[:;.?!]|,|\b(with|asks?|asking|includ\w+|collect\w*|where|that|plus)\b", re.I)


def _about(text) -> list[str]:
    """The words of a text in order, stemmed; "sign-up" and "sign up" are signup, "contact us" and "contact form" contactus."""
    plain = re.sub(r"\bsign(ing)?[- ]?ups?\b", "signup", str(text or "").lower())
    plain = re.sub(r"\bcontact us\b|\bcontact form\b|\bget in touch\b", "contactus", plain)
    return [_stem(w) for w in WORD.findall(plain) if w not in STOP and not w.isdigit()]


def nearest_forms(description: str, limit: int = 3) -> list[dict]:
    """The common forms nearest a plain description, best first: [{"form", "title", "confidence", "asked": the common
    sections the description names, "suggested": the form's other common sections, offered to the person, never added
    silently}]. Ranked by what the description says the form is for (its words before the list of what it asks) against the
    form's title, tags and card group; [] when none is about the same thing, so nothing is suggested. A reference to learn
    from, never a form to copy."""
    asked = asked_sections(description)
    text = str(description or "").strip()
    cut = next((m.start() for m in _HEAD.finditer(text) if set(_about(text[:m.start()])) - set(KINDS)), len(text))
    head = _about(text[:cut])
    kinds = {w for w in head if w in KINDS} or {w for w in _about(text) if w in KINDS}
    subjects = {w: 1.0 for w in head if w not in KINDS}
    for w in list(subjects):
        for other in MEANS.get(w, ()):
            subjects.setdefault(other, 0.8)
    scored = []
    for form in forms():
        named = _about(form.get("title"))
        title = [w for w in named if w not in KINDS and w not in BUILT_WITH]
        tags = {w for tag in form.get("tags") or [] for w in _about(tag)} - set(KINDS) - BUILT_WITH - set(title)
        group = set(_about(form.get("card_group"))) - set(KINDS) - BUILT_WITH - set(title) - tags
        kind = next((w for w in named if w in KINDS), None)

        def worth(w):
            return subjects.get(w, 0.0) * (0.3 if w in FAINT else 1.0)
        subject = 3 * sum(map(worth, set(title))) + 1.5 * sum(map(worth, tags)) + 0.5 * sum(map(worth, group))
        if kinds and kind and KINDS[kind] not in {KINDS[k] for k in kinds}:
            if "say" in {KINDS[kind], *(KINDS[k] for k in kinds)}:
                continue  # a survey about an event is not a registration for one, nor the other way round
            subject -= 1
        if subject < NEAR:
            continue
        has = list(dict.fromkeys(p for page in form.get("pages") or [] for sec in page.get("sections") or [] for p in sec.get("patterns") or []))
        score = subject + (2 if kind in kinds else 1 if kind and kinds else 0) - 0.5 * sum(1 for w in set(title) if w not in subjects)
        score += 0.1 * len(set(asked) & set(has))
        if score >= NEAR:
            scored.append((score, form, has))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [{"form": form["id"], "title": form.get("title"), "confidence": round(min(1.0, score / 6), 2),
             "asked": asked, "suggested": [p for p in has if p not in asked]}
            for score, form, has in scored[:limit]]


# Issue 546: the common forms are the package's own starter templates (its Explore Templates tab, one each, by title), so a
# description that names one by its title words, in order, is told the template ships. A title's words joined by "or" or a
# comma are alternatives sharing what follows the last ("Space or Plot Rental Request"); a one-word phrase is named with
# "form" after it ("a waiver form", "a complaint form").
STARTER_ALTERNATIVES = re.compile(r",\s*|\s+or\s+", re.I)


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def starter_phrases(title: str) -> list[list[str]]:
    """A starter template's title as the phrases a description may name it by, each its words, lowercase and stemmed."""
    plain = re.sub(r"\([^)]*\)", " ", str(title or "")).strip()
    alternatives = [a for a in STARTER_ALTERNATIVES.split(plain) if a.strip()]
    tail = WORD.findall(alternatives[-1].lower())[1:] if len(alternatives) > 1 else []
    found = [WORD.findall(a.lower()) + tail for a in alternatives[:-1]] + [WORD.findall(alternatives[-1].lower())]
    return [[_stem(w) for w in words] + (["form"] if len(words) == 1 else []) for words in found if words]


def starter_template(description: str) -> dict | None:
    """The package's starter template a description names, {"form", "title"}, or None: the longest phrase of its title
    found in the description's words, in order (ties: the form id). "a volunteer application for our tutoring program" names
    Volunteer Application; "an application for volunteers" names none."""
    words = [_stem(w) for w in WORD.findall(str(description or "").lower())]
    best = None
    for form in forms():
        for phrase in starter_phrases(form.get("title")):
            n = len(phrase)
            if not any(words[i:i + n] == phrase for i in range(len(words) - n + 1)):
                continue
            key = (-n, str(form.get("id")))
            if best is None or key < best[0]:
                best = (key, {"form": form.get("id"), "title": form.get("title")})
    return best[1] if best else None


_PICTURE_CONSENT = re.compile(_PICTURES.pattern + r"(\W+\w+){0,3}\W+(consents?|releases?|permissions?|waivers?)\b|"
                              r"\b(consents?|releases?|permissions?|waivers?|agree\w*)\b(\W+\w+){0,6}?\W+" + _PICTURES.pattern, re.I)
_OTHER_CONSENT = re.compile(r"\b(medical|liability|health|treatment|information|data|privacy|safety|terms|rules|polic(y|ies)|conduct|general|background)\b"
                            r"(\W+\w+){0,4}\W+(consents?|releases?|permissions?|waivers?|agreements?)\b|\bwaivers?\b|"
                            r"\b(consents?|agree\w*)\b\W+(to|with|for)\W+(\w+\W+){0,3}(medical|treatment|share|rules|terms|polic(y|ies)|safety|liability|data)\b", re.I)


def _with_gates(shape: list, kept: list) -> tuple[list[str], list[str]]:
    """(the kept parts and each part a kept one's rule reads, in order; the others): names that hide when someone stays anonymous
    are never asked without that question."""
    read = {c["field"] for f in shape if f.get("label") in kept for key in RULE_KEYS for c in (f.get(key) or {}).get("conditions") or []}
    asked = [str(f.get("label") or "") for f in shape if f.get("label") in kept or f["field"] in read]
    return asked, [str(f.get("label") or "") for f in shape if str(f.get("label") or "") not in asked]


def consents_asked(description: str) -> set:
    """Which consents the words ask for: "photo" and "waiver" by their own words, "agree" for any other."""
    text = str(description or "")
    photo, waiver = bool(_PICTURE_CONSENT.search(text)), bool(_LIABILITY.search(text))
    other = not (photo or waiver) or bool(_OTHER_CONSENT.search(_LIABILITY.sub(" ", text)))
    return {kind for kind, said in (("photo", photo), ("waiver", waiver), ("agree", other)) if said}


CONSENT_TITLES = {"photo": "Photo consent", "waiver": "Liability waiver", "agree": "Consents"}


def consent_kinds(words: list) -> list[str]:
    """The consents a short line names beside the common section ("consents photo", "consents waiver"), or [] for all of it."""
    said = [str(w).lower() for w in words[1:]] if words and str(words[0]).lower() == "consents" else []
    return said if said and all(w in CONSENT_FIELDS for w in said) else []


# What a picture consent is for, by the words right beside the consent: "photo and film consent", "permission to use photos of my child". Nothing further away in the
# sentence names it ("social media handle, and the usual consents")
_KIND_WORDS = {"Photo": r"photo\w*|pictures?|images?|imagery", "Video": r"videos?|videotap\w*|film\w*|footage|recordings?|recorded", "Media": r"media"}
_ONE_KIND = "(?:" + "|".join(_KIND_WORDS.values()) + ")"
_KINDS_IN_A_ROW = rf"{_ONE_KIND}(?:\s*(?:,\s*(?:and|or)|,|/|&|\band\b|\bor\b)\s*{_ONE_KIND})*"
_BESIDE_CONSENT = (re.compile(rf"\b({_KINDS_IN_A_ROW})[\s-]+(?:consents?|releases?|permissions?|waivers?|authori[sz]ations?)\b", re.I),
                   re.compile(r"\b(?:consent\w*|releases?(?=\s+(?:for|to|of)\b)|permissions?|waivers?|agree\w*|authori[sz]\w*)\s+(?:(?:to|for|the|that|use|using|of|take|taking|be|being|my|our|"
                              r"their|your|his|her|a|an|any|in|share|sharing|publish|publishing|appear|appearing|staff|child(?:ren)?(?:'s)?|camper(?:s|'s)?)\s+)*"
                              rf"({_KINDS_IN_A_ROW})\b", re.I))


def as_asked(label: str, said: str | None) -> str:
    """A consent to be in pictures, by what the person asked: "Photo and video consent" is the common section's, and somebody who asked for a photo consent got "video" on
    their form (issue 769). Only the words beside "consent", "release" or "permission" name its kind, "media" is no video, and with none there the label stays."""
    near = " ".join(m[1] for beside in _BESIDE_CONSENT for m in beside.finditer(str(said or "")))
    kinds = [kind for kind, words in _KIND_WORDS.items() if re.search(rf"\b(?:{words})\b", near, re.I)]
    if not kinds or {"Photo", "Video"} <= set(kinds) or not re.search(r"\bphoto and video\b", label, re.I):
        return label
    return re.sub(r"\bphoto and video\b", " and ".join(kinds), label, flags=re.I).capitalize()


_CONSENT_NAME = re.compile(r"\b(?:waivers?|releases?|consents?|permissions?|authori[sz]ations?|agreements?|polic(?:y|ies)|terms|conditions|acknowledge?ments?|assumption|disclaimers?|"
                           r"indemnity|indemnification|(?:rules|code) of conduct|guidelines|rules)\b", re.I)
# A pronoun, or a verb somebody states something with. "Your" and "our" stand in a name too ("Our privacy policy"), and so do "hold harmless" and "consent to"
_STATES = re.compile(r"\b(?:i|i'm|i’m|we|you|he|she|they|it|me|my|us|their|his|her|agree[sd]?|accept(?:s|ed)?|understand|understood|acknowledge[sd]?|certif(?:y|ies|ied)|confirm(?:s|ed)?|give[sn]?|grants?|"
                     r"granted|authori[sz]es?|allow(?:s|ed)?|may|can|will|shall|must|have|has|had|is|are|was|were|am|be|do|does|read|promise[sd]?|declare[sd]?|attest(?:s|ed)?|permits?|yes|no|not)\b", re.I)
_BINDS = re.compile(r"\b(?:i|we|my)\b|\byou (?:agree|accept|understand|consent|release|waive|acknowledge|give|will|may|must not)\b|\bby (?:signing|sending|checking|submitting)\b", re.I)


def consent_named(label) -> bool:
    """Whether these words are only what a consent is called ("Release of liability", "Terms & Conditions (required)"), and say nothing a person could agree to: a
    consent's noun, and no pronoun or verb of a statement (issue 769). Taking a bare name for a statement ships it; asking once too often costs a line."""
    words = str(label or "").strip(" :*")
    return bool(_CONSENT_NAME.search(words)) and not _STATES.search(re.sub(r"\([^)]*\)", " ", words))


def consent_words(text) -> bool:
    """Whether a help text or a section's own text says what is agreed to, never only that it is needed ("Required to attend.")."""
    words = re.sub(r"<[^>]+>", " ", str(text or ""))
    return bool(_BINDS.search(words)) or len(words.split()) > 15


_SAYS = re.compile(r"(?:,?\s*(?:that|which|to)\s+(?:says?|reads?|states?)|\s+(?:saying|reading|stating|worded(?: as)?)|\s*:)\s*:?\s*|\s+\(?(?=[\"“])", re.I)
_QUOTED = re.compile(r"[\"“]([^\"”]+)[\"”]")


def consent_said(labels: list, said: str | None) -> tuple[dict, list]:
    """({a consent's label: the words the person gave for it}, [(the label or "", what follows it)] of those this cannot settle), from a description: what comes after "that says",
    "reads" or a colon where they follow the consent's name. Settled only in quotes, or where the sentence holds nothing else (issue 769: a waiver's words were in the request,
    and the form asked for them)."""
    text, sure, unsure = str(said or ""), {}, []
    key = lambda words: {re.sub(r"s$", "", w) for w in re.findall(r"[a-z]+", str(words).lower())} - {"of", "the", "a", "an", "to", "and", "your", "our", "for"}  # noqa: E731
    for name in _CONSENT_NAME.finditer(text):
        says = _SAYS.match(text, name.end())
        if not says:
            continue
        near = key(" ".join(re.split(r"[.;,]| and | with ", text[:name.end()])[-1].split()[-6:]))
        ranked = sorted(((len(key(x) & near) - len(key(x) - near) / 10, x) for x in labels if key(x) & near), reverse=True)
        label = ranked[0][1] if ranked and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]) else ""
        rest = text[says.end():]
        quoted, plain = _QUOTED.match(rest), re.match(r"[^.!?;\n]+", rest)
        words = (quoted[1] if quoted else plain[0] if plain else "").strip()
        if not words:
            continue
        if label and label not in sure and (quoted or not re.search(r",|\band (?:an?|the|then|also|their|with)\b|\bwith an?\b|\bplus\b|:", words)) and (_STATES.search(words) or quoted):
            sure[label] = words
        elif _STATES.search(words):
            unsure.append((label, words))
    return sure, unsure


def consent_block(kinds: list, labels: dict | None = None, said: str | None = None) -> dict:
    """The named consents alone, one packaged field each, titled for them (issue 729: each was typed out in full). `said`: the person's own description."""
    own = {p["field"]: p for p in [*whole_parts("consents"), WAIVER_PART]}
    fields = [dict(own[CONSENT_FIELDS[kind]]) for kind in kinds]
    unknown = set(labels or {}) - {f["label"] for f in fields}
    if unknown:
        raise ValueError(f"consents {' '.join(kinds)} has no part {', '.join(sorted(unknown))}; its parts: {', '.join(f['label'] for f in fields)}")
    for f in fields:
        f["label"] = (labels or {}).get(f["label"], as_asked(f["label"], said))
    return {"common_section": "consents", "Header_Title__c": CONSENT_TITLES[kinds[0]] if len(kinds) == 1 else CONSENT_TITLES["agree"], "fields": fields}


PEOPLE = ("contact", "emergency_contact", "second_person", "references", "household_members", "optional_identity")  # sections about a person


def is_title(pattern_id: str, words: str) -> bool:
    """Whether the words are the common section's own title, "the" and "block" aside: the whole section is meant."""
    said = re.sub(r"^\W*(an?|the|our|your)\s+|\s+(block|section|component)\W*$|[^\w\s]", "", str(words or "").strip().lower()).strip()
    return bool(said) and said == re.sub(r"[^\w\s]", "", str((section(pattern_id) or {}).get("title") or "").lower())


# Someone the block's answers are about who is not the person filling in the form, and the sections that have fields for them
_OWNER = re.compile(_SOMEONE_ELSE.pattern + r"|\b(partners?|witness(es)?)\b", re.I)
_OF_THEIR_OWN = ("second_person", "emergency_contact", "references")


def asked_block(words: str) -> tuple[str | None, str | None]:
    """(the one common section a request for a block names, its variant), or (None, None) when it names none, names two, or asks
    for someone else's answers where the section only has the respondent's fields ("a guardian address"). The block is read apart
    from whose it is, and never settled by which phrase comes first."""
    text = str(words or "")
    whole = next((s["id"] for s in sections() if is_title(s["id"], text)), None)
    found = [whole] if whole else [pid for pid, said in ASKED_AS if said.search(text)]
    if len(found) > 1 and "contact" in found:  # "guardian contact details": whose they are says which section
        found.remove("contact")
    owner = _OWNER.search(text)
    if len(found) == 2 and "second_person" in found and owner:  # "a parent signature": the person is the owner, the other the block
        found.remove("second_person")
    if not found and _TAKES_PART.search(text):  # "a camper block", "the child's details"
        found = ["second_person"]
    if len(found) != 1:
        return None, None
    block = found[0]
    if block == "second_person" and _TAKES_PART.search(text) and not re.search(r"\b(parents?|guardians?)\b", text, re.I):
        return block, "participant"
    if block == "signature" and owner:
        only = re.search(r"\b(parents?|guardians?)\b", text, re.I) and not _OWNER.search(re.sub(r"\b(parents?|guardians?)\b", " ", text, flags=re.I))
        return (block, "guardian") if only else (None, None)
    if owner and block not in _OF_THEIR_OWN:
        return None, None
    if block == "address" and _different(text):
        return block, "second_address"
    return block, None


def _different(text: str) -> bool:
    """Whether the words ask for the address used only when it is not the same as the first."""
    rule = next((v.get("if_different") for v in (section("address") or {}).get("variants") or [] if v.get("if_different")), None) or {}
    return any(w in text.lower() for w in rule.get("words") or [])


_BEFORE = re.compile(r"\b(?:for|of)\s+(?:(?:an?|the|their|your|each|one)\s+)?$", re.I)
_PRONOUN = re.compile(r"\b(their|them|they|his|her|that person)\b", re.I)
_RESPONDENTS = re.compile(r"\b(applicants?|participants?|registrants?|respondents?|volunteers?|members?|students?|campers?|clients?|attendees?|"
                          r"guests?|people|everyone|visitors?|donors?)\b", re.I)


_LIST_OPENS = re.compile(r"\s*(?:'s\b|:|\bwith\b|\bincluding\b|\bincl\.?|[-\u2013]\s)\s*(?:(?:an?|the|their|his|her)\s+)?", re.I)
_DETAIL = re.compile(r"\s*(?:(?:and|or|plus|an?|the|their|his|her|full|first|last|home|street|mobile|cell|work|day|evening|best)\s+)*"
                     r"(?:names?|e-?mails?|(?:tele)?phones?|mobile|cell|address(?:es)?|relationships?|numbers?|date of birth|birthdays?|age)"
                     r"(?:\s+(?:address(?:es)?|numbers?|to \w+(?: \w+)?))*\s*(?:,|/|&|\band\b|\bor\b|$|(?=[.;!?]))", re.I)


def _their_list(rest: str) -> int:
    """How much of the words after a person's section name lists that person's details: all of a bracket, else each item in a row
    after "with" or ":" that is a detail of a person. A comma right after the name starts the next section instead."""
    bracket = re.match(r"\s*\([^)]*\)", rest)
    if bracket:
        return bracket.end()
    opens = _LIST_OPENS.match(rest)
    at = opens.end() if opens else 0
    while opens and at < len(rest) and (item := _DETAIL.match(rest, at)):
        at = item.end()
    return at


def _said_of(pattern_id: str, text: str) -> str:
    """The words of a request that are about another person's section: from its name to the next section's, or the sentence's
    end; the list right before "for the emergency contact"; and the next sentences that say "their" and name nobody else. "Name,
    email, phone, an emergency contact": the email is the respondent's own (issue 729)."""
    if pattern_id not in _OF_THEIR_OWN:
        return text
    said = dict(ASKED_AS)
    others = [words for pid, words in ASKED_AS if pid not in (pattern_id, "contact")]
    out = []
    for m in said[pattern_id].finditer(text):
        before, rest = text[:m.start()], text[m.end():]
        start = m.start()
        if _BEFORE.search(before):  # "email and phone for the emergency contact": that one list, from its sentence's start or its own "a"
            start = max((b.end() for b in re.finditer(r"[.;:!?](?:\s+|$)|,\s*(?:and\s+)?(?=an?\s)", before)), default=0)
        parts_ = re.split(r"(?<=[.;!?])\s+", rest)
        listed = _their_list(parts_[0])  # what is listed for the person is theirs, an address among it too
        ends = [listed + n.start() for words in others for n in [words.search(parts_[0][listed:])] if n]
        ends += [listed + n.start() for n in [_RESPONDENTS.search(parts_[0][listed:])] if n and listed]  # "and the participant's email"
        out.append(text[start:m.end()] + parts_[0][:min(ends, default=len(parts_[0]))])
        for sentence in parts_[1:]:
            if not _PRONOUN.search(sentence) or _RESPONDENTS.search(sentence) or any(w.search(sentence) for w in others):
                break
            out.append(sentence)
    return " ".join(out) or text


# What a list of the participant's details asks, in the block's own words; an age is asked as an age, never as a birthdate (issue 741)
_THEIR_PARTS = ((("First name", "Last name"), re.compile(r"(?<!first )(?<!last )(?<!given )(?<!family )(?<!preferred )(?<!nick)(?<!nick )(?<!school )(?<!middle )(?<!teacher )(?<!'s )(?<!\u2019s )\bnames?\b|\bfirst and last names?\b", re.I)),
                (("First name",), re.compile(r"\b(first|given) names?\b", re.I)), (("Last name",), re.compile(r"\b(last|family) names?\b|\bsurnames?\b", re.I)),
                (("Date of birth",), re.compile(r"\bdates? of birth\b|\bbirth ?(dates?|days?)\b|\bdob\b", re.I)), (("Grade",), re.compile(r"\bgrade\b", re.I)),
                (("Age",), re.compile(r"\bages?\b(?!\s+(?:groups?|range|limits?|\d|over|under|between|from))", re.I)))
_THEIRS_OPENS = re.compile(r"\s*(?:['\u2019]s\b|['\u2019](?=\s)|:|\()", re.I)
_THEIR_WHOLE = re.compile(r"\b(details|info(rmation)?)\b", re.I)
_THEIRS_ENDS = re.compile(r"[.;!?)](?=\s|$)|\n|\b(?:parents?|guardians?|emergency|references?|referees?|spouses?|doctors?|physicians?|relationship)\b", re.I)


def _listed_of_them(description: str) -> list[str]:
    """The details a description lists for who takes part ("the camper's age only", "name and age of the camper"), each once; [] when it
    lists none, or asks for their details as a whole."""
    out: list = []
    for m in _TAKES_PART.finditer(description):
        before, rest = re.split(r"[.;:!?\n]\s*|,\s*(?:and\s+)?(?=(?:an?|the|their)\s)", description[:m.start()])[-1], description[m.end():]
        opens, back = _THEIRS_OPENS.match(rest), _BEFORE.search(before)
        said = re.split(_THEIRS_ENDS, rest[opens.end():], maxsplit=1)[0] if opens else before[:back.start()] if back else ""
        if _THEIR_WHOLE.search(said):
            return []
        out += [label for labels, words in _THEIR_PARTS if words.search(said) for label in labels if label not in out]
    return out


def asked_parts(pattern_id: str, description: str, variant: str | None = None) -> tuple[list[str], list[str]]:
    """(the parts the description asks, the parts it leaves to a suggestion) of one asked common section. The request decides
    content (issue 465: "which days they can come" drew "Times of day" too): when the description names some of a
    section's parts by their own words, only those are asked and the others are offered. A section about a person (one
    with a name part) and one whose parts are not named keep every part: "an emergency contact" asks the whole contact.
    A person's part the common section marks optional is not that whole: it is offered unless the description names it
    (issue 474: "an emergency contact" drew an Email nobody asked for). A repeated person keeps the whole row (brief-mode
    step 4: references are their four parts)."""
    if variant == "participant":  # the parts the words list for them; the whole person, and the grade when it is asked, when they list none
        block, named = [str(p["label"]) for p in parts(pattern_id, variant)], _listed_of_them(str(description or ""))
        kept = [*(x for x in block if x in named), *(x for x in named if x not in block)] if named else [
            str(p["label"]) for p in parts(pattern_id, variant) if p.get("required")]
        kept += [x for x in block if x == "Grade" and x not in kept and re.search(r"\bgrade\b", str(description or ""), re.I)]
        return sorted(kept, key=lambda x: block.index(x) if x in block else len(block)), [x for x in block if x not in kept]
    shape = parts(pattern_id)
    labels = [str(f.get("label") or "") for f in shape]
    said = set(WORD.findall(_said_of(pattern_id, str(description or "")).lower()))

    def names(label: str) -> bool:
        return bool({w for w in _words(label) if len(w) > 2 and w not in GENERIC} & said)

    if is_title(pattern_id, description) and pattern_id not in PEOPLE:
        return labels, []  # "Food and access" is the whole section, though "access" is also a part's word
    if pattern_id == "consents":  # the word "consent" is in both labels and names neither: the pictures are asked by their own words
        kinds = consents_asked(description)
        kept = [str(f.get("label") or "") for f in shape
                if ("photo" in kinds if f["field"] == CONSENT_FIELDS["photo"] else kinds & {"agree", "waiver"})]
        return kept, [label for label in labels if label not in kept]
    if any(f.get("control") == "Address" for f in shape):
        return labels, []  # an address block: one whole, its parts never asked one by one
    if any(part_of(label) in ("first", "last", "name") for label in labels):  # a person: the whole of them
        if (section(pattern_id) or {}).get("repeat"):
            return labels, []
        kept = [str(f.get("label") or "") for f in shape if f.get("required") or names(str(f.get("label") or ""))]
        return _with_gates(shape, kept)
    named = [label for label in labels if names(label)]
    if not named:
        return labels, []
    return _with_gates(shape, named)


# --- A section said by its common section's name (issue 719): the short form a chat types, and the full one drawn and built ---
#
#   {"common_section": "emergency_contact", "Header_Title__c": "Who to call",
#    "differences": {"labels": {"Phone": "Best phone"}, "without": ["Email"], "add": [{"at": 4, "question": {...}}]}}
#
# `labels`, `without` and every name under `changes` name a part by the catalog's own label. `changes` is {property: {part:
# value}} for anything else of a part that differs (its source_id, its required mark); `lacks` is {property: [parts]} for a
# property the part does not have here; `order` is the parts' order when it is not the catalog's; `omit` is a default of the section
# it goes without. Every other key of the section is said as it is.
PLACED = "submission: the common section's packaged field"


def _whole(pattern_id: str, variant: str | None, original: bool, packaged: dict | None) -> tuple[dict, dict]:
    """(the section's own defaults, {part's label: its question}) as the draw and the build use them. The original look gets
    no title or subtitle of the run's own: its words are the source's."""
    shape = section(pattern_id)
    if shape is None:
        raise ValueError(f"{pattern_id!r} is not a common section: {', '.join(s['id'] for s in sections())}")
    own = next((v for v in shape.get("variants") or [] if v.get("id") == variant), None) if variant else {}
    if own is None:
        raise ValueError(f"{pattern_id} has no variant {variant!r}")
    head = {"common_section": pattern_id, **({"common_variant": variant} if variant else {})}
    if not original:
        head["Header_Title__c"] = own.get("title") or shape.get("title")
        line = subtitle(pattern_id, variant)
        if line:
            head["Header_Subtitle__c"] = line
    if shape.get("repeat"):
        head["component_type"] = "Repeater"
    if own.get("if_different"):
        head["condition"] = {"label": f"{own['title']} is the same", "object": "Form_Submission__c", "type": "AND", **_named(own["if_different"]["section_rule"])}
    questions = {}
    for p in whole_parts(pattern_id, variant):
        name = p["field"]
        if variant == "second_address" and name != "Id":
            name = "Mailing_" + name
        q = {"label": p["label"], "object": "Form_Submission__c", "field": api_name(name), "control": p["control"], "variant": p["variant"],
             "widths": list(p["widths"]), "required": bool(p.get("required")), "status": "supported", "placement": PLACED}
        if _NOT_PACKAGED.match(name):
            q.update(new_field=True, status="verify", placement=f"submission: {'a new field, the package has none for it' if name == 'Grade__c' else 'the guardian’s own field, new by design'}")
        values = (packaged or {}).get(name.lower(), {}).get("values") if p["control"] in ("Picklist", "MultiPicklist") else None
        values = values or p.get("options")
        if values:
            q["options"] = [{"label": v, "value": v} for v in values]
        q.update({key: _named(p[key]) for key in RULE_KEYS if p.get(key)})
        questions[p["label"]] = q
    return head, questions


def _named(rule: dict) -> dict:
    """A catalog rule with its fields as the org names them."""
    return {**rule, "conditions": [{**c, "field": api_name(c["field"])} for c in rule["conditions"]]}


def ungated(fields: list) -> None:
    """A question whose rule reads a part this section does not ask shows always, and is not required: the mark was the rule's."""
    held = {f.get("field") for f in fields}
    for f in fields:
        for key in RULE_KEYS:
            if any(c["field"] not in held for c in (f.get(key) or {}).get("conditions") or []):
                f.pop(key)
                f["required"] = False


def switch_question(pattern_id: str, variant: str | None) -> dict | None:
    """The question a variant's own section rule reads ("Mailing address is the same as ..."), asked just before the section
    (issue 476, Q54); None when the section needs none. Its label's <Second> and <first> are the two addresses' names."""
    own = next((v for v in (section(pattern_id) or {}).get("variants") or [] if v.get("id") == variant), {})
    asked = (own.get("if_different") or {}).get("question")
    return {**asked, "object": "Form_Submission__c", "field": api_name(asked["field"]), "widths": [12, 12, 12]} if asked else None


def like(label: str, parts) -> bool:
    """Whether a name that is no part may be one of them misspelled or shortened: "Emial", "Phone number"."""
    words = lambda x: set(re.findall(r"\w{3,}", str(x).casefold()))  # noqa: E731
    return any(words(label) & words(x) or difflib.SequenceMatcher(None, str(label).casefold(), str(x).casefold()).ratio() > 0.6 for x in parts)


def expand(short: dict, original: bool = False, packaged: dict | None = None) -> dict:
    """The full section a short one stands for. A section that lists its own fields, or names no common section, comes back as
    it is. Every show rule of the pattern comes with it; the question a section's own rule reads is the caller's to ask just
    before it (switch_question). `original`: the look (originallook.is_original). `packaged`: the package's fields with their values
    (form-design's fieldfit.packaged()), so a packaged picklist brings its choices. ValueError names what does not fit."""
    if not short.get("common_section") or "fields" in short:
        return copy.deepcopy(short)
    said = short.get("differences") or {}
    unknown = set(said) - {"labels", "without", "changes", "lacks", "order", "add", "omit"}
    if unknown:
        raise ValueError(f"differences: {', '.join(sorted(unknown))} is not one of labels, without, changes, lacks, order, add, omit")
    head, questions = _whole(short["common_section"], short.get("common_variant"), original, packaged)

    dropped = said.get("without") or []
    ungated([q for label, q in questions.items() if label not in dropped])

    def part(label: str) -> dict:
        if label not in questions:
            raise ValueError(f"{short['common_section']} has no part {label!r}; its parts: {', '.join(questions)}")
        return questions[label]
    for label, words in (said.get("labels") or {}).items():
        part(label)["label"] = words
    for key, values in (said.get("changes") or {}).items():
        for label, value in values.items():
            part(label)[key] = copy.deepcopy(value)
    for key, labels in (said.get("lacks") or {}).items():
        for label in labels:
            part(label).pop(key, None)
    gone = [x for x in said.get("without") or [] if x in questions or like(x, questions)]  # what the section never asks is left out already; a part misspelled still stops (issue 779)
    for label in [*gone, *(said.get("order") or [])]:
        part(label)
    kept = [label for label in said.get("order") or questions if label not in gone]
    fields = [questions[label] for label in kept]
    for more in sorted(said.get("add") or [], key=lambda m: m.get("at", len(fields) + 999)):
        fields.insert(more.get("at", len(fields)), copy.deepcopy(more["question"]))
    full = {**head, **{k: copy.deepcopy(v) for k, v in short.items() if k != "differences"}, "fields": fields}
    for key in said.get("omit") or []:
        full.pop(key, None)
    return full


def reduce(full: dict, original: bool = False, packaged: dict | None = None) -> dict:
    """The short form of a full section that is a common section, so that expand(reduce(section)) is the section, field for
    field; the section as it is when it carries no mark (commonshape.mark) or shares no field with its common section.
    Give expand the same `original` and `packaged`."""
    if not full.get("common_section") or not full.get("fields"):
        return copy.deepcopy(full)
    head, questions = _whole(full["common_section"], full.get("common_variant"), original, packaged)
    by_field = {q["field"]: label for label, q in questions.items()}
    order, labels, changes, lacks, add = [], {}, {}, {}, []
    here = {f.get("field") for f in full["fields"]}
    ungated([q for q in questions.values() if q["field"] in here])  # as expand reads the parts it is told to leave out
    for at, field in enumerate(full["fields"]):
        label = by_field.get(field.get("field"))
        if label is None or label in order:
            add.append({"at": at, "question": copy.deepcopy(field)})
            continue
        order.append(label)
        base = questions[label]
        for key, value in field.items():
            if key == "label" and value != base["label"]:
                labels[label] = value
            elif key not in base or json.dumps(base[key], sort_keys=True) != json.dumps(value, sort_keys=True):
                changes.setdefault(key, {})[label] = copy.deepcopy(value)
        for key in base:
            if key not in field:
                lacks.setdefault(key, []).append(label)
    if not order:
        return copy.deepcopy(full)
    without = [label for label in questions if label not in order]
    said = {"labels": labels, "without": without, "changes": changes, "lacks": lacks, "add": add,
            "order": order if order != [label for label in questions if label in order] else [], "omit": [k for k in head if k not in full]}
    short = {k: copy.deepcopy(v) for k, v in full.items() if k != "fields" and (k in ("common_section", "common_variant") or k not in head or head[k] != v)}
    said = {k: v for k, v in said.items() if v}
    return {**short, **({"differences": said} if said else {})}


# What the form is for, said in a description: a kind of form a person fills in on their own (ftk-start open-approach.md,
# 1: "An application, registration or sign-up they fill in on their own")
USE_WORDS = re.compile(r"\b(applications?|apply|registrations?|register|sign[- ]?ups?|enrol(l)?(ment)?s?|intakes?|surveys?|"
                       r"questionnaires?|feedback|requests?|nominations?|referrals?|waivers?|consents?|donations?|rsvps?|"
                       r"evaluations?|check[- ]?ins?|bookings?|orders?|reports?)\b", re.I)
# How it is used, still open: a flow named as the vehicle ("a screen flow for sign-ups", open-approach.md, 2)
FLOW_WORDS = re.compile(r"\b(screen )?flow\b(?!\s*tool\s*kit)", re.I)
CLEAR = ("Clear request: draw now. The description says what the form is for and what it asks, so this reply asks nothing "
         "before the canvas: never where or how it is filled in (online or printable, Salesforce or paper), never who fills it "
         "in. Every gap is a default listed with the draft (ftk-start step 2, Clear; asking.md, Draft first).")
OPEN = ("Open request: what the form is for, or how people use it, is not said. Ask the one question of ftk-start's "
        "references/open-approach.md, nothing beside it, and end the turn.")


def first_reply(description: str) -> str:
    """The first reply's decision for a plain description, printed so the chat follows it rather than re-deciding it: the
    same description asked "online in Salesforce or printable?" in one run and drew in the next (issue 477)."""
    text = str(description or "")
    if FLOW_WORDS.search(text):
        return OPEN
    return CLEAR if USE_WORDS.search(text) else OPEN  # a purpose alone ("for our food pantry") leaves the use open


# Q55 (issue 476): a description that asks for contact details asks for the address too (the common Contact section)
CONTACT_DETAILS = re.compile(r"\bcontact\s+(details|information|info)\b", re.I)
# Q54: "a home address and a mailing address if different": two addresses, the second used only when it is different
SECOND_ADDRESS = re.compile(r"\b(?:(\w+)\s+)?address\b[^.;:]*?\b(?:and|plus|with)\s+(?:an?\s+|their\s+|a\s+separate\s+)?(\w+)\s+"
                            r"address\b[^.;:,]*?\(?\s*\bif\s+(?:it\s+is\s+|it's\s+)?(?:different|not\s+the\s+same)\b", re.I)
NOT_A_NAME = {"an", "a", "the", "their", "your", "and", "with", "plus", "details", "contact"}


def address_entries(description: str) -> list[dict]:
    """The address sections a description asks (brief mode), in order: none, one, or two when it asks a second address
    only when different ("home address and a mailing address if different"). The second's first part is the one plain
    question between them, "<Mailing address> is the same as <home address>": form-design's second-address pattern turns
    it into the package's switch, hides the second address's section when it is ticked, and saves it to no record."""
    shape = section("address") or {}
    # The parts asked, the street first: the row ("Address", on Id) is the component itself, never a question of its own
    parts_ = [str(f.get("label") or "") for f in shape.get("fields") or [] if f.get("field") != "Id"]
    found = SECOND_ADDRESS.search(str(description or ""))
    if not found:
        return [{"pattern": "address", "title": shape.get("title") or "Address", "parts": parts_}]
    first = (found.group(1) or "").lower()
    first = f"{first.capitalize()} address" if first and first not in NOT_A_NAME else "Address"
    second = f"{found.group(2).capitalize()} address"
    question = f"{second} is the same as {first[:1].lower() + first[1:]}"
    return [{"pattern": "address", "title": first, "parts": parts_},
            {"pattern": "address", "variant": "second_address", "title": f"{second} (if different)", "parts": [question, *parts_],
             "switch": question}]


_DETAILS_OF = re.compile(r"(?:'s|\u2019s)\s+(?:(?:first|full|last)\s+)?(names?|details|info\w*|age|grade|birth\w*|date of birth)\b", re.I)


def asked_participant(description: str) -> str | None:
    """The word for who takes part when a description asks about them ("the camper's name, date of birth and grade"), as a title."""
    description = str(description or "")
    for m in _TAKES_PART.finditer(description):
        if _DETAILS_OF.match(description[m.end():]):
            return re.sub(r"s$", "", m.group(1)).capitalize()
    return None


_ANCHORS = re.compile(r"\b(parents?|guardians?|emergency|references?|referees?|spouses?|partners?|household|family members?|witness(?:es)?)\b", re.I)
_RELATED = re.compile(r"\brelation(?:ship)?s?\b(?:\s+(?:to|with)\s+(?:(?:the|their|your|each)\s+)?\w+)?", re.I)


def _own_words(part: str, description: str) -> bool:
    """Whether the description asks this part of the parent, in words of its own: "parent contact details and relationship to participant".
    A relationship is asked of the person named last before it (an emergency contact's stays theirs); after the child, it is the parent's."""
    if part_of(part) != "relationship":
        return bool({w for w in _words(part) if len(w) > 2 and w not in GENERIC} & set(WORD.findall(description.lower())))
    for m in _RELATED.finditer(description):
        before = [x for x in _ANCHORS.finditer(description[:m.start()])]
        if before and before[-1].group(1).lower().startswith(("parent", "guardian")):
            return True
        if not before and re.search(r"\b(parents?|guardians?)\b", description[m.end():], re.I):
            return True  # "the child's name, relationship to the child, parent email"
    return False


def _with_participant(entries: list, title: str, description: str) -> list:
    """The asked sections with who takes part in one of their own (issue 741: the camper was no common section). A parent who fills in
    the form for them is the respondent: one section on the respondent's fields, never a second person beside About you."""
    kept, left = asked_parts("second_person", description, "participant")
    theirs = {"pattern": "second_person", "variant": "participant", "title": title, "parts": kept, "common": ["second_person participant"],
              **({"more_parts": left} if left else {})}
    if extra := [p for p in kept if p not in {str(x["label"]) for x in parts("second_person", "participant")}]:
        theirs["added"] = extra
    parent = next((e for e in entries if e["pattern"] == "second_person"), None)
    own = next((e for e in entries if e["pattern"] == "contact"), None)
    if parent and own:
        own["title"] = parent["title"]
        # What the description asks of the parent and the Contact block does not have is a question of its own beside it, never lost
        own["parts"] += [p for p in own.get("more_parts") or [] if p in parent["parts"] and _own_words(p, description)]
        own["more_parts"] = [p for p in own.get("more_parts") or [] if p not in own["parts"]]
        block = {str(p["label"]) for p in parts("contact")}
        extra = [p for p in [*parent["parts"], *(parent.get("more_parts") or [])] if p not in block and _own_words(p, description)]
        if extra:
            own["parts"] += extra
            own["added"] = extra
        if not own["more_parts"]:
            del own["more_parts"]
        entries = [own if e is parent else e for e in entries if e is not own]
        parent = own
    first = parent or own
    at = entries.index(first) + 1 if first else 0
    return [*entries[:at], theirs, *entries[at:]]


CAPTURE_TYPES = ("text", "textarea", "email", "phone", "number", "currency", "date", "select", "radio", "checkboxes", "checkbox", "yesno", "signature", "file")  # the manual reader's words for them


def capture_command(entries: list) -> str:
    """The one command after this one, with the capture it takes: each section asked for is in it by its common name, and a page of their own questions shows its shape (issue 828)."""
    first_pass = pathlib.Path(__file__).resolve().parents[2] / "skills" / "form-design" / "scripts" / "first_pass.py"
    named = []
    for e in entries:
        lines = e.get("common") or [" ".join(filter(None, (e["pattern"], e.get("variant"))))]
        differs = {"without": e["more_parts"]} if e.get("more_parts") and e["pattern"] != "consents" else {}  # a consent is a page of its own, whole
        named += [{"common": name, **differs, **({"fields": [{"label": x, "type": "number" if x == "Age" else "<its type>", "required": True} for x in e["added"]]} if e.get("added") else {})} for name in lines]
    own = {"name": "<the page's title>", "fields": [{"label": "<its words>", "type": "<%s>" % " | ".join(CAPTURE_TYPES), "required": True}]}
    capture = {"platform": "brief", "form_name": "<the form's name>", "description": "<their words, whole>", "coverage": {"conditions": "none_exist"}, "pages": [*named, own]}
    names = [s["id"] for s in sections()]
    return ("Fill in each < > and run it. The last page is the shape of a section of their own questions: once for each, in its order, or left out; it can have "
            "\"intro\": \"<text>\", \"show_when\": \"Date of birth::under 18\" and \"repeat\": true too, and a question \"options\": [\"A\", \"B\"] and \"help\". A common one can take "
            "\"without\": [\"<a part>\"], \"labels\": {\"<a part>\": \"<their word>\"} and \"fields\" added to it; the common ones are %s.\n"
            "python3 %s _forms/brief-<short-name> --capture - <<'CAPTURE'\n%s\nCAPTURE" % (", ".join(names), first_pass, json.dumps(capture, ensure_ascii=False)))


def brief_start(description: str, person_words: str = "") -> dict:
    """Where a chat starts for a plain description (ftk-start brief mode): {"first_reply": draw now, or the one open
    question (first_reply); "asked": the common sections the description
    names, in its order, each with the parts it asks ("more_parts": the section's other parts, only suggested; "added": those the
    common section does not have, each a question of its own beside it);
    "suggested": the nearest common form's other sections, offered in the one closing ask and added only on a yes;
    "nearest": that form's title; "ask": the closing ask's line, or ""; "contact_records": the other-people decision
    (record_plan) when an emergency contact or references are asked; "starter": the package's starter template the
    description names (starter_template), only when it names one}."""
    near = nearest_forms(description, 1)
    asked = asked_sections(description)
    suggested = [p for p in (near[0]["suggested"] if near else []) if p not in asked]
    if CONTACT_DETAILS.search(str(description or "")) and "address" not in asked:
        at = asked.index("contact") + 1 if "contact" in asked else 0
        asked.insert(at, "address")  # contact details include the address (Q55), right after the person's own
    suggested = [p for p in suggested if p not in asked]
    entries, more = [], []
    for p in asked:
        if p == "address":  # one Address block, or two with the second used only when different (Q54)
            entries += address_entries(description)
            continue
        kept, left = asked_parts(p, description)
        kinds = consents_asked(description) if p == "consents" else set()
        if "waiver" in kinds:  # it saves on a field of its own, never on "I agree"
            kept = [*(x for x in kept if x != "I agree" or "agree" in kinds), WAIVER_PART["label"]]
        lines = [f"consents {kind}" for kind in CONSENT_TITLES if kind in kinds]  # each consent as the capture and the spec name it
        entries.append({"pattern": p, "title": (section(p) or {}).get("title"), "parts": kept, **({"common": lines} if lines else {}),
                        **({"more_parts": left} if left else {})})
        more += [f"{label} (in {(section(p) or {}).get('title') or p})" for label in left]
    camper = asked_participant(description)
    if camper:
        entries = _with_participant(entries, camper, str(description))
        suggested = [p for p in suggested if p != "contact"]  # the parent is the one who fills it in
        more = [f"{label} (in {e['title']})" for e in entries for label in e.get("more_parts") or []]
    offered = [str((section(p) or {}).get("title") or p) for p in suggested] + more
    out = {"first_reply": first_reply(description), "version_line": siblings.version_line(), "asked": entries,
           "suggested": [{"pattern": p, "title": (section(p) or {}).get("title")} for p in suggested],
           "nearest": near[0]["title"] if near else None,
           "ask": ("Forms like this often also have: " + ", ".join(offered)
                   + ". Want any of them? Each is added only if you say yes.") if offered else ""}
    starter = starter_template(description)
    if starter:
        out["starter"] = starter
    out["next"] = capture_command(entries)
    people = [p for p in asked if p in OTHER_PEOPLE]
    if people:
        out["contact_records"] = record_plan(people, person_words=" ".join([description, person_words]))
    return out


# --- The common shape of another person's details: an emergency contact on Contact 2, references as one Repeater -------

# What a question asks of a person, first match wins; a pattern's own parts are read with the same words
PART_WORDS = (("first", r"\b(first|given)\b"), ("last", r"\b(last|sur|family)\s*name\b|\bsurname\b"),
              ("how", r"\bhow\b.*\bknow|\bknown\b|\bcapacity\b"), ("relationship", r"\brelation(ship)?\b"),
              ("phone", r"\b(phone|cell|mobile|telephone|tel)\b"), ("email", r"\be-?mail\b"),
              # an organization's name is never the person's: a reference's employer took the reference's own name (issue 666)
              ("name", r"^(?!.*\b(?:organi[sz]ation|company|business|agency|employer)\b).*\bname\b"))
OTHER_PEOPLE = ("emergency_contact", "references")
COPY = re.compile(r"(?:#\s*|\b)([1-9])\b|\b(first|second|third|fourth|fifth)\s+(?=refer)", re.I)
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}


def part_of(label) -> str | None:
    """What one question asks of a person: first, last, name, relationship, how (they know you), phone or email; or None."""
    text = str(label or "").lower()
    return next((part for part, words in PART_WORDS if re.search(words, text)), None)


def assign_parts(pattern_id: str, labels: list) -> list[list[dict]]:
    """For each question of a common section (by its label, in order), the pattern's parts it is asked on: [] keeps it
    as asked (a question the pattern has no part for stays the source's own), one part, or two for a single Name line
    split into the pattern's First and Last name. Each part is used once; the source keeps its questions and order."""
    by_part: dict = {}
    for f in parts(pattern_id):
        by_part.setdefault(part_of(f.get("label")), f)
    if "how" in by_part:  # references: "relationship" is how they know you
        by_part.setdefault("relationship", by_part["how"])
    used: set = set()
    out: list = [[] for _ in labels]
    ranked = []
    for i, label in enumerate(labels):  # the plainest words for a part first, then the first asked (issue 719)
        part = part_of(label)
        plain = evidence(pattern_id, part, {"label": label}) if part in _ASKS else 0
        if part and (plain or not _another(pattern_id, label)):
            ranked.append((-plain, i, part))
    for _, i, part in sorted(ranked):
        if part == "name" and "name" not in by_part and {"first", "last"} <= set(by_part):
            chosen = [by_part["first"], by_part["last"]]
        else:
            chosen = [by_part[part]] if part in by_part else []
        out[i] = [f for f in chosen if f["field"] not in used]
        used |= {f["field"] for f in out[i]}
    return out


_ANOTHER_NAME = re.compile(r"\b(maiden|preferred|nick\w*|former|birth)\b", re.I)


def _another(pattern_id: str, label) -> bool:
    """Whether a question's words name someone or something other than this section's person ("Doctor's phone")."""
    rest = EVIDENCE[pattern_id]["about"].sub(" ", str(label or "")) if EVIDENCE[pattern_id].get("about") else str(label or "")
    return bool(_SOMEONE_ELSE.search(rest) or _NOT_A_PERSON.search(rest) or _ANOTHER_NAME.search(rest))


def copies(labels: list) -> list[list[int]]:
    """The numbered copies of one block ("Reference 1 Name", "Reference 1 Phone", "Reference 2 Name", ...) as lists of
    question indexes, one per copy, in order; one list holding every question when nothing is numbered. A block asked
    twice with no numbers ("Name", "Phone", "Name", "Phone") is two copies too."""
    numbers = []
    for label in labels:
        m = COPY.search(str(label or ""))
        numbers.append(int(m.group(1)) if m and m.group(1) else ORDINALS.get((m.group(2) or "").lower()) if m else None)
    if any(n is not None for n in numbers):
        groups: dict = {}
        last = min(n for n in numbers if n is not None)
        for i, n in enumerate(numbers):
            last = n if n is not None else last
            groups.setdefault(last, []).append(i)
        return [groups[k] for k in sorted(groups)]
    out, seen = [[]], set()
    for i, label in enumerate(labels):
        key = str(label or "").strip().lower()
        if key in seen:
            out.append([])
            seen = set()
        seen.add(key)
        out[-1].append(i)
    return out


COUNT_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def asked_count(pattern_id: str, text) -> int | None:
    """How many of a common section's people the person's words ask for ("two references", "3 referees"), or None."""
    words = (section(pattern_id) or {}).get("title_words") or []
    if not words or not text:
        return None
    found = re.search(r"\b(\d{1,2}|" + "|".join(COUNT_WORDS) + r")\s+(?:[a-z]+\s+){0,2}?(?:" + "|".join(map(re.escape, words))
                      + r")s?\b", str(text).lower())
    if not found:
        return None
    n = found.group(1)
    return int(n) if n.isdigit() else COUNT_WORDS[n]


def row_label(label) -> str:
    """A numbered copy's question as one row asks it: "Reference 1 Name" is "Reference Name"."""
    return re.sub(r"\s{2,}", " ", COPY.sub("", str(label or ""))).strip(" :-#") or str(label or "")


# --- Contact records or answers on the submission: decided at the build, never on the canvas (Q52) ---------------------

CONTACTS = re.compile(r"\b(we|staff|someone|i)\s+((will|may|might|would|usually|always)\s+)?(call|phone|contact|reach|check)\w*"
                      r"\s+((out\s+to|with|your|their|the|all|each|every)\s+)*references?\b|"
                      r"\b(as|into|create|make)\s+(\w+\s+){0,2}contact\s+records?\b|\bas\s+contacts\b", re.I)
ANSWERS = re.compile(r"\b(just|only)\s+for\s+(our|the)\s+records\b|\bfor\s+our\s+records\b|"
                     r"\b(keep|stay|leave)\w*\s+(them\s+|it\s+)?(as\s+)?(answers|on\s+the\s+submission)\b|\bno\s+contact\s+records?\b", re.I)
RECORD_QUESTION = ("Should the emergency contact and references become Contact records in Salesforce, or stay as answers "
                   "on the submission for your reports? A. Stay as answers on the submission (recommended) B. Contact records")


def record_choice(text) -> str | None:
    """"contacts" or "answers" when the words say which ("we call references", "just for our records"); else None."""
    text = str(text or "")
    if ANSWERS.search(text):
        return "answers"
    return "contacts" if CONTACTS.search(text) else None


def record_plan(sections_: list, source_text: str = "", person_words: str = "") -> dict:
    """plan.contact_records for a form with an emergency contact or references: the canvas draws the common shape either
    way; only the build decides whether they become Contact records. The person's words win, then the source's; with
    neither, the default (answers on the submission) is taken and `ask_at_build` holds the one question build-template
    asks at the build yes. new-mapping-flow plans Contact records only for "contacts"."""
    said = record_choice(person_words)
    by = "the person" if said else None
    if said is None:
        said = record_choice(source_text)
        by = "the source" if said else None
    out = {"sections": [p for p in OTHER_PEOPLE if p in sections_], "choice": said or "answers", "said_by": by or "default"}
    if by is None:
        out["ask_at_build"] = RECORD_QUESTION
    return out


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    brief = bool(args) and args[0] == "--brief"
    args = args[1:] if brief else args
    if not args:
        print("usage: patterns.py [--brief] <a short description of the form>")
        return 2
    if folder() is None:
        print("patterns: the design system's patterns/ folder was not found (set %s)" % ENV, file=sys.stderr)
        return 1
    found = brief_start(" ".join(args)) if brief else nearest_forms(" ".join(args))
    print(json.dumps(found, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
