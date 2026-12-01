---
name: repeating-data
description: Not a front door: when ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first. Decides how a Flow Tool Kit form collects several of the same thing (household members, contacts, line items): a Repeater or a Table.
---

# Repeating Data

When a form needs several of the same thing, there are two ways to show it, and each is its own build skill:

- A **Repeater** (build-repeater) repeats one form component row by row, every question on the page. It is not a component: it is a page section type and a flow screen component.
- A **Table** (build-table) is a form component that shows a few key columns, one line per row; New and Edit open a window with every question of the row.

This skill decides between them with the person, settles the questions both builds need answered, writes the build spec, and hands off. It builds nothing itself. The rules both builds follow are in [_shared/standards/repeating-rows.md](_shared/standards/repeating-rows.md); read it first.

**Called by** form-design, form-migrate and build-template (a plan with a repeating field or section), ftk-start, and directly. **Hands off** to build-repeater or build-table, which hand the components to build-form-component and the flows to new-mapping-flow (load each with the Skill tool, `flow-tool-kit:build-repeater`, `flow-tool-kit:build-table`, `flow-tool-kit:build-form-component`, `flow-tool-kit:new-mapping-flow`; in chat, read its SKILL.md). Never write a Repeater's or Table's section keys yourself: build-template refuses a section that build-repeater's or build-table's script has not checked.

## Advice only: answer first

"Should the references section be a repeater or a table?" asks for advice, not a build. Answer it in this reply, before any question: no org-catalog, no setup or section 1 questions, no spec file. Take what the request does not say from what such rows usually are ("about three references, six questions each") and say the assumption in one line. The answer holds:

- **The recommendation and the reason**, by the rule in section 2, and what would change it (for people: "more than about ten, or a page that must stay compact: a Table").
- **Where it goes:** a section on a Form Template page, or a screen in a flow.
- **Rows in and out:** start empty, or prefilled by the section's **Section Tag**, named ("References"), with a Pre-fill Template when each new row starts with default answers; each row is saved as its own Form Submission under the main one, and converted by the section's Conversion Rule.

End with one line offering the next step ("Want me to add it to your application?"). Sections 1 to 4 start when they take it. Skill names never reach the person, here or later: say "I build the section, then a flow fills it", never which skill does it.

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

## 1. Listen for the outcome

Ask what the person wants to happen, not which component they want: who fills it in, what they list, how many they usually have, what each one needs, and what happens to the rows afterwards. Pull these out, and confirm them rather than asking again when the plan or the conversation already says them. **Inside a form's draft** (ftk-start, form-design or form-migrate called it) ask nothing: take the recommended option for each need below and for Repeater or Table, and list them with the draft's assumptions ([_shared/standards/asking.md](_shared/standards/asking.md), Draft first). For a Repeater or Table on its own, ask what is left multiple choice, at most 4 a round, the recommended option first, then Other and Additional information:

| Need | Ask, in their words |
|---|---|
| What a row is | Not asked when it is plain: a person typed in full (a household member, a reference, an emergency contact) or a record in short cells (a shift, an activity, a cost) |
| How many rows | Their own words, kept in `rows.stated`, and never asked again once said. Else "How many do people usually list? A. 1 to 4 B. 5 to 20 C. More than 20" |
| How much per row | "How many questions about each one? A. A few, up to 7 B. 8 or more" (Additional information for the questions themselves; count them) |
| What shows at a glance | "Which details tell them apart?" with the two or three likeliest pairs from their questions as options (the key columns, for a Table) |
| Where | "Where do people fill this in? A. In a form on its own (recommended) B. In a step of a flow you are building" |
| Rows in | "Start with the ones you already have on file? A. No, start empty (recommended) B. Yes, filled in from Salesforce" Always settled, and said with the **Section Tag** (section 3) |
| Rows out | "What should each one become in Salesforce? A. A Contact B. A Lead C. A Case D. Nothing" |
| Reuse | Not asked by default: the org catalog shows it. Ask only when the person mentions related forms |

## 2. Recommend a Repeater or a Table, with the reason, then ask

The rule, from the shared standard ("Repeater or Table: the printed table first, then what a row is").

**When the source prints the rows as a table, the look decides:**

