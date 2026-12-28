"""Another person's details in their common shape, in both looks (issue 456, Q52): an emergency contact on the Contact 2
fields (First, Last, Relationship, Phone; a single "Name" line split into First and Last) and references as one Repeater
(Name, How they know you, Phone, Email), numbered copies folded into its rows.

The source keeps its questions, wording and order: a question takes the common section's field, control and widths, and
one the pattern has no part for stays as asked. Whether these people become Contact records or stay as answers on the
submission is not drawn: it is plan.contact_records, decided at the build (patterns.record_plan).
"""
from __future__ import annotations

import pathlib
import re
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import patterns  # noqa: E402  the design system's common sections (design-system/patterns/)


def _entry(field: dict, part: dict, label: str, required: bool) -> dict:
    """A question on one of the common section's parts: its field, control and widths, the source's label and flag."""
    entry = {k: v for k, v in field.items() if k not in ("new_field", "meaning_check", "options", "add_values")}
    entry.update(label=label, field=f"FlowToolKit__{part['field']}", control=part["control"],
                 variant=part["variant"] if part["control"] == "FormattedInput" else "standard",
                 widths=list(part["widths"]), required=required, status="supported",
                 placement="submission: the common section's packaged field")
    if part["control"] == "Picklist":  # the packaged picklist's own values (Relationship to Contact 1)
        from . import fieldfit  # noqa: E402
        values = (fieldfit.packaged().get(part["field"].lower()) or {}).get("values") or []
        if values:
            entry["options"] = [{"label": v, "value": v} for v in values]
        else:
            entry.update(control="TextInput", variant="standard")
    return entry


def _titled(title: str, pattern: str) -> bool:
    return any(patterns._has(str(title or "").lower(), w) for w in (patterns.section(pattern) or {}).get("title_words") or [])


def _pattern(section: dict, page_label) -> tuple[str | None, bool]:
    """(the other person's common section this section is, whether only its page's title says so). Only a title that
    names it counts: a respondent's own Name and Phone are never Contact 2. A section the starter titled itself
    ("About You", grouped by what its questions ask) is read under its page's title ("Emergency Contact")."""
    if said := patterns.named_as(section):
        return said[0] if said[0] in patterns.OTHER_PEOPLE else None, False
    from . import starterlook  # noqa: E402
    own = str(section.get("Header_Title__c") or "").strip()
    titles = [own]
    if page_label and (not own or own.lower() in {t.lower() for t in starterlook.TITLES.values()} | set(starterlook.FALLBACK_TITLES)):
        titles.append(str(page_label))
    for title in titles:
        pattern = patterns.best_section({"Header_Title__c": title, "fields": section["fields"]})
        if pattern in patterns.OTHER_PEOPLE and _titled(title, pattern):
            return pattern, title != own
    return None, False


def emergency(section: dict) -> list[dict]:
    """The emergency contact on Contact 2. Returns the changes from the source (a split Name line)."""
    fields = section["fields"]
    out, changes = [], []
    for field, chosen in zip(fields, patterns.assign_parts("emergency_contact", [f.get("label") for f in fields])):
        if field.get("control") == "Address" or not chosen:
            out.append(field)
            continue
        required = bool(field.get("required"))
        if len(chosen) == 2:  # one Name line: Contact 2 is a person, asked First and Last
            first = _entry(field, chosen[0], chosen[0]["label"], required)
            last = _entry(field, chosen[1], chosen[1]["label"], required)
            last["source_id"] = f"{field.get('source_id')}#last"
            first["label_change"] = last["label_change"] = f"The source asks {field.get('label')!r} on one line"
            out += [first, last]
            changes.append({"change": f"{field.get('label')} is asked as First name and Last name",
                            "why": "the emergency contact is Contact 2, a person with a first and a last name",
                            # Q52 (owner, 2026-12-14): the common shape in both looks, so the added Last name is approved
                            "kind": "web", "source_id": last["source_id"], "approved": True})
            continue
        out.append(_entry(field, chosen[0], field.get("label") or chosen[0]["label"], required))
    section["fields"] = out
    section["common_section"] = "emergency_contact"
    return changes


# A Repeater's row is a Form Submission of its own, a child of the main one: its Contact 2 fields are that reference's,
# never the main submission's emergency contact (repeating-data, Rows in and out; planrules.wiring_problems)
ROW_PLACEMENT = ("submission: each row's own Form Submission, a child of the main one, on the common section's packaged "
                 "field; never the main submission's emergency contact")


