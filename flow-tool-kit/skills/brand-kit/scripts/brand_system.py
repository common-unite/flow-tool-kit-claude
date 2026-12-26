#!/usr/bin/env python3
"""The brand kit: the org's "<Org> brand" design system, its colors, fonts and pictures as a Design System artifact that
builds on FlowToolKit Forms, with brand-kit.json inside at project/brand-kit.json, the file every skill reads. One per org,
found by its title; published when the person confirms the kit; refreshed only when they ask; their edits on its page are kept
by every refresh (references/brand-design-system.md). No other artifact is made for a kit.

    python3 brand_system.py title "<Org>"                                   # the title and namespace
    python3 brand_system.py find --artifacts list.json --org "<Org>"        # use, create (from an older kit page) or ask
    python3 brand_system.py build [_brand/<slug>] --out <dir> --org "<Org>" [--org-id <Id>] [--system <dir>]
                                  [--image <slot>=<file> ...] [--font "<Family>=<file>"]
    python3 brand_system.py finish <dir> --blobs blobs.json [--system <dir>]
    python3 brand_system.py link-canvas <canvas.json> --system <dir> [--url <link>]
    python3 brand_system.py plan-style --system <dir> [--plan-dir _forms/<slug>] [--config flow-tool-kit.json] [--org <org Id>]
                                       [--url <the system's link>]

--system is the system as it is now, read from its artifact (project/design-system.json, tokens.json, README.md, brand.json
and brand-kit.json): with it, build is a refresh that writes only what changed and keeps the person's edits. Without a brand
folder, build adds only the --image pictures (an upload in a form chat) and leaves the tokens as they are. A brand folder's
kit is built only when the confirm step wrote it on the person's yes (or kit_artifact.py read it from a published kit).

Slots: logo, logo-alternate, favicon, header, banner/<purpose> (form, program, thank-you, email-header, or any other) and
photo/<name>. build writes <dir>/publish.json: `upload` (pictures, each published as an asset of the system), `write`
(files), then `last`: finish fills in each upload's blob and writes brand.json and the index, the last call.

Every picture is 1 MB or smaller before it is uploaded (issue 492, Q63: "we don't ever show an image that's more than one
megabyte"): build shrinks a larger PNG or JPEG through the shared step (../../shared/lib/canvasimages.py, with Pillow) and refuses
an SVG over 1 MB. A canvas that shows the kit's pictures copies them from the system with copy_asset, all in one call: the
Design type's SKILL.md, step 4, "copy_from, or asset: true with from_url and asset_ids"; never the kit's own blob url or the
website's address, which a canvas does not load. plan-style --url writes them into the plan as images_from_kit.
Python 3 standard library, and Pillow when a picture is over 1 MB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import brand_assets  # noqa: E402
import brandimages  # noqa: E402
import brandvalues  # noqa: E402
import kitroute  # noqa: E402
import canvasimages  # noqa: E402  every picture 1 MB or smaller (issue 492)
import brandkit  # noqa: E402
import picturecheck  # noqa: E402
import siblings  # noqa: E402

DS, TOKENS, CSS, README, BRAND, KIT = ("project/design-system.json", "project/tokens.json", "project/tokens.css",
                                       "project/README.md", "project/brand.json", "project/brand-kit.json")
FORMS_TITLE, FORMS_NAMESPACE = "FlowToolKit Forms", "ftk"
ADDED_BY = "brand-kit brand system"
END = "<!-- end of the brand notes: a refresh rewrites only what is above this line, and only when nobody edited it -->"
TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml"}  # the ones the Flow Tool Kit image picker lists
GROUPS = {"Logos": "m", "Header": "l", "Banners": "l", "Photos": "m"}
FIXED = {"logo": ("Logos", "logo", "Default logo", "every form header, email and site page, on a light ground"),
         "logo-alternate": ("Logos", "logo-alternate", "Alternate logo", "a dark or brand-color ground, or where the default does not fit"),
         "favicon": ("Logos", "favicon", "Favicon", "the browser tab of a site page"),
         "header": ("Header", "header", "Default header", "the image across the top of every form (cropped 3:1)")}
PURPOSES = {"form": ("Default form banner", "the full-size banner a form page or its cover shows"),
            "program": ("Program or campaign banner", "the form for one program or campaign"),
            "thank-you": ("Thank-you page image", "the confirmation page after a person submits"),
            "email-header": ("Email header", "the top of confirmation and notice emails")}
KIT_SLOTS = {"logo": "logo", "logoAlternate": "logo-alternate", "favicon": "favicon", "banner": "banner/form", "tile": "photo/tile"}
KIT_DEFAULTS = {"logo": ("logo", "file"), "logo-alternate": ("logoAlternate", "file"), "favicon": ("favicon", "file"),
                "header": ("banner", "canvas"), "banner/form": ("banner", "file"), "photo/tile": ("tile", "file")}
SLOT = re.compile(r"(logo|logo-alternate|favicon|header|(?:banner|photo)/[a-z0-9][a-z0-9-]{0,39})")
# The brand onto the FlowToolKit Forms token names (only tokens a Form Theme or Form Style field sets), so the Forms components
# draw in the brand; the last three are the brand's own, which no Forms component reads.
COLORS = (("brand", "primary", "Buttons, links, selected choices: the Form Theme brand color. 4.5:1 on white."),
          ("heading", "heading", "Header titles and subtitles: the Form Theme heading color."),
          ("accent", "accent", "Brand only: highlights and dividers."),
          ("page-background", "background", "Brand only: behind the form and around emails."))
HEADER_STYLES = (("header-title", "20px", 1, 400, None, "Classic, Classic Spread and Card titles, in the brand's heading font."),
                 ("stacked-title", "44px", 1.08, 600, "-0.015em", "Stacked header title, in the brand's heading font."))


class Stop(Exception):
    """A reason to stop, said as it is; code 3 is another org's system."""

    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(path, default=None):
    p = pathlib.Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default


def dump(path: pathlib.Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def sha(data) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()).hexdigest()


# ---- naming and finding ------------------------------------------------------------------------------------------------

def title_for(org: str, kit: dict | None = None) -> str:
    """"<Org> brand"; a design kept for one form or program only is "<Org> <design> design" (brandkit.title)."""
    if kit and kit.get("design") and kit.get("brandName"):
        return brandkit.title(kit)
    return f"{(org or '').strip() or 'Your org'} brand"


