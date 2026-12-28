![Flow Tool Kit by Common-Unite](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/flow-tool-kit-by-common-unite.png)

# Flow Tool Kit for Claude

Two plugins from one marketplace. The `flow-tool-kit` plugin gives Claude the skills, standards and worked examples the makers of Flow Tool Kit use in their own client work. Bring it a FormAssembly link, a PDF, a Word document, a Google Form or just a description, and Claude reads it, asks only what is missing, draws the design for your review, and builds the Form Template, the emails and the flows that save every answer to the right records. The same skills build record-page interfaces and advanced Flow screens on Flow Tool Kit. Its companion, `flow-tool-kit-sites` (**Flow Tool Kit (Sites)**), designs Experience Cloud site pages with the FlowToolKit Site Blocks design system and builds them in your org. Install both.

It works against whichever Salesforce org you connect, on the free or paid Flow Tool Kit edition. Nothing in it names a particular org, computer or company, and it collects no data: everything runs in your own Claude session, against your own org and the websites you name.

**Flow Tool Kit**, 25 skills. Start with **ftk-start**: describe the job in plain words and it runs the right skills in the right order. The others: org-catalog, form-migrate, formassembly-capture, brand-kit, form-design, build-template, build-form-component, repeating-data, build-repeater, build-table, convert-to-metadata, consolidate-sections, pull-form, field-audit, new-mapping-flow, flow-access-fix, new-invocable, build-flow-section, build-custom-lwc, sf-guest-audit, new-record-page-form, build-email-templates and stripe-flow-fix, plus ftk-design-system, the library of the FlowToolKit Forms design system the others draw with.

**Flow Tool Kit (Sites) 1.0.75**, 3 skills: **sites-start** (its front door, which also holds the Site Blocks files), design-to-blocks and build-site-pages.

