# plan.json

The contract between skills: form-design writes this file and keeps this page current; every skill that reads the file reads this copy.

The design as data, at `_forms/<slug>/plan.json`. It uses real Salesforce API names and the stored values the design system README gives, so build-template (and later an in-package converter) can build it without interpretation. Keys a reader does not know are ignored: add rather than rename.

You write the design part. form-design's `draw_plan.py` writes the rule-decided part (marked *written by the run* below) and reports every value it changes. A value you set on purpose that the run would otherwise change goes in `keep`.

Copy the shape of the example below: it is invented, and it travels with this page. For contributors, in the plugin repository only (not installed with the plugin, so no skill can open these paths), a complete, invented three-page example is `tests/skills/form-design/fixtures/three-page-application/plan.json`; a converted two-page form with its `ir.json` is `tests/skills/form-design/fixtures/converted-two-page/`; an anonymous one-page survey is `tests/skills/form-design/fixtures/survey-one-page/plan.json`.

```json
{
 "plan_version": "1",
 "slug": "volunteer-application",
 "form_kind": "application",
 "source": {"ir": "ir.json", "platform": "formassembly", "form_id": "1234567", "form_name": "Volunteer Application", "url": "https://www.tfaforms.com/1234567", "screenshot": "sources/screenshot.jpg"},
 "intake": {"org_id": "00D000000000001AAA", "audience": "public guests", "edition": "paid", "catalog": "catalog.json", "objects": ["Contact", "Account"], "build": "Form Template", "workstream": "Volunteers",
            "build_mode": "records",
            "program": {"name": "Community Garden Volunteers", "url": "https://www.example.org/volunteer/", "voice": "_brand/riverside-community-garden/programs/garden-volunteers.md"},
            "gap": {"asked": [], "defaults_taken": ["confirmation", "emails", "save_progress", "header"],
                    "confirmation": {"idea": "...", "tone": "..."},
                    "emails": {"confirmation_to_respondent": true, "from": "...", "reply_to": "...", "staff_notice": {"on": false, "to": []}},
                    "save_progress": true, "header": {"logo": "brand kit", "banner": "brand kit"}, "reviewers": "...", "other": [{"item": "...", "answer": "..."}]}},
 "template": {
  "Name": "Volunteer Application",
  "Confirmation_Page_Message__c": "<p style=\"font-size: 16px\">Thank you, {{FlowToolKit__Contact1_First_Name__c}}. ...</p>",
  "Offline_Message__c": "<p>Applications are closed right now. ...</p>",
  "banner": {"subtitle": "Join the growing team for the 2027 season.", "tags": "2027 season; About 10 minutes"}
 },
 "style": {"brand": "#2f6b3a", "heading_color": "#1d3b24", "accent": "#f2c14e", "background": "#f7f5ef", "font": "Source Sans 3", "heading_font": "Merriweather",
           "fonts_href": "https://fonts.googleapis.com/css2?family=Source+Sans+3&family=Merriweather", "Corner radius": "8px"},
 "images": {"logo": "brand/logo.png", "banner": "brand/banner.jpg"},
 "assets": {"logo": "Riverside_Logo", "banner": "Riverside_Banner", "logo_alt": "Riverside Community Garden", "banner_alt": "Volunteers planting"},
 "components": [
  {"key": "contact", "decision": "reuse", "name": "Contact_Details", "object": "Contact",
   "catalog_match": {"name": "Contact_Details", "why": "same object and the same five fields"},
   "asked": {"question": "Reuse Contact Details as is, extend it, or build new?", "answer": "reuse"}, "reason": "Catalog match on its definition",
   "shape": "metadata"}
 ],
 "pages": [
  {"Page_Label__c": "Your Details", "Description__c": "Tell us who you are. We use it to place you on a team.", "Button_Label__c": "Continue", "condition": null,
   "sections": [
    {"Header_Title__c": "Contact information", "Header_Subtitle__c": "How our coordinator reaches you.", "Header_Icon_Name__c": "utility:user",
     "Section_Frame__c": "box", "Header_Style__c": "outlined", "component": "contact",
     "fields": [
      {"source_id": "tfa_12", "label": "First name", "object": "Contact", "field": "FirstName", "control": "TextInput", "variant": "standard",
       "widths": [5, 5, 12], "required": true, "help": "", "options": [], "placement": "source-object: existing Contact component", "status": "supported", "condition": null}
     ]}
   ]}
 ],
 "emails": {"letterhead": {}, "sample_merge": {}, "confirmation": {}, "saved": {}, "resume": {}},
 "questions": [{"ask": "...", "why": "..."}],
 "notes": ["Design notes shown beside the form on the canvas"],
 "dropped": [{"source_id": "tfa_99", "reason": "no longer collected"}],
 "gaps": [{"feature": "...", "needed": "the exact behavior", "evidence": "source reference"}],
 "decisions": [{"what": "...", "why": "...", "when": "2026-01-15"}],
 "keep": []
}
```

