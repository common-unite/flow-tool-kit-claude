"""The one letterhead of the organization's emails: the brand bar with the logo, an optional banner photo, a 16px body, one button and an
address footer, as table markup that renders in mail clients. form-design draws it on the review canvas and build-email-templates puts it in
the org, so what the person reviewed is what is sent (issue 696: they were two copies, and the canvas drew its own corners and weight).

``shaped(style)`` is the style with a brand kit's corners, button corners and heading weight, each held to what such a value may be.
``linked(markup)`` is a piece of a body with each phone number, email address and web address in it as a link (issue 773: the number and the page a
person gave came out as plain words).
``html(email, images, letterhead, style)`` is the whole email, its merge fields still as the plan writes them ({{Field__c}}): each skill
fills those in its own way. Python 3 standard library only.
"""
from __future__ import annotations

import html as _html
import re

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


# What is an address for certain, in words nobody called one: what opens with http://, https:// or www., an email address, and a number as one is written ("816-555-0142" is one,
# "2026-06-08" and "10 12 2026" are none); one with nothing between its digits, or without its area code, only after a word that says it is called. A word with a point in it ("e.g.us",
# "v1.2.io") is none: SITE is for an address they gave as one.
WEB = r"(?:https?://|www\.)[^\s<>\"]*[^\s<>\".,;:!?'\]]"
MAIL = r"\w(?:[\w.+'-]*[\w+-])?@[\w-]+(?:\.[\w-]+)+"
SITE = r"(?<![\w@./-])(?:[a-z0-9-]+\.)+(?:org|com|net|edu|gov|info|us|ca|uk|au|nz|ie|io|co|coop|church|foundation|ngo)\b(?![\w@-]|\.\w)(?:/[^\s<>\"]*[^\s<>\".,;:!?)'\]])?"
CALLS = r"\b(?:call|phone|text|dial|ring|tel|telephone|mobile|cell)\b[^\d<>.?!]{0,24}"
NUMBER = (r"(?<![\w./$#-])(?:\+\d{1,3}(?:[\s.-]?\(?\d{1,4}\)?){2,5}|(?:1[\s.-])?(?:\([2-9]\d{2}\)\s?|[2-9]\d{2}[\s.-])\d{3}[\s.-]\d{4})(?![\w-]|[./]\d)")
AFTER_A_CALL = r"(?<![\w./$#-])(?:1?[2-9]\d{9}|\d{3}[\s.-]\d{4})(?![\w-]|[./]\d)"
AN_ADDRESS = re.compile(rf"(?P<web>{WEB})|(?P<mail>{MAIL})|(?P<phone>{NUMBER})", re.I)
PIECES = re.compile(r"<!--.*?-->|<a\b[^>]*>.*?</a\s*>|<[^>]+>|\{\{\{?[^{}]*\}?\}\}", re.S | re.I)  # what is not looked at: a link, a tag, a merge field


MORE_DIGITS = re.compile(r"\s*(?:,\s*)?(?:ext(?:ension|n)?\.?|x)\s*\d{1,6}\s*$", re.I)  # "555-555-0142 ext. 4": no phone calls that part by itself


def called(words: str) -> str:
    """The number of a telephone alone, where these words have an extension after it; any other words as they are."""
    words = str(words).strip()
    number = MORE_DIGITS.sub("", words)
    return number if number != words and re.fullmatch(r"\+?[\d\s().-]+", number) and 7 <= len(re.sub(r"\D", "", number)) <= 15 else words


