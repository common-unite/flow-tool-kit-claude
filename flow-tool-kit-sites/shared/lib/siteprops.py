"""Site Design Block props, one check for the design and the build (issues 575 and 577).

* ``props_problems(props, schema)``: what in one block's props the package would not take, a key that is not a block key
  or a value it does not offer, read from the Site Blocks kit's ``tools/schema.json`` (a port of the package kit's
  validate.cjs). design-to-blocks runs it before drawing, build-site-pages before writing anything.
* ``needs_510(props)``, ``needs_511(props)``, ``page_needs(page)``, ``gate(found, version)``: what a design uses that first
  ships in Flow Tool Kit 5.10 (the Text block, the Heading block, Heading Level, the Record Card and pill colours, the
  block's object for Insert Field) or 5.11 (palette, the Record Card's figures, band, date and other new settings, its new
  types and buttons, Today and Now in a Repeater filter), and the one line a build or draw for an older org says. The
  version is the one org-catalog reads (``orgreads/ftkversion.py``).

* ``corner_tokens(style)``, ``guest_dead_buttons(page)``: the brand's corners as the tokens the blocks read, and the
  buttons that open nothing for a logged-out visitor on LWR (issue 661).
* ``unfinished(page)``: what page.json leaves the build to guess (issue 720). The design lists it, the build refuses it.

Python 3 standard library only.
"""
import json
import re

import brandvalues
import repeaterquery

# The props check, as the package's own design kit runs it: every key of a block's props is a block key, every enumerated value
# one the package offers. It reads the kit's tools/schema.json (the bundled block_schema.json has no fields, so it is skipped)
PROPS_COLLECTIONS = ("items", "bullets", "stats", "buttons", "badges", "tableColumns", "columns", "rows", "tags")
# A Record Card's own lists and the enumerated item fields the package checks in them: the figures row (Flow Tool Kit 5.11,
# recordCardConfig CARD_FIGURES: title, value and a full or short format, at most four)
CARD_COLLECTIONS = {"figures": ("format",)}
# Keys every block's JSON may hold that the schema's lists leave out: the Visibility rule, whose objectApiName is also the
# block's object (chosen first in the editor, so every rich text field offers Insert Field)
EVERY_BLOCK_KEYS = ("visibility",)
# An image source the build cannot fill: a CMS image is a ContentReference picked in Builder (showcaseImage, backgroundImage),
# and no build or deploy can create CMS content
CMS_SOURCES = ("imageSource", "backgroundImageSource")
# What an Aura Section is built with where page.json names no value, and so what the canvas draws: Builder stores a height of 300,
# which would leave a gap under every short block
AURA_SECTION_DEFAULTS = {"background": "background: rgba(0,0,0,0)", "backgroundOverlay": "rgba(0,0,0,0.5)", "contentAreaWidth": 100, "sectionHeight": 32}


def option_values(schema, options):
    listed = (schema.get("options") or {}).get(options) or [] if isinstance(options, str) else [{"value": v} for v in options or []]
    return [str(option.get("value")) for option in listed]


def button_problems(buttons, props, schema):
    """What the package leaves off of a block's or a card's buttons (siteDesignBlockConfig CARD_ONLY_BUTTON_TYPES and
    LOCATION_ONLY_BUTTON_TYPES, the editor's buttonFields; recordCardConfig buildButtons drops a button with no input)"""
    rules, problems = schema.get("buttonRules") or {}, []
    on_card = props.get("sectionType") == "recordCard"
    card_type = props.get("cardType") or "mediaTop"
    for index, button in enumerate(buttons):
        kind = button.get("type") if isinstance(button, dict) else None
        if not kind:
            continue
        if kind in (rules.get("cardOnly") or []) and not on_card:
            problems.append(f"buttons[{index}] type {kind!r} is a Record Card button: a {props.get('sectionType')} block's buttons do not offer it")
        elif kind in (rules.get("locationOnly") or []) and on_card and card_type != "location":
            problems.append(f"buttons[{index}] type {kind!r} needs a Location card's address: a {card_type} card leaves it off")
        need = (rules.get("required") or {}).get(kind)
        if need and on_card and not str(button.get(need) or "").strip():
            problems.append(f"buttons[{index}] type {kind!r} has no {need}: the live card leaves the button off. Give it {need} (a field such as "
                            + {"code": "{{Coupon_Code__c}}", "documentId": "{{ContentDocumentId}}", "phone": "{{Phone}}"}.get(need, "{{Field}}") + ")")
    return problems


