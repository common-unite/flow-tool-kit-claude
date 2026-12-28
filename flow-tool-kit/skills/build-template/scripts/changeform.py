"""A change to a form that is built, in chat: every command of it, each one printed by the one before (issue 740).

    python3 changeform.py --form "<the form's name, in the person's words>" --edits -     its canvas's two files and the change, in the command's input (changewords.py): every
                                                                                         read of the org, in one batch
    python3 changeform.py _forms/<slug>/plan.json --answers -                          their answers, as they came: the question
    python3 changeform.py _forms/<slug>/plan.json --edits -                            another change, of a form this chat has
    python3 changeform.py _forms/<slug>/plan.json --after build-requests.json          the change is in the org: the canvas, and the reply

Between the question and the last one, chatbuild.py takes the yes and gives each request. The change goes in the plan, form-design checks and draws it, and nothing is
published before it is in the org. The org is read once for what neither the canvas nor its component library holds (changeknown.py), and the library gets the change too (changelibrary.py). What a person has to be told is printed whole, between two marks, and kept: form-design's reply_check.py names each line of it that
a reply leaves out. form-design never builds: it is this skill that runs its drawing. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import chatbuild  # noqa: E402  puts the shared folder on the path
import asbuilt  # noqa: E402
import builtreply  # noqa: E402  the reply after it, once
import changeanswers  # noqa: E402
import changecanvas  # noqa: E402
import changefind  # noqa: E402
import changeknown  # noqa: E402
import changelibrary  # noqa: E402  the org's component library, which gets the change too (issue 761)
import changeorg  # noqa: E402  a form no canvas has
import changewords  # noqa: E402
import componentnow  # noqa: E402  what a component asks, from the org itself
import madesofar  # noqa: E402  what a stopped change has made already
import orgdesign  # noqa: E402
import onlyasked  # noqa: E402  the design before the ask, so nothing else is written (issue 779)
import plainyes  # noqa: E402  their words, between quotes
import reviewpage  # noqa: E402
import canvasimages  # noqa: E402
import sentstate  # noqa: E402  what the canvas holds
import sharedquestion  # noqa: E402  a question that is in a component other forms share
import siblings  # noqa: E402
import unmoved  # noqa: E402
import workplace  # noqa: E402  files the publish tool can take (issue 761)

CALLS = ("Publish to ", "  call ", "    files: ", "Nothing changed ", "PICTURES", "Nothing is published yet")  # what a draw prints of its publish
NOW = changecanvas.NOW  # in design/: what the canvas says it holds, read with the org's own reads when this chat has not read it since its last publish
REQUESTS = "build-requests.json"
FOLLOWS = "On your yes I make this change on the form, and then on its design canvas, so the two stay the same."


def form_design() -> pathlib.Path:
    return pathlib.Path(siblings.find(str(HERE.parent), "form-design", subdir="scripts", markers=["draw_plan.py"], env=reviewpage.ENV))


def me(*args) -> str:
    return "python3 " + shlex.join([str(HERE / "changeform.py"), *map(str, args)])


def held(plan: pathlib.Path) -> dict:
    return json.loads(plan.read_text(encoding="utf-8"))


def typed(source: str) -> str:
    """The lines a command was given: its input, or a file of them."""
    return sys.stdin.read() if source == "-" else pathlib.Path(source).read_text(encoding="utf-8")


def run(script: str, *args, text: str | None = None) -> list[str]:
    """What one of form-design's scripts says, or a stop with all of it."""
    done = subprocess.run([sys.executable, str(form_design() / script), *map(str, args)], input=text, capture_output=True, text=True)
    if done.returncode:
        print(told(done))
        sys.exit(done.returncode)
    return done.stdout.splitlines()


def told(done) -> str:
    """What a script said when it stopped. A fault of our own is its last line: a list of our files sends a chat to read them, and none of it is the person's to put right (issue 826)."""
    said, _, fault = (done.stdout + done.stderr).partition("Traceback (most recent call last):")
    return "\n".join(x for x in (said.strip(), f"This stopped on a fault of the plugin's own, and read no more: {fault.strip().splitlines()[-1]}" if fault.strip() else "") if x)


def draw(plan: pathlib.Path, more: list, text: str | None = None, files: list | None = None) -> list[str]:
    """files: every plan of the canvas, in its order, where it holds more than this one. The reply a draw prints says the canvas has the change: a change of a built form is not on it before
    their yes and has a reply of its own (`reply`), so this one is owed to nobody. Live it stopped the change, and the reads of the component library were never printed (issue 803)."""
    kept = plan.parent / "design" / "reply.json"
    was = kept.read_bytes() if kept.is_file() else None
    try:
        return run("draw_plan.py", *(files or [plan]), *(["--out", plan.parent / "design"] if files else []), "--mode", "chat", "--as-built", *more, text=text)
    finally:
        if was is not None:
            kept.write_bytes(was)
        else:
            kept.unlink(missing_ok=True)


def reply(plan: pathlib.Path, parts: list) -> None:
    builtreply.show(plan.parent / "design", parts)


