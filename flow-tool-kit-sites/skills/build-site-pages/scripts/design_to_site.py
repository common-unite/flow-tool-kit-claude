#!/usr/bin/env python3
"""A page designed with the Site Blocks design system, written as Experience Builder metadata.

    python3 design_to_site.py <page.json | block folder> --bundle <site bundle folder> --page <url-name> [--title T]
        [--blocks <dir>] [--record-page] [--record-object <Object> [--record-prefix <key prefix>]]
        [--page-brand] [--entire-site [--public-yes]] [--site-config site.json] [--palette palette.json] [--brand-kit brand-kit.json]
        [--footer-support c:<component>]...

The design is a page.json from design-to-blocks, or a block folder this script wrote with --blocks (NN-name.json files
and _sections.json; files sharing a number, 10a and 10b, are one section). --bundle is the retrieved site: an LWR
DigitalExperienceBundle folder (digitalExperiences/site/<Site1>) or an Aura ExperienceBundle folder
(experiences/<Site1>). The site type is read from the folder, and a design drawn for the other type is converted (the
blocks are the same; sections and standard components change shape).

Writes the page's view and route into the bundle, and with --blocks the page as a block folder. --record-object makes
the page an object's record page on LWR: its detail route and view, plus the list and related-list companions
Experience Builder needs beside it, every record-bound component on {!Route.recordId}.

--page-brand puts the organization's fonts, colors and corners on this page alone (LWR): a CSS class on the page's Flow Tool
Kit components, whose rule and font link go in the site's head markup. No other page uses the class, so none changes.

--entire-site also writes the site-wide parts: the theme layout's header and footer, FlowToolKit LWR Support (and any
--footer-support component) in the theme footer, the branding set, the --ftk-site-* head tokens, the web font link,
the site access and the navigation menu. Their values come from, lowest first: --brand-kit (the brand kit's
brand-kit.json), --site-config (design-to-blocks' site.json: its palette, brand and shared page settings, plus title,
branding, headTokens and authenticationType), then the page itself. --palette turns "$name" values into colours.

Site access follows who the pages are for. A page whose audience in site.json includes guest needs the site open to the
public (LWR: the site's authenticationType; Aura: isAvailableToGuests in the site's config file), whether or not
site.json names authenticationType. Opening a site is never written without --public-yes, which is passed only after
the person said yes to making the site public; without it the script says the site is still members only, that a guest
lands on the login page, and what to ask.

Prints what it wrote, the deploy and publish commands, and every part of the design the site cannot take as drawn
(the deviations). Ids are stable: a rerun with the same inputs writes the same files. Python 3 standard library only.
"""
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(1, str(_SHARED_LIB))
sys.path.insert(2, str(_SHARED_LIB / "orgreads"))
import brandvalues  # noqa: E402  what each value of a brand kit may be
import ftkversion  # noqa: E402  the installed Flow Tool Kit version, as flow-tool-kit:org-catalog reads it (issue 577)
import repeaterquery  # noqa: E402  a Repeater's names and filter against the org, and shared cards (issue 595)
import siblings  # noqa: E402
import siteprops  # noqa: E402  design-to-blocks' props check, and what needs Flow Tool Kit 5.10 (issue 577)
import site_views  # noqa: E402

COLLECTIONS = {"items", "bullets", "stats", "buttons", "badges", "tableColumns", "columns"}
# Key prefixes of the standard objects a site page is usually built for; any other standard object needs --record-prefix
STANDARD_PREFIXES = {"Account": "001", "Asset": "02i", "Contact": "003", "Opportunity": "006", "Case": "500"}
# The design's Page theme as the design system's head tokens; the branding set carries the text colour
THEME_TOKENS = {"brand": "--ftk-site-brand-override", "accent": "--ftk-site-accent-override",
                "font": "--ftk-site-font-override", "headingFont": "--ftk-site-heading-font-override"}
# On the free edition a record-bound block or repeater shows content only for these objects
FREE_EDITION_OBJECTS = {"Account", "Contact", "Case", "Lead", "FlowToolKit__Form_Template__c"}
# Props that name an image by its Asset File name
IMAGE_KEYS = re.compile(r"(?:Asset|iconImage|logo)$")
# Page settings design-to-blocks keeps once in site.json "page" and every page draws
# formDynamicRepeater's Record Card Spacing (above, below and beside each card) and the sizes it takes (formDynamicRepeaterModel SPACING)
RECORD_SPACING_KEYS = ("recordSpacing", "recordSpacingBottom", "recordSpacingHorizontal")
RECORD_SPACING_SIZES = ("none", "xxx-small", "xx-small", "x-small", "small", "medium", "large", "x-large", "xx-large")
# The padding and margin round a Repeater or a Form (Dynamic Flow), in the same sizes (formDynamicRepeaterPropertyEditor, customFlowDynamicDisplayPropertyEditor)
BOX_SPACING_KEYS = ("horizontalPadding", "verticalPadding", "topMargin", "bottomMargin")
# formDynamicRepeater: cards per row (editor columnOptions), Navigation and Load More alignment (formDynamicRepeaterModel), and its defaults
REPEATER_COLUMNS = (1, 2, 3, 4, 6)
NAVIGATION_MODES = ("loadMore", "pagination", "carousel")
LOAD_MORE_ALIGNMENTS = ("start", "center", "end")
REPEATER_PAGE_SIZE = 12  # the package's own default (formGraphqlQueryBuilder pageSize), 1 to 100
# customFlowDynamicDisplay: Button Alignment (editor alignmentOptions; Right is end) and the style overrides it passes to the flow as text
FLOW_BUTTON_ALIGNMENTS = ("left", "center", "end")
FLOW_TEXT_KEYS = ("minHeight", "fontSize", "labelSize", "headingSize", "backgroundColor", "borderRadius")
# A Visibility rule (recordVisibility EMPTY_RULE): what every Flow Tool Kit site component saves in its properties as visibility
VISIBILITY_MODES, VISIBILITY_TYPES = ("showWhen", "hideWhen"), ("AND", "OR", "CUSTOM")
SHARED_PAGE_KEYS = ("layout", "logo", "siteName", "navItems", "searchPlaceholder", "loginLabel", "footer", "theme", "maxWidth", "header", "footerContent")
# The head parts this script owns: one token style and one font link, replaced on every run (any earlier generator's
# <style data-...tokens> too, so tokens never stack)
TOKEN_STYLE = re.compile(r"<style data-[\w-]*tokens>.*?</style>\n?", re.S)
# The head markup refuses data-* attributes on <link>, so the font link is marked by the comment before it
FONT_MARK = "<!-- site-blocks web font -->"
FONT_LINK = re.compile(re.escape(FONT_MARK) + r"\n?<link[^>]*>\n?")
# --page-brand's own style and font link, one of each a page, replaced when that page is built again
PAGE_MARK = "<!-- site-blocks page brand: {page} -->"
LWR_SUPPORT = "FlowToolKit:flowToolKitLwrSupport"
# The Flow Tool Kit components that show page text, as the published LWR page names their elements
SITE_BLOCKS = "flowtoolkit-site-design-block, flowtoolkit-form-dynamic-repeater"
# An LWR site's access (sfdc_cms__site content.json, authenticationType). An Aura site says the same with isAvailableToGuests
PUBLIC, MEMBERS = "AUTHENTICATED_WITH_PUBLIC_ACCESS_ENABLED", "AUTHENTICATED"
SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent

parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
parser.add_argument("design", help="page.json from design-to-blocks, or a block folder written by --blocks")
parser.add_argument("--bundle", required=True, help="the retrieved site folder: digitalExperiences/site/<Site1> (LWR) or experiences/<Site1> (Aura)")
parser.add_argument("--page", required=True, help="the page's URL name, such as funding-opportunity; home fills the site's existing Home page")
parser.add_argument("--title")
parser.add_argument("--blocks", help="also write the page as a block folder here")
parser.add_argument("--record-page", action="store_true", help="bind every block to the page's record")
parser.add_argument("--record-object", help="LWR: build the page as this object's record page (detail route and view, list and related-list companions)")
parser.add_argument("--record-prefix", help="the object's three-character key prefix, when the bundle has no route for it and it is not a standard object in the built-in list")
parser.add_argument("--page-brand", action="store_true", help="LWR: the organization's fonts, colors and corners on this page only, as a CSS class on its Flow Tool Kit components")
parser.add_argument("--entire-site", action="store_true", help="also the theme layout, LWR Support, branding, head tokens, site access and navigation menu")
parser.add_argument("--public-yes", action="store_true", help="with --entire-site: write public (guest) access on the site. Pass it only after the person "
                    "said yes to opening the site to the public; without it a members-only site stays as it is and the script says what to ask")
parser.add_argument("--site-config", help="site.json: design-to-blocks' palette, brand and shared page settings, plus title, branding, headTokens and authenticationType")
parser.add_argument("--palette", help="palette.json: named colours; any \"$name\" value in the design or the site config becomes the colour")
parser.add_argument("--brand-kit", help="brand-kit.json from the flow-tool-kit:brand-kit skill: the palette, theme, fonts and button corners when nothing closer sets them")
parser.add_argument("--ftk-version", help="the org's installed Flow Tool Kit version (default: site.json ftkVersion); read it with "
                    "python3 <skill>/../../shared/lib/orgreads/ftkversion.py --target-org <alias>")
parser.add_argument("--target-org", help="read the installed Flow Tool Kit version, the fields of every Repeater's object and the Form "
                    "Components the page names from this org (reads, nothing written)")
parser.add_argument("--objects", help="the org's fields for the page's Repeaters (default: objects.json beside the site config), written by "
                    "python3 <skill>/../../shared/lib/repeaterquery.py read; --target-org reads them fresh instead")
parser.add_argument("--footer-support", action="append", default=[], metavar="c:<component>",
                    help="a support component of your own for the theme footer (one that imports the custom components a form loads by name); repeatable")
args = parser.parse_args()


NO_DESIGN = (". The build starts from the page.json the design step saved, never from one rebuilt from the canvas picture or the org: read it "
             "from the review canvas (design-to-blocks' canvas_pages.py read), or have the design drawn again so its canvas carries it")


def fail(message):
    sys.exit(f"design_to_site.py: {message}")


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except FileNotFoundError:
        fail(f"{path} not found" + (NO_DESIGN if str(path) == args.design else ""))
    except json.JSONDecodeError as error:
        fail(f"{path} is not valid JSON: {error}")


def brand_kit_values(kit):
    """brand-kit.json as palette names, a Page theme and branding values (the brand kit standard's keys)"""
    colors, fonts, style = kit.get("colors") or {}, kit.get("fonts") or {}, kit.get("style") or {}
    palette = {name: colors[name] for name in ("primary", "accent", "heading", "background") if colors.get(name)}
    if colors.get("primary"): palette["brand"] = colors["primary"]
    theme = {"brand": colors.get("primary"), "accent": colors.get("accent"),
             "font": fonts.get("bodyStack") or fonts.get("body"), "headingFont": fonts.get("headingStack") or fonts.get("heading")}
    branding = {"ButtonBorderRadius": style["buttonRadius"]} if style.get("buttonRadius") else {}
    return palette, {key: value for key, value in theme.items() if value}, branding, fonts.get("href")


