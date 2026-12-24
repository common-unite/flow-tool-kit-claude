#!/usr/bin/env python3
"""Brand styles and the logo: on this form's Form Template, or org-wide when the person asked for that.

Issue 540: a form takes the org's Form Style defaults. Only the styles someone asked for are saved (form_tokens): a brand kit
with its yes, colors the person named, the original look's own colors and section band, a value set in the review. A plan with
none of them saves nothing on the form, and the round trip reports a saved style nobody asked for (unasked).

Issue 556: that rule is for an org that saves Form Style defaults. The question's reads include one of the setting's org-level
row (defaults_query; the package itself reads only that row, FormStyleSettings_Controller.defaultsJson, and leaves blank tokens
out). The answer goes in the plan's build.org_style: "set", "none" (no row, or a row with only blanks or the logo, which is
not a style token) or "unknown" (refused). With "none" the form keeps the look its canvas drew, since nothing of the org's would
show in its place but the package's own look. Issue 664: what the canvas drew at the package's own default (PACKAGE_DEFAULTS) is
not saved, because the form shows it either way.

Issue 652: the setting is protected, so an org that installed the package always refuses the read. "unknown" saves only what was
asked, as "set" does (issue 323: a form nobody asked a brand for gets no style of its own), and the question says that the
org's own look may differ from the canvas. The canvas draws the package's real defaults for what nobody asked for (form-design
tokens.DEFAULT_FORM_STYLE), so the two agree in an org that changed nothing.

The org's Form Style defaults (the Form Builder's Global Styles tab, stored in the Form Style Defaults custom setting)
are the styles every Form Template inherits, so writing them changes every form. That happens only when the person, asked
for this build, says org-wide (`--brand-org-wide`). Any other answer, or none, keeps the brand on this template: a saved
brand kit choice is not an answer. Org-wide is add-only, for each brand value:

    org value blank          the brand value is added to the org defaults
    org value the same       nothing
    org value different      the org value stays; the brand value goes on this template's Style Overrides only

Only brand values go org-wide (colors, the heading color, fonts, corner radius). Layout values from the house rules (text
and input size, spacing, borders) always stay on the template, and so do a section band's title color and what the form
saves only so that no org default shows there (brandlook.pins).

The logo works the same way: the org Default Logo when it is blank, otherwise the template's Logo Override.

Writing the setting through the API was tested in a subscriber org (Flow Tool Kit 5.2, a system administrator): insert,
update and read all worked. If an org refuses the write, nothing is lost: the brand values go on the template, and
global-styles-import.json is written for the person to paste into Global Styles, Import. Import replaces every saved
org style, so that file always holds the org's current values plus the additions.

    python3 brandstyles.py merge --export <exported.json> --additions <global-styles-additions.json> --out <import.json>
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(1, str(_SHARED_LIB))
import brandlook  # noqa: E402  the brand styles every form saves as its own
import header  # noqa: E402
import headings  # noqa: E402  what is behind a heading, saved on every form
from sforg import BuildError  # noqa: E402

N = "FlowToolKit__"
SETTING = N + "Form_Style_Defaults__c"
BRAND_TOKENS = ("--ftk-color-primary", "--ftk-color-primary-hover", "--ftk-color-primary-active", "--ftk-color-on-primary",
                "--ftk-header-title-color", "--ftk-font-family", "--ftk-font-family-heading", "--ftk-font-weight-heading",
                "--ftk-radius-small", "--ftk-radius-medium", "--ftk-radius-large", "--ftk-input-radius", "--ftk-button-radius")
# What a brand kit sets that the drawing's styles do not carry: plan.style key (brandkit.py plan-style) -> style token
KIT_STYLES = {"heading_color": "--ftk-header-title-color", "button_radius": "--ftk-button-radius", "heading_weight": "--ftk-font-weight-heading"}
# The org's Form Style defaults a plan inherits (style.inherited, from org-catalog's look): drawn, never saved on the form, so
# the form keeps following the org's defaults. plan.style key -> the token that would hold it
INHERITED_TOKENS = {"brand": "--ftk-color-primary", "font": "--ftk-font-family", "heading_font": "--ftk-font-family-heading"}
# The section tokens the drawing derives from the brand (form-design tokens.section_tokens): not saved either when the brand is
# only inherited, so the form follows the org's defaults entirely
BRAND_DERIVED = ("--ftk-section-border-color", "--ftk-header-title-color", "--ftk-heading-border-color")
PRIMARY = "--ftk-color-primary"
# Issue 540: a plan.style key someone set (a brand kit's plan-style, the person's own colors, the original look's) -> the tokens
# it is saved as. Only these, the section band and style.advanced go on the form; the rest follows the org's Form Style defaults.
ASKED = {"brand": (PRIMARY, "--ftk-color-primary-hover", "--ftk-color-primary-active", "--ftk-color-on-primary"),
         "font": ("--ftk-font-family",), "heading_font": ("--ftk-font-family-heading",), "Corner radius": ("--ftk-radius-medium",),
         **{key: (token,) for key, token in KIT_STYLES.items()}}
# The original look's colored section headings (style.section_band, form-design planrules.band_heading)
BAND_TOKENS = ("--ftk-heading-background", "--ftk-header-title-color", "--ftk-header-subtitle-color", "--ftk-heading-border-color",
               "--ftk-header-radius", "--ftk-heading-text-transform", "--ftk-heading-letter-spacing", "--ftk-font-size-heading")
LOGO = {"logo": "Default_Logo__c", "logoAlt": "Default_Logo_Alt_Text__c"}
TEMPLATE_LOGO = {"logo": "Logo_Override__c", "logoAlt": "Logo_Alt_Text_Override__c"}
IMPORT_FILE = "global-styles-import.json"
ADDITIONS_FILE = "global-styles-additions.json"
# Issue 556: the question's lines for an org with no Form Style defaults saved, and for one whose defaults could not be read
NO_DEFAULTS = ("Your org saves no Form Style defaults (Global Styles tab), so what this canvas drew differently from Flow Tool Kit's own defaults is "
               "saved on the form.")
# What the canvas draws at the package's own default (its form-style-tokens.json, and the packaged Form Default's label color). The
# brand and its section colors are never drawn unasked (form-design planrules.style_tokens), and the label weight is not a
# default: a page inside Salesforce has its own (headings.LABEL)
PACKAGE_DEFAULTS = {"--ftk-color-on-primary": "#ffffff", "--ftk-color-label": headings.THEME_WORDS, "--ftk-border-scale": "1", "--ftk-font-scale": "1",
                    "--ftk-spacing-scale": "1", "--ftk-control-scale": "1", headings.BAND: "transparent", headings.SURFACE: "transparent",
                    headings.CARD: "#ffffff"}
# Issue 613: said beside a Form Theme the build did read, it read as a contradiction; the two are named apart
UNREAD = ("For every style not asked for here, this form takes your org's own Form Style (the Global Styles tab, a protected setting; not the Form "
          "Theme, which is read on its own). It could not be read, so colors, text size and borders may differ from the canvas.")


def style_field(token: str) -> str:
    """--ftk-color-primary -> FlowToolKit__Color_Primary__c (every Global Styles token follows this pattern)."""
    return N + "_".join(part.capitalize() for part in token.removeprefix("--ftk-").split("-")) + "__c"


def token_of(field: str) -> str:
    return "--ftk-" + field.removeprefix(N).removesuffix("__c").replace("_", "-").lower()


def org_wide(answer) -> bool:
    """Only the person's own org-wide answer for this build, True. Anything else, a saved choice included, is no."""
    return answer is True


