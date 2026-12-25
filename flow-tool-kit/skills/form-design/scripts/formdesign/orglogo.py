"""Where the org's default logo will stand (#261).

A form with no logo of its own shows its org's default logo, when the org has one: the package's Logo field takes it. Nothing is read from
the org for a drawing, so the board of notes for the builder says it (issue 769: it was a dashed line under the banner), with the place the
package puts a logo: at the right of Overlay, in the middle of Split (at its right with no photo), at the left of Compact. A form whose own
logo is drawn and not in the org yet shows the org's until it is, and the line says that.
"""
from __future__ import annotations

import brandlook

PLACES = {"overlay": "at the right", "split": "in the middle", "compact": "at the left"}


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


def _first(node) -> str | None:
    if not isinstance(node, dict):
        return None
    return _layout(node) or next((found for child in node.get("c") or [] if (found := _first(child))), None)


def line(plan: dict, boards: list) -> str | None:
    """The line about the org's logo, for the banner these boards draw; None when the form's own logo is there or no banner is drawn."""
    layout = next((found for board in boards if (found := _first(board["tree"]))), None)
    return brandlook.logo_place(plan, PLACES.get(layout, PLACES["overlay"])) if layout and brandlook.org_logo(plan) else None
