"""Whether an answer is a yes to the question it was given to: the one reading of it, apart from the file and the requests that wait for it (chatbuild.py).

    why_not(state, words)     why these words are no yes to this question, None when they are one
    build_new(state, words)   the sections they ask to build new, where the question reuses a component
    library_named(...)        the component library matches they name
    org_names, other_org      the question's own org, and another one a yes names

What a clause says again is restates.py's, and what speaks against a yes is yescheck.py's. Nothing here reads or writes a file. Python 3 standard library only."""
from __future__ import annotations

import collections
import re
import restates
import plainyes
import samechange
import whatiswritten
import yescheck
import yesgives

# The whole answer has to be a plain yes, in the words of its own question: the verbs and the things the question names (state["yes_to"]),
# its org's whole name, and nothing after them. Anything else is asked again.
YES_WORD = r"(?:yes|yep|yeah|yup)"
NICE = (r"(?:please|thanks|thank you|now|correct|confirmed|i confirm|i agree|i do|that's (?:right|fine|correct|good)|that works(?: for me)?|(?:sounds|looks) good(?: to me)?|perfect|"
        r"go ahead|go for it|do it|do that|do this|please do|you can|" + YES_WORD + ")")
# Words that only ask for it to go faster (issue 442): none of them names a thing, a place, a time to wait for or a condition.
HURRY = r"(?:hurry(?: up)?|quick(?:ly)?|fast|right (?:now|away)|straight away|asap|let's go|let's do it|do it now)"
# A verb that means the question's own action (issue 442): "deploy" is a create, a build or an add said in a developer's words. Only these;
# a verb for another action (assign, delete, publish, send) is never one.
# "Build it" is what the person came for, so it is a yes to every question about creating what the build needs (issue 676), and never to
# giving somebody access. "Build the form" names another step, so only the question about the whole build takes it (BUILD_IT, EVERYTHING).
SAME_ACT = {"create": ("deploy", "build"), "build": ("deploy",), "make": ("deploy", "build"), "add": ("deploy", "build")}
# "Set that up" is a yes to every question about creating something or setting it up (issue 696), and like "build it" never to giving access
SETS_UP = frozenset(("create", "make", "build", "add", "save", "deploy", "set up", "name", "set", "use"))
BUILD_IT = r"(?:please )?(?:go ahead and )?(?:you can )?build (?:it all|all of it|everything|the (?:whole )?form)"
EVERYTHING = r"(?:to )?(?:all of (?:it|this|that)|everything(?: named here)?|it all|the whole (?:thing|build)|the lot)"
# "Go ahead and make those changes" is the plain yes to an update (issue 694). Only words for the change as a whole: a yes that names one
# part of it ("change the label back"), or adds to it, is not one of these.
_CHANGES = r"(?:(?:all )?(?:of )?(?:the|these|those|my|your) |all )?(?:change|update|edit)s?"
CHANGE_IT = (rf"(?:please )?(?:go ahead and )?(?:you can )?(?:(?:make|apply|save|do) (?:it|this|that|them|all of (?:it|them|this|that)|{_CHANGES})|change (?:it|them)"
             rf"|update (?:it|the form|my form|this form) with {_CHANGES})(?: (?:to|on|in) (?:it|(?:the|my|this) form))?"
             rf"|(?:please )?(?:go ahead|proceed|go on|continue) with (?:it|this|that|them|{_CHANGES})|(?:to )?all of (?:these|those|the) (?:changes|updates|edits)|(?:to )?(?:all )?(?:these|those|the) (?:changes|updates|edits)")
BEFORE = r"(?:(?:ok|okay|sure|great|perfect|please|thanks|thank you|that works(?: for me)?|(?:sounds|looks) good(?: to me)?),? )"
TYPED = frozenset("\u2018\u2019\u201c\u201d\u2013\u2014\u2026\u00a0\t\n\r")  # what a keyboard makes of quotes, dashes and spaces
SHOWN_WHOLE = 400  # a longer message is shown cut where its words are said again, and read whole
HEDGES = "if|but|when|once|after|unless|only|except|as|and then|then|with|without|not|until|before"
NO = re.compile(r"^(?:no(?! (?:problem|worries)\b)|nope|nobody|no one|none|don't(?! worry\b)|do not(?! worry\b)|stop|cancel|not now|not yet)\b", re.I)
AGAIN = re.compile(r"\AYou answered: \"[^\n]*\"\. I did not take that as a yes, so I am asking again:\n")


