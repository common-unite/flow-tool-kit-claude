# What it builds

What each choice in the plan becomes in the org. The header, the logo and the brand have a page of their own (headers-and-brand.md), and so does what comes after the build (after-the-build.md). The plan-to-record table is plan-keys.md's; here are the parts that need judgment.

## Components

As the reuse question was answered, in the shape the person chose (org-catalog asked both; form-design recorded `decision`, `shape` and `shape_asked`). Reuse is about components, never about templates.

**The shapes:**

- **JSON** (`shape: json`, only for `form-only`): the questions as component JSON on the section, fixed to this form; a change to any shared component never reaches them. Every form, shape and header the build writes is made by the Python Form Builder from the plan's choices, never written by hand.
- **Record** (`shape: record`): a Form Component record created (or updated in place, same name) through the package's import before the template is touched, and the section points at `<Name>_v0`. A `form-only` component in this shape is a one-off record component named like the section's own form, carrying its field rules.
- **Metadata** (`shape: metadata`): the build does not deploy metadata (in records mode it builds a record component instead; build-modes.md). The report's first handoff names the component for **build-form-component**, which writes and deploys it (Claude Code), then Reset Form Cache and rebuild; the section points at the plain name. A real build stops, with nothing written, while the org does not have it as a metadata component. Its field rules are deployed with it and checked in the Preview walk, not counted here.

A shape the plan sets without an answered `shape_asked`, or JSON on anything but `form-only`, stops the build: the shape is recorded, either the default stated in the plan or the person's answer. A plan from before shapes builds as it always did (`form-only` as JSON, `shared-new`, `extend` and `shared-record` as record components) and the report says so.

**The decisions:**

