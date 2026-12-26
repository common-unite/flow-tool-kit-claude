"""Whether the drawn boards show each change the person asked for (issue 754).

A reply said a change was made while the board drew the form as it was before. Each row of ``plan["asked"]`` (askedfor.py) is found on the boards
as they are written, and the drawing stops, or the reply is not READY, for one that is not there. The row's own value is what is looked for, never the
plan's: a rule that wrote over it is what this catches.

    kept = asboard.expected(plan, boards)     # where each asked thing is drawn, from the boards' trees
    asboard.missing(folder, kept)             # one line for each that the files do not show
    asboard.unseen(folder, kept)              # one line for each the canvas has no way to show
    asboard.keep(out, kept)                   # for reply_check.py, which reads the files again

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import html
import json
import pathlib
import re
from html.parser import HTMLParser

from . import askedfor, planrules, progress
from . import boards as boards_of
from .nodes import BRAND, Vals, kebab, to_dc

FILE = "asked.json"
NAMES = {"widths": "its width", "control": "its control", "variant": "how its answer is drawn", "required": "whether it is required", "label": "its wording",
         "help": "its help text", "attestation_text": "its statement", "options": "its choices", "order": "the order asked", "Header_Title__c": "its title", "Header_Subtitle__c": "its subtitle",
         "rich_text": "its text", "Section_Frame__c": "its frame", "Show_Header__c": "whether its header shows", "Page_Label__c": "its name",
         "Header_Style__c": "its header's look", "Header_Icon_Name__c": "its icon", "Button_Label__c": "its button", "Description__c": "its description",
         "Details__c": "its text", "placeholder": "its placeholder", "columns": "its columns", "read_only": "whether it is locked", "label_hidden": "whether its label shows",
         "helpTextDisplay": "where its help text shows", "rich_text_collapsed": "whether its text is closed"}
# The control's attribute that says its variant, where it has one
VARIANT = {"Picklist": "variant", "MultiPicklist": "variant", "Checkbox": "variant", "NumberInput": "variant", "FormattedInput": "type", "DateInput": "type"}
SAID_WITH = ("widths", "control", "variant", "required", "read_only", "label_hidden", "columns", "Show_Header__c", "Section_Frame__c", "Header_Style__c")
TITLE_END = re.compile(r"( \(page \d+ of \d+\))?( \(part \d+ of \d+\))?$")  # a board's name is its page's, and which it is (boards.page_boards)
STYLES = ("classic", "classicSpread", "card", "hero", "outlined")  # headings.section
WRITTEN = {("NumberInput", "currency"): "standard", ("DateInput", "standard"): "date"}


def _says(asked, shown, whole: bool = True) -> bool:
    """Whether these words are the asked ones, or hold them (`whole` false). A merge field the form fills in stands for any words."""
    parts = [_plain(x) for x in re.split(r"\{+[^{}]*\}+", str(asked or ""))]
    if not any(parts):  # signs alone, or a merge field alone: the control is compared as it was drawn (_mark)
        one, other = str(asked or "").strip(), html.unescape(str(shown or "")).strip()
        return bool(other) if "{" in one else one == other if whole else one in other
    found = " ?.* ?".join(map(re.escape, parts))
    return bool((re.fullmatch if whole else re.search)(found, _plain(shown)))


def _plain(text) -> str:
    return " ".join(re.findall(r"[^\W_]+", re.sub(r"<[^>]+>", " ", html.unescape(str(text or ""))).casefold()))


# ---- the boards as they are drawn: every kit element of a board in its order, with the elements around it
def _tree(node, around: tuple = (), out: list | None = None, section: str | None = None, markup: list | None = None) -> list:
    """`markup` takes the parts that are plain markup and still show something that can be asked: a marked note, a description, the banner with its picture."""
    out = [] if out is None else out
    if markup is not None and isinstance(node, dict) and not str(node.get("t")).startswith("FTK.") and (node.get("says") or node.get("field")):
        markup.append({"html": " ".join(to_dc(node, Vals()).split()), "says": node.get("says") or [], "field": node.get("field")})
    if isinstance(node, dict) and "t" in node:
        section = node.get("section") or section
        if node["t"].startswith("FTK."):
            said = {kebab(k): None if v is BRAND else json.loads(json.dumps(v, default=str)) for k, v in node["p"].items()}
            own = section if node["t"] == "FTK.Section" and not node["p"].get("accordion") else None
            out.append({"tag": node["t"], "p": said, "field": node.get("field"), "around": around, "section": own, "says": node.get("says") or []})
            around, section = (*around, len(out) - 1), None if own else section
        for child in node["c"]:
            _tree(child, around, out, section, markup)
    return out


def _mark(node: dict) -> str:
    """What tells a control from every other one on its board: all it was drawn with."""
    return hashlib.sha1(json.dumps([node["tag"], node["p"]], sort_keys=True).encode()).hexdigest()[:12]


def _whole(nodes: list) -> str:
    """The same for a whole board: what an ask to take words away is read by, for they have no place of their own."""
    return hashlib.sha1("".join(map(_mark, nodes)).encode()).hexdigest()[:12]


def _at(value, path: list):
    """What stands at the end of a way through a control's properties; None where the way ends."""
    for step in path:
        there = value.get(step) if isinstance(value, dict) else value[step] if isinstance(value, list) and isinstance(step, int) and step < len(value) else None
        if there is None:
            return None
        value = there
    return value


