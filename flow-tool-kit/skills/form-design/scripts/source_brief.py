#!/usr/bin/env python3
"""Print everything a design needs from a form's source, once, so ir.json is never opened piece by piece.

    python3 source_brief.py _forms/<slug>/ir.json

The source and what form-migrate could not read, the sections, then every question in its own order (id, label, type,
required, choices, limits, sensitive mark and any other value the source gave), the text blocks, the show/hide rules in
words, dependent choices, images, scripts, findings, and the proposed Salesforce field per question when mappings.json is
beside it. Reads only. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

SCRIPT = 160    # a script is named, not reprinted
CHOICES = 60
# Printed on the question's first line, or there only to place or shape it: common_section is the starter's own mark (the
# run gives the section its common shape), never a line the chat acts on; 31 such lines on a two-page PDF (issue 465)
SHOWN = ("id", "label", "section_path", "section_id", "input_type", "tag", "required", "present_in_rendered_form", "options", "sensitive",
         "common_section")
EMPTY = (None, "", [], {}, False)


def flat(value, limit: int | None = None) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = re.sub(r"\s+", " ", text).strip()
    return text if limit is None or len(text) <= limit else f"{text[:limit]}... ({len(text)} characters)"


def choices(options: list) -> str:
    """Each choice, with the words the source prints for it when they say more than its stored value ("No" printed as
    "No, I am 16 or 17 (a parent or guardian co-signs below)"): the form shows the printed words, never the short value."""
    names = []
    for o in options:
        name = str(o.get("label", o.get("value", ""))) if isinstance(o, dict) else str(o)
        printed = str(o.get("label_as_printed") or "").strip() if isinstance(o, dict) else ""
        names.append(f'{name} (printed: "{printed}")' if printed and printed != name else name)
    return " | ".join(names[:CHOICES]) + (f" | and {len(names) - CHOICES} more in ir.json" if len(names) > CHOICES else "")


def others(item: dict, shown: tuple) -> list[str]:
    return [f"{key}: {flat(value)}" for key, value in item.items() if key not in shown and value not in EMPTY]


def question(field: dict, target: str | None) -> list[str]:
    marks = [field.get("input_type") or field.get("tag") or "?"]
    if field.get("required"):
        marks.append("required")
    if field.get("present_in_rendered_form") is False and "hidden" not in marks:
        marks.append("hidden")
    if field.get("sensitive"):
        marks.append("sensitive: " + flat(field["sensitive"]))
    lines = [f"  {field.get('id')}: {field.get('label') or '(no label)'} [{', '.join(marks)}]"]
    if field.get("options"):
        lines.append("      choices: " + choices(field["options"]))
    lines += ["      " + line for line in others(field, SHOWN)]
    return lines + (["      proposed field: " + target] if target else [])


def targets(path: pathlib.Path) -> dict:
    """The proposed Salesforce field per source id, from form-migrate's mappings.json."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    out = {}
    for row in (data.get("rows") if isinstance(data, dict) else data) or []:
        place = row.get("Form Submission Field Name") or ".".join(p for p in (row.get("Target Object"), row.get("Target Field")) if p)
        # Where the question is built: "Contact form, mapped to Form Submission" means a section on Contact whose map
        # targets this Form Submission field, never the Form Submission field asked directly
        built = row.get("Built On") if str(row.get("Built On") or "").strip() not in ("", "Form Submission form") else ""
        out[row.get("Field ID")] = ", ".join(str(p) for p in (place, built and f"built on: {built}", row.get("Disposition"),
                                                               row.get("Confidence"), row.get("Decision")) if p)
    return out


def rule(item: dict) -> str:
    unresolved = item.get("unresolved_references")
    return (f"shown when {item.get('reads_as') or item.get('expression') or flat(item.get('tree') or item)}" + (f" ({item['note']})" if item.get("note") else "")
            + (f"; refers to {', '.join(unresolved)}, which the source does not hold" if unresolved else ""))