def figure_problems(value, schema):
    """A Record Card's figures: a list of figure objects, at most recordCardConfig CARD_FIGURES.max (the card draws no more)"""
    listed = json.loads(value) if isinstance(value, str) and value.strip() else value
    if listed in (None, ""):
        return []
    if not isinstance(listed, list):
        return ["figures is not a JSON list of figures ([{\"title\": ..., \"value\": ..., \"format\": \"short\"}])"]
    problems = [f"figures[{index}] is not a figure object ({{\"title\", \"value\", \"format\"}})" for index, item in enumerate(listed) if not isinstance(item, dict)]
    most = (schema.get("recordCard") or {}).get("figuresMax")
    if most and len(listed) > most:
        problems.append(f"figures has {len(listed)} figures: a card shows at most {most}, and leaves the rest off")
    return problems


# A Record Card's content as page.json names it, and the slot of recordCardConfig CARD_TYPES it goes in. What each card type draws comes
# from the package (schema.json recordCard.slots, written by tools/compile_site_blocks.py); the rest of a type's slots are looks and switches
CARD_CONTENT = {"imageAsset": "image", "imageUrl": "image", "items": "rows", "badges": "tags", "figures": "showFigures",
                **{key: key for key in ("image", "eyebrow", "title", "subtitle", "description", "meta", "cornerTag", "badge", "value", "valueSuffix", "rows", "tags",
                                        "buttons", "date", "dateLabel", "endDate", "progressCurrent", "progressTotal", "stageField", "stageValues", "barPercent",
                                        "barStart", "barEnd", "barCurrent", "bandTitle", "bandField", "doneField", "countdownEnded", "avatarLabel", "locationAddress",
                                        "stubLabel", "stubNumber", "stubCode")}}
SLOT_NAMES = {"rows": "items", "tags": "badges", "showFigures": "figures"}
# Content the package leaves off until its switch says so (recordCardConfig buildCard), and what the switch must say. A card that sets the
# switch to something else chose to leave it off
CARD_SWITCHES = (("figures", "showFigures", "true"), ("date", "showDate", "true"), ("barPercent", "showProgressBar", "true"), ("barCurrent", "showProgressBar", "true"),
                 ("stageField", "progressStyle", '"stages"'), ("image", "avatarType", '"image"'))
# The parts of a card its Features menu turns off, content and all, with "false" (recordCardConfig FEATURES, 5.11). Which type has which part is
# the package's own list (schema.json recordCard.slots switches); true, or nothing, shows the part when it has content
PART_SWITCHES = ("showImage", "showBadge", "showCornerTag", "showValue", "showRows", "showTags", "showFooter", "showButtons")


def turned_off(card):
    """The parts one card turns off"""
    return [key for key in PART_SWITCHES if card.get(key) in (False, "false")]


def said(names, last="and"):
    return ", ".join(names[:-1]) + f" {last} " + names[-1] if len(names) > 1 else "".join(names)


ADDRESS_PARTS = ("addressStreet", "addressCity", "addressState", "addressPostalCode", "addressCountry")


def address_parts(card):
    """A Location card with its address field split into the parts the package draws (recordCardConfig addressPartTokens). The package's editor
    saves them beside locationAddress when an admin picks the field; without them the live card says there is no address on file"""
    found = ONE_FIELD.fullmatch(str((card or {}).get("locationAddress") or "").strip())
    if not found:
        return card
    name = found.group(1)
    fields = [name[:-3] + part for part in ("__Street__s", "__City__s", "__StateCode__s", "__PostalCode__s", "__CountryCode__s")] if name.endswith("__c") else \
        [(name[:-7] if name.endswith("Address") else name) + part for part in ("Street", "City", "State", "PostalCode", "Country")]
    return dict(card, **{part: "{{" + field + "}}" for part, field in zip(ADDRESS_PARTS, fields)})


