# PDF forms

**Contents**

- First, check for fillable boxes (every PDF, before anything else)
- Reading it
- When poppler is missing (a chat sandbox, a bare machine)
- What kind of PDF it is
- The printed page around the boxes (fillable PDFs)
- What the parser reads as a question
- Fillable fields: what is checked
- The PDF's scripts (fillable PDFs)
- What a PDF can never tell you (always raised as findings)
- Sanity checks before trusting the IR

## First, check for fillable boxes (every PDF, before anything else)

```bash
python3 <skill>/scripts/pdf_text.py --check form.pdf
```

Run it on its own, as its own command: never chained with `pdfinfo`, `cp` or anything else, since one refused part of a chained command stops the whole call. It needs no package and no poppler (it scans the file itself), so it runs wherever Python does. Say its line to the person in your first reply about the source:

| It prints | Do this |
| --- | --- |
| `This PDF has no fillable boxes, so I'm reading the printed text.` (exit 0) | Say that line, and put it in the capture's findings (the adapter writes it into `ir.json` itself). Read the printed text as below |
| `Fillable PDF: 43 fillable fields (26 text, 15 choices, 2 signatures; 7 required), read by pypdf.` (exit 0) | Read the fields (the adapter, or `pdf_text.py` for `pdf-fields.json`), then say that count and split beside the number of questions the printed text suggests, as a statement, in chat too: in one message with the look when the look is not said: "Your PDF has <pages> pages and <count> fillable fields (<split>; <n> required).", then "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit? A. Look like your original (recommended) B. Optimised for Flow Tool Kit", then "If a count is off, say which with your answer.", and the turn ends there. Their words go in `--read-confirmed "<their words>"`, the look in `intake.source_fidelity`. The look already said, or answered earlier in this conversation: ask nothing and run on with `--look <original or optimised>`. The first canvas is the check of the read, and its reply says the count. Never a second message for it, and no org catalog before it: `plan_form.py` prints the same count and stops with a STOP line (exit 0: a wait, never a failure) only while the look is to ask, or while the read is unsure of one specific thing, which it prints as the question. The required count is the boxes' own flags; a printed asterisk the flags lack is a finding to say |
| `STOP: This PDF has N fillable boxes ...; reading them needs the pypdf package, which isn't installed.` (exit 0: the line says stop) | **Stop.** Ask in one line: "This PDF has N fillable boxes; reading them needs the pypdf package, which isn't installed. Install it with `pip install pypdf`?", beside the look question when the look is not said, and end the turn. On a yes, install it (where pip refuses an externally managed Python, a virtual environment or `--user`, and say which) and run the check again. Design nothing from the printed text unless the person declines; then say the questions will come from the printed text and the boxes' types, choices and required flags won't be read, and go on only on their word with `--printed-text-only` (or `printed_text_only=True`) |
| `This PDF is an XFA (LiveCycle) form ...` (exit 0: the line says stop) | Ask for the original form or a flattened print |

A refused command or a missing tool is said in the reply, by name. It is never a reason to switch to transcribing a fillable PDF by hand: the check and the read are plain `python3` calls, and the hand-written route is only for a person who declined the install.

## Reading it

`sources.pdf` reads a PDF form into the IR. Two optional tools, each used when present:

