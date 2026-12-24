"""What a yes may say beside itself: a statement of what the question already proposed, said again or accepted (issues 705 and 713: "Yes, go ahead, and move
the gardening years question to the end of About you as you described." was refused, though the list said exactly that).

One rule, whatever the statement is about. A clause beside the yes is a restatement when ONE item of the question holds all of it: each name it gives,
each other word of its own (lightly stemmed), what it says is done, where to, where from, and each number. An item is a line of the list in the question,
or a question, section or page of the very plan it was asked about. The only words an item need not hold are the neutral ones (NEUTRAL, ASIDE). So a new kind of
line in the question needs nothing here.

Such a clause is taken out of the words, and the rest has to be a plain yes by itself (chatbuild.yes_pattern). A no, a condition, a doubt, a limit, a later
time or a question in a clause (NEVER) keeps it in the words, and so does a word, a target or a number the item does not have, words of two items put together,
the way back ("from About you" for "to About you"), and a name that could be two questions: the answer is then refused as before, with that clause named (chatbuild.why_not).

Used by chatbuild.py alone, for every question it asks; in Claude Code the model reads the yes by the same rule (SKILL.md). Python 3 standard library only.
"""
from __future__ import annotations

import functools
import json
import re

import chatcreates  # the shared lib is on the path through chatbuild
import header

# ---------------------------------------------------------------- the words
FINE = (r"(?:is|are|sounds|looks|seems|works|would be|will be)(?: just| all| totally| perfectly| absolutely)?(?: (?:fine|ok|okay|good|great|right|correct|perfect|alright))"
        r"|(?<!needs )(?<!some )(?<!more )(?:works|work)")
TAIL = re.compile(rf" (?:{FINE})(?: (?:with|by|for|to) (?:me|us))?(?: too| also| as well)?$")
LEAD = re.compile(r"^(?:(?:(?:i'm|i am|we're|we are) )?(?:fine|ok|okay|good|happy) with|(?:i|we) (?:accept|agree with|agree to|like)) ")
WITHOUT = re.compile(r" without (?:the |a |any |its )?(?P<a>[a-z ]+?)(?:(?:,| and| or|, and) (?:the |a )?(?P<b>[a-z ]+?))?(?: for now)?$")
PICTURES = {"logo": "the logo in the design will not be on this form", "banner": "the banner picture in the design will not be on this form"}
# "the way you suggest", "go with your recommendation": what the question itself recommends
SUGGEST = re.compile(r"\b(?:(?P<way>(?:the way|as|like|how) you(?:'ve| have)?(?: just)? (?:suggest|recommend|propose|advise)(?:e?d)?)"
                     r"|(?:(?:go|going) with |use |using |take |taking |follow |following |per |by )?(?:your|the) (?:own )?(?:recommendation|suggestion|recommended (?:way|option|one)))[ .!]*$")
RECOMMENDS = re.compile(r"\(recommended\b|\b(?:i|we)(?:'d| would)? (?:strongly )?(?:recommend|suggest|propose)\b|\bmy (?:recommendation|suggestion)\b|\bsuggested:|\brecommended:")
HANDLED = set("handle handled handling treat treated treating manage managed dealt done covered processed of or for with when where people".split())
AMOUNT = re.compile(r"\b\d+ or (?:more|fewer|less|over|under|older|younger)\b|\b(?:more|fewer|less) than \d+\b|\b(?:over|under) \d+\b")
BREAK = re.compile(r"(?:(?<=[.!;])\s+|\s*\n+\s*|,\s+(?:and\s+)?|\s+and\s+|\s+(?=with [^,.;]*\b(?:the way|as|like|how) you (?:suggest|recommend)))")
# Said beside a statement, and nothing of its own: "as you described", "like you said", "please", "go ahead and"
ASIDE = re.compile(r"\b(?:(?:just )?(?:as|like|the way|exactly as|exactly like) (?:you|you've|you have|it is|it's|it was|was|is)?\s*(?:just )?"
                   r"(?:described|describe|said|say|says|listed|list|proposed|propose|suggested|suggest|planned|plan|explained|wrote|put it|laid out|outlined|shown|show|mentioned|"
                   r"asked|above|in (?:the|your) (?:list|question|message|summary)|on the canvas|in the design)|as (?:above|described|listed|proposed|planned|suggested|discussed|agreed|shown)|"
                   r"go ahead(?: and| with)?|you can|you may|feel free to|please|thanks|thank you|i'd like (?:you )?to|i would like (?:you )?to|we'd like (?:you )?to|i want (?:you )?to|we want (?:you )?to|"
                   r"i want|we want|i'd like|we'd like|let's|from now on|as well|(?:that's|that is|which is|this is)(?: all| just)? (?:fine|ok|okay|good|great|right|correct|perfect)(?: (?:with|by|for) (?:me|us))?|(?:on|in) (?:the|this|my|our) form)\b")
ASKS = re.compile(r"(?:should|can|is|are|was|does|did|will|has|have) (?:the|it|that|this|these|those|we|i|you|they|my|our|all)\b")  # a question with no question mark
ON_OFF = re.compile(r"\b(?:turn|turning|switch|switching) (?:[\w']+ ){0,4}(?:on|off)\b", re.I)  # no list of the form's changes says that
NEVER = set("""no not never none nobody nothing neither nor cannot without but except unless if whether when whenever until till once after before while only just instead
    maybe perhaps probably possibly might may could would i'd rather hopefully think guess hold wait stop later soon tomorrow today tonight yet still again back or first second third last
    next previous other others another every each any some all both more less most least fewer extra else everything anything something half almost nearly why what's
    how's who monday tuesday wednesday thursday friday saturday sunday""".split())
NEUTRAL = set("""the a an this that these those my our your their its it it's i we you they them and also too now so of be being been is are was were will has have had do does
    want wants like about one there here can should which itself same question's section's form's""".split()) - {"same"}
TO, FROM, AT = {"to", "into", "onto"}, {"from"}, {"in", "on", "under", "at", "within", "inside", "for", "with", "by"}
# What a clause says is done, and what an item says is done, in the same few classes. A verb of its own that is none of these is a word the item has to hold
ACTS = {"move": "moves move moving moved shift shifting shifted relocate goes go going put putting place placing",
        "add": "get gets getting got add adds adding added include including included insert create creating created new put putting place placing asks ask asking introduce gain gains",
        "rename": "rename renaming renamed relabel relabeling relabelled reword rewording reworded call calling called label name naming named words worded wording change changes changing changed",
        "change": "get gets getting got change changes changing changed update updating updated set setting switch switching switched turn turning adjust adjusting becomes become becoming",
        "remove": "remove removes removing removed drop dropping dropped delete deleting deleted take takes taking taken loses lose off out",
        "stay": "keep keeping keeps kept leave leaving left stay stays staying remain remains remaining unchanged",
        "save": "save saves saving saved store stores storing stored goes go going sits lives put putting keep keeping keeps leave stay staying use using have",
        "swap": "use using offer offering show showing put replace replaces replacing replaced swap swapping have keep",
        "give": "get gets getting got give gives giving given assign assigning assigned",
        "make": "make makes making made build building built create creating created update updating"}
