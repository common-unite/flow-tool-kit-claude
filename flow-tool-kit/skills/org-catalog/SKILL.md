---
name: org-catalog
description: Catalogs a Salesforce org's Flow Tool Kit (FTK) Form Components and Form Templates, where each is used, and the sections repeated across templates, so new forms reuse what exists; never before a form's first canvas. Use directly for "what form components do we already have?", "can this form reuse our address block?", "which sections repeat across our templates?", "refresh the catalog", or whether a field name is free on Form Submission.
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

Python 3 standard library only; nothing to install. Run the script by its path in this skill folder: `python3 scripts/catalog.py ...`.

## The run

### 1. Find the org

In Claude Code use the org the project points at: the alias in `flow-tool-kit.json` for this org if ftk-start saved one, otherwise the Salesforce CLI's default org. In chat, look for a Salesforce connector with a query tool. If there is none, go to step 6.

**A catalog of this org under 24 hours old is reused, after one change probe.** `catalog.py check <catalog.json> --org-id <Id>` names the probe's two queries (how many Form Component and Form Template records, and their last change); send them together in one round and pass the rows with `--probe components=<rows file> --probe templates=<rows file>`. Exit 0: nothing changed, reuse it and read nothing else. Exit 2: changed or stale, read it again. Claude Code's `collect` does this by itself (`--refresh` reads again regardless).

### 2. Read it

**Claude Code:**

```bash
python3 scripts/catalog.py collect --target-org <org-alias> --config flow-tool-kit.json
```

It runs the first read's queries at the same time, retries a tooling query through the data API, and drops any column an older Flow Tool Kit version does not have yet, noting it in the catalog. It reads no field: that is the field read, below.