def inherited_tokens(plan: dict) -> dict:
    """The drawn values the form takes from the org's Form Style defaults and never saves (style.inherited, org-catalog's
    look): the brand color, fonts and, with an inherited brand, the section colors drawn from it. A plan's own value wins:
    its style.brand or font is saved as before."""
    style = brandlook.given(plan)
    inherited = style.get("inherited") if isinstance(style.get("inherited"), dict) else {}
    drawn = plan.get("styleTokens") or {}
    out = {token: drawn.get(token) or inherited[key] for key, token in INHERITED_TOKENS.items() if inherited.get(key) and not style.get(key)}
    brand = out.get(INHERITED_TOKENS["brand"])
    if brand:
        out.update({t: drawn[t] for t in BRAND_DERIVED if str(drawn.get(t) or "").lower() == str(brand).lower()})
    return out


def plan_tokens(plan: dict) -> dict:
    """Every style value the build sets: the drawn ones, then what only the brand kit carries (a plan whose style came from
    a kit has style.brand_kit). An advanced value set in the plan wins, and a section band keeps its own title color."""
    tokens, style = dict(plan.get("styleTokens") or {}), plan.get("style") or {}
    tokens = {**headings.pins(tokens), **brandlook.pins(), **tokens}  # a plan drawn before they were saved gets them too
    for token in inherited_tokens(plan):
        tokens.pop(token, None)
    if not style.get("brand_kit"):
        return tokens
    advanced = {"--ftk-" + k.removeprefix("--ftk-").lstrip("-") for k in style.get("advanced") or {}}
    for key, token in KIT_STYLES.items():
        if style.get(key) and token not in advanced and not (key == "heading_color" and headings.band(tokens)):
            tokens[token] = str(style[key])
    return tokens