def leads_to(address: str) -> str | None:
    """Where a link on this address goes, in the very digits and letters it has: nothing is added to a number, since which country it is in is not known. None for what is no whole address: one with
    a space or a quote in it, a mailto: with no email address, and one an answer is a part of."""
    address = called(address)
    if re.fullmatch(r"\+?[\d\s().\u2010-\u2015-]+", address):
        address = re.sub("[\u2010-\u2015]", "-", address)
    if re.fullmatch(r"\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{1,2}[-./]\d{1,2}[-./]\d{2,4}", address):
        return None  # a date
    if re.fullmatch(MAIL, address):
        return f"mailto:{address}"
    if had := re.match(r"mailto:", address, re.I):
        return address if re.fullmatch(MAIL, address[had.end():].partition("?")[0]) and not re.search(r"[\s\"<>{}]", address) else None
    if re.search(r"[\s\"'<>{}]", address) and not re.fullmatch(r"\+?[\d\s().-]+", address):
        return None
    if re.match(r"https?://", address, re.I):
        return address if re.match(r"https?://[^/?#]*\w", address, re.I) else None
    if re.match(r"(?:tel|sms):", address, re.I):
        return address if re.fullmatch(r"\+?[\d().-]{3,}(?:[;,?].*)?", address[4:]) else None
    if re.fullmatch(rf"{WEB}|{SITE}", address, re.I):
        return f"https://{address}"
    digits = re.sub(r"\D", "", address)
    if 7 <= len(digits) <= 15 and re.fullmatch(r"\+?[\d\s().-]+", address):
        return "tel:" + ("+" if address.startswith("+") else "") + digits
    return None


def addresses(text: str) -> list[tuple[int, int, str]]:
    """[(from, to, where it leads)] of every address in some words, none inside another."""
    out = []
    for m in AN_ADDRESS.finditer(text):
        a, z = m.span()
        while m["web"] and text[z - 1] in ".,;:!?)'" and (text[z - 1] != ")" or text[a:z].count("(") < text[a:z].count(")")):  # a bracket is of the address where it opens there
            z -= 1
        out.append((a, z, leads_to(text[a:z])))
    for m in re.finditer(rf"(?P<said>{CALLS})(?P<phone>{AFTER_A_CALL})", text, re.I):
        if not any(a < m.end("phone") and m.start("phone") < z for a, z, _ in out):
            out.append((*m.span("phone"), leads_to(m["phone"])))
    faxes = [m.end() for m in re.finditer(r"\bfax(?: (?:number|no\.?))?(?: is)?[:\s]+", text, re.I)]
    return sorted(x for x in out if x[2] and not (x[2].startswith("tel:") and x[0] in faxes))


A_MERGE = re.compile(r"\{\{\{?[^{}]*\}?\}\}")
IN_A_LINE = re.compile(r"</?(?:b|strong|i|em|u|s|span|font|small|big|sub|sup|mark)\b[^>]*>", re.I)  # a tag that ends no word
ONE = re.compile(r"&(?:#\d+|#x[0-9a-f]+|[a-z][a-z0-9]*);|.", re.S | re.I)


def looked(markup: str) -> tuple[str, list[str]]:
    """(the HTML with its links, each address that is left as words since an answer is a part of it: "https://www.example.org/pay?id={{Name}}")."""
    pieces, at = [], 0
    for m in [*PIECES.finditer(markup), None]:
        pieces += [(False, markup[at:m.start() if m else len(markup)]), *([(True, m[0])] if m else [])]
        at = m.end() if m else at
    pieces, alone = [x for x in pieces if x[1]], []

    def next_to(n: int, step: int) -> str:
        """What stands beside a piece with no space between: "merge", "word" where another tag is all there is between, else nothing."""
        tag = False
        while 0 <= (n := n + step) < len(pieces):
            what, x = pieces[n]
            if what and A_MERGE.fullmatch(x):
                return "merge"
            if what and IN_A_LINE.fullmatch(x):
                tag = True
                continue
            return "word" if tag and not what and re.match(r"[\w/@?&=#%+-]", x if step > 0 else x[::-1]) else ""
        return ""
    out = []
    for n, (what, text) in enumerate(pieces):
        if what:
            out.append(text)
            continue
        seen, bytes_of = "", []
        for m in ONE.finditer(text):
            for c in _html.unescape(m[0]):
                seen += c
                bytes_of.append(m.span())
        done = 0
        for a, z, href in addresses(seen):
            before = next_to(n, -1) if not re.search(r"\s", seen[:a]) else ""
            after = next_to(n, 1) if not re.search(r"\s", seen[z:]) else ""
            if "merge" in (before, after) or before and a == 0 or after and z == len(seen):  # it goes on in an answer, or in another tag
                if "merge" in (before, after):
                    alone.append((pieces[n - 1][1] if before == "merge" else "") + seen[a:z] + (seen[z:] + pieces[n + 1][1] if after == "merge" and n + 1 < len(pieces) else ""))
                continue
            p, q = bytes_of[a][0], bytes_of[z - 1][1]
            out += [text[done:p], f'<a href="{_html.escape(href)}">{text[p:q]}</a>']
            done = q
        out.append(text[done:])
    return "".join(out), alone