kit = read_json(args.brand_kit) if args.brand_kit else {}
wrong_values = brandvalues.problems(kit)
if wrong_values:
    fail(f"{args.brand_kit}: " + "; ".join(wrong_values))
kit_palette, kit_theme, kit_branding, kit_font_href = brand_kit_values(kit)
raw_site_config = read_json(args.site_config) if args.site_config else {}
palette = {**kit_palette, **(raw_site_config.get("palette") or {}), **(read_json(args.palette) if args.palette else {})}


def resolve(value):
    """"$brand" becomes the palette colour, recursively; every other value is left alone ("$11.4M" is money, not a colour)."""
    if isinstance(value, str) and value.startswith("$") and value[1:] in palette: return palette[value[1:]]
    if isinstance(value, list): return [resolve(item) for item in value]
    if isinstance(value, dict): return {key: resolve(item) for key, item in value.items()}
    return value


def compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


# A block folder is page.json written one file per item: the layout of each section is in _sections.json
def file_item(path):
    """One block file as a page.json item. A design block's file is its props (collections as arrays); "_kind" names any
    other item kind; "_component" names another LWR component with the rest of the file as its attributes; "_recordId"
    pins the item to one record (a featured record on a page that has no record of its own)."""
    data = resolve(read_json(path))
    record_id = data.pop("_recordId", None)
    if "_kind" in data:
        item = {"kind": data.pop("_kind"), **data}
    elif "_component" in data:
        item = {"kind": "component", "definition": data.pop("_component"), "attributes": data}
    else:
        item = {"kind": "block", "props": {key: compact(value) if key in COLLECTIONS and isinstance(value, list) else value for key, value in data.items()}}
    if record_id is not None: item["recordId"] = record_id
    return item