CLASSES: dict = {}
for _act, _words in ACTS.items():
    for _word in _words.split():
        CLASSES.setdefault(_word, set()).add(_act)
STATES = {"required": "required", "mandatory": "required", "compulsory": "required", "optional": "optional", "voluntary": "optional"}
SPOTS = {"end": "end", "bottom": "end", "top": "top", "start": "top", "beginning": "top"}
NOUNS = {"question": "question", "questions": "question", "field": "field", "fields": "field", "section": "section", "sections": "section", "page": "page", "pages": "page",
         "component": "component", "components": "component", "block": "component", "set": "set", "form": "form", "choice": "choice", "choices": "choice", "option": "choice", "options": "choice",
         "label": "label", "answer": "question", "answers": "question", "permission": "set"}
NUMBERS = dict(zip("one two three four five six seven eight nine ten".split(), map(str, range(1, 11))))
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)?")
A_NAME = "\ue000"  # around the number of a name, in words as they are compared: in no keyboard's text


def said(text) -> str:
    """A name or a statement as it is compared: its words alone, no case, one space between them."""
    return " ".join(WORD.findall(str(text or "").replace("\u2019", "'").casefold()))


@functools.lru_cache(maxsize=20000)
def stem(word: str) -> str:
    """A word less its ending, so that "gardening", "gardened" and "garden" are one, and "years" is "year"."""
    word = word.removesuffix("'s")
    for end in ("ing", "ed", "es", "s", "e"):
        if word.endswith(end) and len(word) - len(end) >= 3 and not word.endswith("ss"):
            word = word[:-len(end)]
            break
    word = word[:-1] if word.endswith("e") and len(word) > 3 else word
    return word[:-1] if len(word) > 4 and word[-1] == word[-2] and word[-1] not in "aeiousl" else word


def stems(text) -> set[str]:
    return {stem(w) for w in said(text).split()}


def field_words(api) -> set[str]:
    """How a person says a field: "FlowToolKit__Text_Question_8__c" is "text question 8", and its whole name is itself."""
    api = str(api or "").replace("*__", "")
    return {said(api), said(re.sub(r"__(?:c|s|pc)$", "", api).rsplit("__", 1)[-1])} - {""}


# ---------------------------------------------------------------- what the question holds
class Item:
    """One thing the question proposes. subject: whose it is, as a name. head, to, frm, at: the names and the words that say what, where to, where
    from and where. acts, states, nouns, choices: what is done, whether it is required, the kinds of thing in it, and every choice it lists."""

    def __init__(self, subject: str = "", head=(), to=(), frm=(), at=(), acts=(), states=(), nouns=(), choices=(), listed: bool = True, kinds: dict | None = None):
        self.kinds = kinds or {}  # {a name: what kind of thing it is}, for "the Contact section" that is a question
        self.subject, self.head, self.to, self.frm, self.at = subject, set(head), set(to), set(frm), set(at)
        self.acts, self.states, self.nouns, self.choices, self.listed = set(acts), set(states), set(nouns), list(choices), listed
        self.whole = False  # it is all the question asks
        self.never: set[str] = set()  # the words of NEVER this item says itself: "Everything else on the form stays as it is"

    def words(self, role) -> set[str]:
        """Every word of what stands in this role, a name's own words too."""
        return set().union(*({x} | stems(x) for x in getattr(self, role)))


def _plan_items(plan: dict) -> list[Item]:
    """Each page, section and question of the plan: what it is called, where it is, the field it saves on, whether it is required, and its choices."""
    out = []
    for n, page in enumerate(plan.get("pages") or [], 1):
        names = {said(page.get(k)) for k in ("label", "Page_Label__c", "title")} - {""}
        out += [Item(x, {x, f"page {n}"}, acts={"stay"}, nouns={"page"}, listed=False) for x in names]
        for section in page.get("sections") or []:
            titles = {said(section.get(k)) for k in ("Header_Title__c", "Title__c")} - {""}
            out += [Item(x, {x}, at=names | {f"page {n}"}, acts={"stay"}, nouns={"section", "page"}, listed=False) for x in titles]
            whose = " ".join(w for w in said(section.get("Header_Title__c") or section.get("Title__c")).split() if not w.isdigit() and w != "address")
            block = ""  # the question an address block asks: its street part is the one that carries that question's words
            for field in section.get("fields") or []:
                label = said(field.get("label"))
                if not label:
                    continue
                part = field.get("control") == "Address" and field.get("variant")
                block = label if part == "Address" else block if part else ""
                head = {label, *([f"{whose} {label}".strip()] if part else []), *([block] if part == "Street" and block else [])}
                on = set() if part == "Address" else field_words(field.get("field")) | ({said(field.get("field_label"))} - {""})
                choices = [said(o.get("label", o.get("value")) if isinstance(o, dict) else o) for o in field.get("options") or []]
                out.append(Item(block if part == "Street" and block else label, head, to=on, at={*titles, *names, f"page {n}"}, acts={"stay", *(["save"] if on else [])},
                                states=() if part else {"required" if field.get("required") else "optional"}, nouns={"question", "field", "section", "page", "label", "choice"},
                                choices=choices, listed=False))
    for change in chatcreates.changed_choices(plan):  # "Phone Type: Home takes the place of Landline"
        now, _, was = change.split(": ", 1)[-1].partition(" takes the place of ")
        out += [Item(said(now), {said(now)}, frm={said(was)}, at={said(change.split(": ", 1)[0])}, acts={"swap"}, nouns={"choice", "question"})] if was else []
    return out


OWN = re.compile(r"[\"\u201c]([^\"\u201d]+)[\"\u201d]")  # a name the question puts in quotes
DOTS = re.compile(r"\.\s*\.|\u2026")
CONTENTS = re.compile(r"- (?:Form Template|Page \d+(?!\d| of )[^:]*): ")
PLACE = re.compile(r"^(Page (\d+)(?: of \d+)?, [^\"\u201c]*?|The form itself, [^\"\u201c]*?|[^\"\u201c:;]*?): (?=[a-z\"\u201c])")


