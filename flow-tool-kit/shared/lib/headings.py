"""How Flow Tool Kit draws a heading, and whether its words can be read: one copy for the drawing and the build.

A form's headings share one title color (`--ftk-header-title-color`) and one background (`--ftk-heading-background`), but
not every header style paints the background. As the package draws them:

    classic, classicSpread, card, hero   the title on the heading background
    outlined (Title on Border)           the title on the section's own surface: the background is never painted
    Divider (Header_Display__c)          the same: no background
    a page heading                       classic, classicSpread or hero, so on the heading background
    an address's own title               a Classic heading inside the component (an address draws its label hidden)

So a light title color that suits a band is white on white in a style that has none. `section`, `page` and `inner` say
what one heading looks like; `problems` names every heading whose words fall under the WCAG AA limit on what is really
behind them, and stops the design and the build. A heading's icon is in the brand color in every style, so on a band in
the brand it cannot be seen: `hides_icon`.

Two things in the org come before or beside a form's own styles, and neither is in a plan by itself:

- **Form Theme** (`template.Theme__c`). Its heading background, gradient and colors come before the form's styles. The
  packaged Form Default yields to them, except for a heading background an admin gave it. A theme is public custom
  metadata, one read in Claude Code and in chat (`theme_query`), kept in the plan as `style.theme`; a theme the plan names
  and does not hold stops, and so does one with a heading picture. A page heading takes no theme.
- **Form Style defaults**, a protected setting chat may not read. They show only where the form saves no value of its own,
  so `pins` gives every form the ones its headings are read on: no org default can put a band or a dark card behind them.

Every other value comes from the form's saved styles, `tokens`: the template's Style Overrides. Python 3 standard library only.
"""
from __future__ import annotations

import json
import re

import contrast
import writtenform

BAND, TITLE, SUBTITLE = "--ftk-heading-background", "--ftk-header-title-color", "--ftk-header-subtitle-color"
PRIMARY, RULE = "--ftk-color-primary", "--ftk-heading-border-color"
NO_FILL = ("", "unset", "none", "transparent", "initial", "inherit")
BANDED = ("classic", "classicSpread", "card", "hero")  # the header styles that paint the heading background
CARD, SURFACE = "--ftk-form-card-surface", "--ftk-section-surface"
# A question's label keeps the weight its page gives it unless the form saves one (flowFormFieldLabel.scoped.css 15): 600 on
# Salesforce's own pages, 400 on a site. The canvas draws what is saved, so a form always saves one
LABEL, LABEL_WEIGHT = "--ftk-font-weight-label", "400"
DEFAULT_THEME = "FlowToolKit__Form_Default"
YIELDS = re.compile(r"(^|__)Form_Default$")  # the packaged default theme: a saved style wins over it
# What a theme puts behind a heading. None of it yields, under any theme, but a page section's own background color. The
# form's background is inside a component (flowForm.js 1500 to 1508, flowForm.html 36), so it is behind a heading the
# component draws, never a page section's; a section's picture is behind a component's framed section only
# (formSectionTheme.js 157; a page section's frame takes the color alone, formTemplateSection.js 534). The accordion colors
# are behind an accordion's own words (formSectionTheme.css 14), which no heading here is: a page section has no accordion
# and the build writes none into a component.
BACKDROP = ("headingBackgroundColor__c", "headingBackgroundGradient__c", "headingBackgroundImage__c", "sectionBackgroundColor__c",
            "sectionBackgroundImage__c", "formBackgroundColor__c", "formBackgroundImage__c")
THEME_FIELDS = (*BACKDROP, "headingFontColor__c", "headingSubtitleFontColor__c", "headingIconColor__c", "borderColor__c", "brandColor__c",
                "labelSize__c")
# What a heading falls back to when no style is saved: the SLDS neutrals, and the packaged default theme's border color
TITLE_DEFAULT, BORDER_TITLE_DEFAULT, BRAND_DEFAULT, THEME_RULE = "#444444", "#3e3e3c", "#0176d3", "#2e8616"
# The packaged Form Default's icon color (headingIconColor__c). Like its words and its border, a section shows it while the
# form saves no color of its own (header.js themed, sectionFrameOptions.js yieldingThemeValue)
THEME_ICON = "#3ba91d"
# A divider's own (header.js 334 to 341): the packaged default theme's brand color, which fills its shapes and never yields,
# that theme's words, and the styles that put their title on a shape in the brand color. Its line is pagewords.line
THEME_BRAND, THEME_WORDS, DIVIDER_LINE_TWO, FILLED = "#52b552", "#032d60", "#706e6b", ("bookmark", "pill")
# Title sizes at 100%, in px
CLASSIC, BORDER, HERO, DIVIDER = 20, 24, 32, 11


