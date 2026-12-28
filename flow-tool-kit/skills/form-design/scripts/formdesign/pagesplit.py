"""A page the run made longer than the design system's own forms are, drawn as pages of its size (issue 754).

A plain ask came out as one page of seven sections, 4,900 px tall. The page length is the design system's (dslimits.PAGE_SECTIONS) and so is the
way it is split: the details, then a release or a second task (form-type-rules.md, row 4). Only on a design nobody has seen yet, and never
one that keeps its original's pages, a survey, or a form asked for on one page. `line` is what the reply says of it.

Five sections can still be a very long page: one of five with two texts between them came out 3,884 px tall and passed the count (issue 769). `tall`
runs once every other rule has, on the page as the canvas measures it (boards.page_height), and breaks one over dslimits.page_height into the fewest
pages that fit, as even as they can be, and never a page with one section left over where another break has none. Only one section that is longer than a
page by itself stays, and the reply says so. `join` puts a section left alone on its page, once the others there are off the form, on the page beside it.

No word of a page is lost on the way (`_carries`, run around each of the three): a page that joins another brings its intro, its title and the words below it as texts
around its own section, and of a page that is split the words below it stand on the last part, above the button that sends it. What cannot be carried is left as it was.
Every figure the reply gives is measured on the design as it is drawn: `measured`, after the last rule (draw_plan.settle).

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import functools
import html
import math
import re

from . import askedfor, dslimits, planrules, starterlook
import pagewords  # noqa: E402  the shared lib, on the path through planrules
import reusedcomponent  # noqa: E402
import writtenform  # noqa: E402

ONE_PAGE = re.compile(r"\b(?:one|single|1)[- ]page\b", re.I)
CLOSES = ("agreement", "signature")
SHORT_NAME = 45  # a step of the progress bar


def _asked_whole(plan: dict) -> bool:
    words = " ".join(str(x or "") for x in ((plan.get("source") or {}).get("description"), plan.get("keep_pages")))
    return bool(plan.get("keep_pages")) or planrules.kept(plan, "pages") or bool(ONE_PAGE.search(words))


def _counted(sections: list) -> int:
    """The titled sections: a box that goes on with the one above it, or a note, is no section of its own."""
    return sum(1 for s in sections if s.get("Header_Title__c") and not s.get("continues"))


def _at(sections: list) -> int | None:
    """Where the page breaks: before the agreement and signature that close it, else where the first of its even parts ends, between two titled
    sections. None for a page that fits."""
    end = len(sections)
    while end and (starterlook.kind_of(sections[end - 1])[0] in CLOSES or sections[end - 1].get("continues") or planrules.asks_consent(sections[end - 1])):
        end -= 1
    before, closing = _counted(sections[:end]), _counted(sections[end:])
    if closing > 1 and before > 1:
        return end
    count = before if closing <= 1 else before + closing
    if count <= dslimits.PAGE_SECTIONS:
        return None  # a signature alone closes its page: it is no second task (form-type-rules.md, row 4)
    starts = [n for n, s in enumerate(sections) if n and s.get("Header_Title__c") and not s.get("continues")]
    first = (before + closing) / math.ceil(count / dslimits.PAGE_SECTIONS)
    return min(starts, key=lambda n: abs(_counted(sections[:n]) - first)) if starts else None


def _closes(section: dict) -> bool:
    return starterlook.kind_of(section)[0] in CLOSES or bool(section.get("continues")) or planrules.asks_consent(section)


def _measure(plan: dict, ir: dict | None = None):
    """How tall the canvas draws a page, with other sections on it when they are given: on the plan as it is drawn, a reused section with its component's own questions."""
    from . import boards  # here: boards reads this module's neighbours
    drawn = reusedcomponent.as_reused(plan)
    ctx = boards.Ctx(drawn, ir=ir, image_tags=True)
    twin = {id(s): d for p, q in zip(planrules.pages(plan), planrules.pages(drawn)) for s, d in zip(p.get("sections") or [], q.get("sections") or [])}
    return lambda page, sections=None: boards.page_height(ctx, {**page, "sections": [twin.get(id(s), s) for s in (page.get("sections") or [] if sections is None else sections)]})


def _height(plan: dict, page: dict, sections: list | None = None, ir: dict | None = None) -> int:
    return _measure(plan, ir)(page, sections)


# ---- the words of a page, which no split and no join loses ----------------------------------------------------------------

def _plain(text) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))).split()).casefold()


