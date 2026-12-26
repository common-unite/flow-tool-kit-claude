---
name: build-template
description: Builds a Flow Tool Kit form design (plan.json) into a draft Form Template in a Salesforce org, or rebuilds it when the plan changes. Use once a form design is approved.
---

# Build Template

**Not a front door.** When ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first.

Turns `plan.json` into a draft Form Template someone can click through: the template, its pages and sections, every field and rule, the header and logo, and the form-type settings (stages, Save Progress, review screen, answers PDF).

It builds **records**, not metadata, so a rebuild during a review takes seconds. Each component is built in the **shape** the plan names ([component-shapes.md](../../shared/standards/component-shapes.md)): JSON on its section, a record component through the package's import, or a metadata component that build-form-component deploys and the build then binds by name.

Anything it cannot build exactly stops the build with a list of what to fix in the plan; it never guesses and never leaves a rule for someone to finish in Form Builder.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)). Nothing goes to production by itself.

**The yes**

- **Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question.
- **The build's own question is printed, never written by you.** The script prints it with its id: ask it as printed. The yes goes back with that id and the person's whole answer, as they typed it. **Only a plain yes writes.** A plan, an org or a form that changed since is asked again.
- **One yes for the new fields:** the fields, their permission set and who gets it are one list. That one yes covers all three; without it nothing is created. A choice in a global value set is never in that list and never covered by its yes: it is asked alone, in Claude Code only.
- **A no drops what it declined.** Nothing of it is written or asked again, and what they ask for beside the no is an ask of its own. A no to the build ends it.
- **Which org answers is read before the first write.** In chat each file's first change waits for the read `chatbuild.py next` gives, and another org stops everything. In Claude Code the question's id holds the org it was asked about, so its yes writes in no other.

**A stop**

- **Nothing is written past a stop.** A refused or failed change is a stop, never retried another way; another route needs its own explicit yes that names it, and a vague go-ahead is not one ([org-changes.md](../../shared/standards/org-changes.md), Changes in the org). A write with no answer may have been saved: read the org before building again.
- **A template is never patched by hand.** Correct the plan and run the build again. **A change to a form that is there is a rebuild, one setting included:** never a write of your own.

**What is never written**

- **Suggested additions are not built without a yes to them.** The script leaves out what has no answer and its question names it: record nothing, ask nothing. Never record an answer the person did not give: `draw_plan.py` refuses one without `--their-words`.
- **No question asks for a card's or a bank account's details**, whatever the plan or the person says: the script stops the build. Take the question out of the plan; never reword it to pass.
- **Guests never get access to a Form Submission record**, a Pre-fill Template included, also when asked: anyone on the internet could read it. What a guest does need is in [references/after-the-build.md](references/after-the-build.md).
- **A prefix is read from the org, never assumed or typed from memory:** the package's, the org's own namespace, an Asset File's.
- **Only `newfields.py` writes a field or its permission set**, in every skill. Never write a `.field-meta.xml` or a permission set by hand, in a heredoc or with a script of your own, for one more field included: add the field to the plan and run `newfields.py` again.
- **No test submission and no email to prove a build.** Creating a test submission, or sending an email, is never part of a build: only build-email-templates proves an email, when the person asked for one, and it asks first.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | What to do |
|---|---|
| claude.ai chat with a Salesforce connector | Read [references/chat-build.md](references/chat-build.md): the whole build in order, from the dry run to the reply. A form that is built already: [references/chat-changes.md](references/chat-changes.md). It builds the whole draft as records, and deletes nothing |
| Claude Code (local or on the web) with the Salesforce CLI | The steps below: the records, the record components, the brand styles, new fields, the PDF running user, and the checks |
| No org connected | The dry run of step 5: every record and component the build would write, to review or build later |

**In chat, the steps below are only for a case chat-build.md sends to,** or for a stop about the plan's own words, a name, a picture or a Repeater (step 2's page). Two things hold there from the start:

- **No template is created while a field it needs has no home.** Nothing is written and no short draft is offered: the build stops and asks, in one question, where each answer goes.
- **On a new form, one question covers the new fields, the access to them and the form.** Chat's own fields asked for by themselves, their permission set and who gets it are three yeses, never one ([references/chat-fields.md](references/chat-fields.md)).

