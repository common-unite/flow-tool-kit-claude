"""The consistency pass: the house defaults every draw applies the same way, before the checks, so a design never depends
on who wrote the plan (a script or chat by hand) or how many times it was drawn. Running it twice changes nothing.

- **Typed answers:** a text box whose words say email, phone or date is FormattedInput email or phone, or DateInput.
- **Consents:** a single box whose words agree or name a consent, policy, waiver or terms is the consent checkbox
  (attestation, its words as the statement), never the toggle.
- **The address:** Street, City, State and ZIP asked as text questions are the Address component, in its own section: one
  row on Id and all five parts on the packaged mailing fields (form-type-rules, the one exception to the original look).
- **A parent or guardian signs in a section of their own**, never beside the respondent's questions.
- **Every signature block** (the respondent's and the guardian's) is Printed Name [8, 8, 12], Date [4, 4, 12], then the
  signature pad [12, 12, 12] on its own row, in that order (form-type-rules, Signature).
- **The guardian's age rule:** when the source says an age ("If Under 18", "18 or older") and asks the respondent's age as
  a two-choice question, the guardian's section shows when the answer says under 18. The rule records the source's words
  in `source_stated`, and the rule count takes it as the source's (planrules.stated_rules).

Separate check boxes of one question become one multi-select in the ladder (ladder.merge_runs), which every design draw
also runs. A plan handed to build-template (a `build` record) or build-template's own redraw (--keep-fields) is left as it
is: its fields may exist already. Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import re
import sys

from . import ladder, planrules, starterlook

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "_shared" / "lib"))
import addressparts  # noqa: E402

# A text box typed by its words, as a fillable PDF gives every box as text: an email, a phone, a date
TYPED = ((re.compile(r"\be-?mail\b", re.I), ("FormattedInput", "email")),
         (re.compile(r"\b(phone|mobile|cell|telephone)\b", re.I), ("FormattedInput", "phone")),
         (re.compile(r"\bdate\b|\bbirth ?date\b|\bdate of birth\b|\bDOB\b", re.I), ("DateInput", "standard")))


# The packaged Form Submission fields an address's five parts go on (the Address component, addressparts)
ADDRESS_FIELDS = {"Street": "FlowToolKit__Mailing_Street__c", "City": "FlowToolKit__Mailing_City__c",
                  "State": "FlowToolKit__Mailing_State_Province__c", "PostalCode": "FlowToolKit__Mailing_Postal_Code__c",
                  "Country": "FlowToolKit__Mailing_Country__c"}
STREET = re.compile(r"\b(street|address)\b", re.I)


def address_part(field: dict) -> str | None:
    """The address part a starter question asks by its words, or None."""
    label = str(field.get("label") or "").strip()
    if field.get("control") not in ("TextInput", "Picklist") or re.search(r"e-?mail|web", label, re.I):
        return None
    found = next((part for part, words in planrules.PART_LABELS if words.fullmatch(label)), None)
    return found or ("Street" if STREET.search(label) else None)


def address(page: dict) -> int:
    """Street, City, State and ZIP asked as questions are Flow Tool Kit's Address component, in its own section: one row and
    all five parts on the packaged mailing fields (an address with a part left out draws one blank box). The row carries the
    street question's words and id; each part its own question's. Questions beside it stay in their section, the address
    right after it."""
    out, changed = [], 0
    for section in page.get("sections") or []:
        found = [(f, address_part(f)) for f in section.get("fields") or []
                 if str(f.get("object") or section.get("object") or "Form_Submission__c").removeprefix("FlowToolKit__") == "Form_Submission__c"]
        found = [(f, part) for f, part in found if part]
        by_part = {}
        for f, part in found:
            by_part.setdefault(part, f)
        if len(by_part) < 2 or not ({"Street", "City"} & set(by_part)):
            out.append(section)
            continue
        taken = set(map(id, by_part.values()))
        changed += len(taken)
        street = by_part.get("Street") or next(iter(by_part.values()))
        required = any(f.get("required") for f in by_part.values())
        block = [{"source_id": street.get("source_id"), "label": street["label"], "object": "Form_Submission__c", "field": "Id",
                  "control": "Address", "variant": "Address", "widths": [12, 12, 12], "required": required,
                  "placement": "submission: the Address component, its five parts on the packaged mailing fields", "status": "supported"}]
        for part, name in ADDRESS_FIELDS.items():
            asked = by_part.get(part) if by_part.get(part) is not street else None
            block.append({**({"source_id": asked["source_id"]} if asked and asked.get("source_id") else {}),
                          "label": asked["label"] if asked else addressparts.LABELS[part], "object": "Form_Submission__c", "field": name,
                          "control": "Address", "variant": part, "widths": [12, 12, 12], "required": required,
                          "placement": "submission: a part of the Address component, on the packaged mailing field", "status": "supported"})
        others = [f for f in section["fields"] if id(f) not in taken]
        if others:
            out += [{**section, "fields": others}, {**{k: v for k, v in section.items() if k not in ("fields", "Header_Title__c", "Header_Subtitle__c", "Title__c",
                                                                                           "subtitle_source", "rich_text", "rich_text_collapsed")},
                                                    "Header_Title__c": "Address", "fields": block}]
        else:
            out.append({**section, "fields": block})
    page["sections"] = out
    return changed


AGE_WORDS = re.compile(r"\b(under (the age of )?18|18 or (older|over)|over 18|younger than 18)\b", re.I)
ADULT = re.compile(r"\b(18 or (older|over)|over 18)\b", re.I)


def guardian_rule(plan: dict, ir: dict | None) -> list[str]:
    """A parent or guardian signs only for a respondent under 18, when the source says so ("If Under 18", "18 or older")
    and asks the respondent's age as a choice: the guardian's section shows when that answer says under 18. It is the
    source's own rule, stated in words, so it records those words in `source_stated` (the rule count takes it as the
    source's). Nothing is added when the source states no age or asks no such question."""
    pages = planrules.pages(plan)
    said = AGE_WORDS.search(" ".join(planrules.source_texts(ir))) if ir else None
    if not said:
        return []
    asked = next(((f, o) for page in pages for section in page.get("sections") or [] for f in section.get("fields") or []
                  if f.get("control") == "Picklist" and AGE_WORDS.search(str(f.get("label") or ""))
                  for o in [ladder.options(f)] if len(o) == 2), None)
    if asked is None:
        return []
    field, options = asked
    adult = bool(ADULT.search(field["label"]))
    yes = next((o for o in options if re.match(r"\s*yes\b", o, re.I)), None)
    no = next((o for o in options if re.match(r"\s*no\b", o, re.I)), None)
    value = no if adult else yes
    if value is None:
        return []
    lines = []
    for p, page in enumerate(pages):
        for s, section in enumerate(page.get("sections") or []):
            if any(planrules._bare(f.get("field")) == planrules.GUARDIAN_FIELDS["pad"] for f in section.get("fields") or []) and not section.get("condition"):
                lines.append(f"pages[{p}].sections[{s}].condition: the guardian's section shows when {field.get('label')!r} is {value!r} "
                             f"(the source says {said.group(0)!r})")
                section["condition"] = {"label": "Applicant is under 18", "show_when": f"{field.get('source_id')} = {value}",
                                        "object": "Form_Submission__c", "mode": "showWhen", "type": "AND", "source_stated": said.group(0),
                                        "conditions": [{"field": field["field"], "operator": "==", "value": value,
                                                        "source_id": field.get("source_id")}]}
    return lines


