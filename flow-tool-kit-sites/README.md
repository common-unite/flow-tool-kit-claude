![Flow Tool Kit by Common-Unite](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/flow-tool-kit-by-common-unite.png)

# Flow Tool Kit (Sites)

Design Experience Cloud site pages with the FlowToolKit Site Blocks design system and build them in Salesforce. Describe a landing page, a program page, a listing or a page that holds a form, or share a mockup or your website, and Claude drafts the page as a review canvas at desktop and phone width, takes your changes, then builds the approved design into your LWR or Aura site, publishes it and checks every section on the live page.

Flow Tool Kit (Sites) is the companion to the **Flow Tool Kit** plugin, from the same marketplace. Install both: Sites uses Flow Tool Kit's project setup, org connection, brand kit, forms, record-page forms and guest access skills.

By Common-Unite. **Support:** ask in our Slack community first, [https://common-unite.my.site.com/slack](https://common-unite.my.site.com/slack), or email support@common-unite.com.

## What you need

- Everything Flow Tool Kit needs (its [README](../flow-tool-kit/README.md)), with Flow Tool Kit installed.
- An Experience Cloud site in your org, LWR or Aura. A scratch org or sandbox is the right place to start.
- Node.js only for the optional headless render checks.

## Install in Claude Code

```bash
claude plugin marketplace add common-unite/flow-tool-kit-claude
claude plugin install flow-tool-kit@common-unite
claude plugin install flow-tool-kit-sites@common-unite
```

Each skill then runs as `/flow-tool-kit-sites:<skill-name>`, or Claude picks it up when your request matches. Without auto-update, run `claude plugin update flow-tool-kit-sites@common-unite` in your shell.

## Fewer permission prompts in Claude Code

In manual permission mode, Claude Code asks before it runs each helper script. Flow Tool Kit's README explains the allow rules you can paste into your Claude Code user settings (`settings.json` in the `.claude` folder of your home folder) to stop that for the scripts that only work on files on your computer, and what they never allow. These are the lines for this plugin; add them to the same `allow` list:

```json
{
  "permissions": {
    "allow": [
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit-sites/*/skills/build-site-pages/scripts/design_to_site.py *)",
      "Bash(python3 -I /*/plugins/cache/common-unite/flow-tool-kit-sites/*/skills/design-to-blocks/scripts/htmlcheck.py *)",
      "Bash(python3 -I /*/plugins/cache/common-unite/flow-tool-kit-sites/*/skills/design-to-blocks/scripts/start_site.py *)",
      "Bash(node /*/plugins/cache/common-unite/flow-tool-kit-sites/*/skills/design-to-blocks/scripts/site_review.cjs check *)"
    ]
  }
}
```

## Install in claude.ai

In **Customize > Plugins**, add the marketplace `https://github.com/common-unite/flow-tool-kit-claude` if you have not, then select **flow-tool-kit** and **flow-tool-kit-sites** and select **Install** on each. Its 3 skills are sites-start, design-to-blocks and build-site-pages.

## The skills

| Skill | What it does |
| :- | :- |
| sites-start | The front door: settles the org and the brand kit, states a short plan and runs the site skills in order. It also holds the Site Blocks files (`kits.json`, the block schema, the image list and the licences) |
| design-to-blocks | Designs the pages with Site Blocks as a review canvas, at desktop and phone width, from a brief, a mockup or your website |
| build-site-pages | Builds the approved pages into your site, applies your brand, publishes, and checks the live page |

## The design system

FlowToolKit Site Blocks ships inside this plugin, in its own `design-system/` folder, at the version that matches the plugin, with its own copies of the Forms libraries and photos it uses. There is nothing to download, attach or unpack. A canvas carries the files it draws with, so drawing never installs a design system; your own copy in your claude.ai account is installed only when you ask for one (install FlowToolKit Forms first: Site Blocks links to it).

## What it runs, sends and fetches

**No run-time download.** The Site Blocks kit (component bundles, libraries and the package photos) ships inside the plugin, built for previews; its third-party licences are in the sites-start skill's `THIRD_PARTY_NOTICES.md`. Everything runs in your own Claude session, against your own Salesforce org and the websites you name; Common-Unite collects no data. The hosts and optional tools are the ones Flow Tool Kit's README lists.

| Skill | What it runs, sends or fetches |
| :- | :- |
| design-to-blocks | Draws the review canvas in your claude.ai account and, in Claude Code, checks it with headless Playwright on your own computer. It may read pages of your organization's website that you name, with Claude's web fetch tool or a headless browser. |
| build-site-pages | Retrieves, deploys and publishes your Experience Cloud site with `sf`, uploads its images as Files, and checks the live preview at desktop and phone width with headless Playwright. |

## License

See [LICENSE](LICENSE).
