---
name: new-record-page-form
description: Puts a simple form or record display on a Lightning record page or an Experience Cloud page with Flow Tool Kit's own form component, with no Flow, code or Dynamic Forms (a Contact Us form that creates a Case, a mailing-list signup that creates a Lead, account details on a site page). Use for "put the Volunteer Profile form on the Contact page" or "add a contact form to the site".
---

# New Record Page Form

Flow Tool Kit's form component goes straight onto a Lightning record page or an Experience Cloud page and is set up there, on the page: pick a Form Component built in Form Builder, tick a few settings, and the page shows the form in SLDS, loads the record, validates and saves it. No page layout, no Dynamic Forms, no Flow, no custom Lightning web component. With it a partner can build a complete custom experience, in Salesforce and on a site, out of forms admins keep editing in Form Builder.

This skill is the pattern guide for that: when to reach for it, which of the two package components fits, how to place and set it up (by hand, or as metadata in Claude Code), the access each audience needs, and the check. Writing a component of your own is the fallback, for the two things the page settings cannot do.

**Called by** Flow Tool Kit (Sites)' design-to-blocks and build-site-pages, when a site section needs a simple form or a record display; build-form-component, when a component it built should show on a page; ftk-start, for "put this form on the page". Also directly. **Reads** the project's `flow-tool-kit.json` and the Form Component (or its JSON). **Hands off** guest access to flow-access-fix and sf-guest-audit, building the form itself to build-form-component, site pages to Flow Tool Kit (Sites)' build-site-pages, and custom section components to build-custom-lwc (load each with the Skill tool, `flow-tool-kit:flow-access-fix`, `flow-tool-kit:sf-guest-audit`, `flow-tool-kit:build-form-component`, `flow-tool-kit-sites:build-site-pages`, `flow-tool-kit:build-custom-lwc`; in chat, read its SKILL.md).

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([../../shared/standards/org-changes.md](../../shared/standards/org-changes.md), Changes in the org).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## When to use it

