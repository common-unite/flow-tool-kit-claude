"""The board "Notes for the builder": everything the canvas says that the built form does not show (issue 769).

A form's own boards show the form as a visitor sees it and nothing else. A rule in words, a sensitive question's mark, which component a
section reuses, a picture that is not in the org yet, the payment step, a question the package cannot ask: each is drawn as a `mark`ed node
where it belongs, and `apart` takes every one of them off the form's boards and puts it on one board after them, under its page, with the
question or section it is about. `strays` finds what is left on a page that a visitor would not see.
"""
from __future__ import annotations

import math
import re

from .nodes import el, esc, raw

TITLE, NAME = "Notes for the builder", "builder"
LEAD = "For whoever builds or reviews this form. Nothing here shows on the form."
WIDTH, CAP, TEXT = 1100, 7800, 20


def mark(text: str, about: str = "", node: dict | None = None, tall: int = 0, **keys) -> dict:
    """A note. `text` alone, or with a `node` that is drawn as it is (`tall`: its height); `about`: the question or section it is about."""
    return {**(node or raw(esc(text))), "note": text, "about": " ".join(str(about or "").split()).rstrip(" :*"), "tall": tall, "whole": node is not None, **keys}


def _split(node: dict) -> tuple[dict | None, list]:
    """(the node without its notes, the notes in the order they were drawn). What held nothing but notes goes with them, a titled section aside."""
    if not isinstance(node, dict) or "c" not in node:
        return node, []
    left, notes = [], []
    for child in node["c"]:
        if isinstance(child, dict) and child.get("note"):
            inside, more = _split(child)
            notes += [inside, *more]
            continue
        child, more = _split(child)
        notes += more
        left += [child] if child is not None else []
    titled = node["t"] == "FTK.Section" and (node.get("p") or {}).get("title")
    if notes and not left and not titled:  # a section's title stands though Flow Tool Kit cannot ask one of its questions yet (issue 769)
        return None, notes
    if notes and len(left) == 1 and node["t"] == "div" and set(node) == {"t", "p", "c"} and not node["p"]:
        return left[0], notes  # a wrapper that was there for the note alone
    return {**node, "c": left}, notes


def lead_of(about: str) -> str:
    """What a note is about, in bold before it."""
    return f"<strong>{esc(about)}{'' if about.endswith(('?', '.', '!')) else ':'}</strong> " if about else ""


def _drawn(note: dict, page) -> dict:
    lead = lead_of(note["about"])
    line = f'<p style="margin: 0; font-size: {TEXT}px; line-height: 1.4">{lead}{esc(note["note"])}</p>'
    if note["whole"]:
        return {**el("div", {"style": "display: flex; flex-direction: column; gap: 8px"}, raw(line), {k: v for k, v in note.items() if k != "note"}), "of": page, "text": note["note"]}
    return {**{k: v for k, v in note.items() if k in ("says", "field")}, **raw(line), "of": page, "text": note["note"]}


def _height(note: dict) -> int:
    return 16 + 28 * math.ceil((len(note["note"]) + len(note["about"]) + 2) / 96) + note["tall"]


def apart(slug: str, style: dict, boards: list, first: list, wrap, source: dict | None = None) -> list:
    """The form's boards with their notes taken off, then the notes' own board, when there is one. `first`: the notes about the whole form;
    `source`: the line that says where the form comes from; `wrap`: how a board's tree gets the form's style."""
    out, groups, seen = [], [("The whole form", None, first)] if first else [], set()
    for board in boards:
        tree, notes = _split(board["tree"])
        out.append({**board, "tree": tree})
        groups += [(board["title"], board.get("page"), notes)] if notes else []
    blocks = []
    for title, page, notes in groups:
        fresh = [n for n in notes if (page, n["about"], n["note"]) not in seen and not seen.add((page, n["about"], n["note"]))]
        if fresh:
            blocks.append((raw(f'<h2 style="margin: 16px 0 0; font-size: 26px; font-weight: 600">{esc(title)}</h2>'), 58))
            blocks += [(_drawn(n, page), _height(n)) for n in fresh]
    if not blocks:
        return out
    parts, room = [[]], 200
    for node, height in blocks:
        if room + height > CAP and parts[-1]:
            parts.append([])
            room = 200
        parts[-1].append((node, height))
        room += height
    for n, part in enumerate(parts, 1):
        height = max(400, math.ceil((200 + sum(h for _, h in part)) / 20) * 20)
        head = [raw(f'<h1 style="margin: 0; font-size: 44px; line-height: 1.1; font-weight: 600">{esc(TITLE)}</h1>'),
                raw(f'<p style="margin: 0; font-size: {TEXT}px">{esc(LEAD)}</p>'), source if n == 1 else None]
        tree = el("div", {"style": f"width: {WIDTH}px; min-height: {height}px; box-sizing: border-box; padding: 48px; display: flex; flex-direction: column; gap: 14px; "
                                   f"background: #EEF3F8; color: #2E2E2E; font-family: {style['font_css']}"}, head, [node for node, _ in part])
        out.append({"name": f"{slug}-{NAME}{'' if n == 1 else f'-part{n}'}.dc.html", "title": TITLE + (f" (part {n} of {len(parts)})" if len(parts) > 1 else ""),
                    "w": WIDTH, "h": height, "tree": wrap(tree), "builder": True})
    return out


def of_page(boards: list, page: int) -> list:
    """The notes about one page, as they are on the notes' board."""
    return [n for b in boards if b.get("builder") for n in _walk(b["tree"]) if n.get("of") == page]


def _walk(node):
    if isinstance(node, dict):
        yield node
        for child in node.get("c") or []:
            yield from _walk(child)


def strays(board: dict) -> list[str]:
    """What a form's own board holds that a visitor would not see: a node of the review, or words beside the form's card."""
    out = []
    for node in _walk(board["tree"]):
        kind = str((node.get("p") or {}).get("class") or "")
        if node.get("note") or kind.startswith("fd-") or 'class="fd-' in str(node.get("raw") or "") or node.get("suggestion") or node.get("early"):
            out.append(str(node.get("note") or kind or node.get("raw") or node.get("suggestion") or node.get("early"))[:120])
        elif node.get("place") and (words := re.sub(r"<[^>]+>", " ", str(node.get("raw") or "")).strip()):
            out.append(f"{node['place']}: {words}"[:120])  # the place of a flow or a component says nothing: its section's title is its header (issue 769)
    frame = board["tree"]["c"][0] if board["tree"].get("t") == "FTK.FormStyle" else board["tree"]
    return out + [str(x.get("raw") or x.get("t"))[:120] for x in frame.get("c") or [] if "raw" in x]
