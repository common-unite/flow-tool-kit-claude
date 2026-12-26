---
name: convert-to-metadata
description: Converts a Flow Tool Kit Form Template prototyped in records mode into metadata components, so it lives in source control and deploys to every org. Use for "convert this form to metadata", "the prototype is approved, make it metadata" or "move the record components into the repo".
---

# Convert to Metadata

A Form Template prototyped in **records mode** has its new and extended components built as Form Component records (record type Record Component) and its form-only questions as JSON on the page section, so it could be designed, reviewed and changed without a deploy. When the design is final, this skill turns exactly those pieces into **metadata components** and points the template at them. The shapes are explained in [component-shapes.md](../../shared/standards/component-shapes.md).

**Called by** the person when the prototype is approved, usually after build-template built the template in records mode (`intake.build_mode: "records"`). **Reads** the template from the org, `plan.json`, build-template's build report, org-catalog's `catalog.json` when it is fresh, and `flow-tool-kit.json` for the org's alias. **Uses** build-form-component's `scripts/component.py`, so a converted component is written and checked exactly like one built as metadata from the start.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([org-changes.md](../../shared/standards/org-changes.md), Changes in the org).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

- **Only what was built for this template is converted.** A component the plan answered **reuse** or **update**, the original of an **extend**, a packaged one, and one any other template uses are left alone.
- **No yes to the list, no build.** `confirm` records a digest of exactly what was shown; the build refuses a conversion that changed afterwards.
- **`--overwrite` only on a yes:** it replaces project files that hold other content.
- **The original records are deleted later,** as a separate step the person asks for, never in the same run.

## What is converted, and what is not