def as_asked(text) -> str:
    """A question's own words, without the lines that say what was refused and that the draft is another one, and the one that says which word writes."""
    return AGAIN.sub("", whatiswritten.without_line(text)).removesuffix(" " + plainyes.REPLY)


def unseen(c: str) -> bool:
    return not c.isprintable() and c not in "\t\n\r\u00a0"


def one_line(words: str) -> str:
    """A person's words on one line, whole unless it is long, and anything that cannot be seen said."""
    said = re.sub(r"\s+", " ", "".join(f"[U+{ord(c):04X}, which cannot be seen]" if unseen(c) else c for c in str(words))).strip()
    return said if len(said) <= SHOWN_WHOLE else f"{said[:300]}... ({len(str(words))} characters in all)"


def plain(text) -> str:
    """Words as they are compared: no case, and every stop or dash between two parts is one comma."""
    text = re.sub(r"\s+", " ", str(text or "").replace("\u2019", "'")).casefold()
    text = re.sub(r"[\"\u201c\u201d]", "", text)
    text = re.sub(r"(?:\s+[-\u2013\u2014]+(?=\s|$)|[,;:.!]+(?=\s|$))", ",", text)
    return re.sub(r"\s*,[\s,]*", ", ", text).strip(" ,'")


def yes_pattern(state: dict) -> re.Pattern:
    """What a yes to this file's question may say. `yes_to`: {"do": verbs, "what": nouns, "names": what the question calls it, when it is
    one thing, "count": how many there are, "who": who gets it, "where": what may follow, "said": the question's own words a
    yes may say back, "alone": words that are a whole yes to this one question with no yes in them, as "I'm sure" is to "Are you
    sure ...?"}. Without one: a yes, and nothing about what. A sentence that says the question's own words again (RESTATED) may follow."""
    to = state.get("yes_to") or {}

    def any_of(items) -> str:
        return "(?:" + "|".join(re.escape(plain(x)) for x in sorted({i for i in items if plain(i)}, key=lambda i: -len(i))) + ")"

    count, nouns, names = to.get("count", 1), to.get("what") or [], [n for n in to.get("names") or [] if plain(n)]
    how_many = rf"(?:{'|'.join(x for x in (str(count), NUMBER_WORDS.get(count), 'both' if count == 2 else None, 'all') if x)})" if count > 1 else r"(?:one|single)"
    things = ["it", "this", "that", *(["them", "these", "those", "all of it"] if to.get("many") else [])] if count == 1 else ["them", "these", "those", "it", "all of them", "all of these", "all"] + (["both", "both of them"] if count == 2 else [])
    forms = [rf"(?:{'|'.join(things)})"]
    if nouns:
        noun = any_of(nouns)
        forms.append(rf"(?:all )?(?:the |this |that |these |those |a |an |my |both )?(?:{how_many} )?(?:new )?{noun}" + (rf"(?: (?:named |called )?{any_of(names)})?" if names else ""))
    if names:
        forms.append(rf"(?:the )?{any_of(names)}" + (rf"(?: {any_of(nouns)})?" if nouns else ""))
    act = r"(?!)"
    if to.get("do"):
        who = rf"(?:{any_of([*(to.get('who') or []), 'them', 'him', 'her'])} )?" if to.get("who") else ""
        where = [*(to.get("where") or []), *(f"to {w}" for w in [*(to.get("who") or []), *(["them", "him", "her"] if to.get("who") else [])])]
        same = [] if {"assign", "give"} & set(to["do"]) else [s for v in to["do"] for s in SAME_ACT.get(v, ())]  # giving someone access is never "deployed"
        # the verb alone is the question's own action too ("yes, deploy", issue 442): what it acts on, when said, is still only what the question names
        # "there" is the question's own org said back ("create the 16 fields there", issue 627): the question names one org, and another is never "there"
        act = rf"(?:please )?(?:go ahead and )?(?:you can )?{any_of([*to['do'], *same])}(?: {who}(?:{'|'.join(forms)})" + (rf"(?: {any_of(where)})?" if where else "") + "(?: there)?)?"
        if SETS_UP & set(to["do"]) and not {"assign", "give"} & set(to["do"]):
            it = "|".join([*forms, "it|this|that", *(["it all", "everything"] if state.get("whole") or to.get("many") else [])])
            act = rf"(?:{act}|(?:please )?(?:go ahead and )?(?:you can )?(?:set up(?: (?:{it}))?|set (?:{it}) up|get (?:{it}) set up)" + (rf"(?: {any_of(where)})?" if where else "") + "(?: there)?)"
        act = rf"(?:{act}|{BUILD_IT})" if state.get("whole") else act
        act = rf"(?:{act}|(?:(?:please )?{any_of([*to['do'], 'do'])} )?{EVERYTHING})" if state.get("whole") else act
        act = rf"(?:{act}|{CHANGE_IT})" if "update" in to["do"] else act
    text, said = as_asked(state["question"].get("text")), repeats(state)
    again = {"go on": r"(?:please )?(?:go on|carry on|continue)(?: from here)?", "once more": r"(?:please )?(?:send|try) it (?:again|once more)"}
    more = next((p for words, p in again.items() if re.search(rf"\bShall I (?:send it )?{words}(?: from here)?(?: in [^\n]+)?\?$", text)), r"(?!)")
    own = re.search(r"\bShall I ([^\n]+)\?$", text)  # its own last line said back is always a yes
    own = re.escape(without_org(plain(own[1]), org_names(state))) if own else r"(?!)"
    alone = any_of(to["alone"]) if any(plain(x) for x in to.get("alone") or []) else r"(?!)"
    part = rf"(?:{NICE}|{HURRY}|{act}|{own}|{more}|{alone}|{any_of(said) if said else '(?!)'}|{restated(said)}|{later_steps(state)})"
    return re.compile(rf"^{BEFORE}{{0,3}}(?:{act},? )?(?:{YES_WORD}|{alone})(?:,? (?:and )?{part})*$")