ONE_FIELD = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def saved_problems(card, part):
    """What a card as it is saved holds and the live page does nothing with, seen on a published page (issue 834). A sample record is no such card:
    it gives the values the fields would"""
    found = []
    if part != "sample" and card.get("cardType") == "location" and card.get("locationAddress") and not ONE_FIELD.fullmatch(str(card["locationAddress"]).strip()):
        found.append("locationAddress is one address field of the record, such as {{MailingAddress}}: with a typed address the live card says \"No address on file\", "
                     "with no map and no Directions. Put a typed address in the description, with a url button to its map page")
    if part == "block" and "showButtons" in turned_off(card):
        found.append("showButtons turns nothing off on a Record Card block, only on a Repeater's card: leave buttons out instead")
    return found


def slot_problems(card, schema):
    """What a Record Card holds that its card type leaves off, in one line that says what the type does draw (issue 834)"""
    kinds = (schema.get("recordCard") or {}).get("slots") or {}
    chosen = card.get("cardType") or "mediaTop"
    if chosen not in kinds:
        return []

    def draws(kind):
        return kinds[kind]["slots"] + kinds[kind]["options"]

    held = {key: slot for key, slot in CARD_CONTENT.items() if card.get(key) not in (None, "", [], "[]", {})}
    if "description" in draws(chosen) and "description" not in held:
        held.pop("meta", None)  # the package draws a footer note as the description on a type without a footer
    off = [key for key, slot in held.items() if slot not in draws(chosen)]
    if off:
        labels = kinds[chosen]["labels"]
        names = [SLOT_NAMES.get(slot, slot) + (f" ({labels[slot]})" if slot in labels and slot not in SLOT_NAMES else "") for slot in draws(chosen) if slot in CARD_CONTENT.values()]
        others = [kind for kind in kinds if not kinds[kind]["retired"] and all(slot in draws(kind) for slot in held.values())]
        return [f"a {chosen} card does not draw {said(off)}: it draws {said(names)}" + (f". A {said(others[:3], 'or')} card draws everything this one holds" if others else "")]
    note = ["showFooter"] if card.get("meta") and "description" in draws(chosen) and not card.get("description") else []  # the note drawn as the description
    parts = [key for key in PART_SWITCHES if key in kinds[chosen]["switches"] + note]
    unread = [key for key in turned_off(card) if key not in parts]
    if unread:
        return [f"{said(unread)} turns nothing off on a {chosen} card" + (f": it turns off {said(parts, 'or')}" if parts else "") + ". Leave the content out instead"]
    held_slots = {slot: key for key, slot in held.items()}
    return [f"{held_slots[CARD_CONTENT[key]]} shows only with {switch} {value}: set it, or take {held_slots[CARD_CONTENT[key]]} out" for key, switch, value in CARD_SWITCHES
            if CARD_CONTENT[key] in held_slots and switch in draws(chosen) and card.get(switch) in (None, "") and not ("stripThumb" in draws(chosen) and card.get("stripThumb"))]