**The first read is an inventory, never the form JSON.** Per component its name, object, description, filing, use count and last change (a metadata component's fields and labels too); per template its theme and its page and section counts. A component's JSON, its map and a template's sections come with the **detail read**, below, only for what is chosen. In a well-used org the JSON weighs megabytes; a connector result in chat holds about 150,000 characters.

**Chat with a connector:** send every query `next-queries` lists together, in one message (none depends on another), then add each one's rows. A query with `page` and `limit` is one page: after adding, run `next-queries` again; it lists the next page of each query whose page came back full (`... > '<last>' ORDER BY ... LIMIT ...`), until it prints `[]`. Send those pages together too.

```bash
python3 scripts/catalog.py next-queries raw.json        # JSON list of {key, soql, tooling, optional, why[, page, limit]}; [] when done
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
- Rows can be pasted as the connector returns them (a list, `{"records": [...]}` or `{"result": {"records": [...]}}`). Add each page under its key as it comes: the pages join, and a page added twice counts once. A result the connector refuses as too large, or cuts short (`done: false`, a `nextRecordsUrl`): add it with `--error`; the next `next-queries` asks for that page, or that detail chunk, at half the size. Never run the SOQL without its `LIMIT`.

- Optional: if the connector can retrieve metadata (Flow, FlexiPage, ExperienceBundle or DigitalExperienceBundle, LightningComponentBundle), or the person shares the project's source pulled from this org, put the files in one folder and run `catalog.py add-placements raw.json --dir <folder>`. Only the kinds whose files are in the folder count as read; a folder pulled earlier is only as current as that pull.

Then build:

```bash
python3 scripts/catalog.py build raw.json --config flow-tool-kit.json
```

What each query and retrieve reads and why: [references/reading-the-org.md](references/reading-the-org.md).

### 3. Save where the other skills find it

The catalog also carries `conversion`: the org type (NPSP, Nonprofit Cloud, Sales Cloud or unknown) from the first read and, once the field read ran (`conversion.read`), per Flow Tool Kit extension, whether it is installed and wired in (`_shared/standards/org-types-and-households.md`, section 1). Every skill that plans a conversion reads it first; the two extensions share the package namespace, so they are told apart by package and flow name.

Both paths write `ftk-catalog/<customer>/catalog.json`, `catalog.md` and `raw.json` (the rows, kept for the field read and the next reuse). `<customer>` is the My Domain name production and every sandbox share (`example-garden` for `example-garden.my.salesforce.com` and `example-garden--uat.sandbox.my.salesforce.com`), so a customer has one catalog folder, never one per sandbox: The first read's `my_domain` query gives it in chat and in Claude Code alike: `SELECT FullPhotoUrl FROM User WHERE IsActive = true AND UserType = 'Standard' LIMIT 1`, a standard User field whose address is on the org's file domain (`<my-domain>.file.force.com`, `<my-domain>--<sandbox>.sandbox.file.force.com`, `<my-domain>.scratch.file.force.com`). When that read is refused or empty: Claude Code falls back to the Instance Url of `sf org display`; in chat pass the connector's instance URL, or last the address of a Salesforce page the person pasted, as `build --my-domain <address>` (or the name they confirm as `--customer <name>`). With none, the folder is the org Id. A catalog taken from another environment of the same customer is taken again for this one; `check --my-domain <address>` says which (exit 2), and another customer's stops (exit 3). The catalog records the time it was taken (`taken_at`, UTC) so form-design can refuse a stale one. Put the catalog's path in `flow-tool-kit.json` under this org (`orgs.<org Id>.catalog`), and its `platforms` there too, so ftk-start does not ask what the org already says. In chat, write the files to the outputs folder and suggest adding them to the claude.ai Project's files, so the next chat reads them.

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

## The detail read, for what is chosen

The JSON of a component (its fields, sections, rules and map), where it is used, and a template's pages and sections with their JSON are read **only for what is chosen**: the components picked for reuse or as style examples, and the templates used as examples. One round, chunked so each result stays under about 100,000 characters:

```bash
python3 scripts/catalog.py next-queries raw.json --detail "Household Contact,Org_Details" --templates "Volunteer Intake"   # names, labels or Ids
python3 scripts/catalog.py collect --target-org <org-alias> --detail "..." --templates "..."   # Claude Code
```

Then `build` again. A component listed without its JSON says `detail: "not read"` (a record component then has no fields yet), and a template `detail: "not read"` with `page_count` and `section_count`; `templates` on a component is a count, about, until its detail read (`where_read`). `find` and `match` name those components (`detail_needed`) instead of treating them as empty: read them in detail before deciding. `--templates all` reads every template (consolidate-sections needs it).

## The field read, at the step that maps fields

The first read reads no field. Field definitions (Form Submission and the form's target objects, `intake.objects`: the objects it creates or updates, never any other), the installed package versions, the conversion flows and defaults, and person accounts are read **at the step that maps or creates fields**, and only for the objects that form maps to: build-template before it proposes or creates a field, new-mapping-flow before its work list (its run stops and names the objects while they are unread). One round, in the same raw.json:

```bash
python3 scripts/catalog.py next-queries raw.json --fields _forms/<slug>/plan.json   # chat: send them together, add each, then build
python3 scripts/catalog.py collect --target-org <org-alias> --fields _forms/<slug>/plan.json   # Claude Code
```

`--fields` also takes object names separated by commas; there is no "every object the org uses". The same round reads the detail of the components on each target object used most (8 per object) and of every component the plan reuses, extends or updates; one on another object stays listed for reuse, its detail `not read`. The field definitions come in one IN query (`fields_in:`); `add` puts its rows under each object. If it fails, add the error: `next-queries` then gives one query per object. Then `build` again. `reads` in the catalog says which objects are read; an object missing from `fields_index` is **not read yet**, never "has no fields". Meaning check, name check, a component's field checks and an email's merge fields all need their object read first.

## The org's look

The first read keeps the org's Form Style defaults (`brand_kit.style_defaults`) and the Form Themes its templates wear (`look`), so a new form can look like the ones already built. `catalog.py look <catalog.json> --plan <plan.json> --edits` prints them as plan edits: the brand color and fonts as `style.inherited` (drawn, never saved, so the form keeps following the org's defaults), and the theme most active templates wear (`template.Theme__c` with its row in `style.theme`, a real choice of the template's); with no brand kit chosen, form-design asks about them in its one brand question and puts them on the next draw only on a yes. A theme with a picture behind headings is named, not drawn.

## Where each component is used

`components[].used_in` is every place that names the component: Form Templates, flows, Lightning pages, Experience Cloud pages and the org's own wrapper components. What each kind covers, the components inside components, the forms chosen at run time, and what to say before any update in place: [references/where-used.md](references/where-used.md), read when someone asks where a component is used or before a shared component is updated in place. When `placements.complete` is false, say which kinds of place were not read before any update in place.

## Matching a design: reuse, extend or new

form-design runs this for every section of its plan, after the first canvas and before a redraw puts components in: `catalog.py check`, then `catalog.py match`. Before running them, read [references/matching.md](references/matching.md): the commands, the reuse questions, the shape default, and what reuse, extend and new each mean. A match is a question, never a decision: every `decision` in `match.json` starts empty, and the person chooses.

## Meaning check, then name check, before any new field

**First, does a field that means the same already exist?** Before any skill plans or creates a field, and after the field read for its object, run `catalog.py meaning-check` with the question's words, its type and the object (or `--plan` for every field a plan proposes). It looks at the object's standard fields, the packaged fields and the org's own, and answers with the field to use and why, or the candidates to rule out. "Is this field name free?" gets this answer first: name the existing field and recommend it. Contact1 and Contact2 fields are two people, never duplicates of each other. The answers and how a plan records them: [references/name-check.md](references/name-check.md); the rule, and what is added to the org when nothing fits: [_shared/standards/extending-the-org.md](_shared/standards/extending-the-org.md).

Then the name. Before any skill creates a field on Form Submission (or any object the catalog read), check the name with `catalog.py name-check`, and never create a `twin` (a name that matches a packaged Form Submission field without its prefix): the command, its answers and why are in [references/name-check.md](references/name-check.md).

Field existence comes from FieldDefinition (Tooling API) or a metadata list of CustomField, never from a describe: a describe silently leaves out any field the running user cannot read, so a field you cannot see looks like a field that does not exist.

## The brand it sees in the org

The catalog reports the brand in the org's Form Style defaults (`brand_kit.found`, `summary`). The brand kit itself is an artifact in Claude, found by the skill that uses it, never in the org, so the catalog looks for no kit file there. What each value means: [references/brand-kit-detection.md](references/brand-kit-detection.md), read when the catalog found styles or the person asks about a brand kit.

## Done when

- `catalog.json` and `catalog.md` are saved in the project with the time they were taken, or an empty catalog marked `no org` or `no package`; a fresh one was reused after its change probe instead.
- The first read was an inventory with no field read and no form JSON, paged under the connector's result size; fields were read at the step that maps them, for that form's objects, and JSON only for what was chosen.
- The person has heard the counts, the reusable components, and the problems worth acting on, in a few lines.
- `flow-tool-kit.json` points to the catalog and holds the org's platforms.
- A question about reusing, extending or building a form piece went on to build-form-component (through ftk-start), and the person saw reuse, extend and new as three choices with one recommended.
- When a design was matched: every matching section has its question asked, every extended or new section has its shape recommended with the reason and asked, and no decision was made for the person.

## Common mistakes

The usual mistakes and what to do instead, each a rule stated above: [references/common-mistakes.md](references/common-mistakes.md). Read it when a run went wrong or the person corrects a step.