# Going on to the later steps the question itself announces (issue 627): "then carry on with access and the form". Only the steps it lists
# (`yes_to`'s "later", each while the question that is asked says it), joined by and, commas or then: the yes still covers this question's
# change alone, and each later step asks its own question. Anything else after it (a condition, a change, another step) is not taken.
GO_ON = r"(?:carry on|go on|continue|move on|proceed|keep going)"


def announced(state: dict) -> list[str]:
    """The later steps a yes may name: those the script lists, while the question that is asked says each of them."""
    text = plain(as_asked(state["question"].get("text")))
    return [x for x in (state.get("yes_to") or {}).get("later") or [] if plain(x) and re.sub(r"^the ", "", plain(x)) in text]


def later_steps(state: dict) -> str:
    """A clause that only goes on to the steps this question announces, as one pattern; one that never matches when it announces none."""
    steps = announced(state)
    if not steps:
        return r"(?!)"
    step = "(?:" + "|".join(re.escape(plain(x)) for x in sorted(set(steps), key=lambda i: -len(i))) + ")"
    many = rf"{step}(?:(?:,| and|, and|, then| then| and then|, and then) {step})*"
    return rf"(?:(?:and )?(?:(?:then|after that|afterwards|next),? )?(?:please )?{GO_ON}(?: (?:with|to|on to|onto))? {many}|(?:and )?then {many})"


# A sentence that says again, in other words, what the question itself says (issue 293): only for the question's words listed here, and
# only while the question that is asked says them (repeats). None of them asks for anything: a sentence that adds a request, a change, a
# condition, a time or another target is not one of them, and the question is asked again.
_IT = r"(?:it|this|that|the set|this set|that set|the permission set|this permission set|that permission set)"
RESTATED = {"given to nobody": (rf"(?:please )?(?:don't|do not) (?:assign|give) {_IT} to (?:anyone|anybody)", rf"(?:please )?(?:assign|give) {_IT} to (?:nobody|no one)",
                                rf"(?:please )?(?:don't|do not) assign {_IT}", rf"(?:please )?leave {_IT} unassigned", rf"{_IT} (?:stays|is) unassigned",
                                rf"(?:nobody|no one) (?:gets|has) {_IT}")}