def style_tokens(saved: dict, own=None) -> dict:
    """The styles a form is saved with: the plan's, with the template's own Style_Overrides__c (a dict or its JSON) on top."""
    if isinstance(own, str):
        try:
            own = json.loads(own or "{}")
        except ValueError:
            own = {}
    return {**saved, **(own if isinstance(own, dict) else {})}


def pins(tokens: dict) -> dict:
    """What is behind a form's headings when the form itself sets nothing there (no band, and the card's own color), and the
    weight of its labels. Saved under the form's own values, so neither an org's Form Style default nor the page it is on
    shows there instead of what the canvas drew."""
    return {BAND: "transparent", CARD: tokens.get("--ftk-color-surface") or "#ffffff", SURFACE: "transparent", LABEL: LABEL_WEIGHT}


KEEPS = "This form keeps its own heading band, card color, section color and label weight, whatever your org's style defaults are."
LOOK = ((BAND, "heading band"), (CARD, "card color"), (SURFACE, "section color"), (LABEL, "label weight"))
PAGES_OWN = "the page's own (bold inside Salesforce)"
THEMES_LABELS = ", and its labels' weight is the Form Theme's"  # a theme's own label size decides the weight too (flowFormFieldLabel.js 31)
ORGS = " (your org's style default)"
UNDER = "--ftk-color-surface"  # the card's color when no card color of its own is saved
# A saved style's field in the org's Form Style defaults (every token follows this pattern)
LOOK_FIELDS = {t: "FlowToolKit__" + "_".join(x.capitalize() for x in t.removeprefix("--ftk-").split("-")) + "__c" for t in (BAND, CARD, SURFACE, UNDER)}
# The label weight is read on its own: an org or a user without that one field still gives the rest
LABEL_FIELDS = {LABEL: "FlowToolKit__Font_Weight_Label__c"}


def keeps(plan: dict) -> str:
    """The line a new form's question says. A theme with a label size of its own decides the weight, whatever the form saves."""
    return KEEPS.replace(", section color and label weight,", " and section color,") if theme(plan).get("labelSize__c") else KEEPS


def chosen(plan: dict) -> bool:
    """Whether the plan itself sets all four, so nothing of the org's could have shown there: by its own overrides, its
    style's advanced values, its Card background and Label weight, or a section band."""
    style, own = plan.get("style") or {}, style_tokens({}, (plan.get("template") or {}).get("Style_Overrides__c"))
    given = {**{"--ftk-" + str(k).removeprefix("--ftk-").lstrip("-"): v for k, v in (style.get("advanced") or {}).items()}, **own}
    card = (style.get("form_style") or {}).get("Card background") or given.get(CARD) or given.get(UNDER)
    weight = (style.get("form_style") or {}).get("Label weight") or given.get(LABEL)
    return bool((band(plan.get("styleTokens") or {}) or given.get(BAND)) and card and given.get(SURFACE) and weight)


def styles_open(namespace) -> bool:
    """Whether an org answers for its Form Style defaults: only the one Flow Tool Kit is made in, whose own namespace it is. It is a protected setting, so
    everywhere else each read of it failed with "sObject type is not supported", for an answer it can never give (issues 734 and 740)."""
    return namespace == "FlowToolKit"


def look_query(org_id: str, fields: dict = LOOK_FIELDS) -> str:
    """The read of what the org's Form Style defaults put behind a form's headings (LOOK_FIELDS), or on its labels (LABEL_FIELDS).
    A protected setting: asked only where it is open (styles_open)."""
    return (f"SELECT SetupOwnerId, {', '.join(fields.values())} FROM FlowToolKit__Form_Style_Defaults__c "
            f"WHERE SetupOwnerId = '{re.sub(r'[^A-Za-z0-9]', '', str(org_id or ''))}'")


