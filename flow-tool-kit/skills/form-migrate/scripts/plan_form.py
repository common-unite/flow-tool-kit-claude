#!/usr/bin/env python3
"""Turn a form folder's ir.json into the review files: mappings, questions and the discovery report.

    python3 <skill>/scripts/plan_form.py <form_dir>
        [--org <alias> | --use-default-org | --describe-file <file>] [--force-app force-app]
        [--edition paid|free] [--org-id <00D...>] [--config flow-tool-kit.json]
        [--compound-address] [--edits <mappings.csv|mappings.json>] [--look original|optimised] [--read-confirmed "<the person's words>"]

The edition comes from flow-tool-kit.json, the project config ftk-start writes (found at or above the form
folder or the working directory, the org's entry picked by org Id, alias, or as the only entry). --edition
overrides it. With neither, placement stays open and the edition becomes the first question.

The read comes first: the run prints what was read ("READ: ..."), and a fillable PDF's stops there (a STOP line, nothing
written; main() returns 3, the command exits 0) while its look is still to ask, or while the read is unsure of one thing it names: that is
asked, and nothing else. --look says the look is known: the read goes on, and the first canvas, whose reply says what was read, is its
check (issue 726). --read-confirmed takes the answer to a stop and is kept in read-confirmed.txt, so later runs do not ask again. After the plan it prints a line for each thing the chat's plan.json keeps
from the read (formmigrate/chatlines.py): TITLES (page and section titles from the labels, never an id), REPEATS, DATES
(Month, Day and Year are one date question) and MULTI (a pick-several question is one MultiPicklist).

Reads <form_dir>/ir.json. Writes into <form_dir>:
    mappings.csv, mappings.json   one row per question; the reviewer edits the first three columns
    decisions.json                the reviewer's edits, kept across regenerations
    questions.md                  the decisions only the org's people can make
    discovery-report.md           what the form does, what was and was not captured, and the plan
    validation.json               the checks, including the ones skipped and why

Where the Form Submission field names come from, best first: --describe-file (a describe saved from a Salesforce
connector in chat), the org through the Salesforce CLI (--org or --use-default-org), --force-app, else the snapshot
shipped with the skill. Anything short of the org marks every row "Verify In Org".

Edits: run it, let the reviewer edit mappings.csv or mappings.json (or an artifact page whose edits you copy into
mappings.json), then run it again. The newer of the two files is read back unless --edits names one.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from formmigrate import (chatlines, commonsections, decisions, fieldplan, ir, ladder, mappings, projectconfig,  # noqa: E402
                         questions, review, schema, sensitive, titles, validate)

_SCHEMA_SOURCE = {
    "org": "read live from the org",
    "describe-file": "read from a describe saved from the org",
    "force-app": "read from the project's retrieved metadata",
    "force-app+snapshot": "the project's own fields plus the shipped snapshot (verify each)",
    "snapshot": "the snapshot shipped with the skill (verify each in the org)",
}


CONFIRMED_FILE = "read-confirmed.txt"
READ = "Read: "  # its second line: which read the answer was given to
ASKED = "Asked: "  # its third line, when the read was unsure of one thing


# The READ line's words are chatlines', the one source of a reply's counts: every capture prints the same line
read_summary = chatlines.read_summary
is_fillable_pdf = chatlines.is_fillable_pdf


def repeating_lines(document: dict) -> list[str]:
    """One line per block that repeats, named by its words, never its id (formmigrate.chatlines)."""
    return chatlines.repeats(document)


def _digest(document: dict) -> str:
    """What was read, whatever its counts: another PDF with as many questions is another read. Only what the read itself writes is in it,
    since planning adds its own marks to the same file."""
    said = [[f.get(k) for k in ("id", "label", "label_as_printed", "input_type", "required", "pdf_field_name", "pdf_field_names", "source_row", "section_id",
                                      "help_text", "default_value", "validation", "multiple")]
            + [[o.get("label") if isinstance(o, dict) else o for o in f.get("options") or []]] for f in document.get("fields") or []]
    said += [[n.get(k) for k in ("id", "tag", "label", "parent_id")] for n in document.get("structure") or []]
    said += [[c.get(k) for k in ("element_id", "action", "reads_as", "expression", "tree", "when", "logic")] for c in document.get("conditions") or []]
    return hashlib.sha256(json.dumps(said, sort_keys=True, default=str).encode()).hexdigest()[:16]


def unsure_of(form_dir: str, document: dict | None = None) -> str:
    """The one question a fillable PDF's read still has, "" for none or once it was answered."""
    document = document or ir.load(os.path.join(form_dir, "ir.json"))
    doubt = titles.question(document.get("findings")) if is_fillable_pdf(document) else ""
    return "" if doubt and _answered(form_dir, document) == doubt else doubt