def row_limits(count: int, required: bool, max_set=None) -> dict:
    """The References Repeater's Min__c and Max__c, the one place both routes take them from: `count` is how many
    references the source asks, the description's number ("two references", ftk-start brief-mode step 4) or the blocks
    the source prints (Reference 1 and Reference 2: 2). Rows start at the minimum and a minimum of 0 creates no row
    (repeating-rows.md, Minimum and maximum rows): the canvas drew References empty, no fields and no Add button (issue
    472 on a brief, issue 474 on a PDF whose two printed blocks mark nothing required). So the count asked is the
    minimum, and never below 1: the References Repeater has no header, so its Add button sits on its rows (design system
    Repeater page, "a repeater with no header shows New on every record"), and at 0 the canvas and the form show no row and
    no way to add one (issue 481: one printed block listed, the other dropped, nothing required, drew it empty again).
    `required` is kept for callers; the common section's own minimum (0) is never the Repeater's."""
    shape = (patterns.section("references") or {}).get("repeat") or {}
    low = max(1, count)
    return {"Min__c": low, "Max__c": max(low, count, int(max_set or shape.get("max") or count))}


def references(section: dict, later: list | tuple = (), words: str = "", read: dict | None = None) -> tuple[list[dict], list[dict]]:
    """References as one Repeater: the first copy's questions are a row, the later copies fold into its rows, the copies
    numbered in this section and each later references section asked right after it ("Reference 1", "Reference 2": one
    block each in a brief) alike. `words`: a brief's description, whose count ("two references") is the minimum
    (ftk-start brief-mode, step 4). `read`: a converted source's own labels by id: they say which questions are copies, whatever
    words the form shows, and the source's count of blocks is the rows' maximum too (issue 729). Returns (the folded questions for plan.dropped, the changes from the source)."""
    fields = list(section["fields"])
    groups = patterns.copies([(read or {}).get(f.get("source_id")) or f.get("label") for f in fields])
    for other in later:  # each later section is one more copy
        groups.append(list(range(len(fields), len(fields) + len(other["fields"]))))
        fields += other["fields"]
    if later or patterns.COPY.search(str(section.get("Header_Title__c") or "")):
        from . import starterlook  # noqa: E402
        section["Header_Title__c"] = starterlook.TITLES["references"]  # "Reference 1" names one row, not the section
    row = [fields[i] for i in groups[0]]
    labels = [patterns.row_label(f.get("label")) for f in row]
    out = []
    for field, label, chosen in zip(row, labels, patterns.assign_parts("references", labels)):
        out.append(dict(_entry(field, chosen[0], label, bool(field.get("required"))), placement=ROW_PLACEMENT)
                   if chosen else {**field, "label": label})
    # row_of: the first row's question it repeats, so the drop check finds the Repeater that asks it (issue 626)
    folded = [{"source_id": fields[i].get("source_id"),
               "row_of": fields[groups[0][min(n, len(groups[0]) - 1)]].get("source_id"),
               "reason": f"Asked as another row of the {section.get('Header_Title__c') or 'References'} Repeater"}
              for group in groups[1:] for n, i in enumerate(group)]
    # The blocks the source prints, counted from its read (starter_plan.printed_copies), when the spec listed fewer
    asked = max(len(groups), int(section.pop("source_copies", 0) or 0))
    stated = patterns.asked_count("references", words)
    # Only a source that repeats the block keeps its own limits. A spec's "| repeater" or "| table" on printed blocks is
    # the chat's word, never the source's: it gave Min 1, Max 99 and "Add another" (spec_plan, starter_plan.repeater),
    # and "| table" drew a Table (issue 477). The common section's control and rows are final (Q52)
    by_spec = section.pop("repeat_by_spec", None)
    if by_spec is not None and not by_spec.get("add"):
        section.pop("New_Action_Button_Label__c", None)
    if stated or by_spec is not None or section.get("component_type") != "Repeater":
        limits = row_limits(stated or asked, any(f.get("required") for f in row), asked if read else None if by_spec is not None else section.get("Max__c"))
        section.update(limits, Max__c=max(limits["Max__c"], asked))  # room for every block the source prints
    section.update(fields=out, component_type="Repeater", Enable_New_Action__c=True, common_section="references",
                   common_rows={"Min__c": section["Min__c"], "Max__c": section["Max__c"]})
    section.setdefault("New_Action_Button_Label__c", "Add a reference")
    changes = []
    if asked > 1:
        changes.append({"change": f"The {asked} references are one Repeater, a row each",
                        "why": "references are one repeating section: the same questions per person, room for each",
                        "kind": "web"})
    return folded, changes


