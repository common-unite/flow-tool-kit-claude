"""Who signs the form, where each signature lands, and what an application lacks.

``mark(document)`` sets ``fields[].signature`` = ``{"part": "pad"|"print"|"date", "who": "respondent"|"guardian"}`` on
each signature question, whatever the source, and adds the findings (source ``signature``, ``suggestion`` and ``age``).
It is safe to run twice. ``place(proposals, document)`` then plans them:

- **The respondent's signature is the built-in signature** (Printed Name, Date and the signature pad), whoever keys the
  form in. Staff entering paper forms changes nothing: never a "signed paper form received" box in its place.
- **A parent or guardian beside another person is Contact 2**, with their own signature and consent fields. They never
  write the respondent's, or the second person to sign replaces the first one's answer on the same submission. The
  package has no Contact 2 signature or consent field, so these are new fields named for the role (``GUARDIAN_FIELDS``).
  When the parent is the only person who signs, theirs is the built-in signature.

``suggestions(document)`` names the one question an application that signs nowhere gets: "Do you want to add a
certification statement and signature?" (Q59). An application is told by its name or, under a neutral name, by its
questions (``is_application``, issue 566). Nothing is added by default: a source that signs gets no certification
statement it lacks, and County appears only when the source has it or the person asks.
"""

from __future__ import annotations

import re

SIGNATURE = {"pad": "FlowToolKit__Electronic_Signature__c", "print": "FlowToolKit__Electronic_Signature_Print__c",
             "date": "FlowToolKit__Electronic_Signature_Date__c"}
LABELS = {"pad": "Electronic Signature", "print": "Electronic Signature (Print Name)",
          "date": "Electronic Signature Date"}

# The new fields a guardian's own answers land on: the packaged field the question would have taken -> (name, label).
GUARDIAN_FIELDS = {
    "Electronic_Signature__c": ("Guardian_Signature__c", "Guardian Signature"),
    "Electronic_Signature_Print__c": ("Guardian_Signature_Print__c", "Guardian Signature (Print Name)"),
    "Electronic_Signature_Date__c": ("Guardian_Signature_Date__c", "Guardian Signature Date"),
    "Liability_Waiver_Agreement__c": ("Guardian_Liability_Waiver__c", "Guardian Liability Waiver"),
    "Photo_Video_Consent__c": ("Guardian_Photo_Video_Consent__c", "Guardian Photo/Video Consent"),
    "Agree_Consent__c": ("Guardian_Consent__c", "Guardian Consent"),
}
_TYPES = {"Guardian_Signature__c": "Html", "Guardian_Signature_Print__c": "Text", "Guardian_Signature_Date__c": "Date"}

_GUARDIAN = re.compile(r"\b(parents?|guardians?|co-?signers?)\b", re.I)
# A question about the guardian's own details, not one that only mentions a parent ("Are you a parent?").
_GUARDIAN_DETAIL = re.compile(
    r"^(your |the |participant'?s |student'?s |child'?s )?(parent|guardian|co-?signer)\b.*"
    r"\b(name|e-?mail|phone|telephone|mobile|relationship|birth|signature|signed|consent|agree\w*)\b", re.I)
