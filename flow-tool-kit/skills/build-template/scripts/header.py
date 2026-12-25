"""The template header: the package's Banner header, with each template's own words, image, logo and color.

Flow Tool Kit ships one Banner header, Header (Banner) (`Form_Header_Banner`, Overlay layout), and puts it on every new
Form Template. Its Banner section merges everything from the template, so one header serves every template:

    title     {{Name}}                                   subtitle  {{FlowToolKit__Form_Template_Subtitle__c}}
    tags      {{FlowToolKit__Header_Tags__c}} (pills)    image     {{FlowToolKit__Form_Banner_Image__c}}
    logo      {{FlowToolKit__Logo__c}}: the template's Logo Override, else the org Default Logo (Global Styles tab)
    logoAlt   {{FlowToolKit__Logo_Alt_Text__c}}          fill      the brand color (--ftk-color-primary)

The form-type rules want Compact on a one-page form and Split only when named. The package ships no Compact or Split
header, so the build creates each one once per org as a record component on Form Template, with exactly the packaged
Banner settings and only the layout changed, and reuses it after that. Nothing in a header is specific to one form:
every form-specific value lives on the Form Template. One exception (issue 776): a form saved under another name, since
its own was taken, gets a header that holds its title, so no visitor reads the number after the name.

Colors: the banner fills with the brand color, which the template's Style Overrides (or the org's Form Style defaults)
set. An org that keeps a color per template in its own Form Template text field `Brand_Color__c` gets that field merged
into the Compact and Split headers' Background Color; an empty or non-color value is ignored.

The Logo fields on Form Template (Logo, Logo Override and their alt text) arrived in Flow Tool Kit 5.4. On an earlier
org that can create record components (5.3), the logo goes on the banner itself: the Banner's own logo image setting
(`logoAsset`, with `logoAlt`), in a header named after the logo (HDR_Banner_Compact_<logo>), so every template with that
logo shares it and nothing in it belongs to one form. The packaged Overlay header cannot carry it, so an Overlay form on
such an org gets its own Overlay header the same way.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import buildlist  # noqa: E402  the title a visitor reads beside the name a form is saved as
import brandimages  # noqa: E402  the words to upload and assign pictures chat never uploads, one copy with brand-kit's save
import formchoices  # noqa: E402  the header component is made by the Python Form Builder from its choices
from sforg import BuildError, quoted  # noqa: E402

N = "FlowToolKit__"
SHAPES = ("overlay", "split", "compact")
ALIASES = {"hero": "overlay", "band": "compact"}
PACKAGED = "Form_Header_Banner"  # the package's Header (Banner): Overlay
FAMILY = "HDR_Banner"
FOLDER = "Headers"
BRAND_COLOR_FIELD = "Brand_Color__c"  # the org's own Form Template field, never a package field
PACKAGED_PHOTO = "Background_Forest_Sunbeams"  # the package's banner photo, a public Asset File


def shape_of(banner: dict, pages: int, stages: bool | None = None) -> str:
    """The plan's banner.layout (form-design writes it from the form-type rules), else Overlay beside the vertical indicator
    (stages mode) and Compact without it; with nothing said of stages, Compact for one page and Overlay otherwise."""
    named = str(banner.get("shape") or banner.get("layout") or "").lower()
    named = ALIASES.get(named, named)
    if named:
        if named not in SHAPES:
            raise ValueError(f"banner layout {named!r} is not one of {', '.join(SHAPES)}")
        return named
    if stages is not None:
        return "overlay" if stages else "compact"
    return "overlay" if pages >= 2 else "compact"


# An Asset File written any way a person or a record writes it (the same forms the package's Banner reads): its name, or
# an address that ends in it
ASSET_ADDRESS = re.compile(r"^(?:asset:|(?:/[^/?#]+)*?/(?:file-asset-public|file-asset|sfsites/c/file-asset)/)\s*([^/?#]+)/?(?:[?#].*)?$", re.I)
SERVED_NAME = re.compile(r"^(?:([A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*)__)?([A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*)$")
FIELD_LIMIT = 255  # Logo Override, Default Logo, Form Banner Image
ROLES = ("logo", "banner", "tile")
ASSET_QUERY = "SELECT DeveloperName, NamespacePrefix, IsVisibleByExternalUsers FROM ContentAsset WHERE DeveloperName IN ({names})"


# ---------------------------------------------------------------- the logo, the banner and the tile: which image, by what name
def is_link(value) -> bool:
    return str(value or "").strip().lower().startswith("https://")


def asset_name(value) -> str:
    """The Asset File name in a value: FlowToolKit__Photo from /file-asset/FlowToolKit__Photo, asset:... or the name itself."""
    text = str(value or "").strip()
    address = ASSET_ADDRESS.match(text)
    return address.group(1) if address else text


def served_name(row: dict) -> str:
    """The name a page serves the file by: this one asset's prefix, when it has one, then its name. A packaged asset has its
    package's prefix, the org's own has the org's namespace in a namespaced org, and in any other org it has none."""
    return f"{row['NamespacePrefix']}__{row['DeveloperName']}" if row.get("NamespacePrefix") else row["DeveloperName"]