def props_problems(props, schema, part="block"):
    """What in one block's props the package would not take: a key that is not a block key, or a value it does not offer. ``part``: the props are
    a "block"'s, a Repeater's "card" or a "sample" record's"""
    if "fields" not in schema:
        return []
    kind = (schema.get("types") or {}).get(props.get("sectionType")) or {}
    names = {field["name"] for field in kind.get("contentFields") or []}
    # a Record Card's own settings, whose values the card checks against its own lists (iconStyle is circle or tile, never plain;
    # cardLayout is stacked or row), and a card type's own choices (Icon Lead's avatar also takes a label)
    own = {}
    if props.get("sectionType") == "recordCard":
        card = schema.get("recordCard") or {}
        own = {key: field for key, field in (card.get("fields") or {}).items() if field.get("options")}
        for key, options in ((card.get("choices") or {}).get(props.get("cardType") or "mediaTop") or {}).items():
            own[key] = dict(own.get(key) or {}, options=options)
        # a card colour takes its opacity beside it (dateColor, dateColorOpacity; cornerTagColor, badgeColor, badgeInk)
        names |= set(card.get("keys") or [])
        names |= {key + "Opacity" for key in list(names) if key.endswith(("Color", "Ink"))}
        if props.get("cardType") and props["cardType"] not in (card.get("cardTypes") or []):
            return [f"cardType {props['cardType']!r} is not a card type ({', '.join(card.get('cardTypes') or [])})"]
    problems, renderer = [], set(schema.get("rendererKeys") or []) | set(EVERY_BLOCK_KEYS)
    visibility = props.get("visibility")
    if visibility is not None and not (isinstance(visibility, dict) and isinstance(visibility.get("objectApiName", ""), str)):
        problems.append("visibility is not a rule object ({\"objectApiName\": \"Account\", ...})")

    def check(where, key, value, options):
        allowed = option_values(schema, options) if options else []
        text = str(value).lower() if isinstance(value, bool) else str(value)
        if value not in (None, "") and allowed and text not in allowed:
            problems.append(f"{where}{key} {value!r} is not a package value ({', '.join(allowed)})")

    for key in CMS_SOURCES:
        if props.get(key) == "cms":
            problems.append(f"{key} 'cms' needs a CMS image the build cannot make: use 'asset' (a packaged or uploaded Asset File) "
                            "or 'url', or leave the image out and pick the CMS image in Builder after the build")

    for key, value in props.items():
        if key == "sectionType":
            continue
        if key in PROPS_COLLECTIONS or (key in CARD_COLLECTIONS and props.get("sectionType") == "recordCard"):
            listed = as_list(value)
            if listed is None:
                problems.append(f"{key} is not a JSON list")
                continue
            if key == "figures":
                problems += figure_problems(value, schema)
            elif key == "buttons":
                problems += button_problems(listed, props, schema)
            collection = (kind.get("collections") or {}).get(key) or {}
            if key in CARD_COLLECTIONS and props.get("sectionType") == "recordCard":
                card_fields = (schema.get("recordCard") or {}).get("fields") or {}
                fields = [dict(card_fields.get(name) or {}, name=name) for name in CARD_COLLECTIONS[key]]
            else:
                fields = (schema.get("itemFields") or {}).get(key) if key in ("buttons", "badges", "tableColumns") else \
                    (collection.get("fields") or []) + [f for extra in (collection.get("mediaWhen") or {}).values() for f in extra]
            for index, item in enumerate(listed):
                for field in fields or []:
                    if isinstance(item, dict) and field.get("type") == "imageSource" and item.get(field["name"]) and not item.get("imageSource"):
                        problems.append(f"{key}[{index}] {field['name']} is not read: give imageSource \"asset\" with imageAsset, or \"url\" with imageUrl")
                    if isinstance(item, dict) and field.get("options"):
                        check(f"{key}[{index}] ", field["name"], item.get(field["name"]), field["options"])
            continue
        field = own.get(key) or (schema.get("fields") or {}).get(key)
        if not field and key not in names and key not in renderer:
            problems.append(f"{key} is not a block key")
        elif field and field.get("options"):
            check("", key, value, field["options"])
    return problems + (saved_problems(props, part) + slot_problems(props, schema) if props.get("sectionType") == "recordCard" else [])


def card_problems(card, schema, card_type=None, sample=False):
    """What in a repeater's card the package would not take or would not show: the card is a Record Card, checked as a recordCard block's props.
    ``card_type`` is the Repeater's cardType, which the card's own cardType (if any) wins over; ``sample``: a sample record's values, not the card"""
    if not isinstance(card, dict):
        return []
    return props_problems(dict(card, sectionType="recordCard", **({"cardType": card_type} if card_type and not card.get("cardType") else {})), schema, "sample" if sample else "card")


