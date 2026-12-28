"""The person's reply to a question that writes something: `brandkit.py confirm` (kitroute.py), and what goes into an org (orgsave.py). The
plugin's one rule for a yes (plainyes.py): the reply comes word for word, with the id of what the question listed, and only a plain yes
writes. What no script can see is whether the person typed it.
"""
import hashlib
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
import brandkit  # noqa: E402,F401  (puts ../../shared/lib on the path)
import onequestion  # noqa: E402  the one place that words a question
import plainyes  # noqa: E402


FILE_NOTE = "A quote, a $ or a ` in it: write the reply in a file with a file tool, and give --their-words-file=<that file> in place of --their-words"


def given(a):
    """(the reply, why there is none). A file named here holds the reply whole; an @ in the reply is a word of it."""
    words = a.their_words
    if a.their_words_file is not None:
        file = pathlib.Path(a.their_words_file)
        if not file.is_file():
            return "", f"there is no file {a.their_words_file} with their reply: write it there with a file tool, and run the same command"
        words = file.read_text(encoding="utf-8-sig")
    words = (words or "").strip()
    if re.fullmatch(r"<[^<>]*>", words):
        return "", f"{words} stands for the person's reply, and none was put in its place"
    return words, None if words else "no reply of the person came with it (--their-words), so nobody said yes"


def mark(*data):
    """The id of what a question lists: everything the write would write."""
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def ask(question, command, now, lines=()):
    """The one question (onequestion.put), whose plain yes writes what it lists, and what runs on the reply. lines: what is shown above it."""
    return [*lines, "Ask this one question, word for word, last in the reply, and end the turn. The person answers it, never you:", *("  " + x for x in question["text"].split("\n")),
            "On their reply, whatever it says, run this with it word for word. Only a plain yes writes. " + FILE_NOTE + ":",
            f'  {command} --draft={now} --their-words="<their reply>"']


def once_more(words, question):
    """The same question after a reply that was no plain yes, in the same words, with one line above it."""
    return onequestion.again(question, onequestion.refused(words))


def waits(a, question, command, now):
    """None on a plain yes to what is listed now: write it. Else (exit code, the lines to print), and nothing is written."""
    words, none = given(a)
    if plainyes.is_plain_no(words):
        return 0, ["Nothing is written: they said no. Say so in one line, and end the turn."]
    if a.their_words is None and a.their_words_file is None and not a.draft and not a.confirmed:
        return 0, ["Nothing is written yet.", *ask(question, command, now)]
    why = (none if none else "there is no id of what was asked" if not a.draft
           else "the id is not this question's: what it lists is not what it was when it was shown" if a.draft != now else None)
    if why:
        return 1, [f"Nothing is written: {why}. What it would write now, for the person to see before their yes:", *ask(question, command, now)]
    if plainyes.is_plain(words, question["asks"]):
        return None
    return 1, [f"Nothing is written: \"{plainyes.quoted(words)}\" is not a plain yes. What they ask for is a new ask, with its own question. When you cannot tell what they want:", *ask(once_more(words, question), command, now)]