def _holds(pattern: str, section: dict) -> bool:
    """Whether a section `apply` marked as another person's is still theirs: a question of it is on one of that person's packaged
    fields, or its title still names them, and it is not surely another common section by now (issue 719)."""
    if patterns.named_as(section):
        return patterns.named_as(section)[0] == pattern
    title = section.get("Header_Title__c") or section.get("Title__c")
    fields = section.get("fields") or []
    theirs = {f"FlowToolKit__{p['field']}" for p in patterns.parts(pattern)}
    on_theirs = any(str(f.get("field") or "").replace("*__", "FlowToolKit__") in theirs for f in fields)
    asks = any(any(chosen) for chosen in patterns.assign_parts(pattern, [f.get("label") for f in fields]))
    if not asks or not (on_theirs or _titled(title, pattern)):
        return False
    return _titled(title, pattern) or patterns.best_section(section) in (None, pattern, "contact", "second_person") and on_theirs


def mark(plan: dict) -> None:
    """Every section that surely is a common section says so, in both looks: `common_section`, and `common_variant` when it is
    one of its variants (a guardian's signature, the form's second address, a group of guests). Issue 719: only an emergency
    contact and references carried it, and the other matches were thrown away. The mark is all that is written: the source
    decides the questions, their words and their order. Safe to run again: a section that changed is read again, and the
    two shapes `apply` gives keep their own mark while the section is still that person's (_holds)."""
    before: list = []
    drawn_before = (plan.get("spec") or {}).get("participants") or []  # how a design of an older version keeps the same word
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            if section.get("component") in drawn_before:
                section["common_said"] = "second_person participant"
            pattern = section.get("common_section")
            if pattern not in patterns.OTHER_PEOPLE or not _holds(pattern, section):
                if pattern == "references":
                    section.pop("common_rows", None)  # the row limits were the References Repeater's
                pattern = patterns.best_section(section)
                # Another person's section is only one whose title says so, and `apply` has marked those (_pattern)
                if pattern in patterns.OTHER_PEOPLE and not patterns.named_as(section) and not _titled(section.get("Header_Title__c") or section.get("Title__c"), pattern):
                    pattern = None
            variant = patterns.variant_of(pattern, section, before) if pattern else None
            for key, value in (("common_section", pattern), ("common_variant", variant)):
                if value:
                    section[key] = value
                else:
                    section.pop(key, None)
            before += [pattern] if pattern else []
    _who_is_who(plan)


def _who_is_who(plan: dict) -> None:
    """The people of the form together (issue 741): a camp form asks its parent, its camper and an emergency contact, and each section
    alone cannot say who fills it in. Beside a parent's or the respondent's own section, a student with a birthdate or a grade is who
    takes part (the Contact 2). A parent's section on a form that asks nobody else's name is the respondent's own, Contact 1, and so is
    one beside whoever has the one Contact 2 there is: the one who takes part, or the emergency contact."""
    sections = [s for page in plan.get("pages") or [] for s in page.get("sections") or [] if s.get("component_type") not in ("Repeater", "Table")]
    of = lambda name: [s for s in sections if s.get("common_section") == name]  # noqa: E731
    if of("contact") or of("second_person"):
        for section in sections:
            if section.get("common_section") in (None, "contact") and patterns.takes_part(section, perhaps=True) \
                    and any(s is not section for s in [*of("contact"), *of("second_person")]):
                section.update(common_section="second_person", common_variant="participant")
    guardians = [s for s in of("second_person") if s.get("common_variant") == "guardian"]
    others = [s for s in sections if s not in guardians and s.get("common_section") != "signature" and any(A_NAME.search(str(f.get("label") or "")) for f in s.get("fields") or [])]
    drawn = any("Contact2_" in str(f.get("field") or "") for s in guardians for f in s.get("fields") or [])  # by an older version: its answers stay where they are
    if len(guardians) == 1 and not of("contact") and not patterns.named_as(guardians[0]) and (participants(plan) or of("emergency_contact") or not others and not drawn):
        guardians[0]["common_section"] = "contact"
        guardians[0].pop("common_variant")


A_NAME = re.compile(r"\b(?:first|last|full|given|family)\s+name\b|^\W*name\W*$", re.I)
PICKED = "submission: the field the spec picked"  # a question's placement when the spec names its field itself


def participants(plan: dict) -> list:
    """The sections that ask who takes part, once each, never a Repeater's rows."""
    return [s for page in plan.get("pages") or [] for s in page.get("sections") or [] if s.get("common_variant") == "participant"]