def find_asset(name: str, rows: list, org_namespace: str | None) -> tuple[dict | None, str | None]:
    """(the Asset File a name means, or None and why). A prefix in the name must match. A bare name is the org's own asset
    when there is one, otherwise the only asset with that name."""
    parts = SERVED_NAME.match(name)
    if not parts:
        return None, f"{name!r} is not an Asset File name or an https:// link"
    prefix, bare = parts.groups()
    same = [r for r in rows if str(r.get("DeveloperName") or "").lower() == bare.lower()]
    has = lambda r, namespace: str(r.get("NamespacePrefix") or "").lower() == str(namespace or "").lower()
    found = [r for r in same if has(r, prefix)] if prefix else [r for r in same if has(r, org_namespace)] or same
    if len(found) == 1:
        return found[0], None
    others = ", ".join(sorted(served_name(r) for r in same))
    if found:
        return None, f"{name} is more than one Asset File here ({others}); use the full name of the one you mean"
    return None, f"{name} is not an Asset File in this org" + (f" (it has {others})" if others else "")


def planned_images(plan: dict) -> dict:
    """{role: what the plan names}: assets, then for the banner its own image setting."""
    assets = plan.get("assets") or {}
    banner = {**((plan.get("template") or {}).get("banner") or {}), **(plan.get("banner") or {})}
    planned = {"logo": assets.get("logo"), "banner": assets.get("banner") or banner.get("imageAsset"),
               "tile": assets.get("tile")}
    return {role: str(value).strip() for role, value in planned.items() if value}


SETTING = {"logo": ("Logo_Override__c", "logo", "logoAsset"), "banner": ("Form_Banner_Image__c", "image", "imageAsset")}
WORD = {"logo": "logo", "banner": "banner picture"}


def pictures(plan: dict) -> dict:
    """{role: state} for the logo and the banner picture, as the form shows them against what the plan gives the canvas:

    "shown"      the form shows it, and the plan has a copy to draw
    "no copy"    the form shows it (an Asset File or a link the plan names), and the plan has no copy to draw
    "not built"  the plan has a picture, and names nothing in the org the form could show: it is not on the form
    "none"       neither (the form then shows the package's photo, and no logo of its own)
    "off"        the banner has no picture at all (banner.image false)

    The form takes the logo from assets.logo or the template's Logo Override, and the banner's picture from assets.banner,
    banner.imageAsset or the template's own Form Banner Image. A header component of the plan's own holds its own settings."""
    template, named = plan.get("template") or {}, planned_images(plan)
    banner = {**(template.get("banner") or {}), **(plan.get("banner") or {})}
    own = plan.get("header") == "metadata" or bool(template.get("FormQualifiedApiName_Header__c"))
    out = {}
    for role, (field, key, asset) in SETTING.items():
        value = named.get(role) or template.get(field) or template.get(N + field) or (own and (banner.get(asset) or (
            banner.get(key) if isinstance(banner.get(key), str) else None)))
        copied = bool((plan.get("images") or {}).get(role) or (plan.get("images_from_kit") or {}).get(role))  # a kit's, copied (issue 492)
        if is_link(value) and len(str(value)) > FIELD_LIMIT:
            value = None  # left off by the build: its field cannot hold it
        out[role] = ("shown" if copied else "no copy") if value else "not built" if copied else "none"
        if role == "banner" and str(value or "").rsplit("/", 1)[-1] in (PACKAGED_PHOTO, N + PACKAGED_PHOTO):
            out[role] = "none"  # the package's photo by name
    if banner.get("image") is False and not (template.get("Form_Banner_Image__c") or template.get(N + "Form_Banner_Image__c")):
        out["banner"] = "off"
    return out