def _own_header(page: dict) -> list[str]:
    """The words of a header somebody wrote for this page; none of one the run fills from the page itself (planrules._run_written), its folded subtitle aside."""
    head = page.get("header") or {}
    kept = {"subtitle": head.get("subtitle")} if planrules._run_written(head, page) and head.get("style") == writtenform.STACKED else {} if planrules._run_written(head, page) else head
    return [str(v) for k, v in kept.items() if k in ("title", "subtitle", "kicker", "lead", "tags", "footer") for v in (v if isinstance(v, list) else [v]) if v and not str(v).startswith("{{")]


def _described(plan: dict, page: dict) -> str:
    """The page's description, where a visitor reads it: on the stages overview, or as the lead of its header; and always the source's own words."""
    shown = page.get("description_source") or (page.get("header") or {}).get("lead") == writtenform.PAGE_DESCRIPTION or planrules.is_long(plan)
    return str(page.get("Description__c") or "") if shown else ""


def _said(plan: dict) -> list[str]:
    """Every text of the pages a visitor reads, the pages' own names aside: a name is a step of the progress bar, and a source's own is named by sourcetext.py."""
    out = []
    for page in planrules.pages(plan):
        out += [page.get(k) for k in (*pagewords.ABOVE, *pagewords.BELOW, "intro_in_banner", "subtitle")] + [_described(plan, page)] + _own_header(page)
        for s in page.get("sections") or []:
            out += [s.get("Header_Title__c") or s.get("Title__c"), s.get("Header_Subtitle__c"), s.get("rich_text"), *(f.get("label") for f in s.get("fields") or [])]
    return [x for x in map(_plain, out) if x]


def lost(before: list, plan: dict) -> list[str]:
    """The words of `before` (`_said`) that stand nowhere on the pages now."""
    now = f" {' | '.join(_said(plan))} "
    return [words for words in dict.fromkeys(before) if words not in now]


def _carries(change):
    """`change` may move pages and sections, never lose a word of one: a run that would is taken back whole."""
    @functools.wraps(change)
    def run(plan: dict, *given, **named) -> list[str]:
        was, words = copy.deepcopy(plan), _said(plan)
        lines = change(plan, *given, **named)
        if lines and lost(words, plan):
            plan.clear()
            plan.update(was)
            return []
        return lines
    return run


def _text(markup: list) -> dict:
    """The words of a page as a text of their own between its sections."""
    return {"Title__c": "Text block", "Show_Header__c": False, "Section_Frame__c": "clean", "fields": [],
            "rich_text": "".join(x if re.match(r"\s*<(?:p|h\d|ul|ol|div)\b", x) else f"<p>{x}</p>" for x in map(str, markup))}


def _above(plan: dict, page: dict) -> list[str]:
    """What stands above a page's sections, once each: its title and its intro, or the description its header shows in place of one."""
    out: list = []
    for words in (*(page.get(k) for k in pagewords.ABOVE), page.get("intro_in_banner"), _described(plan, page)):
        if _plain(words) and not any(_plain(words) in _plain(x) for x in out):
            out.append(words)
    return out


def _unfold(page: dict, name: str) -> None:
    """A first section whose title the page's own heading said (planrules.normalize) says it itself again, with its line: it is under another heading from now on."""
    first = (page.get("sections") or [{}])[0]
    if first.get("Header_Title__c") or first.get("Show_Header__c") is not False or not _plain(name) or _plain(first.get("Title__c")) != _plain(name) or first.get("continues") or not first.get("fields"):
        return
    first.update(Header_Title__c=first["Title__c"], Show_Header__c=True)
    first.pop("Section_Frame__c", None)
    line = page.pop("subtitle", None) or (page.get("header") or {}).get("subtitle")
    if line:
        first.setdefault("Header_Subtitle__c", line)
        if isinstance(page.get("header"), dict):
            page["header"].pop("subtitle", None)


def _parts_header(page: dict) -> dict:
    """What another part of this page has of it: its rule, and its header without the line of the first section folded into it."""
    more = {k: copy.deepcopy(page[k]) for k in ("condition", "header") if k in page}
    if isinstance(more.get("header"), dict) and planrules._run_written(more["header"], page):
        more["header"].pop("subtitle", None)
    return more


def _to_the_end(first: dict, last: dict) -> None:
    """The words below a page stand on its last part."""
    for key in pagewords.BELOW:
        if key in first:
            last[key] = first.pop(key)


def _groups(sections: list) -> list[list]:
    """What stays together: a titled section with the boxes that go on with it and the texts under it."""
    out: list = []
    for section in sections:
        own = section.get("Header_Title__c") and section.get("Show_Header__c") is not False and not section.get("continues")
        if own and not (out and not any(s.get("Header_Title__c") for s in out[-1])) or not out:
            out.append([])
        out[-1].append(section)
    return out


