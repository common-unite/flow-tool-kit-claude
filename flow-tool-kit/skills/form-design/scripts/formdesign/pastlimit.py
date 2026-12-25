"""A control past what the design system recommends for its number of choices (issue 769).

Three rules, and no judgment of a script's on what the person meant:

1. **The first draw** draws the design system's own control, always (`at_first`). Where the chat marks that the person asked for another one (``grade | radio | asked`` in
   the spec), the reply offers it in one line. A mark that is wrong costs a line, never a limit. Where the source's own radio buttons became a dropdown, the reply says which.
2. **The person's yes, or any later ask, is an edit**: it is drawn, recorded (askedfor.py) and said, with its way back (`settle`, ``plan["past_limit"]``).
3. **A redraw changes no control**: a canvas from before these rules that holds twelve radio buttons keeps them until an edit names that question.

The offers and swaps of the first draw stay in ``plan["at_first"]`` until the first edit of the drawn design, so they are said in the first reply alone. The plan's question holds
the control that is drawn, and the build writes that one; these rows are read by the reply and by the notes' board only.

Python 3 standard library only.
"""
from __future__ import annotations

from . import askedfor, dslimits, ladder, planrules

STAFF_ONLY = "the two-list picker"


def _longer(plan: dict, page: dict, field: dict, one: str, other: str) -> int:
    """How much longer the page is with one treatment of a question than with another, on the boards as they are drawn (pagesplit._measure)."""
    from . import pagesplit  # here: it reads the plan's neighbours
    height = pagesplit._measure(plan)
    of = lambda variant: height(page, [{**s, "fields": [{**f, "variant": variant} if f is field else f for f in s["fields"]]}  # noqa: E731
                                       if any(f is field for f in s.get("fields") or []) else s for s in page.get("sections") or []])
    return of(one) - of(other)


def _public(plan: dict) -> bool:
    return "public" in str((plan.get("intake") or {}).get("audience") or "").lower()


def _past(plan: dict, f: dict) -> bool:
    return f.get("control") in ("Picklist", "MultiPicklist") and not dslimits.fits(f["control"], f.get("variant") or "standard", len(ladder.options(f)), _public(plan))


def _asked(plan: dict, f: dict) -> bool:
    return any(askedfor.holds(plan, "field", askedfor.field_id(f), k) for k in ("variant", "control"))


def mark(plan: dict, f: dict, asked: bool) -> str | None:
    """A control a spec line gives a question. Past its limit it is not drawn on the first canvas: kept on the question where the chat says the person asked for it, for
    the reply to offer. A line for the chat either way."""
    f.pop("asked_control", None)
    if not _past(plan, f):
        return None
    if asked:
        f["asked_control"] = f.get("variant") or "standard"
    drawn = _drawn(f["control"], f.get("variant") or "standard")
    says = "the reply offers it" if asked else 'when the person asked for it, the word "asked" on its line has the reply offer it'
    return f"{_label(f)} as {drawn} is past what the design system recommends for {len(ladder.options(f))} choices, so the first canvas has {BACK[f['control']]}: {says}"


BACK = {"Picklist": "a dropdown", "MultiPicklist": "check boxes"}


def _label(f: dict) -> str:
    return str(f.get("label") or f.get("field") or "a question").strip(" :*")


def _drawn(control: str, variant: str) -> str:
    return dslimits.PICKLIST_WORDS.get(variant, variant) if control == "Picklist" else STAFF_ONLY


def _questions(plan: dict):
    """(page, question) of each question whose control is this design's to choose: none of a matrix, a flow, a component or a section the org's own component draws."""
    reused = {c.get("key") for c in plan.get("components") or [] if c.get("decision") in ("reuse", "update")}
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            if not section.get("inner_type") and section.get("Component_Type__c") not in ("Flow", "Lightning Web Component") and section.get("component") not in reused:
                yield from ((page, f) for f in section.get("fields") or [])


def at_first(plan: dict, first: bool) -> list[str]:
    """The first draw's own rule: every control past its limit is the design system's, whoever set it."""
    lines = []
    for _, f in _questions(plan) if first and not planrules.is_built(plan) else []:
        if _past(plan, f):
            lines.append(f"{_label(f)}: {f.get('variant') or 'standard'} is past the design system's limit, so the first canvas has {BACK[f['control']]}")
            f["variant"] = dslimits.instead(f["control"])
    return lines


