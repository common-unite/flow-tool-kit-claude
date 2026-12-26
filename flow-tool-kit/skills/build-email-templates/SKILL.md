---
name: build-email-templates
description: Builds the emails a Flow Tool Kit (FTK) Form Template sends (confirmation, Save Progress, resume link, invitations, staff notifications) as branded Lightning Email Templates. Use for "add a confirmation email to this form", "redo the thank-you email", "tell our staff when an application comes in" or "why didn't the confirmation send".
---

# Build Email Templates

**In claude.ai chat, this part is all you read.** No other page, script or `--help`. The rules right under it hold in chat too.

**Which org:** with more than one Salesforce connector, the one recorded for this org in `flow-tool-kit.json`, or ask which one, before anything else. Never pick one silently. Read nothing of the org before step 3 (Organization, read already: `--row org=<its file>`).

1. In one message: list this account's artifacts, once, and (Headless 360) `discover` "create an sObject record via headless" and "permission sets".
2. In one message: the canvas with the form's name, or nearly: its `project/ftk-settings.json` and `project/plan.json`, each saved as it came into `_canvas/` in your working folder; the `<Organization> brand` design system's `project/brand-kit.json`, saved as `brand-kit.json`; `describe` until one skill creates a record of any object and one names FieldPermissions: their ids are `--skills`. No canvas: add `--canvas none`. No kit: leave `--brand` out.
3. From that folder, one command with the request's words. It prints the reads and [the rest of the way](references/from-chat.md):

```bash
python3 <this skill's folder>/scripts/chatemail.py start --form "<the form's name>" --emails <confirmation,staff> --show "confirmation:<an answer they want in it>" --show "staff:<an answer, or all>" --add "staff:<a line they gave, word for word>" --staff-to <address> --brand brand-kit.json --skills record=<sor_id>,access=<sor_id> --connector "<name>"
```

Leave out what they did not say. One `--show` for each answer, in their own words, with its email before it. Other words for an email: `--subject`, `--heading`, `--body`, or `--change "confirmation:<the words now>=><the new words>"`.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Which org.** Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)). Nothing goes to production by itself.

- **Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. The script words the question; never you.
- **A yes covers only the question it answers.** In chat one question names all of it: the yes goes to `chatemail.py go` with that question's id and the person's whole message, and only a plain yes writes. In Claude Code each step is its own question in its own turn: approving the email's words is not a yes to deploy, and a yes to the deploy is not a yes to the fields.
- **A no drops what it declined,** and is a full answer. In chat, what they ask for with it is a new ask. In Claude Code it becomes a follow-up, and nothing further is asked in that reply.
- **Nothing is written past a stop.** A refused or failed change is a stop, never retried another way ([org-changes.md](../../shared/standards/org-changes.md), Changes in the org).
- **Which org answers is read before the first change,** and another org is a stop. In chat `chatemail.py go` asks for that read after the yes. In Claude Code the deploy command `ask` prints checks it first: run it whole, and use that same alias for the steps after it.
- **Only what they asked for is written.** What was left out is named in the reply, never added quietly.
- **A field's or a picture's prefix is read from the org, never assumed.** A field the org lacks stops the email.
- **The only access it gives is Read on a list field it made,** to the account it builds with, named in the question. Never to a guest, and never to a Form Submission record: what a guest needs to fill in the form is given in Setup.
- **No email goes to a real mailbox as a test,** even one the person offers, and none is sent from chat. Only this skill creates a test submission, and only for an email the person asked it to build.

## What it builds

It turns the emails form-design drew (or a short brief) into Lightning Email Templates on Form Submission: the respondent's answers in the organization's letterhead, named on the Form Template, proved with one test.