def _apart(text: str, mark: str) -> list[str]:
    """The text at each mark that stands outside quotes and brackets."""
    out, depth, quoted, at = [], 0, False, 0
    for n, c in enumerate(text):
        quoted = c == "\u201c" or (not quoted if c == '"' else quoted and c != "\u201d")
        depth += 0 if quoted else (c in "([") - (c in ")]")
        if not quoted and depth <= 0 and text.startswith(mark, n):
            out.append(text[at:n])
            at = n + len(mark)
    return [*out, text[at:]]


def _lines(state: dict) -> list[tuple[str, str]]:
    """[(its place, one thing)] of each line of the question's list."""
    out = []
    for line in str((state.get("question") or {}).get("text") or "").split("\n"):
        if not line.startswith("- ") or line.rstrip().endswith("?") and not OWN.search(line) or CONTENTS.match(line):
            continue  # an offer is answered by naming it, never by saying it back; what is on the form is the plan's own
        line = _apart(line[2:].replace(" and nothing else", ""), ". ")[0].strip().rstrip(".")
        place = PLACE.match(line)
        where, rest = (place[1], line[place.end():]) if place else ("", line)
        for thing in _apart(rest, "; ") if place else [rest]:
            thing = _apart(thing, ", so ")[0]  # what follows is why, and says what does not happen
            if thing and not set(re.sub(OWN, " ", thing).casefold().replace("\u2019", "'").split()) & {"not", "no", "never", "cannot", "nothing", "nobody", "without"}:
                out.append((where, thing))
    return out


def known_names(state: dict, plan: list[Item]) -> list[str]:
    """Every name a clause may give whole, the longest first: what the plan calls its parts and their fields and choices, and what the question puts in quotes."""
    text = str((state.get("question") or {}).get("text") or "")
    names = {x for i in plan for x in (*i.head, *i.to, *i.frm, *i.at, *i.choices)} | {said(x) for x in OWN.findall(text)}
    names |= {said(x) for where, _ in _lines(state) for x in re.sub(r"^Page \d+(?: of \d+)?, ", "", where).split(", ")}
    return sorted({x for x in names if x and not re.fullmatch(r"page \d+|\d+", x)}, key=lambda x: (-len(x.split()), -len(x), x))


def _named(text: str, names: list[str]) -> str:
    """The text as words, each whole name in it marked."""
    text = f" {' '.join(WORD.findall(text))} "
    for n, name in enumerate(names):
        text = text.replace(f" {name} ", f" {A_NAME}{n}{A_NAME} ")
        text = text.replace(f" {name} ", f" {A_NAME}{n}{A_NAME} ")
    return text


def _read(text: str, names: list[str]) -> dict | None:
    """What some words say, a clause's or an item's: {"head", "to", "frm", "at": names and stems, "acts", "states", "nouns", "never"}."""
    text = _named(text.replace("\u2019", "'").casefold(), names)
    text = re.sub(r" (?:instead of|in place of|rather than|takes the place of|in exchange for) ", " from ", text)
    text = re.sub(rf" after (?=(?:the (?:question )?)?{A_NAME})", " to following ", text)
    text = re.sub(r" page (\d+)(?: of \d+)? ", lambda m: f" page#{m[1]} ", text)
    out: dict = {"head": [], "to": [], "frm": [], "at": [], "acts": set(), "states": set(), "nouns": set(), "never": set(), "verbs": [], "whole": set(), "it": False, "roles": set(), "kinds": {}}
    role, before = "head", ""
    for word in text.split():
        name = re.fullmatch(rf"{A_NAME}(\d+){A_NAME}", word)
        beside = bool(before) and not (before in NOUNS or before in NEUTRAL or before in CLASSES or before in TO | FROM | AT)
        if name:
            called = names[int(name[1])]
            if role == "head" and before == "it" and out["verbs"]:  # "call it Best email address"
                out["to"].append(called)
            else:
                out[role].append(called)
            out["whole"].add(called)
            out["kinds"].setdefault(role, set()).update({NOUNS[before]} if before in NOUNS else ())
        elif word.startswith("page#"):
            out[role].append(word.replace("#", " "))
            out["nouns"].add("page")
        elif word in ("with", "for") and not (out["head"] or out["verbs"]):
            continue  # "with the years question at the end of About you"
        elif word in TO | FROM | AT:
            role = "to" if word in TO else "frm" if word in FROM else "at"
            out["roles"].add(role)
        elif word == "as":  # "as an optional question" is more of the thing itself, and "relabel Email as ..." is what it becomes
            role = "to" if any("rename" in CLASSES[v] for v in out["verbs"]) else "head"
        elif word in NEVER:
            out["never"].add(word)
            before = word
        elif word in STATES:
            out["states"].add(STATES[word])
        elif word in SPOTS and role in ("to", "at"):
            out[role].append(SPOTS[word])
        elif word in NOUNS and not (word == "label" and not before):
            out["nouns"].add(NOUNS[word])
            out["kinds"].setdefault(role, set()).update({NOUNS[word]} if beside else ())  # "the garden question", never "a copy of the questions"
        elif word in CLASSES:
            out["verbs"].append(word)
        elif word in NEUTRAL:
            out["it"] |= word in ("it", "that", "this", "them", "those", "these")
        else:
            out[role].append(NUMBERS.get(word) or (word if word.isdigit() else stem(word)))
        before = word
    out["acts"] = {c for w in out["verbs"] for c in CLASSES[w]}
    return out


SAYS = (("moves ", "move"), ("now asks", "add"), ("a new ", "add"), ("the new ", "add"), ("its words", "rename"), (" from ", "change"), ("becomes", "change"), ("takes the place", "swap"), ("loses", "remove"),
        ("gets the choice", "add"), ("taken off", "remove"), ("off the form", "remove"), ("is deleted", "remove"), ("stays", "stay"), ("saves", "save"), ("given to", "give"), ("its own copy", "give"), ("is now", "change"),
        ("are now", "change"), ("fixed", "stay"))


