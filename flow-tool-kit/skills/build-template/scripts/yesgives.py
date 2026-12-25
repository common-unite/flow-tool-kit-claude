"""What a yes gives because the reply had asked for it: the name of a form whose own name is taken in the org, and the org's field that reply offered in place
of a new one (issue 748). A partner answered "Yes, build it as a separate new form named X, and reuse the Y field that is already there", which gave exactly
what the reply had asked, and was told that the answer held a change.

    asked    what the reply after the canvas asked for or offered, from what the draw read in the org
    given    what these words give of it, and the words without it
    take     the same, put on the plan
    said     the same, in the words the build says back

Anything the reply did not ask for stays in the words, and is read as what it is (readanswer.why_not). Python 3 standard library only.
"""
from __future__ import annotations

import json
import re

QUOTES = "\"\u201c\u201d"
GIVEN = "\ue010"  # stands where a clause was, while the ones before it are read
JOINS = r"(?:[,;]?\s*\b(?:and|but)\b)?[,;]?\s*"
NAMED = (rf"{JOINS}(?:(?:\bas\s+)?(?:\b(?:an?|the|one|its own)\s+)?(?:\b(?:separate|new|different|second|other|another)\s+)*(?:\b(?:form|one|version)\s+)?\b(?:named|called|titled)"
         r"|\b(?:please\s+)?(?:name|call|title)\s+(?:it|this|that|this one|the (?:new )?(?:form|one))|\b(?:with|under|using|use)\s+the\s+name(?:\s+of)?)\s*:?\s*")
# What a clause has to end with: the end of its sentence, or the next clause that was asked for. Anything else after it may be a condition on it
ENDS = rf"(?=\s*(?:[.!\n{GIVEN}]|$)|\s*,?\s+(?:please|thanks|thank you)\s*(?:[.!\n]|$))"
TAKES = r"(?:[,;]?\s*\b(?:and|but|plus)\b)?[,;]?\s*(?:\b(?:please|also|do|then|yes to|you can|let's)\s+)*"
OWN = r"(?:\b(?:the|our|your|my|that|this|existing|org's|same|current)\s+)*"
AFTER = (r"(?:\s+(?:field|one|question))?(?:\s+(?:(?:that|which)\s+)?(?:(?:is|that's|we|you|the org|our org|have|has|had|exists|already|there|in (?:the|our|your|my) org)\b\s*)+(?<!\s))?"
         r"(?:\s+instead(?: of (?:(?:making|adding) )?(?:a|the) new (?:one|field))?)?")
# What may stand before a clause in its own part of the sentence. "Do not", "Fern wants to" and "maybe" are none of these
LEADS = frozenset("yes yep yeah yup ok okay sure great perfect good please thanks thank you go ahead build make create do it this that the form can just now also then so let's we'll".split())
# A name nobody put in quotes: capitals, with small words between them. Any other word may be where the name ended and something else began
SMALL = frozenset("of the for a an and & to in at on our de la".split())
NOT_A_NAME = re.compile(r"\b(?:if|when|once|after|before|unless|until|till|while|but|except|also|then|pending|provided|assuming|subject|only|not|no|never|without|wait|hold|maybe|perhaps|because|since|so|"
                        r"instead|later|soon|today|tonight|tomorrow|next|first|approv\w*|please|thanks|yes|you|we|i|it|they|he|she)\b", re.I)

# "We will send the photo later": what the reply said is still missing, promised, and nothing to change now. Only those things: "we will send our answer later" is no yes
MISSING = r"(?:photos?|pictures?|images?|logos?|banners?|files?|waivers?|wording|texts?|contacts?|persons?|names?|emails?|address(?:es)?|phone|numbers?|links?|details)"
PROMISED = re.compile(rf"(?:^|(?<=[.!\n]))\s*(?:we|i)(?:\s+will|\s+can|['\u2019]ll)\s+(?:send|share|provide|email)\s+(?:(?:you|the|our|your|its|a|an|and|for it|contact|waiver)\s+|{MISSING}(?:,\s*|\s+))+"
                      r"(?:later|soon|separately|afterwards?)\s*(?:[.!]|$)", re.I)


def _org_read(drawn: dict | None) -> dict:
    read = ((drawn or {}).get("intake") or {}).get("org_read") or {}
    return {} if read.get("other") else read


def _name(plan: dict | None) -> str:
    return " ".join(str(((plan or {}).get("template") or {}).get("Name") or "").split())


def _bare(field: dict) -> str:
    return str(field.get("field") or "").replace("*__", "")