class _Reader(HTMLParser):
    def __init__(self, values: dict):
        super().__init__()
        self.values, self.nodes, self.open, self.markup = values, [], [], ""

    def handle_starttag(self, tag, attrs):
        if tag != "x-import":
            return
        said = {k: self.values.get(v[2:-2]) if (v or "").startswith("{{") and v.endswith("}}") else v for k, v in attrs}
        self.nodes.append({"tag": said.pop("component-from-global-scope", ""), "p": said, "around": tuple(self.open)})
        self.open.append(len(self.nodes) - 1)

    def handle_endtag(self, tag):
        if tag == "x-import" and self.open:
            self.open.pop()


def _reader(text: str) -> _Reader:
    found = re.search(r"return \{ \.\.\.(\{.*\}), brand \};", text)
    reader = _Reader(json.loads(found[1]) if found else {})
    reader.feed(text.split("</x-dc>")[0])
    reader.markup = " ".join(text.split("</x-dc>")[0].split())
    return reader


def read(text: str) -> list:
    """The kit elements of a board's file, each with its properties as the canvas gives them to it."""
    return _reader(text).nodes


# ---- what was asked, and where it is drawn
def _places(boards: list) -> tuple[dict, dict]:
    """({question: [place]}, {section: [place]}) on one form's own boards. A place is [board, element, the row or column in it or None, its mark]."""
    fields, sections = {}, {}
    for board in boards:
        for n, node in enumerate(_tree(board["tree"])):
            here = lambda sub=None: [board["name"], n, sub, _mark(node)]  # noqa: B023, E731
            if node["field"]:
                fields.setdefault(node["field"], []).append(here())
            if node["section"]:
                sections.setdefault(node["section"], []).append(here())
            for n_row, one in enumerate((node["p"].get("rows") if node["tag"] == "FTK.LikertMatrix" else node["p"].get("columns") if node["tag"] == "FTK.Repeater" else None) or []):
                fields.setdefault(("in", one.get("id") or one.get("field")), []).append(here(n_row))  # asked in a row or a column, not as a control of its own
    return fields, sections


def _marked(board: dict) -> list:
    markup: list = []
    _tree(board["tree"], markup=markup)
    return markup


