"""What a yes may say beside itself: a statement of what the question already proposed, said again or accepted (issue 705: "Yes, go ahead and build it.
Reuse the Address component for 8 Garden Address. Billing street on Text Question 8 is fine." was refused). Each statement is held against the
very plan the question was asked about: its questions and the field each saves on, its sections, its pages, the components it offered, the
choices it changed and the pictures it leaves out. One that is true there, and says nothing else, is taken out of the words; the rest has to be a
plain yes by itself (chatbuild.yes_pattern). So a statement that is not what the plan does, a condition, a doubt, a no, a question or a new
request stays in the words, and the answer is refused as before. Used by chatbuild.py. Python 3 standard library only.
"""
from __future__ import annotations

import re

import chatcreates  # the shared lib is on the path through chatbuild
import header

FINE = (r"(?:is|are|sounds|looks|seems|works|would be|will be)(?: just| all| totally| perfectly| absolutely)?(?: (?:fine|ok|okay|good|great|right|correct|perfect|alright))"
        r"|works|work")
TAIL = re.compile(rf" (?:{FINE})(?: (?:with|by|for|to) (?:me|us))?(?: too| also| as well)?$")
LEAD = re.compile(r"^(?:(?:(?:i'm|i am|we're|we are) )?(?:fine|ok|okay|good|happy) with|(?:i|we) (?:accept|agree with|agree to|like)) ")
SAVES = re.compile(r"^(?:(?:please )?(?:put|keep|save|saving|store|leave|have|use) )?(?:the |our |my )?(?P<what>.+?)(?: (?:question|answer|field))?"
                   r"(?: (?:goes|going|stays|staying|saves|saved|saving|stored|sits|kept|lives|is|being))? (?:on|in|to|into|onto|under) (?:the |our )?(?P<where>.+?)(?: field)?$")
FOR = re.compile(r"^(?:(?:please )?(?:use|using|offer|offering|show|showing|put|keep|have) )?(?P<now>.+?) (?:for|instead of|in place of) (?P<was>.+)$")
WITHOUT = re.compile(r" without (?:the |a |any |its )?(?P<a>[a-z ]+?)(?:(?:,| and| or|, and) (?:the |a )?(?P<b>[a-z ]+?))?(?: for now)?$")
PICTURES = {"logo": "the logo in the design will not be on this form", "banner": "the banner picture in the design will not be on this form"}
BREAK = re.compile(r"(?:(?<=[.!;])\s+|\s*\n+\s*|,\s+(?:and\s+)?|\s+and\s+)")


def said(text) -> str:
    """A name or a statement as it is compared: its words alone, no case, one space between them."""
    return " ".join(re.findall(r"[^\W_]+(?:'[^\W_]+)?", str(text or "").replace("\u2019", "'").casefold()))


def field_words(api) -> set[str]:
    """How a person says a field: "FlowToolKit__Text_Question_8__c" is "text question 8", and its whole name is itself."""
    api = str(api or "").replace("*__", "")
    return {said(api), said(re.sub(r"__(?:c|s|pc)$", "", api).rsplit("__", 1)[-1])} - {""}


def facts(state: dict) -> dict:
    """What the plan behind the question holds, in words: `names` (each section, page and question), `on` {question: the fields it saves on},
    `choices` {(what is offered, what the original said)}."""
    plan = state.get("as_planned") or {}
    out = {"names": set(), "on": {}, "choices": set()}
    for page in plan.get("pages") or []:
        out["names"] |= {said(page.get(k)) for k in ("label", "Page_Label__c", "title")}
        for section in page.get("sections") or []:
            out["names"] |= {said(section.get(k)) for k in ("Header_Title__c", "Title__c")}
            whose = " ".join(w for w in said(section.get("Header_Title__c") or section.get("Title__c")).split() if not w.isdigit() and w != "address")
            block = ""  # the question an address block asks: its street part is the one that carries that question's words
            for field in section.get("fields") or []:
                label = said(field.get("label"))
                if not label:
                    continue
                out["names"].add(label)
                part = field.get("control") == "Address" and field.get("variant")
                block = label if part == "Address" else block if part else ""
                if part == "Address":
                    continue
                on = field_words(field.get("field")) | ({said(field.get("field_label"))} - {""})
                for name in {label, *([f"{whose} {label}".strip()] if part else []), *([block] if part == "Street" and block else [])}:
                    out["on"].setdefault(name, set()).update(on)
    for change in chatcreates.changed_choices(plan):  # "Phone Type: Home takes the place of Landline"
        now, _, was = change.split(": ", 1)[-1].partition(" takes the place of ")
        out["choices"] |= {(said(now), said(was))} if was else set()
    out["names"] -= {"", *(said(m.get("section")) for m in state.get("library") or [] if not m.get("by_default"))}  # its name may mean the component as well
    return out


