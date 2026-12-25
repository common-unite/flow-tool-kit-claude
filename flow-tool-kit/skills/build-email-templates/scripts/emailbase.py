"""What every part of chatemail.py uses: the stops it says, the files it names, its next command, and an email or a form in words. Python 3 standard library only."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shlex

import chatchange as cc  # noqa: E402
import ownfile  # noqa: E402
import emailbuild as eb  # noqa: E402
import emailplan as ep  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
N = "FlowToolKit__"
MERGE = re.compile(r"\{\{\{" + re.escape(eb.SUBMISSION) + r"\.(\w+)\}\}\}")


def shown(key: str, sent, got) -> str:
    """Where the two differ, in a few words of each."""
    a, b = str(sent), str(got)
    at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    cut = slice(max(0, at - 20), at + 40)
    return f"- {key}: I sent \"{a[cut]}\", and your org has \"{b[cut]}\"" if max(len(a), len(b)) > 70 else f"- {key}: I sent \"{a}\", and your org has \"{b}\""


class ToFix(ValueError):
    """What is still needed before a question can be asked: said, and no failure. `more`: what the command that is run next has besides."""

    def __init__(self, said: str, *more: str):
        super().__init__(said)
        self.more = more


class NoDraft(Exception):
    """What is still needed, found while the changes are put together: said as a ToFix is."""


class AskThem(Exception):
    """One question only they can answer comes before the draft: what it is, and what is run on each answer."""

    def __init__(self, question: str, then: str):
        super().__init__(question)
        self.then = then


class TellThem(Exception):
    """What was asked for cannot be done as the org is now, and what they can do about it, whole: said to them, and the turn ends."""

    def __init__(self, said: str, then: str):
        super().__init__(said)
        self.then = then


CHANGE_IT = ('--change "<the words as they are in the email>=><the new words>"',)
COMMAND = "chatemail_command"


def command_file(args) -> pathlib.Path:
    return place(pathlib.Path(args.out).with_name(pathlib.Path(args.out).stem + "-command.json"), args, fits=holds(COMMAND))


ME = f"python3 {shlex.quote(os.path.join(HERE, 'chatemail.py'))}"  # as it is run from the folder the chat works in, which is not this one


def again(args, *more: str) -> str:
    """The next command, whole: it runs from the folder the chat works in, and has only what is new."""
    return " ".join([ME, "all --out", shlex.quote(str(args.out)), *more])


A_CONTACT = re.compile(r"\b(?:contact|e-?mail|mailbox|phone|telephone|tel|mobile|cell|fax)\b", re.I)
A_PHONE, AN_EMAIL = re.compile(r"\b(?:phone|telephone|tel|mobile|cell|fax)\b", re.I), re.compile(r"\b(?:e-?mail|mailbox)\b", re.I)
CALL = re.compile(r"\b(?:call|phone|ring|text|dial)(?:\s+(?:us|me|them|her|him))?(?:\s+(?:at|on))?\s*$", re.I)  # the words right before a blank that takes a number
A_NUMBER = re.compile(r"\+?[\d() .-]{7,}(?:\s*(?:x|ext\.?)\s*\d+)?")


def in_quotes(text: str) -> str:
    """Words as a person types them in a command, in double quotes where that is safe."""
    return f'"{text}"' if not re.search(r'["$`\\!]', text) else shlex.quote(text)


NUMBER, ADDRESS, WORDS = "number", "address", "words"  # what a blank takes


def made_on(row: dict) -> str:
    at = re.match(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", str(row.get("CreatedDate") or ""))
    return f"made on {at[1]} at {at[2]} UTC" if at else "made on a date I could not read"


def told(args, row: dict) -> str:
    """The form's name, with when it was made where another one has it too."""
    one = next((x for twins, _ in getattr(args, "which", None) or [] for x in twins if x["Id"][:15] == str(row.get("Id"))[:15]), None)
    return f"{one['Name']}, {made_on(one)}," if one else row["Name"]


def inputs(args) -> list[pathlib.Path]:
    """Every file this run was given to read."""
    named = [*(getattr(args, "plans", None) or []), *(getattr(args, k, None) for k in ("build", "file", "design", "brand", "rows", "catalog", "config", "answers")),
             getattr(args, "words", None) if args.change in ("all", "start") else None, *(one_row(x)[1] for x in getattr(args, "row", None) or [])]
    return [pathlib.Path(p).resolve() for p in named if p]


def place(path, args, used=(), fits=lambda at: True) -> pathlib.Path:
    """Where a file this script names itself goes: never over one it was given, nor over one that is there, unless that is its own as it wrote it (ownfile) and `fits`."""
    first = at = pathlib.Path(path)
    n = 1
    while at.resolve() in inputs(args) or at in used or not ownfile.free(at) or ownfile.ours(at) and not fits(at):
        n += 1
        at = first.with_name(f"{first.stem}-{n}{first.suffix}")
    return at


def holds(*keys):
    """Whether a file is a JSON object with all of these."""
    def ours(at: pathlib.Path) -> bool:
        try:
            said = json.loads(at.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return isinstance(said, dict) and all(k in said for k in keys)
    return ours


def one_row(text: str) -> tuple[str, pathlib.Path]:
    key, _, file = (x.strip() for x in str(text).partition("="))
    if key == "org" and file:  # which org this is, read before the first command: never a second time (issue 762)
        return cc.chatbuild(SKILL_DIR).row_key(cc.chatbuild(SKILL_DIR).ORGANIZATION), pathlib.Path(file).expanduser()
    if not re.fullmatch(r"r\w{4,}", key) or not file:
        raise ValueError(f"--row takes a read's key and the file its answer is in, such as r12345678=answer.json, not {text!r}")
    return key, pathlib.Path(file).expanduser()


ON_FORM = {"confirmation": "confirmation", "saved": "Save Progress email", "resume": "resume link email", "start": "start invitation"}


def shows(t: dict) -> list[str]:
    """The answers an email shows, as the reply names them: what was asked for this one, and nothing else, is seen at a glance."""
    asks = {**dict(ep.CONTACT_ASKS), "Name": "Submission number"}
    return [asks.get(ep.bare(m)) or eb.lh.label_for(m) for m in dict.fromkeys(MERGE.findall(t["record"]["Subject"] + t["record"]["HtmlValue"])) if ep.bare(m) != "Internal_Resume_Link__c"]


def words(t: dict) -> str:
    """What the email says, each merged answer by its label: read here, so its page is not searched for it (issue 732: that search was shown as a failed step)."""
    return MERGE.sub(lambda m: f"[{eb.lh.label_for(m[1])}]", eb.plain(re.sub(r"<(style|title)\b.*?</\1>|<!--.*?-->", " ", t["record"]["HtmlValue"], flags=re.S | re.I)))


def subject(t: dict) -> str:
    """A subject as a person reads it: each merged answer by its label."""
    return MERGE.sub(lambda m: f"[{eb.lh.label_for(m[1])}]", t["record"]["Subject"])


DIFFERS = "    "  # before each line of what changes in an email the org has


def by_label(text: str) -> str:
    return MERGE.sub(lambda m: f"[{eb.lh.label_for(m[1])}]", text)
