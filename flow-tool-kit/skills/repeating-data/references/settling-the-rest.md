# Repeating Data: settling the rest

Step 3 of SKILL.md. Each is said in the plan's lines; ask only what is truly open.

**Where it goes.**
- A **Form Template page section** (`Component_Type__c` Repeater or Table): rows are Form Submissions, children of the main submission, and the section carries every setting.
- A **screen flow component** (Form (Repeater) or Form (Table)): rows are any object the flow passes as a record collection, and the flow saves them. Inside a Flow Section, build-flow-section owns the screen.

**The row component's shape** (the shared standard, and [../../shared/standards/component-shapes.md](../../../shared/standards/component-shapes.md)). Take the recommended shape as the default and state it in one plan line; ask only when several related forms are coming:
- **JSON on the section** by default.
- A **record component** when reuse is known now. Example: a Contact block asked once as "Who's your main support contact?" and again inside a Repeater for additional contacts is one component both reference.
- **Metadata** only later, through convert-to-metadata.
- A Table needs two components: the table (key columns) and the **row form** (every question). The row form is loaded by name, so it is a record or metadata component, never JSON.

**Row limits as stated.** The person's words go in `rows.stated`, and the build takes its numbers from them: "1 to 8" is Min 1 and Max 8; "about 20" is a count, so no maximum unless they say it is one. None stated: a Repeater takes maximum 99, and minimum 1 when at least one row is required, else 0; a Table takes none. Never build other numbers by default. When something is truly unclear, ask with the stated numbers as the recommended option: "Is the applicant one of the one to eight? A. No, 1 to 8 more people (recommended) B. Yes, 0 to 7 more".

**Rows in, always settled and said.** A prefill flow fills the rows by the section's **Section Tag** (a Data Conversion Tag(s) value, unique within the template). Propose it from the section's name, tell the person, and put it in the spec either way: `planned` true, or `"none"` with the `reason` the rows start empty, never just false. Both scripts fail a spec with no decision. Defaults for each new row come from a Pre-fill Template record, not a flow.

**Rows out.** Removed saved rows are flagged `IsDeleted` and deleted on save. Each row converts by the section's **Conversion Rule** and **Conversion Map Flow**, set only on Repeater and Table sections; Default runs the packaged flow for the rule. Rows that are people are their own Contacts: a Contact2 rule in every org type, the row's questions on Contact 2 fields. Contact1 is the form's main person, and the check refuses it on rows of people. A custom row flow comes from new-mapping-flow.

**Own rows only.** Each Repeater or Table holds its own rows; a section never shows or links to another section's rows. Two places that need the same people are two sets of rows, each with its own prefill.

## From a plan's field

A form-design `plan.json` field with control `Repeater` (`repeater.columns`, `newButtonLabel`, `max`) becomes a spec this way: its columns are the row's questions (or a Table's key columns and row form), `newButtonLabel` is `actions.new`, and `max` is `rows.max` only when the person stated it. A section from a source form carries its `source_table` into the spec, and the plan's `source_fidelity` as `look`. The section then carries `Component_Type__c` from the build skill's output, which build-template builds and keeps on rebuild.
