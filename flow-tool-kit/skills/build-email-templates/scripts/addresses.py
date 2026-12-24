"""The one reader and the one validator of an email address in the email scripts (issue 732): "Desk at o'neil@example.org" gave neil@example.org, and "front|desk@example.org" gave
desk@example.org: another person's mailbox.

So nothing here lists what an address may be cut at. A candidate is everything between white space. Around it only this may stand, and it is taken off once: one pair of < > or ( ), a
"mailto:" that begins it, and one mark that ends a sentence after it. What is left is one address by itself, or it is no address: it is said by name and asked about. No piece of a word is
ever taken. Python 3 standard library only."""
from __future__ import annotations

import re

LOCAL = r"[A-Za-z0-9_+-]+(?:'[A-Za-z0-9_+-]+)*"
LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
WHOLE = re.compile(rf"{LOCAL}(?:\.{LOCAL})*@(?:{LABEL}\.)+(?:[A-Za-z]{{2,}}|xn--[A-Za-z0-9-]+)")
PAIRS, ENDS = {"<": ">", "(": ")"}, ".,;:!?"


def valid(text) -> bool:
    """Whether this is one address and nothing besides."""
    return isinstance(text, str) and len(text) <= 254 and bool(WHOLE.fullmatch(text))


def bare_of(word: str) -> tuple[str, int]:
    """(the word without the one pair, the one mailto: and the one closing mark that may stand around an address, how far in it begins); the word as it is where that leaves no address."""
    for end in (len(word), len(word) - 1 if word[-1] in ENDS else 0):
        for at in (0, 1) if end > 1 and PAIRS.get(word[0]) == word[end - 1] else (0,):
            inside = word[at:end - at]
            link = 7 if inside[:7].casefold() == "mailto:" else 0
            for cut in (0, 1) if inside[-1:] in tuple(ENDS) else (0,):
                one = inside[link:len(inside) - cut]
                one = one.partition("?")[0] if link else one  # what a link says besides who it goes to
                if valid(one) and not (cut and end < len(word)):
                    return one, at + link
    return word, 0


def found(text) -> list[tuple[str, int, int]]:
    """Every word with an @ that stands for an address, whole, with its place: valid or not. "@garden", a name on a social site, is none."""
    out = []
    for m in re.finditer(r"\S+", str(text or "")):
        if "@" in m[0] and not re.fullmatch(r"@\w+[.,;:!?]?", m[0]):
            word, at = bare_of(m[0])
            out.append((word, m.start() + at, m.start() + at + len(word)))
    return out


def one_in(text) -> tuple[str | None, str]:
    """(the one address in these words, "") or (None, why there is none that is certain, "" where they have none at all)."""
    words = list({w.casefold(): w for w, _, _ in reversed(found(text))}.values())[::-1]  # as it is written first
    if bad := [w for w in words if not valid(w)]:
        return None, f"{' and '.join(bad)} is not an email address I can read"
    if len(words) > 1:
        return None, f"{' and '.join(words)} are {len(words)} addresses, and this takes one"
    return (words[0] if words else None), ""


def all_valid(text) -> bool:
    """Whether a value is one address or several with commas, each whole."""
    return all(valid(x.strip()) for x in str(text).split(","))


APART = "p|div|br|hr|li|ul|ol|dl|dt|dd|table|thead|tbody|tfoot|tr|td|th|h[1-6]|blockquote|section|article|header|footer|pre"  # these set words apart; any other tag stands in the text
INLINE = re.compile(rf"(?:<!--.*?-->|</?(?!(?:{APART})\b)[a-z][^>]*>)+", re.I | re.S)


def unmarked(markup) -> str:
    """A markup without its inline tags, where a tag in the middle of a word is no white space: "o'<b>neil@example.org</b>" is one word, and one that cannot be read."""
    def gone(m) -> str:
        before, after = m.string[m.start() - 1:m.start()], m.string[m.end():m.end() + 1]
        edge = not before or before.isspace() or before in "<(>" or not after or after.isspace() or after in ")<" + ENDS or m.string[:m.start()].endswith("&nbsp;") or m.string[m.end():].startswith("&nbsp;")
        return "" if edge else "\ufffd"
    return INLINE.sub(gone, str(markup or ""))
