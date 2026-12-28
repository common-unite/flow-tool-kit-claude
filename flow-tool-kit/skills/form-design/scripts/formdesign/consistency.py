"""The consistency pass: the house defaults every draw applies the same way, before the checks, so a design never depends
on who wrote the plan (a script or chat by hand) or how many times it was drawn. Running it twice changes nothing.

- **Typed answers:** a text box whose words say email, phone or date is FormattedInput email or phone, or DateInput.
- **Consents:** a single box whose words agree or name a consent, policy, waiver or terms is the consent checkbox
  (attestation, its words as the statement), never the toggle.
- **The address:** Street, City, State and ZIP asked as text questions are the Address component, in its own section: one
  row on Id and all five parts on a packaged address set, the mailing or home address on the Mailing set and a second
  address on the other one, never the same fields (form-house-rules, the one exception to the original look).
- **A parent or guardian signs in a section of their own**, never beside the respondent's questions.
- **Every signature block** (the respondent's and the guardian's) is Printed Name [8, 8, 12], Date [4, 4, 12], then the
  signature pad [12, 12, 12] on its own row, in that order (form-always-rules, Signatures).
- **The guardian's age rule:** when the source says an age ("If Under 18", "18 or older") and asks the respondent's age as
  a two-choice question, the guardian's section shows when the answer says under 18. The rule records the source's words
  in `source_stated`, and the rule count takes it as the source's (planrules.stated_rules).

- **The org's design principles** (`plan.principles`, from the component library's design-principles.json when the spec
  links the library): every clear principle replaces the house default it stands in for, one applier each (APPLIERS:
  field display, widths, rows per section where the run chose the sections, frame, header style and display, inner theme, grouping kind, label source,
  placement and wording, help placement, prompts, placeholders and helper text). A value the plan set that is not the
  house default is never changed, nor one already followed once (`applied`), nor a name in `keep`; the original look
  keeps the source's words and sections. Each one followed is a line of the canvas notes. No principles, or no clear
  one: the house defaults, as before.

**Sections are the plan's** (#382): the pass never creates, splits or retitles a section of a plan chat wrote. It
normalises an address only when its parts are a section of their own, and leaves the guardian's questions where the
plan put them. Only starter_plan.py, the script's own plan, asks it to split (split=True).

Separate check boxes of one question become one multi-select in the ladder (ladder.merge_runs), which every design draw
also runs. A plan handed to build-template (a `build` record) or build-template's own redraw (--keep-fields) is left as it
is: its fields may exist already. Python 3 standard library only.
"""
from __future__ import annotations

import html
import pathlib
import re
import sys
from html.parser import HTMLParser

from . import askedfor, built, conditions, dslimits, fieldfit, ladder, original as originalrule, planrules, starterlook, topicline

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import addressparts  # noqa: E402
import apiname  # noqa: E402
import buildlist  # noqa: E402  who the plan says fills the form in
import copyrules  # noqa: E402
import orgprinciples  # noqa: E402
import patterns  # noqa: E402  the design system's common sections: each one's own subtitle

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
LINE_TWO = re.compile(r"\b(?:line|address|addr|street)\W*(?:2|two)\b", re.I)  # beside its street, a line the source asks for by itself and may leave free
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
        if not part or part == "Street" and "Street" in roles and LINE_TWO.search(str(f.get("label") or "")):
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


def _block(block: list, fields: dict, new: bool, original: bool = False) -> list[dict]:
    """One address: its row (the street's words and id, on Id) and all five parts, each on its field. With the original
    look the Street line keeps the street question's own words and the address draws no heading of its own: the heading
    would be the row's label, words the source prints as a label and never as a heading."""
    by_part = {}
    for f, part in block:
        by_part.setdefault(part, f)
    street = by_part.get("Street") or block[0][0]
    required = any(f.get("required") for f, _ in block)
    out = [{"source_id": street.get("source_id"), "label": street["label"], "object": "Form_Submission__c", "field": "Id",
            "control": "Address", "variant": "Address", "widths": [12, 12, 12], "required": required,
            "placement": "submission: the Address component, its parts on the address fields", "status": "supported",
            **({"address_heading": False} if original else {})}]
    for part, name in fields.items():
        if part in addressparts.OPTIONAL and part not in by_part:
            continue  # Country only when the source asks it (issue 632): the package draws the address without it
        asked = by_part.get(part) if by_part.get(part) is not street else None
        words = street["label"] if original and part == "Street" and by_part.get("Street") is street else addressparts.LABELS[part]
        out.append({**({"source_id": asked["source_id"]} if asked and asked.get("source_id") else {}),
                    "label": asked["label"] if asked else words, "object": "Form_Submission__c", "field": name,
                    "control": "Address", "variant": part, "widths": [12, 12, 12], "required": required,
                    **({"new_field": True, "short_label": name.removesuffix("__c").replace("_", " "), "status": "verify", "placement": "submission: a new address field, the packaged ones hold "
                        "another address"} if new else
                       {"status": "supported", "placement": "submission: a part of the Address component, on the packaged address field"})})
    return out


def address_blocks(plan: dict, split: bool = False, original: bool = False) -> list[str]:
    """Street, City, State and ZIP asked as questions are Flow Tool Kit's Address component, each address in its own section:
    one row and all five parts (an address with a part left out draws one blank box). The row carries the street question's
    words, id and show rule; each part its own question's. Questions beside one address stay in their section, the address
    right after it; with two addresses in one section each takes the place of its first part. In a section the run names
    (the starter's own title, or `grouped_by_run`), one address also stays where it was asked: the questions before it,
    the address, then the questions after it, untitled for the starter to group (#408). Without split (every draw)
    only a section that is one address and nothing else is normalised, in place, its title kept. With the original look
    (`original`) an address taken out of a section the source names stays where it is asked and gets no title of its own,
    so it reads as part of that section and takes no number: the source's sections and their numbers stay as printed (#419)."""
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
            stem = apiname.make(qualifier(block[0][0].get("label")).title() or f"Address {len(sets) + 1}", "Address", 25)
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
                piece = _block(block, fields, new, original)
                rule = next((f.get("condition") for f, _ in block if f.get("condition")), None)
                built.append((block, piece, rule))
            taken = {id(f) for block in blocks for f, _ in block}
            others = [f for f in section["fields"] if id(f) not in taken]
            frame = {k: v for k, v in section.items() if k not in OWN_WORDS}
            ours = split and (section.get("grouped_by_run") or starterlook.generic(section.get("Header_Title__c"), None))
            if original and not ours:
                # The original look: each address stays where the source asks it, inside the source's own section (a section
                # the source does not name is grouped by what it asks first, as in either look, so its address is its own), with the
                # questions before and after it (issue 452: a question after the address was left outside its
                # section's box). The build writes it as an inner address section of the same section (build-template
                # fieldmap.section_parts), and the canvas draws it in place, so the section stays one box.
                # An address shown by a rule is the one that leaves: the package shows and hides a section, never a part of
                # one (an address draws only when all five parts are there), so it is its own section right under the
                # source's, untitled and unframed, carrying the rule.
                firsts = {id(block[0][0]): (piece, rule if (others or len(built) > 1) else None) for block, piece, rule in built}
                alone_rule = built[0][2] if len(built) == 1 and not others else None
                pieces, run = [], []
                for f in section["fields"]:
                    if id(f) in firsts and firsts[id(f)][1]:
                        if run:
                            pieces.append({**(frame if pieces else section), "fields": run})
                        pieces.append({**(frame if pieces else section), "fields": firsts[id(f)][0], "condition": firsts[id(f)][1],
                                       **({"Show_Header__c": False} if pieces else {})})
                        run = []
                    elif id(f) in firsts:
                        run += firsts[id(f)][0]
                    elif id(f) not in taken:
                        run.append(f)
                if run or not pieces:
                    pieces.append({**(frame if pieces else section), "fields": run, **({"condition": alone_rule} if alone_rule else {})})
            elif len(blocks) == 1 and ours:  # a section the run names: the address stays where it was asked (#408)
                block, piece, rule = built[0]
                first = section["fields"].index(block[0][0])
                before = [f for f in section["fields"][:first] if id(f) not in taken]
                after = [f for f in section["fields"][first:] if id(f) not in taken]
                address = {**(frame if before else section), "fields": piece, "Header_Title__c": "Address",
                           **({"condition": rule} if rule else {})}
                pieces = ([{**section, "fields": before}] if before else []) + [address] + ([{**frame, "fields": after}] if after else [])
            elif len(blocks) == 1:  # one address: the questions beside it keep the section, the address right after it
                block, piece, rule = built[0]
                more = [f for f in others if LINE_TWO.search(str(f.get("label") or ""))]  # its second line comes under it, never over it
                others = [f for f in others if f not in more]
                address = {**(frame if others else section), "fields": piece, **({"Header_Title__c": "Address"} if others else {}),
                           **({"condition": rule} if rule else {})}
                pieces = ([{**section, "fields": others}] if others else []) + [address] + ([{**frame, "fields": more, **({"condition": rule} if rule else {})}] if more else [])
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
                pieces = [{**(section if n == 0 else frame), **({"Header_Title__c": piece["title"]} if n and piece.get("title") and not original else {}),
                           **{k: v for k, v in piece.items() if k != "title"}} for n, piece in enumerate(pieces)]
            out += pieces
        page["sections"] = out
        if len(out) != before:
            _components(plan, page, before)
    return lines


