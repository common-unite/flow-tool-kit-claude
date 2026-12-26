# Proving the emails work

A template is done when a test email has been sent and read back from the org with every merge filled in. A deployed template with no test proves nothing: the commonest failures (no Contact 1, an unverified sender, sandbox deliverability, a stale developer name on the Form Template) only show when something sends.

Nothing here is chained. The deploy, the Form Template's fields, the test submission and the clean-up are four changes in the org: **four questions, each in its own turn** (`emailbuild.py ask`, SKILL.md). Announcing a change is not asking for it. Rendering, querying and `verify` read only, and need no yes.

**Contents**

- 1. Before sending: the org is ready
- 2. Send a test
- 3. Read it back
- 4. Clean up
- Conversion Log messages and their fixes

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
- In a sandbox, Deliverability is All Email (Setup, Deliverability, Access to Send Email).

**The sender, always, before any test submission is created.** The emails are sent from the Default Workflow User, and no query reads that setting, so it is asked once and recorded:

1. Ask the person to open **Setup, Process Automation Settings** and say which user **Default Workflow User** names. Blank: choose an active user with an address people should see as the sender, and save. Record the answer in the plan's `decisions`.
2. Read that user and whether the address is verified, in Claude Code or through the connector (both only read):

   ```sql
   SELECT Id, Username, Name, Email, IsActive FROM User WHERE Username = '<username>'
   SELECT UserId, HasUserVerifiedEmailAddress FROM TwoFactorMethodsInfo WHERE UserId = '<that Id>'
   ```

   A refused second query means the signed-in user may not read it: the person reads the **Verified** mark beside Email on the user's page in Setup, Users, and that answer is recorded as `"verified_seen_by_person": true`.
3. Save both as `sender.json`, `{"users": [...], "verified": [...]}`. `test-submission` reads it and gives no values until the sender is active and verified, and says what to do.
4. Not verified: on that user's page in Setup, Users, **Verify** beside Email sends a link, which the mailbox's owner must click. Nobody else can finish it. Until then no test is sent: go on with everything else, and say that the test is waiting on this one step.

**A render with no email (Claude Code), offered first.** It proves the merges and writes nothing, so it comes before any question about a test submission: "I can render it against an existing submission first; nothing is created or sent." Render a template against an existing submission that has a Contact 1. Nothing is sent:

```bash
python3 scripts/emailbuild.py render-apex Volunteer_Application_Confirmation <Form Submission Id> > render.apex
sf apex run --file render.apex --target-org <org-alias>
```

The debug lines show the merged subject and HTML. Any `{{{` left, or an error, is a merge problem to fix in the plan.

## 2. Send a test

**The test recipient is always fake.** Every test record this skill creates uses one address, `ftk.test.recipient@example.org`, and the name Test Recipient. `example.org` is reserved for examples: no one receives mail there, so a test can never land in a real inbox.

Never put a real mailbox on a test record: not the person's own address, not the signed-in admin's, not a client's, not one found in the org, and not one the person offers. When no address was given, that is not a reason to pick one: the fake address is the answer. `verify` fails a test whose email went anywhere else, another `example.org` address included.

**The script refuses, not only this page.** `ask --step test` and `test-submission` stop with REFUSED and the plain reason, before anything is created, when any other address could receive the test: passed as an argument (`--recipient`), in an answer (`--answers`, or an answer pointing at a Contact or Lead in the org), in the plan, in `flow-tool-kit.json`, in an environment variable, or in the form's own staff notification, which a test submission sets off.

On a refusal, report the reason, list the test as a follow-up (the person submits the form themselves), and stop: never remove or change who gets the live email to make the test pass. A staff notification the org already has and this build does not show is yours to look for first: `SELECT ApiName, Label, IsActive FROM FlowDefinitionView WHERE ApiName LIKE 'Form_Submission_After_Save_Notify_Staff%' AND IsActive = true`. An active one for this form is a refusal too.

**The confirmation.** Ask, in its own message, and end the turn:

```bash
python3 scripts/emailbuild.py ask _forms/<slug>/emails/build.json --step test --org-alias <org-alias>
```

The question says that the test starts the real conversion and creates a Contact named Test Recipient and the records the form creates. On B or no, list it as a follow-up and stop: nothing is created, and the email counts as built, not proven. Only on a yes to this question:

```bash
python3 scripts/emailbuild.py test-submission "Volunteer Application" --id <Form Template Id> \
  --build _forms/<slug>/emails/build.json --answers _forms/<slug>/emails/test-answers.json --sender sender.json
```

It prints the values to create the Form Submission with: the Form Template, Contact 1 first name, last name and the fake email, and Status Submitted. The form's required answers, all invented, go in the `--answers` file, so every one is checked and printed with the rest; add only a Submission Date of now.

Create the record with exactly these values; never type an address. Creating the record with Status Submitted starts the real conversion, so it creates the same Contact and records a respondent would. The test runs in Claude Code only: `sf data create record`. From chat there is none, whoever asks: say what was not checked and how the person can see the email themselves.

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

It fails on an unmerged field, a missing image, expected text that is absent, a missing PDF with `--attachment`, any Conversion Log error, and, on any row passed, a recipient that is not the fake address, with the fix.

The read-back proves the content, the merges and that the org sent it. It does not prove delivery to an inbox or how a mail client draws the email, and this skill never tests that. Say so, and say how the person can see it for themselves: they open the form in Preview or on the site and submit it with their own address. That is their submission, not a test record of this skill.

## 4. Clean up

Read both Ids back from the org (the submission, and the Contact in its `FlowToolKit__Contact_1__c`), check the Contact is named Test Recipient and was created by this test, then ask, on its own:

```bash
python3 scripts/emailbuild.py ask _forms/<slug>/emails/build.json --step cleanup --org-alias <org-alias> \
  --submission <Form Submission Id> --contact <Contact Id>
```

On a yes, delete those two records and read back that they are gone. Anything else the conversion created is listed with its Id and asked about the same way. A Contact the test matched rather than created is never deleted. On B or no, the follow-up names both Ids.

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
