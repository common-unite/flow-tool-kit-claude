---
name: ftk-start
description: Flow Tool Kit (FTK) forms in Salesforce. Load it first, silently (no line before it or "I'll load"), whenever someone wants a form built, converted, designed or changed, even when they never say Flow Tool Kit or Form Template, or names Flow Tool Kit forms. Use for "let's add this form to Salesforce", "can we convert this form?", a PDF, Word file or photo of a form, a FormAssembly, Jotform or other form link, a new form template, flow form or form component, an application, registration or sign-up form, a Repeater or Table, a mockup before building, "can you see my Salesforce org from here?", or "connect the Flow Tool Kit docs". Experience Cloud site pages go to sites-start.
---

# FTK Start

The entry point for building on Flow Tool Kit. A person asks in their own words: this page sorts the request, names the one page or skill that carries it, and holds what is true of every reply. The specialist skills own the detailed work.

**In chat, a form's first canvas** (a PDF, a form link or a described form) runs on two pages and one draw: read [references/first-canvas.md](references/first-canvas.md) next, then the spec guide, `../form-design/references/spec.md`. They load the person's brand, their component library with its design principles, and the source in one step, then draw once. Every other page is for after "All sections drawn", or for the case that names it.

## What holds in every reply

**Which surface, before the first reply.** The claude.ai app (web, desktop or phone) is **chat**, also when it has a shell, Python, a working folder, a cloud workspace, web tools, or notes that say it is built on Claude Code. **Claude Code** is the terminal, an IDE, or claude.ai/code, when the session's own instructions say so. Two signs disagree, or you are not sure: it is **chat**. Never decide it from a tool, a shell or a path alone. What each surface does: [references/after-first-canvas.md](references/after-first-canvas.md).