- **Original look: a Table**, whatever the rows are, people included. If the original has a table, the original look designs a Table. Do not ask Repeater or Table: say it is a Table and why, with the Repeater named as what the optimised look gives.
- **Optimised look:** what a row is, below.
- **Look not answered:** decide nothing here. Ask the look (form-design does; ftk-start's first reply usually has), and do not draw until it is answered: it is the person's answer, never a default taken ([_shared/standards/asking.md](_shared/standards/asking.md)). A plan that already exists still builds as it is.

**With no source, no printed table, or the optimised look, what one row is decides:**

- **People typed in full are a Repeater**, up to about 10 of them, however many questions each has: household members, children, references, emergency and additional contacts. Every question stays on the page, there is room for more, and the minimum and maximum hold. Never guess a higher question count to reach a Table.
- **Short records are a Table** when there are many rows (about 5 or more) or many questions per row (about 8 or more): shifts, activities, costs. The table shows just the key columns, and each row's Edit opens a window with all the questions. Below that, a Repeater.
- **More than about 10 people is a Table** too, and so is a section that must stay compact when the page is already long.

**Every recommendation also says, in the same reply:**

- **Which and why**, with the other one named, whether it was asked or came from a source form.
- **Both places it can go** when the request does not settle it: a section on a Form Template page, or a screen in a flow.
- **Rows in**: start empty or prefilled, and the **Section Tag** by name, proposed from the section's name ("Household Members"), plus a Pre-fill Template when each new row starts with default answers.
- **Rows out**: each row is saved as its own submission, and what it becomes.

Say the recommendation and the reason in one line, then, for a Repeater or Table on its own, ask it as one multiple-choice question, the recommendation first, and never build without the answer (a printed table in the original look is not asked: the look answer settled it). Inside a form's draft the recommendation is drawn and stated as an assumption, never asked as a round. Examples (invented):

> Your paper form prints the household as a table and you want it to look like the original, so it is a **Table**: the same columns, New and Edit in a window, and room for more than the five printed rows. A Repeater, with every question on the page, comes with the optimised look.

> The application takes one to eight household members, each with a name, birthdate, relationship and income. I recommend a **Repeater**, minimum 1 and maximum 8 as you said: each row is a person typed in full, and only a Repeater keeps those limits. A Table would show one line each and open a window. It starts empty, with the Section Tag Household Members ready if returning families should be prefilled later.
> A. Repeater (recommended) B. Table. Other: ... Additional information (optional): ...

> Each household lists two or three children, and you need name, birthdate, school and grade for each. I recommend a **Repeater**: four questions, a few rows, everything on the page as they type. A Table would hide the questions behind an Edit window.
> A. Repeater (recommended) B. Table. Other: ... Additional information (optional): ...

> The event needs up to 20 volunteers, each with first name, last name, email, role, title, T-shirt size, availability and two demographic questions. I recommend a **Table**: it shows First name, Last name and Email for all 20 on one screen, and each row's Edit opens a window with the other questions. A Repeater would be a scroll of 20 full forms.
> A. Table (recommended) B. Repeater. Other: ... Additional information (optional): ...

> Only two references, but each has eight questions and the page already has three sections. I recommend a **Table** to keep the page compact: Name and Relationship as columns, the rest in the window. A Repeater shows everything at once if you prefer.
> A. Table (recommended) B. Repeater. Other: ... Additional information (optional): ...

The build scripts apply the same rule as a second opinion: a spec whose kind goes against it gets a warning, kept only when the person chose it.

## 3. Settle the rest

**Where it goes.**
- A **Form Template page section** (`Component_Type__c` Repeater or Table): rows are Form Submissions, children of the main submission, and the section carries every setting.
- A **screen flow component** (Form (Repeater) or Form (Table)): rows are any object the flow passes as a record collection, and the flow saves them. Inside a Flow Section, build-flow-section owns the screen.

**The row component's shape** (the shared standard, and [_shared/standards/component-shapes.md](_shared/standards/component-shapes.md)). Take the recommended shape as the default and state it in one plan line; ask only when several related forms are coming:
- **JSON on the section** by default.
- A **record component** when reuse is known now. Example: a Contact block asked once as "Who's your main support contact?" and again inside a Repeater for additional contacts is one component both reference.
- **Metadata** only later, through convert-to-metadata.
- A Table needs two components: the table (key columns) and the **row form** (every question). The row form is loaded by name, so it is a record or metadata component, never JSON.

**Row limits as stated.** The person's words go in `rows.stated`, and the build takes its numbers from them: "1 to 8" is Min 1 and Max 8; "about 20" is a count, so no maximum unless they say it is one. Never build other numbers by default. When something is truly unclear, ask with the stated numbers as the recommended option: "Is the applicant one of the one to eight? A. No, 1 to 8 more people (recommended) B. Yes, 0 to 7 more".

**Rows in, always settled and said.** A prefill flow fills the rows by the section's **Section Tag** (a Data Conversion Tag(s) value, unique within the template). Propose it from the section's name, tell the person, and put it in the spec either way: `planned` true, or `"none"` with the `reason` the rows start empty, never just false. Both scripts fail a spec with no decision. Defaults for each new row come from a Pre-fill Template record, not a flow.

**Rows out.** Removed saved rows are flagged `IsDeleted` and deleted on save. Each row converts by the section's **Conversion Rule** and **Conversion Map Flow**, set only on Repeater and Table sections; Default runs the packaged flow for the rule. Rows that are people are their own Contacts: a Contact2 rule in every org type, the row's questions on Contact 2 fields. Contact1 is the form's main person, and the check refuses it on rows of people. A custom row flow comes from new-mapping-flow.

**Own rows only.** Each Repeater or Table holds its own rows; a section never shows or links to another section's rows. Two places that need the same people are two sets of rows, each with its own prefill.

## 4. Write the spec and hand off

Write `_forms/<slug>/repeating/<section>.json` with the common keys from the shared standard (`kind`, `where`, `title`, `header`, `component` or `component_json`, `component_shape`, `row_is`, `source_table`, `look`, `rows`, `fields_per_row`, `condensed`, `actions`, `prefill`, `conversion`, `flow`), then hand off, loading each skill below with the Skill tool (`flow-tool-kit:build-form-component`, `flow-tool-kit:build-repeater`, `flow-tool-kit:build-table`, `flow-tool-kit:new-mapping-flow`, `flow-tool-kit:build-flow-section`; in chat, read its SKILL.md):

| Chosen | Next |
|---|---|
| A new or extended row component, table component or row form | **build-form-component** first, in the shape chosen |
| A Repeater | **build-repeater**, with the spec |
| A Table | **build-table**, with the spec |
| Prefill by Section Tag, or a custom conversion flow for the rows | **new-mapping-flow**, with the tag and the rule |
| A screen inside a Flow Section | **build-flow-section**, with the component the build skill writes |

A form-design `plan.json` field with control `Repeater` (`repeater.columns`, `newButtonLabel`, `max`) becomes a spec this way: its columns are the row's questions (or a Table's key columns and row form), `newButtonLabel` is `actions.new`, and `max` is `rows.max` only when the person stated it. A section from a source form carries its `source_table` into the spec, and the plan's `source_fidelity` as `look`. The section then carries `Component_Type__c` from the build skill's output, which build-template builds and keeps on rebuild.

