#!/usr/bin/env python3
"""A site's shared record cards (site.json recordCards) as Form Components, so one change reaches every page (issue 595).

    python3 record_card.py choices --site _site/<slug> [--card <key>] --out <folder>
    python3 record_card.py created --site _site/<slug> --card <key> --name <component name> --target-org <alias>

choices  writes each card not yet in the org as a choices file for flow-tool-kit:build-form-component (component.py build), which
         makes the component JSON and creates it after its own yes. Nothing here writes to an org.
created  after that: reads the component back from the org, checks it is for the card's object, and writes its name into site.json,
         so every Repeater that names the card shows the component. A record component's name ends in _v0.

Python 3 standard library only.
"""
import argparse
import json
import pathlib
import re
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import apiname  # noqa: E402
import repeaterquery  # noqa: E402

COLLECTIONS = ("items", "buttons", "badges")


def colours(value, palette):
    """"$name" palette values as the colour itself: a component has no site palette to look one up in"""
    if isinstance(value, dict):
        return {k: colours(v, palette) for k, v in value.items()}
    if isinstance(value, list):
        return [colours(v, palette) for v in value]
    return palette.get(value[1:], value) if isinstance(value, str) and value.startswith("$") else value


def choices(key, entry, palette):
    """One shared card as build-form-component's choices: a form on the object with one Record Card section"""
    card = colours(dict(entry["card"], cardType=entry.get("cardType") or entry["card"].get("cardType") or "mediaTop"), palette)
    for name in COLLECTIONS:  # the card stores its collections as JSON strings
        if isinstance(card.get(name), list):
            card[name] = json.dumps(card[name], ensure_ascii=False)
    label = str(entry.get("label") or key.replace("-", " ").title() + " Card")[:40]
    return {"name": apiname.make(label, "Card", 40), "label": label, "object": entry["object"], "category": "Component(s)",
            "description": entry.get("description") or f"Shows one {entry['object']} record as a card on the site's pages. A change here reaches every page that lists these records.",
            "sections": [{"type": "recordCard", "title": label, "settings": {"showHeader__c": False, "Record_Card__c": json.dumps(card, ensure_ascii=False)}}]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("choices", "created"))
    ap.add_argument("--site", required=True)
    ap.add_argument("--card")
    ap.add_argument("--out")
    ap.add_argument("--name")
    ap.add_argument("--target-org")
    args = ap.parse_args(argv)
    path = pathlib.Path(args.site) / "site.json"
    site = json.loads(path.read_text(encoding="utf-8"))
    cards = site.get("recordCards") or {}
    if args.card and args.card not in cards:
        sys.exit(f"record_card.py: {args.card!r} is not in site.json recordCards ({', '.join(cards) or 'none'})")
    if args.command == "choices":
        if not args.out:
            ap.error("choices needs --out")
        wanted = {k: v for k, v in cards.items() if (k == args.card if args.card else not v.get("formQualifiedApiName") and not v.get("inline"))}
        out = pathlib.Path(args.out)
        for key, entry in wanted.items():
            if not entry.get("object") or not entry.get("card"):
                sys.exit(f"record_card.py: the card {key!r} needs its object and its card")
            out.mkdir(parents=True, exist_ok=True)
            file = out / f"{key}.choices.json"
            file.write_text(json.dumps(choices(key, entry, site.get("palette") or {}), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"{key}: {file}")
        print("Every shared card is in the org already, or stays on its page" if not wanted else
              "Next: flow-tool-kit:build-form-component builds and creates each one after its own yes; then record_card.py created")
        return 0
    if not (args.card and args.name and args.target_org):
        ap.error("created needs --card, --name and --target-org")
    made_for, error = repeaterquery.component_object(args.name, args.target_org)
    if error:
        sys.exit(f"record_card.py: {args.name} was not read from {args.target_org}: {error}. site.json is unchanged")
    if made_for is None:
        sys.exit(f"record_card.py: {args.target_org} has no Form Component named {args.name} (a record component's name ends in _v0). site.json is unchanged")
    if made_for != cards[args.card].get("object"):
        sys.exit(f"record_card.py: {args.name} is for {made_for}, and the card is for {cards[args.card].get('object')}. site.json is unchanged")
    cards[args.card]["formQualifiedApiName"] = args.name
    cards[args.card].pop("inline", None)
    path.write_text(json.dumps(site, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{args.card}: {args.name} is in {args.target_org}; every Repeater with recordCard {args.card!r} shows it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
