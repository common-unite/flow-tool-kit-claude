# Design to Blocks: what to read before drawing

SKILL.md, Before drawing. What each source gives, and what to do when it is not there.

1. **The project config.** `flow-tool-kit.json` at the project root (in chat: from a form design canvas the person links, read by `flow-tool-kit:form-design`'s `canvas_state.py read`, and among the conversation's or the claude.ai Project's files, where the newer answers win), written by `flow-tool-kit:ftk-start` (sites-start sends there for setup).

   It holds the link to the person's own **FlowToolKit Site Blocks** design system (`design_systems.site_blocks.url`) and, per org, the edition (paid or free), the audiences (guest, portal, internal), the platforms and the catalog. No Site Blocks link is no blocker: the canvas gets its files from the kit the plugin ships, in chat and Claude Code alike. Never use a design system from anyone else's account.
2. **The org catalog.** `flow-tool-kit:org-catalog`'s `catalog.json` names the platforms (Outbound Funds, Nonprofit Cloud, NPSP, person accounts), and the org's Form Templates (a Form Slot names one).

   Person accounts come with that skill's field read, not its first read: for a portal site, run that read for Account and Contact here, at intake (one round), and save the platforms; if it cannot run, say person accounts were not read, never a guess. No catalog (no org connected): say so in one line and mark every Form Slot and Repeater object as a question.
3. **The brand kit**, if the person chose one: the `<Organization> brand` design system, an artifact in the Claude account that is logged in, found and read as [brand-kit.md](../../../shared/standards/brand-kit.md) says (`project/brand-kit.json` and the pictures, by their paths, never copied and never looked for in the org) into `_brand/<slug>/`, with its `canvas/` images. `start_site.py` reads it.

   No kit is fine: the palette falls back to the design system's defaults and the brand board marks the tone and copy to confirm.

   `flow-tool-kit:brand-kit` makes a kit, as its own step: **brand-kit never runs inside this design** (same page, Its own step): none found, draw the first canvas with the plain look, then offer once, under it, to make the kit as its own step (from a website given); when it is published, put its palette, fonts and pictures in `site.json` (never `--force`, which starts the site over), regenerate and publish once.
4. **The design system.** In Claude Code read the person's design system (`project/README.md` and `project/Choosing-blocks.md` of the artifact in the config); in chat read `README.md` and `Choosing-blocks.md` in the plugin's own `design-system/` folder, Site Blocks (its folder in any install layout: `python3 ../../shared/lib/siblings.py design-system`, run from this skill's folder). Each block card lists its numbered designs, column limits and phone behaviour. Call a part a gap only after looking up the block's settings ([rebuild.md](rebuild.md)).