- `form-only`: questions only this form asks, in the shape above (JSON unless the plan says record or metadata).
- `reuse`: the section points at the named component. The build stops if the org does not have it.
- `extend`: a **new version** of the named component: the component copied as it is, plus the `add_fields`, under its own name, as a record component (or handed to build-form-component under `new_name` when the shape is metadata: load `flow-tool-kit:build-form-component` with the Skill tool; in chat, read its SKILL.md). The original is never changed, so every template already using it keeps it. A field rule inside an extended or reused component cannot be built from the plan: put the rule on the section.
- `update`: the named shared component is changed in place, and with it every template and component that uses it. Never the default: the plan must record its own question, answered update, naming everything it reaches (build-form-component's keys: `asked`, `usage.status` complete, `usage.consumers`, `shared_change_reason`, `changes`), or the build stops.

  A packaged component can never be updated. build-template only points the section at the component; **build-form-component** makes the change, first (the report's first handoff), and the build warns while the component still lacks the planned fields.
- `shared-new` and `shared-record`: one component several templates share. As a record component it is created (or updated in place), always active, before the template is touched; `shared-new` as a metadata component is handed to build-form-component (load `flow-tool-kit:build-form-component` with the Skill tool; in chat, read its SKILL.md). A failed create stops the build with the package's own message and nothing changed.
- `flow-section` and `custom-lwc`: the section names the flow or Lightning web component; **build-flow-section** and **build-custom-lwc** build them after the template (after-the-build.md, Handing over).

## The form's settings, words and rules

- **Paid and free editions** ([../../shared/standards/mapping-preference.md](../../../shared/standards/mapping-preference.md)). On both editions a form on another object (Contact, Account, and on paid your own) carries its **Form Template Mapping**, each of its fields mapped to the Form Submission field it stands for, and the build writes that map onto the form.

  Such a form without a mapping stops the build on either edition, because nothing it collects would reach the submission; a free form already built without one is only warned, since its conversion flow reads it. On free that is the objects it allows (Account, Contact, Lead, Case, Campaign); answers about any other object stay on Form Submission, and new-mapping-flow maps each one.
- **Form-type settings** come from the plan's form-type row ([../../shared/standards/form-type-rules.md](../../../shared/standards/form-type-rules.md)). A long form gets stages mode, Save Progress and the review screen, and the answers PDF when it sends a confirmation email. **Stages mode never turns on the Save Progress email**: a stages template never sends it; its "Email me a resume link" button sends the resume email instead.
- **Page and section words are checked before anything is written, by the design's own rule** (`shared/lib/copyrules.py`), so a design that drew without an error is never sent back for words.

  With a design that follows Flow Tool Kit best practice, a page's own `Description__c` is two sentences or more (one with none is accepted), and every titled section has its `Title__c`, `Header_Title__c` and `Header_Subtitle__c`, no subtitle when the org's forms keep help clean (`help.density`): stage cards show the page description, and the stages accordion lists each section's title and subtitle.

  A match-the-original design (a source form with `intake.source_fidelity` answered `original`, selected or asked for) is the exception: it keeps only the source's own words, so no page description or subtitle is asked for. Every section still needs its `Title__c`, the source's heading, because the stages accordion names each section.
- **Rules are built exactly.** Every page, section and field rule needs a label (its purpose in plain words, at most 40 characters), a field, an operator the package evaluates and a value. After the build, the rules in the org are counted by level and must equal the plan's, or the build fails.

## Questions, choices and addresses

- **Choice options**: every Picklist and MultiPicklist shows exactly the plan's options, in its order, with its labels (the field's option subset and option settings), never every value the field holds. The build checks them against the field's values for the record type the form uses and names any the org lacks, because the package drops such a value without a word; the round trip compares the options the form draws with the plan's. A field that offers none of the planned values stops the build: the form would show the field's own (a Never to Always scale for a gift's frequency).
- **Addresses** ([../../shared/lib/addressparts.py](../../../shared/lib/addressparts.py)): each address is built as its own address section (flagged `isAddressSection` in a section's JSON), split out of a section of other fields in its place, with its Address row and its parts (Street, City, State, PostalCode, and Country only when the source asks it), and its planned label as the section's header and on the row.

  The package draws an address only that way: a part left out draws one blank box, and a row among other fields a plain field. The row's Required is what the form enforces on every part, so the row must be required exactly when a part is. A plan address without its row or a part, or whose row and parts disagree on required, stops the build, and the round trip fails on one in the org.
- **Long wording**: a label, help text or placeholder past 255 characters goes whole into the package's long field (`customLabelLong__c`, `helpTextLong__c`, `placeholderLong__c`), never cut.

## The texts the package fills in by itself

`scripts/respondenttexts.py`. A new Form Template left with a blank confirmation message, confirmation email body or review page subtitle gets the package's own words. The build leaves none of them in, and none blank.

- **The confirmation message** is the plan's, and a plan without one, or with the stock one, stops the build; so does a form that asks for an email and has neither `emails.confirmation` nor a `no_email_reason`.
- **The review page subtitle** is the plan's `Review_Page_Subtitle__c`, else "Check your answers below, then choose <the form's submit button>.", which the canvas draws too.
- **The email body** is `Email_Template_Body_Confirmation__c` when the plan writes it, else the words of the drawn confirmation email, else, on a form that sends none, the confirmation message. The package prints it as stored, so a sentence that reads a merge is left out, and when none is left the build stops and names them: ask the person for a text with no merge.
- It stops the same way on a text that shows only merges, an email with no subject or body, and a merge in a body the plan writes. The round trip compares all three, and a blank or stock one is always a mismatch.

## Prefill, payment and URL parameters

- **Prefill** (`prefill.flow`, `sections[].section_tag`): the template's Prefill Flow API Name, and each tagged section's Section Tag, so the flow's Prefill From Mapped Record step in Related Records mode has a section to fill. A tag must be a Data Conversion Tag(s) value in the org (after-the-build.md).
- **Conditional payment** (`payment`): Payment Required, and Payment Conditions as a rule ("require payment when..."). **URL parameters** (`url_parameters`): the template's URL Parameter Mapping. Both are in [references/plan-keys.md](plan-keys.md); what guests need for them is in the setup report.
