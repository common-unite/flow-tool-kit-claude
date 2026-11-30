---
name: ftk-start
description: The front door for Flow Tool Kit (FTK) in Salesforce: load it first whenever someone wants a form built, converted, designed or changed, even when they never say Flow Tool Kit or Form Template, and whenever a request names Flow Tool Kit. Use for "let's add this form to Salesforce", "can we convert this form?", "build a form template out of this PDF", a Word document, screenshot or photo of a form, a FormAssembly, Jotform, Google Forms or other web form link, a new form template, flow form or form component, an intake, application, registration or sign-up form, a Repeater or Table, a page where people update their details, or a mockup before building. Reads the org and runs the other skills in order.
---

# FTK Start

The entry point for building on Flow Tool Kit, and the first skill to load for any form request, whether or not the person says Flow Tool Kit. A person asks in their own words; this skill reads the org, settles the few things only they can answer, states a short plan, and then runs the specialist skills in the right order itself. They never need to know, or be asked about, the other skill names.

It decides **what happens and in what order**. The specialist skills do the detailed work, and each one owns its own rules; never redo their steps here.

## Where it runs

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first, and builds go to a sandbox or scratch org, never a live org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Surface | What works |
|---|---|
| claude.ai chat (code execution on) | Everything up to an approved design: org catalog (with a Salesforce connector), setup questions, design system install from the plugin's own files, reading a source or a brief, brand kit, `plan.json` and the review canvas. With a Salesforce connector that can create records, the Form Template records too, except a draft that needs new fields the org lacks: that whole build is handed to Claude Code before anything is written |
| Claude Code (local or on the web) with the Salesforce CLI | All of the above, plus everything that deploys metadata: new fields, metadata form components, Flow Sections, custom LWCs, conversion flows, email templates, site pages, access fixes |

In chat, say plainly which steps of the plan need Claude Code, and hand over `plan.json` and the project config file: the same files build there without edits.

**Depends on the Salesforce connector in chat.** Designing against what the org already has (org-catalog) needs the Salesforce connector set up first. Without it, say in one plan line that reuse against the org was not checked.

## The run

### 1. Read the project config

Read `flow-tool-kit.json` at the project root (format: `_shared/standards/project-config.md`). It holds the answers from earlier runs: the edition, audiences and brand kit choice for each org, and the links to this account's design systems. In chat, look for it among the files attached to the conversation or the claude.ai Project. Anything already answered is used, not asked again.

**Memory and earlier conversations are hints, not facts.** claude.ai memory, a previous chat or notes in the Project may say how this person worked before ("staff-only, paid, standalone"). Before acting on any of it, confirm the key choices in one quick line: which org and connector, which form or project, a standalone form or a step in a flow, and who fills it in. For example: "Last time this was a staff-only standalone form in your live org; still right?" Never skip a question because memory had an answer. The project config's org-level answers (edition, the org's audiences) still stand; this form's audience and whether it stands alone come from this request or that one confirming line.

`scripts/ftk_config.py` reads and writes it the same way in chat and Claude Code: `missing <org-id> [--site]` lists what is still to ask or install, `set-org` saves the answers (it turns a 15-character org Id into the 18-character key), `set-design-system` saves a link, and `validate` checks the file.

### 2. Run org-catalog first, every time

Run the **org-catalog** skill before any planning or design, on every request, even when a catalog file exists: the org may have changed since. Before its first read, settle which Salesforce connector to use: one connector is named in a plan line; with more than one, ask which, listing each by its name, and record the choice with the org Id (`ftk_config.py set-org <org-id> --connector "<name>"`). A live org's connector is for reads only; builds go to a sandbox or scratch org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)). It lists the org's Form Components, Form Templates and their sections, the sections that repeat, the mapped forms per object, a saved brand kit, and the installed platforms (Outbound Funds, Nonprofit Cloud).

- No org connected (chat without a Salesforce connector): say so in one plan line, including that reuse against the org was not checked, keep going, and mark every Salesforce target in the design `verify`. The design is still complete; the targets are checked when an org is connected.
- Record the org's Id and name in the project config before the questions.
- When org-catalog already ran in this conversation (the person asked it first and it sent the question on here), use the catalog it just took; do not take it again.

### 2b. Org type and the conversion extension, before conversion is planned

Read `conversion` in the catalog org-catalog just wrote ([_shared/standards/org-types-and-households.md](_shared/standards/org-types-and-households.md)): the org type (NPSP, Nonprofit Cloud, Sales Cloud) and, for the first two, whether the Flow Tool Kit extension is installed and wired in. Adding a Contact to an Account means something different in each, so no conversion is planned (and no household, Account or Add to Account value is chosen) until the type is known. Unknown: ask which one, in the same round as the setup questions.