def free_second_contact(plan: dict, typed: set = frozenset()) -> None:
    """The form's one Contact 2 is who takes part: the emergency contact beside them stays as answers on the submission, unless the
    person said it becomes a Contact record. Only while neither is settled: a drawn plan keeps what it shows. What reads each answer
    (a link's pre-fill, a rule, the payment) goes with it, or its old name would keep the camper off Contact 2. A field the spec names
    itself stays, and so does a control or a list of choices it types (`typed`: those questions)."""
    takes = participants(plan)
    if not takes or (plan.get("contact_records") or {}).get("choice") == "contacts" or not any(f.get("new_field") for f in takes[0].get("fields") or []):
        return
    from . import controller, planrules  # noqa: E402
    import apiname  # noqa: E402
    drafted = not planrules.has_source_form(plan)
    for section in [s for page in plan["pages"] for s in page["sections"] if s.get("common_section") == "emergency_contact"]:
        for f in section.get("fields") or []:
            old = str(f.get("field") or "")
            if not old.startswith("FlowToolKit__Contact2_") or str(f.get("placement") or "") == PICKED:
                continue
            label = str(f.get("label") or "")
            f.update(field=apiname.make(label if "emergency" in label.lower() else f"Emergency Contact {label}", "Q", 37) + "__c", new_field=True, status="verify",
                     placement="submission: an answer on the submission; the form's second contact is who takes part")
            controller.follow(plan, f, old)
            if drafted and f.get("control") == "Picklist" and f.get("source_id") not in typed:  # the catalog's own list, not the person's: a line of text needs no new field
                f.update(control="TextInput", variant="standard")
                f.pop("options", None)


def rules(plan: dict, ch: list) -> None:
    """A drafted form's common section keeps its pattern's own show rules (names hidden when "anonymous" is ticked, the Other box
    only for Other): without them a required part is asked of everyone. Only where the section asks the question the rule reads and
    nobody gave the part a rule. A form with a source keeps the source's own rules: never called for one."""
    for p, page in enumerate(plan.get("pages") or []):
        for s, section in enumerate(page.get("sections") or []):
            if not section.get("common_section") or section.get("condition"):
                continue
            asked = {str(f.get("field") or "").replace("*__", "FlowToolKit__"): f for f in section.get("fields") or []}
            for part in patterns.expand({"common_section": section["common_section"]})["fields"]:
                field, rule = asked.get(part["field"]), part.get("condition")
                if not field or not rule or field.get("condition") or field.get("required_when"):
                    continue
                reads = [(c, asked.get(c["field"])) for c in rule["conditions"]]
                offered = [{str(o.get("value", o.get("label")) if isinstance(o, dict) else o) for o in (gate or {}).get("options") or []} for _, gate in reads]
                if all(gate and ("value" not in c or c["value"] in has) for (c, gate), has in zip(reads, offered)):
                    field["condition"] = rule
                    ch.append(f"pages[{p}].sections[{s}]: {field.get('label')!r} shows when {rule['label']!r}, the common section's own rule")


def own_rules(plan: dict) -> int:
    """How many show rules of the plan are their common section's own, as `rules` writes them."""
    count = 0
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            if section.get("common_section"):
                theirs = {f["field"]: f.get("condition") for f in patterns.expand({"common_section": section["common_section"]})["fields"]}
                count += sum(bool(f.get("condition")) and f["condition"] == theirs.get(str(f.get("field") or "").replace("*__", "FlowToolKit__"))
                             for f in section.get("fields") or [])
    return count


def apply(pages: list, words: str = "", read: dict | None = None) -> tuple[list[str], list[dict], list[dict]]:
    """Every emergency contact and references section on the pages, in its common shape. `words`: a brief's description; `read`: a converted
    source's own labels by id (references).
    Returns (the common sections found, the questions folded into a Repeater's rows, the changes from the source)."""
    found, folded, changes = [], [], []
    for page in pages:
        marked = [(section, *_pattern(section, page.get("Page_Label__c"))) for section in page["sections"]]
        for section, pattern, _ in marked:
            if pattern != "references":
                section.pop("repeat_by_spec", None)  # only the References common section reads it
                section.pop("source_copies", None)
        kept, skip = [], set()
        for at, (section, pattern, by_page) in enumerate(marked):
            if id(section) in skip:
                continue
            kept.append(section)
            if pattern == "emergency_contact" and section.get("component_type") == "Repeater":
                continue  # a block the source repeats keeps its own rows
            if by_page:
                from . import starterlook  # noqa: E402
                section["Header_Title__c"] = starterlook.TITLES["emergency" if pattern == "emergency_contact" else "references"]
            if pattern == "emergency_contact":
                changes += emergency(section)
            elif pattern == "references":
                # The references sections asked one after another are copies of one block: one Repeater, never two
                # blocks on the same fields (issue 465: "Reference 1" and "Reference 2" in a brief)
                later = []
                for other, other_pattern, _ in marked[at + 1:]:
                    if other_pattern != "references" or other.get("component_type") == "Repeater":
                        break
                    later.append(other)
                skip |= {id(s) for s in later}
                more, said = references(section, later, words, read)
                folded += more
                changes += said
            else:
                continue
            if pattern not in found:
                found.append(pattern)
        page["sections"] = kept
    return found, folded, changes
