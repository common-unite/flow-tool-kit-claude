---
name: build-template
description: Not a front door: when ftk-start has not run in this conversation, load `flow-tool-kit:ftk-start` with the Skill tool first. Builds form-design's plan.json into a draft Form Template in a Salesforce org, or rebuilds it when the plan changes.
---

# Build Template

Turns `plan.json` into a draft Form Template (one whole form, end to end) someone can click through: the template, its pages and sections, every field with its control, widths and words, every page, section and field rule, the banner header and logo, and the form-type settings (stages, Save Progress, review screen, answers PDF). It builds **records**, not metadata, so a rebuild during a review takes seconds. Each component is built in the **shape** the plan names ([_shared/standards/component-shapes.md](_shared/standards/component-shapes.md)): JSON on its section, a record component through the package's import, or a metadata component that build-form-component deploys and the build then binds by name.

It builds exactly what the plan says. Anything it cannot build exactly stops the build with a list of what to fix in the plan; it never guesses and never leaves a rule for someone to finish in Form Builder.

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way; another route needs its own explicit yes that names it, and a vague go-ahead is not one ([_shared/standards/asking.md](_shared/standards/asking.md), Changes in the org).

## Build modes

Before running a build, to pick metadata or records mode, read [references/build-modes.md](references/build-modes.md) (Build modes).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Surface | What it does |
|---|---|
| Claude Code (local or on the web) with the Salesforce CLI | Everything: the records, the record components (through anonymous Apex), metadata components bound by name once build-form-component has deployed them, the add-only brand styles, new fields and the PDF running user (metadata, deployed with the person's go-ahead), the round trip. In records mode, everything but the deploys, which stay follow-ups, except the new fields: they are created after one yes, so the draft is complete |
| claude.ai chat with a Salesforce connector | The whole draft, as records, in any org, after a yes that names it: one create or update per record, each section's form as JSON, every record read back and compared ([references/chat-build.md](references/chat-build.md)). No template is created while a field it needs has no home: chat creates the fields, and the access to them, each after its own yes. A new reusable component is not created from chat: its questions go on the section, and it is offered afterwards. Nothing is deleted |
| No org connected | A dry run: every record and component the build would write, to review or build later |

Python 3 standard library only. Run the scripts by their path in this skill folder.

## Before you build

1. **The plan** comes from form-design, normalized (`draw_plan.py` has run, so `form_type`, `styleTokens` and the template's switches are written) and reviewed. Its format is [_shared/standards/plan-format.md](_shared/standards/plan-format.md); the keys this skill reads, and the few it adds, are in [references/plan-keys.md](references/plan-keys.md).
2. **The project config** `flow-tool-kit.json` (ftk-start writes it) gives the org's **edition**, **audiences** and **brand kit** choice. The build finds it beside the plan or in a folder above it. Without it the build says so and assumes the paid edition with no brand kit. Only the plan's own org (`intake.org_id`) is read: an org the file does not hold takes nothing of another, and the build warns naming the Id. A cut-off file stops in words.
3. **New fields** (both modes). Drafts are complete: if the plan proposes fields (`new_field: true`, listed in its questions and answered), create them before the build, so every question and every rule is in the draft. Never leave a question out on your own.
   - **Every skill's new-field ask is made here, once.** form-migrate and form-design name the new fields in the plan and ask for nothing; this skill asks for all of them from the finished plan. When this skill loads because another one reached new fields first, start at this step, and only after the plan holds every one of them.
   - **Only `newfields.py` writes a field or its permission set**, in every skill. Never write a `.field-meta.xml` or a permission set by hand, in a heredoc or with a script of your own, for one more field included: add the field to the plan and run `newfields.py` again.
   - **Nothing already means the same.** `newfields.py` and the build run the meaning check against the org catalog (the one the project config names, or `newfields.py --catalog <catalog.json>`), and list and write nothing while a field that may already mean the same is not ruled out. Correct the plan: use that field, or record why it does not fit in the question's `meaning_check`. Never ask the person about it. When the list's `meaning_check` says it was not run, say so in one line. Then check that each name is free with org-catalog's `name-check`.
   - **Choices the plan adds to a field the org has** (`add_values`) are in the same list and the same yes, also when the plan has no new field. `newfields.py` writes no file for them: on the yes they are added as [_shared/standards/extending-the-org.md](_shared/standards/extending-the-org.md) says. In chat each value is its own yes, through `newfields.py --chat value`, where that route is on. A value the field has and its record type lacks is offered to the record type only. None of them holds up the build: the form lists each one, and it shows once it is added, with no rebuild. A choice the build reports missing (the `picklist values` follow-up: a value the package has and the org or its record type lacks) is recorded in `add_values`, with the field's own values in `field_values` and the record type's in `record_type_values`, and offered the same way, never left as a package limit.
   - **A choice that belongs in a global value set** (`value_set`) is never in that list and never covered by its yes: it changes every field that uses the set. In Claude Code only, after the list is answered, `python3 scripts/globalsets.py offer _forms/<slug>/plan.json --org <org-alias>` reads every field in the org that uses the set and prints one `ask` per value: that it updates a global value set used across several fields, every one of those fields, and "Are you sure you want to add this value?". Show it word for word, alone in its message, and end the turn. The person decides.
     - Every field, or it is not asked: a `no_offer` (the list may be incomplete, or the set belongs to a package) is said as it is, and nothing is offered. Never a list from the plan, a guess or a query of your own.
     - The answer goes through `globalsets.py record --set <name> --value <value> --words "<their words>"`. A vague go-ahead ("go with your recommendation", "continue", an earlier yes) is refused: ask the same question again. **No is a full answer:** the value stays out, the question is listed as a follow-up, and the rest goes on.
     - On the yes, the steps of [_shared/standards/extending-the-org.md](_shared/standards/extending-the-org.md): retrieve the set fresh, `globalsets.py prepare`, `globalsets.py compare`, deploy that one file. A difference, or a refused or failed deploy, is a stop.
     - In claude.ai chat nothing is offered, because chat cannot list every field that uses the set: name the value, and say it is added in Claude Code, or in Setup by someone who sees every field. The build never waits for it.
   - Ask once, in its own message, and end the turn there. `python3 scripts/newfields.py _forms/<slug>/plan.json --list` prints the one list to show: every new field with its label, API name, type and object, the questions that use it, the choices added, the permission set and who it is assigned to. Show its `ask` as printed. A build that finds them missing stops before writing anything and prints the same ask.
   - On the yes, write them, deploy them (`sf project deploy start`), and assign the permission set (`sf org assign permset`) to you, the user who builds, and to the site guest user, portal users or staff who fill in the form. **That one yes covers all three: never ask again for the permission set or its assignment.** Ask again only for a field the list did not have. Then build:
     ```bash
     python3 scripts/newfields.py _forms/<slug>/plan.json --out <project-dir>
     ```
     It writes each field with its description (the documentation standard: `_shared/standards/documentation.md`) and one permission set that grants the form's respondents Read and Edit on all of them.
   - **"In the org, but this user has no access"** from the build means the permission set is not assigned to you: assign the one it names and build again. Never create the field again, and never ask for it again.
   - **If the deploy or the assign is refused, stop.** Report the exact message and the command that would do it, do not build, and end the turn. Never make the same change another way: no PermissionSetAssignment through `sf data create record`, an import, Apex or the API. "Go with your recommendation" or "continue" after the refusal is not a yes to another route: repeat the stop and end the turn. Only a yes that names the route opens it (`asking.md`, Changes in the org).
   - Without the yes, nothing is created: name every question that would be missing. A records-mode draft without them is built only when the person chooses one (`--leave-out-new-fields`). Its report says `complete: false` and lists `missing_questions`; name each one in the reply, and never call that draft complete. In metadata mode the build stops while a planned field is missing, because the form silently draws nothing for an unknown field.
   - In claude.ai chat, nothing is written and no short draft is offered while a field is missing: the build stops and asks, in one question, where each answer goes (chat creates the fields, the form's generic fields, by hand, Claude Code). Chat's own fields, their permission set and who gets it are three yeses, never one ([references/chat-build.md](references/chat-build.md), A field the org lacks).
4. **Form Labels** (metadata mode). If the plan's words use `{{$Label.X}}` tokens, each needs a Form Label in the org (and a Form Label Translation per language): `python3 scripts/formlabels.py _forms/<slug>/plan.json --out <project-dir>` writes the ones the plan defines under `form_labels`; deploy them once the person agrees. The build stops while one is missing, because the package shows nothing for an unknown label.
5. **Brand images** named in the plan's `assets` are public Asset Files (brand-kit loads them, asked first, from the kit's pictures; the name is this org's) or, for the logo and banner, `https://` links. The build looks up each file's own prefix. **Before a build that carries a brand, ask where it goes** (this form only, recommended, or org-wide); only an answer that says org-wide adds `--brand-org-wide` ([references/headers-and-brand.md](references/headers-and-brand.md)).
6. **Each specialist check is recorded in the plan.** The build refuses, before it reads the org, a Repeater or Table section whose keys build-repeater's `repeater.py` or build-table's `table.py` did not write (their `section` command runs the full check and records it as `checked` among the keys), and a `shared-new` or `extend` component built as a record component that build-form-component's `component.py check-plan` has not checked (it records `checked` on the component's entry, after the reuse question). A covered key changed by hand afterwards counts as unchecked, so change the spec or the plan and run the check again. The refusal names the skill and the command. A repeating field with no section spec yet goes to repeating-data first (load `flow-tool-kit:repeating-data` with the Skill tool; in chat, read its SKILL.md), which hands the spec to `flow-tool-kit:build-repeater` or `flow-tool-kit:build-table`, and a new or extended component goes to build-form-component (load `flow-tool-kit:build-form-component` with the Skill tool). Never write those keys or that record by hand.
7. **The name family.** When the person asks for one (B1, BT_F8_orig), check it first: `python3 scripts/formnames.py <family> --org "<organization>"`. One that cannot be used gets a proposal: ask it in its one line, and use it only on the yes. Never pick another name on your own; the build stops on an unusable one with the same line.
8. **Suggested additions are answered.** The build stops while anything the design suggested for an application (the signature, I certify, County: the plan's `suggestions`, or a suggestion in `ir.json`) is neither `approved` nor `declined`. Ask, record the answer, draw, build; never record an answer the person did not give.
9. **No stock text and no blank one.** The package fills a blank confirmation message and confirmation email body with its own words, which nobody approved. When the source gives none, write a good confirmation message (`template.Confirmation_Page_Message__c`) and confirmation email (`emails.confirmation`) from the form and everything else you were given (the website, the program, the organization), never a promise none of them confirms, and draw them so the person sees and edits them before the build. The build stops without them, and writes the email body and the review page's line from what was drawn ([references/what-it-builds.md](references/what-it-builds.md)).

## Run it

```bash
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --dry-run   # see every record first
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias>             # writes nothing: prints the question, exits 4
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --asked <id>   # on a plain yes to it
python3 scripts/buildtemplate.py plan.json --dry-run --chat --out build-requests.json   # claude.ai chat: references/chat-build.md
```

**A slow org is never a silent one.** While it runs, the build prints one line per stage on stderr (`build-template: reading the picklist values of ...`). Every call to the org has a time limit: a read with no answer in 120 s is tried once more, a write with none in 300 s is never sent again (it may have been saved), and either way the build stops with words that name the call and what it wrote before it. Say those words as they are; on a write, read the org before building again. `FTK_ORG_CALL_SECONDS` sets another limit for an org known to be slow.

The first run writes `build.template_id`, `build.key`, `build.prefix` and `build.form_ids` back into `plan.json`, so every rebuild updates the same template and keeps every generated name. Later runs update the template and pages in place, delete pages the plan dropped, and recreate every section. A text an earlier run wrote (`build.wrote`), that nobody changed since and the plan no longer has, is emptied, and no other: the printed question names each one, and each that stays and why, as the form is read then, and the build's report says what it did. The dry run's `empties` reads no org: it names each, or says that the plan cannot tell. A run that fails after creating a new template deletes it, with the Pre-fill Template Flow Tool Kit made for it (the report's `prefill_template_id`), so no half-built template is ever left; a rebuild that fails says so, and the fix is to correct the plan and run it again, never to patch the template by hand.

**The build's own question is printed, never written by you.** In Claude Code the command without `--asked` writes nothing, says so on its first line, **exits 4 (asked: not a failure, nothing to fix, retry or work around)** and prints `ask`: the org, the form, its pages, that the form keeps its own heading band, card and section color, whose look it has, and on a rebuild what that changes, and what it empties and what stays. Ask it as printed, in its own message, and end the turn; on a plain yes, run the same command with the `--asked` it gave. A plan, an org or a form that changed since is asked again: a text on the form that changed since, or a `build.wrote` changed by hand, is asked again too. The build reads the texts again before it writes, and stops and asks the same way (exit 4) when they are not what the question named; when it had written components by then, its first line names them. Chat's question, from its dry run, says the same.

**A drawn plan is checked and redrawn first.** Beside a `design/review.html`, a real build runs form-design's `draw_plan.py` on the plan: an error in the design check stops the build, and the page is redrawn from what is about to be built. Say the report's `review_page` line in the reply: when the page changed, publish the canvas again and name what changed; when it could not be redrawn, say it is older than the build.

The report lists the build mode, what was created, updated and deleted, the rules counted in the org against the plan, the header, the styles, the **setup** the org still needs, and the **handoffs** to other skills; in records mode also `convert_later`, `left_out`, `complete` with the `missing_questions` (each named in the reply when there are any) and the `follow_ups` for Claude Code.

## What it builds, the brand and the handoffs

While building, and before handing over, read [references/what-it-builds.md](references/what-it-builds.md) (What it builds, The header, the logo and the brand, Setup and handoffs, Optional: offer consolidate-sections once, Know the org you are building in).

## After the build: check it

A real build ends with the **rendered check**: it opens the built form headless, signed out, walks every page and rule, and compares what draws with the plan. **Open the reply with the report's `result` line, every time**, beside the round trip's count, and name every problem and everything not verified. Read [references/rendered-check.md](references/rendered-check.md) before the first build: what it opens, its three results and what each one means. Give the build command a 10 minute timeout.

- **Passed** is the only result called done.
- **Failed** (the command exits 1): the records are written and the form is wrong. Fix what it names and rebuild; the check runs again. Never call that draft built.
- **Not verified** (no browser, no public page, chat, or part of the form out of reach): say so first, then the report's `before_you_share_it` steps ("Check it in Preview Form before you share it: ...").

A template is not done until the rendered check and all three of these pass.

1. **Round trip.** `python3 scripts/roundtrip.py _forms/<slug>/plan.json --org <org-alias>` reads the built template back and compares it with the plan, field by field: switches, header, pages, sections, frames, rules, and inside each form every field's name, order, widths, required, label, hidden label and consent wording. It must print `0 mismatches`. What a records-mode build left out until deployed (the new fields and every rule that reads one, recorded in the plan's `build.left_out`) is listed on its own, never as a mismatch, and so is a planned picklist value the org lacks for the form's record type (listed as waiting for Setup: the form already lists it, so it shows once added, with no rebuild). It also catches an edit made in Form Builder since the build, which the next rebuild would erase.
2. **Walk every rule both ways.** A passed rendered check has done it. Otherwise, in the template's Preview Form, answer each controlling question both ways and watch its page, section or field appear and disappear. Count them against the plan. In Claude Code with a headless browser, do it there; otherwise ask the person to, and list the rules to walk.
3. **Look at it.** Walk every page in Preview Form at desktop and phone width: the banner with its logo, section headers and frames, widths, button labels and placement. Reset Form Cache in Form Builder first if any metadata changed.

## Common mistakes

| Mistake | Instead |
|---|---|
| Editing the draft in Form Builder during a review | Change `plan.json` and rebuild, or the next rebuild erases the edit (the round trip finds it) |
| Building before the plan's new fields exist, or leaving their questions out of a draft | Ask once with `newfields.py --list`; on the yes `newfields.py`, deploy, then build. A draft without them only by the person's choice in Claude Code, named as not complete; in chat, every field has a home before the template is created |
| Patching a half-built template by hand | Fix the plan and rerun; in Claude Code a failed new template is deleted for you. In chat nothing is deleted: say what exists and what is missing, and go on only after a new yes |
| In chat, a request of your own, another order, a whole form in one call, or a second try after a refusal | `chatbuild.py next`, as printed, one at a time; a refusal is a stop |
| In chat, writing down a record's answer nobody read, or "built" in your own words | Run the read and save its answer; `chatbuild.py words` says what may be said. The scripts cannot see the connector, so an answer nobody read, its Id and SystemModstamp made up, would pass: writing one tells the person a comparison happened that did not, so never write one, and the person can see the form for themselves in Preview Form, whatever the comparison says. |
| Choosing the shape, or building every component one way | Build the shape the plan records; a shape never asked stops the build |
| Copying a reused component into a new record or JSON | Reference it: its API name, or `<Name>_v0` with its Id; only new or extended pieces are created |
| Deploying metadata other than the new fields, or stopping, in records mode | Build the record component, record `built_shape`, and name the deploy as a follow-up for Claude Code |
| Calling a Form Template reused | A template is one whole form; reuse is of the components placed in it |
| Extending a component by editing the original | `extend` builds a new version; changing the original is `update`, its own answered question naming every template it reaches |
| A form on Contact or Account with no Form Template Mapping, on either edition | Map every field in the plan's `form_template_mapping` |
| Turning on the Save Progress email in stages mode | Stages sends the resume button's email; the build keeps Save Progress email off |
| Making a theme for a brand, or overwriting the org's styles | Add-only Form Style defaults, the rest on the template's Style Overrides |
| A header component or logo field made for one org | The packaged Banner settings and the template's own Logo, Logo Override and Default Logo |
| Saying "built" from the report alone | The `result` line first, the round trip at 0 mismatches, every page looked at; while the check is not passed, the Preview Form steps too |
| Writing a field file or permission set by hand, or with a script of your own | `newfields.py`, for every field, in every skill |
| Asking again for the permission set or its assignment after a yes to the new-field list | One ask: the list names the fields, the permission set and who gets it |
| Creating a test submission, or sending an email, to prove a build | Never as part of a build: only build-email-templates proves an email, when the person asked for one, and it asks first |
| Using another name family than the one the person asked for | Propose the nearest usable one in one line, and wait for the yes |
| Sharing a section during the build because two forms have it | Build the shapes the plan names; after the build, offer consolidate-sections once (optional) |