## Steps in Claude Code

1. **The mode**, metadata or records: [references/build-modes.md](references/build-modes.md).
2. **What has to be ready** (the plan, the project config, Form Labels, pictures, the specialist checks, the name family, the words the package would fill in): [references/before-you-build.md](references/before-you-build.md), before the first build in a conversation and again at any step that stops. The plan is form-design's, drawn and reviewed. Its format is [plan-format.md](../../shared/standards/plan-format.md); the keys this skill reads, and the few it adds, are in [references/plan-keys.md](references/plan-keys.md).
3. **New fields**, in both modes, before the build: [references/new-fields.md](references/new-fields.md). **Every skill's new-field ask is made here, once.** It is asked from the finished plan: when this skill loads because another one reached new fields first, start at this step. `python3 scripts/newfields.py _forms/<slug>/plan.json --list` prints the one question. A field that may already mean the same is ruled out first ([the standard](../../shared/standards/extending-the-org.md)).
4. **Where a brand goes**, before a build that carries one: ask "this form only" (recommended) or "org-wide". Only an answer that says org-wide adds `--brand-org-wide` ([references/headers-and-brand.md](references/headers-and-brand.md)).
5. **Run it.** What a run writes, keeps and asks: [references/the-run.md](references/the-run.md), before the first build.

   ```bash
   python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --dry-run   # see every record first
   python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias>             # writes nothing: prints the question, exits 4
   python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --asked <id> --words "<their answer>"   # on a yes to it
   ```

   - **Without `--asked` it exits 4 (asked: not a failure, nothing to fix, retry or work around)** and prints `ask`: the org, the form, its pages, the styles it saves, and on a rebuild what that changes, and what it empties and what stays.
   - **What the canvas showed is what is built:** a change the build needs goes in the design and is drawn before the question, never made after the yes to the canvas.
   - **Give the command a 10 minute timeout:** a real build ends with the check of step 6.
6. **Check it.** The build opens the form signed out, walks every page and rule, and compares what draws with the plan ([references/rendered-check.md](references/rendered-check.md), before the first build). **Open the reply with the report's `result` line, every time**, beside the round trip's count, and name every problem and everything not verified.
   - **Passed** is the only result called done.
   - **Failed** (the command exits 1): the records are written and the form is wrong. Fix what it names and rebuild. Never call that draft built.
   - **Not verified:** say so first, then the report's `before_you_share_it` steps ("Check it in Preview Form before you share it: ...").
7. **Save what was made in the org's component library**, when it has one, with no question and no read of the org: ftk-design-system's `org_components.py add-built` (its `references/org-components.md`, What a build creates; the command is in [references/the-run.md](references/the-run.md), Then the component library).
8. **Hand over** the report's `setup` and `handoffs`, in order: [references/after-the-build.md](references/after-the-build.md).

## A case with its own page

| When | Read |
|---|---|
| What a plan's choice becomes: a component's decision, choices, an address, long wording, the texts a respondent gets | [references/what-it-builds.md](references/what-it-builds.md) |
| A component built, extended or updated as a record | [references/record-components.md](references/record-components.md) |
| The form shows something the plan does not explain | [references/package-behavior.md](references/package-behavior.md) |

## Done when

- The rendered check passed, `python3 scripts/roundtrip.py _forms/<slug>/plan.json --org <org-alias>` prints `0 mismatches`, every rule was walked both ways, and every page was looked at in Preview Form at desktop and phone width ([references/the-run.md](references/the-run.md), The three checks after it). In chat: `chatbuild.py words` said so, with its "Not verified" line.
- Each question a draft leaves out (`missing_questions`) is named in the reply, and that draft is never called complete.
- The reply holds against [references/common-mistakes.md](references/common-mistakes.md). One of its rows is a route: "switch out the header" or "add a page title and numbering here" is never typed into a page. Form-design's `planrules.header_edits` changes the plan, the canvas is drawn again, then rebuild.
