"""A change to a form that is in an org goes one way: build-template's changeform.py, which asks one question and, after its yes, changes the form and then draws and publishes the canvas.

A chat was handed two next steps for one canvas, drew the change on the canvas first, asked in its own words, and then wrote to the form by itself, on two yeses. So whatever a chat runs first
says the same one command, whole: reading the canvas (canvas_state.py read), and a draw that is given a change the form does not have (draw_plan.py --edits). Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import json
import pathlib
import re
import shlex

from . import built  # noqa: F401  puts the shared lib on the path
import onequestion  # noqa: E402
import rulelogic  # noqa: E402
import siblings  # noqa: E402

READ = "read-from.json"  # beside a plan: the files its canvas was read from, until changeform.py has taken them
TAKEN = "from-canvas.json"  # what changeform.py keeps once it has (changefind.FROM)
FORM = re.compile(r"(?:pages?|sections?|fields?|template|components)\b")  # what the form in the org is made of. The look alone (style, images, intake) is a restyle of the canvas
SKILL = pathlib.Path(__file__).resolve().parents[2]
ONE = '{"question": "<its label>", "required": false}'


def in_org(plan: dict) -> bool:
    """The form is in an org: build-template wrote the template's id into the plan (plan-keys.md, build.template_id)."""
    build = plan.get("build")
    return isinstance(build, dict) and bool(build.get("template_id"))


def came(plan: pathlib.Path, settings: pathlib.Path, file: pathlib.Path) -> None:
    (plan.parent / READ).write_text(json.dumps({"settings": str(settings), "plan": str(file)}) + "\n", encoding="utf-8")


def command(plan: pathlib.Path, edits: str = f"edit {ONE}", words: str | None = None) -> str:
    """The one command, for this very folder, with the files of the canvas it was read from."""
    script = pathlib.Path(siblings.find(str(SKILL), "build-template", subdir="scripts", markers=["changeform.py"])) / "changeform.py"
    lines = []
    if (plan.parent / READ).is_file() and not (plan.parent / TAKEN).is_file():
        read = json.loads((plan.parent / READ).read_text(encoding="utf-8"))
        if all(pathlib.Path(x).is_file() for x in read.values()):
            lines = ["canvas <the canvas's link, as they gave it>", *(f"{k} {v}" for k, v in read.items())]
    return "\n".join([f"python3 {shlex.join([str(script), str(plan), *(['--their-words', words] if words else [])])} --edits - <<'EDITS'", *lines, edits, "EDITS"])


def canvas_only(plan: pathlib.Path, edits: str | None = None, words: str | None = None) -> str:
    """The way that leaves the form alone (issue 830: a person who asked to see it on the canvas first was asked to change the form)."""
    link = json.loads(plan.read_text(encoding="utf-8")).get("canvas_url") or "<the link of the canvas, as they gave it>"
    command = f"python3 {shlex.join([str(SKILL / 'scripts' / 'draw_plan.py'), str(plan), '--mode', 'chat', '--as-built', '--canvas-only', link, '--their-words', words or '<what they wrote>'])} --edits -"
    only = "Only when they say to leave the form alone, and to show it on the canvas"
    return f"{only}: {command}, their changes as one JSON list. Its reply says that the form does not have it yet." if edits is None else f"{only}, this one, whose reply says that the form does not have it yet:\n{command} <<'EDITS'\n{edits}\nEDITS"


def _doubted(plan: dict) -> list[tuple[str, str, dict]]:
    """(its name, its address, its rule) of each page, section and question whose rule an earlier release may have put on the form in a way that is not read, so it shows to the wrong people."""
    out = []
    for p, page in enumerate(plan.get("pages") or []) if not plan["build"].get(rulelogic.FITS) else []:
        parts = [(page.get("Page_Label__c"), f"pages[{p}]", page)]
        for s, section in enumerate(page.get("sections") or []):
            at = f"pages[{p}].sections[{s}]"
            parts += [(section.get("Header_Title__c") or section.get("Title__c"), at, section), *((f.get("label"), f"{at}.fields[{n}]", f) for n, f in enumerate(section.get("fields") or []))]
        out += [(str(name), f"{at}.condition", part["condition"]) for name, at, part in parts if name and part.get("condition") and rulelogic.was_unread(part["condition"])]
    return out


CAN_ASK = "What would you like to change? A page, a question, its words, who sees it, or the colors: use your own words. I can also make the emails this form sends."


def no_request(plans: list, first: list[str]) -> list[str]:
    """What is said to a link that came with no request. first: the reply's first lines. A rule that may not work on the live form is no secret until they happen to ask for something else."""
    said, ways = [], []
    for plan in plans:
        found = _doubted(json.loads(plan.read_text(encoding="utf-8")))[:5]
        if not found:
            continue
        names, one = onequestion.listed([f"\u201c{name}\u201d" for name, *_ in found]), len(found) == 1
        it = "it" if one else "them"
        said.append(f"One thing to check: {names} {'has a rule' if one else 'have rules'} for who sees {it} that an earlier version of me may have saved wrongly, so the wrong people may see {it}. "
                    "Say \u201cput it right\u201d: I look at your live form, and ask you before I change anything.")
        ways.append("Their \"put it right\": " + command(plan, "\n".join("edit " + json.dumps({"at": at, "set": rule}, ensure_ascii=False) for _, at, rule in found)))
    return ["If they gave the link and asked for nothing, this is the whole reply, as it is, and it ends the turn.", *first, *said, CAN_ASK, "END OF THE REPLY", *ways]


