# Consolidate Sections: exit codes, what the build writes, and traps

Read this when a command exits with a code other than 0, when something looks wrong after a step, and before reporting the work done.

## Exit codes

| Exit | Meaning | What to do |
|---|---|---|
| 0 | Done | The next step |
| 1 | An error, with the CLI's message | Read it out; most often the CLI is not signed in |
| 2 | The dry run found a problem, or nothing is marked to merge | Fix each, run the dry run again |
| 3 | Not confirmed, changed after it was, or cleanup before a passed round trip | Show the dry run and confirm on a yes; run the round trip |
| 4 | Project files would change | Ask; `--overwrite` on a yes |
| 5 | The round trip found a difference | Read each; fix, or run `rollback.apex` |

## Traps

| Trap | What to do |
|---|---|
| A rebuild puts the JSON back | The template is built from a plan: pass it to `build --plan`, or use the plan route |
| The dry run groups nothing you expected | The catalog is older than the templates: run org-catalog again. Sections must match at 80% (org-catalog's measure) on two or more templates |
| A one-off record component is not grouped | org-catalog's scripts were not found beside this skill (as `org-catalog` or `<plugin name>:org-catalog`): only JSON sections are grouped. Install the whole plugin, or pass `--org-catalog-scripts` |
| The build stops on the checker | Read each error: a field the org lacks, a section with no title, a description the documentation standard rejects. Fix the source section or the answer (`--describe`), then dry run again |
| A shared component's name exists | Pick another with `--name`; the import would change an existing component in place |
| The template still shows the old questions | Metadata: Reset Form Cache. An Experience Cloud LWR site serves its last publish: publish it again |
| Guests see a blank section after the merge | A record component needs the guest sharing rule; flow-access-fix sets it up |

## What the build writes

Step 3. It writes, beside `consolidation.json`:

- `components/<Name>.json` (each shared component's JSON: the base member's design under the shared name, every section, field, rule and condition renamed after it, plus any added questions, checked by build-form-component's checker);
- `create.apex` (record components, through the package's `FormComponentImport.createRecordComponent`; it stops if a component of that name already exists);
- `repoint.apex` and `rollback.apex`.

A metadata component's files go to `--out`, with `package.xml`; a project file that already exists with other content stops the build (exit 4) until the person agrees to `--overwrite`. Every plan given gets each merged section recorded as a reuse of the shared component.

## An example question

Step 2, Ask, multiple choice. One numbered multiple-choice item per group, the recommendation first:

> 1. **In case of emergency** is built three times: Volunteer Application, Youth Camp Registration and Garden Plot Application. The first two ask the same four questions; Garden Plot also asks **Alternate phone**. I recommend one shared record component, In_Case_Of_Emergency, used by all three, with Alternate phone added (Volunteer Application and Youth Camp would then ask it too). 
>    A. Merge all three, adding Alternate phone (recommended)
>    B. Merge the first two; keep Garden Plot's section as it is
>    C. Leave all three as they are
>    Other: ...
>    Additional information (optional): ...

## Creating it as metadata

Step 4, item 1, each on the person's yes.

- **Metadata:** `sf project deploy start --manifest .../package.xml --target-org <org-alias>`, once (no validate-only deploy first), then **Reset Form Cache** in Form Builder.
- **On Flow Tool Kit 5.10 or later:** build without `--out`, then `consolidate.py deploy <consolidation.json> --target-org <org-alias> [--plan ...]`, through Builder Request; the org names the component, and `repoint.apex` is rewritten to that name.

## An example report

> Merged In case of emergency on Volunteer Application, Youth Camp Registration and Garden Plot Application into one shared record component, In_Case_Of_Emergency, with Alternate phone added, and repointed the three sections. The round trip found every template asking the approved questions. Event day details stays as two separate sections, as you chose. The old JSON is still on the three sections; tell me when you want it removed.
