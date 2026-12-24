"""How many show/hide rules the original has and the design has, said in the reply when they differ, with where the others went (issue 734).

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
    nowhere, hidden, always, other, compared = 0, 0, [], [], {}
    for rule in ir.get("conditions") or []:
        key = rule.get("element_id")
        of = [q for q in ([key] if key in {f.get("id") for f in ir.get("fields") or []} else _under(ir, key)) if q in shown]
        if not of:
            nowhere += 1
        elif grouprules.unseen(rule, ir) or not any(shown[q][0] for q in of) and unseen(rule):
            hidden += 1
        elif not any(shown[q][0] for q in of):
            always += [shown[q][1].rstrip(" :*") for q in of if shown[q][1]]
        elif rule.get("action") != "require":
            other += grouprules.waiting(rule, check)
            for q in of:
                compared.setdefault(q, []).append(grouprules.coded(rule, check))
    # The same rules only when the design shows each question neither more nor less often: every rule compared, both ways
    other += [q for q, rules in compared.items() if q in check.form.placed and (None in rules or not all(grouprules.implies(rules, r, owner) for r in grouprules.held(check, q)))]
    differ = [x for x in dict.fromkeys(shown[q][1].rstrip(" :*") for q in dict.fromkeys(other) if q in shown) if x and x not in always]
    always = list(dict.fromkeys(always))
    out = f"Your original has {counts[2]} show and hide rules and this design has {counts[1]}."
    if nowhere:
        out += f" {nowhere} of the original's {'is' if nowhere == 1 else 'are'} on parts that are not questions on this form."
    if hidden:
        out += f" {hidden} {'reads' if hidden == 1 else 'read'} a value people never see, so this design leaves {'it' if hidden == 1 else 'them'} out."
    if always:
        named = ", ".join(always[:MOST]) + (f" and {len(always) - MOST} more" if len(always) > MOST else "")
        out += f" Always shown here, where the original shows {'it' if len(always) == 1 else 'them'} by a rule: {named}."
    if differ:
        named = ", ".join(differ[:MOST]) + (f" and {len(differ) - MOST} more" if len(differ) > MOST else "")
        out += f" I could not match the rules on {'this one' if len(differ) == 1 else 'these'} to your original's, so check when {'it shows' if len(differ) == 1 else 'they show'}: {named}."
    elif not nowhere and not hidden and not always:
        out += " Each question still shows when your original shows it: the rules are the same ones, written fewer times."
    return out
