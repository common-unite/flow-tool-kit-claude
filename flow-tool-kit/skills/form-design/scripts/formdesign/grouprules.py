"""The original's show rule on a group of questions, on the form's first draw (issue 726).

The starter carries a rule on one question and on a whole page. A FormAssembly form also puts rules on a fieldset ("show this address
unless the box above is ticked, and only for two of the garden types"), and each came out as a difference for the chat to fix in a second
draw while the person waited. The draw now carries them, on the sections and questions as they stand in the plan:

    apply(plan, ir)      a section whose every question the group holds gets the rule; else each of its questions there does. A question
                         with a rule of its own keeps it and gets the group's beside it, since the package holds one rule per question.
    unseen(rule, ir)     whether a rule comes down to a value people never see (a hidden box a prefill or a script set). No draw can
                         carry that one: the form has no such value. hiddenrules.py says it in changes_from_source.

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import itertools
import re

from . import agerule, conditions as rulewords, planrules
import checked  # noqa: E402  the shared lib, on the path through planrules


def _hidden(ir: dict) -> dict:
    """{question id: its value on opening} for each question nobody sees, one the source works out left aside: its value can follow
    an answer people do give."""
    return {str(f.get("id")): str(f.get("default_value") or "").strip().lower() for f in ir.get("fields") or []
            if not planrules.seen_in_source({**f, "label": "any"}) and not f.get("calculation")}  # one the read has no words for is seen


def settled(tree, by_option: dict, hidden: dict):
    """The rule's tree with each hidden value as the form opens with it: True or False when nothing people answer is left in it."""
    if not isinstance(tree, dict):
        return tree
    if tree.get("ref"):
        owner, value = by_option.get(tree["ref"], ("", ""))
        return hidden[owner] == value.lower() if owner in hidden else tree
    if tree.get("op") == "not":
        inner = settled(tree.get("operand"), by_option, hidden)
        return not inner if isinstance(inner, bool) else {**tree, "operand": inner}
    if tree.get("op") not in ("and", "or"):
        return tree
    parts, stops = [settled(p, by_option, hidden) for p in tree.get("operands") or []], tree["op"] == "or"
    if stops in [p for p in parts if isinstance(p, bool)]:
        return stops
    left = [p for p in parts if not isinstance(p, bool)]
    return not stops if not left else left[0] if len(left) == 1 else {**tree, "operands": left}


def unseen(rule: dict, ir: dict) -> bool:
    import starter_plan

    tree = rule.get("tree") or (rule["references"] and {"ref": rule["references"][0]} if len(rule.get("references") or []) == 1 else {})
    return isinstance(settled(tree, starter_plan.option_owners(ir), _hidden(ir)), bool)


def _logic(rule: dict, start: int = 0) -> str:
    """A rule's logic over its conditions numbered from start + 1."""
    count = len(rule["conditions"])
    if rule.get("type") == "CUSTOM":
        return re.sub(r"\d+", lambda n: str(int(n[0]) + start), str(rule.get("custom") or ""))
    return (" OR " if rule.get("type") == "OR" else " AND ").join(str(start + n) for n in range(1, count + 1))


def both(own: dict, group: dict) -> dict:
    """A question's own rule and its group's as the one rule it can hold."""
    conditions = [*own["conditions"], *group["conditions"]]
    out = {**own, "label": "Shown by the answers chosen", "show_when": f"({own.get('show_when')}) and ({group.get('show_when')})", "conditions": conditions}
    if all(r.get("type") == "AND" or len(r["conditions"]) == 1 for r in (own, group)):
        return {**out, "type": "AND"}
    return {**out, "type": "CUSTOM", "custom": f"({_logic(own)}) AND ({_logic(group, len(own['conditions']))})"}


