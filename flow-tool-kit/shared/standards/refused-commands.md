# A command or an edit that was refused, or a command that stopped

Read when a permission, a guard or a tool refused a read or a write to a local file, or when a script stopped with a message. A refused change in the org is a stop: [org-changes.md](org-changes.md).

**Contents**

- A refused read
- A refused write to a local file
- A command that stops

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

**This opens nothing for a refused change in the org.** That stays with Changes in the org ([org-changes.md](org-changes.md)): no other route without an explicit yes that names it, and a vague go-ahead is not one.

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

**This opens nothing for a change in the org, and nothing for a credential file.** A plugin command that writes the org (a build, a deploy, a publish) is not free under it, even when it also writes a local file: that is Changes in the org ([org-changes.md](org-changes.md)).

## A command that stops

A command that stops is fixed from what it printed: correct what the message names and run the same command again. The script's source is not read to get past it.

When it names a question nobody answered, ask the person; never write the answer yourself. When the message does not say what to do, tell the person in one plain line what could not be done, and go on only with what does not depend on it. **Nothing is written to the org past a check, a read or a build that stopped,** whatever yes came before. A change in the org that failed is a stop too ([org-changes.md](org-changes.md)).
