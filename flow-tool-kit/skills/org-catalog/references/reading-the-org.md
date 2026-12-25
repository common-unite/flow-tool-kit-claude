# Reading the org

What org-catalog reads, in which order, and the Salesforce details behind each read. The query text lives in one place, `scripts/ocqueries.py`; `catalog.py next-queries` prints it for whichever runner is in use.

## The reads

| Read | Keys | When |
|---|---|---|
| First read, an inventory | `org` (with the org's namespace), `my_domain` (one active internal user's `FullPhotoUrl`, whose file-domain address names the My Domain production and its sandboxes share; optional), `platform_objects`, `record_types`, `forms_mdt`, `sections_mdt`, `fields_mdt`, `components`, `component_uses`, `component_roles`, `templates`, `template_pages`, `template_sections`, `template_logo`, `themes` (optional): sent together, none depending on another; a paged one (`page`, `limit`) asks for its next page while a page comes back full | Right after the first canvas (ftk-start's after-first-canvas.md). Every metadata and record component with its name, object, description, filing, version and last change, a metadata component's fields and labels, how many template sections and templates name each component (`component_uses`, an aggregate), every template with its theme and its page and section counts (aggregates). No `FormConfigJSON__c`, no `config__c`, no `Submission_Field_Map__c`: each page aims at 80,000 characters, well under the 150,000 a connector result holds in chat. In an org without Flow Tool Kit the package reads fail and the catalog says `no package`. `platform_objects` is an EntityDefinition query, so it works through a plain SOQL connector even without the Tooling API |
| Detail read, one round | `detail:<Ids>` (a record component's JSON and map), `mdt_forms:`, `mdt_sections:`, `mdt_fields:<names>` (a metadata component's config bodies), `uses:<names>` (every template section that names it, paged), `tpl_pages:` and `tpl_sections:<template Ids>` (a template's pages and sections with their JSON) | Only for what is chosen: `--detail <components>` and `--templates <templates>` (`all` for every one), and with the field read for the components on the target objects used most and those the plan reuses. Chunked by Id IN (...) so each result stays under about 100,000 characters; a refused chunk is read again in halves |
| Field read, one round | `packages` (tooling, optional), `conversion_flows`, `conversion_defaults`, `person_accounts` (optional), FieldDefinition for Form Submission and the form's target objects only (`intake.objects`, the objects it creates or updates), in one `fields_in:` query (tooling; one `fields:<object>` query each when the IN query fails), with the detail read above for the components on those objects | At the step that maps or creates fields (build-template's new fields, new-mapping-flow): `--fields <plan.json>`. No other object's fields are ever read; a component on another object stays listed from the first read, its detail `not read` |
| Change probe, one round | `COUNT(Id)` and `MAX(LastModifiedDate)` of the Form Component records and of the Form Templates: two queries sent together | Before a catalog under 24 hours old is reused: `catalog.py check <catalog.json> --org-id <Id> --probe components=<rows file> --probe templates=<rows file>` |
| Placements | Claude Code only: a read-only retrieve of `Flow`, `FlexiPage`, `ExperienceBundle` and `DigitalExperienceBundle`, and `LightningComponentBundle` (the org's own components), into a temporary folder | With the first read. Where else each component is used. Metadata, not records, so no SOQL reads it. `--skip-placements` leaves it out |

Nothing reads a Form Submission, an answer, or any record a respondent created.

## What each read gives

- **Metadata components** are three custom metadata types: the Form (`FlowToolKit__Form__mdt`), its sections (`Form_Section__mdt`) and its fields (`Form_Field__mdt`). A section can place another component (`formComponent__c`), a table form (`Default_Table_Form__c`) or the table's bulk edit form (`Default_Table_Form_bulk__c`); a field can show a lookup as a component (`referenceFormComponent__c`). A record component's sections carry the same three, in its JSON or its `Form_Component_Section__c` rows. Those are the layers. Rows with `Delete__c` checked are soft-deleted and left out.
- **A metadata field's `fieldName__c` is a durable Id**, such as `Account.Website` for a standard field, `Account.ShippingAddress.ShippingCity` for part of a compound field, or `Account.<field Id>` and `<object Id>.<field Id>` for custom fields. The first read names it through its relationship (`fieldName__r.QualifiedApiName`); after the field read the catalog also resolves it through the FieldDefinition rows of that object (`DurableId`), the same way the package does. A field named only by an Id before the field read keeps its label, marked `unresolved`.
- **Record components** are `FlowToolKit__Form_Component__c` rows. Their whole design is in `FormConfigJSON__c` (sections in `*__sections__r`, fields in `*__fields__r`, `*__` standing for the package prefix). A component can have several version rows (`VersionId__c` is `<name>_v<n>`); the catalog reads the latest active one and lists every version Id. Rows of the **Metadata Component** record type only track a metadata form and are folded into it.
- **Folder and tags** are how the component browser files a component: `Folder__c` (a path, names joined with a slash) and `Tags__c` (comma separated) on `Form_Component__c`; a metadata form keeps the same keys in its `config__c`. Both fields arrived in version 4.49, so an older org drops them as missing columns and the catalog leaves folder and tags empty.
- **Form Template Mapping** is the JSON in a record component's `Submission_Field_Map__c` (or the same key inside a metadata form's `config__c`): `{"lookupField": "ALL" or a Form Submission lookup, "fields": {Form Submission field: the component's own field}}`.
- **A page section shows** whatever its `FormConfigJSON__c` says, the way the package resolves it: `formSelectionMode` `component` names a component (`formQualifiedApiName`); `custom` carries its own form JSON (`formJsonConfig`); a blank JSON falls back to `FormQualifiedApiName__c`. A name ending `_v0` is a record component; any other is a metadata one. Component Type `Flow`, `LightningWebComponent` and `DisplayText` show no component. A Table section can name a different form for its New and Edit window (`Alternate_FormQualifiedApiName__c`) and for bulk edit (`Bulk_FormQualifiedApiName__c`).
- **Templates** can name a header and a footer form (`FormQualifiedApiName_Header__c`, `_Footer__c`); those count as places a component is used.

## Where else a form is used

A Form Component can be shown outside Form Templates by name. These are the package components and the inputs or properties that carry the name (from each component's `js-meta.xml`); `scripts/ocplaces.py` holds the same list.

| Where | Package component (label) | API name | Inputs or properties naming a form |
|---|---|---|---|
| Flow screen | Form (Component) | `FlowToolKit:flowForm` | `formQualifiedApiName`; `formJSON` holds a form's own JSON (components placed inside it count) |
| Flow screen | Form (Repeater) | `FlowToolKit:flowFormRepeat` | `formQualifiedApiName`, `editFormQualifiedApiName`; `formJSON` |
| Flow screen | Form (Table) | `FlowToolKit:flowDataTable` | `formQualifiedApiName`, `overrideTableFormName`, `overrideTableFormBulkName`; `formJSON` |
| Flow screen | Form (Lookup) | `FlowToolKit:flowFormLookup` | `formQualifiedApiName`, `overrideTableFormName` |
| Lightning record, app or Home page; site page | Form (Component) | `FlowToolKit:lightningRecordForm` | `formQualifiedApiName` |
| Site page (Aura or LWR) | Form (Dynamic Component) | `FlowToolKit:lightningRecordFormDynamicDisplay` | `properties`, a JSON string: `formQualifiedApiName` unless `formSelectionMode` is `custom`, when the form's own JSON is in `formJsonConfig` |
| The org's own Lightning web component | A wrapper rendering `<flowtoolkit-lightning-record-form>` (or another package form tag) | its bundle name | `form-qualified-api-name` in its HTML, or a name in its JavaScript; `form-json-config` means it holds a copy of the form's JSON |

How each is read:

- **Flows**: every screen field whose `extensionName` is one of the four, with its `inputParameters`. A `stringValue` names the form. An `elementReference` to a constant or variable with a fixed `stringValue` is resolved to it; any other reference (a formula, an input variable, a record field) is a form chosen at run time and goes into `run_time_forms`. The retrieve returns each flow's active version, or its latest when none is active (`status`).
- **Lightning pages**: every `componentInstance` in the FlexiPage's regions named `FlowToolKit:lightningRecordForm`, with its `componentInstanceProperties`. A value bound to the page (`{!...}`) is a run-time form.
- **Site pages**: Aura sites are `ExperienceBundle` views (`views/<page>.json`, `componentName` and `componentAttributes`); LWR sites are `DigitalExperienceBundle` views (`sfdc_cms__view/<page>/content.json`, `definition` and `attributes`). Both are read; an org whose ExperienceBundle setting is off retrieves LWR sites only, and the other retrieve's error is listed.
- **A short read**: each retrieve's own file list (`fileProperties`) is counted against the files that reached the folder. When fewer arrived (seen with several catalogs retrieving from one org at the same time), the kind is kept with what did arrive, marked `short` with both counts, warned about, and `placements.complete` is false.
- **Wrapper components**: a retrieve of `LightningComponentBundle` returns only the org's own components. One counts when its HTML renders a package form tag; names in its HTML attributes, and strings in its JavaScript that are the name of a cataloged component, are its forms. Test files (`__tests__`) are skipped.

A name that is not in the org is a problem (a missing form); a wrapper's other strings are ignored. What the reads cannot see: a form name built in Apex or JavaScript at run time, a custom component that passes a name it was given in App Builder (only the package's own components are read on a page), and managed packages' own flows and pages.

**In chat**: a connector that runs SOQL cannot read flows, Lightning pages or site pages, because their content is metadata. The catalog then says so (`placements.complete` false, `placements.note`), and "used in" lists Form Templates and components only. A connector that can retrieve metadata, or the project's source pulled from this org, can fill it: put the files in one folder and run `catalog.py add-placements raw.json --dir <folder>`.

## Field existence: FieldDefinition, never a describe

`sf sobject describe` and any describe call silently leave out fields the running user has no field-level access to, so a field that exists looks missing. Every field list in the catalog comes from FieldDefinition through the Tooling API (`sf data query --use-tooling-api`), which lists every field. A connector without the Tooling API can run the same FieldDefinition query as a plain query. If a connector offers only describe, say that field existence is unverified, and check a name with a metadata list of CustomField in Claude Code before creating a field.

## Older Flow Tool Kit versions

Newer fields do not exist in an org on an older version (for example the template Logo fields, which are newer than 5.2). A query that names one fails with `No such column 'FlowToolKit__Logo__c'`. That is normal: remove the column, rerun the query, and the catalog notes the left-out columns as a warning. `catalog.py collect` does this by itself.

## The brand reads

- **Style defaults.** `FlowToolKit__Form_Style_Defaults__c` is a protected hierarchy setting; only the org-level row (`SetupOwnerId` is the org Id) is used. No org that installed the package can read it, so it is asked only where the org's own namespace is `FlowToolKit`; everywhere else the catalog says so and falls back to the template Logo formula, which shows the org default logo on any template without its own Logo Override.
- **Form Themes.** `FlowToolKit__Form_Theme__mdt` is public custom metadata, read whole (every heading value, the same list as form-design's `headings.py`). Each template's `Theme__c` names one; a template with none wears the packaged Form Default. `catalog.py look` turns the theme most active templates wear, and the style defaults, into plan edits.
- **No brand files.** No read looks for a brand kit file in the org: the kit is an artifact in Claude ([brand-kit-detection.md](brand-kit-detection.md)).

## The Tooling API and connectors

| Read | Tooling API | Plain SOQL instead |
|---|---|---|
| `packages` (installed version) | Yes | Not available; the version shows as not read. Flow Tool Kit itself is still detected from EntityDefinition |
| `fields:<object>`, `fields_in:<objects>` | Preferred | The same FieldDefinition query works |
| `probe` | No | Plain SOQL (an aggregate query) |
| Everything else | No | Plain SOQL |

A connector that returns long text fields cut short breaks a component's JSON (`unreadable` in the catalog). The JSON only comes in the detail read, a few components a chunk; a chunk the connector refuses or cuts short is added with `--error` and asked again in halves. A first-read page cut short (`done: false`) is added the same way and asked again at half its `LIMIT`.
