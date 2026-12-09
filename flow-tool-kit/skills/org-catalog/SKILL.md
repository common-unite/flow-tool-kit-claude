---
name: org-catalog
description: Catalogs a Salesforce org's Flow Tool Kit (FTK) Form Components and Form Templates, where each is used, and the sections repeated across templates, so new forms reuse what exists; ftk-start runs it before any design or build. Use directly for "what form components do we already have?", "can this form reuse our address block?", "which sections repeat across our templates?", "refresh the catalog", or whether a field name is free on Form Submission.
---

# Org Catalog

A reuse map of what the org already has, taken before anything is designed. Reuse is about Form Components: the blocks of questions placed in the sections of many Form Templates. A Form Template is one whole form. It reads every Form Component (with its shape: metadata or record), every Form Template with its pages and sections (each section's shape: the component it places, or JSON fixed to that section), and how they connect, and every flow, Lightning page, Experience Cloud page and wrapper component that names a component, and writes `catalog.json` (for the other skills) and `catalog.md` (for people) into the project. It also finds the org's platforms, the brand in the org's styles, and Form Submission field names that would clash with packaged ones.

It never changes the org, and it never decides reuse. When a new design has a section that looks like something the org already has, it names the existing component, its shape, its fields and where it is used, and the person chooses **reuse**, **extend** or **new**. For anything extended or new it also recommends a **shape**, with the reason, and asks: a metadata component, a record component or JSON ([_shared/standards/component-shapes.md](_shared/standards/component-shapes.md)).

It reads configuration only: components, templates, field definitions, style settings and file names. It never reads a Form Submission or any respondent's answers.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Surface | How it reads the org |
|---|---|
| Claude Code (local or on the web) with the Salesforce CLI | `catalog.py collect` runs every query itself, then retrieves (read only, nothing is deployed) the org's flows, Lightning pages, site pages and its own Lightning web components to find every place a form is named |
| claude.ai chat with a Salesforce connector that runs SOQL | The connector runs each query; `catalog.py` (in code execution) says which queries are next and builds the catalog from the rows. Flows, Lightning pages and site pages are metadata, not records, so SOQL cannot read what they contain: "used in" then covers Form Templates and components only, and the catalog says so (`placements.complete` is false) |
| Chat without a connector, or no org connected | One line saying so, and an empty catalog marked `no org` |

Python 3 standard library only; nothing to install. Run the script by its path in this skill folder: `python3 scripts/catalog.py ...`.

## The run

### 1. Find the org

In Claude Code use the org the project points at: the alias in `flow-tool-kit.json` for this org if ftk-start saved one, otherwise the Salesforce CLI's default org. In chat, look for a Salesforce connector with a query tool. If there is none, go to step 6.

### 2. Read it

**Claude Code:**

```bash
python3 scripts/catalog.py collect --target-org <org-alias> --config flow-tool-kit.json
```

It runs the queries in passes (each pass depends on the one before: which objects the forms use, which components have no JSON), retries a tooling query through the data API, and drops any column an older Flow Tool Kit version does not have yet, noting it in the catalog.

**Chat with a connector:** loop until nothing is left.

```bash
python3 scripts/catalog.py next-queries raw.json        # JSON list of {key, soql, tooling, optional, why}; [] when done
```

For each query, run its `soql` through the connector, save what came back to a file, and add it:

```bash
python3 scripts/catalog.py add raw.json --key <key> --records-file rows.json
python3 scripts/catalog.py add raw.json --key <key> --error "<the error message>"
```

- `tooling: true`: use the connector's Tooling API option if it has one; otherwise run the same SOQL as a plain query.
- An error that says **No such column 'X'**: the org runs an older Flow Tool Kit version. Remove that column from the SELECT, run it again and add the rows. Do the same for each further missing column.
- Any other error: run the same query **once more**, as it is. Failed again: add it with `--error` and go on. `optional` queries may fail; the catalog says what is missing.
- **Say what was not read, in one line,** in the reply: what could not be read and what that means for this form. "I couldn't read your Form Components, so I didn't check for a section to reuse; the design builds new ones, marked to check." Never a list of errors, and never a stop for it.
- Rows can be pasted as the connector returns them (a list, `{"records": [...]}` or `{"result": {"records": [...]}}`). Long JSON fields must arrive whole: if the connector truncates long text, page the query with `LIMIT` and `OFFSET`, or by Id, and add the pages together as one list.

- Optional: if the connector can retrieve metadata (Flow, FlexiPage, ExperienceBundle or DigitalExperienceBundle, LightningComponentBundle), or the person shares the project's source pulled from this org, put the files in one folder and run `catalog.py add-placements raw.json --dir <folder>`. Only the kinds whose files are in the folder count as read; a folder pulled earlier is only as current as that pull.

Then build:

```bash
python3 scripts/catalog.py build raw.json --config flow-tool-kit.json
```

What each query and retrieve reads and why: [references/reading-the-org.md](references/reading-the-org.md).

### 3. Save where the other skills find it

The catalog also carries `conversion`: the org type (NPSP, Nonprofit Cloud, Sales Cloud or unknown) and, per Flow Tool Kit extension, whether it is installed and wired in (`_shared/standards/org-types-and-households.md`, section 1). Every skill that plans a conversion reads it first; the two extensions share the package namespace, so they are told apart by package and flow name.

Both paths write `ftk-catalog/<org Id>/catalog.json` and `catalog.md` (and `raw.json` in Claude Code). The catalog records the time it was taken (`taken_at`, UTC) so form-design can refuse a stale one. Put the catalog's path in `flow-tool-kit.json` under this org (`orgs.<org Id>.catalog`), and its `platforms` there too, so ftk-start does not ask what the org already says. In chat, write the files to the outputs folder and suggest adding them to the claude.ai Project's files, so the next chat reads them.

The format, key by key: [_shared/standards/catalog-format.md](_shared/standards/catalog-format.md).

### 4. Tell the person, in a few lines

The script answers what the catalog holds. Run it as one command of its own, and never write a script, an inline `python3 -c` or a heredoc to read `catalog.json`:

```bash
python3 scripts/catalog.py find <catalog.json>                    # the whole org: counts, most used, what needs attention
python3 scripts/catalog.py find <catalog.json> "address"          # what do we already have like this? copies grouped
python3 scripts/catalog.py find <catalog.json> --shape metadata --limit 60   # every one of a shape (or --object)
```

`find` takes the words of the piece (address, emergency contact, date of birth) and matches them by name, title, filing and what the fields mean, across metadata components, record components and JSON built in place, each with its shape, object, fields and where it is used. `--object`, `--shape` and `--limit` narrow it. Something it cannot answer: read the line in `catalog.md` with the file reader, or say so.

**When a read is refused** (a chained command, a listing, a script), write one line to the person saying what was refused before the next tool call: "Reading the catalog with a combined command was refused, so I'm running its own command." Then, with no yes, only the plugin's own command on its own, or the file reader (Read, Glob, Grep), each on the plugin's and the project's own files. Any read of the org, or anything else, needs their yes first ([_shared/standards/asking.md](_shared/standards/asking.md), A refused read).

Lead with the counts, then what is reusable, then anything that needs attention. For example:

> I cataloged Riverside Community Garden: 6 Form Components (3 metadata, 3 record) and 3 Form Templates. Household Contact, a record component, is used on 2 templates, the Volunteer Intake flow, the Contact record page and the Volunteer site page, and maps to the Form Submission's name, email and phone fields. Emergency Contact is JSON built in place on 2 templates. One template section points to a component that no longer exists, and your field Submitted_By__c sits beside the packaged one of the same name. Its styles have a brand: #2f6b3a, with your logo.

Say plainly when the catalog is `partial` (an essential read was refused) and what is missing, and when flows, Lightning pages, site pages or wrapper components were not read, or were read in part because a retrieve listed more files than arrived (`placements.note`, a warning with both counts; run collect again with no other retrieve against that org at the same time): "used in" is then not every place a component is used. Problems and warnings are listed at the end of `catalog.md`; the ones worth saying out loud are a section pointing at a missing component, a component on another object placed in a template without a Form Template Mapping (nothing it collects reaches the submission), and twin field names.

### 5. A reuse question goes on to build-form-component

When the person asked about reusing, extending or building a form piece ("can we reuse our address block?", "I don't want to rebuild it again", "what pieces do we have for a new form?"), the catalog is never the whole answer. After the few lines of step 4, in the same reply, load `flow-tool-kit:ftk-start` with the Skill tool when it has not run in this conversation, then `flow-tool-kit:build-form-component` with the Skill tool (in chat, read each SKILL.md). Never answer the reuse part from here. ftk-start uses this catalog instead of taking it again, and build-form-component names the best match (from `catalog.py find`, run once per piece) for each piece asked about, its fields and where it is used, and lays out three choices with one recommended: **reuse** it as it is, **extend** it (a new version with the extra fields; the original stays as it is), or build **new**. Nothing is built until the person chooses. Only a refresh, a count or a field-name check ends at org-catalog.

### 6. No org

With no org connected (chat without a Salesforce connector, or the CLI cannot reach an org), say so in one plan line, including that reuse against the org's components was not checked, and write an empty catalog. In claude.ai chat, the org is read through the person's own Salesforce connector and nothing else: name it as the way to connect, and never ask how to sign in or offer a login, an auth URL or a token as a choice ([_shared/standards/asking.md](_shared/standards/asking.md), Never a credential in the conversation):

```bash
python3 scripts/catalog.py empty
```

> No Salesforce org is connected, so I have nothing to reuse yet: every section will be new, and Salesforce targets in the design are marked verify until an org is connected.

It writes `ftk-catalog/no-org/catalog.json` with status `no org`. Once an org is connected, `check` reports it stale and the catalog is taken again.

If the org is reachable but Flow Tool Kit is not installed, the catalog's status is `no package` and says so; there is nothing to reuse.

## Where each component is used

`components[].used_in` is every place that names the component: Form Templates, flows, Lightning pages, Experience Cloud pages and the org's own wrapper components. What each kind covers, the components inside components, the forms chosen at run time, and what to say before any update in place: [references/where-used.md](references/where-used.md), read when someone asks where a component is used or before a shared component is updated in place. When `placements.complete` is false, say which kinds of place were not read before any update in place.

## Matching a design: reuse, extend or new

form-design runs this for every section of its plan, before drawing components into the design: `catalog.py check`, then `catalog.py match`. Before running them, read [references/matching.md](references/matching.md): the commands, the reuse questions, the shape default, and what reuse, extend and new each mean. A match is a question, never a decision: every `decision` in `match.json` starts empty, and the person chooses.

## Meaning check, then name check, before any new field

**First, does a field that means the same already exist?** Before any skill plans or creates a field, run `catalog.py meaning-check` with the question's words, its type and the object (or `--plan` for every field a plan proposes). It looks at the object's standard fields, the packaged fields and the org's own, and answers with the field to use and why, or the candidates to rule out. "Is this field name free?" gets this answer first: name the existing field and recommend it. Contact1 and Contact2 fields are two people, never duplicates of each other. The answers and how a plan records them: [references/name-check.md](references/name-check.md); the rule, and what is added to the org when nothing fits: [_shared/standards/extending-the-org.md](_shared/standards/extending-the-org.md).

Then the name. Before any skill creates a field on Form Submission (or any object the catalog read), check the name with `catalog.py name-check`, and never create a `twin` (a name that matches a packaged Form Submission field without its prefix): the command, its answers and why are in [references/name-check.md](references/name-check.md).

Field existence comes from FieldDefinition (Tooling API) or a metadata list of CustomField, never from a describe: a describe silently leaves out any field the running user cannot read, so a field you cannot see looks like a field that does not exist.

## The brand it sees in the org

The catalog reports the brand in the org's Form Style defaults (`brand_kit.found`, `summary`) and lists an older brand kit file without reading it (`older_files`). The brand kit itself is an artifact in Claude, found by the skill that uses it, never in the org. What each value means: [references/brand-kit-detection.md](references/brand-kit-detection.md), read when the catalog found styles or an older file, or the person asks about a brand kit.

## Done when

- `catalog.json` and `catalog.md` are saved in the project with the time they were taken, or an empty catalog marked `no org` or `no package`.
- The person has heard the counts, the reusable components, and the problems worth acting on, in a few lines.
- `flow-tool-kit.json` points to the catalog and holds the org's platforms.
- A question about reusing, extending or building a form piece went on to build-form-component (through ftk-start), and the person saw reuse, extend and new as three choices with one recommended.
- When a design was matched: every matching section has its question asked, every extended or new section has its shape recommended with the reason and asked, and no decision was made for the person.

## Common mistakes

The usual mistakes and what to do instead, each a rule stated above: [references/common-mistakes.md](references/common-mistakes.md). Read it when a run went wrong or the person corrects a step.