def access_restated(said: str) -> tuple:
    """The question's "with Read and Edit on these 2 fields" said back as "with access to those fields" (issue 344): only the fields the
    question lists (this, these, those, the new ones, both, its own count), never "all", "every", "full" or "more" fields."""
    found = re.fullmatch(r"with read and edit on (?:this field|these (\d+) fields)", plain(said))
    if not found:
        return ()
    if not found[1]:
        return (r"(?:with )?access to (?:this|that|its|the new) (?:new )?field",)
    count = "|".join(x for x in (found[1], NUMBER_WORDS.get(int(found[1]))) if x)
    return (rf"(?:with )?access to (?:(?:these|those|its)(?: (?:{count}))?|both|the (?:{count})|the new)(?: new)? fields", r"(?:with )?access to them")


def restated(said: list[str]) -> str:
    """The sentences that say again what these words of the question say (RESTATED), as one pattern; one that never matches when there are none."""
    found = [p for x in said for p in (*RESTATED.get(plain(x), ()), *access_restated(x))]
    return "(?:" + "|".join(found) + ")" if found else r"(?!)"


def repeats(state: dict) -> list[str]:
    """What a yes may say back of its question besides the change itself: only what the script that asks it lists (`yes_to`'s "said"), whole,
    and only while it stands in the question that is asked now."""
    return [x for x in (state.get("yes_to") or {}).get("said") or [] if plain(x) and plain(x) in plain(as_asked(state["question"].get("text")))]


NUMBER_WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def org_names(state: dict) -> list[str]:
    org = state.get("org") or state["namespace_check"].get("name")
    return sorted({x for x in (state["namespace_check"].get("name"), org, str(org or "").split(", through the ")[0]) if x}, key=len, reverse=True)


def without_org(said: str, names: list[str], repeated=()) -> str:
    """The words less "in <the whole name of the question's own org>", wherever it stands. A longer name is another org's, unless what
    makes it longer is, whole, what the question itself says (`repeated`)."""
    then = "".join(rf"| {re.escape(plain(x))}" for x in repeated)
    for name in names:
        said = re.sub(rf"(?:^|(?<= ))(?:in|on) (?:the )?(?:org )?{re.escape(plain(name))}(?: org)?(?=$|,| (?:the|this|that|these|those|a|an|it|them|please|now|thanks|thank)\b{then})", "", said)
    return plain(said)


ORG_WORDS = frozenset("org orgs production prod live sandbox sandboxes scratch uat qa sit test testing staging stage dev development developer training demo full partial".split())
NOT_AN_ORG = frozenset("""a an the this that these those it its them they we i you my our your please thanks thank now yes yep yeah no not ok okay sure great and or so for to
    then later today tomorrow tonight next monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october
    november december spring summer autumn fall winter english spanish french case general principle""".split())


def like_an_org(named: str) -> bool:
    """Whether words read as an org's name: they start as a name does, or say what kind of org it is. Other words are not called an org."""
    some = [w for x in named.split() if (w := x.strip("().,;:!\"'"))]
    if any(w.casefold() in ORG_WORDS for w in some[:5]):
        return True
    return bool(some) and some[0].casefold() not in NOT_AN_ORG and some[0][0].isupper() and not named.isupper()


def longer_org(rest: str) -> bool:
    """Whether what follows the org's own name, as typed, makes it another org: more of a name, or a second org."""
    if not re.match(r"[\s(\u2013\u2014-]", rest):
        return bool(re.match(r"[^,.;:!?\"'\u201d\u2019]", rest))  # "Riversides"
    rest = rest.strip(" -\u2013\u2014")
    second = re.match(r"(?:and|or|plus|&|\+) (?:also )?(?:in |on )?(?:the )?", rest, re.I)
    if second:
        return like_an_org(rest[second.end():])
    return bool(re.match(r"\(?\d", rest)) or like_an_org(" ".join(rest.split()[:1]))