_OTHER_WORDS = r"\b(applicant|student|participant|camper|volunteer|child|minor|youth|member|respondent)('?s)?\b"
_GUARDIAN_WORDS = r"\b(parents?|(legal )?guardians?|co-?signers?)\b"
# "Student signature" in the parents' section is the student's; "Signature of applicant (or parent if under 18)" is one signature.
_OTHER = re.compile(_OTHER_WORDS, re.I)
_EITHER = re.compile(rf"{_OTHER_WORDS}\W+(or|/)\W+((the|a|their|your)\W+)?{_GUARDIAN_WORDS}|{_GUARDIAN_WORDS}\W+or\W+((the|a)\W+)?{_OTHER_WORDS}", re.I)
_SIGNS = re.compile(r"\b(e-?signature|signature|sign here|type your (full )?name to sign)\b", re.I)
_PRINT = re.compile(r"\b(print(ed)?|typed?) (full )?name\b|\bname \(print(ed)?\)|\bprint name\b", re.I)
_BARE_DATE = re.compile(r"(today'?s )?date( signed)?:?", re.I)
_WHOLE_NAME = re.compile(r"((parent|guardian|parent (or|/|and) guardian|parent/guardian)('s)? )?(full )?name:?", re.I)
_AGREES = re.compile(r"\b(consent|agree|agreement|release|waiver|permission|certify|authori[sz]e|attest)", re.I)
# Somebody certifies something: "I certify", "By submitting you certify", "The undersigned attests". The word alone is no
# statement: "Professional certification number" and a "Certification" heading hid the signature question (issue 717)
_CERTIFY = re.compile(r"\b(I|we|you|the undersigned|applicants?)\s+(?:(?:do|hereby|also|further|solemnly|must|will)\s+){0,3}(certif(?:y|ies)|attests?|affirms?|declares?)\b", re.I)
_CERTIFIES = re.compile(r"\bcertif(?:y|ies|ication|ying)\b", re.I)  # with "true", "accurate" or "correct" in the same words it is one too
# "I authorize this agency to ...", on a single box, is how a form is agreed to; a photo or email permission is not
_AUTHORIZES = re.compile(r"\bI (?:hereby )?authori[sz]e\b", re.I)
# "I confirm that my answers are accurate" is the certification, with or without a signature beside it.
_TRUE = re.compile(r"\b(true|accurate|correct)\b", re.I)
_RELEASE = re.compile(r"\b(photo|video|media|liability|waiver|release|email|text|newsletter)\b", re.I)
_PERSON = re.compile(r"\b(first|last|full|legal|given|family|sur)\s*name\b|^(your )?name$|\bapplicant name\b", re.I)
_APPLICATION = re.compile(r"\b(application|apply|grant|scholarship|fellowship|apprenticeship|registration|enrol\w*)\b", re.I)
# Under a neutral name, the questions decide (issue 566). A name like these is never an application, whatever it asks.
_NOT_APPLICATION = re.compile(r"\b(contact( us)?|get in touch|sign[- ]?ups?|feedback|survey|poll|quiz|orders?|"
                              r"purchase|checkout|donat\w*|rsvp|newsletter|subscri\w*|interest|inquiry|enquiry)\b", re.I)
# A place in line, not an application: its own agree box says all it needs, whatever else its name says (issue 741)
_WAITLIST = re.compile(r"\bwait(?:ing)?[- ]?lists?\b", re.I)
_ASKS = {
    "references": re.compile(r"\b(references?|referees?|recommenders?|recommendation letters?|letters? of recommendation)\b",
                             re.I),
    "eligibility": re.compile(r"\beligib\w*|\bqualif(y|ies|ying|ications?)\b", re.I),
    "agreement": re.compile(r"\bI (hereby )?(agree|consent|authori[sz]e|acknowledge|understand)\b|\bterms (and|&) conditions\b"
                            r"|\bconsent\b|\bauthori[sz]ation\b|\bbackground check\b", re.I),
    "employment": re.compile(r"\bemployment\b|\bwork (history|experience)\b|\b(previous|past|former|current) "
                             r"(employers?|jobs?|positions?)\b", re.I),
    "education": re.compile(r"\beducation(al)?\b|\bschools? attended\b|\bdegrees?\b|\bgpa\b|\btranscripts?\b", re.I),
    "emergency contact": re.compile(r"\bemergency contact\b", re.I),
}
_OPT_IN = re.compile(r"\b(e-?mails?|texts?|sms|newsletters?|updates|marketing|mailing list|subscribe|photos?|videos?|media|"
                     r"privacy|cookies?|contact(ed)? me)\b", re.I)
_COUNTY = re.compile(r"\bcounty\b", re.I)
_AGE_NUMBER = r"(1[3-9]|2[01]|5[05]|6[0-5])(?!\d|[,.]\d|%|\s+(minutes?|hours?|days?|weeks?|people|items?|miles?|words?))"
_UNDER_AGE = re.compile(rf"\b(under|below|younger than) (the age of )?{_AGE_NUMBER}|\b{_AGE_NUMBER} (or older|and older|or over|and over)\b", re.I)

SOURCES = ("signature", "suggestion", "age")


def _title(entry: dict) -> str:
    return (entry.get("section_path") or "").rsplit("/", 1)[-1]


def _bare(name: str | None) -> str:
    return (name or "").removeprefix("FlowToolKit__")


def _repeats(document: dict) -> set:
    return {s.get("id") for s in document.get("structure") or [] if s.get("repeat")}


def about_guardian(entry: dict) -> bool:
    """True when the question asks about the parent or guardian: their section's, or one labelled for them."""
    label = (entry.get("label") or "").strip()
    return bool(_GUARDIAN.search(_title(entry)) or _GUARDIAN_DETAIL.search(label))