def _page_places(boards: list, page: int, key: str, value) -> list:
    """[board, element or "markup", the way to the words or the markup, its mark, whether they are all it says] of each place that shows this page's words."""
    out = []
    for board in boards:
        here = lambda x: next((s for s in x["says"] if (s["page"], s["key"]) == (page, key)), None)  # noqa: E731
        kit = _tree(board["tree"])
        out += [[board["name"], n, s["path"], _mark(x), s["whole"]] for n, x in enumerate(kit) for s in [here(x)] if s and (_at(x["p"], s["path"]) or value)]
        out += [[board["name"], "markup", x["html"], None, s["whole"]] for x in _marked(board) for s in [here(x)] if s]
        if board.get("page") == page:
            out += [[board["name"], "name", None, None, True]] if key == "Page_Label__c" and value else []
            out += [[board["name"], "gone", None, _whole(kit), True]] if not value else []
    return out


def expected(plan: dict, boards: list, whole: bool = True) -> list[dict]:
    """Each asked row with its place: `at` is [place] of the question, or of each question of a section or section of a page in the order asked. `boards` are this
    form's own. A row with no place, or with two, says why in `lost`: it is a fault, never passed over. `whole`: every section is drawn (a canvas drawn a few
    sections at a time is checked for those it shows)."""
    drawn = [b for b in boards if b.get("page") is not None or b.get("builder")]  # a question only a Table's window asks, or none can, is on the notes' board
    fields, sections = _places(drawn)
    marked = {b["name"]: _marked(b) for b in drawn}
    pages, away, out = planrules.pages(plan), askedfor.off(plan), []
    waiting = {askedfor.section_id(s) for p in pages for s in p.get("sections") or [] if s.get("rich_text") == progress.BUILDING}

    def place(what: str, ident: str) -> tuple[list, str]:
        part = askedfor.find(plan, what, ident)
        if part is None:
            return [], "" if (what, ident) in away or not whole else "it is not on the form"
        if what == "section" and ident in waiting:
            return [], ""
        if what == "field" and planrules.is_address_part(part):  # its row draws the whole address
            section = next(s for p in pages for s in p.get("sections") or [] if any(f is part for f in s.get("fields") or []))
            row = next((f for f in section["fields"] if f.get("control") == "Address" and not planrules.is_address_part(f)), None)
            at = [[*x[:2], boards_of.ADDRESS_PARTS.get(part.get("variant")), x[3]] for x in fields.get(askedfor.field_id(row), [])] if row else []
        else:
            at = (fields.get(ident) or fields.get(("in", part.get("source_id") or part.get("field"))) or []) if what == "field" else sections.get(ident) or []
        return (at, "") if len(at) == 1 else ([], f"it is drawn {len(at)} times" if at else "no board draws it")

    for row in askedfor.rows(plan):
        part = askedfor.find(plan, row["what"], row["id"])
        if (row["what"], row["id"]) in away or part is None and not whole:
            continue
        entry = {**{k: row[k] for k in ("what", "key", "value", "name")}, "at": [], "lost": ""}
        out.append(entry)
        if part is None:
            entry["lost"] = "it is not on the form"
        elif row["key"] != "order" and askedfor.lost(plan, row):
            entry["lost"] = "a rule of the design wrote over it"
        elif row["key"] == "order":
            ids = [i for i in row["value"] if place("field" if row["what"] == "section" else "section", i) != ([], "")]
            found = [place("field" if row["what"] == "section" else "section", i) for i in ids]
            gaps = [_drawn_as_words(plan, i) for i in ids] if row["what"] == "section" else [False for _ in ids]
            entry.update(at=[at[0] for at, _ in found if at], lost=next((why for (at, why), gap in zip(found, gaps) if why and not gap), ""), boards=[b["name"] for b in drawn],
                         in_order=[str((askedfor.find(plan, "field", i) or {}).get("label") or i) for i in ids] if row["what"] == "section" else [])
            home = next(i for i, p in enumerate(pages) if p is part) if row["what"] == "page" else None
            if home is not None and any(b.get("page", home) != home for b in drawn for at in entry["at"] if at[0] == b["name"]):
                entry["lost"] = "a section of it is drawn on another page"
        elif row["what"] == "page":
            n = next(i for i, p in enumerate(pages) if p is part)
            entry["at"] = _page_places(boards, n, row["key"], row["value"])
            if not entry["at"] and row["key"] == "Button_Label__c":
                why = "the last page ends on the form's submit button, whose words are the template's Submit_Button_Label__c"
                entry.update({"lost": why} if row.get("named") else {"waits": f"It is not on the form now: {why}"})
            elif not entry["at"]:
                entry["lost"] = "no board draws it"
        elif row["what"] == "field" and _drawn_as_words(plan, row["id"]):
            notes = [[b["name"], x["html"]] for b in drawn for x in marked[b["name"]] if x["field"] == row["id"]]
            entry.update({"gap": notes[0]} if len(notes) == 1 else {"lost": f"it is drawn {len(notes)} times" if notes else "no board draws it"})
        else:
            entry["at"], entry["lost"] = place(row["what"], row["id"])
            if not entry["at"] and not entry["lost"]:
                out.pop()
                continue
            entry["said"] = _said(plan, row, part)
    return out


