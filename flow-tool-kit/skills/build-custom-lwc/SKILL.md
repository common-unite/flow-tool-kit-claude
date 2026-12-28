---
name: build-custom-lwc
description: Builds a custom Lightning web component for a Flow Tool Kit form section when no native control or Flow Section can do it, such as a live total or fee as the person types, a calculator, a picker or widget the package lacks. Use to build, fix or restyle a component for a Form Template page section or a Form Component section.
---

# Build Custom LWC

Some sections need behavior Flow Tool Kit's controls and a Flow Section cannot give well: a fee that updates as the person types, a calculator display, a widget the package has no control for, a custom way to add and remove child rows. This skill builds a Lightning web component for such a section on Flow Tool Kit's section contract, matched to the form's styles, tested, deployed and placed.

**Called by** build-template for each `build-custom-lwc` entry in its `handoffs`, after the template is built; form-design, form-migrate and build-form-component name the same sections (`decision: custom-lwc`). Also directly. **Reads** `plan.json` (the section and its questions), the handoff and the project's `flow-tool-kit.json`.

**Hands off** the section's questions to build-form-component and guest access to flow-access-fix (load each with the Skill tool, `flow-tool-kit:build-form-component`, `flow-tool-kit:flow-access-fix`; in chat, read its SKILL.md).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([../../shared/standards/org-changes.md](../../shared/standards/org-changes.md), Changes in the org).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

- **The admin's form, never hand-built inputs.** The questions stay in Form Builder; the component adds only the behavior.
- **Never write to `record`, `section` or `relatedRecords`,** and send nothing in `review` or `disableAll`: data changes only through the contract's events.
- **Never invent a permission set.** Ask which existing sets get the grants, and create a new one only when told to.
- **Never submit a form unasked** to test it: a submission is a real record and sends the form's emails.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Runtime | What works |
|---|---|
| claude.ai chat, with or without a Salesforce connector | Decide the design, write every file of the bundle, its Jest test and its metadata, run `scripts/check_lwc.py` in the code sandbox, and print the section values with `scripts/point_section.py` (no `--org`). Hand over the files and the printed values |
| Claude Code, local or on the web, with the Salesforce CLI | Everything, including Jest, the deploy and the checks in the org |

**Deploying a Lightning web component needs Claude Code.** Say so plainly in chat, in one line, before you start writing files: chat can build the component but not put it in the org.

**Pointing a section at the component** is not available from chat yet: no script carries that write, and a section pointed at a component the org lacks shows nothing. Claude Code saves them after the deploy, or build-template's rebuild writes them for a planned form.

## First: is a custom component the right answer?

Climb the ladder from the bottom and stop at the first rung that fits. Say why each lower rung does not before you climb.

1. **A native control or setting**: a formula field, a picklist display, conditional logic, a repeater, a table, a record picker.
2. **A Flow Section** (build-flow-section): logic a flow does better, such as looking up org data, branching on records, calculating across records between steps.
3. **A custom LWC section** (this skill): an interaction in the browser no control covers. **The triggers that mean "this needs an LWC":**
   - **options that must be dynamic or come from a roster**: Flow Tool Kit's picklists are static, and a filtered Record Picker cannot express the rule (coaches with open spots this season);
   - **a live calculation, as the person types, that reads a table**: a fee from a rate schedule, an income band from a guidelines table;
   - **a custom interface for managing child rows**: a shift grid per volunteer, rows a Repeater section cannot draw;
   - **a widget Flow Tool Kit has no control for**: a map, a third-party widget, a calculator display, a chart.

**Say the ladder in the reply, before anything is built.** One line per lower rung, with the reason it does not fit this section, then the component. A reply that plans or builds a component without these three lines is incomplete:

> **Native control or setting:** no. A formula field is worked out when the record is saved, so the total would not change as they type.
> **Flow Section:** no. A flow runs when the page opens and between its screens, so it cannot update while they type.
> **Custom component:** yes, because the total has to change with every click.

When a lower rung is enough, say so and hand back. When this skill is right, tell the person plainly that the template alone cannot do it well, recommend a custom component, and say it is a small build that needs Claude Code to deploy. Ask before building one the plan does not already name.