def org_look(rows, fields: dict = LOOK_FIELDS) -> dict | None:
    """The org's own values by style token, blank ones left out; {} when the read answered with no row (none is saved); None for
    anything that is not a whole answer."""
    if not isinstance(rows, list) or len(rows) > 1 or any(not isinstance(r, dict) or any(f not in r for f in fields.values()) for r in rows):
        return None
    return {t: str(rows[0][f]).strip() for t, f in fields.items() if str(rows[0][f] or "").strip()} if rows else {}


def look_changes(stored: dict | None, org: dict | None, new: dict, worn: dict | None = None, page_heading: bool = True,
                 labels: dict | None = None, saved_only: bool = False) -> list[str]:
    """What saving a form again changes behind its headings and on its labels, as the lines its question says: [] when nothing does. stored is
    the form's Style Overrides (None: they could not be read), org its org's defaults (None: the same), labels
    the org's default label weight, read on its own (None: the same).

    worn is the form's Form Theme (theme()), and what it keeps in front is not said to change. Its heading background is in
    front of the form's band everywhere but on a page heading, which takes no theme (page_heading: the form has one). Its
    section color is in front of the form's, unless it is Form Default's, which shows only while the form saves none.
    saved_only (issue 540): only what the form saves is said; one it no longer saves is the brand line's to name."""
    changes, unknown, worn = [], [], worn or {}
    fill, color = worn.get("headingBackgroundColor__c"), worn.get("sectionBackgroundColor__c")
    for token, word in LOOK:
        kept = ""
        if saved_only and not new.get(token):
            continue
        if token == BAND and fill:
            if not page_heading:
                continue
            word, kept = "page headings' band", f", and its section headings keep the Form Theme's ({_shown(fill)})"
        if token == SURFACE and color and worn.get("own") or token == LABEL and worn.get("labelSize__c"):
            continue
        mine, theirs = (stored or {}).get(token), labels if token == LABEL else org
        if stored is None or (not mine and theirs is None):
            unknown.append(word)
            continue
        steps = [(mine, ""), ((theirs or {}).get(token), ORGS)]  # what shows now: the form's own, else the org's, else the package's
        if token == CARD:
            steps += [(stored.get(UNDER), ""), ((org or {}).get(UNDER), ORGS), ("#ffffff", "")]
        if token == SURFACE:
            steps += [(color, " (the Form Theme's)")]
        now, whose = next(((v, w) for v, w in steps if v), (PAGES_OWN if token == LABEL else "transparent", ""))
        was, will = _shown(now), _shown(new.get(token))
        if was != will:
            changes.append(f"its {word} goes from {was}{whose} to {will}{kept}")
    lines = ["This update changes how the form looks: " + "; ".join(changes) + "."] if changes else []
    if unknown:
        lines.append(f"Your org's style defaults could not be read, so it is not known whether this update changes the form's {_listed(unknown)}. "
                     "It keeps its own from then on.")
    return lines


def _shown(value) -> str:
    text = str(value or "").strip()
    return text if text == PAGES_OWN else "none" if text.lower() in NO_FILL else text.lower()


def _listed(words: list[str]) -> str:
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def theme_query(name: str) -> str:
    """The one read of a Form Theme's heading values, public custom metadata."""
    safe = re.sub(r"[^A-Za-z0-9_]", "", str(name or ""))
    return (f"SELECT QualifiedApiName, {', '.join('FlowToolKit__' + f for f in THEME_FIELDS)} FROM FlowToolKit__Form_Theme__mdt "
            f"WHERE QualifiedApiName = '{safe}'")


def theme_answer(rows, name: str) -> dict | None:
    """The theme's row when the read gave it whole: one row, that theme, every value asked for (a blank one is null, never
    left out). None for no row at all; ValueError for anything in between, which is a read cut off and never a theme."""
    if not rows:
        return None
    if len(rows) != 1 or not isinstance(rows[0], dict) or rows[0].get("QualifiedApiName") != name or any(
            "FlowToolKit__" + f not in rows[0] for f in THEME_FIELDS):
        raise ValueError(f"the read of the Form Theme {name} did not come back whole")
    return rows[0]


def theme_values(row: dict | None) -> dict:
    """A Form Theme row's heading values, by bare field name; what is blank or off is left out."""
    row = row or {}
    given = {f: row.get("FlowToolKit__" + f, row.get("*__" + f, row.get(f))) for f in THEME_FIELDS}
    return {f: v for f, v in given.items() if v not in (None, "", False)}


