---
name: ftk-start
description: Flow Tool Kit (FTK) forms in Salesforce. Load it first, silently (no line before it or "I'll load"), whenever someone wants a form built, converted, designed or changed, even when they never say Flow Tool Kit or Form Template, or names Flow Tool Kit forms. Use for "let's add this form to Salesforce", "can we convert this form?", a PDF, Word file or photo of a form, a FormAssembly, Jotform or other form link, a new form template, flow form or form component, an application, registration or sign-up form, a Repeater or Table, a mockup before building, "can you see my Salesforce org from here?", or "connect the Flow Tool Kit docs". Experience Cloud site pages go to sites-start.
---

# FTK Start

The entry point for building on Flow Tool Kit, and the first skill to load for any form request, whether or not the person says Flow Tool Kit. A person asks in their own words; this skill settles what only they can answer, states a short plan, then runs the specialist skills in order itself.

It decides **what happens and in what order**; the specialist skills own the detailed work and their rules, never redone here.

## Where it runs

**Which surface, before the first reply.** The claude.ai app (web, desktop or phone) is **chat**, also when it has a shell, Python, a working folder, a cloud workspace, web tools, or notes that say it is built on Claude Code. **Claude Code** is the terminal, an IDE, or claude.ai/code, when the session's own instructions say so. Two signs disagree, or you are not sure: it is **chat**. Never decide it from a tool, a shell or a path alone ([asking.md](../../shared/standards/asking.md), Which surface this is).

**In chat, read one page per command,** several commands in one step, and never open a file a cut output was kept in (the same standard, Reading the plugin's pages in chat).

**In chat, a form's first canvas** (a PDF, a form link or a brief): read [references/first-canvas.md](references/first-canvas.md) next, the fast path, and before the canvas no other page but the spec guide it names; form-migrate's and form-design's SKILL.md, their references and the standards are read after "All sections drawn" or when their case comes up.

**Never clone the plugin** or its skills in chat: help with a companion skill or Project instructions (`../../shared/standards/asking.md`, The plugin itself).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

What each surface does, up to the build: [references/after-first-canvas.md](references/after-first-canvas.md).

**In chat, what chat builds.** A form's first canvas needs none of it: never read that page before one. Before a reply says what chat can build (a build, an answer, a hand-off), read What chat builds in `../../shared/standards/org-connector.md` and say the case that fits, nothing wider; the rest: [references/after-first-canvas.md](references/after-first-canvas.md), What chat builds.

**In chat, the reply says the run's lines, as printed** (`../../shared/standards/asking.md`, The reply says the run's lines): its first line is the printed one, the first reply's second is the plugin's version, and every count and ask is a printed line. **In chat, no note to yourself** ("Same fix as before"), before the first step either: it becomes the reply's first line. **No long dash** in anything the person reads: a colon, a comma or a new sentence.

**In chat, no Salesforce connector on.** The first reply says so first, in your own words, with what chat can still do and how to connect (`../../shared/standards/org-connector.md`, No Salesforce connector on in this chat). Look first: a connector is told by its tools (`discover`, `describe`, `dispatch`), never its name, and listed tools count before they are loaded. Never search the directory for, suggest or turn on a connector, and never call claude.ai's own Salesforce suggestion theirs. Then go on with the request: the design needs no org.

**In chat, a live form link.** The conversion starts from the pasted link, whatever the builder, read whole before the look question, never after it: a public FormAssembly form is fetched by the chat's code first; otherwise, or when that cannot reach it, open it in Claude in Chrome, checked first (off: say how to turn it on, beside the look question when the look is not said, and stop). Never ask anyone to download, save or attach the page. The only fallback is pasting the questions and choices. Say the conversion in one line, what the form creates in Salesforce (`../../shared/standards/asking.md`, A form link in chat).

**In chat, a FormAssembly account, not one form.** A whole account in chat: formassembly-capture's chat line is the reply, with no catalog and no access question.

## The run

### 1. Read the project config

Read `flow-tool-kit.json` at the project root (format: `../../shared/standards/project-config.md`): the answers from earlier runs, the edition, audiences and brand kit choice for each org, the link to its brand kit, and the links to this account's design systems. In chat: from a canvas link (form-design's chat.md), the attached files or the claude.ai Project. Anything already answered is used, not asked again.

