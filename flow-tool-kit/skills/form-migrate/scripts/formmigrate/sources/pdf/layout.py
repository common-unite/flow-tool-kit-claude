"""The printed page around a fillable PDF's boxes: section headings, printed labels, choice words and rows.

A fillable PDF's widgets carry a name, a tooltip and a rectangle, never the words printed beside them. pypdf (the
package that read the widgets) also gives every printed text run with its position, font and size, so this module
lays the two over each other:

    section headings  bold lines printed larger than the body, at the size most such lines share ("1 ABOUT YOU",
                      "Availability"), or numbered bold lines; each box sits under the nearest one above it
    printed labels    the words printed right above a box, inside its width ("FIRST NAME *"), else the column
                      heading over it (a table's second row), else the words to its left on its line
    choice words      the words printed right of a check box or radio button, up to the next box on the line
    questions         the line printed over a row of choice boxes ("Which days can you tutor? (check all that apply)")
    rows              boxes side by side share one source_row (numbered per page, top first)
    header            page 1's lines above the first heading: organization, tagline, form title and stated time
    section text      the lines under a heading that are nobody's label (a subtitle, a consent's paragraph)
    footer            the line at the foot of every page, its shared part when the pages differ ("... · Page 1 of 2")

Nothing here guesses: with no text layer (a scan, a PDF with only boxes) ``read_text`` returns None and the
adapter reads the boxes alone, grouped by page.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from . import widgets as widgets_module

_BOLD_RE = re.compile(r"bold|demi|black|heavy|semibold", re.I)
_NUMBERED_RE = re.compile(r"^(?:section\s+)?\d{1,2}[.):]?\s+(?=[A-Za-z])", re.I)
_BLANKS_RE = re.compile(r"_{3,}")
# A strip staff fill in after the form comes in: "For office use", "Office use only", "Staff use only"
_OFFICE_RE = re.compile(r"^\s*(?:for\s+)?(?:office|staff|internal|administrative)\s+use(?:\s+only)?\b[\s:.-]*", re.I)
_SHOW_OPS = (b"Tj", b"TJ", b"'", b'"')
_SEPARATOR_RE = re.compile(r"\s+[·|•]\s+")
_PAGE_OF_RE = re.compile(r"\s*\bpage\s+\d+(?:\s+of\s+\d+)?\s*$", re.I)
_TIME_RE = re.compile(r"\b(?:about|around|approximately|roughly|takes)\s+\d+(?:\s*(?:to|-)\s*\d+)?\s*min(?:ute)?s?\b", re.I)
_SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "if", "in", "of", "on", "or", "the", "to", "with", "per"}
# A line this far above a box (in points) can still be its label or its question.
_ABOVE = 24.0
# The bottom and top bands of a page, where running footers and headers sit.
_FOOT_BAND = 0.08


@dataclass
class Run:
    page: int
    x: float
    y: float
    size: float
    bold: bool
    text: str
    used: bool = False


@dataclass
class Line:
    page: int
    y: float
    runs: list = field(default_factory=list)

    @property
    def text(self) -> str:
        return _clean(" ".join(run.text for run in sorted(self.runs, key=lambda r: r.x)))

    @property
    def size(self) -> float:
        return max(run.size for run in self.runs)

    @property
    def bold(self) -> bool:
        return any(run.bold for run in self.runs if run.text.strip(" *"))

    @property
    def x(self) -> float:
        return min(run.x for run in self.runs)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip()


def read_text(path: str) -> dict | None:
    """``{"runs": [Run], "heights": {page: height}}`` from pypdf, or None when pypdf is missing or the PDF prints no
    text (a scan): then the boxes are read alone."""
    pypdf = widgets_module._pypdf()
    if pypdf is None:
        return None
    reader = pypdf.PdfReader(path)
    runs, heights = [], {}
    for number, page in enumerate(reader.pages, 1):
        box = page.mediabox
        heights[number] = float(box.top) - float(box.bottom)
        # Where the run being collected started: the matrices at its first text-showing operator. pypdf 4 and 5 hand
        # some runs (one flushed at ET or a font change) an identity text matrix, which puts them all at the page's
        # corner on one line; that line then reads as a heading made of field labels. Such a run takes this start.
        start: dict = {"at": None, "showing": None}

        def before(op, args, cm, tm):
            if op in _SHOW_OPS:
                start["showing"] = (list(cm), list(tm))
                if start["at"] is None:
                    start["at"] = start["showing"]

        def after(op, args, cm, tm):
            if op in _SHOW_OPS:
                start["showing"] = None

        def visit(text, cm, tm, font, size, number=number):
            began, showing = start["at"], start["showing"]
            # Flushed inside a show: the text so far is the run, and this operator's text opens the next one.
            start["at"] = showing
            if not text or not text.strip():
                return
            if began and [round(float(v), 3) for v in tm] == [1, 0, 0, 1, 0, 0]:
                cm, tm = began
            a = tm[0] * cm[0] + tm[1] * cm[2]
            b = tm[0] * cm[1] + tm[1] * cm[3]
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            scale = (a * a + b * b) ** 0.5 or 1.0
            name = str((font or {}).get("/BaseFont") or "") if hasattr(font, "get") else ""
            runs.append(Run(number, round(x, 1), round(y, 1), round(float(size or 0) * scale, 1),
                            bool(_BOLD_RE.search(name)), _clean(text)))

        page.extract_text(visitor_text=visit, visitor_operand_before=before, visitor_operand_after=after)
    return {"runs": runs, "heights": heights} if runs else None


def _lines(runs: list[Run]) -> dict[int, list[Line]]:
    """Runs on one baseline (within 2.5 points) are one printed line; lines top first, per page."""
    pages: dict[int, list[Line]] = {}
    for run in sorted(runs, key=lambda r: (r.page, -r.y, r.x)):
        lines = pages.setdefault(run.page, [])
        if lines and abs(lines[-1].y - run.y) <= 2.5:
            lines[-1].runs.append(run)
        else:
            lines.append(Line(run.page, run.y, [run]))
    return pages


def _body_size(runs: list[Run]) -> float:
    weight: dict[float, int] = {}
    for run in runs:
        weight[run.size] = weight.get(run.size, 0) + len(run.text)
    return max(weight, key=weight.get) if weight else 0.0


def _headings(pages: dict[int, list[Line]], body: float, heights: dict) -> tuple[list[Line], float]:
    """Section headings: bold lines larger than the body at the size most of them share (two or more), else the
    numbered bold lines. Returns the headings and their size (larger lines are the form's titles).

    A heading stands alone on its line in the heading style: a line with a blank ("Applicant name: ____") is a field
    line, and a line that also carries smaller words (capitalised labels such as LAST NAME or PHONE beside their
    boxes) is never a heading; only a number before the heading ("1 ABOUT YOU") may be smaller."""
    big = [line for lines in pages.values() for line in lines
           if line.bold and line.size >= body * 1.1 and not _in_foot(line, heights) and not _BLANKS_RE.search(line.text)
           and _alone(line)]
    sizes: dict[float, int] = {}
    for line in big:
        sizes[line.size] = sizes.get(line.size, 0) + 1
    common = [size for size, count in sizes.items() if count >= 2]
    if common:
        level = max(common, key=lambda size: (sizes[size], -size))
        return [line for line in big if abs(line.size - level) <= 0.3], level
    numbered = [line for lines in pages.values() for line in lines
                if line.bold and _NUMBERED_RE.match(line.text) and len(line.text) <= 60 and not _in_foot(line, heights)
                and not _BLANKS_RE.search(line.text) and _alone(line)]
    return numbered, (min(line.size for line in numbered) if numbered else 0.0)


def _alone(line: Line) -> bool:
    """Every word on the line is printed at one size, save a leading number and the required asterisk."""
    words = [run for run in line.runs if run.text.strip(" *0123456789.):")]
    return bool(words) and all(abs(run.size - words[0].size) <= 0.3 for run in words)


def _in_foot(line: Line, heights: dict) -> bool:
    height = heights.get(line.page) or 0
    return bool(height) and line.y <= _FOOT_BAND * height


def _proper_words(pages: dict[int, list[Line]]) -> set[str]:
    """Words the mixed-case text always capitalizes (names: "Lakeside"), kept capitalized when an all-caps label is
    written in sentence case. A capital counts inside a sentence, or anywhere in a line of capitalized words (a name
    line: "Lakeside Reading Partners"); one starting a sentence proves nothing. A web or email address is no word."""
    capital, lower = set(), set()
    for lines in pages.values():
        for line in lines:
            if line.text.isupper():
                continue
            tokens = [token for token in line.text.split() if not re.search(r"\w[./@]\w", token)]
            words = [token.strip("()[],.;:!?*\"'") for token in tokens]
            named = sum(1 for word in words if word.isalpha()) >= 2 and all(
                word[:1].isupper() or word.lower() in _SMALL for word in words if word.isalpha())
            starts = True
            for token, word in zip(tokens, words):
                if word.isalpha():
                    if not word[:1].isupper():
                        lower.add(word.lower())
                    elif named or not starts:
                        capital.add(word.lower())
                starts = bool(re.search(r"[.!?:]$", token))
    return capital - lower


def title_case(text: str) -> str:
    """An all-caps heading in title case: small words lower ("How You'd Like to Help"); other text as printed."""
    if not text.isupper():
        return text
    words = []
    for index, word in enumerate(text.lower().split(" ")):
        bare = word.lstrip("(")
        if index and bare in _SMALL and not word.startswith("("):
            words.append(word)
            continue
        lead = word[:len(word) - len(bare)]
        words.append(lead + bare[:1].upper() + bare[1:])
    return " ".join(words)


def label_case(text: str, proper: set[str]) -> str:
    """An all-caps printed label as a person reads it: a short name in title case ("Date of Birth"), a question or a
    long label in sentence case, names kept ("Why do you want to tutor with Lakeside?")."""
    if not text.isupper():
        return text
    if len(text.split()) == 1 and len(text) <= 3:
        return text  # an abbreviation ("ZIP")
    if "?" not in text and len(text.split()) <= 5:
        return title_case(text)
    words = []
    for index, word in enumerate(text.lower().split(" ")):
        bare = word.strip("()[],.;:!?*\"'")
        if index == 0 or bare in proper or bare == "i":
            start = word.find(bare[:1]) if bare else 0
            word = word[:start] + word[start:start + 1].upper() + word[start + 1:]
        words.append(word)
    return " ".join(words)


def printed_words(runs: list[Run]) -> str:
    """Runs as one label: the required asterisk and a closing colon go."""
    text = _clean(" ".join(run.text for run in sorted(runs, key=lambda r: r.x)))
    return re.sub(r"\s*\*\s*$", "", text.lstrip("* ")).rstrip(":").strip()


def starred(runs: list[Run]) -> bool:
    """Whether the label's printed words carry the required asterisk, before or after them (issue 461: printed_words
    drops it, so a box whose own flag is off lost the mark the person sees)."""
    text = _clean(" ".join(run.text for run in sorted(runs, key=lambda r: r.x))).strip()
    return bool(text) and (text.startswith("*") or bool(re.search(r"\*\s*:?$", text)))


def _heading_title(line: Line) -> str:
    return title_case(_NUMBERED_RE.sub("", line.text).strip())


@dataclass
class Box:
    """One widget rectangle: x0, y0 (bottom), x1, y1 (top), in page points."""
    page: int
    x0: float
    y0: float
    x1: float
    y1: float
    state: str = ""


def _boxes(widget: dict) -> list[Box]:
    return [Box(box.get("page") or widget.get("page") or 1, *box["rect"], state=box.get("state") or "")
            for box in widget.get("boxes") or [] if box.get("rect")]


def place(fields: list[dict], widget_list: list[dict], text: dict | None) -> dict | None:
    """Lay the fields over the printed page, in place: reorder them in printed order and give each ``section_id``,
    ``section_path``, ``source_row``, ``source_width`` and ``label_as_printed`` (radio choices: each option's
    ``label_as_printed``). Returns ``{"structure", "section_paths", "header", "blocks", "footer", ...}``, or None
    when there is no printed text or a box has no position: the caller keeps the page grouping. ``row_questions``
    (the line over each row of check boxes), ``proper`` (names to keep capitalized) and ``boxes`` (each field's
    rectangles) are for the adapter's row grouping."""
    if not text or not text.get("runs"):
        return None
    by_name = {w["name"]: w for w in widget_list}
    boxes = {f["id"]: _boxes(by_name.get(f.get("pdf_field_name"), {})) for f in fields}
    if not fields or any(not b for b in boxes.values()):
        return None
    runs, heights = text["runs"], text.get("heights") or {}
    pages = _lines(runs)
    body = _body_size(runs)
    headings, level = _headings(pages, body, heights)
    heading_ids = {id(line) for line in headings}
    proper = _proper_words(pages)

    # Rows: a box whose middle falls inside a row's first box is on that row; rows numbered per page, top first.
    all_boxes = [(fid, box) for fid, found in boxes.items() for box in found]
    rows: dict[int, list[Box]] = {}
    row_of: dict[int, int] = {}
    for _, box in sorted(all_boxes, key=lambda item: (item[1].page, -item[1].y1, item[1].x0)):
        page_rows = rows.setdefault(box.page, [])
        middle = (box.y0 + box.y1) / 2
        for number, first in enumerate(page_rows, 1):
            if first.y0 - 1 <= middle <= first.y1 + 1:
                row_of[id(box)] = number
                break
        else:
            page_rows.append(box)
            row_of[id(box)] = len(page_rows)
    row_boxes: dict[tuple[int, int], list[Box]] = {}
    for _, box in all_boxes:
        row_boxes.setdefault((box.page, row_of[id(box)]), []).append(box)

    def on_a_box_row(line: Line) -> bool:
        return any(b.y0 - 2 <= line.y <= b.y1 + 2 for _, b in all_boxes if b.page == line.page)

    def line_above(box: Box, top: float | None = None) -> Line | None:
        top = box.y1 if top is None else top
        near = [line for line in pages.get(box.page, []) if top - 2 < line.y <= top + _ABOVE
                and id(line) not in heading_ids and not on_a_box_row(line)]
        return min(near, key=lambda line: line.y) if near else None

    def right_words(box: Box) -> list[Run]:
        row = row_boxes[(box.page, row_of[id(box)])]
        stop = min([b.x0 for b in row if b.x0 > box.x1 - 1], default=10 ** 6)
        span = max(box.y1 - box.y0, 6)
        return [run for line in pages.get(box.page, []) for run in line.runs
                if abs(run.y - box.y0) <= span and box.x1 - 1 <= run.x < stop]

    content_width = {}
    for page in {b.page for _, b in all_boxes}:
        on_page = [b for _, b in all_boxes if b.page == page]
        content_width[page] = (max(b.x1 for b in on_page) - min(b.x0 for b in on_page)) or 1.0

    # Labels and choice words, top of the page first (a table's later rows take the column heading over them).
    fields.sort(key=lambda f: (boxes[f["id"]][0].page, -boxes[f["id"]][0].y1, boxes[f["id"]][0].x0))
    above_label: dict[int, tuple[Box, str]] = {}
    headed: set[int] = set()  # boxes whose label is printed over them: a column heading a later row may share
    for f in fields:
        first = boxes[f["id"]][0]
        f["_order"] = (first.page, row_of[id(first)], first.x0)
        f["source_row"] = row_of[id(first)]
        kind = by_name[f["pdf_field_name"]]["kind"]
        if kind in ("checkbox", "radio"):
            words_by_box = []
            for box in boxes[f["id"]]:
                words = right_words(box)
                for run in words:
                    run.used = True
                words_by_box.append((box, printed_words(words)))
            if kind == "checkbox" and words_by_box[0][1]:
                f["label_as_printed"] = label_case(words_by_box[0][1], proper)
                if starred(right_words(boxes[f["id"]][0])):
                    f["printed_required"] = True
            if kind == "radio":
                printed = {box.state: words for box, words in words_by_box if words}
                for option in f.get("options") or []:
                    if printed.get(option["label"]):
                        option["label_as_printed"] = printed[option["label"]]
                question = line_above(first, max(b.y1 for b in boxes[f["id"]]))
                if question and question.x <= first.x0 + 4:
                    for run in question.runs:
                        run.used = True
                    f["label_as_printed"] = label_case(printed_words(question.runs), proper)
                    if starred(question.runs):
                        f["printed_required"] = True
            continue
        f["source_width"] = round((first.x1 - first.x0) / content_width[first.page], 2)
        # The label: the nearest printed words on the box's own line to its left, else the words directly above
        # it, else (a table's later rows) the column heading printed over the box above. A label printed beside
        # one box never passes to a box on another line (#382: "Full Name:" named the bicycle boxes below it).
        row = row_boxes[(first.page, row_of[id(first)])]
        start = max([b.x1 for b in row if b.x1 <= first.x0 + 1], default=0)
        left = [run for line in pages.get(first.page, []) for run in line.runs
                if first.y0 - 2 <= run.y <= first.y1 + 2 and start - 1 <= run.x < first.x0 and not run.used]
        line = line_above(first)
        above = [run for run in line.runs if first.x0 - 4 <= run.x < first.x1 - 2] if line else []
        if left or above:
            for run in left or above:
                run.used = True
            above_label[id(first)] = (first, printed_words(left or above))
            if starred(left or above):
                f["printed_required"] = True
            if not left:
                headed.add(id(first))
        else:
            column = [(box, words) for box, words in above_label.values() if id(box) in headed
                      and box.page == first.page and abs(box.x0 - first.x0) <= 3 and abs(box.x1 - first.x1) <= 3
                      and box.y0 > first.y1]
            if column:
                above_label[id(first)] = (first, min(column, key=lambda item: item[0].y0)[1])
                headed.add(id(first))
        if id(first) in above_label and above_label[id(first)][1]:
            f["label_as_printed"] = label_case(above_label[id(first)][1], proper)

    # Questions over a row of check boxes (each its own field): the adapter groups the row into one question.
    row_questions = {}
    for (page, number), found in row_boxes.items():
        top = max(b.y1 for b in found)
        question = line_above(found[0], top)
        tick_boxes = [b for b in found if b.x1 - b.x0 <= 16 and b.y1 - b.y0 <= 16]
        if len(tick_boxes) >= 2 and question and question.x <= min(b.x0 for b in found) + 4 \
                and not any(run.used for run in question.runs):
            row_questions[(page, number)] = question

    # Sections: each box under the nearest heading above it (a heading on an earlier page carries over).
    ordered_headings = sorted(headings, key=lambda line: (line.page, -line.y))
    structure, nodes, paths = [], {}, []
    page_ids = {}
    for page in sorted(heights or {b.page for _, b in all_boxes}):
        page_ids[page] = f"Page {page}"
    fields.sort(key=lambda f: f["_order"])
    for f in fields:
        first = boxes[f["id"]][0]
        above = [line for line in ordered_headings if (line.page, -line.y) < (first.page, -first.y1)]
        page_id = page_ids.get(first.page, f"Page {first.page}")
        if above:
            heading = above[-1]
            key = (first.page, id(heading))
            if key not in nodes:
                title = _heading_title(heading)
                node_id = f"{page_id}/{title}"
                if any(node["id"] == node_id for node in nodes.values()):
                    node_id = f"{node_id} ({len(nodes) + 1})"
                nodes[key] = {"id": node_id, "tag": "section", "label": title, "layout": [], "parent_id": page_id,
                              "has_condition": False, "_heading": heading}
            f["section_id"] = nodes[key]["id"]
            f["section_path"] = nodes[key]["id"]
        else:
            f["section_path"] = page_id
        if f["section_path"] not in paths:
            paths.append(f["section_path"])
        f.pop("_order", None)
    used_pages = sorted({int(p.split("/")[0].split()[-1]) for p in paths})
    for page in used_pages:
        structure.append({"id": page_ids[page], "tag": "page", "label": page_ids[page], "layout": [], "parent_id": None,
                          "has_condition": False})
        structure.extend({k: v for k, v in node.items() if k != "_heading"} for (p, _), node in nodes.items() if p == page)

    # Section text: lines under a heading that are nobody's label, joined into paragraphs.
    blocks = []
    told: set[int] = set()  # the lines a section's text keeps
    for (page, _), node in nodes.items():
        heading = node["_heading"]
        if heading.page != page:
            continue
        below = [line for line in pages.get(page, []) if line.y < heading.y]
        following = [line for line in ordered_headings if line.page == page and line.y < heading.y]
        floor = max((line.y for line in following), default=-1)
        paragraph, last = [], None
        for line in below:
            if line.y <= floor or _in_foot(line, heights):
                break
            free = [run for run in line.runs if not run.used]
            if (not free or len(free) < len(line.runs) or on_a_box_row(line) or _BLANKS_RE.search(line.text)
                    or id(line) in heading_ids or any(line is q for q in row_questions.values())):
                if paragraph:
                    blocks.append({"section": node["id"], "title": node["label"], "text": " ".join(paragraph)})
                    paragraph = []
                last = None
                continue
            if last is not None and last.y - line.y > line.size * 1.8:
                blocks.append({"section": node["id"], "title": node["label"], "text": " ".join(paragraph)})
                paragraph = []
            paragraph.append(line.text)
            told.add(id(line))
            last = line
        if paragraph:
            blocks.append({"section": node["id"], "title": node["label"], "text": " ".join(paragraph)})

    header, footer = _header(pages, headings, level, body, all_boxes), _footer(pages, heights)
    contacts = _foot_contacts(pages, heights)
    told |= {id(node["_heading"]) for node in nodes.values()} | {id(line) for line in row_questions.values()}
    asked = [str(f.get(key) or "") for f in fields for key in ("label", "label_as_printed")]
    return {"structure": structure, "section_paths": paths, "header": header,
            "left_out": _left_out(pages, heights, told, header, footer, contacts, asked),
            "blocks": blocks, "footer": footer, "foot_contacts": contacts,
            "office_use": _office_use(pages, heights), "row_questions": row_questions,
            "proper": proper, "boxes": boxes}