def _answered(form_dir: str, document: dict) -> str | None:
    """The question the answer kept here was given to, "" when that read had none; None with no answer to this very read. An answer to an
    earlier read of another PDF, or of the same one read differently, settles nothing."""
    try:
        with open(os.path.join(form_dir, CONFIRMED_FILE), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return None
    if lines[:2] != [read_summary(document), READ + _digest(document)]:
        return None
    return lines[2].removeprefix(ASKED) if len(lines) > 2 and lines[2].startswith(ASKED) else ""


def read_gate(form_dir: str, confirmed: str | None = None, look: str | None = None) -> tuple[str, bool]:
    """(the READ line, whether planning may go on). Keeps the person's answer beside the read."""
    document = ir.load(os.path.join(form_dir, "ir.json"))
    path = os.path.join(form_dir, CONFIRMED_FILE)
    summary = read_summary(document)
    if (confirmed or "").strip():
        with open(path, "w", encoding="utf-8") as handle:
            doubt = titles.question(document.get("findings"))
            handle.write(f"{summary}\n{READ}{_digest(document)}\n" + (f"{ASKED}{doubt}\n" if doubt else "") + f"{confirmed.strip()}\n")
    open_ = not is_fillable_pdf(document) or not unsure_of(form_dir, document) and (bool(look) or _answered(form_dir, document) is not None)
    return chatlines.read_line(document), open_


def _latest_edits(form_dir: str, named: str | None) -> str | None:
    if named:
        return named
    candidates = [os.path.join(form_dir, n) for n in ("mappings.json", "mappings.csv")]
    present = [p for p in candidates if os.path.exists(p)]
    return max(present, key=os.path.getmtime) if present else None


def settings_for(form_dir: str, org: str | None = None, use_org: bool = False,
                 org_id: str | None = None, config_path: str | None = None) -> dict:
    """This org's entry in flow-tool-kit.json, searched from the form folder, then the working directory."""
    found = projectconfig.resolve(form_dir, config_path, org_id, org, use_cli=bool(org or use_org))
    if not found.get("config_path") and not config_path:
        found = projectconfig.resolve(None, None, org_id, org, use_cli=bool(org or use_org))
    return found


def plan(form_dir: str, edition: str | None = None, org: str | None = None, use_org: bool = False,
         describe_file: str | None = None, force_app: str | None = None,
         compound_address: bool = False, edits: str | None = None,
         org_id: str | None = None, config_path: str | None = None) -> dict:
    """Write the review files. ``edition`` overrides the project config's answer."""
    settings = settings_for(form_dir, org, use_org, org_id, config_path)
    options_edition = edition
    edition = edition or projectconfig.edition(settings)
    ir_path = os.path.join(form_dir, "ir.json")
    document = ir.load(ir_path)
    marks = lambda: [(f.get("sensitive"), f.get("common_section"), f.get("other_party")) for f in document["fields"]]  # noqa: E731
    before = marks()
    sensitive.mark(document)
    commonsections.mark(document)  # each source section matched to the common sections before any field is mapped
    fieldplan.other_parties(document)  # the questions about another person or organization, never the applicant's fields
    if marks() != before:
        # An ir.json captured before the checks existed gets its marks, so form-design reads them too.
        with open(ir_path, "w", encoding="utf-8") as handle:
            handle.write(ir.to_json(document))
    form_name = document["source"].get("form_name") or document["source"].get("form_id") or "Form"

    submission = schema.load(force_app=force_app, org=org, use_org=use_org, describe_file=describe_file)
    target_org = (org or "") if submission.source == "org" else None
    proposals = fieldplan.build(document, submission, force_app=force_app,
                                compound_address=compound_address, edition=edition, org=target_org)
    review.apply(proposals, review.load_overrides(form_dir))

    kept = decisions.load(form_dir)
    edit_file = _latest_edits(form_dir, edits)
    if edit_file:
        kept.update(decisions.read_edits(edit_file))
        decisions.save(form_dir, kept)
    applied = decisions.apply(proposals, kept)

    if submission.source == "org":
        metadata = validate.load_org_metadata_from_org(document, org)
    elif force_app and os.path.isdir(force_app):
        metadata = validate.load_org_metadata(force_app)
    else:
        metadata = None
    findings = validate.validate(document, metadata)
    items = ladder.plan(document)
    asks = questions.build(document, proposals, findings, edition=edition, ladder_items=items)
    summary = fieldplan.summarize(proposals)

    def write(name, text):
        with open(os.path.join(form_dir, name), "w", encoding="utf-8", newline="") as handle:
            handle.write(text)

    write("mappings.csv", mappings.to_csv(form_name, proposals, kept))
    write("mappings.json", mappings.to_json(form_name, proposals, kept, summary))
    write("questions.md", questions.to_markdown(form_name, asks))
    write("validation.json", json.dumps(findings, indent=2, ensure_ascii=False))
    text = report(document, proposals, findings, items, asks, submission, edition, summary)
    if edition and not options_edition and settings.get("edition_source") == "assumed":
        text = text.replace("## Plan\n", "## Plan\n\nThe edition is assumed (paid) in flow-tool-kit.json: "
                            "confirm the edition on the license before building.\n", 1)
    write("discovery-report.md", text)
    return {"proposals": proposals, "findings": findings, "ladder": items, "questions": asks,
            "schema_source": submission.source, "applied": applied, "summary": summary,
            "edition": edition, "settings": settings}


def report(document, proposals, findings, items, asks, submission, edition, summary) -> str:
    source = document["source"]
    coverage = source.get("coverage", {})
    lines = [f"# Discovery report: {source.get('form_name') or source.get('form_id')}", ""]
    lines += [f"Source: {source.get('platform')}" + (f", {source.get('source_url')}" if source.get("source_url") else ""), ""]
    lines += ["## How each part was read", "", "| Aspect | State |", "|---|---|"]
    lines += [f"| {aspect} | {state} |" for aspect, state in coverage.items()]
    lines += ["", "parsed: read by a parser. hand_authored: transcribed by a person or by Claude from the page. "
              "none_exist: the source has no such thing. not_captured: it exists and was not read, a known gap. "
              "unknown: nobody said, treated as a gap.", ""]
    lines += ["## What the form holds", "",
              f"- {len(document['fields'])} questions in {len(document['structure'])} sections or pages",
              f"- {len(document['conditions'])} show/hide rules",
              f"- {sum(len(f.get('options') or []) for f in document['fields'])} choices",
              f"- {len(document.get('images') or [])} images, {len(document.get('custom_scripts') or [])} custom scripts",
              ""]
    lines += ["## Plan", "",
              f"Flow Tool Kit edition: {edition or 'not known yet (see questions.md)'}. "
              f"Form Submission fields: {_SCHEMA_SOURCE.get(submission.source, submission.source)}.", ""]
    lines += [f"- {mappings.DISPOSITION_LABEL.get(k, k)}: {v}" for k, v in summary.items()]
    placed = {}
    for p in proposals:
        key = mappings._built_on(p) if p.placement else "Not placed"
        placed[key] = placed.get(key, 0) + 1
    lines += ["", "Where questions are built:", ""] + [f"- {k}: {v}" for k, v in sorted(placed.items())]
    verify = sum(1 for p in proposals if p.verify)
    if verify:
        lines += ["", f"{verify} rows are marked Verify In Org: their Form Submission field names were not checked "
                      "in the org this form will run in."]
    for note in submission.notes:
        lines += ["", note]
    lines += ["", "## Calculations and custom code", "", ladder.to_markdown(items)]
    lines += ["## Checks", ""]
    for finding in findings:
        lines.append(f"- **{finding['severity']}** ({finding['check']}): {finding['message']}")
    lines += ["", "## Findings from the source", ""]
    lines += [f"- {f['source']}: {f['message']}" for f in document.get("findings", [])] or ["- None."]
    lines += ["", f"## Decisions needed: {len(asks)}", "", "See questions.md.", ""]
    return "\n".join(lines)


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("form_dir")
    args.add_argument("--edition", choices=("paid", "free"),
                      help="overrides the edition in flow-tool-kit.json")
    args.add_argument("--org-id", help="the org's Id, to pick its entry in flow-tool-kit.json")
    args.add_argument("--config", help="path to flow-tool-kit.json, if it is not at or above the form folder")
    args.add_argument("--org", help="Salesforce CLI alias or username to read the org through")
    args.add_argument("--use-default-org", action="store_true", help="read the CLI's default org")
    args.add_argument("--describe-file", help="a Form Submission describe saved from a Salesforce connector")
    args.add_argument("--force-app", help="the project's source folder, if it holds retrieved metadata")
    args.add_argument("--compound-address", action="store_true",
                      help="only when the org already stores addresses in custom Address fields (state and country as codes)")
    args.add_argument("--edits", help="the edited mappings file to read back (default: the newer of the two)")
    args.add_argument("--read-confirmed", metavar="WORDS",
                      help="the person's answer to what a stop asked")
    args.add_argument("--look", metavar="LOOK", help="original or optimised, when the person said which: a fillable PDF's read then waits for nothing")
    options = args.parse_args(argv)
    line, confirmed = read_gate(options.form_dir, options.read_confirmed, options.look)
    print(line)
    if not confirmed:
        print(chatlines.siblings.version_line())  # under the read line, in the first reply only
        doubt = unsure_of(options.form_dir)
        if options.look and doubt:
            print(f"{doubt}\nSTOP: say the line above as a statement, then ask this one thing the read is unsure of, and end the turn. "
                  "Then run this again with --read-confirmed \"<their words>\".")
            return 3
        # One question in the message, never two (issue 452): with the look still to ask, the read is a statement. It is never a
        # question of its own (issue 726): the first canvas shows what was read, and its reply says it
        print("\n".join([*chatlines.look_question("PDF", confirms=True), *([f"Beside it, as one line: {doubt}"] if doubt else [])]))
        print("STOP: show the person that line first in the reply, its counts as printed and no other (a gap the findings "
              "name is said by its words, never as a second count), as a statement, then the look question, and end the turn. Then run this "
              "again with --read-confirmed \"<their words>\". The look already said: ask nothing and run this again now with --look <original "
              "or optimised>. The first canvas is the check of the read, and its reply says this line.")
        return 3
    result = plan(options.form_dir, options.edition, options.org, options.use_default_org,
                  options.describe_file, options.force_app, options.compound_address, options.edits,
                  options.org_id, options.config)
    verify = sum(1 for p in result["proposals"] if p.verify)
    source = "argument" if options.edition else ("flow-tool-kit.json" if result["edition"] else "unknown, asked")
    # What the chat's plan keeps from the read: titles, repeating blocks, dates asked in parts, pick-several questions
    targets = {p.field_id: p.staging_field for p in result["proposals"] if p.staging_field}
    for line in chatlines.lines(ir.load(os.path.join(options.form_dir, "ir.json")), targets):
        print(line)
    print(f"edition: {result['edition'] or 'not set'} ({source}); "
          f"{len(result['proposals'])} rows ({', '.join(f'{k} {v}' for k, v in result['summary'].items())}); "
          f"schema: {result['schema_source']}; {verify} to verify in the org; "
          f"{len(result['questions'])} questions; {len(result['ladder'])} ladder items")
    return 0


WAIT = 3  # main()'s answer when the read waits for the person: its STOP line says so


if __name__ == "__main__":
    # At the command line a wait exits 0: its STOP line is the answer, and a non-zero exit showed in chat as a "Failed"
    # step (issues 461 and 467). Only a read that could not run exits non-zero
    code = main()
    sys.exit(0 if code == WAIT else code)
