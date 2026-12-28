#!/usr/bin/env python3
"""The meaning check: before any field is created, is there one that already means the same thing?

    python3 fieldmeaning.py <catalog.json> --object Form_Submission__c --label "Preferred language" [--type picklist]
        [--intent "the applicant's language"] [--options "English;Spanish"] [--person 1|2] [--used <Field__c,...>] [--json]
    python3 fieldmeaning.py <catalog.json> --plan plan.json

It reads only org-catalog's catalog.json. Candidates come from three places, in this order: the object's standard fields
(a Status or Stage question is the standard Status or StageName field), the packaged Flow Tool Kit fields, and the org's
own custom fields, matched on label, API name and (when the catalog read it) description words.

Answers, and exit codes:

    reuse    4  a field means the same and can hold the answer: use it, and say which and why
    slot     8  no field means it, but a packaged answer slot of the right type (Yes/No Question, Text Question) holds it
    choose   7  fields that may mean the same: use one, or say why each does not fit, before creating a field
    none     0  nothing means the same: a new field is right
    unknown  6  the object's fields were not read, so nothing was checked

Contact1_ and Contact2_ fields are two different people, never duplicates of each other: the check answers with the
right person's field (the applicant is Contact1). The field types are read; a picklist's values are not, so a picklist
answer says to check them (a missing value is added to the field, it is not a reason for a new one).

--plan checks every field the plan proposes (new_field: true). Each candidate must be answered on the question itself,
"meaning_check": {"rejected": [{"field": "FlowToolKit__Quantity__c", "why": "wrong type: ..."}]}; one that is not is an
error, and the exit code is 1.

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

N = "FlowToolKit__"
PACKAGE_OBJECTS = {"Form_Submission__c", "Form_Template__c", "Form_Template_Page__c", "Form_Template_Page_Section__c", "Form_Component__c",
                   "Form_Submission_Stage__c", "Form_Submission_Answer__c"}
SUBMISSION = N + "Form_Submission__c"
CODES = {"none": 0, "reuse": 4, "unknown": 6, "choose": 7, "slot": 8}
WEAK_SHOWN = 3  # how many "may mean the same" fields are named, best first

# Fields that never hold a respondent's answer, on any object.
SYSTEM = {"Id", "IsDeleted", "OwnerId", "RecordTypeId", "CreatedById", "CreatedDate", "LastModifiedById", "LastModifiedDate",
          "SystemModstamp", "LastActivityDate", "LastViewedDate", "LastReferencedDate", "UserRecordAccessId", "MasterRecordId",
          "CurrencyIsoCode", "CleanStatus", "Jigsaw", "JigsawContactId", "PhotoUrl", "IsEmailBounced", "EmailBouncedDate",
          "EmailBouncedReason", "ConnectionReceivedDate", "ConnectionSentDate", "LastCURequestDate", "LastCUUpdateDate", "IndividualId"}
# The submission's own plumbing: a question about the same word is never stored there.
PLUMBING = {"Status__c", "Stage_Status__c", "Name__c", "Source_Id__c", "UniqueId__c", "ExternalId__c", "FormQualifiedApiName__c",
            "CampaignId__c", "ParentFormSubmissionId__c", "Parent_Form_Submission__c", "Form_Template__c", "IsPrefillTemplate__c",
            "Last_Saved_Date__c", "Submission_Date__c", "Submitted_By__c", "Tag_Internal__c", "Campaign_Member_Status__c", "Origin__c",
            "Agreement_Text__c", "Source_Text_1__c", "Source_Text_2__c", "Source_Text_3__c", "Total_Score_1__c", "Total_Score_2__c",
            "Total_Score_3__c", "Account__c", "Contact_1__c", "Contact_2__c", "Lead_1__c", "Lead_2__c", "Case__c", "Opportunity__c"}
PLUMBING_FAMILY = re.compile(r"^(?:Internal_|Conversion_)")
PERSON = re.compile(r"^(?:FlowToolKit__)?Contact([12])_")
# Scales draw their own packaged values whatever the form says, so they are never offered for a question with its own options.
SCALE = re.compile(r"^(?:Agreement|Satisfaction|Frequency|Importance|Likelihood|Confidence|Ease|Usefulness|Familiarity|"
                   r"Expectations|Change|Scale)_Question_\d+__c$|^Rating_\d+__c$")
SLOTS = {"text": "Text_Question_", "longtext": "Long_Text_Question_", "number": "Number_Question_", "yesno": "Yes_No_Question_",
         "boolean": "Boolean_Question_", "date": "Date_Question_", "url": "Url_Question_"}
ANY_SLOT = re.compile(r"^(?:Text|Long_Text|Number|Yes_No|Boolean|Date|Url)_Question_\d+__c$|^(?:Percent|File_Upload)_\d+__c$")
SLOT_NAMES = {"text": "Text Question", "longtext": "Long Text Question", "number": "Number Question", "yesno": "Yes/No Question",
              "boolean": "Boolean Question", "date": "Date Question", "url": "URL Question"}

# What a question's type can be saved in, by field family.
FITS = {"text": {"text", "textarea", "longtext", "email", "phone", "url"}, "longtext": {"longtext", "textarea", "richtext"},
        "number": {"number"}, "picklist": {"picklist"}, "multipicklist": {"multipicklist"}, "boolean": {"boolean"},
        "yesno": {"picklist", "boolean"}, "date": {"date"}, "datetime": {"datetime"}, "time": {"time"}, "email": {"email", "text"},
        "phone": {"phone", "text"}, "url": {"url", "text"}, "lookup": {"reference"}, "signature": {"richtext"}, "file": {"longtext"}}
KIND_WORDS = {"textarea": "longtext", "long text": "longtext", "currency": "number", "percent": "number", "checkbox": "boolean",
              "radio": "picklist", "select": "picklist", "multi": "multipicklist", "multiselect": "multipicklist", "yes/no": "yesno",
              "image": "signature"}
CONTROL_KIND = {"Picklist": "picklist", "MultiPicklist": "multipicklist", "Checkbox": "boolean", "TextArea": "longtext",
                "NumberInput": "number", "TextInput": "text", "SignaturePad": "signature", "FileUpload": "file"}

FILLER = set("a an the your you my our their his her its is are was be to of for in on at and or with this that these please what which "
             "who how do does did would like will can enter select choose pick any all if so we us applicant respondent person "
             "contact participant client student volunteer donor current question answer field form submission new record "
             "information info detail".split())
# A word that changes a concept's meaning, so "Marital Status" is never the record's own Status.
ABOUT = {"status": set("shift application enrollment request case registration stage opportunity deal grant lead gift donation order "
                       "membership order task project campaign".split()),
         "amount": set("donation gift grant requested request total opportunity proposed award pledge".split()),
         "how did you hear": set("about event program organization camp".split()),
         "description": set("additional other comment note anything else know share tell case program project request".split()),
         "job title": set("job".split()), "birthdate": set(), "mobile": set("phone number".split()), "language": set("preferred primary spoken home".split()),
         "total": set("adult child senior general admission event order price live running".split()),
         "quantity": set("adult child senior general admission event order many".split()),
         "close date": set("grant gift opportunity decision".split()), "organization": set("name business".split()),
         "preferred days": set("preferred available volunteer best".split()),
         # the words a photo release or an accessibility question is asked in, none of them another question (issue 674)
         "photo consent": set("i agree give grant permission consent release photo photograph picture image video media likeness use take taken may".split()),
         "accessibility": set("need accommodation require requirement request special disability any anyone group party have there anything".split()),
         "email": set("address".split()), "phone": set("number".split())}
# (concept, the words that name it, {object: fields, in order}). Every other label is matched word for word.
CONCEPTS = [
    ("status", [{"status"}, {"stage"}], {"Opportunity": ["StageName"], "Case": ["Status"], "Lead": ["Status"], "Campaign": ["Status"],
                                          "CampaignMember": ["Status"], "Task": ["Status"], "*": ["Status", "StageName"]}),
    ("close date", [{"close", "date"}, {"expected", "close"}], {"Opportunity": ["CloseDate"]}),
    ("amount", [{"amount"}], {"Opportunity": ["Amount"], SUBMISSION: ["Amount__c"]}),
    ("how did you hear", [{"hear"}, {"source", "lead"}, {"referral", "source"}],
     {"Contact": ["LeadSource"], "Lead": ["LeadSource"], "Opportunity": ["LeadSource"], SUBMISSION: ["How_Did_You_Hear__c"]}),
    ("description", [{"description"}, {"comment"}, {"note"}], {"*": ["Description"], SUBMISSION: ["Description__c"]}),
    ("birthdate", [{"birthdate"}, {"birthday"}, {"birth", "date"}, {"dob"}],
     {"Contact": ["Birthdate"], "Account": ["PersonBirthdate"], SUBMISSION: ["Contact{p}_Birthdate__c"]}),
    ("job title", [{"title"}, {"job", "title"}, {"position"}], {"Contact": ["Title"], "Lead": ["Title"], SUBMISSION: ["Contact{p}_Title__c"]}),
    ("mobile", [{"mobile"}, {"cell"}], {"Contact": ["MobilePhone"], "Lead": ["MobilePhone"], SUBMISSION: ["Contact{p}_MobilePhone__c"]}),
    ("email", [{"email"}, {"e", "mail"}], {"Contact": ["Email"], "Lead": ["Email"], "Account": ["PersonEmail"], SUBMISSION: ["Contact{p}_Email__c"]}),
    ("phone", [{"phone"}, {"telephone"}], {"Contact": ["Phone"], "Lead": ["Phone"], "Account": ["Phone"], SUBMISSION: ["Contact{p}_Phone__c"]}),
    ("language", [{"language"}], {SUBMISSION: ["Contact{p}_Preferred_Language__c"]}),
    ("organization", [{"organization"}, {"company"}, {"employer"}], {"Account": ["Name"], "Lead": ["Company"], SUBMISSION: ["Company__c"]}),
    ("photo consent", [{a, b} for a in ("photo", "photograph", "picture", "image", "video", "media", "likeness")
                       for b in ("release", "consent", "permission", "agree", "waiver")], {SUBMISSION: ["Photo_Video_Consent__c"]}),
    ("accessibility", [{"accessibility"}, {"disability", "accommodation"}, {"accessible", "need"}],
     {SUBMISSION: ["Accessibility_Needs__c", "Accessibility_Detail__c"]}),  # a checkbox, and the words: the type decides which
    ("preferred days", [{"day", "available"}, {"day", "preferred"}, {"day", "volunteer"}], {SUBMISSION: ["Preferred_Days__c"]}),
    ("total", [{"ticket", "total"}, {"order", "total"}, {"total", "cost"}, {"total", "due"}, {"total", "price"}, {"total", "amount"}],
     {SUBMISSION: ["Quantity__c", "Total_Amount__c"]}),
    ("quantity", [{"ticket"}, {"quantity"}], {SUBMISSION: ["Quantity__c"]}),
]
NOTES = {N + "Total_Amount__c": "a formula, Quantity times Amount: it shows the total and needs no saving, and it fits one price. With several "
                                "prices, say so as the reason when the total goes somewhere else",
         "Description": "the record's own free text", "StageName": "the Opportunity's own stage", "Status": "the record's own status"}


def ns(name: str | None) -> str:
    return (name or "").replace("*__", N)


def bare(name: str | None) -> str:
    return ns(name).removeprefix(N)


def plumbing(name: str | None) -> bool:
    """A field the package or Salesforce fills in by itself: never where a question's answer goes, whatever its words are. An org's own Status__c is not one."""
    full = ns(name)
    return full in SYSTEM or full.startswith(N) and bool(bare(full) in PLUMBING or PLUMBING_FAMILY.match(bare(full)))


def answer_name(name: str) -> str:
    """The API name for a question's new field, no name the package has for itself: "Name" is Name_Answer (issue 830: such a question was taken for the package's own field, and refused)."""
    return f"{name}_Answer" if f"{name}__c".casefold() in {x.casefold() for x in PLUMBING} or PLUMBING_FAMILY.match(name) else name


def canonical(obj: str | None) -> str:
    obj = ns(obj).strip()
    return N + obj if obj in PACKAGE_OBJECTS else obj


def object_key(obj: str | None) -> str:
    """An object's name as two are compared, with or without the package's prefix; none named is the Form Submission."""
    return bare(obj or SUBMISSION).lower()


def family(data_type: str | None) -> str | None:
    """A field's type from the catalog ('Text(80)', 'Formula (Currency)') as a family."""
    t = (data_type or "").lower()
    if "multi" in t:
        return "multipicklist"
    for start, name in (("picklist", "picklist"), ("checkbox", "boolean"), ("lookup", "reference"), ("master", "reference"), ("rich", "richtext"),
                        ("long text", "longtext"), ("text area", "textarea"), ("text", "text"), ("email", "email"), ("phone", "phone"),
                        ("url", "url"), ("date/time", "datetime"), ("date", "date"), ("time", "time"), ("currency", "number"),
                        ("percent", "number"), ("number", "number"), ("formula", "formula"), ("auto", "formula"), ("roll-up", "formula"),
                        ("name", "name"), ("address", "address")):
        if t.startswith(start):
            return name
    return None


