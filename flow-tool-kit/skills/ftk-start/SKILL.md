---
name: ftk-start
description: The front door for Flow Tool Kit (FTK) in Salesforce: load it first whenever someone wants a form built, converted, designed or changed, even when they never say Flow Tool Kit or Form Template, and whenever a request names Flow Tool Kit. Use for "let's add this form to Salesforce", "can we convert this form?", "build a form template out of this PDF", a Word document, screenshot or photo of a form, a FormAssembly, Jotform, Google Forms or other web form link, a new form template, flow form or form component, an intake, application, registration or sign-up form, a Repeater or Table, a page where people update their details, a mockup before building, or "can you see my Salesforce org from here?".
---

# FTK Start

The entry point for building on Flow Tool Kit, and the first skill to load for any form request, whether or not the person says Flow Tool Kit. A person asks in their own words; this skill reads the org, settles the few things only they can answer, states a short plan, and then runs the specialist skills in the right order itself.

It decides **what happens and in what order**. The specialist skills do the detailed work, and each one owns its own rules; never redo their steps here.

## Where it runs

**Which surface, before the first reply.** The claude.ai app (web, desktop or phone) is **chat**, also when it has a shell, Python, a working folder, a cloud workspace, web tools, or notes that say it is built on Claude Code. **Claude Code** is the terminal, an IDE, or claude.ai/code, when the session's own instructions say so. Two signs disagree, or you are not sure: it is **chat**. Never decide it from a tool, a shell or a path alone ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**In chat, read one page per command,** several commands in one step, and never open a file a cut output was kept in (the same standard, Reading the plugin's pages in chat).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Surface | What works |
|---|---|
| claude.ai chat (code execution on) | Everything up to an approved design: org catalog (with a Salesforce connector), design system install from the plugin's own files, reading a saved source or a brief, brand kit, `plan.json` and the review canvas. Then the build, through the connector, in any org after a yes that names it: what chat builds is What chat builds in [_shared/standards/org-connector.md](_shared/standards/org-connector.md) |
| Claude Code (local or on the web) with the Salesforce CLI | All of the above, plus what only a deploy does: metadata form components, Form Labels, custom LWCs, Apex, site pages, and the headless checks |

**In chat, what chat builds.** Before saying what chat can build, in a plan, an answer or a hand-off, read What chat builds in [_shared/standards/org-connector.md](_shared/standards/org-connector.md) and say the case that fits, nothing wider. Chat comes first: never send the person to Claude Code for something chat can do. A route that is not on yet is said plainly ("Not from chat yet: adding that choice."), with how it gets done. What chat does not do at all is named, with `plan.json` and the project config file, which build in Claude Code without edits.

**In chat, no Salesforce connector on.** The first reply says so first, in your own words, with what chat can still do and how to connect ([_shared/standards/org-connector.md](_shared/standards/org-connector.md), No Salesforce connector on in this chat). Look first: a connector is told by its tools (`discover`, `describe`, `dispatch`), never its name, and listed tools count before they are loaded. Never search the directory for, suggest or turn on a connector for them, and never call claude.ai's own Salesforce suggestion the person's connector. Then go on with the request: the design needs no org.

**In chat, a live form link.** Chat cannot read a form from its link, whatever the builder (FormAssembly, Google Forms, Microsoft Forms, Jotform and the rest). Ask for a copy in the first reply, without trying the link first, beside the look question when the look is not said, and never try it after the answer: no browser, no web fetch, no search, no connector, no script of this plugin, not even to check. claude.ai answers a try with a card (Choose a browser, Your connectors) the person has to press before anything happens. Say: "I can't open form links from chat. Open the form in your browser, choose Save Page As, Web Page HTML only, and attach the file here, or paste a copy of its questions and choices." Not sure this is Claude Code: ask for the copy.

## The run

### 1. Read the project config

Read `flow-tool-kit.json` at the project root (format: `_shared/standards/project-config.md`). It holds the answers from earlier runs: the edition, audiences and brand kit choice for each org, the link to its brand kit, and the links to this account's design systems. In chat, look for it among the files attached to the conversation or the claude.ai Project. Anything already answered is used, not asked again.

