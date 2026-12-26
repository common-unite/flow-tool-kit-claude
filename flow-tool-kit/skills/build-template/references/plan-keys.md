# What the build reads from plan.json, and what it writes

[../../shared/standards/plan-format.md](../../../shared/standards/plan-format.md) (form-design's contract) defines `plan.json`. This page lists what build-template does with each part, and the few keys only this skill reads. Keys it does not know are ignored.

## Plan to records

| Plan | Built as |
|---|---|
| `template` keys ending `__c`, and `Name` | Form Template fields. Package fields get the `FlowToolKit__` prefix; a key that is your own Form Template field (no packaged field by that name) is used as written; a key that is neither stops the build. `IsActive__c` defaults to true (an inactive draft previews as Not Available) |
| `template.banner` | `subtitle` to Form Template Subtitle, `tags` to Header Tags (one pill per `;`), `layout` picks the header (below). `image: false` leaves the banner image empty, so the banner fills with the brand color |
| `assets.banner`, `assets.tile` | Form Banner Image and Form Tile Image as `/file-asset/<the Asset File's name with its own prefix>`, or for the banner an `https://` link as given. No banner asset: the package's banner photo, which the design draws too. The build stops if a named asset is not a public Asset File in the org |
| `assets.logo`, `assets.logo_alt` | The org Default Logo and Default Logo Alt Text when blank and the person said org-wide for this build; otherwise this template's Logo Override and Logo Alt Text Override (headers-and-brand.md) |
| `styleTokens` | This template's Style Overrides; with an org-wide answer, brand values add-only into the org's Form Style defaults (headers-and-brand.md). Keys already in `template.Style_Overrides__c` win |
| `form_type` and the template switches | Kept as the plan writes them. A switch the plan leaves out is set from the form type; the Save Progress email is always off in stages mode |
| `template.Confirmation_Page_Message__c`, `Review_Page_Subtitle__c`, `Email_Template_Body_Confirmation__c` | Written as the plan gives them. The message is required; the other two are written by the build when the plan has none (what-it-builds.md), and the package's stock text is never left in |
| `suggestions` | `[{kind, status}]`: one that is neither `approved` nor `declined` is not built, and the build question names it as not included |
| `contact_records` | Written by form-design's starter when the form has an emergency contact or references (`{sections, choice, said_by, ask_at_build}`): Contact records (`choice` `contacts`) or answers on the submission (`answers`, the default). `said_by` is `the person`, `the source` ("we call references", "just for our records") or `default`. `ask_at_build`: Asked with the build, below |
| `pages[]` | Form Template Pages in plan order (`Position__c`), matched on rebuild by `ExternalId__c` (`<build.key>:p<n>`) |
| `pages[].header` | The page's own header: `title`, `subtitle`, `icon`, `style`, shown |
| `pages[].condition`, `sections[].condition` | The page's or section's Conditional Logic: the whole page or section, frame and header included, shows or hides |
| `pages[].sections[]` | Form Template Page Sections: their `__c` keys as fields, Show Header on when a header title is set (it defaults to off, which hides a planned title) |
| `template.Conversion_Type__c`, `Conversion_Rules__c`, `Account_Record_Type__c`, `Contact_Record_Type__c`, `Contact_Matching_Rules__c`, `Conversion_Map_Flow_*` | Written to the template as given, after a check that this org's restricted picklists offer every value (Conversion Rules value by value). A missing value stops the build (below); never add one by hand. new-mapping-flow's `--apply-conversion` writes the right values by org type ([../../shared/standards/org-types-and-households.md](../../../shared/standards/org-types-and-households.md)) |
| `intake.build_mode` | `metadata` (also when absent: every plan before modes) or `records`, picked by ftk-start and form-design without asking and stated as an assumption. `records` builds records and JSON only, never a metadata deploy: a component this plan builds and marks `metadata` becomes a record component (below, `components[].built_shape`), a proposed new field the org lacks is created first, after one yes (SKILL.md, step 3), and every other deploy is a follow-up for Claude Code (SKILL.md, Build modes). Any other value stops the build |
| `components[].shape` | The shape the component is built in (the component shapes standard): `json` on the section, `record` through the package's import, `metadata` handed to build-form-component (load `flow-tool-kit:build-form-component` with the Skill tool; in chat, read its SKILL.md) and bound by name. Needs `shape_asked.answer` equal to it on `form-only`, `shared-new` and `extend`; `json` only with `form-only`. Absent (a plan from before shapes): `form-only` is JSON, `shared-new`, `extend` and `shared-record` are record, with a warning |
| A section's `fields` with a `form-only` component | In the JSON shape, the section's own form as component JSON (in the record shape, the same design as a one-off record component the section points at): one inner section for its text block (with `rich_text_collapsed`, closed under that title: `enableAccordion__c`), then one for its fields, each field with its control, variant, widths, label, help, required and read-only, and its rule |
| `fields[].condition` | A rule inside the form: the field shows when it is true. A field rule equal to its section's rule is built once, on the section |
| `fields[].attestation_text` | A consent's statement, inside the card, with the label as the card's bold first line and no label above it |
| `fields[].label`, `fields[].help` | `customLabel__c` and `helpText__c` (Text(255)). Longer wording goes whole into `customLabelLong__c` and `helpTextLong__c`, which the package reads first; the short key is left out. A `placeholder__c` past 255 in `config` moves to `placeholderLong__c` the same way. An org whose Flow Tool Kit has no long fields gets the old 255-character cut and a warning |
| `fields[].label_hidden` | `label-hidden`: no label on screen, still read by screen readers. A consent card always has `none`, its statement being the label |
| `fields[].ux_only` | Built as the question it is, on the package's own switch field the section rule reads (`FlowToolKit__Mailing_Same_As_Physical__c`): never listed as a new field, never mapped to a record (form-house-rules.md, A second address used only when it is different) |
| `fields[].options` on a Picklist or MultiPicklist | The field's option subset, `picklistOptionOverrides__c` (the values, in plan order): the form shows only those. An option `{value, label}` whose label differs from the value relabels it in the option settings (`picklistOptionSettings__c`). How they are checked: Choices, below |
| `intake.record_type` | The Form Submission record type (its label) the form's choice options are checked against, when it is not the one named Default |
| `fields[].option_descriptions` | Each choice's explanation in the field's option settings, keeping any icon already there |
| `fields[].config` | Package field settings, written as given |
| `components[]` | See what-it-builds.md, What it builds. A form on another object carries `form_template_mapping` as its Form Template Mapping, on either edition (free: the objects it allows) |
| `Component_Type__c` Flow or Lightning Web Component | The section names the flow (`FlowApiName__c`) or component (`lwcComponentName__c`); the skills that build them run after |
| A field with control `Repeater` | Not built: the report lists it under `not_built` and the round trip as a known gap. Build the repeated form with build-form-component, then set the section to a repeater in Form Builder |
| `emails.confirmation`, `emails.saved`, `emails.resume` | Their names on the template (form-design writes them); build-email-templates builds the email templates |

Generated names follow the Form Builder's pattern (`scripts/formnames.py`): every form, section and field of one template shares a tag, so a search for it finds them all. The family is `build.prefix` (`ORG_FORM`, at most four characters before the underscore, for example `RCG_VA`); the build makes one from the organization's and the form's initials when the plan has none, and writes it back. One it cannot use stops the build with the nearest usable family to propose; it is never changed without a yes.

## Keys build-template adds

| Key | What |
|---|---|
| `build.template_id`, `build.key`, `build.org` | Written by the first build; later builds update that template |
| `build.prefill_template_id` | The Pre-fill Template (a Form Submission) Flow Tool Kit created with the template the build created; never one the plan names. Deleted with that template when a failed build removes it or a rebuild finds the template gone, and named in the steps for removing a draft build ([after-the-build.md](after-the-build.md)) |
| `build.prefix`, `build.form_ids` | The name family and each form's id, kept so a rebuild keeps every name |
| `build.left_out` | Written by a records-mode build that left proposed new fields out (only when the person chose a draft without them, or a chat build): `fields` (their names) and `rules` (each page, section or field rule that reads one: `level`, `where`, `label`, `reads`). The round trip lists them as left out until deployed, never as mismatches. Removed by the first build that leaves nothing out |
| `build.permission_set` | The permission set's name, when `newfields.py --out` was given one |
| `build.review_page` | What the last build did with the drawn review page: `redrawn`, `changed` and the line the reply says. The round trip repeats it while the page is older than the build |
| `build.folder` | The Form Builder folder for this template's components. Default: `intake.workstream`, else the template name |
| `components[].built_name` | The name an `extend` copy was built under |
| `components[].deployed_name` | The name the org gave a metadata component Builder Request deployed (Flow Tool Kit 5.10 or later): a new form never keeps the name it was sent under, so the build binds by this one. Written by the deploy, never by hand |
| `components[].built_shape` | `record` when records mode built this component as a record component in place of the planned metadata one; convert-to-metadata reads it (with the report's `convert_later`). A successful metadata-mode build clears it |
| `build.form_ids` for a one-off component | A `form-only` component in the record or metadata shape is named like the section's own form (`<family><id>_<key>`), so a rebuild updates the same component |
| `components[]` with `decision` `update` | Changes the shared component `name` (or `component_id`) in place, for everyone using it. The keys it needs, and when it is refused: An update, below |
| `components[].new_name` | For `extend`: the new version's name, never the original's. Without it the build names the copy from the template's family |
| `components[].design_file` | For `extend`, a component's exported JSON (Form Builder, Export) when the org's copy cannot be read; also lets a dry run show the copy |
| `payment` | `{"required": true, "condition": <a rule>}`: Payment Required and Payment Conditions. Without `condition`, payment is always required. The rule has the same shape as a page rule, on Form Submission fields |
| `url_parameters` | `[{"param": "pv1", "field": "FlowToolKit__Shift_Time__c"}]`: the template's URL Parameter Mapping. Parameters: `pv1` to `pv9`, `utm_source`, `utm_content`, `utm_medium`, `utm_term`, `utm_campaign`, `payment_intent`, `eventType`. `sourceId` is never mapped: the form reads it by itself |
| `prefill` | `{"flow": "<flow API name>", "fills": ["<source_id or field>"]}`: the template's Prefill Flow API Name (a packaged flow as `FlowToolKit__Form_Submission_Prefill`). `template.Prefill_Flow_Api_Name__c` wins when both are set. A real build checks the flow is active and lists a setup step (records mode: a follow-up) when it is not. `fills`: the questions the flow answers, only when the person or the flow itself says so. With a payment: Prefill and a payment, below |
| `pages[].sections[].section_tag` | The section's Section Tag, so a prefill flow's Prefill From Mapped Record action (Related Records mode) can put rows into it. Once per template; the value must be in the org's Data Conversion Tag(s) values (after-the-build.md) |
| `form_labels` | `{"<Label_Name>": {"value": "...", "rich_text": true, "group": "...", "tag": "...", "translations": {"es": "..."}}}` (a plain string is the value): the Form Labels the copy's `{{$Label.<Label_Name>}}` tokens need. `scripts/formlabels.py` writes them as Form Label and Form Label Translation custom metadata. A token neither the org nor `form_labels` has stops the build |
| `header` | `"metadata"` with `template.FormQualifiedApiName_Header__c`: keep a header form of your own. It must be built on Form Template (the build checks) |

## The rows above that need more

- **Asked with the build** (`contact_records` with `ask_at_build`). Ask it once, in the same message as the build's own question, and write the answer to `choice` with `said_by` `the person`; no answer keeps `answers`. Never asked when the source or the person already said. The canvas is the same either way, so nothing is redrawn.
- **A missing conversion value.** In an NPSP or Nonprofit Cloud org the Flow Tool Kit extension's install plan adds them, so install or re-run it.
- **Choices.** A real build reads the field's values for the record type the form uses (`intake.record_type`, else on Form Submission the record type named Default, else the user's default) and reports a planned value the field lacks (warnings, setup, and the follow-up "picklist values" in records mode). The package skips it without a word, and shows every value when none of the planned ones is there.
- **Choices, read back.** The round trip compares the options the form draws with the plan; a planned value the org lacks is listed as waiting for Setup, not as a mismatch, while a label planned as a value (the org stores it under another value) stays a mismatch.
- **An update**, as form-design writes it and build-form-component checks it, needs `asked.answer` "update", "update the shared component" or "update shared"; `usage.status` "complete" with `usage.consumers`, every one named in `asked.question`; `shared_change_reason` and `changes`.
- **An update is refused** when the component is packaged: `packaged`, `catalog_match.packaged`, `catalog_match.editable` false, or a `FlowToolKit__` name. The build points the section at the component and hands the change to build-form-component (load `flow-tool-kit:build-form-component` with the Skill tool; in chat, read its SKILL.md).
- **Prefill and a payment.** A payment whose amount nobody types is turned on by a prefill flow only when `fills` names that amount and the flow is on in the org; with two different names here and on the template, neither counts.

## Rules

Every rule has the shape form-design writes:

```json
{"label": "Other pronouns chosen", "object": "Form_Submission__c", "mode": "showWhen", "type": "AND",
 "conditions": [{"field": "FlowToolKit__Contact1_Pronouns__c", "operator": "==", "value": "Other"}]}
```

A field's `required_when` has the same shape (`mode` `requiredWhen`): the build writes it as the question's rule with its Display set to Require when conditions are met (`displayType__c` `REQUIRED`), so the question always shows and is required while the rule holds. It stops the build beside a show `condition` on the same question (the package holds one rule per question) or beside `required` true.

Operators: `==`, `!=`, `CONTAINS`, `INCLUDES`, `EXCLUDES`, `<`, `>`, `<=`, `>=`, and `TRUE`, `FALSE`, `BLANK`, `NOTBLANK` (no value). `type` is `AND`, `OR` or `CUSTOM` with `custom` (`"(1 OR 2) AND 3"`). A rule that is only text, names no field, uses another operator, misses a value, or holds a second question in its value stops the build.
