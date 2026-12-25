"""A design whose last printed reply was not sent, checked before the build's own question is asked (issues 784 and 785).

The draw prints a reply that says what the form creates, and form-design's reply_check.py says READY when all of it is in the message that goes out. A build question over a reply that never was
READY asks for a yes to a design the person has not read. So the dry run stops first: it prints that reply and the one command that goes on, and writes nothing but the word in its own file that there
is no question yet. A yes given to such a reply (--approved) is to words they did not have, and stops the same way.

Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import shlex
import sys

import siblings

HERE = pathlib.Path(__file__).resolve().parent
THEIRS = "<their whole answer to that reply>"
STOPPED = "Nothing was asked or written: the last reply printed about this design was never READY, so the person has not read all of it."


def owed(plan: pathlib.Path) -> list[str]:
    """That reply, whole; [] when it was READY, or no draw kept one."""
    design = pathlib.Path(plan).resolve().parent / "design"
    if not (design / "reply.json").is_file():
        return []
    folder = siblings.find(str(HERE.parent), "form-design", subdir="scripts", markers=["formdesign/replycheck.py"])
    if folder not in sys.path:
        sys.path.append(folder)
    from formdesign import replycheck
    return replycheck.owed(design)


def again(argv: list) -> str:
    """The same command; the yes it was given is replaced by the one that is still to come."""
    words = [str(x) for x in argv]
    for n, word in enumerate(words):
        if word == "--approved" and n + 1 < len(words):
            words[n + 1] = THEIRS
        elif word.startswith("--approved="):
            words[n] = f"--approved={THEIRS}"
    return shlex.join(["python3", str(HERE / "buildtemplate.py"), *words])


def stop(reply: list, argv: list, out=None) -> int:
    """Printed; `out`, the build's file, says it too, so no request or question of an earlier run is left in it."""
    if out:
        pathlib.Path(out).write_text(json.dumps({"build_mode": "records", "next": f"{STOPPED} Check and send that reply first, then run: {again(argv)}"}, indent=1, ensure_ascii=False))
    print("\n".join([STOPPED, "Check and send the reply below first, as its first line says.", f"Once it was READY and is sent, this goes on: {again(argv)}", *reply]))
    return 0  # an answer, and no failed check