def _all(plan: dict, like: list | None = None) -> dict:
    """{what tells a page, a section or a question from the others: (its name, what it stands in, the part)}. like: the pages before the change; one with the same sections, or the same name, is the same page."""
    own = lambda page: {str(s.get("component") or s.get("Header_Title__c")) for s in page.get("sections") or []}  # noqa: E731
    out, left = {}, list(enumerate(plan["pages"] if like is None else like))
    for n, page in enumerate(plan["pages"]):
        same = n if like is None else next((x for x in sorted(left, key=lambda x: -len(own(x[1]) & own(page))) if own(x[1]) & own(page) or x[1].get("Page_Label__c") == page.get("Page_Label__c")), (f"new {n}",))[0]
        left, at = [x for x in left if x[0] != same], ("page", same)
        out[at] = (f"The page {page.get('Page_Label__c') or n + 1}", None, page)
        for s in page.get("sections") or []:
            title = s.get("Header_Title__c") or s.get("Title__c") or "with no title"
            box = ("section", str(s.get("component") or title))
            out[box] = (f"The section {title}", at, s)
            out.update({("question", str(f.get("source_id") or f.get("field"))): (f"The question \"{f.get('label')}\"", box, f) for f in s.get("fields") or []})
    return {**out, ("form",): ("The form", None, plan.get("template") or {})}


TEXTS, NAMES = re.compile(r"(?:_Label|title|Message|Description|Lead|Kicker|_Text)__c$|^help$|^placeholder$", re.I), ("Page_Label__c", "Header_Title__c", "Title__c")


def what_changed(was: dict, now: dict) -> list[str]:
    """What a change did to the design, a line for each part of it, by the words people read."""
    before, after = _all(was), _all(now, was["pages"])
    place, brief, said = lambda x: x[0].lower() + x[1:], lambda x: f'"{onequestion.brief(re.sub(r"<[^>]+>", " ", str(x)))}"', []  # noqa: E731
    vague: list = []
    order = [[k for k in x if k[0] == "page" and k in before and k in after] for x in (before, after)]
    said += ["The pages are in another order now."] if order[0] != order[1] else []
    for key, (name, box, part) in after.items():
        if key not in before:
            where = f", {'in' if key[0] == 'question' else 'on'} {place(after[box][0])}" if box else ""
            said += [f"{name} is new{where}."] if not box or box in before else []
            continue
        old, there, had = before[key]
        its = {k for k in {**had, **part} if had.get(k) != part.get(k)} - {"sections", "fields", "component", "label_change", "required_change", "added"}
        words = [*([f"is now called {name.removeprefix('The ' + key[0]).strip()}"] if name != old else []), *([f"goes to {place(after[box][0])}"] if box != there else []), *([f"becomes {'required' if part.get('required') else 'optional'}"] if "required" in its else [])]
        words += [f"has {brief(part[k])} in place of {brief(had[k])}" for k in sorted(its) if TEXTS.search(k) and k not in NAMES and part.get(k) and had.get(k)]
        if words or its - {"required"}:
            (said if words else vague).append(f"{old} {onequestion.listed(words)}." if words else old)
    said += [f"{name} is taken out." for key, (name, box, _) in before.items() if key not in after and (not box or box in after)]
    return [*said, *([f"{onequestion.listed([vague[0], *map(place, vague[1:])], 3)} {'looks or works' if len(vague) == 1 else 'look or work'} in another way."] if vague else [])]


def the_change(plan: pathlib.Path, lines: list | None = None, most: int = 2) -> list[str]:
    """What changed, for the reply. lines: what_changed's, kept by the draw that is given the edits: the reply is another draw's when there are pictures to bring first."""
    file = plan.parent / "canvas-only.json"
    if lines is not None:
        file.write_text(json.dumps(lines, ensure_ascii=False), encoding="utf-8")
    lines = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else []
    more = len(lines) - most
    return [*lines[:most - 1], f"{lines[most - 1]} And {more} more change{'' if more == 1 else 's'}."] if more > 0 else lines


def later(plan: pathlib.Path) -> str:
    """How all that only the canvas has gets on the form, once they ask for that."""
    script = pathlib.Path(siblings.find(str(SKILL), "build-template", subdir="scripts", markers=["changeform.py"])) / "changeform.py"
    return f"When they want it on the form: python3 {shlex.join([str(script), str(plan), '--again'])}, which reads the form and asks the one question for all that only the canvas has."


def is_change(given: list) -> bool:
    """Whether these edits change the form, and not its look alone. A list that takes the build's own record out makes a new form of the design."""
    return not any(isinstance(x, dict) and x.get("at") == "build" and x.get("remove") for x in given) and any(not isinstance(x, dict) or "at" not in x or bool(FORM.match(str(x["at"]))) for x in given)


def stop(plan: pathlib.Path, given: list, words: str | None = None) -> str:
    """What a draw says in place of drawing such a change. A move and a rule are written out as the settings they are, as changeform.py takes them; what cannot be is said back as it came."""
    from . import changes, edits
    plain, news = [x for x in given if "add" not in x], [x for x in given if "add" in x]
    with contextlib.suppress(edits.EditError):
        given = [*(changes.native(json.loads(plan.read_text(encoding="utf-8")), plain, plan.parent) if plain else []), *news]
    return ("Nothing was drawn: this form is in the org, and it does not have this change yet. This one command makes it on the form, after the one question it prints and their yes, and then draws and publishes "
            f"this canvas:\n{command(plan, chr(10).join('edit ' + json.dumps(x, ensure_ascii=False) for x in given), words)}\n{canvas_only(plan, json.dumps(given, ensure_ascii=False), words)}")