def namespace(org: str) -> str:
    """The org's initials plus B (Riverside Community Garden: RCGB), never the org's component library's (RCG), so the two
    never share a canvas folder. The initials are the library's own rule."""
    letters = "".join(w[0] for w in re.findall(r"[A-Za-z0-9]+", org or "")).upper()[:6]
    letters = letters if letters and letters[0].isalpha() else "ORG" + letters
    return letters + "B"


def find(artifacts, org: str) -> dict:
    """Find-or-create by title: the one artifact titled exactly "<Org> brand" is used, none is made, several are asked about.
    With none, an older "<Org> brand kit" page is named as the source to read (`source`): it is never updated or published."""
    rows = artifacts.get("artifacts") if isinstance(artifacts, dict) else artifacts
    title = title_for(org)
    titled = lambda t: [a for a in rows or [] if isinstance(a, dict) and (a.get("title") or "").strip() == t]
    hits = titled(title)
    if not hits:
        made = {"action": "create", "title": title, "namespace": namespace(org)}
        old = [{k: a.get(k) for k in ("title", "url", "updated_at") if a.get(k)} for a in titled(title + " kit")]
        if old:
            made["source"] = old if len(old) > 1 else old[0]
            made["next"] = ("An older kit page: read its brand-kit.json by its path (and its pictures, images/), run kit_artifact.py "
                            "read on it, then build from that brand folder. Never update or publish the old page." if len(old) == 1 else
                            "Several older kit pages: ask which is the source, by title and last change.")
        return made
    if len(hits) == 1:
        return {"action": "use", "title": title, "url": hits[0].get("url") or hits[0].get("link") or hits[0].get("id")}
    return {"action": "ask", "title": title, "candidates": [{k: a.get(k) for k in ("title", "url", "updated_at") if a.get(k)} for a in hits]}


def read_system(folder) -> dict:
    """The system as it is now, from a folder holding project/ or being it."""
    if not folder:
        return {"index": None, "tokens": None, "readme": None, "brand": None, "kit": None}
    base = pathlib.Path(folder)
    base = base.parent if base.name == "project" else base
    readme = base / README
    return {"index": load(base / DS), "tokens": load(base / TOKENS), "brand": load(base / BRAND), "kit": load(base / KIT), "base": base,
            "readme": readme.read_text(encoding="utf-8") if readme.is_file() else None}


def check_org(system: dict, org_id: str | None) -> None:
    held = ((system.get("brand") or {}).get("org") or (system.get("index") or {}).get("org") or {}).get("id")
    if org_id and held and str(held)[:15] != str(org_id)[:15]:
        raise Stop(f"This brand system is org {held}'s, not {org_id}'s: find this org's own, or make one.", 3)


# ---- tokens ------------------------------------------------------------------------------------------------------------

def stack(fonts: dict, role: str) -> str | None:
    full, name = fonts.get(role + "Stack"), fonts.get(role)
    return full or (brandkit.font_stack(name) if name else None)


def tokens_from_kit(kit: dict, title: str) -> dict:
    colors, fonts, style = (kit.get(k) or {} for k in ("colors", "fonts", "style"))
    color = [{"name": n, "value": colors[k], "usage": u} for n, k, u in COLORS if colors.get(k)]
    if colors.get("primary"):
        color.insert(1, {"name": "on-brand", "value": "#ffffff", "usage": "Text and check marks on the brand color."})
    families = {k: v for k, v in (("sans", stack(fonts, "body")), ("heading", stack(fonts, "heading"))) if v}
    out = {"name": title, "version": int(kit.get("version") or 1), "color": {"themes": [{"id": "light", "name": "Light"}], "tokens": color},
           "type": {"fonts": [], "families": families, "groups": []}}
    weight = style.get("headingWeight")
    if "heading" in families or weight:
        out["type"]["groups"].append({"name": "Section headers", "family": "heading" if "heading" in families else "sans", "styles": [
            {"name": n, "fontSize": size, "lineHeight": lh, "fontWeight": int(weight) if str(weight or "").isdigit() else w, "usage": u,
             **({"letterSpacing": ls} if ls else {})} for n, size, lh, w, ls, u in HEADER_STYLES]})
    radius = [{"name": "radius-medium", "value": style["cornerRadius"], "usage": "Fields and cards: the Form Style corner radius."}] if style.get("cornerRadius") else []
    if style.get("buttonRadius"):
        radius.append({"name": "button-radius", "value": style["buttonRadius"], "usage": "Brand only: button corners (the Form Style Button Radius)."})
    if radius:
        out["radius"] = {"tokens": radius}
    return out


def flat(tokens: dict | None) -> dict:
    """Every entry by a key the merge compares: family:name for tokens, font:<family> for a stack, style:<group>/<name>."""
    out = {}
    for fam, body in (tokens or {}).items():
        if fam == "type" and isinstance(body, dict):
            for name, value in (body.get("families") or {}).items():
                out[f"font:{name}"] = value
            for group in body.get("groups") or []:
                for s in group.get("styles") or []:
                    out[f"style:{group.get('name')}/{s.get('name')}"] = {**s, "_family": group.get("family")}
            for f in body.get("fonts") or []:
                out[f"file:{f.get('family')}/{f.get('weight')}"] = f
        elif isinstance(body, dict) and isinstance(body.get("tokens"), list):
            for t in body["tokens"]:
                out[f"{fam}:{t.get('name')}"] = t
    return out


def merge(new: dict | None, base: dict | None, cur: dict | None, was: dict | None = None) -> tuple[dict, list]:
    """The tokens to publish. `was`: the saved kit's tokens, its page's edits in it, which the draft was compared with, so an entry of
    `new` that differs from it is a change the draft listed, and is what is published. Any other entry stays as the system holds it
    (`cur`); one nobody edited since the last refresh wrote it (`base`) takes this version's wording."""
    n, b, c, w = flat(new), flat(base), flat(cur), flat(was)
    kept, out = [], {}
    for key in list(c) + [k for k in n if k not in c]:
        if key.startswith("file:"):  # a font file the person gave stays
            out[key] = n.get(key, c.get(key))
        elif key in n and n[key] != w.get(key):
            there = key in c and isinstance(n[key], dict) and isinstance(w.get(key), dict)
            out[key] = {**c[key], **{f: v for f, v in n[key].items() if v != w[key].get(f)}} if there else n[key]
        elif key in n and key not in c:
            if key in b:
                kept.append(key + " (deleted on the page)")
            else:
                out[key] = n[key]
        elif key in n:
            out[key] = n[key] if c[key] == b.get(key) else c[key]
            if out[key] != n[key]:
                kept.append(key)
        elif key not in w and c[key] != b.get(key):
            out[key] = c[key]  # one the person added
    result = unflat(out, cur or new or {})
    for key in ("name", "version"):
        if cur and key in (new or {}) and cur.get(key) == (base or {}).get(key):
            result[key] = new[key]
    return result, kept


