#!/usr/bin/env python3
"""Chat's read in one command, right after the person answers the look question: the source's read and its mappings.

    python3 first_pass.py _forms/<slug> [--pdf <form.pdf>] [--look original|optimised] [--read-confirmed "<their words>"] [--edition paid|free] [--org-id 00D...] [--request - <<'REQUEST' ... REQUEST]
    python3 first_pass.py _forms/brief-<slug> --capture - <<'CAPTURE' ... CAPTURE     (a brief: its capture.json on stdin)

1. With --pdf and no ir.json yet, form-migrate's pdf reader writes ir.json, as chat ran it by hand.
2. With no mappings.json yet (or with --read-confirmed), form-migrate's plan_form.py writes the mappings and its lines are
   printed (the READ line; TITLES, REPEATS, DATES and MULTI lines the plan follows; the count); a fillable PDF's read stops there (exit 3)
   while its look is to ask or it is unsure of one thing it names; --look, or --read-confirmed with their answer, goes on (issue 726). A brief's ir.json is used as it is.
   With --capture (a file, or - for stdin), a brief's or a hand-written capture.json is saved in the folder and
   form-migrate's manual adapter writes ir.json from it, in this same command (issue 538).
   With --request (- for stdin), what the person wrote with the file or the link is saved with the read, word for word, as a brief's description is: a spec
   line that quotes it (`asked "..."`) can then draw a control past its limit on the first canvas (issue 785).
3. Then the source itself is printed, as source_brief.py prints it, so the chat runs no command of its own for it; a
   printout too long for one command's output names the source_brief.py command instead.

It never writes plan.json, and nobody writes it by hand in chat: the chat reads one page, references/spec.md, takes the
source this command printed and writes the short spec that spec_plan.py expands into plan.json and draws
(ftk-start's references/first-canvas.md). main() returns 3 when the read waits for the person, 2 when the source could not be
read, else plan_form.py's; the command exits 0 on a wait, whose STOP line is the answer (a non-zero exit shows as "Failed"). Python 3 standard library only (the pdf reader uses pypdf for a fillable PDF).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import pathlib
import re
import select
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from formdesign import dslimits, firstdraw  # noqa: E402  what the first canvas is drawn from, and its clock (issue 717)

_SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import patterns  # noqa: E402  a page said by its common section's name (issue 719)

MIGRATE = HERE.parent.parent / "form-migrate" / "scripts"  # form-migrate, beside this skill

SHARED = ("--edition", "--org-id")  # the options passed on to plan_form.py
# The read's last line: the spec path and nothing wider. It names the one page a chat reads before the first canvas and
# the two commands that follow; the rule pages are for a refused draw only (tests/skills/form-design/test_reading_diet.py)
NEXT = ("Next, in chat: read one page, references/spec.md (no rule page: those are for a refused draw); {source}, then write the whole spec and draw once with python3 {here}/spec_plan.py {folder} --spec -. "
        "Never write plan.json by hand: the spec is expanded into it.")
PRINTED = "the source is printed above, so never print it again with source_brief.py"
# Characters a command prints before chat cuts its output and keeps it in a file (tests/skills/ftk-start/test_which_surface.py)
ROOM = 24000
SAID: list = []  # what this read has to say to the chat, after the source


def take(argv: list, name: str) -> tuple[str | None, list]:
    """An option's value, and the arguments without it."""
    if name not in argv:
        return None, argv
    at = argv.index(name)
    return (argv[at + 1] if at + 1 < len(argv) else None), argv[:at] + argv[at + 2:]


def read_pdf(folder: pathlib.Path, pdf: str) -> int:
    """form-migrate's pdf reader, as chat ran it: the IR into ir.json. 3 when pypdf is needed, 2 when nothing could read it."""
    sys.path.insert(0, str(MIGRATE))
    from formmigrate.sources.pdf import adapter  # noqa: E402
    try:
        document = adapter.build_from_file(pdf, form_id=folder.name)
    except Exception as e:  # PypdfNeeded and PdfToolsMissing say what to do next
        print(f"STOP: {e}")
        return 3 if type(e).__name__ == "PypdfNeeded" else 2
    (folder / "ir.json").write_text(json.dumps(document, indent=2) + "\n")
    print(f"{folder / 'ir.json'}: written by form-migrate's pdf reader")
    return 0


def mappings(folder: pathlib.Path, confirmed: str | None, shared: list, look: str | None = None) -> int:
    """form-migrate's plan_form.py on the read: the mappings the plan takes its fields from, every line printed."""
    sys.path.insert(0, str(MIGRATE))
    import plan_form  # noqa: E402
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = plan_form.main([str(folder), *shared, *(["--read-confirmed", confirmed] if confirmed else []), *(["--look", look] if look else [])])
    print(said.getvalue().strip())
    return code


