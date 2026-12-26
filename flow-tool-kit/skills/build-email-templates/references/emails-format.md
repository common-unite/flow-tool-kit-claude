# Input and output files

## Input: plan.json

The build reads form-design's `plan.json` as it is. It uses these keys and ignores the rest, so a form with no design can use a small file holding only them (`_forms/<slug>/emails.json`).

```json
{
 "slug": "brief-volunteer-application",
 "template": {"Name": "Volunteer Application", "Stages_Mode__c": false, "Allow_Save_Progress__c": true,
              "Recipients_Confirmation_Email__c": "Email", "Attach_PDF_Confirmation__c": false},
 "style": {"brand": "#2f6b3a", "heading_color": "#1d3b24", "background": "#f7f5ef", "font": "Lato"},
 "assets": {"logo": "Riverside_Logo", "banner": "Riverside_Banner"},
 "emails": {
  "letterhead": {"org": "Riverside Community Garden", "tagline": "Growing food and neighbors together.",
                 "address": "100 Garden Way, Riverside", "email": "hello@example.org",
                 "site": "https://www.example.org", "site_label": "example.org", "logo_alt": "Riverside Community Garden logo"},
  "sample_merge": {"FlowToolKit__Contact1_First_Name__c": "Jordan"},
  "confirmation": {"name": "Volunteer_Application_Confirmation",
                   "subject": "We received your volunteer application, {{FlowToolKit__Contact1_First_Name__c}}",
                   "heading": "Thank you for applying",
                   "body": ["...", "...", "..."],
                   "button": {"label": "See the volunteer calendar", "url": "https://www.example.org/volunteer"}},
  "saved": {"name": "Riverside_Resume_Link", "subject": "...", "heading": "...", "body": ["..."],
            "button": {"label": "Continue your form", "url": "{{FlowToolKit__Internal_Resume_Link__c}}"}},
  "staff": {"name": "Volunteer_Application_Staff_Notification", "to": ["coordinator@example.org"],
            "subject": "...", "heading": "...", "body": ["..."]}
 }
}
```

| Key | Rule |
|---|---|
| `template` | The Form Template's `Name` (how the build finds the record) and its settings that decide which emails apply: `Stages_Mode__c`, `Allow_Save_Progress__c`. Optional `Id` when known. `Recipients_Confirmation_Email__c` and `Attach_PDF_Confirmation__c` are carried into the settings |
| `emails.confirmation` | Every form that collects an email. Plain paragraphs or HTML strings in `body` |
| `emails.saved` | An ordinary form with Save Progress: the Save Progress email. Never with stages mode |
| `emails.resume` | A stages-mode form: the Email me a resume link email |
| `emails.start` | Optional: the start-form invitation an admin's flow sends |
| `emails.staff` | Optional: a staff notification, with `to` (one or more addresses). Builds a flow too. `"to_later": true` with no `to`: the email alone, its flow once somebody says who gets it (chat writes it) |
| `name` | The template's developer name: letters, digits and single underscores, starting with a letter, at most 80 characters. Name it for the form and its job (`Volunteer_Application_Confirmation`); a shared one for the organization (`Riverside_Resume_Link`) |
| `label` | Optional display name; default "<form name> Confirmation" and so on, or the developer name with spaces for a shared template |
| `subject`, `heading`, `body`, `button` | The words. `button.url` is a full `https://` address or one merge |
| `choices_as` | Optional, in `emails` or in one email: how an answer with several choices shows. `"choices_as": "lines"` is one on each line, `"list"` (the default) has commas between them ([merge-fields.md](merge-fields.md)) |
| `choices_note` | Optional: the words beside an answer with several choices when no list field is made ([merge-fields.md](merge-fields.md)); default "a semicolon separates each choice". Plain words only: a merge field, HTML or a placeholder in it stops the build |
| `no_email_reason` | Why a form has no confirmation (it collects no email, or it is anonymous) |

**Sharing a template.** The same `name` in several plans (or in `saved` and `resume`) builds one template when the emails are identical, and sets it on every Form Template that names it. Different emails under one name stop the build. One shared Save Progress and resume template per organization is the usual choice: `"shared": true` in that email keeps the first form's name out of its description, so another form's build makes the very same one.

## Input: org context (`--org org.json`)

```json
{
 "org_id": "00D000000000001AAA",
 "instance_url": "https://riverside-sandbox.my.salesforce.com",
 "assets": [{"DeveloperName": "Riverside_Logo", "NamespacePrefix": null, "IsVisibleByExternalUsers": true}],
 "submission_fields": [{"QualifiedApiName": "Project_Title__c", "DataType": "Text(255)", "Label": "Project Title", "Description": null}],
 "picklist_values": [{"EntityParticle": {"QualifiedApiName": "Topics__c"}, "Value": "Composting", "Label": "Composting"}],
 "permission_sets": [{"Name": "Riverside_Staff", "Label": "Riverside Staff"}]
}
```

