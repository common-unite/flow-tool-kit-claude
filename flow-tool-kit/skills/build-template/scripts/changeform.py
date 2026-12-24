"""A change to a form that is built, in chat: its first command and its last (issue 740).

    python3 changeform.py _forms/<slug>/plan.json --edits -          the change, as form-design's draw_plan.py takes it, from the command's input
    python3 changeform.py _forms/<slug>/plan.json --after build-requests.json

The first puts the change in the plan, has form-design check and draw it, publishes nothing, and runs the dry run, so the reads of the org come out in one batch
from the first command: a chat had looked up the form and the org by itself before it. The last prints the calls that bring the boards the change touches onto the
canvas, then the reply in the build's own words: a draw prints a reply and a question of its own, and a chat gave both.

form-design never builds: it is this skill that runs its drawing. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shlex
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import chatbuild  # noqa: E402  puts the shared folder on the path
import reviewpage  # noqa: E402
import sentstate  # noqa: E402  what the canvas holds
import siblings  # noqa: E402

CALLS = ("Publish to ", "  call ", "    files: ", "Nothing changed ", "PICTURES", "Nothing is published yet")  # what a draw prints of its publish
NOW = "canvas-now"  # in design/: what the canvas says it holds, read with the org's own reads when this chat has not read it since its last publish


def form_design() -> pathlib.Path:
    return pathlib.Path(siblings.find(str(HERE.parent), "form-design", subdir="scripts", markers=["draw_plan.py"], env=reviewpage.ENV))


def run(script: str, *args, text: str | None = None) -> list[str]:
    """What one of form-design's scripts says, or a stop with all of it."""
    done = subprocess.run([sys.executable, str(form_design() / script), *map(str, args)], input=text, capture_output=True, text=True)
    if done.returncode:
        print((done.stdout + done.stderr).strip())
        sys.exit(done.returncode)
    return done.stdout.splitlines()


def draw(plan: pathlib.Path, more: list, text: str | None = None) -> list[str]:
    return run("draw_plan.py", plan, "--mode", "chat", *more, text=text)


def start(plan: pathlib.Path, edits: str, published: str | None = None) -> int:
    said = draw(plan, [*(["--published", published] if published else []), "--not-published", "--edits", "-"],
                sys.stdin.read() if edits == "-" else pathlib.Path(edits).read_text(encoding="utf-8"))
    print("\n".join(x for x in said if x.lstrip().startswith(("warning:", "Recorded as on the canvas")) or x.endswith("edit(s) applied")))
    look_at_the_canvas(plan)
    command = [str(HERE / "buildtemplate.py"), str(plan), "--dry-run", "--chat", "--out", str(plan.parent / "build-requests.json")]
    print("The change is in the plan and drawn, not published: the canvas follows once it is in the org.\nThe dry run: python3 " + shlex.join(command), flush=True)
    return subprocess.run([sys.executable, *command]).returncode


def look_at_the_canvas(plan: pathlib.Path) -> None:
    """Somebody else, or another chat, may have drawn on the canvas since this one published there: its own settings file says what it holds (issue 740). One read,
    with the org's, and none when this chat read the canvas and has published nothing since."""
    design, url = plan.parent / "design", json.loads(plan.read_text(encoding="utf-8")).get("canvas_url")
    shutil.rmtree(design / NOW, ignore_errors=True)
    if url and not sentstate.just_read(design):
        (design / NOW).mkdir(parents=True)
        print(f"In the same message as the reads below, read project/ftk-settings.json of {url} and save it as it came: {design / NOW / 'ftk-settings.json'}. "
              "It says what the canvas holds now; without it every board is sent again.")