def asked_names(plan: dict) -> set:
    """The tokens someone asked for on this form (issue 540): a brand value the plan's style names (a kit's, the person's own
    colors, or the original look's), the original look's section band, and a value set in the review (style.advanced). The
    house look the drawing fills in by itself (DEFAULT_STYLE, the Style Editor's form_style defaults) and the pins are none."""
    style = brandlook.given(plan)  # without what was only read off a source it need not look like: the drawing leaves it out too
    names = set() if brandlook.case(plan) == "own" else {t for key, tokens in ASKED.items() if style.get(key) for t in tokens}
    if isinstance(style.get("section_band"), dict) and style["section_band"]:
        names.update(BAND_TOKENS)
    names.update("--ftk-" + k.removeprefix("--ftk-").lstrip("-") for k in style.get("advanced") or {})
    return names


def defaults_query(org_id: str) -> str:
    """The read of the org's own Form Style defaults row, every field: whichever tokens this package version has."""
    return f"SELECT SetupOwnerId, FIELDS(CUSTOM) FROM {SETTING} WHERE SetupOwnerId = '{re.sub(r'[^A-Za-z0-9]', '', str(org_id or ''))}' LIMIT 1"


def org_defaults(rows) -> dict | None:
    """The org's saved Form Style tokens, blank ones and the two logo fields left out: {} when it saves none (no row, or only
    blanks and the logo); None for an answer that is not rows."""
    if not isinstance(rows, list) or len(rows) > 1 or any(not isinstance(r, dict) for r in rows):
        return None
    logo = set(LOGO.values())
    return {token_of(f): str(v).strip() for f, v in (rows[0] if rows else {}).items()
            if f.endswith("__c") and f.removeprefix(N) not in logo and str(v or "").strip()}


def open_here(org) -> None:
    """BuildError in every org but the package's own: nothing is asked of a setting no other org answers for (issue 740). Chat's reader refuses it itself."""
    if hasattr(org, "needs"):
        return
    rows = org.query("SELECT Id, NamespacePrefix FROM Organization")
    if not headings.styles_open(rows[0].get("NamespacePrefix") if rows else None):
        raise BuildError("Flow Tool Kit keeps an org's Form Style to itself (a protected setting), so no read or write from outside the package reaches it")


def read_org_style(org, org_id: str) -> str | None:
    """Issue 556: "set", "none" or "unknown" (not to be read) for build.org_style; None while chat has not run the read yet."""
    soql = defaults_query(org_id)
    try:
        open_here(org)
        found = org_defaults(org.query(soql))
    except BuildError:
        found = None
    waiting = [read for read in getattr(org, "needs", None) or [] if read.get("soql") == soql]
    for read in waiting:
        read["if_refused"] = "Save the answer as it came and go on: the question then says the org's look could not be read. A refusal stops nothing."
    if waiting:
        return None
    return "unknown" if found is None else "set" if found else "none"


def org_style(plan: dict) -> str | None:
    """What the build's read found (read_org_style), or None when the org was not read."""
    return (plan.get("build") or {}).get("org_style")


