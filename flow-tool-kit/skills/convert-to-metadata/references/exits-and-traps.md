# Convert to Metadata: exit codes, what each step reads and writes, and traps

Read this when a command exits with a code other than 0, when something looks wrong after a step, and before reporting the work done.

## Exit codes

| Exit | Meaning | What to do |
|---|---|---|
| 0 | Done | The next step |
| 1 | An error, with the CLI's message | Read it out; most often the CLI is not signed in |
| 2 | The dry run (or the checker) found a problem | Fix each, run the dry run again |
| 3 | Not confirmed, or changed after it was | Show the dry run, confirm on a yes |
| 4 | Project files would change | Ask; `--overwrite` on a yes |
| 5 | Verify found a component missing or incomplete | Read the deploy's errors; deploy again |

## Traps

| Trap | What to do |
|---|---|
| The template still shows the old form | Reset Form Cache in Form Builder |
| A second dry run after the deploy says the names are taken | It sees the components you just deployed. Carry on from the confirmed `conversion.json` (verify, repoint) instead of planning again |
| A record component and a metadata component share a name until cleanup | Expected. A name ending `_v0` draws the record, the plain name draws the metadata. org-catalog lists both until the record is deleted |
| A converted record component is used by another template too | The dry run leaves it alone unless included by name; if included, only this template is repointed and the other keeps the record. Cleanup will not offer it while anything uses it |
| A field in a design is gone from the org | The deploy fails naming it. Create the field, or remove the question in Form Builder, then take a new snapshot |
| A metadata component that places a record component | Not possible in metadata; the dry run lists it as a problem |
| A JSON section copied into several templates | Each conversion is this template's only. Convert the other templates separately, or point them at the new component by hand |
| A public form after the conversion | A metadata component needs no guest sharing rule; the fields still need guest field access as before |

## What the snapshot reads

Step 1. It reads the template, its pages and sections, every record component they draw (and any those place in turn), every other template, section and record component that names them, the org's Form Objects, the names of the org's own metadata components and their children (so nothing is overwritten), and the Form Labels the designs use.

## What the build writes

Step 3. It writes the metadata record files into the project (`FlowToolKit__Form.<Name>.md-meta.xml`, `FlowToolKit__Form_Section.<Name>.md-meta.xml` and so on), and beside `conversion.json`: `components/<Name>.json` (each converted design, the source to edit from now on), `package.xml` (exactly the new records, for the deploy), `labels.xml` (the org's own Form Labels and translations the components use), `repoint.apex` and `rollback.apex`. A file the project already holds with other content stops the build and nothing is written (exit 4); `--overwrite` only after the person agrees.

## What the repoint changes

Step 4, item 5. A converted record section now names `<Name>` instead of `<Name>_v0`; a converted JSON section switches to component mode and keeps its old JSON in its configuration, as the section editor does.

## An example report

A few lines, outcome first:

> Converted Household Members and the Plot preferences section of Garden Plot Application into metadata components (2 forms, 2 sections, 7 fields, 2 rules and 2 conditions: 15 files in force-app/main/default/customMetadata, plus 1 Form Label with its Spanish translation), deployed them to the Riverside sandbox and repointed two sections. Contact Details and the packaged header were left as they are. The original Household Members record is still in the org. Tell me when you want it deleted.