def _at(plan: dict, row: list) -> list[tuple]:
    """The question an offer was made for: its object and its source id, never its field's name or its label, which another question can have too."""
    import orgdesign
    return [(f, of) for f, of in orgdesign._fields(plan) if row[4] and f.get("source_id") == row[4] and orgdesign.guestread.object_of(of, None) == row[3]]


def asked(drawn: dict | None) -> dict:
    """{"name": the taken name, "" when none was asked for, "fields": [[the question, the org's field, the new field, its object, its source id]]}: the org's fields the reply
    offered, from the org's answer or from its library (nearfield)."""
    import orgdesign
    read, rows = _org_read(drawn), []
    for r in read.get("renamed") or []:
        if len(r) > 3 and r[3].get("source_id"):  # a plan drawn by an earlier release has rows of three
            rows.append([*r[:3], r[3].get("object"), r[3].get("source_id")])
    near = {m.get("source_id"): m for m in (drawn or {}).get("library_matches") or [] if isinstance(m, dict) and m.get("kind") == "near" and "Ask with the draft" in str(m.get("line"))}
    for f, of in orgdesign._fields(drawn or {}):
        obj = orgdesign.guestread.object_of(of, None)
        if f.get("new_field") and f.get("source_id") in near and not any(r[4] == f["source_id"] for r in rows) and orgdesign.alone(drawn, f):
            rows.append([str(f.get("label") or near[f["source_id"]]["field"]), near[f["source_id"]]["field"], _bare(f), obj, f["source_id"]])
    def free(r):  # nobody else on this form saves there, and it was not offered to one before: a yes never puts two questions on one field (issue 753)
        mine = next((f for f, of in orgdesign._fields(drawn or {}) if f.get("source_id") == r[4] and orgdesign.guestread.object_of(of, None) == r[3]), None)
        if orgdesign.orgfacts.developer(r[1]).casefold() in orgdesign.samefield.promised(drawn or {}, mine, r[3]):
            return False
        return not any(_bare(f) == r[1] and orgdesign.guestread.object_of(of, None) == r[3] and f.get("source_id") != r[4] for f, of in orgdesign._fields(drawn or {}))
    rows = [r for n, r in enumerate(rows) if free(r) and not any((x[1], x[3]) == (r[1], r[3]) for x in rows[:n])]
    return {"name": str(read.get("name_taken") or (_name(drawn) if read.get("same_name") else "")), "fields": rows}


def _leads(words: str, at: int) -> bool:
    """Whether nothing in the clause's own part of the sentence stands before it but a yes or "build it". What is in another part stays in the words, and is read."""
    if re.match(r"\s*(?:[,;]|(?:and|but|plus)\b)", words[at:], re.I):
        return True
    part = re.split(rf"[.!;,:\n{GIVEN}]|\b(?:and|but)\b", words[:at])[-1]
    return all(w in LEADS for w in re.findall(r"[^\s]+", part.casefold().replace("\u2019", "'")))


def _said_name(words: str) -> tuple[str, str]:
    """(the name these words give, the words without that clause): one in quotes, or one in capitals that ends where its sentence ends."""
    for pattern, quoted in ((rf"{NAMED}[{QUOTES}]([^{QUOTES}\n]+)[{QUOTES}]{ENDS}", True), (rf"{NAMED}(\w[^,;:.!?\n{QUOTES}{GIVEN}]*?){ENDS}", False)):
        for found in re.finditer(pattern, words, re.I):
            each = found[1].split()
            plain = quoted or not NOT_A_NAME.search(found[1]) and each[0] not in SMALL and each[-1] not in SMALL and all(w in SMALL or re.match(r"[(']?[A-Z0-9]|-$", w) for w in each)
            if plain and _leads(words, found.start()):
                return " ".join(each), words[:found.start()] + GIVEN + words[found.end():]
    return "", words


def _spoken(name: str) -> str:
    return re.sub(r"__c$", "", str(name).replace("*__", "")).replace("_", " ")


def _said_field(words: str, offers: list) -> tuple[list | None, str]:
    """(the one offer these words take, the words without that clause). Words that fit two of them take none."""
    hits = {}
    for n, row in enumerate(offers):
        called = "|".join(re.escape(x) for x in sorted({row[1], _spoken(row[1]), row[0]} - {""}, key=len, reverse=True))
        ways = [rf"\b(?:re-?use|re-?using|use|take)\s+{OWN}[{QUOTES}']?(?:{called})[{QUOTES}']?"]
        if len(offers) == 1:
            ways += [rf"\b(?:re-?use|re-?using)\s+{OWN}(?:one|field)\b", r"\b(?:use|take)\s+(?:(?:the|our|your|my)\s+)*(?:existing|org's|same|current)\s+(?:one|field)\b"]
        for way in ways:
            for found in re.finditer(rf"{TAKES}{way}{AFTER}{ENDS}", words, re.I):
                if _leads(words, found.start()):
                    hits[n] = found
    for n, found in hits.items():
        if any(k != n and f.start() < found.end() and found.start() < f.end() for k, f in hits.items()):
            continue
        return offers[n], words[:found.start()] + GIVEN + words[found.end():]
    return None, words


