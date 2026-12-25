# Checking, traps and common mistakes

Moved from this skill's SKILL.md, read on demand: Check, write, verify, What a reviewed design can promise, Traps, Common mistakes.

## Check, write, verify

1. **Check.** `python3 scripts/component.py check <component>.json --catalog <catalog.json> [--plan plan.json]` (give it a folder of custom metadata record files instead to check a metadata component). The same JSON is checked whatever the shape. `component.py build` runs it on what it writes. It reports every field the org does not have (the package skips an unknown field silently, so the question just vanishes), keys and values outside their sets, missing section flags, a child name that does not start with the component's form tag, a required plain checkbox, rules that are referenced but missing or unlabelled, a Form Template Mapping that cannot save, text over 255 characters, and descriptions that miss the standard. Fix every error; read every warning.
   For a `shared-new` or `extend` component in `plan.json` that build-template will create as a record component, run `python3 scripts/component.py check-plan <plan.json> --component <key> --catalog <catalog.json>` once the reuse question is answered. It checks that the question was asked by name and answered to match the decision (and errors when the catalog holds a component on the same object with most of the same fields that the plan never asked about), that an extend makes a new version with `add_fields`, and that every field is in the catalog or proposed as new. On a pass it records `checked` on the component's entry (the script, the keys covered and a sha256 of the entry and its field names); build-template refuses to create the component without it, or after the entry or its fields change, and names this command.