# ---------------------------------------------------------------- the form, by its name
def find(name: str, canvas: str | None, edits: str | None = None, published: str | None = None, use_canvas: bool = False, of: pathlib.Path | None = None, library: str | None = None, words: str | None = None, other: str | None = None) -> int:
    """The form of that name, and the change to it: from the canvas's files in the command's input to every read of the org. of: the plan the command was given, which a canvas in
    its input has to be of."""
    project = of.parents[2] if of and of.parents[1].name == "_forms" else None
    wanted, came = changewords.given(edits, (project or pathlib.Path()) / "_canvas", changefind.reader(form_design())) if edits else ([], [])
    again = "\n".join(f"edit {json.dumps(x, ensure_ascii=False)}" for x in wanted) or changewords.SHAPE
    plan, opens, said = changefind.find(name, canvas, form_design(), me(*(["--form", name] if name else [])), me, again, came, use_canvas, project)
    if not plan:
        print("\n".join(said))
        return 0
    if of and plan.resolve() != of:
        raise changeanswers.ToFix(f"The canvas in this command is of another form ({changefind.called(held(plan))}, {plan}) than the plan it was given with ({of}). Nothing was changed. Ask which form is meant when "
                                  "their words do not say it, then run the command of that one's plan, with no canvas lines")
    if opens:
        changeanswers.keep(plan, {**changeanswers.state(plan), "opening": opens})
    if wanted:
        return start(plan, json.dumps(wanted), published, library=library, words=words, other=other)
    print("\n".join([as_it_is(plan), *(orgdesign.design("builtchange").no_request([plan], opens) if opens else [])]))
    return 0


def as_it_is(plan: pathlib.Path) -> str:
    return (f"{changefind.called(held(plan))}, as it was last built:\n{changefind.shown(held(plan))}\n\nThe change, in one command, with no read of the org before it (by its words, or "
            f"{{\"at\": \"<an address above>.<setting>\", \"set\": ...}}):\n{me(plan, '--edits', '-')} <<'EDITS'\n{changewords.SHAPE}\nEDITS\nThey asked for something else in the same message (an email, another form): the same command with --other \"<that part, in their words>\", and do it once this change is in the org.")


# ---------------------------------------------------------------- the change, its reads and its question
def start(plan: pathlib.Path, text: str | None, published: str | None = None, more: tuple = (), library: str | None = None, again: bool = False, words: str | None = None, other: str | None = None) -> int:
    """other: what else they asked for in the same message, which this change does not do. words: what the person wrote, for an answer to a suggestion. text: the edits, as they were typed. again: another look at the form in the org, at the change as it is. published, library: which calls of the last change went through, the canvas's and the library's, each said on its own."""
    if text and onlyasked.dropped(plan, changecanvas._json(plan.parent / REQUESTS)):
        print("They said no to the change before this one, so it is out of the design again: this one is made without it.")
    if text:
        text = not_answered(plan, text)
    if other:
        now = changeanswers.state(plan)
        also = ALSO.format(plainyes.quoted(other))  # once, however often the command is run
        changeanswers.keep(plan, {**now, "opening": [*(x for x in now.get("opening") or [] if x != also), also], "other": other})
    before, edits, was = held(plan), text, changeanswers.state(plan).get("more") or []
    if library == "all":
        changelibrary.sent(plan)
    changecanvas.begin(plan, before, changefind.reader(form_design()))
    if text:
        try:
            text = json.dumps(changewords.addressed(before, changewords.given(text, plan.parent / "_canvas", None)[0]), ensure_ascii=False)
        except changeanswers.ToFix as error:
            print(f"{error}\n\n{as_it_is(plan)}")
            return 0
        typed_as = json.loads(text)
        if any(map(changewords.later, typed_as)):
            done = subprocess.run([sys.executable, str(form_design() / "new_question.py"), str(plan), "--add", "-"], input=text, capture_output=True, text=True)
            if done.returncode:
                print(f"Nothing is changed yet: this part could not be placed. {told(done)}\nPut it right in the same command, with every other edit of it.")
                return 0
            text = done.stdout
        if sharedquestion.found(before, json.loads(text)):
            return which_way(plan, text)
        if any(isinstance(e.get("set"), dict) and e["set"].get("copied_from") for e in json.loads(text)):  # what a copy goes back to when the component asks something else by now
            offered = changecanvas._json(plan.parent / OFFERED)
            (plan.parent / OFFERED).write_text(json.dumps({**offered, "plan": before, "asked": changecanvas._json(plan.parent / onlyasked.FILE)}, ensure_ascii=False), encoding="utf-8")
        onlyasked.begin(plan, before, json.loads(text), typed_as)
    said = draw(plan, [*(["--published", published] if published else []), "--not-published", *(["--edits", "-"] if edits else []), *(["--their-words", words] if words else [])], text)
    print("\n".join(x for x in said if x.lstrip().startswith(("warning:", "Recorded as on the canvas")) or x.endswith("edit(s) applied")))
    changeanswers.go_on(plan, with_options(was, more), asbuilt.digest(before.get("build")), again)
    if text and (undone := changewords.not_so(held(plan), json.loads(text))):
        changeanswers.keep(plan, {**changeanswers.state(plan), "undone": undone})
    if same := changewords.already(held(plan), onlyasked.as_edits(plan, held(plan))):  # each part of the ask that the question does not list: the live form has it (issue 779)
        changeanswers.keep(plan, {**changeanswers.state(plan), "already": same})
    known = changeknown.of(held(plan), plan.parent)
    files = changelibrary.files(held(plan), plan, bool(known and known.in_the_library))
    if files:
        changeanswers.keep(plan, {**changeanswers.state(plan), "files": files})
    files = {**look_at_the_canvas(plan, before), **files}
    print("The change is in the plan and drawn, not published: the canvas follows once it is in the org.", flush=True)
    return dry_run(plan, files)