def given(words: str, wanted: dict) -> tuple[dict, str]:
    """({"name", "fields": rows of `asked`}, the words without them): only what was asked for or offered, each a clause of its own with nothing after it in its sentence. The
    words are read from every side, since one clause can end where the next begins."""
    out, rest, left = {"name": "", "fields": []}, str(words or ""), list(wanted.get("fields") or [])
    if "?" in rest:
        return out, rest
    while True:
        name, without = _said_name(rest) if wanted.get("name") and not out["name"] else ("", rest)
        if name and name.casefold() != wanted["name"].casefold() and len(name) <= 80:
            out["name"], rest = name, without
            continue
        row, without = _said_field(rest, left)
        if row is None:
            break
        out["fields"].append(row)
        rest = without
        left = [r for r in left if r is not row]
    return out, re.sub(r"\s*([,.;!?])(?:\s*\.)?", r"\1", re.sub(r"[ \t]+", " ", re.sub(rf"{GIVEN}+", "", rest))).strip(" ,;") if out["name"] or out["fields"] else rest


def less(state: dict, words: str) -> str:
    """The words without what they give that this build already does (state["asked_for"], approvedlist.take), and without what is only promised for later."""
    if re.search(r"(?m)^\s*>", words):
        return words  # a line quoted from somewhere: whose words the rest are is not certain
    words, wanted = PROMISED.sub(" ", words).strip() if PROMISED.search(words) else words, state.get("asked_for") or {}
    found, rest = given(words, wanted)
    if not (found["name"] or found["fields"]) or found["name"] and found["name"].casefold() != str(wanted.get("now")).casefold() \
            or any(row[3:] not in (wanted.get("on") or []) for row in found["fields"]):
        return words
    return rest


def speaks_against(state: dict, words: str) -> tuple[str, str] | None:
    """(the words, what they are) that make the WHOLE answer no yes, before anything is taken out of it: a condition, a doubt, a no, another org or a later time, wherever it
    stands. A change is not one here: each clause that gives what was asked reads as one, and what is left without them is read after this (readanswer.why_not).
    A name in quotes is covered, since its words are the name's; so is the "later" of what is only promised."""
    import yescheck
    whole = PROMISED.sub(lambda m: re.sub(r"(?:later|soon|separately|afterwards?)(?=\s*[.!]?$)", "", m[0], flags=re.I), words)
    whole = re.sub(rf"({NAMED})[{QUOTES}][^{QUOTES}\n]+[{QUOTES}]", r"\1Garden", whole, flags=re.I)
    return next((x for x in yescheck.against(state, whole, whole) if x[1] != "a change"), None)


def not_taken(state: dict, rest: str) -> tuple[str, str] | None:
    """What these words still say of a name or of an offered field, after what they give was taken out: it was not certain, so they are no yes to a build without it."""
    wanted = state.get("asked_for") or {}
    called = "|".join(re.escape(x) for row in wanted.get("fields") or [] for x in (row[1], _spoken(row[1])) if x)
    found = re.search(rf"\b(?:re-?us(?:e|ing)|use|using|take|taking)\b[^.!?\n]*?(?:{called})", rest, re.I) if called else None
    found = found or (re.search(rf"\b(?:name|call|title)\s+(?:it|this|that)\b[^.!?\n]*", rest, re.I) if wanted.get("name") else None)
    return (found[0].strip(), "a change") if found else None