def kind_of(kind: str | None, options=None) -> str | None:
    """The question's type as one of FITS' keys. A Yes or No choice is its own kind: it has its own packaged fields."""
    k = (kind or "").strip().lower()
    k = KIND_WORDS.get(k, k)
    values = {str(o.get("value", o.get("label")) if isinstance(o, dict) else o).strip().lower() for o in options or []}
    if k in ("picklist", "") and values == {"yes", "no"}:
        return "yesno"
    return k if k in FITS else None


def plan_kind(field: dict) -> str | None:
    """A plan question's type, from its control and variant."""
    control, variant = field.get("control"), field.get("variant")
    if control == "DateInput":
        return variant if variant in ("time", "datetime") else "date"
    if control == "FormattedInput":
        return variant if variant in ("email", "phone", "url") else "text"
    return kind_of(CONTROL_KIND.get(control or ""), field.get("options"))


def stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return {"children": "child", "cellphone": "cell", "dob": "dob"}.get(word, word)


def words(text: str | None) -> list[str]:
    text = re.sub(r"[’']s\b", "", re.sub(r"<[^>]+>", " ", str(text or "")).lower())
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text)]


def label_words(text: str | None) -> set[str]:
    """The words that carry a label's meaning."""
    all_words = words(re.sub(r"\bcontact\s*[12]\b", " ", str(text or ""), flags=re.I))
    kept = {w for w in all_words if w not in FILLER}
    return kept or set(all_words)


