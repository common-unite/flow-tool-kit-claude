"""One rule for a yes to every question that writes: a form, a field, a permission set, an email (issues 779 and 784).

A live chat's "Yes, make the label <what it is now>" was a yes to the new label, "Yes, take it off." was a no, and "Yes, and greet them by First name" was written with no question. Words beside a yes were
compared with what had been asked, and no comparison tells what a person means. So nothing is compared: a yes is one of a short, closed list, and any other reply writes nothing.

    is_plain(reply)                       whether it is one of the list, whatever its case and punctuation
    is_plain_no(reply)                    whether it is a no and nothing beside it
    with_reply(question)                  the question, with the one word that writes said at its end
    one_line(reply, what_will_be_done)    the one question after a reply that is not: their words back, what would be done and nothing else

What a reply that is no plain yes means is the chat's to read, never a script's: it adds or changes something (an option that was offered included), and is a new ask with its own list, or it is asked about
in the one line. A plain yes to that line does what it says and nothing more, and the reply after it says that the other words were not acted on (not_acted_on).

It imports nothing of any skill. Python 3 standard library only.
"""
from __future__ import annotations

import re

_YES = r"(?:yes|yep|yeah|yup|ok|okay|sure|correct|confirmed|i confirm)"
_DO = (r"(?:go ahead|do it|do that|please do|proceed|(?:make|apply|save) (?:it|that|(?:all )?(?:of )?(?:the|this|that|these|those) changes?)|update it|update the form|build it|finish it|"
       r"(?:that is|that's|thats) (?:right|correct))")
_KIND = r"(?:please|thanks|thank you|now)"
_PLAIN = re.compile(rf"(?:{_YES}|{_DO})(?: (?:{_YES}|{_DO}|{_KIND}|and(?= {_DO})))*")
_NO = re.compile(r"(?:no|nope|no thanks|no thank you|not now|not yet|stop|cancel|do not|don't)(?: (?:please|thanks|thank you|stop|cancel|do not|don't))*")
REPLY = 'Reply "yes" to go ahead.'  # how every question that writes ends
DROPPED = "You said no: nothing was changed, the changes you declined are dropped."  # the reply to a no to a change, whatever else it said
MOST = 200  # of a reply, in quotes


_SEEN = re.compile(r"[\x20-\x7e\t\r\n\u00a0\u2013\u2014\u2018\u2019]*")  # a letter that only looks like one of these is no part of a yes


def _words(reply) -> str:
    return " ".join(re.sub(r"[\s,.!;:\-\u2013\u2014]+", " ", str(reply or "").replace("\u2019", "'").casefold()).split())


def is_plain(reply) -> bool:
    return bool(_SEEN.fullmatch(str(reply or "")) and _PLAIN.fullmatch(_words(reply)))


def is_plain_no(reply) -> bool:
    """A no and nothing beside it: what was asked about is dropped, and no later question carries it."""
    return bool(_NO.fullmatch(_words(reply)))


def with_reply(question) -> str:
    """The question with the word that writes said at its end. Whatever asks nothing stays as it is."""
    text = str(question or "").rstrip()
    return f"{text} {REPLY}" if text.endswith("?") else text


def quoted(reply) -> str:
    """Their words, for between quotes."""
    text = " ".join(str(reply or "").split()).replace('"', "'")
    return text if len(text) <= MOST else text[:MOST].rstrip() + "..."


def one_line(reply, what_will_be_done: str) -> str:
    does = " ".join(str(what_will_be_done).split()).rstrip()
    return f"You said: \"{quoted(reply)}\". I would do only this: {does}{'' if does.endswith(('.', '!', '?')) else '.'} Shall I go ahead with that and nothing else? {REPLY}"


def not_acted_on(replies: list) -> str | None:
    """For the reply after the change. replies: each one that was asked about in the one line."""
    said = list(dict.fromkeys(quoted(x) for x in replies or [] if str(x or "").strip()))
    return f"Not acted on: you also said {' and '.join(chr(34) + x + chr(34) for x in said)}. I made only what I had listed: tell me what else you want, and I plan it." if said else None
