"""An update of a saved kit: every value stays, the unknown ones too, except what the person asked to change, and every difference
is listed (issue 788). What a scan reads is offered in the picker and never changes a kit by itself.

`update` starts from the saved kit and applies a pick only when it is not the value the picker showed for the kit (`shown`).
`changes` compares two kits key by key, so a difference it has no words for is listed by its key. brandkit.py runs both.
"""
import copy
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
import brandkit  # noqa: E402
import brandvalues  # noqa: E402
from site_styles import google_fonts, google_fonts_href  # noqa: E402

COLORS, STYLES = ("primary", "heading", "accent", "background"), ("cornerRadius", "buttonRadius", "headingWeight", "buttonStyle")
OWN = ("version", "confirmedOn", "digest", "slug")  # the steps write these; `design` is said as "Kept for"
ONE_ORG = ("orgDefault", "assets")  # an older kit's: what belongs to one org is not part of a kit
LABELS = {"brandName": "Name", "source": "Website", "programPage": "Program page", "imagePrefix": "First word of the pictures' names", "bannerFocal": "Banner's focal point",
          "colors.primary": "Brand color", "colors.primaryOriginal": "Brand color before it was darkened", "colors.heading": "Heading color", "colors.accent": "Accent",
          "colors.background": "Background", "fonts.body": "Text font", "fonts.heading": "Heading font", "fonts.href": "Font link", "style.cornerRadius": "Corners",
          "style.buttonRadius": "Button corners", "style.headingWeight": "Heading weight", "style.buttonStyle": "Button style", "voice.adjectives": "Tone", "voice.do": "Do",
          "voice.avoid": "Avoid", "voice.sampleHeadings": "Sample headings", "voice.sampleButtons": "Sample buttons"}


PICKS = {**{k: f"colors.{k}" for k in COLORS}, **{k: f"style.{k}" for k in STYLES}, "bodyFont": "fonts.body", "headingFont": "fonts.heading", "fontsHref": "fonts.href"}  # a pick: what it sets in the kit


def shown(kit):
    """The saved kit's values as the picker shows them: {pick: value}, None for one the kit does not have."""
    colors, fonts, style = (kit.get(k) or {} for k in ("colors", "fonts", "style"))
    out = {key: colors.get(key) for key in COLORS}
    original = colors.get("primaryOriginal")
    if original and brandkit.darken_to(brandkit.normalize_hex(original)) == brandkit.normalize_hex(colors.get("primary") or "#000000"):  # else the person changed it on the page since
        out["primary"] = original
    return {**out, "bodyFont": fonts.get("body"), "headingFont": fonts.get("heading"), **{key: style.get(key) for key in STYLES}}


def font_link(saved, families, google):
    """The link after a font changed: the saved one while it loads every font in use; else one Google Fonts link with the saved families
    still in use and the new ones that are known. A link that is not Google's stays, unless one Google link loads every font."""
    need = [f for f in dict.fromkeys(families) if f.lower() not in brandkit.SYSTEM_FONTS]
    have = google_fonts([saved]) if saved else {}
    if not need or (saved and have and all(f in have for f in need)):
        return saved if need else None
    if saved and not have and not all(f in google for f in need):
        return saved
    pool = {**google, **have}
    return google_fonts_href(pool, need) or None