def other_org(state: dict, words: str, names: list[str]) -> str | None:
    """The org a yes names that is not the question's; None when it names none, or what it says there is no org's name."""
    pattern, said = yes_pattern(state), re.sub(r"\s+", " ", words).strip(" .!\"'")
    found = re.match(r"^in (.+?),? (yes\b.*)$", said, re.I)
    named = found[1] if found and pattern.match(plain(found[2])) else None
    at = next((m for m in re.finditer(r" in (?:org )?", said, re.I) if pattern.match(plain(said[:m.start()]))), None)
    named = (named or (said[at.end():] if at else "")).strip(" ,")
    for name in names:
        if named.casefold().startswith(name.casefold()):
            return named if longer_org(named[len(name):]) else None
    named = re.split(rf",? (?:{HEDGES})\b", named, flags=re.I)[0]
    return named if like_an_org(named) else None


def odd(state: dict, words: str) -> str | None:
    """A character that cannot be compared as plain words: none of a keyboard's own, and not in the question or its names either (one that
    cannot be seen never is: repr writes it out)."""
    to = state.get("yes_to") or {}
    known = set(repr([as_asked(state["question"].get("text")), org_names(state), to.get("names"), to.get("who")]))
    known |= {c for x in known for c in (x.upper(), x.lower()) if len(c) == 1}
    return next((c for c in words if not (c in TYPED or " " <= c <= "~" or c in known)), None)


PICTURE = re.compile("[\u2600-\u27bf\u2b00-\u2bff\U0001f300-\U0001faff]\ufe0f?(?:\u200d[\u2600-\u27bf\U0001f300-\U0001faff]\ufe0f?)*")


def less_pictures(words: str) -> str:
    """The words less a phone's little pictures, which say nothing beside a yes (yescheck.AGAINST reads the ones that say no)."""
    return PICTURE.sub(" ", words) if re.search(r"[A-Za-z]", words) else words


# How a yes names a component the build question offered (issue 668: "reuse our Emergency Contact" was refused, only "your", "the" and
# "my" being known). The offered name is found first, wherever it stands, and the ordinary words that take it are read around it: a verb, whose
# it is, what it is, for which section. What is left has to be a plain yes by itself (yes_pattern), so a no, a doubt, a condition, a
# question, a change or a component nobody offered always leaves a word that is not one, and the answer is refused.
_PICK = "\ue000"  # a name of the question's own, in the words as they are compared: in no keyboard's text
_WHOSE = r"(?:(?:our|your|the|my|this|that|its|their|org's|existing|own|current|same|saved|shared|suggested|matching|of|one|you|found|we|already|have) )*"
_WHAT = (r"(?: (?:form |library )?(?:component|components|block|blocks|section|sections|form|one|piece))?"
         r"(?: (?:that )?(?:we|you|i)(?: already)? (?:have|found|suggested|offered)(?: already)?)?(?: (?:from|in) (?:our|your|the|my) (?:component )?(?:library|org))?")
_SOFT = r"(?:(?:i'd like to|i would like to|we'd like to|we would like to|i want to|we want to|you can|let's|please|also|just|and|to|do) )*"
_VERB = (_SOFT + r"(?:re-?using|re-?use|using|use|keeping|keep|including|include|going with|go with|bringing in|bring in|pulling in|pull in|taking|take|picking|pick|with|"
         r"yes to|yes for|yes on)")
# With no name: "reuse it" when one was offered, "reuse both" or "use all of them" when several were
_ONE = (_SOFT + r"(?:re-?(?:use|using) (?:it|that|this|ours|yours|mine|" + _WHOSE + r"(?:component|block|one))|"
        r"(?:use|using|keep|keeping|go with|with|yes to) (?:ours|(?:our|your|the) " + _WHOSE + r"(?:component|block)))")
_ALL = (_SOFT + r"(?:re-?(?:use|using) (?:them|these|those|" + _WHOSE + r"(?:components|blocks|ones))|"
        r"(?:re-?use|re-?using|use|using|keep|keeping|go with|with|yes to) (?:BOTH|all)(?: (?:of )?(?:them|these|those|" + _WHOSE + r"(?:components|blocks|ones)))?)")