def linked(markup: str) -> str:
    """The same HTML with each address in its words as a link, and every other byte as it was. One that is in a link already, a tag and a merge field stay as they are, and so does an address
    that touches a merge field: where it leads is not known until it is filled in."""
    return looked(markup)[0]


def left_as_words(markup: str) -> list[str]:
    """The addresses of this HTML that are no link since an answer is a part of them, as they are written, each once."""
    return list(dict.fromkeys(looked(markup)[1]))


def in_paragraphs(text: str) -> list[str]:
    """Words typed with an empty line between them are a paragraph each; a line that only ends is a line of the same one."""
    return [x.strip() for x in re.split(r"\n[ \t\r]*\n+", str(text).strip()) if x.strip()]


def body_html(paragraphs: list) -> str:
    out = []
    for p in paragraphs or []:
        p = str(p).strip()
        if not p:
            continue
        if p.startswith("<"):
            out.append(linked(p))
            continue
        out += [f"<p {BODY_P}>{linked(_html.escape(x)).replace(chr(10), '<br/>')}</p>" for x in in_paragraphs(p)]
    return "".join(out)


def organization(plan: dict) -> dict:
    """{"org": the organization's name} as the design has it: the one its brand is for, else the one its library is of. {} when it names none."""
    intake = plan.get("intake") or {}
    held = [x if isinstance(x, dict) else {} for x in (intake.get("brand"), intake.get("library"))]
    name = str(held[0].get("organization") or "").strip() or re.sub(r"\s*component library$", "", str(held[1].get("title") or ""), flags=re.I).strip()
    return {"org": name} if name and name.casefold() != "your org" else {}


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
    named = f'<td style="font-family: {heading_font}; font-size: 20px; font-weight: {weight}; color: #ffffff">{_html.escape(lh["org"])}</td>'
    top = (f'<tr><td style="background: {brand}; padding: 18px 32px"><table role="presentation" cellpadding="0" cellspacing="0"><tr>{logo}{named}</tr></table></td></tr>'
           ) if logo or lh["org"] else ""  # a band with nothing in it is not drawn, at the top or the bottom (issue 830)
    foot = (f'<tr><td style="padding: 20px 32px; background: {heading}; font-family: {body_font}; font-size: 14px; line-height: 1.6; '
            f'color: #ffffff">{_html.escape(lh["tagline"])}{"<br/>" if lh["tagline"] and contact else ""}{contact}</td></tr>') if lh["tagline"] or contact else ""
    return (f'<html><body style="margin: 0; padding: 0; background: {cream}">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background: {cream}"><tr>'
            f'<td align="center" style="padding: 24px 12px">'
            f'<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width: 600px; width: 100%; '
            f'background: #ffffff; border-radius: {corners}; overflow: hidden">'
            f'{top}{banner}'
            f'<tr><td style="padding: 32px 32px 8px; font-family: {body_font}">'
            f'<h1 style="margin: 0 0 20px; font-family: {heading_font}; font-size: 24px; line-height: 1.3; font-weight: {weight}; '
            f'color: {heading}">{_html.escape(email.get("heading", ""))}</h1>'
            f'{body_html(email.get("body") or [])}</td></tr>{action}'
            f'{foot}</table></td></tr></table></body></html>')


def inner_body(markup: str) -> str:
    return markup.split("<body", 1)[1].split(">", 1)[1].rsplit("</body>", 1)[0]
