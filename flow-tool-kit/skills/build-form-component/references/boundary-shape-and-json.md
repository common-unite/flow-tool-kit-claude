# The boundary, the edition, the shape and the JSON

Moved from this skill's SKILL.md, read on demand: Decide the boundary, Where the answers land: the edition decides, Pick the shape: metadata, record or JSON, Build the JSON, Sections that need a flow or custom code.

**Contents**

- Decide the boundary
- Where the answers land: the edition decides
- Pick the shape: metadata, record or JSON
- A common section: one command
- Build the JSON: choices, then the Python Form Builder
- Sections that need a flow or custom code

## Decide the boundary

For a whole form, a migration or any change to boundaries, follow [references/component-composition.md](component-composition.md) and check the plan with `scripts/composition.py`. In short:

- **A block of questions that share a record and a purpose**, reusable on many forms: Contact Details, Mailing Address, Demographics, Emergency Contact, Consent. Not a component per page, and not a component per question.
- **Name it for its purpose, never for one form** (`Emergency_Contact`, not `Spring_Camp_Contact`). Another form's builder must see it and know they can use it.
- **Headerless.** The header, icon, subtitle and divider live on the page section that places it, so the same block shows as "Primary Contact" on one form and "Garden Coordinator" on another. Only wording intrinsic to the questions (help text, a consent statement) stays inside.
- **A shared block is one component, in the shape chosen for it.** When several forms share a question group, design it once and place it everywhere; a fix then lands everywhere at once. Which shape follows below.
- **Repeated people or items**: one component holding the fields of one row, which a Repeater section or flow screen component repeats; or one table component when the rows are edited as a grid. Never split one row across components.

## Where the answers land: the edition decides

Read [../../shared/standards/mapping-preference.md](../../../shared/standards/mapping-preference.md); it wins over anything here.

**Paid edition: build on the record's own object.** A block about a Contact, an Account, an Opportunity or the org's own object is a component on that object (reuse one the catalog found first), and its **Form Template Mapping** tells each field which Form Submission field it stands for. The form then reads and writes only the Form Submission; the packaged conversion's **Apply Submission Field Maps** fills the real record afterwards, so a new field is a Form Builder change, never a flow change.

- The map travels on the component's root as `*__Submission_Field_Map__c`, a JSON string keyed by the **Form Submission** field: `{"lookupField": "ALL", "fields": {"FlowToolKit__Contact1_Email__c": "Email"}}`. `lookupField` is `ALL` (every conversion of that object) or one Form Submission lookup (`FlowToolKit__Account__c`) when a submission converts to two records of the same object.
- plan.json writes it the other way round (`form_template_mapping`: component field to submission field). Convert it with `python3 scripts/component.py map plan.json --component <key>`, never by hand.
- One mapping per Form Submission field; types must line up (the package refuses a mismatch on save); a restricted Form Submission picklist must hold every value of the source picklist; status, conversion, owner, record type and internal fields are never targets. Two records of the same object (Account and Parent Account) need two components, each on its own lookup.
- Hand-built Transform rows (new-mapping-flow) only for calculated or combined values, Campaign Members and record types.

**Free edition: build on Form Submission.** Forms work only on Account, Contact, Lead, Case, Campaign, Campaign Member and the Flow Tool Kit objects, so the block's answers land on Form Submission fields and the conversion flow's Transform maps each one. Reuse the packaged fields first, then the generic answer slots, and create a field only when neither fits: [references/staging-fields.md](staging-fields.md).

**Both editions:** long answers, rich text, survey responses and fields that drive the form stay on Form Submission.

## Pick the shape: metadata, record or JSON

Every component is built in one of three shapes ([../../shared/standards/component-shapes.md](../../../shared/standards/component-shapes.md)). The choice decides who can change the questions and how far one change reaches.

