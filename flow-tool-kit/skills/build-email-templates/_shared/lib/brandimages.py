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


def names_in_org(config, slug, org_id=None):
    """{role: Asset File name} for the kit in this org. No org Id: the config's only org. Two orgs and no Id: none, never a guess."""
    orgs = config.get("orgs") or {}
    if org_id:
        org = next((entry for key, entry in orgs.items() if key[:15] == org_id[:15]), None)
    else:
        org = next(iter(orgs.values())) if len(orgs) == 1 else None
    names = (((org or {}).get("brand_kit") or {}).get("images") or {}).get(slug) or {}
    return {role: name for role, name in names.items() if isinstance(name, str) and ASSET.fullmatch(name)}
