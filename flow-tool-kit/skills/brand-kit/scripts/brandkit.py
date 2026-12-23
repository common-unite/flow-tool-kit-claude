#!/usr/bin/env python3
"""The confirmed brand kit, brand-kit.json: build it from the person's picks, check it, and hand its values to other skills.

    python3 brandkit.py contrast <hex> [<hex> ...]
    python3 brandkit.py picks <candidates.json> --numbers "2 8 11" --out <picks.json> [--name "<brand name>"]
    python3 brandkit.py confirm <candidates.json> <picks.json> --out <brand-kit.json> [--previous <the kit read from its design system>] [--confirmed]
    python3 brandkit.py validate <brand-kit.json>
    python3 brandkit.py tokens <brand-kit.json>
    python3 brandkit.py global-styles <brand-kit.json> --org-wide [--export <exported.json>] --out <global-styles-import.json>
    python3 brandkit.py plan-style <brand-kit.json> [--plan-dir _forms/<slug>] [--config flow-tool-kit.json] [--org <org Id>]
                                   [--from-kit <the kit's link> --index <its project/design-system.json>]

contrast       each color's contrast with white, and the darkened shade that reaches 4.5:1 when it falls short.
picks          picks.json from candidates.json's numbered `chatPicks`, numbers kept internal (the person picks in the picker,
               never by number): --numbers "" is every recommendation, the picker's pre-selected picks. A pick given no
               number keeps the recommendation. `names` holds each pick by its name, to say back.
confirm        writes brand-kit.json in the plugin's shared format (../../shared/standards/brand-kit.md): brand color and
               heading color darkened to 4.5:1 on white when needed (the original kept as the accent), fonts with their
               CSS stacks, each picked picture by what it is for, the voice. --previous raises the version. --confirmed, only
               after the person said yes to the summary, dates the kit and writes confirmed.json beside it; without it the
               kit is a draft, and a draft, a placeholder name or a brand-kit.json the confirm step did not write (or that
               changed since) is not published, and nothing of it goes to an org.
validate       the format check every reader relies on. Exit 1 with the problems listed.
tokens         the Form Style values the kit sets, by Global Styles token name (--ftk-color-primary and so on).
global-styles  (only with --org-wide: the person, asked for this save, said org-wide) the paste-in file for Form Builder's Global Styles, Import, when the org refuses the API write: the org's
               exported values first (Import replaces every saved org style), the kit's values only where the org has none.
plan-style     the style, assets, images and brand_board keys form-design's plan.json takes. The picture names in `assets`
               are this org's, from flow-tool-kit.json (--config, --org): the kit has none, because they differ in every org.

Picks may name an image by its index in candidates.json or by its URL. Standard library only.
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys

# Colour and contrast: one copy for every skill (shared lib contrast.py); form-design's plan check measures the same way
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
from contrast import HEXCOLOR, MIN_CONTRAST, darken_to, luminance, normalize_hex  # noqa: E402,F401
from contrast import ratio as contrast  # noqa: E402
import brandimages  # noqa: E402
import brandvalues  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
from site_styles import google_families, google_fonts_href, link_covers  # noqa: E402
from brandvalues import IMAGE_FILE, IMAGE_ROLES  # noqa: E402,F401

TEXT_ON_BACKGROUND = "#1b1f24"  # the darkest body text a form shows on a tinted background
ASSET_NAME = re.compile(r"^[A-Za-z](?:[A-Za-z0-9]|_(?!_))*$")
PREFIX = re.compile(r"^[A-Za-z](?:[A-Za-z0-9]|_(?!_)){0,14}__(?=[A-Za-z])")  # a packaged asset's, or a namespaced org's own
# Names nobody gave: what gets written when the organization's name is not known yet
PLACEHOLDER = re.compile(r"^(?:(?:my|our|your|the|an?|this|sample|example|test|demo)\s+)?(?:own\s+)?(?:organi[sz]ation|company|brand|client|nonprofit|charity|business)"
                         r"(?:\s+name)?$|^(?:tbd|unknown|placeholder|untitled)\b|^\[.*\]$|^<.*>$", re.I)
ROLE_LABELS = {"logo": "Logo", "logoAlternate": "Logo Alternate", "favicon": "Favicon", "banner": "Banner", "tile": "Tile"}
SERIF_HINT = re.compile(r"serif|garamond|georgia|merriweather|playfair|lora|baskerville|caslon|times|bodoni|crimson|libre|slab|roboto slab|pt serif|noto serif|source serif|cormorant|spectral", re.I)


SYSTEM_FONTS = {"arial", "helvetica", "helvetica neue", "georgia", "times", "times new roman", "verdana", "tahoma", "trebuchet ms", "segoe ui", "courier new"}


# ---- reading picks ----------------------------------------------------------------------------------------------------

def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def resolve_image(candidates, ref):
    """A pick (an index into candidates.json images, or a URL) as its candidate entry; None when not picked."""
    if ref is None or ref == "":
        return None
    images = candidates.get("images") or []
    if isinstance(ref, int) or (isinstance(ref, str) and ref.isdigit()):
        index = int(ref)
        if not 0 <= index < len(images):
            raise ValueError(f"image {index} is not in the candidates (0 to {len(images) - 1})")
        return images[index]
    for image in images:
        if image.get("url") == ref:
            return image
    return {"url": ref, "label": ref.rsplit("/", 1)[-1]}


def short_name(brand_name):
    """The asset name prefix: the first word of the brand when it is distinctive, else its initials ("Riverside")."""
    words = re.findall(r"[A-Za-z0-9]+", brand_name or "")
    if not words:
        return "Brand"
    first = words[0]
    if len(first) >= 4 and first.lower() not in ("the", "city", "north", "south", "east", "west", "saint", "community"):
        return first[0].upper() + first[1:]
    return "".join(w[0].upper() for w in words[:4])


def asset_name(prefix, *parts):
    """A ContentAsset name: letters, digits and single underscores, starting with a letter, at most 80 characters."""
    words = re.findall(r"[A-Za-z0-9]+", " ".join([prefix, *[p for p in parts if p]]))
    name = "_".join(w[0].upper() + w[1:] for w in words)
    if not name or not name[0].isalpha():
        name = "Brand_" + name
    return name[:80].rstrip("_")


def image_name(kit, role):
    """The Asset File name a picture gets when it is loaded into an org: a suggestion, since the org may serve it by another."""
    prefix = kit.get("imagePrefix") or short_name(kit.get("brandName"))
    if role in ROLE_LABELS:
        return asset_name(prefix, ROLE_LABELS[role])
    return asset_name(prefix, "Photo", ((kit.get("images") or {}).get(role) or {}).get("label") or role.split("/")[-1])


def title(kit):
    """The design system's title, found again by it: "<Organization> brand", the organization's brand kit, or, for a design
    kept for one form or program only, "<Organization> <design> design"."""
    if kit.get("design"):
        return f"{kit['brandName']} {kit['design']} design"
    return f"{kit['brandName']} brand"


def is_asset_name(value):
    """An Asset File's name as the org serves it: Riverside_Logo, or with the asset's own prefix, FlowToolKit__Riverside_Logo."""
    name = PREFIX.sub("", value)
    return bool(ASSET_NAME.match(name)) and len(name) <= 80


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()[:400]).strip("-")[:60].strip("-") or "brand"


def font_stack(family, generic=""):
    if not family:
        return ""
    serif = generic == "serif" or (not generic and SERIF_HINT.search(family))
    fallback = "Georgia, serif" if serif else "Arial, sans-serif"
    return f"'{family}', {fallback}"


def one_length(value):
    """A site's corner value as one length: of "8px 8px 0 0" or "50% / 10%", the first that is not zero. Anything else as it is."""
    parts = re.split(r"[\s/]+", value.strip()) if isinstance(value, str) else []
    if len(parts) < 2 or not all(brandvalues.LENGTH.fullmatch(p) for p in parts):
        return value
    return next((p for p in parts if not re.fullmatch(r"0[a-z%]*", p)), parts[0])


