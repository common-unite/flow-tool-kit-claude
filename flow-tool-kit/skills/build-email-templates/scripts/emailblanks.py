"""Words with a blank in them ("[program contact]"): the sentence that has it goes, and nothing beside it (issue 732). Used by chatemail.py. Python 3 standard library only."""
from __future__ import annotations

import re

import emailbuild as eb
import emailedit

LEADS_IN = re.compile(r"(?:(?:do you )?have |got )?(?:any |more |other |further |a )*(?:questions?|concerns?)(?: (?:or|and) (?:questions|concerns|comments|problems))?\?|(?:do you )?need (?:any |more |some )*help\?", re.I)
WRITES = re.compile(r"\b(?:contact|write|e-?mail|call|phone|text|reach|ask|reply)\b", re.I)  # what a sentence on who to turn to says
EMPTY_LIST = re.compile(r"<(ul|ol)\b[^>]*>\s*</\1\s*>", re.I)
SINGLE = ("br", "img", "hr", "wbr", "input")


A_BLOCK, BLOCKS = emailedit.A_BLOCK, emailedit.BLOCKS


def closed(markup: str) -> bool:
    """Whether every tag opened in this piece is closed in it, in order."""
    up = []
    for m in re.finditer(r"<(/?)([a-z][\w-]*)[^>]*?(/?)>", markup, re.I):
        name = m[2].lower()
        if name in SINGLE or m[3]:
            continue
        if not m[1]:
            up.append(name)
        elif not up or up.pop() != name:
            return False
    return not up


def sentences_kept(text: str) -> str | None:
    """One paragraph's words without each sentence, or line, that has a blank, and without the short question that only led to it; None when a tag runs across it."""
    parts = re.split(r"((?<=[.?!])\s+|<br\s*/?>\s*)", text, flags=re.I)
    pieces = [(parts[i], parts[i + 1] if i + 1 < len(parts) else "") for i in range(0, len(parts), 2)]
    kept: list = []
    for said, after in pieces:
        if eb.PLACEHOLDER.search(eb.plain(said)):
            if not closed(said):
                return None
            if kept and LEADS_IN.fullmatch(eb.plain(kept[-1][0]).strip()) and closed(kept[-1][0]) and WRITES.search(eb.plain(said)):
                kept.pop()  # "Questions?" with nobody to write to; any other question stands by itself and stays
        else:
            kept.append((said, after))
    if not kept:
        return ""
    return "".join(a + b for a, b in kept[:-1]) + kept[-1][0]


def no_blank(text: str) -> str:
    """The words without what still has a blank: its sentence, or in rich text its paragraph where a tag runs across the sentence, and nothing else (issue 732: a line on
    what to bring went with the blank below it). Where neither can be told for certain the words stay as they are, and the build says what to ask."""
    if "<" not in text:
        return sentences_kept(text) or ""

    def block(m) -> str:
        if not eb.PLACEHOLDER.search(eb.plain(m[2])):
            return m[0]
        left = sentences_kept(m[2])
        return text[m.start():m.start(2)] + left + text[m.end(2):m.end()] if left and eb.plain(left) else ""
    out = EMPTY_LIST.sub("", A_BLOCK.sub(block, text))
    if eb.PLACEHOLDER.search(eb.plain(out)) and not re.search(rf"<(?:{BLOCKS}|ul|ol|table)\b", out, re.I):  # no paragraph of its own: loose words with a bold one in them
        left = sentences_kept(out)
        out = out if left is None else left
    return text if eb.PLACEHOLDER.search(eb.plain(out)) else out