def theme(plan: dict) -> dict:
    """The Form Theme the plan's form is drawn with: {"name", "own" (its colors come before the form's), "held" (its values
    are in the plan), and its values}. No name is the packaged Form Default, which the build gives a new form."""
    name = str((plan.get("template") or {}).get("Theme__c") or DEFAULT_THEME)
    row = (plan.get("style") or {}).get("theme")
    held = isinstance(row, dict) and str(row.get("QualifiedApiName") or row.get("name") or "") == name
    return {"name": name, "own": not YIELDS.search(name), "held": held, **(theme_values(row) if held else {})}


def theme_difference(drawn: dict, stored: dict, name: str) -> list[str]:
    """The heading values the org's theme sets differently from the ones the design was drawn with. Form Default yields to the
    form's styles for everything but what it puts behind a heading."""
    return [f for f in (BACKDROP if YIELDS.search(name) else THEME_FIELDS) if drawn.get(f) != stored.get(f)]


def darkened(color: str) -> str:
    """The dark end of a theme's heading gradient, as the package works it out: a quarter of each channel."""
    value = contrast.normalize_hex(color)
    return "#" + "".join(f"{int(int(value[i:i + 2], 16) * 0.25 + 0.5):02x}" for i in (1, 3, 5))


def band(tokens: dict) -> str | None:
    """The heading background, or None when the form has none."""
    value = str(tokens.get(BAND) or "").strip()
    return None if value.lower() in NO_FILL else value


def _px(value) -> float | None:
    found = re.fullmatch(r"\s*(\d*\.?\d+)(px|rem|em)\s*", str(value or ""))
    return float(found.group(1)) * (1 if found.group(2) == "px" else 16) if found else None


def _number(value, default: float) -> float:
    try:
        return float(str(value).strip())
    except ValueError:
        return default


def _look(tokens: dict, style: str, title, subtitle, icon, own: bool = False, size: int = CLASSIC, theme: dict | None = None,
          inside: bool = False, worn_brand: str | None = None) -> dict:
    """worn_brand: the brand color of the form's theme, for a page heading, which takes nothing else of it. inside:
    drawn by the component itself (an address, a part of a section), so the theme's form background is behind it."""
    given = theme or {}
    first = given if given.get("own") else {}  # a theme's own colors, before the form's; the packaged default's come after
    banded = style in BANDED
    fill = (given.get("headingBackgroundColor__c") or band(tokens)) if banded else None
    gradient = bool(banded and given.get("headingBackgroundGradient__c"))
    ends = bool(gradient and given.get("headingBackgroundColor__c"))  # a gradient is drawn from the theme's own color only
    boxed, surface = style in ("outlined", "card"), None  # drawn on the section's own box; every other style is above it
    if boxed:  # a component's section takes the theme's color before the form's, whatever the theme; a page section only its own
        mine, theirs = tokens.get(SURFACE), given.get("sectionBackgroundColor__c")
        surface = (theirs or mine) if first or inside else (mine or theirs)  # a saved "transparent" is a value too: no color, and no theme's
        surface = None if str(surface or "").strip().lower() in NO_FILL else surface
    form = given.get("formBackgroundColor__c") if inside else None
    # A picture is behind the words unless a color of their own covers it; nothing covers the heading's or the section's own
    picture = bool(banded and given.get("headingBackgroundImage__c") or inside and not fill and (
        boxed and given.get("sectionBackgroundImage__c") or not surface and given.get("formBackgroundImage__c")))
    # On a gradient, words and icon the theme gives no color are white, under any theme: the form's own come before that
    # only in a theme that yields and has a color to yield
    font, line = given.get("headingFontColor__c"), given.get("headingSubtitleFontColor__c")
    title_color = first.get("headingFontColor__c") or ("#ffffff" if gradient and not font else None)
    subtitle_color = first.get("headingSubtitleFontColor__c") or (first.get("headingFontColor__c") if banded else None) or (
        "#ffffff" if gradient and not (font or line) else None)
    behind = fill or surface or form or tokens.get(CARD) or tokens.get("--ftk-color-surface") or "#ffffff"
    brand = tokens.get(PRIMARY) or worn_brand or divider_brand(theme, {})
    themed = {"title": font, "subtitle": line or font, "icon": given.get("headingIconColor__c")} if own else {}
    if own and not (given.get("own") or given.get("held")):  # nobody read another theme: the packaged default's own
        themed = {"title": THEME_WORDS, "subtitle": THEME_WORDS, "icon": THEME_ICON}
    set_size = None if style == "divider" else _px(tokens.get("--ftk-font-size-heading"))
    return {"style": style, "title": title or "", "subtitle": subtitle or "", "icon": icon or None, "band": fill,
            "title_color": title_color or tokens.get(TITLE) or themed.get("title") or (BORDER_TITLE_DEFAULT if style == "outlined" else TITLE_DEFAULT),
            "subtitle_color": subtitle_color or tokens.get(SUBTITLE) or tokens.get("--ftk-color-text-muted") or themed.get("subtitle") or TITLE_DEFAULT,
            "icon_color": first.get("headingIconColor__c") or ("#ffffff" if gradient and not given.get("headingIconColor__c") else
                                                                  tokens.get(PRIMARY) or themed.get("icon") or brand),
            "rule_color": first.get("borderColor__c") or tokens.get(RULE) or (THEME_RULE if own else brand),
            "gradient": ends, "picture": picture,
            "behind": behind, "dark_end": darkened(fill) if ends and contrast.is_color(fill) else None,
            "title_px": set_size or size * _number(tokens.get("--ftk-font-scale"), 1),
            "title_weight": 700 if style == "divider" else _number(tokens.get("--ftk-font-weight-heading"), 400)}


