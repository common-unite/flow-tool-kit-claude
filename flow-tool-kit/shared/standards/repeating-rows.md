# Repeating rows: Repeaters and Tables

What every skill that builds repeating data follows: repeating-data decides, build-repeater and build-table build. It states the rules once; each build skill's `references/properties.md` lists every property in full. Read from the Flow Tool Kit package source (the page section editor, the form's section renderer, the repeater and table components, the save flow and the Prefill From Mapped Record action). Where the package's own field help says something different, this page says what the code does.

## What a Repeater and a Table are

- A **Repeater is not a component.** It is a page section type (`Component_Type__c` `Repeater`) and a flow screen component (**Form (Repeater)**) that repeats one form component, row by row, every question of the row on the page.
- A **Table is a form component** (root `type` `table`), rendered through the Table component: a page section of type `Table`, or the **Form (Table)** flow screen component. The table shows a few key columns; New and Edit open a window with the row's form.
- The repeated component, the table component and the Table's row form are built by **build-form-component**. Their settings (minimum and maximum rows, the actions and their labels, spacing, the row form) live on the section or the screen component, never in the component.

## Repeater or Table: the printed table first, then what a row is

**1. The source prints the rows as a table** (a header row over blank or filled rows; `source_table` true). The look decides:

| Look | Built as |
|---|---|
| **Original** | A **Table**, whatever the rows are, people included: the original has a table, so the original look designs a Table |
| **Optimised** | By what a row is (2) |
| Not answered | Not decided: **ask the look (form-design does), and do not draw until it is answered.** It is the person's answer, never a default taken ([asking.md](asking.md)), and Repeater or Table is never asked in its place. A plan that already exists still builds as it is |

**2. No source, no printed table, or the optimised look:** decide by **what one row is**.

| One row is | `row_is` | Built as |
|---|---|---|
| A **person typed in full**: a household member, a child, a reference, an emergency contact, an additional contact | `person` | A **Repeater**, up to about 10 people: every question stays on the page, there is room for more, and the minimum and maximum hold. A Table above about 10 |
| A **record in short cells**: a shift, an activity, a cost, a line item | `record` | A **Table** from about 5 rows or about 8 questions a row; a Repeater below that |
| Either, in a section that must stay compact | `condensed` true | A **Table** |

- Count what people **usually** list (`rows.expected`, or the count they gave). A maximum is not a usual count: "one to eight people" is a household, not eight rows.
- **Numbered copies are rows** (Reference 1 and Reference 2, a past job asked three times): one section by this table, with its minimum and maximum, so the organization sets how many; form-design warns on copies. With the original look the source's printed blocks stay.
- **Say which was chosen and why**, in one line, with the other one named: "Your form prints the household as a table and you want it to look like the original, so it is a Table; a Repeater, with every question on the page, comes with the optimised look." Or, with no printed table: "I made the household a Repeater, since each row is a person typed in full; a Table would show one line each and open a window."
- A limit the person stated points to a Repeater where what a row is decides: it keeps both numbers today, and a Table may not. A printed table in the original look stays a Table with a stated limit too, and the person is told that the limit may not be enforced.

Each script's `check` prints the decision and its reason. A printed table whose look is not answered is an error, and so is a Repeater for a printed table in the original look; any other kind that goes against the rule is a warning.

## The row component's shape

1. **JSON on the section** by default: the questions are fixed to this section and nothing else can change them.
2. A **record component** (`<Name>_v0`) when reuse is known at design time. Example: a Contact block asked once as "Who is your main support contact?" and again inside a Repeater for additional contacts. One component, both places reference it, one change reaches both.
3. **Metadata** only later, through convert-to-metadata, once the form is final.

One exception, from the package: a Table's **row form** (the New and Edit window) and a flow repeater's **edit form** are loaded by name only. They are a record component or an existing metadata component, never JSON. The name is in the org before a Table names it, or New and Edit open an empty window: build-template and `table.py --org-components` refuse a name the org lacks, and in chat, where no component is created, a Table needs a row form the org already has (build-table, section 2).

## Rows live in their own section