def has_respondent(document: dict) -> bool:
    """True when the form also asks another person's name outside the guardian's questions (and outside a repeat)."""
    repeats = _repeats(document)
    return any(_PERSON.search((f.get("label") or "").strip()) and not about_guardian(f)
               and (f.get("section_path") or "") not in repeats for f in document.get("fields") or [])


def guardian_ids(document: dict) -> set:
    """The questions that belong to Contact 2 because they are the parent's or guardian's, beside another person."""
    if not has_respondent(document):
        return set()
    return {f["id"] for f in document.get("fields") or [] if about_guardian(f)}


def _part(entry: dict, words: str) -> str | None:
    """Which part of a signature a question is, or None. ``words`` is its label, read with the one before it when bare."""
    if entry.get("options") or (entry.get("input_type") or "") in ("file", "checkbox", "choice-group", "select"):
        return None
    if entry.get("source_kind") == "signature":
        return "pad"
    if not _SIGNS.search(words):
        return None
    if (entry.get("input_type") or "") == "date" or re.search(r"\bdate\b", words, re.I):
        return "date"
    return "print" if _PRINT.search(words) else "pad"


def _named(entry: dict) -> str | None:
    """Whose a signature question's own label says it is, or None when it names nobody."""
    label = entry.get("label") or ""
    if _EITHER.search(label):
        return "respondent"
    return "guardian" if _GUARDIAN.search(label) else "respondent" if _OTHER.search(label) else None


def mark(document: dict) -> list[dict]:
    """Mark the signature questions in place and refresh this module's findings. Returns the marked fields."""
    from . import fieldplan

    fields = document.get("fields") or []
    guardians, two_people = guardian_ids(document), has_respondent(document)
    matched = fieldplan._match_labels(document)
    parts: dict[str, str] = {}
    for entry in fields:
        entry.pop("signature", None)
        part = _part(entry, matched.get(entry["id"]) or entry.get("label") or "")
        if part:
            parts[entry["id"]] = part
    # Two signatures, one the parent's and one not, are two people even when the form asks no name of its own: on one field the
    # second signature would replace the first (issue 729). Whose each is: its own label, then its section's heading
    pads = [f for f in fields if parts.get(f["id"]) == "pad"]
    whose = {_named(f) or ("guardian" if about_guardian(f) and not _OTHER.search(_title(f)) else "respondent") for f in pads}
    if len(whose) == 2 and not two_people:
        guardians, two_people = {f["id"] for f in fields if about_guardian(f) and not _OTHER.search(_title(f))}, True
    signed = {f.get("section_path") for f in fields if parts.get(f["id"]) == "pad"}
    # "Printed name" and a bare "Date" in a signature's section say nothing about signing on their own.
    for entry in fields:
        if entry["id"] not in parts and not entry.get("options") and entry.get("section_path") in signed:
            label = (entry.get("label") or "").strip()
            if _PRINT.search(label):
                parts[entry["id"]] = "print"
            elif entry.get("input_type") == "date" and _BARE_DATE.fullmatch(label):
                parts[entry["id"]] = "date"
    for i, entry in enumerate(fields):
        part = parts.get(entry["id"])
        if not part:
            continue
        # A printed name or date that does not say whose goes with the signature before it in its section, or the next.
        owner = entry
        beside = [f for f in fields[:i][::-1] + fields[i:]
                  if parts.get(f["id"]) == "pad" and f.get("section_path") == entry.get("section_path")]
        if part != "pad" and _named(entry) is None:
            owner = beside[0] if beside else entry
        # What the label says wins over the section it is in. With no name on it, a signature beside one that names the
        # parent is the respondent's, and otherwise its section says whose it is.
        who = _named(owner)
        if who is None:
            shared = any(_named(f) == "guardian" for f in beside) and parts.get(owner["id"]) == "pad"
            who = "guardian" if owner["id"] in guardians and not shared else "respondent"
        entry["signature"] = {"part": part, "who": who if two_people else "respondent"}
    # The guardian is the only one who signs: theirs is the form's built-in signature, and nothing is overwritten.
    if not any(f["signature"] == {"part": "pad", "who": "respondent"} for f in fields if f.get("signature")) and \
            any(f["signature"] == {"part": "pad", "who": "guardian"} for f in fields if f.get("signature")):
        for entry in fields:
            if entry.get("signature"):
                entry["signature"]["who"] = "respondent"

    marked = [f for f in fields if f.get("signature")]
    findings = [f for f in document.get("findings") or [] if f.get("source") not in SOURCES]
    if marked:
        names = "; ".join(f"{f['id']} \"{f.get('label')}\"" for f in marked[:6])
        findings.append({"source": "signature", "message":
                         f"The source signs here ({names}): plan the built-in signature (Printed Name, Date and the "
                         "signature pad in one section) from the start, whoever keys the form in. Staff entering paper "
                         "forms never turns it into a \"signed paper form received\" box. The signature is required, an "
                         "assumption listed with the draft; only a source that says it is optional changes it."})
    if any(f["signature"]["who"] == "guardian" for f in marked):
        findings.append({"source": "signature", "message":
                         "A parent or guardian signs as well as the respondent: plan them as Contact 2, with their own "
                         "signature and consent fields (new fields named for the role). They never write the "
                         "respondent's Electronic Signature, waiver or consent fields, which would replace the "
                         "respondent's on the same submission."})
    ages = sorted({m.group(0).lower() for text in _texts(document) for m in _UNDER_AGE.finditer(text)})
    if ages:
        findings.append({"source": "age", "message":
                         f"The source says {', '.join(ages)}. An age rule uses Age (Calculated), the package's formula on "
                         "the person's birthdate (Contact1_Age_Calculated__c; under 18 is Age (Calculated) less than 18), "
                         "never a birthdate compared with a fixed date and never an extra \"Are you under 18?\" question "
                         "beside the date of birth. A question the source itself asks stays as it asks it."})
    findings += [{"source": "suggestion", "kind": s["kind"], "message": s["message"]} for s in suggestions(document)]
    document["findings"] = findings
    return marked


