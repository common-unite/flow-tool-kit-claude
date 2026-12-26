"""A part of the form shown by a person's age, as the package can keep it (issue 796).

A brief said a parent signs when the camper is under 18. The read had the rule, and the design had no way to write it: the parent's section was drawn for everyone. An age rule is the package's
calculated age, not blank and compared with a number (shared/standards/form-always-rules.md, Ages), and the birthdate it is worked out from recalculates as it is answered, or the part shows only after a save.

    compared(words)             ("<", 18) of "under 18", by form-migrate's own reader; None for words that give no age ("a minor"): nobody's age is guessed
    tests(sid, op, years)       the two conditions of the rule, each with the question it reads (`age_of`)
    apply(plan)                 on every draw, once each question has its field: the rule reads the age of the person that birthdate is about, and the question recalculates. A birthdate that is
                                no Contact's has no calculated age, so its rule cannot be kept: it is taken off and the reply says so (`unsettled_rules`)

Python 3 standard library only.
"""
from __future__ import annotations

import re

from . import planrules  # it puts the shared lib on the path
from . import peoplerows
import fieldmeaning as fm

AGE = re.compile(r"Contact([12])_Age_Calculated__c$")
BIRTHDATE = re.compile(r"^Contact([12])_Birthdate__c$")
RECALCULATE = "triggerFormulaRecalculation__c"
TURNED = {"<": ">=", ">=": "<"}


def compared(words) -> tuple[str, int] | None:
    import starter_plan  # here: it puts form-migrate's scripts on the path

    if starter_plan.dateparts() is None:
        return None
    from formmigrate import conditions
    return conditions.age_comparison(str(words or ""))


def of(question: dict | None, words) -> tuple[str, int] | None:
    """The age these words give, where the question asks a date."""
    return compared(words) if (question or {}).get("control") == "DateInput" else None


def tests(sid, op: str, years: int, equal: bool = True) -> list[dict]:
    name = "FlowToolKit__Contact1_Age_Calculated__c"  # whose it is, once the question has its field (`apply`)
    return [{"field": name, "operator": "NOTBLANK", "age_of": sid}, {"field": name, "operator": op if equal else TURNED[op], "value": str(years), "age_of": sid}]


def named(op: str, years: int) -> str:
    return f"Under {years}" if op == "<" else f"{years} or older"


def _born(plan: dict, rows: dict | None = None):
    """(which of the form's two Contacts, the question) of each birthdate a calculated age is worked out from. A row of a repeating section is a submission of its own, so its age is read by a
    question of those very rows (`rows`: the section that question is in) and by nothing else on the form."""
    components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            if peoplerows.repeats(section) and section is not rows:
                continue
            comp = components.get(section.get("component")) or {}
            maps = (comp.get("form_template_mapping") or {}).get("fields") or {}
            for f in section.get("fields") or []:
                if f.get("control") != "DateInput" or not f.get("field"):
                    continue
                on = fm.object_key(f.get("object") or comp.get("object"))
                name = f["field"] if on == fm.object_key(None) else maps.get(f["field"])
                hit = BIRTHDATE.match(str(name or "").replace("*__", fm.N).removeprefix(fm.N)) if name and not (f.get("new_field") and on == fm.object_key(None)) else None
                if hit:
                    yield hit[1], f


def born(plan: dict, rows: dict | None = None) -> list[tuple[str, dict]]:
    return list(_born(plan, rows))


def kept(plan: dict, rule: dict | None, ids: list = ()) -> dict | None:
    """A rule as it reads on this form, None where an age in it follows no birthdate the package works one out from. `ids`: the questions it is on."""
    homes = [s for page in plan.get("pages") or [] for s in page.get("sections") or [] if any(str(f.get("source_id")) in ids for f in s.get("fields") or [])]
    slots = {str(f.get("source_id")): slot for slot, f in born(plan, homes[0] if len(homes) == 1 else None)}
    ages = [c for c in (rule or {}).get("conditions") or [] if c.get("age_of")]
    if any(str(c["age_of"]) not in slots for c in ages):
        return None
    for c in ages:
        c["field"] = f"{fm.N}Contact{slots[str(c['age_of'])]}_Age_Calculated__c"
    return rule


def _holders(plan: dict):
    """(the part, what it is, its key, its name, the key its rule is under, the section it is a question of)."""
    for n, page in enumerate(plan.get("pages") or []):
        yield page, "page", n, page.get("Page_Label__c") or f"Page {n + 1}", "condition", None
        for section in page.get("sections") or []:
            yield section, "section", section.get("component"), section.get("Header_Title__c") or section.get("Title__c") or "A section", "condition", None
            for f in section.get("fields") or []:
                for key in ("condition", "required_when"):
                    yield f, "question", f.get("source_id"), f.get("label"), key, section


def apply(plan: dict) -> list[str]:
    out: list = []
    labels = {str(f.get("source_id")): str(f.get("label") or "").strip(" :*") for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or []}
    read: list = []  # the questions an age is worked out from
    for part, what, which, label, key, rows in _holders(plan):
        if not isinstance(rule := part.get(key), dict):
            continue
        by = {str(f.get("source_id")): (slot, f) for slot, f in born(plan, rows)}
        ages = [c for c in (rule or {}).get("conditions") or [] if isinstance(c, dict) and AGE.search(str(c.get("field") or ""))] if isinstance(rule, dict) else []
        lost = next((c["age_of"] for c in ages if c.get("age_of") and c["age_of"] not in by), None)
        if lost is not None and not planrules.is_built(plan):
            limit = next((c for c in ages if c.get("age_of") == lost and c.get("value")), {})
            words = f"“{labels.get(lost) or lost}” gives an age of {'under ' + str(limit.get('value')) if limit.get('operator') == '<' else str(limit.get('value')) + ' or older'}"
            part.pop(key)
            row = {"what": what, "which": which, "label": str(label or "").strip(), "source_rule": words}
            if row not in (plan.get("unsettled_rules") or []):
                plan.setdefault("unsettled_rules", []).append(row)
            out.append(f"{label}: shown to everyone for now, because no calculated age follows {labels.get(lost) or lost}")
            continue
        for c in ages:
            name = f"{fm.N}Contact{by[c['age_of']][0]}_Age_Calculated__c" if c.get("age_of") in by else c["field"]
            if c["field"] != name:
                c["field"] = name
                out.append(f"{label}: its rule reads {name}")
            read += [f for sid, (slot, f) in by.items() if sid == c.get("age_of") or not c.get("age_of") and slot == AGE.search(name)[1]]
    for f in read:
        if (f.get("config") or {}).get(RECALCULATE) is not True:
            f.setdefault("config", {})[RECALCULATE] = True
            out.append(f"{f.get('label')}: {RECALCULATE} is on, so what an age shows follows the answer at once")
    return out
