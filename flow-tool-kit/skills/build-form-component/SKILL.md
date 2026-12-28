---
name: build-form-component
description: Chooses, designs and writes Flow Tool Kit Form Components, the reusable blocks of questions or display content, as metadata, record or JSON. Use to make questions a reusable component, or to change one.
---

# Build Form Component

**Not a front door.** When ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first.

A Form Component is a reusable block of questions that belong together, or of display content: Contact Details, one Household Member, a header. It is built once and placed in the page sections of many Form Templates; reuse is of components, never templates. This skill decides where a component's boundaries are, picks an existing component before building a new one, recommends its **shape** and writes it: a **metadata component** (deployed, version controlled), a **record component** (built as data in the org) or **JSON** fixed to one section, flow or page.

- A **table** is a form component too, stored the same ways and drawn by the Table component.
- A **Repeater is not a component**: it is a page section type, and a flow screen component, that repeats a form component row by row. Its settings (minimum and maximum rows, the actions and their labels) live on the section or the screen.

**Called by** build-template for every section planned `shared-new` or `extend` and every metadata component the plan names (`action: build metadata`), and directly when someone asks for a component. **Hands off** a section that needs a flow to build-flow-section and one that needs custom code to build-custom-lwc (load each with the Skill tool, `flow-tool-kit:build-flow-section`, `flow-tool-kit:build-custom-lwc`; in chat, read its SKILL.md).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([org-changes.md](../../shared/standards/org-changes.md), Changes in the org).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

- **Nothing the org has is reused, extended, changed or duplicated silently.** Each match is asked by name (step 3).
- **A shared component is changed in place only after its own question,** which lists everything it reaches, is answered yes. A packaged component is not updated at all.
- **You make the choices; the Python Form Builder writes the JSON.** Every component, extend copy and section form is built with `scripts/component.py build <choices.json>` (or `extend`). Never write or patch component JSON by hand.
- **Never create a `Form_Component__c` row on its own:** its sections, fields and rules live on protected child objects only the package can write, so a bare row renders nothing. Always go through the package's import ([references/record-path.md](references/record-path.md)).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Runtime | What works |
|---|---|
| claude.ai chat with a Salesforce connector | Read the catalog, design the component, write its JSON and run `scripts/component.py check` in the code sandbox. What reaches the org from chat: below |
| claude.ai chat, no connector | Everything up to the checked JSON file; the person imports it |
| Claude Code, local or on the web | Everything above, plus custom metadata: on 5.10 or later through Builder Request (`builderrequest.py deploy-form`), else `scripts/component.py cmt` and `sf project deploy start` |

**From chat:**