def _header(pages, headings, level, body, all_boxes) -> dict:
    """Page 1's printed heading, above its first section heading and first box: the organization (the largest line),
    the form's title (the next large bold line), the tagline under the organization and the time it states."""
    first = pages.get(1) or []
    floor = max([line.y for line in headings if line.page == 1] + [b.y1 for _, b in all_boxes if b.page == 1], default=0)
    top = [line for line in first if line.y > floor]
    if not top:
        return {}
    big = sorted([line for line in top if line.bold and line.size > max(level, body * 1.1)], key=lambda line: -line.size)
    head = {}
    if len(big) >= 2:
        head["organization"], head["label"] = big[0].text, big[1].text
        organization = big[0]
        under = [line for line in top if line.y < organization.y and organization.y - line.y <= organization.size * 2.5
                 and not line.bold and len(line.text.split()) >= 4]
        if under:
            head["tagline"] = under[0].text
    elif big:
        head["label"] = big[0].text
    for line in top:
        found = _TIME_RE.search(line.text)
        if found:
            head["time"] = found.group(0)
            break
    return head


CONTACT_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\(?\b\d{3}\)?[\s.-]?\d{3}[\s.-]\d{4}\b")


def _office_use(pages, heights) -> dict | None:
    """The office-use strip the page prints ("For office use Received ____ Background check ____"): its words and the
    parts staff fill in, or None. It has no fillable box, so no question reads it; the plan names it as left out
    (plan-format, changes_from_source: "the office-use strip is removed"), never silently (issue 474)."""
    for _, lines in sorted(pages.items()):
        for line in lines:
            found = _OFFICE_RE.match(line.text)
            if found and not _in_foot(line, heights):
                rest = line.text[found.end():]
                parts = [p.strip(" :.-") for p in _BLANKS_RE.split(rest) if p.strip(" :.-")]
                return {"text": line.text.strip(), "parts": parts}
    return None