**Memory and earlier conversations are hints, not facts.** Memory, an earlier chat or Project notes may say how this person worked before. Never take any of it silently: say the key choices first in the assumptions, for the person to correct: which org and connector, which form or project, a standalone form or a step in a flow, and who fills it in. On an open request the remembered answer is the best guess of step 2's one question; an advice question needs none. Never skip that question, or one that blocks the build, because memory had an answer. The project config's org-level answers (edition, the org's audiences) still stand; this form's audience and whether it stands alone come from this request or that one confirming line.

`scripts/ftk_config.py` reads and writes it in chat and Claude Code: `missing`, `set-org`, `set-design-system`, `validate`.

### 2. Sort the request, before any org read or question

Decide which it is first; with no source form, `python3 ../../shared/lib/patterns.py --brief "<the description>"` prints `first_reply`, which decides.

| The request | The first reply |
|---|---|
| **Advice**: the answer needs no read of their org ("should this be a repeater or a table?", "can you see my org from here?", "what would need Claude Code?") | Answer first: the recommendation, the reason, and the assumption you made in one line. No org-catalog, no setup answers, no question before the answer. For Repeater or Table, load `flow-tool-kit:repeating-data` with the Skill tool (in chat, read its SKILL.md) and use its rule. End with one line offering the next step. Nothing is built and no file is written until they take it |
| **A source form whose look is not said**: a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form or an existing Form Template to clean up came with the request, vague or clear, and the request does not say whether to keep its look | **One** plain question, the look, and the turn ends there: "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?", naming the real source. A. Look like your original (recommended) B. Optimised for Flow Tool Kit. Exactly these two options, no Other. It takes the place of the open request's question, so there is one round, never two. No org-catalog and no drawing before the answer; a form link is read whole before it. Beside it, in the same message, only a fillable PDF's read, stated (the answer confirms it), and what stops the source or the org from being read (no pypdf, Chrome off). Asked once in a conversation; not asked when the request, or an earlier answer, says which (`../../shared/standards/asking.md`, With a source form) |
| **Open**: there is no source form, and what the form is for, or how people use it, is not said ("can we build a new form template?", "a new flow form") | **One** plain question about the use case, multiple choice, the best guess first and marked "(recommended)", and the turn ends there. Never a second question beside it. No org-catalog before it, and nothing asked about edition, audience, org, source or the brand kit (under the draft, step 4). Which question: [references/open-approach.md](references/open-approach.md) |
| **Clear**: everything else (a source form whose look is said included), and either question once it is answered | Steps 3 to 7 in this reply: the plan and the first skill started; a form's org work after its first canvas (step 3) |

"What do we already have?" asks about the org: a clear request, never advice. An answered open question goes straight to the plan and the next skill in the same reply, with no question before the draft. What a later step needs (the org, the edition, the audience) is read from the component library or the project config, taken as its default, or asked when that step runs.

**A found kit is asked under the draft, never before it.** When the request names the organization, look for its kit in the first reply (step 4) and draw with the plain look: its question, the form's own organization's too, is the first canvas's one ask, and the kit goes on only on a yes.

### 3. The org's component library, after the first canvas

**A form build never queries the org before its first canvas** (components, fields, templates). In chat, the "<Org> component library" artifact (ftk-design-system's references/org-components.md) is no org query, and it is one org's: look for it only once the org is known (named in the request or the project config), while the look question is out. Found: its `org-components.json` and `fields.json` go to the design before it draws, with how long since its last refresh. None: once "All sections drawn", say once, "This org has no component library yet. Want me to generate one from your org, so these forms reuse your existing form components and fields?" With no org known, say nothing about a library: the offer waits for the org. The org is read only after a yes (the library's pull). Same-name templates, org-only requests, Claude Code's catalog, the connector and an org with no connector: [references/after-first-canvas.md](references/after-first-canvas.md), The component library after the first canvas.

### 3b. Org type and the conversion extension, before conversion is planned

The org type (NPSP, Nonprofit Cloud, Sales Cloud) and the Flow Tool Kit extension decide the conversion, never a first canvas: [references/after-first-canvas.md](references/after-first-canvas.md), Org type and the conversion extension.

### 4. Setup answers, once per org

**How to reach the org is never one of these, and a login never comes through the conversation.** No question, choice or Other line asks for, offers or accepts an auth URL, password, token, session id or consumer key or secret, even when the request names an org and says to build in it. The org is reached through the person's own connector in chat, or the CLI in Claude Code: say which in one line. One pasted anyway is not used or repeated, and the person is told to revoke it (`../../shared/standards/asking.md`, Never a credential in the conversation).

Settle these only when the project config has no answer for this org, never as a round of their own. Take each default (the brand kit has none: 3) and name it in one assumption line; none blocks a draft ([references/after-first-canvas.md](references/after-first-canvas.md), Setup answers).

1. **Edition** and 2. **Audiences**: their options and defaults are in [references/after-first-canvas.md](references/after-first-canvas.md), Setup answers (paid, and the likeliest audience, when not known).
3. **Brand kit.** The "<Organization> brand" design system in the signed-in Claude account, never in the org, made once per organization and reused: looked up once (the link in the project config, else this account's artifacts by that title; [brand-kit.md](../../shared/standards/brand-kit.md), Its own step). **One found:** a question, never "I'll use it unless you say otherwise": the form's own organization's, "Use your <Organization> brand kit as is, or a custom design for this form?"; another's, whether to use it; either as the first canvas's one ask, before its canvas link, never in the first reply. **More than one fits: ask which**, the same way; never guess, and never put a kit on a form without a yes. **None found:** nothing before the draft, and **brand-kit never runs inside a build**: the first canvas has the plain look; its reply makes form-design's offer once, a closing line before the canvas link (a website in the request or its source is its starting point). One not listed or not opening may be in another Claude organization: take its link or file; never look in the Salesforce org instead.

Save the answers to the project config right away; what each drives: [references/after-first-canvas.md](references/after-first-canvas.md), Setup answers.

**A PDF source:** before this round, run form-migrate's fillable check (`python3 <form-migrate folder, beside this one>/scripts/pdf_text.py --check <file>`, its own command): a flat PDF "has no fillable boxes". **A fillable PDF that pypdf can read is read now, by step 8's `first_pass.py` command without `--read-confirmed`** (its STOP line is a wait, never a failure), confirmed in this same message, by the look's answer: its READ line, the one count, then the look (look said: "Is that right?"). No design before the answer. pypdf needed: the install offer goes beside the look question. The whole first reply, the canvas tools included: [references/first-canvas.md](references/first-canvas.md).

**A guest or portal audience:** never before a first canvas: [references/after-first-canvas.md](references/after-first-canvas.md), A guest or portal audience.

### 5. Design systems: none for a canvas

form-design draws with **FlowToolKit Forms**, this plugin's one design system, written into the canvas by the run: drawing never installs, updates or looks for a design system. A person who wants one of their own, their copy updated in place: [references/after-first-canvas.md](references/after-first-canvas.md), Design systems.

### 6 and 7. Show the plan, then run the skills in order

A short plan, one line per step, after the reply's printed first line; then each step's skill, loaded before it starts. Nothing reaches the org until the person has seen the design: [references/after-first-canvas.md](references/after-first-canvas.md), Show the plan.

### 8. Draft first, then only what blocks the build

**In chat, the first command after the look answer** is `python3 <form-design folder>/scripts/first_pass.py _forms/<slug> --pdf <the upload> --read-confirmed "<their words, a fillable PDF only>"`, the read in one command (another source: brief mode's `--capture`, or a link's in the first reply; no `--pdf`). Then go straight on to form-design in the same reply and draw, on the fast path ([references/first-canvas.md](references/first-canvas.md)): it reads its spec guide, writes the short spec that `spec_plan.py` expands into `plan.json`, and draws it to "All sections drawn"; then step 3. In Claude Code: form-migrate, then form-design. Whatever a complete Form Template needs that the source, the brief, the org and the project config did not give is taken as form-design's recommendation, without asking (in chat the run takes them; Claude Code: its references/before-drawing.md, step 8): the confirmation, the emails, Save Progress, the logo and banner, the program, who reviews, the build mode, form-migrate's questions.md, and anything else. Write each to the plan's `intake` (`intake.gap`, `intake.program`, `intake.build_mode`) as a default taken. Two things are not gaps and are never assumed: the look of a source form (asked in step 2; its answer is `intake.source_fidelity`) and the confirmation of a fillable PDF's read. Nothing else is asked before the draft, except the brand kit (step 4) and what stops the source or the org from being read.

Then the draft, every gap listed as an assumption, and **ask only what blocks the build**, after the draft: [references/after-first-canvas.md](references/after-first-canvas.md), Draft first, then only what blocks the build.

## Routing

Which skills a request runs, in order, site pages, and connecting our docs: [references/routing.md](references/routing.md). Read it for a request that is not a form's first canvas, and after the first canvas for the steps that follow it; never before a first canvas.

## The rest of this plugin

Every other Flow Tool Kit skill is yours to use unnamed, never named, asked about or offered as a choice; how each is loaded (the Skill tool in Claude Code, its SKILL.md in chat): [references/routing.md](references/routing.md), The rest of this plugin.

**Skill names never reach the person**: not in an answer, a plan, a question, a next step or a file they read. Say what happens, never which skill does it, unless the person named the skill first.

Which skill covers which need, when the next step is not in the routing table: [references/skills-by-need.md](references/skills-by-need.md).

## Confirm, don't ask

Show what you extracted or planned for correction and go on; never ask what the source, the org or the brief shows: [references/after-first-canvas.md](references/after-first-canvas.md), Confirm, don't ask.

## Building practices and done when

Look before building, sections local first, draw before building, describe everything you create, and the checks that end a run: [references/after-first-canvas.md](references/after-first-canvas.md), read after the first canvas.

## Common mistakes

What to do instead of each: [references/common-mistakes.md](references/common-mistakes.md). Read it when a run went wrong or the person corrects a step.