- **NPSP or Nonprofit Cloud, extension missing:** strongly recommend installing it first, with the install plan's link, as the standard words it, and put that in the setup round as a question (A. Install it first, recommended, B. Build my own conversion). A "build my own" answer is saved as `intake.conversion_extension` = `declined` in the plan, and never asked again.
- **Extension installed but not wired in:** say so and name the fix (the standard, section 1).
- **Declined:** the skills build the template, pages and sections only, set no people conversion, and say once that the conversion is the partner's to build.
- **Any other org (regular Salesforce):** the skills set Account conversion plus Contact 1 Add to Account (and Contact 2 for more people), which only puts the Contact on that Account, and no householding and no household name question.

### 3. Setup questions, once per org

Ask only when the project config has no answer for this org. On a clear request, do not stop for them: take each default, name the defaults in one line of the plan as assumptions the person can correct, and go on (nothing reaches the org before the person has seen the design). Otherwise ask them in one round, multiple choice, each with what was found and the recommended option first ([_shared/standards/asking.md](_shared/standards/asking.md)), so the person can take every default with one reply:

1. **Edition.** "Which Flow Tool Kit edition is this org on? A. Paid: forms on Contact, Account and your objects, mapped with Form Builder (recommended if you are not sure) B. Free: forms on Form Submission", then Other and Additional information. No default can be read from the org: sandboxes and scratch orgs always run without limits, so the edition that matters is production's. If they do not know, use **paid** and mark it `assumed` in the config; their license page or Flow Tool Kit support can confirm.
2. **Audiences.** "Who fills in forms in this org? Pick all that apply. A. The public, on a site B. Signed-in site users C. Your staff, inside Salesforce", the option the request and the catalog point to first and marked recommended (a template on a site page suggests the public).
3. **Brand kit.** If org-catalog found a saved kit (style defaults with a brand color or default logo, or a brand file in the Asset Library): "I found a saved brand kit (<colors, font, logo name>). A. Use it (recommended) B. Update it from your website C. Ignore it". If none: "A brand kit from your website (logo, colors, fonts, tone)? A. Not now (recommended) B. Yes, from your website". Default: no saved kit; the first draft still takes its colors (and logo and fonts when present) from the source document, and Flow Tool Kit's default style only when the source has none.

Save the answers to the project config right away. What they drive:

| Answer | Drives |
|---|---|
| Edition | The mapping preference in form-migrate, form-design, build-form-component, build-template and new-mapping-flow. **Paid:** forms on the target object, mapped to Form Submission fields with Form Template Mapping, and the packaged conversion flows run Apply Submission Field Maps; hand-built Transform rows only for calculated or combined values, Campaign Members and record types. **Free:** forms on Form Submission fields (free forms work only on Account, Contact, Lead, Case, Campaign, Campaign Member and the Flow Tool Kit objects), and the conversion flow's Transform maps each answer. Full standard: `_shared/standards/mapping-preference.md` |
| Audiences | Guest: flow-access-fix for the guest user (and its system-mode copies for Save Progress, Stages and resume), sf-guest-audit, and the guest form rules in references/guest-and-portal.md. Portal: flow-access-fix for the portal profile or permission set. Internal: no site steps |
| Brand kit | Use: form-design styles from the saved kit. Update or new: run **brand-kit** now, before design, so the kit is saved to the org when confirmed and never waits for the form. No: no brand-kit run; form-design takes the colors, logo and fonts from the source document when it has them (one plan line says where they came from), else the default style |

**A PDF source:** before this round, run form-migrate's fillable check (`python3 <form-migrate folder, beside this one>/scripts/pdf_text.py --check <file>`, as its own command) and say its line in this first reply: a flat PDF "has no fillable boxes"; a fillable one, its field count. When it says pypdf is needed, the install offer is one of this round's questions (the setup question with the safest default is taken as that default), and form-migrate reads nothing until it is answered.

**A guest or portal audience:** read [references/guest-and-portal.md](references/guest-and-portal.md) before the plan and carry its points into it: conditional payment and the read access it needs, links that fill in fields, and publishing an LWR site after every package upgrade or component change.

### 4. Design systems, once per account

form-design and design-to-blocks draw with the person's own copies of the **FlowToolKit Forms** and (when the request involves a site) **FlowToolKit Site Blocks** design systems. The kits ship inside the plugin, in its **ftk-design-system** skill: nothing to download or attach. Before installing or drawing with one, load `flow-tool-kit:ftk-design-system` with the Skill tool; in chat, read its SKILL.md. If the project config has no link for one that this request needs, install it now, following [references/design-systems.md](references/design-systems.md). `scripts/ds_install.py status` reports the version this plugin ships, checks the bundled files, and compares the installed design system's version. `scripts/ds_install.py prepare` copies a kit out of the plugin and plans the calls for Claude Code or chat. Install Forms before Site Blocks, which links to it. Save each link to the project config. Never point at a design system on someone else's account.

