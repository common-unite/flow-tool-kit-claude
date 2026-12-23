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

import functools
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siblings  # noqa: E402

FOLDER = "patterns"
ENV = "FTK_PATTERNS_DIR"
# A section match at or above this is the section's shape; below it, only a hint
SURE = 0.6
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


def _field_hit(shape: dict, field: dict) -> bool:
    name = re.sub(r"^FlowToolKit__", "", str(field.get("field") or ""))
    return bool(name) and any(name == p.get("field") for p in shape.get("fields") or [])


def match_section(sec: dict) -> list[dict]:
    """Candidate common sections for one section (its Header_Title__c or title, and its fields' labels), best first:
    [{"pattern", "confidence" 0 to 1, "parts": the pattern's parts in order, "title"}]. The title counts most; then how
    many questions use the pattern's words or are its own fields. Never rewrites the section: the caller decides."""
    title = str(sec.get("Header_Title__c") or sec.get("title") or "").lower()
    fields = sec.get("fields") or []
    labels = [str(f.get("label") or "").lower() for f in fields]
    out = []
    for shape in sections():
        said = [w for w in shape.get("title_words") or [] if _has(title, w)]
        title_hit = bool(said) or any(title.strip() == t.lower() for t in shape.get("seen_titles") or [])
        hits = sum(1 for f, label in zip(fields, labels)
                   if _field_hit(shape, f) or any(_has(label, w) for w in shape.get("label_words") or []))
        share = hits / len(fields) if fields else 0.0
        score = (0.55 if title_hit else 0.0) + 0.45 * share
        if not title_hit and fields:
            score = 0.8 * share if hits >= 2 else 0.3 * share
        if score > 0:  # on a tie, the more particular title word wins ("Emergency contacts": emergency, not contact)
            out.append({"pattern": shape["id"], "confidence": round(min(1.0, score), 2), "title": shape.get("title"),
                        "parts": [p.get("label") for p in shape.get("fields") or []],
                        "_said": max((len(w) for w in said), default=0)})
    order = [s["id"] for s in sections()]
    out.sort(key=lambda c: (-c["confidence"], -c["_said"], order.index(c["pattern"])))
    for c in out:
        del c["_said"]
    return out


def best_section(sec: dict, at_least: float = SURE) -> str | None:
    """The common section this section is, when the match is sure enough; else None."""
    found = match_section(sec)
    return found[0]["pattern"] if found and found[0]["confidence"] >= at_least else None


def asked_sections(description: str) -> list[str]:
    """The common sections a plain description names ("an emergency contact", "a signature"), in the order it names them.
    When it lists them after a colon ("A food pantry intake: the client, the household, dietary needs"), a section the
    list names takes its place in the list, not the place of a word in the form's own name before it."""
    text = " " + str(description or "").lower() + " "
    head = text.find(":")
    found = []
    for shape in sections():
        words = list(shape.get("title_words") or []) + [shape.get("title") or ""]
        places = [m.start() for w in words if w and len(w) > 3 for m in re.finditer(r"\b" + re.escape(w.lower()), text)]
        if places:
            listed = [p for p in places if head >= 0 and p > head]
            found.append((min(listed or places), shape["id"]))
    return [pid for _, pid in sorted(found)]


def nearest_forms(description: str, limit: int = 3) -> list[dict]:
    """The common forms nearest a plain description, best first: [{"form", "title", "confidence", "asked": the common
    sections the description names, "suggested": the form's other common sections, offered to the person, never added
    silently}]. A reference to learn from, never a form to copy."""
    words = _words(description)
    asked = asked_sections(description)
    scored = []
    for form in forms():
        title = _words(form.get("title")) | {w.rstrip("s") for w in _words(form.get("title"))}
        tags = set()
        for tag in form.get("tags") or []:
            tags |= _words(tag)
        has = []
        for page in form.get("pages") or []:
            for sec in page.get("sections") or []:
                for pid in sec.get("patterns") or []:
                    if pid not in has:
                        has.append(pid)
        plain = words | {w.rstrip("s") for w in words}
        score = 3 * len(plain & title) + 1.5 * len(plain & tags)
        score += 2 * len(set(asked) & set(has)) - 0.5 * len(set(asked) - set(has))
        if score > 0:
            scored.append((score, form, has))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    top = scored[0][0] if scored else 1
    return [{"form": form["id"], "title": form.get("title"), "confidence": round(score / max(top, 1) * min(1.0, top / 10), 2),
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


def asked_parts(pattern_id: str, description: str) -> tuple[list[str], list[str]]:
    """(the parts the description asks, the parts it leaves to a suggestion) of one asked common section. The request decides
    content (issue 465: "which days they can come" drew "Times of day" too): when the description names some of a
    section's parts by their own words, only those are asked and the others are offered. A section about a person (one
    with a name part) and one whose parts are not named keep every part: "an emergency contact" asks the whole contact.
    A person's part the common section marks optional is not that whole: it is offered unless the description names it
    (issue 474: "an emergency contact" drew an Email nobody asked for). A repeated person keeps the whole row (brief-mode
    step 4: references are their four parts)."""
    shape = parts(pattern_id)
    labels = [str(f.get("label") or "") for f in shape]
    said = set(WORD.findall(str(description or "").lower()))

    def names(label: str) -> bool:
        return bool({w for w in _words(label) if len(w) > 2 and w not in GENERIC} & said)

    if any(f.get("control") == "Address" for f in shape):
        return labels, []  # an address block: one whole, its parts never asked one by one
    if any(part_of(label) in ("first", "last", "name") for label in labels):  # a person: the whole of them
        if (section(pattern_id) or {}).get("repeat"):
            return labels, []
        kept = [str(f.get("label") or "") for f in shape if f.get("required") or names(str(f.get("label") or ""))]
        return kept, [label for label in labels if label not in kept]
    named = [label for label in labels if names(label)]
    if not named:
        return labels, []
    return named, [label for label in labels if label not in named]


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


def brief_start(description: str, person_words: str = "") -> dict:
    """Where a chat starts for a plain description (ftk-start brief mode): {"first_reply": draw now, or the one open
    question (first_reply); "asked": the common sections the description
    names, in its order, each with the parts it asks ("more_parts": the section's other parts, only suggested);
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
        entries.append({"pattern": p, "title": (section(p) or {}).get("title"), "parts": kept, **({"more_parts": left} if left else {})})
        more += [f"{label} (in {(section(p) or {}).get('title') or p})" for label in left]
    offered = [str((section(p) or {}).get("title") or p) for p in suggested] + more
    out = {"first_reply": first_reply(description), "version_line": siblings.version_line(), "asked": entries,
           "suggested": [{"pattern": p, "title": (section(p) or {}).get("title")} for p in suggested],
           "nearest": near[0]["title"] if near else None,
           "ask": ("Forms like this often also have: " + ", ".join(offered)
                   + ". Want any of them? Each is added only if you say yes.") if offered else ""}
    starter = starter_template(description)
    if starter:
        out["starter"] = starter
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
    out = []
    for label in labels:
        part = part_of(label)
        if part == "name" and "name" not in by_part and {"first", "last"} <= set(by_part):
            chosen = [by_part["first"], by_part["last"]]
        else:
            chosen = [by_part[part]] if part in by_part else []
        chosen = [f for f in chosen if f["field"] not in used]
        used |= {f["field"] for f in chosen}
        out.append(chosen)
    return out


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
