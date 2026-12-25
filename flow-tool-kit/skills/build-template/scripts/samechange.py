"""One gate for every question that leads to a write (issue 779, the last review of it): a form's first build, a change, a stop part way, a copy, access, a value.

A yes writes when it is a plain yes (plainyes, shared), and nothing else does: "Yes, finish it with the page called Thanks" finished a form without that page, because the reader knew a change's
question by its text and this one read otherwise. So nothing is told from a question's text here. What the file recorded with the question says it: `does`, everything a yes to it writes, and `offers`,
the other answers its words offer. Whatever else an answer holds is a new ask, or is asked about in one line that says all of what the yes would do. Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import re
import shlex

import plainyes  # the shared folder is on the path: chatbuild puts it there

HEAD = "What changes on the form, from what is in your org now:"
NOT_PLAIN = " is more than a yes"
HERE = pathlib.Path(__file__).resolve().parent
OFFERS = {  # what a question can offer beside yes and no: how its words offer it, what the person asks for, and the option it is given with
    "person": (r"say their name instead of yes", "They name somebody else to give the permission set to", '--give-to "<their name>"'),
    "named": (r"\bSay yes for .+, or nobody\.", "They name somebody else to give the permission set to", '--named "<their name>"'),
    "nobody": (r"or say nobody", "They say nobody is to be given it", "--give-to nobody"),
    "new": (r'say "build .+ new" in place of yes|name it in place of yes: "build .+ new"', "They want a section built new that this reuses a component for", '--new "<the section>"'),
    "reuse": (r"To use one, name it in place of yes", "They name a component of their library that the question offers", '--reuse "<its name>"'),
}
SAY_NOBODY = re.compile(r"^(?:nobody|no one|none)\b", re.I)


def not_plain(words: str) -> str:
    return f"\"{plainyes.quoted(words)}\"{NOT_PLAIN}"


def offered(text: str) -> list[str]:
    """Which of them a question's words offer, kept in the file when it is asked."""
    return [name for name, (words, *_) in OFFERS.items() if re.search(words, str(text or ""))]


def is_offered(state: dict, words: str) -> bool:
    """"Nobody" is an answer where the question offers it, and no "no"."""
    return "nobody" in ((state.get("question") or {}).get("offers") or []) and bool(SAY_NOBODY.match(words.strip()))


def does(state: dict) -> list[str]:
    """Everything a yes writes from here, a line each. Before the first write it is what was recorded with the question, or all the question says; after it, each thing that is still to be made."""
    import madesofar
    asked = state.get("question") or {}
    if any(r.get("kind") != "read" and r["step"] in (state.get("done") or []) for r in state.get("requests") or []) or state.get("refused"):
        rest, rows = madesofar.left(state), asked.get("does") or state.get("listed_does") or []
        said = [[row for row in rows if row.startswith((place + ":", place + ","))] or [title] for title in rest for place in [re.sub(r" \(section \d+ of \d+\)$", "", title)]]
        return ["make what is not made yet:", *dict.fromkeys(x for row in said for x in row)] if rest else ["compare the form with its design"]
    if asked.get("does"):
        return list(asked["does"])
    from readanswer import as_asked
    lines = [x.strip() for x in as_asked(asked.get("text")).split("\n") if x.strip()]
    return [x.removeprefix("- ") for x in (lines[:-1] if len(lines) > 1 else lines) if not offered(x)]


def of_update(changes: list, texts: dict, dropped: list, header: list, make: dict | None) -> list[str]:
    """What the yes to a change writes, whole, for the file: what it changes, empties and takes off the form, the header it gets, and what is made before it, the field, its permission set and who is
    given it (issue 779: the one line named the question alone, and a yes to it made all four)."""
    import wholebuild
    emptied = [f"empty {'; '.join(rows)}" for k in ("emptied", "unsaid_emptied", "unnamed") if (rows := (texts or {}).get(k))]
    off = [f"take off the form: {'; '.join(dropped)}"] if dropped else []
    rows = changes[1:-1] if len(changes) > 2 else changes
    return [x.removeprefix("- ") for x in (*rows, *emptied, *off, *header, *((make or {}).get("lines") or [])) if x and x != wholebuild.ONE_YES and not offered(x)]


def one_line(state: dict, words: str) -> str:
    """What is asked in place of the list: their words, and all that a yes writes, never cut."""
    return plainyes.one_line(words, " ".join(x if x.endswith((".", "?", ":", '."')) else x + "." for x in does(state)))


def again(state: dict) -> str:
    """The command that asks the same question with an offered answer in it."""
    plan = str(state.get("plan") or "plan.json")
    return f"python3 {shlex.join([str(HERE / 'changeform.py'), plan])}" if "library_form" in state else "the same newfields.py command again with" if "named" in ((state.get("question") or {}).get("offers") or []) else "the same dry run again with"


def is_form(state: dict) -> bool:
    return "build_mode" in state or "library_form" in state


def anew(state: dict) -> str:
    """How what they ask for next is asked, by whose file this is: a design has edits, an email its own command, and any other change the command that wrote the file (issue 784: a question about an email
    named the form's command)."""
    if is_form(state):
        return "Make it in the design with the same command as this change, and ask the list it prints."
    if str(state.get("change")).startswith("email"):
        return "Run chatemail.py all --out <this file> with what changes, and ask the question it prints."
    return "Run the command that wrote this file again with what they ask for, and ask the question it prints."


def with_file(text: str, state: dict, file: str) -> str:
    """The file in the words of a stop. The one that puts a difference in an email right was written by the command of the email itself."""
    out = re.sub(r"-fix(?=\.json'?$)", "", file) if state.get("change") == "email fix" else file
    return text.replace("--out <this file>", f"--out {out}").replace("<this file>", file)


def later(state: dict) -> str:
    """What is said of a question that had its answer: how the same is asked again, when they want it after all."""
    return (f"If they ask for it later: {anew(state)}" if str(state.get("change")).startswith("email") else "If they ask for it later, chatbuild.py resume reads what is there and asks anew.")


def next_step(state: dict, words: str) -> str:
    """What the chat does with an answer that is no plain yes. Which of these it is, the chat reads: no word of it is compared here."""
    asked = state["question"]
    ways = [f"{what}: {again(state)} {option}, and ask the question it prints." for what, option in (OFFERS[x][1:] for x in asked.get("offers") or [])]
    ways += [f"It asks for more than the list, or for something else: that is a new ask. {anew(state)}",
             f"Anything else: ask only the one line below, and end the turn, with no list. Their next message, whole, is the answer (--question {asked['id']})."]
    return "Nothing of this answer is a yes, and nothing is sent.\n" + "\n".join(f"{n}. {x}" for n, x in enumerate(ways, 1)) + f"\n{one_line(state, words)}"