## Top level

| Key | Rule |
|---|---|
| `slug` | The form's short name; the artboard file names start with it. Default: the plan's folder name |
| `form_kind` | `survey`, `application`, `grant`, `registration`, `intake`, `release`, `request`, `feedback` or `other`. With the page count and the counted minutes it picks the form-type row |
| `stages` | Optional. `true` or `false` only when the person chose stages mode against the row; it wins over the row |
| `source.url` | The live source the reviewer opens to compare. No public link: the captured file's path. A brief has `platform` `brief` and no link |
| `source.ir` | form-migrate's `ir.json`, relative to the plan. With it the run checks every source field is in the plan or `dropped`, and that the plan has no more rules than the source |
| `source.screenshot` | Optional full-page screenshot of the source, drawn beside the redesign (uploaded to the canvas like any image) |
| `source.header` | The heading the source prints at the top: `organization`, `tagline`, `label` ("Client Intake") and `logo` (true when it shows one). With the original look, form-design warns when the banner leaves one out or the plan has no logo image |
| `intake.edition` | `paid` or `free`, from the project config. Decides the mapping preference |
| `intake.catalog` | org-catalog's file. Missing: every component carries `reason: "no catalog"` and a question |
| `intake.build_mode` | `metadata` (default when absent) or `records`, picked without asking and stated as an assumption: records mode builds the template and its new or extended components as records and JSON only, with no metadata deploy, so it can be built from chat with a Salesforce connector, after a yes that names the org, once every field it needs has a home (build-template) |
| `intake.source_fidelity` | With a source form: `original` (look like the original: its layout, sections, order, wording and colours) or `optimised` (optimised for Flow Tool Kit). Asked in the first reply, before anything is drawn, or said in the request: "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?", naming the real source (`_shared/standards/asking.md`, With a source form). Required with a source form: the drawing stops without it, and it is never listed in `intake.gap.defaults_taken` |
| `changes_from_source` | Every departure from the original, each `{change, why, kind}`: `kind` `web` for a change the online form forces (a pen signature becomes the built-in signature: printed name, date and the signature pad; the office-use strip is removed), `design` for a Flow Tool Kit design change, allowed only when `source_fidelity` is `optimised`. Shown first in the design notes and told to the partner up front: "Here's what I changed from your original and why" |
| `global_value_answers` | Written by build-template's `globalsets.py` only: `[{set, value, answer, fields, said}]`, each choice that belongs in a global value set, asked on its own: `answer` `asked`, `yes` or `no`, the fields the question named, and the person's words |
| `suggestions` | `[{kind, status}]`, asked, never added (Q59: `signature` and `certify` in one question, `county`; form-migrate's `suggestion` findings): `proposed` while asked on the For you to decide board, never in `pages` (the run writes each one the plan lacks, and the draft goes on); then `approved`, with its section added to `pages`, or `declined`, by the person; build-template builds nothing while one is neither |
| `intake.program` | The program the form serves, when the source, the brief or the person names one: `name`, `url` and `voice` (brand-kit's program voice file). Its words lead the form's copy; absent, the organization's general voice does |
| `intake.gap` | The gaps and what was taken for each (form-design's references/before-drawing.md, step 8): `asked` lists only what blocks the build, `defaults_taken` every assumption, by name; `confirmation`, `emails`, `save_progress`, `header`, `reviewers` and `other` hold what was settled. The copy, the emails and the row settings are written from it. Written once; ftk-start may write it before form-design runs |
| `intake.brand` | No brand named: where a kit was looked for (`looked`: `account` or `not possible`), who the form is for (`organization`), the kits `found` (`title`, `owner`, `by`, `link`), the person's `answer` and where it came from (`yes`). A plan with a kit and no yes is refused. `brand-kit.md`, A new design with no brand named |
| `intake.workstream` | The form's program or area ("Volunteers", "Grants"); build-template files components under it |
| `style` | Colors, fonts and corner radius as the canvas draws them. `form_style` (Style Editor Basic values) defaults to Borders `#8A8A8A`, Border thickness, Text size and Input size 150%, Field spacing 125% |
| `style.brand_kit`, `heading_color`, `button_radius`, `heading_weight` | Written by brand-kit's `plan-style`: the kit's slug, and its heading color, button corners and heading weight, drawn on the canvas and put on the form |
| `style.section_band` | With the original look, the source's colored section headings as bands: `{"background", "text"}` (hex). Written as the Style Editor's heading surface and title color (`--ftk-heading-background`, `--ftk-header-title-color`) and drawn and built as Classic headers on that surface: the run writes `Header_Style__c` classic, because Title on Border paints no heading background. Its look follows the source's headings: `radius` (default `0px`, a square band; Flow Tool Kit's Header corners, `--ftk-header-radius`, otherwise fall back to the Corner radius and round it), `uppercase` (`--ftk-heading-text-transform`) and `letter_spacing` (`--ftk-heading-letter-spacing`). The heading size stays the theme's and Form Styles' (Classic: 1.25rem times the Text size) unless the source prints another (`font_size`, `--ftk-font-size-heading`); capitals at that size read larger than the house headings, so `uppercase` without `font_size` is a warning |
| `style.theme` | Only for a form on a Form Theme other than the packaged Form Default, or on a Form Default an admin gave a heading background: the theme's row from the org, as the read the check or the build prints gives it (`FlowToolKit__Form_Theme__mdt`, public custom metadata: one read, in chat too; saved whole, blank values included). A theme's heading background, gradient and colors, and its form and section backgrounds inside a component, come before the form's own, so headings are drawn and measured with them; a theme the plan names and does not hold stops, and so does one with a picture behind a heading. The build compares it with the org before it writes |
| What is behind a heading | *Written by the run* in `styleTokens`: no band (`--ftk-heading-background` transparent), the card's own color and no section color, where the plan sets none, so an org's Form Style defaults cannot put a band or a dark card behind a heading the canvas drew without one. A new form gets Form Default by name, whatever the org gives new forms |
| `images` | Local image files the canvas shows, relative to the plan: `logo`, `banner`, drawn only when `assets` names it. No banner: the package photo stands in |
| `assets` | The logo, banner and tile: an Asset File name (with or without its prefix; build-template looks the prefix up) or, for the logo and banner, an `https://` link |
| `emails` | [plan-components-emails.md](plan-components-emails.md), Emails |
| `payment` | `{"required": true, "condition": <a rule>}`: the template's Payment Required and Payment Conditions. Without `condition`, every submission pays. The rule has the page-rule shape, on Form Submission fields. The canvas draws a marked payment placeholder after the last page (on the review screen in stages mode); guests need Read on Payment Conditions and every field the rule reads |
| `url_parameters` | `[{"param": "pv1", "field": "Shift__c"}]`: the template's URL Parameter Mapping, so a link can fill a field. Parameters: `pv1` to `pv9`, `utm_source`, `utm_content`, `utm_medium`, `utm_term`, `utm_campaign`, `payment_intent`, `eventType`. Never `sourceId`: the form reads it by itself. Never a resume link: the package reads `resume` on its own. Listed in the canvas's design notes; guests need Edit on each field |
| `no_email_reason` | Why a form has no confirmation email (it collects no email, or it is anonymous) |
| `canvas_url` | The review canvas's link, recorded once the canvas is created |
| `brand_board` | Optional: `headline`, `tone`, `copy` (paragraphs), `swatches` ([name, color, role]) for the brand artboard |
| `notes`, `questions`, `dropped`, `gaps`, `decisions` | As named. `questions` holds anything only the person can settle: proposed new fields, placeholders, add-ons, structure changes |
| `keep` | Names the run must not change: Form Template field API names, `banner.layout`, `banner.placement`, `Estimated_Time__c`, `Button_Label__c`; `Header_Style__c` (a framed Classic header with a subtitle otherwise becomes Title on Border; on a form with section bands, Title on Border becomes Classic); `Header_Icon_Name__c` (an icon on a band in the brand color is otherwise left off, because nobody can see it); `custom_address` when the partner asked for an address kept in separate questions instead of the Address component (the reason in `decisions`) |
| `form_type`, `styleTokens`, `rich_text_scale` | *Written by the run.* `long` or `short` for build-template's switches; the saved `--ftk-` tokens; the factor stored rich text is scaled by |
| `build.permission_set`, `build.review_page` | *Written by build-template*, as its plan-keys.md says |

## Template

| Key | Rule |
|---|---|
| `Name` | The form's title, shown in the banner |
| `Offline_Message__c` | The closed message, shown as stored (no merge tokens) when the form is inactive or outside its dates. *Written by the run when missing*, in both modes: "<Name> is not currently accepting responses. Contact us if you have any questions." Edit or replace it on the design; it stays editable in Salesforce |
| `Confirmation_Page_Message__c` | Written at 16px with no `line-height` (Salesforce drops it): two or three paragraphs when optimised; with the original look, the source's own, or one written from the form and everything else given, with no process promise none of them confirms. The run stores it scaled by the Text size (24px at 150%) because the package's font scale does not reach an inline size; the canvas draws it back at 16px |
| `Review_Page_Subtitle__c`, `Email_Template_Body_Confirmation__c` | Optional. Left out, the build writes the review line ("Check your answers below, then choose <the submit button>.") and the email body from the confirmation email drawn on the canvas, or from the confirmation message when the form sends none. Never blank, never the package's stock text |
| `Submit_Button_Label__c` | One of: Submit, Submit Form, Submit Survey, Submit Application, Submit Registration, Submit Payment, Save, Save Proposal, Register, Apply Now, Update. Default from the kind |
| `banner` | `subtitle`, `tags` ("2027 season; About 10 minutes"), optional `image: false`. With the original look a time stays word for word, as the source prints it; optimised, it is replaced by the counted range. *Written by the run:* `layout` and `placement` (stages mode: overlay, `header`; else compact, `singleCardHeader`; `split` only when named), `height` small, `title` |
| Row settings | *Written by the run:* `Stages_Mode__c`, `Allow_Save_Progress__c`, `Enable_Review_Screen__c`, `Send_Save_Progress_Email__c`, `Attach_PDF_Confirmation__c`, `Buttons_Position__c`, `Button_Alignment__c`, `Hide_Stage_Indicator__c`, `Stage_Indicator_Type__c`, `Stage_Mode_Layout__c` |
| Email names | *Written by the run* from `emails`: `Email_Template_Name_Confirmation__c`, `Send_Confirmation__c`, `Recipients_Confirmation_Email__c`, `Email_Template_Name_Saved__c` (ordinary pages with Save Progress), `Email_Template_Name_Resume_Form__c` (stages mode) |
| `Enable_Form_Analytics__c` | Set it when the organization wants answer charts and reports (surveys) |

## Pages and sections

| Key | Rule |
|---|---|
| `Page_Label__c` | Meaningful, never Welcome |
| `Description__c` | At least two sentences, except with the original look: only the source's words (`description_source`), or none. Shown on the stages overview only |
| `Page_Title__c`, `Details__c`, `Page_Footer__c` | Page rich text: the first two above its sections, the last below them |
| `Button_Label__c` | Ordinary pages: Continue (written by the run). Stages mode: the overview row's start label (empty means Start Step; Learn More or Get Started for an About page). Allowed: Continue, Submit, Save, Submit Form, Submit Application, Save Proposal, Apply Now, Learn More, Get Started, Start Step |
| `Estimated_Time__c` | *Written by the run*, counted from the questions. With the original look and a total time the source states in the banner ("About 20 minutes"; a range counts as its larger number), the counted minutes are scaled to add up to that total, each page at least 1 minute. The form-type row counts these written minutes |
| `header` | `{title, subtitle, icon, style}`; Stacked (`hero`) has `kicker`, `lead`, `tags`, `tags_position`, `footer`. Written by the run with `page_headings` (form-type rules) |
| Section `Header_*`, `Section_Frame__c`, `Divider_*` | Form Template Page Section fields (frame `box`, `shadow`, `clean`; header `outlined`, `classic`, `classicSpread`, `card`, `hero`). A section with fields has a frame; `clean` only for a headerless follow-up to a shared block, or a note. *Written by the run when missing:* `Title__c`, `Show_Header__c` false for untitled, `Header_Style__c` (outlined; classic on a form with section bands, or with no frame), `Top_Margin__c` `slds-m-top_xx-large` and `Bottom_Margin__c` `slds-m-bottom_none` (frames 68px apart) |
| `outside_frame` | Why a headerless, unframed section under a framed one stands outside it. Without it its questions belong in that frame's `fields`, each rule its own `condition` |
| `title_number` | Why a title has its number twice ("1 Section 1"), (the person typed it so). Without it a badge's number beside words saying it stops the run |
| `component` | The key of its entry in `components` |
| `divider_above` | A simple divider above the section's fields, between groups of one block (contact details, address, language): `line` or another Divider Style. The run writes the section's own divider: `Field_Set_Show_Divider__c`, `Divider_Position__c` `top`, `Divider_Style__c` |
| `Header_Subtitle__c`, `subtitle_source` | The section's one-line subtitle. With the original look only the source's words, copied into `subtitle_source`; a source with no subtitle has none |
| `component_type`, `source_table` | `Repeater` or `Table`: the section repeats its fields as rows (build-template sets `Component_Type__c` from it, with `Min__c`, `Max__c`, `Enable_New_Action__c`, `New_Action_Button_Label__c`, `Table_Row_Style__c` as written on the section). `source_table` true marks a block the source prints as a table; with the original look it is a `Table` section, keeping the column headers. Every Table, at any fidelity, gets build-table's defaults (row indicators off, plain rows, New, Edit and Delete on), unless the section says otherwise. One source column stays one column: a name the source prints in one column is the record's `Name`. build-template builds a Repeater or Table section only with the keys build-repeater's or build-table's `section` command wrote, `checked` among them |
| `checked` | Written by a script, never by hand: `{by, verdict, keys, sha256}`, the record that the owning skill's check passed. On a Repeater or Table section, `repeater.py` or `table.py` `section` writes it with the keys it covers; on a `shared-new` or `extend` component, `component.py check-plan` writes it on the entry. build-template refuses the section or component while it is missing, or after a covered key changes |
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
| `meaning_check` | On a `new_field` question: `{"rejected": [{"field", "why"}]}`, each existing field the meaning check named and why it does not fit (wrong type, wrong values, a different meaning) |
| `add_values` | On an existing picklist field that otherwise fits: the planned options it lacks, which the plan adds to the field and to the record type the form uses, after the build's one yes. Only the ones it lacks: a value it already has, in another case too, is refused, unless `field_values`, read from the org, shows it missing, or `record_type_values` shows that only the record type lacks it (then it is offered to the record type and the field stays as it is). On a field with a `value_set` the value goes in that global value set, after its own yes. Never on a scale field, or on a field that offers none of the options: that is a new field |
| `record_type_values`, `value_set`, `restricted` | On an existing picklist field, optional, read from the org: the values of the record type the form uses (always with `field_values`, the field's own); the global value set's API name when the field's file holds only that name (`valueSetName`); whether the picklist is restricted |
| `field_type`, `field_values` | On an existing field, optional: its type (`Picklist`, `MultiselectPicklist`, `Checkbox`, `Text` ...) and its picklist values as the org has them. The design check uses them (else, for a packaged Form Submission field, the package's own list) to refuse a field whose type or values do not fit the question |
| `required_change` | On a field whose `required` differs from the source's (`ir.json` `fields[].required`): the person's confirmed answer and reason in a few words ("the person keeps it optional: some volunteers never give it"). Until answered, a question in `questions` names the source id. A signature pad is the exception: the run writes it required and lists `signature_required` in `intake.gap.defaults_taken`, unless the source says it is optional; `required_change` holds the person's answer when they want it optional |
| `sensitive` | `{category}` on a field form-migrate marked sensitive (`ir.json` `fields[].sensitive`), optional. The field is built as the partner asked: never a question in `questions`, never a safer substitute, never dropped for being sensitive. Guest security gets at most one line in the plan |
| `control` / `variant` | As the design system README writes them: TextInput, FormattedInput (`email`, `phone`, `url`), Picklist (`standard`, `radio`, `radiobuttons`, `separatedbuttons`, `surveybuttons`, `visualpicker` ...), MultiPicklist, Checkbox (`attestation` for a consent), NumberInput (`currency`), TextArea, DateInput, Address (variant `Address` is the row that draws the component: the compound field, or `Id` for an address in separate fields. All five parts follow it, variants `Street`, `City`, `State`, `PostalCode` and `Country`, each on its field and never drawn alone: without them the package draws no address or one blank box. The row's `required` is what the form enforces on every part (never a part's own flag), so the row is required when any part is. draw_plan.py adds the parts of a standard address field such as `MailingAddress`; build-template builds an address among other fields as its own address section), Repeater, SignaturePad, ImageUpload (one photo), FileUpload (documents), Lookup |
| `widths` | Columns at large, medium, small. Large may be `"shrink"`: content width, so the next field follows on the same row (an "Other" write-in beside its choices) |
| `source_row` | With the original look, the line the source prints the field on (1, 2, 3 on each page). The fields of one line share one grid row: their large widths add up to 12 |
| `columns` | Choice fields: how the options lay out (`picklistColumnsSize__c`): `auto` wraps at content width (side by side), `grow` fills one row, a number sets the columns. Six or fewer short options: `auto`, original look too, unless `keep` has `columns`; a longer multi-select: 1 |
| `placeholder` | The input's placeholder (`placeholder__c`), for a write-in whose label is hidden |
| `source_label`, `label_change` | The label as the source prints it, when form-migrate's `label_as_printed` is not there (a photo); with the original look the field's `label` is these words, "(optional)" included, unless `label_change` says why the partner changed it |
| `in_table` | `false` on a Table section's question asked only in its add and edit window, not shown as a column (`columnVisibility__c` `hidden`): a table can ask more than its columns show |
| `added` | `true` on a question the source does not ask. With the original look it needs a `changes_from_source` entry with its `source_id` and `approved` true |
| `help_source` | With the original look, the help text the source prints under the question; help text the source does not print is left out |
| `options` | Stored values as strings, or `{"label", "value"}`. `option_descriptions`: `{value: explanation}`, only when the source supplies the words |
| `attestation_text` | A consent's statement beside its checkbox |
| `repeater` | `{columns: [{source_id, label, type, options, required, widths}], newButtonLabel, recordTitle, max}` |
| `config` | Package settings for the field (`acceptedFormats__c`, `referenceTo`, `objectLabel` ...). *Written by the run when missing* on a TextArea: `textAreaMinHeight__c` `120px` |
| `placement` | Starts `source-object:`, `mapped:` or `submission:` with the reason in a few words |
| `status` | `supported`, `verify` or `gap` (a gap is also in `gaps`) |
| `label_hidden` | `true` when the section's text asks the question |
| `ux_only` | `true`: saved to no record (form-type-rules) |

## Rules

Every page, section and field rule has the shape build-template builds exactly:

```json
{"label": "Other pronouns chosen", "show_when": "Pronouns is Other", "object": "Form_Submission__c", "mode": "showWhen", "type": "AND",
 "conditions": [{"field": "FlowToolKit__Contact1_Pronouns__c", "operator": "==", "value": "Other", "source_id": "b7"}]}
```

- `label`: the purpose in plain words, at most 40 characters, never an API name. Form Builder lists rules by it.
- Operators: `==`, `!=`, `CONTAINS`, `INCLUDES`, `EXCLUDES`, `<`, `>`, `<=`, `>=`, and `TRUE`, `FALSE`, `BLANK`, `NOTBLANK` (no value).
- One condition per allowed value, joined by `OR`; `INCLUDES` for a multi-select controller; `TRUE` for a checkbox. Two controlling questions ("Other in either list"): one condition per field and value, `OR`. Mixed logic: `type` `CUSTOM` with `custom` `"(1 OR 2) AND 3"`.
- A rule that governs a whole section goes on the section, not on each field.
- Only the source's rules: never add one the source does not have.

## Components and emails

`components` and `emails`, key by key: [plan-components-emails.md](plan-components-emails.md).