def _packages_own(token: str, value, drawn: dict, plan: dict) -> bool:
    """Whether a drawn value nobody asked for is what the form shows with nothing saved (issue 664)."""
    if str(value) == "initial":  # CSS for "as if it were never set"
        return True
    worn = headings.theme(plan)
    if (token == "--ftk-color-label" and worn["own"]  # another Form Theme has its own label color
            or token == headings.SURFACE and worn.get("sectionBackgroundColor__c")  # unsaved, the theme's section color would show
            or token == headings.CARD and drawn.get(headings.UNDER)):  # and the card would take the surface color
        return False
    return str(value).strip().lower() == PACKAGE_DEFAULTS.get(token)


def form_tokens(plan: dict) -> dict:
    """What the build saves on this form's Style Overrides (issue 540): only the values asked for, each alone. With none, nothing:
    the form takes the org's Form Style defaults (Global Styles tab), and where the org saves none, the package's own. The
    plan's own template.Style_Overrides__c is asked too and is added where the build writes it. A section color the drawing
    gives the asked brand (BRAND_DERIVED) goes with it. Issue 556: an org that saves no defaults (build.org_style "none")
    gets every drawn value that is not the package's own default; one whose defaults cannot be read ("unknown") only what was asked."""
    drawn, names = plan_tokens(plan), asked_names(plan)
    if org_style(plan) == "none":
        return {t: v for t, v in drawn.items() if t in names or not _packages_own(t, v, drawn, plan)}
    if headings.band(drawn):  # a heading band the design draws (the source's, or set in review) is a choice, never the house look
        names.update(BAND_TOKENS)
    brand = str(drawn.get(PRIMARY) or "").lower() if PRIMARY in names else ""
    return {t: v for t, v in drawn.items() if t in names or brand and t in BRAND_DERIVED and str(v).lower() == brand}


def org_row(org) -> dict | None:
    """The org's saved brand styles, for the round trip; None when this user cannot read the setting."""
    try:
        open_here(org)
        fields = sorted({style_field(t) for t in BRAND_TOKENS} & set(org.fields(SETTING)))
        org_id = org.query("SELECT Id FROM Organization")[0]["Id"]
        rows = org.query(f"SELECT {', '.join(['Id', *fields])} FROM {SETTING} WHERE SetupOwnerId = '{org_id}'")
    except (BuildError, LookupError):
        return None
    return rows[0] if rows else {}


def missing_tokens(plan: dict, overrides: dict, org_row: dict | None) -> list[tuple[str, str, str]]:
    """The round trip's brand check: (token, planned, shown) for each brand value the built form does not show. A form shows
    its Style Overrides, else the org default (org_row; None or empty when there is none)."""
    rows = []
    own = (plan.get("template") or {}).get("Style_Overrides__c") or {}  # the plan's own overrides win in the build too
    for token, value in {**form_tokens(plan), **(json.loads(own) if isinstance(own, str) else own)}.items():
        shown = str(overrides.get(token) or (org_row or {}).get(style_field(token)) or "").strip()
        if token in BRAND_TOKENS and shown.lower() != str(value).strip().lower():
            rows.append((token, str(value), shown or "not set"))
    return rows


def unasked(plan: dict, overrides: dict) -> list[str]:
    """The round trip's other style check (issue 540): each style the built form saves that nobody asked for, so the org's Form
    Style default does not show there. [] when the form saves only what was asked."""
    own = (plan.get("template") or {}).get("Style_Overrides__c") or {}
    asked = {**form_tokens(plan), **(json.loads(own) if isinstance(own, str) else own)}
    return sorted(t for t, v in (overrides or {}).items() if t not in asked and v not in (None, ""))


def split(tokens: dict, answer) -> tuple[dict, dict]:
    """(candidates for the org defaults, template-only values)."""
    goes = {t for t in tokens if t in BRAND_TOKENS and not (t == "--ftk-header-title-color" and headings.band(tokens))
            and not brandlook.pinned(t, tokens[t])} if org_wide(answer) else set()
    return {t: v for t, v in tokens.items() if t in goes}, {t: v for t, v in tokens.items() if t not in goes}


