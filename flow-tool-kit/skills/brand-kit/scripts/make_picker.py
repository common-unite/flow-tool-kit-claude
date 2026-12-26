#!/usr/bin/env python3
"""Gather the brand candidates and write the review: candidates.json and the picker page, the one place the person picks.

    python3 make_picker.py _brand/<slug> [--crawl site-crawl.json] [--styles site-styles.json] [--rendered render-scan.json ...]
                           [--previous brand-kit.json] [--tone "warm, plain"] [--no-thumbs] [--width 240]
                           [--captured captured.json] [--chat]

Reads from the brand folder (default file names shown) and writes there:

- candidates.json  every image (grouped, with its size fit), every color with where it is used, the fonts, radius, button
                   labels and headings, and `defaults`: the best guess for each pick. With --previous, the saved kit's
                   values and pictures are the defaults, so an update starts from what was confirmed last time, and the
                   brand folder must be that kit's own.
- brand-picker.html  one self-contained page: thumbnails are embedded, so it works opened as a file in any browser and
                   as a published artifact (which blocks images from other sites). An image with no thumbnail is shown
                   from its own web address, and where that cannot load, by its name and address; with --chat, by its
                   name only, and the run names each one. Every pick carries its name. Published as an artifact with the
                   capabilities {"db": {}, "user": {}} declared, the page saves the picks as they are made in the artifact's
                   database, one document at picks/<slug> that the conversation reads back (--chat prints how); opened as a
                   file, the person copies or downloads them as picks.json. Nothing is served from this computer.
                   --captured gives the images as Chrome rendered the page ({address: file}): their thumbnails come from
                   those files, with nothing fetched.
- brand-review.md  everything found, for Claude's own reference; never shown as a list to answer with numbers.

The picker is the interface: it is published as an artifact, with every recommendation pre-selected, and the run prints the
steps and the one line to say. The person never answers with numbers. candidates.json keeps `chatPicks`, numbered for
`brandkit.py picks` only: `--numbers ""` is "go with your recommendations". --tone gives the tones to offer ("warm, plain";
repeat it for another); the first is pre-selected. Thumbnails need Pillow (python3 -m pip install pillow). Without it the
first line printed says so, and the page shows each image from its web address instead; --no-thumbs does that on purpose.
"""
import argparse
import base64
import concurrent.futures
import io
import json
import pathlib
import re
import shlex
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
from site_styles import PLATFORM_DEFAULTS, THEME_STOCK_COLORS, google_fonts_href, is_neutral, link_covers, to_px, weight_of  # noqa: E402
from webfetch import POLITE  # noqa: E402

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
from contrast import MIN_CONTRAST, darken_to, normalize_hex, ratio  # noqa: E402
import brandkit  # noqa: E402
import brandvalues  # noqa: E402
import kitroute  # noqa: E402
import siblings  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "brand-picker.html"
PEOPLE_NOTE = "shows people: needs their permission"
NO_PILLOW = ("No thumbnails in brand-picker.html: Pillow is not installed (python3 -m pip install pillow, then run this again). "
             "The page shows each image from the website's address instead: opened as a file in a browser they load, "
             "published as an artifact they show as names and addresses.")


def load(path):
    p = pathlib.Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


NO_PRIMARY = "No brand color was guessed: the site shows only stock or neutral colors. Pick the brand color, or give its hex code."


def first(items, test, default=None):
    return next((i for i, item in enumerate(items) if test(item)), default)


STOCK_COLORS = {**{value: "a site platform's stock color" for value in PLATFORM_DEFAULTS.values() if not is_neutral(value)}, **THEME_STOCK_COLORS}


def computed_look(rendered):
    """What the page really shows, from the rendered scans, the first scan that has each value: the main button's fill and
    corners, and the main headings' color and weight. A scan saved before these were read has none."""
    look = {}
    for scan in rendered or []:
        button, fonts = scan.get("button") or {}, scan.get("fonts") or {}
        for key, value in (("primary", button.get("background")), ("buttonRadius", to_px(str(button.get("radius") or ""))),
                           ("heading", fonts.get("headingColor")), ("headingWeight", fonts.get("headingWeight"))):
            if value:
                look.setdefault(key, str(value).lower())
    return {k: v for k, v in look.items() if k not in ("primary", "heading") or re.fullmatch(r"#[0-9a-f]{6}", v)}


