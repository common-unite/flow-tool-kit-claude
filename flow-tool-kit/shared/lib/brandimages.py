"""Which Asset File each of a brand kit's pictures is in one org, from flow-tool-kit.json.

The kit (an artifact in the person's Claude organization) holds the picture and what it is for. Its name differs in every org,
so the names are kept per org: ``orgs.<org Id>.brand_kit.images.<kit slug>``, a name by role (``logo``, ``banner``,
``photos/harvest``). ftk-start's ftk_config.py writes them after a load; the skills that name a picture read them here.
Chat never uploads a picture: upload_and_assign words the steps for the person to upload it and assign it on the Form Template.
Standard library only.
"""
import json
import pathlib
import re

ASSET = re.compile(r"(?:[A-Za-z][A-Za-z0-9_]{0,14}__)?[A-Za-z][A-Za-z0-9_]{0,79}")  # an Asset File's name, with its own prefix when it has one


def load_config(path):
    """flow-tool-kit.json, or nothing known when there is none or it cannot be read."""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def org_entry(config, org_id=None):
    """flow-tool-kit.json's entry for one org: the one for this Id (15 or 18 characters), else, only when no Id is given, the
    config's only org. An Id the config does not hold gets {}: one org's answers (edition, audiences, name prefix, catalog,
    brand kit) are never another's."""
    orgs = config.get("orgs") if isinstance(config, dict) else None
    orgs = orgs if isinstance(orgs, dict) else {}
    if org_id:
        entry = next((e for key, e in orgs.items() if str(key)[:15] == str(org_id)[:15]), None)
    else:
        entry = next(iter(orgs.values())) if len(orgs) == 1 else None
    return entry if isinstance(entry, dict) else {}


def names_in_org(config, slug, org_id=None):
    """{role: Asset File name} for the kit in this org. No org Id: the config's only org. Two orgs and no Id: none, never a guess."""
    names = ((org_entry(config, org_id).get("brand_kit") or {}).get("images") or {}).get(slug) or {}
    return {role: name for role, name in names.items() if isinstance(name, str) and ASSET.fullmatch(name)}


# Chat never uploads a picture (issue 410): the person uploads it to Salesforce as an Asset File and assigns it on the Form
# Template's Form Images tab. One wording, said the same by build-template's chat build and brand-kit's save in chat.
ROLE_WORDS = {"logo": "logo", "logoAlternate": "logo, alternate", "favicon": "favicon", "banner": "banner", "tile": "tile"}
IMAGES_TAB = "Form Images"  # the Form Template record page's tab with the image pickers
IMAGE_FIELDS = {"logo": "Logo Override", "banner": "Banner/Header Image", "tile": "Form Tile Image"}  # each picker's label on it


def suggested_name(words, role):
    """An Asset File name for a picture nothing names yet: the words (a form's name) and the role, letters, digits and single
    underscores, starting with a letter, at most 80 characters."""
    parts = re.findall(r"[A-Za-z0-9]+", f"{words or ''} {ROLE_WORDS.get(role, role.split('/')[-1])}")
    name = "_".join(part[:1].upper() + part[1:] for part in parts) or "Form_Picture"
    name = name if name[0].isalpha() else f"Form_{name}"
    return name[:80].rstrip("_")


def picture_step(n, pic):
    """One picture's step by hand: its file and the exact name, or, for one the org has, only what it lacks."""
    one = f"The {ROLE_WORDS.get(pic['role'], pic['role'])}"
    served = pic.get("served") or pic["name"]
    also = f" (the org serves it as `{served}`)" if served != pic["name"] else ""
    if pic["do"] == "upload":
        return (f"{n}. {one}" + (f", the file `{pic['file']}`" if pic.get("file") else "") + ": in Salesforce open Files, then Libraries, "
                f"then Asset Library, and upload it there. Open it, choose Make Asset File if it is not one yet, name it `{pic['name']}` "
                f"exactly{also}, " + (f"label it \"{pic['label']}\", " if pic.get("label") else "") + "and allow guest users to access it. Save.")
    if pic["do"] == "public":
        return f"{n}. {one} is in the org already as `{pic['name']}`{also}: open it in Files, Asset Library, and allow guest users to access it. Save."
    return f"{n}. {one} is in the org already as `{pic['name']}`{also}: open it in Files and add it to the Asset Library library."


def assign_line(roles, form=None):
    """Where each picture goes on the Form Template's Form Images tab, by the label of its picker there; None when none of
    them goes on a form (a favicon, an alternate logo, a photo)."""
    pairs = [f"the {ROLE_WORDS[role]} in {IMAGE_FIELDS[role]}" for role in IMAGE_FIELDS if role in roles]
    if not pairs:
        return None
    where = f"the {form} Form Template" if form else "the Form Template of each form that shows them"
    return f"Then open {where}, its {IMAGES_TAB} tab, and choose " + (", ".join(pairs[:-1]) + " and " + pairs[-1] if len(pairs) > 1 else pairs[0]) + "."


def upload_and_assign(opening, pictures, form=None, then=None):
    """The words chat says for pictures that are not in the org as public Asset Files: `opening` (what happened), that chat
    never uploads pictures, the steps by hand, each picture with its file and the exact name, then where to assign each on the
    Form Template's Form Images tab, and `then`. `pictures`: [{"role", "do": "upload", "public" or "library", "name", "served"
    (the name the org serves, when it differs), "file", "label"}], the last two when known. `form`: the form's name, when the
    words are about one form. None when no picture is left."""
    if not pictures:
        return None
    them = "it" if len(pictures) == 1 else "them"
    on_forms = any(pic["role"] in IMAGE_FIELDS for pic in pictures)
    lines = [f"{opening} Chat never uploads pictures: upload {them} to Salesforce as Asset Files yourself" +
             (f", then assign {them} on the Form Template's {IMAGES_TAB} tab." if on_forms else ".") + " Use each name exactly as written:"]
    lines += [picture_step(n, pic) for n, pic in enumerate(pictures, 1)]
    assign = assign_line({pic["role"] for pic in pictures}, form)
    lines += [assign] if assign else []
    if then:
        lines += ["", then]
    return "\n".join(lines)