**Memory and earlier conversations are hints, not facts.** claude.ai memory, a previous chat or notes in the Project may say how this person worked before ("staff-only, paid, standalone"). Never take any of it silently: say the key choices first in the assumptions, for the person to correct: which org and connector, which form or project, a standalone form or a step in a flow, and who fills it in. On an open request the remembered answer is the best guess of step 2's one question; an advice question needs none. Never skip that question, or one that blocks the build, because memory had an answer. The project config's org-level answers (edition, the org's audiences) still stand; this form's audience and whether it stands alone come from this request or that one confirming line.

`scripts/ftk_config.py` reads and writes it the same way in chat and Claude Code: `missing <org-id> [--site]` lists what is still to ask or install, `set-org` saves the answers, `set-design-system` saves a link, and `validate` checks the file.

### 2. Sort the request, before any catalog or question

Decide which of these it is before running anything else:

| The request | The first reply |
|---|---|
| **Advice**: the answer needs no read of their org ("should this be a repeater or a table?", "can you see my org from here?", "what would need Claude Code?") | Answer first: the recommendation, the reason, and the assumption you made in one line. No org-catalog, no setup answers, no question before the answer. For Repeater or Table, load `flow-tool-kit:repeating-data` with the Skill tool (in chat, read its SKILL.md) and use its rule. End with one line offering the next step. Nothing is built and no file is written until they take it |
| **A source form whose look is not said**: a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form or an existing Form Template to clean up came with the request, vague or clear, and the request does not say whether to keep its look | **One** plain question, the look, and the turn ends there: "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?", naming the real source. A. Look like your original (recommended) B. Optimised for Flow Tool Kit. Exactly these two options, no Other. It takes the place of the open request's question, so there is one round, never two. No org-catalog and no drawing before the answer; beside it, in the same message, only the confirmation of a fillable PDF's read, one line about the brand kit (both step 4) and what stops the source or the org from being read (a fillable PDF with no pypdf, a form link in chat, which connector). Asked once in a conversation; not asked when the request, or an earlier answer, says which ([_shared/standards/asking.md](_shared/standards/asking.md), With a source form) |
| **Open**: there is no source form, and what the form is for, or how people use it, is not said ("can we build a new form template?", "a new flow form") | **One** plain question about the use case, multiple choice, the best guess first and marked "(recommended)", and the turn ends there. Never a second question beside it. No org-catalog before it, and nothing asked about edition, audience, org, source or, before its answer, the brand kit. Which question: [references/open-approach.md](references/open-approach.md) |
| **Clear**: everything else (a source form whose look is said included), and either question once it is answered | Steps 3 to 7 in this reply: the catalog, the plan, the first skill started |

"What do we already have?" and "can we reuse our address block?" ask about the org: clear requests, never advice. An answered open question goes straight to the plan and the next skill in the same reply, with no question before the draft but step 4's brand kit. What a later step needs (the org, the edition, the audience) is read from the catalog or the project config, taken as its default, or asked when that step runs.

### 3. Run org-catalog, once the use case is known

Run the **org-catalog** skill before planning or design, once per conversation, even when an older catalog file exists: the org may have changed since. Never before step 2's one question (the look of a source form included), and never for an advice question. Run it again only when the org changed (another org, or a build in this conversation). When org-catalog already ran in this conversation (the person asked it first and it sent the question on here), use the catalog it just took; do not take it again. Before its first read, settle which Salesforce connector to use: one connector is named in a plan line; with more than one, ask which, listing each by its name, and record the choice with the org Id (`ftk_config.py set-org <org-id> --connector "<name>"`). Any org may be read and built in, production included; every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

- No org connected (chat without a Salesforce connector): say so first (Where it runs, above), including that reuse against the org was not checked, keep going, and mark every Salesforce target in the design `verify`.
- Record the org's Id and name in the project config before the plan.

### 3b. Org type and the conversion extension, before conversion is planned

Read `conversion` in the catalog org-catalog just wrote ([_shared/standards/org-types-and-households.md](_shared/standards/org-types-and-households.md)): the org type (NPSP, Nonprofit Cloud, Sales Cloud) and, for the first two, whether the Flow Tool Kit extension is installed and wired in. Adding a Contact to an Account means something different in each, so no conversion is planned (and no household, Account or Add to Account value is chosen) until the type is known. Unknown, with an org connected and a form that saves people: ask which one after the draft (step 8): it blocks the conversion. No org connected: assume regular Salesforce, say so, and check when one is.

What each answer means for the plan is the same standard's (sections 1 to 4). Extension missing: it is strongly recommended, with the install plan's link, and asked after the draft (A. Install it first, recommended, B. Build my own conversion); installed but not wired in: say so, with the fix; declined: no people conversion is set, said once and never asked again.

### 4. Setup answers, once per org

**How to reach the org is never one of these, and a login never comes through the conversation.** No question, choice or Other line asks for, offers or accepts an auth URL, password, token, session id or consumer key or secret, even when the request names an org and says to build in it. The org is reached through the person's own connector in chat, or the CLI in Claude Code: say which in one line. One pasted anyway is not used or repeated, and the person is told to revoke it ([_shared/standards/asking.md](_shared/standards/asking.md), Never a credential in the conversation).

Settle these only when the project config has no answer for this org, and never as a round of their own. Take each default, name the defaults in one line of the plan as assumptions the person can correct, and go on (nothing reaches the org before the person has seen the design). None of them blocks a draft or the template's build. One that a later step cannot take as a default (the audience, when guest or portal access is set up) is asked when that step runs. The options and the default of each, for the assumption line:

1. **Edition.** "Which Flow Tool Kit edition is this org on? A. Paid: forms on Contact, Account and your objects, mapped with Form Builder (recommended if you are not sure) B. Free: forms on Form Submission", then Other and Additional information. No default can be read from the org: sandboxes and scratch orgs always run without limits, so the edition that matters is production's. If they do not know, use **paid** and mark it `assumed` in the config; their license page or Flow Tool Kit support can confirm.
2. **Audiences.** "Who fills in forms in this org? Pick all that apply. A. The public, on a site B. Signed-in site users C. Your staff, inside Salesforce", the option the request and the catalog point to first and marked recommended (a template on a site page suggests the public).
3. **Brand kit.** An artifact titled `<Organization> brand kit` in the Claude account that is logged in, never in the org: the link in the project config, else this account's artifacts by that title ([_shared/standards/brand-kit.md](_shared/standards/brand-kit.md), A new design with no brand named). **One found:** name it and ask whether to use it, one line that blocks nothing: beside step 2's look question, else under the draft. **More than one fits: ask which**, the same way; never guess, and never put a kit on a form without a yes. **None chosen or found:** asked in the first round, never a default: a website in the request or its source is the kit's starting point (**brand-kit** runs from it first, said in the first reply); with none, "A brand kit for this form? A. Make one from your website (recommended): tell me its address B. No kit: your original's look, else the default", beside step 2's look question, else with the plan (after an open question's answer), before anything is drawn. One not listed or not opening may be in another Claude organization: take its link or kit file, and never look in the Salesforce org instead. An older kit file in the org (the catalog's `brand_kit.older_files`) is brand-kit's one offer, after the draft.

Save the answers to the project config right away. What they drive:

| Answer | Drives |
|---|---|
| Edition | The mapping preference in form-migrate, form-design, build-form-component, build-template and new-mapping-flow. **Paid:** forms on the target object, mapped with Form Template Mapping. **Free:** forms on Form Submission fields, mapped in the conversion flow's Transform. Full standard: `_shared/standards/mapping-preference.md` |
| Audiences | Guest: flow-access-fix for the guest user (and its system-mode copies for Save Progress, Stages and resume), sf-guest-audit, and the guest form rules in references/guest-and-portal.md. Portal: flow-access-fix for the portal profile or permission set. Internal: no site steps |
| Brand kit | Use: form-design reads it from its artifact and styles from it. Update or new: run **brand-kit** now, before design, so the kit is published when confirmed and never waits for the form. No, the person's answer: no brand-kit run; form-design takes the source document's colors, logo and fonts when it has them, else the default style |

**A PDF source:** before this round, run form-migrate's fillable check (`python3 <form-migrate folder, beside this one>/scripts/pdf_text.py --check <file>`, as its own command, the one thing run before step 2's look question) and say its line in this first reply: a flat PDF "has no fillable boxes"; a fillable one, its field count. **A fillable PDF that pypdf can read is read now and its read confirmed in this same message, beside the look question:** the pages, the count and its split, "is this right?", then the look. One message, no second round, and no design before both are answered. pypdf needed: the install offer goes beside the look question (alone when the look is said), and nothing is read until it is answered.