def rule_count(ir: dict) -> int:
    """The READ line's one rule count (formmigrate.ir.show_rules, through planrules), a rule the source states only in
    words included (issue 474: this line said 0 beside a canvas that showed the guardian only for under-18s)."""
    from formdesign import planrules  # here: this script stays light until it prints

    return planrules.source_rule_count(ir) or len(ir.get("conditions") or [])


def scripts_line(ir: dict) -> str:
    """The read's one sentence about the page's scripts (formmigrate.chatlines.scripts_line), the same words the first
    reply said: "each needs a rebuild decision" there and "nothing needs rebuilding" here was issue 477."""
    import starter_plan  # here: it puts form-migrate's scripts on the path

    if not ir.get("custom_scripts") or starter_plan.dateparts() is None:
        return ""
    from formmigrate import chatlines  # noqa: E402

    return chatlines.scripts_line(ir)


def read_line(ir: dict | None) -> str:
    """The READ line the read printed (formmigrate.chatlines.read_line), for the first reply that stays in view. "" with no source: a request in the
    person's own words has no page that was read (issue 743)."""
    import starter_plan  # here: it puts form-migrate's scripts on the path

    if not (ir or {}).get("fields") or ((ir or {}).get("source") or {}).get("platform") == "brief" or starter_plan.dateparts() is None:
        return ""
    from formmigrate import chatlines  # noqa: E402

    return chatlines.read_line(ir)


def brief(ir: dict, fields_for: dict) -> str:
    source, form = ir.get("source") or {}, ir.get("form") or {}
    fields, rules = ir.get("fields") or [], ir.get("conditions") or []
    out = [f"{source.get('form_name') or 'Form'} ({source.get('platform')}) {source.get('source_url') or ''}".rstrip(),
           f"{len(fields)} questions, {rule_count(ir)} show/hide rules"]
    unread = [f"{part} {state}" for part, state in (source.get("coverage") or {}).items() if state != "parsed"]
    if unread:
        out.append("Not read from the source (unknown, never absent): " + ", ".join(unread))
    out += others(form, ("form_id", "connector_id", "section_paths", "content_blocks", "seen_text"))
    groups = [f"  {g.get('id')} {g.get('label') or ''} " + "; ".join(others(g, ("id", "tag", "label"))) for g in ir.get("structure") or []]
    asked, section = [], object()
    for field in fields:
        if field.get("section_path") != section:
            section = field.get("section_path")
            asked.append(f"* {section or '(no section)'}")
        asked += question(field, fields_for.get(field.get("id")))
    blocks = [f"  {b.get('id') or ''} in {b.get('section')}: {flat(' '.join(t for t in (b.get('title'), b.get('text')) if t))}"
              for b in form.get("content_blocks") or []]
    parts = (
        ("Sections and groups", groups),
        ("Questions, in the source's order (* is a section)", asked),
        ("Text blocks", blocks),
        ("Show/hide rules", [f"  {r.get('element_id')}: {rule(r)}" for r in rules]),
        ("Dependent choices", [f"  {d.get('element_id')}: controls {d.get('controls')}, controlled by {d.get('controlled_by')}"
                               for d in ir.get("dependent_picklists") or []]),
        ("Connector", ["  " + line for line in others(ir.get("connector") or {}, ())]),
        ("Images", [f"  {flat(i)}" for i in ir.get("images") or []]),
        ("Scripts (open one in ir.json when it looks like form logic)",
         [f"  {line}" for line in [scripts_line(ir)] if line]
         + [f"  {s.get('index', n)}: {flat(s.get('body') or s, SCRIPT)}" for n, s in enumerate(ir.get("custom_scripts") or [])]),
        ("Findings", [f"  {f.get('source')}: {f.get('message')}" for f in ir.get("findings") or []]),
    )
    for title, lines in parts:
        if lines:
            out += ["", title, *(line.rstrip() for line in lines)]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ir", help="form-migrate's ir.json, or the folder that holds it")
    args = ap.parse_args(argv)
    path = pathlib.Path(args.ir)
    path = path / "ir.json" if path.is_dir() else path
    try:
        ir = json.loads(path.read_text())
        print(brief(ir, targets(path.parent / "mappings.json")))
    except (OSError, ValueError) as exc:
        print(f"error: {path} could not be read: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