# ---- the page as it is now ----------------------------------------------------------------------------------------------

def page_kit(system: dict) -> tuple[dict, dict]:
    """(the kit as its page shows it now, {"colors.primary": the saved kit's value, ...} for each value changed there since). A value of
    the page a kit cannot hold is left out."""
    brand = system["brand"] or {}
    kit = json.loads(json.dumps(system["kit"] or brand.get("kit") or {}))
    kit.pop("digest", None)
    edits = {}
    page, said = flat(system["tokens"]), flat(tokens_from_kit(kit, ""))
    value = lambda entry, field: entry.get(field) if isinstance(entry, dict) else entry
    places = [(f"color:{name}", "value", "colors", key) for name, key, _ in COLORS]
    places += [("font:sans", None, "fonts", "body"), ("font:heading", None, "fonts", "heading"), ("radius:radius-medium", "value", "style", "cornerRadius"),
               ("radius:button-radius", "value", "style", "buttonRadius"), ("style:Section headers/header-title", "fontWeight", "style", "headingWeight")]
    for entry, field, group, key in places:
        now_, was = value(page.get(entry), field), value(said.get(entry), field)
        if now_ is None or str(now_).lower() == str(was).lower():
            continue
        changed = {key + "Stack": now_, key: str(now_).split(",")[0].strip().strip("'\"")} if group == "fonts" else {key: str(now_)}
        trial = {**kit, group: {**(kit.get(group) or {}), **changed}}
        if brandvalues.problems(trial):
            continue
        edits.update({f"{group}.{k}": (kit.get(group) or {}).get(k) for k, v in changed.items() if (kit.get(group) or {}).get(k) != v})
        kit = trial
    for role, entry in (kit.get("images") or {}).items():
        state = page_pictures(system).get(slot_of(role))
        if state in ("gone", "replaced"):
            edits[f"images.{role}"] = state
            for key in ("file", "md5") if state == "gone" else ("md5",):
                entry.pop(key, None)
    return kit, edits


def slot_of(role: str) -> str:
    return KIT_SLOTS.get(role) or "photo/" + role.split("/", 1)[-1]


def role_of(slot: str, kit: dict) -> str | None:
    """The kit's own picture a slot is for: one the draft lists. None for a purpose of the design system (a thank-you image)."""
    return next((r for r in (*KIT_SLOTS, *(kit.get("images") or {})) if slot_of(r) == slot), None)


def page_pictures(system: dict) -> dict:
    """{slot: "gone", "replaced" or "same"} for each picture the last refresh wrote."""
    records = {f"assets/{g}/{f.get('name')}": f for g, body in ((system["index"] or {}).get("assetGroups") or {}).items() for f in (body.get("files") or {}).values()}
    out = {}
    for path, a in ((system["brand"] or {}).get("assets") or {}).items() if system["index"] is not None else ():
        out[a["slot"]] = "gone" if path not in records else "replaced" if records[path].get("blob") != a.get("blob") else "same"
    return out


def page_mark(folder) -> str:
    """The mark of the system's files as they were read: a draft is good for this reading of the page."""
    base = read_system(folder)["base"]
    return sha({name: hashlib.sha256((base / name).read_bytes()).hexdigest() for name in (DS, TOKENS, README, BRAND, KIT) if (base / name).is_file()})


def unflat(entries: dict, shape: dict) -> dict:
    result = {k: v for k, v in shape.items() if not isinstance(v, dict)}
    groups, fams = {}, {}
    for key, value in entries.items():
        kind, name = key.split(":", 1)
        if kind == "font":
            result.setdefault("type", {}).setdefault("families", {})[name] = value
        elif kind == "style":
            group = name.split("/", 1)[0]
            groups.setdefault(group, {"name": group, "family": value.get("_family"), "styles": []})["styles"].append(
                {k: v for k, v in value.items() if k != "_family"})
        elif kind == "file":
            result.setdefault("type", {}).setdefault("fonts", []).append(value)
        else:
            fams.setdefault(kind, []).append(value)
    for fam, rows in fams.items():
        result[fam] = {**{k: v for k, v in (shape.get(fam) or {}).items() if k != "tokens"}, "tokens": rows}
    if "color" in result:
        result["color"].setdefault("themes", [{"id": "light", "name": "Light"}])
    kind_type = result.setdefault("type", {})
    kind_type.setdefault("fonts", [])
    kind_type.setdefault("families", {})
    kind_type["groups"] = list(groups.values())
    return result


def tokens_css(tokens: dict, title: str) -> str:
    """tokens.css as the plugin's Forms copy writes it (tools/build_kits.py): each token a :root property, each family
    --font-<family>, each text style a class."""
    lines = [f"/* {title}, generated from tokens.json */", ":root {"]
    for fam in ("color", "spacing", "radius", "sizing", "shadow"):
        lines += [f"  --{t['name']}: {t['value']};" for t in (tokens.get(fam) or {}).get("tokens") or [] if t.get("name") and t.get("value") is not None]
    families = (tokens.get("type") or {}).get("families") or {}
    lines += [f"  --font-{name}: {value};" for name, value in families.items()]
    lines.append("}")
    for group in (tokens.get("type") or {}).get("groups") or []:
        for s in group.get("styles") or []:
            decls = [f"font-family: var(--font-{group['family']});"] if group.get("family") in families else []
            for key, prop in (("fontSize", "font-size"), ("lineHeight", "line-height"), ("fontWeight", "font-weight"), ("letterSpacing", "letter-spacing")):
                if s.get(key) is not None:
                    decls.append(f"{prop}: {s[key]};")
            lines.append(".%s {\n  %s\n}" % (s["name"], "\n  ".join(decls)))
    for f in (tokens.get("type") or {}).get("fonts") or []:
        ext = os.path.splitext(f.get("file") or "")[1].lower().lstrip(".")
        lines.append('@font-face {\n  font-family: "%s";\n  src: url("%s") format("%s");\n  font-weight: %s;\n}'
                     % (f.get("family"), f.get("file"), {"ttf": "truetype", "otf": "opentype"}.get(ext, ext), f.get("weight") or "400"))
    return "\n".join(lines) + "\n"