_TAIL = (r"(?:,? (?:too|as well|also|please|as it is|as is|there|again|for (?:it|that|this|that one|that section|this section|the section|that part)|"
         r"instead of (?:a new one|making a new one|building a new one|building it new|building new|making it new)|rather than (?:a new one|building a new one|building it new)))*")


def _words(name) -> str:
    """A component's name as a person types it: "Grant | References" and "Grant_References" are both "grant references"."""
    return re.sub(r"[\s|_/&()\[\]-]+", " ", plain(name).replace(",", " ")).strip()


def with_earlier(state: dict, words: str) -> dict:
    """The state with the components an earlier build of this form offered beside the ones its question shows (issue 740), when the words ask to reuse one of them by
    its own name. Nobody was shown them now, so no other word stands for one: not "it" or "all", and not its section's title."""
    said = f" {_words(words)} "
    if any(m.get("earlier") for m in state.get("library") or []) or not re.search(r"\bre[- ]?us(?:e|es|ing)\b", said):
        return state
    named = [m for m in state.get("offered_before") or [] if any(_words(m.get(k)) and f" {_words(m.get(k))} " in re.sub(r"[.,;:!]", " ", said) for k in ("name", "label"))]
    return {**state, "library": [*(state.get("library") or []), *({**m, "earlier": True} for m in named)]} if named else state


def offered(state: dict) -> dict:
    """{the words that name it: (the component, its section or None)} for every library match the question lists: its name, its label,
    and its section's title ("reuse our References") while only one match is for a section called that."""
    keys, titles = {}, collections.Counter(_words(m.get("section")) for m in state.get("library") or [])
    for match in state.get("library") or []:
        if _words(match.get("label")) and len({m["name"] for m in state["library"] if _words(m.get("label")) == _words(match["label"])}) == 1:
            keys[_words(match["label"])] = (match["name"], None)  # two components with one label: only their own names say which (issue 689)
    keys.update({_words(match["name"]): (match["name"], None) for match in state.get("library") or [] if _words(match.get("name"))})
    for match in state.get("library") or []:
        title = _words(match.get("section"))
        if title and titles[title] == 1 and not match.get("earlier"):
            keys.setdefault(title, (match["name"], match["section"]))
    return keys


def library_named(state: dict, words: str) -> tuple[list[str], list[str], str]:
    """A yes to a build question that listed component library matches (issue 545) may name the ones to reuse ("Yes, build it, and
    reuse our Emergency Contact"): (the match names said, the names said that are no match, the words without those clauses). One offered
    for several sections is every one of them, or "<name> for <section>" when the yes says which."""
    state = with_earlier(state, words)
    keys = offered(state)
    if not keys:
        return [], [], words
    said, order = plain(words), []
    sections = {}
    for match in state.get("library") or []:
        sections.setdefault(match["name"], {})[_words(match.get("section"))] = match.get("section")
    for key in sorted(keys, key=len, reverse=True):
        pattern = r"[\s|_/&()\[\]-]+".join(re.escape(w) for w in key.split())

        def mark(found, name=keys[key]) -> str:
            order.append([*name, _words(found[0])])
            return f"{_PICK}{len(order) - 1}{_PICK}"
        said = re.sub(rf"(?<![\w{_PICK}]){pattern}(?![\w{_PICK}])", mark, said)

    def beside(found) -> str:  # "our Emergency Contact for the Emergency Contact section": its own section, said beside it
        first, second = order[int(found[2])], order[int(found[3])]
        if first[0] != second[0] or second[2] not in sections[first[0]]:
            return found[0]
        first[1] = sections[first[0]][second[2]]
        return found[1]
    said = re.sub(rf"({_PICK}(\d+){_PICK}{_WHAT}) (?:for|in|as) {_WHOSE}{_PICK}(\d+){_PICK}(?: section)?", beside, said)
    every = list(dict.fromkeys(name for name, _ in keys.values()))
    if not order:  # no name, and a word for what was offered: one match, or all of them
        clause = _ONE if len(every) == 1 else _ALL.replace("BOTH", "both" if len(every) == 2 else "all")
        rest = re.sub(rf"(?:^|(?<=[\s,]))(?:and )?{clause}{_TAIL}(?=,|$| and )", lambda found: "yes" if found[0].startswith("yes ") else "", said)
        return (sorted(every), [], _joined(rest)) if rest != said else ([], _unknown(said), _joined(said))
    pick = rf"{_WHOSE}{_PICK}\d+{_PICK}{_WHAT}"
    several = rf"{pick}(?:(?:,? and |, )(?:also )?{pick})*"
    taken: set = set()

    def take(found) -> str:
        for name, section, _ in (order[int(n)] for n in re.findall(rf"{_PICK}(\d+){_PICK}", found[0])):
            taken.add(f"{name} for {section}" if section and len(sections[name]) > 1 else name)
        return "yes" if found[0].startswith("yes ") else ""  # "yes to our Emergency Contact" is a yes as well
    rest = re.sub(rf"(?:^|(?<=[\s,]))(?:and )?{_VERB} {several}(?: re-?used)?{_TAIL}(?=,|$| and )", take, said)
    rest = re.sub(rf"(?:^|(?<=, )|(?<=\band )|(?<=\bplus ))(?:also )?{several}{_TAIL}(?=,|$| and )", take, rest)  # the question's own rule: a yes that names it
    unknown = _unknown(rest)
    rest = re.sub(rf"{_PICK}(\d+){_PICK}", lambda m: order[int(m[1])][2], rest)
    return sorted(taken), unknown, _joined(rest)