| Tool | Reads | Without it |
|---|---|---|
| poppler (`pdfinfo`, `pdftotext`) | the printed text: questions from written markers, sections, instructions | a fillable PDF is still read from its fields; a flat PDF raises `PdfToolsMissing` with the next step |
| pypdf (`pip install pypdf`) | a fillable PDF's own fields: name, question text (the box's tooltip), type, required flag and choices, all `parsed` | a fillable PDF stops with the install offer (`PypdfNeeded`, the check's STOP line). A flat PDF never needs it |

```python
from formmigrate.sources.pdf import adapter
document = adapter.build_from_file(
    "_forms/pdf-community-grant/form.pdf", form_id="community-grant",
    form_name="Community Grant Application",
    exclude_pages=(3,), exclude_reason="the budget table is collected by a separate budget form",
)
```

Run it in its own `python3` call too. Its first finding for a fillable PDF is the count and split to confirm.

## When poppler is missing (a chat sandbox, a bare machine)

```bash
python3 <skill>/scripts/pdf_text.py form.pdf _forms/pdf-community-grant
```

It runs the same check first and stops the same way (a STOP line, exit 0, nothing written) for a fillable PDF without pypdf. Otherwise it writes `pdf-text.txt` with whatever is there (pdftotext, else the pypdf library) and, when pypdf is installed, `pdf-fields.json` with each fillable field's name, question text, kind, required flag, choices and page. Read both, transcribe the form into `capture.json` for the manual adapter ([google-forms.md](google-forms.md), the capture format) using the markers below, keep each box's `pdf_field_name`, and declare coverage `hand_authored`. With no code execution, read the uploaded PDF directly: [../chat-extraction.md](../chat-extraction.md).

## What kind of PDF it is

The check says whether it is fillable; the adapter's findings say whether it is tagged (`pdfinfo` prints both as `Tagged` and `Form` where poppler is installed and allowed):

| Tagged | Form | What you get |
| --- | --- | --- |
| yes | none | **The common case** (Word, Google Docs, InDesign exports). Structure tree with headings, lists and real tables; questions recognised from the written markers. Best result. |
| no | none | Printed or scanned-then-OCR'd. Positioned lines only: tables and option lists are reconstructed from layout. Check every table and list by hand. |
| any | AcroForm | Real form fields exist. With pypdf, each field becomes a question (`parsed`) with its tooltip as `label`, laid over the printed page (below, The printed page around the boxes). With no text layer (a scan, boxes only) they are grouped by page and the sections are regrouped in form-design. Without pypdf, the stop and the install offer above; only on the person's word are the fields `not_captured` and the questions taken from the printed text. An AcroForm with no fields (common in Word exports) is a flat PDF: the check says it has no fillable boxes. |
| any | XFA | A dynamic LiveCycle form. The PDF usually renders only a "please wait" page; ask for the original form or a flattened print. |

## The printed page around the boxes (fillable PDFs)

pypdf gives every printed text run with its position, font and size, so `layout.py` lays the printed page over the boxes. No poppler is needed. What lands in `ir.json`:

| Printed | IR key |
| --- | --- |
| a bold line larger than the body, at the size most such lines share, or a numbered bold line ("1 ABOUT YOU") | a `structure` node `tag: "section"`, `label` the heading (number dropped, all caps in title case), `parent_id` the page node; each field's `section_id` and `section_path` (`Page 1/About You`). Fields follow the printed order |
| the words right above a box inside its width, else the column heading over the box above (a table's later rows), else the words to its left | `label_as_printed` (all caps read as a person writes it: "Date of Birth", "Why do you want to tutor with Lakeside?"); `label` keeps the tooltip |
| the words right of a check box or radio button | a single box's `label_as_printed`; a radio choice's `options[].label_as_printed` (its `label` stays the export value) |
| the line over a row of radio buttons | the radio question's `label_as_printed` |
| check boxes side by side on one line, each with its own words | one multi-select (`choice-group`): the printed question over the row as `label_as_printed`, else the heading the row opens as `label`; options are the printed words |
| boxes side by side | the same `source_row` (numbered per page, top first); `source_width` is the box's share of the page's box width |
| page 1's lines above the first heading | `source.header`: `organization` (largest line), `label` (the next large bold line), `tagline` (the line under the organization), `time` ("About 10 minutes") |
| lines under a heading that are nobody's label | `form.content_blocks` entries `{"section": <section node id>, "title", "text"}` (a subtitle, a consent's paragraph); lines with `____` (office use, a name to write by hand) are left out |
| a footer whose end differs by page ("... · volunteer@..." and "... · example.org", "Page 1 of 2") | `form.footer_text`, the parts every page shares |

## What the parser reads as a question

| Written marker | Becomes |
| --- | --- |
| `Label: ______` | text answer; label is the text before the blank, anything after is help text |
| paragraph, then lines of `____` | long answer; `(150 words max)` becomes `maxwords-150` |
| `Label: Y/N`, `... - Yes or No` | Yes/No choice |
| `Label: Pre-population` | text answer the organisation's own record fills (`prefill_hint`) |
| question, then drawn tick boxes | choice; options are the boxed lines |
| a tick box indented under a tick box | a follow-up choice shown when the parent box is ticked |
| `(If X is [not] selected)` | the next answer is conditional on option X |
| `If yes, ...` / `If yes:` | the next answer, or the next table group, is conditional on Yes |
| `If yes, please give your details.` (a sentence, no blank), then labels | the labelled answers under it, up to the next question or list, are conditional on Yes; recorded `"inferred": true` with the sentence in `source_text` |
| `Upload...` / `Attach...` | file upload |
| table with labelled rows and empty cells | matrix: one long answer per row and column |
| table of labels only, no answer rows | repeating group, one entry per row |
| paragraphs and tables before the first `SECTION` heading | information, not questions: the rebuild's first page, an intro page, as HTML in the page's body text `Details__c` or a section's rich text (form-house-rules.md, An intro page is never empty). The parser does not capture bold or colour runs, so read the rendered page for emphasis and table styling |
| long disclosure paragraphs above consent or authorization questions | the wrap-up page body (`Details__c`), or closed under its title in the consent's section (form-house-rules.md, One consent, one section), with the consent questions in a component |
| the same line at the foot of every page (funder, organisation or copyright line) | `form.footer_text` in the IR (found by position, in the bottom of every page, never in the page text), then the template footer: `FormQualifiedApiName_Footer__c` = `FlowToolKit__Form_Footer_Demo`, text in `Template_Footer_Text__c` (form-design's run writes both, so the canvas and the form show it). Never page body text. Drop it from page 1's body too |

The option marker is the drawn box itself: Word writes it as an empty text run at the start of the paragraph. That, not indentation, is what makes a line an option. Indentation is only used to nest follow-up options.

## Fillable fields: what is checked

With pypdf, the read reports as findings: fields with no tooltip (the question text is then the internal name; read the printed label beside the box), radio groups whose choices are codes (`Choice1`, `0`), signature fields (rebuilt as the built-in signature, whoever keys the form in: never a text box, and never a "signed paper form received" box because staff enter paper forms), push buttons (skipped), the JavaScript actions (below, The PDF's scripts), and the number of questions the printed text alone suggests, to compare with the fields. Read-only boxes are kept with `"read_only": true`: they are usually calculated or prefilled.

The printed text is read alongside the boxes (when poppler is installed), so what the boxes do not carry survives:

- **The "If yes" rule.** A printed `If yes, ...` after a yes/no question is tied to the boxes: the question to the radio group or check box whose tooltip matches it, and each printed label under the rule to the box after it whose tooltip matches. Each becomes a condition with `"inferred": true` and `source_text`. `coverage.conditions` is `parsed` then, `not_captured` when a stated rule cannot be tied to a box or a script that sets show, hide or required was not read, and `none_exist` only when the printed text states no rule and no script holds one. A script's rule on the same box replaces the printed one. When the person declined pypdf the fields are unread, so a stated rule is `not_captured` too, never `parsed` with nothing in it.
- **Select-all lists.** A fillable PDF draws each choice as its own check box. Boxes in a row whose tooltips share a prefix (`Days available: Monday`) or whose tooltips are the choice lines printed under a `select all that apply` question become one multi-select question (`choice-group`, validation `checkbox`), labelled with the printed question, each option keeping its box's `pdf_field_name` (the group lists them in `pdf_field_names`).
- **The footer.** The line at the foot of every page is `form.footer_text`.

## The PDF's scripts (fillable PDFs)

pypdf gives every JavaScript action: on each box (Keystroke, Format, Validate, Calculate, Mouse Up and the rest) and in the document (document-level scripts, the open action). `sources/pdf/scripts.py` reads the patterns Acrobat and people write, with the standard library; nothing runs:

| The script says | In `ir.json` |
| --- | --- |
| `getField("X").display = display.hidden` or `display.visible` (`noView`, `noPrint`), `.hidden = true` or `false`, in an `if ... else` or a ternary | a condition on X: `action: "show"`, `tag: "pdf-script"`, `tree`, and `when` (each `{source_id, operator, value}`) with `logic` AND or OR. A hide is its show rule turned round. A parent name (`phone`) reaches every box under it |
| `getField("X").required = true` or `false` under a condition | a condition with `action: "require"`: said in the READ line as a required-when rule, never counted as a show-and-hide rule |
| the condition: `event.value`, `event.target.value`, `getField("Y").value` (`valueAsString`) with `==`, `!=`, `<`, `>`, `<=`, `>=`, `""` for blank; `isBoxChecked(0)`; a check box's `"Off"`; joined by `&&` or by `||` | a check box `TRUE`/`FALSE` (a box of a select-all list `INCLUDES`/`EXCLUDES`), a choice `==`/`!=` its option, a typed answer its comparison |
| `AFSimple_Calculate("SUM", [...])` (PRD, AVG, MIN, MAX), simplified field notation (`BVCALC ... EVCALC`), `event.value =` arithmetic over `getField(...).value` | the field's `calculation` over field ids, `calculation_reads_as` in labels, `calculation_source` the script: a Form Submission formula field |
| `AFNumber_`, `AFPercent_`, `AFDate_`, `AFSpecial_` Format or Keystroke | the field's answer type in `validation` (`currency`, `integer`, `number`, `date`, `phone`) |
| anything else, or any part of a script this does not follow | kept whole in `custom_scripts` (`unread: true`, with its box and trigger): counted in the READ line ("1 script not read (kept as a note to decide)") and on the For you to decide board, never dropped |

`coverage.custom_scripts` is `parsed` whenever there are scripts: each is read or kept whole. form-design writes each show rule on its question (`when` becomes the plan's conditions) and each required toggle as the question's `required_when`, the package's Require when conditions are met (issue 549). A toggle on a question that also has a show rule (the package holds one rule per question) or is always required, a calculation and a script not read are lines on the For you to decide board.

A printed rule with no script ("if under 18, a parent or guardian signs") is read from the words as before.

## What a PDF can never tell you (always raised as findings)

- **Single or multiple choice.** Every tick box is drawn the same. Lists are multi-select when the wording says so ("select all", "two or more of the following", "a minimum of 2"), otherwise single choice with a finding to confirm.
- **Where the data goes.** There is no connector; the Field Plan proposes staging fields from labels alone.
- **Totals on a flat PDF.** "(This is the total of all ...)" is flagged as a calculation candidate, not built as one. A fillable PDF's calculation script is read (above).
- **Implied reveals.** An answer box right under a tick box is conditional on that box, recorded with `"inferred": true`.

## Sanity checks before trusting the IR

Count from the source, not from the parser:

```bash
pdfinfo -struct-text form.pdf > struct.txt
grep -c '^ *Table (block)' struct.txt           # every table is a matrix, repeat group or content
pdftotext -layout form.pdf layout.txt
grep -E '_{3,}' layout.txt | grep -vE '^\s*_+\s*$' | wc -l   # inline blanks = text answers (+ Pre-population ones)
```

Tick boxes: count paragraphs whose first run is `""` with more text after it, **outside tables** (empty runs inside table cells are formatting, not boxes). For example, 191 boxes plus 6 synthesised Yes/No options give 197 IR options.

Exclusions (`exclude_pages`) are counted and reported in findings, never silently dropped.