**A guest or portal audience:** read [references/guest-and-portal.md](references/guest-and-portal.md) before the plan and carry its points into it: conditional payment and the read access it needs, links that fill in fields, and publishing an LWR site after every package upgrade or component change.

### 5. Design systems, once per account

form-design and design-to-blocks draw with the person's own copies of the **FlowToolKit Forms** and (when the request involves a site) **FlowToolKit Site Blocks** design systems. The kits ship inside the plugin, in its **ftk-design-system** skill: nothing to download or attach. Before installing or drawing with one, load `flow-tool-kit:ftk-design-system` with the Skill tool; in chat, read its SKILL.md. If the project config has no link for one that this request needs, install it now, following [references/design-systems.md](references/design-systems.md). `scripts/ds_install.py status` reports the version this plugin ships, checks the bundled files, and compares the installed design system's version. `scripts/ds_install.py prepare` copies a kit out of the plugin and plans the calls for Claude Code or chat. Install Forms before Site Blocks, which links to it. Save each link to the project config. Never point at a design system on someone else's account.

### 6. Show the plan

Classify the request with the routing table below, then state a short plan in plain words: one line per step, what it produces, and where it runs (chat or Claude Code). The person does not need the skill names. On a clear request, state the plan and start step 7 in the same reply, inviting corrections without waiting for them. The only answer to wait for before the plan is step 2's one question (the look of a source form, or an open request's use), and a fillable PDF's read in the same message. An example: [references/building-practices.md](references/building-practices.md), The plan.

