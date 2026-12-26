---
name: consolidate-sections
description: Merges the same questions built as separate sections on several Flow Tool Kit Form Templates into one shared component, after a dry run the person approves. Use only when asked, as in "these forms all ask the same emergency contact questions", "merge the repeated sections" or "consolidate our templates".
---

# Consolidate Sections

**This skill is optional.** It runs only when someone asks, or when build-template offers it once after a build; nothing else depends on it, and a form works the same whether its sections are ever consolidated or not.

Every new section starts as **JSON on the section**, the simplest shape to build and change, so reuse found later shows up as the same questions built several times. This skill finds those repeats across the org, and for the ones the person wants merged it builds one shared component and points each section at it. Each section keeps its own title, header and rules; only where its questions come from changes. The shapes: [component-shapes.md](../../shared/standards/component-shapes.md).

**Reads** org-catalog's `catalog.json` (its `repeated_sections` finding; this skill never measures sections a second way) and the member sections from the org. **Writes** the shared component through build-form-component's writer. **Hands on** to convert-to-metadata when a shared record component is final and should become metadata (load `flow-tool-kit:convert-to-metadata` with the Skill tool; in chat, read its SKILL.md).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([org-changes.md](../../shared/standards/org-changes.md), Changes in the org).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

- **Differences are never settled silently.** A member that differs is kept separate until the person answers for it.
- **No yes to the final list, no build.** `confirm` records a fingerprint of exactly what was shown; the build refuses a consolidation that changed afterwards.
- **`--overwrite` only on a yes:** it replaces project files that hold other content.
- **The old JSON and the replaced records are removed later,** as a separate step the person asks for, never in the same run.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Runtime | What works |
|---|---|
| claude.ai chat with a Salesforce connector | The groups, the questions and the dry run; the repoint and the cleanup are not available from chat yet. Chat deletes nothing. What it hands over: [references/from-chat.md](references/from-chat.md) |
| Claude Code, local or on the web | Everything, a shared component built as **metadata** included |
| claude.ai chat, no connector | Nothing to read the templates with, so nothing is merged: say so in one line. When the person asked for one reusable block ("can we make our contact details one block?"), go on in the same reply: load `flow-tool-kit:build-form-component` with the Skill tool (in chat, read its SKILL.md), which writes and checks the shared block with no org. Never stop at the missing connector |

On Claude Code on the web the CLI is signed in from a secret the person stored in the environment's settings, never from anything typed or pasted in the conversation ([runtime.md](../../shared/standards/runtime.md), Signing in to Salesforce). Run each script by its path in this skill folder.

## Before you start

1. **The org.** Its alias comes from `flow-tool-kit.json` ([project-config.md](../../shared/standards/project-config.md)), else the CLI's default org. Keep this skill's files in `_forms/consolidate-<yyyy-mm-dd>/`.
2. **The catalog.** Run **org-catalog** first if its `catalog.json` is older than a day, or was taken before the latest templates were built. This skill needs every template read in detail and the fields of the groups' objects: `catalog.py collect --templates all` (chat: `next-queries raw.json --templates all`, then build), then `catalog.py collect --fields <objects>` with the records those sections write. The run stops and says so until both are read.
3. **Plans.** If any of these templates are rebuilt from a `plan.json` by build-template, a rebuild from the old plan would put each section's own JSON back. Pass those plans to `build --plan` (step 3), which records the shared component in them, or use the plan route below instead.

## 1. Read the member sections

```bash
python3 scripts/consolidate.py snapshot --catalog ftk-catalog/<customer>/catalog.json --target-org <org-alias> \
  --out _forms/consolidate-<date>/snapshot.json
```

In chat, `python3 scripts/consolidate.py queries --catalog <catalog.json>` prints the queries; run each through the connector, save the rows under each `key` in one JSON file, and pass it as `snapshot --rows <file>` ([references/consolidation.md](references/consolidation.md), The reads).

## 2. The dry run

```bash
python3 scripts/consolidate.py plan --catalog ftk-catalog/<customer>/catalog.json --snapshot _forms/consolidate-<date>/snapshot.json \
  --out _forms/consolidate-<date>/consolidation.json
```