def picture_note(role: str, state: str, not_found: str | None = None) -> str | None:
    """What the canvas says beside a picture it cannot draw as the form shows it; None when it can. not_found: the Asset File the plan names
    and nobody found in this org."""
    word = WORD[role]
    if not_found and state in ("shown", "no copy"):
        return (f"Your {word} is not on the form until it is loaded into your Salesforce org: the Asset File this design names for it has not been seen there yet"
                + (", and until then the form shows Flow Tool Kit's photo." if role == "banner" else ". The steps to load it come with the build."))
    if state == "not built":
        return (f"Your {word} is not on the form until it is loaded into your Salesforce org" +
                (", so the form shows Flow Tool Kit's photo." if role == "banner" else ". The canvas shows the banner with it; the "
                 "steps to load it come with the build."))
    if state == "no copy":
        return f"The form shows the {word} from your Salesforce org. It is not drawn here, because this design has no copy of it."
    return None


PHOTO = "the form shows Flow Tool Kit's own photo, a forest, across the top"  # what a banner nobody loaded leaves there (issue 712)


def picture_lines(plan: dict) -> list[str]:
    """What the question before a build says: each picture of the design that will not be on the form. In chat the question
    then says, once, that the words to upload and assign them come after the build (chat_picture_lines, issue 410)."""
    missing = [role for role, state in pictures(plan).items() if state == "not built"]
    return [f"The {WORD[role]} in the design will not be on this form: it is not loaded into this org" +
            (", so the form shows Flow Tool Kit's photo instead." if role == "banner" else ".") for role in missing]


NO_NEW_PICTURE = "This update puts no new picture on the form: "


def no_picture_line(plan: dict, left_off: list | None = None) -> list[str]:
    """The same for an update of a form that is there, in one line: it sends no picture, and that is no news of this change (issue 713). left_off: to_upload's, in chat."""
    missing = [WORD.get(role, role) for role in ([p["role"] for p in left_off] if left_off is not None else [r for r, state in pictures(plan).items() if state == "not built"])]
    return [f"{NO_NEW_PICTURE}the design's {' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} not in this org for its visitors to see."] if missing else []


def to_upload(plan: dict, found: dict | None, form: str | None) -> list[dict]:
    """Chat: each picture of the design the form is built without, as brandimages.upload_and_assign takes them, in the order
    logo, banner, tile: one the plan names that the org lacks or does not show guests (brand_images left it off), and one the
    plan has a copy of and names nothing for (a name is suggested from the form's)."""
    out = {role: f["left_off"] for role, f in (found or {}).items() if isinstance(f, dict) and f.get("left_off")}
    for role, state in pictures(plan).items():
        if state == "not built" and role not in out:
            out[role] = {"role": role, "do": "upload", "name": brandimages.suggested_name(form, role),
                         "file": pathlib.PurePosixPath(str((plan.get("images") or {}).get(role) or "")).name or None}
    return [out[role] for role in ROLES if role in out]