COUNTED = {w: str(n) for n, both in enumerate("one first|two second ii|three third iii|four fourth iv|five fifth|six sixth vi|seven seventh vii|eight eighth viii|nine ninth ix|ten tenth".split("|"), 1) for w in both.split()}
TURNS = set("last previous next another other current former past alternate alternative backup primary secondary main additional left right morning afternoon evening night "
            "spring summer autumn fall winter".split())


def turns(text: str | None) -> tuple:
    """Which of several answers a label is about, in its order: every number, digits or words or an ordinal, a single letter, and the words that set one apart from its twin. "Row 2" is not "Row 1",
    "Second choice" not "First choice", "Bed B" not "Bed A": two such labels are two questions, whatever else they share (issue 753). A question's own number in front ("3. Row") is none."""
    said = re.sub(r"(?i)^\s*(?:q(?:uestion)?\s*)?\d+\s*[.):]\s+", "", str(text or "").replace("_", " ")).replace("\u2019", "'")
    said = re.sub(r"(?i)\bwhich one\b|(?<=\w)'\w+", " ", said)
    found = re.findall(r"\d+(?=(?:st|nd|rd|th)\b)|\d+|[^\W\d_]+", said)
    out = []
    for n, word in enumerate(found):
        low = word.casefold()
        if word.isdigit():
            out.append(str(int(word)))
        elif low in COUNTED:
            out.append(COUNTED[low])
        elif low in TURNS or len(low) == 1 and not (low == "i" or word == "a" or word == "A" and n < len(found) - 1):
            out.append(low)
    return tuple(out)