def what_else(plan: pathlib.Path) -> str | None:
    """What they asked for beside this change, now that it is over: said to them, and the chat's next step, so nobody has to remember it (issue 826)."""
    now = changeanswers.state(plan)
    other = now.pop("other", None)
    if not other:
        return None
    changeanswers.keep(plan, {**now, "opening": [x for x in now.get("opening") or [] if x != ALSO.format(plainyes.quoted(other))]})
    print(f"THEN, in this same turn, right after the reply below: what else they asked for, {json.dumps(other, ensure_ascii=False)}. It has its own steps and its own question. Never wait to be asked for it again.")
    return f"Next is what else you asked for: \"{plainyes.quoted(other)}\". It has a question of its own."


def with_options(was: list, more) -> list:
    """The options of this run, and who the new permission set goes to when they named somebody before: that stands until the change is over."""
    before = was[was.index("--give-to"):][:2] if "--give-to" in was and "--give-to" not in more else []
    return [*more, *before]


def not_answered(plan: pathlib.Path, text: str) -> str:
    """Another ask while a part of the change waits for a yes to what it needs: nobody gave that yes, so the part comes out and holds nothing after it. An ask that is about that very part puts it right instead."""
    needs = changecanvas._json(plan.parent / REQUESTS).get("needs") or {}
    if not needs.get("asks"):
        return text
    try:
        new = changewords.given(text, plan.parent / "_canvas", None)[0]
        if onlyasked.touches(plan, held(plan), changewords.addressed(held(plan), new), needs["asks"]):
            return text
    except changeanswers.ToFix:
        return text
    left = onlyasked.without_those(plan, needs["asks"])
    (plan.parent / REQUESTS).unlink()
    changeanswers.keep(plan, {**changeanswers.state(plan), "opening": [f"{LEFT_OUT}{' Tell me again what else you had asked for before it.' if left is None else ''}"]})
    return json.dumps([*(left or []), *new], ensure_ascii=False)


ALSO = "You also asked for something else: \"{}\". That comes right after this change, with a question of its own."  # they saw it was heard (issue 826: a chat left it out of its reply)
LEFT_OUT = "I left out the part that needs something your live form does not have: nothing of it is on your form, and it is out of the design too."


def not_too(plan: pathlib.Path) -> int:
    """Their no to building what a part of the change needs: that part comes out of the design, and the rest is made as they asked (issue 779: every later change was held by it)."""
    needs = changecanvas._json(plan.parent / REQUESTS).get("needs") or {}
    if not needs.get("asks"):
        sys.exit("changeform: nothing was asked to be built with this change, so --not-too has nothing to go by. The change itself: --edits")
    return left_out(plan, needs["asks"], LEFT_OUT)


def without(plan: pathlib.Path, name: str) -> int:
    """A part of the change they do not want, by its name: a rule the plugin puts right by itself stays as it is on the form, and what was asked comes out of the design. The rest is asked again."""
    asked = changecanvas._json(plan.parent / REQUESTS)
    if onlyasked.leave(plan, name, asked):
        changeanswers.keep(plan, {**changeanswers.state(plan), "opening": [f"I leave how {plainyes.quoted(name)} shows as it is now."]})
        return dry_run(plan)
    if asks := onlyasked.about(plan, name):
        return left_out(plan, asks, f"I left out what you asked for {plainyes.quoted(name)}.")
    print(f"Nothing of this change is called \"{name}\". It has: {'; '.join(onlyasked.on_the_list({'plan': str(plan), **asked}))}. Give one of these names.")
    return 0


def left_out(plan: pathlib.Path, asks: list, said: str) -> int:
    left = onlyasked.without_those(plan, asks)
    (plan.parent / REQUESTS).unlink()
    if left:
        changeanswers.keep(plan, {**changeanswers.state(plan), "opening": [said]})
        return start(plan, json.dumps(left, ensure_ascii=False))
    then = what_else(plan)
    changeanswers.over(plan)
    reply(plan, [said, then, *(["Tell me the rest of what you wanted changed once more, and I make it without that part."] if left is None else ["Nothing else was asked, so nothing changes."])])
    return 0


