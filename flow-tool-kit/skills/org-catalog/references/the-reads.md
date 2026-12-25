# Org Catalog: the reads, in full

The detail behind SKILL.md's steps: what to do with an error or a large result in chat, how the catalog's folder is named, what to tell the person, and the detail read, the field read and the org's look in full. SKILL.md names the part to read at each step.

**Contents**

- Chat: errors, pages and sizes
- The catalog's folder
- Telling the person
- The detail read
- The field read
- The org's look
- The change probe
- Chat: the round
- What find matches
- Meaning check, then name check
- The conversion block
- No org
- What collect does
- The find commands

## Chat: errors, pages and sizes

SKILL.md, step 2, chat with a connector. For each query `next-queries` lists

- `tooling: true`: use the connector's Tooling API option if it has one; otherwise run the same SOQL as a plain query.
- An error that says **No such column 'X'**: the org runs an older Flow Tool Kit version. Remove that column from the SELECT, run it again and add the rows. Do the same for each further missing column.
- Any other error: run the same query **once more**, as it is. Failed again: add it with `--error` and go on. `optional` queries may fail; the catalog says what is missing.
- **Say what was not read, in one line,** in the reply: what could not be read and what that means for this form. "I couldn't read your Form Components, so I didn't check for a section to reuse; the design builds new ones, marked to check." Never a list of errors, and never a stop for it.
- Rows can be pasted as the connector returns them (a list, `{"records": [...]}` or `{"result": {"records": [...]}}`). Add each page under its key as it comes: the pages join, and a page added twice counts once. A result the connector refuses as too large, or cuts short (`done: false`, a `nextRecordsUrl`): add it with `--error`; the next `next-queries` asks for that page, or that detail chunk, at half the size. Never run the SOQL without its `LIMIT`.

- Optional: if the connector can retrieve metadata (Flow, FlexiPage, ExperienceBundle or DigitalExperienceBundle, LightningComponentBundle), or the person shares the project's source pulled from this org, put the files in one folder and run `catalog.py add-placements raw.json --dir <folder>`. Only the kinds whose files are in the folder count as read; a folder pulled earlier is only as current as that pull.

- **Flow Tool Kit 5.10's Builder Request (formCatalog) is not used for the catalog.** formCatalog returns every component with its whole design and cannot be asked for the slim list or for chosen Ids, so the catalog's first read would grow from about 5 pages to about 10 with almost three times the characters through chat (a test org: 413 component rows in 351 KB slim, 211 components in 962 KB through formCatalog). The catalog keeps its slim first read and its detail read on every version. The component library (ftk-design-system), which needs every design anyway, reads with formCatalog on 5.10: one dispatch per formCatalog page, pageSize 50.

## The catalog's folder

SKILL.md, step 3

Both paths write `ftk-catalog/<customer>/catalog.json`, `catalog.md` and `raw.json` (the rows, kept for the field read and the next reuse). `<customer>` is the My Domain name production and every sandbox share (`example-garden` for `example-garden.my.salesforce.com` and `example-garden--uat.sandbox.my.salesforce.com`), so a customer has one catalog folder, never one per sandbox: The first read's `my_domain` query gives it in chat and in Claude Code alike: `SELECT FullPhotoUrl FROM User WHERE IsActive = true AND UserType = 'Standard' LIMIT 1`, a standard User field whose address is on the org's file domain (`<my-domain>.file.force.com`, `<my-domain>--<sandbox>.sandbox.file.force.com`, `<my-domain>.scratch.file.force.com`). When that read is refused or empty: Claude Code falls back to the Instance Url of `sf org display`; in chat pass the connector's instance URL, or last the address of a Salesforce page the person pasted, as `build --my-domain <address>` (or the name they confirm as `--customer <name>`). With none, the folder is the org Id. A catalog taken from another environment of the same customer is taken again for this one; `check --my-domain <address>` says which (exit 2), and another customer's stops (exit 3). The catalog records the time it was taken (`taken_at`, UTC) so form-design can refuse a stale one. Put the catalog's path in `flow-tool-kit.json` under this org (`orgs.<org Id>.catalog`), and its `platforms` there too, so ftk-start does not ask what the org already says. In chat, write the files to the outputs folder and suggest adding them to the claude.ai Project's files, so the next chat reads them.

## Telling the person