def _line_items(state: dict, plan: list[Item], names: list[str]) -> list[Item]:
    """An item for each thing the question's list says, with what the plan says of the question it is about."""
    out = []
    for where, thing in _lines(state):
        there = _read(re.sub(r"^The form itself", "", where), names)
        for one in ([x for x in _apart(thing.split("now asks ", 1)[1], "; ")] if thing.startswith("it now asks ") else [thing]):
            one = f"a new question {one}" if thing.startswith("it now asks ") else one
            listed = re.search(r"with the choices (.+?)\)?$", one)
            read = _read(re.sub(r" ?\(?(?:required|optional)?,? ?with the choices .+$", "", one).replace("from now on", ""), names)
            head = OWN.search(one)
            place = [x for x in there["head"] if x in there["whole"]][-1:]  # a line that names no question is about its section, or its page
            subject = said(head[1]) if head else next((x for x in read["head"] if x in read["whole"]), "") or (place or [""])[0]
            item = Item(subject, [*read["head"], *([] if head else place)], read["to"], read["frm"], [*read["at"], *there["head"], *there["at"]], {act for words, act in SAYS if words in f"{one} "}, read["states"],
                        read["nouns"] | there["nouns"] | {"section", "page", "question", "field"})
            if "its choices" in one or "choice" in one:
                item.nouns.add("choice")
            if "its words" in one:
                item.nouns.add("label")
            if re.search(r"\((required|optional)", one):
                item.states = {re.search(r"\((required|optional)", one)[1]}
            for same in (i for i in plan if head and i.subject == subject):
                item.at |= same.at - item.frm
                item.head |= same.head
                item.states = item.states or same.states
                item.choices = item.choices or same.choices
            if not item.choices and listed:
                item.choices = [said(x) for x in listed[1].split(", ")]
            out.append(item)
    return out


def _plain_items(question: str) -> list[Item]:
    """Of a question about something small: its first line ("Add the value Three to the end of Pick ...?"), and each line "- Nickname: Nickname__c, Text (80), on
    Form Submission" or "- Read and edit Nickname". Who gets access is never among them: that name is answered whole."""
    out = []
    first = re.match(r"((?:Add|Create) [^\n?]+)\?", question)
    if first:
        read = _read(re.sub(r" in [^,?]*\((?:a sandbox|production|a production)[^)]*\)|, through the [^,?]* connector", "", first[1]), [])
        if not read["never"]:
            out.append(Item(" ".join(read["head"]), read["head"], read["to"], read["frm"], read["at"], read["acts"], read["states"], read["nouns"]))
            out[-1].whole = True
    for label, rest in re.findall(r"^- (?!Page \d|Form Template)([^:\n\"\u201c?]+): ([^\n?]+)$", question, re.M):
        read = _read(rest.replace("FlowToolKit__", ""), [])
        if not read["never"] and re.search(r"__c\b", rest):
            held = {x for role in ("head", "to", "frm", "at") for x in read[role]} | ({"form", "submission", stem("submission")} if "Form_Submission__c" in rest else set())
            out.append(Item(said(label), {said(label)} | stems(rest), at=held | field_words(rest.split(",")[0]), acts={"save", "add", "stay"}, nouns={"question", "field", "form"}))
    return out


def items(state: dict) -> tuple[list[Item], list[str], frozenset]:
    """(everything the question proposes, the names it gives, those of them that end with a question mark of their own)."""
    return _items(str((state.get("question") or {}).get("text") or ""), json.dumps(state.get("as_planned") or {}, sort_keys=True))


@functools.lru_cache(maxsize=16)
def _items(question: str, planned: str) -> tuple[list[Item], list[str], frozenset]:
    state, plan = {"question": {"text": question}}, _plan_items(json.loads(planned))
    names = known_names(state, plan)
    labels = {str(f.get("label") or "").strip() for p in json.loads(planned).get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or []}
    found, kinds = [*_line_items(state, plan, names), *(() if plan else _plain_items(question)), *plan], {}
    if "\nEverything else on the form stays as it is." in question:
        rest = Item("everything else", {"alon", "sam"}, acts={"stay"}, nouns={"form"})
        rest.never = {"everything", "nothing", "else"}
        found.append(rest)
    for i in plan:
        for x in i.head:
            kinds.setdefault(x, set()).add("question" if "question" in i.nouns else "section" if "section" in i.nouns else "page")
        for x in i.to:
            kinds.setdefault(x, set()).add("field")
    for i in found:
        i.kinds = kinds
        for x in i.frm & i.words("frm") if "rename" in i.acts else ():
            kinds.setdefault(x, set()).add("question")
    return found, names, frozenset(said(x) for x in (*OWN.findall(question), *labels) if x.endswith("?"))


# ---------------------------------------------------------------- one clause against one item
KIND = {"question": {"question", "field"}, "field": {"question", "field"}, "answer": {"question"}, "section": {"section"}, "page": {"page"}}


def _held(item: Item, role: str, read: dict, more=()) -> bool:
    """Whether everything a clause says in one role is what the item says there. A name it gives whole is that name, never a word of a longer one ("call it
    Email" is not "Best email address"); only what it is about may be said in part."""
    kinds = [KIND[x] for x in read["kinds"].get(role, ()) if x in KIND] if read[role] else []
    names = {x for r in (role, *more) for x in getattr(item, r) if all(not item.kinds.get(x) or item.kinds[x] & k for k in kinds)}
    there = names | set().union(*map(stems, names))
    if {"end", "top"} & set(read[role]) and role != "to" and not {"end", "top"} & getattr(item, role):  # "at the end of About you" is where it goes
        there = names = {x for x in names if x in item.to}
        there = names | set().union(*map(stems, names))
    return all(x in (there if role == "head" or x not in read["whole"] else names) for x in read[role])


def fits(item: Item, read: dict, accepted: bool) -> bool:
    """Whether the item holds all the clause says."""
    if "frm" in read["roles"] and not read["frm"]:
        return False
    kinds = item.nouns | ({"field"} if "question" in item.nouns else set())
    if read["states"] - item.states or not read["nouns"] <= kinds or read["never"] - item.never:
        return False
    if item.never:
        return read["never"] in (item.never - {"nothing"}, {"nothing", "else"}) and bool(read["verbs"]) == ("nothing" not in read["never"]) and all("stay" in CLASSES[v] for v in read["verbs"]) \
            and not (read["to"] or read["frm"] or read["at"]) and set(read["head"]) <= item.head
    chosen = [x for x in (*read["head"], *read["at"], *read["to"]) if x in item.choices]
    if chosen and "swap" not in item.acts:
        if set(chosen) != set(item.choices):  # some of the choices is another list
            return False
        read = {**read, **{role: [x for x in read[role] if x not in chosen] for role in ("head", "at", "to")}}
    counted = str(len(item.choices)) if "choice" in read["nouns"] and item.choices else None
    read = {**read, **{role: [x for x in read[role] if x != counted] for role in ("head", "at", "to")}} if counted else read
    if read["verbs"] and not all(CLASSES[v] & (item.acts | ({"make"} if read["states"] or "add" in item.acts else set())) for v in read["verbs"]):
        return False
    moves = "move" in item.acts
    if not _held(item, "to", read, () if item.to else ("at",)) and not ("add" in item.acts and not moves and _held(Item(to=item.at, kinds=item.kinds), "to", read)):
        return False
    if not _held(item, "at", read, ("to", *(("frm",) if read["to"] or "swap" in item.acts else ()))) or not _held(item, "frm", read):
        return False
    changes = {"rename", "change"} & {c for v in read["verbs"] for c in CLASSES[v]} and not read["it"]
    if not _held(item, "head", read, ("frm",) if changes and (read["to"] or "rename" in item.acts) else ()):
        return False
    return accepted or bool(read["verbs"] or read["states"] or read["to"] or read["at"] or read["frm"])


