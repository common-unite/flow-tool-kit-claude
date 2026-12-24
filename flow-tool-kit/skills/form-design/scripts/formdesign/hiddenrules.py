"""A show rule the original decides by a value people never see, and what this form decides it by instead (issue 712).

A FormAssembly page showed its "you are a member already" notice when a hidden box was ticked by a prefill. The design showed it when a
visible answer was exactly "Current", and nothing said that the condition had become a narrower one. Each draw compares the source's rules
with the plan's and names it in ``changes_from_source``: the lines this module wrote (they carry ``rule_read``) are written again on every
draw, nobody else's are touched.

Python 3 standard library only.
"""
from __future__ import annotations

import re

from . import built, conditions, controller, grouprules, planrules

JOINS = re.compile(r"\s+(?:or|and)\s+", re.I)
OPPOSITE = {"!=": "==", "EXCLUDES": "INCLUDES"}  # told in one line with the parts that show on the same answer


def _conditions(rule) -> list[dict]:
    return [c for c in (rule or {}).get("conditions") or [] if isinstance(c, dict)]


def _effective(rule, level: str) -> list[dict]:
    """A rule's conditions, each with "hides": whether the part is hidden, not shown, while it holds. Read from the rule as the build writes
    it, the one conditions.describe says on the canvas: a question's rule only ever shows it, a section's or a page's can hide."""
    held = _conditions(rule)
    hides = bool(held) and built.rule({**rule, "conditions": held}, level)["mode"] == "hideWhen"
    return [{**c, "hides": hides} for c in held]


def _named(plan: dict, held: list[dict], rule) -> list[dict]:
    """Each condition with the source id of the question it reads, also one that names it by its field."""
    return [c if c.get("source_id") else {**c, "source_id": (controller.question(plan, c, (rule or {}).get("object") or "") or {}).get("source_id")} for c in held]


def _clip(text, limit: int) -> str:
    text = " ".join(str(text or "").split()).strip(" :*")
    return text if len(text) <= limit else text[:limit - 3].rsplit(" ", 1)[0] + "..."


def _hidden_words(rule: dict, visible: list[str]) -> str:
    """The part of the source's rule that reads what nobody sees, in the read's own words."""
    whole = " ".join(str(rule.get("reads_as") or "").split())
    parts = [p.strip(" ()") for p in JOINS.split(re.sub(r"\bNOT\b", "", whole))]
    own = [p for p in parts if p and not any(v and v in p for v in visible)]
    return _clip((own[0] if own else whole).replace('"', "'"), 70)


