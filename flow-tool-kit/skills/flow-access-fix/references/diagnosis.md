# Diagnosis: from the message to the cause

## What the person sees, and what it means

| What the person sees | Cause | Fix |
|---|---|---|
| "You do not have the level of access necessary to perform the operation you requested" on a flow, Flow Section or page | The flow is not restricted, or no permission set the running user holds grants it | SKILL.md steps two and three, then a new session |
| "You do not have permission to run this form's save process" | The running user cannot run the save flow. Most often an active save override that their permission sets do not grant | Grant the flow that runs (the override) to that audience's set |
| "could not be updated with your current access", "do not have access to save" | A guest saved a second time (Save Progress, Stages or Autosave) with no save override active | [guest-save-and-resume.md](guest-save-and-resume.md) |
| "linked to a record you do not have access to" | A URL parameter or prefill passes a record the guest cannot read | Stop passing that record; it is not on its own a reason for the save override |
| "Save Failed" with `DUPLICATE_VALUE` on Unique Id | The person saving cannot see their own earlier submission, so the save tried to create it again. Nothing was saved and no duplicate was made | Guests: the save override. Portal users: share the submission with them |
| Save Progress fails with "An error occurred while trying to update the record", or Submit saves nothing, for a portal or staff user only | They hold only Form (Flow User), which has no Edit on Form Submission | [audiences.md](audiences.md): Edit for portal users, Form Builder Internal User for staff |
| "...this form's pre-fill template is not shared with you" | The form's default answers sit in a Pre-fill Template the guest cannot read. The form works without them | Never a sharing rule: a pre-fill source the guest may read, or no pre-fill on the guest form ([guest-sharing.md](guest-sharing.md), The pre-fill warning) |
| Nothing, or "You can't view this form", for guests | No guest rule on Form Template, or the template or the site is not active | [guest-sharing.md](guest-sharing.md) |
| A blank header or section for guests | No guest rule on Form Component for record components | [guest-sharing.md](guest-sharing.md) |
| A resume link opens a new form with a notice | The guest cannot read the saved draft: no system-mode resume copy named on that template | [guest-save-and-resume.md](guest-save-and-resume.md) |
| A picker, list or choice is empty for guests and full for staff | Record access: no guest sharing rule for those records, or no Read on the object | [guest-sharing.md](guest-sharing.md) |
| The fix is in place and it still fails | The guest session started before the fix | A new private window, or `https://<site domain>/<site path>/secur/logout.jsp` |

## The refusal without a browser

`flowaccess.py reproduce --url <form page>` asks the site what a logged-out visitor asks, and reads the answer. Nothing is submitted, no session is used, and nothing in the org changes, so it needs no yes.

| It prints | Read it as |
|---|---|
| `page stop ... sign in` | The page is not public. Flow access is not the cause: the page's access, or the site's guest access |
| `page stop ... HTTP 4xx or 5xx` | The address is wrong, or the site or page is not published or active |
| `page ok` | The page opens for a guest. The refusal, if any, comes from what the page then runs |
| `flow refused` (Aura) | That flow is the cause: steps one and two, on the flow that runs |
| `flow started` (Aura) | A guest can start that flow: its subflows, the save flow or record access are next |
| `flow not run` | Its file shows a write, an action or a subflow before its first screen, or the site is LWR: the new-session walk covers it |
| `form refused` (LWR) | A guest cannot read the form's record: [guest-sharing.md](guest-sharing.md) |

A flow that starts from a record or a form's prefill is run by the form, not by a visitor: it is read with `diagnose`, never started.

## The debug log

The last step, after the reproduction and the new-session walk. Setting a trace flag on the guest user changes the org, so it is its own question.


A flow refused for access starts and stops at once: the log shows `FLOW_CREATE_INTERVIEW_BEGIN` (or a bare `FLOW_CREATE_INTERVIEW_END` when Apex started it) and nothing from the flow's elements. When the log says nothing useful, the error code is in the page's network response, not in the log. Either way, go to the two steps; do not read object or field access first.

