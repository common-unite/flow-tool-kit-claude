# Build Repeater: writing it where it goes

Step 6 of SKILL.md. The spec's `check` has passed. Take the part for the place the rows go.

## A page section in a planned form

`python3 scripts/repeater.py section <spec.json> --out <file>`

Put the keys on the section in `plan.json`, `checked` among them, with `component` naming the row component's entry, and rebuild with build-template, which keeps them on every rebuild.

## An existing page section, no plan

`python3 scripts/repeater.py section <spec.json> --format values` (or `--format record`, the same fields as JSON)

- **Claude Code,** after a yes that names the org and the section: `sf data update record --sobject FlowToolKit__Form_Template_Page_Section__c --record-id <Id> --values "<output>" --target-org <org-alias>`, then read the section back.
- **Chat:** not available yet, since no script carries this write. Hand the person the values to set in the section's **Customize**, or the command for Claude Code.

## A screen flow

`python3 scripts/repeater.py flow-screen <spec.json> --out <file>`

Paste the `<fields>` element into the screen in the flow file, beside a record collection variable named in `flow.rows_variable` (and a record for `flow.new_row_variable`), then deploy. In chat, the person builds the flow in Flow Builder, or Claude Code deploys the file. Inside a Flow Section, hand it to build-flow-section (load `flow-tool-kit:build-flow-section` with the Skill tool; in chat, read its SKILL.md), which owns the screen and its contract variables.

- Bind **Prefill Collection** to the rows variable so rows survive Back.
- Read **Insert**, **Update** and **Delete Collection** when the flow saves rows of its own object. For Form Submission rows, pass the rows variable to the packaged save flow's `relatedRecords`, which deletes rows flagged `IsDeleted`.
- Set Edit only with `flow.edit_form`, and never mix **Form (Repeater) Configuration** with individual properties: when it is set it replaces them all.
