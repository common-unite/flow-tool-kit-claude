# Build Repeater: the spec, and what the check reads

Step 5 of SKILL.md.

## The spec

One JSON file per Repeater (`_forms/<slug>/repeating/<section>.json`), with the common keys from the shared standard and these:

| Key | What |
|---|---|
| `kind` | `repeater` |
| `repeater.record_spacing` | Space above every row: none, xxx-small, xx-small, x-small, small, medium, large, x-large, xx-large |
| `repeater.hide_divider` | true hides the line between rows |
| `flow.edit_form` | Flow screen only: the edit window's form by name, needed for Edit to show |

Invented example, a garden plot application asking for additional contacts:

```json
{"kind": "repeater", "where": "section", "title": "Additional contacts",
 "header": {"title": "Additional contacts", "subtitle": "Anyone else we may call about your garden plot."},
 "component": "Support_Contact_v0", "component_shape": "record",
 "row_is": "person", "source_table": false, "rows": {"stated": "up to 4, optional", "min": 0, "expected": 2}, "fields_per_row": 5,
 "actions": {"new": "Add", "delete": "Remove"},
 "prefill": {"planned": true, "section_tag": "Contacts"},
 "conversion": {"rule": "Contact2", "map_flow": "Default", "add_to_account": true},
 "repeater": {"record_spacing": "small"}}
```

A Repeater with a header hidden and no rows shows a start bar with New (and Import on a flow screen), so a hidden header is fine.

## What the check reads

`check` enforces the shared rules and prints the decision with its reason, for the reply. Each message names what to change.

**Errors:**

- the component is neither named nor given as JSON;
- min is above max;
- a maximum is below a count the request states;
- a label the section editor does not offer;
- a property the package does not have;
- no word on what a row is (`row_is`);
- no word on whether the source prints the rows as a table (`source_table`);
- a printed table in the original look: that is a Table, so a Repeater is refused;
- a printed table with the look not answered: ask it first;
- no prefill decision (`planned` true, or `"none"` with a `reason`);
- no Section Tag;
- a tag the org lacks, when the org's tags are given (`--org-tags`);
- rows of people on a Contact1 rule;
- rows of people with a question on a Contact1 field, whatever the rule;
- a Conversion Map Flow under Bypass.

A Lead rule, Bypass or no conversion passes unchecked.

**Warnings:**

- no maximum set: the Repeater would take 1 and 5, so set both on purpose (99 when nobody stated a limit);
- the limits differ from `rows.stated`;
- rows of people on a Contact2 rule from a component given by name, whose questions were not read;
- the decision rule points to a Table;
- Edit is on for a page section, where it has no effect (rows are edited in place).
