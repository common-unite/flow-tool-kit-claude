# Field Audit: what to tell the person

Steps 4 and 5 of SKILL.md.

## A worked reply

Invented example. The counts, what stands out, what was not scanned, and the next check before any delete:

> I audited Riverside Community Garden: 34 fields, used in 39 places across templates and forms and 7 in Flow Tool Kit flows. 3 Form Submission fields are Unreferenced (Shirt Size, Tool Waiver, Visit Time): no template, section, form, rule, mapping or Flow Tool Kit flow references them. Garden Plot is Active only because the template's Contact 2 conversion flow, Garden Plot Convert, maps it.
>
> Contact 1 Email is referenced only through the Household Contact form's Form Template Mapping (Contact.Email lands there), so it is Active. 6 of your own fields miss part of their documentation, starting with Household Role on Contact, which has no description. One flow could not be read, so whether it uses Flow Tool Kit is not known. Before deleting anything, also open each field's Where is this used? in Setup for Apex, reports, layouts and other flows. Files: field-audit/00D000000000001EAA/data-dictionary.md and the CSVs beside it.

## Before anyone removes a field

**Unreferenced means Flow Tool Kit does not use it, not that nothing does.** It says nothing about Apex, reports, layouts or other flows, which the audit leaves to Salesforce, and nothing about data, because the audit reads none. Say this whenever unreferenced fields are found:

- Read `coverage.csv` first. A Flow Tool Kit flow that could not be read, a page that could not be parsed, a prefill template or email template that could not be read can hold the one use the audit missed. The package's own default conversion flows are not served by the org; they are listed there too.
- Open the field's **Where is this used?** button in Setup for Apex, reports, page layouts, validation rules and flows outside Flow Tool Kit, and check list views and report filters by hand.
- A field can be unreferenced and still hold data an integration or import writes. Whether to keep that data is the person's call, outside this audit.
- A field that looks redundant beside its twin (a packaged field and an org field with the same purpose) can still carry a live job outside Flow Tool Kit: check Where is this used? before recommending removal.
- Packaged fields cannot be deleted by a subscriber: `data-dictionary.md` marks them Packaged.