def add_only(candidates: dict, current: dict, known: set) -> tuple[dict, list, dict]:
    """(fields to add org-wide, tokens already the same, tokens kept as template overrides). current is the org row."""
    to_add, same, overrides = {}, [], {}
    for token, value in candidates.items():
        field = style_field(token)
        if field not in known:
            overrides[token] = value
            continue
        existing = str(current.get(field) or "").strip()
        if not existing:
            to_add[field] = value
        elif existing.lower() == str(value).strip().lower():
            same.append(token)
        else:
            overrides[token] = value
    return to_add, same, overrides


def current_tokens(row: dict, known: set) -> dict:
    """The org row's saved styles as Global Styles JSON (token names), logo excluded."""
    logo_fields = {N + f for f in LOGO.values()}
    return {token_of(f): str(v) for f, v in sorted(row.items()) if f in known and f.endswith("__c") and f not in logo_fields and v not in (None, "")}


def merged_import(current: dict, additions: dict) -> dict:
    """Add-only: the org's values win; an addition only fills a token that is not saved."""
    out = dict(current)
    for token, value in additions.items():
        out.setdefault(token, value)
    return dict(sorted(out.items()))


def _paste_files(out_dir: pathlib.Path, additions: dict, current: dict | None) -> dict:
    """The files for a person to paste when the org refuses the write. With the org's current values known, the import
    file is complete; without them, the additions file is merged with the person's own Export by the merge command."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if current is not None:
        path = out_dir / IMPORT_FILE
        path.write_text(json.dumps(merged_import(current, additions), indent=2) + "\n")
        steps = ("Form Builder, Global Styles tab, Import: paste the file's contents, Preview import, then Save org defaults. "
                 "Import replaces every saved org style; this file already holds the org's current values plus the brand.")
    else:
        path = out_dir / ADDITIONS_FILE
        path.write_text(json.dumps(additions, indent=2) + "\n")
        steps = ("Form Builder, Global Styles tab, Export: save the JSON as exported.json. Then run brandstyles.py merge --export "
                 f"exported.json --additions {path.name} and paste {IMPORT_FILE} into Import, Preview import, Save org defaults.")
    return {"file": str(path), "steps": steps + " Set the Default Logo in the same tab's Logo group with Select Image."}


def settings_row(org) -> tuple[set, dict]:
    """(the setting's fields this user can see, the org's own row, {} but for its owner when there is none). Refused or not visible: BuildError."""
    open_here(org)
    known = org.fields(SETTING)
    if not known:
        raise BuildError("the setting is not visible to this user")
    org_id = org.query("SELECT Id FROM Organization")[0]["Id"]
    readable = sorted(f for f in known if f.endswith("__c"))
    rows = org.query(f"SELECT Id, {', '.join(readable)} FROM {SETTING} WHERE SetupOwnerId = '{org_id}'")
    return known, {**(rows[0] if rows else {}), "SetupOwnerId": org_id}


def split_logo(logo: dict, current: dict, known: set) -> tuple[dict, dict]:
    """(the logo fields that go org-wide, which are blank there, the ones that go on the form)."""
    to_add, template_logo = {}, {}
    for key, value in logo.items():
        field = N + LOGO[key]
        existing = str(current.get(field) or "").strip()
        if field in known and not existing:
            to_add[field] = value
        elif field not in known or (header.asset_name(existing) if key == "logo" else existing) != value:
            template_logo[TEMPLATE_LOGO[key]] = value
    return to_add, template_logo


def form_logo(org, logo: dict, answer, has_logo_fields: bool) -> dict:
    """What of the logo `apply` puts on the form itself, read only: the build's question is asked with it."""
    logo = {k: v for k, v in logo.items() if v and has_logo_fields}
    if logo and org_wide(answer):
        try:
            known, current = settings_row(org)
            return split_logo(logo, current, known)[1]
        except BuildError:
            pass
    return {TEMPLATE_LOGO[k]: v for k, v in logo.items()}


def form_tokens_saved(org, tokens: dict, answer) -> dict:
    """The styles `apply` puts on the form itself, read only: the build's question is asked with them."""
    candidates, template_only = split(tokens, answer)
    if not org_wide(answer):
        return template_only
    try:
        known, current = settings_row(org)
    except BuildError:
        return {**template_only, **candidates}
    return {**template_only, **add_only(candidates, current, known)[2]}