# ---- confirm ----------------------------------------------------------------------------------------------------------

def confirm(candidates, picks, previous=None, today=None, confirmed=False, slug=None):
    """brand-kit.json from the candidates and the person's picks, plus a list of warnings to tell them. `confirmed` only when
    the person said yes to the summary. What belongs to one org (its names for the pictures, whether the brand goes org-wide) is
    never in the kit. `slug` is the brand folder's name: an update of another name does not carry the old one along. A value the
    scan read that a kit cannot hold is left out and said; one the person picked is refused by validate."""
    warnings = []
    defaults = candidates.get("defaults") or {}
    pick = lambda key: picks[key] if key in picks else defaults.get(key)
    brand_name = picks.get("brandName") or candidates.get("brandName") or (previous or {}).get("brandName")
    if not brand_name:
        raise ValueError("no brand name: put brandName in the picks")
    slug = slugify(slug or candidates.get("slug") or (previous or {}).get("slug") or brand_name)
    if (previous or {}).get("slug") and previous["slug"] != slug:
        warnings.append(f"This kit is {slug} now, and was {previous['slug']}: an org's names for its pictures are kept under the old one, so load "
                        "them again where they are used (a picture an org has is found, not loaded twice).")

    def usable(key, value, ok):
        if key in picks or ok(value):
            return True
        warnings.append(f"The site's {key} ({brandvalues.short(value)}) is not a value a kit can hold, so it was left out. Pick one if you want it.")
        return False

    colors = {}
    primary = pick("primary")
    if not primary:
        raise ValueError("no brand color: pick primary")
    primary = normalize_hex(primary)
    colors["primary"] = darken_to(primary)
    if colors["primary"] != primary:
        colors["primaryOriginal"] = primary
    # The original of a darkened brand color is the accent unless the person picked one, or none, on purpose
    accent = picks.get("accent") if "accent" in picks else (colors.get("primaryOriginal") or defaults.get("accent"))
    accent = normalize_hex(accent) if accent else None
    if "primaryOriginal" in colors:
        warnings.append(f"Brand color {primary} has {contrast(primary):.2f}:1 on white, below 4.5:1, so buttons and links use "
                        f"{colors['primary']} ({contrast(colors['primary']):.2f}:1)" + (f"; {primary} stays as the accent." if accent == primary else "."))
    if pick("heading"):
        heading = normalize_hex(pick("heading"))
        colors["heading"] = darken_to(heading)
        if colors["heading"] != heading:
            warnings.append(f"Heading color {heading} was darkened to {colors['heading']} to reach 4.5:1 on white.")
    if accent:
        colors["accent"] = accent
    if pick("background"):
        background = normalize_hex(pick("background"))
        if contrast(TEXT_ON_BACKGROUND, background) < MIN_CONTRAST:
            warnings.append(f"Background {background} is too dark for body text ({contrast(TEXT_ON_BACKGROUND, background):.2f}:1); "
                            "it was left out. Pick a light tint.")
        else:
            colors["background"] = background

    fonts = {}
    generics = {f.get("family"): f.get("generic", "") for role in ("body", "heading") for f in (candidates.get("fonts") or {}).get(role, [])}
    for role, key in (("body", "bodyFont"), ("heading", "headingFont")):
        family = pick(key)
        if family and usable(key, family, lambda v: brandvalues.FAMILY.fullmatch(v.strip().strip("'\""))):
            fonts[role] = family.strip().strip("'\"")
            fonts[role + "Stack"] = font_stack(fonts[role], generics.get(fonts[role], ""))
    found = candidates.get("fonts") or {}
    chosen, google = [fonts[role] for role in ("heading", "body") if fonts.get(role)], found.get("googleFonts") or {}
    href = pick("fontsHref") or found.get("googleFontsHref")
    lacks = not link_covers(href, {f: google[f] for f in chosen if f in google})
    if not pick("fontsHref") and google and (lacks or href == google_fonts_href(google)):
        href = google_fonts_href(google, chosen)  # one link, with only the fonts picked; the site's own link stays as it is
    loaded = google_families(href or "")
    missing = [f for f in dict.fromkeys(chosen) if loaded and f not in loaded and f.lower() not in SYSTEM_FONTS]
    if missing:
        warnings.append(f"The font link does not load {' or '.join(missing)}: the site gets it another way. Ask where it comes from, or pick a Google font.")
    if href and fonts and usable("fontsHref", href, brandvalues.HREF.fullmatch):
        fonts["href"] = href

    style = {}
    for key in ("cornerRadius", "buttonRadius", "headingWeight", "buttonStyle"):
        value = pick(key)
        value = "999px" if key == "buttonRadius" and value == "pill" else value
        if key in ("cornerRadius", "buttonRadius") and one_length(value) != value:
            warnings.append(f"The site rounds its corners differently ({brandvalues.short(value)}), and a form has one value: {one_length(value)} is used. Say another if you want it.")
            value = one_length(value)
        if value not in (None, "") and usable(key, value, lambda v: brandvalues.STYLE_RULES[key][0](str(v))):
            style[key] = str(value)

    images, files = {}, {}
    for role in IMAGE_ROLES:
        image = resolve_image(candidates, pick(role))
        if image:
            images[role] = {}
            files[role] = image["url"]
    photos = [p for p in (resolve_image(candidates, ref) for ref in (pick("photos") or [])) if p]
    for n, image in enumerate(photos):
        label = re.sub(r"\.[a-z]+$", "", "".join(c for c in (image.get("label") or "") if brandvalues.text_problem(c, empty=True) is None))[:40].strip() or str(n + 1)
        role = "photos/" + slugify(label)
        while role in images:
            role = f"{role}-{n + 1}"
        images[role] = {"label": label}
        files[role] = image["url"]
    if "logo" in images:
        images["logo"]["alt"] = picks.get("logoAltText") or brand_name
    if "banner" in images and picks.get("bannerAltText"):
        images["banner"]["alt"] = picks["bannerAltText"]
    if any(image and image.get("people") for image in [resolve_image(candidates, pick(r)) for r in IMAGE_ROLES] + photos):
        warnings.append("A picked photo shows identifiable people: confirm the organization has their permission before it goes public.")

    voice = {}
    given = pick("voice") or {}
    for key in ("adjectives", "do", "avoid", "sampleHeadings", "sampleButtons"):
        values = [v.strip() for v in (given.get(key) or []) if str(v).strip()] if all(isinstance(v, str) for v in given.get(key) or []) else given[key]
        if values:
            voice[key] = values
    if "sampleButtons" not in voice and candidates.get("buttons"):
        voice["sampleButtons"] = [b for b in candidates["buttons"] if brandvalues.text_problem(b) is None][:6]
    if "sampleHeadings" not in voice and candidates.get("headings"):
        voice["sampleHeadings"] = [h for h in candidates["headings"] if brandvalues.text_problem(h) is None][:6]

    kit = {
        "brandName": brand_name,
        "version": int((previous or {}).get("version") or 0) + 1,
        "source": candidates.get("source") or picks.get("source") or "",
        "slug": slug,
        "colors": colors,
        "fonts": fonts,
        "style": style,
        "images": images,
        "voice": voice,
    }
    if picks.get("assetPrefix"):
        kit["imagePrefix"] = picks["assetPrefix"]
    if picks.get("design"):  # the person said just this form: kept as "<Organization> <design> design", not the default
        kit["design"] = picks["design"]
    if confirmed:
        kit["confirmedOn"] = today or datetime.date.today().isoformat()
    if picks.get("placeholder") is True or PLACEHOLDER.search(brand_name.strip()):
        kit["placeholder"] = True
        warnings.append(f"{brand_name} is a placeholder, not the organization's name. Ask for the real name; until then the kit "
                        "cannot be saved.")
    if candidates.get("programPage"):
        kit["programPage"] = candidates["programPage"]
    if picks.get("bannerFocal"):
        kit["bannerFocal"] = picks["bannerFocal"]
    return kit, files, warnings


