#!/usr/bin/env python3
"""Whether the reply about a drawn canvas says every line the draw printed for it (issue 734).

    python3 scripts/reply_check.py _forms/<slug>/design - <<'REPLY'
    ...the whole reply...
    REPLY

Prints READY, or NOT READY with each line left out or changed, to be put in as printed, and exit 1: that reply is not sent (issue 748, where one went out without
the two lines this had just named). The same check on the whole reply says READY before it goes.
Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from formdesign import asboard, replycheck  # noqa: E402


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print(__doc__)
        return 2
    out = pathlib.Path(args[0])
    out = out if (out / replycheck.FILE).is_file() else out / "design"
    if not (out / replycheck.FILE).is_file():
        print(f"No printed reply is kept in {args[0]}: draw the form first.")
        return 2
    unshown = asboard.left(out)
    if unshown:
        print("NOT READY: the board does not show what the person asked for, so no reply says it is done. Draw it again, or say what the form does instead:")
        print("\n".join(f"- {x}" for x in unshown))
        return 1
    left = replycheck.missing(out, sys.stdin.read() if args[1] == "-" else pathlib.Path(args[1]).read_text(encoding="utf-8"))
    if not left:
        print("READY: every line is in it. Send it as it is.")
        return 0
    print(f"NOT READY: {len(left)} line{'s are' if len(left) != 1 else ' is'} left out or changed, so this reply is not sent yet. "
          f"Put {'each' if len(left) != 1 else 'it'} in as printed, and check the whole reply again:")
    print("\n".join(f"- {x}" for x in left))
    return 1


if __name__ == "__main__":
    sys.exit(main())
