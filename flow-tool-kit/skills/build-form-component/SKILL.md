---
name: build-form-component
description: Chooses, designs and writes Flow Tool Kit Form Components: reusable blocks of questions or display content, as metadata, record or JSON. Use to make questions a reusable component, or to change one.
---

# Build Form Component

**Not a front door.** When ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first.

A Form Component is a reusable block of questions that belong together, or of design and display content: Contact Details, one Household Member, a header. A **table** is a form component too, stored the same ways and drawn by the Table component. A **Repeater is not a component**: it is a Form Template page section type, and a flow screen component, that repeats a form component row by row; its settings (minimum and maximum rows, the actions and their labels) live on the section or the screen, never in the component. It is built once and placed in the page sections of many Form Templates (one whole form each; reuse is of components, never templates). This skill decides where a component's boundaries are, picks an existing component before building a new one, recommends its **shape** and asks, and writes it in that shape: a **metadata component** (custom metadata, deployed and version controlled), a **record component** (a Form Component record built as data in the org) or **JSON** fixed to one section, flow or page. Every shape carries its conditional logic, option labels, preset amounts and every rule and section labelled in plain words.

**Called by** build-template for every section whose plan decision is `shared-new` or `extend`, for every metadata-shaped component the plan names (`action: build metadata`), and directly when someone asks for a component. **Reads** org-catalog's `catalog.json`, form-design's `plan.json` and the project's `flow-tool-kit.json`. **Hands off** a section that needs a flow to build-flow-section and one that needs custom code to build-custom-lwc (load each with the Skill tool, `flow-tool-kit:build-flow-section`, `flow-tool-kit:build-custom-lwc`; in chat, read its SKILL.md).

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([../../shared/standards/asking.md](../../shared/standards/asking.md), Changes in the org).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/asking.md](../../shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

| Runtime | What works |
|---|---|
| claude.ai chat with a Salesforce connector | Read the catalog, design the component, write its JSON and run `scripts/component.py check` in the code sandbox. **A component the org has is reused by reference. A new reusable one is not created from chat** as a record: its questions go on the section as JSON (build-template), or the person pastes the checked JSON into **Form Components, Import Form Component**, after a yes. **A metadata one on Flow Tool Kit 5.10 or later** is deployed after its own yes (Chat's routes; `scripts/chatform.py`, [references/metadata-path.md](references/metadata-path.md), 4). |
| claude.ai chat, no connector | Everything up to the checked JSON file; the person imports it. |
| Claude Code, local or on the web | Everything above, plus custom metadata: on 5.10 or later through Builder Request (`builderrequest.py deploy-form`), else `scripts/component.py cmt` and `sf project deploy start`. |

**Below 5.10, custom metadata is not from chat.** Ask: the questions on their section now, reusable later through Import (recommended), or metadata in Claude Code.

**Never create a `Form_Component__c` row on its own** (a plain record create through a connector or the API). Its sections, fields and rules live on protected child objects only the package can write, so a bare row renders nothing. Always go through the package's import:

```apex
Id componentId = FlowToolKit.FormComponentImport.createRecordComponent(componentJson);
```

It is all or nothing. Rerunning it with the same API name changes the component in place (same Id) and every template that uses it, which is "update the shared component", never what extend means. The running user needs Form Builder (Administrator), or Form Builder (Manager) and to be listed in the component's Form Managers. Details: [references/record-path.md](references/record-path.md).

## Before authoring

1. **The project config.** Read `flow-tool-kit.json` ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)): the org's Id, its **edition** (paid or free) and its catalog file. No edition saved: ask the one question ftk-start asks ("Is this org on the paid or the free Flow Tool Kit edition?") and save the answer.
2. **The component library, else the catalog.** Never a query of the org up front. With the org's component library (ftk-design-system, `references/org-components.md`), its `org-components.json` gives the reuse (`org_components.py find`) and its `fields.json` the fields, and you say how long since its last refresh. None: offer it once (in a form build, after the last section is drawn: ftk-start, step 3), and read the org only after a yes. A catalog already taken is read as before: org-catalog's `catalog.json` (`ftk-catalog/<customer>/catalog.json`). Its first read reads no field: before the field checks, run org-catalog's field read for the component's objects (`--fields <objects>`; org-catalog SKILL.md, The field read); it also reads the package version the composition check needs. If org-catalog's `check` reports it stale (older than 24 hours) or for another org, run org-catalog again first. No org connected: say so in one line ("No org is connected, so what it already has was not checked.") and go on in the same reply; every component is then new, its shape is still recommended with the reason (below), and nothing is written to an org.
3. **The reuse question, by name, never silently.** **Before a block is designed, name the closest components the org has, by label and score**, also when none is close: `org_components.py closest --library <folder> --ask "<question>" ...` (ftk-design-system) prints the three nearest, never only "none of the 20 asks these". For each block you are about to build, look for an existing component on the same object with most of the same fields, or the same purpose (org-catalog's `match` command does this against a plan or a list of sections; a packaged component counts, and so does one nothing uses yet). **A near match always gets all three options, one recommended with the reason, before any question about what the block holds**: never straight to new. Ask, naming it, its fields and where it is used, multiple choice (`../../shared/standards/asking.md`): *"Household Contact (Contact, used on 3 templates) lacks Preferred Language. A. Extend it: a new version, the original stays (recommended) B. Reuse it as is C. Build a new component"*, then Other and Additional information. Ask the matches in the current round, each with your recommendation. Recommend reuse when it covers every question, extend when it lacks some, and new only when the block is for another object or purpose. The shape of anything extended or new is the recommended default, stated with its reason, unless several related forms are coming (step 4). When `plan.json` already records the answers (`catalog_match` with `asked`, `shape` with `shape_asked`), follow them and do not ask again.
   - **Reuse**: the section uses the component as it is.
   - **Extend**: a **new version** under its own name: the component copied as it is, plus the added fields. The original is never changed, so every template and component that uses it keeps working as before. This works for packaged components too.
   - **New**: a component built for this need.
   - **Update the shared component** is a different action, never offered as the default and never assumed from "extend": the original itself changes, in place, and so does every template and form that uses it. Offer it only when the change belongs to everyone who uses the component, in its own question that lists every template and component it would reach (the catalog's "used in" lists): *"Update the shared Household Contact in place? It would change Volunteer Sign-up, Garden Plot Application and the Family Profile component. A. No, extend it instead (recommended) B. Yes, update it everywhere"* No answer means no update. A packaged component can never be updated.
   - **A question with no design yet** ("what pieces do we already have?"): for each piece named, run `catalog.py find <catalog.json> "<the piece>"` in the org-catalog skill's scripts (one command, never a script) and give the best match, its fields and where it is used (or nowhere yet), then lay out three choices, one recommended: reuse, extend or build new. Build nothing until they choose.
4. **The shape, recommended and recorded.** Reuse and update keep the component's own shape; extend and new take the recommended shape as the default, stated in one plan line, and are asked only when several related forms are coming. **Every reply that plans, builds or hands over a block names its shape and why, with or without an org:**

   | The block | Say |
   |---|---|
   | Used on several forms, or asked for as one reusable block | "Shape: a **record component**, because you want it on every form: it is built once, and one change reaches all of them. Metadata can come later, once it is final; JSON would be a separate copy on each form." |
   | Extends a component | "Shape: the same as Household Contact (a **metadata component**), because a new version keeps the original's shape." |
   | Used on one section, nothing else asks it | "Shape: **JSON on the section**, because nothing else uses it: the simplest to change, and no shared component can change it. It can be shared later." |

   A JSON file brought in with **Form Components, Import Form Component** makes a record component: call it one. JSON the shape is questions fixed to one section.
5. **No new field before the meaning check.** A question whose answer already has a field, under any name, uses that field: run `python3 ../../shared/lib/fieldmeaning.py <catalog.json> --object <object> --label "<question>" --type <type>` for each field the org lacks ([../../shared/standards/extending-the-org.md](../../shared/standards/extending-the-org.md), section 1), say the field chosen and why, and record each rejected candidate on the question. `check-plan` refuses a new field with an unexplained candidate. A missing choice or field is added to the org, after a yes (section 2), never dropped.
6. **The source of truth.** The section in `plan.json` (fields, controls, widths, options, conditions, `form_template_mapping`), or form-migrate's `ir.json` when there is no plan. Never re-read the original source form: the plan is what the reviewer saw.
7. **The standards.** [Component shapes](../../shared/standards/component-shapes.md), [mapping preference](../../shared/standards/mapping-preference.md), [documentation and naming](../../shared/standards/documentation.md), [form-type rules and house rules](../../shared/standards/form-type-rules.md). The worked example is [../../shared/examples/form-3-page-release/](../../shared/examples/form-3-page-release/).

## The boundary, the edition, the shape and the JSON

Before authoring any component, read [references/boundary-shape-and-json.md](references/boundary-shape-and-json.md) (Decide the boundary, Where the answers land: the edition decides, Pick the shape: metadata, record or JSON, Build the JSON, Sections that need a flow or custom code).

**A common section is one command, never typed again.** With nothing to reuse, an address, an emergency contact, a signature, consents and the like come whole from the design system: `python3 scripts/commonblock.py "<the person's words>" --out block.json`, an option for each thing they want different (same page, A common section). Not one, or on another object: make the choices.

**You make the choices; the Python Form Builder writes the JSON.** Every component, extend copy and section form is built with `scripts/component.py build <choices.json>` (or `extend`). Never write or patch component JSON by hand.

## Checking, traps and common mistakes

Before writing a component to the project or the org, and when one misbehaves, read [references/check-traps-and-mistakes.md](references/check-traps-and-mistakes.md) (Check, write, verify, What a reviewed design can promise, Traps, Common mistakes).

## Done when

- Every catalog match was asked by name and answered; nothing reused, extended or duplicated silently. The reply named every new or extended component's shape with the reason, and the component was built in that shape. Every extend produced a new version and left the original untouched; a shared component was changed in place only after its own question, listing everything it reaches, was answered yes.
- Every new field passed the meaning check, and the reply says which existing fields were used instead and why.
- The component sits on the right object for the edition, and on a paid org its Form Template Mapping covers every field that feeds the conversion.
- The component was built by `scripts/component.py build` or `extend` from choices, never written by hand, and `scripts/component.py check` reports no errors; the component, every section and every rule carry plain-words labels and a description to the standard.
- For a planned `shared-new` or `extend` component that build-template builds as a record component, `scripts/component.py check-plan <plan.json> --component <key> --catalog <catalog.json>` passed and recorded `checked` on its entry. build-template refuses to create it otherwise, and again whenever its entry or its fields change after the check.
- Fields were deployed before the component; the component is written, read back, bound and walked in Preview Form, every rule both ways.
- Flow Sections and custom LWCs are named for build-flow-section and build-custom-lwc.
- The org's component library, when it has one, holds what was just created, **saved with the build, no question**, and said in one line. After a create of a component (record or metadata) or a field, run ftk-design-system's `python3 scripts/org_components.py add-built built.json --org <the org's Id> --library <its current files> --out <folder>` and publish what it lists to the same artifact (a metadata deploy writes `<Name>.built.json` itself; its `references/org-components.md`, 5). Never a refresh: only when the person asks.

