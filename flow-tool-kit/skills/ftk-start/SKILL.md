---
name: ftk-start
description: The front door for Flow Tool Kit (FTK) forms in Salesforce: load it first, before any text, whenever someone wants a form built, converted, designed or changed, even when they never say Flow Tool Kit or Form Template, or names Flow Tool Kit forms. Use for "let's add this form to Salesforce", "can we convert this form?", a PDF, Word file, screenshot or photo of a form, a FormAssembly, Jotform, Google Forms or other web form link, a new form template, flow form or form component, an intake, application, registration or sign-up form, a Repeater or Table, a mockup before building, or "can you see my Salesforce org from here?". Experience Cloud site pages go to sites-start.
---

# FTK Start

The entry point for building on Flow Tool Kit, and the first skill to load for any form request, whether or not the person says Flow Tool Kit. A person asks in their own words; this skill settles the few things only they can answer, states a short plan, and then runs the specialist skills in the right order itself.

It decides **what happens and in what order**; the specialist skills own the detailed work and their rules, never redone here.

## Where it runs

**Which surface, before the first reply.** The claude.ai app (web, desktop or phone) is **chat**, also when it has a shell, Python, a working folder, a cloud workspace, web tools, or notes that say it is built on Claude Code. **Claude Code** is the terminal, an IDE, or claude.ai/code, when the session's own instructions say so. Two signs disagree, or you are not sure: it is **chat**. Never decide it from a tool, a shell or a path alone ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**In chat, read one page per command,** several commands in one step, and never open a file a cut output was kept in (the same standard, Reading the plugin's pages in chat).

**Never clone the plugin** or its skills in chat: help with a companion skill or Project instructions (`_shared/standards/asking.md`, The plugin itself).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Surface | What works |
|---|---|
| claude.ai chat (code execution on) | Everything up to an approved design: the org's component library (with a Salesforce connector), design system install from the plugin's own files, reading a saved source or a brief, brand kit, `plan.json` and the review canvas. Then the build, through the connector, in any org after a yes that names it: what chat builds is What chat builds in `_shared/standards/org-connector.md` |
| Claude Code (local or on the web) with the Salesforce CLI | All of the above, plus what only a deploy does: metadata form components, Form Labels, custom LWCs, Apex, site pages, and the headless checks |

**In chat, what chat builds.** A form's first canvas needs none of it: never read that page before one. Before a reply says what chat can build (a build, an answer, a hand-off), read What chat builds in `_shared/standards/org-connector.md` and say the case that fits, nothing wider. Chat comes first: never send the person to Claude Code for something chat can do. A route that is not on yet is said plainly ("Not from chat yet: adding that choice."), with how it gets done. What chat does not do at all is named, with `plan.json` and the project config file, which build in Claude Code without edits.

**In chat, the reply says the run's lines, as printed** (`_shared/standards/asking.md`, The reply says the run's lines): its first line is the printed one, and every count and ask is a printed line. **In chat, no note to yourself** ("Same fix as before"), before the first step either: it becomes the reply's first line. **No long dash** in anything the person reads: a colon, a comma or a new sentence.

**In chat, no Salesforce connector on.** The first reply says so first, in your own words, with what chat can still do and how to connect (`_shared/standards/org-connector.md`, No Salesforce connector on in this chat). Look first: a connector is told by its tools (`discover`, `describe`, `dispatch`), never its name, and listed tools count before they are loaded. Never search the directory for, suggest or turn on a connector, and never call claude.ai's own Salesforce suggestion theirs. Then go on with the request: the design needs no org.

**In chat, a live form link.** The conversion starts from the pasted link, whatever the builder, read whole before the look question, never after it: a public FormAssembly form is fetched by the chat's code first; otherwise, or when that cannot reach it, open it in Claude in Chrome, checked first (off: say how to turn it on, beside the look question when the look is not said, and stop). Never ask anyone to download, save or attach the page. The only fallback is pasting the questions and choices. Say the conversion in one line, what the form creates in Salesforce (`_shared/standards/asking.md`, A form link in chat).

## The run

### 1. Read the project config

Read `flow-tool-kit.json` at the project root (format: `_shared/standards/project-config.md`): the answers from earlier runs, the edition, audiences and brand kit choice for each org, the link to its brand kit, and the links to this account's design systems. In chat: from a canvas link (form-design's chat.md), the attached files or the claude.ai Project. Anything already answered is used, not asked again.