def _specific(read: dict) -> bool:
    return any(x not in ("end", "top", "following") and not x.isdigit() for role in ("head", "to", "at", "frm") for x in read[role])


def _could_be(everything: list[Item], read: dict) -> set[str]:
    """Whose item the clause's own name for a thing could be, when it does not give the name whole."""
    wanted, nouns = set(read["head"]), read["nouns"] & {"question", "section", "page", "set"}
    return {i.subject for i in everything if i.subject and wanted <= {w for x in i.head for w in ({x} | stems(x))} and (
        not nouns or i.listed or nouns & (i.nouns if i.subject else set()) & ({"question"} if "field" in i.nouns else {"section"} if "section" in i.nouns else i.nouns))}


def true_of(clause: str, everything: list[Item], names: list[str], asking=frozenset(), about: str = "", weaker=()) -> Item | None:
    """The item that says all this clause does, or None. about: whose item the clause before it was, which an "it" then means. weaker: the names of
    sections a component is offered for and a plain yes does not take: accepting one may mean the component."""
    if DOTS.search(clause) or len(re.findall("[\"\u201c\u201d]", clause)) % 2 or any(said(x) not in names for x in OWN.findall(clause)):
        return None  # a pause is a doubt, and words in quotes are the question's own or somebody else's
    text = OWN.sub(lambda m: m[1].rstrip("?"), clause).strip(" .!,;")
    if not text or not _asks_nothing(text, asking):
        return None
    text = re.sub(r"\s+", " ", text.replace("\u2019", "'").casefold())
    if re.search(r"\bfor now\b", text):
        return None
    text = re.sub(r"\s+", " ", ASIDE.sub(" ", re.sub(r"\binstead of\b", "in place of", text))).strip(" ,")
    if re.match(r"\W*(?:how|why|what|who|where|which|when) (?:do|does|did|is|are|will|would|can|could|should|has|have)\b", text, re.I) or ASKS.match(text) or ON_OFF.search(text) or re.search(r"\b(?:again|more)\b", text) or re.search(r"\b(?:can|could|has to|have to|must|should|needs? to) go\b(?! (?:to|in|on|at|after|before|right|under|into|straight|directly|just)\b)", text):
        return None
    bare = TAIL.sub("", LEAD.sub("", text))
    accepted = bare != text
    read = _read(bare, names)
    if not read["head"] and read["it"] and about:
        read["head"].append(about)
    if not read["never"] and (not _specific(read) or not (read["head"] or read["verbs"])) or accepted and set(read["head"]) & set(weaker):
        return None
    found = [i for i in everything if fits(i, read, accepted)]
    if not found:
        return None
    if set(read["head"]) - read["whole"] - {about} and len(_could_be(everything, read)) > 1:
        return None  # "the garden question", of two that speak of a garden
    if read["head"] and set(read["head"]) <= read["whole"] and not (read["to"] or read["at"] or read["frm"]):
        same = [i for i in everything if i.subject == found[0].subject and not i.listed]
        if (read["states"] and any(read["states"] - i.states for i in same)):
            return None  # two questions of one name, and only one of them is so
    if len({i.subject for i in found}) > 1:
        return None
    if re.match(r"(?:go|going|stick|stay|settle) (?:with|for|to)\b", bare) and len({i.subject for i in everything if i.listed}) > 1:
        return None  # one of them, and the others are not said
    if (re.match(r"(?:(?:and|just|so) )*(?:keep|leave|keeping|leaving)\b", bare) or re.search(r"\b(?:stays?|remains?)(?: put)?$", bare)) and not (read["to"] or read["states"]) and any(i.listed and i.subject == found[0].subject and i.acts - {"stay", "save"} for i in everything):
        return None  # "leave the email label", of one the list changes
    return found[0]


def _asks_nothing(text: str, asking) -> bool:
    """Whether every "?" in the text is the end of a name that has one of its own, with more after it."""
    return all(any(text[m.start() - 1:m.start()].strip() and said(text[:m.start()]).endswith(n) for n in asking) and m.end() < len(text.rstrip()) for m in re.finditer(r"\?", text))


# ---------------------------------------------------------------- a yes less what it says back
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
    short = next((x for x in question.split("\n") if x.startswith(header.NO_NEW_PICTURE.casefold())), "")
    left_off = {k for k, line in PICTURES.items() if line in question or k in short}
    plan = state.get("as_planned")
    none_left = bool(left_off) and bool(plan) and all(role in left_off or shows == "off" or (role, shows) == ("logo", "none") for role, shows in header.pictures(plan).items())

    def known(name) -> bool:
        name = re.sub(r"^(?:the|a) ", "", name.strip())
        return name in ("pictures", "images", "picture", "image") and none_left or re.sub(r" (?:picture|image|photo)$", "", name) in left_off
    return clause[:found.start()] + clause[end:] if all(known(x) for x in (found["a"], found["b"]) if x) else clause


def clauses(words: str) -> list[list[str]]:
    """[[a clause, what stands after it]]."""
    pieces, at = [], 0
    for gap in BREAK.finditer(words):
        pieces.append([words[at:gap.start()], gap[0]])
        at = gap.end()
    return [*pieces, [words[at:], ""]]


def together(pieces: list) -> str:
    """Clauses as one message again, with no comma or "and" left over."""
    return re.sub(r"(?:\s*,)?\s+(?:and)?\s*$|,\s*$", "", "".join(a + (b if a else "") for a, b in pieces)).strip()


GOES_AHEAD = re.compile(r"\b(?:go ahead|do it|(?:build|update|make|finish|create|change) (?:it|that|them|this|the (?:whole )?form|(?:those|these|the|all (?:those|the)) changes))\b")


def new_in(words: str, taken) -> str | None:
    """The first clause that keeps these words from being a plain yes: without it they are one (`taken`)."""
    pieces = clauses(words)
    for size in range(1, len(pieces)):
        for n in range(len(pieces) - size + 1):
            rest = together([*pieces[:n], *pieces[n + size:]])
            if rest and taken(rest):
                return "".join(a + b for a, b in pieces[n:n + size]).strip(" .!,;\"\u201c\u201d\n")
    return None


