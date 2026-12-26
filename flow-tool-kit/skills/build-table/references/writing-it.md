# Build Table: writing it where it goes

Step 6 of SKILL.md. The spec's `check` has passed. Take the part for the place the rows go.

## A page section in a planned form

`python3 scripts/table.py section <spec.json> --out <file>`

Put the keys on the section in `plan.json`, `checked` among them, with `component` naming the table component's entry, and rebuild with build-template, which keeps them on every rebuild.

## An existing page section, no plan

`python3 scripts/table.py section <spec.json> --format values --org-components <names>` (or `--format record`, the same fields as JSON)

- **Claude Code,** after a yes that names the org and the section: `sf data update record --sobject FlowToolKit__Form_Template_Page_Section__c --record-id <Id> --values "<output>" --target-org <org-alias>`, then read the section back.
- **Chat:** not available yet, since no script carries this write. Hand the person the values to set in the section's **Customize**, or the command for Claude Code.

## A screen flow

`python3 scripts/table.py flow-screen <spec.json> --out <file>`

Paste the `<fields>` element into the screen in the flow file, beside the rows' record collection variable (`flow.rows_variable`), then deploy. In chat, the person builds the flow in Flow Builder, or Claude Code deploys the file. Inside a Flow Section, hand it to build-flow-section (load `flow-tool-kit:build-flow-section` with the Skill tool; in chat, read its SKILL.md).

- Bind **Prefill Collection** to the rows variable.
- Read **Insert**, **Update** and **Delete Collection** to save rows of the flow's own object.
- Use **Active Row** or the Changed Trigger outputs for components that react while the person works.

## The row form goes in two fields

The form reads `Edit_FormQualifiedApiName__c`, while the Page Section Preview on a record page reads `Alternate_FormQualifiedApiName__c` (the package's own help text says the opposite). The script writes the same name into both, so both show the same window.

## What a page section does not do

In the package version these notes were read from:

- **Min and Max are not enforced** by the Table. If the count matters, use a Repeater, or check the count in the conversion.
- **The display switches** (row numbers, hidden headers and footer, column resize, row style, row indicators) are applied by the Page Section Preview only; the form itself shows default rows, and removed rows always disappear rather than staying marked. Set them if wanted, then check Preview Form.
- **Bulk edit** is never turned on for a page section, so a bulk form there is unused. Bulk edit, bulk delete and bulk reset are flow screen features.
