---
name: form-migrate
description: Reads an existing form into a reviewable field plan for a Flow Tool Kit (FTK) Form Template: FormAssembly, a PDF or Word form, a screenshot or photo of a paper form, a web form, Google Forms, Microsoft Forms, Jotform, Typeform, a spreadsheet of questions or an existing Form Template. The step after ftk-start for "convert this form"; run ftk-start first if it has not run yet. Load it before any text.
---

# Form Migrate

This skill answers one question about a form: **what does it actually do?** It reads whatever the source gives up, normalizes it into one `ir.json`, and turns that into files a person can review: a mappings file, the questions only they can answer, and a discovery report. Designing the rebuild, building it and converting submissions belong to other skills (see The relay in references/conversion-rules.md).

**Bring us whatever form you have.** FormAssembly and PDF forms get the deepest read (FormAssembly is the only source that also carries its Salesforce mapping). A brief for a form that does not exist yet works the same way. So do a Word document, a custom web form by its address, any other form builder, screenshots or phone photos of a paper form, and a spreadsheet listing the questions. When no reader fits, Claude reads the form itself and writes down every question faithfully, marking what it cannot see as unknown; the draft then takes a recommendation for whatever is missing and lists it as an assumption. No source is turned away for lack of an adapter.

**In chat, a form's first canvas runs on ftk-start's fast path** (its references/first-canvas.md), which carries this skill's PDF and FormAssembly commands: this page and its references are read after the first canvas, or when a read needs them (a Chrome read, a source with no script).

It is usually run by **ftk-start**, which asks the one question a source form needs (its look) and takes the setup defaults. Nothing reads the org before the form's first canvas. It can also be run on its own.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/asking.md](../../shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

| Surface | What works |
|---|---|
| claude.ai chat, code execution off | Claude reads the source (a page, a PDF, a document, screenshots or photos) and lists every question, choice, rule and formula for correction, then writes `capture.json` and a mappings table in the reply. Follow [references/chat-extraction.md](references/chat-extraction.md) |
| claude.ai chat, code execution on | Everything below except the Salesforce CLI. A form's link is where the conversion starts. A public FormAssembly form is fetched first by the chat's own code: `capture_public.py` on its form id, read only, which writes `ir.json` with its custom scripts' code; when the code cannot reach `tfaforms.com`, read it in Chrome and say so in one line after the read line. Any other link is opened in Claude in Chrome, checked first (off: say how to turn it on in the first reply, beside the look question when the look is not said), never fetched or given to a capture script as a link, and never a request to download, save or attach the page. The page is read in Claude in Chrome, read only and with nothing written to it, into a file the scripts run on, or for FormAssembly into `capture.json`; a part Chrome withholds is named in one line ([references/chat-extraction.md](references/chat-extraction.md), Reading a link in Claude in Chrome); the only fallback is a pasted copy of the questions and choices ([../../shared/standards/asking.md](../../shared/standards/asking.md), A form link in chat). Read the org through a Salesforce connector and save its describe to a file |
| Claude Code, local or on the web | Everything, including reading the org and an existing Form Template through the Salesforce CLI (`sf`) |

Say which runtime you are in when it limits the result (for example, "no org connected, so every Form Submission field is marked verify").

## Before you start

