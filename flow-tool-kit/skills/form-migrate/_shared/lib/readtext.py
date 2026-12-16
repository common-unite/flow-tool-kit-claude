"""A source's words as the respondent reads them: plain text, whole, with no note about the read in them (issue 511).

A form read by hand (in Claude in Chrome, from a photo, from a Word file) can come back as the page's markup
("<p>Answer in 500 words or less.</p>") or with a note where the read stopped ("...below, plea[cut off in the read]").
Neither is the source's words: the markup becomes plain text, and a read note is refused, because a note on a board or
in a plan reads as the form's own text. What was not read is the field's `unknown`, said with the draft.

    import readtext
    readtext.plain("<p>Fees &amp; dates</p><p>Due in May.</p>", paragraphs=True)  # "Fees & dates\n\nDue in May."
    readtext.read_note("Describe the plan in full. Inclu[cut off]")               # "[cut off]"

Python 3 standard library only.
"""
from __future__ import annotations

import html
import re

TAG = re.compile(r"</?[a-zA-Z][^<>]*>")
BREAK = re.compile(r"<br\s*/?>|</(?:p|div|li|h[1-6]|tr|blockquote)\s*>", re.I)
# A bracketed note that the words were not read whole: cut off, truncated, illegible, not read, or only an ellipsis.
# A source's own bracketed words ("[MM/DD/YYYY]") are kept.
NOTE = re.compile(r"\[[^\[\]]*?(?:\bcut\b|cut[- ]?off|truncat|illegible|unreadable|unclear|\bnot (?:read|visible|shown|captured)\b|"
                  r"n[o']t (?:read|see)\b|\.\.\.|…)[^\[\]]*\]", re.I)


def plain(text, paragraphs: bool = False) -> str:
    """The words without markup or entities. paragraphs: a block's breaks stay as blank lines; else one line."""
    text = str(text or "")
    if "<" not in text and "&" not in text:
        return " ".join(text.split()) if not paragraphs else text.strip()
    if paragraphs:
        text = BREAK.sub("\n\n", text)
    text = html.unescape(TAG.sub(" ", text))
    if not paragraphs:
        return " ".join(text.split())
    parts = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    return "\n\n".join(p for p in parts if p)


def read_note(text) -> str | None:
    """The first note about the read in the text, or None."""
    found = NOTE.search(html.unescape(str(text or "")))
    return found.group(0) if found else None
