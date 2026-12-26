# Build Table: the spec, its defaults, and what the check reads

Step 5 of SKILL.md.

## The keys and the defaults

One JSON file per Table (`_forms/<slug>/repeating/<section>.json`), with the common keys from the shared standard and these:

| Key | What |
|---|---|
| `kind` | `table` |
| `table.columns` | The key columns, each by the header people read. A person's name is one column (`table.split_name` true only when the person asked for two) |
| `table.row_fields` | Every question of one row, as the row form asks them. Empty, or fewer than the row has, and the window would open blank or short: the check fails |
| `table.row_form` | The row form by name. Required when New, Edit or Clone is on, unless `table.component_has_row_form` |
| `table.bulk_form` | Flow screen: the form for changing several selected rows at once |
| `table.bulk_edit` | Flow screen: turns on bulk edit (needs `bulk_form` and Edit) |
| `table.row_numbers`, `table.hide_column_headers`, `table.hide_footer`, `table.prevent_column_resize`, `table.disable_row_action_indicators` | Display switches (true or false) |
| `table.row_style` | `plain` (the default: no stripes, no column borders), `hideBorders`, `slds-table_striped` or `slds-table_col-bordered` |
| `actions.<name>.modal_title`, `.modal_subtitle` | The window's wording for New, Edit, Clone and Delete; `actions.delete.modal_body` the confirmation's message |

**The defaults, for every Table at any fidelity** (`table.py` writes them; form-design reads the same ones for the canvas). Set a key only to change one, because the person asked:

| Setting | Default |
|---|---|
| Row action indicators | Off (`Table_Disable_Row_Action_Indicators__c` true) |
| Row style | `plain` (`Table_Row_Style__c` written as null) |
| New, Edit and Delete | On; New and Edit open a window with every question of the row |
| Name | One column |
| Required marks | None in the headers; required questions are marked in the window |
| Footer (the row count) | Shown, as the package does. No default hides it, and "0 of 0" on an empty table is that footer |
| Minimum and maximum | Only what the person stated (`rows.stated`). Both are always written, 0 for no limit, so a new section never takes the field defaults 1 and 5 |

## A whole spec

Invented example, a volunteer roster on an event sign-up form:

```json
{"kind": "table", "where": "section", "title": "Volunteer roster",
 "header": {"title": "Your volunteers", "subtitle": "Add each person who will help on the day."},
 "component": "Volunteer_Roster_Table_v0", "component_shape": "record",
 "row_is": "person", "source_table": false, "rows": {"stated": "about 20 volunteers"}, "fields_per_row": 6,
 "actions": {"new": {"label": "Add", "modal_title": "Add a volunteer"},
             "edit": {"label": "Edit", "modal_title": "Volunteer details"},
             "delete": {"label": "Remove", "modal_title": "Remove this volunteer?"}},
 "prefill": {"planned": true, "section_tag": "Contacts"},
 "conversion": {"rule": "Contact2", "map_flow": "Default"},
 "table": {"row_form": "Volunteer_Details_v0", "columns": ["Name", "Email", "Role"],
           "row_fields": ["Name", "Email", "Role", "Title", "T-shirt size", "Availability"]}}
```

## What the check reads

It prints the decision with its reason, for the reply. On top of the shared rules (repeating-rows.md, The build spec), it reads these.

**Errors:**

- no columns;
- a blank header;
- a New or Edit window with no questions;
- a window with fewer questions than the row has;
- a table component whose first section has no fields;
- a table component with a required column;
- New, Edit or Clone with no row form;
- a row form given as JSON;
- a row form equal to the table component;
- an unknown row style;
- rows of people with a question or a column on a Contact1 field, whatever the rule;
- on a flow screen, bulk edit without a bulk form.

**Warnings:**

- the limits differ from `rows.stated` (naming both);
- the decision rule points to a Repeater;
- min or max is set (the Table does not enforce them);
- display switches set on a page section;
- a bulk form set on a page section;
- rows of people on a Contact2 rule from components given by name, whose questions were not read.
