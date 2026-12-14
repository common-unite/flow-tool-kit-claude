---
name: org-catalog
description: Catalogs a Salesforce org's Flow Tool Kit (FTK) Form Components and Form Templates, where each is used, and the sections repeated across templates, so new forms reuse what exists; never before a form's first canvas. Use directly for "what form components do we already have?", "can this form reuse our address block?", "refresh the catalog", or whether a field name is free on Form Submission.
---

# Org Catalog

A reuse map of what the org already has. In a form build it never runs before the first canvas: the org's component library (ftk-design-system, references/org-components.md) is checked after the last section is drawn, and the org is read only after the person's yes. Reuse is about Form Components: the blocks of questions placed in the sections of many Form Templates. A Form Template is one whole form. It reads every Form Component (with its shape: metadata or record), every Form Template with its page and section counts (its sections, each with its shape, when the template is read in detail), how they connect, and every flow, Lightning page, Experience Cloud page and wrapper component that names a component, and writes `catalog.json` (for the other skills) and `catalog.md` (for people) into the project. It also finds the org's platforms and its look: the Form Style defaults and the Form Themes its templates wear. Fields are read later, at the step that maps them ([The field read](#the-field-read-at-the-step-that-maps-fields)).

It never changes the org, and it never decides reuse. When a new design has a section that looks like something the org already has, it names the existing component, its shape, its fields and where it is used, and the person chooses **reuse**, **extend** or **new**. For anything extended or new it also recommends a **shape**, with the reason, and asks: a metadata component, a record component or JSON ([_shared/standards/component-shapes.md](_shared/standards/component-shapes.md)).

It reads configuration only: components, templates, style settings, themes and, at the field read, field definitions. It never reads a Form Submission or any respondent's answers.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Surface | How it reads the org |
|---|---|
| Claude Code (local or on the web) with the Salesforce CLI | `catalog.py collect` runs every query itself, then retrieves (read only, nothing is deployed) the org's flows, Lightning pages, site pages and its own Lightning web components to find every place a form is named |
| claude.ai chat with a Salesforce connector that runs SOQL | The connector runs each query; `catalog.py` (in code execution) says which queries are next and builds the catalog from the rows. Flows, Lightning pages and site pages are metadata, not records, so SOQL cannot read what they contain: "used in" then covers Form Templates and components only, and the catalog says so (`placements.complete` is false) |
| Chat without a connector, or no org connected | One line saying so, and an empty catalog marked `no org` |

Python 3 standard library only. Run the script by its path in this skill folder: `python3 scripts/catalog.py ...`.

## The run

### 1. Find the org

In Claude Code use the org the project points at: the alias in `flow-tool-kit.json` for this org if ftk-start saved one, otherwise the Salesforce CLI's default org. In chat, look for a Salesforce connector with a query tool. If there is none, go to step 6.

**A catalog of this org under 24 hours old is reused, after one change probe**: `catalog.py check <catalog.json> --org-id <Id>` names the probe's two queries; exit 0 means reuse it and read nothing else, exit 2 means read it again ([references/the-reads.md](references/the-reads.md), The change probe). Claude Code's `collect` does this by itself.

### 2. Read it

**Claude Code:**

```bash
python3 scripts/catalog.py collect --target-org <org-alias> --config flow-tool-kit.json
```

It reads no field: that is the field read, below.

