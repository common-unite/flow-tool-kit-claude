---
name: design-to-blocks
description: Designs Experience Cloud pages with the FlowToolKit Site Blocks design system, as a review canvas at desktop and phone width, before build-site-pages builds them (a landing, donation or program page, a portal, a listing, a record page, a microsite or a whole new site). Use for "can you build a page in the site?", "can you design a new site?", "could you build a donation landing page?", or turning someone else's design into site blocks.
---

# Design to Blocks

Designs Experience Cloud pages the way `flow-tool-kit:form-design` designs forms: research and intake, a design as data, one review canvas drawn from it with the real components, review by comments pinned on the canvas, then the handoff.

**Not a front door.** When sites-start has not run in this conversation, load `flow-tool-kit-sites:sites-start` with the Skill tool first (in chat, read its SKILL.md) and come back here at its design step: it settles the project, the org and the brand question, which this page takes as answered. Start here directly only for a site whose folder already exists (a redraw, a review round).

**The skills written `flow-tool-kit:<skill>` belong to Flow Tool Kit (Forms)**, the other plugin of the same marketplace: `flow-tool-kit:org-catalog`, `flow-tool-kit:brand-kit`, `flow-tool-kit:form-design`, `flow-tool-kit:build-template`, `flow-tool-kit:new-record-page-form`, `flow-tool-kit:flow-access-fix`, `flow-tool-kit:sf-guest-audit` and `flow-tool-kit:build-custom-lwc`. Load each by that full name with the Skill tool at its step (in chat, read its SKILL.md); a bare name finds nothing, because this plugin holds only the three site skills.

When the session lists none of them, Flow Tool Kit (Forms) is not installed: say so in one line ("Install Flow Tool Kit (Forms) from the same marketplace; Sites uses its catalog, brand, form and guest access skills."), go on with the design, which needs none of them, write what the missing skill would have answered as a question (a Form Slot's template, a Repeater's object, the brand), and never do that skill's work from memory.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

- **`page.json` is the source of truth and the canvas is drawn from it.** A change goes into the JSON and only the affected artboards are redrawn; an edit made on the canvas anyway is pulled back into the JSON before the next redraw ([references/review.md](references/review.md)). If the drawing were the source, the build would ship something nobody approved.
- **Names come from the org, never memory:** a Repeater's object, fields and filter values.
- **Never an invented number** in the copy.
- **Never use a design system from anyone else's account.**
- **Never a login in the conversation.** No question, choice or file asks for, offers or takes a password, token, session id, key or auth URL ([org-changes.md](../../shared/standards/org-changes.md), Never a credential in the conversation).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

**Requirement: the Design feature on the person's claude.ai account.** The review canvas is a Design artifact. Say this at the start, before drawing, and check it then: without it the build still runs from `page.json`, but there is only the plain fallback page. How to check, what to say, and what works in each runtime: [references/canvas.md](references/canvas.md), Where it runs.

Run every script by its path in this skill's `scripts/` folder, with `python3 -I`. The worked example is `examples/riverside-sample/`: a listing and a record page drawn to every house rule.

## Before drawing

What to read from each, and what to do when it is not there: [references/before-drawing.md](references/before-drawing.md).

1. **The project config,** `flow-tool-kit.json`: the org's edition, audiences, platforms, catalog and the link to the person's **FlowToolKit Site Blocks** design system. No link is no blocker: the canvas gets its files from the kit the plugin ships.
2. **The org catalog,** `flow-tool-kit:org-catalog`'s `catalog.json`: the platforms and the Form Templates. No catalog: say so in one line and mark every Form Slot and Repeater object as a question.
3. **The brand kit**, if the person chose one: the `<Organization> brand` design system, never looked for in the org ([brand-kit.md](../../shared/standards/brand-kit.md)). `flow-tool-kit:brand-kit` makes a kit, and **brand-kit never runs inside this design**: none found, draw the first canvas with the plain look, then offer once, under it, to make the kit as its own step (from a website given).

   **Their brand is on the page, fonts and logo included; a form button for guests on LWR goes on a Record Card**: [references/brand-on-the-page.md](references/brand-on-the-page.md).