## Before you build

1. **The project config** ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)): the org Id, the edition and the **audiences** (guest, portal, internal), which decide the access the component needs.
2. **The section.** From the handoff or `plan.json`: its title, the component name (`lwcComponentName__c`, such as `c:feeSummarySection`), `what_it_does`, and its `fields`, the questions the admin's form asks. Without a plan, ask for the same in one message.
3. **The surface** ([references/contract.md](references/contract.md), Two surfaces, one renderer): a **Form Template page section** (the usual one), where the component renders the section's own form and can manage child rows; or a **Form Component section**, where the behavior travels with a reusable component, sits beside its other sections and has no child rows.
4. **The fields, reused before created.** Every field the component reads or writes goes through the meaning check: [references/checks.md](references/checks.md), The meaning check (the rule: [../../shared/standards/extending-the-org.md](../../shared/standards/extending-the-org.md), section 1). Say the field chosen and why. **Only fields that are actually new get a new grant.** No org read: say the check was not run.
5. **The name,** by purpose, never by one form: `feeSummarySection`, `shiftPicker` (lower camel case; the full name in the org is `c:<name>`, or `<namespace>:<name>` in a namespaced org). Descriptions and new field names follow [documentation](../../shared/standards/documentation.md).

## Build it

Start from the worked example, [assets/fee-summary-card/](assets/fee-summary-card/README.md): copy it, rename it, and replace only the behavior. The other triggers, each showing only what it adds: [references/examples.md](references/examples.md). Everything a build delivers: [references/deploy-and-place.md](references/deploy-and-place.md), What a build delivers.

1. **The admin's form** inside the component, and derived values sent back through it: [references/house-pattern.md](references/house-pattern.md).
2. **The contract:** seven inputs with defaults, `formfieldchange` and `relatedrecordchange`, `validate()`: [references/contract.md](references/contract.md).
3. **Styles:** the inner form takes the template's styles by itself; anything else the component draws uses the Form Style variables, each with a fallback: [references/style-variables.md](references/style-variables.md) (each setting by group: [references/style-settings.md](references/style-settings.md)). Never import Flow Tool Kit's style modules; they are internal to the package.
4. **Words** in custom labels, so they translate. **Titles** stay on the page section; the component draws no section header.
5. **Metadata:** `isExposed` true (the renderer loads it from Flow Tool Kit's namespace), a description that says what it shows and where an admin places it, new fields with descriptions, any Apex `with sharing` and `WITH USER_MODE`, with its test class, and the access grants.
6. **Tests.** A Jest test for the behavior and for the contract: the event shape, one event per change, the loop guard, nothing sent in review, `validate()`. Copy the example's `jest/` stub and `jest.config.js` mapping.
7. **The check,** with zero errors before you deploy, and once more with `--catalog <catalog.json>` when there is a catalog, before the build is reported done ([references/checks.md](references/checks.md), What the check reads and Names against the org). No catalog: say the names were not checked against the org.

   ```bash
   python3 scripts/check_lwc.py force-app/main/default/lwc/<name>
   python3 scripts/check_lwc.py force-app/main/default/lwc/<name> --catalog <catalog.json>
   ```

## Deploy, place and check (Claude Code)

[references/deploy-and-place.md](references/deploy-and-place.md), its six sections in order: before the first deploy (Lightning Web Security, pull first), Jest and the deploy, access for every audience in the same deploy as the fields, the section pointed at the component, the LWR support component and publish, and the check in the org. For guests, run **flow-access-fix**. **Check it in the org,** not from the deploy result.

## Report

The ladder (why no native control, why no Flow Section), the existing fields used and why, and each new field with what was ruled out. Then what you built (files, the component name, the surface), what the person or admin still has to do (assign the permission set, publish the site), the checks you saw pass, and anything left to check in the org. In chat, the files and the one line that the deploy needs Claude Code.

## Common mistakes

Check the build against [references/common-mistakes.md](references/common-mistakes.md) before you report it done. Symptoms and causes, when something misbehaves: [references/pitfalls.md](references/pitfalls.md).