SKILL.md, step 4. Lead with the counts, then what is reusable, then anything that needs attention. For example

> I cataloged Riverside Community Garden: 6 Form Components (3 metadata, 3 record) and 3 Form Templates. Household Contact, a record component, is used on 2 templates, the Volunteer Intake flow, the Contact record page and the Volunteer site page, and maps to the Form Submission's name, email and phone fields. Emergency Contact is JSON built in place on 2 templates. One template section points to a component that no longer exists, and your field Submitted_By__c sits beside the packaged one of the same name. Its styles have a brand: #2f6b3a, with your logo.

Say plainly when the catalog is `partial` (an essential read was refused) and what is missing, and when flows, Lightning pages, site pages or wrapper components were not read, or were read in part because a retrieve listed more files than arrived (`placements.note`, a warning with both counts; run collect again with no other retrieve against that org at the same time): "used in" is then not every place a component is used. Problems and warnings are listed at the end of `catalog.md`; the ones worth saying out loud are a section pointing at a missing component, a component on another object placed in a template without a Form Template Mapping (nothing it collects reaches the submission), and twin field names.

## The detail read

SKILL.md, What is read later: for what is chosen

The JSON of a component (its fields, sections, rules and map), where it is used, and a template's pages and sections with their JSON are read **only for what is chosen**: the components picked for reuse or as style examples, and the templates used as examples. One round, chunked so each result stays under about 100,000 characters:

```bash
python3 scripts/catalog.py next-queries raw.json --detail "Household Contact,Org_Details" --templates "Volunteer Intake"   # names, labels or Ids
python3 scripts/catalog.py collect --target-org <org-alias> --detail "..." --templates "..."   # Claude Code
```

Then `build` again. A component listed without its JSON says `detail: "not read"` (a record component then has no fields yet), and a template `detail: "not read"` with `page_count` and `section_count`; `templates` on a component is a count, about, until its detail read (`where_read`). `find` and `match` name those components (`detail_needed`) instead of treating them as empty: read them in detail before deciding. `--templates all` reads every template (consolidate-sections needs it).

## The field read

SKILL.md, What is read later: at the step that maps fields