4. **The design system:** its `README.md` and `Choosing-blocks.md`. Call a part a gap only after looking up the block's settings ([references/rebuild.md](references/rebuild.md)).
5. **The rules.** [references/house-rules.md](references/house-rules.md) (the plugin's defaults for every site: rich block use is the norm), then the project's own `_site/<slug>/house-rules.md` when it exists (what this organization's reviewers asked for, which wins over a default).

## 1. Research and intake

Write what you learn into `_site/<slug>/intake.md` before asking anything; the format and the questions are in [references/intake.md](references/intake.md) (the research, a copy deck with never an invented number, then one message of questions).

## 2. Plan each page

**Nothing is drawn before the plan is settled:** one page or one for each record, who sees it, the site type, the states of a record, and each section by what it does and then the feature that does it. Read [references/plan-the-page.md](references/plan-the-page.md), which has the command, then run `scripts/start_site.py`. It takes what the project already knows, prints only what is still open with the line that gives it, and writes `site.json` and each page's outline. Show the person the plan with the questions of step 1, in the same message.

## 3. Draw the canvas

1. **A design someone gives you is rebuilt as drawn**: its arrangement, colours and gaps; nothing is added, improvements are only offered. Read [references/rebuild.md](references/rebuild.md) first.
2. **Fill each page's outline**, `_site/<slug>/pages/<urlName>.json` ([references/page-json.md](references/page-json.md)). For a new design, start each page from the closest Page example card in the design system; give every section its `_design.designCard`; copy the block JSON from that design card and change only words, images and palette colours. Header and footer go in `site.json` `page`, so one comment changes them on every page.

   **Before any Repeater, read [references/listings.md](references/listings.md)**: its field names come from the org, never memory, and one object's cards are one shared card.

   Offer the 5.10 **Text** and **Heading** blocks, Heading Level, card and pill colours and Insert Field by name. Design shapes to blocks, page patterns and the palette: [references/mapping.md](references/mapping.md).

   **The HTML Editor** is for content no block covers: at most two on a page, each naming in `_design.reason` why no block does the job, static HTML and inline styles only ([references/html-editor.md](references/html-editor.md)).
3. **Generate:**

   ```bash
   python3 -I scripts/build_site_review.py --site _site/<slug> [--mode chat]
   ```

   It refuses a page whose plan is open and, naming the section, a block key or value the package does not take and markup that runs code. Read every indented line under its summary: **each open check is fixed, or told to the person in the message that asks for the yes** ([references/brand-on-the-page.md](references/brand-on-the-page.md)). A redraw prints only the publish calls for the files that changed; add `--published all` when every call of the last draw went through.
4. **Create the canvas, upload the images, publish**: [references/canvas.md](references/canvas.md), which also holds what the generator refuses, draws and writes. The canvas serves an image only as an upload to it, so every image an artboard draws is uploaded first and recorded with `--record-blobs`.

## 4. Look at it before saying it is done

**In Claude Code:** `node scripts/site_review.cjs check _site/<slug>/design` measures and screenshots every artboard into `design/render/`, the phone at a real 390px. Fix every failure it names in `page.json` before anyone sees the page, and never report the check as passed with a line left. After publishing, `scripts/site_review.cjs site` plays the canvas's own artboards. Open every screenshot: the checks measure, they do not judge.

**In chat:** open the published canvas and look at every artboard, **once, at the end of a round of changes**: after the round's last publish, before saying it is done, never after each publish in between.

What to check at least: [references/review.md](references/review.md), Looking at the canvas.

## 5. Review

Comments pinned on the canvas are the review. Each round: pull any edits made on the canvas back into `page.json`, apply every open comment to `page.json` (or `site.json` for the header, footer, palette or brand), regenerate, publish once, then resolve what you applied: [references/review.md](references/review.md).

When a comment states a general preference, write it in the project's own `_site/<slug>/house-rules.md`, with the date and the reviewer's words. Never add it to [references/house-rules.md](references/house-rules.md): that page is the plugin's, the same for every organization, and replaced by the next update.

## 6. Hand off

The approved `site.json` and `pages/*.json` go to **build-site-pages** (load `flow-tool-kit-sites:build-site-pages` with the Skill tool; in chat, read its SKILL.md), which writes each page for the org's site type, deploys it with the person's yes and checks it live. **The canvas carries both**, so Claude Code starts from its link alone: publish the last draw first. Before handing off:

- every Form Slot names its Form Template (build it with `flow-tool-kit:form-design` and `flow-tool-kit:build-template` first) and its `displayType` (mapping.md);
- a section that needs only a simple form (a Contact Us form creating a Case, a mailing-list signup creating a Lead) or a record display (Account or Campaign details) uses `flow-tool-kit:new-record-page-form`'s pattern, the package's Form (Dynamic Component) set up on the page, not a Form Template;
- every Repeater has its filter, sort and empty message, its names read from the org, its card offered as a Form Component, and the guest audience can read those records (`flow-tool-kit:flow-access-fix` sets guest sharing; `flow-tool-kit:sf-guest-audit` checks the exposure);
- every HTML Editor has passed its check, names its reason, and holds nothing the guest audience must not see;
- `intake.md` lists where the build will differ from the design and why (no segmented bar in a block, one photo instead of a mosaic, placeholder photos until the organization sends its own). The person sees this list with the preview.

## Done when

- `build_site_review.py` runs clean: no errors, every check passes, or the person was told of the miss and it is in the page's `_design.accepted`.
- Every section names its job and design card; no block sits at its defaults; images are package demo photos or the organization's own, uploaded to the canvas.
- Every HTML Editor passes `htmlcheck.py` and names its reason.
- The canvas has been looked at at both widths after the last publish, and the person has the canvas link (or `review.html`), `site.json`, `pages/*.json` and `intake.md`.
- Open items are in Content to collect, not hidden: `[CONFIRM: ...]` copy, sample records, Repeater objects and filters, Form Templates to build.

Before reporting the design done, check it against [references/common-mistakes.md](references/common-mistakes.md).