# ---- validate ---------------------------------------------------------------------------------------------------------

def validate(kit):
    """Every problem, as plain sentences: what each value may be (brandvalues.py, shared), and what a kit must have."""
    problems = brandvalues.problems(kit)
    if not isinstance(kit, dict):
        return problems
    need = lambda cond, msg: None if cond else problems.append(msg)
    need("brandName" in kit, "brandName: the organization's name is required")
    need("version" in kit, "version: a whole number, 1 or more")
    for key in ("assets", "orgDefault"):
        need(key not in kit, f"{key}: an older kit (it holds one org's own names or choice). Bring it in: kit_artifact.py older")
    colors, images = ({} if not isinstance(kit.get(k, {}), dict) else kit.get(k, {}) for k in ("colors", "images"))
    need("primary" in colors, "colors.primary: the brand color is required")
    for key in ("primary", "heading"):
        value = colors.get(key)
        if isinstance(value, str) and brandvalues.COLOR.fullmatch(value) and contrast(value) < MIN_CONTRAST:
            problems.append(f"colors.{key}: {value} has {contrast(value):.2f}:1 on white; it needs 4.5:1 (brandkit.py contrast)")
    if isinstance(images.get("logo"), dict):
        need("alt" in images["logo"], "images.logo.alt: the logo needs alt text (usually the organization's name)")
    return problems


