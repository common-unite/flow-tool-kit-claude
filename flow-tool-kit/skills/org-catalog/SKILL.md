---
name: org-catalog
description: Catalogs a Salesforce org's Flow Tool Kit (FTK) Form Components and Form Templates, where each is used, and the sections repeated across templates, so new forms reuse what exists; never before a form's first canvas. Use directly for "what form components do we already have?", "can this form reuse our address block?", "refresh the catalog", or whether a field name is free on Form Submission.
---

# Org Catalog

A reuse map of what the org already has. It reads every Form Component, every Form Template and every place that names a component, and writes `catalog.json` (for the other skills) and `catalog.md` (for people) into the project. In a form build it runs after the first canvas, on the person's yes. The org's saved component library is looked at first, every time (step 1).

Reuse is about Form Components: the blocks of questions placed in the sections of many Form Templates. A Form Template is one whole form.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

- **It never changes the org.** It reads configuration only: components, templates, style settings, themes and, at the field read, field definitions. It never reads a Form Submission or any respondent's answers.
- **It never decides reuse.** It names the existing component, its shape, its fields and where it is used, and the person chooses **reuse**, **extend** or **new**. For anything extended or new it recommends a shape with the reason, and asks ([component-shapes.md](../../shared/standards/component-shapes.md)).
- **Say what was not read, in one line,** with what it means for this form. It is not a list of errors and not a stop.

**When a read is refused** (a chained command, a listing, a script), write one line to the person saying what was refused before the next tool call: "Reading the catalog with a combined command was refused, so I'm running its own command." Then, with no yes, only the plugin's own command on its own, or the file reader (Read, Glob, Grep), each on the plugin's and the project's own files. Any read of the org, or anything else, needs their yes first ([refused-commands.md](../../shared/standards/refused-commands.md), A refused read).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | How it reads the org |
|---|---|
| Claude Code (local or on the web) with the Salesforce CLI | `catalog.py collect` runs every query itself, then retrieves (read only, nothing is deployed) the org's flows, Lightning pages, site pages and its own Lightning web components to find every place a form is named |
| claude.ai chat with a Salesforce connector that runs SOQL | The connector runs each query; `catalog.py` (in code execution) says which queries are next and builds the catalog from the rows. "Used in" then covers Form Templates and components only, and the catalog says so (`placements.complete` is false) |
| Chat without a connector, or no org connected | One line saying so, and an empty catalog marked `no org` |

Python 3 standard library only. Run the script by its path in this skill folder: `python3 scripts/catalog.py ...`.

## The run

### 1. The saved library first, then the org

**"What do we already have?", a count or a list is answered from the saved component library, with no read of the org.** It is an artifact in the person's Claude account, titled "<Org> component library". ToolSearch for the artifacts tools, then list this account's artifacts once.