The first read reads no field. Field definitions (Form Submission and the form's target objects, `intake.objects`: the objects it creates or updates, never any other), the installed package versions, the conversion flows and defaults, and person accounts are read **at the step that maps or creates fields**, and only for the objects that form maps to: build-template before it proposes or creates a field, new-mapping-flow before its work list (its run stops and names the objects while they are unread). One round, in the same raw.json:

```bash
python3 scripts/catalog.py next-queries raw.json --fields _forms/<slug>/plan.json   # chat: send them together, add each, then build
python3 scripts/catalog.py collect --target-org <org-alias> --fields _forms/<slug>/plan.json   # Claude Code
```

`--fields` also takes object names separated by commas; there is no "every object the org uses". The same round reads the detail of the components on each target object used most (8 per object) and of every component the plan reuses, extends or updates; one on another object stays listed for reuse, its detail `not read`. The field definitions come in one IN query (`fields_in:`); `add` puts its rows under each object. If it fails, add the error: `next-queries` then gives one query per object. Then `build` again. `reads` in the catalog says which objects are read; an object missing from `fields_index` is **not read yet**, never "has no fields". Meaning check, name check, a component's field checks and an email's merge fields all need their object read first.

## The org's look

SKILL.md, What is read later

The first read keeps the org's Form Style defaults (`brand_kit.style_defaults`, only in the org the package is made in: a protected setting) and the Form Themes its templates wear (`look`), so a new form can look like the ones already built. `catalog.py look <catalog.json> --plan <plan.json> --edits` prints them as plan edits: the brand color and fonts as `style.inherited` (drawn, never saved, so the form keeps following the org's defaults), and the theme most active templates wear (`template.Theme__c` with its row in `style.theme`, a real choice of the template's); with no brand kit chosen, form-design asks about them in its one brand question and puts them on the next draw only on a yes. A theme with a picture behind headings is named, not drawn.

## The change probe

SKILL.md, step 1

**A catalog of this org under 24 hours old is reused, after one change probe.** `catalog.py check <catalog.json> --org-id <Id>` names the probe's two queries (how many Form Component and Form Template records, and their last change); send them together in one round and pass the rows with `--probe components=<rows file> --probe templates=<rows file>`. Exit 0: nothing changed, reuse it and read nothing else. Exit 2: changed or stale, read it again. Claude Code's `collect` does this by itself (`--refresh` reads again regardless).

## Chat: the round

SKILL.md, step 2

**Chat with a connector:** send every query `next-queries` lists together, in one message (none depends on another), then add each one's rows. A query with `page` and `limit` is one page: after adding, run `next-queries` again; it lists the next page of each query whose page came back full (`... > '<last>' ORDER BY ... LIMIT ...`), until it prints `[]`. Send those pages together too.

```bash
python3 scripts/catalog.py next-queries raw.json        # JSON list of {key, soql, tooling, optional, why[, page, limit]}; [] when done
```

For each query, run its `soql` through the connector, save what came back to a file, and add it:

```bash
python3 scripts/catalog.py add raw.json --key <key> --records-file rows.json
python3 scripts/catalog.py add raw.json --key <key> --error "<the error message>"
```

## What find matches

SKILL.md, step 4

`find` takes the words of the piece (address, emergency contact, date of birth) and matches them by name, title, filing and what the fields mean, across metadata components, record components and JSON built in place, each with its shape, object, fields and where it is used. `--object`, `--shape` and `--limit` narrow it. Something it cannot answer: read the line in `catalog.md` with the file reader, or say so.

## Meaning check, then name check

SKILL.md, What is read later: before any new field

**First, does a field that means the same already exist?** Before any skill plans or creates a field, and after the field read for its object, run `catalog.py meaning-check` with the question's words, its type and the object (or `--plan` for every field a plan proposes). It looks at the object's standard fields, the packaged fields and the org's own, and answers with the field to use and why, or the candidates to rule out. "Is this field name free?" gets this answer first: name the existing field and recommend it. Contact1 and Contact2 fields are two people, never duplicates of each other. The answers and how a plan records them: [references/name-check.md](name-check.md); the rule, and what is added to the org when nothing fits: [../../shared/standards/extending-the-org.md](../../../shared/standards/extending-the-org.md).

Then the name. Before any skill creates a field on Form Submission (or any object the catalog read), check the name with `catalog.py name-check`, and never create a `twin` (a name that matches a packaged Form Submission field without its prefix): the command, its answers and why are in [references/name-check.md](name-check.md).

Field existence comes from FieldDefinition (Tooling API) or a metadata list of CustomField, never from a describe: a describe silently leaves out any field the running user cannot read, so a field you cannot see looks like a field that does not exist.

## The conversion block

SKILL.md, step 3

The catalog also carries `conversion`: the org type (NPSP, Nonprofit Cloud, Sales Cloud or unknown) from the first read and, once the field read ran (`conversion.read`), per Flow Tool Kit extension, whether it is installed and wired in ([../../shared/standards/org-types-and-households.md](../../../shared/standards/org-types-and-households.md), section 1). Every skill that plans a conversion reads it first; the two extensions share the package namespace, so they are told apart by package and flow name.

## No org

SKILL.md, step 6. With no org connected, say so in one plan line, including that reuse against the org's components was not checked, and write an empty catalog

```bash
python3 scripts/catalog.py empty
```

> No Salesforce org is connected, so I have nothing to reuse yet: every section will be new, and Salesforce targets in the design are marked verify until an org is connected.

It writes `ftk-catalog/no-org/catalog.json` with status `no org`. Once an org is connected, `check` reports it stale and the catalog is taken again.

If the org is reachable but Flow Tool Kit is not installed, the catalog's status is `no package` and says so; there is nothing to reuse.

## What collect does

SKILL.md, step 2, Claude Code: `python3 scripts/catalog.py collect --target-org <org-alias> --config flow-tool-kit.json`. It runs the first read's queries at the same time, retries a tooling query through the data API, and drops any column an older Flow Tool Kit version does not have yet, noting it in the catalog. It reads no field: that is the field read.

## The find commands

SKILL.md, step 4.

```bash
python3 scripts/catalog.py find <catalog.json>                    # the whole org: counts, most used, what needs attention
python3 scripts/catalog.py find <catalog.json> "address"          # what do we already have like this? copies grouped
python3 scripts/catalog.py find <catalog.json> --shape metadata --limit 60   # every one of a shape (or --object)
```
