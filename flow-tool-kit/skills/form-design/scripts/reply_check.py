#!/usr/bin/env python3
"""Whether the reply about a drawn canvas says every line the draw printed for it (issue 734).

    python3 scripts/reply_check.py _forms/<slug>/design - <<'REPLY'
    ...the whole reply...
    REPLY

Prints READY, or NOT READY with the draft whole, each line it left out or changed put in, and each line of its own that gives another count than the boards named and taken
out (issue 776: 37 lines were named to be copied by hand, and the short draft went out as it was). That whole one is checked the same way: it is READY, and only a reply that
was READY counts as sent (replycheck.ready). A question of its own beside the printed one is taken out: a reply asks one thing (issue 806). One it cannot make whole, for want of the canvas's address, is not handed back as finished. Both are answers, so both exit 0: the person saw "Failed" on a check that worked
(issue 753). Exit 2: it could not check, and says why.
The words alone, with no `-`, are checked the same way; with none at all it prints the reply that is to be sent, whole, and exits 0 (issue 785: the draw's own output was cut off
before it).
A reply that says a form is built is not sent either while what the build made is not in the org's component library yet: the publish calls are named again (issue 753).
Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import select
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.append(str(_SHARED_LIB))
from formdesign import asboard, replycheck  # noqa: E402
import libraryupdates  # noqa: E402
import savedlibrary  # noqa: E402


def given() -> str:
    """The words handed to it, "" when nobody hands any: never a wait for them."""
    if sys.stdin is None or sys.stdin.closed or sys.stdin.isatty():
        return ""
    try:
        ready = select.select([sys.stdin], [], [], 1)[0]
    except (OSError, ValueError):  # no real file behind it
        ready = True
    return sys.stdin.read() if ready else ""


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) not in (1, 2) or args[0].startswith("-"):
        print(__doc__)
        return 2
    out = pathlib.Path(args[0])
    out = out if (out / replycheck.FILE).is_file() else out / "design"
    if not (out / replycheck.FILE).is_file():
        print(f"No printed reply is kept in {args[0]}: draw the form first.")
        return 2
    waits = libraryupdates.waiting(savedlibrary.home(out.parent / "plan.json"), out.parent)
    if waits:
        print(f"NOT READY: what the build made is not in the org's component library yet, so this reply is not sent. Make the publish calls it printed (the files are in {waits}), then "
              "chatbuild.py words <the build's file> --published all (--published no when one cannot be made, after one more try), and send the words it prints.")
        return 0
    unshown = asboard.left(out)
    if unshown:
        print("NOT READY: the board does not show a change that was made to this design, so no reply says it is done. Draw it again, or say what the form does instead:")
        print("\n".join(f"- {x}" for x in unshown))
        return 0  # as below: an answer, and no failed check
    said = given() if len(args) == 1 else sys.stdin.read() if args[1] == "-" else pathlib.Path(args[1]).read_text(encoding="utf-8")
    if len(args) == 1 and not said.strip():
        print(replycheck.HOW.format(command=f"python3 {HERE}/reply_check.py {args[0]}"))
        print("\n".join(replycheck.printed(out)))
        return 0
    said, second = replycheck.one_question(out, said)
    said, wrong = replycheck.agrees(out, said)
    left = replycheck.missing(out, said)
    if not (left or wrong or second):
        replycheck.ready(out)
        print("READY: every line is in it. Send it as it is, and add nothing of your own, but for one line that puts right something you told them that was not so.")
        return 0
    whole = replycheck.whole(out, said)
    done = "\n".join(whole)
    still = [*replycheck.missing(out, done), *replycheck.agrees(out, done)[1]]  # the reply handed back passes this very check, or is not called whole
    why = [f"{len(left)} line{'s are' if len(left) != 1 else ' is'} left out or changed"] if left else []
    why += [f"{len(wrong)} of the lines below had another number than the boards"] if wrong else []
    why += [f"it asks {len(second)} more beside its one question"] if second else []
    print(f"NOT READY: {', and '.join(why)}, so this reply is not sent yet.")
    print("".join(f"- {x}\n" for x in left if len(left) < 4 and not x.startswith(replycheck.LINK)) + "".join(f"PUT RIGHT, the boards say otherwise: {x}\n" for x in wrong) + "".join(f"TAKEN OUT, ask it when this one is answered: {x}\n" for x in second), end="")
    if any(x.startswith(replycheck.LINK) for x in still):
        print(f"WHAT TO ADD: the last line, which is \"{replycheck.LINK.strip()}\" and the address of the canvas these boards were published to. I do not have it, so the reply below ends without it: "
              "put it under it, then run this check on all of it.")
    else:
        print("The reply below is yours made whole. Run this same check on it, as it is: it is READY then, and that one is sent.")
    print("\n".join(["THE WHOLE REPLY:" if not still else "THE REPLY WITHOUT ITS LAST LINE:", *whole, "END OF THE REPLY"]))
    return 0  # not yet, and no failure: the first words say which


if __name__ == "__main__":
    sys.exit(main())