- On a Form Template every row is its own Form Submission, a child of the main submission, stamped with its own section. A section shows and saves only the rows stamped with it.
- A section never shows, reads or links to another section's rows. Two sections that need the same people are two sets of rows, each filled by its own prefill and converted by its own rule.
- In a screen flow the rows are a record collection the flow owns: the component's **Prefill Collection** goes in and comes back changed.

## Minimum and maximum rows

| Setting | Repeater | Table |
|---|---|---|
| `Min__c` (section), `min` (flow) | That many empty rows are created when there are none, and Delete is not offered at the minimum | Passed to the table but not enforced by it in the package version these notes were read from. 0 or blank is no minimum |
| `Max__c` (section), `max` (flow) | New, Clone and Import stop at the maximum. Prefilled rows beyond it are paged, not dropped | Same as Min: passed, not enforced. 0 or blank is no maximum |
| Not set | A new page section takes the field defaults, Min 1 and Max 5; the flow component's defaults are the same. A `Max__c` of 0, or one cleared on a saved section, is read as 10 on a page section; a `max` of 0 on a flow screen is read as 5. A blank `Min__c` on a saved section is 0 | A new page section still stores the field defaults, 1 and 5, so table.py always writes both: 0 and 0 when the request states no limit |

**The person's own numbers.** `rows.stated` holds their words ("one to eight people", "about 20 shifts"), and the script reads the numbers from them:

- A limit builds as said: "1 to 8" is Min 1 and Max 8. A spec that differs gets a warning naming both, and is kept only when the person chose the other numbers.
- A count is not a limit: "about 20 shifts" sets no maximum. When it might be one, ask. A maximum below a count the request states is an error.
- A limit nobody stated is never invented. A Table writes none (0). A Repeater always has a maximum, so with none stated it gets 99, and the person is told there is room for as many as they need.
- A real ambiguity (does the applicant count as one?) is asked with the stated numbers as the recommended option, and never turned into other numbers by default.

Rules every build checks: both are whole numbers from 0 to 999 (the fields hold three digits), the minimum is never above the maximum, and a Repeater sets both on purpose rather than taking the defaults. A minimum of 1 or more starts the section with that many empty rows; use 0 when the rows are optional. When a Table's count must be limited, say so plainly: use a Repeater, or check the count in the conversion.

## Actions and their labels

| Action | Switch (section) | Label field (section) | Allowed labels | Flow screen |
|---|---|---|---|---|
| New | `Enable_New_Action__c` | `New_Action_Button_Label__c` | New, Add, Create, Insert | `allowNew`, `newButtonLabel` (any text) |
| Edit | `Enable_Edit_Action__c` | `Edit_Action_Button_Label__c` | Edit, Update, Change | `allowEdit`, `editButtonLabel` |
| Clone | `Enable_Clone_Action__c` | `Clone_Action_Button_Label__c` | Clone, Copy, Duplicate | `allowClone`, `cloneButtonLabel` |
| Delete | `Enable_Delete_Action__c` | `Delete_Action_Button_Label__c` | Delete, Remove, Clear | `allowDelete`, `deleteButtonLabel` |

- Every switch is off by default. A label applies only when its switch is on.
- On a section, a label is one of the allowed values: the page section editor offers only those, so another value cannot be kept in Form Builder.
- **Edit on a Repeater page section has no effect**: the section never hands the repeater an edit form, and the repeater shows Edit only when it has one. Rows are edited in place. Edit belongs to Tables, and to a flow repeater given `editFormQualifiedApiName`.
- **A Table needs a row form for New, Edit and Clone**: the page section's row form, or the table component's own default row form. Without either the window opens with nothing to fill in.

## Prefill: rows in