# Why a printed line is not on the online form, by what it says; the first that fits
_FILL_IN_RE = re.compile(r"\b(?:fill (?:in|out)|print clearly|please print|type or print|(?:black|blue) (?:or \w+ )?ink|block letters|"
                         r"use (?:a )?pen)\b", re.I)
_STARRED_RE = re.compile(r"\*.*\brequired\b|\brequired\b.*\*|\basterisk", re.I)
_ADDRESS_RE = re.compile(r"\b\d{1,6}\s+(?:[A-Z][\w.'-]*\s+){1,4}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct|"
                         r"Place|Pl|Square|Sq|Highway|Hwy|Parkway|Pkwy)\b|\bP\.?\s?O\.?\s+Box\s+\d", re.I)


# The words that only lead to a contact ("Questions? Call us at"): with the contact kept, they say nothing more
_CONTACT_LEAD_RE = re.compile(r"\b(?:questions?|e-?mail|phone|telephone|tel|fax|call|contact|write|us|to|at|or|and)\b", re.I)


def _says_more(part: str, contacts: list[str], kept: set) -> bool:
    """Whether a text that holds a kept contact says anything besides it ("Send appeals within 30 days to help@example.org"):
    the contact is on the form, the rest of the line is not (issue 664)."""
    for words in sorted([*contacts, *kept], key=len, reverse=True):
        part = part.replace(words, " ")
    return len(re.findall(r"[^\W\d_]", _CONTACT_LEAD_RE.sub(" ", part))) >= 3


