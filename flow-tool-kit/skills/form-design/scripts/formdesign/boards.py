"""The artboards, drawn from plan.json with the real FlowToolKit Forms components.

What a field, a rule, a page or the template shows is what build-template writes for it (built.py, the build's
own field table and rule writer), never a second reading of the plan; parity.py checks every board against the same values.
Two things are drawn for the review alone and never built: a suggestion's card (suggestions.py) and a sensitive question's mark.

Each board is {"name", "title", "w", "h", "tree"}: the element tree (nodes.py) and the frame it sits in on the canvas.
Heights are estimates sized to the canvas cap (an artboard is at most 8000px tall): a page that would be taller is split
at section boundaries into numbered parts, never clipped. A height measured on a real render (design/measured-heights.json,
written by check_render.cjs) wins over the estimate.
"""
from __future__ import annotations

import html
import json
import math
import pathlib
import re

from . import askedfor, bannerhtml, built, closing, conditions, consistency, letterhead, payamount, planrules, sensitive, suggestions, tokens
from . import orglogo  # where the org's own logo will stand
from .nodes import BRAND, el, esc, raw
from .built import pagewords  # the shared lib: the words around a page's sections, and the footer
from .planrules import headings  # the shared lib: how the package draws a heading
from . import tocreate  # what the org does not have yet, in words (issue 753)
import availability  # noqa: E402  the shared lib (on the path through built): the window and format checks
import repeating  # noqa: E402  how many rows a section really gives
import reusedcomponent  # noqa: E402  a reused component by its label, and what it adds (issue 674)
import writtenform  # noqa: E402  a statement that already says its question's words, one rule with the build (issue 705)
import chatcreates  # noqa: E402  a choice the field does not offer
import partwords  # noqa: E402  what the form does while a flow is not there
import paymentstep  # noqa: E402  the payment step, one rule for the canvas, the drop check and the build (issue 626)

CAP = 8000
BUDGET = CAP - 200
FORM_WIDTH = 1100
STAGES_WIDTH = 1440  # the vertical indicator card (300) beside a page card as wide as a single-card form
INPUT_TEXT = "#181818"


class Ctx:
    """One plan, ready to draw: its style, its images' canvas urls and its question index."""

    def __init__(self, plan: dict, images: dict | None = None, slug: str = "form", ir: dict | None = None,
                 image_tags: bool = False, org_style: str | None = None):
        self.plan, self.slug, self.ir = plan, slug, ir
        self.org_style = org_style  # issue 556: org_style_line, after the first canvas only
        self.image_tags = image_tags  # chat: pictures are canvas files, drawn only from an <img src> (bannerhtml)
        self.style = planrules.style(plan)
        self.theme = headings.theme(plan)  # the Form Theme's own heading colors, which come first
        self.tokens = planrules.saved_tokens(plan)  # every style the form is saved with: what its headings are drawn from
        # A window's title: a kit's own heading color, the brand the plan gives, or the theme's words
        self.heading = planrules.brand_kit_tokens(plan).get("--ftk-header-title-color") or (
            BRAND if planrules.section_brand(plan) else self.theme.get("headingFontColor__c") or headings.THEME_WORDS)
        self.frame = on_brand(headings.frame_color(self.theme, self.tokens), self)
        self.footer = pagewords.footer(plan, self.tokens)
        self.images = images or {}
        self.pictures = {} if built.missing() else built.pictures(plan)
        self.index = conditions.field_index(plan)
        self.components = {c.get("key"): c for c in plan.get("components") or []}
        self.template = plan.get("template") or {}
        self.pages = planrules.pages(plan)
        self.multipage = len(self.pages) > 1
        # The template as it will land in Salesforce: what it shows decides what is drawn, not the form-type row
        self.built = built.template(plan)
        self.stages = bool(self.built.get("Stages_Mode__c"))
        self.save = bool(self.built.get("Allow_Save_Progress__c"))
        self.review = bool(self.built.get("Enable_Review_Screen__c"))
        self.indicator = built.indicator(self.built, len(self.pages))
        self.rail = self.indicator == "vertical"
        self.title = self.template.get("Name") or "Untitled form"

    def image(self, *keys):
        return next((self.images[k] for k in keys if self.images.get(k)), None)

    def picture(self, role: str):
        """The logo or the banner picture: the plan's own when the form has it, the package's photo on a form with no banner picture and no
        brand kit (built.banner_drawn). The design's logo and a kit's banner are drawn before they are loaded into the org too (issue 652:
        a kit's logo was a "Logo" box): the note beside it says what is still to do."""
        state = self.pictures.get(role, "shown")
        if role == "banner":
            drawn = built.banner_drawn(self.plan, state)
            return self.image("package-banner", "banner") if drawn == "package" else self.image(role) if drawn else None
        return self.image(role) if state == "shown" or (role == "logo" and state == "not built") else None


# ---------------------------------------------------------------- shared page parts
def page_css(style: dict) -> str:
    return (f"body{{margin:0;background:{style['background']};font-family:{style['font_css']};color:{INPUT_TEXT}}}"
            f"a{{color:{style['brand']}}}a:hover{{color:{style['heading_color']}}}"
            f".form-card{{background:#ffffff;border-radius:{style['Corner radius']};box-shadow:0 2px 6px rgba(33,50,58,.14);overflow:hidden}}"
            ".form-body{padding:16px 40px 8px;display:flex;flex-direction:column;gap:8px}"
            ".intro{margin:0;font-size:14px;line-height:1.5;color:#353535}"
            ".fd-tag{display:inline-flex;align-items:center;gap:6px;margin:0 0 6px;padding:2px 10px;border-radius:999px;background:#353535;"
            "color:#ffffff;font-size:11px;font-weight:600;letter-spacing:.02em}"
            ".fd-component{margin:0 0 -2px;font-size:12px;color:#444444}"
            ".fd-gate{border:2px dashed #353535;border-radius:10px;padding:10px 10px 4px}"
            ".fd-sensitive{display:inline-flex;align-items:center;margin:0 0 6px;padding:1px 10px;border:1px solid #7a4d00;border-radius:999px;"
            "background:#fff1cc;color:#5c3a00;font-size:11px;font-weight:600}"
            ".fd-suggestion{border:3px dashed #5b2a86;border-radius:10px;background:#f5eefb;padding:14px 16px 8px}"
            ".fd-suggestion-head{color:#2b1440;font-size:14px;line-height:1.5}.fd-suggestion-head p{margin:0 0 8px}"
            ".fd-suggestion-pill{display:inline-block;margin:0 0 8px;padding:3px 12px;border-radius:999px;background:#5b2a86;color:#ffffff;"
            "font-size:13px;font-weight:600}")


def form_style(ctx: Ctx, *children) -> dict:
    fs = ctx.style["form_style"]
    pct = lambda v: str(v).rstrip("%")
    return el("FTK.FormStyle", {"brand": BRAND, "fieldLabels": fs.get("Field labels") or tokens.FIELD_LABELS, "inputText": INPUT_TEXT, "cornerRadius": planrules.radius_px(ctx.plan),
                                "font": ctx.style["font_css"], "borders": fs.get("Borders"), "borderThickness": pct(fs.get("Border thickness", "100")),
                                "textSize": pct(fs.get("Text size", "100")), "fieldSpacing": pct(fs.get("Field spacing", "100")),
                                "inputSize": pct(fs.get("Input size", "100")), "labelWeight": built.label_weight(ctx.tokens),
                                "advanced": ctx.style["advanced"]}, *children)


def frame(width: int, height: int, *children, pad: str = "32px 40px 24px") -> dict:
    return el("div", {"style": f"width: {width}px; min-height: {height}px; box-sizing: border-box; padding: {pad}; display: flex; "
                               "flex-direction: column; gap: 16px"}, *children)


def tag(text: str) -> dict:
    return raw(f'<div class="fd-tag"><span aria-hidden="true">&#8627;</span>{esc(text)}</div>')


def sensitive_tag(f: dict, named: bool = False) -> dict | None:
    """The mark beside a sensitive question, in plain words. It names the question where several share one component."""
    why = sensitive.mark(f)
    text = f"Sensitive, {f.get('label')}: {why}" if named else f"Sensitive: {why}"
    return raw(f'<div class="fd-sensitive">{esc(text)}</div>') if why else None


def source_line(ctx: Ctx, extra: str = "") -> dict:
    src = ctx.plan.get("source") or {}
    platform = src.get("platform") or "brief"
    if platform == "brief":
        what = "Source: described in the request (brief mode), no source form"
        return raw(f'<p style="margin: 0; font-size: 13px; color: #353535">{esc(what)}{esc(extra)}</p>')
    name = src.get("form_name") or ctx.title
    ident = f" {src['form_id']}" if src.get("form_id") else ""
    label = f"{name} · {platform}{ident}"
    url = src.get("url")
    link = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(label)}</a>' if url else esc(label + " (captured file in sources/)")
    return raw(f'<p style="margin: 0; font-size: 13px; color: #353535">Source: {link}{esc(extra)}</p>')


def banner(ctx: Ctx, index: int | None = None) -> dict:
    """The template header's banner. On page `index` of a form whose banner names the page (page_headings pattern "banner"),
    its subtitle is that page's title, as the template header's page merge field fills it in, with the line of the first
    section folded under it (page["subtitle"], issue 514) as its second paragraph: the build writes that line as the subtitle
    of the Stacked header it puts on the page in the banner's place (writtenform.fallback)."""
    b = ctx.template.get("banner") or {}
    image, logo = ctx.picture("banner"), ctx.picture("logo")
    place = ctx.pictures.get("logo") == "not built" and not logo  # its copy is not in the canvas yet: its place is marked
    assets = ctx.plan.get("assets") or {}
    own = built.banner(ctx.plan)  # what the built header holds: no tag color, scrim or logo shape unless the plan names its own
    title, subtitle, line = b.get("title") or ctx.title, b.get("subtitle") or None, None
    if index is not None and built.writtenform.pattern(ctx.plan) == "banner":
        subtitle = ctx.pages[index].get("Page_Label__c") or subtitle
        line = str(ctx.pages[index].get("subtitle") or "").strip() or None
    title, subtitle = sample(title, ctx, index, True), sample(subtitle, ctx, index, True) if subtitle else None
    paragraphs = [t for t in (subtitle, line) if t]
    props = {
        "layout": b.get("layout") or planrules.banner_layout(ctx.plan), "placement": b.get("placement") or planrules.banner_placement(ctx.plan),
        "height": own.get("height") or "small", "title": f"<p>{esc(title)}</p>",
        # The banner's text as stored, the words the build writes (normalize has already set an optimised plan's time)
        "subtitle": "".join(f"<p>{esc(t)}</p>" for t in paragraphs) or None,
        "tags": planrules.banner_texts(ctx.plan)[1] or None,
        "image": image, "imageAlt": (b.get("imageAlt") or assets.get("banner_alt") or "") if image else None,
        "backgroundColor": BRAND, "scrimColor": own.get("scrimColor"), "tagColor": own.get("tagColor"),
        "logo": logo, "logoAlt": (b.get("logoAlt") or assets.get("logo_alt") or "") if logo else None,
        "logoShape": own.get("logoShape") if logo or place else None}
    node = bannerhtml.banner(props, title, paragraphs, place) if place or ctx.image_tags and (image or logo) else el("FTK.Banner", props)
    if index is not None and subtitle and built.writtenform.pattern(ctx.plan) == "banner":  # the page's name, in the banner
        lines = node if node["t"] == "FTK.Banner" else next(x for x in walk(node) if x["p"].get("class") == "ftk-banner-subtitle")
        lines["says"] = [says(index, "Page_Label__c", "subtitle", whole=False)]
    return node


def walk(node):
    """Every element of a tree, this one first."""
    if isinstance(node, dict) and "t" in node:
        yield node
        for child in node["c"]:
            yield from walk(child)


def says(index: int, key: str, *path, whole: bool = True) -> dict:
    """Where an element shows a page's own words (its `says`): the page, the words' key, and the way to them in the element's properties. asboard.py checks what
    was asked of a page there, and nowhere else. whole: they are all it says there."""
    return {"page": index, "key": key, "path": list(path), "whole": whole}


def steps(ctx: Ctx, kind: str, current: str) -> dict:
    """The step indicator, which names every page."""
    return {**el("FTK.StageIndicator", {"type": kind, "stages": stage_labels(ctx), "current": current}),
            "says": [says(n, "Page_Label__c", "stages", n) for n in range(len(ctx.pages))]}


# ---------------------------------------------------------------- fields and sections
def field_options(field: dict, written: dict | None = None) -> list:
    """A choice field's options as built, in the plan's order; the plan's own only while there is nothing to build yet."""
    return built.choices(built.keys(field) if written is None else written) or \
        [{"label": str(o["label"]), "value": str(o["value"])} for o in conditions.options_of(field)]


