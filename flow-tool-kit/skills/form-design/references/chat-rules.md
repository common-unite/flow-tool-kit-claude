# The chat rule sheet: what a later chat needs to edit a drawn plan

The first `plan.json` is always expanded from the compact spec, written from its guide ([spec.md](spec.md); [chat.md](chat.md), Few steps, steps 2 and 4). A later chat that picks up a drawn plan without them reads this page before editing it, instead of [before-drawing.md](before-drawing.md), [decisions.md](decisions.md), [plan-format.md](../../../shared/standards/plan-format.md), [plan-components-emails.md](../../../shared/standards/plan-components-emails.md), [form-type-rules.md](../../../shared/standards/form-type-rules.md) and the design system README. They stay whole for Claude Code; open one only when the last section names it, one per command.

**Read after the first canvas is published and every section is drawn ("All sections drawn"), never before it**, and never in place of the full pages when the plan is written: every edit below is a later redraw. A later chat never overwrites a `plan.json` that exists: it holds decisions, so every change is an `--edits` list.

## The scripts already do this: never redo or restate it

- **The draw writes** (and prints each change): the form-type row (banner, buttons, indicator, stages mode, Save Progress, review screen, the answers PDF), Continue on ordinary pages, page minutes, section spacing and header style, Style Editor tokens, rich text scaled to the Text size, the closed message when missing, a text area's height, a standard address's five parts, the signature as required, and the field ladder for every `new_field` (separate boxes with the same `choice_of` become one multi-select). A value you set on purpose that the run would change goes in `keep`.
- **The checks stop the run and name the fix**, on every draw: controls, variants, widths, placement, contrast, unplaced source questions, rules the source lacks, invented text with the original look, signatures and second signers, unanswered reuse or kit questions. All of them: [drawing.md](drawing.md), The design checks.

## Asking: draft first

- What nothing settles is taken as its default, drawn, and listed under the draft as an assumption the person corrects in a line. Ask only what blocks the build, after the draft, each with its recommendation drawn: a catalog match, the org type or a missing extension on a form that saves people, a shared component changed in place. Record `intake.gap` (`asked`, `defaults_taken`) and each choice in `decisions`.
- The look (`intake.source_fidelity`) is asked before drawing and never listed as a default. A `required` you want to change, an added question and the answer to "Do you want to add a certification statement and signature?" are the person's answers: `required_change`, `changes_from_source` with `approved` true, `suggestions` `approved` or `declined`.
- The client's facts (dates, amounts, times, names) stay as written; a suspected mistake is an assumption, never asked. Offer only what these pages say Flow Tool Kit does.

## The look

- **Original**: the source's pages, sections, order, wording, colours and layout. Add nothing it does not show: no question, subtitle, page description or help of your own (`subtitle_source`, `description_source`, `help_source` hold its words). Labels as printed; one printed line is one grid row (`source_row`); a printed table is a `Table` section (`source_table` true). Departures go in `changes_from_source` as `{change, why, kind}`: `web` for what the online form forces (the built-in signature, no office strip).
- **Optimised**: the house structure; each change is `kind` `design`.
- Either way: every address is the Address component (`keep` `custom_address` only when the partner asks), County only when the source has it or the person asks, in its own section beside it; a consent is one section, its text in the section's `rich_text`.

## Reuse and the catalog

- A section that matches a catalog component (same object and most fields, or the same purpose): draw the recommendation, record `catalog_match` `{name, why}` and `asked` `{question, recommended, answer: ""}`, and ask after the draft, multiple choice: "'Your details' matches *Contact Details*, which lacks *Website*. A. Extend it with Website (recommended) B. Reuse it as is C. Build new". Never reuse, extend or duplicate silently.
- Decisions: `reuse`, `extend` (`new_name`, `add_fields`; the original untouched), `shared-new`, `form-only`, `flow-section`, `custom-lwc`. `update` changes the original for everyone: never the default, only as its own question naming every template and component it reaches, never on a packaged component.
- Shape: `json` on the section by default (`form-only`); `record` when the same block sits in more than one place; `metadata` only on request. Record `shape` and `shape_asked` with an empty `question` on a single first form; ask about sharing only when several related forms are coming.
- No catalog: `reason: "no catalog"` on each component and one line in `questions`.
- **The org's component library** (ftk-design-system `references/org-components.md`), checked only after "All sections drawn": found, reuse from `org_components.py find`, fields from its `fields.json`, link it beside Forms (`link-canvas`) and say how long since its last refresh (`age`); none, ftk-start's one offer. Never refresh or read the org on your own.

## Where each answer saves