**The first read is an inventory, never the form JSON.** Per component its name, object, description, filing, use count and last change (a metadata component's fields and labels too); per template its theme and its page and section counts. A component's JSON, its map and a template's sections come with the **detail read**, below, only for what is chosen. In a well-used org the JSON weighs megabytes; a connector result in chat holds about 150,000 characters.

**Chat with a connector:** `python3 scripts/catalog.py next-queries raw.json` lists the queries; send every one together, in one message (none depends on another), save each answer to a file and add it with `catalog.py add raw.json --key <key> --records-file rows.json`, then run `next-queries` again for the next pages until it prints `[]` (`references/the-reads.md`, Chat: the round).

- An error, a missing column, a result the connector refuses as too large or cuts short, and metadata the connector can retrieve: `references/the-reads.md`, Chat: errors, pages and sizes. Read it at the first error. Never run the SOQL without its `LIMIT`.
- **Say what was not read, in one line,** in the reply: what could not be read and what that means for this form. "I couldn't read your Form Components, so I didn't check for a section to reuse; the design builds new ones, marked to check." Never a list of errors, and never a stop for it.

Then build:

```bash
python3 scripts/catalog.py build raw.json --config flow-tool-kit.json
```

What each query and retrieve reads and why: [references/reading-the-org.md](references/reading-the-org.md).

### 3. Save where the other skills find it

The catalog also carries `conversion`: the org type and, once the field read ran, each Flow Tool Kit extension's state. Every skill that plans a conversion reads it first (`references/the-reads.md`, The conversion block).

Both paths write `ftk-catalog/<customer>/catalog.json`, `catalog.md` and `raw.json` (the rows, kept for the field read and the next reuse). `<customer>` is the My Domain name production and every sandbox share, so a customer has one catalog folder, never one per sandbox; how it is found, and what happens when that read is refused: `references/the-reads.md`, The catalog's folder. The catalog records the time it was taken (`taken_at`, UTC) so form-design can refuse a stale one. Put the catalog's path in `flow-tool-kit.json` under this org (`orgs.<org Id>.catalog`), and its `platforms` there too, so ftk-start does not ask what the org already says. In chat, write the files to the outputs folder and suggest adding them to the claude.ai Project's files, so the next chat reads them.

The format, key by key: [_shared/standards/catalog-format.md](_shared/standards/catalog-format.md).

### 4. Tell the person, in a few lines

The script answers what the catalog holds. Run it as one command of its own, and never write a script, an inline `python3 -c` or a heredoc to read `catalog.json`:

```bash
python3 scripts/catalog.py find <catalog.json>              # the whole org
python3 scripts/catalog.py find <catalog.json> "address"    # what do we already have like this?
```

`find` matches the words of the piece by name, title, filing and what the fields mean, across every shape; `--object`, `--shape` and `--limit` narrow it. Something it cannot answer: read the line in `catalog.md` with the file reader, or say so.

**When a read is refused** (a chained command, a listing, a script), write one line to the person saying what was refused before the next tool call: "Reading the catalog with a combined command was refused, so I'm running its own command." Then, with no yes, only the plugin's own command on its own, or the file reader (Read, Glob, Grep), each on the plugin's and the project's own files. Any read of the org, or anything else, needs their yes first ([_shared/standards/asking.md](_shared/standards/asking.md), A refused read).

Lead with the counts, then what is reusable, then anything that needs attention. An example, and what to say when the catalog is `partial` or flows, Lightning pages or site pages were not read: `references/the-reads.md`, Telling the person. Say plainly what is missing: "used in" is then not every place a component is used.

### 5. A reuse question goes on to build-form-component

When the person asked about reusing, extending or building a form piece ("can we reuse our address block?", "I don't want to rebuild it again", "what pieces do we have for a new form?"), the catalog is never the whole answer. After the few lines of step 4, in the same reply, load `flow-tool-kit:ftk-start` with the Skill tool when it has not run in this conversation, then `flow-tool-kit:build-form-component` with the Skill tool (in chat, read each SKILL.md). Never answer the reuse part from here. ftk-start uses this catalog instead of taking it again, and build-form-component names the best match (from `catalog.py find`, run once per piece) for each piece asked about, its fields and where it is used, and lays out three choices with one recommended: **reuse** it as it is, **extend** it (a new version with the extra fields; the original stays as it is), or build **new**. Nothing is built until the person chooses. Only a refresh, a count or a field-name check ends at org-catalog.

### 6. No org

With no org connected (chat without a Salesforce connector, or the CLI cannot reach an org), say so in one plan line, including that reuse against the org's components was not checked, and write an empty catalog. In claude.ai chat, the org is read through the person's own Salesforce connector and nothing else: name it as the way to connect, and never ask how to sign in or offer a login, an auth URL or a token as a choice ([_shared/standards/asking.md](_shared/standards/asking.md), Never a credential in the conversation). `python3 scripts/catalog.py empty` writes `ftk-catalog/no-org/catalog.json` with status `no org`; once an org is connected, `check` reports it stale and the catalog is taken again. An org without Flow Tool Kit gives status `no package`. What to say: `references/the-reads.md`, No org.

## The detail read, for what is chosen

The JSON of a component, where it is used, and a template's pages and sections are read **only for what is chosen**: the components picked for reuse or as style examples, and the templates used as examples (`next-queries raw.json --detail "<names>" --templates "<names>"`, or `collect` with the same options in Claude Code, then `build` again). A component listed without its JSON says `detail: "not read"`: read it in detail before deciding. The commands and what each answer means: `references/the-reads.md`, The detail read.

## The field read, at the step that maps fields

The first read reads no field. Field definitions, the installed package versions, the conversion flows and defaults, and person accounts are read **at the step that maps or creates fields**, and only for the objects that form maps to: build-template before it proposes or creates a field, new-mapping-flow before its work list (`next-queries raw.json --fields _forms/<slug>/plan.json`, or `collect --fields` in Claude Code, then `build` again). An object missing from `fields_index` is **not read yet**, never "has no fields". Meaning check, name check, a component's field checks and an email's merge fields all need their object read first. The commands and the round in full: `references/the-reads.md`, The field read.

## The org's look

The first read keeps the org's Form Style defaults and the Form Themes its templates wear, so a new form can look like the ones already built. `catalog.py look <catalog.json> --plan <plan.json> --edits` prints them as plan edits; form-design asks about them in its one brand question and puts them on the next draw only on a yes. What it prints: `references/the-reads.md`, The org's look.

## Where each component is used

`components[].used_in` is every place that names the component: Form Templates, flows, Lightning pages, Experience Cloud pages and the org's own wrapper components. What each kind covers, the components inside components, the forms chosen at run time, and what to say before any update in place: [references/where-used.md](references/where-used.md). When `placements.complete` is false, say which kinds of place were not read before any update in place.

## Matching a design: reuse, extend or new

form-design runs this for every section of its plan, after the first canvas and before a redraw puts components in: `catalog.py check`, then `catalog.py match`. Before running them, read [references/matching.md](references/matching.md): the commands, the reuse questions, the shape default, and what reuse, extend and new each mean. A match is a question, never a decision: every `decision` in `match.json` starts empty, and the person chooses.

## Meaning check, then name check, before any new field

**First, does a field that means the same already exist?** Before any skill plans or creates a field, and after the field read for its object, run `catalog.py meaning-check` with the question's words, its type and the object (or `--plan` for every field a plan proposes). "Is this field name free?" gets this answer first: name the existing field and recommend it. Then the name: `catalog.py name-check`, and never create a `twin` (a name that matches a packaged Form Submission field without its prefix). Field existence comes from FieldDefinition (Tooling API) or a metadata list of CustomField, never from a describe, which leaves out any field the running user cannot read. The answers and how a plan records them: [references/name-check.md](references/name-check.md); the rule, and what is added to the org when nothing fits: [_shared/standards/extending-the-org.md](_shared/standards/extending-the-org.md).

## The brand it sees in the org

The catalog reports the brand in the org's Form Style defaults (`brand_kit.found`, `summary`). The brand kit itself is an artifact in Claude, found by the skill that uses it, never in the org, so the catalog looks for no kit file there. What each value means: [references/brand-kit-detection.md](references/brand-kit-detection.md).

## Done when

The run is done when the catalog is saved with its time, the person heard the counts and the problems in a few lines, `flow-tool-kit.json` points to it, a reuse question went on to build-form-component with reuse, extend and new as three choices, and no decision was made for the person. The checklist, line by line: [references/common-mistakes.md](references/common-mistakes.md), Done when.

## Common mistakes

The usual mistakes and what to do instead, each a rule stated above: [references/common-mistakes.md](references/common-mistakes.md). Read it when a run went wrong or the person corrects a step.
