---
name: form-design
description: Designs a Flow Tool Kit (FTK) form before it is built: plan.json and a review canvas in the FlowToolKit Forms design system. Use for "mock up the registration form before we build anything", "what would this application look like", a design review, or a review that changes a design to redraw. For a new form, run ftk-start first if it has not run yet. Load it before any text.
---

# Form Design

Turns what a source form asks (form-migrate's `ir.json`, or brief mode's) and what the person needs into two things that always agree:

1. **`plan.json`**, the design as data: pages, sections, components, every field with its control, widths, copy and Salesforce target, the template settings and the emails. build-template builds from it without interpretation. Format: [plan-format.md](../../shared/standards/plan-format.md), the contract every reading skill shares.
2. **One review canvas**, a Design artifact drawn with the real FlowToolKit Forms components: an artboard per page and state, the confirmation messages, the emails and a field audit. Plus `field-audit.csv` beside the plan for the admin.

**Requirement: the Design feature on the person's claude.ai account.** Whatever Claude plan they are on, the review canvas is a Design artifact, so the person needs Design turned on for their claude.ai account (in an organization, an admin may have to enable it) to see the design and comment on it. Without it the build still runs from `plan.json`, but there is no visual canvas review, only the plain fallback page described under Where it runs. Say it before drawing.

