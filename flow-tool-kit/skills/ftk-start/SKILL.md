---
name: ftk-start
description: Designs and builds Salesforce forms with Flow Tool Kit (FTK). Load it first when someone wants a form in Salesforce built, converted, designed or changed, even without saying Flow Tool Kit, or names Flow Tool Kit forms. Use for "let's add this form to Salesforce", "can we convert this form?", a PDF, Word file or photo of a form, FormAssembly, Jotform or other form link, a new form template, flow form or form component, an application, registration or sign-up form, a Repeater or Table, a mockup before building, "can you see my Salesforce org from here?", "get this canvas", or "connect the Flow Tool Kit docs". Not for forms outside Salesforce. Experience Cloud site pages go to sites-start.
---

# FTK Start

Sort what the person asked, then go to the one page or skill that carries it.

**In chat, a form's first canvas** (a PDF, a form link or a described form) runs on two pages and one draw: read [references/first-canvas.md](references/first-canvas.md) next, then the spec guide, `../form-design/references/spec.md`. They load the brand, the component library and the source in one step. Every other page is for after "All sections drawn", or for a case one of those two names.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every reply

**Which org.** Any org may be read or changed, production included, and every change waits for a yes that names the org. With more than one Salesforce connector in chat, use the one recorded for this org in `flow-tool-kit.json`, or ask which one, by name, before the org is read.

**A login never comes through the conversation,** also when the request names an org and says to build in it. The org is reached through the person's own connector in chat, or the CLI in Claude Code: say which in one line. No question, choice or Other line asks for, offers or accepts an auth URL, password, token, session id or consumer key or secret. One pasted anyway is not used or repeated, and the person is told to revoke it.

**The reply says the run's lines, as printed.** The scripts print the reply: the read's line, the look question, the finished reply under a canvas. Its first line is the printed one, the first reply's second is the plugin's version, and every count and ask is a printed line.

**In chat, no note to yourself** ("Same fix as before", "I'll load"), before a skill has loaded or the first step either: it becomes the reply's first line. **No long dash** in anything the person reads: a colon, a comma or a new sentence.

**Skill names never reach the person**: not in an answer, a plan, a question, a next step or a file they read. Say what happens instead, unless the person named the skill first.

**In chat, read one page per command,** several commands in one step. A longer output is cut and kept in a file, and opening that file asks the person for permission and stops the reply: read the page itself again, in parts (`sed -n '1,60p' <page>`).

**A command that stops is fixed from what it printed.** The script's source is not read to get past it. When the message does not say what to do, tell the person in one plain line what could not be done, and go on only with what does not depend on it. **Nothing is written to the org past a check, a read or a build that stopped,** whatever yes came before, and a change in the org that fails is a stop.

**The plugin stays as installed:** it is never cloned, edited or re-saved from a chat. Someone who wants a step to work differently gets help with a companion skill of their own, or instructions for their claude.ai Project.

**Memory and earlier conversations are hints, not facts.** Say the key choices taken from one first in the assumptions, for the person to correct: which org, which form, a standalone form or a step in a flow, and who fills it in. On an open request the remembered answer is the best guess of the one question, which is still asked.

## 1. Which surface, before the first reply

- **Chat** is the claude.ai app (web, desktop or phone), also when it has a shell, Python, a working folder, a cloud workspace, web tools, or notes that say it is built on Claude Code.
- **Claude Code** is the terminal, an IDE, or claude.ai/code, when the session's own instructions say so.
- Two signs disagree, or you are not sure: it is **chat**. The session's own instructions decide it; a tool, a shell or a path alone does not.

**In chat, look for a Salesforce connector.** It is told by its tools (`discover`, `describe`, `dispatch`), not its name, and listed tools count before they are loaded.

**None on: the first reply says so first**, under its printed lines, in your own words: you can't see their org; you can still read, design and review the form with every Salesforce name marked to verify; to let you read it, they add Salesforce's Headless 360 server as a custom connector and turn it on in this chat, and once it is on you can build from here too, after their yes. One recorded for this org that is not on is said by its name ("Riverside UAT is not on in this chat").

Then go on with the request: the design needs no org. Never search the directory for, suggest or turn on a connector, and never call claude.ai's own Salesforce suggestion theirs.

