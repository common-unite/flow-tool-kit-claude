#!/usr/bin/env python3
"""Check a PDF form for fillable fields, then read its text and fields with whatever this machine has.

    python3 <skill>/scripts/pdf_text.py --check <form.pdf>
    python3 <skill>/scripts/pdf_text.py <form.pdf> <out_dir> [--printed-text-only]

--check runs first, on its own, for every PDF. It needs no package and no poppler: a scan of the file itself
tells a fillable PDF from a flat one and counts the fillable fields (text, choices, signatures, required).
With pypdf installed the count comes from pypdf's full read. It prints one line to say to the person:

    exit 0  always when the file was scanned: flat ("no fillable boxes"), fillable and read by pypdf (the count and
            split to confirm), or a line that starts "STOP:" (pypdf is missing) or names an XFA form: stop and ask.
            A check that answered is not a failure, so chat never shows it as "Failed" (issue 461)

The read writes <out_dir>/pdf-text.txt (the page text, page by page) and, when the PDF has fillable fields
and pypdf is installed, <out_dir>/pdf-fields.json (each field's name, question text, kind, required flag,
choices and page). A fillable PDF without pypdf stops (a STOP line; main() returns 3, the command exits 0) and writes nothing, unless the person chose
to go on from the printed text: then pass --printed-text-only.

A heading that prints its number twice, in a badge and in the words beside it ("1 SECTION 1: ..."), is written once,
as the title the form will have, and the run names it.

Order for the text: poppler's pdftotext, then the pypdf library. Use the read when the pdf adapter cannot
run (no poppler and no fillable fields, common in a chat sandbox): read pdf-text.txt and pdf-fields.json,
transcribe the form into capture.json for the manual adapter, and declare coverage hand_authored. The pdf
adapter reads fillable fields itself whenever pypdf is installed, with or without poppler.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from formmigrate import chatlines, titles  # noqa: E402
from formmigrate.sources.pdf import widgets  # noqa: E402

GO_ON, STOP = 0, 3


def text_with_poppler(path: str) -> str | None:
    if not shutil.which("pdftotext"):
        return None
    done = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else None


def _pypdf():
    try:
        import pypdf  # type: ignore
        return pypdf
    except ImportError:
        return None


def text_with_pypdf(path: str) -> str | None:
    pypdf = _pypdf()
    if pypdf is None:
        return None
    reader = pypdf.PdfReader(path)
    return "\f".join((page.extract_text() or "") for page in reader.pages)


def fillable_fields(path: str) -> list[dict] | None:
    """Fillable fields: name, question text, kind, required, choices and page. None when pypdf is missing."""
    read = widgets.read(path)
    return None if read is None else read["fields"]


def check(path: str) -> tuple[int, str]:
    """(STOP or GO_ON, the line to say): is the PDF fillable, and can its fields be read here? --check prints the line and
    exits 0 either way; the read itself still exits STOP."""
    found = widgets.check(path)
    return (STOP if found["stop"] else GO_ON), found["message"]


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    if argv[:1] == ["--check"] and len(argv) == 2:
        _, message = check(argv[1])
        print(message)
        if "read by pypdf" not in message and "XFA" not in message:  # a fillable PDF's read prints it, with its counts to confirm
            print("\n".join(chatlines.look_question("PDF")))
        return GO_ON  # the line says whether to stop; a non-zero exit showed as "Failed" in chat (issue 461)
    printed_text_only = "--printed-text-only" in argv
    argv = [arg for arg in argv if arg != "--printed-text-only"]
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    path, out_dir = argv
    found = widgets.check(path)
    if found["stop"] and not (printed_text_only and found["form"] != "XFA"):
        print(found["message"])
        return STOP
    text, tool = text_with_poppler(path), "pdftotext"
    if text is None:
        text, tool = text_with_pypdf(path), "pypdf"
    if text is None:
        print("No PDF text tool here (neither poppler nor pypdf). In chat, read the PDF directly and "
              "transcribe it into capture.json; declare coverage hand_authored.", file=sys.stderr)
        return 1
    lines, dropped = titles.without_badges(text.split("\n"))
    text = "\n".join(lines)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "pdf-text.txt"), "w", encoding="utf-8") as handle:
        handle.write(text)
    fields = fillable_fields(path)
    if fields:
        with open(os.path.join(out_dir, "pdf-fields.json"), "w", encoding="utf-8") as handle:
            # The boxes' rectangles are for the adapter's layout read, not for a person transcribing the form
            json.dump([{k: v for k, v in f.items() if k != "boxes"} for f in fields], handle, indent=1)
    if fields is None and found["form"] != "none":
        boxes = ("NOT READ, on the person's word: pypdf is not installed, so the boxes' types, choices and "
                 "required flags come from the printed text only")
    elif fields is None:
        boxes = "none (a flat PDF)"
    else:
        boxes = widgets.describe(widgets.split(fields))
    print(f"{found['message']}\ntext: {tool}; fillable fields: {boxes}"
          f"; poppler for the full pdf adapter: {'yes' if shutil.which('pdfinfo') else 'no'}")
    if dropped:
        print(titles.said(dropped))
    if titles.unsure(lines):
        print(titles.asked(titles.unsure(lines)))
    return GO_ON


if __name__ == "__main__":
    # At the command line a STOP exits 0 too: the line is the answer (a non-zero exit showed as "Failed" in chat, issue 467)
    code = main()
    sys.exit(GO_ON if code == STOP else code)
