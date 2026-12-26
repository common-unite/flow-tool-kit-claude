---
name: new-mapping-flow
description: Plans and builds the flows that turn a submitted Flow Tool Kit Form Submission into Salesforce records, checks how many of a form's answers reach the record, and writes the prefill flows that fill a form. Use whenever submitting a form should create or update a Contact, Account, Opportunity, Case or other record, even when it already has a conversion rule ("the submissions just sit there"), or to map answers, fix a conversion that writes nothing, or write a prefill flow.
---

# New Mapping Flow

Builds Flow Tool Kit conversion flows the way the package expects: on the platform-event pattern, with the packaged Setup and Log actions, a logged outcome on every path and a dedicated return to the controller.

**Called by** build-template (its last handover, after the template is built), ftk-start, form-migrate and formassembly-capture, and directly. **Hands over** to flow-access-fix for every prefill flow (or other flow a person runs), once per audience, and to new-invocable for any mapping step that needs Apex (load each with the Skill tool, `flow-tool-kit:flow-access-fix`, `flow-tool-kit:new-invocable`; in chat, read its SKILL.md).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([../../shared/standards/org-changes.md](../../shared/standards/org-changes.md), Changes in the org).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

- **Until step 0's read has printed what already runs, say nothing about what is or is not created today.**
- **Create no test records.** Never a Form Submission, never an email; the person's own test submission is a follow-up.
- **An existing flow is never yours to turn off,** and turning one on is its own question, only when asked.
- **"The package does that" or "the package lacks that" is never the end of a reply:** say how the org reaches the goal, and offer it ([../../shared/standards/extending-the-org.md](../../shared/standards/extending-the-org.md)).
- **An Anonymous donor is never mapped onto the packaged Anonymous field** (step 0, item 6).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

In claude.ai chat this skill plans and builds: it reads the org through the person's Salesforce connector, runs its scripts in the code sandbox, writes the spec, field map, flow plan and flow file, and hands them over. Claude Code with the Salesforce CLI (`sf`) builds and deploys from the project.

**No chat can put a flow in an org**, with a connector or without: say so when the flow is first named, never offer to save it as a draft and never ask a yes for it ([org-connector.md](../../shared/standards/org-connector.md), Chat's routes). The checked flow, a draft in user mode (a file in system mode is not from chat), is handed over as a file with its exact commands: Handing over the files, below, or `python3 ../../shared/lib/chatflow.py save <file> --out flow.json`. **Turning on** one that is in the org is its own question, only when asked: `python3 ../../shared/lib/chatflow.py on`.

Every step and request: [references/flow-save-api.md](references/flow-save-api.md).

## Completeness first: a rule is not a mapping

A conversion rule on the template makes the record. It does not carry the answers, so an existing rule, a form that "already converts" or a submission that already has a Contact is never the end of the work. For every request that a form should create or update a record, before anything else:

1. **Count,** after Step 0, item 7. With a plan, `scripts/mapping_plan.py` (Step 0) prints it. With none, read the template's fields, maps and rules from the org ([references/form-template-discovery.md](references/form-template-discovery.md), Phase A), save them as `_forms/<slug>/template-fields.json` and run `python3 scripts/mapping_coverage.py _forms/<slug>/template-fields.json --object Contact --automations _forms/<slug>/automations.json`.
2. **Report it in the first reply**, in this shape: "**10 of 23** fields on the application reach the Contact", then every field that does not, by its label, and what makes the record today, as item 7 printed it (never "nothing gets created" from the count). Never "this form already converts" in its place, and never a question before it.
3. **Name the packaged route** before any custom flow. On a paid org: **Form Template Mapping** on the section's form, kept by the packaged conversion flow, which runs **Form Submission | Apply Submission Field Maps** after its Transform ([../../shared/standards/mapping-preference.md](../../shared/standards/mapping-preference.md)). Say both names, and in the same reply what `hand_over.py --packaged` prints (Handing over the files). A custom flow only for what a map cannot express.
4. **A follow-up is a follow-up.** When the person says to list the build, the fields or the deploy as a follow-up, or asks to change nothing in the org, the reply ends with the list `mapping_coverage.py ... --follow-up` prints (the fields to map, the fields to create, the deploy) and no question: no A, B or C, and no "shall I deploy?".
5. **Create nothing to prove it:** this skill never creates a Form Submission.

New fields a map needs are build-template's `newfields.py` to write. Read what it wrote before showing it: each field's description is one sentence-case text about the question, and the permission set's says what it opens and names nobody to give it to (the site guest user only on a form guests fill in).

## Step 0: Start from what exists

**First, the org type and the people's conversion.** "Add a Contact to an Account" means a different thing in Sales Cloud, NPSP and Nonprofit Cloud; `scripts/mapping_plan.py` (item 1) writes the values for this org as `conversion_setup`, and `--apply-conversion` writes them into plan.json, where build-template sets them. What each means, and the household questions never to ask: [../../shared/standards/org-types-and-households.md](../../shared/standards/org-types-and-households.md).

**NPSP or Nonprofit Cloud with no extension: stop,** recommend installing it with the plan link, and plan no people conversion until the partner chooses.

1. **What the chain already decided.** When the form came through form-design, never ask again what its files answer. Run:
   ```bash
   python3 scripts/mapping_plan.py _forms/<slug>/plan.json --out _forms/<slug>/mapping-work.json
   ```
   Out comes the work list: the Conversion Rules values, per object the packaged flow to keep or a new object rule, the form maps, the few Transform rows, the fields that stay on the submission, the handoffs and the questions only the person can settle. Your own answers the plan has no key for go in `_forms/<slug>/mapping-spec.json`; run it again after each. When it stops for a catalog that is old or has no fields read, it names the org-catalog run it needs. What it reads, the keys and how it decides: [references/work-list.md](references/work-list.md).
2. **The edition**, when item 1 had no plan. Use the answer saved in `flow-tool-kit.json` ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)): paid or free. If it is missing, ask that single question and save the answer there. The edition decides the mapping approach (Step 1).
3. **A Form Template**, when no plan exists (built by hand, or before this plugin). Ask: "Do you have a Form Template record to base this on?" If yes, run the discovery in [references/form-template-discovery.md](references/form-template-discovery.md). If no, go to the spec questions (Step 7) and collect source, target and field answers before building.
4. **A migrated form.** When form-migrate converted it, read its output and reconcile what the old form did with what the new template does, before assuming anything ([references/form-template-discovery.md](references/form-template-discovery.md), A migrated form).
5. **A whole account moving off FormAssembly.** When formassembly-capture wrote a flow plan, build from it, not form by form (the same page, its last section).
6. **Anonymous donors.** Someone who wants a donor kept but not named in public is never mapped onto the packaged Anonymous field, and never onto a generic Yes/No Question without saying why: that field erases who the respondent is and the conversion makes no Contact. Say so and offer the checkbox on the donor's Contact or Opportunity, or the override, in the words of [../../shared/standards/extending-the-org.md](../../shared/standards/extending-the-org.md), section 3.
7. **What already runs, whatever its name.** `python3 scripts/submission_automations.py --object <Object> --template <Id> --org <org-alias> --out _forms/<slug>/automations.json` (chat: without `--org`, it prints the reads) lists every active flow, trigger and rule that writes a record from a submission. Until it has, **say nothing about what is or is not created today** ([references/what-runs-today.md](references/what-runs-today.md)).