def typed(field: dict) -> tuple[str, str] | None:
    """The control a text question's words give it (email, phone, date), or None."""
    return next((c for words, c in TYPED if words.search(str(field.get("label") or ""))), None)


def typed_controls(plan: dict) -> list[str]:
    lines = []
    for _, _, _, section, where in planrules._sections(plan):
        for i, f in enumerate(section.get("fields") or []):
            found = typed(f) if f.get("control") == "TextInput" and f.get("variant") in (None, "standard") else None
            if found:
                f["control"], f["variant"] = found
                if f["control"] == "DateInput":
                    f["widths"] = [4, 6, 12]
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} is {found[0]} {found[1]} (its words say so)")
    return lines


def consents(plan: dict) -> list[str]:
    lines = []
    for _, _, _, section, where in planrules._sections(plan):
        for i, f in enumerate(section.get("fields") or []):
            if f.get("control") == "Checkbox" and f.get("variant") in (None, "standard") and starterlook.CONSENT.search(str(f.get("label") or "")):
                f["variant"] = "attestation"
                f.setdefault("attestation_text", f.get("label"))
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} is the consent checkbox (attestation), never the toggle")
    return lines


def address_blocks(plan: dict) -> list[str]:
    lines = []
    for p, page in enumerate(planrules.pages(plan)):
        before = len(page.get("sections") or [])
        changed = address(page)
        if changed:
            lines.append(f"pages[{p}]: {changed} address question(s) are the Address component, its five parts on the packaged mailing fields")
            _components(plan, page, before)
    return lines