Nothing changes in the org. It lists every **group**: sections on **two or more templates** that ask the same questions (org-catalog's 80% match by field or with labels). Per group:

- **What they share**: the questions the shared component would ask, built from the member closest to the group's typical design.
- **Each member** and where it differs from that: a question it asks that the shared component would not (**loses**), a question it would gain, a label, required, choices or options, a rule that shows or hides a question, or its Form Template Mapping.
- **The recommendation**: one shared **record component**, named for its purpose (`In_Case_Of_Emergency`, offer a better name), with the reason: it is built in the org with no deploy, and one change reaches every section that shows it. Metadata only when the person asks (Claude Code), or later through convert-to-metadata.

### Ask, multiple choice

Read the groups to the person in plain words, one numbered multiple-choice item per group, the recommendation first, at most 4 a round with the rest taken as their recommendation and listed in one line ([asking.md](../../shared/standards/asking.md)). An example: [references/exits-and-traps.md](references/exits-and-traps.md), An example question.

Then record the answers and run the dry run again:

| Answer | Flag |
|---|---|
| Merge this group (no answer means it is not merged) | `--merge g1` (or `--merge all`) |
| Add a question one member has to the shared component (every member that joins then asks it; the dry run names them) | `--add g1:Alternate_Phone__c` |
| A member whose label, required, choices, rule or mapping differs takes the shared version | `--join <section Id>` |
| Keep a member as it is | `--separate <section Id>` |
| Build from another member's design | `--base g1=<section Id>` |
| Another name, a description, or metadata | `--name g1=<Name>`, `--describe g1="<text>"`, `--shape g1=metadata` |

A group whose answers leave fewer than two templates is not merged, and the dry run says so. Write the description yourself, in the documentation standard's shape ([documentation.md](../../shared/standards/documentation.md)): what the block collects and where the answers go; the default only lists the questions.

Read the final list back and, only on a yes:

```bash
python3 scripts/consolidate.py confirm _forms/consolidate-<date>/consolidation.json
```

## 3. Build

```bash
python3 scripts/consolidate.py build _forms/consolidate-<date>/consolidation.json \
  [--plan <template's plan.json> ...] [--out <project's customMetadata folder>]
```

It writes the component files and the Apex files the next step runs, beside `consolidation.json`: [references/exits-and-traps.md](references/exits-and-traps.md), What the build writes.

## 4. Create, repoint, check

Each step on the person's yes:

1. **Create the shared component.** Record: `sf apex run --file _forms/consolidate-<date>/create.apex --target-org <org-alias>`. Metadata, or Flow Tool Kit 5.10 and later: [references/exits-and-traps.md](references/exits-and-traps.md), Creating it as metadata.
2. **Repoint**: `sf apex run --file _forms/consolidate-<date>/repoint.apex --target-org <org-alias>`. It is all or nothing: it stops and changes nothing when a shared component is missing or a section changed since the dry run. Each section keeps its old JSON in its configuration until cleanup.
3. **The round trip**:
   ```bash
   python3 scripts/consolidate.py roundtrip _forms/consolidate-<date>/consolidation.json --target-org <org-alias>
   ```
   It reads every member again: each merged section shows its shared component, asking exactly the approved questions, and every section kept separate is unchanged. Exit 5 lists each difference; `rollback.apex` puts every section back exactly as it was (the shared component stays, unused).
4. **Walk it.** Open each changed template's **Preview Form** and walk the merged sections, every rule both ways. For a public form, a guest needs a sharing rule on Form Component to see a record component; flow-access-fix sets it up.

## 5. Later, a separate step: cleanup

Only after the person has checked the templates and asks, and only after a passed round trip:

```bash
python3 scripts/consolidate.py cleanup _forms/consolidate-<date>/consolidation.json --target-org <org-alias>
```

It lists the old JSON each merged section still carries, and each one-off record component that **nothing uses any more**, and writes `cleanup.apex`. Ask *"Remove the old JSON kept on the three merged sections, and delete the Garden Day Details record component nothing uses now? A. Yes, clean up (recommended) B. Not yet"* and only on a yes run it.

## The plan route: templates rebuilt from plan.json

When the templates are built and rebuilt by build-template from plans in this project, mark the plans instead, and let the rebuild do the work: `scripts/reviewpass.py` proposes switch (an existing component covers a section), promote (the same design on two or more templates) or keep, and changes only the plans the person marks. Members that differ are listed and stay local. Details: [references/review-pass.md](references/review-pass.md).

## Report, exit codes and traps

Report in a few lines, outcome first: what was merged and into what, what the round trip found, what stays separate, and that the old JSON is still there. An example, each exit code other than 0 and each trap: [references/exits-and-traps.md](references/exits-and-traps.md).

## Done when

- The person saw every group, its differences and the recommendation, answered each difference, and said yes to the final list; `confirm` recorded it.
- Only the groups and members the person approved were changed; every section kept separate is unchanged.
- The shared components exist, every merged section shows its own, and the round trip passed.
- Each changed template was walked in Preview Form.
- The old JSON and the replaced one-off records are still there, and the person knows removing them is a separate step.