def _unknown(said: str) -> list[str]:
    """What the words ask to reuse that the question never offered."""
    found = re.findall(rf"(?:^|, |\band |\byes )re-?use ([^,{_PICK}]+?)(?=,|$| and )", said)
    return [x for y in found if (x := re.sub(rf"^{_WHOSE}|{_WHAT}$", "", y).strip())]


def _joined(rest: str) -> str:
    """What is left of the words once a clause is taken out of them: the comma or the "and" that only joined it goes too."""
    rest = re.sub(r"(?:^|(?<=,))\s*(?:and|plus)(?=\s*(?:,|$))|(?:\s(?:and|plus))(?=\s*(?:,|$))", "", re.sub(r"\s+", " ", rest))
    return plain(re.sub(r"^\s*(?:and|plus)\s", "", re.sub(r"(,\s*)(?:and|plus) (?=,)", r"\1", rest)))


def reused_by_default(state: dict) -> list[dict]:
    """The matches this question reuses on a plain yes (issue 693)."""
    return [m for m in state.get("library") or [] if m.get("by_default")]


def why_not(state: dict, words: str) -> str | None:
    """Why these words are not a yes to this file's question, or None when they are one. The one gate: every script that writes on a yes comes here, and a yes is a plain one (samechange, issue 779)."""
    if not words.strip():
        return "There are no words in that answer"
    return None if plainyes.is_plain(words) else samechange.not_plain(words)


def reads(state: dict, words: str) -> str | None:
    """Why these words read as no yes, a yes that says its question again being one. Nothing is written to an org on this: it is what puts a name or a field they gave in the plan (yesgives.into_build), and the question asked next names both.
    A yes is refused for what speaks against it (yescheck.against), and never for a word nobody listed (issue 723). Only the person's own words count, never what they
    quote, and a doubt anywhere in them is no yes (issue 748)."""
    asked = state.get("question") or {}
    if state.get("full") and as_asked(asked.get("text")) == as_asked(state.get("ask")):  # the whole list, of which the question shows the short one (issue 821)
        state = {**state, "question": {**asked, "text": state["full"]}}
    own, quoted = yescheck.own_words(state, words)
    why = _why_not(state, own) if own.strip() else f"There is no yes in \"{one_line(words)}\""
    if quoted and not why:  # a yes in quotes beside theirs changes nothing: theirs has to be one without it
        rest = "" if quoted[0].startswith((">", "&gt;")) else yescheck.without_quoted_yes(own).strip()
        quoted = quoted if not rest or _why_not(state, rest) else None
    against = None if why else quoted or yescheck.doubt(state, own) or restates.another_change(state, own)
    return why or (f"I read \"{one_line(against[0]).strip(chr(34))}\" in your answer as {against[1]}" if against else None)


