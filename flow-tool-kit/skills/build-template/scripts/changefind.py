"""The form a change is asked for by its name, found among the account's design canvases (issue 740, for changeform.py).

A chat that was asked in words to change a built form looked the form and its sections up in the org itself, before the one command that reads them all: the
page began with a canvas link, and the person had given a name. This says what to read of the account's canvases, takes what was saved, and shows the form's own
questions with the address of each, so nothing is searched by hand. Nothing here reads the org. Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import re
import shlex
import sys

import changeanswers
import changecanvas
import sentstate

SETTINGS = "ftk-settings.json"
LINK = "https://claude.ai/artifact/"
ID = re.compile(r"[\w-]{12,}")
# Said around a form's name, and in no way a part of it that tells two forms apart
AROUND = frozenset("a an the our my your this that form forms template canvas design built live existing in on of for called named".split())
LOOK = """The form's saved design comes first, never the org: it knows its org and its records, and this command's reads need both.
1. List this account's artifacts, once. Take each design canvas named {name}, or nearly.
2. In one message, read project/ftk-settings.json and project/plan.json of each by their paths. A canvas of several forms has no plan.json: read each plan-<slug>.json its ftk-settings.json lists.
3. This command again, with them in its input and nothing copied by hand (no such canvas in the account: --canvas none in place of --edits -):
{command} --edits - <<'EDITS'
canvas <its link>
settings <ftk-settings.json: the file the app saved it in, or the answer as it came>
plan <plan.json, the same way>
{edits}
EDITS"""


def words(text) -> list[str]:
    """A name as it is compared: small letters, no plural, and none of the words that stand around one."""
    all_ = [re.sub(r"(?<=\w{3})s$", "", w) for w in re.findall(r"[^\W_]+", str(text or "").casefold().replace("\u2019", "'"))]
    return [w for w in all_ if w not in AROUND] or all_


def called(plan: dict) -> str:
    return " ".join(str((plan.get("template") or {}).get("Name") or plan.get("title") or plan.get("slug") or "").split())


def record(plan: dict) -> str:
    return str((plan.get("build") or {}).get("template_id") or "")[:15]


def fitting(name: str, forms: list, of=lambda x: x) -> list:
    """The forms this name means: the one of that very name, else each that has every word of it, else none."""
    wanted = words(name)
    same = [f for f in forms if words(called(of(f))) == wanted]
    return same or [f for f in forms if set(wanted) <= set(words(called(of(f))))]


def reader(form_design: pathlib.Path):
    """form-design's own reader of what a canvas keeps: it checks each plan against the digest the canvas holds of it."""
    if str(form_design) not in sys.path:
        sys.path.append(str(form_design))
    import canvas_state
    return canvas_state


def saved(folder: pathlib.Path, canvas_state, only=None) -> tuple[list, list]:
    """([(plan, its entry, the canvas's settings, the canvas's link or "", the plan's file)], [what could not be read]), the last drawn first. only: these canvases' folders."""
    found, unread = [], []
    for one in only if only is not None else [x for x in (folder, *sorted(p for p in folder.iterdir() if p.is_dir())) if (x / SETTINGS).is_file()]:
        try:
            state, plans = canvas_state.held(one)
        except canvas_state.Unreadable as error:
            unread.append(f"{one}: {error}")
            continue
        link = LINK + one.resolve().name if ID.fullmatch(one.resolve().name) else ""
        found += [(plan, entry, state, link, one / entry["file"]) for entry, plan in plans]
    return sorted(found, key=drawn, reverse=True), unread


def drawn(found: tuple) -> str:
    """The day a canvas was drawn: it keeps no time of the day."""
    return str(found[2].get("written_on") or "")


def last_drawn(built: list) -> list:
    """Of these, every one that may be the last design of its form: one, unless two canvases of one day have it. Which of those is meant nothing says, so it is asked."""
    out: dict = {}
    for x in built:  # the last drawn first
        mine = out.setdefault(record(x[0]), [])
        if not mine or drawn(x) == drawn(mine[0]) and all(x[1]["digest"] != y[1]["digest"] or x[3] != y[3] for y in mine):
            mine.append(x)
    return [x for mine in out.values() for x in mine]


FROM = "from-canvas.json"  # beside a plan: the digest of the canvas's design it was brought from, so that canvas given again is no newer one


def came_from(file: pathlib.Path, digest: str, link: str) -> bool:
    """Whether the plan here was brought from this very design of this very canvas: a copy of a canvas has the same design, and is another place."""
    try:
        was = json.loads((file.parent / FROM).read_text(encoding="utf-8"))
        return was.get("digest") == digest and (was.get("canvas") or "") == link
    except (OSError, ValueError, AttributeError):
        return False