def _drawn_as_words(plan: dict, ident: str) -> bool:
    """A question no control of the kit asks is a marked note on the board (boards.gap_card)."""
    field = askedfor.find(plan, "field", ident) or {}
    return field.get("status") == "gap" or bool(field) and not planrules.is_address_part(field) and boards_of.control_node(field) is None


def _said(plan: dict, row: dict, part: dict) -> dict:
    """What the board does with this ask because of another one, or of what it is about: read where the plan is, for the check of the files."""
    if row["what"] == "section":
        show = askedfor.row(plan, "section", row["id"], "Show_Header__c")
        return {"hidden": show["value"] is False or bool(row.get("hidden")) and not part.get("Header_Title__c") if show else bool(row.get("hidden")),
                "titled": bool(part.get("Header_Title__c")), "style": part.get("Header_Style__c"), "divider": part.get("Header_Display__c") == "Divider"}
    section = next((s for p in planrules.pages(plan) for s in p.get("sections") or [] if any(f is part for f in s.get("fields") or [])), {})
    return {"control": part.get("control"), "variant": part.get("variant"), "hides": boards_of.hides_label(section), "type": part.get("field_type")}


def _shows(row: dict, nodes: dict, files: dict) -> bool | None:
    """Whether the files show it. None: the canvas draws no such thing, so there is nothing to see (it is in the design, `askedfor.lost`)."""
    key, value, at = row["key"], row["value"], row["at"]
    if row.get("lost"):
        return False
    if row.get("waits"):
        return None
    if row.get("gap"):  # a question no control asks: its marked note says its words and its control
        there = files.get(row["gap"][0], "").count(row["gap"][1]) == 1
        return there and _says(value, row["gap"][1], whole=False) if key in ("label", "control") or not there else None
    if row["what"] == "page" and key != "order":
        return _page_shows(row, nodes, files)
    if any(board not in nodes or n >= len(nodes[board]) or _mark(nodes[board][n]) != mark for board, n, _, mark in at):
        return False  # another control stands where this one was drawn, or it is not as it was drawn
    if key == "order":
        homes = {(board, next((i for i in nodes[board][n]["around"] if nodes[board][i]["tag"] == "FTK.Section"), None)) for board, n, _, _ in at}
        where = [(row["boards"].index(board), n, sub if isinstance(sub, int) else 0) for board, n, sub, _ in at]
        return where == sorted(where) and (row["what"] == "page" or len({board for board, _ in homes}) == len(homes))  # one box, or its parts on the page's next boards
    board, n, sub, _ = at[0]
    return (_section_shows if row["what"] == "section" else _field_shows)(key, value, nodes[board], n, sub, row["said"])


def _page_shows(row: dict, nodes: dict, files: dict) -> bool:
    """A page's words, in each place that is said to show them (boards.says), and in no other."""
    for board, n, path, mark, whole in row["at"]:
        if n == "gone":
            shows = _whole(nodes.get(board) or []) == mark
        elif n == "name":
            shows = _says(row["value"], TITLE_END.sub("", str(files["canvas.json"].get(board))))
        elif n == "markup":
            shows = board in files and files[board].count(path) == 1 and _says(row["value"], path, whole)
        else:
            shows = n < len(nodes.get(board) or []) and _mark(nodes[board][n]) == mark and _says(row["value"], _at(nodes[board][n]["p"], path), whole)
        if not shows:
            return False
    return bool(row["at"])