def _pages_of(groups: list, height, most: int) -> list[list]:
    """The groups in the fewest pages of at most `most` px: then the fewest with one section alone, then the most even. A group taller than that has a page to itself."""
    best: dict = {0: ((0, 0, 0), [])}
    for end in range(1, len(groups) + 1):
        for start in range(end):
            run = groups[start:end]
            tall = height([s for g in run for s in g])
            if tall > most and len(run) > 1:
                continue
            pages, alone, sizes = best[start][0]
            cost = (pages + 1, alone + (len(run) == 1 and not all(map(_closes, run[0]))), max(sizes, tall))
            if end not in best or cost < best[end][0]:
                best[end] = (cost, [*best[start][1], run])
    return [[s for g in run for s in g] for run in best[len(groups)][1]]


def _name_of(sections: list) -> str:
    """The page's name from its sections, as the first draft names one (starterlook.page_name): both titles, or the first and the last, while that is short."""
    plain = lambda s: re.sub(r"^\d+[.)]?\s+", "", str(s.get("Header_Title__c") or "")).strip(" :*")  # noqa: E731
    titles = [plain(s) for s in sections if plain(s) and not s.get("continues")]
    if sections and all(map(_closes, sections)):
        return dslimits.CLOSING
    both = f"{titles[0]} and {titles[-1]}" if len(titles) > 1 else ""
    return both if both and len(both) <= SHORT_NAME else titles[0] if titles else ""


def _ours(plan: dict) -> bool:
    """A design whose pages the run may choose."""
    return not (planrules.is_built(plan) or planrules.is_original(plan) or planrules.kind(plan) == "survey" or _asked_whole(plan))


@_carries
def tall(plan: dict, ir: dict | None = None) -> list[str]:
    """Split each page of a first draw that is too tall, in place."""
    lines = []
    if _ours(plan) and not (plan.get("ledger") or {}).get("first_draw", "a plan of no spec"):
        for page in list(planrules.pages(plan)):
            height = _measure(plan, ir)
            was = height(page)
            if was <= dslimits.page_height(len(planrules.pages(plan))):
                continue
            parts = _pages_of(_groups(page.get("sections") or []), lambda sections: height(page, sections), dslimits.page_height(2))  # noqa: B023
            if len(parts) > 1:
                lines += _split(plan, page, parts, {"height": was}, f"it is {was:,} px tall, longer than any page of the design system's forms")
    return lines


def _splits(plan: dict) -> list:
    rows = plan.get("page_split")
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def measured(plan: dict, ir: dict | None = None) -> list[str]:
    """Every figure the reply gives of a page's length, on the design as it is drawn now: `long_pages`, each page over the limit, and what one page would have been of
    each that was split. After the last rule, for a rule that adds a line or hides one makes a page longer or shorter (issue 769)."""
    before = copy.deepcopy([plan.get("long_pages"), plan.get("page_split")])
    pages, long = planrules.pages(plan), []
    height = _measure(plan, ir)
    if not planrules.is_built(plan) and not planrules.is_original(plan) and not _asked_whole(plan):
        for page in pages:
            tall_now = height(page)
            if tall_now > dslimits.page_height(len(pages)):
                long.append({"page": str(page.get("Page_Label__c") or ""), "height": tall_now, "one": len(_groups(page.get("sections") or [])) == 1})
    plan["long_pages"] = long
    if not long:
        plan.pop("long_pages")
    named = {str(p.get("Page_Label__c") or ""): p for p in pages}
    for split in _splits(plan):
        parts = [named[n] for n in (split["page"], *split["into"]) if n in named]
        if "height" in split and len(parts) > 1:
            split["height"] = height({**parts[0], **{k: parts[-1][k] for k in pagewords.BELOW if k in parts[-1]}}, [s for p in parts for s in p.get("sections") or []])
    return ["the length of each page is written down as it is drawn"] if [plan.get("long_pages"), plan.get("page_split")] != before else []