def _components(plan: dict, page: dict, before: int) -> None:
    """A section split off its section gets a component of its own: the same decision and object, its own key."""
    known = {c.get("key"): c for c in plan.get("components") or []}
    seen = set()
    for section in page.get("sections") or []:
        key = section.get("component")
        if key in seen and key in known:
            n = 2
            while f"{key}_{n}" in known:
                n += 1
            new = {**known[key], "key": f"{key}_{n}"}
            plan["components"].append(new)
            known[new["key"]] = new
            section["component"] = new["key"]
        seen.add(section.get("component"))


GUARDIAN_TITLE = "Parent or Guardian Signature"
PRINT_W, DATE_W, PAD_W = [8, 8, 12], [4, 4, 12], [12, 12, 12]


def guardian_sections(plan: dict) -> list[str]:
    """The guardian's own fields leave a section that holds anything else, into a section of their own right after it."""
    lines = []
    for p, page in enumerate(planrules.pages(plan)):
        out = []
        for s, section in enumerate(page.get("sections") or []):
            fields = section.get("fields") or []
            theirs = [f for f in fields if planrules._bare(f.get("field")) in planrules.ROLE_FIELDS]
            if not theirs or len(theirs) == len(fields):
                out.append(section)
                continue
            rest = [f for f in fields if f not in theirs]
            frame = {k: v for k, v in section.items() if k not in ("fields", "Header_Title__c", "Header_Subtitle__c", "Title__c", "condition",
                                                                 "subtitle_source", "rich_text", "rich_text_collapsed")}
            out += [{**section, "fields": rest}, {**frame, "Header_Title__c": GUARDIAN_TITLE, "fields": theirs}]
            lines.append(f"pages[{p}].sections[{s}]: the parent or guardian's questions are a section of their own")
        if len(out) != len(page.get("sections") or []):
            page["sections"] = out
            _components(plan, page, 0)
    return lines


def signature_layout(plan: dict) -> list[str]:
    """Printed Name, Date, then the pad on its own row, for each signer, at the place of the signer's first part."""
    lines = []
    for _, _, _, section, where in planrules._sections(plan):
        for names in (planrules.SIGNATURE_FIELDS, planrules.GUARDIAN_FIELDS):
            fields = section.get("fields") or []
            parts = {part: next((f for f in fields if planrules._bare(f.get("field")) == name), None) for part, name in names.items()}
            if parts["pad"] is None:
                continue
            block = [f for f in (parts["print"], parts["date"], parts["pad"]) if f is not None]
            at = min(fields.index(f) for f in block)
            rest = [f for f in fields if f not in block]
            ordered = rest[:at] + block + rest[at:]
            for f, widths in ((parts["print"], PRINT_W), (parts["date"], DATE_W), (parts["pad"], PAD_W)):
                if f is not None:
                    f["widths"] = list(widths)
                    f.pop("source_row", None)  # one signature block, the web's: its rows are these, never the paper's
            if [id(f) for f in ordered] != [id(f) for f in fields] or any(
                    f is not None and f.get("widths") != w for f, w in ((parts["print"], PRINT_W), (parts["date"], DATE_W), (parts["pad"], PAD_W))):
                lines.append(f"{where}: the signature block is Printed Name, Date, then the pad on its own row")
            section["fields"] = ordered
    return lines


def apply(plan: dict, ir: dict | None = None, fields: bool = True) -> list[str]:
    """Write the house defaults into the plan in place. Returns what changed, one line each (none on a second run)."""
    if not fields or plan.get("build"):
        return []
    import json
    before = json.dumps(plan, sort_keys=True)
    lines = typed_controls(plan) + consents(plan)
    if not planrules.kept(plan, "custom_address"):
        lines += address_blocks(plan)
    lines += guardian_sections(plan) + signature_layout(plan) + guardian_rule(plan, ir)
    return lines if json.dumps(plan, sort_keys=True) != before else []