## The checks as queries

`python3 scripts/flowaccess.py queries --flow <Flow_Api_Name> --site <Site_Name> --object <Object>` prints all of them. In chat, send each through the Salesforce connector, or let `diagnose` run them in Claude Code. A packaged flow is named with its prefix (`FlowToolKit__Form_Submission_Upsert`); in queries, `ApiName` is the name without the prefix and `NamespacePrefix` holds the prefix.

| Check | Query | Read it as |
|---|---|---|
| The flow, and whether something overrides it | `SELECT DurableId, ApiName, NamespacePrefix, IsActive, ActiveVersionId, IsOverridable, OverriddenById FROM FlowDefinitionView WHERE ApiName = 'Form_Submission_Upsert' AND NamespacePrefix = 'FlowToolKit'` | `OverriddenById` is filled only while an override is active. Then the override is what runs: check it instead |
| Overrides that are not active yet | `SELECT ApiName, IsActive FROM FlowDefinitionView WHERE OverriddenFlowId = '<DurableId>'` | A draft override changes nothing until it is activated |
| Step one: restricted | Tooling API: `SELECT Metadata FROM Flow WHERE Id = '<ActiveVersionId>'` | `Metadata.isAdditionalPermissionRequiredToRun` must be true. No Tooling API in the connector: read the setting in Flow Builder |
| The run mode | `SELECT Status, RunInMode, ApiVersion FROM FlowVersionView WHERE DurableId = '<ActiveVersionId>'` | `DefaultMode` or a system mode |
| Step two: who grants the flow | `SELECT Parent.Name, Parent.IsOwnedByProfile, Parent.Profile.Name FROM SetupEntityAccess WHERE SetupEntityType = 'FlowDefinition' AND SetupEntityId = '<DurableId>'` | The permission sets (and profiles, as their own sets) that grant it |
| The guest user | `SELECT Name, MasterLabel, GuestUserId, Status FROM Site WHERE Name = '<Site_Name>' OR MasterLabel = '<Site_Name>'` | `Name` is also the name guest sharing rules use for the site |
| What the running user holds | `SELECT PermissionSetId, PermissionSet.Name, PermissionSet.IsOwnedByProfile, PermissionSet.PermissionsRunFlow FROM PermissionSetAssignment WHERE AssigneeId = '<user Id>'` | Includes the profile's own set. Step two passes when one of these grants the flow |
| Sharing model | `SELECT QualifiedApiName, InternalSharingModel, ExternalSharingModel FROM EntityDefinition WHERE QualifiedApiName IN ('Campaign')` | External Private: portal users need sharing. Guests always need a guest rule, whatever this says |
| Object and field read | `ObjectPermissions` and `FieldPermissions` where `ParentId` is in the user's sets | Read on the object and every field the flow uses. The parts of an address or a name have no permission of their own: `Contact.MailingStreet` is opened by `Contact.MailingAddress`, a custom `Home__Street__s` by `Home__c`, and `FirstName` by nothing (everyone who reads the object reads the name) |

Guest sharing rules are metadata and no SOQL reaches them: retrieve `SharingRules:<Object>` in Claude Code, or read Setup, Sharing Settings, the object's Sharing Rules list, in chat.

A grant inside a permission set group: check the group's component sets; the assignment lists the group.

## Looking further, in order

1. **Subflows.** `flowaccess.py inspect <flow file>` lists every subflow. Each needs both steps for the same audience; a missing one fails with the same message, from inside the parent.
2. **Apex actions.** `inspect` lists each Apex action. A custom invocable needs Apex Class Access in the audience's set (`grant --apex <Class>`). Flow Tool Kit's packaged actions come with Form (Flow User).
3. **Object and field access.** Read on every object the flow reads and every field it shows or filters on; Create on what it creates. Guests can never hold Edit or Delete on an object.
4. **Record access.** Guests: [guest-sharing.md](guest-sharing.md). Portal users: the object's external sharing model, then sharing sets and sharing rules. Staff: the internal model and their role.
5. **The flow's own logic.** Only now read the flow's elements and its fault paths.