def chat_picture_lines(plan: dict, found: dict | None, form: str | None) -> list[str]:
    """Chat: what the question adds about pictures. Each one the plan names that the form is built without, then, once, that
    the words to upload and assign every missing picture come after the build. Nothing is uploaded from chat (issue 410)."""
    lines, missing = [], to_upload(plan, found, form)
    for pic in missing:
        if ((found or {}).get(pic["role"]) or {}).get("left_off"):
            word = WORD.get(pic["role"], pic["role"])
            lines.append(f"The {word} will not be on this form: `{pic.get('served') or pic['name']}` is " +
                         ("not in this org as an Asset File." if pic["do"] == "upload" else "in this org, but guests cannot see it.")
                         + (f" Until it is, {PHOTO}." if pic["role"] == "banner" else ""))
    if missing:
        them = "it" if len(missing) == 1 else "them"
        lines.append(f"After the build I tell you how to upload {them} to Salesforce as Asset Files and assign {them} on the Form Template's "
                     f"{brandimages.IMAGES_TAB} tab: chat never uploads pictures. Say yes, and the form is built without {them}.")
    return lines


def upload_words(pictures_left: list[dict], form: str | None) -> str | None:
    """Chat: the words the build's report ends with, for the pictures it was built without (brandimages.upload_and_assign)."""
    if not pictures_left:
        return None
    some = " and ".join(f"the {brandimages.ROLE_WORDS.get(p['role'], p['role'])}" for p in pictures_left)
    one = len(pictures_left) == 1
    photo = f" Until the banner is, {PHOTO}." if any(p["role"] == "banner" for p in pictures_left) else ""
    return brandimages.upload_and_assign(f"{some[0].upper()}{some[1:]} {'is' if one else 'are'} not on this form yet.{photo}", pictures_left, form)


def _link(role: str, value: str, chat: bool = False) -> tuple[bool, str]:
    """(the field takes this link, what to tell the person). Chat never uploads a picture: it says to upload and assign it."""
    loads = (f"Upload the picture to Salesforce as an Asset File yourself (chat never uploads pictures), and allow guest users to access it, then "
             f"choose it in {brandimages.IMAGE_FIELDS[role]} on the Form Template's {brandimages.IMAGES_TAB} tab." if chat else
             "brand-kit loads the picture as a public Asset File once you say yes.")
    if role == "tile":
        return False, f"The tile image is a link, and Flow Tool Kit shows a tile only from an Asset File, so it was left off. {loads}"
    if len(value) > FIELD_LIMIT:
        return False, f"The {role} link is longer than the {FIELD_LIMIT} characters its field holds, so it was left off. {loads}"
    host = re.match(r"https://([^/?#]+)", value, re.I).group(1)
    return True, (f"The {role} is a link to {host}. Open the form as a guest: if the picture is missing, add https://{host} to Trusted URLs "
                  "in Setup for images, or " + ("upload the picture as a public Asset File yourself." if chat else "have brand-kit load it as a public Asset File.") +
                  (" The Form Banner Image URL formula field does not work with a link." if role == "banner" else ""))


WAYS_OUT = "Load them first (brand-kit), give an https:// link, or remove them from assets."
CHAT_WAYS_OUT = "Upload them to Salesforce as Asset Files yourself (chat never uploads pictures), give an https:// link, or remove them from assets."


class PicturesNotLoaded(BuildError):
    """A picture the plan names is not a public Asset File in the org (Claude Code; chat builds without it). `to_load`: each
    one a person can load or make public, as brandimages.upload_and_assign takes them (a name that means two files, or is not
    a name, is for the plan to correct)."""

    def __init__(self, message: str, to_load: list[dict]):
        super().__init__(message)
        self.to_load = to_load


def asset_read(org, soql: str, plan: dict, chat: bool = False) -> list[dict]:
    """A read of the org's Asset Files. One the org refuses stops, in words a person can act on: the form would come out without
    the plan's pictures and nobody would have said so."""
    try:
        return org.query(soql)
    except BuildError as said:
        if "more rows than one page" in str(said):  # chat: it was let in, and has the rest to read
            raise
        named = " and ".join(f"the {role} {asset_name(value)}" for role, value in planned_images(plan).items() if not is_link(value))
        raise BuildError(f"The org did not let its pictures (Asset Files) be read, so nobody can say that the form would show {named}, and nothing was written. "
                         f"{CHAT_WAYS_OUT if chat else WAYS_OUT} Or give this user access to Asset Files and run it again. What the org said: {said}") from None


