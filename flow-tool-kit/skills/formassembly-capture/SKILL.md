---
name: formassembly-capture
description: Captures every form in an organization's FormAssembly account at once (designs, rules, calculations and Salesforce connectors) to archive it or convert it to Flow Tool Kit (FTK). Use when an organization is leaving FormAssembly with more than a few forms, or to archive, inventory or bulk-convert an account. Needs Claude Code; for one form, or in chat, use form-migrate.
---

# FormAssembly account capture

Capture every form in a FormAssembly account into the project, prove the capture is complete, and turn it into what a rebuild needs: one readable folder per form, a map of how the forms connect, one flow plan for the whole account, a checked plain-language summary per form, and review pages.

This is the bulk companion to **form-migrate**: a form captured here and a form read by form-migrate give the same `ir.json`. Use form-migrate for one form; use this skill for an account.

## Rules for every run

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

- **The token never reaches a file or the chat,** and one pasted into the chat is never used (below).
- **Respondents' answers are never read unless the person turns it on:** an archive of form designs and connectors needs none of them.
- **The check pass is never skipped,** and a claim it cannot prove stays "unclear".
- **A connector page is only ever read,** in its read-only view, and Claude never types the person's password.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | What works |
|---|---|
| Claude Code on your computer | Everything: the API, exports, and the optional browser step for connector pages, where the person signs in themselves |
| Claude Code on the web | The API and exports. No browser step: nobody can sign in to a browser on the cloud machine, so connector pages come as exports |
| claude.ai chat | No account capture, whatever the chat has (a shell and a cloud workspace included). Step 0 below is the whole answer |

## Before you start

0. **Check the surface first. In claude.ai chat, stop here** (the claude.ai app, with or without a shell, a folder and a cloud workspace, or a session that is not sure: that is chat, never "Claude Code on the web"). Ask nothing about access, name no environment variable to set, and run no script. Say, in your own words, before anything else:

   > A whole-account capture runs in Claude Code, on your computer or on the web, where your FormAssembly token stays out of the conversation (never paste a token here). In this chat I convert one form at a time, from its link: paste it and I'll open it in Claude in Chrome. To carry over what your FormAssembly connectors did, you can give access to your FormAssembly account or export the connectors there. Which form should we start with, or would you rather run the whole capture in Claude Code?

   **One form's link in chat** (`tfaforms.com/<id>`, or an instance's address) is where the conversion starts, in form-migrate: a public form (`www.tfaforms.com/<id>`) is fetched first by the chat's own code, read only, never this skill's account scripts. When the code cannot reach `tfaforms.com`, or for an instance's address, open it in Claude in Chrome, checked first (off: how to turn it on, with the reminder to allow `tfaforms.com`, in the first reply, beside the look question when the look is not said). Never ask for the page to be downloaded, saved or attached.

   When they give a form's link, load `flow-tool-kit:form-migrate` with the Skill tool (in chat, read its SKILL.md) for that form. Everything below is Claude Code only.
1. **The plugin is installed whole.** The scripts import form-migrate's reader in place; `scripts/reader.py` stops with a clear message when it is not there.
2. **Read the project config,** `flow-tool-kit.json` at the project root ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)), for the org's edition (paid or free): it decides how the flow plan's packaged rules take their answers.
3. **Output goes in the project**, under `_formassembly/` at its root. Add `_formassembly/raw/` to `.gitignore`: it holds API listings and browser bundles.
4. **Ask which access the person has**, in one question, and say what each gives:
   - **A FormAssembly API access token** (the default): every form, its markup, its connector list and the response counts, with no browser and no respondents' answers. Connector mappings still need step 4.
   - **Exports**: one folder per form with the saved form page and each Salesforce connector's read-only view page. Works without a token, and fills in the connector mappings the API does not give.
   - **Both** (the most complete without a browser): the API first, then exports for the connector pages.

   How to get a token, where to put it and how to save exports: [references/getting-the-forms.md](references/getting-the-forms.md).

**The token (Claude Code only).** It goes in the environment variable `FORMASSEMBLY_ACCESS_TOKEN`, which the person sets in their own terminal before they start Claude Code ([references/getting-the-forms.md](references/getting-the-forms.md), Where the token goes): never in a file (no `.env`, no settings file, no notes) and never in the chat.

The scripts send the token to FormAssembly and nowhere else and never print it; `verify.py` fails if any file in `_formassembly/` holds it. If someone pastes a token into the chat, do not use it: tell them to revoke it in FormAssembly and create a new one.

## The run

All paths are relative to the project root; `<skill>` is this skill's folder. `-I` runs Python isolated from the environment's Python paths, because the scripts read files downloaded from another system.