## Done when

- An advice question was answered, with the reason and the assumption, before anything was asked, and nothing was built or written.
- The outcome was heard and confirmed: rows, questions per row, key columns, where, rows in and out, reuse.
- A Repeater or a Table was recommended with the reason, and the person answered or, inside a form's draft, saw it as an assumption; so were the shapes.
- The spec is written and handed to the build skill, with build-form-component and new-mapping-flow named for what they own, each loaded with the Skill tool (`flow-tool-kit:build-repeater` or `flow-tool-kit:build-table`, `flow-tool-kit:build-form-component`, `flow-tool-kit:new-mapping-flow`).

## Common mistakes

| Mistake | Instead |
|---|---|
| Asking "Repeater or Table?" with no recommendation | Recommend one with the reason, then ask |
| Asking which application, how many rows or which org before giving advice | Answer first with the assumption in one line; ask when they want it built |
| A Repeater for 20 people | A Table with key columns; each row opens a window |
| A Repeater for a table the original prints, in the original look | A Table, people included; a Repeater only when the look is optimised |
| `source_table` left out or false so a Repeater passes | True whenever the source prints the rows as a table |
| Asking Repeater or Table before the look is answered | The look question settles a printed table |
| A Table for a household, on a guess of eight or more questions each | A Repeater: people typed in full, and it keeps the stated limits |
| "Does the applicant count?" turning 1 to 8 into 0 to 7 | Build 1 to 8; ask, with 1 to 8 recommended, only when it is truly unclear |
| `prefill: {"planned": false}` | `true`, or `"none"` with the reason, and the Section Tag named either way |
| Every question as a Table column | Three or four key columns; the rest in the row form |
| A Table's row form as JSON | A record component, loaded by name |
| Treating a Repeater as a component | The component is the row; the Repeater is the section or screen that repeats it |
| One section reading another section's rows | Each section has its own rows and its own prefill |
| Leaving removed rows out of the collection | Flag them `IsDeleted` so the save deletes them |
| A shared record component on a guess | JSON on the section unless reuse is known now |
