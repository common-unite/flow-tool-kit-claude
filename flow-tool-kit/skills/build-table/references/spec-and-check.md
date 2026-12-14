# Build Table: a whole spec, and what the check reads

Steps 3 and 4. SKILL.md holds the spec's keys and defaults and the commands; this page holds a whole example and the check's list.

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

```bash
python3 scripts/table.py check <spec.json> --org-tags Default,Contacts,Tasks,Cases,Opportunities
```

Fix every error; read every warning to the person when it changes what they will see. On top of the shared rules (component named or JSON, min and max, allowed labels, what a row is and whether the source prints a table, a prefill decision and a Section Tag, conversion values, a maximum never below a count the request states, rows of people on a Contact2 rule and the Contact 2 fields, never the main person's Contact1), it fails a Table with no columns or a blank header, a New or Edit window with no questions or fewer than the row has, a table component whose first section has no fields or whose column is required, a Table whose New, Edit or Clone has no row form, a row form given as JSON or equal to the table component, an unknown row style, and bulk edit without a bulk form. It prints the decision with its reason, for the reply. It warns when the limits differ from `rows.stated` (naming both), when the decision rule points to a Repeater instead, when min or max are set (the Table does not enforce them), when display switches are set on a page section, and when a bulk form is set on a page section.
