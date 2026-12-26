---
name: sites-start
description: Plans Experience Cloud site pages built with FlowToolKit Site Blocks (Flow Tool Kit Sites). Load it first when someone wants a Salesforce site page designed, built or changed, even when they never say Flow Tool Kit, such as a landing, program or listing page, "make our site look like this", or a page that holds a form. Not for websites outside Salesforce.
---

# Sites Start

The entry point for site pages. It settles what only the person can answer, states a short plan, and runs the site skills in order. Flow Tool Kit (Sites) works with the **Flow Tool Kit** plugin from the same marketplace: the project setup, the org connection, the brand kit, the forms and guest access are its skills, loaded by name here.

**Which surface, before the first reply.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is). **Claude Code** is the terminal, an IDE, or claude.ai/code, when the session's own instructions say so.

Every hand-off loads the next skill with the Skill tool (in chat, read its SKILL.md): never read a skill's SKILL.md as a plain file in Claude Code, and never skip one.

## 1. The project and the org

- **The project config.** Read `flow-tool-kit.json` at the project root ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)). No config, or a new org: load `flow-tool-kit:ftk-start` with the Skill tool and run its setup step, then come back here. Flow Tool Kit not installed: say so in one line ("Install Flow Tool Kit from the same marketplace; Sites uses its setup, forms and guest access skills.") and go on with the design, which needs no org.
- **Which org.** Use the connector or alias the config records; with more than one, never pick silently ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)). Reads come before any change, and every change in the org waits for a yes that names the org.
- **The sign-in, before the canvas or the first yes.** Check each way this round will reach the org, now: one read through the connector; `sf org list` for the CLI alias (connected or not); and, when the round will use the person's Chrome in the org (Builder, Setup, a publish by hand), the org's Setup page in a new Chrome tab, where a login page means signed out. Signed out: say it in one line with what to do ("Chrome is signed out of <org>. Sign in there, then tell me."), and draw the canvas meanwhile. **Never ask for a password or a code, and never enter one**, even one the browser offers to fill in.

## 2. The brand kit

Ask once, with the first plan, whether the page uses the organization's brand kit ([../../shared/standards/brand-kit.md](../../shared/standards/brand-kit.md)). Use: design-to-blocks reads it. Update, new or a custom design: load `flow-tool-kit:brand-kit` with the Skill tool as its own step, after the first canvas.

**Asked for their brand, the page carries it, fonts and logo included.** Never advise leaving them off because they are site-wide settings: on an LWR site the fonts, corners and logo can go on this page alone. What can only change the whole site is its own question: it says it changes every page of that site, gives a recommendation that fits what was asked, and says what the page looks like without it ([brand-on-the-page.md](../design-to-blocks/references/brand-on-the-page.md)).

## 3. The plan, then the skills in order

| The request | Steps, in order |
|---|---|
| A site page with no form (a landing page, program page or listing) | org-catalog when the page shows records, design-to-blocks, brand-kit if chosen (after the first canvas), build-site-pages, sf-guest-audit when guests see records |
| A site page with a form | the form route in Flow Tool Kit first when the form is not built, then design-to-blocks, build-site-pages, flow-access-fix and sf-guest-audit for guests (load each with the Skill tool: `flow-tool-kit:ftk-start`, `flow-tool-kit-sites:design-to-blocks`, `flow-tool-kit-sites:build-site-pages`, `flow-tool-kit:flow-access-fix`, `flow-tool-kit:sf-guest-audit`) |
| A form on a site page that exists | load `flow-tool-kit:new-record-page-form` with the Skill tool |

To draw the page, load `flow-tool-kit-sites:design-to-blocks` with the Skill tool; to build the approved design in the org, load `flow-tool-kit-sites:build-site-pages` with the Skill tool. org-catalog, brand-kit, flow-access-fix and sf-guest-audit are Flow Tool Kit's: load `flow-tool-kit:org-catalog`, `flow-tool-kit:brand-kit`, `flow-tool-kit:flow-access-fix` or `flow-tool-kit:sf-guest-audit` with the Skill tool at their step. State the plan in plain words, one line per step, then start the first step in the same reply.

## The Site Blocks design system

This plugin ships one design system, **FlowToolKit Site Blocks**, in its own `design-system/` folder: `README.md`, `Choosing-blocks.md` (how to pick blocks for a page), `tokens.json`, `tokens.css`, the index, `components/` (the bundle, the Aura and LWR stylesheets, `index.d.ts`, one card per block, and the libraries in `components/lib/`) and `assets/` (the packaged photos and volunteer art).

**Flow Tool Kit 5.10 blocks.** A plan may offer, by name, the **Text** block (Text, Accordion or Tabs), the **Heading** block (Classic, with Pills, a Number and the Side Rule), **Heading Level** H1 to H3, the Record Card and pill colours, and the block's object for Insert Field. Building them needs Flow Tool Kit 5.10 or later in the org: design-to-blocks and build-site-pages read the version and say so in one line.

This folder holds the files about it:

| File | What it holds |
|---|---|
| `kits.json` | The kit's version and content checksum, and the plugin version it ships with |
| `tools/schema.json`, `tools/column_limits.json` | Every block type, field and collection, and the narrowest column each design holds up in (design-to-blocks reads them) |
| `images.json`, `images.html` | The packaged images by Content Asset name, and a contact sheet of the photos to show the person |
| `THIRD_PARTY_NOTICES.md` | The licences of the bundled code and art |

**A canvas never needs an installed design system:** design-to-blocks writes the kit's own files into the canvas. Only when the person wants to use Site Blocks themselves, follow Flow Tool Kit's design system step (load `flow-tool-kit:ftk-design-system` with the Skill tool) with `--kit site-blocks --kits-dir <this skill's folder>` on its `ds_install.py` and `check_copy.py`, and install Forms first, which Site Blocks links to. `python3 <ftk-start>/scripts/ds_install.py status --kits-dir <this skill's folder>` checks this plugin's own kit files.

## Rules

- This folder and the design system may be read-only: copy a file out before changing it.
- The design system previews what the package renders. Production pages come from the Flow Tool Kit components in the org.
- Every question follows [../../shared/standards/asking.md](../../shared/standards/asking.md).
- **No yes is asked over an open check.** Every Fix row on the canvas's checklist is fixed, or told to the person in the same message ([brand-on-the-page.md](../design-to-blocks/references/brand-on-the-page.md), Checks still open).
- **A form button for logged-out visitors on LWR goes on a Record Card.** On a hero or any other block it does nothing for them, a known Flow Tool Kit problem that publishing does not fix: say so before the build (that page, Buttons that open a form).
- **A guest setting wider than the page is its own question.** Turning off Block GraphQL for Guest Users is org-wide, and turning on public API access covers the whole site: name the scope and what it exposes, try the narrowest route first, and never bundle it into another yes ([guest-access.md](../build-site-pages/references/guest-access.md), Guest settings that are their own question).
- **Never offer guest read access or a sharing rule on a form's Pre-fill Template** (its default answers). Say what the warning means, and use a pre-fill source the guest may read, or no pre-fill on guest forms (that page, The pre-fill warning on a guest form).
