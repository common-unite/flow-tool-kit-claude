"""The consistency pass: the house defaults every draw applies the same way, before the checks, so a design never depends
on who wrote the plan (a script or chat by hand) or how many times it was drawn. Running it twice changes nothing.

- **Typed answers:** a text box whose words say email, phone or date is FormattedInput email or phone, or DateInput.
- **Consents:** a single box whose words agree or name a consent, policy, waiver or terms is the consent checkbox
  (attestation, its words as the statement), never the toggle.
- **The address:** Street, City, State and ZIP asked as text questions are the Address component, in its own section: one
  row on Id and all five parts on a packaged address set, the mailing or home address on the Mailing set and a second
  address on the other one, never the same fields (form-type-rules, the one exception to the original look).
- **A parent or guardian signs in a section of their own**, never beside the respondent's questions.
- **Every signature block** (the respondent's and the guardian's) is Printed Name [8, 8, 12], Date [4, 4, 12], then the
  signature pad [12, 12, 12] on its own row, in that order (form-type-rules, Signature).
- **The guardian's age rule:** when the source says an age ("If Under 18", "18 or older") and asks the respondent's age as
  a two-choice question, the guardian's section shows when the answer says under 18. The rule records the source's words
  in `source_stated`, and the rule count takes it as the source's (planrules.stated_rules).

**Sections are the plan's** (#382): the pass never creates, splits or retitles a section of a plan chat wrote. It
normalises an address only when its parts are a section of their own, and leaves the guardian's questions where the
plan put them. Only starter_plan.py, the script's own plan, asks it to split (split=True).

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


# The package's two address sets, by the address part each field holds. The mailing or home address takes the Mailing set,
# another address the other set, and a third gets new fields: no two addresses share a field (form-migrate's fieldplan
# places them the same way)
ADDRESS_FIELDS = {"Street": "FlowToolKit__Mailing_Street__c", "City": "FlowToolKit__Mailing_City__c",
                  "State": "FlowToolKit__Mailing_State_Province__c", "PostalCode": "FlowToolKit__Mailing_Postal_Code__c",
                  "Country": "FlowToolKit__Mailing_Country__c"}
OTHER_ADDRESS_FIELDS = {"Street": "FlowToolKit__Street__c", "City": "FlowToolKit__City__c", "State": "FlowToolKit__State_Province__c",
                        "PostalCode": "FlowToolKit__Postal_Code__c", "Country": "FlowToolKit__Country__c"}
ADDRESS_SETS = (ADDRESS_FIELDS, OTHER_ADDRESS_FIELDS)
NEW_PART = {"Street": "Street", "City": "City", "State": "State_Province", "PostalCode": "Postal_Code", "Country": "Country"}
STREET = re.compile(r"\b(street|address)\b", re.I)
MAILING = re.compile(r"\b(mailing|home)\b", re.I)
PART_WORDS = {"street", "address", "line", "addr", "city", "town", "state", "province", "zip", "postal", "code", "postcode", "country",
              "the", "of", "your", "you", "and", "or", "1", "2"}
# The section keys only the first piece of a split section keeps: its title and its own words
OWN_WORDS = ("fields", "Header_Title__c", "Header_Subtitle__c", "Title__c", "subtitle_source", "rich_text", "rich_text_collapsed")


def address_part(field: dict) -> str | None:
    """The address part a starter question asks by its words, or None. A choice question is never the street, and a
    question ("Is your mailing address different?") is no part."""
    label = str(field.get("label") or "").strip()
    if field.get("control") not in ("TextInput", "Picklist") or re.search(r"e-?mail|web", label, re.I) or label.endswith("?"):
        return None
    found = next((part for part, words in planrules.PART_LABELS if words.fullmatch(label)), None)
    return found or ("Street" if field.get("control") == "TextInput" and STREET.search(label) else None)


def qualifier(label) -> str:
    """What sets one address apart in its labels ("Physical", "Mailing"), or "" when a label names only the part."""
    return " ".join(w for w in re.findall(r"[a-z0-9]+", str(label or "").lower()) if w not in PART_WORDS)


def _blocks(section: dict) -> list[list[tuple[dict, str]]]:
    """A section's addresses, in its order: a run of parts, a new one when a part comes again (a second Street) or the
    words that set it apart change (Physical City, then Mailing Street). Only an address with a street or a city counts."""
    blocks, roles, words = [], set(), ""
    for f in section.get("fields") or []:
        if str(f.get("object") or section.get("object") or "Form_Submission__c").removeprefix("FlowToolKit__") != "Form_Submission__c":
            continue
        part = address_part(f)
        if not part:
            continue
        own = qualifier(f.get("label"))
        if not blocks or part in roles or (own and words and own != words):
            blocks.append([])
            roles, words = set(), ""
        blocks[-1].append((f, part))
        roles.add(part)
        words = words or own
    return [b for b in blocks if len({p for _, p in b}) >= 2 and {"Street", "City"} & {p for _, p in b}]


def _used_sets(plan: dict) -> set:
    names = {planrules._bare(f.get("field")) for _, _, _, section, _ in planrules._sections(plan) for f in section.get("fields") or []
             if f.get("control") == "Address"}
    return {i for i, fields in enumerate(ADDRESS_SETS) if {planrules._bare(n) for n in fields.values()} & names}


def _block(block: list, fields: dict, new: bool) -> list[dict]:
    """One address: its row (the street's words and id, on Id) and all five parts, each on its field."""
    by_part = {}
    for f, part in block:
        by_part.setdefault(part, f)
    street = by_part.get("Street") or block[0][0]
    required = any(f.get("required") for f, _ in block)
    out = [{"source_id": street.get("source_id"), "label": street["label"], "object": "Form_Submission__c", "field": "Id",
            "control": "Address", "variant": "Address", "widths": [12, 12, 12], "required": required,
            "placement": "submission: the Address component, its five parts on the address fields", "status": "supported"}]
    for part, name in fields.items():
        asked = by_part.get(part) if by_part.get(part) is not street else None
        out.append({**({"source_id": asked["source_id"]} if asked and asked.get("source_id") else {}),
                    "label": asked["label"] if asked else addressparts.LABELS[part], "object": "Form_Submission__c", "field": name,
                    "control": "Address", "variant": part, "widths": [12, 12, 12], "required": required,
                    **({"new_field": True, "status": "verify", "placement": "submission: a new address field, the packaged ones hold "
                        "another address"} if new else
                       {"status": "supported", "placement": "submission: a part of the Address component, on the packaged address field"})})
    return out


def address_blocks(plan: dict, split: bool = False) -> list[str]:
    """Street, City, State and ZIP asked as questions are Flow Tool Kit's Address component, each address in its own section:
    one row and all five parts (an address with a part left out draws one blank box). The row carries the street question's
    words, id and show rule; each part its own question's. Questions beside one address stay in their section, the address
    right after it; with two addresses in one section each takes the place of its first part. Without split (every draw)
    only a section that is one address and nothing else is normalised, in place, its title kept."""
    found = [(p, s, block) for p, page in enumerate(planrules.pages(plan)) for s, section in enumerate(page.get("sections") or [])
             for block in _blocks(section)]
    if not split:
        alone = {(p, s) for p, s, block in found if len([1 for pp, ss, _ in found if (pp, ss) == (p, s)]) == 1
                 and {id(f) for f, _ in block} == {id(f) for f in planrules.pages(plan)[p]["sections"][s].get("fields") or []}}
        found = [item for item in found if item[:2] in alone]
    if not found:
        return []
    used = _used_sets(plan)
    sets = {}
    for p, s, block in sorted(found, key=lambda item: not any(MAILING.search(str(f.get("label") or "")) for f, _ in item[2])):
        mailing = any(MAILING.search(str(f.get("label") or "")) for f, _ in block)
        free = [i for i in range(len(ADDRESS_SETS)) if i not in used]
        pick = 0 if mailing and 0 in free else (free[0] if free else None)
        if pick is not None:
            used.add(pick)
            sets[id(block)] = (ADDRESS_SETS[pick], False)
        else:
            stem = "_".join(w.capitalize() for w in qualifier(block[0][0].get("label")).split()) or f"Address_{len(sets) + 1}"
            sets[id(block)] = ({part: f"{stem}_{name}__c" for part, name in NEW_PART.items()}, True)
    lines = []
    for p, page in enumerate(planrules.pages(plan)):
        before, out = len(page.get("sections") or []), []
        for s, section in enumerate(page.get("sections") or []):
            blocks = [b for pp, ss, b in found if (pp, ss) == (p, s)]
            if not blocks:
                out.append(section)
                continue
            lines.append(f"pages[{p}].sections[{s}]: {len(blocks)} address(es) are the Address component, each on its own address fields")
            built = []
            for block in blocks:
                fields, new = sets[id(block)]
                piece = _block(block, fields, new)
                rule = next((f.get("condition") for f, _ in block if f.get("condition")), None)
                built.append((block, piece, rule))
            taken = {id(f) for block in blocks for f, _ in block}
            others = [f for f in section["fields"] if id(f) not in taken]
            frame = {k: v for k, v in section.items() if k not in OWN_WORDS}
            if len(blocks) == 1:  # one address: the questions beside it keep the section, the address right after it
                block, piece, rule = built[0]
                address = {**(frame if others else section), "fields": piece, **({"Header_Title__c": "Address"} if others else {}),
                           **({"condition": rule} if rule else {})}
                pieces = ([{**section, "fields": others}] if others else []) + [address]
            else:  # two or more: each address and each run of questions between them, in the source's order
                pieces, run, firsts = [], [], {id(block[0][0]): n for n, (block, _, _) in enumerate(built)}
                for f in section["fields"]:
                    if id(f) in firsts:
                        if run:
                            pieces.append({"fields": run})
                            run = []
                        block, piece, rule = built[firsts[id(f)]]
                        words = qualifier(block[0][0].get("label"))
                        pieces.append({"fields": piece, "title": f"{words.title()} Address" if words else "Address",
                                       **({"condition": rule} if rule else {})})
                    elif id(f) not in taken:
                        run.append(f)
                if run:
                    pieces.append({"fields": run})
                # The first piece keeps the section's own title; a question just before an address ("Is your mailing address
                # different?") carries that address's title, and the address it shows sits untitled under it
                for n in range(1, len(pieces) - 1):
                    if "title" not in pieces[n] and pieces[n + 1].get("title"):  # questions, then an address
                        pieces[n]["title"], pieces[n + 1]["title"] = pieces[n + 1]["title"], ""
                pieces = [{**(section if n == 0 else frame), **({"Header_Title__c": piece["title"]} if n and piece.get("title") else {}),
                           **{k: v for k, v in piece.items() if k != "title"}} for n, piece in enumerate(pieces)]
            out += pieces
        page["sections"] = out
        if len(out) != before:
            _components(plan, page, before)
    return lines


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


def guardian_sections(plan: dict, split: bool = False) -> list[str]:
    """The guardian's own fields leave a section that holds anything else, into a section of their own right after it:
    only with split (the starter's own plan); a plan chat wrote keeps its sections."""
    lines = []
    if not split:
        return lines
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


def apply(plan: dict, ir: dict | None = None, fields: bool = True, split: bool = False) -> list[str]:
    """Write the house defaults into the plan in place. Returns what changed, one line each (none on a second run).
    split: the starter's own plan only; a plan chat wrote never has a section created, split or retitled."""
    if not fields or plan.get("build"):
        return []
    import json
    before = json.dumps(plan, sort_keys=True)
    lines = typed_controls(plan) + consents(plan)
    if not planrules.kept(plan, "custom_address"):
        lines += address_blocks(plan, split)
    lines += guardian_sections(plan, split) + signature_layout(plan) + guardian_rule(plan, ir)
    return lines if json.dumps(plan, sort_keys=True) != before else []