def save_problems(kit):
    """Why this kit cannot be published, nor its pictures and colors saved to an org; empty when they can."""
    problems = []
    if kit.get("placeholder") or PLACEHOLDER.search(str(kit.get("brandName") or "")[:200].strip()):
        problems.append(f"{brandvalues.short(kit.get('brandName'))} is a placeholder name. Ask for the organization's name, then confirm the kit again.")
    if not kit.get("confirmedOn"):
        problems.append("The person has not confirmed this kit. Show the summary; on their yes, run confirm again with --confirmed.")
    return problems


# ---- the confirmation, kept beside the kit ------------------------------------------------------------------------------

RECEIPT = "confirmed.json"  # written only by a step that runs on the person's yes: confirm --confirmed, older --confirmed, read


def confirmation_mark(kit):
    """The same for the same confirmed values. What a publish adds (the digest, each picture's file and checksum) is left out,
    so a published kit still matches the yes it was published on."""
    values = {k: v for k, v in kit.items() if k != "digest"}
    if isinstance(values.get("images"), dict):
        values["images"] = {role: {k: v for k, v in entry.items() if k not in ("file", "md5")} if isinstance(entry, dict) else entry
                            for role, entry in values["images"].items()}
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def write_receipt(folder, kit, came_from):
    """Record the person's yes to these values: `came_from` is `picks` (their picks and their yes to the summary), `older file`
    or `artifact` (a kit published before, read back)."""
    receipt = {"mark": confirmation_mark(kit), "confirmedOn": kit.get("confirmedOn"), "from": came_from}
    (pathlib.Path(folder) / RECEIPT).write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8")