# ---- pictures ----------------------------------------------------------------------------------------------------------

def slot_place(slot: str, ext: str) -> tuple[str, str]:
    """(group, name below the group folder) for a slot."""
    if slot in FIXED:
        return FIXED[slot][0], FIXED[slot][1] + ext
    kind, name = slot.split("/", 1)
    return ("Banners", f"{name}/{name}{ext}") if kind == "banner" else ("Photos", name + ext)


def slot_words(slot: str, label: str | None = None) -> tuple[str, str]:
    if slot in FIXED:
        return FIXED[slot][2], FIXED[slot][3]
    kind, name = slot.split("/", 1)
    if kind == "banner":
        return PURPOSES.get(name) or (f"{name.replace('-', ' ').capitalize()} banner", f"the {name.replace('-', ' ')} it is named for")
    return f"Site photo: {label or name.replace('-', ' ')}", "a tile, a card or a banner when no banner fits"


def kit_file(kit_dir: pathlib.Path, kit: dict, role: str, which: str = "file"):
    """One kit picture's file: brand_assets.py's download (or its 3:1 canvas copy), else the file beside brand-kit.json."""
    entry = (load(kit_dir / "assets" / "manifest.json", {}) or {}).get(role) or {}
    for rel in (entry.get(which), entry.get("file")):
        if rel and (kit_dir / "assets" / rel).is_file():
            return (kit_dir / "assets" / rel).resolve()
    rel = ((kit.get("images") or {}).get(role) or {}).get("file")
    return (kit_dir / rel) if rel and (kit_dir / rel).is_file() else None


def kit_sources(kit_dir: pathlib.Path | None, kit: dict) -> dict:
    """{slot: file} for the kit's own pictures, each in its default slot."""
    if not kit_dir:
        return {}
    roles = set(kit.get("images") or {})  # never a picture an earlier kit left in the folder
    out = {slot: kit_file(kit_dir, kit, role, which) for slot, (role, which) in KIT_DEFAULTS.items() if role in roles}
    out.update({"photo/" + r.split("/", 1)[1]: kit_file(kit_dir, kit, r) for r in roles if r.startswith("photos/")})
    return {slot: path for slot, path in out.items() if path}


def given_sources(pairs: list, kit_dir, kit: dict) -> dict:
    """--image slot=src: src is a picture of the kit by its role (banner, photos/harvest-day) or a file (an upload)."""
    out = {}
    for pair in pairs:
        slot, _, src = pair.partition("=")
        if not SLOT.fullmatch(slot):
            raise Stop(f"{slot}: not a slot (logo, logo-alternate, favicon, header, banner/<purpose>, photo/<name>; lowercase, hyphens).")
        path = kit_file(kit_dir, kit, src) if kit_dir else None
        path = path or pathlib.Path(src)
        if not path.is_file():
            raise Stop(f"{slot}: {src} is neither a picture of the brand kit nor a file here.")
        out[slot] = path
    return out


# ---- build -------------------------------------------------------------------------------------------------------------

def readme_text(title: str, org: str, assets: dict, tokens: dict, labels: dict) -> str:
    rows, missing = [], []
    order = ["logo", "logo-alternate", "favicon", "header"] + [f"banner/{p}" for p in PURPOSES]
    slots = {a["slot"]: path for path, a in assets.items() if not a.get("gone")}
    for slot in order + sorted(s for s in slots if s not in order):
        what, use = slot_words(slot, labels.get(slot))
        if slot in slots:
            rows.append(f"| {what} | `{slots[slot]}` | {use} |")
        elif slot in order:
            missing.append(what)
    colors = [f"| `{t['name']}` | {t['value']} | {t.get('usage', '')} |" for t in (tokens.get("color") or {}).get("tokens") or []]
    fams = [f"| `--font-{k}` | {v} | {'Body text and fields' if k == 'sans' else 'Headings'} |" for k, v in ((tokens.get("type") or {}).get("families") or {}).items()]
    lines = [f"# {title}", "",
             f"The brand of {org} for Flow Tool Kit forms, emails and site pages, from a few pages of its website and the person's uploads. "
             f"It builds on {FORMS_TITLE}, linked beside it on a canvas and never copied here: `tokens.json` uses the Forms token names, "
             "so the Forms components draw in this brand. Every form build for this org uses its default header, logo and banner.", "",
             "## Which picture is for what", "", "| Picture | File | Use it for |", "|---|---|---|", *rows, ""]
    if missing:
        lines += [f"Not set yet: {', '.join(missing)}. Upload one, or name a site photo for it.", ""]
    lines += ["## Colors and fonts", "", "| Token | Value | Use |", "|---|---|---|", *colors, *fams, "",
              "## Editing it", "",
              "Change anything here: a color, a font, a picture, these notes. A refresh runs only when the person asks, reads the "
              "website again and keeps every edit made here. `brand.json` records what the last refresh wrote, so an edit is told apart.", "",
              END, ""]
    return "\n".join(lines)


