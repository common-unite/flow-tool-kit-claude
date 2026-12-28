---
name: form-migrate
description: Reads an existing form into a field plan for a Flow Tool Kit (FTK) Form Template in Salesforce, from FormAssembly, a PDF or Word form, a screenshot or photo of a paper form, a web form, Google Forms, Microsoft Forms, Jotform, Typeform, a spreadsheet of questions or an existing Form Template. Use for "convert this form"; run ftk-start first if it has not run yet.
---

# Form Migrate

This skill answers one question about a form: **what does it actually do?** It reads whatever the source gives up into one `ir.json`, and turns that into files a person can review: a mappings file, the questions only they can answer, and a discovery report. Designing the rebuild, building it and converting submissions belong to other skills.

**Bring us whatever form you have.** FormAssembly and PDF forms get the deepest read, and FormAssembly is the only outside source that also carries its Salesforce mapping. When no reader fits, Claude reads the form itself, writes down every question faithfully and marks what it cannot see as unknown: no source is turned away for lack of an adapter.

**In chat, a form's first canvas runs on ftk-start's fast path** (ftk-start's `references/first-canvas.md`), which carries this skill's PDF and FormAssembly commands: this page and its references are read after the first canvas, or when a read needs them (a Chrome read, a source with no script).

It is usually run by **ftk-start**, which asks the one question a source form needs (its look) and takes the setup defaults. It can also be run on its own.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

- **Nothing reads the org before the form's first canvas.**
- **Read the source, then show it.** Every read is shown and the work goes on, a fillable PDF's too, with whatever is missing taken as its recommendation and listed under the draft as an assumption ([asking.md](../../shared/standards/asking.md), Draft first). What the source already says is not asked.
- **A form's link is read only:** nothing is typed, clicked or sent on it.
- **What was not read is said to be not read.** Never edit a read file to pass a check, and never declare `none_exist` to make output look clean.
- **Nothing is dropped.** A source question with no field, or a choice the field lacks, is planned as an extension of the org, after the meaning check, never dropped, never moved to values that differ and never a question of its own ([extending-the-org.md](../../shared/standards/extending-the-org.md)).
- **No field is created from here.** Name each new field in the plan (`new_field: true`) and ask for nothing: build-template makes the one ask, with the permission set, from the finished plan. Never hand-write a `.field-meta.xml`.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | What works |
|---|---|
| claude.ai chat, code execution off | Claude reads the source (a page, a PDF, a document, screenshots or photos), lists every question, choice, rule and formula for correction, then writes `capture.json` and a mappings table in the reply: [references/chat-extraction.md](references/chat-extraction.md) |
| claude.ai chat, code execution on | Everything below except the Salesforce CLI. A form's link is where the conversion starts: Links in chat, below. Read the org through a Salesforce connector and save its describe to a file |
| Claude Code, local or on the web | Everything, including reading the org and an existing Form Template through the Salesforce CLI (`sf`) |

**Links in chat.**

- A public FormAssembly form is fetched first by the chat's own code; when the code cannot reach `tfaforms.com`, read it in Chrome and say so in one line after the read line.
- Any other link is opened in Claude in Chrome, checked first (off: say how to turn it on in the first reply, beside the look question when the look is not said), never fetched or given to a capture script as a link, never a request to download, save or attach the page: [references/chat-extraction.md](references/chat-extraction.md), Reading a link in Claude in Chrome.

Say which runtime you are in when it limits the result ("no org connected, so every Form Submission field is marked verify").

## The run

### 1. Read the project config

ftk-start writes `flow-tool-kit.json` at the project root, one entry per org. In chat, a design canvas the person links carries it (form-design's `canvas_state.py read`), or a file attached to the conversation or the claude.ai Project. Take the org's **edition** (`paid` or `free`) and its platforms from it. The scripts read it themselves; `--edition` overrides it. If the edition is missing, take paid (`--edition paid`) and list it as an assumption under the draft.

### 2. Read the source

Pick the source's reader, and read its own reference before collecting inputs: [references/sources-and-running.md](references/sources-and-running.md), Pick a source.

- **In chat, a PDF after the look answer:** form-design's `first_pass.py --pdf <the upload>` is the first command (the read; chat then writes the short spec); it runs the pdf reader and `plan_form.py` itself, so no page of this skill is read before it.
- **A PDF is checked for fillable boxes first**, before any other read, with `python3 scripts/pdf_text.py --check form.pdf` as its own command. Say its line, and do what [references/sources/pdf.md](references/sources/pdf.md) gives for it. A fillable PDF without pypdf stops there: offer `pip install pypdf`, beside the look question when the look is not said, and end the turn, and design nothing from the printed text unless the person declines.

**In chat, a public FormAssembly link:** `python3 -I scripts/capture_public.py <form id> _forms/formassembly-<form id> "<form name>"` fetches and reads it once, read only; after the look answer, form-design's `first_pass.py _forms/formassembly-<form id>` is the next command. No other page of this skill is read for it, and the link is not opened again after the read.

On a STOP line: run the Chrome read it prints, then its `--chrome` command prints the read line; the could-not-fetch note comes after the read line. A STOP there is one plain line, the paste or allowed-domain route offered; never mention a bug.

### 3. Say how each part is known

**An empty list has three incompatible meanings.** `"conditions": []` means the platform has no conditional logic, or the form was read and has none, or nobody looked. So every source declares, for its structure, fields, options, validation, conditions, connector, images and custom scripts, how it knows what it claims:

| State | Meaning |
|---|---|
| `parsed` | read by a parser from a machine-readable source |
| `hand_authored` | transcribed by a person, or by Claude reading the page or PDF |
| `none_exist` | the source has no such thing (a Google Form's connector) |
| `not_captured` | it exists and was not read: a known gap |
| `unknown` | nobody said; treated as `not_captured` and reported |

The checks skip whatever was not captured and say so. An absent mapping counts as "not saved today" only when a connector was actually read: a form that posts to an endpoint nobody has read is `not_captured`.

### 4. Show what you extracted

Before any plan, in a few lines, for correction. Every count comes from the source, taken independently of the parser (each reference lists its counting commands), and every gap is named with its coverage state.

**A fillable PDF's read is never a question of its own, on any surface.**

- **The look is not said:** the counts are a statement, the look question is the message's one question, and the turn ends there.
- **The look is said:** nothing is asked, `plan_form.py` runs with `--look <original|optimised>`, and the first canvas is the check of the read, whose reply says the counts.
- **The read itself is unsure of one specific thing:** the script prints that question and a STOP line (exit 0: a wait, never a failure) until `--read-confirmed "<their words>"` carries the answer. Never pass your own words there.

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

Questions follow [asking.md](../../shared/standards/asking.md): multiple choice, and only what blocks the build. questions.md's items are never a round: each is taken as its recommendation and listed under the draft.

### 5. Plan, and place each question

Run the planner and place each question: [references/sources-and-running.md](references/sources-and-running.md) (Where files go, Running it, Reading the org, Where each question is built).

**Know which org you can read,** in order of trust: the org through the Salesforce CLI, a describe of Form Submission saved from a Salesforce connector, retrieved metadata in `force-app`, or nothing. With nothing, the plan uses the packaged field list shipped with this skill and marks every row **Verify In Org**: it is still complete, and the names are checked when an org is connected.

### 6. The reviewer's edits

The reviewer edits `mappings.csv` or `mappings.json`, or a review page published as an artifact when the session can publish one; then run `plan_form.py` again and the edits come back. Blank means not reviewed, never accepted: [references/mapping-review.md](references/mapping-review.md).

### 7. Hand over

Before planning any conversion and before handing over to new-mapping-flow (load `flow-tool-kit:new-mapping-flow` with the Skill tool; in chat, read its SKILL.md), read [references/conversion-rules.md](references/conversion-rules.md) (Rules that govern the conversion, The relay). New fields go to build-template (load `flow-tool-kit:build-template` with the Skill tool; in chat, read its SKILL.md): only its `newfields.py` writes field files and the permission set.

A run went wrong, or the person corrects a step: [references/common-mistakes.md](references/common-mistakes.md). A platform that will be read again and again needs an adapter: [references/source-adapter-contract.md](references/source-adapter-contract.md).
