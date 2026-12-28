"""A question marked new, held against the fields the org already has: by its label and by its choices, never only by the name somebody picked for it (issue 753).

A form asked "Which garden plot would you like?" and named its new field Preferred_Plot__c. The org had a field with that label and those three choices under another name, nobody
looked for it, and the org got its third. The first batch of reads now asks for the org's own fields with the new questions' labels, and for those that show or store their choices, and the
draw settles each question before the canvas:

    taken      a field that holds the answer and that nothing sets apart from the question: it has the same label, or every choice of the question and a label that says nothing the
               question does not. Saved there, no new field, and said with the way back
    offered    one with the same label and other choices, or the question's choices under a label that says something else, or that is about another turn (row 1 and row 2, a first choice and
               a second): a new field, and the reply names the one that is there
    never      a field another question of this form saves to: the last answer would replace the other
    neither    the person said to make a new one (spec `new` on their no, or draw_plan.py --use-field "<id>=new"): only offered, never taken

    reads      those reads, for forms with a new question
    find       (the way, the field, why) for one question
Python 3 standard library only. Reads no org: every answer comes from orgfacts.Facts."""
from __future__ import annotations

import re

import apiname
import chatbuild as cb
import fieldmeaning
import guestread
import newfields
import otherparty
import picklists
import picklistvalues
from sforg import quoted

N = "FlowToolKit__"
OWN = f"!= '{N.removesuffix('__')}'"  # no OR in these reads, and "= null" gives nothing: tried in a test org
LONGEST = 25  # choices of a question whose fields are looked for by choice: a longer list is a list of places or schools, found by its label
# Choices any question can have. Two questions with these alone have nothing in common but the way they are answered
ANSWERS = set("yes no maybe unsure not sure n/a na none other others unknown true false male female agree disagree strongly neutral somewhat very never rarely sometimes often always "
              "excellent good fair poor average low medium high beginner intermediate advanced morning afternoon evening night daily weekly monthly yearly monday tuesday wednesday "
              "thursday friday saturday sunday weekday weekdays weekend weekends small large i don't know dont prefer to answer say applicable or and the a do am is it satisfied dissatisfied likely "
              "unlikely important email phone text call mail".split())


def _plain(text) -> str:
    return " ".join(re.findall(r"[^\W_]+", str(text or "").casefold()))


def _asked(plan: dict, field: dict) -> list[str]:
    """The question's words: the form's own, and the source's where the form words it another way."""
    source = ((plan.get("spec") or {}).get("asked") or {}).get(field.get("source_id"))
    return [str(x) for x in (newfields.question_label(field), source) if str(x or "").strip()]


def _new(plan: dict):
    """(object, the question) for each question a chat would make a field for."""
    for obj, field in newfields.new_fields(plan):
        if newfields.chat_creates(field):
            yield guestread.object_of(obj, None), field


def _labels(words: list[str]) -> set[str]:
    """How a field with these words can be labelled in the org, which tells capitals apart when it is asked: cut to 40 characters as each build cuts them."""
    out = set()
    for text in words:
        for cut in (text, newfields.short_label(text)):
            bare = cut.strip().rstrip(" :*?.")
            for styled in (bare, bare[:1].upper() + bare[1:], bare[:1].upper() + bare[1:].lower(), bare.title()):
                out |= {x for x in (styled, styled + "?", styled + ":") if styled and len(x) <= newfields.FIELD_LABEL_LIMIT}
    return out


def names(plan: dict, field: dict) -> list[str]:
    """What a build would have named a field for this question, and the next ones: who opens it is read with the rest."""
    out = []
    for text in _asked(plan, field):
        if apiname.words(text):
            out += [f"{x}{end}__c" for x in sorted({apiname.make(text, "Q", 37), apiname.make(text, "Q", 36)}) for end in ("", "_2")]  # as the ladder cuts it, and as the spec run does
    return list(dict.fromkeys(out))