def merge_colors(styles, rendered):
    """One color list: stylesheet colors first by score, then colors only the rendered page showed, logo colors marked. `stock`
    marks a platform's or a theme's stock color the site puts on no button or heading: offered, never a guess."""
    seen, out = {}, []
    own = {(c.get("hex") or "").lower() for c in (styles or {}).get("colors") or []}
    for source in [styles or {}] + list(rendered or []):
        found = (source.get("colors") or []) + (source.get("neutrals") or [])
        if source is not styles and all(isinstance(c.get("uses"), dict) for c in found):  # the places that say brand first, not the most common
            found.sort(key=lambda c: -sum(weight_of(where) * n for where, n in c["uses"].items()))
        for color in found:
            hex_color = (color.get("hex") or "").lower()
            if not re.fullmatch(r"#[0-9a-f]{6}", hex_color):
                continue
            if hex_color in seen:
                entry = seen[hex_color]
                entry["where"] = ", ".join(dict.fromkeys(filter(None, entry["where"].split(", ") + (color.get("where") or "").split(", "))))[:120]
                continue
            entry = {"hex": hex_color, "where": color.get("where") or "", "neutral": bool(color["neutral"]) if "neutral" in color else is_neutral(hex_color),
                     "from": color.get("from") or ("stylesheet" if source is styles else "rendered page")}
            seen[hex_color] = entry
            out.append(entry)
        for color in source.get("logoColors") or []:
            hex_color = (color.get("hex") or "").lower()
            if re.fullmatch(r"#[0-9a-f]{6}", hex_color) and hex_color not in seen:
                seen[hex_color] = {"hex": hex_color, "where": "inside the logo", "neutral": False, "from": "logo"}
                out.append(seen[hex_color])
    for hex_color in computed_look(rendered).values():  # a scan passed on in parts can miss the color it names
        if re.fullmatch(r"#[0-9a-f]{6}", hex_color) and hex_color not in seen:
            seen[hex_color] = {"hex": hex_color, "where": "seen on the page", "neutral": is_neutral(hex_color), "from": "rendered page"}
            out.append(seen[hex_color])
    for entry in out:
        if entry["hex"] in STOCK_COLORS and entry["hex"] not in own and not re.search(r"button background|heading text", entry["where"]):
            entry["stock"] = STOCK_COLORS[entry["hex"]]
    out.sort(key=lambda c: c["neutral"])
    return out


def merge_fonts(styles, rendered):
    """The fonts by role, the ones the page shows first, and one Google Fonts link that has every family the site loads from there."""
    fonts = {"body": [], "heading": [], "googleFonts": {}, "googleFontsHref": ""}
    s = (styles or {}).get("fonts") or {}
    for scan in rendered or []:
        for role, key in (("body", "body"), ("heading", "heading")):
            stack = ((scan.get("fonts") or {}).get(key)) or ""
            family = next((f.strip().strip("'\"") for f in stack.split(",") if f.strip() and f.strip().lower() not in ("serif", "sans-serif")), "")
            if family and family not in [x["family"] for x in fonts[role]]:
                fonts[role].append({"family": family, "generic": "serif" if stack.rstrip().endswith(" serif") else "", "from": "rendered page"})
    for role in ("body", "heading"):
        for f in s.get(role) or []:
            if f["family"] not in [x["family"] for x in fonts[role]]:
                fonts[role].append({"family": f["family"], "generic": f.get("generic", ""), "from": "stylesheet"})
    google = {family: list(weights) for family, weights in (s.get("googleFonts") or {}).items()}
    for scan in rendered or []:
        loaded = (scan.get("fonts") or {}).get("googleFonts")
        for f in loaded if isinstance(loaded, list) else []:  # an older scan gave only how many links there were
            known = google.setdefault(f["family"], [])
            known += [w for w in f.get("weights") or ["400"] if w not in known]
    fonts["googleFonts"] = google
    own_link = s.get("googleFontsHref") or ""
    fonts["googleFontsHref"] = own_link if own_link and link_covers(own_link, google) else google_fonts_href(google)
    return fonts