- **A simple site form with no complex process:** a Contact Us form that creates a Case, a mailing-list signup that creates a Lead. One form, one record, a confirmation message or a page to go to. A guest form still needs guest access set up and checked: **flow-access-fix** for the object, field and Create access, then **sf-guest-audit** for what the guest user can reach across the site.
- **A record shown on a site page:** Account details on the Account's site page, a Campaign's details on an event page, a signed-in member's own Account (through the `User.Contact.AccountId` path). Read Only, or editable for members who may edit.
- **A custom record-page experience inside Salesforce:** several forms on one Lightning record page, each a slice of the record (a Contact's volunteer profile, its emergency contact, its program details), laid out as the team wants rather than as one page layout, with the related record edited through Edit Related Record.

Not this: a multi-page process with stages, a submission record or a confirmation email is a **Form Template**. Logic that must run on save (create related records, call out) is a Form Template or a Flow, not a page form.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

| Runtime | What works |
|---|---|
| Claude Code, local or on the web, with the Salesforce CLI | Everything: write the FlexiPage or site page that places the component, deploy it, set up access and check it as each audience. Site pages go through Flow Tool Kit (Sites)' build-site-pages |
| claude.ai chat, with or without a Salesforce connector | The plan and the click-by-click setup in Lightning App Builder or Experience Builder, the settings to tick, the access list. A connector that runs queries can find the Form Component's name. Placing it as metadata and deploying needs Claude Code, which the person hears in one line |

## Step 1: Pick the component

| Page | Component |
|---|---|
| A Lightning record page | **Form (Component)** (`FlowToolKit:lightningRecordForm`) |
| A Lightning app or Home page | **Form (Component)**, with Form Object Api Name set |
| An Experience Cloud page, with a record or without | **Form (Dynamic Component)** (`FlowToolKit:lightningRecordFormDynamicDisplay`): the object picked in its panel, a confirmation or a page to go to after a save, a button or modal display, a visibility rule. Form (Component) also works on a site, and suits a page that needs Prefill Values |

Every setting each one takes, with what it does, is in [references/package-contract.md](references/package-contract.md).

## Step 2: Have the form

The form is a Form Component in the org, built in Form Builder (or by build-form-component, which imports it). Get its name: a record component is named by its version, `<Name>_v0` (under its plain name it renders nothing); a metadata component by its plain name. With a connector that runs queries: `SELECT FlowToolKit__QualifiedApiName__c, FlowToolKit__Form_Object__c FROM FlowToolKit__Form_Component__c`. Read the audiences from the project config ([project-config](../../shared/standards/project-config.md)): internal staff, portal members, site guests.

On the free edition, a form loaded by name works only on Account, Contact, Lead, Case, Campaign, Campaign Member and the package's own objects. All the examples above fit.

## Step 3: Set it up for the job

| Job | Settings |
|---|---|
| Contact Us creating a Case (site page, no record) | Form (Dynamic Component): object Case, the form by name, Record Id blank, a Confirmation Message, or Auto Navigate to a thank-you page. Hide Success Messages if the confirmation says it all |
| Mailing-list signup creating a Lead | The same, object Lead. Form (Component) with Prefill Values (`{"LeadSource": "Web"}`) stamps a value the visitor does not type |
| Account or Campaign details on a site page | On the object's record page, Record Id `{!recordId}` (LWR: `{!Route.recordId}` also works); Read Only on, or left off for members who may edit |
| A member's own Account on any page | Form (Component), Lookup Field API Name `User.Contact.AccountId`, a form built on Account |
| A slice of the record on a Lightning record page | Form (Component), the form by name, the access check left on (the default). Edit Related Record with a Lookup Field API Name to edit the parent (the Account from a Contact page) |

The Save button shows unless Hide Save Button is on (Enable Save Actions off on the Dynamic Component). Leave the **access check** on: people who may only read the record see it read only instead of an editable form whose saves fail.

## Step 4: Place it

**By hand.** Lightning: a record of the object, the gear, **Edit Page**, drag **Form (Component)** from the Custom - Managed list, set its settings, **Save**, **Activate** if the page is not yet in use. Site: Experience Builder, the page, drag **Form (Dynamic Component)** on, **Configure Flow Properties**, **Publish**. Click by click: [references/deploy-and-check.md](references/deploy-and-check.md) and [references/experience-cloud.md](references/experience-cloud.md).

**As metadata (Claude Code).** The placement then lives in the project's source and deploys to every org:

- **Lightning record page:** retrieve the object's FlexiPage, add a `componentInstance` with `<componentName>FlowToolKit:lightningRecordForm</componentName>` and one `componentInstanceProperties` per setting, deploy. The snippet is in [references/deploy-and-check.md](references/deploy-and-check.md). Activation stays in App Builder unless the app's metadata already assigns the page.
- **Site page:** an item in Flow Tool Kit (Sites)' build-site-pages `page.json`, which writes the view, deploys, publishes and checks it logged out:

  ```json
  {"kind": "component", "definition": "FlowToolKit:lightningRecordFormDynamicDisplay",
   "attributes": {"properties": {"object": "Case", "formSelectionMode": "component", "formQualifiedApiName": "Contact_Us_v0",
                                 "displayType": "component", "confirmationMessage": "<p>Thanks. We will reply within two business days.</p>"}}}
  ```

  On a page built as the object's record page, build-site-pages binds the Record Id to the page record. For a form kept in the site's source with no Form Component record in the org, use `"formSelectionMode": "custom"` with the form's JSON in `formJsonConfig`.

Retrieve whatever the deploy would overwrite first, so a change someone made in the org is not lost.

## Step 5: Access, for every audience

| Need | Granted by |
|---|---|
| The package's Apex | **Form Builder Internal User** (or Manager, or Admin) for staff; **Form (Flow User)** for portal members and guests |
| The object and fields | Read on the object and every field the form shows; Edit on fields people change; Create on the object for a form that creates records. In the org's own permission sets, per audience; a guest's in a permission set for the site's guest user |
| The record | Sharing: the org's model for staff, a sharing set or sharing rule for portal members, a read-only guest sharing rule for a record a guest views |

Ask which permission sets get the grants. A guest form: **flow-access-fix** sets up and checks the guest's Create, field access and sharing end to end, and **sf-guest-audit** then reviews everything the guest user can reach. Records a guest creates are owned by the site's default guest record owner (the site's Preferences in Experience Builder administration). A guest can create a record but never edit one: with a record, a guest always sees it read only.

## Step 6: Check it

As each audience, never only as yourself and never in Builder's preview:

1. **The page:** the form renders, styled like the org's other Flow Tool Kit forms, with its Save button (unless hidden).
2. **Saving, never unasked.** The default is to fill the form in and stop before Save or Submit, and to offer that first: a save changes a real record, and a create form makes one and sets off whatever the org runs on it (flows, assignment rules, emails to staff). Saving or submitting needs the person's yes for that form, in the org it names and, on an edit form, on the record they chose. Then obviously fake data only: text starts `BT_` wherever it can (`BT_Save Check`), and the one email address is `ftk.test.recipient@example.org`, where no one receives mail. Save, reload and see the value; on a create form see the confirmation (or the page it goes to) and find the new record (`sf data query`). Clean up afterwards: put the old value back, name every record the check made, and delete one only on the person's own yes for it. Without the yes, give the person these steps to do themselves and report saving as not checked.
3. **A rule:** a required field left blank or a validation rule broken: nothing saves and the message shows.
4. **Read only:** as a user who may read but not edit the record, the form is read only.
5. **A site:** published, then loaded as a member and, for a public page, as a guest in a fresh private window. On LWR, **FlowToolKit LWR Support** must be in the Theme Footer and the site published after every change and every Flow Tool Kit upgrade, or the form fails to load.

## Fallback: a small wrapper component

Write a component of your own only when the page settings cannot do the job. Two things qualify:

- **Autosave.** Saving each change as it is made, with no Save button, is a property of the record form that neither page component exposes. Do not offer it unprompted: it is rarely wanted on a record page. It fits a profile-style form edited in place, one field at a time (a phone number, a note), and not a form whose fields should change together, since each valid change saves at once.
- **A form kept in source on a Lightning record page.** Form (Component) on a Lightning page takes only a Form Component's name, so the form has to exist as a record in every org. A wrapper with the form baked in deploys with the code and needs no Form Component record. (On a site page, Form (Dynamic Component)'s custom JSON already does this, so no wrapper is needed there.)

`scripts/record_page_form.py` writes the wrapper (`inspect`, then `write`), with its Jest test; `--autosave` turns on autosave and hides the Save button together. Before writing one, read [references/wrapper.md](references/wrapper.md): the five steps, from the JSON as the org saved it (never retyped) to the deploy. A finished wrapper is in [assets/volunteer-profile/](assets/volunteer-profile/README.md).

## Report

Which component, where it was placed (by hand or as metadata, and the file), the form, the settings ticked, the access granted per audience and what the admin still has to do (assign permission sets, publish the site), the checks you saw pass, and anything left to check. For a wrapper: its files, `c:<name>`, baked or by name, Save button or autosave, and why the page component could not do it.

## Common mistakes

Before reporting the form placed, check it against [references/common-mistakes.md](references/common-mistakes.md).
