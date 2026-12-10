# Drawing the canvas: what it shows, the checks and publishing

What `draw_plan.py` draws and why, the checks it runs before drawing, and how the canvas is published and checked.

## What the canvas shows

`draw_plan.py` draws every artboard from `plan.json`.

### Layout

- A brand artboard on the left when the plan has `brand_board`: only what was chosen (logo, colors with their roles, fonts, tone, general copy), never every candidate a site scan found.
- Single-page forms side by side in the first row; each multi-page form in its own row: the original form, the stages overview (stages mode), every page, the review screen (stages mode), and its design notes.
- Then the confirmation messages, the emails and the field audit.
- The design notes open with every `changes_from_source` entry, "Changed from your original: <change> (<why>)", so the partner sees each departure and its reason.

### Every form artboard

- **The real components.** Every field and section is a FlowToolKit Forms component with the plan's stored names and settings, never a look-alike. A control the package cannot draw is shown as a red gap card.
- **A source line above the card**: the source form's name, platform and id, linked to `source.url`, plus page and part numbers. A brief says it has no source form.
- **Repeating sections as the package draws them.** A `component_type` `Table` section is the kit's Repeater in its table layout (column headers, the package's flowDataTable), its cells read only and its headers without required marks as the package shows them, with the section's row style and row action indicators, and under it the add and edit window with every question of a row (including those asked only there), a `Repeater` section its cards, with the section's add button, minimum and maximum.
- **A section's own divider** (`divider_above`) as a line above its fields.
- **Every branch drawn and marked.** A field with its own rule carries a dark tag ("Shows when “Pronouns” is “Other”"); a governed section sits in a dashed frame with the same tag. Nothing is hidden, so every field can be reviewed.
- **The component decision and shape above each section**: "Reuses Contact_Details · record component", "Extends Organization_Details with 1 field · metadata component", "Record component, this form only", and "Flow Section, built by build-flow-section". Where a mapped component's answers land (Account, then Form Submission) is in the field audit and the design notes, never a caption on the artboard: the partner reads the artboard as their form. A section whose questions are JSON on that section carries no note. The reuse and shape answers are visible where they apply.
- **Flow Sections and custom LWCs as dashed placeholders** naming the flow or component and what it does; their skills build them after the template.
- **The banner** in the header, the indicator the row picks, the button bar the row picks (a Footer bar flush with the card's bottom on one or two pages, Docked on three or more, Return / Save Progress / Mark Complete in a stages step).
- **What will land in Salesforce.** Rules, progress steps, buttons, the review screen, choices, preset amounts and placeholders come from the code the build writes them with (`formdesign/built.py`: build-template's field table `fieldmap.package_keys`, and the shared `writtenform.py` for rules, switches and page headers). A rule reads with its real operator and value ("is less than 18", "is not blank", "is after February 15, 2009"). Steps are drawn only when the template shows them (`Hide_Stage_Indicator__c` off; dots and paths from three pages, the review screen counted), and the source line names them, because dots show a name only on hover. Save Progress is on every page and the review screen when `Allow_Save_Progress__c` is on; with `Enable_Review_Screen__c` the last page's button reads `Review_Page_Button_Label__c` and a review board follows, in stages mode or not. A dropdown with no placeholder reads "Select...", as the package shows it.
- **Headings as the form shows them** ([_shared/lib/headings.py](../_shared/lib/headings.py)): the stored style, its band, the saved colors, the icon in the brand. An address shows its own heading and its parts' stored labels. The form keeps its own heading band, card, section color and label weight, whatever the org's style defaults are.
- **The banner's tags, scrim and logo card are the package's own,** unless the plan names its own header component.
- **Values the run writes into the plan for the same reason**, so the canvas and the draft change together: on a form with section bands Title on Border becomes Classic, because it paints no band; a heading icon on a band in the brand is left off; a checkbox drawn as two choices with no labels of its own gets Yes/No (the package would show True and False), and a framed Classic header with a subtitle becomes Title on Border, because Classic draws the subtitle above its title (`keep` `Header_Style__c` leaves it). A page header is always Classic: its subtitle is above its title.
- **A page's own words and the footer** ([pagewords.py](../_shared/lib/pagewords.py)), as and where the form shows them. Words no page shows (`Description__c` outside stages mode, footer text with no footer) are above the card, marked not shown.
- **A suggestion is a card of its own, never a section of the form.** Each `suggestions` entry still `proposed` is drawn in a violet dashed box headed "Suggestion: not part of your form", where it would go (Suggestions, below).
- **A sensitive question is marked.** A field with `sensitive` carries an amber mark above its label in plain words ("Sensitive: income or financial circumstances"), never a field name. In a Repeater or a grid, which draw many questions as one, the mark names its question. The mark is for the review: the form is built as asked and never shows it.
- **The state the live form opens in**: empty inputs, a blank signature pad, an empty image upload, unchosen pickers.

### Suggestions

What an application lacks (`suggestions` in plan.json: `signature`, `certify`, `county`) is drawn from its status. An entry that says neither approved nor declined is proposed, and the run writes one for each suggestion of `source.ir`, or of an `ir.json` beside the plan, that the plan lacks. **One nobody answered stops the build (build-template refuses it), never the draft.**

| Status | On the canvas | In `pages` |
|---|---|---|
| `proposed` | A card: what it is, what approving does, what declining does, and how it would look. County goes under the address, the statement under the form's signature, and the rest at the end of the form. The statement's wording is an example, said to be one | Never. It is not built, not counted, and not on the review screen or in the field audit |
| `approved` | Part of the form, drawn like any section | Its section, added in the same run as the status |
| `declined` | Nothing | Never |

Only the person approves or declines, in a comment on the card or in their reply; silence is not an answer. Write what they said as the status and in `decisions`. For an approved one, add its section with the same `--edits`: County as its own section right after the address, the signature as the last section (Printed Name, Date and the signature pad), and the statement as one attestation in the signature section, in their words. With the original look, also list each added question in `changes_from_source` with its `source_id` and `approved` true. The run stops when an answer and the form disagree: a declined one still in `pages`, or an approved one that is missing. A section put in `pages` before its suggestion is answered is drawn inside the same box ("Suggestion: not approved yet"), left off the review screen and the field audit, and warned about.

### Size

The Design canvas takes artboards up to 8000px tall. A taller page is split at section boundaries into numbered parts (`<slug>-p2.dc.html`, `<slug>-p2-part2.dc.html`); a section taller than a part is split between its fields, its title repeated with "(continued)". The first part keeps the page's own file name, so a comment pinned to it stays. Estimates are generous on purpose (a frame a little too tall beats a clipped button bar); `check_render.cjs --write-heights` measures the real content and the next run uses it.

### The other artboards

- **Original form**: the source's screenshot once uploaded (cut into windows under the cap), else its questions in order with the link. Not drawn for a brief.
- **Stages overview** (with its Save Progress button, and any page's rule): the banner with Display Template Header, else the form's title and subtitle, never both; each stage's label, description and stored minutes (`Estimated_Time__c`), and its titled sections when there are two or more.
- **Review screen** (`Enable_Review_Screen__c`, stages or not), with the form's sensitive questions listed above its card, outside it: every page's questions by section, answers empty, then the real submit, under `Review_Page_Label__c` (the package's default when the plan has none) and `Review_Page_Subtitle__c` (when the plan has none, the line the build writes: "Check your answers below, then choose <the submit button>.").
- **Confirmation messages**: each form's message with sample merge values, at 16px, and under it the closed message (`Offline_Message__c`) as the inactive form shows it.
- Every text on the canvas is the plan's stored value: nothing is rewritten at draw time.
- **Emails**: each email as it arrives, with its developer name and subject line: the confirmation, the Save Progress email or the stages resume email. One letterhead for the organization.
- **Field audit**: one row per field (repeater columns included) with source id, label, control, object and field, component decision and shape, placement, status and page, and what makes a question sensitive when the form has one. Yellow is verify, red is a gap. The same rows are in `field-audit.csv` beside each plan, for the admin.

### Images

The canvas draws the logo and banner the form has (`assets` names their Asset File or link), and each source screenshot. A picture the form will not have is not drawn: the logo's place is marked, the package's photo is the banner, and a note says so. An image is never a `data:` url or an empty source.

- **claude.ai chat (`--mode chat`):** the run writes every image into the canvas folder itself and lists it in the publish batches as a local file, the way it writes the design system files: the package photo at `design/project/ds/ftk/assets/...`, the organization's own images and source screenshots at `design/project/images/`. Nothing is uploaded, nothing is copied by hand, there is no `blobs.json` and no second run: publish the batches as written. A canvas shows one of its own picture files only where an artboard names it as an `<img src>`, so every picture is drawn that way, the banner's photo and logo included. It skips a picture over 2 MB, so the run leaves that one out and says so: ask for a smaller copy. Never copy or write anything in the plugin's own folder; the run only reads it. An image the plan no longer draws is removed from the folder and published as a removal.
- **Claude Code (`--mode code`):** the run lists every image that has no upload yet in `design/uploads.json`. Upload them to the canvas as assets, write each returned url with its listed sha1 into `design/blobs.json` (`{"banner": {"url": "<returned url>", "sha1": "<listed sha1>"}}`) and run again. Until then the banner draws in the brand color and the brand board shows a labelled placeholder. A changed file (new sha1) is listed again.

### What a person drew

Notes and shapes a person added on the canvas are kept across runs, and so are canvas keys the run does not own. Artboards the run no longer writes (a page split or renamed) are removed from the folder and published as removals.

## The design checks

`draw_plan.py` runs these on every plan before it draws. An **error** stops the run and nothing is drawn; a **warning** is printed and the run goes on. Each message says what to change in `plan.json`. `--check` runs them without changing anything, for a plan someone else edited; a run that draws needs no `--check` before it.

Every error is listed in the same run, so fix them all in one: `--edits` takes a JSON list from a file, or from the command's input with `-`, applies it to `plan.json` (all of it or nothing), checks again and draws. An edit is `{"at": path, "set": value}`, `{"at": path, "append": value}` or `{"at": path, "remove": true}`. A path counts from 0 (the error's "page 1, section 5" is `pages[0].sections[4]`), names a list item by a key (`fields[source_id=q12]`), or starts at a question's source id: `field[q12].required`. The address parts' source ids are filled in by the run when the source's City, State and ZIP follow the address question it placed.

### Errors

| Check | Why |
|---|---|
| A confirmation message under two paragraphs, four sentences or 45 words, or with no next step or no contact; with the original look, only a missing message or no contact | Respondents need thanks, why it matters, what happens next and who to ask; the original look invents no next step |
| A page label of Welcome, a page description under two sentences, a titled section with no subtitle, an empty section (with the original look only the label and the empty section: it adds no words of its own) | Stage cards and the stages accordion show these words |
| With the original look: a question the source does not ask (`added`, or a source id not in `ir.json`) without an approved `changes_from_source` entry; a section subtitle that is not the source's (`subtitle_source`); a label that is not the source's words, "(optional)" included (`label_as_printed` or `source_label`), without `label_change` | Nothing is added or reworded on a form that should look like its source; a value the build needs is derived, never asked |
| With the original look: the fields of one source line (`source_row`) whose large widths pass 12, or fall short of 12 so the next line's first field climbs onto the row | The draft keeps the source's rows |
| Address parts (Street, City, ZIP...) built as plain questions instead of the Address component, unless `keep` holds `custom_address` | Every address is the Address component, the one exception to following the source |
| A Repeater or Table section with no row questions; with the original look, a block the source prints as a table (`source_table`) that is not a Table section | A repeating section draws only with its columns; a source table keeps its column headers |
| `columns` other than auto, grow or 1 to 12; widths whose large is neither 1 to 12 nor `shrink` | build-template stores both exactly |
| A board that differs from what build-template writes: a rule's words, the steps, a button, the review screen, a choice, an amount, a placeholder, a page's words, the footer, or a description (the parity check, `formdesign/parity.py`) | A reviewer approves the form that gets built, never another one. This error is in the drawing, not in the plan: report it |
| Preset amounts with no amounts; a choice that is true, false or null; a field's own rule with `mode` hideWhen | The live form would show no buttons, would read True or None, and always builds a field rule as show when |
| Questions in a headerless, unframed section under a framed, titled one, shown when or always (optimised, or a frame that cannot hold them: a warning) | They fall outside its frame |
| A title with its number twice ("1 Section 1: Driving") | A badge copied beside words that say it |
| A button label outside the package's lists, or Next on an ordinary multi-page form | A label outside the restricted picklist fails the build; the forward button reads Continue |
| A "Page N of M" page heading | The indicator or stage list already shows position |
| An em-dash anywhere a respondent reads | House style |
| A section icon that is not a `utility:` icon | House style; other icon sets draw inconsistently |
| A rule with no label, a label over 40 characters or an API name, a condition missing its field, operator or value, an operator the package does not evaluate, a value holding a second question | build-template builds rules exactly; Form Builder lists them by label |
| More show/hide rules than the source has (when `ir.json` captured its conditions) | Only the source's rules |
| A visible source field neither in the plan nor in `dropped` | Every source question is kept or dropped on purpose. A part form-migrate folded into one date question (a date asked as Month, Day and Year) goes in `dropped`, and the kept part is one date control |
| A question in `questions` that names a source field form-migrate marked `sensitive` (a government id, an account number, income or financial circumstances, health information, a password, a date of birth with the name) and asks whether to keep it or offers a safer substitute | The partner chose their questions: build it as asked. Guest security is handled in the build (guests can submit but never read records back) and gets at most one plan line, never a question |
| A signature in the source with no signature pad in the plan, for the respondent or the guardian; a "signed paper form received" box or an upload in its place | A source signature is never dropped, whoever keys the form in |
| A signature or consent field written by two questions; a guardian's signature field when nobody else signs; a guardian's signature without its printed name, date and pad (`Guardian_Signature_Print__c`, `Guardian_Signature_Date__c`, `Guardian_Signature__c`) | The second signer would replace the first one's answer: a parent or guardian beside them is Contact 2, with fields of their own. A parent who signs alone uses the built-in signature |
| A rule that compares a birthdate with a fixed date, or the calculated age with no Not Blank joined to it by AND | An age rule is Age (Calculated) against a number; an empty number compares as 0 |
| A declined suggestion still in `pages`; an approved one that no page asks; a proposed one not drawn once on its page; a question drawn outside a suggestion's card that the plan does not hold; a sensitive question whose mark is not drawn (the parity check) | Only what the person approved is built, and the review shows every mark |
| A placed source field whose `required` differs from the source's (`ir.json` `fields[].required`, either way) with no `required_change` and no question naming it; asked but unanswered leaves a warning | Keep requiredness exactly: making a question optional or required is the person's decision, recorded on the field |
| A field with no Salesforce field, an unknown control not marked gap, widths that are not three numbers from 1 to 12, a bad status or placement, a choice field with no options, a repeater with no columns | The build needs every one |
| A gap field not listed in `gaps` | Gaps are reported, not drawn as if they work |
| A catalog match with no answer in `asked`, or an answer that does not match the decision | Never reuse, extend or duplicate a component silently |
| An `update` without its own question answered update, without a complete `usage` list named in that question, without `shared_change_reason` and `changes`, or on a packaged component; an `extend` whose `new_name` is the original's | Updating a shared component changes every form that uses it; extend never touches the original |
| `reuse` or `extend` without the component's name; a Flow Section or custom LWC without its `build` skill, flow name or component name, or in a section of the wrong type | The build and the follow-on skills need them |
| A component on another object without `form_template_mapping`, either edition | The mapping preference: prefill, live updates and Apply Submission Field Maps need it |
| An email linking with `pv9` or `recordId`, a Save Progress or resume email without `{{FlowToolKit__Internal_Resume_Link__c}}`, a relationship merge | Since the Save Progress Resume Link field, the package builds the link; Lightning merges cannot follow relationships |
| A payment rule that fails the rule checks; `payment.required` not true or false | build-template writes Payment Conditions exactly |
| A URL parameter the package does not read, `sourceId`, a parameter mapped twice, or one with no field | build-template writes URL Parameter Mapping exactly; the form reads `sourceId` by itself |
| A `shape` other than metadata, record or json; a shape set on `form-only`, `shared-new` or `extend` with no answered `shape_asked`, or an answer that differs; `json` on anything but `form-only`; a `reuse` or `update` whose shape differs from the existing component's; a shape on a Flow Section or custom LWC | The shape is recorded: the recommended default stated in one plan line on a single first form, or the person's answer when several related forms are coming; JSON is fixed to one section; reuse keeps the component as it is ([_shared/standards/component-shapes.md](../_shared/standards/component-shapes.md)) |
| An `extend` component's `design_file` missing or not JSON | build-template builds the extended copy from it when the org's copy cannot be read |
| An address without its Address row, or missing one of its five parts (Street, City, State, PostalCode, Country), or with one twice | Without its row and all five parts the package draws nothing or one blank box. A lone row on a standard address field (MailingAddress) is not an error: normalize adds its parts, and a label one lacks |
| A required address part under an optional Address row, or a required row over parts that are all optional | Flow Tool Kit takes every part's required flag from the row: under an optional row the source's required street, city, state and zip show as optional. Make the row required (the form then requires every part, Country included), or make the parts optional with `required_change` |
| A board or note too far from the rest, too large, or with no place | The canvas opens at 1%: [why](canvas-too-small.md) |
| An anonymous survey with Save Progress, Autosave or the Save Progress email on | A partial save records who saved and emails a named address |
| A text colour on its background under WCAG AA's 4.5:1 for body text and buttons: the button text (Brand text) on the brand, links in the brand on the card, field labels on the card, typed answers on the input, the banner subtitle in white on its fill or scrim. The message gives the measured ratio and the nearest passing shade of the plan's colour ([_shared/lib/contrast.py](../_shared/lib/contrast.py), the measure brand-kit uses) | Unreadable buttons, checks and links reach the client otherwise; the scrim is measured solid, so look at the drawn banner over its photo too |
| A heading (a page's, a section's, an address's own, a divider's) whose words cannot be read on what its header style draws behind them: the heading background, for Title on Border and a divider the card, for a bookmark or pill its shape. 4.5:1, or 3:1 from 24px | A form was built with white titles on white. A Form Theme's colors count: `style.theme` |
| A control that is not a component of the kit, a key in `banner` that is not a Banner prop, or any component the drawing would place with a prop it does not have or a value of the wrong type (a variant or option the kit does not list, a number where it takes text). Each names the page, section and field or the board, the component and the prop, with the closest name when it looks like a typo. Read from the kit's `index.d.ts`, `ftk-forms/project/components/index.d.ts` in the plugin's ftk-design-system skill | Caught in the plan, before the canvas, instead of as a red Unknown component box or a control drawn in its default look |

### Warnings

- No source link; no inactive message; an API name in respondent copy.
- A source question form-migrate marked `sensitive` whose plan field carries no mark.
- A suggestion (the signature, I certify, County) nobody has approved or declined: the run writes it into the plan as `proposed` and the draft goes on. Only build-template stops on it. It is drawn as a suggestion, its section included when `pages` already holds it.
- With the original look: a confirmation or closed message that states a next step or promise (a review, a call, a time). Keep it only when the source or the org confirms it.
- A headerless section with a frame, or a titled section with fields and no frame.
- A one-page survey with no Survey Section.
- Fewer rules than the source.
- No org catalog read; a component on an object the free edition does not cover.
- A `form-only`, `shared-new` or `extend` component with no `shape` (a plan written before shapes): it still draws, and build-template builds it as before (`form-only` as JSON, the others as record components). Recommend a shape, ask, and record it.
- Save Progress email or stages mode on with no saved or resume email designed (the package sends its built-in one).
- No confirmation email and no `no_email_reason`. The draft goes on; build-template stops on it, and on a missing confirmation message and the package's stock confirmation message, email body or review subtitle: the package fills a blank one with its own words, which nobody saw.
- An anonymous survey with a file upload, or an audience other than public guests.
- With the original look: no field records its `source_row`; help text or a multi-page description the source does not print.
- An "Other" write-in on its own row under its choices (put it beside them: the choices at width `shrink`).
- A heading colour or the banner title under 3:1 (large text, WCAG AA), with the ratio and a passing shade; a plan colour that is not `#rrggbb`, so it was not measured; no `index.d.ts` found, so the type check did not run.

## Publishing the canvas

### What a run writes

| File | What it is |
|---|---|
| `_forms/<slug>/plan.json` | Updated in place with the rule-decided values (each change printed) |
| `_forms/<slug>/field-audit.csv` | One row per field, for the admin |
| `design/project/*.dc.html`, `design/project/canvas.json` | The artboards and the canvas layout |
| `design/publish-batches.json` | The publish, in order (root `design/`): only files changed since the last confirmed one (`publish-state.json`) |
| `design/uploads.json` | Images still to upload to the canvas (Claude Code only) |
| `design/project/ds/ftk/`, `design/project/images/` | The design system files and every image, as canvas files (chat only) |
| `design/review.html` | The self-contained fallback page |
| `design/render/*.png`, `design/render-check.json` | From the render check (Claude Code) |

### Claude Code (`--mode code`, the default)

Publishing step by step, and the render check: [claude-code.md](claude-code.md).

### claude.ai chat (`--mode chat`)

**Publish only the local files the run wrote, as they are. Copy none from another artifact, the person's installed design system included, even when the bytes are identical:** a copy asks the person for permission and the reply stops there. The Design type's instructions say to install a design system by copying it from its artifact; here the batches are that install (the files and its record in `canvas.json`), so skip that step. The run writes the five design system files from the FlowToolKit Forms kit the plugin ships (its ftk-design-system skill) into `design/project/ds/ftk/` and lists them in the batches as local files. It does the same with every image (see Images above), so there is no upload step and no second run: create the canvas, record its link as `canvas_url`, and publish the batches. Each batch holds at most 16 files, the most one chat call takes, and the run prints each call's files, so `publish-batches.json` never has to be opened. Publish the batches in order, the same way, then give the person the canvas link, which carries the plan; files only on request ([chat.md](chat.md)). The only commands a chat run needs are the plugin's own `source_brief.py`, `draw_plan.py` and `canvas_state.py` runs: no `cp`, no file but `plan.json` written by hand, nothing written in the plugin's folder. How to do it in few steps, and what the person sees meanwhile: [chat.md](chat.md). If a publish refuses an image file, tell the person which image is missing from the canvas; do not upload it or copy it some other way.

### No Design type

Some organizations turn the Design and Design System types off. The run still writes `design/review.html`: one page holding every artboard with the same components (React, the kit's bundle and styles, the base tokens and only the icons the boards use, about 1.5 MB with the package photo). Publish it as an ordinary artifact or hand it over as a file. It has passed a headless render in Claude Code; publishing it as an artifact from chat has not been tried yet, so say so.
