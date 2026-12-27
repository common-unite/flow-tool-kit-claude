#!/usr/bin/env python3
"""Start a site folder: the plan of every page, settled before anything is drawn, and what the project already knows.

    python3 -I start_site.py --slug riverside-fund --title "Riverside Community Fund" --site-type lwr \
        --page home="Home" --page fund="Fund page:/funding/:recordId:Funding_Opportunity__c" \
        --plan home="one page, visitor" --plan fund="record, visitor, states Open/Closed" \
        --section home="copy: what is open and for whom: block" --section home="records: the open funds: repeater" \
        --section fund="records: the fund's promise: block" --section fund="input: apply: form" \
        [--brand-kit _brand/<slug>/brand-kit.json] [--config flow-tool-kit.json] [--org <18-character org Id>] [--out _site] [--force]

Writes _site/<slug>/site.json and one pages/<urlName>.json per page (references/page-json.md): its plan, its states and its
sections in order, each still to be written. It writes nothing while a part of the plan is open: it lists only what is not
known, with the line that gives it. It never asks what the project or the --page line already says.

--page urlName="Title[:route[:recordObject]]", repeated, in navigation order. The route defaults to /urlName (/ for home).
--plan urlName="<one page | record>, <visitor | member | both>[, states A/B/C | one state]": one page or one for each record,
  who sees it, and a record page's states. Leave out the first when --page names the record's object, the second when the org's
  config has one audience.
--section urlName="<records | input | copy>: <what it is for>: <feature>", repeated, in order. The feature is one of
  repeater, record card, block, form, flow, component, html.

- flow-tool-kit.json (Flow Tool Kit's ftk-start writes it, format in ../../shared/standards/project-config.md): the org's edition, its audiences
  (guest, portal, internal) and its platforms (flow-tool-kit:org-catalog finds them). The edition decides which objects a record page or
  repeater can use; the platforms suggest the pages.
- brand-kit.json (read from the kit's design system into _brand/<slug>/, format in ../../shared/standards/brand-kit.md): the palette,
  fonts, button corners, logo, photos, tone and sample headings. A picture is named as this org serves it
  (flow-tool-kit.json); one the org does not have yet gets the name it would take, and is listed. Images are listed in
  site.json assets with the canvas copies (assets/manifest.json, its "canvas" files), so the review canvas uploads them. No
  brand kit: the palette is the design system's default and the brand board says what is unconfirmed.

Python 3 standard library only.
"""
import argparse
import colorsys
import json
import os
import pathlib
import re
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import brandimages  # noqa: E402
import brandvalues  # noqa: E402
import pageplan  # noqa: E402  the plan of a page, settled before it is drawn (issue 834)
import siteprops  # noqa: E402  what needs Flow Tool Kit 5.10 (issue 577)
sys.path.insert(0, str(_SHARED_LIB / "orgreads"))
import ftkversion  # noqa: E402  the installed Flow Tool Kit version, as flow-tool-kit:org-catalog reads it

CONFIG_NAME = "flow-tool-kit.json"
DEFAULT_PALETTE = {"brand": "#2e844a", "accent": "#F4BE45", "deep": "#032D60", "tint": "#EEF1F4"}
PLATFORM_PAGES = {
    "outbound_funds": "Outbound Funds is installed: a funding listing (a repeater of open Funding Programs) and a funding program record page "
                      "fit; applications go in a Form Slot",
    "nonprofit_cloud": "Nonprofit Cloud is installed: a program listing and a program record page fit (Program and its enrollments); "
                       "applications go in a Form Slot",
    "npsp": "NPSP is installed: campaign or volunteer pages fit, with the records in a repeater",
    "person_accounts": "Person accounts are on: a portal page about the signed-in person reads the Account, not a separate Contact",
}