def _split(plan: dict, page: dict, parts: list, why: dict, said: str) -> list[str]:
    """`page` holds the first part from now on, and a new page each of the others."""
    more, name = _parts_header(page), str(page.get("Page_Label__c") or "")
    last, made = page.get("Button_Label__c"), []
    for sections in parts[1:]:
        made.append({"Page_Label__c": _name_of(sections) or str(page.get("Page_Label__c") or "Details"), **copy.deepcopy(more), **({"Button_Label__c": "Continue"} if last else {}), "sections": sections})
    if last:
        page["Button_Label__c"], made[-1]["Button_Label__c"] = "Continue", last
    page["sections"] = parts[0]
    _to_the_end(page, made[-1])
    at = next(n for n, p in enumerate(plan["pages"]) if p is page)
    plan["pages"][at + 1:at + 1] = made
    _names(plan, page, made)
    if name != str(page.get("Page_Label__c") or ""):
        _unfold(page, name)
    plan.setdefault("page_split", []).append({"page": str(page.get("Page_Label__c") or "the form"), **why, "into": [p["Page_Label__c"] for p in made]})
    return [f"page {page.get('Page_Label__c')!r}: {said}, so {p['Page_Label__c']!r} is a page of its own" for p in made]


def _names(plan: dict, page: dict, made: list) -> None:
    """A name two pages would have: the page that was split gives its own up, and no other page is renamed."""
    others = {str(p.get("Page_Label__c")) for p in planrules.pages(plan) if p is not page and all(p is not x for x in made)}
    if page.get("Page_Label__c") in {p["Page_Label__c"] for p in made}:
        page["Page_Label__c"] = _free("Details", others | {p["Page_Label__c"] for p in made})
    for new in made:
        new["Page_Label__c"] = _free(new["Page_Label__c"], others | {str(p.get("Page_Label__c")) for p in [page, *made] if p is not new})


@_carries
def join(plan: dict, ir: dict | None = None, was_off=()) -> list[str]:
    """A page on which one section is left, because the others there are off the form (emptybox.py), goes: its section is on the page beside it that has room, the one
    before it first, and its words with it: its title and intro above its section, the words below it under it. Never a page with a rule of its own, one the person asked
    something of, or one whose header somebody wrote; and never for a section that was off on the canvas they have already seen (`was_off`), where nothing changes by itself."""
    lines = []
    if not _ours(plan):
        return lines
    short = {str(box["page"].get("Page_Label__c")) for box in plan.get("left_off") or [] if box["section"].get("component") not in was_off}
    asked = [askedfor.find(plan, "page", r["id"]) for r in askedfor.rows(plan) if r["what"] == "page"]
    for page in [p for p in planrules.pages(plan) if str(p.get("Page_Label__c")) in short]:
        pages, sections = planrules.pages(plan), page.get("sections") or []
        at = next(n for n, p in enumerate(pages) if p is page)
        if len(_groups(sections)) != 1 or page.get("condition") or any(p is page for p in asked):
            continue
        most = dslimits.page_height(max(2, len(pages) - 1))
        for to in (at - 1, at + 1):
            if not 0 <= to < len(pages) or pages[to].get("condition"):
                continue
            joined = _joined(plan, copy.deepcopy(page), copy.deepcopy(pages[to]), to < at)
            if joined is None or to > at and _above(plan, pages[to]) and any(p is pages[to] for p in asked):
                continue
            if _height(plan, joined, joined["sections"], ir) > most or _counted(joined["sections"]) > dslimits.PAGE_SECTIONS:
                continue
            pages[to].clear()
            pages[to].update(joined)
            plan["pages"] = [p for p in pages if p is not page]
            lines.append(f"page {page.get('Page_Label__c')!r}: one section was left on it, and it is on {pages[to].get('Page_Label__c')!r} now")
            break
    return lines


def _joined(plan: dict, page: dict, target: dict, after: bool) -> dict | None:
    """`target` with what is on `page`, under its own sections or above them; None where the page's header has words nothing would show."""
    _unfold(page, str(page.get("Page_Label__c") or ""))
    head = [words for words in _own_header(page) if _plain(words) not in map(_plain, _own_header(target))]
    if head and (after or target.get("header") and not planrules._run_written(target["header"], target)):
        return None
    above, below = _above(plan, page), [page[k] for k in pagewords.BELOW if _plain(page.get(k))]
    sections, there = [*(page.get("sections") or []), *([_text(below)] if below else [])], target.get("sections") or []
    if after:
        end = len(there)
        while end and _closes(there[end - 1]) and not all(map(_closes, page.get("sections") or [])):
            end -= 1  # what closes a page stays its end
        target["sections"] = [*there[:end], *([_text(above)] if above else []), *sections, *there[end:]]
        if page.get("Button_Label__c"):
            target["Button_Label__c"] = page["Button_Label__c"]
        return target
    _unfold(target, str(target.get("Page_Label__c") or ""))  # its first section is not the first any more
    words = _above(plan, target)
    target["sections"] = [*sections, *([_text(words)] if words else []), *there]
    for key in (*pagewords.ABOVE, "intro_in_banner", "Description__c", "description_source"):
        target.pop(key, None)
        if page.get(key):
            target[key] = page[key]
    if head:
        target["header"] = page["header"]
    return target


