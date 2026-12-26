#!/usr/bin/env python3
"""The confirmed brand kit, brand-kit.json: build it from the person's picks, check it, and hand its values to other skills.

    python3 brandkit.py start --org "<Organization>" --site <main website> [--program <page>] [--previous <the kit read from its design system>]
    python3 brandkit.py contrast <hex> [<hex> ...]
    python3 brandkit.py picks <candidates.json> --numbers "2 8 11" --out <picks.json> [--name "<brand name>"] [--set <key>=<value> ...]
    python3 brandkit.py confirm <candidates.json> <picks.json> [--picker=<link> | --as-found] [--previous <the kit read from its design system>]
                                [--whose=organization | --whose=form --design=<name>] [--draft=<id> --their-words="<their reply>"]
    python3 brandkit.py validate <brand-kit.json>
    python3 brandkit.py tokens <brand-kit.json>
    python3 brandkit.py global-styles <brand-kit.json> --org-wide [--export <exported.json>] --out <global-styles-import.json>
    python3 brandkit.py plan-style <brand-kit.json> [--plan-dir _forms/<slug>] [--config flow-tool-kit.json] [--org <org Id>]
                                   [--from-kit <the kit's link> --index <its project/design-system.json>]

start          the first command: the line a chat's first reply says, the brand's folder (its name comes from the organization's name,
               or from the kit that exists), and the commands that come next with that folder in them. Makes the folder.
contrast       each color's contrast with white, and the darkened shade that reaches 4.5:1 when it falls short.
picks          picks.json from candidates.json's numbered `chatPicks`, numbers kept internal (the person picks in the picker,
               never by number): --numbers "" is every recommendation, the picker's pre-selected picks. A pick given no
               number keeps the recommendation. `names` holds each pick by its name, to say back.
confirm        a new kit's first run asks whose it is, and saves nothing (kitroute.py). The next (--whose), and an update's first, shows the
               draft and its one question. The last has the draft's id and the person's reply word for word (--their-words): only a
               plain yes (plainyes.py) writes brand-kit.json in the plugin's shared format (../../shared/standards/brand-kit.md) and
               confirmed.json beside it. An id that is not the current draft's is refused and the draft is shown again.
               Brand color and heading color are darkened to 4.5:1 on white when needed. An update (kitupdate.py) keeps every
               value nobody asked to change. A brand-kit.json the confirm step did not write is never published.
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
import apiname  # noqa: E402
import brandimages  # noqa: E402
import brandvalues  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
from site_styles import google_families, google_fonts_href, link_covers  # noqa: E402
from brandvalues import IMAGE_FILE, IMAGE_ROLES, SYSTEM_FONTS  # noqa: E402,F401

TEXT_ON_BACKGROUND = "#1b1f24"  # the darkest body text a form shows on a tinted background
ASSET_NAME = re.compile(r"^[A-Za-z](?:[A-Za-z0-9]|_(?!_))*$")
PREFIX = re.compile(r"^[A-Za-z](?:[A-Za-z0-9]|_(?!_)){0,14}__(?=[A-Za-z])")  # a packaged asset's, or a namespaced org's own
# Names nobody gave: what gets written when the organization's name is not known yet
PLACEHOLDER = re.compile(r"^(?:(?:my|our|your|the|an?|this|sample|example|test|demo)\s+)?(?:own\s+)?(?:organi[sz]ation|company|brand|client|nonprofit|charity|business)"
                         r"(?:\s+name)?$|^(?:tbd|unknown|placeholder|untitled)\b|^\[.*\]$|^<.*>$", re.I)
ROLE_LABELS = {"logo": "Logo", "logoAlternate": "Logo Alternate", "favicon": "Favicon", "banner": "Banner", "tile": "Tile"}
SERIF_HINT = re.compile(r"serif|garamond|georgia|merriweather|playfair|lora|baskerville|caslon|times|bodoni|crimson|libre|slab|roboto slab|pt serif|noto serif|source serif|cormorant|spectral", re.I)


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
    return apiname.make(" ".join(w[0].upper() + w[1:] for w in words), "Brand")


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
    scan read that a kit cannot hold is left out and said; one the person picked is refused by validate. An update of a saved kit
    is kitupdate.py's: it keeps every value nobody asked to change."""
    if previous:
        import kitupdate
        return kitupdate.update(candidates, picks, previous, today, confirmed, slug)
    warnings = []
    defaults = candidates.get("defaults") or {}
    pick = lambda key: picks[key] if key in picks else defaults.get(key)
    brand_name = picks.get("brandName") or candidates.get("brandName")
    if not brand_name:
        raise ValueError("no brand name: put brandName in the picks")
    slug = slugify(slug or candidates.get("slug") or brand_name)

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
    if href and fonts and usable("fontsHref", href, brandvalues.HREF.fullmatch):
        fonts["href"] = href
    warnings += font_notes(chosen, fonts.get("href"))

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
    for image in new_photos(photos, files):
        label = photo_label(image) or str(len(images) + 1)
        role = photo_role(label, images)
        images[role] = {"label": label}
        files[role] = image["url"]
    if "logo" in images:
        images["logo"]["alt"] = picks.get("logoAltText") or brand_name
    if "banner" in images and picks.get("bannerAltText"):
        images["banner"]["alt"] = picks["bannerAltText"]
    if any(image and image.get("people") for image in [resolve_image(candidates, pick(r)) for r in IMAGE_ROLES] + photos):
        warnings.append(PEOPLE)

    voice = {}
    given = pick("voice") or {}
    for key in ("adjectives", "do", "avoid", "sampleHeadings", "sampleButtons"):
        values = voice_list(given.get(key))
        if values:
            voice[key] = values
    if "sampleButtons" not in voice and candidates.get("buttons"):
        voice["sampleButtons"] = [b for b in candidates["buttons"] if brandvalues.text_problem(b) is None][:6]
    if "sampleHeadings" not in voice and candidates.get("headings"):
        voice["sampleHeadings"] = [h for h in candidates["headings"] if brandvalues.text_problem(h) is None][:6]

    kit = {
        "brandName": brand_name,
        "version": 1,
        "source": picks.get("source") or candidates.get("source") or "",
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
    if picks.get("programPage") or candidates.get("programPage"):
        kit["programPage"] = picks.get("programPage") or candidates["programPage"]
    if picks.get("bannerFocal"):
        kit["bannerFocal"] = picks["bannerFocal"]
    return kit, files, warnings


PEOPLE = "A picked photo shows identifiable people: confirm the organization has their permission before it goes public."


def photo_label(image):
    return re.sub(r"\.[a-z]+$", "", "".join(c for c in (image.get("label") or "") if brandvalues.text_problem(c, empty=True) is None))[:40].strip()


# The last word of every slot a kit's own pictures and a design system's purposes have (brand_system.py): never a photo's name, so
# a photo labelled "Tile" cannot take the tile's place
RESERVED = ("logo", "logo-alternate", "favicon", "header", "banner", "tile", "form", "program", "thank-you", "email-header")


def photo_role(label, *taken):
    """photos/<name> for a label: never a reserved name, nor one that is in `taken`."""
    name = slugify(label)
    role = base = "photos/" + (f"{name}-photo" if name in RESERVED else name)
    number = 1
    while any(role in names for names in taken):
        number += 1
        role = f"{base}-{number}"
    return role


def new_photos(photos, files):
    """The photos once each: a site can list one picture twice."""
    seen = {address for role, address in files.items() if role.startswith("photos/")}
    return [p for p in photos if p["url"] not in seen and not seen.add(p["url"])]


def candidates_mark(candidates):
    """The mark of one scan's candidates. Picks name pictures by their number in it, so they are good for that scan alone."""
    content = {k: v for k, v in candidates.items() if k not in ("chatPicks", "previousFile", "slug")}
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def voice_list(values):
    """One of the voice's lists with its blanks gone; what is not a list of texts stays as it is, for validate to refuse."""
    values = values or []
    return [v.strip() for v in values if v.strip()] if isinstance(values, list) and all(isinstance(v, str) for v in values) else values


def font_notes(families, href):
    """What is true of each font the link does not load. A link that is not Google's is not read, so nothing is said of what it loads."""
    loaded = google_families(href or "")
    if href and not loaded:
        return ["The kit's font link is not a Google Fonts link, so which fonts it loads was not checked."]
    return [f"No font link in the kit loads {f}: it shows where the page already loads it, and elsewhere as {font_stack(f).split(', ', 1)[1].split(',')[0]}. "
            "A link of its own, or a Google font in its place, would show it everywhere." for f in dict.fromkeys(families) if f not in loaded and f.lower() not in SYSTEM_FONTS]


# ---- validate ---------------------------------------------------------------------------------------------------------

def too_light(kit):
    """The colors of a kit that text does not read on: {key: contrast with white}."""
    colors = kit.get("colors") if isinstance(kit.get("colors"), dict) else {}
    return {key: contrast(colors[key]) for key in ("primary", "heading")
            if isinstance(colors.get(key), str) and brandvalues.COLOR.fullmatch(colors[key]) and contrast(colors[key]) < MIN_CONTRAST}


def kit_problems(folder, kit):
    """`validate` for a kit confirmed in this folder: a too light color the saved kit had, and the update left alone, is not refused."""
    try:
        receipt = json.loads((pathlib.Path(folder) / RECEIPT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        receipt = {}
    return validate(kit, receipt.get("tooLight") or () if isinstance(receipt, dict) else ())


def validate(kit, kept=()):
    """Every problem, as plain sentences: what each value may be (brandvalues.py, shared), and what a kit must have. `kept`: the colors
    an update keeps as the saved kit had them, too light or not."""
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
    for key, value in too_light(kit).items():
        if key not in kept:
            problems.append(f"colors.{key}: {colors[key]} has {value:.2f}:1 on white; it needs 4.5:1 (brandkit.py contrast)")
    if isinstance(images.get("logo"), dict):
        need("alt" in images["logo"], "images.logo.alt: the logo needs alt text (usually the organization's name)")
    return problems


def save_problems(kit):
    """Why this kit cannot be published, nor its pictures and colors saved to an org; empty when they can."""
    problems = []
    if kit.get("placeholder") or PLACEHOLDER.search(str(kit.get("brandName") or "")[:200].strip()):
        problems.append(f"{brandvalues.short(kit.get('brandName'))} is a placeholder name. Ask for the organization's name, then confirm the kit again.")
    if not kit.get("confirmedOn"):
        problems.append("The person has not confirmed this kit. Show the summary; run confirm again with their reply to it (--their-words).")
    return problems


# ---- the confirmation, kept beside the kit ------------------------------------------------------------------------------

RECEIPT = "confirmed.json"  # written only by a step that runs on the person's yes: confirm with a plain yes, and read of a file that is as it was published


def digest_of(kit):
    """The digest a publish writes in the kit's own file (brand_system.kit_json): the file is as it was published while it matches."""
    return hashlib.sha256(json.dumps({k: v for k, v in kit.items() if k != "digest"}, sort_keys=True).encode()).hexdigest()


def confirmation_mark(kit):
    """The same for the same confirmed values. What a publish adds (the digest, each picture's file and checksum) is left out,
    so a published kit still matches the yes it was published on."""
    values = {k: v for k, v in kit.items() if k != "digest"}
    if isinstance(values.get("images"), dict):
        values["images"] = {role: {k: v for k, v in entry.items() if k not in ("file", "md5")} if isinstance(entry, dict) else entry
                            for role, entry in values["images"].items()}
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def write_receipt(folder, kit, came_from, **more):
    """Record the person's yes to these values: `came_from` is `picks` (their picks and their yes to the summary)
    or `artifact` (a kit published before, read back as it was published). `more`: what kitroute.py adds (whose it is, their words, how the pictures were taken)."""
    receipt = {"mark": confirmation_mark(kit), "confirmedOn": kit.get("confirmedOn"), "from": came_from, **more}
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
                "and run brandkit.py confirm with their reply (--their-words): it saves only on the person's yes."]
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
    picks = {"brandName": brand_name or candidates.get("brandName") or "", "from": "numbers" if re.search(r"\d", text or "") else "recommendations",
             "of": candidates_mark(candidates)}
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


PICK_TEXTS = ("brandName", "primary", "heading", "accent", "background", "bodyFont", "headingFont", "fontsHref", "cornerRadius", "buttonRadius", "headingWeight", "buttonStyle",
              "logoAltText", "bannerAltText", "assetPrefix", "source", "programPage", "design")
PICK_DATA = ("logo", "logoAlternate", "favicon", "banner", "tile", "photos", "voice", "bannerFocal", "placeholder")


def picks_file(a):
    """What `picks` writes: the answer in words (--numbers), or the file that is there, with each pick the person asked for (--set)."""
    import kitroute
    candidates = load(a.candidates)
    again = lambda *more: "  " + kitroute.script("brandkit.py", "picks", a.candidates, "--out", a.out, *more)
    if a.numbers is None and not (a.set or a.name or a.drop):
        raise Stop("Say what to write. For every recommendation run:\n" + again("--numbers=") + "\nFor a change of the picks that are there:\n" + again() + " --set=<key>=<value>")
    if a.numbers is None and not pathlib.Path(a.out).is_file():
        raise Stop(f"{a.out} is not there yet. Read the document the picker saved into it, or, on \"go with your recommendations\", run:\n" + again("--numbers="))
    picks = picks_from_numbers(candidates, a.numbers, a.name) if a.numbers is not None else load(a.out)
    if picks.get("of") not in (None, candidates_mark(candidates)):
        raise Stop(f"{a.out} was made from another scan's pictures, and its numbers mean others here. Show the picker again, or, on \"go with your recommendations\", run:\n" + again("--numbers="))
    if a.name:
        picks["brandName"] = a.name
        picks.pop("placeholder", None)
    for key in a.drop:  # said no to: the saved kit's value stays (issue 817)
        if key not in (picks.get("set") or []):
            raise ValueError(f"--drop {key}: no change of it was asked for. The changes are {', '.join(picks.get('set') or ['none'])}")
        picks["set"] = [k for k in picks["set"] if k != key]
        for held in (picks, picks.get("names") or {}, picks.get("askedWith") or {}):
            held.pop(key, None)
    said = (kitroute.read_json(pathlib.Path(a.out).with_name(kitroute.ASKED)).get("replies") or [])[-1:] if a.set else []  # the reply to the last draft that asked for this
    here = lambda value: str(pathlib.Path(value).resolve()) if isinstance(value, str) and "://" not in value and not value.isdigit() and pathlib.Path(value).is_file() else value
    for item in a.set:
        key, _, value = item.partition("=")
        if key.startswith("photos/") and value:  # one photo: in the place of the saved one of that name, else added
            if "photos" not in picks:
                picks["photos"] = list((candidates.get("defaults") or {}).get("photos") or [])
            before = picks.get("photoFor") or {}
            picks["photos"] = [x for x in picks["photos"] if before.get(str(x)) != key and (resolve_image(candidates, x) or {}).get("saved") != key]
            stands_for = picks["photoFor"] = {path: role for path, role in before.items() if role != key}
            if any(image.get("saved") == key for image in candidates.get("images") or []):
                stands_for[here(value)] = key  # it keeps the saved one's name
            key, value = "photos", json.dumps([*picks["photos"], here(value)])
        if key not in PICK_TEXTS + PICK_DATA:
            raise ValueError(f"--set {key}: not a pick. They are {', '.join(PICK_TEXTS + PICK_DATA)}, and photos/<name> for one photo")
        try:
            read = json.loads(value)
        except ValueError:
            read = value
        picks[key] = read if key in PICK_DATA or read is None else value
        if key in IMAGE_ROLES or key == "photos":  # a file the person gave: found from any folder
            picks[key] = [here(x) for x in read] if isinstance(read, list) else here(read)
        if key == "brandName":
            picks.pop("placeholder", None)
        picks["set"] = [k for k in picks.get("set") or [] if k != key] + [key]  # said in the draft: not the picker's
        if said:
            picks["askedWith"] = {**(picks.get("askedWith") or {}), key: str(said[0])}
        if key == "voice" and isinstance(read, dict):  # the lists it names; the others stay
            picks[key] = {**(picks_voice(candidates, a) or {}), **read}
        picks["names"] = {**(picks.get("names") if isinstance(picks.get("names"), dict) else {}), key: pick_name(candidates, key, picks[key])}
    return picks


def pick_name(candidates, key, value):
    """One pick as it is said back: a picture by its label, never its number."""
    if value is None or value == []:
        return "None"
    if isinstance(value, list) and key == "photos":
        return [pick_name(candidates, "photo", x) for x in value]
    if key in IMAGE_ROLES or key == "photo":
        image = resolve_image(candidates, value) or {}
        return str(image.get("label") or value)
    if key == "voice" and isinstance(value, dict):
        return "; ".join(f"{part} {', '.join(map(str, words)) if isinstance(words, list) else words}" if part != "adjectives" else ", ".join(map(str, words or [])) for part, words in value.items() if words)
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def picks_voice(candidates, a):
    """The voice before --set: the one in the picks file, else the recommended one."""
    there = load(a.out) if a.numbers is None else picks_from_numbers(candidates, a.numbers)
    return there.get("voice") or (candidates.get("defaults") or {}).get("voice")


class Stop(ValueError):
    """A refusal said whole, with the command that goes on."""


def main(argv=None):
    """A refusal ends with exit code 1, whatever refused it."""
    try:
        return command(argv)
    except Stop as stop:
        print(stop, file=sys.stderr)
        return 1
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError) as error:
        print(f"refused: {str(error)[:400]}", file=sys.stderr)
        return 1


def command(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("start", help="the first command: the version line, the brand's folder and the next commands")
    p.add_argument("--org", help="the organization's name, as the person gives it (default: the previous kit's)")
    p.add_argument("--site", help="its main website (default: the previous kit's)")
    p.add_argument("--program", help="the page of the program the form serves")
    p.add_argument("--previous", help="the kit read from its design system, when one exists")
    p = sub.add_parser("contrast", help="a color's contrast with white, and the shade that reaches 4.5:1")
    p.add_argument("colors", nargs="+")
    p = sub.add_parser("picks", help="picks.json for an answer in words, such as \"go with your recommendations\"")
    p.add_argument("candidates")
    p.add_argument("--numbers", help='the person\'s answer, "2 8 11"; "" keeps every recommendation; left out, the file as it is, for --set')
    p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="one pick the person asked for, such as primary=#2f6b3a; null picks nothing (repeatable)")
    p.add_argument("--drop", action="append", default=[], metavar="KEY", help="a change they said no to, taken out of the picks: the saved kit's value stays (repeatable)")
    p.add_argument("--name", help="the brand name, when the person gave or corrected it")
    p.add_argument("--out", required=True, help="the picks.json to write, in the brand's folder")
    p = sub.add_parser("confirm", help="brand-kit.json from the picks: a draft, then confirmed on the person's yes")
    p.add_argument("candidates")
    p.add_argument("picks")
    p.add_argument("--picker", metavar="LINK", help="the published picker's link, which the person was given (once; `opened` with no artifact tool)")
    p.add_argument("--as-found", action="store_true", help="only when the person said to use the pictures as found, without the picker")
    p.add_argument("--whose", choices=("organization", "form"), help="the person's answer to whose the kit is")
    p.add_argument("--design", help="with --whose form: the form's or program's name")
    p.add_argument("--draft", metavar="ID", help="the id the draft printed with this command")
    p.add_argument("--their-words", metavar="REPLY", help="the person's reply to that draft's question, word for word: only a plain yes writes the kit and dates it")
    p.add_argument("--their-words-file", metavar="FILE", help="a file that holds the reply, in place of --their-words, when a quote in it would break the command")
    p.add_argument("--confirmed", action="store_true", help=argparse.SUPPRESS)  # before release 2.2.112: no words of the person, so it saves nothing
    p.add_argument("--previous", help="the kit read from its design system, when this is an update (default: the one the picker was made with)")
    p.add_argument("--today", help=argparse.SUPPRESS)
    p = sub.add_parser("validate")
    p.add_argument("kit")
    p = sub.add_parser("tokens")
    p.add_argument("kit")
    p = sub.add_parser("global-styles")
    p.add_argument("kit")
    p.add_argument("--export", help="the JSON from Global Styles, Export (leave out when nothing is saved)")
    p.add_argument("--out", required=True, help="the file for Global Styles, Import")
    p.add_argument("--org-wide", action="store_true", help="only when the person, asked for this save, said org-wide: it changes every form with no style of its own")
    p = sub.add_parser("plan-style")
    p.add_argument("kit")
    p.add_argument("--plan-dir", help="the form's folder; image paths are written relative to it")
    p.add_argument("--config", default="flow-tool-kit.json", help="the project config, for this org's picture names")
    p.add_argument("--org", help="the org's Id in it (default: the only org there)")
    p.add_argument("--from-kit", help="the brand kit's link: with --index, its pictures are copied to the canvas (images_from_kit)")
    p.add_argument("--index", help="the kit's project/design-system.json, which holds each picture's asset id")
    import kitroute  # it imports this module, so only when a command runs
    argv = kitroute.names_joined(sys.argv[1:] if argv is None else list(argv))
    a = parser.parse_args(argv)

    if a.command == "start":
        print("\n".join(kitroute.start(a.org, a.site, a.program, a.previous)))
        return 0
    if a.command == "contrast":
        for value in a.colors:
            hex_color = normalize_hex(value)
            ratio = contrast(hex_color)
            fixed = darken_to(hex_color)
            print(f"{hex_color}: {ratio:.2f}:1 on white" + ("" if fixed == hex_color else f"; {fixed} reaches {contrast(fixed):.2f}:1"))
        return 0
    if a.command == "picks":
        picks = picks_file(a)
        pathlib.Path(a.out).write_text(json.dumps(picks, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{a.out}: {', '.join(k for k in picks if k not in ('brandName', 'names', 'from', 'of', 'set')) or 'every recommendation'}")
        for pick, name in (picks.get("names") or {}).items():
            print(f"  {pick}: {'; '.join(name) if isinstance(name, list) else name}")
        return 0
    if a.command == "confirm":
        return kitroute.confirm(a)
    kit = load(a.kit)
    if a.command == "validate":
        problems = kit_problems(pathlib.Path(a.kit).parent, kit)
        print("\n".join(problems) if problems else f"{a.kit}: valid")
        return 1 if problems else 0
    if a.command in ("tokens", "global-styles", "plan-style"):
        problems = kit_problems(pathlib.Path(a.kit).parent, kit)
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
    sys.modules["brandkit"] = sys.modules["__main__"]  # one copy: kitroute.py imports it by its name
    sys.exit(main())