def update(candidates, picks, previous, today=None, confirmed=False, slug=None):
    """(the kit, {role: address} of the pictures that are new, notes), as brandkit.confirm gives them for a new one."""
    kit, notes, defaults = copy.deepcopy(previous), [], candidates.get("defaults") or {}
    for key in ("digest", "confirmedOn", *ONE_ORG):
        kit.pop(key, None)
    before = shown(previous)
    has = lambda key: key in picks or key in defaults
    pick = lambda key: picks[key] if key in picks else defaults.get(key)

    def put(group, key, value):
        if value in (None, "", [], {}):
            kit.get(group, {}).pop(key, None)
        else:
            kit.setdefault(group, {})[key] = value

    name = picks.get("brandName") or previous.get("brandName") or candidates.get("brandName")
    if not name:
        raise ValueError("no brand name: put brandName in the picks")
    if name != previous.get("brandName"):
        kit["brandName"] = name
        kit.pop("placeholder", None)
    if picks.get("placeholder") is True or brandkit.PLACEHOLDER.search(name.strip()):
        kit["placeholder"] = True
        notes.append(f"{name} is a placeholder, not the organization's name. Ask for the real name; until then the kit cannot be saved.")

    for key in COLORS:
        saved = (previous.get("colors") or {}).get(key)
        color = brandkit.normalize_hex(pick(key)) if has(key) and pick(key) else None
        if (has(key) and color in [brandkit.normalize_hex(x) if x else None for x in (before[key], saved)]) or (not has(key) and (saved or key != "primary")):
            continue
        if key == "primary" and not color:
            raise ValueError("no brand color: pick primary")
        if key == "background" and color and brandkit.contrast(brandkit.TEXT_ON_BACKGROUND, color) < brandkit.MIN_CONTRAST:
            notes.append(f"Background {color} is too dark for body text ({brandkit.contrast(brandkit.TEXT_ON_BACKGROUND, color):.2f}:1), so it was not taken. Pick a light tint.")
            continue
        dark = brandkit.darken_to(color) if color and key in ("primary", "heading") else color
        put("colors", key, dark)
        if key == "primary":
            put("colors", "primaryOriginal", color if dark != color else None)
        if dark != color:
            notes.append(f"{LABELS['colors.' + key]} {color} has {brandkit.contrast(color):.2f}:1 on white, below 4.5:1, so {dark} is used ({brandkit.contrast(dark):.2f}:1).")

    generics = {f.get("family"): f.get("generic", "") for role in ("body", "heading") for f in (candidates.get("fonts") or {}).get(role, [])}
    changed = []
    for role, key in (("body", "bodyFont"), ("heading", "headingFont")):
        family = (pick(key) or "").strip().strip("'\"") or None
        if has(key) and family != before[key]:
            put("fonts", role, family)
            put("fonts", role + "Stack", brandkit.font_stack(family, generics.get(family, "")) if family else None)
            changed.append(family)
    fonts = kit.get("fonts") or {}
    if "fontsHref" in picks:
        put("fonts", "href", picks["fontsHref"])
    elif changed:
        put("fonts", "href", font_link(fonts.get("href"), [f for f in (fonts.get("heading"), fonts.get("body")) if f], (candidates.get("fonts") or {}).get("googleFonts") or {}))
    if changed or "fontsHref" in picks:
        notes += brandkit.font_notes([f for f in ([fonts.get("heading"), fonts.get("body")] if "fontsHref" in picks else changed) if f], fonts.get("href"))

    for key in STYLES:
        value = pick(key)
        value = "999px" if key == "buttonRadius" and value == "pill" else value
        if has(key) and (value or None) != before[key]:
            one = brandkit.one_length(value) if key.endswith("Radius") else value
            if one != value:
                notes.append(f"A form has one value for its corners, so {one} is used of {brandvalues.short(value)}.")
            put("style", key, str(one) if one else None)

    files = pictures(candidates, picks, previous, kit, has, pick, notes)

    for key, values in ((pick("voice") if has("voice") else None) or {}).items():
        values, saved = brandkit.voice_list(values), brandkit.voice_list((previous.get("voice") or {}).get(key))
        if values != saved:
            put("voice", key, values)

    for key, asked in (("imagePrefix", "assetPrefix"), ("bannerFocal", "bannerFocal"), ("source", "source"), ("programPage", "programPage")):
        if picks.get(asked):
            kit[key] = picks[asked]
        elif asked in ("source", "programPage") and candidates.get(asked) and candidates[asked] != previous.get(asked):
            notes.append(f"This scan's {LABELS[asked].lower()} is {candidates[asked]}, and the kit {'keeps ' + previous[asked] if previous.get(asked) else 'has none'}. "
                         "It changes only when you ask for it.")
    if picks.get("design") != previous.get("design"):  # another kit, started from this one
        kit.pop("design", None)
        kit.update({"design": picks["design"]} if picks.get("design") else {}, version=1)
    else:
        kit["version"] = int(previous.get("version") or 0) + 1
    kit["slug"] = brandkit.slugify(slug or previous.get("slug") or name)
    for key, ratio in brandkit.too_light(kit).items():
        if kit["colors"][key] == (previous.get("colors") or {}).get(key):
            notes.append(f"The saved {LABELS['colors.' + key].lower()} {kit['colors'][key]} does not meet the contrast check: {ratio:.2f}:1 on white, and text needs 4.5:1. It stays as it is unless you pick another.")
    if confirmed:
        kit["confirmedOn"] = today or datetime.date.today().isoformat()
    return kit, files, notes