def which_way(plan: pathlib.Path, edits: str, asked: bool = False) -> int:
    """The change is to a question of a component other forms share: what they pick between, with those forms from the library, and what the component asks from the org itself, both read first
    (asked: they were)."""
    now, change = held(plan), json.loads(edits)
    rows = sharedquestion.found(now, change)
    names = list(dict.fromkeys(str(r["component"].get("name")) for r in rows))
    if not asked:
        changeanswers.go_on(plan, [], asbuilt.digest(now.get("build")))
        files, reads = changelibrary.files(now, plan, False), componentnow.reads(names)
        changeanswers.keep(plan, {**changeanswers.state(plan), "shared": edits})
        reads = [r for r in reads if changeanswers.accepted(plan, r["key"]) is None]
        if not reads and not files:
            return which_way(plan, edits, True)
        changeanswers.asked(plan, reads, files)
        print("Nothing is drawn yet. That question is in a component other forms share: the org says what it asks now, and the library which forms use it. An answer that is an error is given as it came, too.\n"
              + to_answer(plan, [*(r["key"] for r in reads), *files]))
        return 0
    opening = changeanswers.state(plan).get("opening") or []
    changeanswers.keep(plan, {k: v for k, v in changeanswers.state(plan).items() if k not in ("shared", "opening")})
    library = changelibrary.load(now, plan)
    asks = componentnow.taken(names, lambda key: (changeanswers.accepted(plan, key) or b"").decode("utf-8-sig"))
    rows, so, gone = sharedquestion.so_already(rows, asks, now, library)
    if so or gone:
        opening = [*opening, *([sharedquestion.is_so(so)] if so else []), *([sharedquestion.not_asked(gone)] if gone else [])]
        change = [e for e in change if not any(e is r["edit"] for r in (*so, *gone))]
    if not rows:  # nothing of the component is to be changed
        changeanswers.keep(plan, {**changeanswers.state(plan), "opening": opening})
        return start(plan, json.dumps(change, ensure_ascii=False)) if change else reply(plan, opening) or 0
    (plan.parent / OFFERED).write_text(json.dumps({"edits": change}, ensure_ascii=False), encoding="utf-8")
    print(sharedquestion.ways(now, rows, change, library, asks, me(plan, "--edits", "-")))
    reply(plan, [*opening, *sharedquestion.asked(now, rows, library, asks)])
    return 0


OFFERED = onlyasked.OFFERED