def reads(plans: list, parts) -> list[tuple]:
    """(kind, query, tooling, what it covers): small answers whatever the org holds, since a chat may have to write each one out again. `parts`: orgfacts._parts."""
    lists, others, choices, objects = set(), set(), {}, {"lists": set(), "others": set()}
    for plan in plans:
        for obj, field in _new(plan):
            which = "lists" if picklists.is_choice(field) else "others"
            objects[which].add(obj)
            (lists if which == "lists" else others).update(_labels(_asked(plan, field)))
            offered = [label or value for value, label in picklists.planned(field)] if which == "lists" else []
            if len(offered) <= LONGEST and not _any(offered):
                choices.update((x.casefold(), x) for x in offered)
    out = []
    on = quoted(sorted(objects["lists"]))
    held = ("SELECT EntityParticle.EntityDefinition.QualifiedApiName, EntityParticle.QualifiedApiName, EntityParticle.Label, EntityParticle.DataType, Value, Label FROM PicklistValueInfo WHERE "
            f"EntityParticle.EntityDefinition.QualifiedApiName IN ({on}) AND EntityParticle.NamespacePrefix {OWN} AND ")
    for kind, column, wanted in (("alike", "EntityParticle.Label", sorted(lists)), ("holding", "Label", sorted(choices.values())), ("holding", "Value", sorted(choices.values()))):  # a list of codes (N, S) is found by what it shows
        soql = lambda part, column=column: f"{held}{column} IN ({quoted(part)})"  # noqa: E731
        out += [(kind, soql(part), False, part) for part in parts(wanted, soql)] if wanted else []
    if others:
        named = lambda part: ("SELECT EntityDefinition.QualifiedApiName, QualifiedApiName, IsPermissionable, DataType, Label FROM EntityParticle WHERE "  # noqa: E731
                              f"EntityDefinition.QualifiedApiName IN ({quoted(sorted(objects['others']))}) AND NamespacePrefix {OWN} AND Label IN ({quoted(part)})")
        out += [("named", named(part), True, part) for part in parts(sorted(others), named)]
    return out


def _any(choices: list) -> bool:
    """Whether every choice is one any question can have ("Yes", "No"), or a bare number."""
    return all(w in ANSWERS or w.isdigit() for x in choices for w in re.findall(r"[^\W_]+(?:'\w+)?", str(x).casefold()))


def about(text: str) -> set[str]:
    """What a question or a field is about: its words, without those any question can have. Which of several it is, fieldmeaning.turns says."""
    return {w for w in fieldmeaning.label_words(str(text).replace("_", " ").removesuffix(" c")) if len(w) > 2 and w not in fieldmeaning.COUNTED and not re.fullmatch(r"\d+(?:st|nd|rd|th)", w) and w not in ("preferred", "preference", "choice", "option", "list", "type", "other", "many", "much",
            "best", "when", "where", "need", "want", "have", "interested", "interest", "check", "apply", "following", "number", "date", "name")}


def one_turn(plan: dict, field: dict, info: dict | None) -> bool:
    """Whether a field that has the very name picked for this question can be its own: its label, where that was read, is about the same turn."""
    return not info or not info.get("label") or all(fieldmeaning.one_turn(w, info["label"]) for w in _asked(plan, field))


def _same_label(words: list[str], label: str) -> bool:
    return any(_plain(label) in (_plain(w), _plain(newfields.short_label(w))) or fieldmeaning.cut_off(w, label) is not None for w in words)


