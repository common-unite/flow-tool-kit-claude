"""Words that cannot be read on what is behind them, found from a page's settings alone, so a chat with no browser finds them too.

    readable.unreadable(props, theme)                 a block's props, with "$name" colors already the palette's own
    readable.unreadable_card(card, repeater, theme)   a Repeater's record card

Two ways the package draws them (issue 834, measured on its own component by tests/skills/design-to-blocks/test_readable.py):
a light card keeps the text color of the dark section around it, or the one the design set for that section; and an accent button's
label is white, on whatever color the accent is. WCAG AA: 4.5 to 1, or 3 to 1 for a large title or value.
"""
import contrast

SEE_THROUGH = ("ghost", "clean", "joined")  # a card style with no fill of its own: the section shows through (joined Cards sit on a white panel)
CARD_STYLE = {"cards": "elevated", "text": "flat"}  # the style a block's cards take when none is set
WHITE = "#ffffff"


def solid(props, name):
    """The color a setting holds, or None: not set, not a hex color, or see-through"""
    value = props.get(name)
    return value if contrast.is_color(value) and float(props.get(name + "Opacity") or 100) >= 60 else None


def is_dark(color):
    return bool(color) and contrast.luminance(color) < 0.28  # the package's own line between a dark and a light background


def told(what, ink, fill, needs, fix):
    ratio = contrast.ratio(ink, fill)
    return [] if ratio >= needs else [f"{what} {ink} on {fill}, {ratio:.1f} to 1 where {needs:g} to 1 reads: {fix}"]


def card_words(props):
    """The words on a block's own cards. A gradient card and a see-through one are left to the background behind them"""
    kind, found = props.get("sectionType"), []
    for item in [i for i in props.get("items") or [] if isinstance(i, dict)] if kind in ("cards", "facts", "text") else []:
        if kind == "text" and not item.get("asCard"):
            continue
        style = item.get("cardStyle") or (props.get("cardStyle") if kind != "text" else None) or CARD_STYLE.get(kind, "clean")  # a Text item has its own only
        fill = solid(item, "backgroundColor") or solid(props, "cardBackgroundColor") or (None if style in SEE_THROUGH and (kind, style) != ("cards", "joined") else WHITE)
        if style == "gradient" or not fill:
            continue
        light = WHITE if kind == "facts" and is_dark(solid(props, "background")) else None
        inherited = solid(props, "textColor") or light
        words = [("titleColor", None, 3), ("eyebrowColor", None, 4.5), ("labelColor", inherited if kind == "facts" else None, 4.5), ("valueColor", inherited if kind == "facts" else None, 3)]
        if kind != "facts":
            words.append(("itemTextColor", inherited, 4.5))
        for name, otherwise, needs in words:
            ink = solid(item, name) or solid(props, name) or otherwise
            if ink:
                found += told(f"the {style} card's text ({name})", ink, fill, needs, f'set {name} to a dark color, or cardStyle "clean"' if not is_dark(fill) else f"set {name} to a light color")
    return found


def button_ink(color):
    """The package's --ftk-site-brand-ink: a block's brand button is this darker shade of the brand color, not the color itself"""
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * .7 + dark * .3):02x}" for i, dark in ((1, 5), (3, 7), (5, 15))) if color else None


def button_words(buttons, fills):
    """The labels of filled buttons, white unless the button says otherwise. fills: {button style: the color behind its label}"""
    found = []
    for button in [b for b in buttons or [] if isinstance(b, dict) and b.get("style") in fills]:
        behind = solid(button, "backgroundColor") or fills[button["style"]]
        if behind:
            found += told(f'the {button["style"]} button "{button.get("label")}" is', solid(button, "textColor") or WHITE, behind, 4.5, "set the button's textColor to a dark color, or its backgroundColor")
    return found


def unreadable(props, theme):
    """What nobody could read on one block, each line with its fix"""
    if props.get("sectionType") == "recordCard":
        return unreadable_card(props, props, theme)
    brand = solid(props, "brandColor") or theme.get("brand")
    return list(dict.fromkeys(card_words(props) + ([] if props.get("palette") else button_words(props.get("buttons"), {"accent": brand, "brand": button_ink(brand)}))))


def unreadable_card(card, repeater, theme):
    """What nobody could read on a record card: its buttons, whose colors are the brand and the accent as they are"""
    brand = solid(card, "brandColor") or solid(repeater, "brandColor") or theme.get("brand")
    accent = solid(card, "accentColor") or solid(repeater, "accentColor") or theme.get("accent") or brand
    return [] if card.get("palette") else button_words(card.get("buttons"), {"accent": accent, "brand": brand})