- **Section Tag** (`Section_Tag__c`) is a section's stable identifier. A prefill flow's **Form Submission | Prefill From Mapped Record** action in **Related Records** mode takes the source records and the tag, and returns one row per record for that section. The tag is a restricted picklist sharing the **Data Conversion Tag(s)** value set (Default, Contacts, Tasks, Cases and Opportunities as shipped; add a value in Setup, Picklist Value Sets, before using it). Each tag is used once per Form Template; the package refuses a second section with the same tag.
  - The values an org has, from chat, in one data query, never Tooling (a FieldDefinition read has no values): `SELECT EntityParticle.QualifiedApiName, Value, Label FROM PicklistValueInfo WHERE EntityParticle.EntityDefinition.QualifiedApiName = 'FlowToolKit__Form_Template_Page_Section__c' AND EntityParticle.QualifiedApiName IN ('FlowToolKit__Section_Tag__c')`. It returns the active ones.
- **Every Repeater or Table section's spec names its Section Tag**, proposed from the section's name ("Household members" is `Household Members`), and says whether a prefill flow fills it: `planned` true, or `"none"` with the `reason` the rows start empty. Never just false. With true the tag is written on the section, so the value must be in the org's set first; with none it stays in the spec, ready for a prefill later. Without a tag on the section the action has no section to fill and reports it.
- Related Records mode fills only a section whose component is on the source record's object with a Form Template Mapping (paid edition). On the free edition, or for anything the map cannot say, the prefill flow builds the rows itself. Either way the flow returns them in its `prefillRelatedRecords` output. **new-mapping-flow** builds the prefill flow.
- **Pre-fill Template** (`Prefill_Template__c`): a Form Submission marked as a prefill template whose values seed every new row (defaults such as a relationship or a role). It is not a source of rows. **Never on a form guests fill in:** it is a Form Submission, which guests never get read on, so new rows would start without the defaults and the form would say they could not be loaded. Leave it blank there; a value every row shares is set by the conversion (new-mapping-flow), or on a flow screen through Record.
- In a screen flow: rows in through **Prefill Collection** (`prefillRecords`), defaults for new rows through **Record** (`recordTemplate`).

## Saving and deleting: rows out

- A saved row (it has an Id) that the person removes stays in the collection with `IsDeleted` set to true. A row never saved (no Id) is simply dropped.
- The save flow (**Form Submission Upsert**, its **Filter (Delete Records)** step) deletes only the rows flagged `IsDeleted`. A row left out of the collection is never deleted, and the record it converted to stays.
- Any logic of your own that removes rows (a Flow Section, a custom component) flags them before leaving them out; build-flow-section's scaffold does this.
- In a screen flow the component also returns **Insert Collection**, **Update Collection** and **Delete Collection**, for a flow that saves records of its own object directly.

## Conversion: one setting per section

Only Repeater and Table sections have these, because only their rows convert one by one. **new-mapping-flow** decides and builds what they point at; the build skills only set what it decided.

| Field | What |
|---|---|
| `Conversion_Rule__c` | What each row converts into. **Rows that are people are their own Contacts**: a Contact2 rule with the questions on the Contact 2 fields, in every org type; a row flow of their own is included under Contact2. Contact1 is the form's main person, and the check refuses it on rows of people. The values: Bypass (the default, no conversion), Contact1, Contact2 (each also with Set Mailing Address and Set Other Address), Lead1, Lead2, Case |
| `Conversion_Map_Flow__c` | The flow for this section's rows. Dependent on Conversion Rule. **Default** runs the packaged default flow for the rule, not the template's own Conversion Map Flow. Any other value is a flow's API name, added to the picklist and included under the rule (new-mapping-flow's wiring check) |
| `FlowApiName_Related__c` | Read-only: the flow the rows will run, resolved from the two above |
| `Add_to_Account__c`, `Add_to_Campaign__c` | Link each converted Contact to the converted Account; add each converted Contact or Lead to the submission's Campaign |
| `Contact_Matching_Rules__c`, `Lead_Matching_Rules__c` | Matching rules used to find existing records for the rows. Blank checks every active rule; the section never inherits the template's |
| `Update_Most_Confident_Contact__c`, `Update_Most_Confident_Lead__c` | With several matches, update the most confident one instead of stopping for a person to choose |
| `Contact_Record_Type__c`, `Case_Record_Type__c` | Record type for records created from the rows |
| `Data_Conversion_Tag_s__c` | Tags stamped on each row for your own record-triggered flows; no packaged flow reads them |

A Conversion Map Flow other than Default under Bypass converts nothing: set the rule first.