- `org_id`: `SELECT Id FROM Organization`, 18 characters.
- `instance_url`: the My Domain URL (references/brand-and-images.md).
- `assets`: the ContentAsset rows, as the query returns them.
- **The order of the choices** is the form's: the `options` of that question in the plan's `pages`. With no `pages` the build warns that the order may not be the form's (PicklistValueInfo keeps none): add the question with its options. In chat the order also comes from the form, or from the field's own definition.
- In chat, `chatemail.py all` (or `context`) writes this file from narrow reads. The list of every field is for Claude Code only.
- `submission_fields`: `SELECT QualifiedApiName, DataType, Label, Description FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = 'FlowToolKit__Form_Submission__c'` (a Tooling or data query). Plain names do too, but then an answer with several choices is not known as one and prints with semicolons.
- A list field the org has already: put its formula on its row as `"formula"` (`SELECT Metadata FROM CustomField WHERE EntityDefinition.QualifiedApiName = 'FlowToolKit__Form_Submission__c' AND DeveloperName = '<Name without __c>'`, a Tooling query: `Metadata.formula`). The preview then has its order; without it the build warns that the order is not verified.
- `picklist_values`, when an email merges a multi-select: `SELECT EntityParticle.QualifiedApiName, Value, Label FROM PicklistValueInfo WHERE EntityParticle.EntityDefinition.QualifiedApiName = 'FlowToolKit__Form_Submission__c' AND EntityParticle.QualifiedApiName IN ('<Field>')` (a data query, never Tooling). org-catalog's catalog (`--catalog`) carries the field list and the brand kit, and knows which answers are multi-selects, but never their choices: without these rows the email keeps the stored text and says what the semicolon is.
- `staff_flows`, in Claude Code when a form has a staff notification: what `SELECT ApiName, Description, IsActive, ActiveVersionId, LatestVersionId, TriggerObjectOrEventId FROM FlowDefinitionView WHERE TriggerType = 'RecordAfterSave' AND ManageableState = 'unmanaged'` gives (a data query), as it came.

  Each flow that may start on Form Submission needs its definition on its row, as `"Definition"`: the whole answer, with the Id it came with (`SELECT Id, Metadata FROM Flow WHERE Id = '<ActiveVersionId, else LatestVersionId>'`, a Tooling query, one Id at a time). `ask --step deploy` names each read still owed, and an answer that is an error, one page of several or another version's counts as none, and it asks nothing until all are in and the plan gives the form's `template.Id`: a second flow for one form sends every notice twice.
- `submission_object`, when `ask` says so: the read that tells which of many flows start on Form Submission. `not_staff_notices`: the API names of flows the person looked at in Setup and said are no staff notice of this form.
- `permission_sets`, in Claude Code when the build makes a list field: `SELECT Name, Label FROM PermissionSet WHERE Name LIKE '%Email_Fields%' OR Label LIKE '%Email Fields%'` (a data query; an empty list when it finds none). The build takes a name none of them has, and `ask --step deploy` asks nothing until this was read: a set the org has already is never changed or given to anyone. The question and its command are for the org in `org_id` alone: both read which org the alias is, and its sets again, and stop when it is another org or the name is taken. In chat, `chatemail.py` reads it itself.

Rows can be pasted as a connector returns them: a list, `{"records": [...]}` or `{"result": {"records": [...]}}`.

## Output

| File | What it is |
|---|---|
| `force-app/main/default/email/unfiled$public/<name>.email` and `.email-meta.xml` | Each template as metadata: a Lightning template (`uiType` SFX, type custom) on Form Submission, in the public unfiled folder |
| `force-app/main/default/objects/FlowToolKit__Form_Submission__c/fields/<Field>_List__c.field-meta.xml` (or `<Field>_Lines__c`), `permissionsets/<Form>_Email_Fields.permissionset-meta.xml` | Only for an answer with several choices the org has no list field for ([merge-fields.md](merge-fields.md)) |
| `force-app/main/default/flows/Form_Submission_After_Save_Notify_Staff_<the form's record>.flow-meta.xml` | A staff notification flow, active, one per form that asks for one. A form with no Id yet gives its name, for the preview only |
| `_forms/<slug>/emails/build.json` | Every template with its `record` (the same template as an EmailTemplate record, which `chatemail.py` sends from chat after its own yes), the Form Template `settings` to set per form, the flows and the warnings |
| `_forms/<slug>/emails/preview.html` | Every email with the sample values, for review; publish it as an artifact if the person wants a link |

**One staff flow for each form record, found by what it is:** `staffflow.py` makes the flow it would write for this form and compares each definition with it, step by step, never by name or description. The one that is the same but for its template, addresses and words keeps its name, so the deploy replaces it. One it cannot tell about stops the deploy question: "I could not tell whether a staff notice already exists", with what to look at.

**Only its own files are written over.** `build.json` keeps a record of what the build wrote (`files`), and a rebuild changes a file only when it still holds exactly that. A file by the same name with anything else in it (yours, another build's, or one changed by hand) stops the build before it writes anything, and a permission set takes its next name instead. Build forms that share a template together, in one command.

`--source-dir` moves the metadata (default `force-app/main/default`); `--out` moves `build.json` and `preview.html`. Each file proves that a build wrote it (`ownfile.py`). A `build.json` or preview there without the proof, one from an earlier version too, is kept: the build's own goes beside it (`build-2.json`), and the command says so.

**Why the unfiled public folder.** A Lightning template in its own folder needs a Lightning email template folder, which a metadata deploy does not reliably create: a new folder can land Hidden and the template deploy then fails with "Cannot find folder". `unfiled$public` (shown as Public Email Templates) always exists. A record made from chat goes to the same place, with `FolderId` set to the org Id.
