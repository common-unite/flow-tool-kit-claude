#!/usr/bin/env python3
"""Brand styles and the logo: on this form's Form Template, or org-wide when the person asked for that.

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
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
sys.path.insert(1, str(pathlib.Path(__file__).resolve().parent.parent / "_shared" / "lib"))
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
LOGO = {"logo": "Default_Logo__c", "logoAlt": "Default_Logo_Alt_Text__c"}
TEMPLATE_LOGO = {"logo": "Logo_Override__c", "logoAlt": "Logo_Alt_Text_Override__c"}
IMPORT_FILE = "global-styles-import.json"
ADDITIONS_FILE = "global-styles-additions.json"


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
    style = plan.get("style") or {}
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


def org_row(org) -> dict | None:
    """The org's saved brand styles, for the round trip; None when this user cannot read the setting."""
    try:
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
    for token, value in {**plan_tokens(plan), **(json.loads(own) if isinstance(own, str) else own)}.items():
        shown = str(overrides.get(token) or (org_row or {}).get(style_field(token)) or "").strip()
        if token in BRAND_TOKENS and shown.lower() != str(value).strip().lower():
            rows.append((token, str(value), shown or "not set"))
    return rows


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