def right_system(kit_dir, out, kit, system, org_id, images, fonts):
    """Raises Stop, with the command that goes on, when the kit was not confirmed for the system it is built onto: a design for one form
    never goes over the organization's, nor one organization's over another's, and an update goes only where its pictures are."""
    receipt = load(kit_dir / brandkit.RECEIPT, {}) or {}
    command = lambda name, *more: "\n  " + kitroute.script(name, *more)
    build_with = lambda *more: command("brand_system.py", "build", kit_dir, "--out", out, *([f"--org-id={org_id}"] if org_id else []), *(f"--image={x}" for x in images), *(f"--font={x}" for x in fonts), *more)
    redo = command("brandkit.py", "confirm", *receipt["route"], *(receipt.get("answers") or [])) if receipt.get("route") else command("brandkit.py", "start", f"--previous={system['base'] / KIT if system['index'] is not None else kit_dir / 'brand-kit.json'}")
    mine = receipt.get("system")
    if system["index"] is None and mine and receipt.get("from") == "picks":
        raise Stop("Not published. This is an update of the design system the kit was read from: it goes there, never into a second one. Run:" + build_with(f"--system={kitroute.near(mine)}"))
    if system["index"] is not None and not (mine and pathlib.Path(mine).resolve() == system["base"].resolve()):
        raise Stop(f"Not published. This kit ({brandkit.title(kit)}) was not confirmed as an update of the design system given ({system['index'].get('title')}), and would replace what it holds. "
                   + (f"Its own is another one. Run:{build_with(f'--system={kitroute.near(mine)}')}" if mine else
                      f"As a design system of its own, run:{build_with()}\nTo change the one given, start from its kit:" + command("brandkit.py", "start", f"--previous={kitroute.near(system['base'] / KIT)}")))
    if system["index"] is not None and receipt.get("page") != page_mark(mine):
        raise Stop("Not published. The design system's files are not the ones the draft was made from: its page changed, or it was read again. Make the draft again:" + redo)
    if "got" in receipt:
        manifest, got = load(kit_dir / "assets" / "manifest.json", {}) or {}, receipt["got"]
        if "files" in receipt and (load(kit_dir / "picked-files.json", {}) or {}) != receipt["files"]:
            raise Stop("Not published. picked-files.json is not as the person's yes left it. Show the draft again:" + redo)
        swapped = [role for role in receipt.get("files") or got if role in manifest and kit_file(kit_dir, kit, role) and not brand_assets.as_it_was_read(kit_dir, manifest[role], got.get(role, {}))]
        if swapped:
            raise Stop(f"Not published. These files are not the ones that were read for the pictures the person said yes to: {', '.join(swapped)}. Read them again:"
                       + (command("brand_assets.py", kit_dir) if "files" in receipt else command("kit_artifact.py", "read", "<the brand-kit.json it was read from>", "--images", "<its folder>", "--brands", kit_dir.parent)))
    missing = missing_pictures(kit_dir, kit, receipt)
    if missing and receipt.get("from") == "picks":
        single = [r for r in missing if r in brandkit.IMAGE_ROLES]
        raise Stop(f"Not published. These pictures of the kit are not here: {', '.join(missing)}. Save each from its page, or ask the person for it, and run:"
                   + command("brand_assets.py", kit_dir) + "".join(f" --file={role}=<path>" for role in missing) + "\nThen run:" + build_with(*([f"--system={kitroute.near(mine)}"] if mine else []))
                   + ("\nOr leave out, when the person says so, and show the draft again:" + command("brandkit.py", "picks", receipt["route"][0], "--out", receipt["route"][1], *(f"--set={r}=null" for r in single)) + redo
                      if single and receipt.get("route") else ""))


def kits_own(images, kit_dir, kit, system):
    """Raises Stop for an --image that would change a picture of the kit: the person says yes to that one in a draft."""
    given = [(slot, "banner" if slot == "header" else role_of(slot, kit), src) for slot, _, src in (x.partition("=") for x in images) if slot == "header" or role_of(slot, kit)]
    if not given:
        return
    receipt, sets = (load(kit_dir / brandkit.RECEIPT, {}) or {}) if kit_dir else {}, [f"--set={role}={src}" for _, role, src in given]
    route, before = receipt.get("route"), []
    if not route:
        saved = kitroute.near(system["base"] / KIT) if system["index"] is not None else "current/project/brand-kit.json"
        folder = kit_dir or pathlib.Path("_brand") / (kit.get("slug") or brandkit.slugify(kit.get("brandName") or "brand"))
        route = [folder / "candidates.json", folder / "picks.json"]
        before, sets = [kitroute.script("make_picker.py", folder, "--no-page", f"--previous={saved}")], ["--numbers=", *sets]
    raise Stop(f"Not published. {', '.join(slot for slot, _, _ in given)}: a picture of the kit, and no draft listed this one. Pick it, show the draft, and publish on the person's yes. Run:\n  "
               + "\n  ".join([*before, kitroute.script("brandkit.py", "picks", route[0], "--out", route[1], *sets), kitroute.script("brandkit.py", "confirm", *route, *(receipt.get("answers") or []))]))


def missing_pictures(kit_dir, kit, receipt) -> list:
    """The picked pictures with no file here made from that pick: one that was not downloaded is never published as an older one."""
    picked = load(kit_dir / "picked-files.json")
    manifest = load(kit_dir / "assets" / "manifest.json", {}) or {}
    if picked is None:
        return [] if receipt.get("system") else [role for role in kit.get("images") or {} if not kit_file(kit_dir, kit, role)]
    made = lambda role, source: (manifest.get(role) or {}).get("for") == [source, (receipt.get("sums") or {}).get(role)] and kit_file(kit_dir, kit, role)
    return [role for role, source in picked.items() if role in (kit.get("images") or {}) and not made(role, source)]


