# Designing in claude.ai chat: few steps, and a reply that opens with the answer

## Few steps

A chat reply stops after a limited number of steps ("This response ended early"), and a long form can use them all before the canvas is drawn. Every command, file read or publish sent on its own is one step, so:

1. **The read in one command.** The source's read (a fillable PDF's read-back with its counts) and the look question come first, in one message. While that question is out, load the canvas tools: ToolSearch for the artifacts tools (the Design type), so nothing waits on them later. As soon as the look is answered (a brief has none to answer), the first command is the read: no org read and no library check before it, and no reader or planner run of its own.

   ```bash
   python3 scripts/first_pass.py _forms/<slug> --pdf <the upload> --read-confirmed "<their words, a fillable PDF only>"
   ```

   It runs form-migrate's pdf reader (with `--pdf <file>` when `ir.json` is not written yet), then its `plan_form.py`, and prints every line `plan_form.py` prints: follow each one, the `TITLES`, `REPEATS`, `DATES` and `MULTI` lines included. Another source: form-migrate (or brief mode) writes `ir.json`, then this without `--pdf`. A fillable PDF's read is confirmed first, as always: the script stops until it is. It never writes `plan.json`: you write it, in step 4.
2. **Read the spec guide, one command.** Open [spec.md](spec.md) only: the spec's lines and the calls that decide them, each linked to its full page. The full pages ([before-drawing.md](before-drawing.md), [decisions.md](decisions.md), [_shared/standards/plan-format.md](../_shared/standards/plan-format.md), [_shared/standards/plan-components-emails.md](../_shared/standards/plan-components-emails.md), [_shared/standards/form-type-rules.md](../_shared/standards/form-type-rules.md) and the design system README) are for a refused draw or an edge case the guide links, each with its own command, never two pages in one command and never the file a cut output was kept in ([_shared/standards/asking.md](../_shared/standards/asking.md), Reading the plugin's pages in chat). [drawing.md](drawing.md) is for a step that fails: a run prints every error, every publish call and the reply's opening by itself.
   With no brand named, the list of this account's artifacts is read in this step too ([before-drawing.md](before-drawing.md), step 6): the list only, no kit is opened before a yes.