WHO_ANSWERS = re.compile(r"\s*\((?:only |required |needed )?(?:if|when)\b[^()]*\b(?:under|over|below|above|younger|older|minor|adult)\b[^()]*\)", re.I)


LABEL_LIMIT = 40  # Salesforce's limit on a field's own label


def cut_off(question: str | None, label: str | None) -> str | None:
    """What a field's label leaves out of this question, when the label is the question cut at Salesforce's 40 characters, at a word or inside one; None when it is no such cut (issue 779)."""
    plain = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(x or "")).replace("\u2019", "'")).strip().casefold()  # noqa: E731
    asked, held = plain(question).strip(" :*"), plain(label).rstrip(" ,;:-")
    rest = asked[len(held):]
    if len(asked) <= LABEL_LIMIT or len(held.split()) < 2 or not asked.startswith(held) or not rest:
        return None
    word = re.match(r"\W*\w+", rest)
    return rest.strip() if word and len(held) + len(word[0]) > LABEL_LIMIT else None  # its next word did not fit


def cut_unsure(asked: list, label: str | None, others: list = (), heard: list = ()) -> bool:
    """Whether a label cut short may be another question's. asked: this question's words; others: the words of the form's other questions; heard: the words other forms ask the field in, where
    known, which settle it. A number past the cut can be one of a row ("... for guest 2"), and so can a second question that begins the same."""
    rest = [r for w in asked if w and (r := cut_off(w, label)) is not None]
    if not rest:
        return False
    if heard:
        said = {" ".join(words(w)) for w in heard}
        return not said & {" ".join(words(w)) for w in asked if w}
    return any(t.isdigit() for r in rest for t in turns(r)) or any(cut_off(w, label) is not None or words(w) == words(label) for w in others if w)  # a label can be whole, and be the other question's