| Shape | Use it when | Trade-off | How it is built |
|---|---|---|---|
| **JSON** (questions attached directly to one page section, a form component inside a flow, or a dynamic form component on an Experience Cloud page) | **The default for every new section** unless reuse is known at design time: the easiest to build and change, and it cannot conflict with a shared component. Also when the questions must stay fixed to that form, section or page | Every edit is made in each place that carries it; reuse found later is consolidated into one shared component then | Build the JSON from choices (`component.py build`); build-template writes it into the section (plan decision `form-only`, shape `json`), or paste it into the flow's or page's form component |
| **Record component** (`Form_Component__c`, record type Record Component) | **Reuse is known at design time**: the same block is placed in more than one section, Repeater, Table or form, and the plan says so. One form can be enough (a section and a Repeater that repeat the same block). Built right away, and every place references it. Shared across flows, Form Templates and record page forms | Not version controlled; moves between orgs by Export and Import; guests need a sharing rule | Build the JSON from choices (`component.py build`), create it through the package's import (chat or Claude Code). Bound as `<Name>_v0`. [references/record-path.md](record-path.md) |
| **Metadata component** (`Form__mdt` and its sections, fields and rules) | A shared component is **final** and should live in version control, so one deployed update reaches every Form Template, flow and Lightning record page form that uses it. Reached through convert-to-metadata once the work is final, or built as metadata from the start only when the person asks | A change is a deploy (Claude Code), then **Reset Form Cache** | Build the component JSON from choices; on Flow Tool Kit 5.10 or later Builder Request deploys it as it is, else `scripts/component.py cmt` writes the namespaced record files and `sf project deploy start` deploys them, with the person's go-ahead. Bound by its plain name. [references/metadata-path.md](metadata-path.md) |

**The choice rule.** Work through these in order:

1. Reused as it is: the component keeps its own shape. Nothing to ask.
2. Extended (a new version of an existing component): the original's shape.
3. New, and its reuse is known at design time (the plan places the same block in more than one place, even within one form, or org-catalog shows the same questions already built in place on other templates): **one record component**, built right away and referenced by every place.
4. Otherwise: **JSON on the section**. No shared shape on a guess; if the same questions turn up elsewhere later, they are merged into one shared component then.

Metadata is not recommended for new work. **Recommend one, give the reason and name the alternatives, in the reply.** On a single first form it is taken as the default, in that one line; when several related forms are coming it is asked, in the same message as the reuse question:

> 'Main support contact' is new, and the 'Additional contacts' Repeater on the same form asks the same questions. I recommend one **record component**, Support_Contact, built now: the section and the Repeater both reference it, so one change reaches both. **JSON** on each would mean two copies to keep in step, and **metadata** can come later through convert-to-metadata once the form is final. Record, JSON or metadata?
>
> 'Volunteer availability' is new, and nothing else in the plan asks it. I recommend **JSON on this section**: the simplest to build and change, and no shared component can change it. A **record component** if you already know another place will use it. JSON or record?

On a single first form the recommended shape is taken as the default and stated in one plan line, not asked; ask about sharing only when several related forms are coming ([../../shared/standards/component-shapes.md](../../../shared/standards/component-shapes.md)). Record the answer or the default taken (`shape`, `shape_asked` in `plan.json` or the composition plan). Changing an existing component's shape later is its own question.

## A common section: one command

The design system's pattern already holds the questions, controls, widths, required marks and packaged Form Submission fields of 14 common sections: contact details, an emergency contact, a parent or guardian, references, household members, an address, a signature, consents, an anonymous choice, food and access, availability, an organization, files and ratings. `scripts/commonblock.py` builds one from the person's words:

```bash
python3 scripts/commonblock.py "an emergency contact" --out block.json --with "Email" --label "Phone=Best phone" --optional "Relationship"
```