**In Claude Code, read `flow-tool-kit.json`** at the project root: each org's edition, audiences and brand kit choice ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)). In chat it is not on disk: use what a canvas link, an attached file or the claude.ai Project holds. What is answered there is not asked again.

## 2. Sort the request, before any org read or question

Take the first row that fits. With no source form, `python3 ../../shared/lib/patterns.py --brief "<the description>"` prints `first_reply`, which decides between the last two.

| The request | The first reply |
|---|---|
| **A canvas to build**, in Claude Code ("get this canvas", a link or a name) | [references/get-canvas.md](references/get-canvas.md), now: no question first. Changes in the org wait for a yes |
| **Advice**: the answer needs no read of their org ("should this be a repeater or a table?", "can you see my org from here?", "what would need Claude Code?") | Answer first: the recommendation, the reason, and the assumption you made in one line, then one line offering the next step. No org-catalog, no setup answers, no question before the answer. For Repeater or Table, load `flow-tool-kit:repeating-data` with the Skill tool (in chat, read its SKILL.md) and use its rule. Nothing is built and no file is written until they take it |
| **A source form whose look is not said**: a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form or an existing Form Template to clean up, with a request vague or clear | **One** plain question, the look, and the turn ends there: "Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?" A. Look like your original (recommended) B. Optimised for Flow Tool Kit. Exactly these two options, no Other. No org-catalog and no drawing before the answer |
| **Open**: there is no source form, and what the form is for, or how people use it, is not said ("can we build a new form template?", "a new flow form") | **One** plain question about the use case, multiple choice, the best guess first and marked "(recommended)", and the turn ends there: [references/open-approach.md](references/open-approach.md). No org-catalog before it, and nothing asked beside it: edition, audience, org, source and brand kit are defaults or come under the draft |
| **Clear**: everything else (a source form whose look is said included), and either question once it is answered | Go on in this reply, with no question before the draft: section 3 |

**The look question** names the real source, as the read prints it: a form link is read whole before it, in the first reply. It takes the place of the open request's question. Asked once in a conversation; not asked when the request, or an earlier answer, says which.

"What do we already have?" asks about the org: a clear request.

## 3. Go to the request's page

| The request | Read |
|---|---|
| A form's first canvas, in chat | The two pages at the top of this one |
| A form's first canvas, in Claude Code | [references/after-first-canvas.md](references/after-first-canvas.md), Show the plan, Draft first, Brand kit and The component library; then load `flow-tool-kit:form-migrate`, then `flow-tool-kit:form-design`, with the Skill tool |
| What the org already has ("what form components do we have?") | [references/after-first-canvas.md](references/after-first-canvas.md), The component library after the first canvas, Org-only requests; then org-catalog |
| After "All sections drawn": the component library, setup answers, brand kit, org type, a guest or portal audience, a design system of their own, the build | [references/after-first-canvas.md](references/after-first-canvas.md) |
| A canvas link, in a new chat | form-design's `references/chat.md` (`../form-design/references/chat.md`), A canvas link in a new chat |
| A whole FormAssembly account, in chat | formassembly-capture's chat line is the reply, with no catalog and no access question |
| Anything else: a change to a built form, a component, emails, site pages, access errors, connecting our docs | [references/routing.md](references/routing.md): the skills in order, and how each is loaded, unnamed |
| The next step is not in that table | [references/skills-by-need.md](references/skills-by-need.md) |
| A reply is about to say what chat can build (a build, an answer, a hand-off): never before a first canvas | What chat builds in [../../shared/standards/org-connector.md](../../shared/standards/org-connector.md): say the case that fits, nothing wider |
| A run went wrong, or the person corrects a step | [references/common-mistakes.md](references/common-mistakes.md) |

These pages send to one of their own for a case: a description the matcher does not cover ([references/brief-mode.md](references/brief-mode.md)), a guest or portal form ([references/guest-and-portal.md](references/guest-and-portal.md)), a section with logic ([references/building-practices.md](references/building-practices.md)), a design system for the person ([references/design-systems.md](references/design-systems.md)), our docs ([references/ftk-docs.md](references/ftk-docs.md)).