def brand_images(plan: dict, org=None, rows: list | None = None, org_namespace: str | None = None, chat: bool = False) -> tuple[dict, dict, list]:
    """(the plan's assets with each image as the form must name it, what was found per image, warnings).

    Each Asset File is looked up and its own NamespacePrefix goes in front of its name. The prefix is never assumed, so one
    plan builds in an org with no namespace, in a namespaced one, and with a packaged image. An https:// link is used as
    given. Without an org (a dry run) `rows` are the ContentAsset rows a connector read; with neither, names stay as the plan
    has them and a warning says how to look them up. In chat a picture the org lacks, or does not show guests, is left off and
    the form is built without it (found[role]["left_off"]): chat never uploads pictures, and the report ends with the words to
    upload and assign it (to_upload, upload_words; issue 410). A picture that will not be on the form gets no warning in chat."""
    planned = planned_images(plan)
    assets = {k: v for k, v in (plan.get("assets") or {}).items() if k not in ROLES}
    found, warnings, problems, to_load = {}, [], [], []
    names = {role: asset_name(value) for role, value in planned.items() if not is_link(value)}
    bare = sorted({m.group(2) for m in map(SERVED_NAME.match, names.values()) if m})
    if org is not None:
        rows = asset_read(org, ASSET_QUERY.format(names=quoted(bare)), plan, chat) if bare else []
        if rows:
            org_namespace = asset_read(org, "SELECT NamespacePrefix FROM Organization", plan, chat)[0].get("NamespacePrefix")
    for role, value in planned.items():
        if is_link(value):
            taken, note = _link(role, value, chat)
            warnings.append(note)
            if taken:
                assets[role], found[role] = value, {"link": value}
            continue
        if rows is None:
            assets[role], found[role] = names[role], {"asset": names[role], "checked": False}
            continue
        row, why = find_asset(names[role], rows, org_namespace)
        if row is not None and row.get("IsVisibleByExternalUsers") is False:
            to_load.append({"role": role, "do": "public", "name": served_name(row)})
            row, why = None, f"{served_name(row)} is not public, so a guest sees no picture"
        elif row is None and why.endswith("is not an Asset File in this org"):  # not there at all; one named twice is not a load
            prefix, bare = SERVED_NAME.match(names[role]).groups()
            to_load.append({"role": role, "do": "upload", "name": bare, "served": names[role] if prefix or not org_namespace else f"{org_namespace}__{bare}",
                            "file": pathlib.PurePosixPath(str((plan.get("images") or {}).get(role) or "")).name or None})
        if row is None and chat and to_load and to_load[-1]["role"] == role:
            found[role] = {"left_off": to_load[-1]}  # built without it; the report says how to upload and assign it
            continue
        if row is None:
            problems.append(f"{role}: {why}")
            continue
        assets[role], found[role] = served_name(row), {"asset": served_name(row), "prefix": row.get("NamespacePrefix") or None}
    if problems:
        raise PicturesNotLoaded("Brand images not loaded as public Asset Files: " + "; ".join(problems) + ". " + (CHAT_WAYS_OUT if chat else WAYS_OUT),
                                [] if chat else to_load)
    if rows is None and names:
        warnings.append("The image names were not looked up, and a name without its prefix shows a broken picture. Read " +
                        ASSET_QUERY.format(names=quoted(bare)) + " and SELECT NamespacePrefix FROM Organization, save both as "
                        '{"assets": [<rows>], "namespace": <prefix or null>} and run again with --asset-rows <file>.')
    for role, state in pictures(plan).items():
        if state == "not built" and not chat:
            drawn = (plan.get("images") or {}).get(role) or "from your brand kit"  # a chat's canvas copies the kit's picture (images_from_kit)
            warnings.append(f"The design has a {role} ({drawn}) that the plan's assets do not name, so the form does not show it" +
                            (" and shows Flow Tool Kit's photo" if role == "banner" else "") +
                            f". Load the picture into this org with brand-kit (asked first; its name there goes in assets.{role}), or put an https:// link in assets.{role}.")
    return assets, found, warnings


def image_address(value: str) -> str:
    """How the banner and tile fields name an image: a link as it is, an Asset File by its address."""
    return value if is_link(value) else f"/file-asset/{asset_name(value)}"


