---
name: build-template
description: Builds form-design's plan.json into a draft Form Template in a Salesforce org, or rebuilds it when the plan changes. Use once a form design is approved.
---

# Build Template

**Not a front door.** When ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first.

Turns `plan.json` into a draft Form Template someone can click through: the template, its pages and sections, every field and rule, the header and logo, and the form-type settings (stages, Save Progress, review screen, answers PDF). It builds **records**, not metadata, so a rebuild during a review takes seconds. Each component is built in the **shape** the plan names ([component-shapes.md](../../shared/standards/component-shapes.md)): JSON on its section, a record component through the package's import, or a metadata component that build-form-component deploys and the build then binds by name.

Anything it cannot build exactly stops the build with a list of what to fix in the plan; it never guesses and never leaves a rule for someone to finish in Form Builder.

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way; another route needs its own explicit yes that names it, and a vague go-ahead is not one ([asking.md](../../shared/standards/asking.md), Changes in the org).

**No test submission and no email to prove a build.** Creating a test submission, or sending an email, is never part of a build: only build-email-templates proves an email, when the person asked for one, and it asks first.

## Build modes

To pick metadata or records mode, read [references/build-modes.md](references/build-modes.md) before a build.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([asking.md](../../shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

| Surface | What it does |
|---|---|
| Claude Code (local or on the web) with the Salesforce CLI | Everything: the records, the record components (through anonymous Apex), metadata components bound by name once build-form-component has deployed them, the add-only brand styles, new fields and the PDF running user (metadata, deployed with the person's go-ahead), the round trip. In records mode, everything but the deploys, which stay follow-ups, except the new fields: they are created after one yes, so the draft is complete |
| claude.ai chat with a Salesforce connector | The whole draft, as records, in any org, after a yes that names it: level by level (the form, every page, every section), a level's records saved together and read back and compared before the next, each section's form as JSON ([references/chat-build.md](references/chat-build.md)). No template is created while a field it needs has no home: chat creates the fields and the access to them, named in the one question about the whole build. A new reusable component is not created from chat: its questions go on the section, and it is offered afterwards. Nothing is deleted |
| No org connected | A dry run: every record and component the build would write, to review or build later |

## Before you build

Each step in full: [references/before-you-build.md](references/before-you-build.md). Read it before the first build in a conversation, and again at any step that stops. What holds on every build:

1. **The plan** comes from form-design, normalized (`draw_plan.py` has run, so `form_type`, `styleTokens` and the template's switches are written) and reviewed. Its format is [plan-format.md](../../shared/standards/plan-format.md); the keys this skill reads, and the few it adds, are in [references/plan-keys.md](references/plan-keys.md).
2. **The project config** `flow-tool-kit.json` (ftk-start writes it) gives the org's **edition**, **audiences** and **brand kit** choice. Only the plan's own org (`intake.org_id`) is read.
3. **New fields** (both modes). Drafts are complete: if the plan proposes fields (`new_field: true`, listed in its questions and answered), create them before the build, so every question and every rule is in the draft. Never leave a question out on your own.
   - **Every skill's new-field ask is made here, once.** form-migrate and form-design name the new fields in the plan and ask for nothing; this skill asks for all of them from the finished plan. When this skill loads because another one reached new fields first, start at this step, and only after the plan holds every one of them.
   - **Only `newfields.py` writes a field or its permission set**, in every skill. Never write a `.field-meta.xml` or a permission set by hand, in a heredoc or with a script of your own, for one more field included: add the field to the plan and run `newfields.py` again.
   - **Nothing already means the same.** `newfields.py` and the build run the meaning check against the org catalog, and list and write nothing while a field that may already mean the same is not ruled out. Correct the plan: use that field, or record why it does not fit in the question's `meaning_check`. Never ask the person about it. The field read first, the name check after: the reference, and [the standard](../../shared/standards/extending-the-org.md).
   - **Choices the plan adds to a field the org has** (`add_values`) are in the same list and the same yes; in chat never on Form Submission or a packaged field, elsewhere each is its own yes (`newfields.py --chat value`). None of them holds up the build.
   - **A choice that belongs in a global value set** (`value_set`) is never in that list and never covered by its yes: it changes every field that uses the set. In Claude Code only, after the list is answered, `python3 scripts/globalsets.py offer _forms/<slug>/plan.json --org <org-alias>` prints one `ask` per value. Show it word for word, alone in its message, and end the turn. The person decides: a vague go-ahead is refused, and **No is a full answer**. A `no_offer` is said as it is, and nothing is offered. In claude.ai chat nothing is offered. Recording the answer and the steps on a yes: the reference.
   - Ask once, in its own message, and end the turn there. `python3 scripts/newfields.py _forms/<slug>/plan.json --list` prints the one list to show. Show its `ask` as printed. A build that finds them missing stops before writing anything and prints the same ask.
   - On the yes, write them (`python3 scripts/newfields.py _forms/<slug>/plan.json --out <project-dir>`), deploy them (the `deploy` it prints), and assign the permission set (`sf org assign permset`) to you, the user who builds, and to the site guest user, portal users or staff who fill in the form. **That one yes covers all three: never ask again for the permission set or its assignment.** Ask again only for a field the list did not have.
   - **If the deploy or the assign is refused, stop.** Report the exact message and the command that would do it, do not build, and end the turn. Never make the same change another way: no PermissionSetAssignment through `sf data create record`, an import, Apex or the API. "Go with your recommendation" or "continue" after the refusal is not a yes to another route: repeat the stop and end the turn. Only a yes that names the route opens it (`asking.md`, Changes in the org).
   - Without the yes, nothing is created: name every question that would be missing. A records-mode draft without them is built only when the person chooses one (`--leave-out-new-fields`); name each of its `missing_questions` in the reply, and never call that draft complete.
   - In claude.ai chat, nothing is written and no short draft is offered while a field is missing: the build stops and asks, in one question, where each answer goes. Chat's own fields, their permission set and who gets it are three yeses, never one ([references/chat-build.md](references/chat-build.md), A field the org lacks).
4. **Form Labels** (metadata mode): `scripts/formlabels.py` writes the ones the plan defines; deploy them once the person agrees. The build stops while one is missing.
5. **Brand images** are public Asset Files or, for the logo and banner, `https://` links. **Chat never uploads pictures: it tells you to upload them as Asset Files and assign them on the Images tab.** **Before a build that carries a brand, ask where it goes** (this form only, recommended, or org-wide); only an answer that says org-wide adds `--brand-org-wide` ([references/headers-and-brand.md](references/headers-and-brand.md)).
6. **Each specialist check is recorded in the plan.** The build refuses a Repeater or Table section whose keys build-repeater's `repeater.py` or build-table's `table.py` did not write, and a `shared-new` or `extend` record component that build-form-component's `component.py check-plan` has not checked. The refusal names the skill and the command. A repeating field with no section spec yet goes to repeating-data first (load `flow-tool-kit:repeating-data` with the Skill tool; in chat, read its SKILL.md), and a new or extended component goes to build-form-component (load `flow-tool-kit:build-form-component` with the Skill tool). Never write those keys or that record by hand.
7. **The name family.** When the person asks for one (B1, BT_F8_orig), check it first: `python3 scripts/formnames.py <family> --org "<organization>"`. One that cannot be used gets a proposal: ask it in its one line, and use it only on the yes. Never pick another name on your own.
8. **Suggested additions are answered.** The build stops while anything the design suggested for an application is neither `approved` nor `declined`. Ask, record the answer, draw, build; never record an answer the person did not give.
9. **No stock text and no blank one.** When the source gives no confirmation message or confirmation email, write them from the form and everything else you were given, never a promise none of them confirms, and draw them so the person sees and edits them before the build. The build stops without them.

## Run it

```bash
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --dry-run   # see every record first
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias>             # writes nothing: prints the question, exits 4
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --asked <id> --words "<their answer>"   # on a yes to it
python3 scripts/buildtemplate.py plan.json --dry-run --chat --out build-requests.json   # claude.ai chat: references/chat-build.md
```

**The build's own question is printed, never written by you.** In Claude Code the command without `--asked` writes nothing, says so on its first line, **exits 4 (asked: not a failure, nothing to fix, retry or work around)** and prints `ask`: the org, the form, its pages, the styles it saves (none unless asked), whose look it has, and on a rebuild what that changes, and what it empties and what stays. Ask it as printed, in its own message, and end the turn; on a yes, run the same command with the `--asked` it gave and their whole answer as `--words`, as they typed it. It reads the answer as chat does: **a yes that says one of the question's lines back is a plain yes**; of one it refuses it names the words: say them and the question as printed. A plan, an org or a form that changed since is asked again.

What a run writes and keeps: [references/the-run.md](references/the-run.md), read before the first build. In short:

- The build prints one line per stage, and every call to the org has a time limit. When it stops on one, say its words; on a write, read the org before building again.
- The first run writes `build.template_id`, `build.key`, `build.prefix` and `build.form_ids` back into `plan.json`, so every rebuild updates the same template. A rebuild that fails says so, and the fix is to correct the plan and run it again, never to patch the template by hand. **A change to a form that is there is a rebuild, one setting included:** never a write of your own.
- **A drawn plan is checked and redrawn first.** Say the report's `review_page` line in the reply. **What the canvas showed is what is built:** a change the build needs goes in the design and is drawn before the question, never made after the yes to the canvas.
- After a create, the org's component library takes what was built, with no question: ftk-design-system's `org_components.py add-built` (its `references/org-components.md`; the reference, Then the component library).
- The report lists what was created, updated and deleted, the **setup** the org still needs and the **handoffs** to other skills; in records mode also `complete` with the `missing_questions`, each named in the reply.

## What it builds, the brand and the handoffs

While building, and before handing over, read [references/what-it-builds.md](references/what-it-builds.md).

## After the build: check it

A real build ends with the **rendered check**: it opens the built form headless, signed out, walks every page and rule, and compares what draws with the plan. **Open the reply with the report's `result` line, every time**, beside the round trip's count, and name every problem and everything not verified. Read [references/rendered-check.md](references/rendered-check.md) before the first build. Give the build command a 10 minute timeout.

- **Passed** is the only result called done.
- **Failed** (the command exits 1): the records are written and the form is wrong. Fix what it names and rebuild; the check runs again. Never call that draft built.
- **Not verified** (no browser, no public page, chat, or part of the form out of reach): say so first, then the report's `before_you_share_it` steps ("Check it in Preview Form before you share it: ...").

A template is not done until the rendered check and all three of these pass ([references/the-run.md](references/the-run.md), After the build: check it): the **round trip** (`python3 scripts/roundtrip.py _forms/<slug>/plan.json --org <org-alias>` prints `0 mismatches`), **every rule walked both ways**, and **every page looked at** in Preview Form at desktop and phone width. Then the org's component library, when it has one, gets what was just created (the same page, Then the component library): no read of the org, and never a refresh.

## Common mistakes

Before reporting a build done, check it against [references/common-mistakes.md](references/common-mistakes.md). One is a route: a request such as "switch out the header" or "add a page title and numbering here" is never typed into a page. Form-design's `planrules.header_edits` changes the plan, the canvas is drawn again, then rebuild.