def kit_columns(columns):
    """A plan's `columns` as the kit's Picklist and MultiPicklist take it: none (auto) and grow wrap at content width, a
    number sets the columns (picklistColumnsSize__c, the same value build-template stores)."""
    size = planrules.columns_size(columns)
    return int(size.rsplit("-", 1)[1]) if size.startswith("size_1-of-") else size


REPEAT_TYPES = {"NumberInput": "number", "TextArea": "textarea", "Picklist": "picklist", "MultiPicklist": "picklist"}


def repeat_node(section: dict) -> dict:
    """A Repeater or Table section (component_type) as the kit's Repeater: a Table keeps the source's column headers
    (layout table, the package's flowDataTable), a Repeater draws each row as a card (flowFormRepeat). Its columns are the
    section's fields, or repeater_design's columns; the add button, minimum and maximum come from the section."""
    design = (section.get("repeater_design") or {}).get("repeater") or {}
    table = section.get("component_type") == "Table"
    cols = []
    for n, f in enumerate(planrules.repeat_columns(section)):
        if table and f.get("in_table") is False:
            continue  # asked only in the add and edit window (columnVisibility__c hidden)
        kind = f.get("type") or ("email" if f.get("variant") == "email" else REPEAT_TYPES.get(f.get("control"), "text"))
        cols.append({"field": f.get("source_id") or f.get("field") or f"c{n}", "label": f.get("label"), "type": kind,
                     "options": [o["label"] for o in conditions.options_of(f)] or None, "required": bool(f.get("required")),
                     "widths": f.get("widths") if all(isinstance(w, int) for w in f.get("widths") or [None]) else [6, 6, 12]})
    if table:
        # Flow Tool Kit's Table (flowDataTable) shows rows read only, with no required marks in its column headers: a row is
        # added and edited in a window, which asks every question and enforces required (table_window)
        cols = [{**c, "editable": False, "required": False} for c in cols]
    return el("FTK.Repeater", {"layout": "table" if table else "card", "columns": cols, "min": int(section["Min__c"] if section.get("Min__c") not in (None, "") else 1),
                               "max": int(section.get("Max__c") or design.get("max") or 10) if table else repeating.section_most(
                                   section["Max__c"] if section.get("Max__c") not in (None, "") else design.get("max")),  # its own limit first: 0 is ten
                               "newButtonLabel": section.get("New_Action_Button_Label__c") or design.get("newButtonLabel") or "Add",
                               "recordTitle": design.get("recordTitle") or "", "allowNew": section.get("Enable_New_Action__c", True) is not False,
                               "allowDelete": section.get("Enable_Delete_Action__c", True) is not False,
                               "allowEdit": bool(section.get("Enable_Edit_Action__c")) if table else None,
                               "newModalHeading": section.get("Table_New_Action_Modal_Title__c") if table else None,
                               "editModalHeading": section.get("Edit_Action_Modal_Title__c") or None,
                               "disableRowActionIndicators": bool(section.get("Table_Disable_Row_Action_Indicators__c")) if table else None,
                               "tableRowStyle": section.get("Table_Row_Style__c") if table else None,
                               "hideTableFooter": bool(section.get("Table_Hide_Footer__c")) if table else None,
                               "showRowNumberColumn": bool(section.get("Table_Display_Row_Numbers__c")) if table else None})


def table_window(section: dict, ctx: Ctx) -> dict:
    """The window a Table section's New and Edit buttons open, drawn under the table: every question of a row, with its
    required flag, including the ones asked only there (in_table false, columnVisibility__c hidden). A table keeps the
    page short because a row can ask more than its columns show."""
    fields = with_part_words(section.get("fields") or [])
    label = section.get("New_Action_Button_Label__c") or "New"
    heading = section.get("Table_New_Action_Modal_Title__c") or label
    only = [f.get("label") for f in fields if f.get("in_table") is False]
    caption = f"{label} and Edit open this window" + (f"; asked only here: {', '.join(only)}" if only else "")
    body = [field_node(f, ctx, section.get("condition"), False) for f in fields]
    window = el("FTK.Section", {"title": heading, "frame": "box", "headerStyle": "outlined", "titleColor": ctx.heading, "borderColor": ctx.frame,
                                "borderSize": 1}, *[n for n in body if n])
    return el("div", {"class": "fd-gate fd-window"}, tag(caption), window)


NUMBER_FORMATS = {"Currency": "currency", "Percent": "percent"}
# An address that never asks its country: Flow Tool Kit's box for it is there, locked and empty (flowFormFieldAddress, countryDisabled),
# and the canvas drew one that could be filled in (issue 726)
ADDRESS_PARTS = {"Street": "street", "City": "city", "State": "province", "PostalCode": "postalCode", "Country": "country"}


def number_format(f: dict) -> str | None:
    """How the field shows its number: its Salesforce type decides (flowFormField's formatter), else the design's format."""
    return NUMBER_FORMATS.get(f.get("field_type")) or (f.get("config") or {}).get("format") or f.get("format") \
        or ("currency" if f.get("variant") == "currency" else None)


def preset_node(f: dict, common: dict, written: dict) -> dict:
    """Preset amounts as joined buttons with the labels the build stores. The kit's NumberInput words an amount itself, so
    a button with the source's own words ("$35: a month of food") is drawn as the joined radio buttons the package uses."""
    stored, shown = built.presets(written), number_format(f)
    options, other = stored["options"], stored["other"]
    if all(str(o.get("label")) == built.amount_label(o.get("value"), shown) for o in options):
        return el("FTK.NumberInput", {"variant": "presetamounts", "format": shown, "presets": [o.get("value") for o in options],
                                      "allowCustom": other, "customPlaceholder": built.text(written, "placeholder__c") or f"Custom {f.get('label') or ''}".strip(),
                                      **common})
    return el("FTK.Picklist", {"variant": "radiobuttons", **common,
                               "options": [{"label": str(o.get("label")), "value": str(o.get("value"))} for o in options]
                               + ([{"label": built.OTHER, "value": "__other__"}] if other else [])})


def control_node(f: dict, hide_label: bool = False) -> dict | None:
    c, v = f.get("control"), f.get("variant") or "standard"
    written = built.keys(f)
    label = f.get("label") or ""
    common = {"label": label, "required": True if f.get("required") else None, "readOnly": True if f.get("read_only") else None}
    if f.get("help") and v != "attestation":
        common.update({"helpText": f["help"], "helpTextDisplay": written.get("helpTextDisplay__c") or "Below Field"})
    if hide_label or f.get("label_hidden"):
        common["labelHidden"] = True
    cfg = f.get("config") or {}
    hint = built.text(written, "placeholder__c")  # None: an empty box, except where the package has words of its own
    number = lambda key: float(written[key]) if str(written.get(key) or "").strip() else None
    if c == "TextInput":
        return el("FTK.TextInput", {**common, "placeholder": hint})
    if c == "FormattedInput":  # with no placeholder a phone shows its mask in # (flowFormField)
        mask = (written.get("phoneMask__c") or built.PHONE_MASK) if v == "phone" else None
        return el("FTK.FormattedInput", {"type": v, "phoneMask": mask, "placeholder": hint, **common})
    if c == "Picklist":
        return el("FTK.Picklist", {"variant": v, "options": field_options(f, written), "placeholder": (hint or built.SELECT) if v == "standard" else None,
                                   "columns": kit_columns(f["columns"]) if "columns" in f and v != "standard" else None, **common})
    if c == "MultiPicklist":
        return el("FTK.MultiPicklist", {"variant": v, "options": field_options(f, written), "placeholder": hint,
                                        "columns": kit_columns(f.get("columns", planrules.choice_columns(f))), **common})
    if c == "Checkbox" and v == "attestation":
        statement = f.get("attestation_text") or f.get("help") or ""
        text = re.sub(r'<a [^>]*href="https?://([^"]+)"[^>]*>([^<]+)</a>', r"\2 (\1)", statement)
        plain = html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()
        # One "I certify", never two: no bold title when the statement already opens with the label (the same rule as the build's, writtenform)
        repeats = writtenform.says_label(statement, label)
        # Words beside the box that are not the statement ("Yes, I consent") sit under the card, as the build writes them
        return el("FTK.Checkbox", {"variant": "attestation", "label": label, "labelHidden": True, "attestationTitle": None if repeats else label,
                                   "attestationText": plain or None, "required": common.get("required"), "readOnly": common.get("readOnly"),
                                   "helpText": written.get("helpText__c"), "helpTextDisplay": written.get("helpTextDisplay__c")})
    if c == "Checkbox":  # standard is the package default, the toggle
        return el("FTK.Checkbox", {"variant": None if v == "standard" else v, "booleanLabels": written.get("booleanPicklistTypeOverride__c"), **common})
    if c == "NumberInput" and v == "presetamounts":
        return preset_node(f, common, written)
    if c == "NumberInput":
        bounds = {"min": number("min__c") or 0, "max": number("max__c"), "step": number("step__c")} if v in ("stepper", "slider") else {}
        return el("FTK.NumberInput", {"variant": "standard" if v == "currency" else v, "format": number_format(f), "placeholder": hint, **bounds, **common})
    if c == "TextArea":
        return el("FTK.TextArea", {"maxLength": int(cfg.get("maxLength", 2000)), "placeholder": hint, "minHeight": written.get("textAreaMinHeight__c"),
                                   "maxHeight": written.get("textAreaMaxHeight__c"), **common})
    if c == "Repeater":
        r = f.get("repeater") or {}
        cols = [{"field": col.get("source_id") or col.get("field") or f"c{n}", "label": col.get("label"), "type": col.get("type", "text"),
                 "options": [o["label"] for o in conditions.options_of(col)] or None, "required": bool(col.get("required")),
                 "widths": col.get("widths") or [6, 6, 12]} for n, col in enumerate(r.get("columns") or [])]
        return el("FTK.Repeater", {"columns": cols, "min": 1, "max": int(r.get("max", 10)), "newButtonLabel": r.get("newButtonLabel") or "Add",
                                   "recordTitle": r.get("recordTitle") or "", "allowDelete": True})
    if c == "Address":
        hints, names = f.get("part_placeholders") or {}, f.get("part_labels") or {}
        return el("FTK.Address", {"showLookup": True, "lookupPlaceholder": hint, "placeholders": hints or None, "labels": names or None,
                                  "countryDisabled": True if f.get("country_locked") else None, **common})
    if c == "DateInput":
        kind = {"Time": "time", "DateTime": "datetime"}.get(f.get("field_type")) or (v if v in ("time", "datetime") else "date")
        return el("FTK.DateInput", {"type": kind, **common})
    if c == "SignaturePad":
        return el("FTK.SignaturePad", common)
    if c == "ImageUpload":
        return el("FTK.ImageUpload", common)  # drawn empty, the state the live form opens in
    if c == "FileUpload":
        return el("FTK.FileUpload", {"acceptedFormats": cfg.get("acceptedFormats__c", ".pdf,.png,.jpg"), **common})
    if c == "Lookup":
        obj = cfg.get("objectLabel") or cfg.get("referenceTo") or "Record"
        return el("FTK.Lookup", {"variant": "customSearch" if cfg.get("enableCustomLookup__c") else "standard", "objectLabel": obj,
                                 "objectIcon": cfg.get("objectIcon") or "standard:record", "placeholder": hint or f"Search {obj}...", **common})
    if c == "RichTextInput":
        return el("FTK.RichTextInput", {"placeholder": hint, **common})
    return None


def gap_card(f: dict) -> dict:
    return raw(f'<div style="border: 2px dashed #b3261e; border-radius: 8px; padding: 12px; color: #b3261e; font-size: 14px">'
               f'Gap: {esc(f.get("label"))} ({esc(f.get("control"))}). Not drawn as working; listed in the plan\'s gaps.</div>')


field_key = askedfor.field_id  # which question a control is, one id for the boards, the checks and what was asked


def with_part_words(fields: list) -> list:
    """Each Address row with its parts' labels and placeholders (flowFormFieldAddress reads both from the part fields)."""
    out, row = [], None
    for f in fields:
        if f.get("control") == "Address" and f.get("variant") == "Address":
            f = row = {**f, "part_placeholders": {}, "part_labels": {}, "country_locked": True}
        elif planrules.is_address_part(f) and row is not None:
            hint, part = built.text(built.keys(f), "placeholder__c"), ADDRESS_PARTS.get(f.get("variant"))
            row["country_locked"] = row["country_locked"] and part != "country"
            if hint and part:
                row["part_placeholders"][part] = hint
            if part and built.part_label(f):
                row["part_labels"][part] = built.part_label(f)
        out.append(f)
    return out