2. **New fields first, then the component.** A component that names a field before it exists renders without that question.
3. **Write, in the chosen shape.** Record: the package's import (chat or Claude Code), then read the component back by `QualifiedApiName__c` to confirm its Id. Metadata: on Flow Tool Kit 5.10 or later `builderrequest.py deploy-form`, else `scripts/component.py cmt` and `sf project deploy start`; then **Reset Form Cache** in the Form Builder's footer: configs are served from a platform cache, and a stale form looks exactly like a failed deploy. A metadata component build-template handed over (`action: build metadata`) is built under the name in the handoff (on 5.10 with `--plan` and `--key`, which record the name the org gives it as `deployed_name`), then build-template is run again to bind it. JSON: hand the checked JSON to build-template for the section (load `flow-tool-kit:build-template` with the Skill tool; in chat, read its SKILL.md), or give it to the person for the flow's or page's form component.
4. **Extend makes a new version, in the chosen shape; updating the shared component is its own question.** Extend: take the component's current JSON (the Export action on the record, or the catalog's copy if current), then `python3 scripts/component.py extend <original.json> --name <New_Name> --add <added-fields.json> --out <new.json>`. It copies the design under the new name, renames every section, field and rule after it, and adds the fields; import the result as a new record component (or, in the metadata shape, write it with `scripts/component.py cmt` and deploy it) and point only this section at it. The original keeps serving every template that uses it. Update the shared component: only after its own question, listing every template and component it reaches, was answered yes; then import the changed JSON under the **same** name (same Id, every template changes) ([references/record-path.md](record-path.md)).
5. **Bind.** build-template places the component in its page sections ([references/template-binding.md](template-binding.md)): a record component as `<Name>_v0`, a metadata component by its name (the org's, `deployed_name`, when Builder Request deployed it). A header or footer component is built on **Form Template**, never on Form Submission.
6. **Walk it.** Open the template's **Preview Form** and walk every page: each field, each option word for word, each required marker, every rule both ways. For a public form, also open it as a guest: record components need a guest sharing rule giving Read on Form Component where the record type is Record Component, or the guest sees nothing. A form is not built until this walk passes. [What a reviewed design can promise](#what-a-reviewed-design-can-promise), below, says what a reviewed design can and cannot promise.

## What a reviewed design can promise

A reviewer settles a design on form-design's canvas. The canvas is drawn with the real FlowToolKit Forms design system that ships with this plugin, from `plan.json`. That review is only worth something if the component built afterwards delivers the same thing. These rules keep the two together.

1. **One source for both.** The canvas and the component are built from the same `plan.json`. A change goes into the plan, the canvas is redrawn, and the component is rebuilt from the plan. Never translate a screenshot or the drawing back into settings, and never invent a field mapping to make a design look complete.
2. **The canvas promises only what the package has.** Every control and variant on the canvas is one the design system names, and form-design marks each field `supported`, `verify` or `gap`. Build `supported` fields as drawn. A `verify` field needs its check in the org before you call it built. A `gap` is not built as if it works: it stays in the plan's `gaps` until a Flow Section, a custom LWC or a package change covers it.
3. **Translate one way.** Plan fields become package keys through the one table in [authoring-cookbook.md](authoring-cookbook.md), Part 4. A second translation is how a canvas and a build drift apart: a hidden label that loses its screen-reader text, consent wording that lands in 255-character help text under the card.
4. **Evidence belongs to one revision and one org.** A preview checked against an earlier plan, another org or another package version says nothing about this one. Re-check after any change to the plan, the component or the org's package version.
5. **Readiness comes from what is left open.** A component is not ready while any mapping is unresolved, a control or composition is unsupported, a behavior or integration is a gap, or a check is stale. A partial catalog match or a stand-in for a real service blocks a "ready" claim; design work can continue meanwhile.
6. **The walk is the proof.** Built means the template's **Preview Form** walk passed against the plan: every field and option word for word, every required marker, every rule both ways, values saved on the Form Submission, at desktop and phone width, and as a guest for a public form. A page that looks right in a local preview is not proof the package draws it the same way.

When a check cannot be run (no org connected, no browser), say which one and why; never mark a design ready without it.

## Traps

| Trap | What to do |
|---|---|
| A field the org does not have | The package skips it with a console warning only. Run the check; deploy fields first |
| Scale fields (`Agreement_Question_N__c`, `Rating_N__c`, `Satisfaction`, `Frequency`, `Scale`) | They draw their fixed packaged scale and ignore option overrides. Only for questions that ask for that scale |
| Custom metadata `config__c` with `sections__r` or `fields__r` | Fatal: the form resolves to nothing. Metadata config is one flat record; `scripts/component.py cmt` writes it right |
| A redeploy shows the old form | Platform cache. Reset Form Cache in the Form Builder footer |
| Text over 255 characters in help text, labels or placeholders | Deploys, then breaks the first save in Form Builder. Use the `...Long__c` keys |
| `min__c`, `max__c`, `step__c` as numbers | They are text; quote them |
| A custom compound Address field | Its State and Country accept codes only and depend on the org's configured State and Country/Territory picklists, and it needs the org setting Use custom address fields, which cannot be turned off (a check-only deploy cannot turn it on). A standard compound address (Contact `MailingAddress`) works with or without the picklists. Default to the packaged text address fields behind one Address section |
| A photo in a rich text field on a public form | A guest sees it only with read on both the record and the field; a refusal is a small placeholder image, not an error |
| A form in another language | Add the language in Translation Workbench and mark it Active; field and picklist translations show only after activation, custom labels at once |
| A component bound to the wrong field | Form Builder's **Change Field** points it at another field and keeps every setting still valid for the new type; rules and merges that name the old field are not rewritten, so fix those too |
| Searching metadata forms by the `fieldName__c` column | Form Builder stores a durable field Id pair there; the API name is in `config__c` |
| New fields with no field access | They deploy without field-level security, and the form and Form Builder see fields only through it. Grant read and edit in a permission set (and the guest's, for a public form) |
| A merge token naming a field that does not exist | Breaks the form. Merge only real fields, such as the template's `{{Name}}` and `{{FlowToolKit__Form_Template_Subtitle__c}}` in a header |

## Common mistakes

| Mistake | Instead |
|---|---|
| Writing or patching component JSON by hand, or pasting a cookbook fragment as JSON | Make the choices and run `component.py build` (or `extend`): the Python Form Builder writes every key, name and default |
| Marking a plain checkbox required | Salesforce never requires a boolean; show it as a picklist, radio or attestation to ask for an answer |
| Reusing or copying a catalog component without asking | Ask reuse, extend or new, naming it and where it is used |
| Extending a component by importing it again under its own name | Extend is a new version under a new name; changing the original is "update the shared component", its own question |
| A component named for one form | Name it for its purpose |
| A header baked into the component | Header on the page section |
| Every question on Form Submission in a paid org | A component on the record's own object with Form Template Mapping |
| Creating `Form_Component__c` with a plain record insert | The package's import, which writes the sections and fields |
| Custom metadata, or a new record component, attempted in chat | The questions go on their section, so the form is complete; offer the reusable component afterwards, through Import |
| Choosing metadata, record or JSON for the person, or building every component one way | Recommend a shape with the reason; ask only when several related forms are coming. |
| JSON for a block the plan already places in several sections, Repeaters or forms | Every place must then be edited by hand; recommend one record component, built now and referenced by each, unless the person needs the questions fixed in each place |
| A shared record or metadata component for a section only one form asks | JSON on the section is the default; a shared shape only when reuse is known at design time |
| Saying a Form Template is reused | A template is one whole form; reuse is of components |
| A new Form Submission field for a question a packaged field or slot already holds | Walk the staging-field ladder first |
| `radiobuttons` for long or many options | `surveybuttons` |
| Rules labelled with API names, sections left untitled | A few plain words each |
| Calling it built after the deploy | After the Preview Form walk |
