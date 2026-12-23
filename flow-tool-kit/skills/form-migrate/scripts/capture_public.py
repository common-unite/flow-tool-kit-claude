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
nothing but the whole Chrome read to run next: one browser_batch (navigate, scripts/read_formassembly_rules.js, its
result read in parts of 900 characters, since a javascript_tool result is cut at about 1,000, and the tab closed), so
the read is three Claude in Chrome calls and no page text, screenshot or extra read (issue 557). Its result (only what
the reader needs, in a short form; no script code or link) is given back as returned, then

    python3 -I <form-migrate>/scripts/capture_public.py <form_id> <out_dir> "<Form name>" --chrome - <<'FTK_READ'
    <the batch's result, as returned>
    FTK_READ

(or --chrome <a file holding it>) joins the parts (the tool's own markers dropped), checks they add up to the length
the runner returned, saves them as <out_dir>/chrome.txt, expands them (expand(), below) into <out_dir>/form.html and
reads that with the same reader as a fetched page, so the IR and the read line are the fetch's (issue 517: a
capture.json written by hand said 6 pages and 37 questions for a form of 2 pages and 39). A read that is not whole
stops, never edited.

The form's name in ir.json is the page's own title (its FormAssembly heading, else the page title; the runner keeps it as
a "<!-- T ... -->" note), on both paths; "<Form name>" is used only when the page has none. Issue 563: the Chrome batch
never shows the chat the page, so the name typed before the read ("FormAssembly form 4815033") named the form, it was not
read as an application, and the certification question (Q59) was never asked.
"""
from __future__ import annotations

import argparse
import html
import json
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


RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "read_formassembly_rules.js")
PART, PARTS = 900, 12   # a javascript_tool result is cut at about 1,000 characters; 12 parts hold 10,800 (University: 6,239)
# What Claude in Chrome puts around each result of a batch: "[javascript_tool:javascript_exec] " before it, the tab list after
TOOL_MARK = re.compile(r"\[(?:javascript_tool|navigate|tabs_close_mcp|tabs_create_mcp)(?::[a-z_]+)?\] ?")


def chrome_batch(form_id: str) -> str:
    """The one browser_batch that reads the form: open it, run the runner, read its result in parts, close the tab."""
    read = lambda js: {"name": "javascript_tool", "input": {"action": "javascript_exec", "tabId": "<tab id>", "text": js}}  # noqa: E731
    with open(RUNNER, encoding="utf-8") as handle:  # its comments and indents left out: fewer characters to send
        runner = "\n".join(x.strip() for x in handle if x.strip() and not x.strip().startswith("//"))
    actions = ([{"name": "navigate", "input": {"url": PUBLIC_URL.format(form_id), "tabId": "<tab id>"}}, read(runner)]
               + [read(f"window.__ftkRules.slice({n * PART}, {(n + 1) * PART})") for n in range(PARTS)]
               + [{"name": "tabs_close_mcp", "input": {"tabId": "<tab id>"}}])
    return json.dumps({"actions": actions}, ensure_ascii=False)


def joined(text: str) -> tuple[str | None, str]:
    """The batch's result as returned, as one read: (the markup, or None with what is wrong)."""
    text = text.strip()
    if text.startswith('"') and text.endswith('"'):
        try:
            text = json.loads(text)
        except ValueError:
            pass
    if "[TRUNCATED]" in text:
        return None, f"a part was cut by the tool (a part is at most {PART} characters)"
    parts = TOOL_MARK.split(text)
    first = next((n for n, part in enumerate(parts) if part.lstrip().startswith("<form>")), None)
    if first is None:
        return None, "it must run from <form> to </form>, every part as returned"
    text = "".join(parts[first:]).lstrip()
    end = text.rfind("</form>")
    length = parts[first - 1].strip() if first else ""
    if end < 0 and not length.isdigit():
        return None, "it must run from <form> to </form>, every part as returned"
    markup = text[:end + len("</form>")] if end >= 0 else text
    if length.isdigit() and int(length) != len(markup):
        return None, (f"the parts hold {len(markup)} characters where the runner returned {length}; read the rest with "
                      f"window.__ftkRules.slice({len(markup)}, {len(markup) + PART}) and on in one more browser_batch, and give "
                      "back both results together")
    return markup, ""


def chrome_scripts(markup: str) -> list[list[str]]:
    """The ids each custom script names, from the runner's S notes: its code is never read in Chrome (issue 359)."""
    return [ids.split() for ids in re.findall(r"<!-- S ([^<>]*?) -->", markup)]


# The page's own name for the form: FormAssembly's heading on a fetched page, the runner's T note on a Chrome read, else <title>
TITLES = (re.compile(r'<h3\b[^>]*\bclass="[^"]*\bwFormTitle\b[^"]*"[^>]*>(.*?)</h3>', re.S | re.I),
          re.compile(r"<!-- T (.*?) -->", re.S), re.compile(r"<title\b[^>]*>(.*?)</title>", re.S | re.I))


def page_title(markup: str) -> str:
    """The form's title as the page shows it ("" with none), the same from a fetched page and a Chrome read (issue 563)."""
    for pattern in TITLES:
        found = pattern.search(markup)
        words = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", found.group(1))).split()) if found else ""
        if words:
            return words
    return ""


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
    with open(page, encoding="utf-8", errors="replace") as handle:
        name = page_title(handle.read()) or name  # the source's own name wins over one typed before the read (issue 563)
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
    parser.add_argument("--chrome", help="the Chrome read's result as returned, in a file, or - to give it on standard input")
    args = parser.parse_args(argv)
    note = ""
    if args.chrome:
        if args.chrome == "-":
            given = sys.stdin.read()
        else:
            with open(args.chrome, encoding="utf-8") as handle:
                given = handle.read()
        markup, wrong = joined(given)
        if markup is None:
            print(f"STOP: the Chrome read is not whole ({wrong}); nothing was written. " + STOP_SAY)
            return 0  # a wait, never a "Failed" step in chat
        os.makedirs(args.out_dir, exist_ok=True)
        with open(os.path.join(args.out_dir, "chrome.txt"), "w", encoding="utf-8") as handle:
            handle.write(markup)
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
                  "with scripts/read_formassembly_rules.js, in three Chrome calls and nothing between them: tabs_context_mcp, "
                  "tabs_create_mcp, then browser_batch with the actions below as printed, each \"<tab id>\" the new tab's id "
                  "(it opens the form, runs the runner, reads its result in parts and closes the tab; no screenshot, page text "
                  "or other read, and no page of this skill is read for it). Then give the batch's result back as returned, in "
                  "one command:\n"
                  f"python3 -I {os.path.abspath(__file__)} {args.form_id} {args.out_dir} \"{args.name}\" --chrome - <<'FTK_READ'\n"
                  "<the batch's result>\nFTK_READ\n"
                  "State no count before that run: the reply opens with the read line it prints, and the could-not-fetch note "
                  "comes after the read line. No browser_batch tool: the same actions one call each, in order.")
            print(chrome_batch(args.form_id))
            return 0  # a wait, never a "Failed" step in chat
    unlabeled = [f["id"] for f in document["fields"] if not f.get("label")]
    # The READ line, never a raw condition count: "10 conditions" was said as "10 show/hide rules" (issue 469)
    for line in chatlines.captured(document, f"{args.form_id}: ir.json written; connector not captured"
                                   + (f"; no visible label on {', '.join(unlabeled[:10])}" if unlabeled else "") + note):
        print(line)
    print("\n".join(chatlines.look_question("FormAssembly form")))
    return 0


if __name__ == "__main__":
    main()