def guess_defaults(candidates):
    """The pre-selected picks. A value the rendered page shows (candidates["computed"]) wins over what a stylesheet declares, and
    a stock color is never a guess: with no other color, the brand color is left for the person to pick."""
    images, colors, computed = candidates["images"], candidates["colors"], candidates.get("computed") or {}
    logos = [i for i, m in enumerate(images) if m.get("group") == "logo"]
    is_light = lambda m: re.search(r"(?<![a-z])(white|reversed?|knockout|light|negative|inverse)(?![a-z])", (m.get("label") or "") + " " + m["url"], re.I)
    d = {}
    if logos:
        d["logo"] = next((i for i in logos if images[i].get("homeLink") and not is_light(images[i])), next((i for i in logos if not is_light(images[i])), logos[0]))
        alt = next((i for i in logos if i != d["logo"] and is_light(images[i])), None)
        if alt is not None:
            d["logoAlternate"] = alt
    favicons = sorted((i for i, m in enumerate(images) if m.get("group") == "favicon"), key=lambda i: -(images[i].get("width") or 0))
    if favicons:
        d["favicon"] = favicons[0]
    banner = first(images, lambda m: m.get("program") and m.get("fit") == "banner" and not m.get("people"))
    banner = banner if banner is not None else first(images, lambda m: m.get("fit") == "banner" and not m.get("people"))
    if banner is not None:
        d["banner"] = banner
    tile = first(images, lambda m: m.get("program") and m.get("fit") in ("tile", "wide block") and not m.get("people"))
    if tile is not None:
        d["tile"] = tile
    brand = [c for c in colors if not c["neutral"] and not c.get("stock")]
    buttons = [c for c in brand if "button background" in c["where"]]
    # A black or gray button is the brand's too, when white text reads on it; a pale gray one is only a plain button
    if computed.get("primary") and (not is_neutral(computed["primary"]) or ratio(computed["primary"]) >= MIN_CONTRAST):
        d["primary"] = computed["primary"]
    elif brand:
        d["primary"] = (buttons or brand)[0]["hex"]
    # A form's titles sit on white, so white headings (on a photo or a dark band) are never the heading color
    readable = lambda hex_color: ratio(hex_color) >= 1.5
    heading = next((c["hex"] for c in colors if "heading text" in c["where"] and c["hex"] != d.get("primary") and readable(c["hex"])), None)
    if computed.get("heading") and readable(computed["heading"]):
        heading = computed["heading"]
    if heading:
        d["heading"] = heading
    accent = next((c["hex"] for c in brand if c["hex"] not in (d.get("primary"), d.get("heading"))), None)
    if d.get("primary") and darken_to(d["primary"]) != d["primary"]:
        accent = d["primary"]  # darkened for buttons by confirm, so the original is kept as the accent
    if accent:
        d["accent"] = accent
    fonts = candidates["fonts"]
    if fonts["body"]:
        d["bodyFont"] = fonts["body"][0]["family"]
    if fonts["heading"]:
        d["headingFont"] = fonts["heading"][0]["family"]
    for key, value in (("cornerRadius", candidates.get("radius", {}).get("corner")), ("buttonRadius", candidates.get("radius", {}).get("button")),
                       ("headingWeight", candidates.get("headingWeight")), ("buttonStyle", candidates.get("buttonStyle"))):
        if value:
            d[key] = value
    d["photos"] = []
    return d


SAVED = {"logo": ("logo", "logo", "Your saved logo"), "logoAlternate": ("logo", "logo", "Your saved alternate logo"), "favicon": ("favicon", "favicon", "Your saved favicon"),
         "banner": ("banners", "banner", "Your saved banner"), "tile": ("site photos", "tile", "Your saved tile")}  # role: group, fit, label


def saved_pictures(kit):
    """The saved kit's pictures as candidates, after the scan's own: picked, each stays in the design system as it is (`saved`)."""
    out = []
    for role, entry in (kit.get("images") or {}).items():
        group, fit, label = SAVED.get(role) or ("site photos", "unknown size", f"Your saved photo: {entry.get('label') or role.split('/')[-1]}")
        out.append({"url": f"saved kit: {role}", "label": label, "group": group, "fit": fit, "size": "", "pages": ["your saved kit"], "saved": role, "file": entry.get("file")})
    return out


def defaults_from_kit(kit, candidates):
    """An update starts from the saved kit: its colors, fonts, style, pictures and voice. What the kit does not have is offered, never
    pre-selected, so an untouched picker changes nothing."""
    d = guess_defaults(candidates)
    colors, fonts, style = kit.get("colors") or {}, kit.get("fonts") or {}, kit.get("style") or {}
    saved = {image["saved"]: i for i, image in enumerate(candidates["images"]) if image.get("saved")}
    for role in SAVED:
        d[role] = saved.get(role)
    d["photos"] = [i for role, i in saved.items() if role.startswith("photos/")]
    for key in ("primary", "heading", "accent", "background"):
        d[key] = colors.get(key) or (d.get(key) if key == "primary" else None)
    original = colors.get("primaryOriginal")
    if original and darken_to(normalize_hex(original)) == colors.get("primary"):  # else the person changed it on the page since
        d["primary"] = original
    for key, role in (("bodyFont", "body"), ("headingFont", "heading")):
        d[key] = fonts.get(role)
    for key in ("cornerRadius", "buttonRadius", "headingWeight", "buttonStyle"):
        d[key] = style.get(key)
    if kit.get("voice"):
        d["voice"] = kit["voice"]
    return d


