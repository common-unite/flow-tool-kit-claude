# Editing a drawn plan this chat did not write

A drawn `plan.json` holds decisions, so a later chat never overwrites a `plan.json` that exists: every change is an `--edits` list ([chat.md](chat.md), Change a drawn form). Read this page after the first canvas, never before it.

## The scripts already do this

- **The draw writes, and prints, what follows from the form's kind:** the banner, buttons, indicator, spacing, header style, the closed message, an address's five parts, the signature as required, and the field for every question marked `new_field`. A value of yours the run would change goes in `keep`.
- **The checks stop the run and name the fix,** every error at once.
- **No check compares the plan with its source here,** because the canvas does not carry the source. Keep every question, page, required flag, choice, rule, label, signature and consent text as it is unless the person changes it, add nothing they did not ask for, and never ask whether to keep or replace a sensitive question.
- **A request past a design system limit** is drawn when the control can: give the line the draw prints, and never offer to do the same to another question. What a control cannot draw is refused: say so.

## Plan shapes you edit most

- **A rule:** `{"label": "<purpose, 40 characters>", "object": "Form_Submission__c", "mode": "showWhen", "type": "AND", "conditions": [{"field": "...", "operator": "==", "value": "...", "source_id": "..."}]}`.
  - Operators: `==`, `!=`, `CONTAINS`, `INCLUDES`, `EXCLUDES`, `<`, `>`, `<=`, `>=`, `TRUE`, `FALSE`, `BLANK`, `NOTBLANK`.
  - One condition for each allowed value, joined by `OR`; mixed logic is `CUSTOM` with `custom` `"(1 OR 2) AND 3"`.
  - A rule for a whole section goes on the section. A follow-up sits under the question it qualifies, with its own `condition`.
  - An age rule reads `FlowToolKit__Contact1_Age_Calculated__c`: `NOTBLANK` AND `<` `18`.
- **A section:** `Header_Title__c`, `Header_Subtitle__c`, `Header_Icon_Name__c` (a `utility:` icon, not its neighbour's), `Section_Frame__c` (`box`; `clean` only with no header), `component`, `fields`, `rich_text` (16px or larger, no `line-height`), `divider_above`, `condition`.
- **A field:** `label`, `object`, `field`, `control`, `variant`, `widths` `[large, medium, small]`, `required`, `help`, `options`, `placement`, `status`, `condition`. A whole name on Contact or Lead is two questions, `FirstName` and `LastName`.
- **Controls:** TextInput, FormattedInput (`email`, `phone`, `url`), Picklist (`standard`, `radio`, `radiobuttons`, `separatedbuttons`, `surveybuttons`, `visualpicker`), MultiPicklist, Checkbox (`attestation` for a consent), NumberInput (`currency`, `stepper`), TextArea, DateInput, Address, Repeater, SignaturePad, ImageUpload (one photo), FileUpload (documents), Lookup, RichTextInput.
- **A parent, guardian or co-signer** is the packaged Contact 2 block with signature and consent fields of their own (`Guardian_Signature__c` and the rest, new fields), never the respondent's.
- **An email:** `{name, subject, heading, body: [paragraphs], button: {label, url}}`; with none for a form that collects an email, `no_email_reason`.
- **A departure from the original:** a `changes_from_source` entry `{change, why, kind}`, `kind` `web` or `design`.

## Open a full page only when

| The question | Page |
|---|---|
| What to decide: shape, where an answer saves, reuse, people and households, copy, a survey | [decisions.md](decisions.md) |
| A plan key not on this page | [plan-format.md](../../../shared/standards/plan-format.md) (pages, sections, fields: [plan-pages-fields.md](../../../shared/standards/plan-pages-fields.md); components, emails: [plan-components-emails.md](../../../shared/standards/plan-components-emails.md)) |
| A house rule for frames, widths and controls | [form-house-rules.md](../../../shared/standards/form-house-rules.md) |
| A variant or option not listed here | `README.md` in the plugin's `design-system/` folder |