def pictures(candidates, picks, previous, kit, has, pick, notes):
    """The kit's pictures: a saved one that is picked stays as it is, under its own name; a new one goes around the saved names."""
    saved, files, taken = previous.get("images") or {}, {}, []
    images = kit["images"] = {role: entry for role, entry in (kit.get("images") or {}).items()}
    for role in brandkit.IMAGE_ROLES:
        if not has(role):
            continue
        image = brandkit.resolve_image(candidates, pick(role))
        if image and image.get("saved") == role:
            continue
        old = images.pop(role, None) if not image else images.get(role)
        if role == "banner" and old is not None:
            kit.pop("bannerFocal", None)  # a point of the picture that is gone
        if image:
            images[role], files[role] = ({"alt": (old or {}).get("alt") or kit["brandName"]} if role == "logo" else {}), image["url"]
            taken.append(image)
    if has("photos"):
        chosen = [p for p in (brandkit.resolve_image(candidates, ref) for ref in (pick("photos") or [])) if p]
        stay = {p.get("saved") for p in chosen}
        for role in [r for r in saved if r.startswith("photos/") and r not in stay]:
            images.pop(role, None)
        for image in brandkit.new_photos([p for p in chosen if p.get("saved") not in saved or not p["saved"].startswith("photos/")], files):
            stands_for = (picks.get("photoFor") or {}).get(image["url"])
            if stands_for in saved and stands_for not in stay and stands_for not in images:
                role, label = stands_for, (saved[stands_for] or {}).get("label") or stands_for.split("/", 1)[1]
            else:
                label = brandkit.photo_label(image) or "Photo"
                role = brandkit.photo_role(label, saved, images)
            images[role], files[role] = {"label": label}, image["url"]
            taken.append(image)
    for role, key in (("logo", "logoAltText"), ("banner", "bannerAltText")):
        if picks.get(key) and role in images:
            images[role]["alt"] = picks[key]
    if any(image.get("people") for image in taken):
        notes.append(brandkit.PEOPLE)
    return files


# ---- what is different ----------------------------------------------------------------------------------------------------