def build_candidates(crawl, styles, rendered, previous, slug):
    crawl = crawl or {}
    images = [{k: image.get(k) for k in ("url", "label", "alt", "group", "fit", "size", "width", "height", "pages", "page", "program", "people", "homeLink")}
              for image in crawl.get("images") or []] + saved_pictures(previous or {})
    pages = crawl.get("pages") or {}
    buttons, headings = {}, []
    for page in pages.values():
        for label in page.get("buttons") or []:
            buttons[label] = buttons.get(label, 0) + 1
    home = pages.get("/") or {}
    program_path = re.sub(r"^https?://[^/]+", "", crawl.get("programPage") or "")
    headings = ((pages.get(program_path) or {}).get("headings") or []) + (home.get("headings") or [])
    computed = computed_look(rendered)
    candidates = {"slug": slug, "brandName": (previous or {}).get("brandName") or crawl.get("organization") or "",
                  "source": crawl.get("start") or (previous or {}).get("source") or "", "programPage": crawl.get("programPage") or "",
                  "scannedOn": crawl.get("crawledOn") or "", "pagesScanned": len(pages), "images": images,
                  "colors": merge_colors(styles, rendered), "fonts": merge_fonts(styles, rendered),
                  "computed": computed,
                  "radius": {**((styles or {}).get("radius") or {}), **({"button": computed["buttonRadius"]} if computed.get("buttonRadius") else {})},
                  "headingWeight": computed.get("headingWeight") or (styles or {}).get("headingWeight"),
                  "buttonStyle": (styles or {}).get("buttonStyle"),
                  "buttons": [b for b, _ in sorted(buttons.items(), key=lambda item: -item[1])][:12],
                  "headings": list(dict.fromkeys(headings))[:12], "notes": list((styles or {}).get("notes") or [])}
    candidates["defaults"] = defaults_from_kit(previous, candidates) if previous else guess_defaults(candidates)
    candidates["notes"] += [f"Likely not the brand's, {c['hex']}: {c['stock']}, on no button or heading here" for c in candidates["colors"] if c.get("stock")]
    if not candidates["defaults"].get("primary"):
        candidates["notes"].append(NO_PRIMARY)
    if crawl.get("errors"):
        candidates["notes"].append(f"{len(crawl['errors'])} pages could not be read: " + ", ".join(list(crawl["errors"])[:5]))
    return candidates


# ---- thumbnails -------------------------------------------------------------------------------------------------------

def thumbnail(url, width, captured=None):
    """A small JPEG (PNG for images with transparency) as a data URI, or None. SVGs are embedded as they are when small.
    `captured` is the image as the Chrome-rendered page gave it (--captured), a file or a data URL: used first, nothing fetched."""
    try:
        if isinstance(captured, str) and captured.startswith("data:image/"):
            head, _, body = captured.partition(",")
            data, content_type = base64.b64decode(body, validate=True), head
        elif captured:
            data, content_type = pathlib.Path(captured).read_bytes(), ("svg" if str(captured).lower().endswith(".svg") else "")
        else:
            data, content_type = POLITE.body(url, limit=8_000_000)
    except Exception:
        return None
    if url.lower().endswith(".svg") or "svg" in (content_type or "") or data.lstrip()[:5] in (b"<svg ", b"<?xml"):
        return "data:image/svg+xml;base64," + base64.b64encode(data).decode() if len(data) < 150_000 else None
    try:
        from PIL import Image
    except ImportError:
        return captured if isinstance(captured, str) and captured.startswith("data:image/") else None  # already a thumbnail
    try:
        image = Image.open(io.BytesIO(data))
        image.thumbnail((width, width * 2))
        out = io.BytesIO()
        if image.mode in ("RGBA", "LA", "P"):
            image.convert("RGBA").save(out, "PNG", optimize=True)
            mime = "image/png"
        else:
            image.convert("RGB").save(out, "JPEG", quality=60)
            mime = "image/jpeg"
        return f"data:{mime};base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:
        return None


def pillow_available():
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


# ---- the first reply's list ---------------------------------------------------------------------------------------------

COLOR_PICKS = (("primary", "Brand color (buttons, links, banner)"), ("heading", "Heading color"), ("accent", "Accent color"),
               ("background", "Background tint"))
CORNERS = (("cornerRadius", "Corner roundness", "8px"), ("buttonRadius", "Button corners", None))


def color_note(key, hex_color, where):
    """A color with its contrast on white, and what a light one becomes."""
    note = f"{hex_color}" + (f", {where}" if where else "")
    if key not in ("primary", "heading"):
        return note
    value = ratio(normalize_hex(hex_color))
    if value >= MIN_CONTRAST:
        return f"{note}: {value:.2f}:1 on white"
    return f"{note}: {value:.2f}:1 on white, too light for text, so it becomes {darken_to(normalize_hex(hex_color))}"