PERSON_ACCOUNTS_UNREAD = ("Person accounts were not read yet, so no portal page assumes they are on or off. Before a page about the signed-in "
                          "person, run flow-tool-kit:org-catalog's field read for Account and Contact (one round: catalog.py next-queries raw.json --fields "
                          "Account,Contact, or collect --fields Account,Contact), save its platforms in flow-tool-kit.json, and run this again")


def find(start, name, given=None):
    if given:
        path = pathlib.Path(given)
        return path if path.exists() else None
    for folder in [start, *start.parents]:
        if (folder / name).exists():
            return folder / name
    return None


def luminance(hex_color):
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_on_white(hex_color):
    return 1.05 / (luminance(hex_color) + 0.05)


def deepen(hex_color, lightness=0.18):
    """The brand's hue at a deep lightness, for the serious bands white text sits on"""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hue, _, sat = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb(hue, lightness, min(sat, 0.75))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def org_entry(config, org_id=None):
    orgs = config.get("orgs") or {}
    if org_id:
        return orgs.get(org_id) or {}
    return next(iter(orgs.values())) if len(orgs) == 1 else {}


def brand_from_kit(kit, kit_path, site_dir, names=None):
    """site.json palette, brand and assets from a confirmed brand-kit.json, and the pictures this org has no name for yet; image files
    are written relative to the site folder. names: this org's Asset File names by role."""
    colors, fonts, style, pictures, voice = (kit.get(k) or {} for k in ("colors", "fonts", "style", "images", "voice"))
    manifest_path = kit_path.parent / "assets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    names = names or {}
    called = {role: names.get(role) or (manifest.get(role) or {}).get("assetName") for role in pictures}
    primary = colors.get("primary") or DEFAULT_PALETTE["brand"]
    heading = colors.get("heading")
    palette = {"brand": primary}
    if colors.get("accent"):
        palette["accent"] = colors["accent"]
    palette["deep"] = heading if heading and contrast_on_white(heading) >= 7 else deepen(primary)
    palette["tint"] = colors.get("background") or DEFAULT_PALETTE["tint"]
    roles = {"brand": "buttons, links, the brand band", "accent": "one bright highlight", "deep": "serious bands with white text",
             "tint": "quiet bands"}
    brand = {
        "logo": called.get("logo"),
        "theme": {k: v for k, v in {"brand": primary, "accent": colors.get("accent"), "font": fonts.get("bodyStack"),
                                    "headingFont": fonts.get("headingStack")}.items() if v},
        "colors": [{"name": name.title(), "hex": hexv, "role": roles[name]} for name, hexv in palette.items()],
        "fonts": {k: v for k, v in {"heading": fonts.get("heading"), "body": fonts.get("body"), "heading_css": fonts.get("headingStack"),
                                    "body_css": fonts.get("bodyStack"), "href": fonts.get("href")}.items() if v},
        "buttonRadius": style.get("buttonRadius") or style.get("cornerRadius"),
        "cornerRadius": style.get("cornerRadius"),
        "tone": ". ".join(filter(None, [", ".join(voice.get("adjectives") or []).capitalize()] + list(voice.get("do") or []))) or None,
        "copy": list(voice.get("sampleHeadings") or [])[:3],
        "images": [{"asset": called[role], "alt": "", "caption": "Picked in the brand kit"} for role in pictures if role.startswith("photos/") and called[role]],
    }
    brand = {k: v for k, v in brand.items() if v}
    site_assets = {}
    for role, entry in manifest.items():
        name, rel = called.get(role), entry.get("canvas") or entry.get("file")
        if name and rel:
            file = (manifest_path.parent / rel).resolve()
            if file.exists():
                site_assets[name] = {"file": os.path.relpath(file, site_dir)}
    return palette, brand, site_assets, sorted(role for role in pictures if role not in names)