# Form (Dynamic Flow)'s own settings on a Form Slot. A template shown inline is Form (Template), which has none of them
FLOW_SLOT_KEYS = ("buttonAlignment", "hideModalHeader", "minHeight", "horizontalPadding", "verticalPadding", "topMargin", "bottomMargin", "fontSize", "labelSize",
                  "headingSize", "backgroundColor", "borderRadius")


def slot_unread(item):
    """What a Form Slot asks for that nothing draws, for the canvas and the build to say; None when it is all drawn"""
    unread = [key for key in FLOW_SLOT_KEYS if key in item]
    if not unread or item.get("flowApiName") or item.get("displayType") in ("button", "modal"):
        return None
    return (f"shows inline as Form (Template), which has no {', '.join(unread)} setting: left out "
            "(give it displayType button or modal, or a flowApiName, for Form (Dynamic Flow), which has them)")


def as_list(value):
    """A collection as a list (page.json may hold it as a JSON string); [] for anything that is not a list; None for bad JSON"""
    if isinstance(value, str):
        try:
            value = json.loads(value or "[]")
        except ValueError:
            return None
    return value if isinstance(value, list) else []


# ---- Flow Tool Kit 5.10 and 5.11 --------------------------------------------------------------------------------------
# What each version first ships, checked against the package's release tags (release/5.10.0.2, release/5.11.0.1)
# ---- Flow Tool Kit 5.10 ----------------------------------------------------------------------------------------------

NEEDS = "5.10"
# The Record Card colour overrides 5.10 added (the Date Tile badge is dateColor and dateInk), each with its opacity
CARD_COLOURS = ("dateColor", "dateInk", "tileColor", "progressColor", "stripColor", "bandColor", "avatarColor")
NEW_TYPES = {"text": "the Text block", "heading": "the Heading block"}
REGIONS = ("sections", "header", "footerContent")


def needs_510(props):
    """The 5.10 features one block's props (or a repeater's card) use, by name"""
    found = []
    if not isinstance(props, dict):
        return found
    if props.get("sectionType") in NEW_TYPES:
        found.append(NEW_TYPES[props["sectionType"]])
    if props.get("headingLevel") not in (None, ""):
        found.append("Heading Level")
    if any(props.get(key) not in (None, "") or props.get(key + "Opacity") not in (None, "") for key in CARD_COLOURS):
        found.append("the Record Card colours")
    if any(isinstance(b, dict) and (b.get("backgroundColor") or b.get("textColor")) for b in as_list(props.get("badges")) or []):
        found.append("pill colours")
    rule = props.get("visibility")
    # the block's object alone (no conditions) is the 5.10 object choice that gives rich text Insert Field; a Visibility
    # rule with conditions is older
    if isinstance(rule, dict) and rule.get("objectApiName") and not rule.get("conditions"):
        found.append("the object choice for Insert Field")
    return found


NEEDS_511 = "5.11"
# The Record Card settings 5.11 added (recordCardConfig FIELDS at release/5.11.0.1, none of them in 5.10.0.2)
CARD_511_KEYS = ("avatarLabel", "bandField", "bandInk", "bandTitle", "barCurrent", "barEnd", "barPercent", "barSource", "barStart",
                 "cardLayout", "dateLabel", "doneField", "figures", "figuresCountUp", "locationAddress", "passColor", "passColorEnd",
                 "progressStyle", "showBand", "showDate", "showFigures", "showProgressBar", "stageField", "stageValues", "stripThumb",
                 "stubCode", "stubColor", "stubIcon", "stubLabel", "stubNumber", "stubSide")
CARD_511_TYPES = ("pass", "stub", "tracker", "location")
BUTTON_511_TYPES = ("copyCode", "fileDownload", "call", "directions")
FEATURES_511 = ("palette", "the eyebrow colour", "the Record Card's 5.11 settings", "the Pass, Stub, Tracker and Location cards",
                "the Copy Code, File Download, Call and Directions buttons", "the Timeline's Dynamic state", "Today and Now in a Repeater filter")


