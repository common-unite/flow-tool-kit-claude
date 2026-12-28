# plan.json: pages, sections, fields and rules

The part of `plan.json` that is drawn, key by key. What the file is, its example and its other keys: [plan-format.md](plan-format.md).

**Contents**

- Pages and sections
- Fields
- Rules

## Pages and sections

| Key | Rule |
|---|---|
| `Page_Label__c` | Meaningful, never Welcome |
| `Description__c` | Two sentences or more, or none; with the original look only the source's words (`description_source`). On the stages overview only |
| `Page_Title__c`, `Details__c`, `Page_Footer__c` | Page rich text: the first two above its sections, the last below them |
| `Button_Label__c` | Ordinary pages: Continue (written by the run). Stages mode: the overview row's start label (empty means Start Step; Learn More or Get Started for an About page). Allowed: Continue, Submit, Save, Submit Form, Submit Application, Save Proposal, Apply Now, Learn More, Get Started, Register, Submit Registration, Submit Payment, Start Step, Add Documents |
| `Estimated_Time__c` | *Written by the run*, counted from the questions. With the original look and a total time in the source's banner ("About 20 minutes"; a range: its larger number), they are scaled to that total, each page at least 1. The form-type row counts these minutes |
| `header` | `{title, subtitle, icon, style}`; Stacked (`hero`) has `kicker`, `lead`, `tags`, `tags_position`, `footer`. Written by the run with `page_headings` ([form-type-rules.md](form-type-rules.md), Page headings) |
| Section `Header_*`, `Section_Frame__c`, `Divider_*` | Form Template Page Section fields (frame `box`, `shadow`, `clean`; header `outlined`, `classic`, `classicSpread`, `card`, `hero`). A section with fields has a frame; `clean` only for a headerless follow-up to a shared block, or a note. *Written by the run when missing:* `Title__c`, `Show_Header__c` false for untitled, `Header_Style__c` (outlined; classic on a form with section bands, or with no frame), `Top_Margin__c` `slds-m-top_xx-large` and `Bottom_Margin__c` `slds-m-bottom_none` (frames 68px apart) |
| `outside_frame` | Why a headerless, unframed section under a framed one stands outside it; else its questions belong in that frame's `fields`, each rule its own `condition` |
| `title_number` | Why a title has its number twice ("1 Section 1": the person typed it so); else a badge's number beside words saying it stops the run |
| `component` | The key of its entry in `components` |
| `divider_above` | A simple divider above the section's fields, between groups of one block (contact details, address, language): `line` or another Divider Style. The run writes the section's own divider: `Field_Set_Show_Divider__c`, `Divider_Position__c` `top`, `Divider_Style__c` |
| `Header_Subtitle__c`, `subtitle_source` | The section's one-line subtitle. With the original look only the source's words, copied into `subtitle_source`; a source with no subtitle has none |
| `component_type` | `Repeater` or `Table`: the section repeats its fields as rows (build-template sets `Component_Type__c` from it, with `Min__c`, `Max__c`, `Enable_New_Action__c`, `New_Action_Button_Label__c`, `Table_Row_Style__c` as written on the section). It builds one only with the keys build-repeater's or build-table's `section` command wrote (`checked` among them) |
| `source_table` | `true`: the source prints a table; with the original look, a `Table` section keeping the column headers. Every Table, at any fidelity, gets build-table's defaults (row indicators off, plain rows, New, Edit and Delete on) unless the section says otherwise. One source column stays one column: a name the source prints in one column is the record's `Name`. |
| `checked` | Written by a script, never by hand: `{by, verdict, keys, sha256}`, the owning skill's check passed. On a Repeater or Table section `repeater.py` or `table.py` `section` writes it with the keys it covers; on a `shared-new` or `extend` component, `component.py check-plan`. build-template refuses either while it is missing, or after a covered key changes |
| `rich_text`, `rich_text_variant`, `rich_text_collapsed` | The section's own text above its fields (`default` or `highlight` for a note with a brand bar). `rich_text_collapsed`: a title the text stays closed under (an accordion, `enableAccordion__c`), for an agreement |
| `inner_type` | `likertSection` (rows are the fields, the scale is the first field's options; `matrix: "ranking"` or `Likert_Mode__c: "Number"` for numbers) |
| `Survey_Section__c` | `true`: each question as a survey card |
| `Component_Type__c` | `Flow` with `FlowApiName__c`, or `Lightning Web Component` with `lwcComponentName__c` (the LWC exposes `@api record` and `@api objectApiName`) |

## Fields

| Key | Rule |
|---|---|
| `object`, `field` | Full API names: `Form_Submission__c` (build-template adds the namespace), packaged fields as `FlowToolKit__Contact1_First_Name__c`, the org's own as `Grade__c` |
| `new_field` | `true` for a proposed new field (listed in `questions`, status `verify`) |
| `length` | On a `new_field` text question, optional: how many characters it holds, when the person says so. A TextInput 1 to 255 (255 when left out), a TextArea 256 to 131072 (32768) |
| `meaning_check` | On a `new_field` question: `{"rejected": [{"field", "why"}]}`, each existing field the meaning check named and why it does not fit (wrong type, wrong values, a different meaning). *Written by the run* on a question about a referrer, a reference, an emergency contact or another organization: the applicant's own Company, name, email and phone |
| `add_values` | On an existing picklist field that otherwise fits: the options it lacks. The form shows one only once the field and the form's record type have it: Claude Code adds it after the build's one yes; chat cannot on Form Submission or a packaged field (Setup, a new field or text). |
| `add_values`, a value refused | One the field already has (any case) is refused unless `field_values` (read from the org) shows it missing, or `record_type_values` shows only the record type lacks it (then only the record type gets it). With a `value_set` the value goes in that global value set, after its own yes. Never on a scale field or one offering none of the options (a new field) |
| `record_type_values`, `value_set`, `restricted` | On an existing picklist field, optional, read from the org: the form's record type values (always with `field_values`); the global value set's API name when the field holds only that name (`valueSetName`); whether the picklist is restricted |
| `field_type`, `field_values` | On an existing field, optional: its type (`Picklist`, `MultiselectPicklist`, `Checkbox`, `Text` ...) and picklist values as the org has them; the design check uses them (else a packaged Form Submission field's own list) to refuse a field that does not fit the question |
| `required_when` | A rule (Rules, below, `mode` `requiredWhen`): always shown, required only while it holds (a source's "required if"). Built as its Display "Require when conditions are met"; a builder note on the canvas; `required` stays false. One rule per question: never with a show `condition`, never on a section or page |
| `required_change` | On a field whose `required` differs from the source's (`ir.json` `fields[].required`): the person's answer and reason in a few words. Until answered, a question names the source id. A signature pad: the run writes it required and lists `signature_required` in `intake.gap.defaults_taken` unless the source says optional; `required_change` holds a person's wish to make it optional |
| `sensitive` | `{category}` on a field form-migrate marked sensitive (`ir.json` `fields[].sensitive`), optional. Built as the partner asked: never a question in `questions`, never a safer substitute, never dropped. Guest security gets at most one line in the plan |
| `control` / `variant` | As the design system README writes them: TextInput, FormattedInput (`email`, `phone`, `url`), Picklist (`standard`, `radio`, `radiobuttons`, `separatedbuttons`, `surveybuttons`, `visualpicker` ...), MultiPicklist, Checkbox (`attestation` for a consent), NumberInput (`currency`), TextArea, DateInput, Address (its own row, next), Repeater, SignaturePad, ImageUpload (one photo), FileUpload (documents), Lookup |
| `control` `Address` | Variant `Address` is the row that draws the component: the compound field, or `Id` for an address in separate fields. Its parts follow it (`Street`, `City`, `State`, `PostalCode`; `Country` only if asked), each on its field, never alone: else the package draws no address or a blank box. The row's `required` is enforced on every part (never a part's own flag), so the row is required when any part is. draw_plan.py adds the parts of a standard address field such as `MailingAddress`; build-template builds an address among other fields as its own address section |
| `widths` | Columns at large, medium, small. Large may be `"shrink"`: content width, so the next field follows on the same row (an "Other" write-in beside its choices) |
| `source_row` | With the original look, the source's line (1, 2, 3 on each page). One line's fields share one grid row: large widths add up to 12 |
| `columns` | Choice fields: how the options lay out (`picklistColumnsSize__c`): `auto` wraps at content width (side by side), `grow` fills one row, a number sets the columns. Six or fewer short options: `auto`, original look too, unless `keep` has `columns`; a longer multi-select: 1 |
| `placeholder` | The input's placeholder (`placeholder__c`), for a write-in whose label is hidden |
| `source_label`, `label_change` | The label as printed, when form-migrate's `label_as_printed` is not there (a photo); with the original look `label` is these words, "(optional)" included, unless `label_change` says why the partner changed it |
| `in_table` | `false` on a Table's question asked only in its add and edit window, never a column (`columnVisibility__c` `hidden`) |
| `added` | `true` on a question the source does not ask. With the original look it needs a `changes_from_source` entry with its `source_id` and `approved` true |
| `help_source` | With the original look, the help text the source prints under the question; any other is left out |
| `options` | Stored values as strings, or `{"label", "value"}`. `option_descriptions`: `{value: explanation}`, only when the source supplies the words |
| `attestation_text` | A consent's statement beside its checkbox |
| `repeater` | `{columns: [{source_id, label, type, options, required, widths}], newButtonLabel, recordTitle, max}` |
| `config` | Package settings for the field (`acceptedFormats__c`, `referenceTo`, `objectLabel` ...). *Written by the run when missing* on a TextArea: `textAreaMinHeight__c` `120px` |
| `format_check` | `{pattern, message, from}`: Field Format (matched whole) and message. A source's comes across exactly; else only the person's words (`from` as `window_from`). Never on a reused component |
| `placement` | Starts `source-object:`, `mapped:` or `submission:` with the reason in a few words |
| `status` | `supported`, `verify` or `gap` (a gap is also in `gaps`) |
| `read_only` | `true`: the source shows the value, nobody types it |
| `label_hidden` | `true` when the section's text asks the question |
| `ux_only` | `true`: saved to no record (form-house-rules.md, Addresses) |

## Rules

Every page, section and field rule has the shape build-template builds exactly:

```json
{"label": "Other pronouns chosen", "show_when": "Pronouns is Other", "object": "Form_Submission__c", "mode": "showWhen", "type": "AND",
 "conditions": [{"field": "FlowToolKit__Contact1_Pronouns__c", "operator": "==", "value": "Other", "source_id": "b7"}]}
```

- `label`: the purpose in plain words, at most 40 characters, never an API name. Form Builder lists rules by it.
- Operators: `==`, `!=`, `CONTAINS`, `INCLUDES`, `EXCLUDES`, `<`, `>`, `<=`, `>=`, and `TRUE`, `FALSE`, `BLANK`, `NOTBLANK` (no value). `EXCLUDES` is the plan's word for "does not include": Flow Tool Kit has no such operator, so the build writes `INCLUDES` turned over, `NOT(1)`. `<` and its kind compare with a number (`18`) or a date (`2026-05-31`), nothing else.
- One condition per allowed value, joined by `OR`; `INCLUDES` for a multi-select controller; `TRUE` for a checkbox. Two controlling questions ("Other in either list"): one condition per field and value, `OR`. Mixed logic: `type` `CUSTOM` with `custom` `"AND(1,OR(2,3))"`.
- A rule that governs a whole section goes on the section, not on each field.
- Only the source's rules: never add one the source does not have.