**Memory and earlier conversations are hints, not facts.** Memory, an earlier chat or Project notes may say how this person worked before. Never take any of it silently: say the key choices first in the assumptions, for the person to correct: which org and connector, which form or project, a standalone form or a step in a flow, and who fills it in. On an open request the remembered answer is the best guess of step 2's one question; an advice question needs none. Never skip that question, or one that blocks the build, because memory had an answer. The project config's org-level answers (edition, the org's audiences) still stand; this form's audience and whether it stands alone come from this request or that one confirming line.

`scripts/ftk_config.py` reads and writes it in chat and Claude Code: `missing`, `set-org`, `set-design-system`, `validate`.

### 2. Sort the request, before any org read or question

Decide which it is first; with no source form, `python3 _shared/lib/patterns.py --brief "<the description>"` prints `first_reply`, which decides.

| The request | The first reply |
|---|---|
| **Advice**: the answer needs no read of their org ("should this be a repeater or a table?", "can you see my org from here?", "what would need Claude Code?") | Answer first: the recommendation, the reason, and the assumption you made in one line. No org-catalog, no setup answers, no question before the answer. For Repeater or Table, load `flow-tool-kit:repeating-data` with the Skill tool (in chat, read its SKILL.md) and use its rule. End with one line offering the next step. Nothing is built and no file is written until they take it |
| **A source form whose look is not said**: a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form or an existing Form Template to clean up came with the request, vague or clear, and the request does not say whether to keep its look | **One** plain question, the look, and the turn ends there: "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?", naming the real source. A. Look like your original (recommended) B. Optimised for Flow Tool Kit. Exactly these two options, no Other. It takes the place of the open request's question, so there is one round, never two. No org-catalog and no drawing before the answer; a form link is read whole before it. Beside it, in the same message, only a fillable PDF's read, stated (the answer confirms it), and what stops the source or the org from being read (no pypdf, Chrome off). Asked once in a conversation; not asked when the request, or an earlier answer, says which (`_shared/standards/asking.md`, With a source form) |
| **Open**: there is no source form, and what the form is for, or how people use it, is not said ("can we build a new form template?", "a new flow form") | **One** plain question about the use case, multiple choice, the best guess first and marked "(recommended)", and the turn ends there. Never a second question beside it. No org-catalog before it, and nothing asked about edition, audience, org, source or the brand kit (under the draft, step 4). Which question: [references/open-approach.md](references/open-approach.md) |
| **Clear**: everything else (a source form whose look is said included), and either question once it is answered | Steps 3 to 7 in this reply: the plan and the first skill started; a form's org work after its first canvas (step 3) |

"What do we already have?" asks about the org: a clear request, never advice. An answered open question goes straight to the plan and the next skill in the same reply, with no question before the draft. What a later step needs (the org, the edition, the audience) is read from the component library or the project config, taken as its default, or asked when that step runs.

**A found kit is asked under the draft, never before it.** When the request names the organization, look for its kit in the first reply (step 4) and draw with the plain look: its question, the form's own organization's too, is the first canvas's one ask, and the kit goes on only on a yes.

### 3. The org's component library, after the first canvas

**A form build never queries the org before its first canvas** (components, fields, templates). In chat, the "<Org> component library" artifact (ftk-design-system's references/org-components.md) is no org query, and it is one org's: look for it only once the org is known (named in the request or the project config), while the look question is out. Found: its `org-components.json` and `fields.json` go to the design before it draws, with how long since its last refresh. None: once "All sections drawn", say once, "This org has no component library yet. Want me to generate one from your org, so these forms reuse your existing form components and fields?" With no org known, say nothing about a library: the offer waits for the org. The org is read only after a yes (the library's pull). A same-name template: the library's when it lists templates, else build-template's check at the yes to build. Org-only requests ("what components do we have?") may read the org (org-catalog; one that already ran in this conversation is used) and offer the library too. In Claude Code, org-catalog runs here, after the first canvas. Never before step 2's one question (the look of a source form included), and never for an advice question. Before the first org read, settle the connector: one is named in a plan line; with more than one, ask which, by name, and record it with the org Id (`ftk_config.py set-org <org-id> --connector "<name>"`).

- No org connected (chat with no Salesforce connector): say so first (Where it runs), and that reuse against the org was not checked, keep going, and mark every Salesforce target in the design `verify`.
- Record the org's Id and name in the project config once it is named; a first canvas never waits for it.

### 3b. Org type and the conversion extension, before conversion is planned

Read `conversion` in the catalog ([_shared/standards/org-types-and-households.md](_shared/standards/org-types-and-households.md)): the org type (NPSP, Nonprofit Cloud, Sales Cloud) and, for the first two, whether the Flow Tool Kit extension is installed and wired in (read with the fields). Adding a Contact to an Account means something different in each, so no conversion is planned until the type is known. Unknown, with an org connected and a form that saves people: ask which one after the draft (step 8): it blocks the conversion. No org connected: assume regular Salesforce, say so, and check when one is.

What each answer means for the plan is the same standard's (sections 1 to 4). Extension missing: it is strongly recommended, with the install plan's link, and asked after the draft (A. Install it first, recommended, B. Build my own conversion); installed but not wired in: say so, with the fix; declined: no people conversion is set, said once and never asked again.

### 4. Setup answers, once per org

**How to reach the org is never one of these, and a login never comes through the conversation.** No question, choice or Other line asks for, offers or accepts an auth URL, password, token, session id or consumer key or secret, even when the request names an org and says to build in it. The org is reached through the person's own connector in chat, or the CLI in Claude Code: say which in one line. One pasted anyway is not used or repeated, and the person is told to revoke it (`_shared/standards/asking.md`, Never a credential in the conversation).

Settle these only when the project config has no answer for this org, and never as a round of their own. Take each default (the brand kit has none: 3), name the defaults in one line of the plan as assumptions the person can correct, and go on. None of them blocks a draft or the template's build. One that a later step cannot take as a default (the audience, when guest or portal access is set up) is asked when that step runs. The options and the default of each, for the assumption line:

1. **Edition.** "Which Flow Tool Kit edition is this org on? A. Paid: forms on Contact, Account and your objects, mapped with Form Builder (recommended if you are not sure) B. Free: forms on Form Submission", then Other and Additional information. If they do not know, use **paid** and mark it `assumed` in the config.
2. **Audiences.** "Who fills in forms in this org? Pick all that apply. A. The public, on a site B. Signed-in site users C. Your staff, inside Salesforce", the likeliest first, marked recommended.
3. **Brand kit.** The "<Organization> brand" design system in the Claude account that is logged in, never in the org, made once per organization and reused: looked up once (the link in the project config, else this account's artifacts by that title; [_shared/standards/brand-kit.md](_shared/standards/brand-kit.md), Its own step). **One found:** a question, never "I'll use it unless you say otherwise": the form's own organization's, "Use your <Organization> brand kit as is, or a custom design for this form?"; another's, whether to use it; either as the first canvas's one ask, never in the first reply. **More than one fits: ask which**, the same way; never guess, and never put a kit on a form without a yes. **None found:** nothing before the draft, and **brand-kit never runs inside a build**: the first canvas has the plain look, and under it, once, form-design's offer to make the kit as its own step (a website in the request or its source is its starting point). One not listed or not opening may be in another Claude organization: take its link or kit file, and never look in the Salesforce org instead.

Save the answers to the project config right away. What they drive:

| Answer | Drives |
|---|---|
| Edition | The mapping preference in form-migrate, form-design, build-form-component, build-template and new-mapping-flow. **Paid:** forms on the target object, mapped with Form Template Mapping. **Free:** forms on Form Submission fields, mapped in the conversion flow's Transform. Full standard: `_shared/standards/mapping-preference.md` |
| Audiences | Guest: flow-access-fix for the guest user (and its system-mode copies for Save Progress, Stages and resume), sf-guest-audit, and the guest form rules in references/guest-and-portal.md. Portal: flow-access-fix for the portal profile or permission set. Internal: no site steps |
| Brand kit | Use: form-design reads it from its artifact and styles from it. Update, new or a custom design: **brand-kit** as its own step after the first canvas, restyled once the kit is published. No, the person's answer: no brand-kit run; form-design takes the source document's colors, logo and fonts when it has them, else the default style |

**A PDF source:** before this round, run form-migrate's fillable check (`python3 <form-migrate folder, beside this one>/scripts/pdf_text.py --check <file>`, its own command): a flat PDF "has no fillable boxes". **A fillable PDF that pypdf can read is read now, by step 8's `first_pass.py` command without `--read-confirmed`** (its STOP line is a wait, never a failure), confirmed in this same message, by the look's answer: its READ line, the one count, then the look (look said: "Is that right?"). No design before the answer. pypdf needed: the install offer goes beside the look question (alone when the look is said), and nothing is read until it is answered. In chat, load the canvas tools (ToolSearch, artifacts) while the question is out.

**A guest or portal audience:** read [references/guest-and-portal.md](references/guest-and-portal.md) before the build is planned, never before a first canvas, and carry its points into that plan: conditional payment and the read access it needs, links that fill in fields, and publishing an LWR site after every package upgrade or component change.

### 5. Design systems: none for a canvas

form-design draws with **FlowToolKit Forms**, this plugin's one design system. A canvas writes the kit's own files into itself, so drawing never installs, updates or looks for a design system. Only when the person wants to use a design system themselves, load `flow-tool-kit:ftk-design-system` with the Skill tool (in chat, read its SKILL.md) and follow [references/design-systems.md](references/design-systems.md): `scripts/ds_install.py decide` finds their copy by link or by title and type, and a copy that exists is updated in place, same link, never a second one. Never point at a design system on someone else's account.

### 6. Show the plan

Classify the request with the routing table below, then state a short plan in plain words: one line per step, its result and where it runs (chat or Claude Code). On a clear request, start step 7 in the same reply; the plan comes after the reply's printed first line, inviting corrections. The only answers to wait for before the plan are step 2's (the look of a source form, or an open request's use) and a fillable PDF's read in the same message. An example: [references/building-practices.md](references/building-practices.md), The plan.

### 7. Run the skills in order

Run each step's skill, loaded before it starts (The rest of this plugin). After each step, show what it produced in a few lines and carry on; stop for an answer only where step 8 says the build is blocked, or where a change in the org needs its yes. Nothing reaches the org until the person has seen the design.

### 8. Draft first, then only what blocks the build

**In chat, the first command after the look answer** is `python3 <form-design folder>/scripts/first_pass.py _forms/<slug> --pdf <the upload> --read-confirmed "<their words, a fillable PDF only>"`, the read in one command (another source: form-migrate or brief mode writes `ir.json`, a link's in the first reply; no `--pdf`). Then go straight on to form-design in the same reply and draw: it reads its spec guide, writes the short spec that `spec_plan.py` expands into `plan.json`, and draws it to "All sections drawn" (its references/chat.md); then step 3. In Claude Code: form-migrate, then form-design. Whatever a complete Form Template needs that the source, the brief, the org and the project config did not give is taken as form-design's recommendation, without asking (in chat the run takes them; Claude Code: its references/before-drawing.md, step 8): the confirmation, the emails, Save Progress, the logo and banner, the program, who reviews, the build mode, form-migrate's questions.md, and anything else. Write each to the plan's `intake` (`intake.gap`, `intake.program`, `intake.build_mode`) as a default taken. Two things are not gaps and are never assumed: the look of a source form (asked in step 2; its answer is `intake.source_fidelity`) and the confirmation of a fillable PDF's read. Nothing else is asked before the draft, except the brand kit (step 4) and what stops the source or the org from being read.

Then show the draft and list every one of those as an assumption the person can correct in a line (`_shared/standards/asking.md`, Draft first). **Ask only what blocks the build**, after the draft and only when it is real for this form; the list, with what refuses each one, is What blocks the build in the same standard: a section that matches a component in the org, an unknown org type or a missing NPSP or Nonprofit Cloud extension on a form that saves people, a shared component changed in place. New fields are the build's own yes, and a placeholder in an email is asked when the emails are built. Nothing blocks: end on the draft, its assumptions and the next step in one line. No round of questions about the gaps before the draft, none after it. The build itself is still its own yes (Changes in the org).

## Routing

| The request | Steps, in order |
|---|---|
| Convert a FormAssembly form (link, export, or a whole account) | A whole account in chat: formassembly-capture's chat line is the reply, with no catalog and no access question. Otherwise form-migrate (one form) or formassembly-capture (whole account), form-design, brand-kit if chosen (after the first canvas), the library check (step 3), build-template, build-form-component where a section needs a component, new-mapping-flow, build-email-templates, flow-access-fix for guest or portal |
| Convert a Google Form, Microsoft Form, PDF or web page | form-migrate, then as above from form-design |
| A described form, no source ("a three-page form with...", "design a grant application on Outbound Funds") | **brief mode** ([references/brief-mode.md](references/brief-mode.md)) which writes `ir.json` through form-migrate's manual adapter, then as above from form-design |
| Clean up, redesign or merge existing Form Templates | form-migrate (Form Template source), form-design, the library check, build-template, field-audit |
| Make forms into reusable form components | org-catalog, form-migrate per form, build-form-component (boundaries and reuse), build-template's review pass |
| The build approach is open ("a new flow form", "a page where families update their info", with no source form) | Step 2's one question, before any catalog, and route from the answer yourself: the questions, their options and each route are in `references/open-approach.md` |
| Advice: what to use, what chat or Claude Code can do, what I can see from here, with no build asked for | Step 2, Advice: the answer first, no catalog |
| A reusable block of questions, a Repeater or a Table ("can we build a form component?", "let families add everyone in the household") | org-catalog, then build-form-component, or repeating-data for repeating rows (it hands over to build-repeater or build-table: load `flow-tool-kit:build-repeater` or `flow-tool-kit:build-table` with the Skill tool; in chat, read its SKILL.md) |
| Build, rebuild or check a Form Template from an approved design | org-catalog, build-template, then the steps after it above |
| One section of an existing form needs org data or a custom control ("applicants pick their school from our Accounts", "a running total as people pick tickets") | org-catalog, then build-flow-section (records, branching, several steps) or build-custom-lwc (a live total, a widget) straight away; no redesign unless the form does not exist yet |
| Save answers to records ("it should create or update the Contact", "the submissions just sit there"), even when the form already has a conversion rule, or fix a conversion | new-mapping-flow first: it counts how many fields reach the record and names the packaged route; org-catalog when its catalog is missing or old |
| Build a site page with this form | the form route above if the form is not built, then Sites (below) |
| A form on a record page | org-catalog, new-record-page-form |
| "Access" errors on a form or flow | flow-access-fix |
| Document what a template uses | field-audit |
| Put a Form Builder metadata form or component into the project (version it, review it, move it to another org) | org-catalog, pull-form |
| A step a flow cannot do well (aggregate totals, parsing, matching many records, an outside call) | new-invocable, from build-flow-section or new-mapping-flow when one of their flows needs it, or on its own |
| Only a brand kit (collect, update or keep the organization's look) | brand-kit; org-catalog only when its pictures go into an org |
| Only emails for a form that is already built (confirmation, Save Progress, resume link, staff notice) | org-catalog, build-email-templates |
| Check a client's guest exposure (what the public can reach through their sites) | sf-guest-audit |
| A site page with no form (a landing page, program page or listing) | Sites (below) |

**Sites:** site pages are the **Flow Tool Kit (Sites)** plugin's: load `flow-tool-kit-sites:sites-start` with the Skill tool. Not installed: say one line, "Install Flow Tool Kit (Sites) from the same marketplace for site pages.", and go on with any form part.

A request that matches two rows runs both, sharing their common steps once. Unclear whether it is a form or a site: that is step 2's one question ("What should I build? A. A form or flow in Salesforce (recommended) B. Website pages"), and route from the answer.

## The rest of this plugin

Every other Flow Tool Kit skill is yours to use unnamed. Pick the next one; load it yourself: in Claude Code, load `flow-tool-kit:<name>` with the Skill tool, at every step of the route, including a hand-off from one skill to the next; in chat, read its `SKILL.md` in the sibling skill folder. Never read a skill's SKILL.md as a plain file in Claude Code, and never skip the skill a step needs: a skill read as a file, or not loaded, runs none of its own checks. Never ask whether to use a skill, never name one in a question, and never offer one as a choice; when the request is genuinely unclear, ask about the use case in plain words (step 2) and choose from the answer.

**Skill names never reach the person**: not in an answer, a plan, a question, a next step or a file they read. Say what happens, never which skill does it, unless the person named the skill first.

Which skill covers which need, when the next step is not in the routing table: [references/skills-by-need.md](references/skills-by-need.md).

## Confirm, don't ask

Show what you extracted or planned for correction and go on; never ask what the source, the org or the brief shows. House standards are applied, never asked. Examples: `references/building-practices.md`.

- Ask only what blocks the build (step 8). The edition, the audiences, which records the answers create, who signs and a choice between two valid designs are assumptions, shown for correction. A question that is asked is multiple choice with the recommended option first, an Other choice and an optional Additional information line (`_shared/standards/asking.md`).

## Building practices

Look before building (every section is marked reuse, extend or new, and the person chooses; never reuse silently), sections local first, draw before building, and describe everything you create (`_shared/standards/documentation.md`). Details, and the hand-off of a `flow-section` or `custom-lwc` section: `references/building-practices.md`, read when the design has such a section.

## Done when

- Step 2's one question (with a fillable PDF's read stated, or Claude in Chrome for a form link in chat) came first and once, a found kit's as the first canvas's one ask, with no org read and no drawing before it; an advice question was answered before anything was asked.
- The plan was shown for correction, and every step in it ran or was handed over with the reason ("needs Claude Code").
- The draft came first, every gap was taken as its recommendation and listed as an assumption, and nothing was asked but what blocks the build.
- The project config holds this org's edition, audiences and brand kit choice, and this account's design system links.
- In chat: the form is built or its yes is asked, and the person has the canvas link and what chat does not do yet, each with how it gets done. Files only when they ask.

## Common mistakes

What to do instead of each: [references/common-mistakes.md](references/common-mistakes.md). Read it when a run went wrong or the person corrects a step.