### 5. Clarify an unclear request

If the request itself is unclear (which form, what it is for, who fills it in, what should happen to the answers), ask the clarifying questions now, before planning: multiple choice, at most 4, each with your best guess as the recommended option ([_shared/standards/asking.md](_shared/standards/asking.md)). A clear request skips this step.

### 6. Show the plan

Classify the request with the routing table below, then state a short plan in plain words: one line per step, what it produces, and where it runs (chat or Claude Code). The person does not need the skill names. On a clear request, state the plan and start step 7 in the same reply, inviting corrections without waiting for them. Wait for an answer only when the request is genuinely open (step 5, or the approach row in Routing), and then ask about the use case in plain words, never whether to use a skill. Example:

> Here's how I'll do it: read your FormAssembly form (every question, choice and rule), design it as a three-page form you can review before anything is built, then build the template, the conversion to Contact and Opportunity, and guest access in Claude Code. I'm assuming the paid edition and a public site form; tell me if either is wrong. Starting with the form now.

### 7. Run the skills in order

Run each step's skill and read that skill before starting it (load it as a skill; see The rest of this plugin). After each step, show what it produced in a few lines and carry on; stop for an answer only where the next step needs a decision only the person can make. Nothing reaches the org until the person has seen the design.

### 8. The gap interview, after the source is read

Right after form-migrate (or brief mode) and before form-design, check what a complete Form Template still needs that the source, the brief, the org and the setup answers did not give, and ask **only** that, multiple choice and at most 4 a round with the rest taken as defaults listed in one line ([_shared/standards/asking.md](_shared/standards/asking.md)). Merge into this round whatever form-migrate's questions.md and org-catalog's reuse questions need at this point, so the person never gets a separate round per skill. Another short round later is fine when an answer opens a new question; never repeat anything already answered. With a source form the first round always includes "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?", naming the real source, as a plain two-way choice: A. Look like your original (recommended) B. Optimised for Flow Tool Kit; record it in `intake.source_fidelity`. The list and its defaults are form-design's (its references/before-drawing.md, step 7): the program the form serves (with its page address, so brand-kit can write in the program's voice); the build mode is not asked: metadata through Claude Code when there is a Claude Code project folder, records and JSON only when the person says prototype, try it or similar (convert-to-metadata turns it into metadata later), stated in one plan line; the confirmation message's idea and tone; who the emails go to and come from, including any staff notice; Save Progress and the resume link; the logo and banner; who reviews submissions; anything else the build needs. Write the answers to the plan's `intake` (`intake.gap`, `intake.program`, `intake.build_mode`) so form-design does not ask them again. Nothing missing: say so in a line and go on. Never design with the confirmation idea, senders, Save Progress or images unknown: this round runs after the source is read even when the setup answers said to take your recommendations, since those answered the setup questions only.

## Routing

