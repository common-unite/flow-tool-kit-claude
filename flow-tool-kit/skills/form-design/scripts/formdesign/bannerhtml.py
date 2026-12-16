"""The kit's Banner written out as plain markup, for a chat canvas.

A Design canvas swaps one of its own picture files in only where an artboard names it as an `<img src>` (or `poster`,
`href` or a css `url()`). A path passed as a component's property, `<x-import image="...">`, is left as it is, and the
frame that draws the artboard has no such file: a broken image. In chat every picture is a canvas file, so the banner is
written with the kit's own classes and a plain `<img src>` for the photo and the logo. The look is the kit's stylesheet,
and a test compares this markup with what the kit's Banner draws. It works with any installed version of the kit.

Claude Code's pictures are uploads, whose urls work anywhere, so there the component is drawn. A logo that is not on the form
is drawn by neither: in both modes its place is marked (`logo_place`), which the kit's Banner cannot do.
"""
from __future__ import annotations

import re

from .nodes import BRAND, el

LAYOUTS, HEIGHTS, SHAPES = ("overlay", "split", "compact"), ("small", "medium", "large"), ("square", "circle", "none")
DEFAULT_SHAPE = {"overlay": "square", "split": "circle", "compact": "circle"}
HOST = {"header": "ftk-banner-host-header", "singleCardHeader": "ftk-banner-host-header ftk-banner-host-single"}
SCRIM_PERCENT = 72
LIGHT_TEXT, DARK_TEXT = "#ffffff", "#1f2a1a"


def _dark(color: str) -> bool:
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", color):
        return False
    r, g, b = (int(color[-6:][i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b < 150


def _style(p: dict) -> str | None:
    def color(value):
        return "{{brand}}" if value is BRAND else value
    out = []
    if p.get("backgroundColor"):
        out.append(f"--ftk-banner-background: {color(p['backgroundColor'])}")
    if p.get("scrimColor"):
        out.append(f"--ftk-banner-scrim: color-mix(in srgb, {color(p['scrimColor'])} {SCRIM_PERCENT}%, transparent)")
    if p.get("tagColor"):
        out += [f"--ftk-banner-tag-background: {p['tagColor']}",
                f"--ftk-banner-tag-color: {LIGHT_TEXT if _dark(p['tagColor']) else DARK_TEXT}"]
    return "; ".join(out) or None


PLACE = "background: #ffffff; border: 2px dashed #353535; color: #353535; font-size: 13px; padding: 0; box-shadow: none"


def banner(p: dict, title: str, subtitle: str | list | None, logo_place: bool = False) -> dict:
    """What FTK.Banner draws for `p` (its props), with the title and the subtitle as text: the title is one paragraph, the
    subtitle one or more (a list: the page's title, then its line; issue 514)."""
    lines = [t for t in (subtitle if isinstance(subtitle, list) else [subtitle]) if t]
    layout = p["layout"] if p.get("layout") in LAYOUTS else "overlay"
    height = p["height"] if p.get("height") in HEIGHTS else "small"
    shape = p["logoShape"] if p.get("logoShape") in SHAPES else DEFAULT_SHAPE[layout]
    image, logo = p.get("image"), p.get("logo")
    tags = [t.strip() for t in re.sub(r"<[^>]*>", "", p.get("tags") or "").split(";") if t.strip()]
    section = ["ftk-banner", f"ftk-banner_{layout}", f"ftk-banner_{height}", f"ftk-banner_{'has' if image else 'no'}-image"]
    if logo or logo_place:
        section.append("ftk-banner_has-logo")
    photo = el("img", {"class": "ftk-banner-image", "src": image, "alt": p.get("imageAlt") or "",
                       "aria-hidden": None if p.get("imageAlt") else "true"}) if image else None
    card = el("div", {"class": f"ftk-banner-logo ftk-banner-logo_{shape}"},
              el("img", {"class": "ftk-banner-logo-image", "src": logo, "alt": p.get("logoAlt") or ""})) if logo else None
    if logo_place:
        card = el("div", {"class": f"ftk-banner-logo ftk-banner-logo_{shape}", "style": PLACE}, "Logo")
    body = el("div", {"class": "ftk-banner-body"},
              el("ul", {"class": "ftk-banner-tags"}, *[el("li", {"class": "ftk-banner-tag"}, t) for t in tags]) if tags else None,
              el("h2", {"class": "ftk-banner-title"}, el("p", {}, title)) if title else None,
              el("div", {"class": "ftk-banner-subtitle"}, *[el("p", {}, t) for t in lines]) if lines else None)
    return el("div", {"class": "ftk-banner-host " + HOST.get(p.get("placement"), "ftk-banner-host-bleed")},
              el("div", {"class": "ftk-banner-frame"},
                 el("section", {"class": " ".join(section), "style": _style(p)},
                    el("div", {"class": "ftk-banner-media"}, photo), body, card)))