3. **The source in one run:** `python3 scripts/source_brief.py _forms/<slug>/ir.json`. Nothing else is printed from `ir.json`, unless a script listed there looks like form logic.
4. **The shell, then the spec, then the sections.** A label you write passes the first time only from these lists:
   - a page's button: Continue, Submit, Save, Submit Form, Submit Application, Save Proposal, Apply Now, Learn More, Get Started or Start Step (Continue on an ordinary page, never Next);
   - the submit button: Submit, Submit Form, Submit Survey, Submit Application, Submit Registration, Submit Payment, Save, Save Proposal, Register, Apply Now or Update;
   - the confirmation message (optimised look): at least two paragraphs of four words or more, at least four sentences and 45 words, saying what happens next and giving a contact (a name, mailbox or phone, or a `[placeholder]` listed in `questions`).

   **The shell first, from real titles only:** as soon as the page and section titles are known (step 3 prints them), run `python3 scripts/spec_plan.py _forms/<slug> --spec - --shell` with the head lines and the page and section lines ([spec.md](spec.md), The commands). A plan that passes is drawn as a shell: the banner, the title, the pages, and each section's header and frame saying "Building this section...". Create the canvas from the Design type and publish its calls. **Then write the whole spec in one step**, never `plan.json` by hand: `spec_plan.py _forms/<slug> --spec - --published all --next` expands it into `plan.json` with every derived value, checks the whole plan and draws the first sections. No `--check` first: the run checks the whole plan before it draws, and any error stops it (step 5). A spec that leaves a piece out is refused with every missing piece named: fix them all and run it again. Then run the command the run's last line gives, `draw_plan.py _forms/<slug>/plan.json --mode chat --published all --next`, and publish its calls, again and again with no text between the batches, while the last line says "Publish these calls, then run --next"; stop when it says "All sections drawn". Each run draws the next 2 or 3 sections in full, top to bottom, and sends only the page board that changed. Nothing comes between a draw and its publish: no plan edit, rule page, field lookup or org read. The warnings and questions the draw prints are handled in the next redraw, once the canvas is up. The first draw is plain: no brand kit and no org style goes on it. The first canvas's reply asks one question, the one the run prints: "Apply your brand kit <name>?" when the one lookup found a kit, else the offer to build one from the website; once the org read has run, the org's own form style is offered in the same question. A kit on a yes goes on in a later draw ([Restyle with the kit, in one pass](#restyle-with-the-kit-in-one-pass)). One that is wanted and not ready, or not made yet, never holds the canvas: brand-kit runs as its own step after it ([before-drawing.md](before-drawing.md), step 6).
5. **Every error in one command.** A run lists them all and draws nothing until they are fixed, the first draw included. Put every fix in one list, and the same command applies it, checks again and draws. Add `--published all` when every call of the last draw went through (`--published 2` when only the first two did), so this draw sends only what changed since:

   ```bash
   python3 scripts/draw_plan.py _forms/<slug>/plan.json --mode chat --published all --edits - <<'EDITS'
   [{"at": "pages[0].sections[1].Header_Subtitle__c", "remove": true},
    {"at": "field[tfa_12].required", "set": true},
    {"at": "dropped", "append": {"source_id": "tfa_99", "reason": "A spam timer, not a question"}}]
   EDITS
   ```

   Paths count from 0: the error's "page 1, section 5" is `pages[0].sections[4]`. `field[tfa_12]` is the question placed from that source id, wherever it is. An edit of `plan.json` was refused: [_shared/standards/asking.md](../_shared/standards/asking.md), A refused write to a local file.
   A title or a frame that stops it: [A title or a frame that stops a run](#a-title-or-a-frame-that-stops-a-run), below.
6. **Then the component library.** Once "All sections drawn", the design notes and the assumptions, then the org work (the component library, reuse, a template of the same name, fields, picklists, mapping), with a redraw only for what the org changes. The org's component library is checked now (ftk-start, step 3), never a query of the org: found, its `org-components.json` gives the reuse (`org_components.py find`) and its `fields.json` the fields, with how long since its last refresh; none, its one offer, and the org is read only after a yes (that read is the library's pull, its fields only for Form Submission and the objects in `intake.objects`). A template of the same name is looked up in the library when it lists templates; until then build-template checks it at the yes to build. Once the org is read, with no brand kit chosen, the org's look is offered, never applied unasked (step 4's question); on a yes it goes on the next draw: org-catalog's `catalog.py look <catalog.json> --plan _forms/<slug>/plan.json --edits` prints its brand color and fonts (inherited: drawn, never saved) and the theme its templates wear as edits for the same `--edits` list (step 5), so the redraw looks like the org's own forms. The reuse questions, `intake.catalog` (the catalog's path) and the rest go in as `--edits` on the next draw, all in one list. A later chat that picks up a drawn plan without the pages of step 2 reads [chat-rules.md](chat-rules.md), the short sheet for editing it, before its first edit.
7. **Publish the calls the run printed**, one after another. `publish-batches.json` never has to be opened. A redraw prints only the files that changed since the last publish it was told went through: the design system files go once, and an unchanged board is never sent again. "Nothing changed" means no call. A new canvas, or one changed somewhere else, takes `--full`. Every file is a local one the run wrote: copy none from another artifact, the person's installed design system included, even when the bytes are identical, because a copy asks the person for permission and the reply stops there. The files are the design system's install, so skip that step of the Design type's instructions and compare nothing with the installed copy.
8. **A canvas that opens too small to see** (1%, a speck at the top left): read its `project/canvas.json` back and run `scripts/check_canvas.py` on it, which names the cause or says the places are not it ([canvas-too-small.md](canvas-too-small.md)).
9. **When the steps may run out, the spec comes first.** Write it before anything else that takes steps. A reply that has to stop ends with what is done and the one next step: "The plan is written. Say continue and I'll draw the canvas."

## What the person sees

claude.ai shows a line written between two steps as the reply's heading, so a working note ("Now upload the banner photo to the canvas.") becomes the first thing the partner reads.

- **Write nothing between steps.** No "Now I'll", no "Next", no progress line, before, between or after the tool calls. When a step takes long, it still needs no line. A decision made on the way ("Description__c shows only on the stages overview, so the intro goes into Details__c, above the first section") is a working note too, never a line of the reply: what it changed for their form is one of the assumptions under the draft, in plain words. The one exception is the line that says what was refused.
- **The reply starts with its own first sentence, the result:** "The <form> design is ready to review on its canvas." The run prints it for you.
- **Never name the workings** in anything the person reads, a command's or a file's own description included: no skill (the form design, migration, catalog and build skills have names the person never needs), no script, adapter, batch, gap list, plan key or plugin folder. Say what it means for them: "the questions I still need answered", "your form's questions".
- A step's description, when the tool asks for one, is plain too: "Drawing your form", "Publishing the canvas".
- **Every count and setting you state is the run's own.** The run prints the facts line for each form ("2 page(s); the source asks 27 question(s): 25 on the form, 2 dropped; ...; Save Progress on"): the number of questions, pages and new fields, and whether Save Progress is on, are said from that line or from `plan.json` read now, never from memory. A change you tell the person you made (an option added, a question moved) is made first, with `--edits`, and said only once the run has applied it.
- **Keep the reply short:** the result, then the summary and the assumptions in a few lines, then the one question the run prints. No walk through the form section by section.
- **The reply ends with the canvas link and what chat does not do yet, never a file** (below).
- **Name only what this form uses.** The org's other Form Templates, components and fields (other forms, test records, earlier drafts) are never listed to the person; name one only when the plan reuses it or a question offers it.

## The files stay in the canvas

A chat's working folder is emptied between chats, so the run keeps the plan and a copy of this org's settings inside the canvas: `project/plan.json` (one `project/plan-<slug>.json` for each form on a canvas of several) and `project/ftk-settings.json`, in its last publish call beside `canvas.json`. The next chat starts from the canvas link alone.

- **Name no file at the end.** The reply ends with the canvas link and what chat does not do yet. No `plan.json`, `field-audit.csv` or `flow-tool-kit.json` is named, listed or offered, and nothing is suggested for a claude.ai Project.
- **Files only when the person asks** ("send me the files", "give me the JSON"), in the same message as the design or later: then write them to the outputs and offer them, as they are.
- **After a build writes the form's Ids into the plan**, put it back in the canvas before the reply, or the next chat builds a second form: `python3 scripts/canvas_state.py write _forms/<slug>/plan.json`, then the one publish call it prints, with no line to the person around it.
- The canvas may be shared with a client: the settings copy holds the org's Id, name, edition, audiences, brand kit link and platforms, and this account's design system links, never the org's alias, its connector name, its catalog file or its picture names.

## Restyle with the kit, in one pass

When a brand kit arrives after the form was drawn (made as its own step after the first canvas, or a pick in it changes), the canvas is restyled once, with nothing asked on the way (which org it is built in waits for the build):

1. **Read the kit with its pictures:** `kit_artifact.py read <file> --images <folder>` in the brand-kit skill's folder, so the logo and banner are here.
2. **Take every key it gives:** `brandkit.py plan-style _brand/<slug>/brand-kit.json --plan-dir _forms/<slug>` prints `style`, `assets`, `images` and `brand_board`. Put all of them in the plan in one `--edits` list, with `intake.brand`'s `answer` and `yes`.
3. **Draw once:** `draw_plan.py ... --mode chat --edits -`, and publish to the same canvas. The run stops with a plain message when the kit has a logo or a banner and the plan shows none: read the pictures (step 1) and run plan-style again; never draw the kit without them.

## A canvas link in a new chat

The person pastes a canvas link, or names a canvas, and asks for a change or the build:

1. **Read its `project/ftk-settings.json` and `project/plan.json` by their paths, in one step**, and save each exactly as it came into `_canvas/`, one file for each read. A canvas of several forms has no `project/plan.json`: the run names the `plan-<slug>.json` files to read.
2. **`python3 scripts/canvas_state.py read _canvas`** writes `_forms/<slug>/plan.json` and `flow-tool-kit.json`, after checking each plan against the digest the canvas holds for it. Exit 3: read the files it names, save them, and run it again. Exit 1: a file was not saved as it came; read it again by its path. Exit 2: a canvas drawn before it kept its plan. Tell the person that in plain words and offer to draw the form again from what the canvas shows or from the original, never guess the questions. Exit 4: a plan the person attached differs from the canvas's; ask which to keep in one line (the canvas's: run it again with `--use-canvas`).
3. **A `flow-tool-kit.json` the person attached, or their claude.ai Project holds, is still read**: the run merges it org by org, the newer answers winning (`answered_on`), and prints which it used. Say that in one line when it chose. The connector is never in the canvas: with more than one Salesforce connector on, ask which, as in any chat ([_shared/standards/org-connector.md](../_shared/standards/org-connector.md)).
4. **Open the reply with the line it prints** ("Your Volunteer Application form, last drawn 2026-12-02, for Riverside Community Garden."), naming no file, then do what was asked: `draw_plan.py` on the restored plan publishes to the same canvas (`canvas_url` is in the plan). Reading a canvas never writes to it.

## A title or a frame that stops a run

**When a run stops on a title or a frame, the person gets a choice, never the error.** Fix what the source settles and say it among the assumptions; ask the rest in one line each, in these words:

- **A block outside its box** ("fall outside the frame"): move its questions into the box, and say "Your form has *License number* inside the *Driving* box, so I put it back inside; it still shows only after Yes. If you meant it to stand on its own under the box, tell me and I'll leave it there." On that answer, or when the source prints it outside, write their reason in the section's `outside_frame`.
- **A number written twice**: take the badge off, and say "Your form prints *1* in a badge beside *Section 1: Driving*, so the title is *Section 1: Driving*. If you want both numbers, tell me." On that answer write their reason in `title_number`.
- **A number that may be a badge** ("may have its number twice"), when the source does not settle it: ask "Is the first *1* in *1 Section 1 Review* part of the title, or a badge beside it?" Part of the title: `title_number`, with their words. A badge: the title without it. A photo or a screenshot is never asked about: look, and list what it does not show as an unknown with the draft.
- **A parent's or guardian's own section under a box** is right as it is. Nothing is asked.