def said(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def line(label, old, new):
    if isinstance(old or [], list) and isinstance(new or [], list) and all(isinstance(x, str) for x in [*(old or []), *(new or [])]):
        parts = [f"{word}: {'; '.join(items)}" for word, items in (("added", [x for x in new or [] if x not in (old or [])]), ("taken out", [x for x in old or [] if x not in (new or [])])) if items]
        return [f"{label}, {part}" for part in parts] or [f"{label}, in another order: {'; '.join(new)}"]
    return [f"{label}: " + (f"{said(old)} becomes {said(new)}" if old not in (None, "") and new not in (None, "") else f"{said(new)} is added" if new not in (None, "") else f"{said(old)} is taken out")]


def picture_lines(role, old, new, files):
    label = brandkit.ROLE_LABELS.get(role) or f"Photo {(new or old).get('label') or role.split('/')[-1]}"
    if new is None:
        return [f"{label}: no longer in the kit"]
    out = [f"{label}: {'added,' if old is None else 'replaced by'} {files[role]}"] if role in files else []
    skip = ("file", "md5") + (("label",) if old is None else ())
    for key in dict.fromkeys([*(old or {}), *new]):
        was, now = (old or {}).get(key), new.get(key)
        if key not in skip and was != now and not (old is None and key == "alt"):
            out += line(f"{label}, {'alt text' if key == 'alt' else key}", was, now)
    return out


def changes(previous, kit, files):
    """Every difference from the saved kit, one line each; empty when there is none. `files`: the pictures that are new."""
    out = []
    if previous.get("design") != kit.get("design"):
        out += line("Kept for", previous.get("design") or "the organization", kit.get("design") or "the organization")
    for key in dict.fromkeys([*previous, *kit]):
        old, new = previous.get(key), kit.get(key)
        if old == new or key in (*OWN, "design"):
            continue
        if key == "images":
            for role in dict.fromkeys([*(old or {}), *(new or {})]):
                was, now = (old or {}).get(role), (new or {}).get(role)
                if was != now or role in files:
                    out += picture_lines(role, was, now, files)
        elif isinstance(old or {}, dict) and isinstance(new or {}, dict):
            for part in dict.fromkeys([*(old or {}), *(new or {})]):
                was, now = (old or {}).get(part), (new or {}).get(part)
                follows = key == "fonts" and part.endswith("Stack") and (old or {}).get(part[:-5]) != (new or {}).get(part[:-5])  # said with its font
                if key == "colors" and part == "primaryOriginal" and (old or {}).get("primary") != (new or {}).get("primary"):
                    continue  # the note of what the brand color was darkened from: said with that color, never as a change somebody asked for (issue 817)
                if key == "colors" and part == "primary" and was != now and (old or {}).get("primaryOriginal") != (new or {}).get("primaryOriginal"):
                    before, after = (old or {}).get("primaryOriginal"), (new or {}).get("primaryOriginal")
                    out += [line(LABELS["colors.primary"], was, now)[0] + (f" (darkened from {after})" if after else f" ({before}, the color it was darkened from, is no longer noted in the kit)")]
                    continue
                if was != now and not follows:
                    out += line(LABELS.get(f"{key}.{part}", f"{key}.{part}"), was, now)
        else:
            out += line(LABELS.get(key, key), old, new)
    return out


# ---- the whole kit, for a draft of a new one ----------------------------------------------------------------------------------

def everything(kit, files):
    """Every value a save writes, in a few groups, one line each."""
    text = lambda group, *keys: [f"{LABELS[f'{group}.{k}'].lower()} {said(kit[group][k])}" for k in keys if (kit.get(group) or {}).get(k)]
    known = {"colors": (*COLORS, "primaryOriginal"), "fonts": ("body", "bodyStack", "heading", "headingStack", "href"), "style": STYLES, "voice": ("adjectives", "do", "avoid", "sampleHeadings", "sampleButtons")}
    fonts = kit.get("fonts") or {}
    out = [f"Name: {kit['brandName']}" + (" (a placeholder)" if kit.get("placeholder") else "")]
    for label, parts in (("Addresses", [f"{LABELS[k].lower()} {kit[k]}" for k in ("source", "programPage") if kit.get(k)]), ("Colors", text("colors", *known["colors"])),
                         ("Fonts", [f"{word} {fonts[k]}" + (f", shown as {fonts[k + 'Stack']}" if fonts.get(k + "Stack") else "") for k, word in (("heading", "headings"), ("body", "text")) if fonts.get(k)] + text("fonts", "href")),
                         ("Shape", text("style", *STYLES))):
        out += [f"{label}: {'; '.join(parts)}"] if parts else []
    pictures = kit.get("images") or {}
    out += ["Pictures:" if pictures else "Pictures: none"]
    for role, entry in pictures.items():
        label = brandkit.ROLE_LABELS.get(role) or f"Photo {entry.get('label') or role.split('/')[-1]}"
        more = [f"{'alt text' if k == 'alt' else k} {v}" for k, v in entry.items() if k not in ("file", "md5", "label")]
        out.append(f"  {label}{' (' + '; '.join(more) + ')' if more else ''}: {files.get(role, 'as saved')}")
    for key in known["voice"]:
        values = (kit.get("voice") or {}).get(key)
        out += [f"{LABELS['voice.' + key]}: {'; '.join(values)}"] if values else []
    rest = {f"{group}.{k}": v for group, keys in known.items() for k, v in (kit.get(group) or {}).items() if k not in keys}
    rest.update({k: v for k, v in kit.items() if k not in (*known, *OWN, "design", "brandName", "placeholder", "source", "programPage", "images")})
    return out + [f"{LABELS.get(k, k)}: {said(v)}" for k, v in rest.items() if v not in (None, "", [], {})]