**Check that this session can publish the canvas, before drawing.** It can when it has a tool that creates artifacts (the Artifact tool, or chat's own) and the types it lists include Design. A tool that only syncs design systems is not it.

- It has both: draw, then publish. Never decide beforehand that publishing will not work. When a publish is refused, give the refusal in its own words, then hand over `design/review.html`.
- It has not: say why in one line before drawing, with the real reason, and say where the canvas works. "This session has no artifact tool, so I can't publish the Design canvas; you'll get the review page as a file. The canvas works in claude.ai chat, or in Claude Code signed in to claude.ai." Or: "The Design type is turned off for your account, so you'll get the review page as a file. An admin can turn it on."
- Never offer what the session cannot do: no "I can publish it if you want" without the tool.

The plan is the source of truth and the canvas is drawn from it by `scripts/draw_plan.py`. A change goes into the plan and the canvas is redrawn; nobody edits the drawing by hand, so the build never ships something the review did not see.

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([asking.md](../../shared/standards/asking.md), Changes in the org).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([asking.md](../../shared/standards/asking.md), Which surface this is).

**In claude.ai chat, a form's first canvas runs on ftk-start's fast path** (its references/first-canvas.md); after it, **read [references/chat.md](references/chat.md) first:** a chat reply has a limited number of steps, and a line written between two steps becomes the reply's heading. Publish only the local files the run wrote: no copy from another artifact, the person's installed design system included, because a copy asks the person for permission and the reply stops there. Skip the Design type's step that copies the design system: the run's files are that install.

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

| Runtime | What works |
|---|---|
| claude.ai chat (code execution on) | Everything: write the compact spec, which `spec_plan.py` expands into the plan and draws (`--mode chat`), publish the canvas in calls of 16 files (the run puts the design system files and every image in the batches: no upload, no copy by hand). Give the person the canvas link: it carries the plan and this org's settings to the next chat ([references/chat.md](references/chat.md), The files stay in the canvas). Files only when they ask. Then say the case that fits in What chat builds ([org-connector.md](../../shared/standards/org-connector.md)) and nothing wider: the build goes on in this chat, after a yes that names the org. No render check (no browser): look at the canvas yourself before saying it is done |
| Claude Code, local or on the web | Everything, plus the headless render check (`check_render.cjs`) and server-side copying of the design system (`--mode code`) |

Without the Design type (some organizations turn it off) the run still writes `plan.json`, `field-audit.csv` and `design/review.html`, one self-contained page with the same components. That page is a fallback: it has passed a headless render in Claude Code, but it has not been tried as a published artifact in chat yet. Tell the person that when you hand it over.

## Before drawing

In Claude Code, before drawing anything (the project config, the catalog, the source, the design system, the rules, the brand and the gaps taken as recommendations), read [references/before-drawing.md](references/before-drawing.md) (Before drawing). In chat that page is not read before the first canvas: chat reads ftk-start's fast path and [references/spec.md](references/spec.md) on the way, and the run applies the rest. **In chat, the read comes first, then the spec guide, then the spec:** `scripts/first_pass.py _forms/<slug> --pdf <the upload>`, the first command after the look answer, runs form-migrate's reader and plan_form.py in one command, before any org read (a fillable PDF's read is still confirmed first). Then read [references/spec.md](references/spec.md) (one page, not the rule pages) and the source in one run; draw the shell from the page and section titles (`spec_plan.py --shell`); then write the whole compact spec, which `scripts/spec_plan.py` expands into `plan.json` (every derived value, a missing piece refused by name) and draws with `--next`, 2 or 3 sections a run, with no text between the publishes, until "All sections drawn". The reply is short: the summary and the assumptions in a few lines. Every draw stops on a plan error, the first included. Then the design notes and assumptions, then the org work: the org's component library first (ftk-start, step 3), never a query of the org before a yes. [references/chat.md](references/chat.md), Few steps. `scripts/starter_plan.py` alone is never the plan's author: in chat the plan comes from the spec, in Claude Code from the rule pages.

A question gets a new field only when nothing packaged holds it: a packaged named field first, then a packaged generic slot ([references/decisions.md](references/decisions.md), item 3). `draw_plan.py` moves every `new_field` question on Form Submission to the first that fits and joins separate check boxes of one question into one multi-select. The reply names how many new fields it leaves. Before a question gets a new field, run the meaning check (`python3 ../../shared/lib/fieldmeaning.py <catalog.json> --plan _forms/<slug>/plan.json`) and use the field that already means the same, and say which and why. A new field's question records each candidate ruled out in `meaning_check`. A missing choice is added to the field (`add_values`), never swapped for another, and "the package lacks X" is never the end of a reply: [extending-the-org.md](../../shared/standards/extending-the-org.md). None of it is asked: decide, draw it, and say it in one line of the assumptions.

## Decisions, in the order they constrain each other

In Claude Code, while deciding the form type, layout, components and copy, read [references/decisions.md](references/decisions.md) (Decisions, in the order they constrain each other). In chat the spec run makes these decisions for the first canvas; read the page only for a refused draw that names it, or a change the person asks for that it decides.

## Drawing the canvas

```bash
python3 scripts/draw_plan.py _forms/<slug>/plan.json [more plans] [--mode chat] [--edits FILE|-]
```

It normalizes each plan (counted times, the row's settings, Continue buttons, section spacing, Style Editor tokens, rich text scaled to the Text size), checks it (including the colours' contrast and every control and prop against the kit's `index.d.ts`), and only then draws. Every error is listed at once and names its fix: correct them all in one run (`--edits -` takes the fixes as JSON, applies them, rechecks and draws), never one run per error, and never a `--check` before a run. An edit of `plan.json` was refused: [../../shared/standards/asking.md](../../shared/standards/asking.md), A refused write to a local file. What the canvas shows and why, the checks, and output and publishing: [references/drawing.md](references/drawing.md).

Start the canvas from the **Design** artifact type (the type's own instructions arrive with the create result), then publish the batches the run wrote. The canvas carries the design system files itself: it never waits for a design system install. The canvas folder lives in the project beside `plan.json` (`_forms/<slug>/design/`), never in a temporary folder: anything a person reviews is a file in their project plus the canvas.

## Tell the partner what changed and what was assumed

When you show the first draft of a form with a source, open with "Here's what I changed from your original and why": every `changes_from_source` entry in one plain line each, changes the online form forces included. With `source_fidelity` `original` (the answer when the person says look like the original) only those forced changes appear; Flow Tool Kit design changes only when the partner chose optimised. Nothing changed: say the draft follows the original as it is. A certification statement or signature the source lacks and the person did not ask for is never drawn, in either look: when the run prints "Do you want to add a certification statement and signature?", it is a closing ask like any other, and only the person's answer becomes the plan's status (references/drawing.md, Suggestions).

Then the assumptions: every gap taken as its recommendation, one line each (`../../shared/standards/asking.md`, Draft first). The look of a source form is not among them: it was asked before drawing. **Whose look the form has is:** say the line the run prints, as it is, under the assumptions. A question about a brand kit, or the offer to make one, is one of the run's closing lines: say it where they put it, the one ask last before the canvas link (or a statement), never after the link and never a second ask. It blocks nothing, and a kit goes on the form only on a yes that names it. Then only what blocks the build, when something does, each with its recommendation already drawn. A matched section is drawn with `asked` `{question, recommended, answer: ""}`: the run warns, and build-template refuses it until the person answers.

## Look at it before saying it is done

In Claude Code, run `node scripts/check_render.cjs _forms/<slug>/design --write-heights`, open every screenshot it writes under `design/render/`, and fix what you see before publishing. In chat, open the published canvas and look at every artboard, **once, at the end of a round of changes**: after the round's last publish, before the reply says it is done, never after each publish in between (the run checks every draw by itself). Check at least: every section full width and none nested; the banner as the template header with no page header repeating the title; card and option labels visible; Yes or No, never TRUE or FALSE; no field names or internal notes in respondent copy; frames fitting their content; utility icons only; every button bar inside its artboard. A canvas that opens too small to see (1%, a speck): `scripts/check_canvas.py` on its `canvas.json`, read back from the canvas, names the cause or says the places are not it ([references/canvas-too-small.md](references/canvas-too-small.md)).

## During the review

Change `plan.json`, run `draw_plan.py` again (with `--published all` once the last draw's calls all went through) and publish the calls it prints: only the files that changed since, never the design system again. Record each decision and its reason in the plan's `decisions`. Comments pinned on the canvas are the review: read every open one, apply each to the plan, then the canvas; read the artifact again right before publishing (a pinned comment makes a new version); resolve what you applied, and name every form a change touches when a shared block changes. A request for a page's heading in plain words ("can we switch out the header", "add a page title and numbering here") is the Stacked page header filled by merge fields: `planrules.header_edits(plan, request, page)` gives the `--edits` (one page, or every page with `page_headings` kept), never a title typed into one page or a "Page n of m" title. When a comment states a general preference, propose it as a house rule. **On a form that is built (`build.template_id`), change only what was asked and what that forces;** offer anything else. Only the plan and the canvas change: ask once whether to rebuild the draft; on a yes, in a later message, hand the plan to build-template (load `flow-tool-kit:build-template` with the Skill tool; in chat, read its SKILL.md), which rebuilds it.

**form-design never builds.** It never runs `buildtemplate.py`, and never writes a template, page, section or component in the org. Every build and rebuild goes through build-template, loaded as a skill, so its checks run.

## Done when

- `draw_plan.py` runs clean and `--check` passes: every page described, every section titled or deliberately headerless, every rule labelled, every catalog match answered, every new or extended component's shape recommended, asked and recorded.
- Every source field is in the plan, or in `dropped` with its reason, and nothing a person sees is dropped ([spec.md](references/spec.md)); the plan has no more show/hide rules than the source; every required flag is the source's, or the person confirmed the change in `required_change`, and each Address row is required exactly when one of its parts is (Flow Tool Kit enforces the row's flag on every part).
- Every field has a target, a placement reason, a control with its stored variant name, widths at three sizes and a status; gaps are listed in `gaps`, not drawn as if they work.
- The canvas and the plan agree, the canvas has been looked at, and the person has the canvas link, which carries the plan and the org's settings to a later chat. In Claude Code `plan.json` and `field-audit.csv` are in the project folder too; in chat, files only when they ask.
- Flow Sections and custom LWCs are named for build-flow-section and build-custom-lwc; the next step is build-template (load `flow-tool-kit:build-template` with the Skill tool; in chat, read its SKILL.md).

## Common mistakes

| Mistake | Instead |
|---|---|
| Splitting a one-page form into several pages when the partner wants the original look | Keep the page count under `source_fidelity` `original`; offer a change as a question. Optimised follows the house structure |
| Under the original look: separate Street, City and ZIP questions; a member table drawn as Repeater cards; rows regrouped by the house width rules; "(optional)" moved out of a label; subtitles or a Household name question the source does not have | The Address component always (the one exception); a Table section for a source table; the source's rows (`source_row`); the source's label words; nothing added, a needed value derived in the conversion |
| Reusing a catalog component without asking | Ask reuse, extend or new, naming it; record the answer |
| A brand kit drawn without its logo or banner, or a canvas held for a kit, or brand-kit run inside the design | The run stops on the first; read the kit's pictures and run plan-style again. Never the others: draw with the plain look, offer the kit under the first canvas, and brand-kit runs as its own step after it ([references/before-drawing.md](references/before-drawing.md), step 6) |
| Asking which org the form goes in before designing or restyling | Asked at build time only; the design goes on, unchecked against an org ([asking.md](../../shared/standards/asking.md), Do what was asked, and ask once) |
| Building or rebuilding the template from here | Hand the plan to build-template (load `flow-tool-kit:build-template` with the Skill tool); form-design never builds |
| Redrawing a source form in the Flow Tool Kit house design without saying so | Follow the original unless the partner chose optimised for Flow Tool Kit; list every change and why in `changes_from_source` and up front |
| Asking "just for this form or shared components" on a single first form | Take the recommended shape, state it in one plan line, record `shape` and `shape_asked`; ask about sharing only when several related forms are coming |
| Calling a Form Template reusable | A template is one whole form; reuse is of the Form Components placed in it |
| A new field for every question, or one per check box of a days or roles list | The field ladder: packaged named field, packaged generic slot, then new; one multi-select for the boxes of one question (`choice_of`). `draw_plan.py` writes it |
| Every question on Form Submission | Components on the record's own object with Form Template Mapping, on free as on paid for the objects free allows; the design check stops it |
| Editing the canvas and forgetting the plan | Change the plan; the canvas is redrawn from it |
| Inventing variant names or styles | Only names from the design system README |
| A resume link built from `pv9` or `recordId` | Merge `{{FlowToolKit__Internal_Resume_Link__c}}` |
| Porting a source script line by line, or dropping it silently | Native control, Flow Section or custom LWC, offered as an add-on |
| Drawing an unsupported feature as finished | Mark it `gap` and list it |
| A kit put on a form because it is the only one in the account, or saying the account was looked at when it was not | `intake.brand` holds what was really found; drawn with its own look until a yes names the kit |
| Pointing at someone else's design system, or installing one for a canvas | None: the run writes the kit's own files into the canvas. The person's own copy only when they want one (ftk-start) |
| Drawing a source form before the look is answered, or asking it again | `intake.source_fidelity` is the person's answer, asked once, before drawing; not asked when the request said which or when there is no source form |
| A round of questions about the gaps before or after the draft, or asking what the source already says | Draft with every gap taken as its recommendation, list them as assumptions, ask only what blocks the build ([asking.md](../../shared/standards/asking.md)) |
| Drawing with a missing confirmation idea, sender or Save Progress choice left unstated | Take the default, record it in `intake` and list it as an assumption |
| Asking to create or deploy new fields from here, or writing a field file | Draw the design with the new fields marked (`new_field: true`), say how many there are, and hand the ask to build-template (load `flow-tool-kit:build-template` with the Skill tool; in chat, read its SKILL.md): one question, from `newfields.py --list`, with the permission set and who gets it. Only `newfields.py` writes field files and the permission set, never a hand-written `.field-meta.xml` |
