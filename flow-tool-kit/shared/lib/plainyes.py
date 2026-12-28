"""One rule for a yes to every question that writes: a form, a field, a permission set, an email, a theme (issues 779, 784 and 826).

It asks one thing of a reply: is there a word in it that this question does not explain? No comparison tells what such a word means ("Yes, but later", "Yes, and a phone number"), so nothing is written on
it, and the same question is asked again. The order of the words does not matter. A reply is a yes when

    1. it agrees: a word of AGREES or PRAISES, or the question's own act ("build it" to "Shall I build it?"), and
    2. every word of it is one of these: agreement, a small word that adds nothing (SMALL), or the question's own (onequestion.put keeps them with it): its act in the words of SAME, the thing it is
       about, what that is called, the org it names and the kind of org that is.

What is not on a list is no yes, so a word that turns or limits a meaning is never put on one: no, not, but, if, only, just, first, later, before, too, another, off, back, any number. Three things follow:
- a name counts whole or not at all: "Riverside" is not the org "Riverside Dev", and a form called "Not now" makes "not" no small word.
- the thing and its name count beside an act, or with praise of them: "Yes, build the form" and "Yes, the form looks good" are yeses, "Yes, the form" may be a part of it.
- praise after the act in one breath says how ("make it nice", "to the right"), so it is a yes only before it.
A question in return is no yes, with its mark or without one (ASKS), nor is "please approve", which asks it of somebody.

    is_plain(reply, asks)     whether it is a yes. asks: the question's own words, None where only agreement counts. by_name in it: the org has to be named too
    is_plain_no(reply, asks)  whether it is a no and nothing beside it. Only this drops what was asked: "No, it looks good, go ahead" is asked again
    quoted(reply)             their words, for between quotes
    not_acted_on(replies)     for the reply after the change: what else they said, which the yes did not cover

It imports nothing of any skill. Python 3 standard library only.
"""
from __future__ import annotations

import re

AGREES = ("yes|yes sir|yes ma'am|i said yes|yep|yeah|yup|yess|ye|y|ok|okay|k|sure|sure thing|absolutely|definitely|certainly|exactly|of course|correct|confirmed|i confirm|approved|approve|i approve|i'm sure|i am sure|agreed|works|\U0001f44d|"
          "go|go ahead|go right ahead|go for it|let's go|good to go|proceed|ship it|make it happen|make it so|yes to all|do it|do that|do this|do so|do them|do all of it|do it all|please do|please do so")
PRAISES = "right|all right|alright|good|all good|great|perfect|excellent|awesome|wonderful|cool|nice|fine"
SMALL = ("the|it|them|that|this|these|those|please|pls|now|thanks|thank you|so much|and|in|my|our|all|everything|of|with it|with this|with that|with them|with the|again|there|go on|continue|carry on|for me|for us|as is|as shown|as planned|org|salesforce|you|can|may|"
         "is|are|it's|that's|thats|let's|lets|look|looks|sounds|love it|i love it|happy with it|i'm happy with it|ready|i'm ready|right away|no changes|no changes needed|no problem|no worries")
AFTER_PRAISE = "to me|by me|with me|to us|by us|with us"  # "looks good to me", and never "send it to me"
ASKS = re.compile(r"\b(?:can|may) (?:you|i|we|it)\b(?= )|\bis (?:it|this|that|there|the)\b|\b(?:do|are) (?:you|they|we)\b|\b(?:please|pls) approve\b")
YOU_CAN = re.compile(r"\byou (?:can|may)\b")
NOS = "no|nope|nah|no thanks|no thank you|not now|not yet|stop|cancel|don't|do not"
DONT = {"don't", "do not", "stop", "cancel"}
MAKING = ("build", "make", "create", "add", "set up")
SAME = {**dict.fromkeys(MAKING, MAKING), "write": ("write", "save"), "finish": ("finish", *MAKING), "go on": ("continue", "carry on", "finish", "try"), "send": ("send", "try"), "turn": ("turn", "turn on"),
        **dict.fromkeys(("change", "update"), ("change", "update", "save", "apply", "make", "build", "create", "set up")), **dict.fromkeys(("give", "assign"), ("give", "assign"))}  # one act in other words; "add" is a change of its own ("Yes, add it" to a question that takes something off)
A_CHANGE = ("change", "changes", "update", "updates", "edit", "edits")  # what a question that changes something is about
KINDS = {"test": ("test org", "sandbox", "scratch org"), "production": ("production", "live org")}
DROPPED = "You said no: nothing was changed, the changes you declined are dropped."  # the reply to a no to a change, whatever else it said
MOST = 200  # of a reply, in quotes


