"""What became of the original's show and hide rules, said in the reply when the design has fewer: each in one group, so the parts add up (issues 734, 743).

The draw's check warned "14 show/hide rules in the plan, 25 in the source" and nobody told the person. Python 3 standard library only.
"""
from __future__ import annotations

import re

WARNED = re.compile(r"^(\d+) show/hide rules in the plan, (\d+) in the source")
MOST = 5


def _under(ir: dict, key) -> list[str]:
    """The questions a rule on this part of the source shows or hides."""
    parent = {n.get("id"): n.get("parent_id") for n in ir.get("structure") or []}
    out = []
    for f in ir.get("fields") or []:
        at, seen = f.get("section_id") or f.get("section_path"), set()
        while at is not None and at not in seen:
            if at == key:
                out.append(f.get("id"))
                break
            seen.add(at)
            at = parent.get(at)
    return out


def line(plan: dict, ir: dict | None, warnings: list) -> str:
    """One statement, "" when the draw's own check had nothing to say."""
    counts = next((m for m in map(WARNED.match, map(str, warnings)) if m), None)
    if not counts or not ir:
        return ""
    shown: dict = {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for f in [x for q in section.get("fields") or [] for x in [q, *((q.get("repeater") or {}).get("columns") or [])]]:
                if f.get("source_id"):
                    shown[f["source_id"]] = (bool(f.get("condition") or f.get("component_rule") or section.get("condition") or page.get("condition")), str(f.get("label") or ""))
    import starter_plan  # the source's structure, read the way the starter reads it
    from . import planrules
    by_option, every = starter_plan.option_owners(ir), {str(f.get("id")): f for f in ir.get("fields") or []}
    unseen = lambda rule: any(not planrules.seen_in_source(every.get(str(by_option.get(ref, (ref,))[0])) or {}) for ref in rule.get("references") or [])  # noqa: E731
    from . import grouprules, sourcecheck
    check = sourcecheck.Check(plan, ir)
    owner = grouprules.owners(check)
    rules = planrules.source_rules(ir)  # counted as the read's line counts them: one count in the whole reply (issue 743: 25, 14, 4 and 10)
    if not rules:
        return ""
    ids = {f.get("id") for f in ir.get("fields") or []}
    counted, always, other, compared = dict.fromkeys(("kept", "always", "hidden", "nowhere"), 0), [], [], {}
    for merged in rules:  # each rule is in one group: the parts add up to the whole
        found, names = set(), []
        for rule in merged:
            key = rule.get("element_id")
            of = [q for q in (rule.get("covers") or ([key] if key in ids else _under(ir, key))) if q in shown]
            if not of:
                found.add("nowhere")
            elif grouprules.unseen(rule, ir) or not any(shown[q][0] for q in of) and unseen(rule):
                found.add("hidden")
            elif not any(shown[q][0] for q in of):
                found.add("always")
                names += of
            else:
                found.add("kept")
                other += grouprules.waiting(rule, check)
                for q in of:
                    compared.setdefault(q, []).append(grouprules.coded(rule, check))
        where = next(k for k in counted if k in found)
        counted[where] += 1
        if where == "always":
            always += [shown[q][1].rstrip(" :*") for q in names if shown[q][1]]
        else:
            other += names  # part of a rule that is here: said as one to check
    # The same rules only when the design shows each question neither more nor less often: every rule compared, both ways
    other += [q for q, rules in compared.items() if q in check.form.placed and (None in rules or not all(grouprules.implies(rules, r, owner) for r in grouprules.held(check, q)))]
    differ = [x for x in dict.fromkeys(shown[q][1].rstrip(" :*") for q in dict.fromkeys(other) if q in shown) if x and x not in always]
    always = list(dict.fromkeys(always))
    one = lambda n, single, many: f"{n} {single if n == 1 else many}"  # noqa: E731
    out = f"Your original has {one(len(rules), 'show and hide rule', 'show and hide rules')}, and " + (
        "every one is on this form." if counted["kept"] == len(rules) else f"{one(counted['kept'], 'is', 'are')} on this form.")
    if counted["nowhere"]:
        out += f" {one(counted['nowhere'], 'shows', 'show')} questions that are not on it."
    if counted["hidden"]:
        out += f" {one(counted['hidden'], 'reads', 'read')} a value people never see, so this design leaves {'it' if counted['hidden'] == 1 else 'them'} out."
    if always:
        named = ", ".join(always[:MOST]) + (f" and {len(always) - MOST} more" if len(always) > MOST else "")
        out += f" {one(counted['always'], 'is', 'are')} not kept, and what {'it' if counted['always'] == 1 else 'they'} showed is always shown here: {named}."
    if differ:
        named = ", ".join(differ[:MOST]) + (f" and {len(differ) - MOST} more" if len(differ) > MOST else "")
        out += f" I could not match the rules on {'this one' if len(differ) == 1 else 'these'} to your original's, so check when {'it shows' if len(differ) == 1 else 'they show'}: {named}."
    elif counted["kept"] == len(rules):
        out += " Each question still shows when your original shows it."
    return out