def take(plan: dict, found: dict, choices=None, left: list | None = None) -> dict:
    """The plan with what the yes gave: its name, and each question on the org's own field, with that field's choices where they were read (`choices(object, field)`) and every
    rule on it compared with the value the org saves for the same choice. `left` gets each rule whose choice the org's field does not surely have: [row, where it stands, its value, the org's
    choices]; the caller then keeps the plan it had."""
    import checked
    import orgdesign
    import picklists
    same, controller = orgdesign.design("samechoice"), orgdesign.design("controller")
    held = [c for c in plan.get("components") or [] if isinstance(c, dict) and isinstance(c.get("checked"), dict) and not checked.problem(c, c["checked"].get("by"), checked.component_basis(plan, c))]
    if found["name"]:
        plan["template"]["Name"] = found["name"]
    for row in found["fields"]:
        was, obj = row[1], row[3]
        for field, of in [x for x in _at(plan, row) if _bare(x[0]) == row[2] and x[0].get("new_field")]:
            old, field["field"] = field["field"], ("*__" if str(field["field"]).startswith("*__") else "") + was
            field.pop("new_field"), field.pop("meaning_check", None), field.pop("add_values", None)
            offered = choices(obj, was) if choices and picklists.is_choice(field) else None
            if offered == [] and any(m.get("source_id") == row[4] and m.get("kind") == "near" for m in plan.get("library_matches") or [] if isinstance(m, dict)):
                offered = None  # the library offered it, since it has every choice of this question
            controller.follow(plan, field, old)
            if offered is None:
                continue
            theirs = not same.takes(field, offered)  # one it does not have: the form shows the field's own list
            if left is not None:
                left += [[row, at, value, [name for _, name in offered]] for at, value in same.unsure(plan, field, offered, theirs=theirs)]
            same.settle(plan, field, offered, theirs=theirs)
    for c in held if found["fields"] else []:  # checked as it was drawn: the same questions on another field of the same kind is no new design
        c["checked"] = checked.stamp(c["checked"]["by"], checked.component_basis(plan, c))
    return plan


def said(found: dict) -> list[str]:
    """What the yes gave, said back before the first change."""
    return ([f"The form is named {found['name']}, as you said."] if found["name"] else []) + [
        f"{question} uses your org's field {was} and its choices, as you said, so {now} is not made." for question, was, now, *_ in found["fields"]]


def not_moved(left: list) -> str:
    """Why an offered field was not taken, in the reply's words: each rule that needs a new value, and what it can be."""
    out = []
    for row in {json.dumps(r[0]): r[0] for r in left}.values():
        rules = list(dict.fromkeys((at, value) for r, at, value, _ in left if r == row))
        there = next(names for r, _, _, names in left if r == row)
        which = "; ".join(f"the rule on {at} looks for \"{value}\"" for at, value in rules[:5]) + (f"; and {len(rules) - 5} more" if len(rules) > 5 else "")
        out.append(f"I did not put {row[0]} on your org's field {row[1]}: {which}, and " + (f"none of that field's choices is surely the same one ({', '.join(there[:12])}{', ...' if len(there) > 12 else ''}). "
                   f"Tell me which of them each of these rules should look for" if there else "I could not read that field's choices. Tell me the choice each of these rules should look for")
                   + f", and I use {row[1]}. A yes to the question below makes the new field {row[2]} instead.")
    return " ".join(out)


def into_build(path, plan: dict, words: str, drawn: dict | None, lines, asks: dict) -> tuple[dict, list[str], str]:
    """(the plan with what this yes gives and the reply had asked for, what else the plan changes from the canvas, why an offered field was not taken): the build takes the name and the field itself, so
    nobody draws the form again for them and nobody asks twice. `lines(plan)`: canvasdrift's, against the canvas or against another drawing of it. asks: the question these words answer, as
    readanswer.why_not reads one: nothing is taken, and the plan's file stays as it is, unless the whole answer is a yes to it."""
    import orgdesign
    import orgfacts
    wanted = asked(drawn)
    import readanswer
    found = given(words, wanted)[0]
    if not (found["name"] or found["fields"]) or readanswer.why_not({**asks, "asked_for": {**wanted, "now": found["name"], "on": [r[3:] for r in found["fields"]]}}, words):
        return plan, lines(plan, None), ""
    facts = orgfacts.as_read(path.parent)  # a yes can come an hour after the reply
    choices = lambda obj, name: orgdesign._choices(facts, obj, name) if facts else []  # noqa: E731  [] when nobody could read them
    before, left = json.dumps(plan, sort_keys=True), []
    taken = take(json.loads(json.dumps(plan)), found, choices, left)
    if left:
        return plan, lines(plan, None), not_moved(left)
    plan = taken
    if json.dumps(plan, sort_keys=True) != before:
        path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    return plan, lines(plan, take(json.loads(json.dumps(drawn)), found, choices)), ""


def on_fields(plan: dict, wanted: dict) -> list[list]:
    """The questions, [object, source id], that are on the org's field this reply offered them."""
    return [row[3:] for row in wanted.get("fields") or [] if any(_bare(f) == row[1] and not f.get("new_field") for f, _ in _at(plan, row))]