| # | Step | How | Stop when |
|---|---|---|---|
| 1 | Collect through the API | `python3 -I <skill>/scripts/collect.py api` (`--admin` with an admin token lists every form in an Enterprise instance; `--forms 101,102` limits the run). Writes `inventory.csv` and `archive/<id>/` | It prints `error:` (token missing or refused): fix the access, never work around it |
| 2 | Collect from exports | `python3 -I <skill>/scripts/collect.py exports <folder>`. Alone, or after step 1 to add connector pages. A run updates only the forms it reads | |
| 3 | Verify | `python3 -I <skill>/scripts/verify.py`. FAIL lines are lost data or a kept secret; GAP lines are Salesforce connectors whose mapping is not captured yet | Any FAIL: fix that form (re-save its export, or rerun steps 1 to 2 with `--forms`), verify again |
| 4 | Connector gaps | Show the GAP list and ask how to fill it (below). Default: exports | |
| 5 | Keep list | Show the status counts and the "keep too?" lines verify printed (forms a likely kept form sends people to). Ask which statuses and which suggested forms to keep, once. Default: active + check + the suggestions. Many forms at `check` means last use is unknown, not that they are in use (The keep list, below) | |
| 6 | Build | `python3 -I <skill>/scripts/build.py --title "<Organization> FormAssembly archive" --status active,check --forms <suggested ids>`. Writes `kept.txt`; everything after reads only those forms | A form prints `FAILED`: read its error, fix the capture, rebuild |
| 7 | Account map and flow plan | `python3 -I <skill>/scripts/account_map.py`, then `python3 -I <skill>/scripts/flow_plan.py` (it also scans `force-app*` for controller clones the org already has) | |
| 8 | Summaries | One `archive/<id>/summary.md` per built form, following [references/summary-outline.md](references/summary-outline.md). For more than about ten forms, split the forms between two helper agents; otherwise write them yourself | |
| 9 | Check pass | Required, never skipped: a fresh pass (a helper agent, or you after the summaries are done) following [references/check-pass.md](references/check-pass.md). Its table goes in `_formassembly/check-pass-report.md` | A claim it cannot prove stays "unclear" |
| 10 | Pages | Rerun step 6 with the same options (so the index links the summaries), then `python3 -I <skill>/scripts/render_pages.py --title "<Organization> FormAssembly archive"`. Open `_formassembly/pages/index.html` from the folder, or publish `pages/` as one multi-file page where your Claude Code has an artifact tool (`index.html` plus every `forms/<id>.html` at the same path) | |
| 11 | Hand off | Below | |

Steps 6, 7 and 10 are deterministic and rerunnable, and none of them touches `summary.md`: rerun them after any recapture.

### Filling the connector gaps (step 4)

The API lists every connector but not its mapping in readable form, so the mapping is taken only from the connector's **read-only view page**. Offer, in this order:

1. **Exports (default, works everywhere).** The person opens each listed connector in its read-only view and saves the page into `<exports>/<form id>/connector-<connector id>.html`; then step 2 and step 3 again. verify.py prints the form ids to fill.
2. **The browser step (Claude Code on your computer only, ask first).** Ask: "Do you also want me to capture the Salesforce connectors (prefill and submit) for these forms in a browser? That needs a browser window where you sign in to FormAssembly yourself; I never type your password." Only on a yes, follow [references/getting-the-forms.md](references/getting-the-forms.md), "The browser step". It reads only the connector pages of the listed forms.
3. **Go on without them.** The archive is still built; each form without its connector pages carries connector coverage `not_captured` (unknown, never "none"), and its summary says so.

### The keep list (step 5)

Capture every form; the keep list only decides what gets built and summarized. The four statuses (active, inactive, never used, check), what each means and the 12-month window: [references/outputs-and-checks.md](references/outputs-and-checks.md), The statuses.

By default the API gives response counts only, so every used form is "check", which the default keep list keeps. When the person wants active and inactive told apart, ask once: "To tell which forms were used in the last 12 months, I can read one response from each used form, keep only its submission date, and discard the rest straight away. Nothing from it is saved. Shall I?" Only on a yes, run `collect.py api --response-check`.

The alternative that reads no answers: ask the person for each form's last response date (from FormAssembly's own response list) in a `forms.csv`, and run `collect.py exports` with it.

### Hand off

Load each skill below with the Skill tool (`flow-tool-kit:form-design`, `flow-tool-kit:form-migrate`, `flow-tool-kit:new-mapping-flow`, `flow-tool-kit:org-catalog`, `flow-tool-kit:build-form-component`); in chat, read its SKILL.md.

| What | Goes to |
|---|---|
| Each kept form's `archive/<id>/ir.json` | **form-design** (through ftk-start), as form-migrate's output would; run **form-migrate**'s planning on it first when you want the field plan and the questions for the org |
| `flow-plan.md` | **new-mapping-flow**, Step 0, "a whole account moving off FormAssembly": each conversion rule once, each prefill flow once |
| `account-map.md`, Shared component candidates | **org-catalog** (does the org already have it?) and **build-form-component** (one shared component per candidate) |
| The pages and summaries | The people deciding the rebuild: what each form did, checked |

## Before reporting it done

`verify.py` is the only completeness check. What it enforces, every file each step writes and why the run is shaped this way: [references/outputs-and-checks.md](references/outputs-and-checks.md). Check the capture against [references/common-mistakes.md](references/common-mistakes.md).

Naming and descriptions for anything built from this archive follow [documentation.md](../../shared/standards/documentation.md), section 6.
