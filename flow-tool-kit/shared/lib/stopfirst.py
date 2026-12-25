"""A command that stops says why in its first line (issue 748: a dry run ended with exit 4 behind a long answer, and what the chat was shown was cut off before the reason).

    sys.exit(stopfirst.run(main))

Everything the command prints is kept until it ends. Where it stopped, the reason goes above it; a command that went well prints what it printed.
Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import io
import re
import sys

STOPS = (1, 4)  # 1: something stopped it. 4: build-template asks its question first. Any other exit code is an answer of its own
REASON = (re.compile(r"\s*(?:STOPPED|Stopped|Nothing was )"), re.compile(r"\s*(?:ERROR|NOT READY)\b"))
MOST = 600


def reason(text: str) -> str:
    """The line that says why: the stop's own words with the first error under them, else the last line."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    stop, error = (next((x for x in lines if kind.match(x)), "") for kind in REASON)
    more = len({x for x in lines if REASON[1].match(x)}) - 1
    also = f"({more} more error{'' if more == 1 else 's'} below)" if more > 0 else ""
    return " ".join(dict.fromkeys(x for x in (error, also, stop) if x)) or (lines[-1] if lines else "")


def run(main, *args) -> int:
    kept, code, why = io.StringIO(), None, ""
    try:
        with contextlib.redirect_stdout(kept):
            code = main(*args)
        return code
    except (Exception, SystemExit) as stop:  # its own message is the reason; a wrong command line's is argparse's
        why = "" if isinstance(stop, SystemExit) and not isinstance(stop.code, str) else str(stop).strip().split("\n")[0]
        raise
    finally:
        text = kept.getvalue()
        why = (why or (reason(text) if code in STOPS else ""))[:MOST]
        if text.strip() and why and not text.lstrip().startswith(why):
            text = f"STOPPED: {why}\n{text}"
        sys.stdout.write(text)
        sys.stdout.flush()