| The template uses | What happens |
| :- | :- |
| A record component build-template's records mode built in place of a planned metadata component (its build report's `convert_later`, or `built_shape: "record"` on the plan's component) | Converted to a metadata component under the same name |
| Without those marks (a plan built before build modes, or by hand): a record component the plan built for this form (`shared-new`, `extend` (the new version), `shared-record`, `form-only`) | Converted, the same way |
| A page section with its own JSON (the section editor's custom mode) | Converted to a metadata component of its own, named after the section's title |
| A metadata component (the org's own or packaged) | Left alone |
| A record component the reuse question answered **reuse** (or **update**), or the original of an **extend** | Left alone: it is referenced, not part of this form |
| Flow, Lightning Web Component and Display Text sections | Left alone: they draw no component |

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Runtime | What works |
|---|---|
| Claude Code, local or on the web, with the Salesforce CLI signed in | Everything below |
| claude.ai chat with a Salesforce connector | The dry run: run the snapshot queries through the connector, then `plan` in the code sandbox, and walk the person through the list. Hand over `conversion.json` |
| claude.ai chat, no connector | Nothing to read the template with |

In chat, say in one line: "Deploying metadata needs Claude Code; open the project there with this conversion file and it carries on from the build." The form itself never waits for this: it works as records, and chat goes on building and changing it.

On Claude Code on the web the CLI is signed in from a secret the person stored in the environment's settings, never from anything typed or pasted in the conversation ([runtime.md](../../shared/standards/runtime.md), Signing in to Salesforce). Run each script by its path in this skill folder.

## Before you start

1. **The org and the project.** The org's alias comes from `flow-tool-kit.json` ([project-config.md](../../shared/standards/project-config.md)), else the CLI's default org. Name the org in the same message as the dry run. Work inside the Salesforce project the components should land in (a folder below `sfdx-project.json`), and keep the conversion's own files in `_forms/<slug>/convert/`.
2. **The template.** Its Id, or its exact Name.
3. **The plan and the build report,** `plan.json` for this form and, when build-template saved it, its build report. How their marks decide what is converted, and what happens without them: [references/snapshot.md](references/snapshot.md), What the plan and the build report decide.
4. **The catalog** (optional). org-catalog's `catalog.json`, when under 24 hours old, adds the components that place another component to the "used elsewhere" check.

## 1. Read the template

```bash
python3 scripts/convert.py snapshot --template "<Id or Name>" --target-org <org-alias> --out _forms/<slug>/convert/snapshot.json
```

In chat, `python3 scripts/convert.py queries --template "<Id or Name>"` prints the first queries and `queries --snapshot <file>` the follow-up ones; run each through the connector and save the rows under its `key` ([references/snapshot.md](references/snapshot.md), Reading the org in chat).

## 2. The dry run

```bash
python3 scripts/convert.py plan --snapshot _forms/<slug>/convert/snapshot.json --plan _forms/<slug>/plan.json \
  [--build-report <build-template's report.json>] [--catalog ftk-catalog/<customer>/catalog.json] \
  --out _forms/<slug>/convert/conversion.json
```

Nothing changes in the org or the project. It prints three lists and writes them to `conversion.json`:

- **Convert to metadata**: each record component and JSON section, why it is converted, where the template uses it, the metadata component name it becomes, and every section, field, rule and condition record name it creates, plus a new Form Object when the org has none for its object.
- **Left alone**: every component the template references, with the reason (already metadata, packaged, the plan's answer was reuse, used by another template or component).
- **Repointed**: every page section (and the template's header or footer) that changes, with the value before and after.

It also prints the Form Labels the converted text uses, **problems** (exit 2: the conversion cannot run until each is fixed) and **warnings**.

**Read the three lists to the person in plain words, and ask in one message only what the run raises,** each with a recommendation: *"I will convert Household Members (a record component built for this form) and the Plot preferences section into metadata components, and leave Contact Details as it is. Two sections of the template change. Go ahead?"* The other questions a run can raise, with the option each sets: [references/dry-run-questions.md](references/dry-run-questions.md).

Rerun the dry run with the answers, read the changes back, and only on a yes:

```bash
python3 scripts/convert.py confirm _forms/<slug>/convert/conversion.json
```

## 3. Build

```bash
python3 scripts/convert.py build _forms/<slug>/convert/conversion.json --out <package directory>/main/default/customMetadata \
  [--clear-managers] [--clear-prefill]
```

It writes the metadata record files into the project (the folder it already keeps custom metadata in, else the one above), and the deploy's files beside `conversion.json` ([references/exits-and-traps.md](references/exits-and-traps.md), What the build writes). Files the project already holds with other content stop the build and nothing is written (exit 4).

## 4. Deploy, verify, repoint

Each step with the person's yes:

1. **Deploy** only the new records, once, on the person's yes. No validate-only deploy first: the deploy itself fails whole, changing nothing, when something is wrong.
   ```bash
   sf project deploy start --manifest _forms/<slug>/convert/package.xml --target-org <org-alias>
   ```
   Fields the components use must already be in the org; a deploy that names a missing field fails here.
   On Flow Tool Kit 5.10 or later: build without `--out`, then `convert.py deploy` instead ([references/package-path.md](references/package-path.md)).
2. **Land the Form Labels** in the project, so the components deploy anywhere: `sf project retrieve start --manifest _forms/<slug>/convert/labels.xml --target-org <org-alias>` (only when `labels.xml` was written; packaged labels ship with Flow Tool Kit).
3. **Verify** every component is in the org with every section, field and rule: `python3 scripts/convert.py verify _forms/<slug>/convert/conversion.json --target-org <org-alias>`. Exit 5 names what is missing; do not repoint until it passes.
4. **Reset Form Cache** in the Form Builder's footer: forms are served from the platform cache.
5. **Repoint the template**: `sf apex run --file _forms/<slug>/convert/repoint.apex --target-org <org-alias>`. It is all or nothing: it stops and changes nothing when a new component is missing or a section changed since the dry run (then take a new snapshot and dry run).
6. **Walk it.** Open the template's **Preview Form** and walk every page: each converted section, every field, every rule both ways. For a public form, open it as a guest too.

`rollback.apex` puts every repointed section back exactly as it was (the metadata components stay in the org, unused) if the walk fails.

## 5. Later, a separate step: delete the originals

Only after the person has checked the converted template and asks:

```bash
python3 scripts/convert.py cleanup _forms/<slug>/convert/conversion.json --target-org <org-alias>
```

It reads the org again and lists each converted record component that **nothing uses any more**, and those still in use, which it never offers. It writes `cleanup.apex`; ask *"Delete the original Household Members record component? The template now uses the metadata one, and nothing else uses the record."* and only on a yes run `sf apex run --file _forms/<slug>/convert/cleanup.apex --target-org <org-alias>`.

Deleting a component deletes its sections, fields and rules with it; a JSON section leaves no record behind. In chat, the person can delete the record from the Form Components tab instead.

## Report, exit codes and traps

Report in a few lines, outcome first. An example, each exit code other than 0 and each trap, with what to do: [references/exits-and-traps.md](references/exits-and-traps.md).

## Done when

- The person saw the dry run (every component converted, every one left alone, every place repointed) and said yes; `confirm` recorded it.
- Only the record components and JSON sections built for this template were converted; every referenced component is unchanged.
- The metadata files are in the project, deployed, verified, and the Form Labels they use are in the project.
- The template is repointed, the cache reset, and Preview Form walked.
- The original records are still in the org, and the person knows deleting them is a separate step they can ask for.