def _parsed(rule: dict, owner: dict):
    """A plan's rule as ("and" | "or", parts), ("not", part) or (question, value, whether it is one answer of several), read by the question's
    source id, else by its field: a second address's switch has no source id. None for logic that cannot be read."""
    leaves = []
    for c in rule.get("conditions") or []:
        # an age is its birthdate's, whichever Contact's field it is written on so far: a draw settles that after this (agerule.apply, issue 817)
        who = str(c.get("source_id") or c.get("age_of") and f"the age of {c['age_of']}" or owner.get(checked.bare(c.get("field"))) or checked.bare(c.get("field")))
        op, value = str(c.get("operator") or "=="), str(c.get("value") if c.get("value") is not None else "").strip().lower()
        away = op in ("!=", "EXCLUDES", "FALSE", "NOTBLANK")
        if op in ("TRUE", "FALSE"):
            value = "true"
        elif op in ("BLANK", "NOTBLANK"):
            value = "(blank)"
        elif op in ("==", "!=") and value == "false":
            away, value = not away, "true"
        elif op not in ("==", "!=", "INCLUDES", "EXCLUDES"):
            value = f"{op} {value}"
        leaf = (who, value, op in ("==", "!="))
        leaves.append(("not", leaf) if away else leaf)
    kind = str(rule.get("type") or "AND").upper()
    if kind != "CUSTOM":
        out = ("or" if kind == "OR" else "and", tuple(leaves))
    else:
        marks = re.findall(r"\d+|[()]|AND|OR|NOT", str(rule.get("custom") or "").upper())

        def one():
            mark = marks.pop(0)
            if mark == "NOT":
                return ("not", one())
            if mark == "(":
                inner = joined("OR")
                marks.pop(0)
                return inner
            return leaves[int(mark) - 1]

        def joined(word: str):
            part = one if word == "AND" else (lambda: joined("AND"))
            parts = [part()]
            while marks and marks[0] == word:
                marks.pop(0)
                parts.append(part())
            return parts[0] if len(parts) == 1 else (word.lower(), tuple(parts))

        try:
            out = joined("OR")
        except (IndexError, ValueError):
            return None
        if marks:
            return None
    return ("not", out) if rule.get("mode") == "hideWhen" else out


def _leaves(tree) -> set:
    if tree[0] in ("and", "or") and isinstance(tree[1], tuple):
        return set().union(*(_leaves(p) for p in tree[1]))
    return _leaves(tree[1]) if tree[0] == "not" and len(tree) == 2 else {tree}


def _true(tree, on: set) -> bool:
    if tree[0] in ("and", "or") and isinstance(tree[1], tuple):
        return (all if tree[0] == "and" else any)(_true(p, on) for p in tree[1])
    return not _true(tree[1], on) if tree[0] == "not" and len(tree) == 2 else (tree[0], tree[1]) in on


def _conjuncts(tree) -> list:
    if tree[0] == "and" and isinstance(tree[1], tuple):
        return [x for p in tree[1] for x in _conjuncts(p)]
    if tree[0] == "or" and isinstance(tree[1], tuple):
        return _conjuncts(tree[1][0]) if len(tree[1]) == 1 else [("or", tuple(sorted(tree[1], key=repr)))]
    return [tree]


MOST_CASES = 20000  # answers tried before two rules are only compared as they are written


def implies(held: list, rule: dict, owner: dict) -> bool:
    """Whether what is shown under every rule of `held` is shown only when `rule` holds. The logic is compared, over every answer the
    questions they read can have: a rule that reads one of the same questions is not the same rule (issue 726, second review)."""
    trees, wanted = [t for t in (_parsed(r, owner) for r in held if isinstance(r, dict) and r.get("conditions")) if t], _parsed(rule, owner)
    if wanted is None or not trees:
        return False
    have = [c for t in trees for c in _conjuncts(t)]
    left = [c for c in _conjuncts(wanted) if c not in have]
    if not left:
        return True
    values, single = {}, {}
    for who, value, one in set().union(*(_leaves(t) for t in (*trees, *left))):
        values.setdefault(who, set()).add(value)
        single[who] = single.get(who, True) and one
    cases, count = [], 1
    for who, found in values.items():
        several = [frozenset()] + [frozenset({(who, v)}) for v in sorted(found)]
        if not single[who] and len(found) <= 14:
            several = [frozenset((who, v) for v in some) for n in range(len(found) + 1) for some in itertools.combinations(sorted(found), n)]
        count *= len(several)
        if count > MOST_CASES or not single[who] and len(found) > 14:
            return False
        cases.append(several)
    for chosen in itertools.product(*cases):
        on = set().union(*chosen)
        if all(_true(t, on) for t in trees) and not all(_true(c, on) for c in left):
            return False
    return True


def _tree(rule: dict) -> dict:
    tree = rule.get("tree") or ({"ref": rule["references"][0]} if len(rule.get("references") or []) == 1 else {})
    return tree if isinstance(tree, dict) else {}


def _reads(rule: dict, by_option: dict) -> set:
    """The questions the original's rule reads, "" for a choice the read has no question for."""
    def refs(tree) -> set:
        if not isinstance(tree, dict):
            return set()
        return {tree["ref"]} if tree.get("ref") else set().union(refs(tree.get("operand")), *(refs(p) for p in tree.get("operands") or []))
    return ({str(w.get("source_id") or "") for w in rule.get("when") or []}
            | {str(by_option.get(r, ("",))[0]) for r in refs(rule.get("tree")) | set(rule.get("references") or [])})