**In chat, read one page per command,** several commands in one step, and never open a file a cut output was kept in: opening it asks the person for permission and the reply stops there (`../../shared/standards/asking.md`, Reading the plugin's pages in chat).

**In chat, the reply says the run's lines, as printed**. The scripts print the reply: the read's line, the look question, the finished reply under a canvas. Say it as it is: its first line is the printed one, the first reply's second is the plugin's version, and every count and ask is a printed line (`../../shared/standards/asking.md`, The reply says the run's lines). **In chat, no note to yourself** ("Same fix as before"), before the first step either: it becomes the reply's first line. **No long dash** in anything the person reads: a colon, a comma or a new sentence.

**Skill names never reach the person**: not in an answer, a plan, a question, a next step or a file they read. Say what happens, never which skill does it, unless the person named the skill first.

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([org-connector.md](../../shared/standards/org-connector.md)).

**How to reach the org is never a question with a sign-in in it, and a login never comes through the conversation.** No question, choice or Other line asks for, offers or accepts an auth URL, password, token, session id or consumer key or secret, even when the request names an org and says to build in it. The org is reached through the person's own connector in chat, or the CLI in Claude Code: say which in one line. One pasted anyway is not used or repeated, and the person is told to revoke it (`../../shared/standards/asking.md`, Never a credential in the conversation).

**In chat, no Salesforce connector on.** The first reply says so first, in your own words, with what chat can still do and how to connect (`../../shared/standards/org-connector.md`, No Salesforce connector on in this chat). Look first: a connector is told by its tools (`discover`, `describe`, `dispatch`), never its name, and listed tools count before they are loaded. Never search the directory for, suggest or turn on a connector, and never call claude.ai's own Salesforce suggestion theirs. Then go on with the request: the design needs no org.

**In chat, what chat builds.** A form's first canvas needs none of it: never read that page before one. Before a reply says what chat can build (a build, an answer, a hand-off), read What chat builds in `../../shared/standards/org-connector.md` and say the case that fits, nothing wider.

**Never clone the plugin** or its skills in chat: help with a companion skill or Project instructions (`../../shared/standards/asking.md`, The plugin itself).

## The run

### 1. Read the project config

Read `flow-tool-kit.json` at the project root (format: `../../shared/standards/project-config.md`): each org's edition, audiences, brand kit choice and link. In chat: from a canvas link (form-design's chat.md), the attached files or the claude.ai Project. Anything already answered is used, not asked again. `scripts/ftk_config.py` reads and writes it: `missing`, `set-org`, `set-design-system`, `validate`.

**Memory and earlier conversations are hints, not facts.** Say the key choices taken from one first in the assumptions, for the person to correct: which org and connector, which form or project, a standalone form or a step in a flow, and who fills it in. On an open request the remembered answer is the best guess of step 2's one question, which is still asked. This form's audience and whether it stands alone come from this request or that one confirming line.

### 2. Sort the request, before any org read or question

Decide which it is first; with no source form, `python3 ../../shared/lib/patterns.py --brief "<the description>"` prints `first_reply`, which decides.

| The request | The first reply |
|---|---|
| **Advice**: the answer needs no read of their org ("should this be a repeater or a table?", "can you see my org from here?", "what would need Claude Code?") | Answer first: the recommendation, the reason, and the assumption you made in one line. No org-catalog, no setup answers, no question before the answer. For Repeater or Table, load `flow-tool-kit:repeating-data` with the Skill tool (in chat, read its SKILL.md) and use its rule. End with one line offering the next step. Nothing is built and no file is written until they take it |
| **A source form whose look is not said**: a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form or an existing Form Template to clean up came with the request, vague or clear, and the request does not say whether to keep its look | **One** plain question, the look, and the turn ends there: "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?", naming the real source, as the read prints it: a form link is read whole before it, in the first reply, never after it. A. Look like your original (recommended) B. Optimised for Flow Tool Kit. Exactly these two options, no Other. It takes the place of the open request's question, so there is one round, never two. No org-catalog and no drawing before the answer. Asked once in a conversation; not asked when the request, or an earlier answer, says which (`../../shared/standards/asking.md`, With a source form) |
| **Open**: there is no source form, and what the form is for, or how people use it, is not said ("can we build a new form template?", "a new flow form") | **One** plain question about the use case, multiple choice, the best guess first and marked "(recommended)", and the turn ends there. Never a second question beside it. No org-catalog before it, and nothing asked about edition, audience, org, source or the brand kit (under the draft, step 4). Which question: [references/open-approach.md](references/open-approach.md) |
| **Clear**: everything else (a source form whose look is said included), and either question once it is answered | Go on in this reply: a form's first canvas on its page (chat), else the plan and the first skill started |

"What do we already have?" asks about the org: a clear request, never advice. An answered open question goes straight to the plan and the next skill in the same reply, with no question before the draft.

**In chat, a FormAssembly account, not one form.** A whole account in chat: formassembly-capture's chat line is the reply, with no catalog and no access question.

### 3. The org's component library

**A form build never queries the org before its first canvas** (components, fields, templates). In chat, the "<Org> component library" artifact is no org query, so the first canvas's page loads it before the draw. It is one org's: look for it only once the org is known (named in the request or the project config, or the one connector that is on). With no org known, say nothing about a library: the offer waits for the org. None for a known org: once "All sections drawn", say one time, "This org has no component library yet. Want me to generate one from your org, so these forms reuse your existing form components and fields?" The org is read only after a yes. In Claude Code, org-catalog runs here, after the first canvas. The rest, org-only requests included: [references/after-first-canvas.md](references/after-first-canvas.md), The component library after the first canvas.

### 3b. Org type and the conversion extension, before conversion is planned

The org type (NPSP, Nonprofit Cloud, Sales Cloud) and the Flow Tool Kit extension decide the conversion, never a first canvas: [references/after-first-canvas.md](references/after-first-canvas.md), Org type and the conversion extension.

### 4. Setup answers, once per org

Settle these only when the project config has no answer for this org, never as a round of their own. Take each default (the brand kit has none: 3) and name it in one assumption line; none blocks a draft. How to reach the org is not among them: a login never comes through the conversation, even when the request names an org. Save the answers right away.

1. **Edition** and 2. **Audiences**: their options, defaults and what each drives are in [references/after-first-canvas.md](references/after-first-canvas.md), Setup answers.
3. **Brand kit.** The "<Organization> brand" design system in the signed-in Claude account, never in the org, made once per organization and reused ([brand-kit.md](../../shared/standards/brand-kit.md)). **They asked for their brand, or named the organization, and exactly one kit of theirs is in the account:** it is on the first draw, said in the assumptions. **Any other found kit is a question, never "I'll use it unless you say otherwise":** the first canvas's one ask, never in the first reply: "Use your <Organization> brand kit as is, or a custom design for this form?"; another's, whether to use it. **More than one fits: ask which**, never guess, and never look in the Salesforce org instead. **None found:** the first canvas has the plain look, and **brand-kit never runs inside a build**: its reply makes the printed offer once (a website in the request or its source is its starting point). One not listed or not opening may be in another Claude organization: take its link or file.

**A guest or portal audience:** never before a first canvas: [references/after-first-canvas.md](references/after-first-canvas.md), A guest or portal audience.

### 5. Design systems: none for a canvas

form-design draws with **FlowToolKit Forms**, this plugin's one design system, written into the canvas by the run. A person who wants one of their own, their copy updated in place: [references/after-first-canvas.md](references/after-first-canvas.md), Design systems.

### 6 and 7. Show the plan, then run the skills in order

A short plan, one line per step, after the reply's printed first line; then each step's skill, loaded before it starts. Nothing reaches the org until the person has seen the design: [references/after-first-canvas.md](references/after-first-canvas.md), Show the plan.

### 8. Draft first, then only what blocks the build

In chat, [references/first-canvas.md](references/first-canvas.md). In Claude Code: form-migrate, then form-design. Whatever a complete Form Template needs that the source, the brief, the org and the project config did not give is taken as form-design's recommendation, without asking, and written to the plan's `intake` as a default taken. Two things are not gaps and are never assumed: the look of a source form (step 2; `intake.source_fidelity`) and the confirmation of a fillable PDF's read. Nothing else is asked before the draft, the brand kit included (step 4), except what stops the source or the org from being read.

Then the draft, every gap listed as an assumption, and **ask only what blocks the build**, after the draft: [references/after-first-canvas.md](references/after-first-canvas.md), Draft first, then only what blocks the build.

## Where the rest is

| When | Page |
|---|---|
| A request that is not a form's first canvas, the steps after one, site pages, connecting our docs, and how each other skill of this plugin is loaded, unnamed | [references/routing.md](references/routing.md) |
| The next step is not in that table | [references/skills-by-need.md](references/skills-by-need.md) |
| After the first canvas: confirm, don't ask; the building practices; the checks that end a run | [references/after-first-canvas.md](references/after-first-canvas.md) |
| A run went wrong, or the person corrects a step | [references/common-mistakes.md](references/common-mistakes.md) |
