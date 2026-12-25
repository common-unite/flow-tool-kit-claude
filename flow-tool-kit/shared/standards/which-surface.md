# Where this runs: which surface, and how a chat reads

Which surface a session is on, how a chat reads the plugin's pages and a form's link, and how the plugin itself is treated. How a question is asked: [asking.md](asking.md).

**Contents**

- Which surface this is
- Reading the plugin's pages in chat
- A form link in chat
- Websites Claude may reach
- The plugin itself

## Which surface this is

Every table of what works in chat and in Claude Code turns on this one test. Make it before the first reply, by where the person is. **Two signs disagree, or it is not sure: it is chat.**

- **Chat** is the claude.ai app, on the web, on desktop or on a phone. It is chat also when it has a shell, Python, a working folder, a cloud workspace, the plugin's files under a `.claude` folder, web tools, an artifact tool, or notes that say its harness is built on Claude Code.
- **Claude Code** is the terminal, an IDE, or claude.ai/code. Its one sign: the session's own instructions say that is what the person is using (Claude Code in their terminal, its IDE extension, a repository opened at claude.ai/code). With that sign it is Claude Code, whatever is missing (`sf`, a project, an org); notes about what the harness is built on are not that sign.

Never decide it from a tool, a shell or a path alone, never by trying something to see whether it works, and never ask. What a page gives Claude Code alone (opening a form's link, `sf`, a deploy, a headless browser, `--surface code`, `--mode code`) is not for a chat, even when the chat has the means.

**In Claude Code, no reply sends the person to Claude Code**, a build through a connector included: they are in it. Where a page's chat words say "or Claude Code", this session offers what it does itself (the Salesforce CLI, when it is signed in to the org) or Setup, and leaves the rest out. A script that words a question for both surfaces is run with `--surface code` here.

## Reading the plugin's pages in chat

One command prints at most 30,000 characters. A longer output is cut and kept in a file under `.claude`, and **opening that file asks the person for permission: the reply stops there.**

- **One page per command,** several commands in one step. Every page of this plugin fits in one command; two pages together may not.
- **An output was cut:** read that page again from the page itself, in parts by line number (`sed -n '1,60p' <page>`, then `sed -n '61,120p' <page>`). Never open, print or copy the file the cut output was kept in. A command's own cut output: run the command again into a file in the project and read that in parts.
- **A data file** (`index.d.ts`, `schema.json`, a describe) is searched for what is needed, never printed whole.

## A form link in chat

- **The conversion starts from the pasted link,** whatever the builder (FormAssembly, Google Forms, Microsoft Forms, Jotform and the rest). A public FormAssembly form (`www.tfaforms.com/<id>`) is fetched first by the chat's own code, read only, with form-migrate's capture script on its form id, which gets every question, rule, formula and custom script; when the code cannot reach `tfaforms.com` (Websites Claude may reach, below), go on in Claude in Chrome, whose read runs the same script and prints the same read line, and say so in one line after that line.
- **Any other link** is opened in Claude in Chrome, checked first: when it is off, say how to turn it on, with the reminder below, and stop.
- **The link is read once, whole, in the first reply, before the look question:** every page, question, choice and rule goes into `ir.json` then, and after the look answer nothing opens the link again, in Chrome or by a fetch. What that read lacks is said as not captured, and the person adds it.
- **Never ask anyone to download, save or attach the page or its source.** The form is read in one working tab, read only (nothing typed, clicked or set on it, so it closes without "Leave site?"), closed afterward, with nothing written into the page (form-migrate's chat-extraction.md, Reading a link in Claude in Chrome); a part Chrome withholds is named in one line, never asked for again in another shape. A tab that still will not close is left open and said in one line.
- **The only fallback,** when Chrome cannot be turned on: the person pastes the form's questions and choices.
- **Say the conversion simply,** in one line: what the form creates in Salesforce ("Each submission creates a Contact and a Form Submission."). Then, briefly: to carry over what the old FormAssembly connector did, the person can give access to their FormAssembly account, or export its connectors there.

## Websites Claude may reach

Two separate places allow a website, and a reminder names both, in plain words:

1. **The domains Claude is allowed to reach,** an Owner setting in claude.ai (Organization settings, Capabilities, the allowed domains for code execution): add the organization's own website, and for a FormAssembly form `tfaforms.com` too. Without it the chat's code stops with an error such as "Tunnel connection failed: 403". A new chat picks up the change.
2. **Claude in Chrome:** allow the same website there, so it reads every page without asking each time.

## The plugin itself

- **Never clone, edit, repackage or re-save the installed plugin or any of its skills from a chat,** and never offer to or tell anyone to: no copy, no corrected skill or script, no line for them to change. A copy gets none of the plugin's fixes and can be mistaken for it. A check that looks wrong is said as the plugin's own problem, with what works today.
- **Someone wants a step to work differently:** help them write a small companion skill of their own, or instructions for their claude.ai Project, that sit beside the plugin and change only that step. Never a copy of the whole plugin, or of one of its skills.
- **Their own skills and Project instructions are read and followed,** as long as they ask for nothing this plugin refuses (a credential in the conversation, a change in the org without a yes).
- **For a team,** recommend that an Owner installs the plugin for the whole organization: members cannot edit an organization-managed plugin, so everyone runs the same version.