def build(kit_dir, out: pathlib.Path, org: str, org_id: str | None, system_dir, images: list, fonts: list) -> dict:
    system = read_system(system_dir)
    check_org(system, org_id)
    if system["index"] is not None:
        if not system["brand"]:
            raise Stop("This system has no project/brand.json: it is not one this skill made. Ask which system to use.")
        unread = [p for p, k in ((TOKENS, "tokens"), (README, "readme"), (KIT, "kit")) if system[k] is None]
        if unread:
            raise Stop(f"Read {', '.join(unread)} from the system too, into {system['base']}/: without them a refresh cannot tell what the person has, and would write it without it.")
    elif system_dir:
        raise Stop(f"Read {DS} from the system too, with {TOKENS}, {README}, {BRAND} and {KIT}, into {system['base']}/: without it this would be a second system. For a new one, leave --system out.")
    prev = system["brand"] or {}
    index = system["index"] or {}
    kit_dir = pathlib.Path(kit_dir) if kit_dir else None
    if kit_dir:
        kit = load(kit_dir / "brand-kit.json")
        if not kit:
            raise Stop(f"{kit_dir / 'brand-kit.json'}: no brand kit here.")
        problems, unsaid = brandkit.kit_problems(kit_dir, kit) or brandkit.save_problems(kit), brandkit.receipt_problems(kit_dir, kit)
        if problems or unsaid:
            raise Stop("Not published.\n" + "\n".join(problems or unsaid) + ("" if problems else "\nTo show the person the whole of it and ask, run:\n  "
                                                                                + kitroute.script("brandkit.py", "start", f"--previous={kit_dir / 'brand-kit.json'}")))
        kits_own(images, kit_dir, kit, system)
        right_system(kit_dir, out, kit, system, org_id, images, fonts)
        if system["index"] is not None and (load(kit_dir / brandkit.RECEIPT, {}) or {}).get("from") != "picks":
            kit = page_kit({**system, "kit": kit})[0]  # read back, with nothing asked: the page's own edits stay
    elif prev:
        kits_own(images, None, system["kit"] or prev.get("kit") or {}, system)
        why = kitroute.not_vouched_for(system["base"] / KIT) if system["kit"] else None
        if why:
            raise Stop("Not published. " + why.split(", so this")[0] + ". Show the person the whole of it and ask, first. Run:\n  " + kitroute.script("brandkit.py", "start", f"--previous={kitroute.near(system['base'] / KIT)}"))
        kit = page_kit(system)[0]
    else:
        raise Stop("Nothing to build from: give the brand folder (_brand/<slug>), or --system with the brand system as it is now.")
    org = org or (kit.get("brandName") if kit_dir else "") or (prev.get("org") or {}).get("name") or kit.get("brandName") or ""
    title = title_for(org, kit) if kit_dir else index.get("title") or title_for(org, kit)  # a refresh follows a renamed kit
    ns = index.get("namespace") or prev.get("namespace") or namespace(org)[:-1] + ("D" if kit.get("design") else "B")
    given = given_sources(images, kit_dir, kit)  # asked for now: it goes in even over an edit made on the page
    onto, page = system["index"] is not None, page_pictures(system)
    picked = [role for role in (load(kit_dir / "picked-files.json", {}) or {} if kit_dir else {}) if role in (kit.get("images") or {})]
    asked = {slot_of(role) for role in picked}  # what the draft listed is published, whatever the page has
    sources = kit_sources(kit_dir, kit)
    if onto:  # an update leaves every other picture where it is
        sources = {slot: path for slot, path in sources.items() if slot in asked or (slot == "header" and "banner" in picked)}
    sources.update(given)
    labels = {"photo/" + r.split("/", 1)[1]: (v or {}).get("label") for r, v in (kit.get("images") or {}).items() if r.startswith("photos/")}
    by_slot = {a["slot"]: (path, a) for path, a in (prev.get("assets") or {}).items()}
    assets = dict(prev.get("assets") or {})
    upload, kept, problems, drop = [], [], [], []
    another = lambda slot: ("run:\n  " + kitroute.script("brand_assets.py", kit_dir, "--file") + f" {role_of(slot, kit)}=<path>\nand build again" if kit_dir and role_of(slot, kit)
                            else f"build again with --image {slot}=<path>")
    for slot, (path, a) in by_slot.items():
        a = assets[path] = {k: v for k, v in a.items() if k not in ("gone", "replaced")}
        if onto and slot not in asked and slot not in given and page[slot] != "same":
            a[page[slot]] = True
            kept.append(f"{slot}: " + ("deleted on the page, left out" if page[slot] == "gone" else "replaced on the page, kept"))
    if onto and kit_dir:  # a picture the draft took out
        out_of_it = [role for role in page_kit(system)[0].get("images") or {} if role not in (kit.get("images") or {})]
        for slot in [slot_of(role) for role in out_of_it] + (["header"] if "banner" in out_of_it and page.get("header") == "same" else []):
            if slot in by_slot and slot not in given:
                drop.append(by_slot[slot][0])
                assets.pop(by_slot[slot][0], None)
    for slot, path in sorted(sources.items()):
        data = path.read_bytes()
        ext = picturecheck.content_kind(data)
        if ext not in TYPES:
            problems.append(f"{slot}: {path.name} is not a PNG, JPG or SVG, which the Flow Tool Kit image picker lists; send one of those "
                            f"({another(slot)}).")
            continue
        why = picturecheck.problem(data, path.suffix or None)
        if why:  # what a reader would refuse is never published
            problems.append(f"{slot}: {why}; with another file, {another(slot)}.")
            continue
        if len(data) > canvasimages.MAX_BYTES:  # resized or compressed before it is uploaded; a PNG stays a PNG, a JPEG a JPEG
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    data = pathlib.Path(canvasimages.fit(path, tmp, slot.replace("/", "-"))["file"]).read_bytes()
                except canvasimages.Refused as refused:
                    problems.append(f"{refused}; with another file, {another(slot)}.")
                    continue
        group, name = slot_place(slot, ext)
        rel = f"assets/{group}/{name}"
        old_path, old = by_slot.get(slot, (None, None))
        if old and onto and slot not in given:
            if slot not in asked and page[slot] != "same":
                continue
            if page[slot] == "same" and old.get("md5") == hashlib.md5(data).hexdigest() and old_path == rel:
                continue
        if old and old_path != rel:
            drop.append(old_path)
            assets.pop(old_path, None)
        target = out / "project" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        upload.append("project/" + rel)
        assets[rel] = {"slot": slot, "md5": hashlib.md5(data).hexdigest(), "size": len(data), "type": TYPES[ext], "blob": None,
                       **({"alt": alt} if (alt := alt_for(kit, slot)) else {})}
    write, font_files = [], []
    if fonts and not kit_dir:
        raise Stop("A font file goes in with the brand folder (a refresh), so tokens.json names it.")
    for pair in fonts:
        family, _, src = pair.partition("=")
        f = pathlib.Path(src)
        if not f.is_file() or f.suffix.lower() not in (".woff2", ".woff", ".ttf", ".otf"):
            raise Stop(f"{src}: a font file is .woff2, .woff, .ttf or .otf.")
        (out / "project" / "fonts").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, out / "project" / "fonts" / f.name)
        write.append(f"project/fonts/{f.name}")
        font_files.append({"family": family, "file": f"fonts/{f.name}", "weight": "400"})
    generated = (prev.get("generated") or {}).get("tokens")
    tokens = system["tokens"]
    if kit_dir:
        new_tokens = tokens_from_kit(kit, title)
        new_tokens["type"]["fonts"] = font_files
        tokens, token_kept = merge(new_tokens, generated, system["tokens"], tokens_from_kit(page_kit(system)[0], title) if onto else None)
        kept += [f"token {k}: kept as edited" for k in token_kept]
        generated = new_tokens
        if tokens != system["tokens"]:
            dump(out / TOKENS, tokens)
            (out / CSS).write_text(tokens_css(tokens, title), encoding="utf-8")
            write += [TOKENS, CSS]
    readme = readme_text(title, org, assets, tokens, labels)
    readme_sha = (prev.get("generated") or {}).get("readme")
    current = system["readme"]
    head, tail = (current.split(END, 1) + [""])[:2] if current else ("", "")
    if current is not None and readme_sha and sha(head.encode()) != readme_sha:
        kept.append("README.md: kept as edited")
    elif readme.split(END, 1)[0] != head:
        (out / README).parent.mkdir(parents=True, exist_ok=True)
        (out / README).write_text(readme + tail.lstrip("\n"), encoding="utf-8")
        write.append(README)
        readme_sha = sha(readme.split(END, 1)[0].encode())
    kit_text = kit_json(kit, assets)
    if kit_text != system["kit"]:
        dump(out / KIT, kit_text)
        write.append(KIT)
    stamp = now()
    state = {"v": 1, "title": title, "namespace": ns, "org": {"id": org_id or (prev.get("org") or {}).get("id"), "name": org},
             "kit": {k: kit.get(k) for k in ("brandName", "slug", "version", "source", "colors", "fonts", "style", "voice", "images") if kit.get(k)},
             "assets": assets, "generated": {"tokens": generated, "readme": readme_sha},
             "createdAt": prev.get("createdAt") or stamp, "lastRefresh": stamp if kit_dir else prev.get("lastRefresh"),
             "pending": {"onto": str(system["base"].resolve()) if system["index"] is not None else None, "drop": drop, "problems": problems, "upload": [u.removeprefix("project/") for u in upload], "at": stamp}}
    dump(out / BRAND, state)
    got = (load(kit_dir / brandkit.RECEIPT, {}) or {}).get("got") or {} if kit_dir else {}
    theirs = [f"{brandkit.ROLE_LABELS.get(role, role)}: it could not be read from where the draft said, so the file you gave, {entry['given']}, is the one in the kit." for role, entry in got.items() if entry.get("given") and role in picked]
    result = {"system": title, "namespace": ns, "upload": upload, "write": sorted(write), "last": [BRAND, DS], "kept": kept,
              "missing": missing_pictures(kit_dir, kit, load(kit_dir / brandkit.RECEIPT, {}) or {}) if kit_dir else [], "problems": problems, "new": system["index"] is None, "say": theirs,
              "blobs.json": {path: "/_blob/<the id its upload returned>" for path in upload},
              "finish": kitroute.script("brand_system.py", "finish", out, "--blobs", "blobs.json", *([f"--system={kitroute.near(system['base'])}"] if system["index"] is not None else []))}
    dump(out / "publish.json", result)
    return result


