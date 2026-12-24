"""A spec's line and the question or section of the source it means, where the read's own words were not copied (issue 729).
Python 3 standard library only.
"""
from __future__ import annotations

import difflib
import re

import patterns

LEAST = 12  # characters two ids must share before one is read as the other's beginning
LISTED = 12


def _plain(text) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text or "").lower()).strip("_")


def guessed(ref: str, fields: list) -> tuple[dict | None, str]:
    """The one question whose id, or words, begin as this guess does (a long consent's id is cut at 48 characters, so one written
    before the read was seen runs shorter or longer); else None and the read's own ids, so the next run guesses nothing."""
    said = _plain(ref)
    hits = [f for f in fields if any(min(len(said), len(own)) >= LEAST and (own.startswith(said) or said.startswith(own))
                                     for own in {_plain(f.get("id")), _plain(f.get("label"))})]
    if len(hits) == 1:
        return hits[0], ""
    ids = [str(f.get("id")) for f in hits or fields]
    ids.sort(key=lambda i: -difflib.SequenceMatcher(None, said, _plain(i)).ratio())  # the likeliest first, so one more run is enough
    more = f" and {len(ids) - LISTED} more" if len(ids) > LISTED else ""
    return None, f"{ref!r} is {'the start of ' + str(len(hits)) + ' questions' if hits else 'no question of the source'}: use a source id from the read ({', '.join(ids[:LISTED])}{more})"


_GUARDIAN = re.compile(r"\b(parent|guardian)\b", re.I)
ALONE = ("signature", "consents", "files", "food_and_access", "availability", "survey_ratings")  # one question of theirs is the section


def _asked(pattern: str, asks: list, title: str, variant: str | None = None) -> dict:
    """The questions of `asks` that are this common section's parts: each part once, but every one of a shape that asks a kind of
    question again and again (two consents, three files), and every row's of one that repeats (Reference 1, Reference 2)."""
    if patterns.EVIDENCE[pattern].get("each"):
        return {i: part for i, f in enumerate(asks) if (part := patterns._part(pattern, f)) and not (pattern == "consents" and f.get("typed"))}
    found: dict = {}
    while True:
        left = [i for i in range(len(asks)) if i not in found]
        more = patterns.claims(pattern, [asks[i] for i in left], title, variant)
        found.update({left[i]: names for i, names in more.items()})
        if not more or not (patterns.section(pattern) or {}).get("repeat"):
            return found


# Whose, or which one, a question says it is when no heading does ("Emergency contact phone", "Mailing city")
_OWN = {"emergency_contact": r"\bemergency\b", "references": r"\brefer(ence|ee)s?\b", "second_person guardian": r"\b(parent|guardian)\b",
        "second_person participant": patterns._TAKES_PART.pattern,
        "second_person": r"\b(spouse|partner|caregiver|manager|supervisor|second (person|adult))\b",
        "household_members": r"\b(household|family) members?\b|\b(member|guest|child|dependent|attendee) #?\d",
        "address second_address": r"\b(mailing|billing|shipping|second|other|previous|alternate)\b"}
_OWN = {k: re.compile(v, re.I) for k, v in _OWN.items()}
_ANOTHERS = ("emergency_contact", "references", "second_person guardian", "second_person participant", "second_person", "household_members")
_PLAIN_ONES = {"contact": _ANOTHERS, "optional_identity": _ANOTHERS,
               "address": ("address second_address",)}  # shapes whose questions name nobody: not those that name another


def _of_theirs(pattern: str, variant: str | None, fields: list) -> list[dict]:
    """The questions that can be this common section's by whom they name. Where some name its person, only those, with what follows
    them unnamed and is surely theirs: the relationship, and a phone or email the form's own person is asked as well."""
    said = [f"{f.get('label')} {f.get('label_as_printed') or ''}" for f in fields]
    others = _PLAIN_ONES.get(pattern) if variant is None else None
    if others:
        plain = [f for f, words in zip(fields, said) if not any(_OWN[o].search(words) for o in others)]
        return plain or fields
    names = _OWN.get(f"{pattern} {variant}" if variant else pattern)
    mine = [bool(names and names.search(words)) for words in said]
    if not any(mine):
        return fields
    parts = [patterns._part(pattern, {"label": f.get("label")}) for f in fields]
    alone = not any(p in patterns._NAMES for p, m in zip(parts, mine) if not m)  # nobody else is asked a name
    for i in range(1, len(fields)):
        if mine[i - 1] and not mine[i] and parts[i] not in [p for p, m in zip(parts, mine) if m]:
            mine[i] = parts[i] == "relationship" or parts[i] in ("phone", "email") and (alone or parts.count(parts[i]) > 1)
    return [f for f, m in zip(fields, mine) if m]


def _named_by(pattern: str, variant: str | None, asks: list) -> str:
    """Whose, or what's, the questions say they are when no heading does: "Spouse phone", "Organization website"."""
    if variant == "guardian":
        return "guardian"
    if pattern == "organization":
        return "organization company business"
    return " ".join(str(a["label"]) for a in asks) if pattern == "second_person" else ""


