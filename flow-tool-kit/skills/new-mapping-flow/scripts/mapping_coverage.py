#!/usr/bin/env python3
"""How many of a form's fields reach the record it converts to: "10 of 23 fields reach the Contact", and which do not.

    python3 mapping_coverage.py <template.json> --object Contact [--automations automations.json] [--follow-up] [--json]

A conversion rule on the template says only that a record is made. It says nothing about which answers arrive on it, so
this is counted for every form that should create or update a record, a rule already there or not. mapping_plan.py counts
it from plan.json; this command counts it for a form that has no plan, from what the discovery read in the org
(references/form-template-discovery.md):

    {"template": {"name": "Volunteer Application", "edition": "paid",
                  "conversion_rules": "Contact1;Contact1 \U0001f449 Set Mailing Address"},
     "fields": [{"label": "Email", "object": "Contact", "field": "Email", "section": "About you"},
                {"label": "Shirt size", "object": "FlowToolKit__Form_Submission__c", "field": "FlowToolKit__Text_Question_1__c"}],
     "maps": [{"object": "Contact", "apply_to": "FlowToolKit__Contact_1__c", "fields": {"Email": "FlowToolKit__Contact1_Email__c"}}],
     "transform": [{"object": "Contact", "target": "Description", "source": "FlowToolKit__Text_Question_2__c"}],
     "object_fields": ["Email", "Birthdate"]}

The count is the form's own mapping. What else in the org makes the record is submission_automations.py's to read: with its report
(--automations) the answers an active flow already carries count too, and the text says what makes the record today. Without it the text
says that is not known yet, and nothing may be said about what is or is not created today.

A field reaches the record when its form's Form Template Mapping carries it (Apply Submission Field Maps fills it), when
the packaged step's own Transform reads the staging field it sits on, or when a Transform row names it. A built-in
signature (its print, drawing and date) counts as one field, and so does an address: its parts, never the compound too.
--follow-up prints only the follow-up list: the fields to map, the fields to create, the deploy. Exit 0 always; 2 bad input.
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import patterns  # noqa: E402  the design system's common sections, with where each part goes on its record

N = "FlowToolKit__"
HAND = "\U0001f449"
# What the packaged conversion steps' Transforms read, by Conversion Rules value: {staging field: target field}
# (the catalog's own targets, on each part of a common section: patterns.targets, never listed here)
def _read(obj: str, start: str = "") -> dict:
    return {k: v for k, v in patterns.targets(obj, by_conversion=True).items() if k.startswith(start)}


ADDRESS = {p["field"]: p["maps_to"]["Lead"] for p in patterns.parts("address") if p.get("maps_to")}
PACKAGED = {"Contact1": ("Contact", _read("Contact", "Contact1_")), "Contact2": ("Contact", _read("Contact", "Contact2_")),
            "Account": ("Account", _read("Account")), "Lead1": ("Lead", _read("Lead"))}
ADDRESS_RULES = {"Contact1": ("Mailing", "Other"), "Contact2": ("Mailing", "Other"), "Account": ("Billing", "Shipping")}
ROUTE = ("Packaged route (paid edition): map each field on its form's Form Template Mapping tab in Form Builder, and keep the packaged conversion "
         "flow. It runs Form Submission | Apply Submission Field Maps after its Transform, which fills every field the Transform left empty. "
         "No custom flow is needed for a field a map can carry.")
FREE_ROUTE = ("Free edition: the answers sit on Form Submission fields, and the conversion flow's Transform maps each one to its target. "
              "The flow still runs Form Submission | Apply Submission Field Maps after the Transform.")
NOT_QUESTIONS = {"RichText", "DisplayText", "Image", "Divider", "Banner"}
SIGNATURE = re.compile(r"^(?:Electronic_)?(.*Signature)(?:_Print|_Date)?__c$")


def bare(name) -> str:
    return str(name or "").replace(N, "").replace("*__", "")


def split_rules(rules) -> list[str]:
    if isinstance(rules, str):
        rules = re.split(r"[;\n]", rules)
    return [r.strip() for r in rules or [] if r and r.strip()]


def packaged_targets(obj: str, rules: list[str]) -> dict:
    """{staging field: target} the packaged steps for this object read, address groups only when their rule is on."""
    out = {}
    for rule, (target, fields) in PACKAGED.items():
        if target != obj or not any(r == rule or r.startswith(rule + " ") for r in rules):
            continue
        out.update(fields)
        for group in ADDRESS_RULES.get(rule, ()):
            if any(r.startswith(rule + " ") and r.endswith(f"Set {group} Address") for r in rules):
                out.update({k: group + v for k, v in ADDRESS.items()})
    return out


def questions(fields) -> list[dict]:
    """One entry per question: display elements left out, a signature block once, an address by its parts or, with no
    parts, as itself."""
    fields = [f for f in fields or [] if f.get("field") and f.get("control") not in NOT_QUESTIONS and not f.get("ux_only")]
    names = {(bare(f.get("object")), bare(f["field"])) for f in fields}
    out, seen = [], set()
    for f in fields:
        obj, name = bare(f.get("object")), bare(f["field"])
        compound = re.match(r"^(\w*)Address$", name)
        if compound and any((obj, compound.group(1) + part) in names for part in ("Street", "City", "State", "PostalCode", "Country")):
            continue
        signature = SIGNATURE.match(name)
        key = (obj, signature.group(1) if signature else name, None if signature else f.get("section"))
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    return out


def by_automation(automations: dict | None, obj: str) -> dict:
    """{submission field: (the object's field, the flow)} an active flow carries onto `obj`, from submission_automations.py's report. Only a
    flow that starts on Form Submission: another object's $Record can have a field of the same name, and it is no answer."""
    out = {}
    for entry in (automations or {}).get("automations") or []:
        if bare(entry.get("on")) != "Form_Submission__c":
            continue
        for w in entry["writes"]:
            for target, source in w["fields"].items() if w["object"] == obj and w["does"] != "deletes" else ():
                if str(source).startswith("$Record."):
                    out.setdefault(bare(str(source).removeprefix("$Record.")), (target, entry["label"]))
    return out


def coverage(fields, obj: str, *, maps=(), rules=(), transform=(), edition: str = "paid", object_fields=None, automations=None) -> dict:
    """How many of the form's questions reach `obj`, how each does, and which do not."""
    active = by_automation(automations, obj)
    rules = split_rules(rules)
    own_maps = [m for m in maps or [] if bare(m.get("object")) == bare(obj)]
    by_own = {bare(own): sub for m in own_maps for own, sub in (m.get("fields") or {}).items()}
    by_submission = {bare(sub): own for m in own_maps for own, sub in (m.get("fields") or {}).items()}
    staged = packaged_targets(bare(obj), rules)
    rows = {bare(part): t.get("target") for t in transform or [] if bare(t.get("object")) == bare(obj)
            for part in str(t.get("source") or "").split(" + ") if part}
    known = None if object_fields is None else {bare(f) for f in object_fields}
    reached, missing = [], []
    for f in questions(fields):
        name, label = bare(f["field"]), f.get("label") or f["field"]
        entry = {"label": label, "field": f["field"], "section": f.get("section")}
        on_target = bare(f.get("object")) == bare(obj)
        if name in rows:
            reached.append({**entry, "target": rows[name], "how": "a Transform row"})
        elif on_target and name in by_own:
            reached.append({**entry, "target": f["field"], "how": "Form Template Mapping"})
        elif not on_target and name in by_submission:
            reached.append({**entry, "target": by_submission[name], "how": "Form Template Mapping"})
        elif not on_target and name in staged:
            reached.append({**entry, "target": staged[name], "how": "the packaged flow's Transform"})
        elif not on_target and name in active:
            reached.append({**entry, "target": active[name][0], "how": f"the active flow {active[name][1]}"})
        else:
            exists = None if known is None else (name in known or re.sub(r"__c$", "", name) in known)
            missing.append({**entry, "exists_on_target": exists, "why": ("its form has no map row for it" if on_target
                                                                        else "it stays on the submission: no map and no Transform reads it")})
    rule_on = any(any(r == rule or r.startswith(rule + " ") for r in rules) for rule, (t, _) in PACKAGED.items() if t == bare(obj))
    total = len(reached) + len(missing)
    return {"object": obj, "reached_count": len(reached), "total": total, "rule_enabled": rule_on,
            "line": f"{len(reached)} of {total} fields reach the {obj}", "complete": not missing, "reached": reached, "missing": missing,
            "route": ROUTE if edition != "free" else FREE_ROUTE, "today": what_makes_it(automations, obj)}


def what_makes_it(automations: dict | None, obj: str) -> str:
    if automations is None:
        return (f"What else in the org makes a {obj} from a submission is not read yet: run submission_automations.py --object {obj} before saying anything about "
                "what is, or is not, created today.")
    import submission_automations  # beside this file
    return submission_automations.today(automations, obj)


def text(result: dict) -> str:
    lines = [result["line"] + "."]
    if not result["rule_enabled"] and result["object"] in {t for t, _ in PACKAGED.values()}:
        lines.append(f"The template has no conversion rule that makes a {result['object']}: turn one on for the packaged conversion to make it.")
    if result["missing"]:
        lines.append("Not reaching it: " + "; ".join(m["label"] for m in result["missing"]) + ".")
        lines.append("A conversion rule on the template makes the record. It does not carry these answers.")
    lines += [result["today"], result["route"]]
    return "\n".join(lines)


def follow_up(result: dict, alias: str = "<org-alias>") -> list[str]:
    """The follow-up list, with nothing left to answer: what to map, what to create, the deploy."""
    obj, missing = result["object"], result["missing"]
    to_map = [m["label"] for m in missing if m["exists_on_target"]]
    to_create = [m["label"] for m in missing if m["exists_on_target"] is False]
    unknown = [m["label"] for m in missing if m["exists_on_target"] is None]
    lines = []
    if to_map:
        lines.append(f"Fields to map (the {obj} already has them): " + "; ".join(to_map) + ".")
    if unknown:
        lines.append(f"Fields to map, or to create on {obj} first (the org's {obj} fields were not read): " + "; ".join(unknown) + ".")
    if to_create:
        lines.append(f"Fields to create on {obj}, then map: " + "; ".join(to_create) + ".")
    if to_create or unknown:
        lines.append(f"Deploy: the new {obj} fields and their permission set (`sf project deploy start --target-org {alias}`), then the maps in Form Builder.")
    if missing:
        lines.append("Mechanism: Form Template Mapping, filled by Form Submission | Apply Submission Field Maps in the packaged flow; no custom flow.")
    return lines or [f"Nothing: every field reaches the {obj}."]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="How many of a form's fields reach the record it converts to")
    parser.add_argument("template", help="the discovery's JSON: template, fields, maps, transform, object_fields")
    parser.add_argument("--object", default="Contact", help="the record the form should create or update (default Contact)")
    parser.add_argument("--follow-up", action="store_true", help="print only the follow-up list")
    parser.add_argument("--org-alias", default="<org-alias>")
    parser.add_argument("--automations", help="submission_automations.py's report for this org")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        data = json.loads(pathlib.Path(args.template).read_text(encoding="utf-8"))
        automations = json.loads(pathlib.Path(args.automations).read_text(encoding="utf-8")) if args.automations else None
        template = data.get("template") or {}
        result = coverage(data["fields"], args.object, maps=data.get("maps"), rules=template.get("conversion_rules"),
                          transform=data.get("transform"), edition=template.get("edition") or "paid", object_fields=data.get("object_fields"),
                          automations=automations)
    except (OSError, ValueError, KeyError, AttributeError) as error:
        print(f"mapping_coverage: cannot read {args.template}: {error!r}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({**result, "follow_up": follow_up(result, args.org_alias)}, indent=1, ensure_ascii=False))
    elif args.follow_up:
        print("\n".join("- " + line for line in follow_up(result, args.org_alias)))
    else:
        print(text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