def _section_shows(key: str, value, nodes: list, n: int, _, said: dict) -> bool | None:
    shown = nodes[n]["p"]
    inside = [x for x in nodes if n in x["around"]]
    if key in ("Header_Title__c", "Header_Subtitle__c"):
        if said["hidden"]:
            return True  # asked before the header was hidden: it is kept, and shows with it
        if key == "Header_Subtitle__c" and value and not said["titled"]:  # a box with no title: its subtitle is its text (placing.asked_headers)
            return any(_says(value, x["p"].get("html"), whole=False) for x in inside if x["tag"] == "FTK.RichText")
        return _says(value, shown.get(key.split("_")[1].lower()))
    if key == "Show_Header__c":
        return bool(shown.get("title")) == (value is not False) if said["titled"] else None
    if key == "Section_Frame__c":
        return None if value is None else shown.get("frame") in ({value, "box"} if value == "clean" and said["style"] == "outlined" else {value})
    if key == "Header_Style__c":
        return None if value is None or said["divider"] or not shown.get("title") else shown.get("header-style") == (value if value in STYLES else "classic")
    if key == "Header_Icon_Name__c":
        return (not value or None) if not shown.get("icon") else shown["icon"] == value
    if key == "rich_text":
        texts = [x["p"].get("html") for x in inside if x["tag"] == "FTK.RichText"]
        return any(_says(value, t, whole=False) for t in texts) if value else not texts
    if key == "rich_text_collapsed":
        return any(x["p"].get("accordion") for x in inside) == bool(value)
    return None


def _field_shows(key: str, value, nodes: list, n: int, sub, said: dict) -> bool | None:
    here = nodes[n]
    shown, control = here["p"], here["tag"].removeprefix("FTK.")
    if sub is not None or control in ("LikertMatrix", "Repeater") and said["control"] != "Repeater":
        return _part_shows(key, value, shown, control, sub)
    column = next((nodes[i] for i in reversed(here["around"]) if nodes[i]["tag"] == "FTK.Column"), None)
    amounts = said["variant"] == "presetamounts" and control in ("NumberInput", "Picklist")  # joined buttons, whichever draws them
    if key == "widths":
        return None if value is None else column is not None and [column["p"].get(k) for k in ("large", "medium", "small")] == list(value)
    if key == "control":
        return None if value is None else control == value or amounts and value == "NumberInput"
    if key == "variant":
        if value is None or control not in VARIANT or control == "DateInput" and said["type"] in ("Time", "DateTime"):
            return None
        return amounts and value == "presetamounts" or (shown.get(VARIANT[control]) or "standard") == WRITTEN.get((control, value), value)
    if key in ("required", "read_only"):
        return bool(shown.get(key.replace("_", "-"))) == bool(value)
    if key == "label":
        return _plain(shown.get("label")) == _plain(value)
    if key == "attestation_text":
        return _plain(shown.get("attestation-text")) == _plain(boards_of.statement_words(value)) if value else None
    if key == "label_hidden":
        forced = said["hides"] or control == "Address" or shown.get("variant") == "attestation"
        return bool(shown.get("label-hidden")) if value else None if forced else not shown.get("label-hidden")
    if key == "help":
        if shown.get("variant") == "attestation":  # its statement, unless it has one of its own
            return True if _plain(shown.get("attestation-text")) == _plain(value) else None
        return _plain(shown.get("help-text")) == _plain(value)
    if key == "helpTextDisplay":
        return shown.get("help-text-display") == value if value and shown.get("help-text") else None
    if key == "placeholder":
        hints = [shown[k] for k in ("placeholder", "lookup-placeholder", "custom-placeholder") if shown.get(k)]
        return any(_plain(h) == _plain(value) for h in hints) if value and hints else None
    if key == "columns":
        return shown["columns"] == boards_of.kit_columns(value) if value is not None and "columns" in shown else None
    if key == "options":
        got = shown.get("options")
        return [_plain(x) for x in askedfor.labels(got)] == [_plain(x) for x in askedfor.labels(value)] if isinstance(got, list) else None
    return None


