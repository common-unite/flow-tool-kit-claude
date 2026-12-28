"""What the chat does with an answer to a question that writes (issues 779, 784 and 826).

A yes writes when it is a plain yes to that very question (plainyes, with the question's own words), and nothing else does. A plain no, and nothing beside it, drops what was asked (plainyes.is_plain_no). Any other answer is the chat's to read: it takes
something the question's own script can ask with, it is a new ask, or the same question is asked again with one line above it. No word of it is compared here. Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import re
import shlex

import plainyes  # the shared folder is on the path: chatbuild puts it there

HERE = pathlib.Path(__file__).resolve().parent
OFFERS = {  # what a script can ask again with, which it records with its question: what the person asks for, and the option
    "person": ("They name somebody else to give the permission set to", '--give-to "<their name>"'),
    "named": ("They name somebody else to give the permission set to", '--named "<their name>"'),
    "nobody": ("They say nobody is to be given it", "--give-to nobody"),
    "new": ("They want a section built new that this reuses a component for", '--new "<the section>"'),
    "reuse": ("They name a component of their library that the question offers", '--reuse "<its name>"'),
}


def why_not(state: dict, words: str) -> str | None:
    """Why these words are no yes to this file's question, None when they are one. The one gate: every script that writes on a yes comes here."""
    if not str(words or "").strip():
        return "There are no words in that answer"
    return None if plainyes.is_plain(words, (state.get("question") or {}).get("asks")) else f"\"{plainyes.quoted(words)}\" is more than a yes"


def again(state: dict) -> str:
    """The command that asks the same question with an offered answer in it."""
    plan = str(state.get("plan") or "plan.json")
    if "library_form" in state:
        return f"python3 {shlex.join([str(HERE / 'changeform.py'), plan])}"
    if "build_mode" not in state:
        return "the same newfields.py command again with"
    rows = ["--org-rows", str(state["rows_file"])] if state.get("rows_file") else []
    return f"python3 {shlex.join([str(HERE / 'buildtemplate.py'), plan, '--dry-run', '--chat', *map(str, state.get('run_with') or []), *rows])} --out <this file>"


def is_form(state: dict) -> bool:
    return "build_mode" in state or "library_form" in state


def anew(state: dict) -> str:
    """How what they ask for next is asked, by whose file this is: a design has edits, an email its own command, and any other change the command that wrote the file (issue 784: a question about an email
    named the form's command)."""
    if is_form(state):
        return "Make it in the design with the same command as this change, and ask the question it prints."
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


def next_step(state: dict, words: str = "") -> str:
    """What the chat does with an answer that is no plain yes: which of these it is, the chat reads. The question that is open now is the one that was asked, with one line above it."""
    asked = state["question"]
    ways = [f"{what}: {again(state)} {option}, and ask the question it prints." for what, option in (OFFERS[x] for x in asked.get("offers") or [])]
    if "to_leave_a_part_out" in state and (part := __import__("onlyasked").meant(state, words)):
        ways.append(f"They want it without a part of it: python3 {shlex.join([str(HERE / 'changeform.py'), str(state['plan'])])} --without {part}, and ask the question it prints.")
    ways += [f"It asks for more than the question names, or for something else: that is a new ask. {anew(state)}",
             f"Anything else: ask the question below, word for word, and end the turn. Their next message, whole, is the answer (--question {asked['id']})."]
    return "Nothing of this answer is a yes, and nothing is sent.\n" + "\n".join(f"{n}. {x}" for n, x in enumerate(ways, 1)) + f"\n{asked['text']}"