`--title`, `--name`, `--with`, `--without`, `--label PART=WORDS`, `--required`, `--optional` and `--statement PART=WORDS` (a consent's own words, always given) each change one thing, and repeat. It names any part it left out. A signature keeps its three parts and an address all but Country. It writes `block.choices.json`, builds the component and checks it; an added question goes in that choices file, then `component.py build`. The section's own rules come built in: names hide when someone stays anonymous, the Other box shows and is required only for Other, a second address hides when it is the same as the first. A request that names two sections, or someone else's answers the catalog has no fields for ("a guardian address"), builds nothing (exit 3): choose its questions as usual. The fields are Form Submission's: a block on Contact or another object is made from choices, below.

## Build the JSON: choices, then the Python Form Builder

**Never write component JSON by hand, and never paste a fragment as JSON.** You make the choices; the Python Form Builder ([../../shared/lib/formbuilder.py](../../../shared/lib/formbuilder.py), through [../../shared/lib/formchoices.py](../../../shared/lib/formchoices.py)) makes every key, name and default exactly as the Flow Tool Kit Form Builder does, action by action, and the result is checked as it is written:

```bash
python3 scripts/component.py build choices.json --out component.json [--catalog catalog.json] [--plan plan.json]
```

The choices file holds only decisions (placeholder values shown):

```json
{"name": "Emergency_Contact", "label": "Emergency Contact", "object": "Contact", "category": "Component(s)",
 "description": "Collects a second person to call in an emergency: name, phone and relationship.",
 "sections": [{"type": "input", "title": "Emergency contact", "settings": {"showHeader__c": false},
               "fields": [{"field": "FirstName", "type": "string", "label": "First name", "required": true, "widths": ["6", "12", "12"]},
                          {"field": "Phone", "type": "phone", "label": "Phone", "rule": "named",
                           "settings": {"helpText__c": "A number we can reach them on"}}]}],
 "rules": [{"key": "named", "label": "Show phone", "type": "AND",
            "conditions": [{"field": "FirstName", "type": "string", "operator": "NOTBLANK"}]}]}
```

- **Component:** `name` (the purpose name, no `_v0`), `label`, `object`, `description`, `category` (`Component(s)` for a reusable block), `type` (`form` or `table`), `folder`, `tags`, and `form` for any other root setting by its API name (`Submission_Field_Map__c` from `component.py map`).
- **Sections:** `type` (`input`, `address`, `likert`, `richText`, `banner`, `recordCard`, `image`, `divider`, `accordion`, `carousel`, `flowScreen`, `lwcSection`, `formComponent`, or the `sectionType__c` value), `title`, `settings` (section keys by API name: `subtitle__c`, `richText__c`, `sectionTheme__c` is the frame, and so on), `fields`, `rule`.
- **Fields:** `field` (the field's API name), `type` (its data type when the org was not read; `--fields` takes the org's field rows instead), `label` (the question as asked, `customLabel__c`), `required`, `read_only`, `widths` (large, medium, small), `settings` (every display key by API name: `picklistType__c`, `numberType__c`, `helpText__c`...), `rule` (a rule's `key`).
- **Rules:** `key`, `label` (a few plain words, at most 40 characters), `type` (`AND`, `OR`, `CUSTOM`), `custom` (`(1 OR 2) AND 3`), `display`, `conditions` (`field`, `type`, `operator`, `value`).

What the builder writes, so you never do:

- **Names from the form tag.** Every section, field, rule and condition is named as the Form Builder names it: the component's form tag (its name up to the first underscore at or after the fifth character), then `_FS`, `_FF<position>`, `_FL` or `_FC<count>`, then the base-25 clock and counter. `component.py check` refuses a child name that does not start with the tag.
- **Explicit defaults.** Every key the Form Builder writes is written, its default included (`false`, `""`, `null`, `"SHOW"`, widths `"12"`), with its display keys (`sectionClass`, `fieldClass`, `large`). A field's `fieldName__c` is `Object.Field`, with its describe in `fieldName__r`.
- **Every key by its original API name** (`FlowToolKit__...`), retired ones included (`FlowToolKit__showHeader__c`); no key is dropped because a metadata type lacks it, and `config__c` is never written (the save writes it).
- **A plain checkbox is never required.** Salesforce never requires a boolean, so `required` is only a display choice: kept only when `booleanType__c` shows the field as a picklist, radio, radio buttons or an attestation. The build drops the flag and says so; `check` reports `required-checkbox`.

**Namespace:** a Flow Tool Kit key in `settings` may be written bare (`helpText__c`), with `*__` or with `FlowToolKit__`; the builder writes `FlowToolKit__`. A packaged field named in `field` is written `FlowToolKit__Contact1_Email__c` (or `*__`); the org's own and standard fields stay plain (`Grade__c`, `Email`).

**Translate plan fields the one way.** A plan field becomes package keys by one table only, which build-template shares: a hidden label is `labelVariant__c` `label-hidden`, as the house rules say, so screen readers keep the label (`none` is an option only when you also want it gone for screen readers); a consent's wording is `Label_Rich_Text__c` inside the attestation card, never 255-character help text; a section's own text is its own `richTextSection` ahead of the fields; a multi-select's columns are `picklistColumnsSize__c`. The full table is in [references/authoring-cookbook.md](authoring-cookbook.md), Part 4; each key there goes in a choice's `settings`.

Full key lists, to choose settings and to read what the builder wrote: [references/anatomy.md](anatomy.md) and [references/key-reference.md](key-reference.md); plain-English needs and the settings that answer them: [references/authoring-cookbook.md](authoring-cookbook.md).

### Controls that render well

Pick the control by the option set's size and label length, not by habit:

| Option set | Control |
|---|---|
| Single-select, four or more options, or any label longer than a couple of words | `picklistType__c: surveybuttons` (stacked, tappable rows) |
| Single-select, two or three short options in a wide layout | `radiobuttons` (a segmented bar that never wraps: it clips silently when the set does not fit) |
| Multi-select, short values | `multiselectcheckbox` with `picklistColumnsSize__c: size_1-of-3` |
| Multi-select, longer labels | `multiselectcheckbox` with `size_1-of-2`, or one per row |
| A consent | `booleanType__c: attestation` with the statement in `Label_Rich_Text__c` |
| Donation amounts | `numberType__c: presetamounts` with `numberPresets__c` |
| Counts and scales | `numberType__c: stepper` or `slider` (`min__c`, `max__c`, `step__c` as text) |
| A grid of statements on one scale | `sectionType: likertSection` (Picklist mode on same-scale picklists, Number mode on number fields with `Likert_Scale__c`, optional total score) |
| A filtered lookup | `referenceFieldOverrideType__c: recordpicker` with `recordPickerConfig__c` |
| Friendlier wording or a short explanation per option | `picklistOptionSettings__c` (label, description, score, icon per stored value) and `picklistDescriptionDisplay__c` |

When one page mixes single-selects, make them all `surveybuttons`. The house rules (in [../../shared/standards/form-house-rules.md](../../../shared/standards/form-house-rules.md)) and [references/presentation-decisions.md](presentation-decisions.md) set widths, option columns and Boolean shapes.

### Labels and descriptions people can read

Write them when the component is created, in the same step, to [../../shared/standards/documentation.md](../../../shared/standards/documentation.md):

- **Component:** `Label` the purpose in words ("Emergency Contact"); `*__Description__c` (255 characters) opens with what the block collects, then where the answers go and how to reuse it: "Collects a second person to call in an emergency: name, phone and relationship. Answers land on the Contact 2 fields of the Form Submission, which the conversion turns into a related Contact." No issue numbers, no dates, no history, no em-dashes.
- **Sections:** every inner section has a `*__title__c` of a few plain words naming what it holds (Form Builder lists sections by it and shows "Untitled Section" when it is blank). `*__showHeader__c` stays off unless the plan asks for an inner header.
- **Rules:** every rule's `Label` names its purpose in plain words, at most 40 characters ("Show emergency phone", "Is a returning volunteer"), never an API name: Form Builder lists rules by it.
- **Field wording:** `*__customLabel__c` is the question as the form asks it; `*__helpText__c` tells the respondent what to enter, in their words. Both are 255 characters; longer or rich text goes in `customLabelLong__c`, `helpTextLong__c` or `placeholderLong__c`.
- **New fields** a component needs ship with their description at creation (sections 3 and 4 of the documentation standard), and they are deployed before the component that references them.

## Sections that need a flow or custom code

A section that looks up org data, branches on records or calculates across records is a **Flow Section**: hand it to **build-flow-section** (page section `Component_Type__c` `Flow`; load `flow-tool-kit:build-flow-section` with the Skill tool; in chat, read its SKILL.md). An interaction no control covers is a **custom LWC section**: hand it to **build-custom-lwc** (`Component_Type__c` `Lightning Web Component`; load `flow-tool-kit:build-custom-lwc` with the Skill tool; in chat, read its SKILL.md). The plan names them (`decision: flow-section` or `custom-lwc`). Build the component's ordinary questions here, and leave a marked placeholder in your notes for the section the other skill builds; never imitate a flow or script with hidden fields and rules.
