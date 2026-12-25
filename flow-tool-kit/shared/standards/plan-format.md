# plan.json

The design as data, at `_forms/<slug>/plan.json`, and the contract between skills: form-design writes the file and keeps this page current; every skill that reads the file reads this copy. Real Salesforce API names and the design system README's stored values, so build-template builds it without interpretation. Keys a reader does not know are ignored: add rather than rename.

You write the design part; form-design's `draw_plan.py` writes the rule-decided part (*written by the run* below) and reports each value it changes. A value you set on purpose that the run would otherwise change goes in `keep`.

The pages, sections, fields and rules, key by key: [plan-pages-fields.md](plan-pages-fields.md). `components` and `emails`, key by key: [plan-components-emails.md](plan-components-emails.md).

**Contents**

- The example
- The form and its source
- What was answered or assumed
- The look
- Emails, payment and links
- What the run and the build keep
- Template

## The example

Copy its shape (invented). Contributors only (repository, never installed): fuller ones are `three-page-application`, `converted-two-page` (with its `ir.json`) and `survey-one-page` in `tests/skills/form-design/fixtures/`.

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

## The form and its source

| Key | Rule |
|---|---|
| `slug` | The form's short name; the artboard file names start with it. Default: the plan's folder name |
| `form_kind` | `survey`, `application`, `grant`, `registration`, `intake`, `release`, `request`, `feedback` or `other`. With the pages and minutes it picks the form-type row |
| `stages` | `true` or `false` only when the person chose against the row; it wins |
| `source.url` | The live source. No public link: the captured file's path. A brief: `platform` `brief`, no link |
| `source.ir` | form-migrate's `ir.json`, relative to the plan. With it the run checks every source field is in the plan or `dropped`, and that no rule is added |
| `source.screenshot` | The source's screenshot, drawn beside the redesign |
| `source.header` | The heading the source prints at the top: `organization`, `tagline`, `label` ("Client Intake") and `logo` (true when it shows one). Original look: the draw warns when the banner or the logo leaves one out |
| `changes_from_source` | Every departure from the original, each `{change, why, kind}`: `kind` `web` for a change the online form forces (a pen signature becomes the built-in one; the office-use strip is removed), `design` for a design change, allowed only when `source_fidelity` is `optimised`. Shown first in the design notes. One with `seen_text` is the draw's own (a source text left out): never edit it |

## What was answered or assumed