def by_evidence(pattern: str, variant: str | None, groups: dict, taken: set, kinds: list = ()) -> list[list[dict]]:
    """The questions that are this common section, in each of the source's sections that asks it with no heading of its own (a
    paper form asks the address under About You, and both signatures under one heading): each question on its own evidence
    (patterns.claims), by the reader's label or the printed one, with the section's core part among them."""
    core, out = patterns.EVIDENCE[pattern].get("core"), []
    for fields in groups.values():
        # The reader's own mark, or the label: a parent who is the only one to sign is marked as the form's own signer
        guardian = [(f.get("signature") or {}).get("who") == "guardian" or bool(_GUARDIAN.search(f"{f.get('label')} {f.get('label_as_printed') or ''}"))
                    for f in fields]
        if pattern == "signature" and variant is None and all(guardian):
            guardian = [False] * len(fields)  # a plain `common signature` over a parent's own is that one
        free = [f for f, theirs in zip(fields, guardian) if f.get("id") not in taken
                and (pattern not in ("signature", "second_person") or theirs == (variant == "guardian"))]
        free = _of_theirs(pattern, variant, [f for f in free if not kinds or patterns.consents_asked(f.get("label")) & set(kinds)])
        best: dict = {}
        for key in ("label", "label_as_printed"):
            asks = [{"label": f.get(key) or f.get("label"), "control": "Checkbox" if f.get("input_type") == "checkbox" else None,
                     "typed": str(f.get("input_type")).lower() in ("text", "textarea", "email", "tel", "phone", "date", "number")} for f in free]
            found = _asked(pattern, asks, _named_by(pattern, variant, asks), variant)
            whole = not core or {patterns._part(pattern, asks[i]) for i in found} & set(core)
            if pattern in patterns.PEOPLE:  # a name is anybody's: the questions themselves must say whose
                whole = patterns.best_section({"fields": [asks[i] for i in sorted(found)]}) == pattern
            if whole and len(found) >= (1 if pattern in ALONE else 2) and len(found) > len(best):
                best = found
        if best:
            out.append([free[i] for i in sorted(best)])
    return out


def _plain_title(title) -> str:
    return re.sub(r"^\s*\d+[.)]?\s+", "", re.sub(r"\s+", " ", str(title or ""))).strip().rstrip(":").casefold()


def _signed_by_two(pattern: str, variant: str | None, fields: list) -> bool:
    """Whether a signature's section also asks someone else's signature, or a consent: then only its own questions are it."""
    return pattern == "signature" and bool(by_evidence("signature", None if variant else "guardian", {"": fields}, set())
                                           or by_evidence("consents", None, {"": fields}, set()))


def carve(named: list, groups: dict, title_of: dict, taken: set, brief: bool, pages: set = frozenset(), listed: dict | None = None) -> dict:
    """{id(spec section): its questions} for each `common <name>` line with no title the source prints, asked under another section's
    heading or right under a page. Their ids join `taken`, so that other section's own line leaves them alone. `pages`: the keys of
    `groups` that are whole pages, whose questions no line ever takes whole. `listed`: {id(spec section): the ids typed under it}, a
    setting that differs on some of its questions: they are its own, and pick the group when two ask the same. The lines that name
    one kind (a consent, the guardian) choose first, then another person's, whatever their order; the plain line beside them has the rest."""
    out: dict = {}
    order = sorted(named, key=lambda x: 0 if x[1][1:] else 2 if x[1] and x[1][0].lower() in _PLAIN_ONES else 1) if not brief else []
    twice = [w[0].lower() for _, w in named if w]
    for section, words in order:
        known = patterns.section(words[0].lower()) if words else None
        kinds = patterns.consent_kinds(words)
        variant = words[1].lower() if words[1:] and not kinds else None
        if known is None or known["id"] not in patterns.EVIDENCE or any(
                _plain_title(title_of[k]) == _plain_title(section["title"]) for k in groups if section["title"]):
            continue
        if any(_whole(known["id"], variant, kinds, title_of[k], groups[k], twice.count(known["id"]) > 1) for k in groups if k not in pages):
            continue  # a section of its own: from_catalog takes it whole
        mine = (listed or {}).get(id(section)) or set()
        found = by_evidence(known["id"], variant, groups, taken - mine, kinds)
        found = [fs for fs in found if mine & {f.get("id") for f in fs}] or found if len(found) > 1 else found
        if len(found) == 1:
            out[id(section)] = found[0]
            taken.update(f.get("id") for f in found[0])
    return out


def _whole(pattern: str, variant: str | None, kinds: list, title: str, fields: list, twice: bool) -> bool:
    """Whether one of the source's sections is this common section and nothing beside it. `twice`: another line names the same one
    for somebody else, so a section that asks both is neither's whole."""
    if patterns.best_section({"Header_Title__c": title, "fields": fields}) != pattern or _signed_by_two(pattern, variant, fields):
        return False
    if twice and not kinds and pattern != "signature" and len(_of_theirs(pattern, variant, fields)) < len(fields):
        return False
    return not kinds or set().union(*(patterns.consents_asked(f.get("label")) for f in fields)) == set(kinds)


def one_of_many(node_id: str, where: dict, page_of: dict, by_id: dict) -> bool:
    """Whether a described form's own section shares its spec page with another one, all its questions in one spec section: its
    words are then that section's, never the page's (a waiver's text was the description of a page with three sections)."""
    of = {i: by_id[i].get("section_id") or by_id[i].get("section_path") for i in where}
    mine = {where[i] for i in where if of[i] == node_id}
    return len(mine) == 1 and any(of[i] != node_id and page_of[where[i]] == page_of[next(iter(mine))] for i in where)