def receipt_problems(folder, kit):
    """Why this kit was never confirmed here; empty when the confirm step wrote it on the person's yes and it is unchanged since.
    A brand-kit.json written by hand, with a date in confirmedOn, is not a confirmed kit."""
    try:
        receipt = json.loads((pathlib.Path(folder) / RECEIPT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        receipt = None
    if not isinstance(receipt, dict):
        return ["This kit was never confirmed: brand-kit.json was not written by the confirm step. Show the picks and the summary, "
                "and only on the person's yes run brandkit.py confirm with --confirmed."]
    if receipt.get("mark") != confirmation_mark(kit):
        return ["brand-kit.json was changed after the person confirmed it. Make the change in the picks, run confirm again, "
                "show the summary and ask again."]
    return []


# ---- what other skills take ------------------------------------------------------------------------------------------

def tokens(kit):
    """Form Style values by Global Styles token name. Only brand values: layout sizes stay with each template."""
    colors, fonts, style = kit.get("colors") or {}, kit.get("fonts") or {}, kit.get("style") or {}
    out = {}
    if colors.get("primary"):
        out["--ftk-color-primary"] = colors["primary"]
        out["--ftk-color-on-primary"] = "#ffffff"  # the primary always reaches 4.5:1 on white, so white text reads on it
    if colors.get("heading"):
        out["--ftk-header-title-color"] = colors["heading"]
    if fonts.get("body"):
        out["--ftk-font-family"] = fonts.get("bodyStack") or font_stack(fonts["body"])
    if fonts.get("heading"):
        out["--ftk-font-family-heading"] = fonts.get("headingStack") or font_stack(fonts["heading"])
    if style.get("headingWeight"):
        out["--ftk-font-weight-heading"] = style["headingWeight"]
    if style.get("cornerRadius"):
        out["--ftk-radius-medium"] = style["cornerRadius"]
    if style.get("buttonRadius") and style.get("buttonRadius") != style.get("cornerRadius"):
        out["--ftk-button-radius"] = style["buttonRadius"]
    return out


def style_field(token, namespace="FlowToolKit__"):
    """--ftk-color-primary -> FlowToolKit__Color_Primary__c: every Global Styles token maps to one Form Style Defaults field."""
    return namespace + "_".join(part.capitalize() for part in token.removeprefix("--ftk-").split("-")) + "__c"


def logo_fields(kit, logo, namespace="FlowToolKit__"):
    """Default Logo and its alt text; `logo` is the logo's Asset File name in this org, None when it has none."""
    if not logo:
        return {}
    alt = ((kit.get("images") or {}).get("logo") or {}).get("alt")
    return {namespace + "Default_Logo__c": logo, **({namespace + "Default_Logo_Alt_Text__c": alt} if alt else {})}


def global_styles_import(kit, exported=None):
    """Import replaces every saved org style, so the org's exported values win and the kit only fills what is blank."""
    current = dict(exported or {})
    merged = dict(current)
    added = []
    for token, value in tokens(kit).items():
        if token not in merged or merged[token] in (None, ""):
            merged[token] = value
            added.append(token)
    kept = sorted(t for t, v in tokens(kit).items() if t in current and current[t] not in (None, "") and str(current[t]).lower() != str(v).lower())
    return dict(sorted(merged.items())), added, kept


def kit_copies(kit, index, link):
    """images_from_kit: the kit's logo and banner as assets of the kit's own artifact, by the ids its design-system.json holds,
    so a canvas copies them in one copy_asset call (the Design type's SKILL.md, step 4) and never names the kit's blob url or a
    website's address, which a canvas does not load (issue 492)."""
    files = {f"assets/{g}/{f.get('name')}": f for g, body in ((index or {}).get("assetGroups") or {}).items()
             for f in (body.get("files") or {}).values()}
    out = {}
    for role in ("logo", "banner"):
        found = files.get(((kit.get("images") or {}).get(role) or {}).get("file"))
        if link and found and found.get("blob"):
            out[role] = {"from": link, "id": str(found["blob"]).removeprefix("/_blob/"), "size": found.get("size")}
    return out


def plan_style(kit, images=None, names=None):
    """The keys form-design's plan.json takes from the kit (../../shared/standards/plan-format.md). `names` are this org's Asset File
    names by role; a picture without one is drawn, and loaded before the build."""
    colors, fonts, style, pictures, voice = (kit.get(k) or {} for k in ("colors", "fonts", "style", "images", "voice"))
    names = names or {}
    plan_style_keys = {"brand": colors.get("primary"), "heading_color": colors.get("heading"), "accent": colors.get("accent"),
                       "background": colors.get("background"), "font": fonts.get("body"), "heading_font": fonts.get("heading"),
                       "fonts_href": fonts.get("href"), "Corner radius": style.get("cornerRadius"),
                       "button_radius": style.get("buttonRadius"), "heading_weight": style.get("headingWeight"),
                       "brand_kit": kit.get("slug") or slugify(kit.get("brandName"))}
    out = {"style": {k: v for k, v in plan_style_keys.items() if v},
           "assets": {k: v for k, v in {"logo": names.get("logo"), "banner": names.get("banner"), "tile": names.get("tile"),
                                        "logo_alt": (pictures.get("logo") or {}).get("alt"),
                                        "banner_alt": (pictures.get("banner") or {}).get("alt")}.items() if v}}
    if images:
        out["images"] = images
    swatches = [[name, colors[key], role] for key, name, role in (
        ("primary", "Brand", "buttons, links, selected choices"), ("heading", "Heading", "titles"),
        ("accent", "Accent", "highlights and dividers"), ("background", "Background", "behind the form")) if colors.get(key)]
    out["brand_board"] = {"headline": kit.get("brandName"), "tone": ", ".join(voice.get("adjectives") or []),
                          "copy": (voice.get("sampleHeadings") or [])[:3], "swatches": swatches,
                          "pictures": [role for role in ("logo", "banner") if role in pictures]}  # the drawing fails without them
    return out


# ---- command line -----------------------------------------------------------------------------------------------------

def picks_from_numbers(candidates, text, brand_name=None):
    """picks.json from the numbers the person answered with. Two numbers for one pick: the later one (photos keep them all).
    Raises ValueError on a number that is not in the list."""
    listed = {entry["n"]: entry for entry in candidates.get("chatPicks") or []}
    picks = {"brandName": brand_name or candidates.get("brandName") or ""}
    photos, names = [], {}
    for number in (int(n) for n in re.findall(r"\d+", text or "")):
        entry = listed.get(number)
        if entry is None:
            raise ValueError(f"{number} is not in the list (1 to {len(listed)})")
        name = str(entry.get("text") or entry["value"])  # said back by its name, never its number
        if entry["pick"] == "photos":
            photos += [] if entry["value"] is None else [entry["value"]]
            names["photos"] = names.get("photos", []) + ([] if entry["value"] is None else [name])
        else:
            picks[entry["pick"]] = entry["value"]
            names[entry["pick"]] = name
    if photos:
        picks["photos"] = photos
    for entry in listed.values():  # the tone has no guess in the scan, so the recommended one is written out
        if entry.get("recommended") and entry["pick"] == "voice" and "voice" not in picks:
            picks["voice"] = entry["value"]
            names["voice"] = str(entry.get("text"))
    if names:
        picks["names"] = names  # every pick by its name, so the person and the chat read the same thing back
    return picks


def main(argv=None):
    """A refusal ends with exit code 1, whatever refused it."""
    try:
        return command(argv)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError) as error:
        print(f"refused: {str(error)[:400]}", file=sys.stderr)
        return 1


def command(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("contrast")
    p.add_argument("colors", nargs="+")
    p = sub.add_parser("picks")
    p.add_argument("candidates")
    p.add_argument("--numbers", required=True, help='the person\'s answer, "2 8 11"; "" keeps every recommendation')
    p.add_argument("--name", help="the brand name, when the person gave or corrected it")
    p.add_argument("--out", required=True)
    p = sub.add_parser("confirm")
    p.add_argument("candidates")
    p.add_argument("picks")
    p.add_argument("--out", required=True)
    p.add_argument("--previous", help="the kit read from its design system, when this is an update")
    p.add_argument("--today")
    p.add_argument("--confirmed", action="store_true", help="only after the person said yes to the summary: dates the kit")
    p = sub.add_parser("validate")
    p.add_argument("kit")
    p = sub.add_parser("tokens")
    p.add_argument("kit")
    p = sub.add_parser("global-styles")
    p.add_argument("kit")
    p.add_argument("--export", help="the JSON from Global Styles, Export (leave out when nothing is saved)")
    p.add_argument("--out", required=True)
    p.add_argument("--org-wide", action="store_true", help="only when the person, asked for this save, said org-wide: it changes every form with no style of its own")
    p = sub.add_parser("plan-style")
    p.add_argument("kit")
    p.add_argument("--plan-dir", help="the form's folder; image paths are written relative to it")
    p.add_argument("--config", default="flow-tool-kit.json", help="the project config, for this org's picture names")
    p.add_argument("--org", help="the org's Id in it (default: the only org there)")
    p.add_argument("--from-kit", help="the brand kit's link: with --index, its pictures are copied to the canvas (images_from_kit)")
    p.add_argument("--index", help="the kit's project/design-system.json, which holds each picture's asset id")
    a = parser.parse_args(argv)

    if a.command == "contrast":
        for value in a.colors:
            hex_color = normalize_hex(value)
            ratio = contrast(hex_color)
            fixed = darken_to(hex_color)
            print(f"{hex_color}: {ratio:.2f}:1 on white" + ("" if fixed == hex_color else f"; {fixed} reaches {contrast(fixed):.2f}:1"))
        return 0
    if a.command == "picks":
        try:
            picks = picks_from_numbers(load(a.candidates), a.numbers, a.name)
        except ValueError as error:
            print(error, file=sys.stderr)
            return 1
        pathlib.Path(a.out).write_text(json.dumps(picks, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{a.out}: {', '.join(k for k in picks if k not in ('brandName', 'names')) or 'every recommendation'}")
        for pick, name in (picks.get("names") or {}).items():
            print(f"  {pick}: {'; '.join(name) if isinstance(name, list) else name}")
        return 0
    if a.command == "confirm":
        previous = load(a.previous) if a.previous else None
        problems = brandvalues.problems(previous) if previous else []
        if problems:
            print("the previous kit cannot be used:\n" + "\n".join(problems), file=sys.stderr)
            return 1
        kit, files, warnings = confirm(load(a.candidates), load(a.picks), previous, a.today, a.confirmed,
                                       pathlib.Path(a.out).resolve().parent.name)
        problems = validate(kit)
        if problems:
            print("\n".join(problems), file=sys.stderr)
            return 1
        out = pathlib.Path(a.out)
        out.write_text(json.dumps(kit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (out.parent / "picked-files.json").write_text(json.dumps(files, indent=1) + "\n", encoding="utf-8")
        if a.confirmed:
            write_receipt(out.parent, kit, "picks")
        else:
            (out.parent / RECEIPT).unlink(missing_ok=True)  # a draft: an earlier yes is not a yes to these values
        for w in warnings:
            print("note:", w)
        print(f"{out}: {kit['brandName']} version {kit['version']}, {'confirmed' if a.confirmed else 'a draft until the person confirms it'}, "
              f"{len(kit['images'])} pictures; picked image addresses in "
              f"{out.parent / 'picked-files.json'}")
        return 0
    kit = load(a.kit)
    if a.command == "validate":
        problems = validate(kit)
        print("\n".join(problems) if problems else f"{a.kit}: valid")
        return 1 if problems else 0
    if a.command in ("tokens", "global-styles", "plan-style"):
        problems = validate(kit)
        if problems:
            print("\n".join(problems), file=sys.stderr)
            return 1
    if a.command == "tokens":
        print(json.dumps(tokens(kit), indent=1))
        return 0
    if a.command == "global-styles":
        problems = save_problems(kit) + ([] if a.org_wide else [
            "Global Styles change every form, and the person did not say org-wide for this save (--org-wide). Keep the brand on this form's Form Template."])
        if problems:
            print("\n".join(problems), file=sys.stderr)
            return 1
        exported = None
        if a.export:
            text = pathlib.Path(a.export).read_text(encoding="utf-8").strip()
            exported = json.loads(text) if text else {}
        merged, added, kept = global_styles_import(kit, exported)
        pathlib.Path(a.out).write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"out": a.out, "added": added, "kept_org_values": kept,
                          "logo": "set the Default Logo by hand: Global Styles, Logo, Select Image" if "logo" in (kit.get("images") or {}) else None}, indent=1))
        return 0
    if a.command == "plan-style":
        images = None
        manifest = pathlib.Path(a.kit).parent / "assets" / "manifest.json"
        if manifest.exists():
            files = load(manifest)
            base = pathlib.Path(a.plan_dir).resolve() if a.plan_dir else pathlib.Path.cwd()
            images = {}
            for role in ("logo", "banner"):
                entry = files.get(role) or {}
                path = entry.get("canvas") or entry.get("file")
                if path:
                    images[role] = os.path.relpath((manifest.parent / path).resolve(), base).replace(os.sep, "/")
        names = brandimages.names_in_org(brandimages.load_config(a.config), kit.get("slug") or slugify(kit["brandName"]), a.org)
        out = plan_style(kit, images, names)
        copies = kit_copies(kit, load(a.index) if a.index else None, a.from_kit)
        if copies:
            out["images_from_kit"] = copies
        print(json.dumps(out, indent=1, ensure_ascii=False))
        unnamed = [r for r in ("logo", "banner", "tile") if r in (kit.get("images") or {}) and r not in names]
        if unnamed:
            print(f"note: not known in this org yet: {', '.join(unnamed)}. Draw with the pictures; before the build, load them into the org "
                  "(asked first), record the names and run this again.", file=sys.stderr)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