def bound(plan: pathlib.Path, state: dict) -> None:
    """A stop unless this plan is the one the finished requests were made from, as it was compared (issue 740)."""
    held = json.loads(plan.read_text(encoding="utf-8"))
    ours, theirs = (str(x or "")[:15] for x in ((held.get("build") or {}).get("template_id"), (state.get("ids") or {}).get("template")))
    if not theirs or ours != theirs:
        raise chatbuild.BuildError(f"those requests are for the form \"{state.get('form') or theirs}\" ({state.get('plan') or 'no plan is named in them'}), and {plan} is another form. "
                                   "Nothing was drawn: give the plan and the requests file of the same form")
    if state.get("plan_is") != chatbuild.bound_to(held):
        raise chatbuild.BuildError(f"{plan} was changed after these requests were made from it, so what it says now is not in the org and was not compared. Nothing was drawn: run the dry run "
                                   "again (buildtemplate.py --dry-run --chat), and its yes brings the rest there first")


def told(row: dict) -> str:
    """A follow-up as the reply has it: its words, and the names it is about where the words do not say them."""
    what = row.get("what") or ""
    left = [str(n) for n in row.get("names") or [] if str(n) not in what]
    return f"{what} It is about: {', '.join(left)}.".strip() if left else what


def finish(plan: pathlib.Path, file: str) -> int:
    path = pathlib.Path(file)
    state = chatbuild.load(path)
    bound(plan, state)
    words = chatbuild.closing(state)
    if not words["compared"]["passed"]:
        print(json.dumps({k: words[k] for k in ("say_first", "next")}, indent=1, ensure_ascii=False))
        return 1
    now, more = plan.parent / "design" / NOW, []
    if (now / "ftk-settings.json").is_file():
        run("canvas_state.py", "now", plan, now / "ftk-settings.json")
    elif now.is_dir():  # it was asked for and is not here: what the canvas holds is not known
        more = ["--full"]
    calls = [x for x in draw(plan, more) if x.startswith(CALLS)]
    state["plan_is"] = chatbuild.bound_to(json.loads(plan.read_text(encoding="utf-8")))  # a draw keeps notes of its own in the plan
    path.write_text(json.dumps(chatbuild.sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(calls))
    if any(x.startswith("PICTURES") for x in calls):  # a canvas from before it kept what it holds: its pictures go first, once
        print("After those, run this command again: it prints the publish calls and the reply.")
        return 0
    if any(x.startswith("  call ") for x in calls):
        print("When every one of these calls went through, the next change in this chat takes --published all beside --edits (--published N when only the first N did). Leave it out "
              "when you are not sure: those boards are then sent again.")
    link, rows = json.loads(plan.read_text(encoding="utf-8")).get("canvas_url"), words.get("follow_ups") or []
    attach = list(dict.fromkeys(str(f) for row in rows for f in row.get("attach") or []))
    if attach:
        print("Attach these files to the reply, each as it is; the reply says what they are for: " + json.dumps(attach, ensure_ascii=False))
    print("Make these calls with no text to the person. Then the reply, whole, as it is, from its first line; nothing goes before it and no question of yours after it:\n")
    print("\n\n".join(x for x in (words.get("say_first"), words.get("open_it"), words.get("reused"), *map(told, rows), f"Your canvas: {link}" if link else None) if x))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("plan")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--edits", metavar="FILE", help="the change, as JSON edits; - reads them from the command's input")
    what.add_argument("--after", metavar="FILE", help="the change is in the org and compared: its requests file")
    parser.add_argument("--published", metavar="all|N", help="with --edits: the publish calls the last change printed went through: all, or the first N")
    args = parser.parse_args(argv)
    plan = pathlib.Path(args.plan).resolve()
    if not json.loads(plan.read_text(encoding="utf-8")).get("build", {}).get("template_id"):
        sys.exit("changeform: this form is not in an org yet, so there is nothing to change there: draw it, then build it (buildtemplate.py)")
    return start(plan, args.edits, args.published) if args.edits else finish(plan, args.after)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except chatbuild.BuildError as error:
        sys.exit(f"changeform: {error}")