def one_turn(question: str | None, label: str | None) -> bool:
    """Whether a field's label is about the same turn as a question. Who has to answer ("Guardian signature (if under 18)") is no turn beside a label that does not say it: the org's own
    "Guardian Signature" was called another question, and a second one proposed (issue 770). Two labels that both say it have to say the same."""
    if cut_off(question, label) is not None:
        return True  # "last year" was past the cut, so the org's own field was called another question's (issue 779); cut_unsure says when to ask
    if WHO_ANSWERS.search(str(question or "")) and not WHO_ANSWERS.search(str(label or "")):
        question = WHO_ANSWERS.sub("", str(question))
    return turns(question) == turns(label)


def name_words(name: str) -> set[str]:
    core = re.sub(r"__c$", "", PERSON.sub("", bare(name)))
    return label_words(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", core.replace("_", " ")))


PERSON_TWO = re.compile(r"\bcontact ?2\b|\bsecond (?:person|contact|parent|guardian|adult|applicant)\b|\balternate\b|\bother parent\b|"
                        r"\bemergency contact|\bspouse|\bco-?applicant|\bparent 2\b|\bguardian 2\b", re.I)


def which_person(label: str, intent: str, person=None) -> str:
    """Contact1 is the applicant unless the question says it is about the second person."""
    if person in ("1", "2", 1, 2):
        return str(person)
    return "2" if PERSON_TWO.search(f"{label} {intent}") else "1"


HOME, PEOPLE, COUNT = {"household", "family", "home", "house"}, {"people", "person", "member", "individual", "resident", "occupant"}, re.compile(r"\b(?:number|count) of\b|\bhow many\b|\btotal\b")
BESIDE = {"size", "how", "of", "in", "the", "your", "you", "our", "is", "are", "what", "there", "live", "living", "currently", "including", "include",
          "yourself", "please", "enter", "a", "at", "who", "number", "many", "total", "count"}


def household_size(label: str | None) -> bool:
    """Whether a label asks how many people the household has, and nothing narrower: "Number Of Household Members", "How many people live in
    your home?", "Family size". "How many household members are veterans?" counts something else, "Household members" asks who, and a "Family
    member number" is an account's (issue 705)."""
    line = words(label)
    said = set(line)
    return bool(said & HOME and ("size" in said or (said & PEOPLE and COUNT.search(" ".join(line)))) and not said - HOME - PEOPLE - BESIDE)


def concept_for(q: set[str], obj: str, fields: dict, person: str):
    """(concept, [field names], exact) for the first concept the label names that the object has a field for."""
    for name, phrases, targets in CONCEPTS:
        hits = [p for p in phrases if p <= q]
        if not hits:
            continue
        wanted = targets.get(obj) or (targets.get("*") if obj != SUBMISSION else None) or []
        found = [full for full in (resolve(w.replace("{p}", person), fields) for w in wanted) if full]
        if not found:
            continue
        if name == "status":
            found = found[:1]
        left = q - max(hits, key=len) - ABOUT.get(name, set())
        return name, found, not left
    return None


def resolve(name: str, fields: dict) -> str | None:
    return name if name in fields else (N + name if N + name in fields else None)


def origin(name: str) -> str:
    return "packaged" if name.startswith(N) else ("custom" if name.endswith(("__c", "__s", "__pc")) else "standard")


ORIGIN_WORDS = {"standard": "standard field", "packaged": "packaged Flow Tool Kit field", "custom": "custom field this org already has"}


def type_problem(kind: str | None, info: dict, name: str) -> str | None:
    """Why the question's answer cannot be saved in this field, or None."""
    fam = family(info.get("type"))
    if kind is None or fam is None:
        return None
    if fam == "formula":
        return None if name in NOTES else f"wrong type: {info.get('type')}, which nothing can be saved into"
    if fam in FITS.get(kind, {fam}) or (kind in ("text",) and fam == "name"):
        return None
    return f"wrong type: {info.get('type')}, and the question is a {kind} one"


def check(catalog: dict, obj: str, label: str, intent: str = "", kind: str | None = None, options=None, person=None, used=()) -> dict:
    """What already means the same as a question. See the module's description for the answers."""
    obj = canonical(obj)
    out = {"object": obj, "label": label, "type": kind, "verdict": "none", "choice": [], "candidates": [], "rejected": [], "notes": []}
    info = ((catalog or {}).get("fields_index") or {}).get(obj) or {}
    fields = info.get("fields") if info.get("read") else None
    if not fields:
        # every org has these standard fields, so a question that names one is answered even when the object was not read
        known = {f: {"label": f, "type": None} for _, _, targets in CONCEPTS for f in targets.get(obj, []) if obj != SUBMISSION}
        concept = concept_for(label_words(label), obj, known, "1")
        if concept and concept[2]:
            out["verdict"] = "reuse"
            out["choice"] = [{"field": f, "label": f, "type": "type not read", "origin": "standard", "why": "same meaning"} for f in concept[1]]
            out["notes"].append(f"{obj}'s other fields were not read")
            out["sentence"] = sentence(out)
            return out
        out["verdict"] = "unknown"
        out["sentence"] = (f"{bare(obj)} fields are not in the catalog, so nothing was checked. Run org-catalog's field read for it first "
                           "(catalog.py next-queries raw.json --fields <object>), or list the "
                           "field as 'not checked against the org' wherever it is proposed.")
        return out
    kind = kind_of(kind, options)
    person = which_person(label, intent, person)
    q = label_words(label)
    used = {bare(u) for u in used}
    twins = set(info.get("twins") or [])
    strong, weak, seen = [], [], set()

    def skip(name):
        b = bare(name)
        if name in SYSTEM or name in twins or info_for(name).get("needs"):
            return True
        if obj == SUBMISSION and b in used:
            return True  # another question on this form is already saved there
        if obj == SUBMISSION and (SCALE.match(b) or ANY_SLOT.match(b) or PLUMBING_FAMILY.match(b) or (b in PLUMBING)):
            return True
        return b.endswith("_Other__c") and "other" not in q

    def info_for(name):
        return fields.get(name) or {}

    def entry(name, why):
        return {"field": name, "label": info_for(name).get("label"), "type": info_for(name).get("type"), "origin": origin(name), "why": why}

    def add(pile, name, why):
        if name in seen:
            return
        seen.add(name)
        problem = type_problem(kind, info_for(name), name)
        if problem:
            out["rejected"].append(dict(entry(name, why), why=problem))
        else:
            pile.append(entry(name, why))

    size = resolve("Household_Size__c", fields) if obj == SUBMISSION and household_size(label) else None
    concept = ("household size", [size], True) if size else concept_for(q, obj, fields, person)
    if concept:
        name, found, exact = concept
        for f in found:
            note = NOTES.get(f)
            add(strong if exact else weak, f, ("same meaning" if exact else f"may be the same: it also holds the {name}") + (f" ({note})" if note else ""))
    if obj == SUBMISSION and ({"status"} & q or {"stage"} & q) and not (q - {"status", "stage"} - ABOUT["status"]):
        out["notes"].append("the submission's own Status is set by the package and never holds an answer; a status question belongs to the "
                            "record it describes, where its standard Status or Stage field is the one to use")
    split = []
    for name, meta in fields.items():
        if skip(name):
            continue
        # a person's picklist label sometimes names the person ("Contact 1 Pronouns"); that is never part of the meaning
        theirs, api = label_words(meta.get("label")), name_words(name)
        same = q in (theirs, api)
        near = bool(q & theirs & api) and (q <= theirs or theirs <= q or q <= api or api <= q or len(q & theirs) * 2 >= len(q | theirs))
        noted = words(meta.get("description")) if not same and not near else []
        told = len(q) > 1 and q <= set(noted)
        if not (same or near or told):
            continue
        who = PERSON.match(name)
        if obj == SUBMISSION and who and who.group(1) != person:
            other = re.sub(r"Contact[12]_", f"Contact{person}_", name, count=1)
            if other in fields:
                if same:
                    split.append(name)
                continue  # the other person's field: a person split, never a duplicate
            add(weak, name, "holds this for the other person")
            continue
        if same:
            add(strong, name, "same meaning")
        else:
            add(weak, name, "its description says the same" if told else "its label shares the question's words")
    if split:
        out["notes"].append(f"{', '.join(split)} holds the same for the other person: two people's fields, never duplicates of each other")
    rank = {"standard": 0, "packaged": 1, "custom": 2}
    if not (concept and concept[2]):
        strong.sort(key=lambda e: rank[e["origin"]])
    weak.sort(key=lambda e: (-len(q & (label_words(e["label"]) | name_words(e["field"]))), rank[e["origin"]], e["field"]))
    slot = None
    if obj == SUBMISSION and kind in SLOTS and not strong:
        numbers = sorted((int(m.group(1)), n) for n in fields for m in [re.match(re.escape(N + SLOTS[kind]) + r"(\d+)__c$", n)] if m)
        free = [n for _, n in numbers if bare(n) not in used]
        if free:
            slot = entry(free[0], f"a packaged {SLOT_NAMES[kind]}: it holds any form's answer of this type, and the question's words go on the form")
    if strong:
        out["verdict"], out["choice"] = "reuse", strong if concept and concept[2] and len(concept[1]) > 1 else strong[:1]
        out["candidates"] = [e for e in strong if e not in out["choice"]] + weak[:WEAK_SHOWN]
    elif weak:
        out["verdict"], out["candidates"] = "choose", weak[:WEAK_SHOWN] + ([slot] if slot else [])
    elif slot:
        out["verdict"], out["choice"] = "slot", [slot]
    if any(family(e["type"]) in ("picklist", "multipicklist") for e in out["choice"]):
        out["notes"].append("check the picklist's values on the record type the form uses: a missing value is added to the field, with a yes, "
                            "and is not a reason for a new field")
    out["rejected"] = out["rejected"][:WEAK_SHOWN]
    out["sentence"] = sentence(out)
    return out


def named(e: dict) -> str:
    return f"{e['field']} ({e['label']}, {e['type']})"


def sentence(out: dict) -> str:
    """The one line the plan and the reply carry: the field chosen and why, or what has to be decided."""
    label, obj = out["label"], bare(out["object"])
    if out["verdict"] == "reuse":
        line = (f"{label}: use " + " with ".join(f"the {ORIGIN_WORDS[e['origin']]} {named(e)}" for e in out["choice"])
                + f", {out['choice'][0]['why']}, so no new field.")
    elif out["verdict"] == "slot":
        line = f"{label}: use {named(out['choice'][0])}, {out['choice'][0]['why']}, so no new field."
    elif out["verdict"] == "choose":
        line = (f"{label}: {obj} may already have it: " + "; ".join(f"{named(e)}, {e['why']}" for e in out["candidates"])
                + ". Use one, or record why each does not fit (wrong type, wrong values, a different meaning).")
    else:
        line = f"{label}: nothing on {obj} means the same, so a new field is right."
    for e in out["rejected"] if out["verdict"] != "reuse" else []:
        line += f" Not {e['field']}: {e['why']}."
    for note in out["notes"]:
        line += f" Note: {note}."
    return line


# ---- a plan ----------------------------------------------------------------------------------------------------------

def plan_new_fields(plan: dict):
    """(object, plan field, where) for every field the plan proposes, once each, and every Form Submission field it uses."""
    components = {c.get("key"): c for c in (plan or {}).get("components") or []}
    out, seen, used = [], set(), set()
    for number, page in enumerate((plan or {}).get("pages") or [], 1):
        for section in page.get("sections") or []:
            component = components.get(section.get("component")) or {}
            for field in section.get("fields") or []:
                if not field.get("field"):
                    continue
                obj = canonical(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c")
                if not field.get("new_field"):
                    used.add(bare(field["field"]))
                    continue
                key = (obj, ns(field["field"]))
                if key not in seen:
                    seen.add(key)
                    out.append((obj, field, f"page {number}, {section.get('Header_Title__c') or section.get('Title__c') or 'untitled section'}"))
    for item in (plan or {}).get("new_fields") or []:
        if isinstance(item, dict) and item.get("field"):
            obj = canonical(item.get("object") or "Form_Submission__c")
            if (obj, ns(item["field"])) not in seen:
                seen.add((obj, ns(item["field"])))
                out.append((obj, item, "new_fields"))
    return out, used


def plan_problems(catalog: dict, plan: dict, only=None):
    """(errors, notes) for the fields a plan proposes; `only` keeps the named ones. An error names a field that already
    means the same (or a slot that holds the answer) and that the plan does not say why it does not use."""
    errors, notes = [], []
    proposed, used = plan_new_fields(plan)
    only = None if only is None else {(object_key(o) if o else "", bare(name)) for o, _, name in (ns(n).rpartition(".") for n in only)}  # "Contact.Region__c" is only that object's
    own = {(obj, bare(field["field"])) for obj, field, _ in proposed}  # created since, and in a newer catalog: never its own candidate
    for obj, field, where in proposed:
        if only is not None and not {("", bare(field["field"])), (object_key(obj), bare(field["field"]))} & only:
            continue
        label = field.get("label") or field.get("source_label") or field.get("short_label") or bare(field["field"]).removesuffix("__c").replace("_", " ")
        found = check(catalog, obj, label, field.get("description") or "", plan_kind(field) or kind_of(field.get("type"), field.get("options")),
                      field.get("options"), field.get("person"), used)
        if found["verdict"] == "unknown":
            notes.append(f"{where}: {field['field']}: {found['sentence']}")
            continue
        answered = {bare(r.get("field")) for r in (field.get("meaning_check") or {}).get("rejected") or []
                    if isinstance(r, dict) and str(r.get("why") or "").strip()}
        slots = {bare(e["field"]) for e in found["choice"] + found["candidates"] if ANY_SLOT.match(bare(e["field"]))}
        open_ = [e for e in found["choice"] + found["candidates"] if bare(e["field"]) not in answered and (obj, bare(e["field"])) not in own
                 and not (bare(e["field"]) in slots and any(ANY_SLOT.match(a) for a in answered))]
        if open_:
            errors.append(f"{where}: {field['field']} is a new field, and the plan does not say why it does not use "
                          + ", ".join(f"{named(e)} ({e['why']})" for e in open_)
                          + '. Use it, or record the reason on the question: "meaning_check": {"rejected": [{"field": "'
                          + open_[0]["field"] + '", "why": "..."}]}')
    return errors, notes


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("catalog")
    parser.add_argument("--object")
    parser.add_argument("--label")
    parser.add_argument("--intent", default="")
    parser.add_argument("--type", dest="kind")
    parser.add_argument("--options", help="the question's choices, separated by semicolons")
    parser.add_argument("--person", choices=["1", "2"])
    parser.add_argument("--used", default="", help="Form Submission fields this form already saves other answers in, separated by commas")
    parser.add_argument("--plan")
    parser.add_argument("--json", action="store_true")
    return run(parser.parse_args(argv), parser.error)


def run(args, stop) -> int:
    """The command, shared with org-catalog's `catalog.py meaning-check`."""
    try:
        catalog = json.loads(pathlib.Path(args.catalog).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("No catalog file: run org-catalog first.")
        return 2
    if args.plan:
        plan = json.loads(pathlib.Path(args.plan).read_text(encoding="utf-8"))
        errors, notes = plan_problems(catalog, plan)
        for line in errors:
            print(f"error: {line}")
        for line in notes:
            print(f"note: {line}")
        print(f"meaning check: {len(plan_new_fields(plan)[0])} new field(s), {len(errors)} error(s)")
        return 1 if errors else 0
    if not (args.object and args.label):
        stop("give --object and --label, or --plan")
    found = check(catalog, args.object, args.label, args.intent, args.kind, [o for o in (args.options or "").split(";") if o.strip()],
                  args.person, [u.strip() for u in args.used.split(",") if u.strip()])
    print(json.dumps(found, indent=1, ensure_ascii=False) if args.json else found["sentence"])
    return CODES[found["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