def needs_511(props, card_type=None):
    """The 5.11 features one block's props (or a repeater's card, with the Repeater's cardType) use, by name"""
    found = []
    if not isinstance(props, dict):
        return found
    if props.get("palette") not in (None, ""):
        found.append(FEATURES_511[0])
    if props.get("eyebrowColor") not in (None, ""):
        found.append(FEATURES_511[1])
    is_card = card_type is not None or props.get("sectionType") == "recordCard"
    if is_card and any(props.get(key) not in (None, "", False, "false", "[]", []) for key in CARD_511_KEYS) or is_card and turned_off(props):
        found.append(FEATURES_511[2])
    if is_card and (props.get("cardType") or card_type) in CARD_511_TYPES:
        found.append(FEATURES_511[3])
    if any(isinstance(b, dict) and b.get("type") in BUTTON_511_TYPES for b in as_list(props.get("buttons")) or []):
        found.append(FEATURES_511[4])
    if props.get("sectionType") == "timeline" and any(isinstance(i, dict) and i.get("state") == "dynamic" for i in as_list(props.get("items")) or []):
        found.append(FEATURES_511[5])
    return found


def relative_filter(item):
    """True when a Repeater filters on Today or Now (TODAY(), NOW(+3h), {{today}}), which Flow Tool Kit 5.11 first resolves"""
    rule = item.get("filter") if isinstance(item, dict) else None
    for condition in (rule.get("conditions") or [] if isinstance(rule, dict) else []):
        value = condition.get("value") if isinstance(condition, dict) else None
        if any(repeaterquery.PACKAGE_RELATIVE.fullmatch(str(v)) for v in (value if isinstance(value, list) else [value]) if v not in (None, "")):
            return True
    return False


def version_of(name):
    """The Flow Tool Kit version a feature name first ships in"""
    return NEEDS_511 if name in FEATURES_511 else NEEDS


def needed(names):
    """The newest version a list of features needs"""
    return max((version_of(name) for name in names), key=parse, default=NEEDS)


def blocks(page, cards=True):
    """(where, props) for every block and (with cards) repeater card of a page: sections, header and footer, tab contents included"""
    for region in REGIONS:
        for s, section in enumerate(page.get(region) or [], 1):
            where = (section.get("_design") or {}).get("id") or (f"section {s}" if region == "sections" else f"{region} {s}")
            stack = [item for column in section.get("columns") or [] for item in column.get("items") or []]
            while stack:
                item = stack.pop(0)
                if item.get("kind") == "block":
                    yield where, item.get("props") or {}
                elif cards and item.get("kind") == "repeater":
                    yield where, item.get("card") or {}
                for tab in item.get("tabs") or []:
                    stack += tab.get("items") or []


def page_needs(page):
    """{feature: [where, ...]} for every 5.10 and 5.11 feature the page uses (version_of names the version)"""
    found = {}

    def add(name, where):
        found.setdefault(name, [])
        if where not in found[name]:
            found[name].append(where)

    for where, props in blocks(page):
        for name in needs_510(props) + needs_511(props):
            add(name, where)
    for where, item in repeaterquery.repeaters(page):
        if isinstance(item.get("card"), dict):
            for name in needs_511(item["card"], item.get("cardType") or item["card"].get("cardType") or "mediaTop"):
                add(name, where)
        if relative_filter(item):
            add(FEATURES_511[6], where)
    return found


# ---- The brand on a page, and what a logged-out visitor cannot open (issue 661) -----------------------------------------

def corner_tokens(style):
    """The brand's corners as the tokens the package's blocks read: cornerRadius draws the cards (and the record cards), buttonRadius
    the buttons. style: a brand kit's style, or site.json brand. Raises ValueError naming a value no page can hold"""
    tokens = {}
    for key, names in (("cornerRadius", ("--ftk-site-radius",)), ("buttonRadius", ("--ftk-site-radius-sm", "--ftk-site-radius-md"))):
        value = (style or {}).get(key)
        if value in (None, ""):
            continue
        if not isinstance(value, str) or not brandvalues.LENGTH.fullmatch(value):
            raise ValueError(f"{key} {value!r} must be a length such as 8px, 0.5rem or 999px")
        tokens.update(dict.fromkeys(names, value))
    return tokens