def suggested(state: dict, clause: str) -> tuple[str, list[str]] | None:
    """(the clause less "the way you suggest", what the question recommends for the thing it names), or None when the clause does not point at a
    recommendation. One: the clause says the question back. More: which one is meant is not known. None left: the question recommends nothing for it."""
    text = re.sub(r"\s+", " ", clause.replace("\u2019", "'").casefold()).strip()
    text = re.sub(r"^((?:go|going) with |use |take |follow )?((?:your|the) (?:recommendation|suggestion)) (?:for|on|about) (.+?)[ .!]*$", r"\3 \2", text)
    found = SUGGEST.search(text)
    if not found or "?" in text or DOTS.search(text):
        return None
    before = text[:found.start()].strip(" ,")
    question = str((state.get("question") or {}).get("text") or "").split("\nYou answered", 1)[0].replace("\u2019", "'")
    lines = [x for line in question.split("\n") for x in re.split(r"(?<=[.!;])\s+", line) if x.strip()]
    recommends = [x for x in lines if RECOMMENDS.search(x.casefold())]
    own = {w for v in (state.get("yes_to") or {}).get("do") or [] for w in v.casefold().split()} | {"do", "build", "deploy", "go", "ahead", "please"}
    topic = [w for w in WORD.findall(before) if w not in HANDLED | NEUTRAL]
    if not topic or topic[0] in own:  # about the whole question: what stands before it has to be a plain yes by itself
        return before, recommends or (["the question"] if found["way"] else [])
    if any(w in CLASSES or w in STATES for w in topic) or set(topic) & (NEVER - {"more", "less", "fewer", "each", "every", "all", "first", "second", "third", "last"}):
        return None  # it says what to do, so it has to be in an item
    amounts, wanted = AMOUNT.findall(before), {NUMBERS.get(w) or stem(w) for w in topic}
    about = [n for n, x in enumerate(lines) if wanted <= {NUMBERS.get(w) or stem(w) for w in WORD.findall(x.casefold())} and all(a in x.casefold() for a in amounts)]
    marked = sorted({n + more for n in about for more in ((0,) if RECOMMENDS.search(lines[n].casefold()) else (1,)) if n + more < len(lines) and RECOMMENDS.search(lines[n + more].casefold())})
    return "", [lines[n] for n in marked or about if n in marked or not lines[n].rstrip().endswith("?")]


def which_one(state: dict, words: str) -> str | None:
    """What to say of an answer that points at one of several recommendations."""
    for clause, _ in clauses(words):
        found = suggested(state, clause)
        if found and len(found[1]) > 1:
            return f"The question recommends {len(found[1])} things there, and \"{clause.strip(' .!,')}\" does not say which one: " + "; ".join(f"\"{x.strip(' .-')}\"" for x in found[1])
    return None


THE_FIELDS = re.compile(rf"(?:please )?(?:create|add|make) (?:(?:the|those|these|all|both|all the|all of the) )?(?:(?P<n>\d+|{'|'.join(NUMBERS)}) )?(?:new |missing )?fields?")


def the_new_fields(state: dict, clause: str) -> bool:
    """Whether a clause says, of the question before a whole build, only that it creates the new fields the question lists: all of them, by their number
    when it gives one (issue 712: "create the new fields and reuse the Address component" was read as a section to build new)."""
    listed = len(re.findall(r"^- The new field ", str((state.get("question") or {}).get("text") or ""), re.M))
    found = THE_FIELDS.fullmatch(re.sub(r"\s+", " ", clause.casefold()).strip(" .!,;"))
    return bool(listed and found and (not found["n"] or int(NUMBERS.get(found["n"], found["n"])) == listed))


# "It did not go through: The permission set X is not there. Shall I send it once more?", and what a list of them says: "- The page Two: your org said: ..."
_MISSED = re.compile(r"\bIt did not go through: (.+?) is not there\. Shall I send it once more\b", re.S)
_ONES = re.compile(r"^- (.+?): [^\n]*$", re.M)
_ONCE = r"(?: (?:again|once more|once again|one more time|over|another time))?(?: now)?"
_THE_REST = re.compile(r"(?:then |after that,? |afterwards,? )?(?:(?:please|just) )?(?:(?:go on|carry on|continue|proceed) (?:with|to) |(?:build|finish|complete|do|make|create|send) )"
                       r"(?:the rest|what is left|what's left|the remaining (?:steps|parts|changes))(?: of (?:the|this|my|our) (?:form|build|list|steps))?")


def sends_again(state: dict, clause: str) -> bool:
    """Whether a clause says only what a question about a change that did not go through proposes: to send that very thing once more, by the name the question gives it, or then to go
    on with the rest, which is what follows it (issue 748: "send the permission set X and then build the rest of the form" was read as a change)."""
    question = str((state.get("question") or {}).get("text") or "")
    asked = re.search(r"Shall I send (it|them) once more\b", question)
    if not asked:
        return False
    text = re.sub(r"\s+", " ", clause.replace("\u2019", "'").casefold()).strip(" .!,;:")
    text = re.sub(r"^(?:(?:yes|please|go ahead|just|and|then|so)[,:]? )+(?=(?:re-?)?(?:send|try|create|make|add)\b)", "", text)
    if _THE_REST.fullmatch(text):
        return True
    one = _MISSED.search(question)
    names = [one[1]] if one else _ONES.findall(question.rpartition("Shall I send")[0]) if asked[1] == "it" else []
    things = {"it", "that", "this", "that one"} if asked[1] == "it" else {"them", "those", "these", "all of them", "them all"}
    if len(names) == 1:
        whole = re.sub(r"\s+", " ", names[0].casefold()).strip()
        things |= {whole, whole.removeprefix("the ")}
        kind = re.match(r"(?:the )?((?:new )?(?:permission set|field|page|section|form template|form|email template|value))\b", whole)
        things |= {f"{a} {kind[1]}" for a in ("the", "that", "this")} if kind else set()
    return bool(re.fullmatch(rf"(?:re-?)?(?:send|try|create|make|add) (?:{'|'.join(re.escape(x) for x in sorted(things, key=len, reverse=True))}){_ONCE}", text))


# The one change of a list, as formchange.lines says it: another name for a page, a section or the form, or a question that becomes required or optional
_RENAMES = re.compile(r"(?:(?P<page>Page \d+(?: of \d+)?), )?[^\"\u201c]+: its (?:page label|header title|title|name) from \"(?P<old>[^\"]+)\" to \"(?P<new>[^\"]+)\"\.?")
_BECOMES = re.compile(r"[^\"\u201c]+: the question \"(?P<of>[^\"]+)\": it becomes (?P<state>required|optional)\.?")