| Email | Form Template field | Sent when |
|---|---|---|
| Confirmation, one per form | Email Template Name (Confirmation), with Send Confirmation Email on | A submission is received and converted |
| Save Progress, usually one shared | Email Template Name (Saved), with Send Save Progress Email on | A respondent saves an ordinary form (never in stages mode) |
| Resume link, usually the same shared one | Email Template Name (Resume Form) | A stages-mode respondent clicks Email me a resume link |
| Start invitation (optional) | Email Template Name (Start Form) | An admin's flow creates a draft with a token |
| Staff notification (optional) | None: a small flow this skill builds | A submission for that form is received |

**Before you promise anything about delivery,** or say why one did not arrive, read [references/package-behaviour.md](references/package-behaviour.md): who receives each, what it renders against, what happens when it cannot send.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has, and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | What works |
|---|---|
| Claude Code (local or on the web) with the Salesforce CLI | Everything: the steps below |
| claude.ai chat, with a Salesforce connector | The part at the top, while the `Email templates` route is on (What chat builds, Chat's routes, [../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)): the templates, a list field with its access, the names on the Form Template. While it says `not yet`, hand over `build.json` and the template files with one line: "Not from chat yet: putting the email in your org. Its files are ready for Claude Code, or for someone in Setup." Never a test email from chat, whoever asks |
| claude.ai chat, no connector | Build and preview in code execution, then hand the person `build.json` and the template files |

Say first what stays out of chat: a staff notification's flow (handed over), the answers PDF's running user, the test. There, write nothing in the org but through `chatemail.py`.

## The questions in Claude Code

`emailbuild.py ask <build.json> --step <step> --org-alias <org-alias>` words each:

| Step | The one change asked about | Never with it |
|---|---|---|
| `deploy` | The templates (with any staff flow, list field and its access), as a source deploy | The Form Template's fields |
| `settings` | The Form Template's email fields, each named with its value | A test submission |
| `pdf-user` | The answers PDF's running user, only when Attach PDF is on | Anything else |
| `test` | One test submission, which runs the real conversion and creates a Contact named Test Recipient | Deleting anything |
| `cleanup` | Deleting that submission and that Contact, by Id | Any other record |

Every one offers **A. do it now, or B. list it as a follow-up**. On B, a no, a refusal or a failure, stop: give the lines `emailbuild.py follow-ups <build.json> --from <step> --org-alias <org-alias>` prints (the deploy command, the Form Template fields, the test). A request that says up front to change nothing in the org gets all of them as follow-ups and no question.

## Before building

1. **The project config**, `flow-tool-kit.json` ([project-config.md](../../shared/standards/project-config.md)): the org, its edition and whether the person chose a brand kit. Descriptions and names on templates and flows follow [documentation.md](../../shared/standards/documentation.md) (section 6 is Naming).
2. **The emails**: form-design's `plan.json`, or a small file of your own for a form that has no design. Words that are not written yet, and how approved ones are kept: [references/writing-the-words.md](references/writing-the-words.md).
3. **The brand**, only if the person chose one: the plan's `style` and `assets`, else the brand kit, read from its `<Organization> brand` design system artifact (`project/brand-kit.json`, [../../shared/standards/brand-kit.md](../../shared/standards/brand-kit.md)) into `_brand/<slug>/brand-kit.json`, never from the org. None is fine: the letterhead falls back to Flow Tool Kit's neutral palette, and brand-kit is never run inside this build (its own step). Images must be Public Asset Files: [references/brand-and-images.md](references/brand-and-images.md).
4. **The org context**, `org.json`: org Id, My Domain URL, the Asset Files and the Form Submission field names. Its queries, and every key of both files: [references/emails-format.md](references/emails-format.md). With no org yet, build without it to review the words (no images, merges not checked), and again once it is connected, before anything is deployed.

## The run

1. **Build and check.**

   ```bash
   python3 scripts/emailbuild.py build _forms/<slug>/plan.json [more plans] --org org.json [--catalog catalog.json] [--brand _brand/<slug>/brand-kit.json]
   ```

   It writes nothing until every check passes, and each message names its fix in the plan. A merge it refuses: [references/merge-fields.md](references/merge-fields.md). Several plans at once share templates with the same name. It leaves the metadata under `force-app/main/default/`, and `build.json` and `preview.html` beside the plan.
2. **Look at it.** Open `preview.html` and check every email: the letterhead, the merges' sample values, the button. Say any line about a picture on a website. In Claude Code also run `python3 scripts/emailbuild.py check-images _forms/<slug>/emails/build.json`. Give the person the preview.
3. **Put the templates in the org.**
   - **Claude Code:** ask (`ask --step deploy`) and end the turn. On a yes, run the command it prints, whole (it stops in any other org): `sf project deploy start` with each file of this build by name, never a folder. Never create a template another way in Claude Code: no anonymous Apex, and never as a record. Metadata keeps them in the project, for the next org after a build with its context.
   - **Chat:** [references/from-chat.md](references/from-chat.md); one template, or the form's fields, alone: [references/from-chat-parts.md](references/from-chat-parts.md). The route off: the one line above, and the files.
4. **Set the Form Template.** Its own question (`ask --step settings`), in its own turn, naming each field and its value. On a yes, write each form's `settings` from `build.json` onto its Form Template (found by `Name`, or the `id` when given): the template names, Send Confirmation Email, Send Save Progress Email, Recipients and Attach PDF.

   In Claude Code use `sf data update record --sobject FlowToolKit__Form_Template__c --record-id <Id> --values "..."`. Field names take the `FlowToolKit__` prefix. Chat writes only the fields that name a template, never a switch that turns sending on.
5. **Answers PDF, if Attach PDF is on.** The conversion needs a running user that can open the PDF page. Ask (`ask --step pdf-user`); on a yes, deploy the Platform Event Subscriber Config and have the person Suspend and Resume the trigger (package-behaviour.md, One-time org setup). Claude Code only: it is a deploy. From chat, hand over the file and the steps.
6. **Check the sender first, before any test.** Claude Code only, with the test: chat cannot read the sender. Every email here is sent from the org's Default Workflow User; a fresh org has none, or an address that is not verified, and the send is refused. Run the sender check ([references/proving.md](references/proving.md), The sender) before a test submission is created, and send nothing until it passes.
   - When it fails, that is something to set up, never a limit to report: give the exact Setup step and offer to go on once it is done ([../../shared/standards/extending-the-org.md](../../shared/standards/extending-the-org.md)).
7. **Prove it** (Claude Code only: from chat there is no test email and no test submission, whoever asks), with [references/proving.md](references/proving.md) open for the steps, the queries and every log message's fix:
   - First offer the render, which creates and sends nothing (`emailbuild.py render-apex` against a submission that already exists).
   - Then, as its own question (`ask --step test`), a test email to the fake test recipient: `emailbuild.py test-submission ... --build <build.json> --answers <answers.json> --sender sender.json` gives the values and refuses any other address, wherever it comes from. Read it back and check it with `emailbuild.py verify`.
   - Then the clean-up, asked by Id (`ask --step cleanup`).
8. **Record it.** In the plan's `decisions`, note which templates were built, for which org, and the test result. A template built for a sandbox carries that sandbox's image addresses: build again with the next org's context before deploying there.

## Done when

- `emailbuild.py build` ran clean; the person has seen the preview.
- Every template is in the org once, on Form Submission, in Public Email Templates.
- Each Form Template names its templates, and the email switches match the form's mode.
- A test email to the fake test recipient was read back from the org and `verify` passed: merges filled, images in place, the PDF attached when asked, no real mailbox among the recipients. The Conversion Log shows it. The test submission and its Contact are removed, on a yes of their own. Each follow-up they listed is in the reply with its command.
- In chat: `chatemail.py go` printed `passed`; they have every line and file it gave.
- The reply holds against [references/common-mistakes.md](references/common-mistakes.md).