def _words(text) -> str:
    """Its words, each stop between them as a bar."""
    text = re.sub(r"[\u201c\u201d]", '"', str(text or "").replace("\u2019", "'").casefold())
    return re.sub(r"(?: \|)+$", "", " ".join(re.sub(r"[.,!;:\n\r()\u2013\u2014-]+", " | ", text).split()))


def _of(kind: str, *phrases) -> dict:
    return {x: kind for p in phrases if (x := _words(p))}


def _lists(asks: dict) -> dict:
    """{each word or phrase that may stand in a reply to this question: what it is}."""
    does = str(asks.get("do") or "")
    acts = {does, *SAME.get(does, ())} - {""}
    things = [x for x in asks.get("what") or [] if x]
    if "changes" in f"{things} {asks.get('says')}" or does in ("change", "update"):
        things += A_CHANGE
        acts |= {"make", "apply", "save"}
    things += [x[:-1] for x in things if x.endswith("s")]
    things += [f"new {x}" for x in things if does in MAKING]
    names = [y for x in asks.get("names") or [] for y in (x, f'"{x}"')]
    ups = [f"set {x} up" for x in ("it", "that", "this", "them")] if does in (*MAKING, "change", "update") else []
    return {**_of("small", *SMALL.split("|"), *(["on"] if does == "turn" else [])), **_of("praise", *PRAISES.split("|")), **_of("to me", *AFTER_PRAISE.split("|")), **_of("yes", *AGREES.split("|")), **_of("thing", *things),
            **_of("act", *acts, *ups, asks.get("says")), **_of("org", *KINDS.get(asks.get("kind"), ())), **_of("name", *names), **_of("org", *(asks.get("orgs") or [])), "|": "stop"}


def _read(text: str, lists: dict) -> list | None:
    """[(phrase, what it is)] of the whole reply, the longest first at each place; None when one word is on no list."""
    out, words, longest = [], text.split(), max((len(x.split()) for x in lists), default=1)
    while words:
        n = next((n for n in range(min(longest, len(words)), 0, -1) if " ".join(words[:n]) in lists), 0)
        if not n:
            return None
        out.append((" ".join(words[:n]), lists[" ".join(words[:n])]))
        words = words[n:]
    return out


def is_plain(reply, asks: dict | None = None) -> bool:
    asks, text = asks or {}, _words(reply)
    if "?" in text or text.endswith(" and") or ASKS.search(YOU_CAN.sub("", text)):  # one that breaks off is not whole
        return False
    found = _read(text, _lists(asks))
    if not found:
        return False
    kinds, acted, before, open_thing = {k for _, k in found}, False, "", False
    for _, kind in found:
        if kind == "praise" and acted or kind == "to me" and before != "praise":
            return False
        acted = kind == "act" or acted and kind != "stop"
        open_thing = kind in ("thing", "name") or open_thing and kind != "praise"
        before = kind
    if asks.get("by_name") and not re.search(rf"(?<!\w)(?:{'|'.join(re.escape(_words(x)) for x in asks['by_name'])})(?!\w)", text):
        return False
    ahead = any(x.startswith("go") for x, k in found if k == "yes")
    return bool(kinds & {"yes", "praise", "act"}) and ("act" in kinds or ahead or not open_thing)


def is_plain_no(reply, asks: dict | None = None) -> bool:
    """A no and nothing beside it: what was asked about is dropped, and no later question carries it. An act counts only after "don't" and its like."""
    found, no, dont = _read(_words(reply), {**_lists(asks or {}), **_of("no", *NOS.split("|"))}), False, False
    for words, kind in found or []:
        if kind == "praise" or kind == "to me" or kind in ("yes", "act") and not dont:
            return False
        no, dont = no or kind == "no", words in DONT if kind == "no" else dont and kind == "small"
    return no


def quoted(reply) -> str:
    """Their words, for between quotes."""
    text = " ".join(str(reply or "").split()).replace('"', "'")
    return text if len(text) <= MOST else text[:MOST].rstrip() + "..."


def not_acted_on(replies: list) -> str | None:
    """replies: each one after which the same question was asked again. One that only agreed asked for nothing."""
    said = list(dict.fromkeys(quoted(x) for x in replies or [] if str(x or "").strip() and not is_plain(x)))
    return f"Not acted on: you also said {' and '.join(chr(34) + x + chr(34) for x in said)}. I made only what I had listed: tell me what else you want, and I plan it." if said else None