# --- A second address used only when it is different (issue 476, Q54) ----------------------------------------------------
# Two regular Address blocks, each in its own section; between them one plain question ("Mailing address is the same as
# home address", or the source's own words); the second address's section hides when the question says they are the same.
# The question is UX only (`ux_only`): it maps to no record, nothing is created for it, and the build and the mapping
# skip it. Written once, here, for every route (FormAssembly, PDF, web, a plain description): the design system's
# common section, address variant second_address (patterns/common-sections.json).
IF_DIFFERENT = re.compile(r"\(?\s*\b(if\s+(it\s+is\s+|it's\s+|this\s+is\s+)?(different|not\s+the\s+same)(\s+from[^)]*)?|"
                          r"when\s+(it\s+is\s+)?different)\b\s*\)?", re.I)
SWITCH = re.compile(r"\b(different|differs|same\s+as|same\s+address)\b", re.I)
SAME_FIELD = "FlowToolKit__Mailing_Same_As_Physical__c"  # the package's own switch field: never a new field for a UX-only question
UX_ONLY = "not saved, only shows or hides the next section"  # the field audit's words for it
UX_ONLY_PLACEMENT = f"submission: {UX_ONLY}"


def _address_row(section: dict) -> dict | None:
    return next((f for f in section.get("fields") or [] if f.get("control") == "Address" and f.get("variant") == "Address"), None)


def _switch(f: dict) -> bool:
    """A question that only asks whether the second address is the same as (or different from) the first one."""
    return f.get("control") != "Address" and bool(SWITCH.search(str(f.get("label") or ""))) and bool(
        re.search(r"\baddress", str(f.get("label") or ""), re.I) or f.get("ux_only"))


def address_name(section: dict, row: dict | None = None) -> str:
    """An address's own name ("Mailing address"), from its section title or its row's words, number and "(if different)"
    left out; "" when neither says more than the part."""
    label = (row or {}).get("label")
    own = qualifier(IF_DIFFERENT.sub("", str(label or "")))
    if own and len(own.split()) <= 2:  # "Physical Street" says more than "2 Address": Physical address
        return f"{own.capitalize()} address"
    for text in (section.get("Header_Title__c"), section.get("Title__c"), label):
        words = IF_DIFFERENT.sub("", re.sub(r"^\d+[.)]?\s+", "", str(text or ""))).strip(" :-")
        if words and re.search(r"\baddress", words, re.I) and qualifier(words):  # "Home address", never a bare "Address"
            return words[:1].upper() + words[1:].lower() if words.isupper() or words.istitle() else words[:1].upper() + words[1:]
    return ""


def second_address(plan: dict, original: bool = False) -> list[str]:
    """The second-address pattern on the starter's plan (after address_blocks): a second address the source or the request
    uses only when it differs ("Mailing address (if different)", a question "Is your mailing address different?", or a
    rule on such a question) is its own section right after the first address's, with the one plain question at the end of
    the first address's section and the section rule on the second. With the original look no title is added."""
    lines = []
    for p, page in enumerate(planrules.pages(plan)):
        sections = page.get("sections") or []
        j = 1
        while j < len(sections):
            second = sections[j]
            row2 = _address_row(second)
            k, between = j - 1, None
            if row2 and k > 0 and sections[k].get("fields") and all(_switch(f) for f in sections[k]["fields"]) and len(sections[k]["fields"]) == 1:
                between, k = k, k - 1
            first = sections[k] if row2 else None
            if not first or not _address_row(first) or first is second:
                j += 1
                continue
            asked = sections[between]["fields"][0] if between is not None else next(
                (f for f in reversed(first.get("fields") or []) if _switch(f)), None)
            if asked is None:  # a switch asked inside the second address's own section, before it
                asked = next((f for f in second.get("fields") or [] if _switch(f)), None)
            words = IF_DIFFERENT.search(" ".join(str(t or "") for t in (second.get("Header_Title__c"), second.get("Title__c"), row2.get("label"),
                                                                      sections[between].get("Header_Title__c") if between is not None else "")))
            if asked is None and not words:
                j += 1
                continue
            name1 = address_name(first, _address_row(first)) or "the address above"
            name2 = address_name(second, row2) or (address_name(sections[between]) if between is not None else "") or "Mailing address"
            for holder in (first, second):
                if asked in (holder.get("fields") or []):
                    holder["fields"].remove(asked)
            # One field for the question on every route: the package's own switch (a checkbox), never a new field. Its words
            # are the source's with the original look, else the plain statement; a question that says "different" shows
            # the second address when ticked, one that says "same" hides it
            said = str((asked or {}).get("label") or "").strip()
            # The rule is the source's own, stated in words: "(if different)", else its question (the rule count takes it so)
            stated = words.group(0).strip(" ()") if words else said if asked and asked.get("source_id") else ""
            label = said if original and said else f"{name2} is the same as {name1[:1].lower() + name1[1:]}"
            shows = bool(re.search(r"\bdiffer", label, re.I))
            asked = {**({"source_id": asked["source_id"]} if asked and asked.get("source_id") else {}), "label": label,
                     "object": "Form_Submission__c", "field": SAME_FIELD, "control": "Checkbox", "variant": "checkbox",
                     "widths": [12, 12, 12], "required": False, "ux_only": True, "placement": UX_ONLY_PLACEMENT, "status": "supported"}
            rule = {"label": f"{name2} is {'different' if shows else 'the same'}", "object": "Form_Submission__c",
                    "mode": "showWhen" if shows else "hideWhen", "type": "AND", "conditions": [{"field": SAME_FIELD, "operator": "TRUE"}],
                    **({"source_stated": stated} if stated else {})}
            for f in second.get("fields") or []:
                f.pop("condition", None)
            second["condition"] = rule
            if not original:  # titled by its own words, "(if different)" left out: the rule says it
                second.pop("Show_Header__c", None)
                titles = [IF_DIFFERENT.sub("", str(s.get("Header_Title__c") or "")).strip(" :-")
                          for s in (second, sections[between] if between is not None else {})]
                second["Header_Title__c"] = next((w for w in titles if w and qualifier(w) and not starterlook.generic(w, None)), name2)
                row2["label"] = IF_DIFFERENT.sub("", str(row2.get("label") or "")).strip(" :-") or name2
            # The question stands between the two addresses. With the optimised look it is an untitled section of its own (an
            # address's section holds only its address); with the original look it stays at the end of the source's own
            # section, after the first address (#452: the source's section stays one box). Either way the package hides
            # exactly the second address's section, never a part of one
            if original:
                first["fields"].append(asked)
                if between is not None:
                    sections.pop(between)
                    j -= 1
            else:
                if between is None:
                    sections.insert(j, {**({"_key": first["_key"]} if "_key" in first else {}), "fields": []})
                    between, j = j, j + 1
                holder = sections[between]
                for key in ("Header_Title__c", "Header_Subtitle__c", "Show_Header__c"):
                    holder.pop(key, None)
                holder.update(fields=[asked], Section_Frame__c="clean")
            lines.append(f"pages[{p}]: {name2} shows only when it is not the same as {name1} (the second-address pattern; "
                         f"{asked['label']!r} is not saved, it only shows or hides the next section)")
            j += 1
    return lines


AGE_WORDS = re.compile(r"\b(under (the age of )?18|18 or (older|over)|over 18|younger than 18)\b", re.I)
ADULT = re.compile(r"\b(18 or (older|over)|over 18)\b", re.I)


def _role(field: dict) -> str:
    """The guardian's own field this one stands for: the org may hold one of that name for something else, and this form's then has a number after it (issue 776)."""
    return planrules.role(field)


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
    value = next((o["value"] for o in conditions.options_of(field) if str(o.get("label")) == value), value)  # as the org stores it: what a rule compares
    def rule():
        return {"label": "Applicant is under 18", "show_when": f"{field.get('source_id')} = {value}",
                "object": "Form_Submission__c", "mode": "showWhen", "type": "AND", "source_stated": said.group(0),
                "conditions": [{"field": field["field"], "operator": "==", "value": value, "source_id": field.get("source_id")}]}

    guardians = set(planrules.GUARDIAN_FIELDS.values())
    test = _test(rule())
    lines = []
    for p, page in enumerate(pages):
        for s, section in enumerate(page.get("sections") or []):
            fields = section.get("fields") or []
            if not any(_role(f) == planrules.GUARDIAN_FIELDS["pad"] for f in fields):
                continue
            where = f"pages[{p}].sections[{s}]"
            if all(_role(f) in guardians for f in fields):  # the guardian's own section (guardian_sections)
                if not section.get("condition"):
                    lines.append(f"{where}.condition: the guardian's section shows when {field.get('label')!r} is {value!r} "
                                 f"(the source says {said.group(0)!r})")
                    section["condition"] = rule()
                lines += _stated(section["condition"], test, said.group(0), where)
                # The chat's spec wrote "show when" on each guardian question as well (issue 469: "3 show/hide rules in the
                # plan, 1 in the source"): one the section already holds is the same rule, never a second
                for i, f in enumerate(fields):
                    if f.get("condition") and _test(f["condition"]) == _test(section["condition"]):
                        lines.append(f"{where}.fields[{i}].condition: removed, the section's own rule already shows it")
                        f.pop("condition")
                continue
            # The guardian signs in a section the respondent's own questions share (the original look keeps the source's
            # section, issue 452): the rule goes on the guardian's parts only, never on the questions beside them
            for i, f in enumerate(fields):
                if _role(f) in guardians and not f.get("condition"):
                    lines.append(f"{where}.fields[{i}].condition: the guardian's {f.get('label')!r} shows when "
                                 f"{field.get('label')!r} is {value!r} (the source says {said.group(0)!r})")
                    f["condition"] = rule()
                elif _role(f) in guardians:
                    lines += _stated(f["condition"], test, said.group(0), f"{where}.fields[{i}]")
    return lines


