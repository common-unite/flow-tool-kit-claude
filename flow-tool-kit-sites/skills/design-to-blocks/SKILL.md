---
name: design-to-blocks
description: Designs Experience Cloud pages with the FlowToolKit Site Blocks design system, as a review canvas at desktop and phone width, before build-site-pages builds them: a landing, donation or program page, a portal, a listing, a record page, a microsite or a whole new site. Use for "can you build a page in the site?", "can you design a new site?", "could you build a donation landing page?", or turning someone else's design into site blocks.
---

# Design to Blocks

Designs Experience Cloud pages the way `flow-tool-kit:form-design` designs forms: research and intake, a design as data, one review canvas drawn from it with the real components, review by comments pinned on the canvas, then the handoff.

**Not a front door.** When sites-start has not run in this conversation, load `flow-tool-kit-sites:sites-start` with the Skill tool first (in chat, read its SKILL.md) and come back here at its design step: it settles the project, the org and the brand question, which this page takes as answered. Start here directly only for a site whose folder already exists (a redraw, a review round).

**The skills written `flow-tool-kit:<skill>` belong to Flow Tool Kit (Forms)**, the other plugin of the same marketplace: `flow-tool-kit:org-catalog`, `flow-tool-kit:brand-kit`, `flow-tool-kit:form-design`, `flow-tool-kit:build-template`, `flow-tool-kit:new-record-page-form`, `flow-tool-kit:flow-access-fix`, `flow-tool-kit:sf-guest-audit` and `flow-tool-kit:build-custom-lwc`. Load each by that full name with the Skill tool at its step (in chat, read its SKILL.md); a bare name finds nothing, because this plugin holds only the three site skills. When the session lists none of them, Flow Tool Kit (Forms) is not installed: say so in one line ("Install Flow Tool Kit (Forms) from the same marketplace; Sites uses its catalog, brand, form and guest access skills."), go on with the design, which needs none of them, write what the missing skill would have answered as a question (a Form Slot's template, a Repeater's object, the brand), and never do that skill's work from memory.

**Requirement: the Design feature on the person's claude.ai account.** On any Claude plan, the review canvas is a Design artifact, so the person needs Design turned on for their claude.ai account (in an organization, an admin may enable it) to see and comment on it. Without it the build still runs from `page.json`, but there is no visual canvas review, only the plain fallback page described under Where it runs. Say this at the start, before drawing. Check it then: a session with no Artifact tool, or whose tool lists no Design type, cannot publish the canvas, so say which of the two in one line, with where the canvas works (claude.ai chat, or Claude Code signed in to claude.ai), and never offer to publish it. With both, publish, and report a refusal in its own words before handing over the page.

How each step here matches `flow-tool-kit:form-design`'s: [references/page-json.md](references/page-json.md), Forms and Sites side by side.

`page.json` is the source of truth and the canvas is drawn from it. In a review a change goes into the JSON and only the affected artboards are redrawn; if the drawing were the source, the build would ship something nobody approved. Nobody edits the drawing by hand, and an edit made on the canvas anyway is pulled back into the JSON before the next redraw ([references/review.md](references/review.md)).

The worked example is `examples/riverside-sample/` (an invented community fund): a listing and a record page drawn to every house rule.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

What works in each runtime: [references/canvas.md](references/canvas.md), Where it runs.

Python 3 standard library for every script; Node and Playwright for the measure and render checks. Run every script by its path in this skill's `scripts/` folder, with `python3 -I`.

**Never a login in the conversation.** No question, choice or file asks for, offers or takes a password, token, session id, key or auth URL ([_shared/standards/asking.md](_shared/standards/asking.md), Never a credential in the conversation).

## Before drawing