def _why_left_out(text: str, top: bool, foot: bool, asked: list[str]) -> str:
    blank = _BLANKS_RE.search(text)
    if blank:
        label = _clean(_BLANKS_RE.split(text)[0]).rstrip(" :").casefold()
        if top or any(label and label in a.casefold() for a in asked):
            return "it repeats at the top of a later page, so loose sheets stay together, what the form already asks; the online form is one record"
        return "a line to write on with no box to fill in, so nothing on the form asks it: say so if it should be a question"
    if _STARRED_RE.search(text):
        return "it explains the paper form; the online form marks its own required questions"
    if _FILL_IN_RE.search(text):
        return "it tells how to fill in the paper form"
    if _ADDRESS_RE.search(text):
        return f"the organization's address in the page's {'foot' if foot else 'heading'}, which the form's header and footer do not show: say so to have it in the footer"
    if foot:
        return "a line at the foot of the paper page"
    if top:
        return "the running heading of a later page of the paper"
    return "printed text that is no question's label and no section's text: say where it should go to keep it"


def _left_out(pages, heights, told: set, header: dict, footer: str | None, contacts: list[str], asked: list[str]) -> list[dict]:
    """Every printed text nothing above took: [{"page", "text", "reason"}], in printed order. A visible text is kept on the
    form or named here with why it is not, never dropped without a word (issue 652)."""
    kept = {str(v) for v in header.values()} | {p for p in _SEPARATOR_RE.split(footer or "") if p}
    out, seen = [], set()
    for page, lines in sorted(pages.items()):
        heads = [line.y for line in lines if id(line) in told]
        for line in lines:
            foot = _in_foot(line, heights)
            if id(line) in told or _OFFICE_RE.match(line.text) and not foot:
                continue
            free = [run for run in line.runs if not run.used]
            text = _clean(" ".join(run.text for run in sorted(free, key=lambda r: r.x)))
            if foot:
                text = _PAGE_OF_RE.sub("", text)
            for part in _SEPARATOR_RE.split(text) if foot else re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
                if header.get("time"):
                    part = part.replace(header["time"], "")
                part = part.strip(" .") if part.strip(" .") in kept else part.strip()
                if part in kept or any(c in part for c in contacts) and not _says_more(part, contacts, kept):
                    continue
                if len(re.findall(r"[^\W\d_]", part)) < 3 or part.casefold() in seen:  # a stray mark, or said already
                    continue
                seen.add(part.casefold())
                top = page > 1 and not foot and (not heads or line.y > max(heads))
                out.append({"page": page, "text": part, "reason": _why_left_out(part, top, foot, asked)})
    return out


