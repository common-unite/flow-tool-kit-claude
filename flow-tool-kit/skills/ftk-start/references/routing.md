# Routing: which skills a request runs, in order

Read for a request that is not a form's first canvas, and after the first canvas for the steps that follow (ftk-start, step 3). Never before a first canvas: the fast path is [first-canvas.md](first-canvas.md).

| The request | Steps, in order |
|---|---|
| Convert a FormAssembly form (link, export, or a whole account) | A whole account in chat: formassembly-capture's chat line is the reply, with no catalog and no access question. Otherwise form-migrate (one form) or formassembly-capture (whole account), form-design, brand-kit if chosen (after the first canvas), the library check (after-first-canvas.md), build-template, build-form-component where a section needs a component, new-mapping-flow, build-email-templates, flow-access-fix for guest or portal |
| Convert a Google Form, Microsoft Form, PDF or web page | form-migrate, then as above from form-design |
| A described form, no source ("a three-page form with...", "design a grant application on Outbound Funds") | **brief mode** ([references/brief-mode.md](brief-mode.md)) which writes `ir.json` through form-migrate's manual adapter, then as above from form-design |
| Clean up, redesign or merge existing Form Templates | form-migrate (Form Template source), form-design, the library check, build-template, field-audit |
| Make forms into reusable form components | org-catalog, form-migrate per form, build-form-component (boundaries and reuse), build-template's review pass |
| The build approach is open ("a new flow form", "a page where families update their info", with no source form) | Step 2's one question, before any catalog, and route from the answer yourself: the questions, their options and each route are in `references/open-approach.md` |
| Advice: what to use, what chat or Claude Code can do, what I can see from here, with no build asked for | Step 2, Advice: the answer first, no catalog |
| Connect the Flow Tool Kit docs to Claude, or a question about how a setting or component works | [ftk-docs.md](ftk-docs.md): the steps, or the answer from the docs when they are connected. No catalog, no org read |
| A reusable block of questions, a Repeater or a Table ("can we build a form component?", "let families add everyone in the household") | org-catalog, then build-form-component, or repeating-data for repeating rows (it hands over to build-repeater or build-table: load `flow-tool-kit:build-repeater` or `flow-tool-kit:build-table` with the Skill tool; in chat, read its SKILL.md) |
| Build, rebuild or check a Form Template from its design, once they asked for the build | Chat: build-template alone (read `<build-template>/SKILL.md`), whose page names every read of the org. Claude Code: org-catalog, build-template, then the steps after it above |
| One section of an existing form needs org data or a custom control ("applicants pick their school from our Accounts", "a running total as people pick tickets") | org-catalog, then build-flow-section (records, branching, several steps) or build-custom-lwc (a live total, a widget) straight away; no redesign unless the form does not exist yet |
| Save answers to records ("it should create or update the Contact", "the submissions just sit there"), even when the form already has a conversion rule, or fix a conversion | new-mapping-flow first: it counts how many fields reach the record and names the packaged route; org-catalog when its catalog is missing or old |
| Build a site page with this form | the form route above if the form is not built, then Sites (below) |
| A form on a record page | org-catalog, new-record-page-form |
| "Access" errors on a form or flow | flow-access-fix |
| "You have uncommitted work pending", or a flow that stopped on Stripe app 2.13 | stripe-flow-fix |
| Change a form that is already built ("make phone optional", "move this question", "the button should say Submit Request"), one setting included | Chat: Change a built form in chat, below, on its own yes, **and no read of the org before it, its name and the form included.** Claude Code: the change in the plan, then build-template |
| Document what a template uses | field-audit |
| Put a Form Builder metadata form or component into the project (version it, review it, move it to another org) | org-catalog, pull-form |
| A step a flow cannot do well (aggregate totals, parsing, matching many records, an outside call) | new-invocable, from build-flow-section or new-mapping-flow when one of their flows needs it, or on its own |
| Only a brand kit (collect, update or keep the organization's look) | brand-kit; org-catalog only when its pictures go into an org |
| Only emails for a form that is already built (confirmation, Save Progress, resume link, staff notice) | Chat: build-email-templates alone (read `<build-email-templates>/SKILL.md`; it finds the form's saved design in the account by itself; no catalog). Claude Code: org-catalog, build-email-templates |
| Check a client's guest exposure (what the public can reach through their sites) | sf-guest-audit |
| A site page with no form (a landing page, program page or listing) | Sites (below) |

**Sites:** site pages are the **Flow Tool Kit (Sites)** plugin's: load `flow-tool-kit-sites:sites-start` with the Skill tool. Not installed: say one line, "Install Flow Tool Kit (Sites) from the same marketplace for site pages.", and go on with any form part.

A request that matches two rows runs both, sharing their common steps once. Unclear whether it is a form or a site: that is step 2's one question ("What should I build? A. A form or flow in Salesforce (recommended) B. Website pages"), and route from the answer.

## The rest of this plugin

Every other Flow Tool Kit skill is yours to use unnamed. Pick the next one and load it yourself, including a hand-off from one skill to the next:

- **In Claude Code,** load `flow-tool-kit:<name>` with the Skill tool, at every step of the route. Never read a skill's SKILL.md as a plain file in Claude Code: a skill read as a file, or not loaded, runs none of its own checks.
- **In chat,** read its `SKILL.md` in the sibling skill folder.
- Never ask whether to use a skill, never name one in a question, and never offer one as a choice. When the request is genuinely unclear, ask about the use case in plain words (step 2) and choose from the answer.

## Change a built form in chat

1. List this account's artifacts once.
2. Read `project/ftk-settings.json` and `project/plan.json` of each design canvas of that name by their paths, in one message.
3. One command from any skill's folder, `python3 ../build-template/scripts/changeform.py --form "<the form's name, in their words>" --edits -`, with a line in its input for each thing: `canvas <its link>`, `settings <the file the app saved it in, or the answer as it came>`, `plan <the same>`, and one line for each change:
   - `edit {"question": "<its label>", "required": false}` (`"label"`, `"options"`, `"help"`)
   - `edit {"page": "<name>", "name": ...}` or `edit {"section": "<title>", "title": ...}`
   - a new question: `edit {"section": "<title>", "add": {"label": "<its words>", "type": "date", "after": "<a label>"}}`
   - a move: `edit {"question": "<its label>", "after": "<the question it goes right after>"}`

   They ask for something else in the same message (the confirmation email): add `--other "<that part, in their words>"`. The reply then says it was heard; do it once this change is in the org.
4. It prints every read of the org, each run once, and the one command that takes the answers and prints the question (the form's line and the version line open it). Do as each says, and nothing else: no catalog, no page of another skill.
5. One yes, then the canvas once. Never a direct write to the form.
