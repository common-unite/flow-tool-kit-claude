![Flow Tool Kit by Common-Unite](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/flow-tool-kit-by-common-unite.png)

# Flow Tool Kit

Turn any form you already have into a working Salesforce form. Bring Flow Tool Kit a FormAssembly link, a PDF, a Word document, a Google Form or just a description, and Claude reads it, asks only what is missing, draws the design for your review, and builds the Form Template, the emails and the flows that save every answer to the right records. The same skills build record-page interfaces and advanced Flow screen solutions on Flow Tool Kit, in any Salesforce org. Experience Cloud site pages are in the companion plugin, **Flow Tool Kit (Sites)**, from the same marketplace. These are the skills the makers of Flow Tool Kit use in their own client work. They work with the free and paid editions.

By Common-Unite. **Support:** ask in our Slack community first, [https://common-unite.my.site.com/slack](https://common-unite.my.site.com/slack), or email support@common-unite.com.

**New here? Start with [Getting started](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/getting-started):** install the plugin, connect your Salesforce org, check the org is ready, and design your first form.

## What you need

- **A Claude plan** with skills, and code execution turned on for claude.ai chat.
- **The Design feature on your claude.ai account** to see and comment on the review canvases. Without it the build still runs, and you get a plain review page instead of a canvas.
- **To reach your org:** in claude.ai chat, a Salesforce connector added to your account. Chat reads the org and, each after your own yes, builds the form, its fields, the access to them and its email templates. **Claude Code and the Salesforce CLI** (`sf`) are for deploys and what chat does not do yet.
- **A Salesforce org with Flow Tool Kit installed** (paid or free edition; Claude asks once per org which one). A scratch org or sandbox is the right place to start.
- Python 3. Node.js only for the optional headless render checks.

## Install in Claude Code

```bash
claude plugin marketplace add common-unite/flow-tool-kit-claude
claude plugin install flow-tool-kit@common-unite
claude plugin install flow-tool-kit-sites@common-unite
```

Install both: Flow Tool Kit for forms, Flow Tool Kit (Sites) for Experience Cloud site pages (it uses this plugin's setup, brand kit, forms and guest access skills). Each skill then runs as `/flow-tool-kit:<skill-name>` or `/flow-tool-kit-sites:<skill-name>`, or Claude picks it up when your request matches.

**Turn on auto-update.** It is off by default for a third-party marketplace like this one. Run `/plugin`, open **Marketplaces**, select `common-unite`, then **Enable auto-update**. An administrator can turn it on for everyone with `"autoUpdate": true` on the `common-unite` entry under `extraKnownMarketplaces` in managed settings. Without it, run `claude plugin update flow-tool-kit@common-unite` and `claude plugin update flow-tool-kit-sites@common-unite` in your shell. The new version loads in your next session, or after `/reload-plugins`. `claude plugin marketplace update` alone refreshes the listing but does not update the plugin.

## Fewer permission prompts in Claude Code

Many skills run small helper scripts that ship inside the plugin. In manual permission mode, Claude Code asks you before it runs each one. In auto mode it does not ask. If you stay in manual mode and the questions slow you down, you can paste the allow rules below into your Claude Code settings. It is your choice: the plugin works the same without them.

**What the rules allow.** Only the plugin's own scripts that work on files on your computer: the checks, and the scripts that write a plan or a draft into your project folder. Each rule names one script, in the folder where Claude Code keeps the installed plugin.

**What they do not allow.** Anything that reads or changes a Salesforce org, sends anything, removes anything in an org, or reaches the internet keeps its question. So does every Salesforce CLI command, and every script not listed here. Loading a skill never needs a rule.

**Where they go.** Open your Claude Code user settings: the file `settings.json` in the `.claude` folder of your home folder (create it if it is not there). If the file already has a `permissions` section with an `allow` list, add the lines to that list; otherwise paste the whole block. To use them in one project only, put them in `.claude/settings.json` inside that project instead. Remove the lines at any time to get the questions back.

```json
{
  "permissions": {
    "allow": [
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/brand-kit/scripts/brandkit.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/brand-kit/scripts/make_site_copy.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-custom-lwc/scripts/check_lwc.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-flow-section/scripts/flowsection.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-form-component/scripts/component.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-form-component/scripts/composition.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-repeater/scripts/repeater.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-table/scripts/table.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-template/scripts/formlabels.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/build-template/scripts/formnames.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/form-design/scripts/source_brief.py *)",
      "Bash(node /*/plugins/cache/common-unite/flow-tool-kit/*/skills/form-design/scripts/check_render.cjs *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/form-migrate/scripts/docx_text.py *)",
      "Bash(python3 -I /*/plugins/cache/common-unite/flow-tool-kit/*/skills/formassembly-capture/scripts/account_map.py *)",
      "Bash(python3 -I /*/plugins/cache/common-unite/flow-tool-kit/*/skills/formassembly-capture/scripts/unpack.py *)",
      "Bash(python3 -I /*/plugins/cache/common-unite/flow-tool-kit/*/skills/formassembly-capture/scripts/verify.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/new-invocable/scripts/new_invocable.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/new-mapping-flow/scripts/mapping_coverage.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/new-mapping-flow/scripts/wiring_check.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/new-record-page-form/scripts/record_page_form.py *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py add *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py build *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py check *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py empty *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py find *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py match *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py meaning-check *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py name-check *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/org-catalog/scripts/catalog.py next-queries *)",
      "Bash(python3 /*/plugins/cache/common-unite/flow-tool-kit/*/skills/sf-guest-audit/scripts/exposure.py *)"
    ]
  }
}
```

The `*` after `flow-tool-kit/` stands for the version, so the rules keep working after an update. The `/*/` at the start stands for the folder Claude Code keeps its files in, your home folder included; for the tightest rule, write that folder's full path there in place of `/*`. On Windows the path starts with a drive letter, so write it out there. The rules fit a plugin installed with `claude plugin install`; a plugin that reached Claude Code from your claude.ai account sits in another folder and is not covered.

## Install in claude.ai

A plugin added to your claude.ai account works in chat, in Cowork, and in Claude Code signed in to the same account. Install it from its marketplace:

1. Open **Customize > Plugins** and select **Add marketplace** (in the **Add** menu).
2. Paste `https://github.com/common-unite/flow-tool-kit-claude` and add it.
3. Select the **flow-tool-kit** plugin and select **Install**. Open it to check that its 25 skills are listed (24 that do the work, and ftk-design-system, the design-system library they read).
4. For site pages, select **flow-tool-kit-sites** and select **Install** too: its 3 skills are sites-start, design-to-blocks and build-site-pages.

Updates arrive on their own, Team included: the marketplace's **Sync automatically** switch is on, so each release reaches you with nothing to click. To see it, select **Add > Manage marketplaces** and open the **...** menu on `flow-tool-kit-claude`; **Check for updates** there pulls a release at once. An Owner can also give the plugin to a whole Team or Enterprise organization: [Update](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/flow-tool-kit-for-claude#update).

**Team and Enterprise:** an Owner may need to allow it. Members see the marketplace option in **Add** only while **User-created skills** is on in **Organization settings > Plugins & skills > Policy**, and an Owner can limit which marketplaces members add.

**Keep the plugin as it is installed.** For a team, an Owner installing it for the whole organization keeps one version for everyone: members cannot edit an organization-managed plugin. To make a step work differently, ask Claude to help you write a small skill of your own, or instructions for your claude.ai Project, beside the plugin: its skills read and follow them. Never save a changed copy of the plugin; a copy gets no updates.

**Brand kits and form links in chat use Claude in Chrome.** In claude.ai chat, Claude reads your website and the forms you convert in Claude in Chrome. Allow your website in two places: in Claude in Chrome, and in the domains Claude is allowed to reach (an Owner setting in claude.ai, under Organization settings, Capabilities; add `tfaforms.com` too for FormAssembly). To convert a form, paste its link: Claude never asks you to save or attach the page. Claude checks first and says how when Chrome is off.

## Let Claude read the Flow Tool Kit docs (optional)

Our published docs have their own docs server, so Claude can search and read them while you work. Ask Claude to "connect the Flow Tool Kit docs" and it walks you through it, or follow [the steps](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/getting-started#optional-let-claude-read-the-flow-tool-kit-docs). It is public: no sign-in, and it never touches your Salesforce org.

## The design systems

The form review canvases draw with the FlowToolKit Forms design system (form components). It ships inside this plugin, in its own `design-system/` folder, at the version that matches the plugin; FlowToolKit Site Blocks (site design blocks) ships the same way in Flow Tool Kit (Sites): there is nothing to download, attach or unpack, in Claude Code or in claude.ai chat (Team and Enterprise included), and each plugin update brings the matching kit. A canvas carries the files it draws with, so drawing never installs a design system; your own copy in your claude.ai account is installed only when you ask for one, and a copy you have is updated in place, same link, never copied again. Ask Claude to "check my Flow Tool Kit design systems" to see the version this plugin ships and the one you have installed. Details: [The design systems](https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/flow-tool-kit-for-claude/flow-tool-kit-for-claude#the-design-systems).

## Try it

Start with any of these. The first three need no org.

1. "Design a two-page volunteer sign-up form for a community garden with Flow Tool Kit: contact details, availability and a photo release. Show me the review canvas."
2. "Here is our paper registration form as a PDF. Read it and list every question, its answer type and where the answer should go in Salesforce." (Attach any PDF form.)
3. "Pull the logo, colors and fonts from our website, https://www.example.org, into a brand kit for our forms." (Use your own organization's site.)
4. "Map the Flow Tool Kit components and Form Templates already in my org, then build the volunteer form design as a draft Form Template." (Needs a connected org.)
5. "Check what an anonymous visitor can see on my Experience Cloud site." (Needs a connected org and a site you own.)

The **ftk-start** skill is the front door: describe the job in plain words and it runs the right skills in the right order.

## Flow Tool Kit videos

Short Flow Tool Kit walkthroughs on Vimeo, showing what the skills build. Select a picture to play the video.

[![Flow Tool Kit video: Page Sections, add, reorder and customize the sections on a Form Template page (1 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/customize-form-template-page-sections.jpg)](https://vimeo.com/1241863067)

[![Flow Tool Kit video: put a Form Template on any record page (1 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/put-a-form-template-on-a-record-page.jpg)](https://vimeo.com/1241878134)

[![Flow Tool Kit video: put a form on an Experience Cloud site for guests (3 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/put-a-form-on-an-experience-cloud-site.jpg)](https://vimeo.com/1242821145)

[![Flow Tool Kit video: build a page section with a design block (1 min)](https://raw.githubusercontent.com/common-unite/flow-tool-kit-claude/main/public-assets/videos/build-a-page-section-with-a-design-block.jpg)](https://vimeo.com/1242892294)

**Plugin walkthroughs:** videos of the plugin itself, from a source form to a built Form Template, are on the way and will be listed here.

## What it runs, sends and fetches

**No run-time download.** The FlowToolKit Forms design-system kit (component bundles, libraries and the package photos) ships inside the plugin, in its `design-system/` folder, so nothing is downloaded to draw a design. They are built for previews (minified, only the files the canvases, review pages, render checks and your own Design System use); their third-party licences are in the ftk-design-system skill's `THIRD_PARTY_NOTICES.md`.

Everything runs in your own Claude session, against your own Salesforce org, your own accounts and the websites you name. The plugin has no server of its own. Nothing is sent anywhere other than the places listed here, and Common-Unite collects no data: no telemetry, no analytics, no usage reports.

**Across every skill**

- **Salesforce:** the Salesforce CLI (`sf`) and Salesforce APIs, run as you, against the org you signed in to (`*.salesforce.com`, `*.force.com`, `*.site.com`, `*.salesforce-sites.com`). In chat, the Salesforce connector you added does the reads, and each change only after your own yes. Nothing is deleted from chat.
- **Review canvases:** published as Design artifacts in your own claude.ai account, with the design system files from this plugin (or from your own copy in that same account). Never from or to anyone else's account.
- **Brand kits:** published as ordinary artifacts in the claude.ai account you are logged in to, private until you share them.
- **Google Fonts:** the review canvases and review pages load their web fonts from `fonts.googleapis.com` and `fonts.gstatic.com`.
- **Optional tools, installed only if you choose to:** Playwright `1.47.2` (pinned, `npx -y playwright@1.47.2 install chromium`, which downloads Chromium from `playwright.azureedge.net`) for headless checks; Pillow for image resizing (brand-kit installs it with `python3 -m pip install pillow` when it is missing, and says so); `pypdf` for fillable PDF forms (form-migrate offers `pip install pypdf` when a PDF has fillable boxes) and poppler's `pdftotext` for printed ones; the Salesforce CLI from npm. Without them a skill skips that step and says so.

**By skill**

| Skill | What it runs, sends or fetches |
| :- | :- |
| brand-kit | Reads the public website you name (its pages, stylesheets, images and linked fonts), in claude.ai chat through Claude in Chrome in one tab it closes afterward, optionally renders those pages in headless Playwright to read colors and fonts, and publishes the kit you confirm as an artifact in your own claude.ai account. Into your org go only the pictures you say yes to, as Asset Files, and, only when you say org-wide, Form Style values, through the Salesforce API. Chat never uploads pictures: it tells you to upload them as Asset Files and assign them on the Images tab (the Form Template's Form Images tab). It never writes a kit file there. |
| form-migrate | Reads the source you give it: a public FormAssembly form page (`www.tfaforms.com` or your instance), the FormAssembly API with your own access token, a public Google Form (`docs.google.com`), or a web page you name. Reads your org's object and field definitions with `sf`. PDFs are read locally. |
| formassembly-capture | Calls the FormAssembly API with your own access token: the form list, each form's definition and connector list, and only with `--response-check` one response per form to read its submission date (the answers are dropped at once). An optional browser step saves the Salesforce connector pages from a FormAssembly window you signed in to yourself. |
| ftk-start, org-catalog, field-audit, repeating-data | Read your org's Flow Tool Kit records, metadata and object definitions with `sf`. ftk-start installs a design system into your claude.ai account from the kits inside the plugin only when you ask, and updates one you have in place (nothing is downloaded). repeating-data only reads what the earlier skills wrote. |
| form-design | Draws the review canvas in your claude.ai account and, in Claude Code, checks it with headless Playwright on your own computer. |
| build-template, build-form-component, build-flow-section, build-repeater, build-table, convert-to-metadata, consolidate-sections, pull-form, new-mapping-flow, new-invocable | Read and write Flow Tool Kit records and metadata in your org with `sf` (queries, record updates, anonymous Apex, retrieves and deploys). In Claude Code, build-template ends by opening the form it built on its public page in headless Playwright, signed out: it types made-up answers, never submits and stops every request that would save. |
| build-custom-lwc, new-record-page-form | Deploy and retrieve the component with `sf`, and run its Jest tests in your project with `npx sfdx-lwc-jest`. |
| build-email-templates | Deploys the templates and their flows with `sf` (in chat, creates each template through your connector after a yes), and its image check requests each image address in the templates to confirm it loads. |
| flow-access-fix | Reads your org's flows, permissions and site settings with `sf`, deploys the fix you approve (in chat, adds access through your connector after a yes), and in Claude Code loads your form as a guest in a headless browser to prove it saves. |
| stripe-flow-fix | Reads your org's active flows with `sf` and, each after its own yes, saves a new version of the ones that break on Stripe app 2.13 and turns it on. |
| sf-guest-audit | Reads your org's sharing and site setup with `sf`. Its optional outside probe sends unauthenticated requests to the public address of a site you name, the way a visitor's browser would, and keeps only counts and names, never record values. An optional headless Playwright pass loads the same site as a guest. Run it only on a site you own or are engaged to test. |

**The FormAssembly token** is the plugin's one secret. Set it in your own terminal before you start Claude Code from it: `read -rs FORMASSEMBLY_ACCESS_TOKEN && export FORMASSEMBLY_ACCESS_TOKEN`, then type or paste the token and press Enter. It is not shown, and it is gone when you close the terminal. Never put the token in the chat. It is sent only to FormAssembly, never printed, never written to a file, and the capture's own check fails if any saved file contains it.
