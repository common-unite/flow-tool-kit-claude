---
name: repeating-data
description: Chooses how a Flow Tool Kit form collects several of the same thing (household members, contacts, line items), in a Repeater or a Table. Use after ftk-start, before either is built.
---

# Repeating Data

**Not a front door.** When ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first.

When a form needs several of the same thing, there are two ways to show it, and each is its own build skill:

- A **Repeater** (build-repeater) repeats one form component row by row, every question on the page. It is not a component: it is a page section type and a flow screen component.
- A **Table** (build-table) is a form component that shows a few key columns, one line per row; New and Edit open a window with every question of the row.

This skill decides between them with the person, settles what both builds need, writes the build spec, and hands off. It builds nothing itself.

**Called by** form-design, form-migrate and build-template (a plan with a repeating field or section), ftk-start, and directly. **Hands off** to build-repeater or build-table, which hand the components to build-form-component and the flows to new-mapping-flow (load each with the Skill tool, `flow-tool-kit:build-repeater`, `flow-tool-kit:build-table`, `flow-tool-kit:build-form-component`, `flow-tool-kit:new-mapping-flow`; in chat, read its SKILL.md).

## Rules for every run

- **Never write a Repeater's or Table's section keys yourself:** build-template refuses a section that build-repeater's or build-table's script has not checked.
- **Row limits are the person's own numbers,** never other ones by default.
- **Each Repeater or Table holds its own rows.** A section never shows or links to another section's rows.

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

## Advice only: answer first

"Should the references section be a repeater or a table?" asks for advice, not a build. Answer it in this reply, before any question: no org-catalog, no setup or step 1 questions, no spec file. Take what the request does not say from what such rows usually are ("about three references, six questions each") and say the assumption in one line. The answer holds:

- **The recommendation and the reason**, by the rule in step 2, and what would change it (for people: "more than about ten, or a page that must stay compact: a Table").
- **Where it goes:** a section on a Form Template page, or a screen in a flow.
- **Rows in and out:** start empty, or prefilled by the section's **Section Tag**, named ("References"), with a Pre-fill Template when each new row starts with default answers; each row is saved as its own Form Submission under the main one, and converted by the section's Conversion Rule.

End with one line offering the next step ("Want me to add it to your application?"). The steps start when they take it. Skill names never reach the person, here or later: say "I build the section, then a flow fills it", never which skill does it.

## 1. Listen for the outcome

Ask what the person wants to happen, not which component they want: who fills it in, what they list, how many they usually have, what each one needs, and what happens to the rows afterwards. Confirm what the plan or the conversation already says rather than asking again.

- **Inside a form's draft** (ftk-start, form-design or form-migrate called it) ask nothing: take the recommended option for each need and for Repeater or Table, and list them with the draft's assumptions ([asking.md](../../shared/standards/asking.md), Draft first).
- **On its own,** ask what is left, multiple choice, at most 4 a round, the recommended option first, then Other and Additional information. The question for each need: [references/questions-and-examples.md](references/questions-and-examples.md), The questions.

## 2. Recommend a Repeater or a Table, with the reason, then ask

Read [repeating-rows.md](../../shared/standards/repeating-rows.md) first, whole.

**When the source prints the rows as a table, the look decides:**

- **Original look: a Table**, whatever the rows are, people included. If the original has a table, the original look designs a Table. Do not ask Repeater or Table: say it is a Table and why, with the Repeater named as what the optimised look gives.
- **Optimised look:** what a row is, below.
- **Look not answered:** decide nothing here. Ask the look (form-design does; ftk-start's first reply usually has), and do not draw until it is answered: it is the person's answer, never a default taken ([asking.md](../../shared/standards/asking.md)). A plan that already exists still builds as it is.

**With no source, no printed table, or the optimised look, what one row is decides:**

- **People typed in full are a Repeater**, up to about 10 of them, however many questions each has: household members, children, references, emergency and additional contacts. References and an emergency contact are common sections: their control and rows are set by the design system, never decided here. Every question stays on the page, there is room for more, and the minimum and maximum hold. Never guess a higher question count to reach a Table.
- **Short records are a Table** when there are many rows (about 5 or more) or many questions per row (about 8 or more): shifts, activities, costs. The table shows just the key columns, and each row's Edit opens a window with all the questions. Below that, a Repeater.
- **More than about 10 people is a Table** too, and so is a section that must stay compact when the page is already long.

**Every recommendation also says, in the same reply:**

- **Which and why**, with the other one named, whether it was asked or came from a source form.
- **Both places it can go** when the request does not settle it: a section on a Form Template page, or a screen in a flow.
- **Rows in**: start empty or prefilled, and the **Section Tag** by name, proposed from the section's name ("Household Members"), plus a Pre-fill Template when each new row starts with default answers (never on a guest form).
- **Rows out**: each row is saved as its own submission, and what it becomes.

Say the recommendation and the reason in one line, then, for a Repeater or Table on its own, ask it as one multiple-choice question, the recommendation first, and never build without the answer (a printed table in the original look is not asked: the look answer settled it). Inside a form's draft the recommendation is drawn and stated as an assumption, never asked as a round. One worded example for each case: [references/questions-and-examples.md](references/questions-and-examples.md), Worded recommendations.

The build scripts apply the same rule as a second opinion: a spec whose kind goes against it gets a warning, kept only when the person chose it.

## 3. Settle the rest

Where it goes, the row component's shape, the row limits, rows in (always settled and said, with the Section Tag) and rows out: [references/settling-the-rest.md](references/settling-the-rest.md). The rules behind them are in repeating-rows.md, read at step 2.

## 4. Write the spec and hand off

Write `_forms/<slug>/repeating/<section>.json` with the common keys from the shared standard (repeating-rows.md, The build spec), check it against [references/common-mistakes.md](references/common-mistakes.md), then hand off, loading each skill below with the Skill tool (`flow-tool-kit:build-form-component`, `flow-tool-kit:build-repeater`, `flow-tool-kit:build-table`, `flow-tool-kit:new-mapping-flow`, `flow-tool-kit:build-flow-section`; in chat, read its SKILL.md):

| Chosen | Next |
|---|---|
| A new or extended row component, table component or row form | **build-form-component** first, in the shape chosen |
| A Repeater | **build-repeater**, with the spec. A section the draw already made a Repeater has Min, Max and `checked`, but no Section Tag and no conversion yet: write its spec here and run build-repeater |
| A Table | **build-table**, with the spec |
| Prefill by Section Tag, or a custom conversion flow for the rows | **new-mapping-flow**, with the tag and the rule |
| A screen inside a Flow Section | **build-flow-section**, with the component the build skill writes |

A field in `plan.json` with control `Repeater` becomes a spec one way: [references/settling-the-rest.md](references/settling-the-rest.md), From a plan's field.

## Done when

- An advice question was answered, with the reason and the assumption, before anything was asked, and nothing was built or written.
- The outcome was heard and confirmed: rows, questions per row, key columns, where, rows in and out, reuse.
- A Repeater or a Table was recommended with the reason, and the person answered or, inside a form's draft, saw it as an assumption; so were the shapes.
- The spec is written and handed to the build skill, with each other hand-off made.