- **A component the org has is reused by reference. A new reusable one is not created from chat** as a record: its questions go on the section as JSON (build-template), or the person pastes the checked JSON into **Form Components, Import Form Component**, after a yes.
- **A metadata one on Flow Tool Kit 5.10 or later** is deployed after its own yes (Chat's routes; `scripts/chatform.py`, [references/metadata-path.md](references/metadata-path.md), 4).
- **Below 5.10, custom metadata is not from chat.** Ask: the questions on their section now, reusable later through Import (recommended), or metadata in Claude Code.

## Before authoring

1. **The project config.** Read `flow-tool-kit.json` ([project-config.md](../../shared/standards/project-config.md)): the org's Id, its **edition** and its catalog file. No edition saved: ask "Is this org on the paid or the free Flow Tool Kit edition?" and save the answer.
2. **The component library, else the catalog.** Never a query of the org up front. With the org's library, `org_components.py find` gives the reuse and `fields.json` the fields, and you say how long since its last refresh. With none, or with a catalog: [references/reuse-and-shape.md](references/reuse-and-shape.md), What the org already has.
3. **The reuse question, by name, never silently.** Before a block is designed, name the closest components the org has, by label and score, also when none is close: `org_components.py closest --library <folder> --ask "<question>" ...` (ftk-design-system, `references/org-components.md`). **A near match always gets all three options, one recommended with the reason, before any question about what the block holds**: never straight to new.

   > Household Contact (Contact, used on 3 templates) lacks Preferred Language. A. Extend it: a new version, the original stays (recommended) B. Reuse it as is C. Build a new component

   What each option means, which to recommend, and an update in place, which is a different question: [references/reuse-and-shape.md](references/reuse-and-shape.md), The reuse question.
   - **A question with no design yet** ("what pieces do we already have?"): for each piece named, run one command, never a script (with a library `org_components.py find --library <folder> "<the piece>"`, or `closest` with its questions; `catalog.py find <catalog.json> "<the piece>"` in the org-catalog skill's scripts only when there is no library), give the best match, its fields and where it is used, then lay out three choices, one recommended: reuse, extend or build new. Build nothing until they choose.
4. **The shape, recommended and recorded.** Every reply that plans, builds or hands over a block names its shape and why, with or without an org: a record component for a block used on several forms, the original's shape for an extend, JSON on the section for anything else. The words to say, and when it is asked: [references/reuse-and-shape.md](references/reuse-and-shape.md), The shape.
5. **No new field before the meaning check.** A question whose answer already has a field, under any name, uses that field. For each field the org lacks, run `python3 ../../shared/lib/fieldmeaning.py <catalog.json> --object <object> --label "<question>" --type <type>`, say the field chosen and why, and record each rejected candidate on the question: `check-plan` refuses a new field with an unexplained one.
   - **With a library and no catalog,** answer from its `fields.json` (org-catalog's `references/name-check.md`, With a library, no catalog).
   - A missing choice or field is added to the org, after a yes, never dropped ([extending-the-org.md](../../shared/standards/extending-the-org.md)).
6. **The source of truth** is the section in `plan.json` (fields, controls, widths, options, conditions, `form_template_mapping`), or form-migrate's `ir.json` when there is no plan. The original source form is not read again: the plan is what the reviewer saw.
7. **The rules a form's questions follow.** The always rules in [form-always-rules.md](../../shared/standards/form-always-rules.md) (a signature, a guardian as Contact 2, ages, facts as written), the house rules in [form-house-rules.md](../../shared/standards/form-house-rules.md), and for a header, buttons or indicator the form's row in [form-type-rules.md](../../shared/standards/form-type-rules.md). Where answers save: [mapping-preference.md](../../shared/standards/mapping-preference.md). Labels and descriptions: [documentation.md](../../shared/standards/documentation.md).

## Author it

1. **A common section is one command, never typed again.** With nothing to reuse, an address, an emergency contact, a signature, consents and the like come whole from the design system: `python3 scripts/commonblock.py "<the person's words>" --out block.json`, an option for each thing they want different. Not one, or on another object: make the choices.
2. **Make the choices:** the boundary, where the answers land for the edition, the shape and the JSON: [references/boundary-shape-and-json.md](references/boundary-shape-and-json.md), read before any component is authored.
3. **Check, write, verify:** [references/check-traps-and-mistakes.md](references/check-traps-and-mistakes.md), read before a component is written to the project or the org, and when one misbehaves.

| While authoring | Read |
|---|---|
| A whole form, a migration or a change to boundaries | [references/component-composition.md](references/component-composition.md) |
| A setting for a plain-English need | [references/authoring-cookbook.md](references/authoring-cookbook.md) |
| Widths, option columns, Boolean and number shapes | [references/presentation-decisions.md](references/presentation-decisions.md) |
| Every key and its values; what the builder wrote | [references/key-reference.md](references/key-reference.md), [references/anatomy.md](references/anatomy.md) |
| Answers that land on Form Submission (the free edition) | [references/staging-fields.md](references/staging-fields.md) |
| How a page section draws the component; prefill | [references/template-binding.md](references/template-binding.md) |

The worked example is [form-3-page-release](../../shared/examples/form-3-page-release/).

## Done when

- Every match was asked by name and answered, and the reply named each new or extended component's shape with the reason. An extend is a new version with the original untouched.
- Every new field passed the meaning check, and the reply says which existing fields were used instead and why.
- The component sits on the right object for the edition, and on a paid org its Form Template Mapping covers every field that feeds the conversion.
- `scripts/component.py check` reports no errors; the component, every section and every rule carry plain-words labels and a description to the standard.
- A planned `shared-new` or `extend` component that build-template builds as a record passed `scripts/component.py check-plan <plan.json> --component <key> --catalog <catalog.json>`, which records `checked`. build-template refuses it otherwise, and again when its entry or fields change.
- Fields were deployed before the component; the component is written, read back, bound and walked in Preview Form, every rule both ways.
- Flow Sections and custom LWCs are named for build-flow-section and build-custom-lwc.
- The org's component library, when it has one, holds what was just created, **saved with the build, no question**, and said in one line: [references/reuse-and-shape.md](references/reuse-and-shape.md), After a create (`add-built`).
