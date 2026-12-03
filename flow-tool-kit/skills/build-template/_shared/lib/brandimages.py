"""Which Asset File each of a brand kit's pictures is in one org, from flow-tool-kit.json.

The kit (an artifact in the person's Claude organization) holds the picture and what it is for. Its name differs in every org,
so the names are kept per org: ``orgs.<org Id>.brand_kit.images.<kit slug>``, a name by role (``logo``, ``banner``,
``photos/harvest``). ftk-start's ftk_config.py writes them after a load; the skills that name a picture read them here.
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


# The ways to load pictures when chat could not, said the same by brand-kit's save and build-template's picture check
ROLE_WORDS = {"logo": "logo", "logoAlternate": "logo, alternate", "favicon": "favicon", "banner": "banner", "tile": "tile"}


def ways(what, chrome, steps):
    """The ways to load pictures, lettered, the first recommended, always in this order: Claude in Chrome (only when this chat has
    it), Claude Code (the same step with the Salesforce CLI), by hand. `steps`: where the person finds the steps for Chrome or a hand."""
    said = ([f"Claude in Chrome loads them in Salesforce while you watch: it follows {steps} in your browser, signed in as you."] if chrome else []) + [
        f"Claude Code loads them with the Salesforce CLI: open Claude Code on your computer and ask it to load {what} into this org (the same step, "
        "run there).", f"You load them by hand in Salesforce, a few minutes a picture: {steps}."]
    return [f"{'ABC'[i]}. {way}" + (" (recommended)" if i == 0 else "") for i, way in enumerate(said)]


def load_offer(opening, pictures, what, chrome=False, then=None):
    """The words for a chat whose pictures are not loaded into the org: `opening` (what happened), then the ways to load them in
    this order: Claude in Chrome (only when this chat has it), Claude Code (the same step with the Salesforce CLI), by hand; then
    the steps for Chrome or a person, each picture with its file and the exact name the forms and emails look for, and `then`.
    `pictures`: [{"role", "do": "upload", "public" or "library", "name", "served" (the name the org serves, when it differs),
    "file", "label"}], the last two when known. `what`: the pictures as the Claude Code way names them. None when none is left."""
    steps = []
    for n, pic in enumerate(pictures, 1):
        one = f"The {ROLE_WORDS.get(pic['role'], pic['role'])}"
        served = pic.get("served") or pic["name"]
        also = f" (the org serves it as `{served}`)" if served != pic["name"] else ""
        if pic["do"] == "upload":
            steps.append(f"{n}. {one}" + (f", the file `{pic['file']}`" if pic.get("file") else "") + ": in Salesforce open Files, then "
                         f"Libraries, then Asset Library, and upload it there. Open it, choose Make Asset File if it is not one yet, name it "
                         f"`{pic['name']}` exactly{also}, " + (f"label it \"{pic['label']}\", " if pic.get("label") else "")
                         + "and allow guest users to access it. Save.")
        elif pic["do"] == "public":
            steps.append(f"{n}. {one} is in the org already as `{pic['name']}`{also}: open it in Files, Asset Library, and allow guest users "
                         "to access it. Save.")
        else:
            steps.append(f"{n}. {one} is in the org already as `{pic['name']}`{also}: open it in Files and add it to the Asset Library library.")
    if not steps:
        return None
    lines = [f"{opening} You can load them one of these ways:"] + ways(what, chrome, "the steps below")
    lines += ["", "The steps, for Claude in Chrome or by hand (each name exactly as written: the forms and emails look for it):" if chrome
              else "The steps, by hand (each name exactly as written: the forms and emails look for it):"]
    lines += steps
    if then:
        lines += ["", then]
    return "\n".join(lines)