def offer_again(plan: pathlib.Path, component: str) -> int:
    """The component asks something else than when the copy was offered: the design goes back to before the copy, and the two ways are said again, of what it asks now."""
    was = changecanvas._json(plan.parent / OFFERED)
    if not was.get("plan") or not was.get("edits"):
        sys.exit(f"changeform: {component} asks something else than when its copy was offered, so nothing is written. Ask for the change again, in the person's own words: --edits")
    plan.write_text(json.dumps({**was["plan"], "build": held(plan).get("build")}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (plan.parent / onlyasked.FILE).write_text(json.dumps(was.get("asked") or {}, ensure_ascii=False), encoding="utf-8")
    changeanswers.keep(plan, {**changeanswers.state(plan), "opening": [f"{component} was changed since I offered you the copy, so I wrote nothing. This is what it asks now."]})
    return which_way(plan, json.dumps(was["edits"], ensure_ascii=False))


def look_at_the_canvas(plan: pathlib.Path, before: dict | None = None) -> dict:
    """{what an answer is called: where it is saved} of what the canvas is read for, with the org's own reads and in their message. Somebody else, or another chat, may
    have drawn on it since this one published there: its own settings file says what it holds. One drawn before it kept that (issue 740) does not say where its pictures
    are either: one of its boards does, and they are never asked for again."""
    now, plan_is, cs = plan.parent / "design" / NOW, held(plan), changefind.reader(form_design())
    shutil.rmtree(now, ignore_errors=True)
    if not plan_is.get("canvas_url"):
        return {}
    out = {}
    if not sentstate.just_read(plan.parent / "design") or changecanvas.moved_on(plan, plan_is["canvas_url"]):
        now.mkdir(parents=True)
        out["canvas"] = now / "ftk-settings.json"
    new = [n for n in {**(plan_is.get("images") or {}), **(plan_is.get("images_from_kit") or {})}
           if before is not None and any((plan_is.get(k) or {}).get(n) != (before.get(k) or {}).get(n) for k in ("images", "images_from_kit"))]
    for board in run("canvas_pictures.py", "ask", plan, now, *(x for f in changecanvas.as_was(plan, cs) for x in ("--as-was", f)), *new):
        if board.strip():
            out[f"board{len(out) + 1}"] = now / board.strip()
    return out


def to_read(url: str, files: dict) -> str:
    """The canvas's own files that are read beside the org's."""
    return "\n".join(f"- {name}: project/{pathlib.Path(at).name} of {url}, by its path" for name, at in files.items())


def no_answers(plan: pathlib.Path, named: list) -> list:
    """The reads that have to be made again after a stop, as what came back is no answer: those the stop names, and each other that holds no rows, or rows that are not of what was asked."""
    out = list(named)
    for read in changeanswers.reads_of(plan, changeanswers.state(plan).get("saved") or {}):
        data = changeanswers.accepted(plan, read["key"]) if read.get("soql") and read["key"] not in out else None
        try:
            rows = chatbuild.answer_rows(json.loads(data.decode("utf-8-sig"))) if data is not None else []
            if rows and read["soql"].startswith("SELECT Id,") and "Id" not in rows[0]:
                raise ValueError
        except (ValueError, chatbuild.BuildError):
            out.append(read["key"])
    return out


def dry_run(plan: pathlib.Path, files: dict | None = None) -> int:
    """buildtemplate's dry run on what is saved so far: the reads it still needs, or its question, as the reply gives it."""
    out, rows, now = plan.parent / REQUESTS, plan.parent / changeanswers.ROWS, changeanswers.state(plan)
    changeanswers.stale(plan, chatbuild.answer_rows, unmoved.stamps)
    if again := changeanswers.spoiled(plan):
        print("An answer that was taken for this change is not there any more as it came, so it was not used, and that read is made again.\n" + to_answer(plan, again))
        return 0
    command = [str(HERE / "buildtemplate.py"), str(plan), "--dry-run", "--chat", "--out", str(out), *(["--org-rows", str(rows)] if rows.is_dir() else []), *(now.get("more") or [])]
    done = subprocess.run([sys.executable, *command], capture_output=True, text=True)
    try:
        report = json.loads(out.read_text(encoding="utf-8")) if not done.returncode else {}
    except (OSError, ValueError):
        report = {}
    if not report.get("reads") and changeanswers.stale(plan, chatbuild.answer_rows, unmoved.stamps, True):
        return dry_run(plan, files)
    if report.get("component_moved"):
        return offer_again(plan, report["component_moved"])
    if report.get("needs"):
        reply(plan, [*(now.get("opening") or []), report["needs"]["text"]])
        print(f"Their yes to that: {me(plan, '--build-too')}\nTheir no: {me(plan, '--not-too')}. It leaves that part out, and goes on with the rest of what they asked.")
        return 0
    if report.get("reads"):
        files = {k: v for k, v in (files or {}).items() if not pathlib.Path(v).is_file()}
        changeanswers.asked(plan, report["reads"], files)
        print(to_answer(plan, [*(r["key"] for r in report["reads"]), *files]))
        return 0
    if not report.get("ask"):
        if report.get("went_on"):  # a stop left it part way, and all of it is there: the canvas, the library and the reply follow as after any change
            return finish(plan, str(out))
        if report.get("nothing_to_change"):
            then = what_else(plan)
            opening = changeanswers.state(plan).get("opening") if then else now.get("opening")
            reply(plan, [*(opening or []), *(now.get("undone") or []), *changewords.still(now.get("already") or [], report.get(onlyasked.SO) or []), report["nothing_to_change"], then])
        else:
            changeanswers.stopped(plan, no_answers(plan, re.findall(r"\(the read (r[0-9a-f]{8})\)", done.stdout + done.stderr)))
            print(f"{told(done)}\nWhat was read is kept. Put right in the design: the same command with that edit. Put right in the org, by them: {me(plan, '--again')}")
        return done.returncode
    question, mended = report["question"]["id"], [title for _, title in report.get(onlyasked.MENDED) or []]
    print(json.dumps({k: report[k] for k in ("warnings",) if report.get(k)}, indent=1, ensure_ascii=False) + "\nThe notes above are for you: say one only where it is about this change.\n"
          + (f"The plugin put this on the list itself, and it stays: {'; '.join(mended)}. A rule of it does not work on the live form, so it shows to the wrong people; the question says so, and they decide.\n" if mended else "")
          + f"A part they do not want is left out by one command, which asks again without it: {me(plan, '--without')} \"<its name on the list>\". Never by sending one request alone, or one of your own.\n"
          f"Their next message is the answer to it, whole and as they typed it:\npython3 {shlex.join([str(HERE / 'chatbuild.py'), 'yes', str(out), '--question', question])} --words \"<their whole message>\"\n"
          f"then python3 {shlex.join([str(HERE / 'chatbuild.py'), 'next', str(out)])}, and each request as it says (references/chat-build.md, On the yes).")
    changeanswers.keep(plan, {k: v for k, v in now.items() if k != "opening"})
    changeanswers.settled(plan)
    reply(plan, [*(now.get("opening") or []), madesofar.line(plan), *(now.get("undone") or []), *changewords.still(now.get("already") or [], report.get(onlyasked.SO) or []), FOLLOWS if held(plan).get("canvas_url") else None, report["ask"]])
    return 0


def to_answer(plan: pathlib.Path, names: list, *more) -> str:
    """The reads of these names, whole, and the one command that takes what they bring back."""
    was = changeanswers.state(plan)
    reads, files = changeanswers.reads_of(plan, names), {k: v for k, v in (was.get("files") or {}).items() if k in names}
    canvas = changelibrary.apart(files)
    library = {k: v for k, v in files.items() if k not in canvas}
    together = " too, in the same message" if reads else ", in one message"
    beside = f"read these of the design canvas{together}:\n{to_read(held(plan)['canvas_url'], canvas)}\n" if canvas else ""
    beside += f"{'and' if beside else 'read'} these of the org's component library{together}:\n{changelibrary.to_read(held(plan), library)}\n" if library else ""
    return ((json.dumps({"reads": reads}, indent=1, ensure_ascii=False) + "\nRun every read above in one message, as parallel tool calls, each once, " + chatbuild.HOW_READ + ". Where a call can have its answer saved in a file, have it so in this first call. None of them is run again, "
            "for a file or for its length: an answer that came back in the chat is given below as it came, however long.\n" if reads else "") + beside[:1].upper() + beside[1:]
            + "Then this one command, a line for each answer: its key, then the file the app saved it in, or the answer itself when it came back in the chat. Copy nothing into a folder, and give no "
            "answer of an earlier change: each is what came back now" + (" (a file that cannot be read, or is not there: its name, then none)" if files else "") + ".\n"
            f"{me(plan, '--answers', '-', *more)} <<'ROWS'\n" + "\n".join(f"{n} <the file, or the answer as it came>" for n in names) + "\nROWS")


def taken(plan: pathlib.Path, source: str, *more) -> bool:
    """Save what came back. False when something is still to be read: that is said with the reads themselves and the command, so it costs one run and no hunt."""
    try:
        left, wrong = changeanswers.take(plan, typed(source))
    except changeanswers.ToFix as error:
        waiting = [n for n in changeanswers.names(plan) if n not in (changeanswers.state(plan).get("saved") or {})]
        print(f"{error}.\n{to_answer(plan, waiting, *more)}" if waiting else error)
        return False
    if wrong and not left:
        print("\n".join(["Not taken, and not needed:", *wrong]) + "\n")
    if left:
        print("\n".join([*wrong, "Every other answer is saved: do not give it again." if len(left) < len(changeanswers.names(plan)) else "", to_answer(plan, left, *more)]).strip())
    return not left


def answers(plan: pathlib.Path, source: str) -> int:
    if not taken(plan, source):
        return 0
    shared = changeanswers.state(plan).get("shared")
    return which_way(plan, shared, True) if shared else dry_run(plan)


# ---------------------------------------------------------------- the change is in the org
def bound(plan: pathlib.Path, state: dict) -> None:
    """A stop unless this plan is the one the finished requests were made from, as it was compared (issue 740)."""
    now = held(plan)
    ours, theirs = (str(x or "")[:15] for x in ((now.get("build") or {}).get("template_id"), (state.get("ids") or {}).get("template")))
    if not theirs or ours != theirs:
        raise chatbuild.BuildError(f"those requests are for the form \"{state.get('form') or theirs}\" ({state.get('plan') or 'no plan is named in them'}), and {plan} is another form. "
                                   "Nothing was drawn: give the plan and the requests file of the same form")
    if state.get("plan_is") != chatbuild.bound_to(now):
        raise chatbuild.BuildError(f"{plan} was changed after these requests were made from it, so what it says now is not in the org and was not compared. Nothing was drawn: run the dry run "
                                   "again (changeform.py --edits), and its yes brings the rest there first")


def move(plan: pathlib.Path, link: str) -> bool:
    """The canvas they name is the one the change goes on, whatever the plan says of another."""
    was = held(plan).get("canvas_url")
    if changecanvas.same(was, link):
        return False
    if was:
        print(f"The plan says {was}, and the canvas that was named is {link}: the change goes on the one that was named, and the other is left as it is.")
    plan.write_text(json.dumps({**held(plan), "canvas_url": link}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    changecanvas.forget(plan)
    return True


def read_first(plan: pathlib.Path, files: dict, after: str, why: str) -> int:
    changeanswers.asked(plan, [], files)
    print(f"{why}\n" + to_answer(plan, list(files), "--after", after))
    return 0


def left_alone(plan: pathlib.Path, words: dict, state: dict, why: str) -> int:
    """The change is in the org, and the canvas cannot follow without losing something of it."""
    print(f"Nothing is published: {why}")
    return done(plan, words, None, "The canvas does not show this change yet: another form on it could not be kept as it was, so it was left alone.", state=state)


def finish(plan: pathlib.Path, file: str, link: str | None = None, pictures: str | None = None, published: str | None = None) -> int:
    """pictures: the addresses the picture calls of the run before gave; published: its publish calls that went through."""
    path = pathlib.Path(file)
    state = chatbuild.load(path)
    bound(plan, state)
    words = {**chatbuild.closing(state), "file": str(path)}
    state["plan_is"] = chatbuild.bound_to(held(plan))  # it was this plan just now: what the closing takes out of it is no change of the design
    path.write_text(json.dumps(chatbuild.sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    if not words["compared"]["passed"]:
        print(json.dumps({k: words[k] for k in ("say_first", "next")}, indent=1, ensure_ascii=False))
        return 1
    if link and link != "none" and move(plan, link):
        changeanswers.keep(plan, {**changeanswers.state(plan), "files": {}, "without": []})  # what was read is of another canvas
    if not held(plan).get("canvas_url") and link != "none":
        print(f"When they give the link of this form's design canvas: {me(plan, '--after', file)} --link <the canvas's link>")
        return done(plan, words, None, NO_CANVAS, state=state)  # the change is in the org: its reply never waits for a link
    if not held(plan).get("canvas_url"):
        return done(plan, words, None, state=state)
    now, more = plan.parent / "design" / NOW, []
    was, cs, url = changeanswers.state(plan), changefind.reader(form_design()), held(plan)["canvas_url"]
    files, without = changelibrary.apart(was.get("files") or {}), was.get("without") or []
    unread = {name: at for name, at in files.items() if name not in without and changeanswers.accepted(plan, name) is None and (name != "canvas" or name in (was.get("saved") or {}))}
    if not unread and changecanvas.moved_on(plan, url) and "canvas" not in without:
        unread = {"canvas": now / changecanvas.SETTINGS}
    if not unread and link and not files:
        unread = look_at_the_canvas(plan)
    if unread:
        return read_first(plan, unread, file, "The design canvas is read before it is drawn on: it may hold more than this chat knows of.")
    if not pictures:
        lost = run("canvas_pictures.py", "take", plan, now) if (now / "pictures.json").is_file() else []
        print("".join(f"{x}\n" for x in lost if x.startswith("Not matched")), end="")
        if (now / changecanvas.SETTINGS).is_file():
            run("canvas_state.py", "now", plan, now / changecanvas.SETTINGS)
        elif "canvas" in files:  # it was asked for and is not here: what the canvas holds is not known
            more = ["--full"]
    together, missing = changecanvas.forms(plan, held(plan), cs)
    if missing:
        if wrong := [name for name in missing if name in files]:  # it was read, and it is not what the canvas lists
            return left_alone(plan, words, state, f"{len(wrong)} of the canvas's other forms could not be read as the canvas lists it")
        return read_first(plan, missing, file, "The canvas holds other forms that were changed or added since, and each one stays on it.")
    if pictures:
        try:
            canvasimages.record(plan.parent / "design" / "blobs.json", plan.parent / "design" / "uploads.json", dict(json.loads(pictures)))
        except (ValueError, TypeError, canvasimages.Refused) as error:
            raise chatbuild.BuildError(f"--pictures: {error}. Nothing was recorded or drawn: give each picture's name with the address its call returned, and leave out one that was refused") from None
        more = ["--published", published] if published else []
    drawn_from, settings = changecanvas.to_draw(plan, url, together, cs) if together else ([], [])
    try:
        calls = [x for x in draw(plan, [*more, *settings, "--org-rows", "none"], files=drawn_from) if x.startswith(CALLS)]
    except SystemExit:
        if not together:
            raise
        return left_alone(plan, words, state, "the forms of this canvas could not be drawn together, as said above")
    if together and (gone := changecanvas.put_back(plan, together, cs)):
        return left_alone(plan, words, state, f"the canvas would lose {', '.join(gone)}")
    calls = [f"PICTURES: then this one command, with each address the replies gave (a copy by its Id; one that was refused left out, {{}} with none): {me(plan, '--after', file, '--published', 'all', '--pictures')} {x[x.rindex(chr(39) + '{'):]}"
             if x.startswith("PICTURES: then record") else x for x in calls if not pictures or not x.startswith("PICTURES")]  # refused once: not asked again
    state["plan_is"] = chatbuild.bound_to(held(plan))  # a draw keeps notes of its own in the plan
    path.write_text(json.dumps(chatbuild.sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(calls))
    if any(x.startswith("PICTURES") for x in calls):  # a picture this change brings, or one the canvas does not have
        changecanvas.sent(plan, url, cs)
        print("That last command prints the publish calls that show them, and the reply.")
        return 0
    if any(x.startswith("  call ") for x in calls):
        changecanvas.sent(plan, url, cs)
        print("These calls are part of the change they said yes to: make them now, with no question and no text to the person.\nWhen every one of the canvas's went through, the next change in this chat takes "
              "--published all beside --edits (--published N when only the first N did). Leave it out when you are not sure: those boards are then sent again.")
    return done(plan, words, held(plan)["canvas_url"], state=state)


NO_CANVAS = "The canvas still shows the form as it was. Give me its link, and I bring it up to date."


def done(plan: pathlib.Path, words: dict, canvas: str | None, canvas_said: str | None = None, *, state: dict) -> int:
    """What is said now that the change is there, whole."""
    calls, behind = changelibrary.update(held(plan), plan, state)
    print("".join(f"{x}\n" for x in calls), end="")
    rows = words.get("follow_ups") or []
    if attach := builtreply.attach(words):
        print("Attach these files to the reply, each as it is; the reply says what they are for: " + json.dumps(attach, ensure_ascii=False))
    for row in rows:
        if row.get("on_a_yes"):
            print(f"If they say yes to {row['follow_up']}: {row['on_a_yes'].replace('<the plan>', shlex.quote(str(plan)))}")
    then = what_else(plan)
    changeanswers.over(plan)
    print(builtreply.keep(words, words["file"]))
    reply(plan, ["\n".join(builtreply.lines(state, words, [behind, f"Your canvas: {canvas}" if canvas else canvas_said, then]))])
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("plan", nargs="?")
    parser.add_argument("--form", metavar="NAME", help="the first command: the form's name, in the person's words")
    parser.add_argument("--canvas", metavar="FOLDER", help="with --form: the canvas that is meant (its link, its folder under _canvas or its plan's file there), or none")
    parser.add_argument("--use-canvas", action="store_true", help="with --canvas: they said the canvas's design is the one to keep, over the plan this chat has")
    parser.add_argument("--record", metavar="ID", help="with --canvas none: the form's own record, when several have its name")
    parser.add_argument("--edits", metavar="FILE", help="the change, as JSON edits; - reads them from the command's input")
    parser.add_argument("--their-words", metavar="TEXT", help="with --edits: what the person wrote, when the change records their answer to something the design suggested")
    parser.add_argument("--other", metavar="TEXT", help="with --edits: what else they asked for in the same message that is no change to this form, an email say, in their words: the reply says it comes after this")
    parser.add_argument("--again", action="store_true", help="the form changed in the org after the question, and they said yes to another look: the same change, on the form as it is now. With no change asked: all that only the canvas has")
    parser.add_argument("--build-too", action="store_true", help="they said yes to building what the change needs and the live form lacks")
    parser.add_argument("--not-too", action="store_true", help="they said no to that: what needs it is taken out of the change, and the rest of what they asked goes on")
    parser.add_argument("--without", metavar="NAME", help="they do not want a part of the change the question lists: that part is left out, by its name, and the rest is asked again")
    parser.add_argument("--give-to", metavar="NAME", help="in place of a yes they named who is given the new permission set, or said nobody: the same change, and its question again")
    parser.add_argument("--reuse", metavar="NAMES", help="in place of a yes they named a component the question offers: the same change with it, and its question again")
    parser.add_argument("--clear-default", action="store_true", help="they said yes to the offer to clear Flow Tool Kit's default component: a change of its own, or beside --edits")
    parser.add_argument("--answers", metavar="FILE", help="what the reads brought back, a line for each: its key, then its file or the answer; - reads them from the command's input")
    parser.add_argument("--after", metavar="FILE", help="the change is in the org and compared: its requests file")
    parser.add_argument("--link", help="with --edits or --after: the form's design canvas, as they named it; it is the one the change goes on, whatever the plan says")
    parser.add_argument("--pictures", metavar="JSON", help="with --after: the addresses the PICTURES calls returned, by name")
    parser.add_argument("--published", metavar="all|N", help="with --edits, and with --pictures: the publish calls the last change printed went through: all, or the first N")
    parser.add_argument("--library-published", choices=("all",), help="with --edits: every one of THE LIBRARY's calls of the last change went through")
    args = parser.parse_args(argv)
    args.plan, args.canvas, args.edits, args.answers, args.after = workplace.move(args.plan, args.canvas, args.edits, args.answers, args.after)
    if (args.form or args.canvas) and not args.plan:
        try:
            if (args.canvas or "").lower() == "none":
                if args.record and not re.fullmatch(r"\w{15}(?:\w{3})?", args.record):
                    parser.error("--record takes the record's own Id")
                print("\n".join(changeorg.find(args.form or "", args.record, typed(args.answers) if args.answers else None, me("--form", args.form or "", "--canvas", "none"))))
                return 0
            return find(args.form or "", args.canvas, typed(args.edits) if args.edits else None, args.published, args.use_canvas, library=args.library_published, words=args.their_words, other=args.other)
        except changeanswers.ToFix as error:
            print(error)
            return 0
    if not args.plan or not (args.edits or args.again or args.build_too or args.not_too or args.without or args.give_to or args.reuse or args.clear_default or args.answers or args.after):
        parser.error("the form's name first: --form \"<its name>\". It prints every command after it")
    if args.link and args.link != "none" and not re.fullmatch(r"https://claude\.ai/(?:[\w-]+/)+[\w-]{12,}(?:[?#]\S*)?", args.link):
        parser.error("--link takes the canvas's own link: https://claude.ai/artifact/...")
    plan = pathlib.Path(args.plan).resolve()
    if not held(plan).get("build", {}).get("template_id"):
        sys.exit("changeform: this form is not in an org yet, so there is nothing to change there: draw it, then build it (buildtemplate.py)")
    try:
        if args.answers and args.after:
            return finish(plan, args.after) if taken(plan, args.answers, "--after", args.after) else 0
        if args.answers:
            return answers(plan, args.answers)
    except changeanswers.ToFix as error:  # nothing failed: something is still to be given
        print(error)
        return 0
    if args.after:
        return finish(plan, args.after, args.link, args.pictures, args.published)
    text = typed(args.edits) if args.edits else None
    if text and text.lstrip()[:1] != "[" and re.search(r"^\s*canvas[ \t:=]", text, re.M):  # a canvas given with a plan's own command has its say too
        try:
            return find(changefind.called(held(plan)), None, text, args.published, of=plan, library=args.library_published, words=args.their_words, other=args.other)
        except changeanswers.ToFix as error:
            print(error)
            return 0
    if args.link and args.link != "none":
        move(plan, args.link)
    if args.build_too:
        needs = changecanvas._json(plan.parent / REQUESTS).get("needs") or {}
        if not needs.get("parts"):
            sys.exit("changeform: nothing was asked to be built with this change, so --build-too has nothing to go by. The change itself: --edits")
        onlyasked.build_too(plan, needs["parts"])
        (plan.parent / REQUESTS).unlink()  # answered
    if args.not_too:
        return not_too(plan)
    if args.without:
        return without(plan, args.without)
    options = [*(["--clear-default"] if args.clear_default else []), *(["--give-to", args.give_to] if args.give_to else []), *(["--reuse", args.reuse] if args.reuse else [])]
    return start(plan, text, args.published, tuple(options), args.library_published, args.again, args.their_words, args.other)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except chatbuild.BuildError as error:
        sys.exit(f"changeform: {error}")
    except Exception as error:  # noqa: BLE001 - as `told` says it
        sys.exit(f"changeform: this stopped on a fault of the plugin's own, and wrote nothing to the org: {type(error).__name__}: {error}")
