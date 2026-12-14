# Repeating Data: common mistakes

Read this before handing off the spec. Each row is a mistake seen on a real form and what to do instead.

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