def divider_brand(theme: dict | None, tokens: dict) -> str:
    """The color of a divider's shapes (a bookmark, a pill, its dots): the theme's brand color (header.js dividerBrandColor).
    It yields to nothing, not even the packaged default's, so it is the form's own only under a theme that has none."""
    worn = theme or {}
    return worn.get("brandColor__c") or (tokens.get(PRIMARY) or BRAND_DEFAULT if worn.get("own") or worn.get("held") else THEME_BRAND)


def frame_color(theme: dict | None, tokens: dict) -> str:
    """A section frame's border: the form's section border color, else its Borders color, else the theme's border color
    (sectionFrameOptions.js frameBorderStyle). Never the brand by itself: only a form that saves it there has it."""
    return tokens.get("--ftk-section-border-color") or tokens.get("--ftk-color-border") or (theme or {}).get("borderColor__c") or THEME_RULE


def divider(title, subtitle, icon, variant, tokens: dict, theme: dict | None = None, inside: bool = False) -> dict:
    """A heading or a section's own divider, drawn by formSectionDivider in its own colors. A bookmark and a pill put the title
    on their shape, in the color of words on the brand."""
    look = _look(tokens, "divider", title, subtitle, icon, own=True, size=DIVIDER, theme=theme, inside=inside)
    worn = theme or {}
    packaged = not (worn.get("own") or worn.get("held"))  # nobody read another: the packaged default's own words

    def words(field: str, tokens_of: tuple, default: str) -> str:
        """The theme's own color, the form's, the color of a theme that yields, the page's."""
        mine = next((str(tokens[t]) for t in tokens_of if tokens.get(t)), None)
        return (worn.get("own") and worn.get(field)) or mine or worn.get(field) or (THEME_WORDS if packaged else default)

    look.update(brand=divider_brand(theme, tokens), filled=variant in FILLED, title_color=words("headingFontColor__c", (TITLE,), TITLE_DEFAULT),
                subtitle_color=words("headingSubtitleFontColor__c", ("--ftk-divider-subtitle-color", "--ftk-color-text-muted"), DIVIDER_LINE_TWO))
    if look["filled"]:
        look.update(title_color=tokens.get("--ftk-color-on-primary") or "#ffffff", behind=look["brand"], picture=False)
    return look


def section(record: dict, tokens: dict, theme: dict | None = None, inside: bool = False) -> dict | None:
    """A page section's heading, from its own fields (Form Template Page Section); None when it shows none. inside: a
    component's own section, in the same fields."""
    title, subtitle = record.get("Header_Title__c"), record.get("Header_Subtitle__c")
    if not title or record.get("Show_Header__c") is False:
        return None
    style, size = record.get("Header_Style__c") or "classic", CLASSIC
    if record.get("Header_Display__c") == "Divider":
        return {**divider(title, subtitle, record.get("Header_Icon_Name__c"), record.get("Header_Divider_Style__c") or "line", tokens, theme, inside),
                "frame": record.get("Section_Frame__c") or "clean"}
    if style == "outlined":
        size = CLASSIC if subtitle else BORDER
    elif style == "hero":
        size = HERO
    elif style not in BANDED:
        style = "classic"
    frame = record.get("Section_Frame__c") or "clean"
    # A page section's Title on Border draws a border of its own whatever the frame
    return {**_look(tokens, style, title, subtitle, record.get("Header_Icon_Name__c"), own=True, size=size, theme=theme, inside=inside),
            "frame": "box" if style == "outlined" and frame == "clean" else frame}