# A catalog question's control, as a capture says it
TYPES = {"FormattedInput": None, "TextInput": "text", "TextArea": "textarea", "NumberInput": "number", "DateInput": "date", "Picklist": "select",
         "MultiPicklist": "checkboxes", "Checkbox": "boolean", "SignaturePad": "signature", "FileUpload": "file", "Address": "text"}


def common_pages(capture: dict) -> int:
    """A brief's page said by its common section's name (issue 719), {"common": "emergency_contact", "without": [parts], "labels":
    {part: words}}, gets the catalog's questions; its own "fields" are the added ones, after them. How many pages were."""
    from formdesign import fieldfit  # noqa: E402
    count = 0
    for page in capture.get("pages") or [] if isinstance(capture, dict) else []:
        words = str(page.pop("common", "") or "").split() if isinstance(page, dict) else []
        if not words:
            continue
        differs = {k: page.pop(k) for k in ("without", "labels") if page.get(k)}
        kinds = patterns.consent_kinds(words)
        whole = patterns.consent_block(kinds, differs.get("labels"), capture.get("description")) if kinds else patterns.expand({"common_section": words[0], **({"common_variant": " ".join(words[1:])} if words[1:] else {}),
                                 **({"differences": differs} if differs else {})}, packaged=fieldfit.packaged())
        fields = []
        for f in whole["fields"]:
            if f["field"] == "Id":
                continue  # the block itself: its parts are its questions
            kind = TYPES.get(f["control"], "text") or {"email": "email", "phone": "phone", "url": "url"}.get(f["variant"], "text")
            fields.append({"label": f["label"] if differs.get("labels") else patterns.as_asked(f["label"], capture.get("description")), "type": kind, "required": bool(f.get("required")),
                           **({"options": [o["label"] for o in f["options"]]} if f.get("options") else {})})
        page["name"] = page.get("name") or whole["Header_Title__c"]
        if whole.get("component_type") == "Repeater":
            page.setdefault("repeat", True)
        page["fields"] = fields + list(page.get("fields") or [])
        count += 1
    return count


def consent_statements(capture: dict) -> list[str]:
    """Puts the words a brief gives for a consent ("a liability waiver that says: ...") in that question's ``statement`` (issue 769). Returns a line for the chat, which
    has the brief, on each it could not place: the person already said the words, so nobody asks them again."""
    if not isinstance(capture, dict) or str(capture.get("platform") or "").lower() != "brief":
        return []
    asked = [f for page in capture.get("pages") or [] if isinstance(page, dict) for f in page.get("fields") or []
             if isinstance(f, dict) and not f.get("options") and str(f.get("type") or "").lower() in ("checkbox", "consent", "boolean")]
    open_ = {str(f.get("label") or "").strip(): f for f in asked if not f.get("statement") and patterns.consent_named(f.get("label"))}
    for f in open_.values():
        f["type"] = "consent"  # one box to tick, which a "checkbox" with no choices is not read as
    sure, unsure = patterns.consent_said(list(open_), capture.get("description"))
    for label, words in sure.items():
        open_[label]["statement"] = words
    return [f"FOR THE CHAT: the request may give the words of {repr(label) if label else 'a consent'}: {words!r}. When they are its statement, put them on its line in the spec "
            "(statement <their words>); never ask the person for words they gave." for label, words in unsure if label not in sure]


def read_capture(folder: pathlib.Path, capture: str) -> int:
    """A hand-written capture.json (a brief's, issue 538): saved in the folder, then form-migrate's manual adapter writes ir.json."""
    sys.path.insert(0, str(MIGRATE))
    from formmigrate import ir  # noqa: E402
    from formmigrate.sources.manual import adapter  # noqa: E402
    text = sys.stdin.read() if capture == "-" else pathlib.Path(capture).read_text()
    try:
        said = json.loads(text)
    except ValueError as e:
        print(f"STOP: the capture is not JSON ({e}): fix it and run the same command again.")
        return 2
    if left := sorted(set(re.findall(r'"(<[^"<>]*>)"', json.dumps(said, ensure_ascii=False)))):
        print(f"STOP: the capture still has {', '.join(left)} in it: write what each stands for, or leave its page out, and run the same command again.")
        return 2
    try:
        given = json.dumps(said, sort_keys=True)
        common_pages(said)
        SAID[:] = consent_statements(said)
        if json.dumps(said, sort_keys=True) != given:
            text = json.dumps(said, indent=1, ensure_ascii=False)
    except ValueError as e:
        print(f"STOP: the capture names a common section that does not fit: {e}")
        return 2
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "capture.json").write_text(text if text.endswith("\n") else text + "\n")
    try:
        document = adapter.build_from_file(str(folder / "capture.json"))
    except Exception as e:  # a capture the adapter refuses names what to fix
        print(f"STOP: the capture could not be read: {e}")
        return 2
    (folder / "ir.json").write_text(ir.to_json(document))
    print(f"{folder / 'ir.json'}: written by form-migrate's manual adapter from {folder / 'capture.json'}")
    return 0