def kit_json(kit: dict, assets: dict) -> dict:
    """brand-kit.json as the system holds it (project/brand-kit.json), the file every skill reads: the confirmed kit, value for value,
    and each picture by its path under project/ and its checksum. A picture deleted on the page has no file; one replaced there, no
    checksum (the reader takes the page's)."""
    out = json.loads(json.dumps({k: v for k, v in kit.items() if k != "digest"}))
    by_slot = {a["slot"]: (path, a) for path, a in assets.items()}
    for role, entry in (out.get("images") or {}).items():
        entry.pop("file", None)
        entry.pop("md5", None)
        path, a = by_slot.get(slot_of(role), (None, None))
        if a and not a.get("gone"):
            entry["file"] = path
            if not a.get("replaced"):
                entry["md5"] = a["md5"]
    out["digest"] = brandkit.digest_of(out)
    return out


def alt_for(kit: dict, slot: str) -> str | None:
    images = kit.get("images") or {}
    role = {"logo": "logo", "logo-alternate": "logo", "header": "banner", "banner/form": "banner"}.get(slot)
    return (images.get(role) or {}).get("alt") if role else None


def forms_version() -> str | None:
    try:
        folder = siblings.find(str(HERE.parent), "ftk-design-system", markers=["kits.json"])
    except siblings.NotFound:
        return None
    return (((load(pathlib.Path(folder) / "kits.json", {}) or {}).get("kits") or {}).get("ftk-forms") or {}).get("version")


def finish(out: pathlib.Path, blobs: dict, system_dir) -> dict:
    """Fill in each upload's blob, then write brand.json and the index (keeping every key the system holds)."""
    state = load(out / BRAND)
    if not state:
        raise Stop(f"{out / BRAND}: run build first.")
    system = read_system(system_dir)
    old = system["index"] or {}
    pending = state.pop("pending", {}) or {}
    given = str(system["base"].resolve()) if system["index"] is not None else None
    if "onto" in pending and pending["onto"] != given:
        raise Stop("Nothing is written: this was built " + ("onto another design system than the one given" if pending["onto"] else "as a design system of its own, and --system is another one's")
                   + ". Run:\n  " + kitroute.script("brand_system.py", "finish", out, "--blobs", "blobs.json", *([f"--system={kitroute.near(pending['onto'])}"] if pending["onto"] else [])))
    if pending.get("problems"):
        raise Stop("Nothing is written: build could not put every picture in.\n" + "\n".join(pending["problems"]))
    missing = []
    for path, a in state["assets"].items():
        if path in (pending.get("upload") or []):
            blob = blobs.get("project/" + path) or blobs.get(path)
            if not blob:
                missing.append("project/" + path)
            a["blob"] = str(blob or "").removeprefix("/_blob/") or None
    if missing:
        raise Stop("No blob for " + ", ".join(missing) + ": publish each as an asset of the system and put the id it returned in blobs.json.")
    groups = {g: {**body, "files": dict(body.get("files") or {}), "order": list(body.get("order") or [])}
              for g, body in (old.get("assetGroups") or {}).items()}
    for path in pending.get("drop") or []:
        _, group, name = path.split("/", 2)
        if group in groups:
            groups[group]["files"].pop(name, None)
            groups[group]["order"] = [n for n in groups[group]["order"] if n != name]
    for path in pending.get("upload") or []:
        a = state["assets"][path]
        _, group, name = path.split("/", 2)
        body = groups.setdefault(group, {"name": group, "tile": GROUPS.get(group, "m"), "order": [], "files": {}})
        body["files"][name] = {"name": name, "blob": a["blob"], "size": a["size"], "type": a["type"]}
        if name not in body["order"]:
            body["order"].append(name)
    version = forms_version()
    forms = {"title": FORMS_TITLE, "namespace": FORMS_NAMESPACE, **({"version": version} if version else {})}
    order = list(old.get("groups") or []) + [g for g in GROUPS if g in groups and g not in (old.get("groups") or [])]
    index = {**old, "v": 3, "layout": "files", "createdOnFiles": old.get("createdOnFiles") or {"v": 1, "at": state["createdAt"]},
             "title": state["title"], "namespace": state["namespace"], "libraries": old.get("libraries") or [],
             "sections": old.get("sections") or {}, "groups": order, "assetGroups": groups, "blobs": old.get("blobs") or {},
             "docs": old.get("docs") or {"sections": []}, "buildsOn": forms, "designSystems": [forms], "org": state["org"],
             "lastRefresh": state["lastRefresh"],
             "lastChange": {"by": "Claude", "at": pending.get("at") or now(), "via": "flow-tool-kit plugin",
                            "note": "The organization's brand: logos, header, banners, colors and fonts, on FlowToolKit Forms"}}
    dump(out / BRAND, state)
    dump(out / DS, index)
    return {"system": state["title"], "last": [BRAND, DS], "then": "The reply that says it is published asks where the brand goes, in the words confirm printed, when an org is connected. " + kitroute.CONNECTED}