def _test(condition: dict) -> list:
    """What a rule tests, its label and wording aside: (field, operator, value) of each of its conditions."""
    return sorted((planrules._bare(c.get("field")), str(c.get("operator")), str(c.get("value")))
                  for c in (condition or {}).get("conditions") or [])


def _stated(condition: dict, test: list, words: str, where: str) -> list[str]:
    """A guardian rule the chat wrote that is the source's own age rule records the source's words, as one this pass
    writes does: the rule count takes it as the source's, never as one added."""
    if _test(condition) != test or str(condition.get("source_stated") or "").strip():
        return []
    condition["source_stated"] = words
    return [f"{where}.condition: the source says {words!r}, so this is its own rule"]


def typed(field: dict) -> tuple[str, str] | None:
    """The control a text question's words give it (email, phone, date), or None."""
    return next((c for words, c in TYPED if words.search(str(field.get("label") or ""))), None)


def _asked(plan: dict, field: dict, key: str) -> bool:
    return askedfor.holds(plan, "field", askedfor.field_id(field), key)


def typed_controls(plan: dict) -> list[str]:
    lines = []
    if _clear(plan, "display.typed") == "text":  # the org asks these as plain text boxes: followed in follow_principles
        return lines
    for _, _, _, section, where in planrules._sections(plan):
        for i, f in enumerate(section.get("fields") or []):
            found = typed(f) if f.get("control") == "TextInput" and f.get("variant") in (None, "standard") and not _asked(plan, f, "control") else None
            if found:
                f["control"], f["variant"] = found
                if f["control"] == "DateInput":
                    f["widths"] = [4, 6, 12]
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} is {found[0]} {found[1]} (its words say so)")
    return lines


NOT_A_COUNT = re.compile(r"\b(zip|postal|post ?code|code|id|ids|account|member(?:ship)? number|phone|fax|ssn|security|licen[cs]e|serial|year)\b", re.I)
MONEY = re.compile(r"\b(income|amount|dues|cost|price|fee|salary|wages?|budget|donation)\b|\$", re.I)
COUNT = re.compile(r"\b(number of|total number|how many|count of|head ?count)\b", re.I)


def numbers(plan: dict, ir: dict | None) -> list[str]:
    """A question whose source takes only a number is asked with the number input, a count with its stepper and money as currency (form-house-rules.md; the
    NumberInput page: "a stepper for small counts (tickets, people)"). Two counts of a FormAssembly form were text boxes (issue 754). Its field follows: a
    generic text field is given up for the packaged number one (ladder.place)."""
    checks = {str(f.get("id")): {str(v).lower() for v in f.get("validation") or [] if isinstance(v, str)} for f in (ir or {}).get("fields") or []}
    lines = []
    for _, _, _, section, where in planrules._sections(plan):
        for i, f in enumerate(section.get("fields") or []):
            label = str(f.get("label") or "")
            if f.get("control") != "TextInput" or f.get("variant") not in (None, "standard") or _asked(plan, f, "control") or f.get("read_only") \
                    or not checks.get(str(f.get("source_id")), set()) & {"integer", "number", "float", "numeric", "currency"} or NOT_A_COUNT.search(label):
                continue
            variant = "currency" if MONEY.search(label) else "stepper" if COUNT.search(label) else "standard"
            kind = (fieldfit.packaged().get(fieldfit.bare(f.get("field")).lower()) or {}).get("type")
            holds = kind in ("Number", "Currency", "Percent") or bool(f.get("new_field"))
            trial = {**f, "control": "NumberInput", "variant": variant}
            if not holds and not (GENERIC.search(fieldfit.bare(f.get("field"))) and ladder.slot(trial, ladder.used_names(plan), set())):
                continue  # its field takes text: the control follows the field
            f["control"], f["variant"] = "NumberInput", variant
            if not holds:
                f["new_field"] = True  # placed again, on a field that holds a number
            lines.append(f"{where}.fields[{i}]: {label!r} takes only a number on the original, so it is the number input ({variant})")
    return lines


def row_choices(plan: dict) -> list[str]:
    """A one-choice question in a Repeater's row is a dropdown (Picklist standard), the one control the field audit, the
    canvas and the build all name. The design system's Repeater draws a row's choice only as a dropdown (Repeater
    README, Props: `columns` `type` `picklist`; the bundle's row editor draws Picklist with no variant), and its Picklist
    page gives the dropdown for "tight space" (Picklist README, variant table). Issue 472: the audit said Graduated? and
    Degree Achieved were radios while the canvas drew dropdowns."""
    lines = []
    for _, _, _, section, where in planrules._sections(plan):
        if section.get("component_type") != "Repeater":
            continue
        for i, f in enumerate(section.get("fields") or []):
            if f.get("control") == "Picklist" and f.get("variant") not in (None, "standard"):
                f["variant"] = "standard"
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} is a dropdown, as a Repeater's row draws a choice")
    return lines


REQUIRED_MARK = " *"


AGREES = re.compile(r"(?:i|we) agree", re.I)
OURS = re.compile(r"\[(?:the wording of your .+|(?:the words|what) people agree to)\](?: \*)?")


def no_statement(f: dict, said: str = "") -> str | None:
    """The placeholder for a consent that only has a name ("Liability waiver"): what people agree to is nobody's to make up, and the name alone read as if it were the
    statement (issue 769). The label is never touched: it is the card's title, and this stands under it. None when words are there: a statement, a help text that binds, or a
    label that states something itself (patterns.consent_named). `said` is what the person wrote, so an "I agree" of their own stays."""
    label = " ".join(str(f.get("label") or "").strip(" :*").split())
    text = "" if OURS.fullmatch(str(f.get("attestation_text") or "").strip()) else str(f.get("attestation_text") or "").strip(" :*")
    if not label or text not in ("", str(f.get("label") or "").strip(" :*")) or patterns.consent_words(f.get("help")):
        return None
    if AGREES.fullmatch(label):
        return None if re.search(rf"\b{re.escape(label)}\b", str(said), re.I) else "[the words people agree to]"
    if not patterns.consent_named(label):
        return None
    name = re.sub(r"^(?:the|a|an|your|our)\s+|\s*\([^)]*\)", "", label, flags=re.I).strip()
    return f"[the wording of your {' '.join(w if any(c.isupper() for c in w[1:]) else w.lower() for w in name.split())}]"


def _statement(plan: dict, section: dict, f: dict) -> str | None:
    """The placeholder this consent is drawn with, None when words exist: its own, those of its section, or the ones the person gave, which stay as they gave them. A
    placeholder of an earlier draw makes room for the words that came since."""
    said = str((plan.get("source") or {}).get("description") or "")
    theirs = _asked(plan, f, "attestation_text") or _asked(plan, f, "variant") or patterns.consent_words(re.sub(r"\[[^\]]*\]", " ", str(section.get("rich_text") or "")))
    blank = None if theirs else no_statement(f, said)
    if blank is None and OURS.fullmatch(str(f.get("attestation_text") or "")) and not _asked(plan, f, "attestation_text"):
        f["attestation_text"] = f.get("label")
    return blank


def named_consents(plan: dict) -> list[str]:
    """On a design nobody has seen, a box that only names a consent ("Release of liability") is the consent card, so what people agree to has its place under the name."""
    lines = []
    for _, _, _, section, where in planrules._sections(plan):
        for i, f in enumerate(section.get("fields") or []):
            if f.get("control") == "Checkbox" and f.get("variant") in (None, "standard") and patterns.consent_named(f.get("label")) and not _asked(plan, f, "variant"):
                f["variant"] = "attestation"
                f.setdefault("attestation_text", f.get("label"))
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} names a consent, so it is the consent checkbox")
    return lines


def consents(plan: dict) -> list[str]:
    lines, said = [], str((plan.get("source") or {}).get("description") or "")
    boxes = [f for p in planrules.pages(plan) for s in p.get("sections") or [] for f in s.get("fields") or [] if f.get("control") == "Checkbox" and patterns.consent_named(f.get("label"))]
    given = patterns.consent_said([str(f["label"]) for f in boxes], said)[0] if boxes and said else {}  # the words the request gives for one of them
    for _, _, _, section, where in planrules._sections(plan):
        for i, f in enumerate(section.get("fields") or []):
            if f.get("required") and (words := typed_mark(str(f.get("label") or ""))):
                if f.get("attestation_text") == f["label"]:
                    f["attestation_text"] = words
                f["label"] = words
                lines.append(f"{where}.fields[{i}]: {words!r} is required, so the form draws its mark: the one typed in the source's label is gone")
            if f.get("control") == "Checkbox" and f.get("variant") in (None, "standard") and not _asked(plan, f, "variant") and starterlook.CONSENT.search(str(f.get("label") or "")):
                f["variant"] = "attestation"
                f.setdefault("attestation_text", f.get("label"))
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} is the consent checkbox (attestation), never the toggle")
            if f.get("variant") == "attestation" and str(f.get("label")) in given and _statement(plan, section, f):
                f["attestation_text"] = given[str(f["label"])]
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} has the words the request gives for it")
            if f.get("control") == "Checkbox" and f.get("variant") == "attestation" and (blank := _statement(plan, section, f)) and f.get("attestation_text") not in (blank, blank + REQUIRED_MARK):
                f["attestation_text"] = blank
                lines.append(f"{where}.fields[{i}]: nobody gave the words of {f.get('label')!r}, so its statement is a placeholder and the reply asks for them")
            if f.get("control") == "Checkbox" and f.get("variant") == "attestation" and required_mark(f):
                lines.append(f"{where}.fields[{i}]: {f.get('label')!r} is required, so its statement ends with the required mark")
    return lines