def typed(seconds: float = 5) -> str:
    """What was given to this command; "" when nothing comes: a command run without its <<'REQUEST' lines goes on, it never waits for a person to type."""
    with contextlib.suppress(io.UnsupportedOperation):  # an input held in memory has no wait
        if os.name != "nt" and not select.select([sys.stdin], [], [], seconds)[0]:
            return ""
    return sys.stdin.read()


def keep_request(source: pathlib.Path, words: str) -> bool:
    """What the person wrote about this form, in the read as "request". Not a brief's "description": that one is the whole form, and sections and offers are made from it.
    False where one is saved already: it is the first message, so it stays."""
    document = json.loads(source.read_text())
    if (document.get("source") or {}).get("request"):
        return False
    document.setdefault("source", {})["request"] = words.strip()
    source.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    return True


def printout(folder: pathlib.Path, printed: int) -> str:
    """The source as source_brief.py prints it; "" when that would cut this command's output, and it is printed by a command of its own."""
    sys.path.insert(0, str(HERE))
    import source_brief  # noqa: E402  (beside this script)
    text = source_brief.brief(json.loads((folder / "ir.json").read_text()), source_brief.targets(folder / "mappings.json"))
    if printed + len(text) > ROOM:
        return ""
    return "The source, as read:\n" + text


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    path = pathlib.Path(argv[0])
    folder = path.parent if path.name == "plan.json" else path
    pdf, argv = take(argv, "--pdf")
    capture, argv = take(argv, "--capture")
    request, argv = take(argv, "--request")
    if request == "-" == capture:
        print("STOP: --capture and --request both read this command's input: a description is saved with its capture, so leave --request out.")
        return 2
    confirmed, argv = take(argv, "--read-confirmed")
    look, argv = take(argv, "--look")  # known: a fillable PDF's read waits for nothing. It goes in the spec's look line too
    shared = [x for name in SHARED if name in argv for x in (name, take(argv, name)[0] or "")]
    if capture:
        code = read_capture(folder, capture)
        if code:
            return code
    if pdf and not (folder / "ir.json").exists():
        folder.mkdir(parents=True, exist_ok=True)
        code = read_pdf(folder, pdf)
        if code:
            return code
    firstdraw.start(folder)
    source = folder / "ir.json"
    if not source.exists():
        print(f"STOP: {firstdraw.no_read(folder)}")
        return 2
    if request:
        words = typed() if request == "-" else request
        if words.strip():
            if not keep_request(source, words):
                print("A first message is already saved with this read, and it was kept.")
        else:
            print("No first message was given with --request, so none is saved.")
    brief = (json.loads(source.read_text()).get("source") or {}).get("platform") == "brief"
    said = io.StringIO()
    if not brief and (confirmed or not (folder / "mappings.json").exists()):
        with contextlib.redirect_stdout(said):
            code = mappings(folder, confirmed, shared, look)
        print(said.getvalue(), end="")
        if code:
            return code
    source_text = printout(folder, len(said.getvalue()))
    print(source_text or "The source is long, so it is not printed here.")
    print("".join(line + "\n" for line in [*SAID, *firstdraw.loaded(folder)]), end="")
    print("\n".join(dslimits.limits()))
    print(f"Read done: {source}" + ("" if brief else f" and {folder / 'mappings.json'}") + ". " + NEXT.format(here=HERE, folder=folder, source=PRINTED if source_text else f"print the source once, as its own command, with python3 {HERE}/source_brief.py {folder}/ir.json"))
    return 0


WAIT = 3  # main()'s answer when the read waits for the person (a confirmation or the pypdf install): its STOP line says so


if __name__ == "__main__":
    # At the command line a wait exits 0: its STOP line is the answer, and a non-zero exit showed in chat as a "Failed"
    # step (issues 461 and 467). Only a source that could not be read exits non-zero
    code = main()
    sys.exit(0 if code == WAIT else code)