def _texts(document: dict) -> list[str]:
    out = [str(b.get("text") or "") + " " + str(b.get("title") or "")
           for b in (document.get("form") or {}).get("content_blocks") or []]
    for entry in document.get("fields") or []:
        out += [str(entry.get("label") or ""), str(entry.get("help_text") or ""), entry.get("section_path") or ""]
    return out + [r.partition("::")[2] for c in document.get("conditions") or [] for r in c.get("references") or []]


def stated_rules(document: dict) -> list[dict]:
    """The show-and-hide rule a source states in words rather than as a rule: a parent or guardian signs only for a
    respondent under the age the source states ("Parent or guardian signature (if under 18)"), asked as a two-way choice
    ("Are you 18 or older?"). form-design draws it on the guardian's own parts (consistency.guardian_rule), so the READ
    line counts it as the source's (issue 474: READ said 0 rules, the canvas showed the guardian only for under-18s).
    Each item is one rule: the guardian's questions it shows, the age question and the source's words."""
    fields = [f for f in document.get("fields") or [] if f.get("id")]
    guardian = [str(f["id"]) for f in fields if (f.get("signature") or {}).get("who") == "guardian"]
    asked = next((f for f in fields if len(f.get("options") or []) == 2
                  and any(_UNDER_AGE.search(str(f.get(k) or "")) for k in ("label", "label_as_printed"))), None)
    said = next((found.group(0) for text in _texts(document) for found in [_UNDER_AGE.search(text)] if found), None)
    if not guardian or asked is None or not said:
        return []
    return [{"element_id": guardian[0], "covers": guardian, "question": str(asked["id"]), "source_stated": said,
             "reads_as": f"the guardian's signature shows when {asked.get('label')!r} says under the age ({said})"}]


def application_signals(document: dict) -> list[str]:
    """What in the questions says the form is an application (issue 566): the kinds of ``_ASKS`` its labels and section
    titles ask, such as references, eligibility, an agreement, employment or education history or an emergency
    contact. A marketing opt-in or a photo release is not an agreement."""
    found = []
    for entry in document.get("fields") or []:
        label = (entry.get("label") or "").strip()
        words = f"{label} {entry.get('section_path') or ''}"
        for kind, pattern in _ASKS.items():
            if kind in found or not pattern.search(words):
                continue
            if kind == "agreement" and (_OPT_IN.search(label) or not pattern.search(label)):
                continue
            found.append(kind)
    return found


def is_application(document: dict) -> bool:
    """An application: it asks a person's name, and its name says so (Application, Grant, Registration, ...) or, under a
    name that is not a contact, sign-up, feedback, survey or order form's, its questions do (``application_signals``). A waitlist
    is one only when it asks more than its own agreement."""
    name = (document.get("source") or {}).get("form_name") or ""
    if not any(_PERSON.search((f.get("label") or "").strip()) for f in document.get("fields") or []):
        return False
    if _WAITLIST.search(name) and set(application_signals(document)) <= {"agreement"}:
        return False
    if _APPLICATION.search(name):
        return True
    return not _NOT_APPLICATION.search(name) and bool(application_signals(document))