## Steps 1 to 8: choose, build, check, deploy

Read the page for the step you are on, before doing it:

| Step | Page |
|---|---|
| 1 to 3: the mapping preference, the mechanism, the family contract. Before choosing or building a mapping | [references/mechanism-and-contract.md](references/mechanism-and-contract.md) |
| 4 to 6: the hard parts, run-as and recovery, deploy, wire and check (`scripts/wiring_check.py`) | [references/build-deploy-and-prefill.md](references/build-deploy-and-prefill.md) |
| 7 and 8: the spec, prefill flows, then naming and descriptions | [references/build-deploy-and-prefill.md](references/build-deploy-and-prefill.md) |

Open these only when the work needs them:

| When | Page |
|---|---|
| No packaged conversion flow exists for the target object | [references/new-object-rule.md](references/new-object-rule.md) |
| Copying the shape of a packaged flow, element by element | [references/exemplar-flows.md](references/exemplar-flows.md) |
| The event chain, the Setup and Log actions, rules and statuses, the packaged flow inventory | [references/pipeline-architecture.md](references/pipeline-architecture.md) |
| One engine for several forms, ordering, deferred work, repointing packaged custom metadata | [references/extension-patterns.md](references/extension-patterns.md) |
| Something misbehaves, or a cloned flow after an upgrade | [references/traps.md](references/traps.md) |

Where this skill and a plugin standard disagree ([mapping-preference.md](../../shared/standards/mapping-preference.md), [documentation.md](../../shared/standards/documentation.md)), the standard wins.

## Handing over the files

`python3 scripts/hand_over.py <flow file> --automations _forms/<slug>/automations.json --org-alias <org-alias>`: give the files and say what it prints, word for word: what already makes the same record, with the choice (change it, turn it off, keep both; never yours to turn off), the wrong-match risk of **every** matching rule, and each step with its exact command.

For a conversion step add `--runs-for "<rule or section title>"`.

**The packaged conversion with no new flow gets the same**, in the reply that recommends it: `--packaged Contact1 --packaged Contact2` (each Conversion Rules value, or section title) in place of the flow file. An existing flow that has to change comes changed, in `changed/`: give that file too, before anyone asks. Name an existing flow only with when it runs, as printed. Never only "deploy it from Claude Code". A condition suggested for another flow tests a setting, never an Id.