def says_the_change(state: dict, clause: str) -> bool:
    """Whether a clause says only the one change an update's question lists: the same act on the same thing, its new name word for word when one is given (issue 740: "Yes, please
    rename it." was refused of one page's new name)."""
    question = str((state.get("question") or {}).get("text") or "")
    if not question.startswith("Update this form ") or "\nWhat changes on the form" not in question:
        return False
    listed = question.split("\nWhat changes on the form", 1)[1].split("\nEverything else on the form", 1)[0]
    changes = [x[2:] for x in listed.split("\n")[1:] if x.startswith("- ")]
    if len(changes) != 1:
        return False
    text = re.sub(r"\s+", " ", clause.translate({0x2019: "'", 0x201c: '"', 0x201d: '"'}).casefold()).strip(" .!,;:")
    text = re.sub(r"^(?:(?:yes|please|go ahead|just|and|then|so)[,:]? )+", "", text)
    name = lambda x: rf'(?:"{re.escape(x.casefold())}"|{re.escape(x.casefold())})'  # noqa: E731
    one = _BECOMES.fullmatch(changes[0])
    if one:
        return bool(re.fullmatch(rf"make (?:it|that|this|(?:the )?{name(one['of'])}(?: question)?) {one['state']}(?: please| now)?", text))
    one = _RENAMES.fullmatch(changes[0])
    if not one:
        return False
    kind = "page" if one["page"] and "its page label" in changes[0] else "section" if one["page"] else "form"
    thing = rf"(?:it|this|that|(?:the|that|this) {kind}|(?:the {kind} )?{name(one['old'])})"
    return bool(re.fullmatch(rf"(?:rename|relabel|retitle) {thing}(?: (?:to|as) {name(one['new'])})?(?: please| now)?", text))


def proposed(state: dict, clause: str) -> bool:
    """The one rule for a yes that says back what its question proposes: a change that did not go through sent once more, or the one change of a form. Whatever else is said is
    read as it always is, so a condition, a day or a second wish beside it still counts."""
    return sends_again(state, clause) or says_the_change(state, clause)


# What a change that is listed gives new words to, by what its line says: {what the line has: (the kinds of thing that has a new name with it, everything it may be called)}
_TEXTS = {"its words": ({"question", "field"}, "label name title words wording text question field"), "page label": ({"page"}, "label name title wording text heading page"),
          "header title": ({"section"}, "label name title wording text heading header section"), "title": ({"section", "form"}, "label name title wording text heading form section"), "name": ({"form"}, "label name title wording text form"),
          "button label": ({"button"}, "label name wording text button"), "subtitle": (set(), "subtitle wording text header banner"), "description": (set(), "description wording text"), "message": (set(), "message wording text note"),
          "help text": (set(), "help text wording note"), "choices": (set(), "choice option list wording"), "intro": (set(), "intro text wording")}
_CALLED = "label name title words wording text heading header subtitle description message help note button order question field section page form banner choice option setting"
_ONE_OF = rf"(?:{'|'.join(_CALLED.split())})(?:'s|s)?"
_THING = rf"(?P<it>it all|it|that|this|them|these|those|the lot|all of (?:it|them))|(?:(?:the|that|this|its|their|my|our|your|these|those|all the) )?(?:new )?(?P<of>{_ONE_OF}(?: {_ONE_OF}){{0,2}})"
_CONFIRMS = re.compile(rf"(?:^|(?<=[,.;:!] )|(?<=\band )|(?<=\bplease )|(?<=\bjust )|(?<=\bto )|(?<=\bthen )|(?<=\byes )|(?<=\bok )|(?<=\bokay )|(?<=\bsure )|(?<=\bcan )|(?<=\bnow ))"
                       rf"(?:(?P<verb>rename|relabel|retitle|reword|rephrase|change|update|edit|fix|clear|empty|blank|add) (?:{_THING})|(?P<make>make) (?:{_THING.replace('<it>', '<its>').replace('<of>', '<whose>')}) (?:an? )?(?P<state>{'|'.join(STATES)}))"
                       r"(?=$|[,.;:!]| (?:please|now|too|then|thanks|thank|as|and|to|for|in|on|from|field|question)\b)")


def _listed(state: dict) -> list[dict]:
    """What each change on an update's list is: {"named": the kinds of thing it gives another name, "text": whether it gives new words to one, "called": what may be said for it, "states", "empties", "adds"}."""
    text, out = str((state.get("question") or {}).get("text") or ""), []
    for line in text.split("\n"):
        if not line.startswith("- ") or CONTENTS.match(line):
            continue
        line = line[2:].strip()
        place = PLACE.match(line)
        where = re.sub(r"^Page \d+(?: of \d+)?, ", "", place[1]) if place else ""
        at = {"form"} | ({"page"} if place and place[2] else set()) | ({"section"} if place and place[2] and ", " in where else set())
        for thing in _apart(line[place.end():] if place else line, "; "):
            bare = f" {OWN.sub(' ', thing).casefold()} "
            texts = [v for k, v in _TEXTS.items() if re.search(rf"\b{k}\b", bare) and not (k in ("title", "name") and re.search(r"header title|question", bare))]
            new = bool(re.search(r"\b(?:a new|the new|now asks|gets|copy)\b", bare)) or bool(re.search(r"\bfrom nothing to\b", bare)) or place is not None and not where and "new" in bare
            called = set(" ".join(x for _, x in texts).split()) | {NOUNS.get(w, w) for w in bare.split() if NOUNS.get(w, w) in _CALLED.split()}
            named = {k for kinds, _ in texts for k in kinds} if texts and " from " in bare else set()
            out.append({"named": named & ({"form"} | (at - {"form"}) | {"question", "field", "button"}) if place and place[2] else named, "text": bool(texts), "called": called | at | {"setting"},
                        "own": called, "words": stems(line), "states": {STATES[w] for w in re.findall(r"[a-z]+", bare) if w in STATES}, "adds": new,
                        "empties": bool(re.search(r"\b(?:emptied|cleared|taken off|loses|to nothing|no questions)\b", bare))})
    return out


_A_NAME_MADE = re.compile(rf"\bmake (?!it\b|that\b|this\b|them\b|these\b|those\b)(?P<name>[^,.;:!?]{{1,120}}?) (?:an? )?(?P<state>{'|'.join(STATES)})\b")


