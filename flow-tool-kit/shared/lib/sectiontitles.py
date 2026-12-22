"""A section's number, written once: one copy for the skill that reads a form and the one that checks its design.

Many forms print a section's number twice: in a badge (a circle, a square, a tab) and again in the words beside it
("Section 1: Applicant Information"). A text read puts both on one line, "1 SECTION 1: APPLICANT INFORMATION", and that
line copied as the title shows the number twice on the form. The badge is decoration, so the title is the words.

- `once(title)` is the title without the badge, when nothing else can be meant: a bare number, then words that say the same
  number and end there or go on after punctuation ("1 Section 1: Driving", "1 Section 1"). None otherwise.
- `perhaps(title)` is the same for a title a script cannot tell: the words go straight on ("1 Section 1 Review", "1 Step 1
  of 4", "1 Part 1 Of The Policy"), the number is punctuated or a letter ("1. Section 1: Cars", "A Part A"), or the number
  opens a list ("1 1. Cars"), or the words come twice. It may be a badge, or what somebody wrote, so it is asked, never changed.
- A badge that is the only number ("1 Applicant Information") is part of the title; so is a number that differs ("2 Section
  1: Review"), a number inside the words ("Section 3: 3 shifts") and a list inside a title ("Sign: 1. Read 2. Agree").
- `line(text)` and `unsure(text)` are the two for a line of a page's text. A numbered sentence or a row of a table is no
  heading and stays word for word. The line keeps its place on the page.

A title that really repeats its number (someone typed it so) says why in `title_number`, on the capture's page or on the
plan's section. Python 3 standard library only.
"""
from __future__ import annotations

import html
import re

KEY = "title_number"
# A source Claude reads by looking at it: whether the number is a badge is there to see, and what an image does not show is
# an unknown listed with the draft, never a question and never a stop
IMAGES = ("photo", "image", "screenshot", "scan")
WORDS = (r"(?i:section|part|step|page|article|chapter|schedule|appendix|annex|exhibit|module|unit|block|stage|phase|"
         r"secci[oó]n|parte|paso|p[aá]gina|partie|[eé]tape)")
NUMBER = r"(?:\d{1,3}|[IVXLC]{1,6}|[A-Z]|[①-⑳])"
CIRCLED = range(0x2460, 0x2474)
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
SEPARATOR = "[:.)|,\u00b7" + chr(0x2013) + chr(0x2014) + "-]"
# What follows the words' own number. Ended: the end, or punctuation and a space ("Section 1: "). Never "Section 1.2" or
# "Part 4-H", where the number belongs to something else. Open: the words go straight on ("Section 1 Review")
ENDED = rf"(?=\s*$|\s*(?![,|]){SEPARATOR}(?:\s|$))"
OPEN = rf"(?=\s*$|\s*{SEPARATOR}(?:\s|$)|\s+\S)"
SAID = rf"{WORDS}\s*(?:#|(?i:no\.?)\s)?\s*(?P<said>{NUMBER})"
SURE = re.compile(rf"^\s*(?P<badge>\d{{1,3}}|[\u2460-\u2473])(?P<gap>\s*)(?P<words>{SAID}{ENDED}.*)$", re.S)
BADGE = re.compile(rf"^\s*[#(\[]?(?P<badge>{NUMBER})[.):\]]*\s*{SEPARATOR}?(?P<gap>\s*)(?P<words>{SAID}{OPEN}.*)$", re.S)
# "1 1. Applicant Information": a badge and a numbered title, or a list
LISTED = re.compile(r"^\s*[#(\[]?(?P<badge>\d{1,3}|[\u2460-\u2473])[.):\]]*(?P<gap>\s+)(?P<words>(?P<said>\d{1,3})[.):]\s+\S.*)$", re.S)
# "Section 1 Section 1: Applicant Information"
TWICE = re.compile(rf"^\s*(?P<head>{WORDS})\s*(?P<badge>{NUMBER})\s*{SEPARATOR}?(?P<gap>\s+)"
                   rf"(?P<words>(?P<again>{WORDS})\s*(?P<said>{NUMBER}){OPEN}.*)$", re.S)
COLUMN = 4  # this many spaces between a number and words is a table's next column, not a badge and its title
HEADING = 100  # a longer line is a sentence


def circled(number: str) -> bool:
    return len(number) == 1 and ord(number) in CIRCLED


def value(number: str):
    """A number as it counts: 1, 01, I and a circled 1 are one number."""
    if circled(number):
        return ord(number) - CIRCLED.start + 1
    if number.isdigit():
        return int(number)
    if set(number) <= set(ROMAN):
        digits = [ROMAN[c] for c in number]
        return sum(-d if digits[i + 1:] and digits[i + 1] > d else d for i, d in enumerate(digits))
    return number


def plain(title) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(title or ""))).split())


def _same(pattern: re.Pattern, text: str):
    """The match whose badge and words say one number, apart from each other, or None."""
    found = pattern.match(text)
    if not found or value(found["badge"]) != value(found["said"]):
        return None
    if not circled(found["badge"]) and found.end("badge") == found.start("words"):
        return None  # "1Section 1" is a word somebody typed
    if pattern is TWICE and found["head"].casefold() != found["again"].casefold():
        return None
    return found


def once(title) -> str | None:
    """The title with its number once, when nothing else can be meant. A rich text title comes back as plain text."""
    found = _same(SURE, plain(title))
    return found["words"].strip() if found else None


def perhaps(title) -> str | None:
    """The title as it would read without what may be a badge, when only a person can tell; None when it is sure, or no
    number is there twice."""
    text = plain(title)
    if once(text):
        return None
    found = next(filter(None, (_same(pattern, text) for pattern in (BADGE, LISTED, TWICE))), None)
    return found["words"].strip() if found else None


def line(text: str) -> str | None:
    """A line of a page's text without its badge, the words left where they are, or None when there is none to leave out."""
    found = _same(SURE, text)
    return " " * found.start("words") + found["words"] if found and len(found["gap"]) < COLUMN else None


def unsure(text: str) -> str | None:
    """A heading's line that may print its number twice, as it is, for a person to say; None for every other line. A
    sentence is no heading: its number is punctuated, its word is not capitalized, or it is long."""
    found = _same(BADGE, text)
    bare = found and not re.search(r"[^\w\s\u2460-\u2473]", text[:found.start("words")]) and len(found["gap"]) < COLUMN
    heading = found and found["words"][0].isupper() and len(text.strip()) <= HEADING and not text.rstrip().endswith(".")
    return " ".join(text.split()) if bare and heading and line(text) is None else None


def named(titles: list[str]) -> str:
    return "; ".join(titles[:6]) + ("; ..." if len(titles) > 6 else "")