def home(here: pathlib.Path, slug: str, of: str) -> str:
    """The folder under _forms this form has or gets: the one that holds this very record, and never one that holds another form of the same short name."""
    def holds(name: str) -> str | None:
        try:
            return record(json.loads((here / "_forms" / name / "plan.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None
    kept = [p.name for p in sorted((here / "_forms").glob("*")) if holds(p.name) == of]
    return slug if slug in kept or not kept and holds(slug) is None else kept[0] if kept else f"{slug}-{of[-7:].lower()}"


def bring(found: tuple, canvas_state, here: pathlib.Path, use_canvas: bool = False) -> tuple[pathlib.Path, str, bool]:
    """(the plan's file here, what was said, whether it is this canvas's). False: the one kept here differs, and neither is taken for the newer. The canvas's address goes into the
    plan: a canvas published once holds a plan from before it had one, and a copy of a canvas holds the address of the first. Every other form the canvas holds is kept beside it."""
    plan, entry, state, link, at = found
    if link and plan.get("canvas_url") and not changecanvas.same(plan["canvas_url"], link):
        print(f"The plan in this canvas says {plan['canvas_url']}, and it was given as {link}: the change goes on the one that was given, and the other is left as it is.")
    whole, slug = canvas_state.held(at.parent)[1], entry["slug"]
    entry = {**entry, "slug": home(here, entry["slug"], record(plan))}
    file = here / "_forms" / entry["slug"] / "plan.json"
    if not use_canvas and file.is_file() and came_from(file, entry["digest"], link):
        return file, "", True  # what this chat has is this very design, with the changes made since
    if link and not changecanvas.same(plan.get("canvas_url"), link):
        plan = {**plan, "canvas_url": link}
    use_canvas = use_canvas or file.is_file() and {**json.loads(file.read_text(encoding="utf-8")), "canvas_url": plan.get("canvas_url")} == plan  # the one here is of another canvas, and says nothing else
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = canvas_state.restore(canvas_state.for_one(state, plan), [(entry, plan)], here, here / "flow-tool-kit.json", use_canvas)
    if code not in (0, 4):
        raise changeanswers.ToFix(said.getvalue().strip())
    if not code:
        (file.parent / FROM).write_text(json.dumps({"digest": entry["digest"], "canvas": link}) + "\n", encoding="utf-8")
    if not code and not sentstate.just_read(file.parent / "design"):  # a canvas that says nothing of what it holds was read just now all the same
        sentstate.adopt(file.parent / "design", {}, plan.get("canvas_url"))
    if not code:
        changecanvas.forget(file)
        (file.parent / changecanvas.BEFORE).unlink(missing_ok=True)
        changecanvas.keep(file, slug, state, whole)
        if changecanvas.older(file, plan.get("canvas_url"), state):  # this chat has published there since these files were read
            changecanvas.not_read(file)
    return file, said.getvalue().strip(), not code


def opening(said: str) -> list[str]:
    """What the reply opens with, from what the reader said: the form's line and the plugin's version, each as it is."""
    line = re.search(r'The line for the reply, as it is: "(.+?)" Name no file', said)
    version = re.search(r"^Flow Tool Kit \(Forms\), version .+$", said, re.M)
    return [x for x in (line and line[1], version and version[0]) if x]


def shown(plan: dict) -> str:
    """The form as it is, each part with the address an edit gives it: pages, sections, and every question."""
    out = []
    for p, page in enumerate(plan.get("pages") or []):
        out.append(f'pages[{p}].Page_Label__c = {json.dumps(page.get("Page_Label__c"), ensure_ascii=False)}')
        for s, section in enumerate(page.get("sections") or []):
            title = "Header_Title__c" if section.get("Header_Title__c") else "Title__c"
            out.append(f'  pages[{p}].sections[{s}].{title} = {json.dumps(section.get(title), ensure_ascii=False)}')
            for f, field in enumerate(section.get("fields") or []):
                at = f'field[{field["source_id"]}]' if field.get("source_id") else f"pages[{p}].sections[{s}].fields[{f}]"
                kinds = [x for x in (field.get("control"), "required" if field.get("required") else "optional", "shown by a rule" if field.get("condition") else None) if x]
                out.append(f'    {at}  "{" ".join(str(field.get("label") or "").split())}"  ({", ".join(kinds)})')
    return "\n".join(out)


def given_again(command: str, edits: str) -> str:
    """A command as it is run again, with the change they asked for in it."""
    return f"{command} --edits - <<'EDITS'\n{edits}\nEDITS"


def which(options: list, edits: str) -> list[str]:
    """[(what they would know it by, the command that takes it)] as a question, each with its own way on."""
    return ["Which form is meant cannot be told. Ask which, in one line, with what is said of each below, and end the turn; then run the command under theirs, as it is:",
            *(f"- {words}:\n{given_again(command, edits)}" for words, command in options)]


def told(found: tuple) -> str:
    plan, _, state, link, _ = found
    org = next((str(x.get("name")) for x in (state.get("orgs") or {}).values() if isinstance(x, dict) and x.get("name")), "")
    pages = [str(p.get("Page_Label__c")) for p in plan.get("pages") or [] if p.get("Page_Label__c")]
    return (f"{called(plan)}{f', in {org}' if org else ''}, last drawn {state.get('written_on') or 'on an earlier day'}" + (f" ({link})" if link else "")
            + (f", its pages: {', '.join(pages)}" if pages else "") + f", its record {record(plan)}")


def chosen(canvas: str) -> tuple[pathlib.Path, str | None]:
    """(the folder, the plan's file in it when one is named) of what --canvas gives: a folder of one canvas or of several, a plan's file, or a canvas's link."""
    link = re.match(re.escape(LINK) + r"([\w-]{12,})", canvas)
    path = pathlib.Path("_canvas") / link[1] if link else pathlib.Path(canvas)
    return (path.parent, path.name) if path.suffix == ".json" else (path, None)


def find(name: str, canvas: str | None, form_design: pathlib.Path, command: str, me, edits: str = "", came: list = (), use_canvas: bool = False, project: pathlib.Path | None = None) -> tuple[pathlib.Path | None, list[str], list[str]]:
    """(the plan's file, what the reply opens with, what to print when there is none yet). What says which form is meant, the first of these that there is:
        --canvas              the canvas, or the very plan, that is named
        came                  the canvases whose files came with this command
        what this chat kept   the plan of a form it changed before, beside the canvases it read
    A canvas that differs from the plan kept of the same form is never taken over it, nor passed over: which one stays is asked. me: the command of a plan's own file. project: the
    folder its plans are in, when a plan was named: a chat's commands start in another folder each time."""
    here, folder = project or pathlib.Path.cwd(), (project or pathlib.Path()) / "_canvas"
    canvas_state = reader(form_design)
    only, file, kept = list(came) or None, None, []
    if canvas:
        folder, file = chosen(canvas)
        only = [folder] if (folder / SETTINGS).is_file() else None
    elif not came:
        for one in sorted(here.glob("_forms/*/plan.json")):
            with contextlib.suppress(OSError, ValueError):
                kept.append((json.loads(one.read_text(encoding="utf-8")), one))
        kept = [x for x in kept if record(x[0])]
    found, unread = saved(folder, canvas_state, only) if only or folder.is_dir() else ([], [])
    if not kept and not found and not unread:
        return None, [], [LOOK.format(name=json.dumps(name, ensure_ascii=False), command=command, edits=edits)]
    if file:
        fits = [x for x in found if x[4].name == file]
    else:
        fits = fitting(name, [*kept, *found], lambda x: x[0])
    mine = {record(x[0]): x for x in fits if len(x) == 2}
    built = last_drawn([x for x in fits if len(x) > 2 and record(x[0]) and record(x[0]) not in mine])
    if len(mine) + len(built) > 1:
        return None, [], which([*((f"{called(p)}, as this chat has it, its record {record(p)}", me(at)) for p, at in mine.values()), *((told(x), f"{command} --canvas {shlex.quote(str(x[4]))}") for x in built)], edits)
    if mine:
        return next(iter(mine.values()))[1], [], []
    if built:
        plan, said, same = bring(built[0], canvas_state, here, use_canvas)
        if same:
            return plan, opening(said), []
        return None, [], ["The form this chat has and the canvas are not the same design, and neither says which is newer. Nothing was replaced. Ask which one the change goes on, in one line, and end the turn; "
                          "then run the command under theirs, as it is:", f"- the canvas's: {told(built[0])}:\n" + given_again(f"{command} --canvas {shlex.quote(str(built[0][4]))} --use-canvas", edits),
                          f"- the one this chat has ({plan}):\n" + given_again(me(plan, *(["--link", built[0][3]] if built[0][3] and not changecanvas.same(built[0][3], json.loads(plan.read_text(encoding="utf-8")).get("canvas_url")) else [])), edits)]
    if fits:
        return None, [], [f"{called(fits[0][0])} is designed and not in an org yet: there is nothing to change there. Its plan is in {folder}: form-design's canvas_state.py read, then the change is a redraw."]
    if not canvas and not came and not unread:  # what is here is of other forms
        return None, [], [LOOK.format(name=json.dumps(name, ensure_ascii=False), command=command, edits=edits)]
    return None, [], [*(f"{x} Then this command again, with what came back." for x in unread), "None of the canvases " + ("given" if came else f"in {folder}") + " is a form of that name"
                      + (": they are " + "; ".join(sorted({called(x[0]) for x in found})) if found else "") + f". Read the right one's two files, or: {command} --canvas none"]