def coded(rule: dict, check) -> dict | None:
    """The original's rule as the plan writes one, on the questions this form asks; None when one of them is not on it or it cannot be written."""
    import starter_plan

    ir = check.source.ir
    if rule.get("when"):  # a fillable PDF's script, read as conditions already
        out = starter_plan.when_condition(rule, {i: f["field"] for i, (_, f) in check.form.placed.items() if f.get("field")})
        for c in (out or {}).get("conditions") or []:  # the script's words, on a question whose field may hold its own value for them
            if "value" in c:
                c["value"] = rulewords.stored_value(check.form.placed[c["source_id"]][1], c["value"])
        return out
    tree = _tree(rule)
    if not tree:
        return None
    by_option = starter_plan.option_owners(ir)
    tree = settled(tree, by_option, _hidden(ir))
    asked = {i: f for i, (_, f) in check.form.placed.items() if f.get("field")}
    return agerule.kept(check.form.plan, starter_plan.page_condition({"tree": tree}, by_option, asked), check.source.governed(rule.get("element_id"))) if isinstance(tree, dict) else None


def owners(check) -> dict:
    """{a field's own name: the source question it is on}."""
    return {checked.bare(f.get("field")): i for i, (_, f) in reversed(list(check.form.placed.items())) if f.get("field")}


def held(check, sid: str) -> list:
    """Every rule a question is shown by: its own, its section's, its page's and its address's."""
    section, field = check.form.placed[sid]
    return [r for r in (field.get("condition"), section.get("condition"), check.page_rule(sid), check.row_rule(sid)) if r]


def waiting(rule: dict, check) -> list[str]:
    """The questions of an original's rule that this form shows without it. A rule this form cannot write is met by nothing: another rule on
    the question is not that rule. Only one the read has in words alone cannot be compared, and any rule of the question's own stands for it."""
    import starter_plan

    ids = [i for i in check.source.governed(rule.get("element_id")) if i in check.form.placed]
    written = coded(rule, check)
    if written is None:
        reads = _reads(rule, starter_plan.option_owners(check.source.ir))
        compared = rule.get("when") or _tree(rule) or any(r not in check.form.placed for r in reads)
        if not compared or unseen(rule, check.source.ir):
            return [i for i in ids if not held(check, i)]
        return [i for i in ids if i not in reads]
    owner = owners(check)
    reads = {str(c.get("source_id") or c.get("age_of") or owner.get(checked.bare(c.get("field")))) for c in written["conditions"]}
    return [i for i in ids if i not in reads and not implies(held(check, i), written, owner)]


def _joined(own: dict | None, group: dict, owner: dict) -> dict:
    return copy.deepcopy(group) if not own or implies([group], own, owner) else both(own, group)


def apply(plan: dict, ir: dict | None) -> list[str]:
    if not ir or not ir.get("conditions") or not planrules.has_source_form(plan) and planrules.is_built(plan):  # a description's too: its rules were dropped with a warning alone (issue 796)
        return []
    from . import sourcecheck

    check, out = sourcecheck.Check(plan, ir), []
    source, form = check.source, check.form
    if source.unread("conditions"):
        return []
    carried = list((plan.get("intake") or {}).get("group_rules") or [])  # once each: an edit the person asked for later is never undone here
    owner = owners(check)
    for rule in ir["conditions"]:
        key = str(rule.get("element_id"))
        if rule.get("action") == "require" or key in source.by_id or key in carried or form.stated.get(f"rule.missing:{key}"):
            continue  # a question's own rule is the starter's, or recorded as always shown
        written = coded(rule, check)
        ids = waiting(rule, check) if written else []
        done, wrote = set(), False
        for sid in ids:
            section, field = form.placed[sid]
            if id(section) in done:
                continue
            here = {str(f["source_id"]) for f in section.get("fields") or [] if f.get("source_id")}
            at = section if here <= set(ids) else None
            if at is None:
                row = check.address_of(sid)[:1]
                field = at = form.placed[row[0]][1] if row and row[0] in form.placed else field
                if implies(held(check, sid), written, owner):
                    continue  # its address's row took the rule just now
            own = at.get("condition")
            if at.get("required_when") or own and (not own.get("conditions") or own.get("mode") not in (None, "showWhen")):
                continue
            at["condition"] = _joined(own, written, owner)
            wrote = True
            if at is section:
                done.add(id(section))
            out.append(f"{key}: the original's rule on a group of questions ({written['show_when']}) is on {str(field.get('label'))!r}"
                       + (" and its section" if at is section else ""))
        if wrote:
            plan.setdefault("intake", {})["group_rules"] = carried = [*carried, key]
    return out