def read_block_folder(folder):
    layout = read_json(folder / "_sections.json") if (folder / "_sections.json").exists() else {}
    groups = {}
    for path in sorted(folder.glob("[0-9]*.json")):
        groups.setdefault(re.match(r"\d+", path.name).group(0), []).append(path.name)
    sections = []
    for group, names in groups.items():
        spec = layout.get(group) or {}
        columns = spec.get("columns") or [[name] for name in names]
        widths = spec.get("widths") or [str(12 // len(columns))] * len(columns)
        if len(widths) != len(columns) or sum(int(width) for width in widths) != 12:
            fail(f"{folder}/_sections.json group {group}: give one width per column, summing to 12")
        attributes = dict(spec.get("attributes") or {})
        if spec.get("maxWidth"): attributes["maxContentWidth"] = spec["maxWidth"]
        if spec.get("gutter"): attributes["sectionColumnGutterWidth"] = spec["gutter"]
        section = {"columns": [{"width": str(width), "items": [file_item(folder / name) for name in column]} for width, column in zip(widths, columns)]}
        if attributes: section = {"attributes": attributes, **section}
        sections.append(section)
    return {"sections": sections}


design_path = pathlib.Path(args.design)
design = read_block_folder(design_path) if design_path.is_dir() else resolve(read_json(design_path))
site_config = resolve(raw_site_config)
# design-to-blocks keeps the shared Page settings (header, footer, navigation, theme) in site.json "page" and the
# brand's theme in site.json "brand"; the page's own value wins, then site.json, then the brand kit
shared_page = site_config.get("page") or {}
for key in SHARED_PAGE_KEYS:
    if key not in design and key in shared_page: design[key] = shared_page[key]
site_brand = site_config.get("brand") or {}
site_fonts = site_brand.get("fonts") or {}
font_theme = {key: site_fonts[source] for key, source in (("font", "body_css"), ("headingFont", "heading_css")) if site_fonts.get(source)}
design["theme"] = {**kit_theme, **font_theme, **resolve(site_brand.get("theme") or {}), **(design.get("theme") or {})}
font_href = site_fonts.get("href") or kit_font_href
# The brand's corners: site.json brand wins over the brand kit
brand_style = {**(kit.get("style") or {}), **{key: site_brand[key] for key in ("cornerRadius", "buttonRadius") if site_brand.get(key)}}
if site_brand.get("buttonRadius"): kit_branding["ButtonBorderRadius"] = site_brand["buttonRadius"]
try:
    corners = siteprops.corner_tokens(brand_style)
except ValueError as wrong:
    fail(f"the brand's {wrong}")
# The page's own entry in site.json pages: its title, its record object and who sees it, unless the command line says otherwise
page_entry = next((entry for entry in site_config.get("pages") or [] if entry.get("urlName") == args.page), {})
if not args.record_object and page_entry.get("recordObject"): args.record_object = page_entry["recordObject"]
edition = site_config.get("edition")
audience = page_entry.get("audience") or site_config.get("audiences") or []
if not design.get("sections"): fail(f"{design_path} has no sections")

bundle = pathlib.Path(args.bundle)
if not bundle.is_dir(): fail(f"--bundle {bundle} is not a folder: retrieve the site first")
lwr = (bundle / "sfdc_cms__view").exists()
if not lwr and not (bundle / "views").exists(): fail(f"--bundle {bundle} is neither an LWR site (sfdc_cms__view) nor an Aura site (views)")
site_name = bundle.name
title = args.title or design.get("title") or page_entry.get("title") or args.page.replace("-", " ").title()
make_id = site_views.id_maker(f"site-blocks/{site_name}/{args.page}")
record_page = args.record_page or bool(args.record_object)
deviations, notes = [], []


def all_items(sections):
    """(where, item) for every item of every section, tab contents included"""
    for s, section in enumerate(sections or [], 1):
        for c, column in enumerate(section.get("columns") or [], 1):
            stack = [(item, f"section {s}, column {c}") for item in column.get("items") or []]
            while stack:
                item, where = stack.pop(0)
                yield where, item
                for tab in item.get("tabs") or []: stack += [(child, f"{where}, tab {tab.get('tabName')}") for child in tab.get("items") or []]


def block_schema():
    """The Site Blocks kit's tools/schema.json, in the sites-start skill beside this one"""
    try:
        tools = pathlib.Path(siblings.kits_home(str(SKILL_DIR), env="FTK_DESIGN_SYSTEMS_DIR")) / "tools" / "schema.json"
    except siblings.NotFound as missing:
        fail(f"the Site Blocks schema is needed to check the blocks before writing. {missing}")
    return read_json(tools)


def installed_version():
    """--ftk-version, else a read of --target-org, else site.json's ftkVersion (design-to-blocks took it from flow-tool-kit:org-catalog)"""
    if args.ftk_version:
        return args.ftk_version
    if args.target_org:
        version, error = ftkversion.read(args.target_org)
        if error:
            fail(f"the Flow Tool Kit version was not read from {args.target_org}: {error}")
        return version or "not installed"
    return site_config.get("ftkVersion")


def label_of(item):
    return {"repeater": "Repeater", "divider": "Divider"}.get(item.get("kind")) or f"Form Slot \"{item.get('form')}\""


def whole_number(value, low, high):
    """value as a whole number from low to high, or None; page.json may write it as a number or as digits"""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if str(value).strip() == str(number) and low <= number <= high else None


def rule_problem(rule):
    """What is wrong with a Visibility rule, or None: the shape recordVisibility reads ({ruleMode, conditionType, customLogic, conditions})"""
    if not isinstance(rule, dict):
        return "is not a Visibility rule object"
    if rule.get("ruleMode") not in VISIBILITY_MODES:
        return f"has ruleMode {rule.get('ruleMode')!r}: use one of {', '.join(VISIBILITY_MODES)}"
    if rule.get("conditionType") not in VISIBILITY_TYPES:
        return f"has conditionType {rule.get('conditionType')!r}: use one of {', '.join(VISIBILITY_TYPES)}"
    if rule["conditionType"] == "CUSTOM" and not rule.get("customLogic"):
        return "has conditionType CUSTOM and no customLogic, such as \"1 AND (2 OR 3)\""
    conditions = rule.get("conditions")
    if not isinstance(conditions, list) or not conditions or not all(isinstance(c, dict) and c.get("fieldApiName") and c.get("operator") for c in conditions):
        return "needs conditions, each with fieldApiName, operator and value (a rule with none shows the component always: leave visibility out)"
    return None


def setting_problems(item):
    """The settings a Repeater, Form Slot or Divider takes from page.json that are not one of the package's own values. Each line
    finishes "<label> in <where> ..." for validate()"""
    kind, problems = item.get("kind"), []

    def one_of(key, allowed):
        if key in item and item[key] not in allowed:
            problems.append(f"has {key} {item[key]!r}: use one of {', '.join(map(str, allowed))}.")

    def yes_no(key):
        if key in item and not isinstance(item[key], bool):
            problems.append(f"has {key} {item[key]!r}: use true or false.")

    if kind in ("repeater", "formSlot", "divider") and "visibility" in item and (wrong := rule_problem(item["visibility"])):
        problems.append(f"has a visibility rule that {wrong}.")
    if kind == "repeater":
        for key in RECORD_SPACING_KEYS + BOX_SPACING_KEYS:
            one_of(key, RECORD_SPACING_SIZES)
        for key in ("columns", "largeColumns", "mediumColumns", "smallColumns"):
            if key in item and whole_number(item[key], 1, 6) not in REPEATER_COLUMNS:
                problems.append(f"has {key} {item[key]!r}: use one of {', '.join(map(str, REPEATER_COLUMNS))} cards per row.")
        if "pageSize" in item and whole_number(item["pageSize"], 1, 100) is None:
            problems.append(f"has pageSize {item['pageSize']!r}: use a whole number from 1 to 100 (the package's default is {REPEATER_PAGE_SIZE}).")
        if "carouselInterval" in item and whole_number(item["carouselInterval"], 3, 60) is None:
            problems.append(f"has carouselInterval {item['carouselInterval']!r}: use whole seconds from 3 to 60.")
        one_of("navigationMode", NAVIGATION_MODES)
        one_of("loadMoreAlignment", LOAD_MORE_ALIGNMENTS)
        one_of("sortDirection", ("ASC", "DESC"))
        yes_no("carouselAutoScroll")
        if item.get("card") and item.get("formQualifiedApiName"):
            problems.append("has both card and formQualifiedApiName: give card for a card built here, or formQualifiedApiName to show an existing Form Component, not both.")
        live = item.get("liveFilter")
        if live is not None:
            conditions = live.get("conditions") if isinstance(live, dict) else None
            if not (isinstance(live, dict) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", str(live.get("sourceId") or "")) and re.fullmatch(r"[A-Za-z]\w*", str(live.get("object") or ""))
                    and isinstance(conditions, list) and conditions and all(isinstance(c, dict) and c.get("fieldApiName") and c.get("operator") and c.get("value") for c in conditions)):
                problems.append("has a liveFilter the package cannot read: give {\"object\": the filter form's object, \"sourceId\": its Filter Source ID, "
                                "\"conditionType\": \"AND\", \"conditions\": [{\"fieldApiName\": a field on the repeater's object, \"operator\": \"eq\", \"value\": the form field's API name}]}.")
            elif live.get("conditionType") not in (None, *VISIBILITY_TYPES):
                problems.append(f"has a liveFilter conditionType {live['conditionType']!r}: use one of {', '.join(VISIBILITY_TYPES)}.")
    if kind == "formSlot":
        one_of("displayType", ("component", "button", "modal"))
        one_of("modalSize", ("small", "medium", "large", "full"))
        one_of("buttonAlignment", FLOW_BUTTON_ALIGNMENTS)
        for key in BOX_SPACING_KEYS:
            one_of(key, RECORD_SPACING_SIZES)
        for key in ("hideModalHeader", "disableAll"):
            yes_no(key)
        for key in FLOW_TEXT_KEYS:
            if key in item and not isinstance(item[key], str):
                problems.append(f"has {key} {item[key]!r}: write it as text, such as \"16px\" or \"#FFFFFF\".")
        if "flowApiName" in item and not re.fullmatch(r"(?:[A-Za-z]\w*__)?[A-Za-z]\w*", str(item["flowApiName"])):
            problems.append(f"has flowApiName {item['flowApiName']!r}: give the screen flow's API name, with its namespace prefix if it has one (FlowToolKit__Form_Template).")
        if "relatedFieldName" in item and not re.fullmatch(r"[A-Za-z]\w*(?:\.[A-Za-z]\w*)*", str(item["relatedFieldName"])):
            problems.append(f"has relatedFieldName {item['relatedFieldName']!r}: give a Form Template or Form Submission lookup on the page's record, such as Form_Template__c or Account.Form_Template__c.")
    return problems


# Three package components placed as a component item, with the settings each stores (js-meta.xml, property editor):
# Form (Dynamic Component) keeps all but recordId and objectApiName in one properties JSON string; the record form and
# the Illustration store flat attributes, the Illustration's Visibility rule in its own properties string
COMPONENT_SIZES = ("none", "xxx-small", "xx-small", "x-small", "small", "medium", "large", "x-large", "xx-large")
DYNAMIC_COMPONENT_OPTIONS = {
    "formSelectionMode": ("component", "custom"), "displayType": ("component", "button", "modal"),
    "modalSize": ("small", "medium", "large", "full"), "buttonAlignment": ("left", "center", "end"),
    "modalButtonAlignment": ("left", "center", "end"),
    "modalButtonVariant": ("base", "neutral", "brand", "brand-outline", "destructive", "destructive-text", "inverse", "success"),
    "autoNavigationType": ("record", "webpage", "list", "experience"),
    **{key: COMPONENT_SIZES for key in ("horizontalPadding", "verticalPadding", "topMargin", "bottomMargin")}}
DYNAMIC_COMPONENT_KEYS = set(DYNAMIC_COMPONENT_OPTIONS) | {
    "object", "formQualifiedApiName", "formJsonConfig", "openModalButtonLabel", "buttonLabel", "readOnly", "surveyMode",
    "hideModalHeader", "dockedButtons", "hideSuccessToast", "hideButtons", "autoNavigate", "buttonColor", "brandColor",
    "modalButtonIcon", "themeOverrideName", "pageApiName", "webPage", "listObjectName", "listFilterName", "minHeight",
    "borderColor", "borderColorOpacity", "borderWidth", "borderRadius", "backgroundColor", "backgroundOpacity",
    "relatedFieldApiName", "confirmationMessage", "prefillObject", "filterSourceId", "visibility"}
RECORD_FORM_OPTIONS = {"buttonAlignment": ("start", "center", "end"),
                       "bottomMargin": tuple("slds-m-bottom_" + size for size in COMPONENT_SIZES)}
RECORD_FORM_KEYS = set(RECORD_FORM_OPTIONS) | {
    "recordId", "objectApiName", "formQualifiedApiName", "confirmationMessage", "readOnly", "hideButtons", "checkRecordAccess",
    "hideHeaders", "dockedButtons", "buttonLabel", "prefillObject", "stampFormQualifiedApiName", "isAlternativeForm", "relatedFieldApiName"}
ILLUSTRATION_TYPES = ("Base", "Camping", "Maintenance", "Desert", "Road", "No Access", "Balloon", "Lightning", "Axe", "Not Available",
                      "Fishing", "Mountain", "No Events", "No Tasks", "Setup", "Gone Fishing", "No Access #2", "No Content",
                      "No Preview", "Preview", "Research", "Approval", "Spinner")  # partner-clean: allow R4
ILLUSTRATION_OPTIONS = {"type": ILLUSTRATION_TYPES, "size": ("small", "large"),
                        "topMargin": tuple("slds-m-top_" + size for size in COMPONENT_SIZES),
                        "bottomMargin": tuple("slds-m-bottom_" + size for size in COMPONENT_SIZES)}
ILLUSTRATION_KEYS = set(ILLUSTRATION_OPTIONS) | {"title", "subtitle", "recordId", "properties"}
COMPONENT_LABELS = {"dynamic": "Form (Dynamic Component)", "record": "Form (Component) lightningRecordForm", "illustration": "Illustration"}


def component_kind(item):
    """Which of the three known components a component item places, by its definition's name (any namespace prefix)"""
    if item.get("kind") != "component": return None
    return {"lightningRecordFormDynamicDisplay": "dynamic", "lightningRecordForm": "record",
            "displayIllustration": "illustration"}.get(str(item.get("definition", "")).split(":")[-1])


def component_problems(item):
    """A setting the component does not have, or a value it does not offer, in a known component item"""
    known = component_kind(item)
    if not known: return []
    attributes = item.get("attributes") or {}
    label = COMPONENT_LABELS[known]
    if known == "dynamic":
        settings = attributes.get("properties") if isinstance(attributes.get("properties"), dict) else {}
        keys, options = DYNAMIC_COMPONENT_KEYS, DYNAMIC_COMPONENT_OPTIONS
        problems = [f"{label} has {key!r}, which it does not take as an attribute: put its settings under properties"
                    for key in attributes if key not in ("properties", "recordId", "objectApiName")]
    else:
        settings = attributes
        keys, options = (RECORD_FORM_KEYS, RECORD_FORM_OPTIONS) if known == "record" else (ILLUSTRATION_KEYS, ILLUSTRATION_OPTIONS)
        problems = []
    problems += [f"{label} has {key!r}, which it does not take" for key in settings if key not in keys]
    problems += [f"{label} has {key} {settings[key]!r}: use one of {', '.join(options[key])}"
                 for key in options if key in settings and settings[key] not in options[key]]
    return problems


def known_component_attributes(item):
    """The attributes a known component stores on the page: a settings dict becomes the JSON string the component reads,
    and the record binding fills recordId when page.json leaves it out"""
    known = component_kind(item)
    attributes = dict(item.get("attributes") or {})
    if known == "dynamic":
        if isinstance(attributes.get("properties"), dict): attributes["properties"] = component_properties(attributes["properties"])
        attributes.setdefault("objectApiName", "")
    elif known == "illustration" and isinstance(attributes.get("properties"), dict):
        attributes["properties"] = json.dumps(attributes["properties"], ensure_ascii=False)
    attributes["recordId"] = item.get("recordId") or attributes.get("recordId") or record_binding(item)
    return attributes


def listing_problems():
    """Every Repeater of the page against the org: its filter, sort and card fields, and the Form Component that draws its cards.
    A wrong name stops the whole Repeater on the live page and nothing else shows it (issue 595), so unread fields stop the build too"""
    global design
    if not any(True for _ in repeaterquery.repeaters(design)): return []
    design, problems = repeaterquery.settle_cards(site_config, design)
    listed = [(where, item) for where, item in repeaterquery.repeaters(design) if not where.startswith("state ") and item.get("object")]
    objects, beside = None, pathlib.Path(args.site_config).parent / repeaterquery.OBJECTS_FILE if args.site_config else None
    if args.target_org:
        try:
            objects = repeaterquery.read_objects([item for _, item in listed], args.target_org)
        except ValueError as error:
            problems.append(str(error))
    else:
        objects = repeaterquery.load_objects(args.objects or beside) if args.objects or beside else None
    if objects is None and not problems:
        problems.append("The page has a Repeater and its object's fields were not read from the org, so a wrong field name would only show on the live page: "
                        "pass --target-org, or --objects with the file repeaterquery.py read writes.")
    for where, item in listed:
        problems += [f"Repeater in {where} {problem}." for problem in repeaterquery.problems(item, objects)]
        if item.get("recordCard") and not item.get("cardComponent") and not item.get("cardInline"):
            problems.append(f"Repeater in {where} shows the shared card {item['recordCard']!r}, which is not a Form Component in the org yet: make it one "
                            "(record_card.py choices, then flow-tool-kit:build-form-component, after the person's yes; references/listings-and-record-pages.md), "
                            "or set \"inline\": true on it in site.json recordCards when the person said no.")
        name = item.get("cardComponent") or item.get("formQualifiedApiName")
        if name and args.target_org:
            made_for, error = repeaterquery.component_object(name, args.target_org)
            if error:
                problems.append(f"Repeater in {where}: the Form Component {name} was not read from {args.target_org}: {error}.")
            elif made_for is None:
                problems.append(f"Repeater in {where} shows the Form Component {name}, which is not in {args.target_org} (a record component's name ends in _v0).")
            elif made_for != item["object"]:
                problems.append(f"Repeater in {where} lists {item['object']} and its Form Component {name} is for {made_for}.")
        elif name:
            unread_components.add(name)
    return problems


# The card types that draw the figures row: recordCardConfig CARD_TYPES whose slots hold FIGURE_SLOTS. On any other type the package ignores the figures
FIGURE_CARD_TYPES = ("mediaTop", "dateTile", "headerBand", "iconLead", "fieldList", "valueSpotlight")
COUNT_UP_LINE = ("Record Card figures count up from 0 when the card scrolls into view. That start is Flow Tool Kit's own, not a page setting, and figures have been seen "
                 "staying at 0 in desktop Chrome. Look at them there, logged out, with the tab in front; if they stay at 0, set figuresCountUp to false {where}, "
                 "build and publish again, and the numbers show without counting.")


def counts_up(card, card_type=None):
    """True when the package would draw this Record Card's figures counting up: a type with a figures row, Show Figures and Count Up on, and a figure
    with a value (recordCardConfig buildCard and buildFigures, isOn). The card's own cardType wins over the Repeater's, as in siteprops.card_problems"""
    if not isinstance(card, dict) or (card.get("cardType") or card_type or "mediaTop") not in FIGURE_CARD_TYPES: return False
    if any(card.get(key) not in (True, "true") for key in ("showFigures", "figuresCountUp")): return False
    return any(isinstance(figure, dict) and str(figure.get("value") or "").strip() for figure in siteprops.as_list(card.get("figures")) or [])


def count_up_lines():
    """The count-up line when a Record Card on the page counts its figures up, naming where the setting is kept: page.json, or the shared card.
    The setting is all a page can say: the start at 0 and the scroll trigger are the package's own (recordCard _watchEntrance), so the build
    reports it and leaves the setting as designed (issue 634). Read before place_shared_cards(), which takes a shared card's settings off the page"""
    places = []
    for region in ("sections", "header", "footerContent"):
        for _, item in all_items(design.get(region) or []):
            props = item.get("props") or {}
            if item.get("kind") == "repeater": found = counts_up(item.get("card"), item.get("cardType"))
            else: found = props.get("sectionType") == "recordCard" and counts_up(props)
            if not found: continue
            shared, component = item.get("recordCard"), item.get("cardComponent")
            places.append("in page.json" if not shared else f"on the shared card {shared!r} in site.json recordCards" + (f" and in its Form Component {component}" if component else ""))
    return [COUNT_UP_LINE.format(where=" and ".join(dict.fromkeys(places)))] if places else []


def place_shared_cards():
    """Once checked, a Repeater whose shared card is a Form Component shows that component; the design's keys stay out of the page"""
    for _, item in repeaterquery.repeaters(design):
        if item.get("cardComponent"):
            item["formQualifiedApiName"] = item["cardComponent"]
            for key in ("card", "cardType"): item.pop(key, None)
        for key in ("recordCard", "cardComponent", "cardInline"): item.pop(key, None)


unread_components = set()


def validate():
    """A listing that silently disappears is the usual surprise: a Repeater must arrive with its object and card,
    and a section's columns must add up to 12."""
    problems = listing_problems()
    for region in ("sections", "header", "footerContent"):
        if not isinstance(design.get(region), list): continue
        for s, section in enumerate(design[region], 1):
            widths = [int(column.get("width") or 0) for column in section.get("columns") or []]
            if not 1 <= len(widths) <= 4 or sum(widths) != 12:
                problems.append(f"{region} section {s} has columns {widths}: give one to four columns adding up to 12.")
        for where, item in all_items(design[region]):
            problems += [f"{'' if region == 'sections' else region + ' '}{where}: {problem}." for problem in component_problems(item)]
            if item.get("kind") == "repeater" and not (item.get("object") and (item.get("card") or item.get("formQualifiedApiName"))):
                missing = " and ".join(key for key in ("object", "card") if not item.get(key) and not (key == "card" and item.get("formQualifiedApiName")))
                problems.append(f"Repeater in {'' if region == 'sections' else region + ' '}{where} has no {missing}: give it object, card (or formQualifiedApiName, an existing Form Component), filter, sortField and emptyMessage in page.json, then run again.")
            problems += [f"{label_of(item)} in {'' if region == 'sections' else region + ' '}{where} {problem}" for problem in setting_problems(item)]
    schema = block_schema()
    for region in ("sections", "header", "footerContent"):
        for where, item in all_items(design.get(region) if isinstance(design.get(region), list) else []):
            props = item.get("props") or {}
            wrong = siteprops.props_problems(props, schema) if item.get("kind") == "block" else \
                siteprops.card_problems(item.get("card"), schema, item.get("cardType")) if item.get("kind") == "repeater" else []
            if wrong:
                problems.append(f"The {str(props.get('sectionType')) + ' block' if item.get('kind') == 'block' else 'repeater card'} in {'' if region == 'sections' else region + ' '}{where} has props the package "
                                f"does not take: {'; '.join(wrong)}. Fix page.json (design-to-blocks' props check), then run again.")
    found = siteprops.page_needs(design)
    version = installed_version() if found else None
    refused = siteprops.gate(found, version)
    if refused:
        problems.append(refused + ". Nothing was written.")
    elif found and version is None:
        problems.append(f"{siteprops.needs_line(list(found))}, and the org's version is not known: pass --ftk-version or --target-org. Nothing was written.")
    for component in args.footer_support:
        if not re.fullmatch(r"[A-Za-z][\w]*:[a-z]\w*", component):
            problems.append(f"--footer-support {component!r} is not a component name such as c:customSectionsLwrSupport.")
    unfinished = siteprops.unfinished(design)
    if unfinished:
        problems.append("page.json is not complete, so the build would have to guess. Settle each in the design (the person's answer or the org's "
                        "names), save it in page.json, then run again:\n  " + "\n  ".join(unfinished))
    if problems: fail("\n".join(problems))


validate()
counting = count_up_lines()
place_shared_cards()
for name in sorted(unread_components):
    notes.append(f"The Form Component {name} draws this page's cards and was not read back: run again with --target-org before calling the page done")


def image_names(value, found):
    """Every Asset File a page names (backgroundImageAsset, imageAsset, iconImage, logo), collections parsed"""
    if isinstance(value, str) and value[:1] in "[{":
        try: value = json.loads(value)
        except ValueError: return found
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, str) and IMAGE_KEYS.search(key) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", item): found.add(item)
            else: image_names(item, found)
    elif isinstance(value, list):
        for item in value: image_names(item, found)
    return found


def edition_and_audience():
    """The org's edition and the page's audience from site.json: what the free edition will not show, and what to check"""
    bound = {args.record_object} if args.record_object else set()
    for region in ("sections", "header", "footerContent"):
        bound |= {item["object"] for _, item in all_items(design.get(region) or []) if item.get("kind") == "repeater" and item.get("object")}
    if edition == "free":
        for obj in sorted(bound - FREE_EDITION_OBJECTS):
            deviations.append(f"Free edition: a record page or repeater on {obj} shows a notice instead of its content; only Account, Contact, Case, Lead and Form Template records show. Use one of those objects, or the paid edition.")
    if audience:
        guest = "guest" in audience
        notes.append(f"Audience: {', '.join(audience)}. " + ("Set up guest access (Step 5); the Site access line below says whether a logged-out visitor can reach the page yet"
                                                             if guest else "Members only: logged out, the render check should land on the login page"))


edition_and_audience()


ROW_TOKEN = re.compile(r"{{\s*(?:\$\w+\.)?([A-Za-z]\w*(?:\.[A-Za-z]\w*)*)\s*}}")


def card_fields(card, obj, name):
    """A card in a form takes its rows from its section's fields and its photo from `image` (recordCardConfig rowsFromFields and buildCard;
    issue 606): typed rows and imageUrl show nothing on the live page. Each typed row becomes the field its value names, its label the
    field's custom label; a value that is more than that one field (a format, a second field, words around it) is kept as the row's value
    template. A row naming no field has nothing to show and is left off, as the package leaves off a row whose field is empty. Changes `card`"""
    rows = card.pop("items", None)
    rows = json.loads(rows) if isinstance(rows, str) and rows.strip() else rows or []
    fields, templates = [], {}
    for row in rows if isinstance(rows, list) else []:
        value = str((row or {}).get("value") or "")
        found = ROW_TOKEN.search(value)
        if not found or found.group(1) in templates or any(f["FlowToolKit__fieldName__r"]["QualifiedApiName"] == found.group(1) for f in fields):
            continue
        field = found.group(1)
        if value.strip() != "{{" + field + "}}":
            templates[field] = value
        position = len(fields) + 1
        fields.append({"QualifiedApiName": f"{name}_FF{position:02d}", "FlowToolKit__position__c": position, "FlowToolKit__Delete__c": False,
                       "FlowToolKit__fieldName__c": f"{obj}.{field}", "FlowToolKit__fieldName__r": {"QualifiedApiName": field},
                       "FlowToolKit__customLabel__c": str(row.get("title") or "")})
    if templates:
        card["rowValues"] = {**card.get("rowValues", {}), **templates}
    if card.get("imageUrl") and not card.get("image") and card.get("imageSource", "url") == "url":
        card["image"] = card["imageUrl"]
    return fields


def repeater_properties(item):
    """Form (Dynamic Repeater) settings for a designed Repeater: an inline Record Card form on the object (or an existing Form
    Component named by formQualifiedApiName), the query, the columns, the navigation and the spacing. validate() has refused any
    value the package does not take; a setting page.json leaves out keeps the package's own default"""
    obj = item["object"]
    if item.get("formQualifiedApiName"):  # the package's Form Component mode: a form already in the org draws every record
        properties = {"object": obj, "formSelectionMode": "component", "formQualifiedApiName": item["formQualifiedApiName"]}
    else:
        name = re.sub(r"\W", "_", f"Site_Blocks_{obj}_Cards")
        card = dict(item["card"], cardType=item.get("cardType") or item["card"].get("cardType") or "mediaTop")
        for key in COLLECTIONS:  # the card stores its collections as JSON strings, as component_properties writes them
            if isinstance(card.get(key), list): card[key] = json.dumps(card[key], ensure_ascii=False)
        for key in ("brandColor", "accentColor"):  # a colour set on the Repeater reaches every card, as the canvas draws it
            if item.get(key) and key not in card: card[key] = item[key]
        fields = card_fields(card, obj, name)
        section = {"QualifiedApiName": name + "_S01", "FlowToolKit__position__c": 1, "FlowToolKit__sectionType__c": "recordCardSection", "FlowToolKit__showHeader__c": False,
                   "isRecordCardSection": True, "FlowToolKit__widthLarge__c": "12", "FlowToolKit__widthMedium__c": "12", "FlowToolKit__widthSmall__c": "12",
                   "FlowToolKit__Record_Card__c": json.dumps(card, ensure_ascii=False), "FlowToolKit__fields__r": fields}
        form = {"QualifiedApiName": name, "FlowToolKit__ObjectApiName__c": obj, "FlowToolKit__type__c": "form", "FlowToolKit__Version__c": 0, "FlowToolKit__sections__r": [section]}
        properties = {"object": obj, "formSelectionMode": "custom", "formJsonConfig": json.dumps(form, ensure_ascii=False)}
    columns = int(item.get("columns") or item.get("largeColumns") or 3)
    # cards per row on a desktop, a tablet and a phone; the tablet and phone keep two and one unless page.json says otherwise
    properties.update(largeColumns=columns, mediumColumns=int(item.get("mediumColumns") or min(columns, 2)), smallColumns=int(item.get("smallColumns") or 1),
                      pageSize=int(item.get("pageSize") or REPEATER_PAGE_SIZE))
    for key in ("filter", "liveFilter", "sortField", "sortDirection", "emptyMessage", "navigationMode", "loadMoreAlignment", "visibility"):
        if item.get(key): properties[key] = item[key]
    if "carouselAutoScroll" in item: properties["carouselAutoScroll"] = item["carouselAutoScroll"]
    if "carouselInterval" in item: properties["carouselInterval"] = int(item["carouselInterval"])
    for key in RECORD_SPACING_KEYS + BOX_SPACING_KEYS:  # Record Card Spacing and the repeater's own padding and margin, as the design measured them
        if key in item: properties[key] = item[key]
    return properties


def component_properties(properties):
    """Another component's settings dict as the one JSON string it stores: an inline form and its record card are strings too"""
    properties = json.loads(json.dumps(properties))
    form = properties.get("formJsonConfig")
    if isinstance(form, dict):
        for section in form.get("FlowToolKit__sections__r", []):
            card = section.get("FlowToolKit__Record_Card__c")
            if isinstance(card, dict):
                for key in COLLECTIONS:
                    if isinstance(card.get(key), list): card[key] = json.dumps(card[key], ensure_ascii=False)
                section["FlowToolKit__Record_Card__c"] = json.dumps(card, ensure_ascii=False)
        properties["formJsonConfig"] = json.dumps(form, ensure_ascii=False)
    return json.dumps(properties, ensure_ascii=False)


FORM_TEMPLATE_FLOW = "FlowToolKit__Form_Template"


def slot_display(item):
    """Form (Dynamic Flow) settings for a Form Slot: the package's Form Template flow on the slot's template, shown as a button or a
    pop-up on load, or a screen flow the slot names (flowApiName) shown inline, as a button or as a pop-up. A button that names no
    label would read the package's own "Run Flow", so it takes the form's name. Each setting goes only where the package reads it"""
    flow = item.get("flowApiName") or FORM_TEMPLATE_FLOW
    display_type = item.get("displayType") or "component"
    if display_type == "modal":
        notes.append(f"Form Slot \"{item.get('form')}\" opens as a pop-up when the page loads, on every visit: keep it to a must-see notice or gate")
    notes.append(f"Form Slot \"{item.get('form')}\" runs the {flow} flow: a guest page needs guest access to it (flow-tool-kit:flow-access-fix)")
    display = {"flowApiName": flow}
    if flow == FORM_TEMPLATE_FLOW and item.get("formTemplate"):
        display["recordId"] = item["formTemplate"]  # without one, the flow gets the component's Record Id (the page's record)
    display["displayType"] = display_type
    if display_type in ("button", "modal"):
        display["modalSize"] = item.get("modalSize") or "large"
        if "hideModalHeader" in item: display["hideModalHeader"] = item["hideModalHeader"]
    if display_type == "button":
        display["buttonLabel"] = item.get("buttonLabel") or item.get("form") or "Open the form"
        if item.get("buttonAlignment"): display["buttonAlignment"] = item["buttonAlignment"]
    if display_type == "component" and item.get("minHeight"):
        display["minHeight"] = item["minHeight"]
    for key in BOX_SPACING_KEYS + FLOW_TEXT_KEYS[1:] + ("visibility",):  # the padding, margins and look the flow is drawn with
        if item.get(key): display[key] = item[key]
    return display


def template_attributes(item):
    """Form (Template) settings for an inline Form Slot: the template (or the page record's own template or submission through
    relatedFieldName), Read Only and a Visibility rule. A Form (Dynamic Flow) setting the slot also names is listed, not written"""
    attributes = {"recordId": record_binding(item) if item.get("relatedFieldName") and record_binding(item) else item.get("formTemplate")}
    if item.get("relatedFieldName"): attributes["relatedFieldName"] = item["relatedFieldName"]
    if "disableAll" in item: attributes["disableAll"] = item["disableAll"]
    if item.get("visibility"): attributes["properties"] = json.dumps({"visibility": item["visibility"]}, ensure_ascii=False)
    unread = [key for key in ("buttonAlignment", "hideModalHeader", "minHeight") + BOX_SPACING_KEYS + FLOW_TEXT_KEYS[1:] if key in item]
    if unread:
        deviations.append(f"Form Slot \"{item.get('form')}\" shows inline as Form (Template), which has no {', '.join(unread)} setting: left out "
                          "(give it displayType button or modal, or a flowApiName, for Form (Dynamic Flow), which has them)")
    return attributes


def record_binding(item):
    return item.get("recordId") or ("{!recordId}" if record_page else "")


def aura_item(item, path):
    """One design item as an Aura node; a part the site cannot take as drawn is listed and left out"""
    kind = item["kind"]
    item_id = make_id("item", *path)
    if kind == "block":
        props = {key: compact(value) if key in COLLECTIONS and isinstance(value, list) else value for key, value in item["props"].items()}
        attributes = {"properties": json.dumps(props, ensure_ascii=False)}
        if record_binding(item): attributes["recordId"] = record_binding(item)
        return site_views.aura_component("FlowToolKit:siteDesignBlock", attributes, item_id)
    if kind == "divider":
        # Form (Header): a divider with displayAsDivider true, the header card without it. Its Record Id is the record a Visibility
        # rule reads, so a record page binds it; the rule itself is the one key its properties editor saves
        attributes = dict(item.get("attributes") or {})
        if "recordId" not in attributes and record_binding(item): attributes["recordId"] = record_binding(item)
        if item.get("visibility"): attributes["properties"] = json.dumps({"visibility": item["visibility"]}, ensure_ascii=False)
        return site_views.aura_component("FlowToolKit:header", attributes, item_id)
    if kind == "richText":
        return site_views.aura_component("forceCommunity:richTextInline", {"richTextValue": item.get("richTextValue", "")}, item_id)
    if kind == "htmlEditor":
        return site_views.aura_component("forceCommunity:htmlBlock", {"richTextValue": item.get("richTextValue", "")}, item_id)
    if kind == "search":
        return site_views.aura_component("forceCommunity:searchBox", dict(site_views.SEARCH_DEFAULTS, placeholder=item.get("placeholder") or "Search..."), item_id)
    if kind == "languageSelector":
        return site_views.aura_component("forceCommunity:languagePicker", {}, item_id)
    if kind == "tabs":
        tabs = [(tab["tabName"], tab["tabKey"], [node for index, child in enumerate(tab.get("items") or []) if (node := aura_item(child, path + [tab["tabKey"], index]))]) for tab in item.get("tabs") or []]
        return site_views.aura_tab_layout(item_id, tabs, item.get("activeTab"), make_id)
    if kind == "formSlot":
        dynamic_flow = item.get("flowApiName") or (item.get("formTemplate") and item.get("displayType") in ("button", "modal"))
        if dynamic_flow:
            unread = [key for key in ("disableAll", "relatedFieldName") if key in item]
            if unread:
                deviations.append(f"Form Slot \"{item.get('form')}\" runs as Form (Dynamic Flow), which has no {', '.join(unread)} setting: left out (an inline Form Template slot has them)")
            return site_views.aura_component("FlowToolKit:customFlowDynamicDisplay", {"properties": json.dumps(slot_display(item), ensure_ascii=False),
                                                                                      "recordId": record_binding(item)}, item_id)
        if item.get("formTemplate") or (item.get("relatedFieldName") and record_binding(item)):
            return site_views.aura_component("FlowToolKit:formTemplate", template_attributes(item), item_id)
        if item.get("formKind") == "Flow":
            deviations.append(f"Form Slot \"{item.get('form')}\" is a Flow with no flowApiName: give the slot the screen flow's API name, then run again. Left out.")
            return None
        if item.get("relatedFieldName"):
            deviations.append(f"Form Slot \"{item.get('form')}\" loads its template through relatedFieldName {item['relatedFieldName']}, which needs the page's record: build it as a record page (--record-page or --record-object) or give the slot a recordId. Left out.")
            return None
        deviations.append(f"Form Slot \"{item.get('form')}\" ({item.get('formKind')}) has no Form Template in the org yet: build it with flow-tool-kit:form-design and flow-tool-kit:build-template (Flow Tool Kit (Forms)), then give the slot its formTemplate id. Left out.")
        return None
    if kind == "repeater":
        # validate() has refused a Repeater without its object and card
        return site_views.aura_component("FlowToolKit:formDynamicRepeater", {"properties": json.dumps(repeater_properties(item), ensure_ascii=False), "recordId": record_binding(item), "objectApiName": ""}, item_id)
    if component_kind(item):
        return site_views.aura_component(item["definition"], known_component_attributes(item), item_id)
    if kind == "component":
        attributes = dict(item.get("attributes") or {})
        if isinstance(attributes.get("properties"), dict):
            attributes.update(properties=component_properties(attributes["properties"]), recordId=record_binding(item), objectApiName=attributes.get("objectApiName", ""))
        return site_views.aura_component(item["definition"], attributes, item_id)
    deviations.append(f"{kind} is not a site component. Left out.")
    return None


def aura_sections(sections, region):
    nodes = []
    for s, section in enumerate(sections):
        columns = [(column["width"], [node for i, item in enumerate(column["items"]) if (node := aura_item(item, [region, s, c, i]))]) for c, column in enumerate(section["columns"])]
        nodes.append(site_views.aura_section(make_id("section", region, s), section.get("attributes") or {}, columns, make_id))
    return nodes


def lwr_sections(sections, region, convert):
    return [site_views.lwr_section(node, convert, route_record=record_page) for node in aura_sections(sections, region)]


def count_components(nodes):
    """FlowToolKit components in converted LWR content: what the render check should find on the page"""
    count = 0
    for node in nodes:
        if str(node.get("definition", "")).startswith("FlowToolKit:"): count += 1
        count += count_components(node.get("children") or [])
    return count


def item_file(item):
    """The block-folder form of one page.json item; file_item reads it back to the same item"""
    if item["kind"] == "block":
        data = {}
        for key, value in item["props"].items():
            if key in COLLECTIONS and isinstance(value, str) and value.startswith("["):
                parsed = json.loads(value)
                # an array only when it serialises back to the same string, so the folder rebuilds the same view
                data[key] = parsed if compact(parsed) == value else value
            else:
                data[key] = value
    elif item["kind"] == "component":
        data = {"_component": item["definition"], **(item.get("attributes") or {})}
    else:
        data = {"_kind": item["kind"], **{key: value for key, value in item.items() if key not in ("kind", "recordId")}}
    if item.get("recordId"): data["_recordId"] = item["recordId"]
    return data


def block_files(sections):
    """The page as a block folder: NN[a-z]-<type>.json per item, numbered by section (10a, 10b share section 10), and
    _sections.json with each section's widths, settings and, when a column stacks items, which files each column holds.
    The folder is an output of page.json: the next run from page.json overwrites a hand edit."""
    folder = pathlib.Path(args.blocks)
    folder.mkdir(parents=True, exist_ok=True)
    for old in list(folder.glob("[0-9]*.json")) + list(folder.glob("_sections.json")): old.unlink()
    layout, count = {}, 0
    for s, section in enumerate(sections, 1):
        group = f"{s:02d}"
        items = [item for column in section["columns"] for item in column["items"]]
        letters = iter([chr(97 + i) if i < 26 else f"z{i:03d}" for i in range(len(items))])
        columns = []
        for column in section["columns"]:
            names = []
            for item in column["items"]:
                kind = item["props"].get("sectionType", "block") if item["kind"] == "block" else item["kind"]
                name = f"{group}{'' if len(items) == 1 else next(letters)}-{kind}.json"
                write(folder / name, item_file(item))
                names.append(name)
                count += 1
            columns.append(names)
        spec = {"widths": [str(column["width"]) for column in section["columns"]]}
        if section.get("attributes"): spec["attributes"] = section["attributes"]
        if any(len(names) != 1 for names in columns): spec["columns"] = columns
        layout[group] = spec
    write(folder / "_sections.json", layout)
    return count


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def aura_home():
    """The site's own Home page: its content region takes the design's sections; the view, its id and its route stay"""
    path = bundle / "views" / "home.json"
    view = json.loads(path.read_text())
    content = next(region for region in view["regions"] if region.get("regionName") == "content")
    content["components"] = site_views.strip_private(aura_sections(design["sections"], "content"))
    write(path, view)
    return ["."]


def aura_page():
    if args.record_object:
        deviations.append(f"A record page for {args.record_object} is built this way on LWR only; an Aura site has no per-object route files in that shape, so the page was built as a custom page bound to {{!recordId}}. For a Form Template or Form Submission record page, use the packaged Form Template Detail and Form Submission Detail page variations in Builder instead.")
    if args.page == "home": return aura_home()
    content = aura_sections(design["sections"], "content")
    home = json.loads((bundle / "routes" / "home.json").read_text())
    app_page_id = json.loads((bundle / "config" / "mainAppPage.json").read_text())["id"]
    view_id = make_id("view")
    seo = site_views.aura_component("forceCommunity:seoAssistant", {"customHeadTags": "", "description": "", "title": title}, make_id("seo"))
    view = {"appPageId": app_page_id, "componentName": "siteforce:dynamicLayout", "dataProviders": [], "id": view_id, "label": title, "type": "view", "themeLayoutType": "Inner",
            "regions": [{"components": content, "id": make_id("content"), "regionName": "content", "type": "region"},
                        {"components": [seo], "id": make_id("hidden"), "regionName": "sfdcHiddenRegion", "type": "region"}],
            "viewType": f"custom-{args.page}"}
    route = dict(home)
    route.update({"activeViewId": view_id, "devName": re.sub(r"\W", "_", title), "id": make_id("route"), "label": title, "routeType": f"custom-{args.page}", "urlPrefix": args.page})
    write(bundle / "views" / f"{args.page}.json", site_views.strip_private(view))
    write(bundle / "routes" / f"{args.page}.json", route)
    # An Aura site deploys as one ExperienceBundle: the whole folder goes, so pull and compare it first
    return ["."]


def lwr_view(view_title, view_type, url_name, content, seo_record):
    seo = {"attributes": {"customHeadTags": "", "description": "", "dxpStyle": {}, "pageTitle": view_title, "recordId": seo_record},
           "definition": "community_builder:seoAssistant", "id": make_id("seo", view_type), "type": "component"}
    return {"type": "sfdc_cms__view", "title": view_title, "contentBody": {
        "component": {"children": [{"children": content, "id": make_id("content", view_type), "name": "content", "title": "Content", "type": "region"},
                                   {"children": [seo], "id": make_id("hidden", view_type), "name": "sfdcHiddenRegion", "title": "sfdcHiddenRegion", "type": "region"}],
                      "definition": "community_layout:sldsFlexibleLayout", "id": make_id("layout", view_type), "type": "component"},
        "dataProviders": [], "themeLayoutType": "Inner", "viewType": view_type}, "urlName": url_name}


def write_route_and_view(route_name, view_name, route_title, route_type, url_prefix, url_name, view):
    write(bundle / "sfdc_cms__view" / view_name / "_meta.json", {"apiName": view_name, "type": "sfdc_cms__view", "path": "views"})
    write(bundle / "sfdc_cms__view" / view_name / "content.json", view)
    write(bundle / "sfdc_cms__route" / route_name / "_meta.json", {"apiName": route_name, "type": "sfdc_cms__route", "path": "routes"})
    write(bundle / "sfdc_cms__route" / route_name / "content.json", {"type": "sfdc_cms__route", "title": route_title, "contentBody": {
        "activeViewId": view_name, "configurationTags": [], "pageAccess": "UseParent", "routeType": route_type, "urlPrefix": url_prefix}, "urlName": url_name})
    return [f"sfdc_cms__view/{view_name}", f"sfdc_cms__route/{route_name}"]


def bundle_routes():
    """{route api name: route content} for every route in the LWR bundle"""
    return {path.parent.name: json.loads(path.read_text()) for path in sorted((bundle / "sfdc_cms__route").glob("*/content.json"))}


def check_title(route_title, routes):
    """Experience Builder refuses two pages with one title (a record page titled "Home" is refused)"""
    clash = [name for name, route in routes.items() if route.get("title") == route_title]
    if clash: fail(f"the site already has a page titled \"{route_title}\" ({clash[0]}); give --title a name no other page uses.")


def route_key(obj, routes):
    """What follows "detail-" in the object's route types. Experience Builder keys a standard object's routes by its key
    prefix (Account detail-001) and a custom object's by its API name (detail-FlowToolKit__Form_Template__c). From the
    object's own route in the bundle, then the standard objects, then --record-prefix, then a custom object's API name;
    never an org query."""
    for name, route in routes.items():
        route_type = (route.get("contentBody") or {}).get("routeType", "")
        if route_type == f"detail-{obj}" or (name == f"{obj}_Detail__c" and route_type.startswith("detail-")): return route_type[len("detail-"):]
    key = STANDARD_PREFIXES.get(obj) or args.record_prefix or (obj if obj.endswith("__c") else None)
    if not key: fail(f"{obj} has no route in this site and is not in the built-in list of standard objects: give --record-prefix (the first three characters of a {obj} record Id).")
    return key


def lwr_record_pages(content):
    """An object's record page: the design fills the detail view's content region. The detail, list and related-list routes
    are one set (Experience Builder deploys an object page only with all three); a missing one is written with a one-block
    stub view, an existing one is kept as the site has it, so a Builder edit to a companion survives a rerun. New routes and
    views are named as Builder names them: Account_Detail__c and accountDetail, Form_Template_Detail__c and Form_Template_Detail."""
    obj = args.record_object
    routes = bundle_routes()
    prefix = route_key(obj, routes)
    by_type = {(route.get("contentBody") or {}).get("routeType"): name for name, route in routes.items()}
    custom = obj.endswith("__c")
    base = re.sub(r"__c$", "", re.sub(r"^[A-Za-z0-9]+__(?=\w+__c$)", "", obj))
    view_api = (lambda suffix: f"{base}_{suffix}") if custom else (lambda suffix: base[0].lower() + base[1:] + suffix.replace("_", ""))
    url_prefix = base.lower().replace("_", "-")
    label = base.replace("_", " ")
    written = []
    detail_type = f"detail-{prefix}"
    if detail_type in by_type:
        route_name = by_type[detail_type]
        view_name = routes[route_name]["contentBody"]["activeViewId"]
        view_path = bundle / "sfdc_cms__view" / view_name / "content.json"
        view = json.loads(view_path.read_text())
        next(region for region in view["contentBody"]["component"]["children"] if region["name"] == "content")["children"] = content
        write(view_path, view)
        written.append(f"sfdc_cms__view/{view_name}")
        notes.append(f"Routes: {route_name} ({detail_type}) kept; its view {view_name} takes the design")
    else:
        check_title(title, routes)
        written += write_route_and_view(f"{base}_Detail__c", view_api("Detail"), title, detail_type, url_prefix, f"{url_prefix}-detail",
                                        lwr_view(title, detail_type, f"{url_prefix}-detail", content, site_views.LWR_RECORD))
        routes[f"{base}_Detail__c"] = {"title": title}
        notes.append(f"Routes: {base}_Detail__c ({detail_type}) written")
    for kind, suffix, words in (("list", "List", "List"), ("relatedlist", "Related_List", "Related List")):
        route_type = f"{kind}-{prefix}"
        if route_type in by_type:
            notes.append(f"Routes: {by_type[route_type]} ({route_type}) kept as the site has it")
            continue
        companion_title = f"{label} {words}"
        check_title(companion_title, routes)
        url_name = f"{url_prefix}-{words.lower().replace(' ', '-')}"
        stub = {"kind": "block", "props": {"sectionType": "hero", "heading": companion_title}}
        stub_content = lwr_sections([{"columns": [{"width": "12", "items": [stub]}]}], route_type, lambda *parts: make_id("lwr", route_type, *parts))
        written += write_route_and_view(f"{base}_{suffix}__c", view_api(suffix), companion_title, route_type, url_prefix, url_name,
                                        lwr_view(companion_title, route_type, url_name, stub_content, "{!recordId}"))
        routes[f"{base}_{suffix}__c"] = {"title": companion_title}
        notes.append(f"Routes: {base}_{suffix}__c ({route_type}) written with a one-block stub page")
    return written


def lwr_page(content):
    if args.record_object:
        return lwr_record_pages(content)
    if args.page == "home":
        # The site's own Home page: its content region takes the design's sections; the view and its route stay as the site made them
        path = bundle / "sfdc_cms__view" / "home" / "content.json"
        view = json.loads(path.read_text())
        next(region for region in view["contentBody"]["component"]["children"] if region["name"] == "content")["children"] = content
        write(path, view)
        return ["sfdc_cms__view/home"]
    if record_page:
        deviations.append("--record-page on LWR binds the blocks to {!Route.recordId}, which only an object's record page has: give --record-object <Object> to build one.")
    api_name = re.sub(r"-(\w)", lambda match: match.group(1).upper(), args.page)
    route_name = api_name[0].upper() + api_name[1:] + "__c"
    # A page the site already has keeps its own route and view names: on a case-insensitive disk, writing "about" over an
    # existing "About" view would rename it in the org
    for existing in sorted((bundle / "sfdc_cms__route").glob("*/content.json")):
        route_body = json.loads(existing.read_text()).get("contentBody") or {}
        if route_body.get("urlPrefix") == args.page and route_body.get("activeViewId"):
            route_name, api_name = existing.parent.name, route_body["activeViewId"]
            break
    else:
        api_name = next((d.name for d in (bundle / "sfdc_cms__view").iterdir() if d.name.lower() == api_name.lower()), api_name)
        check_title(title, bundle_routes())
    view = lwr_view(title, f"custom-{args.page}", args.page, content, site_views.LWR_RECORD if record_page else "{!recordId}")
    write(bundle / "sfdc_cms__view" / api_name / "_meta.json", {"apiName": api_name, "type": "sfdc_cms__view", "path": "views"})
    write(bundle / "sfdc_cms__view" / api_name / "content.json", view)
    write(bundle / "sfdc_cms__route" / route_name / "_meta.json", {"apiName": route_name, "type": "sfdc_cms__route", "path": "routes"})
    write(bundle / "sfdc_cms__route" / route_name / "content.json", {"type": "sfdc_cms__route", "title": title, "contentBody": {
        "activeViewId": api_name, "configurationTags": [], "pageAccess": "UseParent", "routeType": f"custom-{args.page}", "urlPrefix": args.page}, "urlName": args.page})
    return [f"sfdc_cms__view/{api_name}", f"sfdc_cms__route/{route_name}"]


def navigation_menu():
    """The design's navItems as the site's default navigation menu: site-relative links, Home first."""
    items = design.get("navItems") or []
    if not items: return None
    # Salesforce refuses a menu item whose page the site does not have, so only links to existing pages go in
    route_files = (bundle / "sfdc_cms__route").glob("*/content.json") if lwr else (bundle / "routes").glob("*.json")
    prefixes = {"/"} | {"/" + ((data.get("contentBody") or data).get("urlPrefix") or "") for data in (json.loads(path.read_text()) for path in route_files)}
    entries = []
    for item in items:
        label = item if isinstance(item, str) else item["label"]
        target = (item.get("href") if isinstance(item, dict) else None) or ("/" if label.lower() == "home" else "/" + re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-"))
        if target not in prefixes:
            deviations.append(f"Navigation item \"{label}\" links to {target}, which the site has no page for yet: build that page, then rerun with --entire-site. Left out of the menu.")
            continue
        entries.append(f"    <navigationMenuItem>\n        <label>{label}</label>\n        <position>{len(entries)}</position>\n        <publiclyAvailable>true</publiclyAvailable>\n        <target>{target}</target>\n        <type>InternalLink</type>\n    </navigationMenuItem>\n")
    menu = (bundle.parent.parent.parent if lwr else bundle.parent.parent) / "navigationMenus"
    path = menu / f"SFDC_Default_Navigation_{re.sub(r'1$', '', site_name)}.navigationMenu-meta.xml"
    container = path.name.replace("SFDC_Default_Navigation_", "").replace(".navigationMenu-meta.xml", "").replace("_", " ")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<NavigationMenu xmlns="http://soap.sforce.com/2006/04/metadata">\n    <container>{container}</container>\n    <containerType>Network</containerType>\n    <label>Default Navigation</label>\n{"".join(entries)}</NavigationMenu>\n')
    notes.append("Navigation: deploy the menu after the bundle, because Salesforce refuses a menu item whose page is not in the org yet")
    return path


# The Aura theme layouts with "Set max page width" (isPageWidthFixed, fixedPageWidth), and the width a site gets
AURA_WIDTH_LAYOUTS = ("siteforce:starterBody", "siteforce:themeLayoutStarter", "siteforce:serviceBody")
AURA_PAGE_WIDTH = 1200


def aura_site():
    """The Customer Service theme's search placeholder and footer, and the brand colour and logo, from the design's Page"""
    theme_file = next((bundle / "themes").glob("*.json"))
    theme = json.loads(theme_file.read_text())
    inner = next(view for view in theme["views"] if view["id"] == theme["layouts"]["Inner"])
    regions = {region["regionName"]: region for region in inner["regions"]}
    # Max page width (issue 592, checked on a published site): a block's background still bleeds to the window's
    # edges while its content keeps to the width, so every theme layout that offers the setting gets it, 1200 unless the design says
    width = int(re.sub(r"\D", "", str(design.get("maxWidth") or "")) or AURA_PAGE_WIDTH)  # the Page's maxWidth, "1200px" or 1200
    for view in theme["views"]:
        if view.get("componentName") in AURA_WIDTH_LAYOUTS:
            view.setdefault("componentAttributes", {}).update(isPageWidthFixed=True, fixedPageWidth=width)
    write(theme_file, theme)
    if design.get("layout") == "customerService" and inner["componentName"] == "siteforce:serviceBody":
        if design.get("searchPlaceholder") and regions.get("search", {}).get("components"):
            regions["search"]["components"][0]["componentAttributes"]["placeholder"] = design["searchPlaceholder"]
        if design.get("footer"):
            regions["footer"]["components"] = [site_views.aura_component("forceCommunity:richTextInline", {"richTextValue": design["footer"]}, make_id("theme-footer"))]
        write(theme_file, theme)
    elif design.get("layout") == "customerService":
        deviations.append("The design uses the Customer Service theme layout; this site's theme is not siteforce:serviceBody, so its header and footer were left as they are.")
    brand = (design.get("theme") or {}).get("brand")
    branding_file = next((bundle / "brandingSets").glob("*.json"), None)
    if branding_file and (brand or design.get("logo")):
        branding = json.loads(branding_file.read_text())
        if brand: branding["values"].update({"ActionColor": brand, "LinkColor": brand})
        # logo: the Asset File's name as the org serves it, its own prefix included
        if design.get("logo"): branding["values"]["CompanyLogo"] = f"/file-asset/{design['logo']}?v=1"
        write(branding_file, branding)
    if any(site_config.get(key) for key in ("headTokens", "branding")):
        deviations.append("Head tokens and branding values from the site config apply on LWR only; on an Aura site set them in Builder.")
    return ["."]


def inner_layout_file():
    """The theme layout the site's pages use: the active theme's Inner layout, as the app page names it"""
    app_page = json.loads((bundle / "sfdc_cms__appPage" / "mainAppPage" / "content.json").read_text())
    theme_file = bundle / "sfdc_cms__theme" / str(app_page["contentBody"].get("currentThemeId")) / "content.json"
    if theme_file.exists():
        layouts = json.loads(theme_file.read_text())["contentBody"].get("layouts") or []
        layout_id = next((layout["layoutId"] for layout in layouts if layout.get("layoutType") == "Inner"), None)
        if layout_id and (bundle / "sfdc_cms__themeLayout" / layout_id / "content.json").exists():
            return bundle / "sfdc_cms__themeLayout" / layout_id / "content.json"
    return next(path for path in (bundle / "sfdc_cms__themeLayout").glob("*/content.json")
                if json.loads(path.read_text())["contentBody"]["component"].get("definition") == "community_byo:scopedHeaderAndFooter")


def footer_nodes(regions):
    """Every component in the theme layout's footer region: the one place LWR Support counts, for the report and for adding it"""
    return all_components((regions.get("footer") or {}).get("children") or [])


def footer_support(regions):
    """FlowToolKit LWR Support, and each --footer-support component, once in the theme footer. Since Winter '27 an LWR
    site's publisher bundles only what a page reaches by a static reference, and Flow Tool Kit loads its forms, modals,
    repeaters and any custom section component by name, so without these a form fails to load (LWR3008)."""
    footer = regions.get("footer")
    if footer is None:
        deviations.append("The theme layout has no footer region: add FlowToolKit LWR Support to the Theme Footer in Builder, then publish.")
        return
    sections = footer.setdefault("children", [])
    wanted = [LWR_SUPPORT] + list(dict.fromkeys(args.footer_support))
    present = {node.get("definition") for node in footer_nodes(regions)}
    missing = [name for name in wanted if name not in present]
    if not missing: return
    if not sections or not sections[-1].get("children"):
        # A footer with no Section yet (a new Build Your Own (LWR) site): give it one full-width Section to hold them
        sections.append(site_views.lwr_section(site_views.aura_section(make_id("footer-support-section"), {}, [("12", [])], make_id), lambda *parts: make_id("lwr-footer", *parts)))
    column = sections[-1]["children"][0].setdefault("children", [])
    for name in missing:
        column.append({"attributes": {"dxpStyle": {}}, "definition": name, "id": make_id("footer-support", name), "type": "component"})
    notes.append("Theme footer: " + ", ".join(missing) + " added")


def has_form(item):
    """What Flow Tool Kit loads by name: a Form Slot (built, or still waiting for its template), a repeater or a form component"""
    return item.get("kind") in ("formSlot", "repeater") or (item.get("kind") == "component" and "lightningRecordFormDynamicDisplay" in json.dumps(item))


def report_lines():
    """What the person is always told, so no report leaves it out: the LWR Support status and the republish line (every LWR site, form or
    not) and the widths the published page is checked at"""
    check = "Check the published page logged out at desktop 1440 px and phone 390 px"
    if not lwr: return [check + ".", *counting]
    form = any(has_form(item) for region in ("sections", "header", "footerContent") for _, item in all_items(design.get(region) or []))
    try:
        layout = json.loads(inner_layout_file().read_text())["contentBody"]["component"]
        in_footer = any(node.get("definition") == LWR_SUPPORT for node in footer_nodes({region["name"]: region for region in layout["children"]}))
    except (StopIteration, KeyError, OSError, ValueError):
        in_footer = False
    if in_footer:
        status = "FlowToolKit LWR Support: in the Theme Footer" + ("." if form else "; this page has no form yet, and one added later is covered once the site is published.")
    elif form:
        status = "FlowToolKit LWR Support: not in the Theme Footer yet, and this page has a form or listing that needs it. Add it (the --entire-site run does), then publish the site."
    else:
        status = "FlowToolKit LWR Support: not added yet, because this page has no form. As soon as a form is added, put it in the Theme Footer and publish the site."
    return [status, "Using an LWR site? Publish it again after every Flow Tool Kit upgrade so it picks up the latest package code from the LWR cache.",
            check + ", after the publish.", *counting]


def brand_tokens():
    """The brand as the tokens the package's blocks read: colors and fonts from the Page theme, corners from the brand"""
    theme = design.get("theme") or {}
    return {**{token: theme[key] for key, token in THEME_TOKENS.items() if theme.get(key)}, **corners}


def body_font():
    """The blocks and record cards name the heading font themselves but leave body text (a hero's words, figures, card text and card buttons)
    to inherit the page's font: no --ftk-site-* token reaches it, so the brand's body font is also set as a plain font-family (issue 720)"""
    font = (design.get("theme") or {}).get("font")
    return f" font-family: {font};" if font else ""


def trusted_url():
    host = re.match(r"https?://[^/]+", font_href)
    notes.append(f"Web font from {host.group(0) if host else font_href}: look at the published page first, since many sites already allow it. Only if the font does not show, add that "
                 "address (and the one it loads font files from) as a Trusted URL for this site with style-src and font-src")


def flow_tool_kit_nodes(nodes):
    for node in nodes:
        if str(node.get("definition", "")).startswith("FlowToolKit:"): yield node
        yield from flow_tool_kit_nodes(node.get("children") or [])


def page_brand(content):
    """The brand on this page alone: the class goes on the page's Flow Tool Kit components (customCssClasses, the Style tab's CSS
    Class, beside definition as Builder saves it), its rule in the site's head markup. Returns the folder written."""
    name = "ftk-brand-" + re.sub(r"[^a-z0-9]+", "-", args.page.lower()).strip("-")
    for node in flow_tool_kit_nodes(content): node["customCssClasses"] = name
    mark = PAGE_MARK.format(page=args.page)
    path = bundle / "sfdc_cms__appPage" / "mainAppPage" / "content.json"
    app_page = json.loads(path.read_text())
    markup = re.sub(re.escape(mark) + r"\n(?:<link[^>]*>\n)?<style [^>]*>.*?</style>\n?", "", app_page["contentBody"].get("headMarkup") or "", flags=re.S).rstrip("\n")
    link = ""
    if font_href:
        link = f'<link rel="stylesheet" href="{font_href}"/>\n'
        trusted_url()
    rule = "".join(f" {token}: {value};" for token, value in brand_tokens().items()) + body_font()
    app_page["contentBody"]["headMarkup"] = f"{markup}\n{mark}\n{link}<style data-site-blocks-page>.{name} {{{rule} }}</style>\n".lstrip("\n")
    write(path, app_page)
    notes.append(f"Brand on this page only: {len(brand_tokens())} tokens on the CSS class {name}" + (", web font link" if font_href else "")
                 + ". The head markup is a site-wide file, so pull and compare it first; no other page uses the class. On the published page, check that the fonts and corners show")
    others = sorted({node["definition"] for node in all_components(content) if not node["definition"].startswith(("FlowToolKit:", "community_layout:", "dxp_layout:"))})
    if others: deviations.append(f"The brand on this page reaches the Flow Tool Kit components only; {', '.join(others)} keep the site's own fonts.")
    return str(path.parent.relative_to(bundle))


def all_components(nodes):
    for node in nodes:
        if node.get("type") == "component": yield node
        yield from all_components(node.get("children") or [])


def brand_left_off():
    """What of the brand this run leaves off the page: said, never dropped in silence (issue 661)"""
    if lwr and design.get("header") and not args.entire_site:
        deviations.append("The design's header is not written by this run: the header belongs to the whole site, so only --entire-site writes it, on every page. A logo for this page alone goes in the page's own first section.")
    theme = design.get("theme") or {}
    fonts = [f"{label} {theme[key]}" for key, label in (("headingFont", "heading font"), ("font", "body font")) if theme.get(key)]
    missing = fonts + ["corners " + ", ".join(sorted(set(corners.values())))] if corners else fonts
    if not missing:
        return
    if lwr and not args.page_brand and not args.entire_site:
        deviations.append(f"The brand's {'; '.join(missing)} are not on this page: it shows the site's own. Run again with --page-brand to put them on this page only, or with --entire-site to change every page.")
    elif not lwr:
        deviations.append(f"The brand's {'; '.join(missing)} are not written on an Aura site: Aura sets fonts and corners in the site's theme (Builder, Theme), which changes every page. Without it the page shows the site's own.")


def head_markup():
    """The design's Page theme, then the site config's headTokens on top, as one <style> in the head, and the brand's web
    font as one <link>; both replaced on every run. Returns the folder written."""
    tokens = brand_tokens()
    tokens.update(site_config.get("headTokens") or {})
    path = bundle / "sfdc_cms__appPage" / "mainAppPage" / "content.json"
    app_page = json.loads(path.read_text())
    before = app_page["contentBody"].get("headMarkup") or ""
    markup = FONT_LINK.sub("", TOKEN_STYLE.sub("", before))
    site_title = site_config.get("title")
    if site_title:
        markup = re.sub(r"<title>.*?</title>", f"<title>{site_title}</title>", markup, count=1) if "<title>" in markup else f"<title>{site_title}</title>\n" + markup
    markup = markup.rstrip("\n")
    if font_href:
        markup += f'\n{FONT_MARK}\n<link rel="stylesheet" href="{font_href}"/>'
        trusted_url()
    if tokens:
        markup += "\n<style data-site-blocks-tokens>:root {" + "".join(f" {name}: {value};" for name, value in tokens.items()) + " }" + (f" {SITE_BLOCKS} {{{body_font()} }}" if body_font() else "") + "</style>"
    markup += "\n"
    notes.append(f"Head: {len(tokens)} --ftk-site-* tokens" + (", web font link" if font_href else ""))
    app_page["contentBody"]["headMarkup"] = markup
    write(path, app_page)
    return str(path.parent.relative_to(bundle))


def lwr_site():
    """The theme layout's header and footer, LWR Support, the branding set, the head markup and the site access"""
    written = []
    layout_file = inner_layout_file()
    layout = json.loads(layout_file.read_text())
    regions = {region["name"]: region for region in layout["contentBody"]["component"]["children"]}
    scoped = layout["contentBody"]["component"].get("definition") == "community_byo:scopedHeaderAndFooter"
    if scoped:
        # The Build Your Own (LWR) theme layout's header and footer regions hold the design's header and footer Sections
        convert = lambda *parts: make_id("lwr-theme", *parts)
        for region_name, key in (("header", "header"), ("footer", "footerContent")):
            sections = design.get(key)
            if not sections or not isinstance(sections, list) or "columns" not in sections[0]: continue
            regions[region_name]["children"] = [site_views.lwr_section(node, convert) for node in aura_sections(sections, region_name)]
    elif design.get("header") or design.get("footerContent"):
        deviations.append(f"The theme layout is {layout_file.parent.name} ({layout['contentBody']['component'].get('definition')}), not Build Your Own (LWR)'s: its header and footer were left as they are.")
    footer_support(regions)
    # Every site-wide file is listed on every run, changed or not, so the printed deploy is complete even after a rerun
    write(layout_file, layout)
    written.append(str(layout_file.parent.relative_to(bundle)))
    # The branding set's accent is the site brand (--dxp-g-brand); its darker steps follow the shades Builder derives for its default blue
    theme = design.get("theme") or {}
    brand = theme.get("brand")
    branding_file = next((bundle / "sfdc_cms__brandingSet").glob("*/content.json"), None)
    values = dict(kit_branding)
    if isinstance(brand, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", brand):
        shade = lambda factor: "#" + "".join(f"{round(int(brand[i:i + 2], 16) * factor):02x}" for i in (1, 3, 5))
        values.update({"PrimaryAccentColor": brand, "_PrimaryAccentColor1": shade(0.77), "_PrimaryAccentColor2": shade(0.32), "_PrimaryAccentColor3": "#000000"})
    elif brand:
        deviations.append(f"Brand colour {brand!r} is not a six-digit hex colour: the branding set was left as it is.")
    if theme.get("text"): values["TextColor"] = theme["text"]
    values.update(site_config.get("branding") or {})
    if values and branding_file:
        branding = json.loads(branding_file.read_text())
        branding["contentBody"]["values"].update(values)
        write(branding_file, branding)
        written.append(str(branding_file.parent.relative_to(bundle)))
    written.append(head_markup())
    if design.get("layout") == "customerService":
        deviations.append("The Customer Service theme layout is Aura only; on LWR the header is the design's header Sections.")
    return written


def guest_pages():
    """The pages site.json says a guest sees (each page's own audience, else the site's), this page included"""
    default = site_config.get("audiences") or []
    names = [entry.get("urlName") for entry in site_config.get("pages") or [] if entry.get("urlName") and "guest" in (entry.get("audience") or default)]
    if "guest" in audience and args.page not in names: names.append(args.page)
    return names


def access_file():
    """(file, what the pulled site says now) for the site's own access setting; (None, None) when the bundle does not hold it"""
    if lwr:
        path = next(iter(sorted((bundle / "sfdc_cms__site").glob("*/content.json"))), None)
        return (path, (json.loads(path.read_text()).get("contentBody") or {}).get("authenticationType") or MEMBERS) if path else (None, None)
    for path in sorted((bundle / "config").glob("*.json")):
        settings = json.loads(path.read_text())
        if isinstance(settings, dict) and "isAvailableToGuests" in settings:
            return path, PUBLIC if settings["isAvailableToGuests"] else MEMBERS
    return None, None


def site_access():
    """Who can open the site, following who its pages are for. site.json's authenticationType wins when it is there; without
    it, a page for guests asks for a public site. Opening a site to the public is written only on the --entire-site run and
    only with --public-yes (the person's yes to making it public); until then the script says a guest lands on the login
    page. Returns the folders written."""
    explicit = site_config.get("authenticationType")
    guests = guest_pages()
    wanted = explicit or (PUBLIC if guests else None)
    path, now = access_file()
    for_guests = ", ".join("/" + name for name in guests)
    if explicit == MEMBERS and guests:
        deviations.append(f"site.json keeps the site to signed-in members (authenticationType {MEMBERS}) and {for_guests} is for guests: a guest lands "
                          "on the login page. Decide with the person which is meant, then change the page's audience or remove the key.")
    will_be_public = now is not None and now != MEMBERS
    written = []
    if wanted is None:
        pass
    elif path is None:
        deviations.append("The site's access setting is not in the pulled folder, so it was left as it is"
                          + (f": {for_guests} is for guests, so after the person's yes turn on Public Access in Experience Builder (Settings, General: \"Guest users can see and interact with the site without logging in\") and publish." if wanted != MEMBERS else "."))
    elif wanted == now:
        notes.append("Site access: " + ("the site folder already says public; nothing to change" if wanted != MEMBERS
                                         else "signed-in members only, as site.json says; nothing to change"))
        # Listed on every --entire-site run, changed or not, so the printed deploy is complete even after a rerun
        if args.entire_site and lwr: written = [str(path.parent.relative_to(bundle))]
    elif wanted == MEMBERS:
        if args.entire_site:
            written = write_access(path, MEMBERS)
            will_be_public = False
            notes.append("Site access: written as signed-in members only, as site.json says; the site stops being public once this is deployed and published")
        else:
            notes.append("Site access: the site is public and site.json says signed-in members only; the --entire-site run writes it")
    elif args.entire_site and args.public_yes:
        written = write_access(path, wanted)
        will_be_public = True
        notes.append("Site access: public access written (--public-yes). Once this is deployed and published, anyone on the internet can open every page "
                     "that follows the site's default access, without signing in")
    else:
        why = f"{for_guests} is for guests" if guests else f"site.json asks for {explicit}"
        how = "run the --entire-site run again with --public-yes" if args.entire_site else "add --public-yes to the --entire-site run"
        notes.append(f"Site access: not public, and not changed. The pulled site is for signed-in members only and {why}, so a logged-out visitor lands on "
                     "the login page and the render check fails until the site is opened. Opening it lets anyone on the internet load every page that "
                     "follows the site's default access, without signing in: ask the person whether to make the site public, naming the site and the "
                     f"org, and end the turn there. Only on that yes, {how}")
    if will_be_public and audience and "guest" not in audience:
        deviations.append(f"/{args.page} is for signed-in members and the site is public: the page's access follows the site default, so a guest could open it. "
                          "Set its Page Access to Requires Login in Experience Builder (the page's properties), then publish.")
    return written


def write_access(path, value):
    settings = json.loads(path.read_text())
    if lwr: settings.setdefault("contentBody", {})["authenticationType"] = value
    else: settings["isAvailableToGuests"] = value != MEMBERS
    write(path, settings)
    return [str(path.parent.relative_to(bundle))] if lwr else []


if lwr:
    content = lwr_sections(design["sections"], "content", lambda *parts: make_id("lwr", *parts))
    brand_files = [page_brand(content)] if args.page_brand and not args.entire_site and (brand_tokens() or font_href) else []
    written = lwr_page(content) + brand_files
    dead = siteprops.guest_dead_buttons(design) if "guest" in audience else []
    if dead: deviations.append(f"{', '.join(dead)}: {siteprops.GUEST_BUTTON_FIX}")
    expected = count_components(content)
else:
    written = aura_page()
    expected = None
if args.entire_site:
    written += lwr_site() if lwr else aura_site()
    written += site_access()
    menu = navigation_menu()
    if menu: written.append(str(menu))
else:
    if args.footer_support:
        deviations.append("--footer-support applies with --entire-site; rerun with it to write the theme footer.")
    elif site_config:
        notes.append("Site-wide settings (theme footer, branding, head, site access, menu) are written by the --entire-site run")
    if args.public_yes:
        deviations.append("--public-yes applies with --entire-site, the run that writes the site's access; nothing about access was written.")
    site_access()
brand_left_off()
if args.page_brand and (args.entire_site or not lwr):
    deviations.append("--page-brand wrote nothing: " + ("--entire-site already puts the brand on every page." if lwr else "an Aura page has no brand of its own."))
if design.get("site") and design["site"] != ("lwr" if lwr else "aura"):
    deviations.append(f"Designed as {design['site']}, built on {'LWR' if lwr else 'Aura'}: the blocks are the same; sections and standard components were converted.")
blocks = block_files(design["sections"]) if args.blocks else None

source_paths = " ".join(f"--source-dir {path if path.endswith('.xml') else bundle / path}" for path in dict.fromkeys(written) if not path.endswith(".xml"))
menu_paths = [path for path in dict.fromkeys(written) if path.endswith(".xml")]
publish = _SHARED_LIB.parent / "sf" / "site_publish.py"
print(f"{site_name} ({'LWR' if lwr else 'Aura'}): /{args.page}, {len(design['sections'])} sections"
      + (f", {expected} Flow Tool Kit components" if expected is not None else "")
      + (f", {blocks} block files in {args.blocks}" if blocks is not None else ""))
print("Wrote: " + ", ".join(dict.fromkeys(written)))
for note in notes: print(note)
print(f"Deploy (pull and compare first): sf project deploy start {source_paths} --target-org <org-alias>")
for path in menu_paths: print(f"Then the menu: sf project deploy start --source-dir {path} --target-org <org-alias>")
print(f"Publish: python3 {publish} \"<site label>\" --target-org <org-alias>")
images = sorted(image_names([design.get(region) for region in ("sections", "header", "footerContent")] + [design.get("logo")], set()))
if images:
    own = [name for name in images if not name.startswith("FlowToolKit__")]
    print(f"Images: {len(images)} by Asset File name" + (f"; the organization's own, which must be public Asset Files in the org: {', '.join(own)}" if own else ", all packaged with Flow Tool Kit"))
for deviation in deviations: print("Deviation: " + deviation)
print("Say in the report and in every follow-up list:")
for line in report_lines(): print("- " + line)