def typed_mark(label: str) -> str | None:
    """The label without the required mark its source typed into it ("Phone *", "* Phone"), or None when it has none or is nothing else."""
    bare = re.sub(r"^\s*\*+\s*|\s*(?<!\*)\*\s*$", "", label)
    return bare if bare and bare != label else None


def required_mark(f: dict) -> bool:
    """A required consent keeps its required mark (#419). The consent card has no label above it (the build hides it,
    labelVariant none), and the label is where the form draws the mark, so a required box's statement says it itself: the
    statement the card shows ends with " *", as a paper form prints it ("I agree to a background check. *"). Only a
    one-line consent, whose statement is its label; the mark goes again when the box is no longer required. True when the
    statement changed."""
    text, label = str(f.get("attestation_text") or ""), str(f.get("label") or "").strip()
    bare = text.removesuffix(REQUIRED_MARK)
    if not label or html.unescape(re.sub(r"<[^>]+>", "", bare)).strip() != label and not OURS.fullmatch(bare):  # its words, a kept link's tags aside (issue 656)
        return False
    wanted = bare + REQUIRED_MARK if f.get("required") else bare
    if wanted == text:
        return False
    f["attestation_text"] = wanted
    return True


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


# ---- the org's design principles ------------------------------------------------------------------------------------------

# The plan's control and variant for each kind a width principle names
WIDTH_KIND = {("TextInput", None): "text", ("FormattedInput", "email"): "email", ("FormattedInput", "phone"): "phone",
              ("FormattedInput", None): "text", ("DateInput", None): "date", ("NumberInput", None): "number", ("Picklist", None): "picklist",
              ("MultiPicklist", None): "multipicklist", ("Checkbox", None): "checkbox", ("TextArea", None): "textarea"}
ACROSS_KINDS = ("text", "email", "phone", "date", "number")  # "fields across a section" sets the widths of these
HOUSE_WIDTHS = {"DateInput": [4, 6, 12], "NumberInput": [4, 6, 12], "FormattedInput": [6, 6, 12], "TextInput": [6, 6, 12]}
# A principle's value as the plan writes it (the design system's variants); a value missing here is not drawn, so not followed
PICKLIST = {"standard": "standard", "combobox": "standard", "radio": "radio", "radiobuttons": "radiobuttons", "separatedbuttons": "separatedbuttons",
            "surveybuttons": "surveybuttons", "pathbuttons": "pathbuttons", "iconbuttons": "iconbuttons", "visualpicker": "visualpicker"}
MULTI = {"standard": "standard", "multiselectcheckbox": "multiselectcheckbox", "multiselectbadge": "multiselectbadge",
         "selectallmultiselectcheckbox": "selectallmultiselectcheckbox", "combobox": "combobox", "separatedbuttons": "separatedbuttons"}
CHECKBOX = {"default": "standard", "checkbox": "checkbox", "picklist": "picklist", "radio": "radio", "radiobuttons": "radiobuttons"}
FRAMES = ("box", "shadow", "clean")
HEADER_STYLES = ("classic", "classicSpread", "card", "outlined", "hero")
HELP = ("Hover Bubble", "Below Label", "Below Field")
# The kind a wording principle needs, by the plan's control: only the field that is that thing takes the org's words
WORDING_KIND = {("FormattedInput", "email"): "email", ("FormattedInput", "phone"): "phone", "TextInput": "text", "TextArea": "textarea",
                "DateInput": "date", **{("Address", part): "text" for part in ("Street", "City", "State", "PostalCode")}}  # an address block's lines


def _clear(plan: dict, key: str):
    """The org's choice for a principle when it is clear, else None."""
    entry = ((plan.get("principles") or {}).get("clear") or {}).get(key)
    return entry.get("choice") if isinstance(entry, dict) else None


def house_picklist(field: dict) -> str:
    return "radio" if len(ladder.options(field)) <= dslimits.HOUSE_RADIO else dslimits.LONG_LIST


def _width_kind(field: dict) -> str | None:
    return WIDTH_KIND.get((field.get("control"), field.get("variant"))) or WIDTH_KIND.get((field.get("control"), None))


def _widths(plan: dict, field: dict) -> list | None:
    """A field's widths by the principles: its kind's own width, else the fields across a section; None when neither is clear."""
    kind = _width_kind(field)
    if not kind:
        return None
    large = _clear(plan, f"layout.width.{kind}")
    if large is None and kind in ACROSS_KINDS and _clear(plan, "layout.across"):
        large = 12 // int(_clear(plan, "layout.across"))
    if large is None or str(large) == "shrink":
        return None
    large = max(1, min(12, int(float(large))))
    return [large, large if large >= 6 else 6, 12]


# The generic filler the run once wrote under every titled section: never written again, and refused by the check (issue
# 476, Q56). Each section gets a subtitle that gives its context instead (subtitle_for)
FILLER = "Answer each question in this part of the form."
# The generic page intro the run once wrote on every page (issue 481): never written, and refused by the check
PAGE_FILLER = "Please answer the questions below. Required questions are marked, and the rest can be left blank."
GENERIC_INTRO = re.compile(r"^\s*(please\s+)?(answer|fill in|complete)\s+(each of\s+|all\s+)?the\s+(questions|fields)\s+(below|on this page)\b", re.I)
# Words a question's label opens with that say nothing of what it asks, and words kept in capitals in a subtitle
LEAD = re.compile(r"^(please\s+)?(enter|provide|list|give|tell us|select|choose|upload|attach)\s+(your\s+|the\s+)?|^your\s+", re.I)
DANGLING = {"a", "an", "the", "of", "to", "for", "in", "on", "at", "by", "with", "and", "or", "is", "are", "am"}
PROPER = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january", "february", "march", "april",
          "may", "june", "july", "august", "september", "october", "november", "december", "english", "spanish", "french", "i"}


def _plain_words(text) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", re.sub(r"^\d+[.)]?\s+", "", str(text or "")).lower()) if w not in ("the", "a", "an", "your", "and", "of")]


def restates_title(subtitle, title) -> bool:
    """A subtitle that is only its section's title again ("Availability" under "3 Availability"), or the filler."""
    said = _plain_words(subtitle)
    return not said or " ".join(said) == " ".join(_plain_words(FILLER)) or (bool(title) and set(said) <= set(_plain_words(title)))


def _phrase(label) -> str:
    """A question's label as a few words of a subtitle ("Country of Origin" is "country of origin"); "" for a question
    asked as a sentence or a long label."""
    text = str(label or "")
    if "?" in text:
        return ""
    text = LEAD.sub("", re.sub(r"\([^)]*\)", "", text).strip().rstrip(":.").strip()).strip()
    words = text.split()
    if not words or len(words) > 6 or words[0].lower() in ("i", "we", "my") or words[-1].lower() in DANGLING:
        return ""  # a statement the person completes ("I am a:"), never a name for what is asked
    return " ".join(w if (w.isupper() and len(w) > 1) or (n and w.lower() in PROPER) else w.lower() for n, w in enumerate(words))


def questions_line(fields: list, title: str = "") -> str:
    """A short line from what a section asks: "Citizenship status, country of origin and visa type." Asked only as
    sentences, a plain sentence about the section from its title ("Tell us about your goals."): never a question's words
    again and never a count before them ("One question: ...", issue 510, Q56); "" with no title."""
    asked = [f for f in fields if not f.get("ux_only") and not (f.get("control") == "Address" and f.get("variant") != "Address")]
    columns = [c for f in asked for c in (f.get("repeater") or {}).get("columns") or []]
    labels = [str(c.get("label") or "") for c in columns] or [str(f.get("label") or "") for f in asked]
    names = list(dict.fromkeys(p for p in map(_phrase, labels) if p))
    if names:
        shown = names[:3]
        line = (", ".join(shown[:-1]) + " and " + shown[-1]) if len(shown) > 1 else shown[0]
        line += " and more" if len(names) > 3 else ""
        line = line.replace(" and ", ", ", line.count(" and ") - 1) if line.count(" and ") > 1 else line
        return line[:1].upper() + line[1:] + "."
    topic = re.sub(r"^\d+[.)]?\s+", "", str(title or "")).strip().rstrip(":.?").strip()
    if not topic or not any(label.strip() for label in labels):
        return ""
    words = topic.split()
    topic = " ".join(w if (w.isupper() and len(w) > 1) or w.lower() in PROPER else w.lower() for w in words)
    return topicline.line(topic, asked)  # a sentence that is sure to read as one (issue 729)


def _stems(text) -> set:
    return {w[:-1] if w.endswith("s") and len(w) > 3 else w for w in _plain_words(text)} - DANGLING


def _part_stems(label) -> set:
    """The words that name a part ("Relationship to you" is relationship): never a short or common word a part's label shares
    with most sentences (patterns.GENERIC: you, how, other), the same words patterns.asked_parts never reads as a part."""
    return {w for w in _stems(label) if len(w) > 2 and w not in patterns.GENERIC}