Report each finding with its consequence first: "guests cannot run Workshop Picker: it is not restricted", not the other way round.

## The reproduction

SKILL.md, section 4. `python3 scripts/flowaccess.py reproduce --url "<form page>"` makes the request a logged-out visitor's browser makes. It opens the page with no session, reports a sign-in redirect, an HTTP error or the access message, reads the form's record as the guest on an LWR site, and on an Aura site starts the named screen flow as the guest, only when its file shows nothing written before its first screen. It submits nothing. Only on a site of the person's own org. `curl -sL <form page>` reads the same page by hand.

## Looking further

SKILL.md, section 5. Both steps are in place and the error stays. Check, in this order:

1. **Subflows** the flow calls: each needs both steps for the same audience (`flowaccess.py inspect` lists them).
2. **Apex actions**: a custom invocable needs Apex Class Access in the same set. Packaged actions come with Form (Flow User).
3. **Object and field access** on everything the flow reads, creates and receives as input.
4. **Record access**: the rows themselves. Guests: section 6. Portal users: the external sharing model, sharing sets and sharing rules.

## The two steps as metadata

SKILL.md, sections 2 and 3, in full.

### Step one: the flow requires permission to run

The flow file must contain, at the top level between `<interviewLabel>` and `<label>`:

```xml
    <isAdditionalPermissionRequiredToRun>true</isAdditionalPermissionRequiredToRun>
```

In Flow Builder it is the advanced setting "Override default behavior and restrict access to enabled profiles or permission sets". Every flow a guest or portal user runs needs it, and so does every subflow it calls. `flowaccess.py restrict <file> --write` sets it; retrieve the flow from the org first, so the fix lands on the version that runs. Saving the flow makes a new version: activate it.

### Step two: the running user's permission set grants it

The permission set must contain:

```xml
    <flowAccesses>
        <enabled>true</enabled>
        <flow>Flow_Api_Name</flow>
    </flowAccesses>
```

Use the org's own permission set for that audience ([references/audiences.md](audiences.md)). The package's permission sets grant only the package's own flows, and you cannot add yours to them. For guests, the set is **Form Flow (Guest User)** (`Form_Flow_Guest_User`): the Flow Tool Kit installer may already have created it; if not, create it with that name, and assign it to the guest user beside Form (Flow User).

- **Claude Code:** retrieve the set, `flowaccess.py grant <permset file> --flow <Flow_Api_Name> --write` (add `--apex <Class>` for an Apex action the flow calls), deploy the set. Never deploy a permission set file you did not retrieve first: write into the org's current copy.
- **Chat with a Salesforce connector:** the grant, after its own yes, below.

## Which flow

SKILL.md, section 1, item 2.

2. **The flow.** A Flow Section: the section's Flow API Name. A flow on a page: the flow component's API name, or `flowDevName` in the failing request. "You do not have permission to run this form's save process": the save flow, `(Form) Upsert | Overridable`. A form that fails as it opens: the template's Prefill Flow. Then the flow that **really runs**: an active override replaces a packaged flow for everyone, so check the override, not the packaged flow.

On an Aura site the reproduction also takes the flow and its retrieved file:

```bash
python3 scripts/flowaccess.py reproduce --url "<form page>" --flow <Flow_Api_Name> --flow-file <retrieved flow file>   # Aura sites
```

## The new session

SKILL.md, section 4.

A guest session keeps the access it started with: a grant or an activation never reaches a page that is already open, and the save keeps failing. Test in a new private window, or sign the guest out at `https://<site domain>/<site path>/secur/logout.jsp` and load the form again. Test as the real audience: a guest in a private window, a portal member, a staff user. An admin's test proves nothing about anyone else. In Claude Code, do the guest walk with a headless browser; otherwise give the person the steps.
