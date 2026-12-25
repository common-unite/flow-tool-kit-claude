"""The required-flag check: every placed question keeps the source's required flag, or the person confirmed the change.

form-migrate reads whether the source requires each question (``ir.json`` ``fields[].required``: true or false, absent
when the source does not say). The plan keeps it exactly (references/decisions.md). A plan field whose ``required``
differs is a change only the person can confirm, so it is asked in ``questions`` until the answer is recorded on the
field as ``required_change``, the person's reason in a few words:

    {"source_id": "q4", "label": "Date of birth", "required": false,
     "required_change": "the person keeps it optional: some volunteers never give it"}

A signature is required, an assumption listed with the draft: ``assume_signatures`` writes it on every signature pad the
plan draws, unless the source says it is optional or the person answered (``required_change``). A source that only leaves
the mark off does not say so, and is no difference to ask about.

A source field in ``dropped`` is already decided. ``problems(plan, ir)`` returns (errors, warnings).
"""
from __future__ import annotations

import json
import re

from . import conditions, sensitive
import addressparts  # noqa: E402  the shared lib, on the path through conditions

SAYS_OPTIONAL = re.compile(r"\b(optional|not required|if you (wish|like|choose|want)|may be left blank)\b", re.I)
SIGNATURE_ASSUMED = "signature_required"


def word(required: bool) -> str:
    return "required" if required else "optional"


def says_optional(source: dict | None) -> bool:
    """True when the source's own words say the question may be left blank. A missing required mark says nothing."""
    return any(SAYS_OPTIONAL.search(str((source or {}).get(key) or "")) for key in ("label", "label_as_printed", "help_text"))


def assume_signatures(plan: dict, ir: dict | None) -> list[str]:
    """Every signature pad is required, in place, and listed as an assumption. Returns one line per pad changed. A pad in a
    component the org already has keeps that component's own setting."""
    sources = {f.get("id"): f for f in (ir or {}).get("fields") or []}
    existing = {c.get("key") for c in plan.get("components") or [] if c.get("decision") in ("reuse", "update")}
    lines = []
    for _, section, field in conditions.iter_fields(plan):
        if (field.get("control") != "SignaturePad" or field.get("required") or section.get("component") in existing
                or str(field.get("required_change") or "").strip() or says_optional(sources.get(field.get("source_id")))):
            continue
        field["required"] = True
        lines.append(f"{field.get('field')}: required True (a signature is required: an assumption, listed with the draft)")
        taken = plan.setdefault("intake", {}).setdefault("gap", {}).setdefault("defaults_taken", [])
        if SIGNATURE_ASSUMED not in taken:
            taken.append(SIGNATURE_ASSUMED)
    return lines


def _address_marks(plan: dict, ir: dict) -> dict:
    """{the source id on an address's row: whether the source requires any of that address's questions}. Flow Tool Kit's Address takes one setting for the whole address, its row's
    (sourcecheck reads it the same way), so a street that may be left empty beside a city that may not is no difference to ask about."""
    asked = {f.get("id"): f.get("required") for f in ir.get("fields") or []}
    out = {}
    for section in (s for p in plan.get("pages") or [] for s in p.get("sections") or []):
        for kind, run in addressparts.groups(section.get("fields") or []):
            row = next((f for f in run if f.get("control") == "Address" and addressparts.plan_variant(f) == "Address" and f.get("source_id")), None)
            said = [asked[f["source_id"]] for f in run if isinstance(asked.get(f.get("source_id")), bool)]
            if kind == "address" and row and said:
                out[row["source_id"]] = any(said)
    return out


def problems(plan: dict, ir: dict | None) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    if not ir:
        return errors, warnings
    placed = conditions.by_source_id(plan)
    marks = _address_marks(plan, ir)
    dropped = {d.get("source_id") for d in plan.get("dropped") or []}
    asked = json.dumps(plan.get("questions") or [])
    for source in ir.get("fields") or []:
        wanted = marks.get(source.get("id"), source.get("required"))
        field = placed.get(source.get("id"))
        if not isinstance(wanted, bool) or field is None or source.get("id") in dropped:
            continue  # the source does not say, or the source-field check reports a question neither placed nor dropped
        if bool(field.get("required")) == wanted or str(field.get("required_change") or "").strip():
            continue
        if field.get("ux_only") or (field.get("control") == "Address" and field.get("variant") != "Address"):
            continue  # an address part takes its row's one required mark (the package reads the row; sourcecheck says so too)  # the second address's switch (issue 476): a checkbox that only shows or hides, never required to tick
        if field.get("control") == "SignaturePad" and field.get("required") and not says_optional(source):
            continue  # required as an assumption (assume_signatures): the source only leaves the mark off
        where = (f"source field {source['id']} ({sensitive.shown(source)!r}) is {word(wanted)} in the source and "
                 f"{word(not wanted)} in the plan")
        if re.search(rf"(?<!\w){re.escape(source['id'])}(?!\w)", asked):
            warnings.append(f"{where}: the person's answer is still open; record it as required_change on the field")
        else:
            errors.append(f"{where}: keep the source's flag, or ask the person in a question naming {source['id']} "
                          "and record the answer as required_change on the field")
    return errors, warnings
