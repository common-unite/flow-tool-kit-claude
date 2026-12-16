#!/usr/bin/env python3
"""Capture a PUBLIC FormAssembly form into ir.json: no account, no alias export, no connector.

    python3 -I <form-migrate>/scripts/capture_public.py <form_id> <out_dir> "<Form name>" [--html <saved form.html>]

Saves the rendered page as <out_dir>/form.html (unless it is already there or --html gives one), builds the aliases from
the page itself (labels, option labels and titles, legends; formmigrate.sources.formassembly.page_aliases) and writes
<out_dir>/ir.json in the same shape as a full export. The connector is not_captured, so prefill, lookups and the
Salesforce mapping are unknown, not absent: raise them as review questions.

Works with no account at all, so it is the first step for a prospect's form. Reads attributes in any order, so a
select whose aria-required comes before its id, options carrying data-conditionals and matrix rows labelled by a th
all parse (the repository's tests/skills/form-migrate/test_public_capture.py holds one case for each).

When the code cannot reach tfaforms.com (not among the domains Claude may reach), it prints a STOP line and writes
nothing: the form is read in Claude in Chrome into capture.json and rules.txt (the runner's lines, as returned), then

    python3 -I <form-migrate>/scripts/capture_public.py <form_id> <out_dir> "<Form name>" --capture <out_dir>/capture.json --rules <out_dir>/rules.txt

writes ir.json from them through the hand-written adapter and prints the same read line (issue 511). Its rule count is
computed by code, one per distinct condition; when the capture's rules and the runner's R lines give different counts it
stops and writes nothing, so no reply states a count of its own (the 2.2.51 chat said 9 rules from 9 attributes, for 6).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from formmigrate import chatlines, ir  # noqa: E402
from formmigrate.sources.formassembly import adapter  # noqa: E402
from formmigrate.sources.manual import adapter as manual  # noqa: E402

PUBLIC_URL = "https://www.tfaforms.com/{}"
# The could-not-fetch note's place: after the read line, never before it (issue 511: the first reply opened with it)
NOTE_AFTER = ("Read in Claude in Chrome: say that the chat's code could not reach tfaforms.com in one line after the read line "
              "and the scripts sentence, never before them.")


class Unreachable(Exception):
    """The chat's code cannot reach the public page."""


def rule_count(rules_text: str) -> int:
    """The page's show-and-hide rules from the runner's R lines: one per distinct condition, as a person counts them
    (ir.show_rules), never one per data-condition attribute (a mailing address's four parts share one). A rule on a text
    block (a T line's id) hides nothing anyone answers, so it is not one."""
    lines = [line.split(" ", 2) for line in rules_text.splitlines()]
    texts = {parts[1] for parts in lines if parts[0] == "T" and len(parts) > 1}
    return len({parts[2].strip() for parts in lines if parts[0] == "R" and len(parts) == 3 and parts[1] not in texts})


def from_capture(form_id: str, out_dir: str, name: str, capture_path: str, rules_path: str | None = None):
    """(document, stop): the Chrome read built into ir.json, or the STOP line when its rules disagree with the page's."""
    with open(capture_path, encoding="utf-8") as handle:
        data = json.load(handle)
    data = {**data, "platform": "formassembly", "form_id": data.get("form_id") or form_id,
            "form_name": data.get("form_name") or name, "source_url": data.get("source_url") or PUBLIC_URL.format(form_id)}
    data["coverage"] = {"connector": "not_captured", **(data.get("coverage") or {})}
    document = manual.build(data)
    if rules_path:
        with open(rules_path, encoding="utf-8") as handle:
            page = rule_count(handle.read())
        said = len(ir.show_rules(document))
        if page != said:
            return document, (f"STOP: the page has {page} show-and-hide rules (distinct conditions in the R lines), the capture's "
                              f"show_when gives {said}. Give each question the rule its R line names, one show_when per question "
                              "it hides, the same words for questions that share a condition, then run this again. Nothing was "
                              "written, and no reply states a rule count before this run prints the read line.")
    return document, None


def capture(form_id: str, out_dir: str, name: str, html_path: str | None = None) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    page = os.path.join(out_dir, "form.html")
    if html_path:
        if os.path.abspath(html_path) != os.path.abspath(page):
            shutil.copyfile(html_path, page)
    elif not os.path.exists(page):
        request = urllib.request.Request(PUBLIC_URL.format(form_id), headers={"User-Agent": "Mozilla/5.0 (form-migrate public capture)"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read()
        except (urllib.error.URLError, OSError) as e:
            raise Unreachable(str(getattr(e, "reason", e))) from e
        with open(page, "wb") as handle:
            handle.write(body)
    if os.path.exists(os.path.join(out_dir, "aliases.html")):
        print("aliases.html is present: building from the full export", file=sys.stderr)
    document = adapter.build_from_files(out_dir, form_id=form_id, form_name=name, source_url=PUBLIC_URL.format(form_id))
    with open(os.path.join(out_dir, "ir.json"), "w", encoding="utf-8") as handle:
        handle.write(ir.to_json(document))
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("form_id")
    parser.add_argument("out_dir")
    parser.add_argument("name")
    parser.add_argument("--html", help="a saved copy of the public form page, instead of downloading it")
    parser.add_argument("--capture", help="capture.json written from the form read in Claude in Chrome, when the code cannot reach it")
    parser.add_argument("--rules", help="with --capture: rules.txt, the runner's lines (read_formassembly_rules.js) as returned")
    args = parser.parse_args(argv)
    note = ""
    if args.capture:
        try:
            document, stop = from_capture(args.form_id, args.out_dir, args.name, args.capture, args.rules)
        except manual.CaptureError as e:  # a read note or a malformed capture: said, never a traceback
            document, stop = None, f"STOP: {e} Nothing was written; fix capture.json and run this again."
        if stop:
            print(stop)
            return 0  # a wait, never a "Failed" step in chat
        os.makedirs(args.out_dir, exist_ok=True)
        with open(os.path.join(args.out_dir, "ir.json"), "w", encoding="utf-8") as handle:
            handle.write(ir.to_json(document))
        note = ". " + NOTE_AFTER
    else:
        try:
            document = capture(args.form_id, args.out_dir, args.name, args.html)
        except Unreachable as e:
            print(f"STOP: the chat's code could not reach tfaforms.com ({e}); nothing was written. Read the form in Claude in Chrome "
                  "(chat-extraction.md, Reading a link in Claude in Chrome), write capture.json and rules.txt, then run this again "
                  f"with --capture {args.out_dir}/capture.json --rules {args.out_dir}/rules.txt. State no count before that run: "
                  "the reply opens with the read line it prints, and the could-not-fetch note comes after the read line.")
            return 0  # a wait, never a "Failed" step in chat
    unlabeled = [f["id"] for f in document["fields"] if not f.get("label")]
    # The READ line, never a raw condition count: "10 conditions" was said as "10 show/hide rules" (issue 469)
    for line in chatlines.captured(document, f"{args.form_id}: ir.json written; connector not captured"
                                   + (f"; no visible label on {', '.join(unlabeled[:10])}" if unlabeled else "") + note):
        print(line)
    return 0


if __name__ == "__main__":
    main()
