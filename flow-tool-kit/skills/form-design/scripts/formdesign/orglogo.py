"""Where the org's default logo will stand on the canvas (#261).

A form with no logo of its own shows its org's default logo, when the org has one: the package's Logo field takes it. Nothing is
read from the org for a drawing, so the canvas says it instead, in a line of its own right below the banner, on the side where
the package puts a logo: at the right of Overlay, in the middle of Split (at its right with no photo), at the left of Compact. It
is never over the banner, where a long title would be under it. A form whose own logo is drawn and not in the org yet shows the
org's until it is, and the line says that.
"""
from __future__ import annotations

import functools

import brandlook

from .nodes import el, esc, raw

PLACES = {"overlay": ("at the right", "right"), "split": ("in the middle", "center"), "compact": ("at the left", "left")}
LOOK = ("display: inline-block; padding: 4px 10px; border: 2px dashed #353535; border-radius: 8px; background: #ffffff; color: #353535; "
        "font-size: 12px; line-height: 1.3")
HEIGHT, CAP = 44, 8000  # what the line adds to a board, and the tallest one the canvas takes (boards.CAP)


def _layout(node) -> str | None:
    """The layout of a banner, drawn either way; None for anything else. A Split with no photo has its logo where Overlay has."""
    if not isinstance(node, dict):
        return None
    props = node.get("p") or {}
    if node.get("t") == "FTK.Banner":
        return "overlay" if props.get("layout") == "split" and not props.get("image") else props.get("layout") or "overlay"
    if not str(props.get("class") or "").startswith("ftk-banner-host"):
        return None
    look = str(node)  # drawn as markup only with a picture
    return next((name for name in PLACES if f"ftk-banner_{name}" in look), "overlay")


def place(plan: dict, layout: str) -> dict:
    """The line below a banner, on the logo's side."""
    where, side = PLACES[layout if layout in PLACES else "overlay"]
    return el("div", {"class": "fd-org-logo", "style": f"padding: 6px 40px; text-align: {side}"},
              raw(f'<span style="{LOOK}">{esc(brandlook.logo_place(plan, where))}</span>'))


def _mark(plan: dict, node) -> tuple:
    """(the tree with the line below each banner, how many)."""
    if not isinstance(node, dict) or not isinstance(node.get("c"), list):
        return node, 0
    children, count = [], 0
    for child in node["c"]:
        layout = _layout(child)
        if layout:
            children += [child, place(plan, layout)]
            count += 1
        else:
            child, more = _mark(plan, child)
            children.append(child)
            count += more
    return {**node, "c": children}, count


def marked(draw):
    """`draw(ctx)`, a form's boards, with the place of the org's logo said below each banner."""
    @functools.wraps(draw)
    def form_boards(ctx, *args, **kwargs):
        drawn = draw(ctx, *args, **kwargs)
        if not brandlook.org_logo(ctx.plan):
            return drawn
        out = []
        for board in drawn:
            tree, count = _mark(ctx.plan, board["tree"])
            out.append({**board, "tree": tree, "h": min(board["h"] + HEIGHT * count, CAP)})
        return out
    return form_boards