def said_first(plan: dict, ir: dict | None, first: bool, edited: bool) -> list[str]:
    """Writes ``plan["at_first"]`` as the first draw is drawn: what the person asked for that it does not have, and the source's own radio buttons it draws as a dropdown.
    The first edit of a drawn design takes it away: the reply to it is another one. A line when it changed."""
    was = plan.get("at_first")
    if not first:
        if edited:
            plan.pop("at_first", None)
            for _, f in _questions(plan):
                f.pop("asked_control", None)
        return ["what the first canvas offered is no longer offered"] if was and edited else []
    source, rows = {str(f.get("id")): f for f in (ir or {}).get("fields") or []} if planrules.has_source_form(plan) else {}, []
    for page, f in _questions(plan):
        control, variant, wanted = f.get("control"), f.get("variant") or "standard", f.get("asked_control")
        row = {"id": askedfor.field_id(f), "label": _label(f), "control": control, "choices": len(ladder.options(f))}
        if wanted and control in BACK and variant == dslimits.instead(control):
            rows.append({**row, "asked": wanted, "longer": _longer(plan, page, f, wanted, variant)})
        elif control == "Picklist" and variant == dslimits.LONG_LIST and row["choices"] > dslimits.HOUSE_RADIO and _radios(source.get(str(f.get("source_id")))):
            rows.append({**row, "source": "radio"})
    plan.pop("at_first", None)
    if rows and not planrules.is_built(plan):
        plan["at_first"] = rows
    return ["what the reply to the first canvas offers is written down"] if plan.get("at_first") != was else []


def _radios(asked: dict | None) -> bool:
    """The source shows every choice of this question at once, one of them picked."""
    return bool(asked) and str(asked.get("input_type") or asked.get("tag") or "").lower() in RADIOS and planrules.seen_in_source(asked)


RADIOS = ("radio", "choice-group", "scale", "linear_scale", "rating")


def settle(plan: dict) -> list[str]:
    """Write the rows as the plan is now; one line when they changed, so the plan that is drawn and kept has them."""
    before = plan.get("past_limit")
    out = []
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            for f in section.get("fields") or []:
                control, variant, ident = f.get("control"), f.get("variant") or "standard", askedfor.field_id(f)
                count = len(ladder.options(f))
                if not _past(plan, f) or not (_asked(plan, f) or askedfor.holds(plan, "field", ident, "options")):
                    continue
                back = dslimits.instead(control)
                out.append({"id": ident, "label": str(f.get("label") or "").strip(" :*"), "control": control, "variant": variant, "choices": count,
                            **({"most": dslimits.PICKLIST_MOST[variant]} if control == "Picklist" else {}), "recommended": back, "longer": _longer(plan, page, f, variant, back),
                            "why": "the person asked for it" if _asked(plan, f) else "the person gave it more choices"})
    if out:
        plan["past_limit"] = out
    else:
        plan.pop("past_limit", None)
    return ["what the person asked for past the design system's limits is written down"] if plan.get("past_limit") != before else []


def _said(row: dict) -> tuple[str, str]:
    """(how it is drawn and what the design system would do, why)."""
    if row["control"] != "Picklist":
        return STAFF_ONLY, "The design system uses check boxes on a public form, because the two-list picker is made for staff"
    drawn = _drawn(row["control"], row["variant"])
    why = f"{row['choices']} choices make the page {row['longer']} px longer" if row["longer"] > 0 else f"{row['choices']} choices are too many to take in at once"
    return drawn, f"The design system uses a dropdown above {row['most']} choices, because {why}"


def lines(plan: dict) -> list[str]:
    """For the reply: one line for each, with its way back; on the first canvas what the person asked for and does not see yet."""
    out = []
    for row in plan.get("past_limit") or []:
        drawn, why = _said(row)
        out.append(f"“{row['label']}” is drawn as {drawn}, as you asked. {why}. Say the word and I will switch it back." if row["why"] == "the person asked for it" else
                   f"“{row['label']}” is still drawn as {drawn}, now with {row['choices']} choices. {why}. Say the word and I will switch it.")
    for row in plan.get("at_first") or []:
        if row.get("asked"):
            drawn = _drawn(row["control"], row["asked"])
            longer = f" ({drawn} would make the page {row['longer']:,} px longer)" if row["longer"] > 0 else ""
            uses = f"With {row['choices']} choices the design system uses {BACK[row['control']]}" if row["control"] == "Picklist" else f"On a public form the design system uses {BACK[row['control']]}"
            out.append(f"You asked for {drawn} on {row['label']}. {uses}{longer}. Say the word and I will make {'them' if drawn.endswith('buttons') else 'it'} {drawn}.")
    return out


def swaps(plan: dict) -> str:
    """For the first reply, in either look: the source's own radio buttons that are a dropdown here."""
    rows = [f"{row['label']} ({row['choices']} choices)" for row in plan.get("at_first") or [] if row.get("source")]
    named = f"{', '.join(rows[:-1])} and {rows[-1]}" if len(rows) > 1 else "".join(rows)
    return (f"Your original shows every choice at once on {named}. This form has a dropdown there, which is what the design system uses for a longer list. "
            f"Say which you want as radio buttons and I will change {'it' if len(rows) == 1 else 'them'}.") if rows else ""


def note(plan: dict, field: dict) -> str | None:
    """The same for whoever builds it, None for a question inside the limits."""
    row = next((r for r in plan.get("past_limit") or [] if r["id"] == askedfor.field_id(field)), None)
    if row is None:
        return None
    drawn, why = _said(row)
    return f"Drawn as {drawn} because {row['why']}: keep it. {why}"