- A question about a record of a known object (name, email, phone, organization, address) goes on a component on that object (Contact, Account; on paid, the partner's own objects), with `form_template_mapping` to the Form Submission field it stands for. A free org keeps other objects on Form Submission. Long answers, rich text, surveys and fields that drive the form stay on Form Submission.
- On Form Submission: a packaged named field, then a packaged generic slot, then a new field (`new_field`, listed in `questions`). Before keeping a new field run `python3 ../../shared/lib/fieldmeaning.py <catalog.json> --plan _forms/<slug>/plan.json` and use a field meaning the same; a rejected one goes in `meaning_check.rejected` with why.
- `placement` starts `source-object:`, `mapped:` or `submission:` with the reason. A whole name on Contact or Lead is two questions, `FirstName` and `LastName`.

## People, Accounts and households

Read the catalog's `conversion` first. Regular Salesforce: Account conversion and Contact 1 Add to Account; no household, no household name question. NPSP or Nonprofit Cloud with the Flow Tool Kit extension: the household is the Account, the head Contact 1, members a Repeater converting as `Contact2`, and the extension names the household. Without the extension: recommend installing it before drawing a household; declined, the template only. One template builds one Account. Full rule: [org-types-and-households.md](../../../shared/standards/org-types-and-households.md).

## Always rules, either look

- A source signature is never dropped: the built-in signature section (Printed Name, Date, the pad), required. A signature or certification statement the source lacks and the person did not ask for is never added: an application that signs nowhere is asked once, "Do you want to add a certification statement and signature?" (Q59).
- A parent, guardian or co-signer is the packaged Contact 2 block, with signature and consent fields of their own (`Guardian_Signature__c` and the rest, new fields), never the respondent's.
- An age rule reads `FlowToolKit__Contact1_Age_Calculated__c`: `NOTBLANK` AND `<` `18`.
- A follow-up sits under the field it qualifies, in its section, with its own `condition`. Every source text block stays on the form.

## Copy

- **Optimised**: every page a `Description__c` of two sentences or more; every titled section a one-line `Header_Subtitle__c`; the confirmation two or three paragraphs (thanks, why it matters, what happens next and when, a contact).
- **Original**: every text is the source's, word for word. With no confirmation in the source, write one, and a confirmation email when the form collects an email, from what you were given, with no promise none of it confirms.
- Buttons: only the lists in [chat.md](chat.md), step 4. Never Next, never Welcome; Page n of m only as a Stacked page header's kicker on three or more pages. Unknown facts as `[placeholders]` in `questions`; merge fields `{{Field__c}}`; no em-dashes; no field names in respondent copy; rich text at 16px or larger, no `line-height`.
- Icons are `utility:` only, not the same on neighbouring sections.

## Emails

`emails.confirmation` for every form that collects an email (else `no_email_reason`); `emails.saved` with Save Progress on an ordinary form; `emails.resume` in stages mode. Each is `{name, subject, heading, body: [paragraphs], button: {label, url}}`; a resume button's url is `{{FlowToolKit__Internal_Resume_Link__c}}`, never a link built by hand. Merges are direct Form Submission fields only.

## Add-ons, surveys and support

- A source script or calculation: a native setting first, else a Flow Section (`decision` `flow-section`) or a custom LWC (`custom-lwc`), offered as a named add-on in `questions`. Spam timers and script hooks are dropped with a reason.
- A survey question section is a Survey Section (`Survey_Section__c` true); a grid of statements a Likert section (`inner_type` `likertSection`). Anonymous: the packaged Anonymous field, and tell the person a signed-in respondent is still recorded.
- Each field's `status` is `supported`, `verify` or `gap` (a gap also in `gaps`).

## The brand

Never from the org as a kit. A kit goes on the form only on a yes that names it (`intake.brand` `answer` and `yes`), never on the first draw, restyled in one pass ([chat.md](chat.md), Restyle with the kit). The org's form style (`catalog.py look`) is offered in that question, never applied unasked. The org's "<Org> brand" design system is used unasked (brand-kit `references/brand-design-system.md`). The source's own colours and logo go in `style`, darkened to 4.5:1 where needed, with one line saying where they came from. No saved kit: the draw prints one offer to make it as its own step (brand-kit).

## Plan shapes you edit most

- A rule: `{"label": "<purpose, 40 characters>", "object": "Form_Submission__c", "mode": "showWhen", "type": "AND", "conditions": [{"field": "...", "operator": "==", "value": "...", "source_id": "..."}]}`. Operators `==`, `!=`, `CONTAINS`, `INCLUDES`, `EXCLUDES`, `<`, `>`, `<=`, `>=`, `TRUE`, `FALSE`, `BLANK`, `NOTBLANK`. One condition per allowed value joined by `OR`; mixed logic `CUSTOM` with `custom` `"(1 OR 2) AND 3"`; a rule for a whole section goes on the section. Only the source's rules.
- A section: `Header_Title__c`, `Header_Subtitle__c`, `Header_Icon_Name__c`, `Section_Frame__c` (`box`; `clean` only headerless), `component`, `fields`, `rich_text`, `divider_above`, `condition`.
- A field: `label`, `object`, `field`, `control`, `variant`, `widths` `[large, medium, small]`, `required`, `help`, `options`, `placement`, `status`, `condition`.
- Controls: TextInput, FormattedInput (`email`, `phone`, `url`), Picklist (`standard`, `radio`, `radiobuttons`, `separatedbuttons`, `surveybuttons`, `visualpicker`), MultiPicklist, Checkbox (`attestation` for a consent), NumberInput (`currency`, `stepper`), TextArea, DateInput, Address, Repeater, SignaturePad, ImageUpload (one photo), FileUpload (documents), Lookup, RichTextInput.

## Open a full page only when

| The question | Page |
|---|---|
| A plan key not on this page | [plan-format.md](../../../shared/standards/plan-format.md) (components and emails: [plan-components-emails.md](../../../shared/standards/plan-components-emails.md)) |
| Why the run chose a row, or a house rule for frames, widths and controls | [form-type-rules.md](../../../shared/standards/form-type-rules.md) |
| A decision in full: original-look layout, tables, field shape, escape hatches, the answers PDF | [decisions.md](decisions.md) |
| The project config, a design system copy, the brand kit search, the gap list | [before-drawing.md](before-drawing.md) |
| A variant or option this page does not list | `README.md` in the plugin's `design-system/` folder |
| An error message that is not clear | [drawing.md](drawing.md), The design checks |