def row_marks(section: dict) -> list:
    """The sensitive marks of questions drawn together in one component, each named."""
    return [sensitive_tag(f, named=True) for f in sensitive.marked(section)]


def row_rules(fields: list, ctx: Ctx, section_rule) -> list:
    """The rules of questions drawn together in one component (a Repeater's card, a matrix's rows), each named."""
    return [tag(f"{f.get('label')}: {conditions.describe(f['condition'], ctx.index, 'field')}")
            for f in fields if f.get("condition") and f["condition"] != section_rule and not planrules.is_address_part(f)]


def field_node(f: dict, ctx: Ctx, section_rule, hide_label: bool, section: dict | None = None) -> dict | None:
    if planrules.is_address_part(f):
        return None  # the Address row draws the whole component
    w = f.get("widths") or [12, 12, 12]
    inner = control_node(f, hide_label) if f.get("status") != "gap" else None
    inner = inner or gap_card(f)
    own = f.get("condition") or f.get("component_rule")
    badge = tag(conditions.describe(own, ctx.index, "field")) if own and own != section_rule else None
    if not badge and f.get("required_when"):  # always shown, required only when its rule holds (issue 549)
        badge = tag(conditions.describe_required(f["required_when"], ctx.index))
    inner["field"] = field_key(f)  # which question this is, for the parity check
    lacks = tag(chatcreates.not_shown(f["add_values"])) if chatcreates.lacking(f) else None  # drawn, and said not to be there yet (issue 712)
    inside = [sensitive_tag(c, named=True) for c in (f.get("repeater") or {}).get("columns") or []]
    heading = None
    if section and inner.get("t") == "FTK.Address":  # the form hides an address's label and draws its part's title as a heading
        inner["p"]["labelHidden"] = True
        part = built.address_part(section, f)
        heading = heading_node(headings.inner(part, ctx.tokens, ctx.theme), ctx, "address") if part else None
    prompt = (f.get("config") or {}).get("fieldPrompt__c")  # a prompt above the input (help.prompt), as flowFormPrompt draws it
    prompt = el("FTK.FieldPrompt", {"message": prompt}) if prompt else None
    return el("FTK.Column", {"large": w[0], "medium": w[1], "small": w[2]}, badge, lacks, sensitive_tag(f), inside, heading, prompt, inner)


def hides_label(section: dict) -> bool:
    """One field under the section's own text: the text is the long label, so the field's label is hidden. A plain
    checkbox keeps its label, which is the option beside the box."""
    shown = [f for f in section.get("fields") or [] if not planrules.is_address_part(f)]
    return bool(section.get("rich_text")) and len(shown) == 1 and shown[0].get("control") != "Checkbox"


SHAPE_WORDS = {"metadata": "Metadata component", "record": "Record component", "json": "JSON on this section"}


def component_note(section: dict, ctx: Ctx) -> dict | None:
    comp = ctx.components.get(section.get("component")) or {}
    match = dict(comp.get("catalog_match") or {})
    match["name"] = comp.get("name") or match.get("name")
    match["packaged"] = str(match["name"]).startswith("FlowToolKit__")
    name = reusedcomponent.label(match)  # its label, never its API name (issue 674)
    adds = reusedcomponent.adds_words(comp.get("adds"))
    text = {"reuse": f"Reuses {reusedcomponent.called(match)}" + (f", which also asks {adds}" if adds else ""), "extend": f"Extends {name} with {len(comp.get('add_fields') or [])} field(s)",
            "shared-new": f"New shared component{': ' + name if name else ''}",
            "flow-section": f"Flow Section, built by build-flow-section{': ' + str(section.get('FlowApiName__c')) if section.get('FlowApiName__c') and not section.get('name_proposed') else ''}",
            "custom-lwc": f"Custom LWC section, built by build-custom-lwc{': ' + str(section.get('lwcComponentName__c')) if section.get('lwcComponentName__c') and not section.get('name_proposed') else ''}",
            }.get(comp.get("decision"))
    shape = comp.get("shape") or (comp.get("catalog_match") or {}).get("shape") or (comp.get("catalog_match") or {}).get("kind")
    if shape in SHAPE_WORDS and comp.get("decision") != "update":
        if comp.get("decision") == "form-only":
            text = None if shape == "json" else f"{SHAPE_WORDS[shape]}, this form only"
        else:
            text = (text + " · " if text else "") + SHAPE_WORDS[shape].lower()
    # Where a mapped component's answers land is build detail for the field audit and the design notes, not a caption on
    # the artboard the partner reviews as their form ("on Contact, mapped to Form Submission" read as stray text there).
    if comp.get("decision") == "update":  # a change every other user of the component sees: a dark tag, not a quiet note
        n = len((comp.get("usage") or {}).get("consumers") or [])
        return tag(f"Updates shared component {name}, reaches {n} templates and components")
    suggestion = library_suggestion(comp, planrules.is_built(ctx.plan))
    if suggestion:
        text = f"{text} · {suggestion}" if text else suggestion
    return raw(f'<p class="fd-component">{esc(text)}</p>') if text else None


def library_suggestion(comp: dict, in_org: bool = False) -> str | None:
    """A component library match not answered yet (issue 545): named as a suggestion over the section drawn new, never
    swapped in; build-template's build question names it: a close one is reused unless they say new, any other built new unless they name it. A form
    that is in the org already (`in_org`) keeps its sections, so there every match is only asked."""
    match = comp.get("library_match") or {}
    if not match.get("name") or match.get("answer") or comp.get("decision") == "reuse":
        return None
    if reusedcomponent.by_default(match) and not in_org:
        adds = reusedcomponent.adds_words((match.get("holds") or {}).get("adds"))
        return (f"Suggested: reuse {reusedcomponent.called(match)} ({reusedcomponent.percent(match)}), reused when you build unless you say to build it new"
                + (f". It also asks {adds}" if adds else ""))
    return f"Suggested: reuse {reusedcomponent.called(match)}" + (f" ({reusedcomponent.percent(match)})" if match.get("score") else "") + ", asked when you build"


def placeholder_section(section: dict, ctx: Ctx) -> list:
    flow = section.get("Component_Type__c") == "Flow"
    said = tocreate.part(section, ctx.plan)
    shown = section.get("Header_Title__c") or section.get("Title__c") if section.get("name_proposed") else section.get("FlowApiName__c") if flow else section.get("lwcComponentName__c")
    kind = "Flow Section" if flow else "Custom Lightning Web Component"
    builder = "build-flow-section" if flow else "build-custom-lwc"
    return [el("FTK.Column", {"large": 12, "medium": 12, "small": 12},
               raw(f'<div style="border: 2px dashed #6b6b6b; border-radius: 8px; padding: 16px; font-size: 15px; line-height: 1.5; color: #353535">'
                   f'<strong>{esc(kind)}: {esc(shown or "to be named")}</strong>'
                   f'<br><strong>What it does:</strong> {esc(said["does"])}<br><strong>What it looks like:</strong> {esc(said["looks"])}<br><strong>What it updates:</strong> {esc(said["updates"])}<br>'
                   f'<span style="font-size: 13px">Drawn as a placeholder; {builder} builds it after the template.'
                   f'{" It asks the questions below." if section.get("fields") else ""} '
                   f'{esc(not_there_yet(section, ctx.plan))}</span></div>'))]


def not_there_yet(section: dict, plan: dict) -> str:
    """What is missing until this section's flow or component is made, and the payment that waits for it (issue 712)."""
    word = "flow" if section.get("Component_Type__c") == "Flow" else "component"
    waits = paymentstep.waits_for(plan)
    here = waits and waits["name"] in (section.get("FlowApiName__c"), section.get("lwcComponentName__c"))
    return (f"This {word} is made on its own. Until it is in your org{' and turned on' if word == 'flow' else ''}, nothing works out what this section fills in."
            + (f" {partwords.BY_FILE}." if word == "flow" else "")
            + (f" {paymentstep.waiting(waits)}." if here else ""))


def payment_node(ctx: Ctx) -> dict | None:
    """The payment step as a marked placeholder after the last page's sections: the package takes payment after the form,
    so the canvas shows only that it is required, and when."""
    payment = paymentstep.step(ctx.plan)
    if payment is None:
        return None
    rule = payment.get("condition")
    when = conditions.describe(rule, ctx.index).replace("Shows when", "Required when") if rule else "Left for later: not required yet" if paymentstep.later(payment) else "Required on every submission"
    waits = paymentstep.waits_for(ctx.plan)
    waits = f"<br><strong>{esc(paymentstep.waiting(waits))}.</strong>" if waits else ""
    card = raw(f'<div style="border: 2px dashed #6b6b6b; border-radius: 8px; padding: 16px; font-size: 15px; line-height: 1.5; color: #353535">'
               f'<strong>Payment</strong><br>{esc(when)}. {esc(payamount.said(ctx.plan))}.{waits}<br><span style="font-size: 13px">Drawn as a placeholder: the package takes payment after '
               f'the form (Payment Required{", Payment Conditions" if rule else ""} on the template); the payment page itself is not part of this design.</span></div>')
    return el("div", {}, tag(when) if rule else None, card)


def section_body(section: dict, fields: list, ctx: Ctx) -> list:
    rule = section.get("condition")
    hide = hides_label(section)
    body = []
    if section.get("rich_text"):
        text = el("FTK.RichText", {"variant": section.get("rich_text_variant") or "default", "html": planrules.display_markup(section["rich_text"], ctx.plan)})
        closed = next((p["title"] for p in built.parts(section) if p.get("accordion")), None)  # closed under its title, as the build writes it
        body.append(el("FTK.Column", {"large": 12, "medium": 12, "small": 12},
                       el("FTK.Section", {"accordion": True, "title": closed}, el("FTK.Column", {"large": 12, "medium": 12, "small": 12}, text)) if closed else text))
    if section.get("Component_Type__c") in ("Flow", "Lightning Web Component"):
        body += placeholder_section(section, ctx)  # then its questions and their choices, so none is only named (issue 656)
        if not fields:
            return body
    if section.get("component_type") in planrules.REPEATING:
        table = section.get("component_type") == "Table"  # a Table's window draws each question with its own rule
        window = [el("FTK.Column", {"large": 12, "medium": 12, "small": 12}, table_window(section, ctx))] if table else []
        rules = row_marks(section) + ([] if table else row_rules(fields, ctx, rule))
        return body + [el("FTK.Column", {"large": 12, "medium": 12, "small": 12}, rules, repeat_node(section))] + window
    if section.get("inner_type") == "likertSection" and fields:
        ranking = section.get("matrix") == "ranking"
        mode = "Number" if ranking or section.get("Likert_Mode__c") == "Number" else "Picklist"
        scale = [str(i) for i in range(1, len(fields) + 1)] if ranking else [o["label"] for o in conditions.options_of(fields[0])]
        matrix = el("FTK.LikertMatrix", {"mode": mode, "label": section.get("Header_Title__c") or "", "scale": scale,
                                         "rows": [{"id": f.get("source_id") or f.get("field"), "label": f.get("label"), "required": bool(f.get("required"))} for f in fields]})
        if section.get("Survey_Section__c"):
            matrix = el("FTK.SurveyScope", {}, el("FTK.SurveyQuestion", {"active": True, "section": True, "total": 1,
                                                                          "required": True if any(f.get("required") for f in fields) else None}, matrix))
        return body + [el("FTK.Column", {"large": 12, "medium": 12, "small": 12}, row_marks({"fields": fields}), row_rules(fields, ctx, rule), matrix)]
    asked = with_part_words(fields)
    items = [(f, field_node(f, ctx, rule, hide, {**section, "fields": asked})) for f in asked]
    items = [(f, n) for f, n in items if n]
    if section.get("Survey_Section__c"):
        cards = [el("FTK.SurveyQuestion", {"position": i, "total": len(items), "active": True, "required": True if f.get("required") else None}, n)
                 for i, (f, n) in enumerate(items, 1)]
        return body + [el("FTK.Column", {"large": 12, "medium": 12, "small": 12}, el("FTK.SurveyScope", {}, cards))]
    return body + [n for _, n in items]


def on_brand(value, ctx: Ctx):
    """A heading color as the canvas binds it: the brand follows the canvas's brand control, any other color is fixed."""
    return BRAND if str(value).lower() == str(ctx.style["brand"]).lower() else value


def heading_colors(look: dict, ctx: Ctx) -> dict:
    """A heading's colors as the kit takes them, from what the package draws (headings.py)."""
    return {"headerBackground": look["band"], "headerGradient": True if look["gradient"] else None, "titleColor": on_brand(look["title_color"], ctx),
            "subtitleColor": on_brand(look["subtitle_color"], ctx), "iconColor": on_brand(look["icon_color"], ctx)}