By Common-Unite. **Support:** ask in our Slack community first, [https://common-unite.my.site.com/slack](https://common-unite.my.site.com/slack), or email support@common-unite.com.

**New here? Start with [Getting started](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/getting-started):** install the plugin, connect your Salesforce org, check the org is ready, and design your first form.

## What you need

- A Claude plan with skills, and code execution turned on for claude.ai chat.
- To reach your org: a Salesforce connector on your claude.ai account for chat, which builds the form there after your yes; Claude Code and the Salesforce CLI (`sf`) for deploys and what chat does not do yet.
- A Salesforce org with Flow Tool Kit installed. A scratch org or sandbox is the right place to start.
- Python 3.
- Opus 5.5, which we recommend whenever you design or convert a form: choose it in the model menu in claude.ai, or with `/model` in Claude Code.

Each plugin's own README ([Flow Tool Kit (Forms)](flow-tool-kit/README.md), [Flow Tool Kit (Sites)](flow-tool-kit-sites/README.md)) lists what each skill runs, sends and fetches, and how the one optional secret (a FormAssembly access token) is kept.

## Install in Claude Code

From your shell:

```bash
claude plugin marketplace add common-unite/flow-tool-kit-claude
claude plugin install flow-tool-kit@common-unite
claude plugin install flow-tool-kit-sites@common-unite
```

or inside a session:

```text
/plugin marketplace add common-unite/flow-tool-kit-claude
/plugin install flow-tool-kit@common-unite
/plugin install flow-tool-kit-sites@common-unite
```

Each skill then runs as `/flow-tool-kit:<skill-name>` or `/flow-tool-kit-sites:<skill-name>`, or Claude picks it up when your request matches. Site pages need both plugins: Sites uses Flow Tool Kit's setup, brand kit, forms and guest access skills. If your computer has no GitHub SSH key, set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` so installs and updates clone over HTTPS.

**Turn on auto-update.** It is off by default for a third-party marketplace like this one. Run `/plugin`, open **Marketplaces**, select `common-unite`, then **Enable auto-update**. An administrator can turn it on for everyone with `"autoUpdate": true` on the `common-unite` entry under `extraKnownMarketplaces` in managed settings. Without it, run `claude plugin update flow-tool-kit@common-unite` and `claude plugin update flow-tool-kit-sites@common-unite` in your shell. The new version loads in your next session, or after `/reload-plugins`. `claude plugin marketplace update` alone refreshes the listing but does not update the plugin.

## Install in claude.ai

A plugin added to your claude.ai account works in chat, in Cowork, and in Claude Code signed in to the same account. Install it from its marketplace:

1. Open **Customize > Plugins** and select **Add marketplace** (in the **Add** menu).
2. Paste `https://github.com/common-unite/flow-tool-kit-claude` and add it.
3. Select the **flow-tool-kit** plugin and select **Install**. Open it to check that its 25 skills are listed (24 that do the work, and ftk-design-system, the design-system library they read).
4. Select **flow-tool-kit-sites** and select **Install** too, for site pages: its 3 skills are sites-start, design-to-blocks and build-site-pages.

Updates arrive on their own, Team included: the marketplace's **Sync automatically** switch is on, so each release reaches you with nothing to click. To see it, select **Add > Manage marketplaces** and open the **...** menu on `flow-tool-kit-claude`; **Check for updates** there pulls a release at once. After an update, open a new chat: one that is already open can go on with the version it started with. To carry a form over, paste its canvas link there. An Owner can also give the plugin to a whole Team or Enterprise organization: [Update](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/flow-tool-kit-for-claude#update).

**Team and Enterprise:** an Owner may need to allow it. Members see the marketplace option in **Add** only while **User-created skills** is on in **Organization settings > Plugins & skills > Policy**, and an Owner can limit which marketplaces members add.

**Keep the plugin as it is installed.** For a team, an Owner installing it for the whole organization keeps one version for everyone: members cannot edit an organization-managed plugin. To make a step work differently, ask Claude to help you write a small skill of your own, or instructions for your claude.ai Project, beside the plugin: its skills read and follow them. Never save a changed copy of the plugin; a copy gets no updates.

**Brand kits and form links in chat use Claude in Chrome.** In claude.ai chat, Claude reads your website and the forms you convert in Claude in Chrome. Allow your website in two places: in Claude in Chrome, and in the domains Claude is allowed to reach (an Owner setting in claude.ai, under Organization settings, Capabilities; add `tfaforms.com` too for FormAssembly). To convert a form, paste its link: Claude never asks you to save or attach the page. Claude checks first and says how when Chrome is off.

## The design systems

The review canvases draw with two design systems, one inside each plugin, in its own `design-system/` folder, at the version that matches that plugin: FlowToolKit Forms in Flow Tool Kit, FlowToolKit Site Blocks in Flow Tool Kit (Sites). There is nothing to download, attach or unpack, in Claude Code or in claude.ai chat (Team and Enterprise included), and each plugin update brings its matching kit. A canvas carries the files it draws with, so drawing never installs a design system; your own copy in your claude.ai account is installed only when you ask for one, and a copy you have is updated in place, same link, never copied again. Ask Claude to "check my Flow Tool Kit design systems" to see what is installed. Details, including what the status check reports: [The design systems](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/flow-tool-kit-for-claude#the-design-systems).

## Flow Tool Kit videos

Short Flow Tool Kit walkthroughs on Vimeo, showing what the skills build. Select a picture to play the video.

[![Flow Tool Kit video: Page Sections, add, reorder and customize the sections on a Form Template page (1 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/customize-form-template-page-sections.jpg)](https://vimeo.com/1241863067)

[![Flow Tool Kit video: put a Form Template on any record page (1 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/put-a-form-template-on-a-record-page.jpg)](https://vimeo.com/1241878134)

[![Flow Tool Kit video: put a form on an Experience Cloud site for guests (3 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/put-a-form-on-an-experience-cloud-site.jpg)](https://vimeo.com/1242821145)

[![Flow Tool Kit video: build a page section with a design block (1 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/build-a-page-section-with-a-design-block.jpg)](https://vimeo.com/1242892294)

**Plugin walkthroughs:** videos of the plugin itself, from a source form to a built Form Template, are on the way and will be listed here.

## Claude Code on the web

Cloud sessions load the skills enabled on your claude.ai account, so install the plugins in claude.ai first. Then, in your cloud environment, allow the Salesforce, FormAssembly and Google Fonts hosts the skills use, install the Salesforce CLI in the setup script, and sign in to your org from an environment variable you keep in your own environment. The [runtime standard](flow-tool-kit/shared/standards/runtime.md) lists every host and the sign-in steps.

## How updates reach you

Every release raises `version` in the `.claude-plugin/plugin.json` of each plugin that changed, and that plugin's design-system kit comes with it. Claude Code gives you a new copy of a plugin only when its version changes. How each install gets it: [Update](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/flow-tool-kit-for-claude#update).

## License

Use the plugin with Flow Tool Kit in your own Salesforce orgs or your clients' orgs; what you build with it is yours. You may not copy, repackage, resell or redistribute the plugin. See [LICENSE](LICENSE).

This repository is a published copy of each release; the plugin is developed elsewhere, so pull requests here are not merged.
