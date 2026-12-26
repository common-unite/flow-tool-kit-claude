"""What each value of a brand kit may be, checked the same way by every script that takes one.

A kit can come from anywhere: an artifact, a file a person attached, a page they saved. Its values go into an org, an email, a
site page and a plan, so each is held to the one form it has there. ``problems(kit)`` checks the values that are present, in
plain sentences; what a kit must have is brandkit.py's ``validate``. Standard library only.
"""
import math
import re
import unicodedata

MAX_NAME, MAX_TEXT, MAX_LABEL, MAX_LIST, MAX_PICTURES, MAX_VERSION = 120, 255, 80, 20, 60, 100_000
COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
LENGTH = re.compile(r"0|[0-9]{1,4}(?:\.[0-9]{1,3})?(?:px|rem|em|%)")
WEIGHTS = ("normal", "bold", "100", "200", "300", "400", "500", "600", "700", "800", "900")
BUTTONS = ("filled", "outline")
FAMILY = re.compile(r"[^\W_][\w .&+-]{0,79}")
STACK_ITEM = re.compile(r"'[^\W_][\w .&+-]{0,79}'|-?[A-Za-z][A-Za-z0-9 -]{0,79}")
# Fonts a computer has by itself: any other one shows only where the page loads it
SYSTEM_FONTS = {"arial", "helvetica", "helvetica neue", "georgia", "times", "times new roman", "verdana", "tahoma", "trebuchet ms", "segoe ui", "courier new"}
HREF = re.compile(r"https://[A-Za-z0-9](?:[A-Za-z0-9.-]{0,250}[A-Za-z0-9])?(?::[0-9]{1,5})?/[A-Za-z0-9._~/?#\[\]@!$&*+,;=:%|-]{0,1500}")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PREFIX = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}")
IMAGE_ROLES = ("logo", "logoAlternate", "favicon", "banner", "tile")
PHOTO_ROLE = re.compile(r"photos/[a-z0-9][a-z0-9-]{0,79}")
# a picture beside brand-kit.json, never another path: in the "<Org> brand" design system, its asset under project/
# (assets/Logos/logo.png); in an older kit page, images/logo.png
IMAGE_FILE = re.compile(r"(?:images/(?:photos/)?|assets/(?:Logos|Header|Photos|Banners/[a-z0-9][a-z0-9-]{0,39})/)[a-z0-9][a-z0-9-]{0,79}\.(?:png|jpe?g|svg)")
MD5, DIGEST = re.compile(r"[0-9a-f]{32}"), re.compile(r"[0-9a-f]{64}")
STYLE_RULES = {"cornerRadius": (lambda v: LENGTH.fullmatch(v), "a length such as 8px, 0.5rem or 50%"),
               "buttonRadius": (lambda v: LENGTH.fullmatch(v), "a length such as 8px, 0.5rem or 999px"),
               "headingWeight": (lambda v: v in WEIGHTS, "100 to 900, normal or bold"),
               "buttonStyle": (lambda v: v in BUTTONS, "filled or outline")}


def short(value):
    """A value as it is shown in a message: never a page of it."""
    text = repr(value)
    return text if len(text) <= 80 else text[:77] + "..."


