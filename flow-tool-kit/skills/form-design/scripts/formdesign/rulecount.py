"""What became of the original's show and hide rules, said in the reply when the design has fewer: each in one group, so the parts add up (issues 734, 743).

The draw's check warned "14 show/hide rules in the plan, 25 in the source" and nobody told the person. Python 3 standard library only.
"""
from __future__ import annotations

import re

from . import planrules  # noqa: F401  it puts the shared lib on the path
import checked  # noqa: E402
import reusedcomponent  # noqa: E402  names in one phrase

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


def added(plan: dict, ir: dict, check) -> list[str]:
    """Each rule of this design the original does not have, as "<what> shows when <the answer>" (issue 748: a notice shown on a name being filled in stood in for a rule on a
    hidden value, and was counted among "14 rules from your original"). A rule is the original's when the original shows that very question by the answers it reads: a question
    another rule reads already ("Has a plot") is no reason that End date follows it too. One on the same question with another answer is `line`'s, as one to check."""
    import starter_plan
    from . import grouprules, planrules
    by_option, owner = starter_plan.option_owners(ir), grouprules.owners(check)
    every = [r for r in [*(ir.get("conditions") or []), *(r for merged in planrules.source_rules(ir) or [] for r in merged)] if r.get("action") != "require"]  # those the source states only in words too
    governs = lambda r: {str(i) for i in r.get("covers") or check.source.governed(r.get("element_id"))}  # noqa: E731
    theirs = [(governs(r), set(map(str, grouprules._reads(r, by_option)))) for r in every]
    unread = set().union(*(on for on, reads in theirs if not reads))  # words alone: a rule here can be that one
    asked = {str(f.get("id")) for f in ir.get("fields") or []}
    asks = lambda part: {str(f.get("source_id")): f for s in part.get("sections") or [part] for f in s.get("fields") or [s]}  # noqa: E731
    out = []
    for page in plan.get("pages") or []:
        parts = [(page, page.get("Page_Label__c") or page.get("Title__c") or page.get("title") or "A page")]
        for section in page.get("sections") or []:
            parts += [(section, section.get("Header_Title__c") or section.get("Title__c") or "A section"), *((f, f.get("label")) for f in section.get("fields") or [])]
        for part, name in parts:
            rule, here = part.get("condition"), asks(part)
            if not isinstance(rule, dict) or part.get("added") or planrules.persons_rule(rule, ir):
                continue
            reads = {str(c.get("source_id") or c.get("age_of") or owner.get(checked.bare(c.get("field"))) or "") for c in rule.get("conditions") or [] if isinstance(c, dict)}
            known = [i for i in here if i in asked]
            new = [i for i in known if i not in unread and not here[i].get("added") and not reads <= set().union(*(r for on, r in theirs if i in on))]
            if known and len(new) < len(known):  # the part holds what the original shows by it, and more
                names = [str(here[i].get("label") or "") for i in new]
            else:
                names = [str(name)] if reads and (known or not set(here) & unread and "" not in reads and not any(reads <= r for _, r in theirs)) else []
            out += [f"{x.rstrip(' :*')} shows when {str(rule.get('label') or 'its rule holds').rstrip('.')}" for x in names if x]
    return list(dict.fromkeys(out))


def line(plan: dict, ir: dict | None, warnings: list = ()) -> str:
    return told(plan, ir, warnings)[0]


def told(plan: dict, ir: dict | None, warnings: list = ()) -> tuple[str, str]:
    """(one statement, the same in the reply's few words), "" when every rule of the original is here as it was, none was added and the draw's own check had nothing to say. Two counts that are the same by
    chance say nothing (issue 748: 14 in the original, 3 of them left out, and 14 tags on the canvas)."""
    counts = next((m for m in map(WARNED.match, map(str, warnings)) if m), None)
    if not ir:
        return "", ""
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
    if rules is None or not rules and check.source.unread("conditions"):  # nobody could read them: not the same as an original that has none
        return "", ""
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
    always, more = list(dict.fromkeys(always)), added(plan, ir, check)
    brief = str((plan.get("source") or {}).get("platform") or "").lower() == "brief"
    if brief:  # no document came with it: the rules are the person's own words, which the design writes as real rules, and none is to be compared with another's (issue 814)
        differ = []
    if not (counts and rules and not brief or more) and counted["kept"] == len(rules):
        return "", ""
    one = lambda n, single, many: f"{n} {single if n == 1 else many}"  # noqa: E731
    named_more = f"{'; '.join(more[:MOST])}{f'; and {len(more) - MOST} more' if len(more) > MOST else ''}."
    some = lambda names: reusedcomponent.some([f"\u201c{x}\u201d" for x in names])  # noqa: E731
    does = lambda names, verb: verb + "s" if len(names) == 1 else verb  # noqa: E731
    short = " ".join([x for x in (
        always and f"{some(always)} always {does(always, 'show')} here, because I could not copy {'the rule you gave' if brief else 'your original’s rule'}.",
        more and f"I added {one(len(more), 'rule', 'rules')} {'you did not ask for' if brief else 'your original does not have'}: {more[0]}{f', and {len(more) - 1} more' if len(more) > 1 else ''}.",
        differ and f"Check when {some(differ)} {does(differ, 'show')}: I could not match your original’s rule.",
        counted["hidden"] and f"{one(counted['hidden'], 'rule of your original reads', 'rules of your original read')} a value people never see, so {'it is' if counted['hidden'] == 1 else 'they are'} left out.") if x][:2])
    if brief and counted["kept"] == len(rules):  # what was asked for is here, so only the design's own is news (issue 815)
        return f"I added {one(len(more), 'show and hide rule', 'show and hide rules')} you did not ask for: {named_more}", short
    whose = "The form was to have" if brief else "Your original has"
    out = f"{whose} no show and hide rules." if not rules else f"{whose} {one(len(rules), 'show and hide rule', 'show and hide rules')}, and " + (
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
    elif rules and counted["kept"] == len(rules):
        out += " Each question still shows when your original shows it."
    if more:
        out += f" {one(len(more), 'rule is', 'rules are')} added here, {'which you did not ask for' if brief else 'not in your original'}: {named_more}"
    return out, short