# ---- using it ----------------------------------------------------------------------------------------------------------

def link_canvas(path: pathlib.Path, system: dict, url: str | None) -> int:
    """Link the brand on a canvas beside FlowToolKit Forms (the canvas keeps every other system)."""
    index = system["index"] or {}
    if not index.get("namespace"):
        raise Stop("No brand system index here: read the system's project/design-system.json first.")
    canvas = load(path, {})
    systems = [s for s in canvas.get("designSystems") or [] if s.get("namespace") != index["namespace"]]
    if len(systems) >= 4:
        print("Not linked: a canvas holds four design systems at most, and this one has four.")
        return 2
    entry = {"title": index["title"], "namespace": index["namespace"], "version": index.get("lastRefresh"), "copiedAt": now(),
             **({"artifact": url} if url else {})}
    canvas["designSystems"] = systems + [entry]
    dump(path, canvas)
    print(f"Linked {index['title']} beside {', '.join(s.get('title', '') for s in systems) or 'nothing else'} on {path}.")
    return 0


def plan_kit(system: dict) -> dict:
    """The kit as its page shows it now, for a form."""
    kit = page_kit({**system, "kit": (system["brand"] or {}).get("kit"), "index": None})[0]
    kit["slug"] = kit.get("slug") or brandkit.slugify(kit.get("brandName"))
    return kit


def plan_style(system: dict, plan_dir, config, org_id, url: str | None = None) -> dict:
    """form-design's plan keys from the brand system: its default header as the banner and its default logo. With the system's
    link (url), images_from_kit names each as an asset of the system, which the canvas copies in one copy_asset call."""
    kit = plan_kit(system)
    base = pathlib.Path(plan_dir).resolve() if plan_dir else pathlib.Path.cwd()
    images = {}
    for path, a in ((system["brand"] or {}).get("assets") or {}).items():
        role = {"logo": "logo", "header": "banner"}.get(a.get("slot"))
        local = system["base"] / "project" / path
        if role and not a.get("gone") and local.is_file():
            images[role] = os.path.relpath(local.resolve(), base).replace(os.sep, "/")
    names = brandimages.names_in_org(brandimages.load_config(config), kit["slug"], org_id)
    out = brandkit.plan_style(kit, images or None, names)
    copies = {}
    for path, a in ((system["brand"] or {}).get("assets") or {}).items():
        role = {"logo": "logo", "header": "banner"}.get(a.get("slot"))
        if url and role and a.get("blob") and not a.get("gone"):
            copies[role] = {"from": url, "id": a["blob"], "size": a.get("size")}
    if copies:
        out["images_from_kit"] = copies
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("title")
    s.add_argument("org")
    s = sub.add_parser("find")
    s.add_argument("--artifacts", required=True, help="the account's artifact list, saved as JSON, every page of it")
    s.add_argument("--org", required=True, help="the organization's name")
    s = sub.add_parser("build")
    s.add_argument("brand", nargs="?")
    s.add_argument("--out", required=True, help="the folder the files to publish are written to")
    s.add_argument("--org", default="", help="the organization's name, when no brand folder is given")
    s.add_argument("--org-id", help="the Salesforce org's Id, when one is known")
    s.add_argument("--system", help="the system as it is now: the folder its project/ files were read to (an update)")
    s.add_argument("--image", action="append", default=[], help="<slot>=<kit role or file>: a picture for a slot (repeatable)")
    s.add_argument("--font", action="append", default=[], help="<Family>=<file>: a font file the person gave (repeatable)")
    s = sub.add_parser("finish")
    s.add_argument("out")
    s.add_argument("--blobs", required=True, help="a JSON file of each uploaded path and the /_blob/<id> it returned; {} when nothing was uploaded")
    s.add_argument("--system", help="the system as it is now: the folder its project/ files were read to (an update)")
    s = sub.add_parser("link-canvas")
    s.add_argument("canvas")
    s.add_argument("--system", required=True, help="the system as it is now: the folder its project/ files were read to")
    s.add_argument("--url", help="the brand system's link")
    s = sub.add_parser("plan-style")
    s.add_argument("--system", required=True, help="the system as it is now: the folder its project/ files were read to")
    s.add_argument("--plan-dir", help="the form's folder: picture paths are written from it")
    s.add_argument("--config", default="flow-tool-kit.json", help="the project config, for this org's picture names")
    s.add_argument("--org", help="the org's Id in it")
    s.add_argument("--url", help="the brand system's link: its pictures go into the plan as images_from_kit, copied to the canvas")
    a = p.parse_args(argv)
    try:
        if a.cmd == "title":
            print(json.dumps({"title": title_for(a.org), "namespace": namespace(a.org)}))
        elif a.cmd == "find":
            print(json.dumps(find(load(a.artifacts, []), a.org), indent=1))
        elif a.cmd == "build":
            r = build(a.brand, pathlib.Path(a.out), a.org, a.org_id, a.system, a.image, a.font)
            print(json.dumps(r, indent=1))
            return 1 if r["problems"] else 0
        elif a.cmd == "finish":
            print(json.dumps(finish(pathlib.Path(a.out), load(a.blobs, {}) or {}, a.system), indent=1))
        elif a.cmd == "link-canvas":
            return link_canvas(pathlib.Path(a.canvas), read_system(a.system), a.url)
        elif a.cmd == "plan-style":
            print(json.dumps(plan_style(read_system(a.system), a.plan_dir, a.config, a.org, a.url), indent=1, ensure_ascii=False))
    except Stop as stop:
        print(stop, file=sys.stderr)
        return stop.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