def section_props(look: dict, ctx: Ctx, section: dict) -> dict:
    """A titled section's FTK.Section props. A frame's border is the section border color; a heading with no frame has its
    line in the heading's own."""
    divider = look["style"] == "divider"
    framed = look["frame"] in ("box", "shadow")
    return {"title": look["title"], "subtitle": look["subtitle"], "icon": look["icon"], "frame": look["frame"],
            "headerStyle": "classic" if divider else look["style"], "headerDisplay": "Divider" if divider else None,
            "dividerStyle": (section.get("Header_Divider_Style__c") or "line") if divider else None, **heading_colors(look, ctx),
            "borderColor": ctx.frame if framed else on_brand(look["rule_color"], ctx), "borderSize": 2,
            "dividerColor": pagewords.line(ctx.plan, ctx.tokens)["color"] if divider else None, "brandColor": look["brand"] if divider else None}


def sample(text, ctx: Ctx, index: int | None, template_header: bool = False) -> str:
    """Words with their $Page, $Section and $Template merge fields as the form fills them in on page `index` (the
    letterhead.merge_sample pattern): the canvas shows the page's own label, its place and the template's values."""
    page = ctx.pages[index] if index is not None and index < len(ctx.pages) else None
    return letterhead.context_sample(text, page=page, template={**ctx.template, **ctx.built}, number=index + 1 if page is not None else None,
                                     count=len(ctx.pages) if page is not None else None, template_header=template_header)


def page_look(plan: dict, page: dict, tokens: dict, ctx: Ctx | None = None) -> dict | None:
    """A page's own heading as the form shows it: the build's fields (headings.page), each merge field filled in for this page."""
    look = headings.page(built.page_header(page), tokens, headings.theme(plan))
    if not look:
        return None
    ctx = ctx or Ctx(plan)
    index = next((i for i, p in enumerate(ctx.pages) if p is page), None)
    fill = {key: sample(look[key], ctx, index) for key in ("title", "subtitle", "kicker", "lead", "footer") if look.get(key)}
    return {**look, **fill, "tags": [sample(t, ctx, index) for t in look.get("tags") or []]}


def heading_node(look: dict, ctx: Ctx, kind: str) -> dict:
    """A page's heading, or the one an address's own part draws: the same package header, on its own. A Stacked page header
    (hero) draws its pretitle, body, badges and footer too."""
    stacked = look["style"] == "hero"
    node = el("FTK.PageHeader", {"headerStyle": look["style"], "title": look["title"], "subtitle": look["subtitle"], "icon": look["icon"],
                                 "kicker": look.get("kicker") or None if stacked else None, "lead": look.get("lead") or None if stacked else None,
                                 "tags": look.get("tags") or None, "tagsPosition": look.get("tags_position") if look.get("tags") else None,
                                 "footer": look.get("footer") or None,
                                 "bottomMargin": "slds-m-bottom_small" if kind == "address" else None,
                                 **heading_colors(look, ctx), "ruleColor": on_brand(look["rule_color"], ctx)})
    return {**node, "heading": kind}


def section_node(section: dict, fields: list, ctx: Ctx, continued: bool = False) -> dict:
    """One section as it will be built, inside a suggestion's box while a suggestion it holds is not answered."""
    kinds = suggestions.early(ctx.plan, section)
    node = built_section(section, fields, ctx, continued)
    if not continued:  # which section this is, for the check that what was asked is on the board (asboard.py)
        node["section"] = askedfor.section_id(section)
    return suggestions.framed(kinds, node) if kinds else node


def built_section(section: dict, fields: list, ctx: Ctx, continued: bool = False) -> dict:
    title = section.get("Header_Title__c") if section.get("Show_Header__c") is not False else None
    if continued and title:
        title = f"{title} (continued)"
    body = section_body({**section, "rich_text": None} if continued else section, fields, ctx)
    frame_name = section.get("Section_Frame__c") or ("box" if title else "clean")
    if title:
        shown = {**section, "Header_Title__c": title, "Section_Frame__c": frame_name}
        if continued:
            shown.pop("Header_Subtitle__c", None)
        node = {**el("FTK.Section", section_props(headings.section(shown, ctx.tokens, ctx.theme), ctx, section), body), "heading": "section"}
    else:
        node = el("FTK.Section", {"frame": frame_name, "showHeader": False, "borderColor": ctx.frame, "borderSize": 2}, body)
    if section.get("Field_Set_Show_Divider__c") and not continued:
        # The section's own divider (Show Divider): above its fields at Divider Position top, else below them
        rule = {**el("FTK.Divider", {"variant": section.get("Divider_Style__c") or "line", "label": section.get("Divider_Title__c") or None,
                                     "borderColor": pagewords.line(ctx.plan, ctx.tokens)["color"],
                                     "brandColor": headings.divider_brand(ctx.theme, ctx.tokens)}), "divider": True}
        node = el("div", {}, rule, node) if section.get("Divider_Position__c") == "top" else el("div", {}, node, rule)
    note = None if continued else component_note(section, ctx)
    if section.get("condition"):
        node = el("div", {"class": "fd-gate"}, tag(conditions.describe(section["condition"], ctx.index)), node)
    return el("div", {}, note, node) if note else node


def words_node(key: str, markup: str, ctx: Ctx) -> dict:
    """A page's or the footer's own words, at the size the form shows them: its Text size does not reach them."""
    return {**el("div", {"style": f"--ftk-font-scale: {pagewords.scale(ctx.tokens):g}"}, el("FTK.RichText", {"html": markup})), "words": key}


def page_words(ctx: Ctx, page: dict, keys: tuple) -> list:
    out = [words_node(key, markup, ctx) for key, markup in pagewords.around(page, keys)]
    index = next((n for n, p in enumerate(ctx.pages) if p is page), None)
    for node in out:
        node["c"][0]["says"] = [says(index, node["words"], "html"), *([says(index, "Description__c", "html", whole=False)] if _describes(page, node["c"][0]["p"]["html"]) else [])]
    return out


def _describes(page: dict, text) -> bool:
    """These words say the page's description: its merge field, or the same words."""
    said = pagewords.plain(page.get("Description__c"))
    return bool(said) and (built.writtenform.PAGE_DESCRIPTION in str(text or "") or said in pagewords.plain(text))


HEADING_WORDS = {"Header_Title__c": "title", "Header_Subtitle__c": "subtitle", "Header_Kicker__c": "kicker", "Header_Lead__c": "lead", "Header_Footer__c": "footer"}


def page_heading(look: dict, ctx: Ctx, page: dict, index: int) -> dict:
    """A page's heading, which knows where in it the page's name and description stand."""
    node, head = heading_node(look, ctx, "page"), built.page_header(page)
    there = [(field, prop) for field, prop in HEADING_WORDS.items() if node["p"].get(prop)]
    return {**node, "says": [*(says(index, "Page_Label__c", prop, whole=False) for field, prop in there if built.writtenform.PAGE_LABEL in str(head.get(field) or "")),
                             *(says(index, "Description__c", prop, whole=False) for field, prop in there if _describes(page, head.get(field)))]}


def footer_node(ctx: Ctx) -> dict | None:
    """The packaged footer, which ends every page and the review screen: its line, wider than the page's words, then its text."""
    if not ctx.footer:
        return None
    return {**el("div", {"style": "margin: 40px -28px 0"}, el("FTK.Divider", {"variant": "line", "borderColor": ctx.footer["color"], "ruleSize": 2}),
                 el("div", {"style": "padding: 8px 13px 32px"}, words_node(pagewords.FOOTER_TEXT, ctx.footer["text"], ctx))), "footer": True}


def aside(text: str | None) -> dict | None:
    """A line above the card, for the review: the form does not show it."""
    return raw(f'<p style="margin: 0; font-size: 13px; color: #353535">{esc(text)}</p>') if text else None


def picture_asides(ctx: Ctx) -> list:
    """Above a card that shows the banner: which of the plan's pictures is not drawn as the form shows it, and why."""
    return [aside(note) for note in picture_lines(ctx)]


def picture_lines(ctx: Ctx) -> list[str]:
    return built.picture_notes(ctx.plan, ctx.images) if getattr(ctx, "pictures", None) else []


# ---------------------------------------------------------------- heights
def words_height(markup) -> int:
    blocks = [plain_text(b) for b in re.split(r"</div>|</p>|</li>|</h\d>|<br ?/?>", str(markup or ""))]
    return sum(8 + 24 * math.ceil(len(b) / 120) for b in blocks if b)


def footer_height(ctx: Ctx) -> int:
    return 110 + words_height(ctx.footer["text"]) if ctx.footer else 0


def field_height(f: dict) -> int:
    c, v = f.get("control"), f.get("variant")
    n = len(conditions.options_of(f))
    if f.get("status") == "gap":
        return 90
    if chatcreates.lacking(f):  # its tag, over the question
        return 34 + field_height({k: v for k, v in f.items() if k != "add_values"})
    if c == "Repeater":
        cols = (f.get("repeater") or {}).get("columns") or []
        return 120 + 70 * math.ceil(sum((col.get("widths") or [6])[0] for col in cols) / 12)
    if c == "Address":
        return 270 if v == "Address" else 0
    if c == "TextArea":  # the label, then the box at its minimum height (the package's own two lines when unset)
        return 93 + max(57, int(re.sub(r"\D", "", str((f.get("config") or {}).get(planrules.TEXTAREA_HEIGHT) or "")) or 0))
    if c == "FileUpload":
        return 130
    if c == "ImageUpload":
        return 150
    if c == "SignaturePad":
        return 260
    if c == "Checkbox":
        return 130 if v == "attestation" else 44
    if c == "MultiPicklist":
        return 50 + n * 30
    if c == "Picklist" and v in ("surveybuttons", "radio", "radiolist"):
        return 50 + n * 46
    if c == "Picklist" and v == "separatedbuttons":
        return 80 if n <= 4 else 120
    return 76 + (22 if f.get("help") else 0) + (28 if f.get("condition") or f.get("required_when") else 0) + (26 if sensitive.mark(f) else 0)


def text_height(rich: str) -> int:
    blocks = [b for b in re.split(r"</div>|</p>|</li>", rich) if b.strip()]
    lines = sum(max(1, math.ceil(len(html.unescape(re.sub(r"<[^>]+>", "", b))) / 125)) for b in blocks)
    return int((40 + 24 * lines + 14 * rich.count("<p")) * 1.15)