def _unasked(pattern: str, labels: list) -> set:
    """The words naming the common section's parts this section does not ask (its labels, matched to the parts). A part with
    no kind of its own (part_of None: an Availability's Days and Times of day) is asked only when a label names its words,
    never taken by position ("What times suit you?" asks no days). Only a part's own words count: an Emergency Contact that
    does not ask Relationship to you leaves "relationship" unasked, never "you" (issue 514, Q69)."""
    taken = {f.get("field") for chosen in patterns.assign_parts(pattern, labels) for f in chosen if patterns.part_of(f.get("label"))}
    asked = set().union(*(_stems(label) for label in labels)) if labels else set()
    asked |= set().union(*(_stems(f.get("label")) for f in patterns.parts(pattern) if f.get("field") in taken)) if taken else set()
    return set().union(*(_part_stems(f.get("label")) for f in patterns.parts(pattern) if f.get("field") not in taken)) - asked


def names_unasked(pattern: str, labels: list, line: str | None = None) -> bool:
    """The common section's subtitle (or `line`) names a part this section does not ask: "The days and times that suit you
    best." over an Availability that asks only the days invented "times" (issue 481). A subtitle says only what the section asks."""
    return bool(_unasked(pattern, labels) & _stems(patterns.subtitle(pattern) if line is None else line))


def asked_subtitle(pattern: str, labels: list, kind: str | None = None, variant: str | None = None) -> str:
    """The common section's subtitle naming only what this section asks: a part it does not ask is taken out of the pair
    that names it ("The days and times that suit you best." is "The days that suit you best." when only the days are
    asked; issue 510, issue 481 item 3). "" when the line still names a part not asked."""
    if variant == "participant":
        return patterns.subtitle(pattern, variant)  # it names none of the parts
    line, missing = patterns.subtitle(pattern, kind=kind), _unasked(pattern, labels)

    def unasked(word) -> bool:
        return bool(_stems(word)) and _stems(word) <= missing

    def keep(m):
        first, second = m.group(1), m.group(2)
        return first if unasked(second) else second if unasked(first) else m.group(0)
    line = re.sub(r"\b(\w+) and (\w+)\b", keep, line)
    return "" if not line or names_unasked(pattern, labels, line) else line


STATEMENT_LINE = "Read the statement, then check the box if you agree."


def subtitle_for(section: dict, kind: str | None = None) -> str:
    """A short subtitle that gives a titled section its context (issue 476, Q56): the common section's own
    (design-system patterns), the second address's when its rule shows it only when different, else a line made from the
    section's questions; never the filler and never the title restated. "" when nothing says more than the title.
    `kind`: the form's kind (plan form_kind), so a common section's words fit it (issue 497: no "applying for" on a
    registration)."""
    title = section.get("Header_Title__c") or section.get("Title__c") or ""
    fields = section.get("fields") or []
    if _address_row(section) is not None and all(f.get("control") == "Address" for f in fields):
        # an address's own section; one the original look keeps among the person's questions (About You) is not about the
        # address alone (issue 481)
        found = [patterns.subtitle("address", "second_address" if section.get("condition") else None)]
    else:
        asked = [f for f in fields if not f.get("ux_only")]
        labels = [{"label": c.get("label")} for f in asked for c in (f.get("repeater") or {}).get("columns") or []] or asked
        asks = {"Header_Title__c": title, "fields": labels, "component_type": section.get("component_type")}
        best = patterns.best_section(asks)
        fits = best and patterns.subtitle_fits(best, asks)
        found = [asked_subtitle(best, [str(f.get("label") or "") for f in labels], kind, section.get("common_variant") or patterns.variant_of(best, asks))] if fits else []
    # A section that is only a statement and its box: its title repeats the question, so no line came and the draw was refused (issue 717)
    statement = STATEMENT_LINE if fields and all(f.get("variant") == "attestation" for f in fields) else ""
    for line in [*found, questions_line(fields, title), statement]:
        if line and not restates_title(line, title):
            return line
    return ""
# A format hint as a placeholder (help.placeholder), by the plan's control and variant; other inputs have no honest hint
PLACEHOLDERS = {("FormattedInput", "email"): "name@example.com", ("FormattedInput", "url"): "https://"}
THEMES = ("box", "shadow", "visualPicker")  # headers.theme: an inner section theme other than the house's clean
# A packaged generic question field (Boolean Question 1): its own label is never the question's words
GENERIC = re.compile(r"Question_?\(?\d+\)?(__c)?$|^Rating_\d+__c$|Question \(?\d+\)?$", re.I)


class _Follow:
    """One pass of the principles over a plan: the org's choice written where it is clear, each one recorded in `applied`."""

    def __init__(self, plan: dict):
        self.plan = plan
        org = plan["principles"]
        self.applied = org.setdefault("applied", [])
        self.done = {(a.get("id"), a.get("key")) for a in self.applied if isinstance(a, dict)}
        self.original = originalrule.adds_nothing(plan)
        self.public = buildlist.guests_may(plan)
        self.built = planrules.is_built(plan)  # a form in the org keeps what it shows
        self.lines = []

    def clear(self, key: str):
        return _clear(self.plan, key)

    def __call__(self, target: dict, ident: str, key: str, value, principle: str, section: str, where: str) -> bool:
        if (ident, key) in self.done or planrules.kept(self.plan, key) or self.asked(target, ident, key):
            return False
        if value is None:
            target.pop(key, None)
        else:
            target[key] = value
        self.record(ident, key, principle, section, f"{where}: {key} is {value!r}, the org's design principle ({orgprinciples.info(principle)[1]})")
        return True

    def asked(self, target: dict, ident: str, key: str) -> bool:
        """The person set this on the drawn design (askedfor.py): it wins over every principle, whatever value they gave it."""
        what, _, name = ident.partition(":")
        return askedfor.holds(self.plan, what, askedfor.section_id(target) if what == "section" else name, {"fieldPrompt__c": "help"}.get(key, key))

    def outside(self, ident: str, key: str, principle: str, line: dict) -> None:
        """A principle the design system's own page does not allow here: kept for the reply (dslimits.py), one row a question."""
        rows = [r for r in self.plan["principles"].get("outside") or [] if (r.get("id"), r.get("key")) != (ident, key)]
        self.plan["principles"]["outside"] = rows + [{"id": ident, "key": key, "principle": principle, **line}]

    def inside(self, ident: str, key: str) -> bool:
        """The exception kept for this question is taken away; whether there was one."""
        rows = self.plan["principles"].get("outside") or []
        found = [r for r in rows if (r.get("id"), r.get("key")) == (ident, key)]
        if found:
            self.plan["principles"]["outside"] = [r for r in rows if r not in found]
        return bool(found)

    def record(self, ident: str, key: str, principle: str, section: str, line: str) -> None:
        self.done.add((ident, key))
        self.applied.append({"id": ident, "key": key, "principle": principle, "section": section})
        self.lines.append(line)


# ---- section appliers: (follow, section, sid, title, where); a titled section shows its header ----------------------------

def _titled(section: dict) -> bool:
    return bool(section.get("Header_Title__c")) and section.get("Show_Header__c") is not False


def follow_frame(do: _Follow, section, sid, title, where) -> None:
    frame = do.clear("headers.frame")
    if _titled(section) and section.get("fields") and frame in FRAMES and not section.get("Section_Frame__c"):
        do(section, sid, "Section_Frame__c", frame, "headers.frame", title, where)


def follow_style(do: _Follow, section, sid, title, where) -> None:
    style = do.clear("headers.style")
    if _titled(section) and not section.get("Header_Style__c"):
        if style in HEADER_STYLES:
            do(section, sid, "Header_Style__c", style, "headers.style", title, where)
        elif style == "divider" and not section.get("Header_Display__c"):
            do(section, sid, "Header_Display__c", "Divider", "headers.style", title, where)


def follow_theme(do: _Follow, section, sid, title, where) -> None:
    """The theme of the component's own inner sections (sectionTheme__c), where the org's is not the house's clean."""
    theme = do.clear("headers.theme")
    if theme in THEMES and section.get("fields") and not section.get("inner_frame"):
        do(section, sid, "inner_frame", theme, "headers.theme", title, where)


def follow_density(do: _Follow, section, sid, title, where) -> None:
    """Clean: no subtitle of the run's own under a titled section (the source's own subtitle stays). Rich: the run's
    one-line subtitle under a titled section that has none, with the optimised look (the original adds no words)."""
    density = do.clear("help.density")
    # The run records the line it wrote (subtitle_by_run): a subtitle changed since is the plan's own and stays
    if density == "clean" and section.get("Header_Subtitle__c") and section.get("Header_Subtitle__c") == section.get("subtitle_by_run") \
            and not section.get("subtitle_source"):
        if do(section, sid, "Header_Subtitle__c", None, "help.density", title, where):
            section.pop("subtitle_by_run", None)  # it is on no board now: read from the plan, it was reported to the person as a line of the form (issue 753)
    elif density == "rich" and _titled(section) and section.get("fields") and not section.get("Header_Subtitle__c") and not do.original:
        line = subtitle_for(section, planrules.kind(do.plan))
        if line and do(section, sid, "Header_Subtitle__c", line, "help.density", title, where):
            section["subtitle_by_run"] = line


def follow_long_text(do: _Follow, section, sid, title, where) -> None:
    """headers.grouping accordion: a long section text (planrules.TEXT_WORDS words, an agreement) closes under a title, the
    one place form-design picks an accordion; the house leaves it open unless the plan closes it."""
    if do.clear("headers.grouping") == "accordion" and not section.get("rich_text_collapsed") \
            and len(planrules._norm(section.get("rich_text")).split()) >= planrules.TEXT_WORDS:
        do(section, sid, "rich_text_collapsed", section.get("Header_Title__c") or "Read the full text", "headers.grouping", title, where)