def _part_shows(key: str, value, shown: dict, control: str, sub) -> bool | None:
    """A question asked as a row of a matrix, a column of repeating rows, or a part of an address."""
    if control == "Address":
        if key == "required":  # its tag marks the whole address: a part asked the other way is one the canvas cannot show (issue 798)
            return True if bool(shown.get("required")) == bool(value) else None
        words = (shown.get("labels" if key == "label" else "placeholders") or {}).get(sub) if key in ("label", "placeholder") else None
        return _plain(words) == _plain(value) if words else None
    one = shown["rows" if control == "LikertMatrix" else "columns"][sub]
    if key == "label":
        return _plain(one.get("label")) == _plain(value)
    if key == "required" and (control == "LikertMatrix" or shown.get("layout") != "table"):  # a table shows no required mark in its columns
        return bool(one.get("required")) == bool(value)
    if key == "options" and one.get("options"):
        return [_plain(x) for x in one["options"]] == [_plain(x) for x in askedfor.labels(value)]
    return list(one["widths"]) == list(value) if key == "widths" and value and one.get("widths") else None


def _judged(project: pathlib.Path, kept: list) -> list[tuple[dict, bool | None]]:
    names = dict.fromkeys(name for row in kept for name in [*(x[0] for x in row["at"]), *(row.get("boards") or [])])
    read_ = {name: _reader((project / name).read_text(encoding="utf-8")) for name in names if (project / name).is_file()}
    canvas = project / "canvas.json"
    named = (json.loads(canvas.read_text(encoding="utf-8")).get("boards") or {}) if canvas.is_file() else {}
    files = {**{name: r.markup for name, r in read_.items()}, "canvas.json": {name: board.get("title") for name, board in named.items()}}
    return [(row, _shows(row, {name: r.nodes for name, r in read_.items()}, files)) for row in kept]


def missing(project: pathlib.Path, kept: list) -> list[str]:
    """One line for each asked thing the board files do not show, or that has no place on them to be read."""
    return [said(row) for row, shows in _judged(project, kept) if shows is False]


def unseen(project: pathlib.Path, kept: list) -> list[str]:
    """One line for each asked thing the canvas has no way to show, or that waits because the form has no place for it now."""
    return [f"{said(row)}. " + (f"{row['waits']}: say so, never that it is on the form." if row.get("waits") else "It is in the design: say it is set, never that the canvas shows it.")
            for row in not_shown(project, kept)]


def not_shown(project: pathlib.Path, kept: list) -> list[dict]:
    return [row for row, shows in _judged(project, kept) if shows is None and row["value"] not in (None, "", False)]


def said(row: dict) -> str:
    what = NAMES.get(row["key"], row["key"])
    why = f" ({row['lost']})" if row.get("lost") else ""
    if row["key"] == "order":
        asked = f"the order asked ({', '.join(row['in_order'])})" if row.get("in_order") else "the order asked"
        return f"{row['name']}: {asked}, in one section{why}" if row["what"] == "section" else f"{row['name']}: {asked}{why}"
    # The person's own words are never printed: the edit has them, and one can hold what nobody else should read
    return f"{row['name']}: {what}" + (f", asked as {json.dumps(row['value'])}" if row["key"] in SAID_WITH else "") + why


def keep(out: pathlib.Path, kept: list) -> None:
    path = out / FILE
    if kept:
        path.write_text(json.dumps(kept, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        path.unlink(missing_ok=True)


def left(out: pathlib.Path) -> list[str]:
    """For reply_check.py: what the last draw was asked for and its files do not show now."""
    path = out / FILE
    return missing(out / "project", json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else []