1. **The project config.** `flow-tool-kit.json` at the project root (in chat: from a form design canvas the person links, read by `flow-tool-kit:form-design`'s `canvas_state.py read`, and among the conversation's or the claude.ai Project's files, where the newer answers win), written by `flow-tool-kit:ftk-start` (sites-start sends there for setup). It holds the link to the person's own **FlowToolKit Site Blocks** design system (`design_systems.site_blocks.url`) and, per org, the edition (paid or free), the audiences (guest, portal, internal), the platforms and the catalog. No Site Blocks link is no blocker: the canvas gets its files from the kit the plugin ships, in chat and Claude Code alike. Never use a design system from anyone else's account.
2. **The org catalog.** `flow-tool-kit:org-catalog`'s `catalog.json` names the platforms (Outbound Funds, Nonprofit Cloud, NPSP, person accounts), and the org's Form Templates (a Form Slot names one). Person accounts come with that skill's field read, not its first read: for a portal site, run that read for Account and Contact here, at intake (one round), and save the platforms; if it cannot run, say person accounts were not read, never a guess. No catalog (no org connected): say so in one line and mark every Form Slot and Repeater object as a question.
3. **The brand kit**, if the person chose one: the `<Organization> brand` design system, an artifact in the Claude account that is logged in, found and read as [_shared/standards/brand-kit.md](_shared/standards/brand-kit.md) says (`project/brand-kit.json` and the pictures, by their paths, never copied and never looked for in the org) into `_brand/<slug>/`, with its `canvas/` images. `start_site.py` reads it. No kit is fine: the palette falls back to the design system's defaults and the brand board marks the tone and copy to confirm. `flow-tool-kit:brand-kit` makes a kit, as its own step: **brand-kit never runs inside this design** (same page, Its own step): none found, draw the first canvas with the plain look, then offer once, under it, to make the kit as its own step (from a website given); when it is published, put its palette, fonts and pictures in `site.json` (never `--force`, which starts the site over), regenerate and publish once.
4. **The design system.** In Claude Code read the person's design system (`project/README.md` and `project/Choosing-blocks.md` of the artifact in the config); in chat read `README.md` and `Choosing-blocks.md` in the plugin's own `design-system/` folder, Site Blocks (its folder in any install layout: `python3 _shared/lib/siblings.py design-system`, run from this skill's folder). Each block card lists its numbered designs, column limits and phone behaviour. Call a part a gap only after looking up the block's settings (rebuild.md).
5. **The rules.** [references/house-rules.md](references/house-rules.md) (the plugin's defaults for every site: rich block use is the norm), then the project's own `_site/<slug>/house-rules.md` when it exists (what this organization's reviewers asked for, which wins over a default), [references/mapping.md](references/mapping.md) (design shapes to blocks, page patterns, the palette), [references/html-editor.md](references/html-editor.md) (custom markup), and `_shared/standards/documentation.md` for anything the build will describe.

## 1. Research and intake

Write what you learn into `_site/<slug>/intake.md` before asking anything; the format and the questions are in [references/intake.md](references/intake.md) (In short: the research, a copy deck with never an invented number, then one message of questions).

## 2. Draw the canvas

1. **Start the site folder** from what the project already knows:

   ```bash
   python3 -I scripts/start_site.py --slug <slug> --title "<Organization>" --site-type <lwr|aura> --page home="Home" --page funding="Funding" \
       --page fund="Fund page:/funding/:recordId:<Object_API_Name>"
   ```

   It writes `_site/<slug>/site.json`: the site type (LWR or Aura, from the org or the person's answer: every page is drawn with that type's own stylesheet), palette, fonts, logo and photos from the brand kit (the images listed in `assets` for upload), the edition, the audiences per page, and the navigation. It prints what it took from where and what is still open, including the pages the org's platforms suggest.
2. **A design someone gives you is rebuilt as drawn**: its arrangement, colours and gaps; nothing is added, improvements are only offered. Read [references/rebuild.md](references/rebuild.md) first.
3. **Write one `page.json` per page** under `_site/<slug>/pages/` ([references/page-json.md](references/page-json.md)). For a new design, start each page from the closest Page example card in the design system; give every section its `_design.job` and `_design.designCard`; copy the block JSON from that design card and change only words, images and palette colours. Header and footer go in `site.json` `page`, so one comment changes them on every page.

   **Before any Repeater, read [references/listings.md](references/listings.md)**: its field names come from the org, never memory, and one object's cards are one shared card.

   Offer the 5.10 **Text** and **Heading** blocks, Heading Level, card and pill colours and Insert Field by name ([references/mapping.md](references/mapping.md); version gate: [references/page-json.md](references/page-json.md)).
4. **Generate:**

   ```bash
   python3 -I scripts/build_site_review.py --site _site/<slug> [--mode chat]
   ```

   It refuses, naming the section, a block key or value the package does not take, a 5.10 block in an older org, an unknown type, a column set that is not one to four adding to 12, a Repeater without its object and card or with a field or filter the org would refuse, and HTML Editor or Rich Content markup that runs code or loads another document. What it draws and writes: [references/canvas.md](references/canvas.md), What the generator draws. Its one-line summary counts handoff fixes, items to collect and errors; read every indented line under it and fix the house misses before publishing. Exit 3 means only that the Site Blocks kit itself is missing (install the whole plugin, or pass `--kit`). A redraw prints only the publish calls for the files that changed; add `--published all` when every call of the last draw went through ([references/canvas.md](references/canvas.md)).
5. **Create the canvas, upload the images, publish**: [references/canvas.md](references/canvas.md). The canvas serves an image only as an upload to it, so every image an artboard draws is uploaded first and recorded with `--record-blobs`.

## 3. Look at it before saying it is done

In Claude Code: `node scripts/site_review.cjs check _site/<slug>/design` draws every artboard at its own width (the phone at a real 390px), measures it and screenshots it into `design/render/`. It names each failure: fix every one in `page.json` before anyone sees the page, and never report the check as passed with a line left. After publishing, `scripts/site_review.cjs site` plays the canvas's own artboards ([references/canvas.md](references/canvas.md)). Open every screenshot: the checks measure, they do not judge. In chat, open the published canvas and look at every artboard, **once, at the end of a round of changes**: after the round's last publish, before saying it is done, never after each publish in between. What to check at least: [references/review.md](references/review.md), Looking at the canvas.

## 4. Review

Comments pinned on the canvas are the review. Each round: pull any edits made on the canvas back into `page.json`, apply every open comment to `page.json` (or `site.json` for the header, footer, palette or brand), regenerate, publish once, then resolve what you applied: [references/review.md](references/review.md). When a comment states a general preference, write it in the project's own `_site/<slug>/house-rules.md`, with the date and the reviewer's words, so the next page of this site follows it. Never add it to [references/house-rules.md](references/house-rules.md): that page is the plugin's, the same for every organization, read-only in chat and replaced by the next update.

## 5. Hand off

The approved `site.json` and `pages/*.json` go to **build-site-pages** (load `flow-tool-kit-sites:build-site-pages` with the Skill tool; in chat, read its SKILL.md), which converts each page for the org's site type (LWR first, Aura too), writes the views and block files, applies the palette through the site's branding and head tokens, deploys with the person's yes and checks every section on the live preview. Before handing off:

- every Form Slot names its Form Template (build it with `flow-tool-kit:form-design` and `flow-tool-kit:build-template` first) and its `displayType` (mapping.md);
- a section that needs only a simple form (a Contact Us form creating a Case, a mailing-list signup creating a Lead) or a record display (Account or Campaign details) uses `flow-tool-kit:new-record-page-form`'s pattern, the package's Form (Dynamic Component) set up on the page, not a Form Template;
- every Repeater has its filter, sort and empty message, its names read from the org, its card offered as a Form Component, and the guest audience can read those records (`flow-tool-kit:flow-access-fix` sets guest sharing; `flow-tool-kit:sf-guest-audit` checks the exposure);
- every HTML Editor has passed its check, names its reason, and holds nothing the guest audience must not see;
- `intake.md` lists where the build will differ from the design and why (no segmented bar in a block, one photo instead of a mosaic, placeholder photos until the organization sends its own). The person sees this list with the preview.

## The HTML Editor

The standard **HTML Editor** component is the escape hatch for content no block covers. Blocks come first: a page holds at most two, each names in `_design.reason` why no block does the job, and the markup is static HTML and inline styles only. Anything that needs code is a custom LWC (`flow-tool-kit:build-custom-lwc`), and anything site-wide belongs to the site's head markup, which its admin owns. In full: [references/html-editor.md](references/html-editor.md).

## Done when

- `build_site_review.py` runs clean: no errors, every handoff and house check passes, or each miss is named in the page's `_design.notes` with its reason.
- Every section names its job and design card; no block sits at its defaults; images are package demo photos or the organization's own, uploaded to the canvas.
- Every HTML Editor passes `htmlcheck.py` and names its reason.
- The canvas has been looked at at both widths after the last publish, and the person has the canvas link (or `review.html`), `site.json`, `pages/*.json` and `intake.md`.
- Open items are in Content to collect, not hidden: `[CONFIRM: ...]` copy, sample records, Repeater objects and filters, Form Templates to build.

## Common mistakes

Before reporting the design done, check it against [references/common-mistakes.md](references/common-mistakes.md).