def follow_show(do: _Follow, section, sid, title, where) -> None:
    """Hidden: a titled section's header is not shown (Show_Header__c false). The title stays in the plan, as the
    section's name in the canvas notes and the admin title."""
    if do.clear("headers.show") == "hidden" and _titled(section) and section.get("fields") and "Show_Header__c" not in section:
        do(section, sid, "Show_Header__c", False, "headers.show", title, where)


# ---- field appliers: (follow, section, field, fid, title, where) ----------------------------------------------------------

def follow_display(do: _Follow, section, f, fid, title, here) -> None:
    control, variant = f.get("control"), f.get("variant") or "standard"
    if do.built and not f.get("added") or f.get("added") and control == "Picklist":
        return  # what is on the built form keeps the control it has, and a list or radio buttons asked for by an add is that (new_question.py): 44 languages became 44 radio buttons (issue 826)
    choices = len(ladder.options(f))
    do.inside(fid, "variant")  # judged again below: only an exception that holds now is kept for the reply
    wanted = {"Picklist": PICKLIST, "MultiPicklist": MULTI}.get(control, {}).get(do.clear(f"display.{str(control).lower()}"))
    principle = f"display.{str(control).lower()}"
    followed = any(a.get("id") == fid and a.get("key") == "variant" for a in do.applied)
    if wanted and not dslimits.fits(control, wanted, choices, do.public) and not do.asked(f, fid, "variant"):
        # The component's own page has the last word: its list for this many choices, also where an earlier draw followed the principle past it
        house = house_picklist(f) if control == "Picklist" else "multiselectcheckbox"
        if variant == house or followed and variant == wanted:
            if variant != house:
                f["variant"] = house
                do.applied[:] = [a for a in do.applied if (a.get("id"), a.get("key")) != (fid, "variant")]
                do.lines.append(f"{here}: variant is {house!r}: {wanted} is for at most {dslimits.PICKLIST_MOST.get(wanted)} choices (dslimits.py), and this has {choices}")
            do.outside(fid, "variant", principle, {"label": str(f.get("label") or ""), "wanted": wanted, "choices": choices})
        return
    if control == "Picklist" and variant == house_picklist(f) and PICKLIST.get(do.clear("display.picklist")) not in (None, variant):
        do(f, fid, "variant", PICKLIST[do.clear("display.picklist")], "display.picklist", title, here)
    elif control == "MultiPicklist" and variant == "multiselectcheckbox" and MULTI.get(do.clear("display.multipicklist")) not in (None, variant):
        do(f, fid, "variant", MULTI[do.clear("display.multipicklist")], "display.multipicklist", title, here)
    elif control == "Checkbox" and variant == "standard" and CHECKBOX.get(do.clear("display.checkbox")) not in (None, variant):
        do(f, fid, "variant", CHECKBOX[do.clear("display.checkbox")], "display.checkbox", title, here)
    elif (control, variant) in (("TextInput", "standard"), ("FormattedInput", "email"), ("FormattedInput", "phone"), ("DateInput", "standard")) \
            and do.clear("display.typed") == "text" and typed(f) and not f.get("field_type") and (fid, "control") not in do.done:
        if do(f, fid, "control", "TextInput", "display.typed", title, here):  # typed_controls left it a text box
            f["variant"] = "standard"


def follow_widths(do: _Follow, section, f, fid, title, here) -> None:
    house = HOUSE_WIDTHS.get(f.get("control"), [12, 12, 12])
    wanted = _widths(do.plan, f)
    half = _half(do, section, f, fid)
    if half:
        if f.get("widths") != half:
            f["widths"] = half
            do.lines.append(f"{here}: widths is {half!r}: the design system draws these two on one row (dslimits.py)")
        do.outside(fid, "widths", "layout.across", {"label": str(f.get("label") or "")})
        return
    if do.inside(fid, "widths") and wanted and not do.asked(f, fid, "widths"):  # its other half moved away: the row is its own again
        f["widths"] = wanted if (fid, "widths") in do.done else house
    if wanted and f.get("widths") == house and wanted != house and "source_row" not in f and not planrules.kept(do.plan, "widths"):
        kind = _width_kind(f)
        principle = f"layout.width.{kind}" if do.clear(f"layout.width.{kind}") is not None else "layout.across"
        do(f, fid, "widths", wanted, principle, title, here)


def _half(do: _Follow, section: dict, f: dict, fid: str) -> list | None:
    """This question's width beside the one it shares a row with (dslimits.PAIRS), where the org's principle would give each a row of its own."""
    fields = section.get("fields") or []
    at = next((n for n, other in enumerate(fields) if other is f), -1)
    shared = dslimits.pairs(fields)
    if at not in shared or do.built or planrules.kept(do.plan, "widths"):
        return None
    other = fields[at + 1] if at + 1 in shared and dslimits.pairs(fields[at:at + 2]) else fields[at - 1]
    if any("source_row" in x or do.asked(x, _fid(x), "widths") for x in (f, other)):
        return None
    return shared[at] if any((_widths(do.plan, x) or [0])[0] == dslimits.FULL for x in (f, other)) else None


def _fid(f: dict) -> str:
    return f"field:{f.get('source_id') or f.get('field') or f.get('label')}"


def follow_prompt(do: _Follow, section, f, fid, title, here) -> None:
    """Prompt: the help text is a prompt above the input (fieldPrompt__c) in place of help text."""
    config = f.get("config") or {}
    if do.clear("help.prompt") == "prompt" and f.get("help") and f.get("variant") != "attestation" and not config.get("fieldPrompt__c"):
        text = f["help"]
        if do(f.setdefault("config", {}), fid, "fieldPrompt__c", text, "help.prompt", title, here):
            f.pop("help", None)
            f.pop("helpTextDisplay", None)


def follow_help(do: _Follow, section, f, fid, title, here) -> None:
    help_at = do.clear("help.display")
    if f.get("help") and not f.get("helpTextDisplay") and help_at in HELP and help_at != "Below Field":
        do(f, fid, "helpTextDisplay", help_at, "help.display", title, here)


def follow_placeholder(do: _Follow, section, f, fid, title, here) -> None:
    hint = PLACEHOLDERS.get((f.get("control"), f.get("variant")))
    if do.clear("help.placeholder") == "placeholder" and hint and not f.get("placeholder"):
        do(f, fid, "placeholder", hint, "help.placeholder", title, here)


def follow_variant(do: _Follow, section, f, fid, title, here) -> None:
    placement = do.clear("labels.variant")
    if placement in ("label-inline", "label-stacked") and not (f.get("config") or {}).get("labelVariant__c") and f.get("variant") != "attestation" \
            and (fid, "labelVariant__c") not in do.done:
        do(f.setdefault("config", {}), fid, "labelVariant__c", placement, "labels.variant", title, here)


def follow_wording(do: _Follow, section, f, fid, title, here) -> None:
    control, variant = f.get("control"), f.get("variant") or "standard"
    word = orgprinciples.term(f.get("field"), f.get("label"), WORDING_KIND.get((control, variant), WORDING_KIND.get(control)),
                              f.get("object") or section.get("object") or "Form_Submission__c")
    said = do.clear(f"labels.wording.{word}") if word else None
    if said and not do.original and f.get("label") and not f.get("as_asked") and str(f["label"]).strip(" :*").lower() != str(said).lower():
        do(f, fid, "label", said, f"labels.wording.{word}", title, here)


def dictionary_label(f: dict) -> str | None:
    """The field's own label: the plan's reading of the org, else the package's list for a packaged Form Submission field.
    None for a generic question field (Boolean Question 1), whose own label is never the question."""
    name = fieldfit.bare(f.get("field"))
    if not name or GENERIC.search(name):
        return None
    label = f.get("field_label")
    if not label and str(f.get("object") or "Form_Submission__c").removeprefix("FlowToolKit__") == "Form_Submission__c":
        label = next((r.get("label") for r in fieldfit.packaged_rows() if fieldfit.bare(r["name"]).lower() == name.lower()), None)
    return None if not label or GENERIC.search(str(label)) else str(label)


def follow_label_source(do: _Follow, section, f, fid, title, here) -> None:
    """The field's own label in place of the source's words, with the optimised look (the original keeps its words). An
    org wording principle for the same field goes first."""
    own = dictionary_label(f) if do.clear("labels.source") == "field" else None
    if own and not do.original and f.get("label") and not f.get("as_asked") and f.get("variant") != "attestation" and str(f["label"]).strip(" :*") != own:
        do(f, fid, "label", own, "labels.source", title, here)


# ---- page appliers: (follow, page, p) --------------------------------------------------------------------------------------

def _person(f: dict) -> bool:
    """A person's name or contact question (first or last name, email, phone, birth date, or a packaged ContactN field)."""
    control, variant = f.get("control"), f.get("variant") or "standard"
    kind = WORDING_KIND.get((control, variant), WORDING_KIND.get(control))
    word = orgprinciples.term(f.get("field"), f.get("label"), kind, f.get("object") or "Form_Submission__c")
    return word in orgprinciples.TERMS or bool(re.match(r"Contact\d+_", planrules._bare(f.get("field"))))


