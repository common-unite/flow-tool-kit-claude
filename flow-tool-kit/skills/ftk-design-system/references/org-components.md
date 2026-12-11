# The org's component library

A design system of one org's own Form Components, metadata and record, so a form-building chat finds and reuses them without reading the org each time. One per org, titled **"<Org> component library"**, in the person's own account. Each preview draws with the FlowToolKit Forms components, from a copy of Forms' bundle, tokens and libraries in the library (`build --forms-files copy`, the default; `none` leaves them out, and the previews then do not run). The script is `scripts/org_components.py`; every command is in its header.

**Nothing here is automatic.** The library is pulled the first time and refreshed only when the person asks. The one exception is what a build creates (below): it goes in at once, with no read of the org.

## What it holds

| Path in the artifact | What it is |
|---|---|
| `project/README.md` | For Claude: what is here and how to find a component |
| `project/org-components.json` | The index: org Id and name, `last_refresh` (UTC), and per component its name, kind (`record` or `metadata`), form object, purpose folder (Contact, Address, Household, Signature, Payment, Consent, Organization, Program, General), the org's own folder, tags, description, last change in the org, checksum and path; `mapped` (it carries a Form Template Mapping to Form Submission fields: the most valuable components for a Form Template, listed first by `find` and preferred by form-design), its `submission_map` (Form Submission field to its own field), `lookup_field` (the Form Submission lookup the mapping applies to; `ALL` is every conversion), `row_forms` (the components it places as a Table's row form; each of those is marked `repeats`) and `field_names` |
| `project/components/<Component>/` | One folder per component, named from its label (letters and digits, at most 32 characters, made unique; every path at most 64 characters, which the publish tool accepts): `README.md` (its label as the title, description, tags, fields, sections and the components placed inside) and `preview.html` (drawn through form-design's renderer; line 1 `<!-- @dsCard group="<Purpose>" ... -->` files it under its purpose folder, and its subtitle carries the description and tags, starting "Mapped to Form Submission" on a mapped one: the Design System type orders cards by folder and has no order setting, so the mark and the library README's list of mapped components are how they stand out) |
| `project/components/bundle.js`, `bundle.css`, `lib/`, `project/tokens.css` | The copy of FlowToolKit Forms the previews run on (with `copy`); copied again only when the plugin's Forms files change |
| `project/fields.json` | The field dictionary: Form Submission and every object the components use, each field's API name, label, help text, data type and active choices |
| `project/design-system.json` | The index the Design System type reads: the title, the copied bundle's namespace and libraries (with `copy`), `createdOnFiles`, `lastRefresh`, and FlowToolKit Forms at the plugin's version as the system it builds on |

## 1. The offer, in a form-building chat

Offer it only when all of these hold: the chat is designing or building a form, an org is connected, and that org has no component library yet. Look for one first: list the person's Design System artifacts and look for the title "<Org> component library", then read its `project/org-components.json` and compare the org Id. Found: use it (section 4), never make a second. Not found, ask once, in this shape, and end the turn there:

> This org has no component library yet. Want me to generate one from your org, so these forms reuse your existing form components and fields?
>
> A. Yes, pull them in (recommended: a one-time read, so later forms reuse what you have)
> B. Not now

The first canvas never waits for this: ask after it is drawn. "Not now" is not asked again in the same chat.

## 2. The pull, only after a yes

Use the connector recorded for this org ([org-connector.md](../_shared/standards/org-connector.md)); every query reads configuration only.

1. `python3 scripts/org_components.py next-queries raw.json` prints the queries still needed. Run every query it lists in one round through the connector, then put each result back with `add raw.json --key <key> --records-file rows.json` (or `--error "<the message>"`). Repeat until it prints `[]`.
2. The component and metadata lists are paged (200 rows, 100 for metadata fields), and the form JSON is read 5 components at a time. Each object's fields are one EntityParticle query (it ignores LIMIT and takes only `=`), and its picklist choices one PicklistValueInfo query. A result that comes back refused, cut off or too large is put back with `--error`: form JSON is then read one component at a time, choices in halves. A column an older package lacks is dropped and asked again on its own.
3. `build raw.json --out library/` writes the library and `library/publish.json`.
4. Publish `write` as a new Design System artifact titled as the index says, from these local files. Say in one line how many components went in and by which folders.

## 3. Refresh, only when asked

"Refresh my component library" (or "update and sync my local form component design system") runs the same loop with the library as it is now:

1. Read the library's `project/org-components.json` and `project/fields.json` from the artifact into `current/project/`.
2. `next-queries raw.json --library current/`, then the same rounds. Only the record components changed since the last refresh have their JSON read.
3. `build raw.json --out changed/ --library current/`. `publish.json` lists only the files that changed (`write`) and the cards of components deleted in the org (`remove`; only ones this step added, never a card the person made). Update the same artifact in place, same link: publish `write` and delete `remove`. A read of another org stops (exit 3).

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