def text_problem(value, limit=MAX_TEXT, empty=False):
    """Why this is not plain text of that length; None when it is. No markup, no braces (a merge field), no control characters."""
    if not isinstance(value, str):
        return "must be text"
    if not empty and not value.strip():
        return "is empty"
    if len(value) > limit:
        return f"is too long ({len(value)} characters; at most {limit})"
    if any(c in "<>{}" or (unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") and c not in "\u200c\u200d") for c in value):
        return "holds a character a name or text cannot have (< > { } or a control character)"
    return None


def stack_ok(value):
    return isinstance(value, str) and len(value) <= 400 and all(STACK_ITEM.fullmatch(part.strip(" ")) for part in value.split(","))


def problems(kit):
    """Every value that is not what it has to be, as plain sentences; empty when all are."""
    if not isinstance(kit, dict):
        return ["This is not a brand kit."]
    out = []
    need = lambda ok, message: None if ok else out.append(message)

    def text(where, value, limit=MAX_TEXT, empty=False):
        why = text_problem(value, limit, empty)
        need(why is None, f"{where}: {why}")

    if not all(isinstance(kit.get(k, {}), dict) for k in ("colors", "fonts", "style", "images", "voice")):
        return ["colors, fonts, style, images and voice: each an object"]
    if "brandName" in kit:
        text("brandName", kit["brandName"], MAX_NAME)
    if "design" in kit:  # a design for one form or program, titled "<Organization> <design> design"
        text("design", kit["design"], MAX_NAME)
    for key in ("source", "programPage"):
        text(key, kit.get(key, ""), 500, empty=True)
    if "slug" in kit:
        need(isinstance(kit["slug"], str) and len(kit["slug"]) <= 80 and SLUG.fullmatch(kit["slug"]), f"slug: {short(kit['slug'])} must be small letters, digits and hyphens, at most 80")
    if "version" in kit:
        need(type(kit["version"]) is int and 1 <= kit["version"] <= MAX_VERSION, f"version: {short(kit['version'])} must be a whole number, 1 or more")
    if "confirmedOn" in kit:
        need(isinstance(kit["confirmedOn"], str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", kit["confirmedOn"]),
             "confirmedOn: YYYY-MM-DD, and only once the person confirmed the picks")
    if "imagePrefix" in kit:
        need(isinstance(kit["imagePrefix"], str) and PREFIX.fullmatch(kit["imagePrefix"]), f"imagePrefix: {short(kit['imagePrefix'])} must be letters, digits and underscores, at most 40")
    if "placeholder" in kit:
        need(type(kit["placeholder"]) is bool, "placeholder: true or false")
    if "digest" in kit:
        need(isinstance(kit["digest"], str) and DIGEST.fullmatch(kit["digest"]), "digest: the mark a publish wrote, unchanged")
    if "bannerFocal" in kit:
        focal = kit["bannerFocal"]
        need(isinstance(focal, list) and len(focal) == 2 and all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in focal),
             "bannerFocal: two numbers from 0 to 1")
    for key, value in kit.get("colors", {}).items():
        text("colors, a key", key, MAX_LABEL)
        need(isinstance(value, str) and COLOR.fullmatch(value), f"colors.{key[:40]}: {short(value)} is not #rrggbb")
    for key, value in kit.get("fonts", {}).items():
        text("fonts, a key", key, MAX_LABEL)
        if key == "href":
            need(isinstance(value, str) and HREF.fullmatch(value), f"fonts.href: {short(value)} must be an https:// link")
        elif key.endswith("Stack"):
            need(stack_ok(value), f"fonts.{key[:40]}: {short(value)} must be font names separated by commas, in single quotes when they have spaces")
        else:
            need(isinstance(value, str) and FAMILY.fullmatch(value), f"fonts.{key[:40]}: {short(value)} must be a font's name")
    for key, value in kit.get("style", {}).items():
        if key in STYLE_RULES:
            ok, what = STYLE_RULES[key]
            need(isinstance(value, str) and ok(value), f"style.{key}: {short(value)} must be {what}")
        else:
            out.append(f"style.{key[:40]}: not one of {', '.join(STYLE_RULES)}")
    images = kit.get("images", {})
    need(len(images) <= MAX_PICTURES, f"images: too many ({len(images)}; at most {MAX_PICTURES})")
    for role, entry in list(images.items())[:MAX_PICTURES]:
        need(role in IMAGE_ROLES or PHOTO_ROLE.fullmatch(role), f"images.{role[:60]}: not one of {', '.join(IMAGE_ROLES)} or photos/<name>")
        where = f"images.{role[:60]}"
        if not isinstance(entry, dict) or not all(isinstance(v, str) for v in entry.values()):
            out.append(f"{where}: an object of texts (file, md5, alt, label)")
            continue
        need("file" not in entry or IMAGE_FILE.fullmatch(entry["file"]), f"{where}.file: {short(entry.get('file'))} is not assets/<group>/<name> or images/<name>, a .png, .jpg or .svg")
        need("md5" not in entry or MD5.fullmatch(entry["md5"]), f"{where}.md5: {short(entry.get('md5'))} is not a checksum")
        for key, value in entry.items():
            if key not in ("file", "md5"):
                text(f"{where}.{key[:40]}", value, MAX_TEXT if key == "alt" else MAX_LABEL)
    for key, values in kit.get("voice", {}).items():
        text("voice, a key", key, MAX_LABEL)
        if not isinstance(values, list):
            out.append(f"voice.{key[:40]}: a list of short texts")
            continue
        need(len(values) <= MAX_LIST, f"voice.{key[:40]}: too many ({len(values)}; at most {MAX_LIST})")
        for value in values[:MAX_LIST]:
            text(f"voice.{key[:40]}", value)
    return out