def _units(fields: list) -> list:
    """The section's fields as related runs that stay together: an address block, a signature block, a run of name and
    contact questions, else one field each."""
    keep = {planrules._bare(n) for names in (planrules.SIGNATURE_FIELDS, planrules.GUARDIAN_FIELDS) for n in names.values()}
    units = []
    for f in fields:
        last = units[-1][-1] if units else None
        joined = last is not None and ((f.get("control") == "Address" and last.get("control") == "Address" and f.get("variant") != "Address")
                                       or (planrules._bare(f.get("field")) in keep and planrules._bare(last.get("field")) in keep)
                                       or (_person(f) and _person(last)))
        units[-1].append(f) if joined else units.append([f])
    return units


def _large(fields: list) -> list:
    return [(f.get("widths") or [12, 12, 12])[0] for f in fields]


def follow_rows(do: _Follow, page: dict, p: int) -> None:
    """Rows per section (layout.rows), a soft guide, only where the run chose the sections itself: a brief or a flat
    source with no sections of its own (`grouped_by_run`, starter_plan.py). The org's usual row count is a target, never
    a cutoff: the fields are grouped in order, a new section starts before a related run (a name and contact run, an
    address or a signature block) that would pass the target, and a run is never split, so a section may go over it.
    Each later section is "More details", as the run names its own; and neighbouring sections the run chose that are
    under the target are joined while they stay within it. A section the plan or the source named is never split or
    joined (#382); nor a repeater or table, the original look, or with `keep` sections. Once only (`applied`)."""
    most = orgprinciples.ROWS_MAX.get(str(do.clear("layout.rows") or ""))
    if not most or do.original or planrules.kept(do.plan, "sections"):
        return
    out, changed = [], False
    for section in page.get("sections") or []:
        title = section.get("Header_Title__c") or section.get("Title__c") or "untitled"
        sid = f"section:{title}"
        fields = section.get("fields") or []
        repeats = section.get("component_type") == "Table" or any(f.get("control") == "Repeater" for f in fields)
        if not section.get("grouped_by_run") or (sid, "sections") in do.done or repeats or not fields or askedfor.grouped(do.plan, section):
            out.append(section)
            continue
        chunks = [[]]
        for unit in _units(fields):
            if chunks[-1] and orgprinciples.rows(_large(chunks[-1] + unit)) > most:
                chunks.append([])
            chunks[-1] += unit
        if len(chunks) == 1:
            out.append(section)
            continue
        rest = {k: v for k, v in section.items() if k not in OWN_WORDS}
        out.append({**section, "fields": chunks[0]})
        for chunk in chunks[1:]:
            more = {**rest, "Header_Title__c": "More details", "fields": chunk}
            line = subtitle_for(more, planrules.kind(do.plan)) if section.get("subtitle_by_run") else ""
            out.append({**more, **({"Header_Subtitle__c": line, "subtitle_by_run": line} if line else {})})
        do.record(sid, "sections", "layout.rows", title, f"pages[{p}] ({title}): grouped into {len(chunks)} sections of at most {most} rows, "
                                                         "the org's design principle (Rows per section)")
        changed = True
    out = _merge_small(do, out, most, p)
    if changed or out != page.get("sections"):
        page["sections"] = out
        _components(do.plan, page, 0)
        used = {s.get("component") for pg in planrules.pages(do.plan) for s in pg.get("sections") or []}
        do.plan["components"] = [c for c in do.plan.get("components") or [] if c.get("key") in used or not c.get("key")]
        _renumber(do.plan)


def _renumber(plan: dict) -> None:
    """The starter numbers the sections it names ("1 About You"); once rows per section has split or joined them, the
    numbers run again in order, "More details" taking its own. Only when every titled section is the run's: a source's
    or a person's numbers are never touched."""
    sections = [s for page in planrules.pages(plan) for s in page.get("sections") or [] if s.get("Header_Title__c") and not s.get("continues")]
    if not sections or not all(s.get("grouped_by_run") for s in sections) \
            or not any(re.match(r"\d+ \S", str(s["Header_Title__c"])) for s in sections):
        return
    for number, section in enumerate(sections, 1):
        words = re.sub(r"^\d+ (?=\S)", "", str(section["Header_Title__c"]))
        section["Header_Title__c"] = f"{number} {words}"[:80]


def _mergeable(section: dict) -> bool:
    """A section the run chose that may take its neighbour's questions: no address (an address section holds only its
    address), agreement, signature block, repeater, table or show rule of its own."""
    keep = {planrules._bare(n) for names in (planrules.SIGNATURE_FIELDS, planrules.GUARDIAN_FIELDS) for n in names.values()}
    fields = section.get("fields") or []
    return bool(section.get("grouped_by_run") and fields and not section.get("condition") and section.get("component_type") != "Table"
                and starterlook.kind_of(section)[0] != "agreement"  # an agreement or a signature stays a part of its own
                and not any(f.get("control") in ("Address", "Repeater") or planrules._bare(f.get("field")) in keep for f in fields))


def _merge_small(do: _Follow, sections: list, most: int, p: int) -> list:
    """Neighbouring sections the run chose, each under the org's usual row count, are joined while together they stay
    within it (the count is a target both ways); the first one's title stays."""
    out = []
    for section in sections:
        prev = out[-1] if out else None
        if prev is not None and _mergeable(prev) and _mergeable(section) and not any(askedfor.touched(do.plan, s) for s in (prev, section)) \
                and orgprinciples.rows(_large(prev["fields"] + section["fields"])) <= most:
            title = prev.get("Header_Title__c") or prev.get("Title__c") or "untitled"
            prev["fields"] = prev["fields"] + section["fields"]
            do.record(f"section:{title}:{len(prev['fields'])}", "sections", "layout.rows", title,
                      f"pages[{p}] ({title}): took the next section's questions, within the org's {most} rows (Rows per section)")
            continue
        out.append(section)
    return out


def follow_grouping(do: _Follow, page: dict, p: int) -> None:
    """headers.grouping divider: a headerless follow-up section (after another on its page) gets the simple divider above
    its fields (divider_above), the one place form-design separates groups of one block. Accordion closes a long text
    (follow_long_text). A tab set or carousel has no plan section, so it is named in the canvas notes and nothing moves."""
    if do.clear("headers.grouping") != "divider":
        return
    for s, section in enumerate(page.get("sections") or []):
        if s and section.get("fields") and not _titled(section) and not section.get("divider_above"):
            title = section.get("Header_Title__c") or section.get("Title__c") or f"pages[{p}].sections[{s}]"
            do(section, f"section:{title}:{s}", "divider_above", "line", "headers.grouping", title, f"pages[{p}].sections[{s}]")


SECTION_APPLIERS = (follow_frame, follow_style, follow_theme, follow_density, follow_long_text, follow_show)
FIELD_APPLIERS = (follow_display, follow_widths, follow_prompt, follow_help, follow_placeholder, follow_variant, follow_wording, follow_label_source)
PAGE_APPLIERS = (follow_rows, follow_grouping)
# Every principle the library measures, and the applier that follows it (a test checks no key is missing)
APPLIERS = {"display.picklist": follow_display, "display.multipicklist": follow_display, "display.checkbox": follow_display,
            "display.typed": follow_display, "layout.across": follow_widths, "layout.width.*": follow_widths, "layout.rows": follow_rows,
            "headers.frame": follow_frame, "headers.style": follow_style, "headers.show": follow_show, "headers.theme": follow_theme,
            "headers.grouping": follow_grouping, "labels.source": follow_label_source, "labels.variant": follow_variant,
            "labels.wording.*": follow_wording, "help.display": follow_help, "help.placeholder": follow_placeholder,
            "help.prompt": follow_prompt, "help.density": follow_density}


def follow_principles(plan: dict) -> list[str]:
    """The org's choice where a principle is clear, in place of the house default: never over a value the plan chose
    itself, one already followed (`applied`, so a later edit stays), or a name in keep; the org's wording and the field's
    own label never with the original look (the source's words are kept). Every clear principle is followed (APPLIERS)."""
    org = plan.get("principles")
    if not isinstance(org, dict) or not org.get("clear"):
        return []
    do = _Follow(plan)
    kept = sorted(map(str, org.get("outside") or []))
    for _, _, _, section, where in planrules._sections(plan):
        title = section.get("Header_Title__c") or section.get("Title__c") or "untitled"
        sid = f"section:{title}"
        for apply_section in SECTION_APPLIERS[:-1]:
            apply_section(do, section, sid, title, where)
        for i, f in enumerate(section.get("fields") or []):
            fid = _fid(f)
            for apply_field in FIELD_APPLIERS:
                apply_field(do, section, f, fid, title, f"{where}.fields[{i}]")
        SECTION_APPLIERS[-1](do, section, sid, title, where)  # the header hidden last: the frame and style follow a titled section
    for p, page in enumerate(planrules.pages(plan)):
        for apply_page in PAGE_APPLIERS:
            apply_page(do, page, p)
    if sorted(map(str, org.get("outside") or [])) != kept:  # a line, so the plan that is drawn and written has them
        do.lines.append("principles: which questions the design system's own pages keep from one")
    return do.lines


def _long_lists(rows: list) -> str:
    """What the design system says, never the org's way as something a list was kept from: read so, a chat offered to take one past the limit (issue 769)."""
    wanted, most = dslimits.PICKLIST_WORDS.get(rows[0]["wanted"], rows[0]["wanted"]), dslimits.PICKLIST_MOST.get(rows[0]["wanted"])
    many = [f"{_said_label(r)} ({r['choices']} choices)" for r in rows]
    listed = f"{', '.join(many[:-1])} and {many[-1]}" if len(many) > 1 else many[0]
    return f"{listed} {'are dropdowns' if len(many) > 1 else 'is a dropdown'}: the design system keeps {wanted} for lists of up to {most}."