def _box_words(fields: list[dict]) -> list[str]:
    """The words beside each single box: "Form Disclosure" with one box "I certify that ..." asks it (issue 656)."""
    return [str(f["options"][0].get("label") or "") for f in fields if len(f.get("options") or []) == 1]


def suggestions(document: dict) -> list[dict]:
    """What to ask about an application that signs nowhere: ``[{"kind", "message"}]``, never added (Q59, issue 487). A
    certification statement or a signature goes on a form only when the source has it or the person asked for it. An
    application with neither gets one plain question, "Do you want to add a certification statement and signature?"
    (kinds signature and certify, asked together); one that signs, or certifies already, gets nothing: a certification
    statement is never added to a source's signature by default."""
    if not is_application(document):
        return []
    fields = document.get("fields") or []
    if any(f.get("signature") for f in fields):
        return []
    attested = any((f.get("input_type") == "checkbox" or len(f.get("options") or []) == 1) and _TRUE.search(f.get("label") or "")
                   and not _RELEASE.search(f.get("label") or "") for f in fields) \
        or any(_CERTIFY.search(text) or _CERTIFIES.search(text) and _TRUE.search(text) for text in [*_texts(document), *_box_words(fields)]) \
        or any(_AUTHORIZES.search(text) and not _RELEASE.search(text) and not _OPT_IN.search(text) for text in _box_words(fields))
    if attested:  # its own authorization box is how this form is agreed to, so no signature is asked about (issue 717)
        return []
    ask = ("Not in the source: ask once, plainly, with the draft (For you to decide board and the closing lines), "
           "\"Do you want to add a certification statement and signature?\" Never drawn on a page; added only on a yes, "
           "then as the built-in signature (Printed Name, Date and the signature pad)")
    return [{"kind": "signature", "message": ask + "."},
            {"kind": "certify", "message": ask + ", with one statement in the person's own words."}]


def place(proposals, document: dict) -> None:
    """Put each signature on the built-in signature, and the guardian's answers on fields of their own."""
    marks = {f["id"]: f["signature"] for f in document.get("fields") or [] if f.get("signature")}
    guardians = guardian_ids(document)
    two_answer = any(m["who"] == "guardian" for m in marks.values()) or _others_agree(document, guardians)
    taken: set[str] = set()
    for proposal in proposals:
        if proposal.disposition in ("keep_target", "skipped", "not_mapped") or proposal.targets:
            continue
        mark_ = marks.get(proposal.field_id)
        if mark_:
            name, label = SIGNATURE[mark_["part"]], LABELS[mark_["part"]]
            if mark_["who"] == "guardian":
                proposal.staging_field = name  # the packaged field it would have taken; moved below
            elif name not in taken:
                taken.add(name)
                proposal.staging_field, proposal.staging_label = name, label
                proposal.disposition, proposal.confidence, proposal.match_score = "reuse_packaged", "high", 1.0
                proposal.evidence = "The source signs here: the built-in signature, whoever keys the form in."
        if mark_ and mark_["who"] == "respondent":
            continue
        if proposal.field_id not in guardians and not mark_:
            continue
        if _WHOLE_NAME.fullmatch((proposal.label or "").strip()):
            proposal.staging_field, proposal.staging_label = "FlowToolKit__Contact2_Last_Name__c", "Contact 2 Last Name"
            proposal.disposition, proposal.ranked = "ask_client", []
            proposal.notes.append("One box for the whole name: Contact 2 is a person record, so the design asks First Name "
                                  "(Contact2_First_Name__c) and Last Name (Contact2_Last_Name__c) and lists the change.")
        own = GUARDIAN_FIELDS.get(_bare(proposal.staging_field))
        if own and two_answer:
            held = _bare(proposal.staging_field)
            proposal.staging_field, proposal.staging_label = own
            proposal.disposition, proposal.confidence, proposal.ranked = "create_org_canonical", "high", []
            proposal.proposed_type = _TYPES.get(own[0], "Checkbox")
            proposal.evidence = ("The parent or guardian's own answer, as Contact 2: the package has no field for it, "
                                 "so it is a new one named for the role, reused by every form.")
            proposal.notes.append(f"Never {held}: that is the respondent's, and both answer on one submission.")


def _others_agree(document: dict, guardians: set) -> bool:
    """True when the respondent consents to something too, so a guardian's consent would share their field."""
    return any(f["id"] not in guardians and _AGREES.search(f.get("label") or "") for f in document.get("fields") or [])