def page(record: dict, tokens: dict, theme: dict | None = None) -> dict | None:
    """A page's own heading, from its fields as the build writes them (writtenform.page_header). A Stacked header (hero) carries
    its other parts too, as stored (merge fields unresolved): kicker (pretitle), lead (body), tags (badges, "; " between them),
    tags_position and footer. theme: the form's, whose brand color is on every page (formTemplate.js templateThemeStyle) and
    colors the icon and the line of a form that saves no brand; its other colors never reach a page heading."""
    if not record.get("Header_Title__c"):
        return None
    style = record.get("Header_Style__c") if record.get("Header_Style__c") in ("classicSpread", "hero") else "classic"
    look = _look(tokens, style, record["Header_Title__c"], record.get("Header_Subtitle__c"), record.get("Header_Icon_Name__c"),
                 size=HERO if style == "hero" else CLASSIC, worn_brand=divider_brand(theme, {}))
    stacked = style == "hero"
    look.update(kicker=(record.get("Header_Kicker__c") or "") if stacked else "", lead=(record.get("Header_Lead__c") or "") if stacked else "",
                tags=[t.strip() for t in str(record.get("Header_Tags__c") or "").split(";") if t.strip()],
                tags_position=record.get("Header_Tags_Position__c") or "belowLead", footer=record.get("Header_Footer__c") or "")
    return look


def inner(part: dict, tokens: dict, theme: dict | None = None) -> dict:
    """The heading a component draws for one of its own parts (fieldmap.section_parts): Classic with no frame, as an
    address's is, unless the plan's own inner section says otherwise."""
    return section({"Header_Title__c": part.get("title"), "Header_Subtitle__c": part.get("subtitle"), "Header_Icon_Name__c": part.get("icon"),
                    "Header_Style__c": part.get("header_style"), "Section_Frame__c": part.get("frame")}, tokens, theme, inside=True)


def ratio(text, behind) -> float | None:
    """The contrast of the words on what is behind them; None when either is not a #rrggbb color."""
    return contrast.ratio(text, behind) if contrast.is_color(text) and contrast.is_color(behind) else None


def need(px: float, weight: float) -> float:
    return contrast.LARGE_TEXT if px >= 24 or (px >= 18.66 and weight >= 700) else contrast.BODY_TEXT


def hides_icon(look: dict) -> bool:
    """A heading icon that cannot be seen: the brand color on a band too close to it."""
    measured = ratio(look["icon_color"], look["band"]) if look["band"] else None
    return measured is not None and measured < contrast.LARGE_TEXT


def readable(look: dict) -> bool:
    """Whether the title can be read on what is behind it (a color that cannot be measured counts as read)."""
    measured = [ratio(look["title_color"], back) for back in (look["behind"], look["dark_end"]) if back]
    return all(m is None or m >= need(look["title_px"], look["title_weight"]) for m in measured)


def every(plan: dict, tokens: dict, parts=None) -> list[tuple[str, dict, bool]]:
    """(where, look, themed) for every heading the plan's form shows. `parts(section)` gives a section's inner parts
    (fieldmap.section_parts), for an address's own title. themed: the form's theme reaches it (a page heading takes none)."""
    out, worn = [], theme(plan)
    for n, entry in enumerate(plan.get("pages") or [], 1):
        where = f"page {n} ({entry.get('Page_Label__c') or 'untitled'})"
        head = page({**entry, **writtenform.page_header(entry)}, tokens, worn)
        if head:  # named by the page's own label where the title is its merge field
            out.append((f"{where}, the page heading {head['title'].replace(writtenform.PAGE_LABEL, entry.get('Page_Label__c') or '')!r}", head, False))
        for s in entry.get("sections") or []:
            look = section(s, tokens, worn)
            if look:
                out.append((f"{where}, section {look['title']!r}", look, True))
            if s.get("Field_Set_Show_Divider__c") and s.get("Divider_Title__c"):
                out.append((f"{where}, the divider {s['Divider_Title__c']!r}",
                            divider(s["Divider_Title__c"], None, None, s.get("Divider_Style__c") or "line", tokens, worn,
                                    inside=(s.get("Section_Frame__c") or "clean") == "clean"), True))
            if parts is None or s.get("Component_Type__c") in ("Flow", "Lightning Web Component"):
                continue
            out += [(f"{where}, the heading {part['title']!r} inside a section", inner(part, tokens, worn), True)
                    for part in parts(s) if part.get("title")]
    return out