- **One is there** (this org's: the org named, or the one library in the list): read its `project/org-components.json` by its path, saved as it came into `_library/project/`, then run both commands:

  ```bash
  python3 ../ftk-design-system/scripts/org_components.py find --library _library --limit 200   # add "address" for one kind
  python3 ../ftk-design-system/scripts/org_components.py age --library _library
  ```

  **`find` prints the plugin's version line first: the first reply in this chat says it, once.** Then tell the person what it lists, then the age line as printed and, as a statement, that you can sync it again when they ask. The run ends here, or at step 5 for a reuse question. A sync, only on their yes: load `flow-tool-kit:ftk-design-system` with the Skill tool (in chat, read its SKILL.md), then ftk-design-system's `references/org-components.md`, Refresh, only when asked.
- **None, or no artifacts tools:** go on to the org below. After the answer, offer once to save a library from the org, so later forms need no read of it (ftk-design-system's `references/org-components.md`, The offer). When the reply already asks reuse, extend or new, the offer waits for the next reply.
- **Several, and no org named:** ask which, by title.
- **Whether a field name is free:** look in the library's `project/fields.json` first ([references/name-check.md](references/name-check.md), With a library, no catalog).
- **Where a component is used, or sections repeated:** say the library's age and offer the resync or an org read, and read only on their yes. "Refresh the catalog" is that yes.

**Find the org.** In Claude Code use the alias in `flow-tool-kit.json` for this org, otherwise the Salesforce CLI's default org. In chat, look for a Salesforce connector with a query tool. None: step 6.

**A catalog of this org under 24 hours old is reused, after one change probe:** `catalog.py check <catalog.json> --org-id <Id>` ([references/the-reads.md](references/the-reads.md), The change probe). Exit 0: reuse it and read nothing else. Exit 2: read it again. Claude Code's `collect` does this by itself.

### 2. Read it

The first read is an inventory, with no form JSON and no field: what it holds and why, [references/reading-the-org.md](references/reading-the-org.md).

- **Claude Code:** `python3 scripts/catalog.py collect --target-org <org-alias> --config flow-tool-kit.json`
- **Chat with a connector:** `python3 scripts/catalog.py next-queries raw.json` lists the queries. Send every one together, in one message, save each answer to a file and add it with `catalog.py add raw.json --key <key> --records-file rows.json`, then run `next-queries` again until it prints `[]` (`references/the-reads.md`, Chat: the round). Never run the SOQL without its `LIMIT`. At the first error, or a result too large: the same page, Chat: errors, pages and sizes.

Then `python3 scripts/catalog.py build raw.json --config flow-tool-kit.json`.

### 3. Save where the other skills find it

Both paths write `ftk-catalog/<customer>/catalog.json`, `catalog.md` and `raw.json`. A customer has one catalog folder, whatever the sandbox: how `<customer>` is found, `references/the-reads.md`, The catalog's folder. The format, key by key: [catalog-format.md](../../shared/standards/catalog-format.md).

- Put the catalog's path in `flow-tool-kit.json` under this org (`orgs.<org Id>.catalog`), and its `platforms` there too, so nobody asks what the org already says.
- In chat, write the files to the outputs folder and suggest adding them to the claude.ai Project's files, so the next chat reads them.
- `conversion` in the catalog is the org type and each Flow Tool Kit extension's state: every skill that plans a conversion reads it first (`references/the-reads.md`, The conversion block).

### 4. Tell the person, in a few lines

The script answers what the catalog holds, its version line first (said once, in this chat's first reply). Run it as one command of its own, and never write a script, an inline `python3 -c` or a heredoc to read `catalog.json`:

```bash
python3 scripts/catalog.py find <catalog.json>              # the whole org
python3 scripts/catalog.py find <catalog.json> "address"    # what do we already have like this?
```

Something it cannot answer: read the line in `catalog.md` with the file reader, or say so. Lead with the counts, then what is reusable, then anything that needs attention, and say plainly what is missing: `references/the-reads.md`, Telling the person.

### 5. A reuse question goes on to build-form-component

When the person asked about reusing, extending or building a form piece ("can we reuse our address block?", "what pieces do we have for a new form?"), the catalog is never the whole answer. After the few lines of step 4, in the same reply, load `flow-tool-kit:ftk-start` with the Skill tool when it has not run in this conversation, then `flow-tool-kit:build-form-component` with the Skill tool (in chat, read each SKILL.md).

build-form-component names the best match for each piece (with a library from `org_components.py find` or `closest`; from `catalog.py find` only when there is no library; once per piece), its fields and where it is used, and lays out three choices with one recommended: **reuse** it as it is, **extend** it (a new version with the extra fields; the original stays as it is), or build **new**. The reuse part is not answered from here, and nothing is built until the person chooses. Only a refresh, a count or a field-name check ends at org-catalog.

### 6. No org

Say so in one plan line, including that reuse against the org's components was not checked, and write an empty catalog: `python3 scripts/catalog.py empty`. In claude.ai chat the org is read through the person's own Salesforce connector and nothing else: name it as the way to connect, and never ask how to sign in or offer a login, an auth URL or a token as a choice ([org-changes.md](../../shared/standards/org-changes.md), Never a credential in the conversation). What to say, and an org without Flow Tool Kit: `references/the-reads.md`, No org.

## What is read later, or asked of the catalog

| When | What to run | Page |
|---|---|---|
| A component is chosen for reuse or as an example, or a template as an example | The detail read: `--detail`, `--templates`, then `build`. `detail: "not read"` means read it before deciding | `references/the-reads.md`, The detail read |
| A step maps or creates fields | The field read, for that form's objects only: `--fields _forms/<slug>/plan.json`, then `build`. An object missing from `fields_index` is **not read yet**, not "has no fields" | `references/the-reads.md`, The field read |
| Before any new field, on any object, or "is this field name free?" | With a library, step 1. With a catalog, `catalog.py meaning-check` first: name the existing field and recommend it. Then `catalog.py name-check`, and never create a `twin` (a packaged field's name without its prefix) | [references/name-check.md](references/name-check.md); what is added when nothing fits: [extending-the-org.md](../../shared/standards/extending-the-org.md) |
| A design's sections, after the first canvas and before a redraw puts components in | `catalog.py check`, then `catalog.py match`. A match is a question: every `decision` in `match.json` starts empty | [references/matching.md](references/matching.md) |
| A new form should look like the org's others | `catalog.py look <catalog.json> --plan <plan.json> --edits`, put on the draw only on a yes | `references/the-reads.md`, The org's look |
| "Where is this component used?", and before any update in place | `components[].used_in`. `placements.complete` false: say which kinds of place were not read | [references/where-used.md](references/where-used.md) |
| The brand in the org's Form Style defaults (`brand_kit.found`) | Nothing to run. The brand kit itself is an artifact in Claude, not in the org | [references/brand-kit-detection.md](references/brand-kit-detection.md) |

## Done when

The run is done when the catalog is saved with its time, the person heard the counts and the problems in a few lines, `flow-tool-kit.json` points to it, a reuse question went on to build-form-component with reuse, extend and new as three choices, and no decision was made for the person. Line by line, with the usual mistakes, for a run that went wrong or a step the person corrects: [references/common-mistakes.md](references/common-mistakes.md).
