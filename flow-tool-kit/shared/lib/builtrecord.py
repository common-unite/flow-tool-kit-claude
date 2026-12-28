"""What the plan says of its sections, kept true to what is drawn and built (issue 726). After a build the plan's ledger still said "matched"
for two components the form reuses, and a decision said "maximum 99" for a Repeater the form has with two rows.

    sections(plan)   each section, in order: its title, its common section, and whether it is new, matched or reused, and with what
    rows(plan)       each decision that says how many rows a Repeater has says the rows its section has
    built(plan)      both, once the form is in the org: a section of the ledger that was drawn another way keeps that as `drawn`

Python 3 standard library only.
"""
from __future__ import annotations

import re

import repeating
import rulelogic

MOST = 99  # the Repeater's own most: "as many as they need"
_ROWS = re.compile(r"^(?P<title>.+?) is a Repeater: each row asks every question on the page, .*?; a Table would show")


def title_of(section: dict) -> str:
    return str(section.get("Header_Title__c") or section.get("Title__c") or "")


def _plain(text) -> str:
    """A title without the number its page prints before it."""
    return re.sub(r"^\W*\d+\W+", "", " ".join(str(text or "").split())).casefold()


def _all(plan: dict) -> list:
    return [s for p in plan.get("pages") or [] for s in p.get("sections") or []]


def sections(plan: dict) -> list[dict]:
    components, out = {c.get("key"): c for c in plan.get("components") or []}, []
    for s in _all(plan):
        c = components.get(s.get("component")) or {}
        match = c.get("library_match") or {}
        how = "reused" if c.get("decision") == "reuse" else "matched" if match.get("name") else "new"
        out.append({"title": title_of(s), "common": s.get("common_section") or "", "how": how, "with": "" if how == "new" else c.get("name") or match.get("name") or ""})
    return out


def how_many(section: dict) -> str:
    """How many rows a Repeater's section gives, in words, by the limits the form really uses: 0 is ten, not set is the field's default."""
    try:
        least, most = section.get("Min__c"), repeating.section_most(section.get("Max__c"))
        least = repeating.DEFAULT_MIN if least in (None, "") else int(float(least))
    except (TypeError, ValueError):
        return ""
    if most >= MOST:
        return f"with room for as many as they need (maximum {most})"
    if least == most:
        return f"with {most} row{'' if most == 1 else 's'}, no more and no fewer"
    return f"with {f'{least} to {most}' if least else f'up to {most}'} rows"


def rows(plan: dict) -> list[str]:
    """Each decision put right, as it says it now."""
    changed, theirs = [], {}
    for s in _all(plan):
        if (s.get("Component_Type__c") or s.get("component_type")) == "Repeater":
            theirs.setdefault(_plain(title_of(s)), s)
            theirs.setdefault(_plain(s.get("Title__c")), s)
    for d in plan.get("decisions") or []:
        said = _ROWS.match(str(d.get("what") or "")) if isinstance(d, dict) else None
        at = theirs.get(_plain(said["title"])) if said else None
        many = how_many(at) if at else ""
        if many:
            what = f"{said['title']} is a Repeater: each row asks every question on the page, {many}; a Table would show" + d["what"][said.end():]
            changed += [what] if what != d["what"] else []
            d["what"] = what
    return changed


def built(plan: dict) -> None:
    """A built form's plan says what was built, and that its rules were written in the way the package reads."""
    rows(plan)
    plan.setdefault("build", {})[rulelogic.FITS] = True
    ledger = plan.get("ledger")
    if not isinstance(ledger, dict) or not isinstance(ledger.get("sections"), list):
        return
    # A component that was offered and not taken is a section built new
    left = [{**x, "how": "new", "with": ""} if x["how"] == "matched" else x for x in sections(plan)]
    for held in ledger["sections"]:
        now = next((x for x in left if x["title"] == held.get("title")), None)
        if now is None:
            continue
        left.remove(now)
        if (held.get("how"), held.get("with")) != (now["how"], now["with"]):
            held.setdefault("drawn", held.get("how"))
            held.update(how=now["how"], **{"with": now["with"]})