def section_height(section: dict, fields: list) -> int:
    part = 290 if section.get("Component_Type__c") in ("Flow", "Lightning Web Component") else 0  # its placeholder, over the questions it asks
    if section.get("component_type") in planrules.REPEATING:
        body = 220 + 200 + sum(field_height(f) for f in fields) if section.get("component_type") == "Table" else 120 + 70 * math.ceil(
            sum(w if isinstance(w, int) else 4 for w in ((c.get("widths") or [6])[0] for c in planrules.repeat_columns(section))) / 12)
    elif section.get("inner_type") == "likertSection":
        body = 70 + sum(46 + 22 * (len(f.get("label") or "") // 40) for f in fields) + (110 if section.get("Survey_Section__c") else 0)
    elif section.get("Survey_Section__c"):
        body = sum(field_height(f) + 110 for f in fields if not planrules.is_address_part(f))
    else:
        rows, row, used = [], [], 0
        for f in fields:
            if planrules.is_address_part(f):
                continue
            w = planrules.large(f)
            w = w if isinstance(w, int) else 4  # shrink: about a third of the row for the estimate
            if used + w > 12:
                rows.append(row)
                row, used = [], 0
            row.append(f)
            used += w
        if row:
            rows.append(row)
        body = part + sum(max(field_height(f) for f in r) for r in rows)
    rich = section.get("rich_text")
    if rich and section.get("rich_text_collapsed"):
        body += 56  # one closed accordion row
    elif rich:
        body += text_height(rich)
    head = 96 if section.get("Header_Title__c") else 8
    gate = 50 if section.get("condition") else 0
    note = 24 if section.get("component") else 0
    if section.get("component_type") in planrules.REPEATING or section.get("inner_type") == "likertSection":
        note += 26 * len(sensitive.marked(section))
    return head + body + gate + note + (44 if (section.get("Section_Frame__c") or "box") != "clean" else 8)


def split_section(section: dict, room: float) -> list:
    """A section taller than a part is split between its fields, its title repeated with "(continued)"."""
    fields = section.get("fields") or []
    if section_height(section, fields) + 20 <= room or len(fields) < 2 or section.get("component_type") in planrules.REPEATING:
        return [(section, fields, False)]
    pieces, cur = [], []
    for f in fields:
        if cur and section_height(section, cur + [f]) + 20 > room:
            pieces.append((section, cur, bool(pieces)))
            cur = []
        cur.append(f)
    pieces.append((section, cur, bool(pieces)))
    return pieces


def height_scale(ctx: Ctx) -> float:
    """What the height estimates are multiplied by: 1.04 at the package's own look, and more for what someone asked for. Text or
    inputs at 150% add 0.18 (the banner, the frames and the gaps stay as tall as they are). The gap under a row of fields is
    12px of an estimated 76, so spacing at 125% adds 0.04, and a line spacing of 1.875 for the design system's 1.5 adds 0.02:
    the three together are the 1.28 the estimates were first measured at (issue 664)."""
    asked = ctx.style["form_style"]
    size = max(tokens.percent(asked.get(label) or "100%") for label in ("Text size", "Input size"))
    line = str({k.removeprefix("--ftk-"): v for k, v in ctx.style["advanced"].items()}.get("line-height") or "")
    lines = float(line) if re.fullmatch(r"\d+(?:\.\d+)?", line) else 1.5  # a length (24px) is close to the design system's own
    return 1.04 + (size - 1) * 0.365 + (tokens.percent(asked.get("Field spacing") or "100%") - 1) * 0.16 + (lines - 1.5) * 0.053


def page_chunks(ctx: Ctx, page: dict) -> list:
    """The page's sections in artboard-sized parts: [(pieces, height)], balanced, each under the cap. A suggestion's card is a
    piece of its own after the section it goes under: (kind, None, False). The first part carries the banner, indicator and any page heading; the last the button bar."""
    header = built.page_header(page)
    stacked = header.get("Header_Style__c") == "hero"  # a pretitle, a display title and a body of a few lines
    head_h = 64 + 230 + ((110 + (40 if header.get("Header_Kicker__c") else 0) + (30 + words_height(header.get("Header_Lead__c")) if header.get("Header_Lead__c") else 0)
                          + (50 if header.get("Header_Tags__c") else 0)) if stacked else 110 if header.get("Header_Title__c") else 0) + (70 if ctx.indicator in ("base", "path") else 0) + (
        60 if page.get("condition") else 0) + (30 if hidden_description(ctx, page) else 0) + sum(
        8 + words_height(text) for _, text in pagewords.around(page, pagewords.ABOVE)) + (50 * len(pagewords.notes(ctx.plan, ctx.tokens)) if page is ctx.pages[0] else 0) + 40 * len(
        picture_asides(ctx))
    cont_h, foot_h = 124, 140 + sum(8 + words_height(text) for _, text in pagewords.around(page, pagewords.BELOW)) + footer_height(ctx) + (
        max(80, words_height(paymentstep.waiting(waits))) if (waits := paymentstep.waits_for(ctx.plan)) else 0)
    scale = height_scale(ctx)
    limit = BUDGET / scale
    pieces = []
    for s in page.get("sections") or []:
        box = 190 if suggestions.early(ctx.plan, s) else 0
        pieces += [(piece, section_height(piece[0], piece[1]) + box + 20) for piece in split_section(s, limit - cont_h - foot_h)]
        pieces += [((kind, None, False), suggestions.HEIGHTS[kind]) for kind in suggestions.under(ctx.plan, page, s)]
    total = head_h + sum(h for _, h in pieces) + foot_h
    parts = [([p for p, _ in pieces], total)]
    for n in range(max(1, math.ceil(total / limit)), len(pieces) + 2):
        target, parts, cur, h = total / n, [], [], head_h
        for piece, sh in pieces:
            if cur and h + sh / 2 > target and len(parts) < n - 1:
                parts.append((cur, h))
                cur, h = [], cont_h
            cur.append(piece)
            h += sh
        parts.append((cur, h + foot_h))
        if all(height <= limit for _, height in parts) or n > len(pieces):
            break
    return [(p, max(400, int(math.ceil(h * scale / 20) * 20))) for p, h in parts]


# ---------------------------------------------------------------- boards
def part_name(base: str, n: int) -> str:
    return f"{base}.dc.html" if n == 1 else f"{base}-part{n}.dc.html"


def stage_labels(ctx: Ctx) -> list:
    """The steps the indicator names: every page's label, and the review screen's when the form has one (formTemplate
    adds it to its pages, so it counts and shows as a step)."""
    labels = [p.get("Page_Label__c") or f"Page {i}" for i, p in enumerate(ctx.pages, 1)]
    return labels + ([ctx.built["Review_Page_Label__c"]] if ctx.review else [])


def hidden_description(ctx: Ctx, page: dict) -> str | None:
    """A page description the page itself does not show: Description__c is only on the stages overview's cards, so outside
    stages mode it is kept on the page record. None in stages mode, or when the page's header or its own words say all of it."""
    description, said = plain_text(page.get("Description__c")), pagewords.plain(page.get("Description__c"))
    words = [pagewords.plain(text) for _, text in pagewords.around(page, pagewords.ABOVE + pagewords.BELOW)]
    head = built.page_header(page)
    shown = (said == pagewords.plain(head.get("Header_Subtitle__c")) or any(said in text for text in words)
             or built.writtenform.PAGE_DESCRIPTION in str(head.get("Header_Lead__c") or ""))  # the Stacked header's body is the description
    return None if ctx.stages or not description or shown else description


def bar(ctx: Ctx, back: str | None, forward: dict) -> dict:
    """The button bar as formTemplate builds it: Back, Save Progress on every page when Allow_Save_Progress__c is on (the
    review screen included), then the forward button. The footer indicators sit inside it."""
    position = ctx.built.get("Buttons_Position__c") or planrules.button_position(ctx.plan)
    alignment = ctx.built.get("Button_Alignment__c") or ("center" if ctx.stages else "spread")
    current = forward.pop("current", None)
    footer = steps(ctx, ctx.indicator, current) \
        if str(ctx.indicator or "").startswith("footer") else None
    return el("FTK.Buttons", {"position": position, "alignment": alignment, "saveProgress": True if ctx.save else None, "backLabel": back, **forward}, footer)


def submit_label(ctx: Ctx) -> str:
    return ctx.template.get("Submit_Button_Label__c") or planrules.submit_default(ctx.plan)


def buttons(ctx: Ctx, index: int, last: bool) -> dict:
    labels = stage_labels(ctx)
    if ctx.stages:  # inside a step the package shows Return, Save Progress, Mark Complete; the review step submits
        return bar(ctx, "Return", {"nextLabel": "Mark Complete", "submitLabel": submit_label(ctx), "current": labels[index]})
    back = labels[index - 1] if index > 0 else None
    before = [says(index - 1, "Page_Label__c", "back-label")] if index > 0 else []
    if not last:
        return {**bar(ctx, back, {"nextLabel": ctx.pages[index].get("Button_Label__c") or "Continue", "submitLabel": submit_label(ctx), "current": labels[index]}),
                "says": [*before, says(index, "Button_Label__c", "next-label")]}
    review = {"reviewNext": True, "reviewLabel": ctx.built["Review_Page_Button_Label__c"]} if ctx.review else {}
    return {**bar(ctx, back, {"lastPage": True, "submitLabel": submit_label(ctx), **review, "current": labels[index]}), "says": before}


def stage_rail(ctx: Ctx, current: str) -> dict | None:
    return el("div", {"class": "form-card", "style": "width: 300px; flex: none; padding: 24px 16px; box-sizing: border-box"},
              steps(ctx, "vertical", current)) if ctx.rail else None


def stage_top(ctx: Ctx, current: str) -> dict | None:
    return el("div", {"style": "padding: 16px 40px 0"}, steps(ctx, ctx.indicator, current)) \
        if ctx.indicator in ("base", "path") else None


def steps_note(ctx: Ctx) -> str:
    """Dots and the footer styles show a step's name only on hover, so the source line names them in order."""
    return f" · steps: {', '.join(stage_labels(ctx))}" if ctx.indicator and not ctx.rail else ""


def page_boards(ctx: Ctx, index: int) -> list:
    page = ctx.pages[index]
    labels = stage_labels(ctx)
    chunks = page_chunks(ctx, page)
    split = ctx.stages or ctx.rail  # the banner above, then the page card (beside the vertical indicator when it shows)
    width = STAGES_WIDTH if ctx.rail else FORM_WIDTH
    boards = []
    for n, (pieces, height) in enumerate(chunks, 1):
        first, final = n == 1, n == len(chunks)
        end = index == len(ctx.pages) - 1 and final
        look = page_look(ctx.plan, page, ctx.tokens, ctx) if first else None
        heading = page_heading(look, ctx, page, index) if look else None
        sections = [suggestions.card(ctx.plan, s) if fields is None else section_node(s, fields, ctx, continued) for s, fields, continued in pieces]
        pay = payment_node(ctx) if end and not ctx.review and not ctx.stages else None  # a form with a review screen: on it
        if pay:
            sections.append(pay)
            height += 220
        foot = buttons(ctx, index, end and not ctx.stages) if final else None
        above = page_words(ctx, page, pagewords.ABOVE) if first else []
        below = [*page_words(ctx, page, pagewords.BELOW), footer_node(ctx)] if final else []
        notes = []
        if ctx.multipage:
            notes.append(f" · page {index + 1} of {len(ctx.pages)}")
        if ctx.stages:
            notes.append(f" · stages mode, step {index + 1}")
        if len(chunks) > 1:
            notes.append(f" · part {n} of {len(chunks)}")
        line = source_line(ctx, "".join(notes) + steps_note(ctx))
        rule = tag(f"Whole page: {conditions.describe(page['condition'], ctx.index)}") if first and page.get("condition") else None
        kept = hidden_description(ctx, page) if first else None
        kept = [{**aside(f"Page description, kept on the page record and not shown on this page: {kept}"), "says": [says(index, "Description__c", whole=False)]} if kept else None,
                *(aside(note) for note in (pagewords.notes(ctx.plan, ctx.tokens) if first and index == 0 else [])),
                *(picture_asides(ctx) if first else [])]
        body = el("div", {"class": "form-body"}, heading, above, sections, below)
        if split:
            top = el("div", {"class": "form-card"}, banner(ctx, index)) if first else None
            card = el("div", {"class": "form-card", "style": "flex: 1; min-width: 0"}, stage_top(ctx, labels[index]) if first else None, body, foot)
            inner = [line, *kept, rule, top, el("div", {"style": "display: flex; gap: 24px; align-items: flex-start"}, stage_rail(ctx, labels[index]), card)]
        else:
            inner = [line, *kept, rule, el("div", {"class": "form-card"}, banner(ctx, index) if first else None, stage_top(ctx, labels[index]) if first else None,
                                          body, foot)]
        title = f"{page.get('Page_Label__c') or ctx.title}" + (f" (page {index + 1} of {len(ctx.pages)})" if ctx.multipage else "")
        base = f"{ctx.slug}-p{index + 1}" if ctx.multipage else ctx.slug
        boards.append({"name": part_name(base, n), "title": title + (f" (part {n} of {len(chunks)})" if len(chunks) > 1 else ""),
                       "w": width, "h": height, "tree": form_style(ctx, frame(width, height, inner)), "interactive": True, "page": index})
    return boards


def stages_board(ctx: Ctx) -> dict:
    stages = []
    for page in ctx.pages:
        titled = [{"title": s["Header_Title__c"], "description": s.get("Header_Subtitle__c") or ""} for s in page.get("sections") or [] if s.get("Header_Title__c")]
        stages.append({"title": page.get("Page_Label__c"), "description": page.get("Description__c") or "", "status": "todo",
                       "hasStarted": False, "progress": 0, "time": page.get("Estimated_Time__c") or planrules.page_minutes(page),
                       "startLabel": page.get("Button_Label__c") or "Start", "conditional": True if page.get("condition") else None,
                       "substeps": titled if len(titled) >= 2 else []})  # the accordion lists sections only when two or more are titled
    height = int(math.ceil((520 + 170 * len(stages) + 44 * sum(len(s["substeps"]) for s in stages)) / 20) * 20)
    # The overview shows the template's header (the banner) in place of its plain title and subtitle (the template's Name and
    # Form_Template_Subtitle__c) with Stage_Mode_Layout__c Display Template Header, and only then (formTemplateStages): never both
    header = "Display Template Header" in str(ctx.template.get("Stage_Mode_Layout__c") or "")
    asides = picture_asides(ctx) if header else []  # said only above a card that shows the banner
    height = min(max(height, 1200) + (80 if ctx.save else 0) + 40 * sum(1 for p in ctx.pages if p.get("condition"))
                 + 40 * len(asides), CAP)
    # The overview's bar holds Save Progress; its submit button appears once every required step is complete
    foot = el("FTK.Buttons", {"position": ctx.built.get("Buttons_Position__c") or "Docked", "alignment": ctx.built.get("Button_Alignment__c") or "center",
                              "buttons": [{"label": "Save Progress", "variant": "brand-outline", "iconName": "utility:save", "iconPosition": "right"}]}) if ctx.save else None
    rules = [tag(f"{p.get('Page_Label__c')}: {conditions.describe(p['condition'], ctx.index)}") for p in ctx.pages if p.get("condition")]
    subtitle = None if header else (plain_text(ctx.template.get("banner", {}).get("subtitle")) or None)
    overview = {**el("FTK.StagesOverview", {"title": "" if header else ctx.title, "subtitle": subtitle, "stages": stages}),
                "says": [says(n, key, "stages", n, prop) for n in range(len(stages))
                         for key, prop in (("Page_Label__c", "title"), ("Description__c", "description"), ("Button_Label__c", "startLabel"))]}
    tree = form_style(ctx, frame(FORM_WIDTH, height, source_line(ctx, " · stages mode" + (" with Save Progress" if ctx.save else "")), el("div", {}, rules) if rules else None, asides,
                                 el("div", {"class": "form-card"}, banner(ctx) if header else None,
                                    el("div", {"class": "form-body"}, overview), foot)))
    return {"name": f"{ctx.slug}-stages.dc.html", "title": "Stages overview (start screen)", "w": FORM_WIDTH, "h": height, "tree": tree}


def review_type(f: dict) -> str:
    c, v = f.get("control"), f.get("variant")
    return {"NumberInput": "currency" if v == "currency" else "double", "DateInput": "date", "FileUpload": "fileupload",
            "Checkbox": "boolean", "MultiPicklist": "multipicklist"}.get(c) or ("tel" if c == "FormattedInput" and v == "phone" else "string")


def sensitive_list(marks: list) -> dict:
    """The form's sensitive questions, above the review screen's card and outside it: the built screen does not show them."""
    rows = "".join(f'<li style="margin: 0">{esc(label)} ({esc(why)})</li>' for label, why in marks)
    return raw('<div style="font-size: 13px; line-height: 1.5; color: #353535"><span class="fd-sensitive">Sensitive questions on this form</span>'
               f'<ul style="margin: 0; padding-left: 20px">{rows}</ul>'
               '<p style="margin: 4px 0 0">Each is asked as you have it. This note is for your review: people filling in the form do not see it.</p></div>')


def review_boards(ctx: Ctx) -> list:
    """The review screen a form with Enable_Review_Screen__c ends on, stages or not: every page's questions by section,
    answers empty, then the real submit. Its heading and line are the template's own (Review_Page_Label__c, Subtitle__c)."""
    rows, waiting, at = [], suggestions.unanswered(ctx.plan), {}
    for index, page in enumerate(ctx.pages):
        sections = []
        for s in page.get("sections") or []:
            fields = [{"label": f.get("label"), "value": "", "type": review_type(f)} for f in s.get("fields") or []
                      if not planrules.is_address_part(f) and id(f) not in waiting]
            if fields:
                sections.append({"title": s.get("Header_Title__c") or "", "showHeader": bool(s.get("Header_Title__c")), "fields": fields})
        if sections:
            rows.append({"label": page.get("Page_Label__c"), "sections": sections})
            at[id(rows[-1])] = index
    page_h = lambda p: 52 + 64 * len(p["sections"]) + 36 * sum(len(s["fields"]) for s in p["sections"])
    marks = sensitive.listed(ctx.pages)
    chunks, cur, h = [], [], 520 + (70 + 22 * len(marks) if marks else 0) + 40 * len(picture_asides(ctx))
    for p in rows:
        if cur and h + page_h(p) > BUDGET:
            chunks.append((cur, h))
            cur, h = [], 260
        cur.append(p)
        h += page_h(p)
    chunks.append((cur, h))
    title, width = ctx.built["Review_Page_Label__c"], STAGES_WIDTH if ctx.rail else FORM_WIDTH
    back = "Return" if ctx.stages else stage_labels(ctx)[len(ctx.pages) - 1]
    out = []
    for n, (pages, height) in enumerate(chunks, 1):
        final = n == len(chunks)
        height = int(math.ceil((height + (footer_height(ctx) if final else 0)) / 20) * 20)
        foot = bar(ctx, back, {"lastPage": True, "submitLabel": submit_label(ctx), "current": title}) if final else None
        if foot and not ctx.stages:
            foot["says"] = [says(len(ctx.pages) - 1, "Page_Label__c", "back-label")]
        answers = {**el("FTK.ReviewPage", {"title": plain_text(title), "subtitle": plain_text(ctx.built["Review_Page_Subtitle__c"]), "pages": pages}),
                   "says": [says(at[id(p)], "Page_Label__c", "pages", i, "label") for i, p in enumerate(pages)]}
        pay = payment_node(ctx) if final else None
        if pay:
            height += 220
        split = ctx.stages or ctx.rail
        head = [banner(ctx), stage_top(ctx, title)] if n == 1 else [None, None]
        body = el("div", {"class": "form-body"}, answers, pay,
                  footer_node(ctx) if final else None)
        if split:
            card = el("div", {"class": "form-card", "style": "flex: 1; min-width: 0"}, head[1], body, foot)
            inner = [el("div", {"class": "form-card"}, head[0]) if head[0] else None,
                     el("div", {"style": "display: flex; gap: 24px; align-items: flex-start"}, stage_rail(ctx, title), card)]
        else:
            inner = [el("div", {"class": "form-card"}, head, body, foot)]
        if n == 1:
            inner = [sensitive_list(marks) if marks else None, *picture_asides(ctx), *inner]
        note = " · review screen, the last step" + (f" · part {n} of {len(chunks)}" if len(chunks) > 1 else "") + steps_note(ctx)
        tree = form_style(ctx, frame(width, height, source_line(ctx, note), inner))
        out.append({"name": part_name(f"{ctx.slug}-review", n), "title": f"{plain_text(title)} (last step)" + (f" (part {n} of {len(chunks)})" if len(chunks) > 1 else ""),
                    "w": width, "h": height, "tree": tree, "interactive": True, "review": True})
    return out


def source_boards(ctx: Ctx, screenshot_url: str | None, screenshot_size: tuple) -> list:
    """The original form beside its redesign: its screenshot (an uploaded canvas image) cut into windows under the cap, or the
    source's questions in order. None for a brief, which has no source to show."""
    src = ctx.plan.get("source") or {}
    if (src.get("platform") or "brief") == "brief":
        return []
    fields = planrules.source_questions(ctx.ir)
    url = src.get("url")
    link = f' · <a href="{esc(url)}" target="_blank" rel="noopener">open the source form</a>' if url else ""
    counted = f" · {len(fields)} questions" if fields else ""  # nothing captured yet is not a source with no questions
    head = (f'<h1 style="margin: 0; font-size: 36px; font-weight: 600">Original form: {esc(ctx.title)}</h1>'
            f'<p style="margin: 0; font-size: 15px">{esc(src.get("platform"))} {esc(src.get("form_id") or "")}{counted}{link}</p>')
    parts = []
    if screenshot_url and screenshot_size[0]:
        w, h = screenshot_size
        shown = int(h * 1000 / w)
        window = BUDGET - 260
        count = max(1, math.ceil(shown / window))
        for n in range(1, count + 1):
            win = min(window, shown - (n - 1) * window)
            parts.append((head + (f'<p style="margin: 0; font-size: 13px">Part {n} of {count}</p>' if count > 1 else "")
                          + f'<div style="width: 1000px; height: {win}px; overflow: hidden; border: 1px solid #d9d9d9; background: #ffffff">'
                          f'<img src="{esc(screenshot_url)}" alt="{esc(ctx.title)}, the source form" style="display: block; width: 1000px; height: auto; '
                          f'margin-top: -{(n - 1) * window}px"></div>', win + 260))
    elif fields:
        rows = [f'<tr style="border-bottom: 1px solid #e5e5e5"><td style="padding: 6px 8px; width: 70%">{esc(" ".join(str(f["label"]).split()))}'
                f'{" *" if f.get("required") else ""}</td><td style="padding: 6px 8px">{esc(f.get("input_type") or f.get("tag") or "")}'
                f'{(" · " + str(len(f["options"])) + " options") if f.get("options") else ""}</td></tr>' for f in fields]
        per = (BUDGET - 320) // 40
        chunks = [rows[i:i + per] for i in range(0, len(rows), per)]
        for n, chunk in enumerate(chunks, 1):
            note = "No screenshot of the source yet: its questions in order, * required." + (f" Part {n} of {len(chunks)}." if len(chunks) > 1 else "")
            parts.append((head + f'<p style="margin: 0; font-size: 13px">{note}</p><table style="width: 100%; border-collapse: collapse; font-size: 14px">'
                          + "".join(chunk) + "</table>", 320 + 40 * len(chunk)))
    else:
        parts.append((head + '<p style="margin: 0; font-size: 14px">No screenshot or question list captured; open the source with the link above.</p>', 400))
    out = []
    for n, (inner, h) in enumerate(parts, 1):
        h = int(math.ceil(h / 20) * 20)
        tree = el("div", {"style": f"width: 1100px; min-height: {h}px; box-sizing: border-box; padding: 40px 50px; display: flex; flex-direction: column; "
                                   f"gap: 14px; background: #ffffff; color: #353535; font-family: {ctx.style['font_css']}"}, raw(inner))
        out.append({"name": part_name(f"{ctx.slug}-source", n), "title": f"Original form: {ctx.title}" + (f" (part {n} of {len(parts)})" if len(parts) > 1 else ""),
                    "w": 1100, "h": h, "tree": tree})
    return out


@orglogo.marked
def form_boards(ctx: Ctx, screenshot_url: str | None = None, screenshot_size: tuple = (0, 0)) -> list:
    """One form's boards in canvas order: the source, the stages start screen, each page, the review screen."""
    out = source_boards(ctx, screenshot_url, screenshot_size)
    if ctx.stages:
        out.append(stages_board(ctx))
    for i in range(len(ctx.pages)):
        out += page_boards(ctx, i)
    if ctx.review:
        out += review_boards(ctx)
    return out


def sample_message(markup: str, plan: dict) -> str:
    sample = (plan.get("emails") or {}).get("sample_merge") or {}
    return re.sub(r"\{\{(\w+)\}\}", lambda m: esc(sample.get(m.group(1), m.group(0))), markup or "")


def plain_text(markup) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", str(markup or ""))).strip()


def confirmations_board(ctxs: list) -> dict:
    """Each form's confirmation message, and under it the closed message (Offline_Message__c) the form shows when it is
    not active, both as the build writes them."""
    ctx0 = ctxs[0]

    def card_h(markup):
        blocks = [html.unescape(re.sub(r"<[^>]+>", "", b[1])) for b in re.findall(r"<(p|li)\b[^>]*>(.*?)</\1>", markup or "", re.S)] or [markup or ""]
        return 260 + sum(36 * max(1, math.ceil(len(b) / 50)) + 24 for b in blocks)

    def closed_h(markup):
        return 420 + 26 * max(1, math.ceil(len(plain_text(markup)) / 50)) if markup else 0

    def email_body_is_message(c):
        # The body the build writes on a form that sends no confirmation email (build-template's respondenttexts.py)
        return bool(not planrules.sends_confirmation(c.plan) and not c.template.get("Email_Template_Body_Confirmation__c")
                    and c.template.get("Confirmation_Page_Message__c"))
    rows = [ctxs[i:i + 3] for i in range(0, len(ctxs), 3)]
    h = int(math.ceil((96 + sum(max(card_h(c.template.get("Confirmation_Page_Message__c")) + closed_h(c.template.get("Offline_Message__c"))
                                    + 40 * email_body_is_message(c) for c in row) + 32 for row in rows)) / 20) * 20)
    h = min(max(h, 800), CAP)

    def closed(c):
        message = c.template.get("Offline_Message__c")
        if not message:
            return None
        return [raw('<p style="margin: 16px 0 0; font-size: 14px; color: #353535">When the form is closed</p>'),
                el("div", {"class": "form-card", "style": "padding: 8px"},
                   el("FTK.TemplateState", {"state": "inactive", "templateName": c.template.get("Name") or c.title, "message": message}))]

    def email_later(c):
        if not email_body_is_message(c):
            return None
        return raw('<p style="margin: 8px 0 0; font-size: 14px; color: #353535">If the confirmation email is turned on later, it sends this text.</p>')
    cards = [el("div", {"style": "display: flex; flex-direction: column; gap: 8px"},
                raw(f'<h2 style="margin: 0; font-family: {esc(c.style["heading_font_css"])}; font-size: 28px; color: {c.style["heading_color"]}; font-weight: 400">'
                    f'{esc(c.title)}</h2>'),
                el("div", {"class": "form-card", "style": "padding: 8px"},
                   el("FTK.ConfirmationPage", {"message": sample_message(planrules.display_markup(c.template.get("Confirmation_Page_Message__c"), c.plan), c.plan)})),
                email_later(c), closed(c))
             for c in ctxs]
    tree = form_style(ctx0, el("div", {"style": f"width: 1800px; min-height: {h}px; box-sizing: border-box; padding: 48px; display: grid; "
                                                "grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 32px; align-content: start"}, cards))
    return {"name": "Confirmations.dc.html", "title": "Confirmation and closed messages", "w": 1800, "h": h, "tree": tree}


EMAIL_USES = (("confirmation", "Confirmation email (Email_Template_Name_Confirmation__c)"),
              ("saved", "Save Progress email (Email_Template_Name_Saved__c)"),
              ("resume", "Resume link email, stages button (Email_Template_Name_Resume_Form__c)"))


def email_boards(ctxs: list, images: dict) -> list:
    cards = []
    for c in ctxs:
        emails = c.plan.get("emails") or {}
        sample = emails.get("sample_merge") or {}
        for key, use in EMAIL_USES:
            email = emails.get(key)
            if not email:
                continue
            # The letterhead holds the pictures the plan names, as the form does, and no photo of the package's
            drawn = {role: images.get(role) for role in ("logo", "banner") if c.pictures.get(role, "shown") == "shown"}
            body = letterhead.inner_body(letterhead.html(email, drawn, emails.get("letterhead") or {},
                                                         {**c.style, "brand": c.style["brand"] if planrules.brand_asked(c.plan) else letterhead.DEFAULT_BRAND}))
            cards.append(raw(f'<div style="display: flex; flex-direction: column; gap: 8px"><h2 style="margin: 0; font-size: 24px; font-weight: 400; '
                             f'color: {c.style["heading_color"]}">{esc(c.title)}</h2><p style="margin: 0; font-size: 14px; color: #353535">{esc(use)} · '
                             f'<strong>{esc(email.get("name", ""))}</strong> · Subject: {letterhead.merge_sample(esc(email.get("subject", "")), sample)}</p>'
                             f'<div style="background: {c.style["background"]}; border-radius: 8px">{letterhead.merge_sample(body, sample)}</div></div>'))
    if not cards:
        return []
    per = 3 * ((BUDGET - 100) // 1350)
    chunks = [cards[i:i + per] for i in range(0, len(cards), per)]
    out = []
    for n, chunk in enumerate(chunks, 1):
        rows = math.ceil(len(chunk) / 3)
        h = 1400 if rows == 1 else 1350 * rows
        tree = el("div", {"style": f"width: 2100px; min-height: {h}px; box-sizing: border-box; padding: 48px; display: grid; "
                                   "grid-template-columns: repeat(3, 640px); gap: 40px 34px; align-content: start"}, chunk)
        out.append({"name": part_name("Emails", n), "title": "Email templates (Lightning, on Form Submission)" + (f" (part {n} of {len(chunks)})" if len(chunks) > 1 else ""),
                    "w": 2100, "h": h, "tree": tree})
    return out


AUDIT_COLUMNS = ["Form", "Source ID", "Label", "Control", "Object", "Field", "Component", "Placement", "Status", "Page", "Section", "Sensitive", tocreate.NEEDS]


def repeat_name(section: dict, field: dict | None = None) -> str:
    """The name a repeating block's rows go by: the Repeater or Table section's title, or a repeating question's label."""
    if field is not None:
        return str(field.get("label") or section.get("Header_Title__c") or section.get("Title__c") or "Repeater")
    if section.get("component_type") in planrules.REPEATING:  # each row its own Form Submission (repeating-data, Rows in and out)
        return str(section.get("Header_Title__c") or section.get("Title__c") or section.get("component_type"))
    return ""


def on_row(row: list, name: str) -> list:
    """An audit row for a question asked once per row: named by its block, never a row's own source id (reference_1_phone
    is only the first row's), and its record is the row's own submission, never the main one's (issue 467)."""
    row = list(row)
    row[1], row[4] = f"{name}, each row", f"{row[4]}, each {name} row its own"
    row[5] = f"{row[5]} on the {name} row" if row[5] else row[5]
    return row


# The Address component's own row is the block, bound to the record's Id by the package (consistency._block); it saves no
# answer. The audit read "Address block -> Id" as a field mapping (issue 469), so its row says the block and its parts.
ADDRESS_ROW_FIELD = "none: the block itself, no answer of its own"
ADDRESS_ROW_PLACEMENT = "the Address block; each of its parts, the rows below, lands on its own field"
UX_ONLY_FIELD = f"none: {consistency.UX_ONLY}"  # the switch's packaged field is read by the section rule, never saved to a record
UX_ONLY_STATUS = "not saved"


def is_address_row(f: dict) -> bool:
    return f.get("control") == "Address" and (f.get("variant") or "Address") == "Address" and planrules._bare(f.get("field")) == "Id"


def audit_rows(ctx: Ctx) -> list:
    rows, waiting = [], suggestions.unanswered(ctx.plan)
    for page in ctx.pages:
        for s in page.get("sections") or []:
            comp = ctx.components.get(s.get("component")) or {}
            comp_text = f"{comp.get('decision', '')} {comp.get('name') or ''}".strip() + (f" ({comp['shape']})" if comp.get("shape") else "")
            block = repeat_name(s)
            for f in s.get("fields") or []:  # Address parts are listed too: each lands on its own field
                if id(f) in waiting:
                    continue
                block_row = is_address_row(f)
                # The board draws Field and Status, never Placement (audit_boards, shown): a UX-only question (the second address's
                # switch, Q54) said "not saved" only in Placement, so the board showed it mapped and supported (issue 481)
                ux = bool(f.get("ux_only"))
                base =[ctx.title, f.get("source_id") or "", f.get("label") or "", f"{f.get('control')} · {f.get('variant') or 'standard'}",
                        f.get("object") or "Form_Submission__c",
                        ADDRESS_ROW_FIELD if block_row else UX_ONLY_FIELD if ux else f.get("field") or "", comp_text,
                        ADDRESS_ROW_PLACEMENT if block_row else consistency.UX_ONLY if ux else f.get("placement") or "",
                        UX_ONLY_STATUS if ux else f.get("status") or "",
                        page.get("Page_Label__c") or "", s.get("Header_Title__c") or "(follows the section above)", sensitive.mark(f) or "", tocreate.words(f)]
                cols = (f.get("repeater") or {}).get("columns")
                if cols:
                    for col in cols:
                        rows.append(on_row([base[0], col.get("source_id") or "", col.get("label") or "", f"Repeater column · {col.get('type', 'text')}",
                                            col.get("object") or base[4], col.get("field") or "", comp_text, *base[7:11], sensitive.mark(col) or "", tocreate.words(col)],
                                           repeat_name(s, f)))
                else:
                    rows.append(on_row(base, block) if block else base)
    return rows


def row_lines(ctx: Ctx) -> list[str]:
    """One plain line per repeating block for the field audit's head: each row is its own Form Submission under the main
    one, and rows of people keep their questions on the row's own Contact 2 fields (repeating-data, Rows out). That is the
    design, never a second use of the main submission's Contact 2 (the emergency contact's): said, so nobody reads it so."""
    lines = []
    for page in ctx.pages:
        for s in page.get("sections") or []:
            blocks = [(repeat_name(s), planrules.repeat_columns(s))] if repeat_name(s) else []
            blocks += [(repeat_name(s, f), (f.get("repeater") or {}).get("columns") or []) for f in s.get("fields") or []
                       if (f.get("repeater") or {}).get("columns")]
            for name, cols in blocks:
                labels = [str(c.get("label")) for c in cols if c.get("label")]
                people = [str(c.get("label")) for c in cols if c.get("label") and "Contact2_" in str(c.get("field") or "")]
                lines.append(f"{name}, each row its own submission under the main one: {', '.join(labels)}"
                             + (f"; {', '.join(people)} on the row's Contact 2 fields, never the main submission's" if people else "") + ".")
    return lines


def audit_boards(rows: list, style: dict, form_count: int, repeats: list | tuple = ()) -> list:
    per = max(1, (BUDGET - 260 - 36 * len(repeats)) // 38)
    chunks = [rows[i:i + per] for i in range(0, len(rows), per)] or [[]]
    out = []
    shown = [0, 1, 2, 3, 5, 6, 8, 9] + [n for n in (11, 12) if any(r[n] for r in rows)]
    for n, chunk in enumerate(chunks, 1):
        h = int(math.ceil((260 + len(chunk) * 38 + 36 * len(repeats)) / 20) * 20)
        bg = {"gap": "#fde2e2", "verify": "#fff8c4"}
        head = "".join(f'<th style="padding: 6px 8px">{esc(AUDIT_COLUMNS[i])}</th>' for i in shown)
        body = "".join(f'<tr style="background: {bg.get(r[8], "#ffffff")}; border-bottom: 1px solid #e5e5e5">'
                       + "".join(f'<td style="padding: 5px 8px">{esc(r[i])}</td>' for i in shown) + "</tr>" for r in chunk)
        part = f" (part {n} of {len(chunks)})" if len(chunks) > 1 else ""
        markup = (f'<h1 style="margin: 0; font-size: 44px; color: {style["heading_color"]}; font-weight: 400">Field audit: where every answer lands{part}</h1>'
                  f'<p style="margin: 0; font-size: 14px">{len(rows)} fields across {form_count} form(s). Yellow: a field that needs to be created, with what it is and where its answers live, or a '
                  f'setting to check. Red: a gap the package cannot do yet. The same rows are in field-audit.csv.</p>'
                  + "".join(f'<p style="margin: 0; font-size: 14px">{esc(line)}</p>' for line in repeats)
                  + f'<table style="width: 100%; border-collapse: collapse; font-size: 12px"><thead><tr style="background: #353535; color: #ffffff; '
                  f'text-align: left">{head}</tr></thead><tbody>{body}</tbody></table>')
        tree = el("div", {"style": f"width: 1800px; min-height: {h}px; box-sizing: border-box; padding: 48px; display: flex; flex-direction: column; "
                                   f"gap: 16px; background: #ffffff; color: #353535; font-family: {style['font_css']}"}, raw(markup))
        out.append({"name": part_name("FieldAudit", n), "title": "Field audit" + part, "w": 1800, "h": h, "tree": tree})
    return out


def brand_board(ctx: Ctx) -> dict | None:
    """The brand as chosen: logo, colors with their roles, fonts and buttons, tone and general copy. Only what was picked."""
    board = ctx.plan.get("brand_board")
    if not board:
        return None
    s = ctx.style
    swatches = "".join(f'<div style="display: flex; flex-direction: column; gap: 6px"><div style="width: 180px; height: 96px; background: {esc(color)}; '
                       f'border: 1px solid #d9d9d9"></div><strong style="font-size: 14px">{esc(name)}</strong><span style="font-size: 13px">{esc(color)} · '
                       f'{esc(role)}</span></div>' for name, color, role in board.get("swatches") or
                       [("Brand", s["brand"], "buttons, frames"), ("Heading", s["heading_color"], "titles"), ("Accent", s["accent"], "tags"),
                        ("Background", s["background"], "page")])
    logo = ctx.image("logo")
    logo_html = f'<img src="{esc(logo)}" alt="{esc(board.get("logo_alt", "Logo"))}" style="height: 120px">' if logo else \
        '<div style="width: 120px; height: 120px; border: 2px dashed #8a8a8a; display: flex; align-items: center; justify-content: center; font-size: 13px">' \
        + ("logo not drawn" if ctx.image_tags else "logo: upload pending") + "</div>"
    copy = "".join(f'<p style="margin: 0; font-size: 16px; line-height: 1.6; max-width: 1200px">{esc(p)}</p>' for p in board.get("copy") or [])
    markup = (f'<div style="display: flex; align-items: center; gap: 28px">{logo_html}<div><h1 style="margin: 0; font-family: {esc(s["heading_font_css"])}; '
              f'font-size: 56px; color: {s["heading_color"]}">{esc(board.get("headline") or ctx.title)}</h1><p style="margin: 0; font-size: 16px">'
              f'{esc(board.get("source_line") or "")}</p></div></div>'
              f'<h2 style="margin: 0; font-size: 32px; color: {s["heading_color"]}">Colors</h2><div style="display: flex; gap: 24px; flex-wrap: wrap">{swatches}</div>'
              f'<h2 style="margin: 0; font-size: 32px; color: {s["heading_color"]}">Type and tone</h2>'
              f'<p style="margin: 0; font-family: {esc(s["heading_font_css"])}; font-size: 40px">{esc(s.get("heading_font", "Heading"))}</p>'
              f'<p style="margin: 0; font-size: 18px">{esc(s.get("font", "Body"))}: body text, labels and help.</p>'
              f'<p style="margin: 0; font-size: 16px; line-height: 1.6">{esc(board.get("tone") or "")}</p>'
              + (f'<h2 style="margin: 0; font-size: 32px; color: {s["heading_color"]}">General copy</h2>{copy}' if copy else ""))
    tree = el("div", {"style": f"width: 1600px; min-height: 1800px; box-sizing: border-box; padding: 56px; display: flex; flex-direction: column; gap: 32px; "
                               f"background: {s['background']}; color: #353535; font-family: {s['font_css']}"}, raw(markup))
    return {"name": "Main.dc.html", "title": "Brand: selected assets, copy and tone", "w": 1600, "h": 1800, "tree": tree}


HEADING_PATTERNS = {"stages": "a Stacked page header on each step, filled by the page's merge fields",
                    "banner": "the Compact banner's subtitle is each page's title (no page headers)",
                    "page": "a Stacked page header on each page: its title, what to know to fill it in"}


# A source id ("tfa_978", "q_12") is workings too: the board names questions by their words (issue 461)
WORKINGS = re.compile(r"\b[A-Za-z]+_[A-Za-z_]+\b|\b[A-Za-z]+_\d+\b|__c\b|\b\w+\.(?:json|py|md|csv)\b|--[a-z]|\b[a-z]+\[\d*\]")
NOTE_LINE = 200  # a line on the board is short enough to read beside the pages
RULE_LINE = 480  # a condition that became a narrower one, a choice a field lacks, a payment that waits: said whole, never cut (issue 712)
LEFT_OUT, LEFT_OUT_LINE = " is left out", 320  # a text left out is said with its why, so its line may be longer
NOTES_WIDTH, NOTES_TEXT, NOTES_TITLE = 900, 28, 44  # the board's type, in px: the pages' own headings are 28


def plain_note(line: str, limit: int = NOTE_LINE) -> str | None:
    """A note as the board shows it: one short line in plain words, or None when it talks about the run's own workings
    (a line that tells the person to set a plan key is for whoever edits the plan, never for the canvas)."""
    words = " ".join(str(line or "").split()).removeprefix("- ").strip()
    if not words or WORKINGS.search(words):
        return None
    return words if len(words) <= limit else words[:limit - 3].rstrip(" ,;:") + "..."


def change_line(change: dict) -> str | None:
    """One difference from the original. A text left out says why, with the page a PDF prints it on: its reason is about this
    form (issues 656 and 664), so a long text is cut and never its reason. Any other why stays in the plan: it is the house
    rule's own wording, which read as a bracketed rule on the board (issue 467)."""
    lead, what, why = "Changed from your original: ", str(change["change"]), change.get("why")
    if not why or not what.endswith(LEFT_OUT):
        return plain_note(lead + what, RULE_LINE if change.get("rule_read") else NOTE_LINE)
    text = what.removesuffix(LEFT_OUT)
    end = (f" (page {change['page']})" if change.get("page") else "") + f"{LEFT_OUT}: {why}"
    room = LEFT_OUT_LINE - len(lead + end)
    if len(text) > room:
        text = text[:max(room, 24) - 4].rstrip(" ,;:") + "..." + ("”" if text.endswith("”") else "")
    return plain_note(lead + text + end, LEFT_OUT_LINE)


def decide_lines(ctx: Ctx) -> list[str]:
    """What the person has to act on, and nothing else (issue 452): each difference from their original that is
    still there, each suggestion waiting for a yes or a no, each question and each gap. What the run decided by itself (a
    page heading's pattern, a rule's wording, who needs which permission) is in the reply and the field audit, not here."""
    from . import sourcecheck  # here: sourcecheck reads planrules, as this module does

    changes = [change_line(c) for c in ctx.plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("change")]
    lines = []
    ir = getattr(ctx, "ir", None)
    if ir and planrules.has_source_form(ctx.plan):
        try:
            findings, _ = sourcecheck.compare(ctx.plan, ir)
        except Exception:  # a read the check cannot follow: the run says so in its own line
            findings = []
        lines += [f"Differs from your original: {f.text}" for f in findings if f.severity == sourcecheck.ERROR]
        lines += script_notes(ir, ctx.plan)
    # Q59: the plain question for what no page asks, in both looks, and a marked one already in the pages
    lines += suggestions.notes(ctx.plan)
    lines += [suggestions.starter_line(ctx.plan, ir)]  # issue 546: a note, never an ask ("" when none is named)
    lines += [availability.line(ctx.plan)]  # issue 544: the window and format checks, one line, never a question
    lines += [f"Question: {q.get('ask')}" for q in ctx.plan.get("questions") or [] if isinstance(q, dict) and q.get("ask")]
    lines += [f"Still needed: {g.get('feature')}: {g.get('needed')}" for g in ctx.plan.get("gaps") or [] if isinstance(g, dict)]
    # The required signature is an assumption the person may undo (form-type-rules, Always rules; issue 465)
    lines += [f"Assumed: {assumed}" for assumed in (planrules.signature_assumption(ctx.plan), planrules.address_assumption(ctx.plan)) if assumed]
    lines += [str(n) for n in ctx.plan.get("notes") or []]
    lines += [ctx.org_style] if getattr(ctx, "org_style", None) else []
    waits = paymentstep.waits_for(ctx.plan)
    whole = [f"Payment: {paymentstep.waiting(waits)}."] if waits else []
    whole += [f"Flow: {line}" for line in partwords.design(ctx.plan, how=False)]
    whole += [f"Choices to settle: {line}" for line in closing.choices(ctx.plan)] + picture_lines(ctx)
    return [line for line in [*changes, *(plain_note(line, RULE_LINE) for line in whole), *map(plain_note, lines)] if line]


# Issue 556: the built form saves only the styles asked for and takes the org's Form Style defaults for the rest (build-template
# brandstyles.form_tokens), so once the org read (org-catalog, after the first canvas) finds defaults, the canvas says so
ORG_STYLE_LINE = ("Your org has Form Style defaults (Global Styles tab): the built form takes them for every style not asked "
                  "for here, so it can look different from this drawing.")
ORG_STYLE_KEYS = ("color_primary", "color_on_primary", "font_family", "font_family_heading")  # catalog brand_kit.style_defaults


def org_style_line(plan: dict, base) -> str | None:
    """ORG_STYLE_LINE when the plan's catalog (intake.catalog, beside the plan or in a folder above it) found Form Style
    defaults in the org; None with no catalog, a catalog that cannot be read, or none saved."""
    named = str((plan.get("intake") or {}).get("catalog") or "").strip()
    if not named or base is None:
        return None
    folder = pathlib.Path(base).resolve()
    path = next((f / named for f in (folder, *folder.parents) if (f / named).is_file()), None)
    try:
        catalog = json.loads(path.read_text()) if path else {}
        style = (catalog.get("brand_kit") or {}).get("style_defaults") or {}
    except (OSError, ValueError, AttributeError):
        return None
    return ORG_STYLE_LINE if isinstance(style, dict) and any(style.get(k) for k in ORG_STYLE_KEYS) else None


def script_notes(ir: dict, plan: dict | None = None) -> list[str]:
    """What a fillable PDF's scripts do that a page cannot show (issue 536): a question required only when another answer
    holds and the plan could not write as its required_when (issue 549: it has a show rule too, or is always required), a
    calculated answer, and a script the read could not follow, kept whole in the read so it is never silently dropped.
    In plain words only: a box's internal name (amount_a) would read as the run's workings and be left off."""
    written = {f.get("source_id") for page in (plan or {}).get("pages") or [] for s in page.get("sections") or []
             for f in s.get("fields") or [] if f.get("required_when")}
    def plain(text) -> str:
        return " ".join(str(text or "").replace("_", " ").split())

    fields = ir.get("fields") or []
    labels = {str(f.get("id")): plain(f.get("label_as_printed") or f.get("label") or f.get("id")) for f in fields}
    boxes = {str(f.get("pdf_field_name")): labels[str(f.get("id"))] for f in fields if f.get("pdf_field_name")}
    lines = [f"Your original makes \u201c{labels.get(str(c.get('element_id')), plain(c.get('element_id')))}\u201d required only when "
             f"{plain(c.get('reads_as')) or 'another answer holds'}: say whether it is required whenever it shows, or always."
             for c in ir.get("conditions") or [] if c.get("action") == "require" and c.get("element_id") not in written]
    lines += [f"Your original calculates \u201c{labels.get(str(f.get('id')))}\u201d as {plain(f['calculation_reads_as'])}: built as a "
              "formula that recalculates as people type." for f in fields if f.get("calculation_reads_as")]
    for script in ir.get("custom_scripts") or []:
        if isinstance(script, dict) and script.get("unread"):
            box = script.get("field")
            where = f"on \u201c{boxes.get(box) or plain(box)}\u201d" if box else "when it opens"
            body = " ".join(str(script.get("body") or "").split())
            line = f"Your original runs a script {where} that was not read. What does it do? Without an answer it is left out."
            room = NOTE_LINE - len(line) - 4  # its opening words beside it when the line has room and they are plain
            if room > 20 and not WORKINGS.search(body):
                line += f" ({body[:room - 3]}...)" if len(body) > room else f" ({body})"
            lines.append(line)
    return lines


NOTES_TITLE_TEXT = "For you to decide"


SUGGESTED_TITLE = "Suggested sections"
SUGGESTED_LEAD = "Not part of your form: each is added only if you say yes."


def suggested_cards(ctx: Ctx) -> list[tuple[str, str]]:
    """Issue 542: (title, why) for each section suggestion still waiting for an answer, drawn as a card on this board."""
    return [(str(s.get("title")), plain_note(s.get("why")) or "") for s in suggestions.sections(ctx.plan)]


def design_notes(ctx: Ctx) -> str | None:
    """The notes as text: the board's title and its lines, None when there is nothing to decide."""
    lines = decide_lines(ctx) + [f"Suggested section: {title}. {why}".strip() for title, why in suggested_cards(ctx)]
    return "\n".join([NOTES_TITLE_TEXT] + [f"- {line}" for line in lines]) if lines else None


def notes_board(ctx: Ctx) -> dict | None:
    """The notes beside a form's pages, as a board in type large enough to read at the size the pages are read at: the
    sticky note it replaces drew a long block of small text. A brief's suggested sections follow as cards, each with its
    one-line why (issue 542). None when there is nothing for the person to decide."""
    lines, cards = decide_lines(ctx), suggested_cards(ctx)
    if not lines and not cards:
        return None
    def text_h(line: str, size: int = NOTES_TEXT) -> int:
        return math.ceil(len(line) / int((NOTES_WIDTH - 96 - 40) / (size * 0.52))) * int(size * 1.4)
    h = 96 + NOTES_TITLE + 40 + sum(text_h(line) + 24 for line in lines)
    if cards:
        h += 40 + NOTES_TITLE + text_h(SUGGESTED_LEAD, 22) + sum(64 + text_h(t) + text_h(w, 22) for t, w in cards)
    h = min(max(int(math.ceil(h / 20) * 20), 320), CAP)
    items = "".join(f'<li style="margin: 0 0 24px">{esc(line)}</li>' for line in lines)
    tree = el("div", {"style": f"width: {NOTES_WIDTH}px; min-height: {h}px; box-sizing: border-box; padding: 48px; background: #FFF6E0; "
                               f"color: #2E2E2E; font-family: {ctx.style['font_css']}"},
              raw(f'<h2 style="margin: 0 0 40px; font-size: {NOTES_TITLE}px; line-height: 1.1; font-weight: 600">{esc(NOTES_TITLE_TEXT)}</h2>'),
              raw(f'<ul style="margin: 0; padding: 0 0 0 40px; font-size: {NOTES_TEXT}px; line-height: 1.4">{items}</ul>') if lines else None,
              suggested_node(cards) if cards else None)
    return {"name": f"{ctx.slug}-notes.dc.html", "title": NOTES_TITLE_TEXT, "w": NOTES_WIDTH, "h": h, "tree": tree}


def suggested_node(cards: list[tuple[str, str]]) -> dict:
    """The suggested sections as cards in the suggestion's own dashed frame: its name, then why forms like this have it."""
    rows = "".join('<div style="margin: 0 0 20px; border: 3px dashed #5b2a86; border-radius: 10px; background: #f5eefb; padding: 14px 16px 8px">'
                   f'<p style="margin: 0 0 6px; font-size: {NOTES_TEXT}px; font-weight: 600; color: #2b1440">{esc(title)}</p>'
                   f'<p style="margin: 0 0 6px; font-size: 22px; line-height: 1.4; color: #2b1440">{esc(why)}</p></div>'
                   for title, why in cards)
    return raw(f'<h3 style="margin: 16px 0 12px; font-size: 34px; font-weight: 600">{esc(SUGGESTED_TITLE)}</h3>'
               f'<p style="margin: 0 0 20px; font-size: 22px">{esc(SUGGESTED_LEAD)}</p>{rows}')
