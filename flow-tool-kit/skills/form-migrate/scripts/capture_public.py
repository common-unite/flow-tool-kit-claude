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
nothing: the form is read in Claude in Chrome with scripts/read_formassembly_rules.js, whose result (only what the
reader needs, in a short form; no script code or link) is saved as returned, then

    python3 -I <form-migrate>/scripts/capture_public.py <form_id> <out_dir> "<Form name>" --chrome <out_dir>/chrome.txt

expands it (expand(), below) into <out_dir>/form.html and reads it with the same reader as a fetched page, so the IR
and the read line are the fetch's (issue 517: a capture.json written by hand said 6 pages and 37 questions for a form
of 2 pages and 39). A read that is not whole stops, never edited.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from formmigrate import chatlines, ir  # noqa: E402
from formmigrate.sources.formassembly import adapter  # noqa: E402

PUBLIC_URL = "https://www.tfaforms.com/{}"
# The could-not-fetch note's place: after the read line, never before it (issue 511: the first reply opened with it)
NOTE_AFTER = ("Read in Claude in Chrome: say that the chat's code could not reach tfaforms.com in one line after the read line "
              "and the scripts sentence, never before them.")
# Every STOP ends with what to do: no file is edited to pass a check, and a partner never reads about our bugs (issue 517)
STOP_SAY = ("Never edit chrome.txt, form.html or any read file to get past this. Tell the person in one plain line that the "
            "form could not be read exactly, and offer the two ways on: they paste its questions and choices, or an Owner adds "
            "tfaforms.com to the domains Claude may reach and the form is fetched in a new chat. Never mention a bug.")


class Unreachable(Exception):
    """The chat's code cannot reach the public page."""


# The runner's short form: "#12" id, "@12" for (tfa_12), "!" aria-required, ":text" type, ".a.b" class, "?12" a rule on
# tfa_12, "^12" data-tfa-parent-id; a select's plain choices as "<o>412:01*31|938:Single</o>" (ids 412 to 442, 01 to 31)
SHORT_TAG = re.compile(r"<([a-z][a-z0-9]*)((?:\s+[^\s>\"]+(?:=\"[^\"]*\")?)*)\s*>")
SHORT_TOKEN = re.compile(r'([^\s="]+)(?:="([^"]*)")?')
SHORT_MARK = {"#": "id", "@": "for", "^": "data-tfa-parent-id"}


def _tag(match) -> str:
    attrs = []
    for token in SHORT_TOKEN.finditer(match.group(2)):
        key, value = token.group(1), token.group(2)
        if value is not None:
            attrs.append(f'{key}="{value}"')
        elif key[0] in SHORT_MARK:
            attrs.append(f'{SHORT_MARK[key[0]]}="tfa_{key[1:]}"')
        elif key == "!":
            attrs.append('aria-required="true"')
        elif key[0] == ":":
            attrs.append(f'type="{key[1:]}"')
        elif key[0] == ".":
            attrs.append(f'class="{" ".join(key[1:].split("."))}"')
        elif key[0] == "?":
            attrs.append(f'data-condition="`#tfa_{key[1:]}`"')
        else:
            attrs.append(key)
    return "<" + match.group(1) + "".join(" " + a for a in attrs) + ">"


def _choices(match) -> str:
    options = []
    for item in match.group(1).split("|"):
        start, _, label = item.partition(":")
        run = re.fullmatch(r"(\d+)\*(\d+)", label)
        first, count = (run.group(1), int(run.group(2))) if run else (label, 1)
        for n in range(count):
            text = str(int(first) + n).zfill(len(first)) if count > 1 else first
            options.append(f'<option id="tfa_{int(start) + n}">{text}</option>')
    return "".join(options)


def expand(short: str) -> str:
    """The runner's short form as the markup the FormAssembly reader reads."""
    return SHORT_TAG.sub(_tag, re.sub(r"<o>(.*?)</o>", _choices, short, flags=re.S))


def chrome_scripts(markup: str) -> list[list[str]]:
    """The ids each custom script names, from the runner's S notes: its code is never read in Chrome (issue 359)."""
    return [ids.split() for ids in re.findall(r"<!-- S ([^<>]*?) -->", markup)]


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
    parser.add_argument("--chrome", help="the result of read_formassembly_rules.js in Claude in Chrome, saved as returned")
    args = parser.parse_args(argv)
    note = ""
    if args.chrome:
        with open(args.chrome, encoding="utf-8") as handle:
            markup = handle.read().strip()
        if not (markup.startswith("<form>") and markup.endswith("</form>")):
            print("STOP: the Chrome read is not whole (it must run from <form> to </form>, every part as returned); nothing was "
                  "written. " + STOP_SAY)
            return 0  # a wait, never a "Failed" step in chat
        os.makedirs(args.out_dir, exist_ok=True)
        with open(os.path.join(args.out_dir, "form.html"), "w", encoding="utf-8") as handle:
            handle.write(expand(markup))
        document = capture(args.form_id, args.out_dir, args.name)
        scripts = chrome_scripts(markup)
        note = "".join(f". A custom script names {', '.join(ids)}: its code is not read in Chrome, so what it calculates is "
                       "not captured" for ids in scripts) + ". " + NOTE_AFTER
    else:
        try:
            document = capture(args.form_id, args.out_dir, args.name, args.html)
        except Unreachable as e:
            print(f"STOP: the chat's code could not reach tfaforms.com ({e}); nothing was written. Read the form in Claude in Chrome "
                  "with scripts/read_formassembly_rules.js (chat-extraction.md, Reading a link in Claude in Chrome), save its "
                  f"result as returned to {args.out_dir}/chrome.txt, then run this again with --chrome {args.out_dir}/chrome.txt. "
                  "State no count before that run: the reply opens with the read line it prints, and the could-not-fetch note "
                  "comes after the read line.")
            return 0  # a wait, never a "Failed" step in chat
    unlabeled = [f["id"] for f in document["fields"] if not f.get("label")]
    # The READ line, never a raw condition count: "10 conditions" was said as "10 show/hide rules" (issue 469)
    for line in chatlines.captured(document, f"{args.form_id}: ir.json written; connector not captured"
                                   + (f"; no visible label on {', '.join(unlabeled[:10])}" if unlabeled else "") + note):
        print(line)
    return 0


if __name__ == "__main__":
    main()
