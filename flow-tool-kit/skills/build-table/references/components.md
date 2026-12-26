# Build Table: the table and its row form

Step 4 of SKILL.md. build-form-component builds both.

| Component | Holds | Shape |
|---|---|---|
| **The table component** (root type `table`) | The key columns only: three or four fields that tell rows apart (Name, Role, Email), a person's name as one column, none required (required marks belong to the window), with column widths in pixels | JSON on the section by default; a record component when reuse is known at design time |
| **The row form** | Every question of one row, in the order people answer them, with its required questions and rules | A **record component** (`<Name>_v0`) or an existing metadata component: the window loads it **by name**, so it is never JSON |

Both are built by **build-form-component**, on the same object (Form Submission on a page section, or the row object on a flow screen), headerless. The row form may reuse a component the form already has: the same Volunteer Details component can be a Field Set section for the main contact and the row form here. Recommend each shape with the reason and ask; never decide silently.

**The row form is in the org before a Table names it.** The window loads it by name, so a name the org lacks opens an empty New and Edit window. Never name a row form the org lacks.

- **A planned form:** build-template reads each row form's name in the org's Form Components and refuses the build when it is neither there nor a record component the same build creates.
- **A section with no plan:** read the org's Form Components for the name and pass what came back as `--org-components`: `section --format record` and `values` refuse without it.
- **In chat no new form component is created,** so a Table from chat needs a row form the org already has. When it has none, ask one question: the person imports the checked row form first (**Form Components, Import Form Component**) and the Table is built after, or these rows are built as a Repeater now, whose questions go on the section itself.

A table component can also name its own default row form inside its table section (`Default_Table_Form__c`); then the page section's row form is optional (`table.component_has_row_form`). Prefer setting it on the section, where the next person will look.