def apply(org, tokens: dict, logo: dict, answer, report: dict, out_dir: pathlib.Path,
          has_logo_fields: bool, logo_on_banner: bool = False) -> tuple[dict, dict]:
    """Write the brand on the template, and org-wide (add-only) only on the person's org-wide answer. Returns (template style overrides, template logo fields, unprefixed).
    logo_on_banner: an org without the Logo fields whose header carries the logo itself (header.py), so nothing is lost."""
    candidates, template_only = split(tokens, answer)
    logo = {k: v for k, v in (logo or {}).items() if v}
    styles = report.setdefault("styles", {})
    styles["org_wide"] = org_wide(answer)
    if not has_logo_fields and logo:
        if not logo_on_banner:
            report["warnings"].append("This org's Flow Tool Kit has no Logo fields on Form Template yet, so no logo was set. "
                                      "Upgrade Flow Tool Kit and rebuild to show the logo in the banner.")
        logo = {}
    as_template_logo = lambda keys: {TEMPLATE_LOGO[k]: logo[k] for k in keys}
    if not org_wide(answer):
        styles.update(template_only=sorted(template_only),
                      note="no org-wide answer for this build, so the brand is on this Form Template only and no other form changes")
        return template_only, as_template_logo(logo)

    try:
        known, current = settings_row(org)
    except BuildError as error:
        additions = dict(candidates)
        styles.update(paste=_paste_files(out_dir, additions, None), reason=str(error)[:200], template_only=sorted(template_only))
        return {**template_only, **candidates}, as_template_logo(logo)
    to_add, same, overrides = add_only(candidates, current, known)
    logo_to_add, template_logo = split_logo(logo, current, known)
    to_add.update(logo_to_add)
    logo_fields = {N + f for f in LOGO.values()}
    added = sorted(token_of(f) for f in to_add if f not in logo_fields) + sorted(f.removeprefix(N) for f in to_add if f in logo_fields)
    if to_add:
        try:
            if current.get("Id"):
                org.rest("PATCH", f"/sobjects/{SETTING}/{current['Id']}", to_add)
            else:
                org.rest("POST", f"/sobjects/{SETTING}", {"SetupOwnerId": current["SetupOwnerId"], **to_add})
        except BuildError as error:
            # Refused: the form still shows the brand through its own overrides, and the person pastes the org part.
            additions = {token_of(f): v for f, v in to_add.items() if f not in logo_fields}
            overrides.update(additions)
            template_logo.update({TEMPLATE_LOGO[k]: to_add[N + LOGO[k]] for k in LOGO if N + LOGO[k] in to_add})
            styles.update(paste=_paste_files(out_dir, additions, current_tokens(current, known)), reason=str(error)[:200])
            added = []
    styles.update(added_org_wide=added, already_same=sorted(same), kept_org_value_template_override=sorted(overrides),
                  template_only=sorted(template_only))
    return {**template_only, **overrides}, template_logo


def main(argv=None):
    parser = argparse.ArgumentParser(description="Merge brand additions into a Global Styles export, add-only, for Import")
    sub = parser.add_subparsers(dest="command", required=True)
    merge = sub.add_parser("merge", help="the org's exported Global Styles JSON plus the additions, org values first")
    merge.add_argument("--export", required=True, help="the JSON copied from Global Styles, Export (an empty file when nothing is saved)")
    merge.add_argument("--additions", required=True, help=f"the build's {ADDITIONS_FILE}")
    merge.add_argument("--out", default=IMPORT_FILE)
    args = parser.parse_args(argv)
    text = pathlib.Path(args.export).read_text().strip()
    current = json.loads(text) if text else {}
    additions = json.loads(pathlib.Path(args.additions).read_text())
    merged = merged_import(current, additions)
    pathlib.Path(args.out).write_text(json.dumps(merged, indent=2) + "\n")
    added = sorted(set(merged) - set(current))
    print(json.dumps({"out": args.out, "added": added, "kept_org_values": sorted(set(additions) & set(current))}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