### 7. Run the skills in order

Run each step's skill and read that skill before starting it (load it as a skill; see The rest of this plugin). After each step, show what it produced in a few lines and carry on; stop for an answer only where step 8 says the build is blocked, or where a change in the org needs its yes. Nothing reaches the org until the person has seen the design.

### 8. Draft first, then only what blocks the build

Right after form-migrate (or brief mode), go straight on to form-design in the same reply and draw. Whatever a complete Form Template needs that the source, the brief, the org and the project config did not give is taken as form-design's recommendation (its references/before-drawing.md, step 8), without asking: the confirmation's idea and tone, who gets the emails and who sends them, any staff notice, Save Progress and the resume link, the logo and banner, the program, who reviews, the build mode, form-migrate's questions.md, and anything else. Write each to the plan's `intake` (`intake.gap`, `intake.program`, `intake.build_mode`) as a default taken. Two things are not gaps and are never assumed: the look of a source form (asked in step 2; its answer is `intake.source_fidelity`) and the confirmation of a fillable PDF's read. Nothing else is asked before the draft, except the brand kit (step 4) and what stops the source or the org from being read.

Then show the draft and list every one of those as an assumption the person can correct in a line ([_shared/standards/asking.md](_shared/standards/asking.md), Draft first). **Ask only what blocks the build**, after the draft and only when it is real for this form; the list, with what refuses each one, is What blocks the build in the same standard: a section that matches a component in the org, an unknown org type or a missing NPSP or Nonprofit Cloud extension on a form that saves people, a shared component changed in place. New fields are the build's own yes, and a placeholder in an email is asked when the emails are built. Nothing blocks: end on the draft, its assumptions and the next step in one line. No round of questions about the gaps before the draft, none after it. The build itself is still its own yes (Changes in the org).

## Routing