1. **Read the project config.** ftk-start writes `flow-tool-kit.json` at the project root, one entry per org keyed by its org Id (in chat, a design canvas the person links carries it, read by form-design's `canvas_state.py read`; also look in the files attached to the conversation or the claude.ai Project, where the newer answers win). Take the org's **edition** (`paid` or `free`) and its platforms from it, and never ask those again. The scripts read it themselves; `--edition` overrides it. If the edition is missing, take paid (`--edition paid`) and list it as an assumption under the draft.
2. **Know which org you can read.** In order of trust: the org through the Salesforce CLI, a describe of Form Submission saved from a Salesforce connector, retrieved metadata in `force-app`, or nothing. With nothing, the plan uses the packaged field list shipped with this skill and marks every row **Verify In Org**. The plan is still complete; the names are checked when an org is connected.

## Sources, files, running it and where each question is built

**In chat, a PDF after the look answer:** form-design's `first_pass.py --pdf <the upload>` is the first command (the read; chat then writes the short spec); it runs the pdf reader and `plan_form.py` itself (no connector describe: rows stay verify until the org work after the first canvas), so no page of this skill is read before it.

**In chat, a public FormAssembly link:** `python3 -I scripts/capture_public.py <form id> _forms/formassembly-<form id> "<form name>"` fetches and reads it once, read only; after the look answer, form-design's `first_pass.py _forms/formassembly-<form id>` is the next command. No other page of this skill is read for it, and the link is not opened again after the read. On a STOP line: run the Chrome read it prints, then its `--chrome` command prints the read line; the could-not-fetch note comes after the read line. Never edit a read file to pass a check; a STOP is one plain line, the paste or allowed-domain route offered; never mention a bug.

To pick the source's reader, run the readers and the planner, and place each question, read [references/sources-and-running.md](references/sources-and-running.md) (Pick a source, Where files go, Running it, Reading the org, Where each question is built: the mapping preference).

## The one thing that matters most

**An empty list has three incompatible meanings.** `"conditions": []` means the platform has no conditional logic, or the form was read and has none, or nobody looked. Identical JSON, opposite consequences.

So every source declares, per aspect (structure, fields, options, validation, conditions, connector, images, custom scripts), **how it knows what it claims**:

| State | Meaning |
|---|---|
| `parsed` | read by a parser from a machine-readable source |
| `hand_authored` | transcribed by a person, or by Claude reading the page or PDF |
| `none_exist` | the source has no such thing (a Google Form's connector) |
| `not_captured` | it exists and was not read: a known gap |
| `unknown` | nobody said; treated as `not_captured` and reported |

The checks skip whatever was not captured and say so, and an absent mapping counts as "not saved today" only when a connector was actually read. Never declare `none_exist` to make output look clean: a form that posts to an endpoint nobody has read is `not_captured`.

## Show what you extracted, then confirm

Before any plan, show the person what was read, in a few lines, for correction. Do not ask them for what the source already says. **A fillable PDF's read is the one that is asked and waited for;** every other source's read is shown and the work goes on, with whatever is missing taken as its recommendation and listed under the draft as an assumption ([../../shared/standards/asking.md](../../shared/standards/asking.md), Draft first).

**For a fillable PDF this is a stop on every surface, claude.ai chat too.** The reply that follows the read shows the counts, before any catalog, plan, field list or canvas. When the look is not said, the counts are a statement, the look question is the message's one question, and its answer confirms the read ("If a count is off, say which with your answer."); the look already said, the counts are asked: "Is that right?". One reply answers it, and nothing is asked again. "Go with your recommendations" answers the questions it was sent for: it never confirms a read the person has not been shown. `plan_form.py` prints the counts as its READ line and, for a fillable PDF, stops with a STOP line (exit 0: a wait, never a failure) until it is given the person's answer (`--read-confirmed "<their words>"`). Never pass your own words there.

**A PDF is checked for fillable boxes first**, before any other read, with `python3 scripts/pdf_text.py --check form.pdf` as its own command ([references/sources/pdf.md](references/sources/pdf.md)). Say its line: a flat PDF "has no fillable boxes"; a fillable one's confirmation leads with its field count and split (text, choices, signatures, required). A fillable PDF without pypdf stops there: offer `pip install pypdf`, beside the look question when the look is not said, and end the turn, and design nothing from the printed text unless the person declines.

Another source, shown for correction:

> Your form has 3 pages and 24 questions. Page 2 shows the fiscal sponsor questions only when "Registered nonprofit?" is No. The total on page 3 is a formula (amount times quantity). I could not see the connector, so where answers are saved is unknown. Tell me if any of that is wrong.

A fillable PDF, the look not said, one message:

> Your PDF has 2 pages and 43 fillable fields (26 text, 15 choices, 2 signatures; 7 required).
>
> Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?
>
> A. Look like your original (recommended)
> B. Optimised for Flow Tool Kit
> Additional information (optional): ...
>
> If a count is off, say which with your answer.

Questions follow [../../shared/standards/asking.md](../../shared/standards/asking.md): multiple choice, and only what blocks the build. questions.md's items are never a round: each is taken as its recommendation and listed under the draft. Every count in that message comes from the source, taken independently of the parser (each reference lists its counting commands), and every gap is named with its coverage state.

## Reviewing the plan

The reviewer edits `mappings.csv` or `mappings.json` (first three columns: Decision, Your Field Name, Your Notes), or a review page published as an artifact when the session can publish one; then run `plan_form.py` again and the edits come back, keyed by field id. Blank means not reviewed, never accepted. Details: [references/mapping-review.md](references/mapping-review.md).

## Rules that govern the conversion, and the relay

Before planning any conversion and before handing over to new-mapping-flow (load `flow-tool-kit:new-mapping-flow` with the Skill tool; in chat, read its SKILL.md), read [references/conversion-rules.md](references/conversion-rules.md) (Rules that govern the conversion, The relay).

A source question with no field, or a choice the field lacks, is planned as an extension of the org, after the meaning check, never dropped, never moved to values that differ and never a question of its own: [../../shared/standards/extending-the-org.md](../../shared/standards/extending-the-org.md).

## Common mistakes

| Mistake | Instead |
|---|---|
| Asking how many pages or rules the form has | Read them and show them for correction |
| Drawing the canvas with the read never shown | Show the counts first; a fillable PDF's are confirmed (by the look's answer, else "Is that right?") and waited for, in chat too |
| Asking the read and the look as two questions | The counts as a statement, the look the one question; its answer confirms the read |
| A "signed paper form received" box because staff key the form in | The source signs, so plan the built-in signature ([../../shared/standards/form-type-rules.md](../../shared/standards/form-type-rules.md), Always rules) |
| A guardian writing the applicant's signature or consent fields | The guardian is Contact 2, with signature and consent fields of their own |
| An emergency contact on generic slots, or references as numbered fields | Each source section is matched to the common sections first (`formmigrate/commonsections.py`, the design system's `patterns/`): the emergency contact is Contact 2, references are one Repeater's row; the source keeps its questions, wording and order |
| An under-18 rule on a birthdate and a fixed date, or a new "Are you under 18?" question | Age (Calculated) less than 18 |
| Declaring `none_exist` for something nobody read | `not_captured`, named in the confirmation |
| Asking the edition again when the project config has it | Read `flow-tool-kit.json` |
| Treating names from the shipped list as checked | Rows stay Verify In Org until an org is read |
| A custom LWC where a formula would do | Lowest rung first; explain why a rung does not fit before climbing |
| Treating a blank row in the mappings file as accepted | Blank means not reviewed |
| A new field because a packaged picklist lacks values | Add the values in this org, when the field otherwise fits |
| Asking to create or deploy new fields, or writing a field file, from here | Name each new field in the plan (`new_field: true`) and ask for nothing: build-template makes the one ask, with the permission set, from the finished plan, and only its `newfields.py` writes field files and the permission set. Load `flow-tool-kit:build-template` with the Skill tool for that step (in chat, read its SKILL.md). Never hand-write a `.field-meta.xml` |