def true_of(clause: str, known: dict) -> bool:
    """Whether a clause only says what the plan already does."""
    text = clause.strip(" .!,;\"\u201c\u201d")
    if not text or "?" in text:
        return False
    text = re.sub(r"\s+", " ", text.replace("\u2019", "'").casefold())
    bare = TAIL.sub("", LEAD.sub("", text))
    accepted = bare != text
    placed = SAVES.match(bare)
    if placed and said(placed["where"]) in known["on"].get(said(placed["what"]), ()):
        return True
    swapped = FOR.match(bare)
    if swapped and (said(swapped["now"]), said(swapped["was"])) in known["choices"]:
        return True
    return accepted and said(re.sub(r"^(?:the |our |my )", "", bare)) in known["names"]


def component(state: dict, clause: str, named) -> str | None:
    """A clause that accepts a component the question offered ("the Address component is fine"), as the words that name it, which
    chatbuild.library_named reads. None: it is not one, or it may as well mean the section."""
    text = re.sub(r"\s+", " ", clause.replace("\u2019", "'")).strip(" .!,;")
    bare = TAIL.sub("", LEAD.sub("", text.casefold()))
    if bare == text.casefold() or "?" in text:
        return None
    if not re.search(r"\b(?:re-?us(?:e|ing)|component)\b", bare):
        return None
    bare = bare if re.search(r"\bre-?us(?:e|ing)\b", bare) else f"reuse {bare}"
    names, unknown, rest = named(state, f"yes, {bare}")
    return bare if names and not unknown and rest == "yes" else None


def without_pictures(state: dict, clause: str) -> str:
    """The clause less "without the logo", when the question says that picture will not be on the form. "Without images" is every image: it
    is taken only when the form shows none the question did not say (the package's photo on a banner with no picture is one)."""
    question = str((state.get("question") or {}).get("text") or "").casefold()
    end = re.search(r"[\s.!,;]*$", clause).start()
    found = WITHOUT.search(clause[:end].casefold())
    if not found:
        return clause
    left_off = {k for k, line in PICTURES.items() if line in question}
    plan = state.get("as_planned")
    none_left = bool(left_off) and bool(plan) and all(role in left_off or shows == "off" or (role, shows) == ("logo", "none") for role, shows in header.pictures(plan).items())

    def known(name) -> bool:
        name = re.sub(r"^(?:the|a) ", "", name.strip())
        return name in ("pictures", "images", "picture", "image") and none_left or re.sub(r" (?:picture|image|photo)$", "", name) in left_off
    return clause[:found.start()] + clause[end:] if all(known(x) for x in (found["a"], found["b"]) if x) else clause


def left_of(state: dict, words: str, named) -> str:
    """The words less every statement that is true of the plan the question was about. `named`: chatbuild.library_named."""
    if not state.get("as_planned") and not state.get("library"):
        return words
    known = facts(state)
    pieces, at = [], 0  # [the clause, what stands after it]
    for gap in BREAK.finditer(words):
        pieces.append([words[at:gap.start()], gap[0]])
        at = gap.end()
    pieces.append([words[at:], ""])
    out, n = [], 0
    while n < len(pieces):
        for end in range(len(pieces), n, -1):  # the longest first: a question's own words may hold a comma or an "and"
            clause = "".join(a + b for a, b in pieces[n:end - 1]) + pieces[end - 1][0]
            if true_of(clause, known):
                break
            again = component(state, clause, named)
            if again:
                out.append([again, pieces[end - 1][1] or ""])
                break
        else:
            out.append([without_pictures(state, pieces[n][0]), pieces[n][1]])
            end = n + 1
        n = end
    if out == pieces:
        return words
    return re.sub(r"(?:\s*,)?\s+(?:and)?\s*$|,\s*$", "", "".join(a + (b if a else "") for a, b in out)).strip()