def guest_status(site_url: str, value: str, opener=urllib.request.urlopen) -> int:
    """What a signed-out visitor gets for an image on a site: 200 when it shows, 0 when nothing answered. Aura and LWR sites
    serve an Asset File at <site>/sfsites/c/file-asset/<name>; an Aura site's address may end in /s or not."""
    url = value if is_link(value) else f"{site_url.rstrip('/')}/sfsites/c/file-asset/{asset_name(value)}"
    try:
        with opener(url, timeout=30) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)
    except OSError:
        return 0


NAME_LIMIT = 40  # a component name must still fit a custom metadata DeveloperName when it is converted later


def component_name(shape: str, logo_asset: str | None = None, title: str = "") -> str:
    """The org's header for a shape: HDR_Banner_Compact, HDR_Banner_Split. The same name for every template. With a logo on
    the banner itself (an org before the Logo fields), the logo's Asset File name is added: HDR_Banner_Compact_Riverside_Logo. With a
    `title` of its own (component_json), that title is, with a mark that keeps two of the same start apart: HDR_Banner_Compact_Garden_Camp_1a2b3c."""
    if shape not in SHAPES:
        raise ValueError(f"banner layout {shape!r} is not one of {', '.join(SHAPES)}")
    name = f"{FAMILY}_{shape.capitalize()}"
    if logo_asset:
        tag = ("Link_" + hashlib.sha1(logo_asset.encode()).hexdigest()[:8] if is_link(logo_asset)
               else re.sub(r"[^A-Za-z0-9]+", "_", logo_asset).strip("_"))
        name = f"{name}_{tag}"[:NAME_LIMIT].rstrip("_")
    if title:
        mark = hashlib.sha1(f"{logo_asset or ''}|{title}".encode()).hexdigest()[:6]
        words = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_")
        name = f"{f'{FAMILY}_{shape.capitalize()}_{words}'[:NAME_LIMIT - 7].rstrip('_')}_{mark}"
    return name


def as_typed(title: str) -> str:
    """A title in the banner's rich text, each character as the person typed it. Flow Tool Kit fills in every {{...}} it finds there before the text is shown, so its braces are
    written as the text shows them and not as it finds them."""
    return html.escape(title, quote=False).replace("{", "&#123;").replace("}", "&#125;")


def settings(shape: str, has_logo_fields: bool, brand_color_field: bool, logo: dict | None = None, title: str = "") -> dict:
    """The Banner__c settings: the packaged header's, with the layout changed. Without the Logo fields, `logo`
    ({"asset", "alt"}) goes in the Banner's own logo image setting instead."""
    out = {"layout": shape, "height": "small", "tags": "{{" + N + "Header_Tags__c}}", "title": f"<p>{as_typed(title)}</p>" if title else "<p>{{Name}}</p>",
           "subtitle": "<p>{{" + N + "Form_Template_Subtitle__c}}</p>", "image": "{{" + N + "Form_Banner_Image__c}}"}
    if has_logo_fields:
        out.update(logo="{{" + N + "Logo__c}}", logoAlt="{{" + N + "Logo_Alt_Text__c}}")
    elif logo and logo.get("asset"):
        out["logo" if is_link(logo["asset"]) else "logoAsset"] = logo["asset"]
        if logo.get("alt"):
            out["logoAlt"] = logo["alt"]
    if brand_color_field:
        out["backgroundColor"] = "{{" + BRAND_COLOR_FIELD + "}}"
    return out


def choice(plan: dict) -> dict:
    """Which header a plan takes, and the title of its own when the template's Name is not what a visitor reads (buildlist.own_title)."""
    template = plan.get("template") or {}
    banner = {**(template.get("banner") or {}), **(plan.get("banner") or {})}
    if plan.get("header") == "metadata" or template.get("FormQualifiedApiName_Header__c"):
        return {"mode": "named", "name": template.get("FormQualifiedApiName_Header__c"), "banner": banner}
    stages = template.get("Stages_Mode__c")
    if stages is None and plan.get("form_type"):
        stages = plan["form_type"] == "long"
    shape = shape_of(banner, len(plan.get("pages") or []), stages)
    title = buildlist.own_title({**plan, "template": {**template, "banner": banner}})
    return {"mode": "packaged" if shape == "overlay" else "created", "shape": shape, "banner": banner, **({"title": title} if title else {})}


