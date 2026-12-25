#!/usr/bin/env python3
"""A reusable block that is a common section (an address, an emergency contact, a signature...), built in one step from the
design system's pattern (issue 719). Python 3 standard library only; never touches an org.

    python3 scripts/commonblock.py "<the block, in the person's words>" --out <component.json>
                               [--name API_Name] [--title "Heading"] [--with "Email"] [--without "Relationship"] [--label "Phone=Daytime phone"]
                               [--required "Email"] [--optional "Phone"] [--statement "I agree=<the consent's words>"]

The pattern (design-system/patterns/common-sections.json) gives the parts, their order, controls, widths, required marks and
packaged Form Submission fields. Words that name only some of the parts ("a photo consent") take only those, and an optional
part nobody asked is left out and named (patterns.asked_parts, the brief's own rule); the person's own words change it through the options, each repeatable and naming a part by
its label. It writes the choices beside the component (<component>.choices.json), builds the component from them with the
Python Form Builder and checks it, exactly as `component.py build` does. A question the pattern has no part for is added to
the choices file, then `component.py build <choices> --out <component.json>`.

Exit codes: 0 built and clean, 1 the check found errors, 2 bad input, 3 the words name no common section (design the block as usual).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import component  # noqa: E402  the build and check, one copy (it puts the plugin's shared/lib on the path)
import patterns  # noqa: E402  the design system's common sections
import siblings  # noqa: E402

sys.path.insert(0, siblings.find(str(HERE.parent), "build-template", subdir="scripts", markers=["fieldmap.py"]))
import fieldmap  # noqa: E402  the one table from a plan field to package keys, shared with build-template

NS = "FlowToolKit__"
WHOLE = {"signature": "a signature is its printed name, date and pad, always all three",
         "address": "Flow Tool Kit draws an address with its street, city, state and postal code together; only Country can be left out"}


class Refused(ValueError):
    """A change the block cannot take, in plain words."""


def _find(fields: list, label: str) -> dict:
    wanted = label.strip().lower()
    found = [f for f in fields if f["label"].lower() == wanted] or [f for f in fields if wanted and wanted in f["label"].lower()]
    if len(found) != 1:
        raise Refused(f"{label!r} names {'no part' if not found else 'more than one part'} of this block; its parts: "
                      + ", ".join(f["label"] for f in fields))
    return found[0]


def _pair(text: str) -> tuple[str, str]:
    part, sep, words = text.partition("=")
    if not sep or not words.strip():
        raise Refused(f"{text!r} needs the part, an equals sign and the words: \"Phone=Daytime phone\"")
    return part, words.strip()


def changed(pattern: str, fields: list, args, left: list) -> list[dict]:
    """The parts with the person's own words applied, in the pattern's order. `left`: the labels the words leave out; the
    ones no --with brings back stay in it."""
    for label in args.with_ or []:
        back = _find(fields, label)["label"]
        left[:] = [x for x in left if x != back]
    fields = [f for f in fields if f["label"] not in left]
    for label in args.without or []:
        part = _find(fields, label)
        if pattern in WHOLE and part.get("variant") != "Country":
            raise Refused(f"{part['label']} stays: {WHOLE[pattern]}")
        fields = [f for f in fields if f is not part]
    if not fields:
        raise Refused("nothing is left to ask in this block")
    renamed = [(_find(fields, part), words) for part, words in map(_pair, args.label or [])]
    said = [(_find(fields, part), words) for part, words in map(_pair, args.statement or [])]
    marks = [(_find(fields, label), value) for value, labels in ((True, args.required), (False, args.optional)) for label in labels or []]
    for part, value in marks:
        for f in fields if pattern == "address" else [part]:  # an address is required, or not, as one
            f["required"] = value
    for part, words in said:
        if part.get("variant") != "attestation":
            raise Refused(f"{part['label']} is not a consent, so it has no statement")
        part["attestation_text"] = words
    for part, words in renamed:
        part["label"] = words
    for part in fields:
        if part.get("variant") == "attestation" and pattern != "consents":
            part.setdefault("attestation_text", part["label"])  # the box says its own label, inside the card
    return fields


def choice(f: dict) -> dict:
    """One part as a field choice: its type, words, required mark, widths and display settings (fieldmap, one table)."""
    settings = {k: v for k, v in fieldmap.package_keys(f).items() if k != "customLabel__c"}
    return {"field": patterns.api_name(f["field"]), "type": fieldmap.data_type(f), "label": f["label"],
            "required": bool(f.get("required")), "widths": [str(w) for w in f["widths"]], "settings": settings}


SHOWN_WHEN = {"TRUE": "FALSE", "FALSE": "TRUE", "==": "!=", "!=": "=="}  # a component's rule only shows


def rule_choice(rule: dict, key: str, asked: list) -> dict:
    """A pattern's show rule as the Form Builder's choice. A rule that hides is written as what shows it (one condition only)."""
    types = {patterns.api_name(f["field"]): fieldmap.data_type(f) for f in asked}
    hides = rule.get("mode") == "hideWhen"
    if hides and (len(rule["conditions"]) != 1 or rule["conditions"][0]["operator"] not in SHOWN_WHEN):
        raise Refused(f"the rule {rule.get('label')!r} hides on an answer a component's rule cannot turn round: write it as a show rule")
    label = rule["label"].replace("is the same", "is different") if hides else rule["label"]
    return {"key": key, "label": label, "type": rule.get("type") or "AND", "conditions": [
        {"field": name, "type": types.get(name, "boolean"), "operator": SHOWN_WHEN[c["operator"]] if hides else c["operator"],
         **({"value": c["value"]} if "value" in c else {})} for c in rule["conditions"] for name in [patterns.api_name(c["field"].removeprefix(NS))]]}


def asked_fields(pattern: str, variant: str | None, words: str) -> tuple[list[dict], list[str]]:
    """(the block's parts, the labels the words leave out). A liability waiver saves on the packaged field of its own."""
    fields = patterns.whole_parts(pattern, variant)
    if variant == "second_address":
        fields = [{**f, "field": f["field"] if f["field"] == "Id" else "Mailing_" + f["field"]} for f in fields]
    left = patterns.asked_parts(pattern, words, variant)[1] if variant in (None, "participant") else []
    if pattern == "consents" and not patterns.is_title(pattern, words) and "waiver" in patterns.consents_asked(words):
        fields.insert(1, dict(patterns.WAIVER_PART))
        if "agree" not in patterns.consents_asked(words):
            left = ["I agree", *left]
    return fields, left


def choices(pattern: str, variant: str | None, args, left: list) -> dict:
    """The block as the Python Form Builder's choices (boundary-shape-and-json.md, Build the JSON)."""
    shape = patterns.section(pattern) or {}
    own = next((v for v in shape.get("variants") or [] if v.get("id") == variant), {}) if variant else {}
    title = args.title or own.get("title") or shape.get("title") or pattern
    # A pattern's rule reads its own parts: one left out takes its rule, and the required mark behind it, along
    parts = [dict(f) for f in asked_fields(pattern, variant, args.block)[0]]
    marked = {f["field"]: f.get("required") for f in parts}
    fields = changed(pattern, parts, args, left)
    said = {f["field"] for f in fields if bool(f.get("required")) != bool(marked[f["field"]])}
    before = {f["field"]: f.get("required") for f in fields}
    patterns.ungated(fields)
    for f in fields:
        f["required"] = before[f["field"]] if f["field"] in said else f["required"]
    asks = [f for f in fields if f["field"] != "Id"]
    listed = ", ".join(f["label"][:1].lower() + f["label"][1:] for f in asks)
    kind = "address" if pattern == "address" else "input"
    rules = []
    built = []
    for f in fields:
        made = choice(f)
        own = f.get("condition") or f.get("required_when")  # never both (plan-pages-fields.md); fieldmap sets the second one's Display
        if own:
            known = next((x for x in rules if x["was"] == own), None)
            if known is None:
                known = {**rule_choice(own, f"rule{len(rules) + 1}", fields), "was": own}
                rules.append(known)
            made["rule"] = known["key"]
        built.append(made)
    sections = [{"type": kind, "title": title, "settings": {"showHeader__c": False}, "fields": built}]
    switch = patterns.switch_question(pattern, variant)
    if switch:  # the second address, only when it differs: the question first, then the address its answer hides
        switch["field"] = switch["field"].removeprefix(NS)
        switch["label"] = f"{title} is the same as the address above"
        rule = patterns.expand({"common_section": pattern, "common_variant": variant})["condition"]
        rules.append(rule_choice(rule, "different", [switch]))
        sections = [{"type": "input", "title": f"{title} question", "settings": {"showHeader__c": False}, "fields": [choice(switch)]},
                    {**sections[0], "rule": "different"}]
    return {"name": args.name or re.sub(r"\W+", "_", title).strip("_"), "label": title, "object": NS + "Form_Submission__c",
            "category": "Component(s)", "description": f"Collects {listed}. The answers are saved on the Form Submission."[:255],
            "sections": sections, "rules": [{k: v for k, v in x.items() if k != "was"} for x in rules]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("block", help="the block asked for, in the person's words")
    ap.add_argument("--out", required=True, help="the component JSON to write")
    ap.add_argument("--name", help="the component's API name, for its purpose (default: from its title)")
    ap.add_argument("--title", help="the block's title (default: the common section's)")
    ap.add_argument("--with", dest="with_", action="append", help="ask this part too, one the words left out")
    for flag, what in (("--without", "leave this part out"), ("--label", "ask this part in the person's words, PART=WORDS"),
                       ("--required", "this part must be answered"), ("--optional", "this part may be left blank"),
                       ("--statement", "a consent's own words, PART=WORDS")):
        ap.add_argument(flag, action="append", help=what)
    args = ap.parse_args(argv)
    if patterns.folder() is None:
        print("error: the design system's patterns folder was not found", file=sys.stderr)
        return 2
    pattern, variant = patterns.asked_block(args.block)
    if pattern is None:
        print(f"{args.block!r} is not one common section the catalog has fields for: choose its questions as usual, then component.py build")
        return 3
    left = asked_fields(pattern, variant, args.block)[1]
    own = {str(p["label"]) for p in patterns.whole_parts(pattern, variant)}
    extra = [p for p in patterns.asked_parts(pattern, args.block, variant)[0] if p not in own] if variant == "participant" else []
    if extra and len(left) == len(own) and not args.with_:  # "the camper's age only": never its name and birthdate instead (issue 741)
        print(f"{args.block!r} asks only {', '.join(extra)}, which the common section has no field for: choose its questions as usual, then component.py build")
        return 3
    try:
        made = choices(pattern, variant, args, left)
    except Refused as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    out = pathlib.Path(args.out)
    beside = out.with_name(out.stem + ".choices.json")
    beside.write_text(json.dumps(made, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    shape = patterns.section(pattern) or {}
    print(f"common section: {shape.get('title')}{' (' + variant + ')' if variant else ''}, "
          f"{len([f for s in made['sections'] for f in s['fields'] if f['field'] != 'Id'])} questions; choices in {beside}")
    if extra:
        print(f"asked, and the common section has no part for it: {', '.join(extra)}. Add it to {beside}, then component.py build")
    if left:
        print("not asked, add with --with: " + ", ".join(left))
    for rule in made["rules"]:
        print(f"built with the section's own rule: {rule['label']}")
    own = next((v for v in shape.get("variants") or [] if v.get("id") == variant), {})
    if own.get("when") and not own.get("if_different"):  # the question it depends on is the form's own, never the block's
        print(f"when it shows is the form's to say, on the section that uses it: {own['when']}")
    new = [f["field"] for f in made["sections"][-1]["fields"] if f["field"] != "Id" and not f["field"].startswith(NS)]
    if new:  # a guardian's own signature: the package has no field for it (form-design planrules.ROLE_FIELDS)
        print("create these fields on Form Submission before the component, after a yes: " + ", ".join(new))
    if shape.get("repeat"):
        print("one row per person: place it in a Repeater section, which holds the rows and their limits")
    if pattern == "consents" and not args.statement:
        print("say each consent's own words with --statement before it is used")
    return component.main(["build", str(beside), "--out", str(out)])


if __name__ == "__main__":
    raise SystemExit(main())