| Key | Rule |
|---|---|
| `intake.edition` | `paid` or `free`, from the project config. Decides the mapping preference |
| `intake.catalog` | org-catalog's file. Missing: every component carries `reason: "no catalog"` and a question |
| `intake.library` | The library spec_plan.py read; `library_declined`: Not now to its offer |
| `intake.build_mode` | `metadata` (default when absent) or `records`, picked unasked and stated as an assumption: records mode builds the template and its components as records and JSON, no metadata deploy, so chat builds it with a Salesforce connector after a yes naming the org, once every field has a home (build-template) |
| `intake.source_fidelity` | With a source form: `original` (its layout, sections, order, wording and colours) or `optimised` (optimised for Flow Tool Kit). Asked in the first reply, before anything is drawn, or said in the request (`asking.md`, With a source form). Required then: the drawing stops without it; never in `intake.gap.defaults_taken` |
| `intake.program` | The program the form serves, when the source, the brief or the person names one: `name`, `url` and `voice` (brand-kit's program voice file). Its words lead the copy; absent, the organization's voice |
| `intake.gap` | The gaps and what was taken for each (form-design's references/before-drawing.md, step 8): `asked` lists only what blocks the build, `defaults_taken` every assumption, by name; `confirmation`, `emails`, `save_progress`, `header`, `reviewers` and `other` hold what was settled. The copy, the emails and the row settings are written from it. ftk-start may write it first |
| `intake.brand` | No brand named: where a kit was looked for (`looked`: `account` or `not possible`), who the form is for (`organization`), the kits `found` (`title`, `owner`, `by`, `link`), the person's `answer` and where it came from (`yes`). A plan with a kit and no yes is refused. `brand-kit.md`, A new design with no brand named |
| `intake.workstream` | The form's program or area ("Volunteers", "Grants"); build-template files components under it |
| `suggestions` | `[{kind, status}]`, asked, never added (Q59: `signature` and `certify` in one question, `county`; form-migrate's `suggestion` findings): `proposed` while asked on the For you to decide board, never in `pages` (the run writes each one the plan lacks, and the draft goes on); then `approved`, with its section added to `pages`, or `declined`, by the person; build-template leaves out one that is neither, and its question names it. A brief's suggested section is `{kind: section, section, title, why, status}`, a card on that board |
| `global_value_answers` | Written by build-template's `globalsets.py` only: `[{set, value, answer, fields, said}]`, each choice that belongs in a global value set, asked on its own: `answer` `asked`, `yes` or `no`, the fields the question named, and the person's words |

## The look

| Key | Rule |
|---|---|
| `style` | Colors, fonts, corners drawn; the build saves only what was asked, else the org's Form Style shows (issue 540), all of it if the org saves none (556). `form_style` (Style Editor) defaults: the package's own (issue 664) |
| `style.brand_kit`, `heading_color`, `button_radius`, `heading_weight` | Written by brand-kit's `plan-style`: the kit's slug, and its heading color, button corners and heading weight, drawn and built |
| `style.section_band` | With the original look, the source's colored section headings as bands: `{"background", "text"}` (hex). Written as the Style Editor's heading surface and title color (`--ftk-heading-background`, `--ftk-header-title-color`), drawn and built as Classic headers on it: the run writes `Header_Style__c` classic, because Title on Border paints no heading background. |
| `style.section_band`, its look | Follows the source's headings: `radius` (default `0px`, square: `--ftk-header-radius`, which otherwise falls back to the Corner radius), `uppercase` (`--ftk-heading-text-transform`) and `letter_spacing` (`--ftk-heading-letter-spacing`). The heading size stays the theme's and Form Styles' unless the source prints another (`font_size`, `--ftk-font-size-heading`); `uppercase` without it warns |
| `style.theme` | Only for a Form Theme other than the packaged Form Default, or a Form Default an admin gave a heading background: the theme's row from the org, by the read the check or the build prints (`FlowToolKit__Form_Theme__mdt`, public custom metadata: one read, in chat too; saved whole, blank values included). A theme's heading background, gradient and colors, and its form and section backgrounds inside a component, come before the form's own; a theme named and not held stops, as does a picture behind a heading. The build compares it with the org before it writes |
| What is behind a heading | *Written by the run* in `styleTokens` and drawn: no band (`--ftk-heading-background` transparent), the card's own color, no section color. A new form gets Form Default by name |
| `images` | Local image files the canvas shows, relative to the plan: `logo`, `banner`, drawn only when `assets` names it. No banner: the package photo stands in |
| `assets` | The logo, banner and tile: an Asset File name (with or without its prefix; build-template looks the prefix up) or, for the logo and banner, an `https://` link |
| `pictures_not_found` | Written by the draw: the logo or banner whose Asset File nobody has seen in the org; the canvas and the reply say it is not on the form yet |
| `brand_board` | Optional: `headline`, `tone`, `copy` (paragraphs), `swatches` ([name, color, role]) for the brand artboard |

## Emails, payment and links

| Key | Rule |
|---|---|
| `emails` | [plan-components-emails.md](plan-components-emails.md), Emails |
| `no_email_reason` | Why a form has no confirmation email (no email asked, or anonymous) |
| `payment` | `{"required": true, "condition": <a rule>}`: the template's Payment Required and Payment Conditions. No `condition`: everyone pays. `{"required": false, "later": true}`: left for later: only card questions go; `only_for_it`: billing ids the person left out. `amount` (`{"source_id", "label", "field"}`): the charge's question, saved on `FlowToolKit__Amount__c` on the person's yes. |
| `payment`, an amount worked out | By a Flow Section or custom component, or given by a prefill flow (`"prefill": {"flow", "fills": ["<source_id>"]}`): Payment Required stays off until that is in the org and on. Rule: the page-rule shape, on Form Submission fields. Guests need Read on Payment Conditions and the rule's fields |
| `url_parameters` | `[{"param": "pv1", "field": "Shift__c"}]`: the template's URL Parameter Mapping, so a link can fill a field. Parameters: `pv1` to `pv9`, `utm_source`, `utm_content`, `utm_medium`, `utm_term`, `utm_campaign`, `payment_intent`, `eventType`. Never `sourceId` or a resume link: the package reads both. Guests need Edit on each field |
| `canvas_url` | The review canvas's link |

## What the run and the build keep

| Key | Rule |
|---|---|
| `notes`, `questions`, `dropped`, `gaps`, `decisions` | As named. `questions`: what only the person can settle (proposed new fields, placeholders, add-ons, structure changes) |
| `keep` | Names the run must not change: Form Template field API names, `banner.layout`, `banner.placement`, `banner.title`, `Estimated_Time__c`, `Button_Label__c`; `Header_Style__c` (a framed Classic header with a subtitle otherwise becomes Title on Border; on a form with section bands, Title on Border becomes Classic); `Header_Icon_Name__c` (an icon on a band in the brand color is otherwise left off) |
| `keep`, as the person chose | `custom_address` when the partner asked for an address in separate questions (the reason in `decisions`); `billing` (its address stays while the payment waits) and `one_box` (two people's questions in one box) |
| `past_limit`, `at_first`, `page_split`, `long_pages` | *Written by the run* for the reply and the notes board, in px as drawn: a control past its limit, asked or offered, a page made two, one still too long. The build reads the question's own control and the pages, never these |
| `form_type`, `styleTokens`, `rich_text_scale` | *Written by the run.* `long` or `short` for build-template's switches; the saved `--ftk-` tokens; the factor stored rich text is scaled by |
| `build.permission_set`, `build.review_page` | *Written by build-template*, as its plan-keys.md says |

## Template

| Key | Rule |
|---|---|
| `Name` | The form's title, shown in the banner |
| `Offline_Message__c` | The closed message, shown as stored (no merge tokens) when the form is inactive or outside its dates. *Written by the run when missing*, in both modes: "<Name> is not currently accepting responses. Contact us if you have any questions." Editable on the design and in Salesforce |
| `Confirmation_Page_Message__c` | Written at 16px with no `line-height` (Salesforce drops it): two or three paragraphs when optimised; with the original look, the source's own, or one written from the form and everything else given, with no process promise none of them confirms. The run stores it scaled by an asked Text size (24px at 150%), as the package's font scale does not reach an inline size; the canvas draws 16px |
| `Review_Page_Subtitle__c`, `Email_Template_Body_Confirmation__c` | Optional. Left out, the build writes the review line ("Check your answers below, then choose <the submit button>.") and the email body from the confirmation email drawn on the canvas, or from the confirmation message when the form sends none. Never blank, never the package's stock text |
| `Submit_Button_Label__c` | Any words; Submit, Submit Form, Submit Survey, Submit Application, Submit Registration, Submit Request, Submit Report, Submit Payment, Save, Save Proposal, Register, Apply Now, Update. Default from the kind |
| `banner` | `subtitle`, `tags` ("2027 season; About 10 minutes"), optional `image: false`. With the original look a time stays word for word, as the source prints it; optimised, it is replaced by the counted range. *Written by the run:* `layout` and `placement` (stages mode: overlay, `header`; else compact, `singleCardHeader`; `split` only when named), `height` small, `title` |
| Row settings | *Written by the run:* `Stages_Mode__c`, `Allow_Save_Progress__c`, `Enable_Review_Screen__c`, `Send_Save_Progress_Email__c`, `Attach_PDF_Confirmation__c`, `Buttons_Position__c`, `Button_Alignment__c`, `Hide_Stage_Indicator__c`, `Stage_Indicator_Type__c`, `Stage_Mode_Layout__c` |
| Email names | *Written by the run* from `emails`: `Email_Template_Name_Confirmation__c`, `Send_Confirmation__c`, `Recipients_Confirmation_Email__c`, `Email_Template_Name_Saved__c` (ordinary pages with Save Progress), `Email_Template_Name_Resume_Form__c` (stages mode) |
| `Start_Date__c`, `Close_Date__c`, `window_from` | Open and close (ISO 8601 with a zone); outside them the closed message shows. `window_from`: `source` or `said: <their words>` (a brief: said); never invented |
| `Enable_Form_Analytics__c` | Set it when the organization wants answer charts and reports (surveys) |