def chat_picks(candidates, tones=(), most=4):
    """[(heading, [{"n", "pick", "value", "text", "recommended"}])]: every pick, one run of numbers across them all."""
    images, colors, fonts, d = candidates["images"], candidates["colors"], candidates["fonts"], candidates["defaults"]
    groups = []

    def group(heading, pick, options, none=None):
        """options: (value, text), the recommended value first when it is among them."""
        recommended = d.get(pick)
        options = sorted(options, key=lambda option: option[0] != recommended)[:most]
        if none and options:
            options.append((None, none))
        entries = [{"pick": pick, "value": value, "text": text, "recommended": value is not None and value == recommended} for value, text in options]
        if entries and none and recommended is None:
            entries[-1]["recommended"] = True
        if entries:
            groups.append((heading, entries))

    def pictures(heading, pick, keep, none):
        options = [(i, f"{m.get('label') or m['url']}{', ' + m['size'] if m.get('size') else ''}{', ' + PEOPLE_NOTE if m.get('people') else ''}: {m['url']}")
                   for i, m in enumerate(images) if keep(i, m)]
        group(heading, pick, options, none)

    chosen = lambda pick: (lambda i, m: i == d.get(pick))
    logos = lambda i, m: m.get("group") == "logo"
    pictures("Logo", "logo", lambda i, m: logos(i, m) or chosen("logo")(i, m), "No logo")
    pictures("Logo for dark backgrounds", "logoAlternate", lambda i, m: i != d.get("logo") and (logos(i, m) or chosen("logoAlternate")(i, m)), "None")
    for key, heading in COLOR_PICKS:
        options = [(c["hex"], color_note(key, c["hex"], c["where"] or c["from"])) for c in colors
                   if (key == "background" or not c["neutral"] or c["hex"] == d.get(key)) and (key != "background" or ratio("#1b1f24", c["hex"]) >= MIN_CONTRAST)]
        if d.get(key) and d[key] not in [o[0] for o in options]:
            options.insert(0, (d[key], color_note(key, d[key], "from the saved kit")))
        group(heading, key, options, None if key == "primary" else "None")
    for role, heading in (("body", "Text font"), ("heading", "Heading font")):
        group(heading, role + "Font", [(f["family"], f["family"]) for f in fonts[role]])
    for key, heading, usual in CORNERS:
        found = [v for v in (d.get(key), (candidates.get("radius") or {}).get("button" if key == "buttonRadius" else "corner"), usual, "0px") if v]
        group(heading, key, [(v, {"0px": "0px, square", "pill": "pill, fully rounded"}.get(v, v)) for v in dict.fromkeys(found)])
        if d.get(key) is None and groups and groups[-1][1][0]["pick"] == key:
            groups[-1][1][0]["recommended"] = True
    pictures("Banner photo", "banner", lambda i, m: m.get("fit") == "banner" or chosen("banner")(i, m), "None, keep Flow Tool Kit's photo")
    pictures("Tile photo", "tile", lambda i, m: m.get("fit") in ("tile", "wide block") or chosen("tile")(i, m), "None")
    pictures("More photos to load (pick any)", "photos", lambda i, m: m.get("group") in ("banners", "site photos") and i not in (d.get("banner"), d.get("tile")), "None")
    if groups and groups[-1][1][0]["pick"] == "photos":
        for entry in groups[-1][1]:
            entry["recommended"] = entry["value"] is None
    voices = [{"adjectives": [w.strip() for w in tone.split(",") if w.strip()]} for tone in tones]
    if (d.get("voice") or {}).get("adjectives") and (not voices or candidates.get("previousFile")):  # the saved kit's own comes first
        voices = [d["voice"], *(v for v in voices if v["adjectives"] != d["voice"]["adjectives"])]
    if voices:
        nothing = candidates.get("previousFile") and not (d.get("voice") or {}).get("adjectives")  # an update adds no tone unasked
        groups.append(("Tone", [{"pick": "voice", "value": v, "text": ", ".join(v["adjectives"]), "recommended": n == 0 and not nothing} for n, v in enumerate(voices)]))
    number = 0
    for _, entries in groups:
        for entry in entries:
            number += 1
            entry["n"] = number
    return groups


# ---- outputs -------------------------------------------------------------------------------------------------------

CAPABILITIES = {"db": {}, "user": {}}


def picks_path(slug):
    """The one database document the picker saves the picks in, and the conversation reads back."""
    return "picks/" + (re.sub(r"[^a-z0-9-]", "-", str(slug or ""), flags=re.I) or "brand")


PICK_LINE = ("Pick your logos, colors, fonts, corners, photos and tone in the picker; my recommendations are already selected, so "
             "change only what you want and tell me when you are done.")


def chat_steps(candidates, folder="_brand/<slug>", answers=()):
    """What the conversation does with the picker, in chat and in Claude Code: publish, declare the database, say one line, read
    the picks back, then the confirm command. Never a numbered list, and never a request for numbers."""
    command = lambda name, *parts: " ".join(["python3", shlex.quote(str(HERE / name)), *(shlex.quote(str(p)) for p in parts)])
    found, picked = pathlib.Path(folder) / "candidates.json", pathlib.Path(folder) / "picks.json"
    title, path = f"{candidates.get('brandName') or 'Brand'} brand picker", picks_path(candidates.get("slug"))
    line = PICK_LINE if (candidates.get("defaults") or {}).get("primary") else f"{PICK_LINE} I could not tell your brand color from the site, so please pick that one."
    return ("NEXT, before you show or ask anything else: the person picks in the picker. The confirm step refuses until they had its link.\n"
            f"Your first reply in this chat opens with this line, by itself, unless one has it already: {siblings.version_line()}\n"
            f"Publish brand-picker.html as an artifact titled \"{title}\", then declare its capabilities as exactly "
            f"{json.dumps(CAPABILITIES)} (after the first publish), so the picks save themselves. Give its link with this one line, "
            f"and end the turn:\n  {line}\nWhen the person is done, read the document {path} from that artifact's database "
            "(read_db, or db_get with its slug) into picks.json before saying they are saved. \"Go with your recommendations\", or "
            "no document: brandkit.py picks <candidates.json> --numbers \"\" --out picks.json, which is\n  "
            + command("brandkit.py", "picks", found, "--numbers", "", "--out", picked)
            + f"\nPublishing over an earlier picker is safe: this page takes only picks marked \"of\": \"{brandkit.candidates_mark(candidates)}\", so a document with another mark is an earlier picker's: no document."
            + "\nThen the draft, which prints what to show and ask:\n  " + command("brandkit.py", "confirm", found, picked, *answers) + " --picker=<the picker's link>"
            "\nOnly when the person said to use the pictures as found, with no picker, in place of all that:\n  " + command("brandkit.py", "confirm", found, picked, *answers, "--as-found"))