def parse_page(spec):
    url_name, _, rest = spec.partition("=")
    parts = rest.split(":")
    title = parts[0] or url_name.replace("-", " ").title()
    route = None
    record = None
    if len(parts) > 1:
        # a route may hold :params, so the record object is the last part only when it looks like an object name
        tail = parts[-1]
        if len(parts) > 2 and (tail.endswith("__c") or tail[:1].isupper()):
            record = tail
            parts = parts[:-1]
        route = ":".join(parts[1:]) or None
    return {"urlName": url_name, "title": title, "route": route or ("/" if url_name == "home" else f"/{url_name}"), "recordObject": record}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def by_page(specs, pages, flag, wrong):
    """{urlName: [what each --plan or --section line says of it]}"""
    found = {page["urlName"]: [] for page in pages}
    for spec in specs:
        name, _, rest = spec.partition("=")
        if name in found:
            found[name].append(rest.strip())
        else:
            wrong.append(f"{flag} {name}: no --page has that name")
    return found


def settle(pages, plans, sections, audiences, wrong):
    """Each page's plan from its --plan and --section lines and what is already known: sets recordObject and audience on the page
    and returns {urlName: page.json}. wrong takes one line for each part still open"""
    plans, sections = by_page(plans, pages, "--plan", wrong), by_page(sections, pages, "--section", wrong)
    known = {"visitor": ["guest"], "member": [a for a in audiences if a != "guest"] or ["portal"]}
    known["both"] = known["visitor"] + known["member"]
    drafts = {}
    for page in pages:
        name, obj = page["urlName"], page.get("recordObject")
        said = [part.strip() for line in plans[name] for part in line.split(",") if part.strip()]
        kind = next((part for part in said if part in ("one page", "record")), None)
        people = next((part for part in said if part in known), None)
        states = next((part[len("states"):].strip().split("/") for part in said if part.startswith("states")), [])
        states = [state.strip() for state in states if state.strip()]
        unknown = [part for part in said if part not in ("one page", "record", "one state", *known) and not part.startswith("states")]
        if unknown:
            wrong.append(f"--plan {name}: not understood: {', '.join(unknown)}")
        need = []
        if (kind == "record" or ":recordId" in page["route"]) and not obj:
            wrong.append(f'--page {name}="{page["title"]}:/{name}/:recordId:<Object>"     the object whose records this page shows, by its API name')
        elif kind == "one page" and obj:
            wrong.append(f"--plan {name}: one page, and --page gives it the object {obj}: keep one")
        elif not kind and not obj:
            need.append("one page")
        if people:
            page["audience"] = known[people]
        elif len(audiences) == 1:
            page["audience"] = list(audiences)
        else:
            need.append("visitor|member|both")
        if (obj or kind == "record") and not states and "one state" not in said:
            need.append("states Open/Closed (or: one state)")
        if need:
            wrong.append(f'--plan {name}="{", ".join([*said, *need])}"     ' + "; ".join(
                {"one": "one page, or record for one page for each record", "vis": "who sees it", "sta": "how a record can look: open, full, closed, past"}[part[:3]] for part in need))
        if not sections[name]:
            wrong.append(f'--section {name}="records|input|copy: <what it is for>: <feature>"     each section in order: what it does, then the feature that does it')
        written = []
        for number, line in enumerate(sections[name], 1):
            does, _, rest = line.partition(":")
            job, _, uses = rest.rpartition(":")
            does, job, uses = does.strip(), job.strip(), uses.strip()
            if does not in pageplan.DOES or uses not in pageplan.DOES[does] or not job:
                wrong.append(f"--section {name}={line!r}: " + (f"{does} is done with one of {', '.join(pageplan.DOES[does])}" if does in pageplan.DOES else "it starts with records, input or copy"))
            written.append({"_design": {"id": f"s{number:02d}-{slug(job)[:24].strip('-')}", "does": does, "with": uses, "job": job}, "columns": []})
        design = {"states": [{"id": slug(state), "title": state, "record": {}} for state in states]} if states else {"oneState": True} if obj else {}
        drafts[name] = {"title": page["title"], "_design": design, "sections": written}
    return drafts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--slug", required=True)
    ap.add_argument("--title", required=True, help="the organization or site name")
    ap.add_argument("--page", action="append", required=True, help='urlName="Title[:route[:recordObject]]", in navigation order')
    ap.add_argument("--plan", action="append", default=[], help='urlName="<one page | record>, <visitor | member | both>[, states Open/Closed | one state]"')
    ap.add_argument("--section", action="append", default=[], help='urlName="<records | input | copy>: <what it is for>: <feature>", in order')
    ap.add_argument("--brand-kit", help="brand-kit.json (default: the only _brand/*/brand-kit.json in the project, if there is one)")
    ap.add_argument("--config", help=f"the project config (default: {CONFIG_NAME} here or in a folder above)")
    ap.add_argument("--org", help="the org's 18-character Id in the config (default: the only org there)")
    ap.add_argument("--site-type", choices=("lwr", "aura", "not-sure"), help="the type of the site the pages go to, from the org or the person's answer: the canvas is drawn as it; not-sure is drawn as LWR")
    ap.add_argument("--out", default="_site")
    ap.add_argument("--force", action="store_true", help="replace an existing site.json")
    args = ap.parse_args(argv)

    here = pathlib.Path.cwd()
    site_dir = (here / args.out / args.slug).resolve()
    target = site_dir / "site.json"
    if target.exists() and not args.force:
        print(f"{target} exists; edit it, or pass --force to start over", file=sys.stderr)
        return 1
    notes = []
    config_path = find(here, CONFIG_NAME, args.config)
    config = json.loads(config_path.read_text()) if config_path else {}
    org = org_entry(config, args.org)
    if not config_path:
        notes.append("No flow-tool-kit.json: run sites-start first (it runs Flow Tool Kit's setup), or ask which edition the org has and add it to site.json")
    elif not org:
        notes.append("flow-tool-kit.json has no single org to use; pass --org")

    pages, audiences, wrong = [parse_page(p) for p in args.page], list(org.get("audiences") or []), []
    if not args.site_type:
        wrong.append("--site-type lwr|aura|not-sure     the site's type (Setup, All Sites, or flow-tool-kit:org-catalog's site list); not-sure when the person does not know")
    if args.site_type == "not-sure":  # nobody is kept from a first canvas by a word they do not know
        args.site_type = "lwr"
        notes.append("Site type not known: the pages are drawn as LWR. Tell the person so in one line; the build reads the real site and converts the page when it is Aura")
    drafts = settle(pages, args.plan, args.section, audiences, wrong)
    if wrong:
        print("Nothing was written: the plan is not settled. Take what the project already says, ask the person the rest in one message with your "
              "recommendation filled in, then run the same command with:\n  " + "\n  ".join(wrong), file=sys.stderr)
        return 2

    kit_path = pathlib.Path(args.brand_kit) if args.brand_kit else None
    if not kit_path:
        found = sorted(here.glob("_brand/*/brand-kit.json"))
        kit_path = found[0] if len(found) == 1 else None
        if len(found) > 1:
            notes.append(f"{len(found)} brand kits in _brand/; pass --brand-kit for this site's brand")
    if kit_path and kit_path.exists():
        kit = json.loads(kit_path.read_text())
        wrong = brandvalues.problems(kit)
        if wrong:
            print(f"{kit_path}: " + "\n".join(wrong), file=sys.stderr)
            return 1
        slug = kit.get("slug") or kit_path.resolve().parent.name
        palette, brand, assets, unnamed = brand_from_kit(kit, kit_path.resolve(), site_dir, brandimages.names_in_org(config, slug, args.org))
        if unnamed:
            notes.append(f"Not known in this org yet: the kit's {', '.join(unnamed)}. They are drawn under the name each would take. Before the pages are "
                         "built they must be public Asset Files in the org: in Claude Code, flow-tool-kit:brand-kit loads them on the person's yes; in chat "
                         "nothing uploads a picture, so the person uploads them to the Asset Library under the names that skill gives. Then put those "
                         "names in site.json and the pages")
        notes.append(f"Brand from {kit_path}: {', '.join(f'{k} {v}' for k, v in palette.items())}; {len(assets)} images to upload to the canvas")
    else:
        palette, brand, assets = dict(DEFAULT_PALETTE), {"tone": "[CONFIRM: tone paragraph]", "copy": ["[CONFIRM: general copy]"]}, {}
        notes.append("No brand kit: the design system's default palette; the brand board marks the tone and copy to confirm")

    site = {"slug": args.slug, "title": args.title, "canvasTitle": f"{args.title} site review", "siteType": args.site_type,
            "edition": org.get("edition") or "paid", "audiences": audiences or list(dict.fromkeys(a for page in pages for a in page["audience"])), "pages": pages, "palette": palette, "brand": brand,
            "page": {"siteName": args.title, "navItems": [p["title"] for p in pages if not p.get("recordObject")]}}
    if brand.get("logo"):
        site["page"]["logo"] = brand["logo"]
    catalog_path = pathlib.Path(org.get("catalog") or "")
    if org.get("catalog") and not catalog_path.is_absolute():
        catalog_path = config_path.parent / catalog_path
    version = ftkversion.from_catalog(json.loads(catalog_path.read_text())) if org.get("catalog") and catalog_path.is_file() else None
    if version:
        site["ftkVersion"] = version
    if siteprops.supports(version) is False:
        notes.append(f"Flow Tool Kit {version} in the org: {siteprops.needs_line(['the Text and Heading blocks', 'Heading Level', 'the Record Card and pill colours', 'the object choice for Insert Field'])}; the canvas leaves them out")
    elif siteprops.supports(version, siteprops.NEEDS_511) is False:
        notes.append(f"Flow Tool Kit {version} in the org: {siteprops.needs_line(list(siteprops.FEATURES_511))}; leave them out of the design")
    elif not version:
        notes.append(f"Flow Tool Kit version unknown until flow-tool-kit:org-catalog's field read: the canvas may use the {siteprops.NEEDS} blocks, and the build needs {siteprops.NEEDS} or later "
                     f"({siteprops.NEEDS_511} for {', '.join(siteprops.FEATURES_511)})")
    if assets:
        site["assets"] = assets
    if any(page.get("recordObject") for page in pages):
        notes += [pageplan.ONE_PAGE_PER_OBJECT[args.site_type], *pageplan.RECORD_PAGE_LIMITS]
    if args.site_type == "lwr" and any("guest" in page["audience"] for page in pages):
        notes.append("Before drawing, for these visitors who are not signed in: " + siteprops.GUEST_BUTTON_FIX)
    if org.get("edition_source") == "assumed":
        notes.append("The edition was assumed paid; ask once which edition the org has before designing record pages")
    for key, on in (org.get("platforms") or {}).items():
        if on and key in PLATFORM_PAGES:
            notes.append(PLATFORM_PAGES[key])
    if org and "portal" in audiences and (org.get("platforms") or {}).get("person_accounts") is None:
        # flow-tool-kit:org-catalog's first read leaves person accounts to its field read: never a guess either way
        site["unread"] = ["person_accounts"]
        notes.append(PERSON_ACCOUNTS_UNREAD)
    if site["edition"] == "free":
        notes.append("Free edition: blocks on a record page read Account, Contact, Case, Lead and Form Template records only, and a repeater's "
                     "cards need an object free forms use (Account, Contact, Lead, Case, Campaign, Form Submission)")
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "pages").mkdir(exist_ok=True)
    target.write_text(json.dumps(site, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {target}")
    for name, draft in drafts.items():
        path = site_dir / "pages" / f"{name}.json"
        if path.exists():
            notes.append(f"{path} was there and is kept: give its sections and states this plan")
            continue
        path.write_text(json.dumps(draft, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {path}: {len(draft['sections'])} sections to write" + (f", {len(draft['_design']['states'])} record states, each needing its record values" if draft["_design"].get("states") else ""))
    for line in notes:
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