def found(plan: dict, ir: dict) -> list[dict]:
    """[{"key", "change", "why"}]: each answer that stands in for a hidden value, then each hidden part of a rule this form leaves out."""
    import starter_plan  # the source's structure, read the way the starter reads it
    from . import sourcecheck

    source, form = sourcecheck.Source(ir), sourcecheck.Plan(plan)
    by_option, every = starter_plan.option_owners(ir), {str(f.get("id")): f for f in ir.get("fields") or []}
    rules = [r for r in ir.get("conditions") or [] if r.get("action") != "require"]
    owners = {id(r): [str(by_option.get(ref, (ref,))[0]) for ref in r.get("references") or []] for r in rules}
    governs = {id(r): set(source.governed(r.get("element_id"))) for r in rules}
    stands_in, left_out, shown, index = {}, {}, {}, conditions.field_index(plan)
    for rule in rules:
        hidden = [o for o in owners[id(rule)] if not planrules.seen_in_source(every.get(o) or {})]
        if not hidden:
            continue
        visible = [str((every.get(o) or {}).get("label") or "").strip(" :*") for o in owners[id(rule)] if o not in hidden]
        words = _hidden_words(rule, visible)
        placed = [i for i in source.ids if i in governs[id(rule)] and i in form.placed]
        always = [i for i in placed if not any(x.get("condition") for x in (*form.placed[i], form.page.get(id(form.placed[i][0])) or {}))]
        if always and grouprules.unseen(rule, ir):  # nothing on this form decides it: these questions always show (issue 726)
            shown.setdefault(words, {"key": str(rule.get("element_id")), "ids": {}})["ids"].update(dict.fromkeys(always))  # one line a hidden value, not one a rule
        for sid in [i for i in source.ids if i in governs[id(rule)] and i in form.placed]:
            section, field = form.placed[sid]
            read = set().union(*(owners[id(r)] for r in rules if sid in governs[id(r)]))
            asked = _named(plan, _effective(field.get("condition"), "field"), field.get("condition"))
            held = asked + [c for at in (section, form.page.get(id(section)) or {}) for c in _named(plan, _effective(at.get("condition"), "section"), at.get("condition"))]
            others = [c for c in held if c.get("source_id") and str(c["source_id"]) not in read and c.get("value") not in (None, "")]
            own = any(c in others for c in asked)  # the question's own rule, or its section's or page's
            title = _clip(field.get("label") if own else sourcecheck.title_of(section) or field.get("label"), 60)
            if any(str(c.get("source_id")) in owners[id(rule)] for c in held):  # the part people see is here, the hidden part is not
                left_out.setdefault(str(rule.get("element_id")), {"title": _clip(field.get("label"), 60), "words": words})
                continue
            for c in others:
                op = str(c.get("operator") or "==")
                at = stands_in.setdefault((str(c["source_id"]), OPPOSITE.get(op, op), str(c["value"])), {"shown": [], "other": [], "words": words})
                into = at["other" if (op in OPPOSITE) != c["hides"] else "shown"]
                at["value"] = conditions.shown_value(c, index)
                at["said"] = conditions.said({**c, "operator": OPPOSITE.get(op, op)}, index)
                if title not in into:
                    into.append(title)
    out = []
    for (sid, op, value), at in stands_in.items():
        names, also = at["shown"] or at["other"], at["other"] if at["shown"] else []
        more = f" (and {len(names) - 1} more)" if len(names) > 1 else ""
        rest = f", {len(also)} other part{'s' if len(also) > 1 else ''} only when it {'does' if op in ('INCLUDES', 'CONTAINS') else 'is'} not" if also else ""
        # only an equality needs the exact wording; the other operators are said as the canvas's own tag says them (issue 716)
        said = f"is exactly “{_clip(at['value'], 40)}”" if op == "==" else at["said"]
        so = f", so any other wording counts as not “{_clip(at['value'], 40)}”" if op == "==" else ", whatever else is chosen with it" if op == "INCLUDES" else ""
        label = _clip((every.get(sid) or {}).get("label") or "another answer", 50)
        out.append({"key": f"{sid}={value}" if op == "==" else f"{sid} {op} {value}",
                    "change": f"“{names[0]}”{more} {'shows' if at['shown'] else 'hides'} only when “{label}” {said}{rest}{so}. "
                              f"Your original decides it by a value people never see ({at['words']})",
                    "why": "this form does not hold that hidden value, so the nearest answer it has decides"})
    out += [{"key": sid, "change": f"“{at['title']}” shows by the answers on this form alone. Your original also shows it by a value people never see ({at['words']})",
             "why": "this form does not hold that hidden value"} for sid, at in left_out.items()]
    for words, at in shown.items():
        first, more = _clip(form.placed[next(iter(at["ids"]))][1].get("label"), 60), len(at["ids"]) - 1
        out.append({"key": at["key"], "change": f"“{first}”{f' and {more} more' if more else ''} always show{'' if more else 's'}. "
                                                f"Your original decides that by a value people never see ({words})",
                    "why": "this form does not hold that hidden value", "always": True})
    return out


def apply(plan: dict, ir: dict | None) -> list[str]:
    """Write one changes_from_source line for each, in place of the last draw's. Returns what changed."""
    if not planrules.has_source_form(plan) or not ir or not ir.get("conditions"):
        return []
    held = plan.get("changes_from_source") or []
    kept = [c for c in held if not (isinstance(c, dict) and c.get("rule_read"))]
    lines = [{"change": f["change"], "why": f["why"], "kind": "web", "rule_read": f["key"], **({"always_shown": True} if f.get("always") else {})} for f in found(plan, ir)]
    if kept + lines == held:
        return []
    plan["changes_from_source"] = kept + lines
    return [f"changes_from_source: {line['change']} ({line['why']})" for line in lines] or ["changes_from_source: no rule reads a hidden value any more"]