def picker_page(candidates, thumbs, chat=False):
    """`chat`: the page is a chat artifact. A picture shows only from its embedded thumbnail (an artifact blocks other sites),
    never from its address, and the picks save themselves in the artifact's database at `picks_path`."""
    template = TEMPLATE.read_text(encoding="utf-8")
    page_data = {**{k: v for k, v in candidates.items() if k != "previousFile"}, "of": brandkit.candidates_mark(candidates), "images": [{**image, "thumb": thumbs.get(image["url"])} for image in candidates["images"]], "chat": chat,
                 "picksPath": picks_path(candidates.get("slug"))}
    payload = json.dumps(page_data, ensure_ascii=False).replace("</", "<\\/")
    title = f"{candidates.get('brandName') or 'Brand'} Brand Picker"
    return template.replace("<title>Brand Picker</title>", f"<title>{title}</title>").replace("__CONFIG__", payload)


def review_list(candidates):
    images, colors, fonts, d = candidates["images"], candidates["colors"], candidates["fonts"], candidates["defaults"]
    lines = [f"# Brand review: {candidates.get('brandName') or 'the organization'}", "",
             f"Scanned {candidates.get('source') or 'the website'} ({candidates.get('pagesScanned', 0)} pages) on {candidates.get('scannedOn') or 'today'}. "
             "Answer with numbers, for example: logo 3, alternate logo 5, banner 12, tile 14, photos 20 21, brand color 2, heading color 4, "
             "body font 1, heading font 2, corner radius 8px. The current guesses are marked GUESS.", ""]
    lines += ["## Images", ""]
    groups = {}
    for i, image in enumerate(images):
        groups.setdefault("program page" if image.get("program") else image.get("group") or "other", []).append(i)
    order = sorted(groups, key=lambda g: (g != "logo", g != "program page", g != "banners", g))
    for group in order:
        lines += [f"### {group} ({len(groups[group])})", ""]
        for i in groups[group]:
            image = images[i]
            marks = "".join(f" GUESS {k}" for k in ("logo", "logoAlternate", "favicon", "banner", "tile") if d.get(k) == i)
            marks += " GUESS photo" if i in (d.get("photos") or []) else ""
            lines.append(f"- {i}. {image.get('label') or image['url']} ({image.get('fit') or ''}{', ' + image['size'] if image.get('size') else ''})"
                         f"{', ' + PEOPLE_NOTE if image.get('people') else ''}{marks}: {image['url']}")
        lines.append("")
    lines += ["## Colors", ""]
    for n, color in enumerate(colors, 1):
        marks = "".join(f" GUESS {k}" for k in ("primary", "heading", "accent", "background") if d.get(k) == color["hex"])
        lines.append(f"- color {n}. {color['hex']} ({'neutral, ' if color['neutral'] else ''}{color['where'] or color['from']}){marks}")
    lines += ["", "## Fonts", ""]
    for role in ("body", "heading"):
        for n, font in enumerate(fonts[role], 1):
            lines.append(f"- {role} font {n}. {font['family']} ({font['from']}){' GUESS' if d.get(role + 'Font') == font['family'] else ''}")
    lines += ["", "## Style", "",
              f"- Corner radius: {d.get('cornerRadius') or 'not found (default 8px)'}; button corners: {d.get('buttonRadius') or 'same'}; "
              f"heading weight: {d.get('headingWeight') or 'not found'}; buttons: {d.get('buttonStyle') or 'not found'}.", ""]
    if candidates.get("buttons"):
        lines += ["## The site's own words", "", "Buttons: " + ", ".join(candidates["buttons"]) + ".", ""]
    if candidates.get("notes"):
        lines += ["## Left out", ""] + [f"- {note}" for note in candidates["notes"]] + [""]
    return "\n".join(lines) + "\n"


