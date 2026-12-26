---
name: build-table
description: Builds or changes a Flow Tool Kit Table, which lists rows in columns and edits each in a window, on a form page or a screen flow. Use once a Table is chosen.
---

# Build Table

**Not a front door.** When ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first.

A **Table is a form component** (root type `table`) rendered through the Table component: a page section of type `Table`, or the **Form (Table)** flow screen component. The table shows a few key columns, one line per row; New, Edit and Clone open a window with the **row form**, a second form component holding every question of one row. Example (invented): 20 volunteers, the table shows Name, Email and Role, and each row's Edit opens a window with their role, title, availability and demographics.

**Called by** repeating-data (after the person chose a Table), build-template's report, and directly. **Hands off** the table component and the row form to build-form-component, the prefill flow and any custom row conversion to new-mapping-flow, and a Table inside a Flow Section to build-flow-section (load each with the Skill tool, `flow-tool-kit:build-form-component`, `flow-tool-kit:new-mapping-flow`, `flow-tool-kit:build-flow-section`; in chat, read its SKILL.md).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

- **Only what the script wrote goes on a section.** `section` marks its output `checked`, and build-template refuses a section without that mark or with a covered key changed afterwards: change the spec and run `section` again.
- **Never edit a planned section by hand:** the next rebuild replaces it.
- **Never name a row form the org lacks:** the window loads it by name, and New and Edit would open empty ([references/components.md](references/components.md)).
- **A section guests fill in names no Pre-fill Template.** Guests read a record component only through a guest sharing rule on Form Component (Read, record type Record Component), and never a Pre-fill Template.
- **Each component's shape is recommended with the reason and asked,** never decided silently; inside a form's draft it is stated as an assumption.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | What works |
|---|---|
| claude.ai chat, no connector | Write the spec, run `scripts/table.py` `check`, `section` and `flow-screen` in the code sandbox, and hand over the files |
| claude.ai chat with a Salesforce connector | The above, plus reading the org's section fields, and a section of a planned form, through build-template's chat build, whose `chatbuild.py` carries the question, the yes and the read back |
| Claude Code, local or on the web | Everything |

**Not from chat yet:** updating an existing page section that has no plan, and saving a flow that carries it (org-connector.md, Chat's routes: a route is on only when a script carries it). Say so plainly, in one line: Claude Code runs the section update, or the person sets the values ([references/writing-it.md](references/writing-it.md)).

## Steps

1. **Read the rules both build skills follow:** [repeating-rows.md](../../shared/standards/repeating-rows.md) (when it is a Table, minimum and maximum, labels, prefill, deleted rows, conversion, The build spec: its common keys).
2. **Take the decision,** from repeating-data or the person: the rows, the key columns, every question of one row, where it goes, the shapes, and whether a prefill flow fills it. The org, its edition and its audiences come from `flow-tool-kit.json` ([project-config.md](../../shared/standards/project-config.md)).
3. **Read what the org can hold, once per org.** Describe `FlowToolKit__Form_Template_Page_Section__c` (in chat a FieldDefinition query through the connector; in Claude Code `sf sobject describe --sobject FlowToolKit__Form_Template_Page_Section__c --target-org <org-alias>`) and compare its fields with [references/properties.md](references/properties.md), the `Table_*` fields and the three form names above all. Leave out anything the org lacks and say which setting its version cannot hold.
   - **Its Section Tag values** (Data Conversion Tag(s)): in Claude Code the describe has them; in chat, run the query in repeating-rows.md, Prefill: rows in.
4. **Build the two components first,** with build-form-component: the table, three or four key columns, and the row form, every question of one row: [references/components.md](references/components.md). A row that is a person asks the Contact 2 fields, never Contact 1: each row is its own submission.
5. **Write the spec and check it.** The keys, the defaults, a whole example and what the check reads: [references/spec-and-check.md](references/spec-and-check.md). Fix every error; read a warning to the person when it changes what they will see.

   ```bash
   python3 scripts/table.py check <spec.json> --org-tags "<the org's own values, comma-separated>"
   ```

   `--org-tags` takes this org's own values from step 3. With prefill planned, a tag the org lacks is refused: the person adds it in Setup first (Picklist Value Sets, Data Conversion Tag(s)), or the prefill waits (`"none"`, with the `reason`).
6. **Write it where it goes.** `python3 scripts/table.py section <spec.json> --out <file>`. Put the output's keys on the section in `plan.json`, `checked` among them, with `component` naming its component's entry, and rebuild with build-template (load `flow-tool-kit:build-template` with the Skill tool; in chat, read its SKILL.md). This, an existing section with no plan, and a screen flow: [references/writing-it.md](references/writing-it.md).
7. **Say what a page section's Table does not do,** before the person relies on it: it does not enforce Min and Max, it shows default rows whatever the display switches say, and it has no bulk edit ([references/writing-it.md](references/writing-it.md), What a page section does not do).
8. **Hand on the flows.** A prefill flow fills the rows by the section's Section Tag; a custom conversion flow is built first, then named here. Both are new-mapping-flow's: hand it the tag and the source records.
9. **Walk it** in the template's Preview Form, against [references/traps.md](references/traps.md), Walk it. A Table is built when this walk passes.

## Done when

- The decision and both components' shapes were recommended with the reason and answered; the row form is a named component.
- `scripts/table.py check` reports no errors and every warning was read to the person, and a planned section carries the `checked` record `section` wrote.
- The settings are in `plan.json` and rebuilt, on the section record, or in the flow, and the org's own Table property list had every field used.
- Prefill and conversion are handed on when planned, with the Section Tag.
- The walk passed: New, Edit and Clone open the full row form, and a removed saved row is deleted.
