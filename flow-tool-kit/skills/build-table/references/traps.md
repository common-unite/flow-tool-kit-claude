# Build Table: the walk and the traps

Read this when a Table does not behave as planned, and before reporting one done. Each row is a trap seen on a real build and what to do.

## Walk it

In the template's **Preview Form** (Reset Form Cache first if any metadata changed), at desktop and phone width:

1. The table shows the key columns only, readable at phone width.
2. New opens the row form with its title; every question is there, required ones enforced. Edit opens it with the row's answers. Clone copies a row.
3. Delete asks first, then the row disappears; save, and its submission is deleted.
4. With prefill, open the form from a record with related records: one line per record.
5. Open the record page's Page Section Preview too if people configure there, and compare.
6. For a public form, open it as a guest: the table component and the row form must both load, with no message that default answers were not loaded.
7. For signed-in families or members, walk it as a real member: prefilled rows show, and save, remove and save again work.

## Traps

| Trap | What to do |
|---|---|
| A section planned earlier with Contact 1 on rows of people | Refused, and nothing is changed. Convert the rows still waiting, move the questions to the Contact 2 fields, set the Contact2 rule, run `section` again, rebuild |
| New or Edit opens an empty window | No row form: set `table.row_form` (both row form fields) or the table component's default row form |
| The row form given as JSON | The window loads by name only. Build it as a record component |
| The table component used as the row form | The window then shows only the key columns. The row form is its own form component with every question |
| Row numbers, row style or hidden headers do not show on the form | Applied only by the Page Section Preview in this package version. Check Preview Form, and tell the person |
| 20 shifts and a maximum of 5 | The field default, taken when nothing was written. `rows.stated` holds the request's words, and the check fails a maximum below its count |
| Column headers missing | The table reads its columns from its component's **first** section only. A text block above the rows (`rich_text` on the plan's section) becomes that first section: put the words in `header.text`. `section` writes `rich_text` as null and the build refuses it added back |
| A maximum that does nothing | The Table does not enforce Min or Max. Use a Repeater for a hard limit |
| Bulk edit missing on a page section | Not offered there. Use a flow screen, or edit rows one by one |
| `enableFilter` set to "false" still shows the filter | It is a text input; any value turns it on. Leave it out to keep it off |
| Every question as a column | A wide table nobody can read on a phone. Three or four key columns; the rest in the row form |
| A section tag the org lacks | A restricted picklist: add the value to Data Conversion Tag(s) first |
| A planned section edited in Form Builder | The next build-template rebuild replaces it. Change the spec, then the plan, then rebuild |
