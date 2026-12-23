# The org's component library

A design system of one customer's own Form Components, metadata and record, so a form-building chat finds and reuses them without reading the org each time. One per customer, across its production and every sandbox, titled **"<Org> component library"**, in the person's own account. Each preview draws with the FlowToolKit Forms components, from a copy of Forms' bundle, tokens and libraries in the library (`build --forms-files copy`, the default; `none` leaves them out, and the previews then do not run). The script is `scripts/org_components.py`; every command is in its header.

**Nothing here is automatic.** The library is pulled the first time and refreshed only when the person asks. The one exception is what a build creates (below): it goes in at once, with no read of the org.

## Which customer: one library for production and its sandboxes

The library keys on the customer, never on one org: the **My Domain name** production and every sandbox share (`example-garden.my.salesforce.com`, `example-garden--uat.sandbox.my.salesforce.com` and `example-garden--uat.sandbox.lightning.force.com` are all `example-garden`: production, and the sandbox `uat`), plus the Organization Id of production once production is read. Each org read is one of its `environments`; an environment read before is found again by its Organization Id.

- **Where the My Domain comes from**, read only and with no extra permission, in this order. First, the pull's own `my_domain` query, in the same round as the Organization read: `SELECT FullPhotoUrl FROM User WHERE IsActive = true AND UserType = 'Standard' LIMIT 1`. FullPhotoUrl is a standard User field whose address is on the org's file domain (`<my-domain>.file.force.com`, `<my-domain>--<sandbox>.sandbox.file.force.com`, `<my-domain>.scratch.file.force.com`), so it works in chat and in Claude Code alike (Organization has no My Domain field). Then, when that read is refused or empty, `--my-domain <address>`: in Claude Code the Instance Url line of `sf org display` (that line only; the rest can hold an access token), in chat the connector's instance URL when it shows one. Last, when none can be read, ask once, in the script's words: "Which Salesforce is this? Paste the address of any Salesforce page you have open ...", and pass the pasted address as `--my-domain`, or the My Domain name the person confirms as `--customer <name>`. Never a sign-in, only the address.
- **`customer raw.json --library current/ [--my-domain <address>] [--customer <name>]`**, once the org row is read, says which it is in one line ("This is Example Garden Club's uat sandbox (My Domain example-garden); using Example Garden Club's component library."). Say that line. Exit 3: another customer's library, which stops; never a second library for the same customer, never one customer's components in another's. Exit 4: ask the question it prints.

## What it holds