| The request | Steps, in order |
|---|---|
| Convert a FormAssembly form (link, export, or a whole account) | org-catalog, form-migrate (one form) or formassembly-capture (whole account), brand-kit if chosen, form-design, build-template, build-form-component where a section needs a component, new-mapping-flow, build-email-templates, flow-access-fix for guest or portal |
| Convert a Google Form, Microsoft Form, PDF or web page | org-catalog, form-migrate, then as above from brand-kit |
| A described form, no source ("a three-page form with...", "design a grant application on Outbound Funds") | org-catalog, **brief mode** ([references/brief-mode.md](references/brief-mode.md)) which writes `ir.json` through form-migrate's manual adapter, then as above from brand-kit |
| Clean up, redesign or merge existing Form Templates | org-catalog, form-migrate (Form Template source), form-design, build-template, field-audit |
| Make forms into reusable form components | org-catalog, form-migrate per form, build-form-component (boundaries and reuse), build-template's review pass |
| The build approach is open ("a screen flow for sign-ups", "a new flow form", "we need a form for our food pantry in Salesforce", "a page where families update their info", with no source form) | Ask one multiple-choice question about the use case and route from the answer yourself: the question, its options and each route are in [references/open-approach.md](references/open-approach.md) |
| A reusable block of questions, a Repeater or a Table ("can we build a form component?", "what reusable pieces do we already have? I don't want to rebuild the address block", "let families add everyone in the household", "show the shifts as a table") | org-catalog, then build-form-component, or repeating-data for repeating rows (it hands over to build-repeater or build-table: load `flow-tool-kit:build-repeater` or `flow-tool-kit:build-table` with the Skill tool; in chat, read its SKILL.md) |
| Build, rebuild or check a Form Template from an approved design | org-catalog, build-template, then the steps after it above |
| One section of an existing form needs org data or a custom control ("applicants pick their school from our Accounts", "branch on whether they already have a membership", "a running total as people pick tickets") | org-catalog, then build-flow-section (records, branching, several steps) or build-custom-lwc (a live total, a widget) straight away; no redesign unless the form does not exist yet |
| Save answers to records, fix a conversion | org-catalog, new-mapping-flow |
| Build a site page with this form | org-catalog, the form route above if the form is not built yet, design-to-blocks, build-site-pages, flow-access-fix and sf-guest-audit for guest |
| A form on a record page | org-catalog, new-record-page-form |
| "Access" errors on a form or flow | flow-access-fix |
| Document what a template uses | field-audit |
| Put a Form Builder metadata form or component into the project (version it, review it, move it to another org) | org-catalog, pull-form |
| A step a flow cannot do well (aggregate totals, parsing, matching many records, an outside call) | new-invocable, from build-flow-section or new-mapping-flow when one of their flows needs it, or on its own |
| Only a brand kit (collect, update or save the organization's look) | org-catalog (finds a saved kit), brand-kit |
| Only emails for a form that is already built (confirmation, Save Progress, resume link, staff notice) | org-catalog, build-email-templates |
| Check a client's guest exposure (what the public can reach through their sites) | sf-guest-audit |
| A site page with no form (a landing page, program page or listing) | org-catalog, brand-kit if chosen, design-to-blocks, build-site-pages, sf-guest-audit when guests see records |

A request that matches two rows runs both, sharing their common steps once. When it is unclear whether the request is about a form or about a site, ask one multiple-choice question, for example "What should I build? A. A form or flow in Salesforce (recommended) B. Website pages, UX and UI design", and pick the route from the answer.

## The rest of this plugin

Every other Flow Tool Kit skill is yours to use without the person naming it. Pick the next one from the conversation and load it yourself: in Claude Code, load `flow-tool-kit:<name>` with the Skill tool, at every step of the route, including a hand-off from one skill to the next; in chat, read its `SKILL.md` in the sibling skill folder. Never read a skill's SKILL.md as a plain file in Claude Code, and never skip the skill a step needs: a skill read as a file, or not loaded, runs none of its own checks. build-template enforces part of this: it refuses a Repeater or Table section, or a new shared or extended record component, until that skill's script has checked it. Never ask whether to use a skill, never name one in a question, and never offer one as a choice; when the request is genuinely unclear, ask about the use case in plain words (as above) and choose from the answer.

Which skill covers which need, when the next step is not in the routing table: [references/skills-by-need.md](references/skills-by-need.md).

## Confirm, don't ask

Show what you extracted or planned and ask the person to confirm or correct it. Do not ask them to supply what you can read from the source, the org or the brief.

- Good: "Your form has 3 pages and 24 questions. Page 2 shows the fiscal sponsor block only when 'Registered nonprofit?' is No. Is that right? A. Yes, go on (recommended) B. Some of it is wrong", then Other and Additional information.
- Not this: "How many pages does your form have? Does it have any conditional logic?"
- Apply house standards without asking: button labels (Continue, never Next), page descriptions of at least two sentences, a title on every section, counted estimated times, a multi-paragraph confirmation message. Asking implies they are open to negotiation.
- Ask only what only the person can know: the edition, the audiences, which records the answers create, who signs, decisions between two valid designs. Every question is multiple choice with the recommended option first, an Other choice and an optional Additional information line, at most 4 a round ([_shared/standards/asking.md](_shared/standards/asking.md)).

## Building practices

Look before building (every section is marked reuse, extend or new, and the person chooses; never reuse silently), sections local first, draw before building, and describe everything you create (`_shared/standards/documentation.md`). The detail of each, and the hand-off of a section form-design marked `flow-section` or `custom-lwc`: [references/building-practices.md](references/building-practices.md), read when the design has such a section.

## Done when

- The plan was shown and confirmed, and every step in it ran or was handed over with the reason (for example, "needs Claude Code").
- The gap round ran once after the source was read (or was skipped because nothing was missing), and its answers are in the plan's `intake`.
- The project config holds this org's edition, audiences and brand kit choice, and this account's design system links.
- In chat: the person has `plan.json`, the canvas link, the project config file, and a list of the remaining Claude Code steps.

## Common mistakes

The usual mistakes and what to do instead, each a rule stated above: [references/common-mistakes.md](references/common-mistakes.md). Read it when a run went wrong or the person corrects a step.