def find(plan: dict, field: dict, obj: str, facts, kinds: dict, same, party: str | None = None) -> tuple[str, str, dict] | None:
    """("take" or "offer", the field's name, {"why", "has"}) of the org's own field for this question; None when it has none. `kinds`: the types that hold its answer
    (orgdesign.HOLDS); `same`: form-design's samechoice; `party`: whose answer it is when not the person's own (otherparty)."""
    words, choice = _asked(plan, field), picklists.is_choice(field)
    party = party or next((p for w in words if (p := otherparty.party(w))), None)
    planned = [label or value for value, label in picklists.planned(field)] if choice else []
    others = [f for on, f in _on(plan) if f is not field and on == obj]
    used = {_developer(f.get("field")) for f in others} | promised(plan, field, obj)
    asked = [w for f in others if f.get("new_field") for w in _asked(plan, f)]  # a field with another question's very label is that one's
    mine = about(" ".join([*words, str(field.get("field") or "").replace("*__", "")]))
    ours = {_developer(x) for x in names(plan, field)}  # of two that fit as well, the one with the question's own name: who opens it was read too
    take, offer = [], []
    for name, info in sorted(facts.own(obj).items()):
        if _developer(name) in used or info["type"] not in kinds or fieldmeaning.plumbing(name) or name == str(field.get("field")).replace("*__", ""):
            continue
        alike = _same_label(words, info["label"])
        if not alike and _same_label(asked, info["label"]):
            continue
        if party and not otherparty.same(party, words[0], f"{info['label']} {name.replace('_', ' ')}"):
            continue  # another person's answer goes in a field that names them, never in one that names nobody (issue 666)
        twin = all(fieldmeaning.one_turn(w, info["label"]) for w in words) and not fieldmeaning.cut_unsure(words, info["label"], [w for f in others for w in _asked(plan, f)])  # row 2 is not row 1, and a label cut to 40 characters can hide which
        if not choice:
            if alike:
                (take if twin and len(_plain(info["label"]).split()) > 1 else offer).append((0, 0, _developer(name) not in ours, name, {"why": "asks the same"}))
            continue
        values = info["values"]
        fits = same.takes(field, values) and not same.unsure(plan, field, values)
        exact = info["whole"] and len(values) == len(planned)
        why = "has exactly your choices" if fits and exact else "has each of your choices" if fits else ""
        row = (not alike, not exact, (_developer(name) not in ours, len(values)), name, {"why": why, "has": [label for _, label in values]})
        theirs = about(info["label"])  # no narrower than the question: "Garden visited last year" is not where "Which garden?" saves
        if fits and twin and (alike or not _any(planned) and theirs <= mine and (theirs or exact)):
            take.append(row)
        elif alike or fits and not _any(planned):
            offer.append(row)
    if take:
        return "take", min(take, key=lambda r: r[:4])[3], min(take, key=lambda r: r[:4])[4]
    best = min(offer, key=lambda r: r[:4]) if offer else None
    return ("offer", best[3], best[4]) if best else None


def promised(plan: dict, field: dict, obj: str) -> set[str]:
    """The fields another section's offered component saves to: on the yes that section's questions move there, so this one never does (issue 753)."""
    own = {s.get("component") for p in plan.get("pages") or [] for s in p.get("sections") or [] if any(f is field for f in s.get("fields") or [])}
    held = [c["library_match"]["holds"] for c in plan.get("components") or [] if isinstance(c, dict) and c.get("key") not in own and (c.get("library_match") or {}).get("holds")
            and c["library_match"].get("answer") != "new"]
    return {_developer(x.get("field")) for h in held for x in [*(o for q in h.get("questions") or [] for o in q.get("to") or []), *(h.get("adds") or [])]
            if guestread.object_of(x.get("object") or "Form_Submission__c", None) == obj}


def _on(plan: dict):
    import orgdesign
    for field, of in orgdesign._fields(plan):
        yield guestread.object_of(of, None), field


def _developer(name) -> str:
    import orgfacts
    return orgfacts.developer(str(name or "")).casefold()


def said_new(plan: dict, field: dict) -> bool:
    """Whether the person said to make a new field for it."""
    return bool(field.get("source_id")) and field["source_id"] in ((plan.get("spec") or {}).get("new_fields") or [])