| Path in the artifact | What it is |
|---|---|
| `project/README.md` | For Claude: what is here and how to find a component |
| `project/org-components.json` | The index: `customer` (`my_domain_name`, `production_org_id` once production is read), `environments` (each org read: `name`, Production or the sandbox name; `org_id`; `my_domain`; `is_sandbox`; `last_refresh`), `org` (the org read last), `last_refresh` (UTC), and per component its `last_read_in` (the environment it was last read in), name, kind (`record` or `metadata`), form object, purpose folder (Contact, Address, Household, Signature, Payment, Consent, Organization, Program, General), the org's own folder, tags, description, last change in the org, checksum and path; `mapped` (it carries a Form Template Mapping to Form Submission fields: the most valuable components for a Form Template, listed first by `find` and preferred by form-design), its `submission_map` (Form Submission field to its own field), `lookup_field` (the Form Submission lookup the mapping applies to; `ALL` is every conversion), `row_forms` (the components it places as a Table's row form; each of those is marked `repeats`), `field_names` and `field_labels` (the label the component puts on each field, so a generic Text Question still says what it asks; form-design matches sections on them in meaning) |
| `project/components/<Component>/` | One folder per component, named from its label (letters and digits, at most 32 characters, made unique; every path at most 64 characters, which the publish tool accepts): `README.md` (its label as the title, description, tags, fields, sections and the components placed inside) and `preview.html` (drawn through form-design's renderer; line 1 `<!-- @dsCard group="<Purpose>" ... -->` files it under its purpose folder, and its subtitle carries the description and tags, starting "Mapped to Form Submission" on a mapped one: the Design System type orders cards by folder and has no order setting, so the mark and the library README's list of mapped components are how they stand out) |
| `project/components/bundle.js`, `bundle.css`, `lib/`, `project/tokens.css` | The copy of FlowToolKit Forms the previews run on (with `copy`); copied again only when the plugin's Forms files change |
| `project/fields.json` | The field dictionary: Form Submission and every object the components use, each field's API name, label, help text, data type and active choices |
| `project/DESIGN-PRINCIPLES.md`, `project/design-principles.json` | How the org designs its forms, measured over every record and metadata component and every active Form Template's own sections (`scripts/org_principles.py`): field display (picklist, multi-select and checkbox styles, typed inputs), layout (fields across a section, rows, widths by kind of field), headers and sections (frame, header style, headers shown or hidden, the components' inner section theme, and the grouping kind: accordion, divider, tab set or carousel), labels (the field's label or the form's own words, placement, the org's wording for common fields such as phone) and help text (where it shows, placeholders, prompts, rich text). One line per principle with its evidence: n of N and two or three examples. Under 60% agreement or fewer than 5 cases is "no clear preference", and the FlowToolKit house default stays. The `.md` is for people; form-design follows every clear principle in the `.json` |
| `project/design-system.json` | The index the Design System type reads: the title, the copied bundle's namespace and libraries (with `copy`), `createdOnFiles`, `lastRefresh`, and FlowToolKit Forms at the plugin's version as the system it builds on |

## 1. The offer, in a form-building chat

Offer it only when all of these hold: the chat is designing or building a form, an org is connected, and that org's customer has no component library yet. Look for one first: list the person's Design System artifacts and look for the title "<Org> component library", then read its `project/org-components.json` and run `customer` on it (above): a sandbox of the same customer uses production's library. Found: use it (section 4), never make a second. Not found, ask once, in this shape, and end the turn there:

> This org has no component library yet. Want me to generate one from your org, so these forms reuse your existing form components and fields?
>
> A. Yes, pull them in (recommended: a one-time read, so later forms reuse what you have)
> B. Not now

The first canvas never waits for this: ask after it is drawn. "Not now" is not asked again in the same chat.

## 2. The pull, only after a yes

Use the connector recorded for this org ([org-connector.md](../../../shared/standards/org-connector.md)); every query reads configuration only.

1. `python3 scripts/org_components.py next-queries raw.json` prints the queries still needed. Run every query it lists in one round through the connector, then put each result back with `add raw.json --key <key> --records-file rows.json` (or `--error "<the message>"`). Repeat until it prints `[]`.
2. The same rounds read what the design principles measure, configuration only and paged by Id like the rest: each metadata component section's and field's settings (`mdt_section_config`, `mdt_field_config`) and the active Form Templates' own sections with their frame, header and JSON (`template_sections`). The component and metadata lists are paged (200 rows, 100 for metadata fields), and the form JSON is read 5 components at a time. Each object's fields are one EntityParticle query (it ignores LIMIT and takes only `=`), and its picklist choices one PicklistValueInfo query. A result that comes back refused, cut off or too large is put back with `--error`: form JSON is then read one component at a time, choices in halves. A column an older package lacks is dropped and asked again on its own.
   **On Flow Tool Kit 5.10 or later** (the first round's `packages` read gives the version; `builderrequest.available`), the components and their designs come from Builder Request instead of the component list and the 5-at-a-time JSON reads. `next-queries` lists them as `catalog@<n>` entries with a `dispatch` (`url`, method POST, `body`): **one dispatch per formCatalog page, pageSize 50**, sent as it is ([org-connector.md](../../../shared/standards/org-connector.md), Builder Request). Put each answer back as it came: `add raw.json --key catalog@<n> --records-file answer.json` (in Claude Code, `builderrequest.py call --one-page`'s report works too). The next page carries the first page's `asOf`; a refresh of an environment read before sends `changedSince`, so only what changed comes back. The fields, choices, metadata components' rows and the design principles' reads are the same on both paths, and so is the library the build writes. A refusal stops the pull with its one line and nothing written; `NOT_RUN` is sent again; an org without the action goes on the older way. Below 5.10, or with the version unknown, nothing changes, and say once: "This is faster on Flow Tool Kit 5.10 or later." `FTK_BUILDER_REQUEST_VERSION` (and `FTK_BUILDER_REQUEST_NAMESPACE`) force the gate **for tests only**, in a package dev org that has no installed package row; never set them in a person's session.
3. `build raw.json --out library/ --my-domain <address>` (or `--customer <name>`) writes the library and `library/publish.json`. With neither, the build asks (exit 4) and writes nothing.
4. Publish `write` as a new Design System artifact titled as the index says, from these local files. Say in one line how many components went in and by which folders.

## 3. Refresh, only when asked

"Refresh my component library" (or "update and sync my local form component design system", "refresh against this sandbox") runs the same loop with the library as it is now, against the connected environment only. It adds and merges, and never removes a component:

1. Read the library's `project/org-components.json`, `project/fields.json` and `project/design-principles.json` from the artifact into `current/project/`.
2. `next-queries raw.json --library current/`, then the same rounds. Only the record components changed since the last refresh have their JSON read.
3. `build raw.json --out changed/ --library current/ [--my-domain <address>]`. It says which environment it read in one line. The design principles are measured again (the record components the org did not change count as the library holds them) and written only when what they say changed. `publish.json` lists only the files that changed (`write`) and, in `remove`, only the old files of a card that moved to a new folder. A component the connected environment lacks keeps its card; its `last_read_in` still names the environment it was last read in. Update the same artifact in place, same link: publish `write` and delete `remove`. A read of another customer stops (exit 3); an org whose customer cannot be told asks (exit 4).
4. A library from before environments migrates on its first refresh: its own org becomes the first environment. Refreshed against that same org, nothing is asked; against another org, the build asks once whether it is the same customer (`--customer <name>` says yes).

## 4. Every form chat that uses the library

- **Say how long since the last refresh**, whatever the number, with `age --library current/` ("It's been 4 weeks since your last refresh."), as a reminder that the org may have changed, and offer a refresh in the same line. There is no threshold, and it never refreshes on its own.
- **A cheap check, when the person wants one:** `probe-queries --library current/` gives one round (the Form Component count and last change, and each object's field names); `probe --library current/ --result <key>=rows.json ...` says what changed and ends with "Do you want to refresh your component library?" A changed probe is a question, never a refresh.
- **Find components** with `find --library current/ "<words>" [--object <object>]` instead of reading every card; open only the README of a component you propose.
- **Fields:** read `fields.json` instead of the field read. For org-catalog, `as-catalog-raw --library current/ --raw <the catalog's raw.json>` puts the dictionary in, so the catalog skips its field read. The build still confirms each real field in the org before it writes.

## 5. What a build creates goes in at once

After build-template or build-form-component creates a component (record or metadata) or fields in an org that has a library, add them straight away, with no read of the org:

`python3 scripts/org_components.py add-built built.json --library current/ --out changed/`

`built.json` holds what was created: `components` (Form Component records as written, with `FormConfigJSON__c`), `forms_mdt`, `sections_mdt`, `fields_mdt` (the rows of a metadata component) and `fields` (`{"<object>": [{"name", "label", "type", "help", "values"}]}`). It writes only the changed files, keeps `last_refresh` as it was, and removes nothing. Publish `write` to the same artifact. No library for the org: nothing to add, and the offer waits for the next form chat.

## Canvases

When the org has a library, form-design links it on the canvas beside FlowToolKit Forms: `link-canvas design/project/canvas.json --library current/ --url <the library's link>` (four systems at most on a canvas; a redraw keeps it). Reuse comes from `org-components.json`: form-design matches a section to a component, and a new field to an existing one, before it draws (its references/spec.md), mapped components first.
