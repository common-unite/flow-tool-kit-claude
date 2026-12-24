"""A section's number written once, in every read (shared lib sectiontitles.py): a badge beside words that already say its
number is left out of what the person confirms and of the capture, so both show the title the form will have."""
from __future__ import annotations

import pathlib
import sys

_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _LIB.parent)
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))
import sectiontitles  # noqa: E402
from sectiontitles import IMAGES, KEY, once, perhaps  # noqa: E402,F401

# A page somebody printed or drew: its badge is decoration. In a web form's own heading the words are what was typed.
PAPER = {"pdf", "photo", "image", "screenshot", "word", "docx", "paper", "scan"}


def without_badges(lines: list[str]) -> tuple[list[str], list[str]]:
    """(the lines without their badges, the headings a badge was left out of, as printed)."""
    out, dropped = [], []
    for text in lines:
        kept = sectiontitles.line(text)
        out.append(text if kept is None else kept)
        if kept is not None:
            dropped.append(" ".join(text.split()))
    return out, dropped


UNSURE = "A number that may be a badge"


def unsure(lines: list[str]) -> list[str]:
    """The headings only a person can tell: they are kept as printed."""
    return [heading for heading in map(sectiontitles.unsure, lines) if heading]


def asked(headings: list[str]) -> str:
    """The line that asks about them, with the read."""
    return (UNSURE + ", kept as printed because the text cannot tell. Look at the page, and when it does not settle it ask "
            f"with the read whether the first number is part of the title: {sectiontitles.named(headings)}")


def question(findings) -> str:
    """The one thing a read is unsure of, as the person is asked it, "" when it is sure (issue 726)."""
    for finding in findings or []:
        message = str(finding.get("message") if isinstance(finding, dict) else finding)
        if message.startswith(UNSURE):
            return f"Is the first number part of the title in {message.rpartition('part of the title: ')[2].rstrip('.')}?"
    return ""


def said(dropped: list[str]) -> str:
    """The line that names the headings a badge was left out of."""
    count = "1 heading prints its number" if len(dropped) == 1 else f"{len(dropped)} headings print their number"
    return (f"{count} twice, in a badge and in the words beside it. The title is the words, so the badge is left out: "
            f"{sectiontitles.named(dropped)}")
