# Build Repeater: the walk, the traps and done

Read this before reporting a Repeater done, and when one misbehaves after a build.

## Walk it

In the template's **Preview Form** (Reset Form Cache first if any metadata changed), at desktop and phone width:

1. The section starts with `min` rows (none when min is 0, then a start bar or New in the header).
2. Add rows up to `max`: New and Clone disappear at the limit. Delete disappears at `min`.
3. With prefill, open the form from a record that has related records: each one is a row, and more than `max` are paged, not lost.
4. Save, remove a saved row, save again: the row's submission is deleted, and after conversion the record it made is handled by the conversion rule.
5. For a public form, open it as a guest: the row component must load, with no message that default answers were not loaded.
6. For signed-in families or members, walk it as a real member: prefilled rows show, and save, remove and save again work.

## Traps

| Trap | What to do |
|---|---|
| Limits changed from what the person said | `rows.stated` in their words builds "1 to 8" as Min 1 and Max 8; other numbers only when they chose them |
| Max left blank | The Repeater takes the default (5 on a new section, 10 once cleared on a saved one). Set min and max on purpose |
| Min 1 on optional rows | It starts the section with one empty row. Use 0 |
| Edit turned on for a page section | No Edit button appears. Rows are edited in place; a row that needs a window is a Table |
| A label typed outside the allowed values | Form Builder cannot keep it. Use New, Add, Create, Insert; Clone, Copy, Duplicate; Delete, Remove, Clear |
| A section planned earlier with Contact 1 on rows of people | Refused, and nothing is changed. Convert the rows still waiting, move the questions to the Contact 2 fields, set the Contact2 rule, run `section` again, rebuild |
| A prefill flow fills nothing | The section has no Section Tag, the tag is not the one the flow passes, or the row component has no Form Template Mapping to the source object. The action's Skipped Mappings output says which |
| A section tag the org lacks | A restricted picklist: add the value to Data Conversion Tag(s) first |
| A removed row comes back after saving | Something removed it from the collection instead of flagging `IsDeleted` |
| A Repeater left on Default ignores the template's custom Contact flow | Default runs the rule's packaged flow. Name the custom flow in the section's Conversion Map Flow |
| A planned section edited in Form Builder | The next build-template rebuild replaces it. Change the spec, then the plan, then rebuild |
| Form (Repeater) Configuration and individual properties together | The configuration wins and every individual property is ignored |

## Done when

- The decision and the row component's shape were recommended with the reason and answered.
- `scripts/repeater.py check` reports no errors and every warning was read, and a planned section carries the `checked` record `section` wrote.
- The settings are in `plan.json` and rebuilt, on the section record, or in the flow, and the org's own property list had every field used.
- Prefill and conversion are handed to new-mapping-flow when planned, with the Section Tag (load `flow-tool-kit:new-mapping-flow` with the Skill tool; in chat, read its SKILL.md).
- The Preview Form walk passed, including a removed saved row being deleted.
