---
name: build-repeater
description: Builds or changes a Flow Tool Kit Repeater, which repeats a block of questions row by row, on a form page or a screen flow. Use once a Repeater is chosen.
---

# Build Repeater

**Not a front door.** When ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first.

A **Repeater is not a component.** It is a Form Template page section type, and a flow screen component (**Form (Repeater)**), that repeats one form component row by row, with every question of the row on the page. This skill sets the Repeater's own settings and writes them where they belong.

**Called by** repeating-data (after the person chose a Repeater), build-template's report (a section marked Repeater), and directly. **Hands off** the row component to build-form-component, the prefill flow and any custom row conversion to new-mapping-flow, and a Repeater inside a Flow Section to build-flow-section (load each with the Skill tool, `flow-tool-kit:build-form-component`, `flow-tool-kit:new-mapping-flow`, `flow-tool-kit:build-flow-section`; in chat, read its SKILL.md).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

- **Only what the script wrote goes on a section.** `section` marks its output `checked`, and build-template refuses a section without that mark or with a covered key changed afterwards: change the spec and run `section` again.
- **Never edit a planned section by hand:** the next rebuild replaces it.
- **A section guests fill in names no Pre-fill Template.** Guests read a record component only through a guest sharing rule on Form Component (Read, record type Record Component), and never a Pre-fill Template.
- **The row component's shape is recommended with the reason and asked,** never decided silently; inside a form's draft it is stated as an assumption.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | What works |
|---|---|
| claude.ai chat, no connector | Write the spec, run `scripts/repeater.py` `check`, `section` and `flow-screen` in the code sandbox, and hand over the files |
| claude.ai chat with a Salesforce connector | The above, plus reading the org's section fields, and a section of a planned form, through build-template's chat build, whose `chatbuild.py` carries the question, the yes and the read back |
| Claude Code, local or on the web | Everything |

**Not from chat yet:** updating an existing page section that has no plan, and saving a flow that carries it (org-connector.md, Chat's routes: a route is on only when a script carries it). Say so plainly, in one line: Claude Code runs the section update, or the person sets the values ([references/writing-it.md](references/writing-it.md)).

## Steps

1. **Read the rules both build skills follow:** [repeating-rows.md](../../shared/standards/repeating-rows.md) (the row component, minimum and maximum, labels, prefill, deleted rows, conversion, The build spec: its common keys).
2. **Take the decision,** from repeating-data or the person: the rows, the questions in one row, where it goes, the row component's shape, and whether a prefill flow fills it. The org, its edition and its audiences come from `flow-tool-kit.json` ([project-config.md](../../shared/standards/project-config.md)).
3. **Read what the org can hold, once per org.** Describe `FlowToolKit__Form_Template_Page_Section__c` (in chat a FieldDefinition query through the connector; in Claude Code `sf sobject describe --sobject FlowToolKit__Form_Template_Page_Section__c --target-org <org-alias>`) and compare its fields with [references/properties.md](references/properties.md). A field the org lacks is left out of the spec, and the person is told which setting their version cannot hold.
   - **Its Section Tag values** (Data Conversion Tag(s)): in Claude Code the describe has them; in chat, run the query in repeating-rows.md, Prefill: rows in.
   - **Rows that are people:** whether Add to Account is on depends on the org type, in the same page's last section, Rows that are people.
4. **Build the row component first,** with build-form-component: one form component with every question of one row, headerless (the header lives on the section), its required questions and rules inside it. Never split a row across components.
   - A row that is a person asks the Contact 2 fields, never Contact 1: each row is its own submission.
   - The packaged ones are `Contact2_First_Name__c`, `Contact2_Last_Name__c`, `Contact2_Birthdate__c` and `Contact2_Relationship_to_Contact1__c`, each with the package's prefix as the org's own read shows it. Any other question goes through build-form-component's meaning check before a field is made.
5. **Write the spec and check it.** A section the draw made has no tag or conversion yet: write its spec here all the same, with the Min and Max it has unless the person stated others. The keys, a whole example and what the check reads: [references/spec-and-check.md](references/spec-and-check.md). Fix every error; read a warning to the person when it changes what they will see.

   ```bash
   python3 scripts/repeater.py check <spec.json> --org-tags "<the org's own values, comma-separated>"
   ```

   `--org-tags` takes this org's own values from step 3. With prefill planned, a tag the org lacks is refused: the person adds it in Setup first (Picklist Value Sets, Data Conversion Tag(s)), or the prefill waits (`"none"`, with the `reason`).
6. **Write it where it goes.** `python3 scripts/repeater.py section <spec.json> --out <file>`. Put the output's keys on the section in `plan.json`, `checked` among them, with `component` naming its component's entry, and rebuild with build-template (load `flow-tool-kit:build-template` with the Skill tool; in chat, read its SKILL.md). This, an existing section with no plan, and a screen flow: [references/writing-it.md](references/writing-it.md).
7. **Hand on the flows.** A prefill flow fills the rows by the section's Section Tag (Prefill From Mapped Record, Related Records mode); a custom conversion flow is built first, then named here. Both are new-mapping-flow's: hand it the tag and the source records.
8. **Walk it** in the template's Preview Form, against [references/traps.md](references/traps.md), Walk it. A Repeater is built when this walk passes, not when the record saved.

## Done when

The check reports no errors and every warning was read, a planned section carries `checked`, prefill and conversion are handed on with the Section Tag, and the walk passed. Line by line, with the ways a Repeater has gone wrong: [references/traps.md](references/traps.md).