def _foot_contacts(pages, heights) -> list[str]:
    """Each email and phone number the pages print in their foot, once, in page order (issue 472: the footer shared by
    every page kept the phone and lost the email printed on page 1 only). The form's contact for the confirmation."""
    found: list[str] = []
    for _, lines in sorted(pages.items()):
        for line in lines:
            if _in_foot(line, heights):
                found += [c for c in CONTACT_RE.findall(line.text) if c not in found]
    return found


def _footer(pages, heights) -> str | None:
    """The line at the foot of every page, when the pages print the same start and differ only at the end (an email
    on one, a web address on the other, "Page 1 of 2"): the shared parts, separator by separator."""
    if len(pages) < 2:
        return None
    feet = []
    for page, lines in sorted(pages.items()):
        foot = [line for line in lines if _in_foot(line, heights)]
        if not foot:
            return None
        feet.append(_PAGE_OF_RE.sub("", " ".join(line.text for line in foot)).strip())
    parts = [_SEPARATOR_RE.split(text) for text in feet]
    shared = []
    for group in zip(*parts):
        if len(set(group)) != 1:
            break
        shared.append(group[0])
    separator = _SEPARATOR_RE.search(feet[0])
    text = (separator.group(0) if separator else " ").join(shared).strip()
    return text if len(text) >= 8 else None
