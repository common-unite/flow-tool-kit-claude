# Metadata components in an org with Flow Tool Kit installed

**Flow Tool Kit 5.10 or later:** Claude Code, and chat after its own yes (Chat's routes), deploy through Builder Request's deployMetadataForm (section 4). Below 5.10 a metadata component is a set of custom metadata records deployed with the Salesforce CLI from a project folder, never from chat. In chat below 5.10, say that plainly and ask whether to build the form now with the questions on their section, reusable afterwards through Import ([record-path.md](record-path.md)), or wait for Claude Code. The version is the one org-catalog reads (`ftkversion.py`), then `builderrequest.available`.

Metadata (the component shapes standard, [../../shared/standards/component-shapes.md](../../../shared/standards/component-shapes.md)) is for a shared component that is final: one update reaches every Form Template, flow and Lightning record page form that uses it, it deploys to every org, moves with the rest of a release, and lives in version control. The price is that every change is a deploy and a **Reset Form Cache**.

New work does not start here: it reaches metadata through convert-to-metadata once it is final, or is built as metadata from the start when the person asks for it. An extended metadata component stays metadata.

**Contents**

- 1. Before the first deploy
- 2. Namespacing: the first deploy fails without it
- 3. Each record holds a flat `config__c`
- 4. Deploy it
- 5. The platform cache: a redeploy does not refresh the form
- 6. Picklist values: decide before creating fields
- 7. Checking it

## 1. Before the first deploy

- **Assign Form Builder (Administrator)** (`FlowToolKit__Form_Builder_Admin`) to whoever builds and checks forms. Builder Request needs it (or Form Builder Manager, which updates only a form whose Form Managers list them), and permission to deploy metadata from Apex. The install assigns no permission sets, and without it the Form Builder hides Save and **Reset Form Cache**.
- **Grant field access to every field you add.** New fields deploy with no field-level security, and both the Form Builder and the form see fields through it. Ship a permission set that grants read and edit on every field you add to Form Submission (or the component's object), assign it, and add the fields to the guest's permission set for a public form.
- The packaged permission sets: `FlowToolKit__Form_Builder_Admin`, `FlowToolKit__Form_Builder_Manager`, `FlowToolKit__Form_Flow_User` (respondents; guests on a public site).

## 2. Namespacing: the first deploy fails without it

In an org where Flow Tool Kit is installed, the five metadata types and every one of their fields carry the `FlowToolKit__` prefix, and the deploy errors are misleading ("Custom metadata type Form_Section__mdt is not available in this organization"). `scripts/component.py cmt` applies all of this; the table is for reading and fixing files.

| Item | What to write |
|---|---|
| Record file name | `FlowToolKit__Form.<Name>.md-meta.xml`, and the same for `FlowToolKit__Form_Section.`, `FlowToolKit__Form_Field.`, `FlowToolKit__Form_Conditional_Logic.`, `FlowToolKit__Form_Conditional_Logic_Condition.` |
| Every `<field>` element | `FlowToolKit__config__c`, `FlowToolKit__Form__c`, ... (every column is packaged) |
| `Form_Object__c` value (a Form Object record) | `FlowToolKit__Form_Submission` for Form Submission, `FlowToolKit__Form_Template` for a header or footer. `FlowToolKit__Account` for Account. The package ships Form Object records only for those; for another object use the record the org already has (`SELECT QualifiedApiName, FlowToolKit__Object__c FROM FlowToolKit__Form_Object__mdt`) and pass it as `--form-object`, or, when the org has none, let `scripts/component.py cmt --new-form-object` write one beside the component |
| `Object__c` value (an object) | `FlowToolKit__Form_Submission__c`, or `Contact`, `Program_Enrollment__c` |
| `fieldName__c` value (a field on that object) | Packaged field: `FlowToolKit__Contact1_Email__c`. The org's own field: plain `Grade__c`. Standard field: `Email`, `Id` |
| Parent references (`Form__c`, `Form_Section__c`, `conditionalLogic__c` columns) | The plain record name: your records are not namespaced |
| Keys inside `config__c` | The literal `FlowToolKit__` prefix (never `*__`, which is only for component JSON) |
| Parent names inside `config__c` | Your plain record names |
| `fieldName__c` and `Object__c` inside `config__c` | Namespaced exactly like the columns |

**Name resolution:** `FlowToolKit__` is added to a binding name only when the org has its own namespace (the package's own development org). In an installed org your plain names resolve as written, so a page section names the component by its plain name.

**Same-deploy is fine:** Global Value Sets, custom fields, permission sets and the metadata records all deploy together in one `sf project deploy start`; the API orders them. Warnings that a Global Value Set "returned from org, but not found in the local project" are harmless.

## 3. Each record holds a flat `config__c`

`config__c` is the real payload; the package reads it, not the separate columns. It is a flat copy of one Form Component record:

- an `attributes` key naming the record's type (`FlowToolKit__Form_Component__c`, `..._Section__c`, `..._Field__c`, `..._Conditional_Logic__c`, `..._Condition__c`);
- **never** a children key (`sections__r`, `fields__r`, `conditionalLogic__r`, `conditions__r`): an empty children array overrides the child records and the form resolves to nothing;
- none of the JSON-only helpers (`QualifiedApiName`, the `is*Section` flags, the spacing class strings);
- widths on every root, section and field, even at `"12"`: without them the form renders as one column.

Build one form in Form Builder and read its `config__c` once when in doubt:

```
sf data query -o <org-alias> -q "SELECT DeveloperName, FlowToolKit__config__c FROM FlowToolKit__Form__mdt WHERE DeveloperName = '<name>'"
```

## 4. Deploy it

Build the component JSON once from choices (`component.py build`, the same JSON a record component takes) and check it. The JSON is the source of truth: keep it beside the plan.

**On Flow Tool Kit 5.10 or later, in Claude Code**, the JSON is sent as it is, one form a call, through deployMetadataForm; no record files and no namespacing by hand. After an update, Reset Form Cache as after any redeploy (section 5). Ask the yes first, in one message: the org, the form's label, its sections and fields, its object, new or update, and a Form Object added when the object has none (`deploy_ask` words it). Then:

- **Claude Code:** `python3 ../../shared/lib/builderrequest.py deploy-form --target-org <alias> --design _forms/<slug>/components/<Name>.json [--plan _forms/<slug>/plan.json --key <component key>]`. It reads the Form Objects, runs ensureFormObject first when the object has none and waits for that deployment, sends the form alone, waits for its deployment (DeployRequest by Id, at most 3 minutes) and writes `<Name>.deployed.json`. Exit 3 means below 5.10: use the steps below.
- **Chat** (Chat's routes: a metadata form, and setting an object up for one, each its own yes): `scripts/chatform.py`, with build-template's `chatbuild.py` beside it.
  1. `python3 scripts/chatform.py form components/<Name>.json --connector "<name>" --out form.json` prints its reads (the action, the installed version, the Form Objects, and for an update the form): run each through the connector, save the rows by key, run again with `--rows`. It stops below 5.10 or without the action, and when the object has no Form Object: then `chatform.py object` first, the same way, its own question and file.
  2. Ask the printed question, as written, alone in its message, and end the turn. On the yes: `chatbuild.py yes form.json --question <id> --words "<their words>"`, then `chatbuild.py next form.json` for each request. The answer to the step `org` goes back with `next <file> --org <its answer>`, which gives the change; the other reads (what the question rested on) with `sent <file> --step <its step> --rows <its answer>`.
  3. The action's call (`dispatch`, POST, the given path and body): save its answer whole and run `chatform.py answer form.json --rows answer.json --design components/<Name>.json [--plan plan.json --key <key>]`, never `chatbuild.py sent`. It writes `<Name>.deployed.json`; a refusal is a stop with its one line, and an answer it cannot read is a stop that sends nothing again.
  4. `chatform.py check form.json` prints the reads: the deployment by its Id (Tooling), the form by the org's name, and the version record below. Save them by step and run it with `--rows`. Read once a turn, never waited on in place: InProgress is said as deploying and read again next turn; it is built only when the check passes. Then do its `library` step in the same reply, with no question: `<Name>.built.json` goes into the org's component library.

**One Form Component record appears by itself.** After a form deploy that succeeds, Flow Tool Kit saves the form's new version as a `Form_Component__c` record (record type Metadata_Component), as after every save in Form Builder; an inactive form gets none. The question says so before the yes, and the reply counts it (`say_with_it`). It is a version, never a second component. The files route below (`sf project deploy start`) makes none.

**A new form never keeps the name it was sent under**: the org names it and every piece, the way Form Builder names a clone, and `<Name>.deployed.json` keeps each sent name with the org's. Whatever names it later (build-template's binding, through `components[].deployed_name`; a repoint; the next deploy) uses the org's name.

**The next deploy of the same JSON is an update**: `deploy-form` and `chatform.py form` read `<Name>.deployed.json` and send the design under the org's names, so the save overwrites that form. A piece left out of the JSON stays on the form; a piece added gets its own name.

Delete the record file only to deploy a second, separate form.

To keep a deployed form in source control, pull it afterwards with pull-form, under the org's names.

**Below 5.10, generate the files, never hand-type them.**

```
python3 scripts/component.py cmt _forms/<slug>/components/Emergency_Contact.json \
  --out force-app/main/default/customMetadata [--form-object <Form Object name>]
```

It writes one file per record with the namespacing above, the flat `config__c`, the columns set from it, and the labels (component `Label`, section titles, rule labels) as each record's label. Rerun it after every design change; keep the JSON as the source of truth beside the plan. Then:

```
sf project deploy start -o <org-alias> --source-dir force-app/main/default/customMetadata
```

## 5. The platform cache: a redeploy does not refresh the form

Form configs are served from the org's platform cache. After any metadata redeploy the old form keeps drawing, which looks exactly like a failed deploy.

- **Reset it from the Form Builder:** open any form you can save and click the green **Reset Form Cache** button in the docked footer. It clears every cached form and rebuilds them; hand-authored records are not changed by it.
- Anonymous Apex in the org cannot clear the package's cache entries, so the button is the way. Plan for it in every author, deploy and check loop.

## 6. Picklist values: decide before creating fields

Before creating any picklist field, list the org's Global Value Sets and the picklists on the objects involved:

```
sf project retrieve start -m "GlobalValueSet:*" -m "CustomObject:Contact" -m "CustomObject:Account" -o <org-alias> --target-metadata-dir <tmp-dir> --unzip
```

Look for value sets to reuse, older fields whose values overlap the new form (they rarely match word for word), and name collisions with the fields you plan (an existing `Contact.Gender__c`). A Global Value Set suits a picklist that lives on both a Form Submission field and its target field; global value sets are always restricted. An existing inline picklist cannot be pointed at an existing Global Value Set; Setup's Promote to Global Value Set can only turn its own values into a new set, and that cannot be undone. [staging-fields.md](staging-fields.md) covers which fields to create at all.

## 7. Checking it

Template record, **Preview Form** tab: walk every page, every option against the plan, every required marker and every rule both ways. The preview writes a real Form Submission you can delete. The preview pane is about half width: stacked layouts read fine, but a segmented `radiobuttons` bar that does not fit clips at any width, so check it at full width too.