def _staff_only(rows: list) -> str:
    return ("Your forms use the two-list picker for several choices, which is for forms only staff fill in. Here "
            + (f"{_said_label(rows[0])} is check boxes." if len(rows) == 1 else f"these are check boxes: {', '.join(map(_said_label, rows))}."))


def _said_label(row: dict) -> str:
    return str(row.get("label") or "a question").strip(" :*")


OUTSIDE_WORDS = {"display.picklist": _long_lists, "display.multipicklist": _staff_only,
                 "layout.across": lambda rows: "Your forms put one question on a row; short pairs such as first and last name share one, as Flow Tool Kit's design draws them."}


def outside_lines(plan: dict) -> list[str]:
    """For the reply: each principle of the org the design system's own pages kept from a question, in one short line a principle. One with no words of its
    own here is said all the same, so none is ever kept from the person."""
    now = {_fid(f) for _, _, _, section, _ in planrules._sections(plan) for f in section.get("fields") or []}
    kinds: dict = {}
    for row in (plan.get("principles") or {}).get("outside") or []:
        if isinstance(row, dict) and row.get("id") in now:
            kinds.setdefault(str(row.get("principle")), []).append(row)
    other = lambda name, rows: (f"Your forms' own way with {orgprinciples.info(name)[1].lower()} is not used for "  # noqa: E731
                                f"{', '.join(map(_said_label, rows))}: Flow Tool Kit's design draws it another way.")
    return [OUTSIDE_WORDS[name](rows) if name in OUTSIDE_WORDS else other(name, rows) for name, rows in kinds.items()]


def box_lines(plan: dict) -> list[str]:
    """Each titled box that goes on with the section above it (placing.boxes) has a line of its own, from the questions it holds now, as every titled
    section has (issues 476 and 754). A line the person or the source gave stays."""
    lines = []
    for section in [] if planrules.is_built(plan) or planrules.is_original(plan) or copyrules.density(plan) == "clean" else [s for p in planrules.pages(plan) for s in p.get("sections") or []]:
        has = section.get("Header_Subtitle__c")
        if section.get("continues") and section.get("Header_Title__c") and (not has or has == section.get("subtitle_by_run")):
            line = subtitle_for(section, planrules.kind(plan))
            if line and line != has:
                section["Header_Subtitle__c"] = section["subtitle_by_run"] = line
                lines.append(f"{section['Header_Title__c']}: its line, from the questions it holds")
    return lines


class _Words(HTMLParser):
    """The words of a text, and whether it is words alone: one run of them, with no link, emphasis, list, picture or look of its own."""
    PLAIN, BREAKS = {"p", "div", "span", "br"}, {"p", "div", "br"}
    LAYOUT = re.compile(r"\s*(?:(?:margin|padding)(?:-\w+)?|text-align|line-height|font-family)\s*:[^;]*", re.I)

    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.runs, self.alone = [""], True
        self.feed(str(markup or ""))
        self.close()

    def handle_starttag(self, tag, attrs):
        look = [part for k, v in attrs if k == "style" for part in str(v or "").split(";") if part.strip()]
        self.alone = self.alone and tag in self.PLAIN and all(k in ("class", "id", "dir", "lang", "style") for k, _ in attrs) and all(self.LAYOUT.fullmatch(x) for x in look)
        self.runs += [""] if tag in self.BREAKS else []

    def handle_endtag(self, tag):
        self.runs += [""] if tag in self.BREAKS else []

    def handle_data(self, data):
        self.runs[-1] += data

    def _other(self, *_):
        self.alone = False

    handle_decl = unknown_decl = handle_pi = _other


def only_words(markup) -> str | None:
    """The text's words when words are all it holds, so they can be said somewhere else with nothing lost; None for any other text."""
    read = _Words(markup)
    runs = [run for run in (" ".join(r.split()) for r in read.runs) if run]
    return runs[0] if read.alone and len(runs) == 1 else None


def intros_back(plan: dict) -> list[str]:
    """Each intro its banner said is on its page again before the rules run, so `said_twice` judges it on every draw, whatever the header is now."""
    texts = []
    for page in planrules.pages(plan):
        if isinstance(page.get("intro_in_banner"), str) and not planrules.is_built(plan):
            text = page.pop("intro_in_banner")
            texts.append(text)
            if not page.get("Details__c") and not askedfor.holds(plan, "page", askedfor.page_id(page), "Details__c"):
                page["Details__c"] = text
    return texts


def said_twice(plan: dict, before: list | tuple = ()) -> list[str]:
    """A page's intro that its banner already says, word for word, is taken off the page: it was drawn twice, one above the other (issue 754).
    Only when nothing of it is lost: a banner holds words and no link, list or emphasis (issue 670), and shows them in the Stacked header alone.
    The intro is kept beside the page (`intros_back`, which gives the ones an earlier draw took off: `before`). A line for each that changed."""
    lines, still = [], list(before)
    for page in [] if planrules.is_built(plan) else planrules.pages(plan):
        head = built.page_header(page) if page.get("Details__c") else {}
        lead = str(head.get("Header_Lead__c") or "") if head.get("Header_Title__c") else ""  # with no title no heading is drawn
        said, words = only_words(page.get("Details__c")), only_words(page.get("Description__c") if "Description__c" in lead else lead)
        if said and said == words and not askedfor.holds(plan, "page", askedfor.page_id(page), "Details__c"):
            page["intro_in_banner"] = page.pop("Details__c")  # it still is a page with something to explain, so its header stays (planrules)
            if page["intro_in_banner"] in still:
                still.remove(page["intro_in_banner"])
                continue
            lines.append(f"{page.get('Page_Label__c')}: its intro is in the banner, so it is not said again under it")
    return lines + ["an intro its banner no longer says is on its page again" for _ in still]


def principle_notes(plan: dict) -> list[str]:
    """The canvas notes' lines: which principle shaped which section, one line each, the clear ones this form gave nothing
    to change, and the areas the house kept."""
    org = plan.get("principles")
    if not isinstance(org, dict):
        return []
    clear, lines, seen = org.get("clear") or {}, [], set()
    for a in org.get("applied") or []:
        pair = (a.get("section"), a.get("principle"))
        if pair in seen or a.get("principle") not in clear:
            continue
        seen.add(pair)
        lines.append(f"Org design principle, {a.get('section')}: {orgprinciples.short(a['principle'], clear[a['principle']])}")
    used = {a.get("principle") for a in org.get("applied") or []}
    grouping = (clear.get("headers.grouping") or {}).get("choice")
    if grouping in ("tab set", "carousel"):
        lines.append(f"Org design principle, {orgprinciples.short('headers.grouping', clear['headers.grouping'])}: the plan has no {grouping} "
                     "section, so the form groups its questions in titled sections")
        used.add("headers.grouping")
    idle = [orgprinciples.short(k, v) for k, v in clear.items() if k not in used]
    if idle:
        lines.append(f"Org design principles followed with nothing to change on this form (the house already does it, or no question "
                     f"of that kind): {'; '.join(idle)}")
    if org.get("unclear"):
        lines.append(f"No clear org preference, so the house default stays: {', '.join(org['unclear'])}")
    return lines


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
            theirs_section = {**frame, "Header_Title__c": GUARDIAN_TITLE, "fields": theirs}
            # Its line of context when the build is optimised for Flow Tool Kit (Q56); the original look adds no words of the
            # run's own, only the source's (Q58, issue 486)
            line = "" if planrules.is_original(plan) else subtitle_for(theirs_section, planrules.kind(plan))
            out += [{**section, "fields": rest}, {**theirs_section, **({"Header_Subtitle__c": line, "subtitle_by_run": line} if line else {})}]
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
    lines = typed_controls(plan) + numbers(plan, ir) + consents(plan)
    if not planrules.kept(plan, "custom_address"):
        lines += address_blocks(plan, split, originalrule.adds_nothing(plan))
    # The signature block and the guardian's own section are trained common-form patterns of the design system: drawn in
    # either look (issue 452)
    lines += guardian_sections(plan, split) + signature_layout(plan) + guardian_rule(plan, ir) + follow_principles(plan)
    lines += address_headings(plan) + row_choices(plan)
    return lines if json.dumps(plan, sort_keys=True) != before else []


ADDRESS_TITLE = re.compile(r"\baddress(es)?\b", re.I)


def address_headings(plan: dict) -> list[str]:
    """An address in its own part is named by a heading the package draws from the row's label, the street question's
    words ("Street address"; build-template fieldmap.address_title, which the board reads too). Under a section already
    titled for an address ("2 Address", "Mailing Address") that heading says it twice, and where the section header is
    hidden (the org's principles, Show_Header__c false) it would be the only heading the form shows, so the row says
    `address_heading: false` there: no heading, the label kept for screen readers and messages. Never with the original
    look (the source's own heading is kept), and never over an address_heading the plan set itself (#409)."""
    if originalrule.adds_nothing(plan):
        return []
    lines = []
    for _, _, _, section, where in planrules._sections(plan):
        hidden = section.get("Show_Header__c") is False
        titled = ADDRESS_TITLE.search(str(section.get("Header_Title__c") or section.get("Title__c") or ""))
        if not (hidden or titled):
            continue
        for i, f in enumerate(section.get("fields") or []):
            if f.get("control") == "Address" and f.get("variant") == "Address" and "address_heading" not in f:
                f["address_heading"] = False
                why = "its section's header is hidden" if hidden else "its section's title already names it"
                lines.append(f"{where}.fields[{i}]: the address draws no heading of its own ({f.get('label')!r}): {why} (#409)")
    return lines