# The button types that open a form, a record or a flow over the page
MODAL_BUTTONS = ("formTemplate", "formSubmission", "flow", "recordForm")
# Seen on a published LWR site, logged out, on Flow Tool Kit 5.11 with a Form Template button in a hero (the package's own issue 1847);
# every block but the Record Card draws its buttons with the same component. Delete this check when the package release that fixes it is out
GUEST_BUTTON_FIX = ("a block's button that opens a form does nothing for a logged-out visitor on an LWR site, a known Flow Tool Kit problem that "
                    "publishing does not fix. Say so at the design, and open the form from a Record Card's button (on a Repeater, or one pinned "
                    "record), or put the form on the page (a Form Slot shown inline). A Form Slot shown as a button opens the form too, but as a "
                    "default blue button on a white strip: it ignores the background colour")


def guest_dead_buttons(page):
    """'<section> "<label>"' for every block button that opens a form, record or flow, except a Record Card's own"""
    found = []
    for region in REGIONS:
        for where, props in blocks({region: page.get(region)}, cards=False):
            if props.get("sectionType") == "recordCard":
                continue
            found += [f'{where} "{button.get("label") or "no label"}"' for button in as_list(props.get("buttons")) or []
                      if isinstance(button, dict) and button.get("type") in MODAL_BUTTONS]
    return found


# What a listing's page.json must say for itself, and how to say "none" on purpose
LISTING_KEYS = {"filter": "which records it lists (null for every record)", "sortField": "what it is sorted by (null for no order)",
                "emptyMessage": "what it says when there are none"}
BUTTON_TARGETS = {"flow": "flowApiName", "formTemplate": "templateId"}


def unfinished(page):
    """What page.json leaves open, one line each: a listing's filter, sort and empty message, and the flow or Form Template a button
    opens. The canvas draws none of them, so a page.json without them sent the build to work them out again (issue 720)"""
    found = []
    for where, item in repeaterquery.repeaters(page):
        if where.startswith("state "):
            continue
        missing = [f"{key}, {why}" for key, why in LISTING_KEYS.items() if key not in item]
        if missing:
            found.append(f"{where}: the Repeater on {item.get('object') or 'no object'} does not say {'; '.join(missing)}")
    for where, props in blocks(page):
        for button in as_list(props.get("buttons")) or []:
            key = BUTTON_TARGETS.get(button.get("type")) if isinstance(button, dict) else None
            if key and not str(button.get(key) or "").strip():
                found.append(f"{where}: the button \"{button.get('label') or 'no label'}\" opens a {'flow' if key == 'flowApiName' else 'Form Template'} and does not say which ({key})")
    return found


def parse(version):
    """'5.10.0.2' as (5, 10, 0, 2); None when there is no version"""
    parts = []
    for part in str(version or "").strip().split("."):
        if not part.isdigit():
            break
        parts.append(int(part))
    return tuple(parts) or None


def supports(version, needed=NEEDS):
    """True or False for a known version, None when the version is not known"""
    have = parse(version)
    return None if have is None else have[:2] >= parse(needed)[:2]


def needs_line(names):
    return f"{', '.join(names)} need Flow Tool Kit {needed(names)} or later"


def gate(found, version):
    """The one refusal line for an org below the version the design's features need (5.10 or 5.11); None when nothing is in the way"""
    found = {name: places for name, places in (found or {}).items() if supports(version, version_of(name)) is False}
    if not found:
        return None
    where = "; ".join(f"{name} ({', '.join(places)})" for name, places in found.items())
    return f"This org has Flow Tool Kit {version}: {needs_line(list(found))}. Take them out or upgrade the org first: {where}"
