"""The plan's colours measured against WCAG AA where the form draws them, before anything is drawn.

`problems(plan)` returns (errors, warnings). Each pair is a text colour on the colour behind it, as the package draws
it: the button text on the brand, links in the brand on the card, headings, field labels and typed values, and the
banner's white text on its fill or scrim. A page, section, divider or address heading is measured by the shared lib's
headings.py, in its own header style: under the limit it is an error, whatever its size. Body text and buttons need 4.5:1 and fall short as an error; large text
(headings, the banner title) needs 3:1 and falls short as a warning. Each message gives the measured ratio and the
nearest shade of the plan's own colour that passes. The arithmetic is the shared lib's contrast.py, the same brand-kit
uses to darken a brand colour.
"""
from __future__ import annotations

import pathlib
import sys

from . import built, planrules, tokens

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import contrast  # noqa: E402  one copy for every skill (shared lib)

WHITE = "#ffffff"
SCRIM = "#474747"
BODY, LARGE = "body", "large"
NEED = {BODY: contrast.BODY_TEXT, LARGE: contrast.LARGE_TEXT}


def pairs(plan: dict) -> list[dict]:
    """Every text colour on its background the plan sets: {use, text, on, size, change}, where change names the plan
    colour a fix should move (text or on)."""
    s = planrules.style(plan)
    # The Style Editor values as normalize writes them into styleTokens: the run's defaults, then the plan's own
    fs = {"Brand": s["brand"], "Field labels": tokens.FIELD_LABELS, "Input text": "#181818", **s["form_style"]}
    brand, card = fs["Brand"], fs.get("Card background") or WHITE
    out = [
        {"use": "button text (Brand text) on the brand: buttons, checked boxes and selected options", "size": BODY,
         "text": ("form_style Brand text", fs.get("Brand text") or WHITE), "on": ("style.brand", brand), "change": "on"},
        {"use": "links in the brand on the card", "size": BODY,
         "text": ("style.brand", brand), "on": ("form_style Card background", card), "change": "text"},
        {"use": "headings (style.heading_color) on the card", "size": LARGE,
         "text": ("style.heading_color", s["heading_color"]), "on": ("form_style Card background", card), "change": "text"},
        {"use": "field labels on the card", "size": BODY,
         "text": ("form_style Field labels", fs["Field labels"]), "on": ("form_style Card background", card), "change": "text"},
        {"use": "typed answers on the input", "size": BODY,
         "text": ("form_style Input text", fs["Input text"]), "on": ("form_style Input background", fs.get("Input background") or WHITE),
         "change": "text"},
    ]
    banner = {**(plan.get("banner") or {}), **((plan.get("template") or {}).get("banner") or {})}
    own = built.banner(plan)  # a scrim of its own only in a header component the plan names; else the package's
    layout = banner.get("layout") or banner.get("shape") or planrules.banner_layout(plan)
    if layout in ("overlay", "split", "hero"):
        photo = layout != "split" and banner.get("image", True) is not False
        if photo:
            # The package's own scrim is black at 72 percent: over a white photo, the lightest there is, #474747
            behind = ("template.banner.scrimColor", own["scrimColor"]) if own.get("scrimColor") else ("the banner's scrim", SCRIM)
            where = "on its scrim (measured solid; the photo shows through it, so check the drawn banner as well)"
        else:
            behind = ("template.banner.backgroundColor" if banner.get("backgroundColor") else "style.brand", banner.get("backgroundColor") or brand)
            where = "on its fill"
        out.append({"use": f"the banner title, white {where}", "size": LARGE, "text": ("banner text", WHITE), "on": behind, "change": "on"})
        if banner.get("subtitle"):
            out.append({"use": f"the banner subtitle, white {where}", "size": BODY, "text": ("banner text", WHITE), "on": behind, "change": "on"})
    return out


def problems(plan: dict) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    seen = set()
    # A brand nobody asked for is the form's own Form Theme's: drawn as the form shows it, and said in the look's line
    # (brandlook.faint), never stopped or changed here (issue 664)
    asked = planrules.brand_asked(plan)
    for pair in pairs(plan):
        (text_name, text), (on_name, on) = pair["text"], pair["on"]
        if not (contrast.is_color(text) and contrast.is_color(on)):
            bad = text_name if not contrast.is_color(text) else on_name
            value = text if bad == text_name else on
            if (bad, value) not in seen:
                seen.add((bad, value))
                warnings.append(f"{bad} {value!r} is not a #rrggbb colour, so its contrast was not measured")
            continue
        need = NEED[pair["size"]]
        measured = contrast.ratio(text, on)
        if measured >= need or "style.brand" in (text_name, on_name) and not asked:
            continue
        name, own, against = (on_name, on, text) if pair["change"] == "on" else (text_name, text, on)
        fixed = contrast.nearest_passing(own, against, need)
        kind = "body text and buttons" if pair["size"] == BODY else "large text"
        message = (f"contrast: {pair['use']}: {contrast.normalize_hex(text)} on {contrast.normalize_hex(on)} measures "
                   f"{measured:.2f}:1; WCAG AA needs {need:g}:1 for {kind}. {fixed} ({contrast.ratio(fixed, against):.2f}:1) is the "
                   f"nearest passing shade of {name} {contrast.normalize_hex(own)}")
        (errors if pair["size"] == BODY else warnings).append(message)
    # Every heading the form shows, in its own header style, on what is really behind it
    found = planrules.headings.problems(plan, planrules.saved_tokens(plan), built.parts)
    return errors + found[0], warnings + found[1]