| The request | Steps, in order |
|---|---|
| Convert a FormAssembly form (link, export, or a whole account) | A whole account in chat: formassembly-capture's chat line is the reply, with no catalog and no access question. Otherwise org-catalog, form-migrate (one form) or formassembly-capture (whole account), brand-kit if chosen, form-design, build-template, build-form-component where a section needs a component, new-mapping-flow, build-email-templates, flow-access-fix for guest or portal |
| Convert a Google Form, Microsoft Form, PDF or web page | org-catalog, form-migrate, then as above from brand-kit |
| A described form, no source ("a three-page form with...", "design a grant application on Outbound Funds") | org-catalog, **brief mode** ([references/brief-mode.md](references/brief-mode.md)) which writes `ir.json` through form-migrate's manual adapter, then as above from brand-kit |
| Clean up, redesign or merge existing Form Templates | org-catalog, form-migrate (Form Template source), form-design, build-template, field-audit |
| Make forms into reusable form components | org-catalog, form-migrate per form, build-form-component (boundaries and reuse), build-template's review pass |
| The build approach is open ("a screen flow for sign-ups", "a new flow form", "we need a form for our food pantry in Salesforce", "a page where families update their info", with no source form) | Step 2's one question, before any catalog, and route from the answer yourself: the questions, their options and each route are in [references/open-approach.md](references/open-approach.md) |
| Advice: what to use, what chat or Claude Code can do, what I can see from here, with no build asked for | Step 2, Advice: the answer first, no catalog |
| A reusable block of questions, a Repeater or a Table ("can we build a form component?", "what reusable pieces do we already have? I don't want to rebuild the address block", "let families add everyone in the household", "show the shifts as a table") | org-catalog, then build-form-component, or repeating-data for repeating rows (it hands over to build-repeater or build-table: load `flow-tool-kit:build-repeater` or `flow-tool-kit:build-table` with the Skill tool; in chat, read its SKILL.md) |
| Build, rebuild or check a Form Template from an approved design | org-catalog, build-template, then the steps after it above |
| One section of an existing form needs org data or a custom control ("applicants pick their school from our Accounts", "branch on whether they already have a membership", "a running total as people pick tickets") | org-catalog, then build-flow-section (records, branching, several steps) or build-custom-lwc (a live total, a widget) straight away; no redesign unless the form does not exist yet |
| Save answers to records ("it should create or update the Contact", "the submissions just sit there"), even when the form already has a conversion rule, or fix a conversion | new-mapping-flow first: it counts how many fields reach the record and names the packaged route; org-catalog when its catalog is missing or old |
| Build a site page with this form | org-catalog, the form route above if the form is not built yet, design-to-blocks, build-site-pages, flow-access-fix and sf-guest-audit for guest |
| A form on a record page | org-catalog, new-record-page-form |
| "Access" errors on a form or flow | flow-access-fix |
| Document what a template uses | field-audit |
| Put a Form Builder metadata form or component into the project (version it, review it, move it to another org) | org-catalog, pull-form |
| A step a flow cannot do well (aggregate totals, parsing, matching many records, an outside call) | new-invocable, from build-flow-section or new-mapping-flow when one of their flows needs it, or on its own |
| Only a brand kit (collect, update or keep the organization's look) | brand-kit; org-catalog only when its pictures go into an org |
| Only emails for a form that is already built (confirmation, Save Progress, resume link, staff notice) | org-catalog, build-email-templates |
| Check a client's guest exposure (what the public can reach through their sites) | sf-guest-audit |
| A site page with no form (a landing page, program page or listing) | org-catalog, brand-kit if chosen, design-to-blocks, build-site-pages, sf-guest-audit when guests see records |

A request that matches two rows runs both, sharing their common steps once. When it is unclear whether the request is about a form or about a site, that is step 2's one question, for example "What should I build? A. A form or flow in Salesforce (recommended) B. Website pages, UX and UI design", and pick the route from the answer.

## The rest of this plugin

Every other Flow Tool Kit skill is yours to use without the person naming it. Pick the next one from the conversation and load it yourself: in Claude Code, load `flow-tool-kit:<name>` with the Skill tool, at every step of the route, including a hand-off from one skill to the next; in chat, read its `SKILL.md` in the sibling skill folder. Never read a skill's SKILL.md as a plain file in Claude Code, and never skip the skill a step needs: a skill read as a file, or not loaded, runs none of its own checks. Never ask whether to use a skill, never name one in a question, and never offer one as a choice; when the request is genuinely unclear, ask about the use case in plain words (step 2) and choose from the answer.

**Skill names never reach the person**: not in an answer, a plan, a question, a next step or a file they read. Say what happens ("I build the section, then a flow saves each reference"), never which skill does it, unless the person named the skill first.

Which skill covers which need, when the next step is not in the routing table: [references/skills-by-need.md](references/skills-by-need.md).

## Confirm, don't ask

Show what you extracted or planned, for the person to correct, and go on. Do not ask them to supply what you can read from the source, the org or the brief. House standards are applied, never asked. Examples: [references/building-practices.md](references/building-practices.md).

- Ask only what blocks the build (step 8). The edition, the audiences, which records the answers create, who signs and a choice between two valid designs are assumptions, shown for correction. A question that is asked is multiple choice with the recommended option first, an Other choice and an optional Additional information line ([_shared/standards/asking.md](_shared/standards/asking.md)).

## Building practices

Look before building (every section is marked reuse, extend or new, and the person chooses; never reuse silently), sections local first, draw before building, and describe everything you create (`_shared/standards/documentation.md`). The detail of each, and the hand-off of a section form-design marked `flow-section` or `custom-lwc`: [references/building-practices.md](references/building-practices.md), read when the design has such a section.

## Done when

- Step 2's one question (with a fillable PDF's read, or the copy of a form link in chat) came first and once, with no catalog and no drawing before it; an advice question was answered before anything was asked.
- The plan was shown and confirmed, and every step in it ran or was handed over with the reason (for example, "needs Claude Code").
- The draft came first, every gap was taken as its recommendation and listed as an assumption, and nothing was asked but what blocks the build.
- The project config holds this org's edition, audiences and brand kit choice, and this account's design system links.
- In chat: the form is built or its yes is asked, and the person has `plan.json`, the canvas link, the project config file, and a list of what chat does not do yet, each with how it gets done.

## Common mistakes

What to do instead of each: [references/common-mistakes.md](references/common-mistakes.md). Read it when a run went wrong or the person corrects a step.