def problems(plan: dict, tokens: dict, parts=None) -> tuple[list[str], list[str]]:
    """(errors, warnings): every heading whose words cannot be read on what is behind them, or could not be measured; the
    same fault is named once."""
    errors, warnings, seen, pictured = [], [], {}, []
    worn = theme(plan)
    unknown = worn["own"] and not worn["held"]
    if unknown:
        errors.append(f"heading: the form uses the Form Theme {worn['name']}, whose heading colors come before the form's own, and the plan does not "
                      f"hold them, so nobody can say its headings can be read. Read them ({theme_query(worn['name'])}), put the row in style.theme, "
                      "and draw the plan again; or take Theme__c out of the template")
    for where, look, themed in every(plan, tokens, parts):
        if unknown and themed:
            continue
        if look["picture"]:
            pictured.append(where)
            continue
        words = [("title", look["title_color"], need(look["title_px"], look["title_weight"]))]
        if look["subtitle"] and look["style"] != "divider":  # a divider's second line has a color of its own
            words.append(("subtitle", look["subtitle_color"], contrast.BODY_TEXT))
        for what, color, limit in words:
            for behind in dict.fromkeys(b for b in (look["behind"], look["dark_end"]) if b):
                kind = "filled" if look.get("filled") else look["style"]
                seen.setdefault((what, kind, color, behind, limit, themed and worn["own"]), []).append((where, look[what]))
    if pictured:
        errors.append(f"heading: {_named(pictured)}: the Form Theme {worn['name']} puts a picture behind it, so nobody can say its words can be read. "
                      "Use a theme with no picture there, or take Theme__c out of the template")
    surface = band(tokens)
    for (what, style, color, behind, limit, themed), found in seen.items():
        where = _named([w for w, _ in found])
        measured = ratio(color, behind)
        if measured is None:
            warnings.append(f"heading: {where}: its {what} is {color} on {behind}, not two #rrggbb colors, so it was not measured")
        elif measured < limit:
            passing = contrast.nearest_passing(color, behind, limit)
            if style == "filled":
                fix = (f"A bookmark or a pill is filled with the Form Theme's brand color ({behind}), and the form's own brand never replaces it. Change "
                       "Header_Divider_Style__c (a section's own divider: Divider_Style__c) to compact, centered or label, whose words are on the card; "
                       "take Header_Display__c out, so the title is an ordinary section heading; or use a Form Theme with a "
                       f"{'darker' if contrast.luminance(color) > contrast.luminance(behind) else 'lighter'} brand color "
                       f"({contrast.nearest_passing(behind, color, limit)} is the nearest shade of it that passes)")
            elif themed:
                fix = f"The colors are the Form Theme's ({worn['name']}): use another theme, or take Theme__c out of the template"
            elif style == "outlined" and (ratio(color, surface) or 0) >= limit:  # the band's text color where no band is painted
                fix = (f"Title on Border paints no heading background. Header_Style__c classic puts the words on the form's band ({surface}); "
                       "form-design writes that when it draws the plan again, unless keep lists Header_Style__c")
            elif style == "divider" and surface:
                fix = "A divider paints no heading background: take the words off it, or give it a section of its own"
            elif what == "subtitle":
                fix = (f"The subtitle has a color of its own: add {SUBTITLE} ({passing} is the nearest shade that passes) to the template's "
                       f"Style_Overrides__c, or take the subtitle off")
            else:
                fix = f"{passing} is the nearest shade of it that passes ({TITLE})"
            shown = f" ({found[0][1]!r})" if what == "subtitle" else ""
            errors.append(f"heading: {where}: its {what}{shown} is {color} on {behind}, {measured:.2f}:1, and cannot be read (WCAG AA needs "
                          f"{limit:g}:1). {fix}")
    return errors, warnings


def _named(places: list[str]) -> str:
    return f"{places[0]} (and {len(places) - 1} more)" if len(places) > 1 else places[0]
