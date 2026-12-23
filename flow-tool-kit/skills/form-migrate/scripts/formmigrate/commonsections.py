"""Each source section matched to the common sections before field mapping (issue 456, slice 2).

``mark(document)`` matches every source section, by its title and its questions' labels, to the design system's common
sections (``../../shared/lib/patterns.py``) and sets ``fields[].common_section`` on the questions of a sure match. It is safe
to run twice. ``place(proposals, document)`` then gives the questions of another person's section their common parts:

- **An emergency contact is Contact 2**: First, Last, Relationship and Phone (and Email), a single "Name" line on the
  Contact 2 last name with a note that the design asks First and Last, as for a guardian.
- **References are one Repeater**: the first copy's questions are its row (Full name, How they know you, Phone, Email);
  the later numbered copies are more rows of it, never numbered fields of their own.

The source keeps its questions, wording and order; a question the pattern has no part for is mapped as before. Whether
these people become Contact records is not decided here: it is decided at the build (plan.contact_records).
"""
from __future__ import annotations

import pathlib
import re
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import patterns  # noqa: E402  the design system's common sections

_ID = re.compile(r"^(tfa_\d+|[a-z]+_?\d+|\d+)$", re.I)


def _title(document: dict, path: str) -> str:
    """A section's own title: its structure node's label, else the last segment of its path that is words."""
    node = next((n for n in document.get("structure") or [] if n.get("id") == path), None)
    if node and str(node.get("label") or "").strip():
        return str(node["label"]).strip()
    named = [s for s in (path or "").split("/") if s and not _ID.match(s)]
    return named[-1] if named else ""


def sections(document: dict) -> dict[str, list[dict]]:
    """{section path: its questions in order}."""
    out: dict = {}
    for entry in document.get("fields") or []:
        out.setdefault(entry.get("section_path") or "", []).append(entry)
    return out


def mark(document: dict) -> dict[str, str]:
    """Set fields[].common_section on the questions of each section that surely matches a common section.
    Returns {section path: common section id}."""
    found = {}
    for path, fields in sections(document).items():
        for entry in fields:
            entry.pop("common_section", None)
        title = _title(document, path)
        node = next((n for n in document.get("structure") or [] if n.get("id") == path), None) or {}
        pattern = patterns.best_section({"title": title, "repeat": bool(node.get("repeat")), "fields": [
            {k: f.get(k) for k in ("label", "input_type", "options")} for f in fields if f.get("input_type") != "hidden"]})
        # Another person's section only when its title says so: a respondent's own Name and Phone are never Contact 2
        if pattern in patterns.OTHER_PEOPLE and not any(patterns._has(title.lower(), w)
                                                        for w in (patterns.section(pattern) or {}).get("title_words") or []):
            pattern = None
        if pattern:
            found[path] = pattern
            for entry in fields:
                entry["common_section"] = pattern
    return found


def _put(proposal, part: dict, why: str) -> None:
    proposal.staging_field, proposal.staging_label = f"FlowToolKit__{part['field']}", part["label"]
    proposal.disposition, proposal.confidence, proposal.match_score, proposal.ranked = "reuse_packaged", "high", 1.0, []
    proposal.evidence = why


def _open(proposals, document: dict, wanted: str):
    """(proposals by id, each section of the wanted common section with its questions still open to placing)."""
    by_id = {p.field_id: p for p in proposals}
    out = []
    for fields in sections(document).values():
        if next((f.get("common_section") for f in fields if f.get("common_section")), None) == wanted:
            out.append([f for f in fields if (by_id.get(f["id"]) and by_id[f["id"]].disposition not in ("keep_target", "skipped")
                                              and not by_id[f["id"]].targets)])
    return by_id, out


def place(proposals, document: dict) -> None:
    """The emergency contact on Contact 2 (module docstring). Runs before two questions on one field are settled."""
    by_id, found = _open(proposals, document, "emergency_contact")
    for open_ in found:
        for entry, chosen in zip(open_, patterns.assign_parts("emergency_contact", [f.get("label") for f in open_])):
            if not chosen:
                continue
            proposal = by_id[entry["id"]]
            _put(proposal, chosen[-1], "The emergency contact is Contact 2, the common emergency contact section.")
            if len(chosen) == 2:
                proposal.notes.append(f"One box for the whole name: Contact 2 is a person, so the design asks "
                                      f"{chosen[0]['label']} ({chosen[0]['field']}) and {chosen[1]['label']} "
                                      f"({chosen[1]['field']}) and lists the change.")


def place_rows(proposals, document: dict) -> None:
    """References as one Repeater's row (module docstring). Runs after collisions: a row is its own record."""
    by_id, found = _open(proposals, document, "references")
    for open_ in found:
        groups = patterns.copies([f.get("label") for f in open_])
        row = [open_[i] for i in groups[0]]
        labels = [patterns.row_label(f.get("label")) for f in row]
        for entry, chosen in zip(row, patterns.assign_parts("references", labels)):
            if chosen:
                _put(by_id[entry["id"]], chosen[0], f"References are one Repeater ({len(groups)} rows asked): "
                                                     f"this is its {chosen[0]['label']}, on each reference's own row.")
                by_id[entry["id"]].placement = "row_record"  # its own record: never the emergency contact's Contact 2
        for group in groups[1:]:
            for i in group:
                proposal = by_id[open_[i]["id"]]
                proposal.disposition, proposal.staging_field, proposal.staging_label = "repeater_row", None, None
                proposal.confidence, proposal.ranked = "high", []
                proposal.evidence = ("Another row of the References Repeater: asked once per reference on the first "
                                     "row's fields, never a numbered field of its own.")