def _is_of(one: dict, verb: str | None, things: set, state: str | None) -> bool:
    """Whether a statement of this act, on these things (none for "it"), says this change."""
    if state:
        return STATES[state] in one["states"] and things <= {"question", "field"}
    if verb in ("rename", "relabel", "retitle"):
        kinds, words = things & {"question", "field", "section", "page", "form", "button"}, things & {"label", "name", "title", "heading", "header"}
        return bool(one["named"] - ({"button"} if verb != "relabel" else set())) and kinds <= one["named"] and words <= one["own"] and things <= kinds | words
    if verb in ("reword", "rephrase"):
        return one["text"] and things <= one["called"]
    if verb in ("clear", "empty", "blank"):
        return one["empties"] and things <= one["own"] - {"page", "section", "form"}
    if verb == "add":
        return one["adds"] and things <= one["own"]
    return things <= one["called"] | {"page", "form"}


def another_change(state: dict, words: str) -> tuple | None:
    """What an answer confirms that is no change on the list: "Yes, make it optional" to a question about another setting, or "Yes, rename the form" to a question's new words. It
    says yes to something, and not to this, so it is asked about (issue 740)."""
    question = str((state.get("question") or {}).get("text") or "")
    if "\nWhat changes on the form" not in question:
        return None
    listed = _listed(state)
    text = re.sub(r"\s+", " ", OWN.sub(" \ue000 ", words.translate({0x2019: "'", 0x201c: '"', 0x201d: '"'}))).casefold().strip()
    text = re.sub(r"\bgo ahead,? ", "go ahead and ", ASIDE.sub(lambda m: m[0] if m[0].startswith(("go ahead", "please")) else " ", text))
    for m in _CONFIRMS.finditer(re.sub(r"\s+", " ", text)):
        of = m["of"] or m["whose"]
        things = {NOUNS.get(w, w) if NOUNS.get(w, w) in _CALLED.split() else w.removesuffix("s") if w not in _CALLED.split() else w for w in re.sub(r"'s\b", "", of or "").split()}
        if not any(_is_of(one, m["verb"], things, m["state"]) for one in listed):
            return m[0], "another change than the list has"
    for m in _A_NAME_MADE.finditer(re.sub(r"\s+", " ", words.replace("\u2019", "'").casefold())):  # by its own name: that very question has to become so
        name = {stem(w) for w in said(m["name"]).split() if w not in NEUTRAL | {"question", "field", "both", "all", "questions", "fields"}}
        if not any(STATES[m["state"]] in one["states"] and name <= one["words"] for one in listed):
            return m[0], "another change than the list has"
    return None


_YES_FIRST = re.compile(r"\W*(?:yes|yep|yeah|ok|okay|sure)\b(?:,? (?:please|go ahead|do|do that|do it))*(?=[,:.!;]| (?=(?:re-?)?send|try|rename|relabel|retitle|make))", re.I)


def _does(clause: str, names: list[str]) -> bool:
    """Whether a clause says that something is done, or kept, with nothing that can be compared: "leave the email label", and not "put billing street on Text Question 8"."""
    read = _read(TAIL.sub("", LEAD.sub("", re.sub(r"\s+", " ", clause.replace("\u2019", "'").casefold()).strip(" .!,;"))), names)
    return bool(read["verbs"]) and not (read["to"] or read["at"] or read["states"])


def without_again(state: dict, words: str) -> str:
    """The words less each clause that says only what is proposed; the caller takes them only when what is left is a plain yes."""
    parts, pieces, n = [], clauses(words), 0
    while n < len(pieces):
        for end in range(min(len(pieces), n + AT_ONCE), n, -1):  # the longest first: a name may hold a comma or an "and"
            clause = "".join(a + (b or "") for a, b in pieces[n:end - 1]) + pieces[end - 1][0]
            lead = _YES_FIRST.match(clause)
            if lead and proposed(state, clause[lead.end():]):
                parts.append([lead[0], pieces[end - 1][1]])
                break
            if proposed(state, clause):
                parts.append(["", pieces[end - 1][1]])
                break
        else:
            parts.append(pieces[n])
            end = n + 1
        n = end
    return together(parts)


AT_ONCE = 24  # how many clauses in a row are read as one statement: a long message takes time in step with its length


def left_of(state: dict, words: str, named) -> str:
    """The words less every statement the question makes itself. `named`: chatbuild.library_named."""
    everything, names, asking = items(state)
    if not everything and not state.get("library") and not any(suggested(state, c) for c, _ in clauses(words)):
        return words
    weaker = {said(m.get("section")) for m in state.get("library") or [] if not m.get("by_default")} - {""}
    pieces, parts, about, n = clauses(words), [], "", 0
    own = {w for v in (state.get("yes_to") or {}).get("do") or [] for w in (v, "make", "create", "build")}
    small = not state.get("as_planned") and "\nWhat changes on the form" not in str((state.get("question") or {}).get("text") or "")
    ahead = bool(GOES_AHEAD.search(words.casefold()))
    while n < len(pieces):
        for end in range(min(len(pieces), n + AT_ONCE), n, -1):  # the longest first: a question's own words may hold a comma or an "and"
            clause = "".join(a + b for a, b in pieces[n:end - 1]) + pieces[end - 1][0]
            again = component(state, clause, named)
            if again:
                parts.append([again, pieces[end - 1][1] or ""])
                break
            if (ahead or state.get("library") and re.search(r"\bre-?us(?:e|es|ing)\b", words.casefold())) and the_new_fields(state, clause):
                break  # beside a go-ahead or the reuse; alone it may be a yes to the fields and no form
            offered = state.get("library") and re.search(r"\bre-?us(?:e|es|ing)\b", clause.casefold())  # an offer is taken by naming it: chatbuild reads that
            item = None if offered else true_of(clause, everything, names, asking, about, weaker)
            # "Yes, build page 1" may be a yes to that part alone; with a go-ahead for the whole beside it, it is not
            if item and small and re.search(r"\balso\b", clause.casefold()):
                continue  # beside a question about one thing it is one more thing
            if item and not item.listed and not small and _does(clause, names):
                item = None  # the list of changes has nothing about it: what is said to be done to it, or kept, is read as a request (issue 748)
            if item and (ahead or item.whole or not re.match(rf"(?:please )?(?:{'|'.join(own)})\b(?!.*\b(?:required|optional|mandatory)\b)", clause.casefold())):
                about = item.subject
                break
            points = suggested(state, clause)
            if points and len(points[1]) == 1 and (end == n + 1 or not points[0]):
                parts += [[points[0], pieces[end - 1][1]]] if points[0] else []
                break
        else:
            parts.append([without_pictures(state, pieces[n][0]), pieces[n][1]])
            end = n + 1
        n = end
    return words if parts == pieces else together(parts)