def _why_not(state: dict, words: str) -> str | None:
    if isinstance((state.get("question") or {}).get("text"), str):  # "You answered: ..." is what was refused, and no part of what is asked
        state = {**state, "question": {**state["question"], "text": as_asked(state["question"]["text"])}}
    state = with_earlier(state, words)
    strange, whole = odd(state, yescheck.agreed(state, less_pictures(words))), words  # looked at as it came, before anything is taken out of it
    if strange:
        return f"\"{one_line(whole)}\" holds a character that " + ("cannot be seen" if unseen(strange) else f"I cannot take as plain words ({strange})")
    asked = yesgives.less(state, words)  # the name and the field the reply itself asked for (issue 748), once the whole answer holds no condition, doubt or no
    against = (yesgives.speaks_against(state, words) if asked != words else None) or yesgives.not_taken(state, asked)
    if against:
        return f"I read \"{one_line(against[0])}\" in your answer as {against[1]}"
    words = asked
    whole, words = words, yescheck.agreed(state, less_pictures(words))
    names = org_names(state)
    a_yes = lambda text: bool(yes_pattern(state).match(without_org(plain(text), names, repeats(state))))  # noqa: E731
    if a_yes(less := restates.without_again(state, words)):  # the rest is a plain yes, and this only says what the question asks (issue 748)
        words = less
    if state.get("library") or not a_yes(words):  # not a plain yes as it is
        words = restates.left_of(state, words, library_named)  # what only says the question again asks for nothing (issues 705 and 713)
    told, unknown, said = library_named(state, words)
    if unknown:
        valid = "; ".join(f"{m.get('label') or m['name']} ({m['name']})" for m in state.get("library") or [])
        return f"{', '.join(unknown)} is not a component library match this question names: the matches are {valid}"
    defaults = reused_by_default(state)
    if told and re.search(r"\b(?:just|only)\b", plain(words)) and any(not any(n in (m["name"], f"{m['name']} for {m.get('section')}") for n in told) for m in defaults):
        return f"This question reuses {' and '.join(str(m.get('label') or m['name']) for m in defaults)}, and \"{one_line(words)}\" may mean fewer"
    if a_yes(said) and not yescheck.AGAINST.search(whole):
        return None
    if not yescheck.affirmed(state, whole):
        return f"There is no yes in \"{one_line(whole)}\""
    other = other_org(state, words, names)
    if other:
        return f"You said {other}, and the question is about {state['namespace_check'].get('name') or (names[0] if names else 'the org it was asked in')}"
    if told and re.search(r"\bor\b", plain(said)):
        return f"\"{one_line(words)}\" names two ways, and I do not know which"
    which = restates.which_one(state, words)
    if which:
        return f"{which}. Say which"
    found = yescheck.against(state, said if told else words, whole)
    left = re.search(r"\bre-?us(?:e|es|ing)\b[^,]*|\b(?:components?|blocks?)\b[^,]*|\bnew\b", said) if state.get("library") and not found else None
    found = found or ([(left[0].strip(), "a change")] if left else [])
    return f"I read {' and '.join(f'{one_line(x)!r}'.replace(chr(39), chr(34)) if chr(34) not in x and chr(39) not in x else chr(34) + one_line(x) + chr(34) for x, _ in found)} in your answer as {found[0][1]}" if found else None


_MAKE_NEW = re.compile(r"\b(?:build|make|do|create|built|made|have|want)\s+(?:it|that|this|them|these|those|both|all|each|everything)(?:\s+\w+){0,2}\s+new\b")


def build_new(state: dict, words: str) -> list[str] | None:
    """The sections these words ask to build new where the question reuses a component (issue 693): [] when they name none, None when they ask no such thing."""
    if not reused_by_default(state) or "?" in words or not re.search(r"\bnew\b(?! (?:fields?|permission set)\b)", plain(words)):
        return None
    said = f" {_words(words)} "
    named = [str(m.get("section") or m["name"]) for m in reused_by_default(state) if any(_words(m.get(k)) and f" {_words(m.get(k))} " in said for k in ("section", "label", "name"))]
    return named if named or _MAKE_NEW.search(plain(words)) else None