**A plan or draft made earlier with Contact 1 on rows of people** (2.2.0 and earlier set it on regular Salesforce): the check refuses the spec, the planner leaves the section as it is and says so, and build-template refuses a section checked before this rule. Nothing already in the org is changed, and the people its rows already became stay as they are. To fix it: convert or reprocess any rows still waiting, put the row's questions on the Contact 2 fields, set the Contact2 rule in the spec, run `section` again, and rebuild.

## Where they go

| Place | How it is built |
|---|---|
| A Form Template page section | The section's fields, written into `plan.json` for build-template (which keeps them on every rebuild), or onto an existing section record. In `plan.json` they are exactly what the build skill's `section` command wrote, with its `checked` record: build-template refuses a Repeater or Table section without it. Rows are Form Submissions |
| A screen flow | The **Form (Repeater)** or **Form (Table)** component on a screen, with its properties as input parameters. Rows are any object the flow passes. Inside a Flow Section, build-flow-section owns the screen and its contract variables |

## The build spec

build-repeater and build-table read one JSON spec per Repeater or Table, kept beside the form's plan (`_forms/<slug>/repeating/<section>.json`). repeating-data writes it from the answers; each build skill's page lists the keys only its kind has. The keys both read:

| Key | What |
|---|---|
| `kind` | `repeater` or `table` |
| `where` | `section` (a Form Template page section, the default) or `flow-screen` |
| `title` | The section's name in Form Builder (`Title__c`) |
| `header` | `{title, subtitle, icon, text, show}`: the section's header, or the flow component's header |
| `component` | The repeated component (Repeater) or the table component (Table) by name: a record component as `<Name>_v0`, a metadata component by its name |
| `component_json` | Or the component's JSON, fixed to this section or screen |
| `component_shape` | `json`, `record` or `metadata`, as asked (shape rule above); `component_id` the record component's Id; `component_exists` true when reusing a metadata component |
| `row_is` | `person` (someone typed in full) or `record` (a short line): what one row is, which decides Repeater or Table |
| `source_table` | true when the source prints these rows as a table, else false (no source is false). Always given: in the original look it makes the section a Table. `section` writes it to the plan too |
| `look` | The person's answer, `original` or `optimised`, from the plan's `source_fidelity`. Never a default taken: with `source_table` true and no look, `check` refuses the spec until it is asked. Not needed when the source prints no table |
| `rows` | `{stated, min, max, expected}`: the person's own words about how many, the limits when they chose other numbers (else they come from `stated`), and how many rows people usually have |
| `fields_per_row` | How many questions one row asks; with `rows.expected` and `condensed` it feeds the decision rule |
| `condensed` | true when the section must stay compact |
| `actions` | `{new, edit, clone, delete}`: each `true`, `false`, a label, or an object (`label`, and the window's `modal_title` and `modal_subtitle` for a Table or a flow Repeater's Edit, plus `modal_body` for a Table's Delete) |
| `prefill` | `{planned, reason, section_tag, template}`: `planned` true (a flow fills the rows) or `"none"` with the `reason`; `section_tag` this section's tag, always (page sections); `template` the Pre-fill Template record's Id |
| `conversion` | `{rule, map_flow}` plus any of `add_to_account`, `add_to_campaign`, `contact_matching_rules`, `lead_matching_rules`, `update_most_confident_contact`, `update_most_confident_lead`, `contact_record_type`, `case_record_type`, `data_conversion_tags` (page sections only) |
| `bottom_margin` | Space below the section, `slds-m-bottom_none` to `slds-m-bottom_xx-large` |
| `extra` | Any other page section field by its API name, checked against the kind's property list |
| `flow` | For `flow-screen`: `element_name` (the component's API name on the screen), `object` (the rows' object; Form Submission when blank), `rows_variable` (the record collection bound to Prefill Collection), `new_row_variable` (the record bound to Record, seeding new rows), and `properties` (any other input property by name; a flow resource as `{"ref": "<name>"}`) |

Each script's `check` runs every rule on this page before it writes anything; `section` and `flow-screen` refuse a spec with errors.
