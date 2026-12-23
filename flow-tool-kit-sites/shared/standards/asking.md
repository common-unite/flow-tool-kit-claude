# Asking the person

How every Flow Tool Kit skill asks a question, in every round, and the two things it settles first: which surface this is, and how a chat reads the plugin's pages. Ask only what the source, the org, the project config and the brief cannot answer. **For a form, read Draft first before asking anything:** it is drafted with every gap taken as its recommendation, and only what blocks the build is asked.

## Which surface this is

Every table of what works in chat and in Claude Code turns on this one test. Make it before the first reply, from where the person is talking:

- **Chat** is the claude.ai app, on the web, on desktop or on a phone. It is chat also when it has a shell, Python, a working folder, a cloud workspace, the plugin's files under a `.claude` folder, web tools, an artifact tool, or notes that say its harness is built on Claude Code.
- **Claude Code** is the terminal, an IDE, or claude.ai/code. Its one sign: the session's own instructions say that is what the person is using (Claude Code in their terminal, its IDE extension, a repository opened at claude.ai/code). With that sign it is Claude Code, whatever is missing (`sf`, a project, an org); notes about what the harness is built on are not that sign.
- **Two signs disagree, or it is not sure: it is chat.**

Never decide it from a tool, a shell or a path alone, never by trying something to see whether it works, and never ask. What a page gives Claude Code alone (opening a form's link, `sf`, a deploy, a headless browser, `--surface code`, `--mode code`) is not for a chat, even when the chat has the means.

**In Claude Code, no reply sends the person to Claude Code**, a build through a connector included: they are in it. Where a page's chat words say "or Claude Code", this session offers what it does itself (the Salesforce CLI, when it is signed in to the org) or Setup, and leaves the rest out. A script that words a question for both surfaces is run with `--surface code` here (the org connector standard, What chat builds).

## Reading the plugin's pages in chat

One command prints at most 30,000 characters. A longer output is cut and kept in a file under `.claude`, and **opening that file asks the person for permission: the reply stops there.**

- **One page per command,** several commands in one step. Every page of this plugin fits in one command; two pages together may not.
- **An output was cut:** read that page again from the page itself, in parts by line number (`sed -n '1,60p' <page>`, then `sed -n '61,120p' <page>`). Never open, print or copy the file the cut output was kept in. A command's own cut output: run the command again into a file in the project and read that in parts.
- **A data file** (`index.d.ts`, `schema.json`, a describe) is searched for what is needed, never printed whole.

## Do what was asked, and ask once

- **A direct question is answered first,** in the reply's opening lines, before any other step or question.
- **The asked thing is done first.** Anything else noticed on the way (a missing kit, an org not connected, a better route) follows it in one line, never before it and never instead of it.
- **A question or a caveat is said once.** Once asked or said, it is carried as a stated assumption in one line ("Assuming your Testing org, as before."), never asked or explained again in this conversation. An answer from the person replaces it.
- **Which org the form is built in is asked at build time only.** Design, restyling and the brand kit never wait for it: until then the design is drawn unchecked against an org, said once with the draw's printed build line, as printed, never as an ask ("Tell me which org").

## The reply says the run's lines

- **The reply's first line is the printed one,** as printed: before the look question, the READ line the read prints (every reader prints it; the fillable check gives no count of its own); after a draw, the opening the run prints. Nothing comes before it: not a skill's name ("ftk-start is the front door"), not what runs next, not a note. A reply nothing printed for (an open request's one question) opens with its question.
- **The first reply that stays in view says the plugin's version and the read's line,** as printed: the version under its first line ("Flow Tool Kit (Forms), version 2.2.83."). Words before a clickable question card fold away, so the reply after its answer says both. Nothing was read: `python3 ../../shared/lib/siblings.py --version` prints it.
- **Every count and every ask is a printed line, said as printed.** A printed line has no label to say (the READ line starts "I read"), and a FormAssembly page's scripts are its one printed sentence, the same in every reply. The source's counts are the READ line's; the form's are the draw's facts line. The closing ask is the one line the draw prints as "The reply's one ask", and each line it prints as a statement is said as that statement. Nothing else in a reply states a count or asks a question: no count worked out from the source, no second "Want any of them?", "Tell me which to add" or "Tell me which org".

## The plugin itself

- **Never clone, edit, repackage or re-save the installed plugin or any of its skills from a chat,** and never offer to or tell anyone to: no copy, no corrected skill or script, no line for them to change. A copy gets none of the plugin's fixes and can be mistaken for it. A check that looks wrong is said as the plugin's own problem, with what works today.
- **Someone wants a step to work differently:** help them write a small companion skill of their own, or instructions for their claude.ai Project, that sit beside the plugin and change only that step. Never a copy of the whole plugin, or of one of its skills.
- **Their own skills and Project instructions are read and followed,** as long as they ask for nothing this plugin refuses (a credential in the conversation, a change in the org without a yes).
- **For a team,** recommend that an Owner installs the plugin for the whole organization: members cannot edit an organization-managed plugin, so everyone runs the same version.

## A form link in chat

- **The conversion starts from the pasted link,** whatever the builder (FormAssembly, Google Forms, Microsoft Forms, Jotform and the rest). A public FormAssembly form (`www.tfaforms.com/<id>`) is fetched first by the chat's own code, read only, with form-migrate's capture script on its form id, which gets every question, rule, formula and custom script; when the code cannot reach `tfaforms.com` (Websites Claude may reach, below), go on in Claude in Chrome, whose read runs the same script and prints the same read line, and say so in one line after that line, never before it. Any other link is opened in Claude in Chrome, checked first: when it is off, say how to turn it on, with the reminder below, and stop. **The link is read once, whole, in the first reply, before the look question:** every page, question, choice and rule goes into `ir.json` then, and after the look answer nothing opens the link again, in Chrome or by a fetch (a second read cost a first canvas 17 more browser steps). What that read lacks is said as not captured, and the person adds it.
- **Never ask anyone to download, save or attach the page or its source.** The form is read in one working tab, read only (nothing typed, clicked or set on it, so it closes without "Leave site?"), closed afterward, with nothing written into the page (form-migrate's chat-extraction.md, Reading a link in Claude in Chrome); a part Chrome withholds is named in one line, never asked for again in another shape. A tab that still will not close is left open and said in one line.
- **The only fallback,** when Chrome cannot be turned on: the person pastes the form's questions and choices.
- **Say the conversion simply,** in one line: what the form creates in Salesforce ("Each submission creates a Contact and a Form Submission."). Then, briefly: to carry over what the old FormAssembly connector did, the person can give access to their FormAssembly account, or export its connectors there.

## Websites Claude may reach

Two separate places allow a website, and a reminder names both, in plain words:

1. **The domains Claude is allowed to reach,** an Owner setting in claude.ai (Organization settings, Capabilities, the allowed domains for code execution): add the organization's own website, and for a FormAssembly form `tfaforms.com` too. Without it the chat's code stops with an error such as "Tunnel connection failed: 403". A new chat picks up the change.
2. **Claude in Chrome:** allow the same website there, so it reads every page without asking each time.

## The shape of a question

Every question is multiple choice. No paragraph questions anywhere.

- **One line for the question.** What it decides, in plain words.
- **2 to 4 options, one line each,** lettered, the recommended one first and marked "(recommended)".
- **Other:** an optional choice the person can type into.
- **Additional information (optional):** a field the person can type into, whatever they picked.
- **The one exception: a plain two-way choice** has exactly its two options and no Other. Today those are the source form question below and the question about one brand kit (Draft first).
- **No long dash** in a question, an option, a reply or a board: a colon, a comma or a new sentence.

In Claude Code, use its multiple-choice question tool. In chat, use the clickable question card when it is offered. In plain-text chat, write it like this:

```
1. Who fills in this form?
   A. The public, on your website (recommended)
   B. Signed-in site users
   C. Your staff, inside Salesforce
   Other: ...
   Additional information (optional): ...
```

## With a source form, the look is asked first, once

When the partner gives a source form (a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form, an existing Form Template being cleaned up or redesigned), the look decides the whole design, so it is asked before anything is drawn, naming the actual source:

```
1. Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?
   A. Look like your original (recommended)
   B. Optimised for Flow Tool Kit
   Additional information (optional): ...
```

- **It is the first reply's one question,** and the turn ends there. Nothing is drawn and no catalog is taken before the answer. A vague request with a source form gets this question instead of "what is the form for?": one round, never two. Beside it, in the same message, only the read of a fillable PDF (next line) and what stops the source or the org from being read at all (below). A brand kit that was found, the form's own organization's too, is asked under the draft (Draft first), never beside it.
- **A fillable PDF's read is confirmed before any design, in that same message, by the look's answer.** Read the fields first (no catalog, no drawing), then one message says the read and asks the look, one question, never two: the read as a statement, its READ line ("2 pages, 43 fillable fields (26 text, 15 choices, 2 signatures), 9 required"), then the look question, then "If a count is off, say which with your answer." Their answer, in their words, is the read's confirmation; a count they correct is fixed before any design. The person answers one message and no second round follows. The look already said: the read is the only question ("Is that right?"). Where pypdf is missing, the install offer takes the read's place beside the look, and the read is confirmed on its own once it is done. The read is never an assumption.
- **Not asked when the request already says which** ("keep it looking like our PDF", "just like the paper one": original; "redesign it", "modernise it", "in your design": optimised). Record it and go on.
- **Asked once.** The answer holds for the whole conversation, later forms included, and is never asked again by another skill. "Take your recommendations" or "you choose" is an answer: the original.
- **A brief has no source form,** so the look is never asked.

The answer is `intake.source_fidelity` (`original` or `optimised`). It is the person's answer, never a default taken: form-design's check refuses a plan with a source form and no recorded answer.

## Draft first

Apart from the look of a source form and the read of a fillable PDF, a form is drafted before anything about it is asked. Whatever the source, the brief, the org and the project config do not say is a **gap**, and every gap is taken as its recommendation. Show the draft, then list the gaps under it as assumptions, one short line each, the answer taken and the word that changes it:

> I assumed, so just tell me what to change:
> - A confirmation email goes to the respondent from your org's usual sender; no staff notice.
> - Save Progress is off.
> - The public fills it in, on your site.

- **No round of questions about the gaps before the draft, and none after it.** A gap is never turned into a question because it feels important: the wording, the senders, Save Progress, images, reviewers, the program, the edition, the audience, requiredness, shapes and page structure all have a recommendation.
- **A correction is one line.** Change the plan and the draft, never ask back about the rest.
- **Whose look the form has is always one of the assumptions,** and one question goes with it, when a brand kit was found in this Claude account and no brand was named. It blocks nothing, and it is never a second round: it stands under the assumptions, as the drawing's run prints it, the reply's one ask, and never in the first reply beside the look question. **No answer is a no:** the form keeps the look it was drawn with. With none found and none chosen for this org, nothing is asked before the draft: the first canvas has the plain look, and its reply makes, once, the offer to make the kit as its own step, a closing line before the canvas link, a website given as the kit's starting point. When it is asked and when not: the brand kit standard, A new design with no brand named. **The form's own organization's kit is asked the same way:** "Use your <Organization> brand kit as is, or a custom design for this form?" is the first canvas's one ask, never a default: the form keeps its drawn look until the answer (ftk-start, step 2).

## What blocks the build

Only these are asked, and only when one is real for this form, after the draft and its assumptions. Each is here because a script or a standard refuses to go on without the person's own answer:

| What is open | What refuses without it | Ask |
|---|---|---|
| A section matches a component the org already has | build-template and build-form-component's check refuse a matched section with no answer: reuse is never silent | With the draft: reuse, extend or new, the recommendation drawn |
| The org's type is unknown and the form saves people | The conversion setup returns no values: adding a Contact to an Account means something different in NPSP, Nonprofit Cloud and regular Salesforce | With the draft, only with an org connected. No org connected: an assumption (regular Salesforce), checked when one is |
| NPSP or Nonprofit Cloud without the Flow Tool Kit extension, no earlier answer, and the form saves people | The conversion setup returns no values until it is installed or declined | With the draft: install it first (recommended), or build your own |
| A shared component would be changed in place | It changes every form that uses it; never a default | Its own question, naming everything it reaches |
| A suggestion (the signature, I certify): "Do you want to add a certification statement and signature?" has no answer | build-template writes nothing while it is unanswered; the draft is never stopped | With the draft, once: on the For you to decide board and in the closing lines |
| New fields the org lacks | build-template stops and writes nothing | When the build starts, once, with every field listed: it is the build's own yes (Changes in the org). In chat, where the answers go is asked first when a generic field fits (the org connector standard, A field the org lacks) |
| A `[placeholder]` still in an email's words | build-email-templates refuses to build the email | When the emails are built. The draft avoids it ("reply to this email") where it can |

Before the draft there is one message of questions at most, and only these are in it: the look of a source form and the confirmation of a fillable PDF's read, which the look's answer gives (With a source form, above), or, with no source form, an open request's one question (ftk-start, step 2). A found kit's question and the offer to make a kit are never among them: each is a closing line of the first canvas's reply, before its link, the offer as its own step. Beside them, only what stops the source or the org from being read at all: a fillable PDF with no pypdf, a form link in chat with Claude in Chrome off (how to turn it on is said there, and the page is never asked for), more than one Salesforce connector.

Nothing on the list is real: end on the draft and the assumptions, and say the next step in one line. Two or more are real: ask them together, once.

## A round

Drafting a form has no other round (Draft first). Where another skill does ask:

- **An open request starts with one question,** never a round (ftk-start, step 2). Skill names never appear in a question.
- **At most 4 questions a round.** Everything else is taken as its default, listed in one line after the questions: "Unless you say otherwise: Save Progress on, confirmation email on, no staff notice."
- **Another round is fine** when an answer opens a new question or a later step finds one. Keep each round as short as the first.
- **Never repeat anything already answered,** in this conversation, the project config or an earlier round; an open one is carried as an assumption (Do what was asked, and ask once).
- **Never start a round just because another skill has its own list** (form-migrate's questions.md, a shape question). On a form, that list is taken as recommendations and shown as assumptions (Draft first); elsewhere, merge whatever is known at that point into the current round, keeping the limit of 4.
- **Memory and earlier conversations are hints, not answers.** On a form, say them first in the assumptions ("Going on last time: a staff-only standalone form. Tell me if that changed."). Elsewhere, confirm them in one line before acting on them.

## Never a credential in the conversation

A credential is anything that signs in as someone: a Salesforce auth URL, a password or security token, an access or refresh token, a session id, a consumer key or secret, a key file, a verification code, a FormAssembly token.

- **Never ask for one, offer it as a choice, or accept it,** in a question, under Other, as an attached file or as a value to fill in. Never tell the person to run a command that prints one and bring back what it shows.
- **How to reach the org is never a question with a sign-in among its choices.** There are two routes, both set up outside the conversation, so name the one that fits in a line and go on: in claude.ai chat, the org's own Salesforce connector, which reads the org and builds in it (the org connector standard, What chat builds); for what a connector cannot do, or when none is on, Claude Code. The chat's own code sandbox never signs in to an org.
- **Never run a command to show a login** (`sf org display --verbose`, `sf org auth show-access-token` and the like), and never repeat in a reply or write in a file a token some other command happened to print.
- **Someone pastes one anyway:** do not use it, save it, repeat any part of it or put it in a command or a file. Say so first: "That is a live login, and anyone who has it can sign in as you until it is revoked. I have not used it. Revoke it now: in Salesforce, open your user's detail page in Setup, OAuth Connected Apps, and choose Revoke beside the app it came from; change a password; delete a FormAssembly token in FormAssembly." Then go on with the request as if it had not been pasted. "It's only a sandbox" or "I'll revoke it later" changes nothing.
- **The one documented use** is a secret the person stored themselves in the settings of their own Claude Code cloud environment, or in a setting the plugin marks sensitive: a command reads it there by name (the runtime standard, Signing in to Salesforce). It is never asked for, shown or typed in a conversation, and it is never an option for chat.

## A refused read

This is about reads only: a command that looks at something and changes nothing, refused by a permission, a guard or a tool (a refused write is the next section). Say in one line what was refused, then use one of the two routes below, or ask.

**After a refused read, no yes is needed for two routes only:**

1. **The plugin's own command**, run on its own as its skill prints it, when all it reads is the plugin's own files and the project's own files (`catalog.py find` or `check` on a saved catalog). Never a script written to do the same.
2. **Claude's file reader** (Read, Glob or Grep) on the plugin's own files and the project's own files.

**Everything else needs the person's yes that names the route,** asked in its own message:

- any read of the org: an `sf` command, a Salesforce connector, a retrieve, and the plugin's own commands that read the org (`catalog.py collect`);
- a read of anything outside the plugin and the project;
- the same command in another wrapper: another folder, another shell or interpreter, other flags, a heredoc, a script saved to a file, or a piece split out of a refused chain. The one split that needs no yes: what is left is the plugin's own command, run as its skill prints it, which is route 1 (`cd x; python3 catalog.py find ...` was refused, so `python3 catalog.py find ...` runs on its own);
- the file reader or the plugin's command, once that is what was refused.

A vague go-ahead is not that yes ("continue", "do what you think"), and no answer is not one either: say what is missing and go on without it.

**What counts, so neither word stretches:**

- **The plugin's own files:** what is inside the installed Flow Tool Kit folder, the one whose `.claude-plugin/plugin.json` is named `flow-tool-kit`. Not the folder above it, another plugin, or anything else Claude keeps on the computer.
- **The project's own files:** what is inside the one folder this conversation was opened in, and only these: its source (`force-app/` and the package folders `sfdx-project.json` lists), `flow-tool-kit.json`, what this plugin's skills wrote there (`ftk-catalog/`, `_forms/`, `_brand/`, `_site/`, `_formassembly/`, `_audits/`), and a file the person attached or named for this request.
- **Never the project, wherever it sits:** an org export, a data download or a report of records (that is a read of the org); `.env`, key or sign-in files and the CLI's own `.sf` and `.sfdx` folders; a home, Documents, Downloads, Desktop or temporary folder, even when the conversation was opened there; a parent folder, another project or worktree; anything reached from inside through a link or `..`.

**This opens nothing for a refused change in the org.** That stays with Changes in the org, below: no other route without an explicit yes that names it, and a vague go-ahead is not one.

## A refused write to a local file

This is about a write to a file only, never a change in the org: an edit of a file was refused by a permission, a guard or a tool. Say in one line what was refused, then use the one route below, or ask.

**After a refused write to a local file, no yes is needed for one route only: the plugin's own command**, run on its own as its skill prints it, making the same edit (for example `draw_plan.py --edits` for the plan file), when all it reads and writes is the plugin's own files and the project's own files, as A refused read defines them.

**The command's edits file is part of that route, not a second one.** When the command reads its edits from a file (`draw_plan.py --edits FILE`), Claude's Write tool may write that one file with no yes, within these limits:

- **Write only:** never Edit or NotebookEdit, and never a redirect or a heredoc into it.
- **That file only:** the one this command reads. Writing the target file itself (the plan) with Write needs a yes.
- **Inside the project folder only,** where A refused read lists the project's own files.
- **A new file only,** named for the command (`_forms/<slug>/draw_plan-edits.json`) and holding nothing but the edits it reads. A file that already exists is never the edits file, whatever its name or use.
- **Once writing it is refused, ask.**

**Everything else needs the person's yes that names the route,** asked in its own message:

- Claude's own file tools (Edit, Write, NotebookEdit): unlike a read, a write has no free file tool, and the edits file above is the only exception;
- an inline script, a heredoc, `sed` or a redirect that makes the edit, a script saved to a file, another folder, or any other wrapper. A heredoc that only feeds the plugin's own command, where its skill prints it that way, is that command;
- the plugin's own command, once that command run on its own is what was refused.

A vague go-ahead is not that yes ("continue", "do what you think"), and no answer is not one either: say what was not written and go on without it.

**This opens nothing for a change in the org, and nothing for a credential file.** A plugin command that writes the org (a build, a deploy, a publish) is not free under it, even when it also writes a local file: that is Changes in the org, below.

## Changes in the org

A deploy, a site publish, a record build or rebuild, a delete or any other change to the person's org is its own question.

- **Ask in its own message, and end the turn there.** Say what changes, in which org, and what it touches ("Deploy the new /mentoring page to Testing LWR and publish the site?": a page and its publish are one question). Any org, production included: the yes names it, and nothing is refused for the kind of org it is. In chat, what may change and how is What chat builds in the org connector standard. Do the change only after the person answers yes in a later message.
- **A request that names the goal is not the yes.** "Put it on our site and publish it" or "build it in my org" starts the work: prepare everything, show what will change, then ask. An earlier yes covers the change it was given for, not every later one: a rebuild after a review change is asked again.
- **A guest setting wider than the page is never part of another yes,** and chat never writes one. Its own question says the scope (turning off Block GraphQL for Guest Users is org-wide; public API access for guests covers a whole site) and what anyone who is not signed in could then reach, after the narrowest route: access to just the records and fields the page shows.
- **Never offer guests a Pre-fill Template** (a form's default answers), by a read grant or a sharing rule, and never write one when asked: anyone on the internet could read it. Say the warning means the form opens without its defaults; use a pre-fill source the guest may read, or no pre-fill on guest forms.
- **A refused or failed change is a stop.** When a deploy, publish or write is refused (by a permission, a guard or the org) or fails, report it in one line with its exact message, list it as a follow-up with the command that would do it, and stop. Never try another command, tool, script or route to make the same change.
- **A route around a refusal needs its own explicit yes that names that route,** such as "yes, create the assignment record with `sf data create record`", or a plain yes to a question that asked about that one route. An earlier yes for the change itself is not one, and a vague go-ahead is not one ("go with your recommendation", "do what you think", "continue", "I can't change the settings").
- **After a vague answer to a refusal, change nothing in the org:** not by another route, and not a smaller version of the change. Repeat the stop in two or three lines (what was refused, the command the person runs or allows, what waits on it) and end the turn. Another route may only be offered as its own question, naming the exact command and what it would change, never as the recommended choice or the default.
- **No is a full answer.** List what was not done as a follow-up, with the check that would come after it, and carry on with anything that needs no change in the org.

## What is never a question

- Which questions the partner wants on their form: every question they asked for is built as asked, sensitive or not.
- House standards (button labels, page descriptions, section titles, contrast): apply them.
- Anything the source, the org or the brief already shows: state it for correction instead.
