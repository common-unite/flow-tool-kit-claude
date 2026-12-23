"""The one letterhead of the organization's emails: the brand bar with the logo, an optional banner photo, a 16px body, one button and an
address footer, as table markup that renders in mail clients. form-design draws it on the review canvas and build-email-templates puts it in
the org, so what the person reviewed is what is sent (issue 696: they were two copies, and the canvas drew its own corners and weight).

``shaped(style)`` is the style with a brand kit's corners, button corners and heading weight, each held to what such a value may be.
``html(email, images, letterhead, style)`` is the whole email, its merge fields still as the plan writes them ({{Field__c}}): each skill
fills those in its own way. Python 3 standard library only.
"""
from __future__ import annotations

import html as _html

import brandvalues

BODY_P = 'style="margin: 0 0 16px; font-size: 16px; line-height: 1.6; color: #212529"'

DEFAULT_STYLE = {"brand": "#0b5cab", "heading_color": "#032d60", "accent": "#fe9339", "background": "#f3f3f3",
                 "font": "Arial", "font_css": "Arial, Helvetica, sans-serif", "heading_font_css": "Arial, Helvetica, sans-serif",
                 "Corner radius": "8px", "heading_weight": "600"}

# A brand kit's shape, by the plan's name for it: (the kit's own name, what an email uses without one)
SHAPE = {"Corner radius": ("cornerRadius", DEFAULT_STYLE["Corner radius"]), "button_radius": ("buttonRadius", None),
         "heading_weight": ("headingWeight", DEFAULT_STYLE["heading_weight"])}


def shape_value(key: str, value):
    """A corner or a weight as it goes into the email's HTML, or what the emails use without one when it is no such value."""
    theirs, usual = SHAPE[key]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = f"{value:g}px" if theirs.endswith("Radius") else f"{value:g}"
    value = "999px" if value == "pill" and theirs == "buttonRadius" else value
    return value if isinstance(value, str) and brandvalues.STYLE_RULES[theirs][0](value) else usual


def shaped(style: dict) -> dict:
    """The style with each corner and weight as an email takes it. A button with no corners of its own has the card's."""
    out = {**style, **{key: shape_value(key, style.get(key)) for key in SHAPE}}
    return {**out, "button_radius": out["button_radius"] or out["Corner radius"]}


def body_html(paragraphs: list) -> str:
    out = []
    for p in paragraphs or []:
        p = str(p).strip()
        if not p:
            continue
        out.append(p if p.startswith("<") else f"<p {BODY_P}>{_html.escape(p)}</p>")
    return "".join(out)


def html(email: dict, images: dict, letterhead: dict, style: dict) -> str:
    """The whole email. images: {"logo": url, "banner": url}; a missing image is left out, never drawn with an empty src."""
    button = email.get("button") or {}
    lh = {"org": "", "tagline": "", "address": "", "email": "", "site": "", "site_label": "", **(letterhead or {})}
    style = shaped({**DEFAULT_STYLE, **(style or {})})
    brand, heading = style["brand"], style.get("heading_color") or style["brand"]
    cream = style.get("background", "#f3f3f3")
    body_font, heading_font = style["font_css"], style["heading_font_css"]
    corners, weight, radius = style["Corner radius"], style["heading_weight"], style["button_radius"]
    images = images or {}
    logo = (f'<td style="padding-right: 14px"><img src="{_html.escape(images["logo"])}" width="52" height="52" '
            f'alt="{_html.escape(lh.get("logo_alt") or lh["org"])}" style="display: block; border-radius: 26px; background: #ffffff"/></td>'
            ) if images.get("logo") else ""
    banner = (f'<tr><td><img src="{_html.escape(images["banner"])}" width="600" alt="{_html.escape(lh.get("banner_alt") or "")}" '
              f'style="display: block; width: 100%; height: 200px; object-fit: cover"/></td></tr>') if images.get("banner") else ""
    action = (f'<tr><td style="padding: 8px 32px 32px"><a href="{_html.escape(button.get("url", ""))}" style="display: inline-block; '
              f'padding: 12px 28px; border-radius: {radius}; background: {brand}; color: #ffffff; font-family: {body_font}; font-size: 16px; '
              f'font-weight: 600; text-decoration: none">{_html.escape(button.get("label", ""))}</a></td></tr>') if button.get("label") else ""
    contact = " &#160;|&#160; ".join(x for x in (
        _html.escape(lh["address"]),
        f'<a href="mailto:{_html.escape(lh["email"])}" style="color: #ffffff">{_html.escape(lh["email"])}</a>' if lh["email"] else "",
        f'<a href="{_html.escape(lh["site"])}" style="color: #ffffff">{_html.escape(lh["site_label"] or lh["site"])}</a>' if lh["site"] else ""
    ) if x)
    return (f'<html><body style="margin: 0; padding: 0; background: {cream}">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background: {cream}"><tr>'
            f'<td align="center" style="padding: 24px 12px">'
            f'<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width: 600px; width: 100%; '
            f'background: #ffffff; border-radius: {corners}; overflow: hidden">'
            f'<tr><td style="background: {brand}; padding: 18px 32px"><table role="presentation" cellpadding="0" cellspacing="0"><tr>{logo}'
            f'<td style="font-family: {heading_font}; font-size: 20px; font-weight: {weight}; color: #ffffff">{_html.escape(lh["org"])}</td>'
            f'</tr></table></td></tr>'
            f'{banner}'
            f'<tr><td style="padding: 32px 32px 8px; font-family: {body_font}">'
            f'<h1 style="margin: 0 0 20px; font-family: {heading_font}; font-size: 24px; line-height: 1.3; font-weight: {weight}; '
            f'color: {heading}">{_html.escape(email.get("heading", ""))}</h1>'
            f'{body_html(email.get("body") or [])}</td></tr>{action}'
            f'<tr><td style="padding: 20px 32px; background: {heading}; font-family: {body_font}; font-size: 14px; line-height: 1.6; '
            f'color: #ffffff">{_html.escape(lh["tagline"])}{"<br/>" if lh["tagline"] and contact else ""}{contact}</td></tr>'
            f'</table></td></tr></table></body></html>')


def inner_body(markup: str) -> str:
    return markup.split("<body", 1)[1].split(">", 1)[1].rsplit("</body>", 1)[0]