# What a wrongly named folder keeps: whose it is, and what was made from its files
NOT_MOVED = ("organization.json", "saved-kit.json", "brand-kit.json", "confirmed.json", "picked-files.json", "candidates.json", "picks.json", "picker-shown.json", "draft-shown.json", "saved-confirmed.json", "older-kit.json", "answered.json", "brand-picker.html",
             "brand-review.md", "assets", "canvas", "brand")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder", help="the brand folder, _brand/<slug>")
    parser.add_argument("--crawl", default="site-crawl.json", help="the crawl, when it is not site-crawl.json in the brand folder")
    parser.add_argument("--styles", default="site-styles.json", help="the styles, when they are not site-styles.json in the brand folder")
    parser.add_argument("--rendered", action="append", default=[], help="render_scan.cjs or browser scan output (repeatable)")
    parser.add_argument("--previous", help="the saved brand-kit.json, when this is an update")
    parser.add_argument("--edited", action="store_true", help="candidates.json was corrected by hand (a logo the scan missed, a better "
                                                              "recommendation in defaults): write the list, the page and the review from it")
    parser.add_argument("--tone", action="append", default=[], help='a tone to offer, "warm, plain, neighborly"; the first is recommended')
    parser.add_argument("--no-thumbs", action="store_true", help="no embedded thumbnails: each image from its web address")
    parser.add_argument("--width", type=int, default=240, help=argparse.SUPPRESS)
    parser.add_argument("--captured", help="a JSON file of {image address: its file or data URL}, the images taken from the page as "
                                           "Chrome rendered it (site-scan.js __thumb); their thumbnails come from these")
    parser.add_argument("--chat", action="store_true", help="the page is a chat artifact: pictures only from embedded thumbnails, "
                                                            "picks saved in the artifact's database; each image without a thumbnail is named")
    parser.add_argument("--no-page", action="store_true", help="no picker: only for a change of the saved kit (--previous) that the person named in this chat")
    a = parser.parse_args(argv)
    if a.no_page and not a.previous:
        print("--no-page is for a change of a saved kit: give it as --previous. A new kit's pictures are picked in the picker: run this without --no-page.", file=sys.stderr)
        return 1
    folder = pathlib.Path(a.folder)
    folder.mkdir(parents=True, exist_ok=True)
    resolve = lambda name: str(folder / name) if (folder / name).exists() else name
    captured = load(resolve(a.captured)) if a.captured else {}
    if not isinstance(captured, dict):
        print(f"--captured: {a.captured} is not a JSON object of image address to file", file=sys.stderr)
        return 1
    if a.no_page and not kitroute.in_a_system(a.previous):
        print(f"--no-page changes a brand design system that exists, and {a.previous} is in none: a kit from a file of its own would be a new one, and its pictures are picked in the picker.\n"
              "It was read from a design system: read that one's design-system.json, tokens.json, README.md, brand.json and brand-kit.json into current/project/, and run this with --previous=current/project/brand-kit.json:\n  "
              + kitroute.script("make_picker.py", a.folder, "--no-page", "--previous=current/project/brand-kit.json") + "\nIt was not: make the picker, from the website or from this kit alone. This prints the commands:\n  "
              + kitroute.script("brandkit.py", "start", f"--previous={a.previous}"), file=sys.stderr)
        return 1
    crawl, styles = load(resolve(a.crawl)), load(resolve(a.styles))
    rendered = [load(resolve(r)) for r in a.rendered]
    if a.previous and not pathlib.Path(a.previous).is_file():
        print(f"The saved kit is not at {a.previous}. Read it from its design system again (project/brand-kit.json, by its path), save it there, and run this again.", file=sys.stderr)
        return 1
    previous = load(a.previous) if a.previous else None
    problems = brandvalues.problems(previous) if previous else []
    if problems:
        print("the previous kit cannot be used:\n" + "\n".join(problems), file=sys.stderr)
        return 1
    if previous:
        previous, _ = kitroute.saved_now(a.previous, "")  # what its page shows now
    slug = (previous or {}).get("slug")
    own = folder.resolve().name
    if slug and own != slug and not own.startswith(slug + "-"):  # a design for one form starts from the organization's kit
        right = folder.parent / slug
        read = [p for p in sorted(folder.iterdir()) if p.name not in NOT_MOVED]
        moved = lambda part: re.sub(rf"(^|=){re.escape(str(a.folder).rstrip('/'))}(?=/|$)", lambda m: m[1] + str(right), part)
        argv = [moved(part) for part in (sys.argv[1:] if argv is None else argv)]
        print(f"This kit's folder is {right}, not {folder}: the name comes from the kit, and an update never changes it. Run both:\n"
              + f"  mkdir -p {shlex.quote(str(right))}" + (" && cp -R " + " ".join(shlex.quote(str(p)) for p in [*read, right]) + "/" if read else "") + "\n"
              + "  " + kitroute.script("make_picker.py", *argv), file=sys.stderr)
        return 1
    if not crawl and not styles and not a.edited and not a.no_page and previous:
        print("The website was not read, so this picker has the saved kit alone. Say that in one line with its link: what they want to change goes in as a value they name or a picture they give.")
    elif not crawl and not styles and not a.edited and not a.no_page:
        started = kitroute.read_json(folder / kitroute.STARTED)
        again = [f"--org={started['name']}", f"--site={started['site']}"] if started.get("site") else ["--org=<name>", "--site=<website>"]
        print(f"nothing to review: no {a.crawl} or {a.styles} in {folder}: the website was not read into it. This prints the commands that do:\n  "
              + kitroute.script("brandkit.py", "start", *again), file=sys.stderr)
        return 1
    candidates = (load(folder / "candidates.json") if a.edited
                  else build_candidates(crawl, styles, [r for r in rendered if r], previous, folder.name))
    if not candidates:
        print(f"--edited: no candidates.json in {folder}", file=sys.stderr)
        return 1
    if a.previous:
        candidates["previousFile"] = str(kitroute.saved_copy(folder, a.previous))  # absolute: the next command may run from another folder
    if previous:
        candidates["kitMark"] = kitroute.kit_mark(previous)
    groups = chat_picks(candidates, a.tone)
    if a.tone and not candidates.get("previousFile") and not (candidates.get("defaults") or {}).get("voice"):  # the first tone is pre-selected in the picker too
        candidates.setdefault("defaults", {})["voice"] = {"adjectives": [w.strip() for w in a.tone[0].split(",") if w.strip()]}
    candidates["chatPicks"] = [entry for _, entries in groups for entry in entries]
    old = folder / "picks.json"
    if old.is_file() and kitroute.read_json(old).get("of") != brandkit.candidates_mark(candidates):  # its numbers mean another scan's pictures
        print(f"The picks that were here are another scan's: set aside as {kitroute.set_aside(old)}, and not used.")
    (folder / "candidates.json").write_text(json.dumps(candidates, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    answers = kitroute.answered(folder)  # whose it is, said before this run
    if a.no_page:
        by = "the person's from the picker" if kitroute.read_json(old).get("from") == "picker" else "an earlier draft's"
        aside = kitroute.set_aside(old)
        if aside:
            print(f"The picks that were here, {by}, are set aside as {aside}, and are not in the next draft. Say so when the person still wants them.")
        for made in ("brand-picker.html", "picker-shown.json"):  # no page of an earlier kit stays to be shown
            (folder / made).unlink(missing_ok=True)
        files = [kitroute.near(folder / name) for name in ("candidates.json", "picks.json")]
        print(f"{folder / 'candidates.json'}: the saved kit as it is now, with no picker. Put the change the person named in the picks, then show the draft the second one prints:\n  "
              + kitroute.script("brandkit.py", "picks", files[0], "--out", files[1], "--numbers=") + " --set=<key>=<value>\n  " + kitroute.script("brandkit.py", "confirm", *files, *answers))
        return 0
    thumbs = {}
    if not a.no_thumbs and candidates["images"]:
        if not pillow_available():
            print(NO_PILLOW)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            urls = [image["url"] for image in candidates["images"]]
            files = [None if not isinstance(captured.get(u), str) else captured[u] if captured[u].startswith("data:image/")
                     else folder / captured[u] for u in urls]  # an absolute path stays as it is
            system = pathlib.Path(candidates.get("previousFile") or "").parent  # the saved kit's pictures, where its file was read to
            files = [system / (image.get("file") or "-") if image.get("saved") else f for image, f in zip(candidates["images"], files)]
            thumbs = {u: t for u, t in zip(urls, pool.map(lambda uf: thumbnail(uf[0], a.width, uf[1]), zip(urls, files))) if t}
    page = picker_page(candidates, thumbs, a.chat)
    (folder / "brand-picker.html").write_text(page, encoding="utf-8")
    (folder / "picker-shown.json").unlink(missing_ok=True)  # a new picker: the person has not seen this one (brandkit.SHOWN)
    (folder / "brand-review.md").write_text(review_list(candidates), encoding="utf-8")
    missing = len(candidates["images"]) - len(thumbs)
    print(f"{folder / 'candidates.json'}: {len(candidates['images'])} images, {len(candidates['colors'])} colors, "
          f"{len(candidates['fonts']['body'])} body and {len(candidates['fonts']['heading'])} heading fonts")
    print(f"{folder / 'brand-picker.html'}: {len(page) // 1024} KB, {len(thumbs)} thumbnails, {missing} images without one")
    if a.chat and missing:
        print(f"Not shown in the picker, {missing}: take each from the page in Chrome (--captured), or leave it out and say so:")
        for n, image in enumerate(candidates["images"]):
            if image["url"] not in thumbs:
                print(f"  {n}. {image.get('label') or image['url'].rsplit('/', 1)[-1]}"
                      + (f" (in the design system: read project/{image['file']} into {pathlib.Path(candidates.get('previousFile') or '').parent}/ and run this again)" if image.get("saved") and image.get("file") else ""))
    print(f"{folder / 'brand-review.md'}: everything found, for your reference only")
    (folder / "brand-picks.md").unlink(missing_ok=True)  # an older run's numbered list: never shown
    print(chat_steps(candidates, folder, answers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
