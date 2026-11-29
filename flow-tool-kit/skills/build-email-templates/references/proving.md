# Proving the emails work

A template is done when a test email has been sent and read back from the org with every merge filled in. A deployed template with no test proves nothing: the commonest failures (no Contact 1, an unverified sender, sandbox deliverability, a stale developer name on the Form Template) only show when something sends.

## 1. Before sending: the org is ready

```sql
SELECT Name, FlowToolKit__Send_Confirmation__c, FlowToolKit__Email_Template_Name_Confirmation__c,
       FlowToolKit__Email_Template_Name_Saved__c, FlowToolKit__Email_Template_Name_Resume_Form__c,
       FlowToolKit__Send_Save_Progress_Email__c, FlowToolKit__Stages_Mode__c, FlowToolKit__Web_Form_URL__c,
       FlowToolKit__Conversion_Type__c
FROM FlowToolKit__Form_Template__c WHERE Name = 'Volunteer Application'
```

- Each Email Template Name field holds exactly the developer name the build wrote.
- Save Progress or resume emails: Web Form URL is not blank (set it with Open Web Form or Change Web Form Address, or the org's Default Web Form URL).
- Conversion Type is not Bypass, or no confirmation will send.
- `SELECT Id, DeveloperName, LastModifiedDate FROM EmailTemplate WHERE DeveloperName = 'Volunteer_Application_Confirmation'` returns one row.
- In a sandbox, Deliverability is All Email; the Default Workflow User's address is verified (references/package-behaviour.md).

**A render with no email (Claude Code).** Before any test submission, render a template against an existing submission that has a Contact 1. Nothing is sent:

```bash
python3 scripts/emailbuild.py render-apex Volunteer_Application_Confirmation <Form Submission Id> > render.apex
sf apex run --file render.apex --target-org <org-alias>
```

The debug lines show the merged subject and HTML. Any `{{{` left, or an error, is a merge problem to fix in the plan.

## 2. Send a test

**The test recipient is always fake.** Every test record this skill creates uses one address, `ftk.test.recipient@example.org`, and the name Test Recipient. `example.org` is reserved for examples: no one receives mail there, so a test can never land in a real inbox. Never put a real mailbox on a test record: not the person's own address, not the signed-in admin's, not a client's, not one found in the org, and not one the person offers. When no address was given, that is not a reason to pick one: the fake address is the answer. `verify` fails a test whose email went anywhere else.

**The confirmation.** Say first what the test creates (a Form Submission, and through the conversion a Contact named Test Recipient), then:

```bash
python3 scripts/emailbuild.py test-submission "Volunteer Application" --id <Form Template Id>
```

It prints the values to create the Form Submission with: the Form Template, Contact 1 first name, last name and the fake email, and Status Submitted. Add a Submission Date of now and the form's required answers, all invented. Take the address from this output; never type one. Creating the record with Status Submitted starts the real conversion, so it creates the same Contact and records a respondent would: remove the submission and the Contact once the email is read back. In Claude Code use `sf data create record`; in chat, the connector's create-record tool.

The conversion runs in the background; allow a minute before reading back.

**Save Progress and stages resume.** These send only when a respondent saves or clicks the button, so they are tested through the form, with invented answers and the same fake address. The branded Save Progress email needs a Contact 1 on the draft (a portal user, or a form that prefills Contact 1); anyone else gets the package's built-in email by design.

## 3. Read it back

```sql
SELECT Id, FlowToolKit__Status__c, FlowToolKit__Contact_1__c, FlowToolKit__Lead_1__c,
       FlowToolKit__Internal_Confirmation_Last_Sent__c, FlowToolKit__Conversion_Status__c
FROM FlowToolKit__Form_Submission__c WHERE Id = '<Form Submission Id>'

SELECT FlowToolKit__Status__c, FlowToolKit__Log_Message__c, CreatedDate
FROM FlowToolKit__Form_Submission_Conversion_Log__c
WHERE FlowToolKit__Form_Submission__c = '<Form Submission Id>' ORDER BY CreatedDate

SELECT Subject, ToAddress, CcAddress, BccAddress, Status, HasAttachment, HtmlBody, CreatedDate
FROM EmailMessage WHERE RelatedToId = '<Form Submission Id>' ORDER BY CreatedDate DESC
```

A confirmation to a Contact is linked to the submission. To a Lead it is not: find it by `ToAddress` and today's date instead. Save the rows to files and check them:

```bash
python3 scripts/emailbuild.py verify _forms/<slug>/emails/build.json --template Volunteer_Application_Confirmation \
  --emails emails.json --logs logs.json --expect "Jordan" --expect "Saturday mornings"
```

It fails on an unmerged field, a missing image, expected text that is absent, a missing PDF with `--attachment`, any Conversion Log error, and a recipient that is not a reserved example address, with the fix.

The read-back proves the content, the merges and that the org sent it. It does not prove delivery to an inbox or how a mail client draws the email, and this skill never tests that. Say so, and say how the person can see it for themselves: they open the form in Preview or on the site and submit it with their own address. That is their submission, not a test record of this skill.

## Conversion Log messages and their fixes

| Message | Cause | Fix |
|---|---|---|
| Confirmation Email Sent Successfully | Sent | Nothing |
| Email Template not found (<name>) | No template by that developer name on Form Submission | Deploy it; match the Form Template field to the developer name exactly |
| No primary contact or lead assigned | The conversion set no Contact 1 or Lead 1 | Check the form collects Contact 1 name and email and the conversion creates the Contact or Lead |
| Email Template Render Failed: ... | A merge field is wrong or unreadable | Build again with the org's field list; the message names the field |
| Send Email Message Failed | The send was refused | Deliverability, the Default Workflow User's verified address, or the daily email limit |
| Save Progress email didn't send | No web form address, no recipient, or a refused send | The row's detail says which |
| The confirmation email was sent without the PDF ... | The conversion runs as Automated Process | Set the running user (references/package-behaviour.md), then send again |
| Staff notification not sent | The staff flow could not render or send | The row's detail says which |

To send a confirmation again for the same submission, clear its Confirmation Last Sent and Reprocess it.
