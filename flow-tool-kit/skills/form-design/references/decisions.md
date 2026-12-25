# Decisions, in the order they constrain each other

In Claude Code you make these while writing the plan; in chat the spec run makes them for the first canvas. After it, open the part a change needs. `draw_plan.py` refuses a decision that breaks a rule and names the fix, so this page holds what a script cannot decide.

**Contents**
- 0. The original first
- 1. The form's kind and its pages
- 2. Field shape
- 3. Where answers save
- 4. People, Accounts and households
- 5. Components and the reuse question
- 6. The shape of a component
- 7. Escape hatches
- 8. Layout
- 9. Copy
- 10. Emails
- 11. Surveys and anonymity
- 12. The answers PDF
- 13. Support status

## 0. The original first

With `intake.source_fidelity` `original`, the draft keeps the source's pages, sections, order, wording, colors and layout, and adds nothing the source does not show.

- **Every address is Flow Tool Kit's Address component,** in both looks, unless the partner asks for a custom one (`keep` `custom_address`, the reason in `decisions`). An apartment goes on the Street line; County goes in its own section beside it.
- **Words of the source's own** for a subtitle, a page description or help text go with `subtitle_source`, `description_source` or `help_source`.
- **A value the build needs** (a household's name) is derived in the conversion, never asked.
- **Every departure is a `changes_from_source` entry** with its reason: `web` for what the online form forces, `design` for a Flow Tool Kit design change, made only when the partner chose optimised. A question the partner agrees to add carries its `source_id` and `approved` true.

## 1. The form's kind and its pages

Choose `form_kind`; the run writes the header, buttons, indicator and first page of its row in the form-type rules.

- **Original look:** keep the page count; a one-page form stays one page. Offer another structure as a question.
- **Optimised:** the house structure applies, and each page change is a listed design change.
- **A required flag you want to change** is a question for the person. Record the answer as the field's `required_change`.

## 2. Field shape

Go row by row against the source.

- **One question stays one field,** with the source's options and words, and a block asks only the parts the source asks. A component that asks more or less than the source is a question, not the design.
- **A signature is required,** an assumption listed with the draft, unless the source says it is optional.
- **A repeating block is a `Repeater`.** With the original look, a block the source prints as a table (a header row over blank rows) is a **Table section** (`component_type` `Table`, `source_table` true), one source column to one column. A question asked only in its edit window has `in_table` false.
- **Separate check boxes that are the choices of one question** (days of the week, roles) are one multi-select: give each box the question's printed words in `choice_of`, and the run joins them. A consent box is never joined.
- **Every consent stays,** one per section, with a link in its text kept there.

## 3. Where answers save

- **A question about a record of a known object** (name, email, phone, organization, address) goes on a component built on that object, on either edition, with **Form Template Mapping** to the Form Submission field it stands for. A free org has Account, Contact, Lead, Case and Campaign; on paid, the partner's own objects too.
- **Long answers, rich text, survey responses, fields that drive the form,** and questions about any other object stay on Form Submission.
- **On Form Submission the run climbs a ladder** for every question marked `new_field`: a packaged named field for the same thing, then a packaged generic slot of its type, then a new field, listed in `questions`. It prints each move.
- **Before a question keeps a new field,** run the meaning check, `python3 ../../shared/lib/fieldmeaning.py <catalog.json> --plan _forms/<slug>/plan.json`, use the field that already means the same, and say which and why. Record each one ruled out, with the reason, in `meaning_check.rejected`, so the run does not use it.
- **A missing choice is added to the field** (`add_values`), never swapped for another ([extending-the-org.md](../../../shared/standards/extending-the-org.md)). None of it is asked: decide, draw it, and say it in one line of the assumptions, with how many new fields are left.
- **A question is never left out** for want of a field: propose one.
- **`placement`** starts `source-object:`, `mapped:` or `submission:`, with the reason. Record the org's values for one of its own fields as `field_values`.
- Conversion rows by hand (Transform) are only for calculated or combined values, Campaign Members and record types.

## 4. People, Accounts and households

Read the catalog's `conversion` first: the org type decides what a section of people means ([org-types-and-households.md](../../../shared/standards/org-types-and-households.md)).

| The org | A form that saves people |
|---|---|
| Regular Salesforce (Sales Cloud, custom) | Account conversion, and Contact 1 Add to Account. No household, and no household name question |
| NPSP or Nonprofit Cloud with the Flow Tool Kit extension | The household is the Account, the head is Contact 1, members are a repeater converting as `Contact2`. The extension names the household, so never ask for its name |
| The same without the extension | Recommend installing it before drawing a household. Declined: the template only, with no people conversion |

One template builds one Account: with a household, keep the employer as an answer.

## 5. Components and the reuse question

Reuse is about Form Components, the blocks of questions many Form Templates share; a Form Template is this one whole form. Compare every section with the catalog.

- **A match** (same object and most fields, or the same purpose): **draw your recommendation and ask after the draft, naming it**, multiple choice, all matches together: "'Your details' matches *Contact Details*, which lacks *Website*. A. Extend it with Website (recommended) B. Reuse it as is C. Build new". Record it in `catalog_match` and `asked` as `{question, recommended, answer: ""}` until the person answers; build-template refuses an unanswered match.
- **Decisions:** `reuse`, `extend` (a new version under its own `new_name` plus `add_fields`; the original stays), `shared-new`, `form-only`, `flow-section`, `custom-lwc`.
- **`update` changes the original for everyone.** It is never the default and never part of the reuse question: offer it only as its own question that names every template and component it reaches, and never on a packaged component.
- **A header whose words change per form** lives on the page section, never in the component.

## 6. The shape of a component

For every `form-only`, `shared-new` and `extend` component, take the recommended shape, state it in one plan line, and record `shape` and `shape_asked` with an empty `question` ([component-shapes.md](../../../shared/standards/component-shapes.md)):

- **JSON on the section** by default.
- **One record component** when reuse is known now: the plan places the same block in more than one place, or the catalog shows the same questions built in place on other templates.
- **Metadata** only when the person asks.

Ask about sharing only on a signal: the person needs several related forms, or finishes one and starts the next.

## 7. Escape hatches

For each custom script, calculation or workaround the source reports, pick the first that does it:

1. **A native control or setting:** people pick the answer themselves, or a formula field works the amount out.
2. **A Flow Section** (`decision` `flow-section`, `build` `build-flow-section`, section `Component_Type__c` `Flow` with `FlowApiName__c`), for lookups, branching on org data or calculations across records.
3. **A custom LWC section** (`decision` `custom-lwc`, `build` `build-custom-lwc`, `Component_Type__c` `Lightning Web Component` with `lwcComponentName__c`), for an interaction no control covers.

Offer each Flow Section or LWC as a named add-on in `questions`: what it does, why the template alone cannot, and what the form does without it. It is a file somebody deploys, so it is never a yes to ask for in chat. Drop source-only plumbing (spam timers, script hooks) and say so.

## 8. Layout

With the original look:

- **Rows:** each field records the source line it is on (`source_row`), and the fields of one line share one grid row, their large widths adding up to 12. Known-length answers (a date, a phone, a ZIP) stay narrow; an email takes the room.
- **Labels** are the source's words, "(optional)" included (`label_as_printed` or `source_label`).
- **Choices side by side stay side by side** (`columns` `auto`), and an "Other" write-in sits on their row: the choices at width `shrink`, the write-in with `label_hidden` and a `placeholder`.
- **Section headings** follow the source: `style.section_band` with `radius`, `uppercase` and `letter_spacing` as printed.
- **Groups of one block** are separated by a divider (`divider_above`) when the source separates them.

Otherwise pick controls from the data type first, then widths from the expected answer, then frames and headers by the house rules.

## 9. Copy

With the original look every text is the source's, word for word. Optimised copy is in the organization's voice (the brand kit's tone and the program page's words):

- **Every page a `Description__c`** of two sentences or more: what the page asks, then why or what to have ready.
- **Every titled section a one-line subtitle** that gives its context, never the title again. None when the library's `help.density` is clean.
- **The confirmation message,** two or three paragraphs: thanks, why it matters, what happens next and when, and a contact. In chat it never says an email is coming: chat leaves the emails off.
- **Unknown facts** are `[bracketed placeholders]`, each in `questions`. Merge fields are `{{Field_API_Name__c}}`.

In either look, when the source gives no confirmation text, write a good confirmation message, and a confirmation email when the form collects an email, from the form and everything else you were given. Promise no review, call or time none of it confirms; never the package's stock text, and never blank. The run writes a closed message (`Offline_Message__c`) when there is none.

## 10. Emails

Lightning Email Templates on Form Submission, merging its direct fields only:

- `emails.confirmation` for every form that collects an email;
- `emails.resume` for a long form in stages mode, the **Email me a resume link** button's email;
- `emails.saved` for an ordinary form with Save Progress on.

Both resume emails link their button to **`{{FlowToolKit__Internal_Resume_Link__c}}`**, which the package builds.

## 11. Surveys and anonymity

- **A survey question section** is a Survey Section (`Survey_Section__c`); a grid of statements is a Likert section. Turn on **Enable Form Analytics** when they want charts of the answers.
- **An anonymous survey** adds the packaged **Anonymous** field (`FlowToolKit__Anonymous__c`), which hides and clears identifying answers and skips Contact and Lead creation. Truly anonymous means a public site's guest link for everyone, with Save Progress, Autosave, the Save Progress email and uploads off. A signed-in respondent is still recorded as the record's creator: tell the person.

## 12. The answers PDF

A long form attaches a PDF of its answers to the confirmation email (`Attach_PDF_Confirmation__c`), and empty sections leave themselves out. When the source has a printed layout of its own, offer a **DynamicPDF** page as an add-on in `questions`: it is a separate build.

## 13. Support status

Each field is `supported`, `verify` or `gap`, a gap with the exact behavior it needs in `gaps`: the person must not approve something the package cannot deliver.