def name_shows(form: str, head: dict) -> list[str]:
    """Said where Claude Code's build cannot give the form a header of its own: a Flow Tool Kit before 5.3 has no way to, and every shared one shows the template's Name (issue 776).
    Chat's build has its own words for it (ownheader.py)."""
    return [f"The banner shows the form's saved name, {form}: this org's Flow Tool Kit cannot create a header that says {head['title']}. Upgrade it and rebuild."] if head.get("title") else []


def component_json(shape: str, has_logo_fields: bool = True, brand_color_field: bool = False, logo: dict | None = None, title: str = "") -> tuple[str, dict]:
    """A header record component: one Banner section on Form Template, filed under Headers. `logo` only on an org without
    the Logo fields: the logo then sits on this header, named after it. `title`: the words a visitor reads where the template's Name is
    not them (its name was taken in the org, so a number stands after it, issue 776): this form's own header then."""
    banner_logo = None if has_logo_fields or not (logo or {}).get("asset") else logo
    name = component_name(shape, banner_logo["asset"] if banner_logo else None, title)
    root = formchoices.build_component({
        "name": name, "label": f"Header ({shape.capitalize()} Banner)" if not title else f"Header: {title}"[:80], "object": N + "Form_Template__c", "category": "Template(s)",
        "description": (f"Banner header in the {shape.capitalize()} layout, " + ("for one form, whose title it holds: the template's own name has a number "
                        "after it. It also shows the template's subtitle," if title else "shared by every Form Template that uses it. It shows the "
                        "template's name, subtitle,") + " Header Tags, banner image and logo ("
                        + (f"{banner_logo['asset']}, set on this header" if banner_logo else "the template's Logo Override, else the org default logo")
                        + "), filled with the brand color. Change a form's words on its Form Template, not here."),
        "folder": FOLDER, "tags": "Header, Banner, Shared component",
        "sections": [{"type": "banner", "title": f"{shape.capitalize()} banner",
                      "settings": {"showHeader__c": False,
                                   "Banner__c": json.dumps(settings(shape, has_logo_fields, brand_color_field, banner_logo, title))}}]})
    return name, root


def _text(markup: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", markup)).strip()


def template_fields(banner: dict, template: dict, assets: dict | None) -> dict:
    """What the header shows that lives on the Form Template (unprefixed keys): subtitle, tags and the banner image.

    The title is the template Name, or the header's own (component_json). Explicit template keys win. The banner image is the plan's banner asset, or the
    package's photo when the plan has none (the design draws that photo too); `banner.image: false` leaves it empty, so
    the banner fills with the brand color. `assets` comes from brand_images, so a name already carries its own prefix."""
    fields = {}
    subtitle = banner.get("subtitle")
    if subtitle and "Form_Template_Subtitle__c" not in template:
        fields["Form_Template_Subtitle__c"] = _text(subtitle) if subtitle.lstrip().startswith("<") else subtitle
    tags = banner.get("tags")
    if tags and "Header_Tags__c" not in template:
        fields["Header_Tags__c"] = tags if isinstance(tags, str) else "; ".join(tags)
    if "Form_Banner_Image__c" not in template and banner.get("image") is not False:
        fields["Form_Banner_Image__c"] = image_address((assets or {}).get("banner") or N + PACKAGED_PHOTO)
    return fields


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check that a signed-out visitor can load the form's images on a site")
    parser.add_argument("site", help="the site's address, for example https://example.my.site.com/apply")
    parser.add_argument("images", nargs="+", help="each image as the build report's brand_images names it, or a link")
    args = parser.parse_args(argv)
    results = {value: guest_status(args.site, value) for value in args.images}
    for value, status in results.items():
        print(f"{status} {value}" + ("" if status == 200 else " (a guest sees no picture)"))
    return 0 if all(status == 200 for status in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
