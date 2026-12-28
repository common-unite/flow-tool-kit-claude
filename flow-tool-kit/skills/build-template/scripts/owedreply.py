"""A design whose last printed reply was not sent, checked before the build's own question is asked (issues 784 and 785).

The draw prints a reply that says what the form creates, and form-design's reply_check.py says READY when all of it is in the message that goes out. A build question over a reply that never was
READY asks for a yes to a design the person has not read. So the dry run stops first: it prints that reply and the one command that goes on, and writes nothing but the word in its own file that there
is no question yet.

Once a build was asked for, its question stands until it has its answer (`stands`, `answered`). A change of the design, or its library, is then drawn in between, and that draw's reply never went out with the
question under it: the person read "there is no other question" while one was open, or got the canvas's reply a second time in place of the build they asked for (the walk of issue 826). The draw now names
the dry run, and the dry run prints one reply: what changed, and its question.

Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import shlex
import sys

import onequestion
import siblings

HERE = pathlib.Path(__file__).resolve().parent
ASKED = "build-asked.json"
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


def _kept(plan) -> pathlib.Path:
    return pathlib.Path(plan).resolve().parent / ASKED


def stands(plan, argv: list) -> None:
    """The person asked for this build. Said in the form's folder, where form-design's draw reads it (its replycheck.build_again)."""
    _kept(plan).write_text(json.dumps({"again": again(argv)}, ensure_ascii=False) + "\n", encoding="utf-8")


def standing(plan) -> bool:
    return _kept(plan).is_file()


def answered(plan) -> None:
    if plan:
        _kept(plan).unlink(missing_ok=True)


def of_the_change(printed: list) -> list[str]:
    """What the draw's reply says of the change: no question of its own, and nothing the first reply said. Of a whole first reply, only that it is drawn, and where: the question names what counts."""
    changed, out = str(printed[0]).startswith("THE REPLY TO THIS CHANGE"), []
    for line in printed[1:]:
        if line.startswith((*onequestion.LEAD, "END OF THE REPLY")):
            break
        text = re.sub(r"^\d+\. ", "", line)
        if text.strip() and "?" not in onequestion.QUOTED.sub("", text) and "Nothing is in Salesforce yet." not in text and (changed or not out or text.startswith("Your canvas: ")):
            out.append(text)
    return [*out[:4], *(x for x in out[4:] if x.startswith("Your canvas: "))]


def together(plan, printed: list, ask: str) -> None:
    """The one reply, printed and kept as the draw keeps its own."""
    import builtreply
    design = pathlib.Path(plan).resolve().parent / "design"
    was = json.loads((design / "reply.json").read_text(encoding="utf-8"))
    said = "\n".join(of_the_change(printed))
    builtreply.show(design, [said, ask], mine="sentence of yours" in printed[0])
    now = json.loads((design / "reply.json").read_text(encoding="utf-8"))
    (design / "reply.json").write_text(json.dumps({**now, "stands": was.get("stands") or now["lines"], "printed": ["THE REPLY TO THIS CHANGE, said as printed:", *now["lines"], "END OF THE REPLY"]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def again(argv: list) -> str:
    """The same command."""
    return shlex.join(["python3", str(HERE / "buildtemplate.py"), *map(str, argv)])


def stop(reply: list, argv: list, out=None) -> int:
    """Printed; `out`, the build's file, says it too, so no request or question of an earlier run is left in it."""
    if out:
        pathlib.Path(out).write_text(json.dumps({"build_mode": "records", "next": f"{STOPPED} Check and send that reply first, then run: {again(argv)}"}, indent=1, ensure_ascii=False))
    print("\n".join([STOPPED, "Check and send the reply below first, as its first line says.", f"Once it was READY and is sent, this goes on: {again(argv)}", *reply]))
    return 0  # an answer, and no failed check