def _free(title: str, labels: set) -> str:
    """The title, or the first form of it no other page has."""
    return next(t for t in (title, *(f"{title} {n}" for n in range(2, 99))) if t not in labels)


@_carries
def apply(plan: dict) -> list[str]:
    """Split each page that is too long, in place. One line for each page made."""
    if planrules.is_built(plan) or (plan.get("ledger") or {}).get("first_draw", "a plan of no spec") or planrules.is_original(plan) or planrules.kind(plan) == "survey" or _asked_whole(plan):
        return []
    lines, out = [], []
    for page in planrules.pages(plan):
        parts, todo = [], [page]
        count = _counted(page.get("sections") or [])
        while todo:
            part = todo.pop(0)
            sections = part.get("sections") or []
            at = _at(sections) if _counted(sections) > dslimits.PAGE_SECTIONS else None
            if not at:
                parts.append(part)
                continue
            rest = sections[at:]
            closing = all(starterlook.kind_of(s)[0] in CLOSES or s.get("continues") or planrules.asks_consent(s) for s in rest)
            title = dslimits.CLOSING if closing else re.sub(r"^\d+[.)]?\s+", "", str(rest[0].get("Header_Title__c")))
            more = _parts_header(part)
            if part.get("Button_Label__c"):
                more["Button_Label__c"], part["Button_Label__c"] = part["Button_Label__c"], "Continue"
            part["sections"] = sections[:at]
            new = {"Page_Label__c": title, **more, "sections": rest}
            _to_the_end(part, new)
            todo[:0] = [part, new]  # both are measured again
        out += parts
        made = parts[1:]
        if not made:
            continue
        # A name two pages would have: the page that was split gives its own up, and no other page is renamed
        others = {str(p.get("Page_Label__c")) for p in [*planrules.pages(plan), *out] if all(p is not x for x in parts)}
        if page.get("Page_Label__c") in {p["Page_Label__c"] for p in made}:
            _unfold(page, str(page["Page_Label__c"]))
            page["Page_Label__c"] = _free("Details", others | {p["Page_Label__c"] for p in made})
        for new in made:
            new["Page_Label__c"] = _free(new["Page_Label__c"], others | {str(p.get("Page_Label__c")) for p in parts if p is not new})
        plan.setdefault("page_split", []).append({"page": str(page.get("Page_Label__c") or "the form"), "sections": count, "into": [p["Page_Label__c"] for p in made]})
        lines += [f"page {page.get('Page_Label__c')!r}: {count} sections are more than a page of the design system's forms holds, so {p['Page_Label__c']!r} is a page of its own" for p in made]
    if lines:
        plan["pages"] = out
    return lines


def line(plan: dict) -> tuple[str, str]:
    """(what is said of a page that was split, or that is still very long, the same in the reply's few words)."""
    labels, said = [str(p.get("Page_Label__c") or "") for p in planrules.pages(plan)], []
    for split in _splits(plan):
        into = [t for t in split["into"] if t in labels]
        if into and split["page"] in labels:
            names = [split["page"], *into]
            whole = "this form" if len(names) == len(labels) else "one long part of this form"
            longer = ", longer than any page of the design system's forms" if split.get("height", 0) > dslimits.page_height(2) else ""
            why = f"{split['sections']} sections make one very long page" if "sections" in split else f"one page of it would be {split['height']:,} px long{longer}"
            said.append(f"I drew {whole} as {len(names)} pages, {', '.join(names[:-1])} and {names[-1]}: {why}.")
    back = ["Say so if you want it on one page."] if said else []
    for row in plan.get("long_pages") or []:
        if row["page"] in labels or not row["page"]:
            page, most = f"The page {row['page']}" if row["page"] else "The page", dslimits.page_height(len(labels))
            said.append(f"{page} is {row['height']:,} px long, and the design system's own are at most {most:,}" + (
                ": it holds one section, and a section is never cut in two." if row["one"] else ". Say so and I will make two pages of it."))
    long = [r for r in plan.get("long_pages") or [] if r["page"] in labels or not r["page"]]
    short = f"I split what was one very long page, so the form has {len(labels)} pages." if back else ""
    if long and not back:
        page = f"The page “{long[0]['page']}”" if long[0]["page"] else "The page"
        short = f"{page} is very long." + ("" if long[0]["one"] else " Say “split it” for two pages.")
    return " ".join([*said, *back]), short
