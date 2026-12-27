---
name: build-site-pages
description: Builds pages designed with the Flow Tool Kit (FTK) Site Blocks design system (design-to-blocks' page.json) into a real Experience Cloud site, LWR or Aura, publishes it and checks every page as a logged-out visitor. Use after design-to-blocks, or for "build these pages in our site" or "publish the landing page". Needs Claude Code.
---

# Build Site Pages

A page design in, a published site page that a visitor can load out. The design is data (`page.json`), so nothing is placed by hand in Experience Builder and a rerun with the same design writes the same files.

**Not a front door.** When sites-start has not run in this conversation, load `flow-tool-kit-sites:sites-start` with the Skill tool first (in chat, read its SKILL.md) and come back here at its build step: it settles the project and which org, which this page takes as answered.

**The skills written `flow-tool-kit:<skill>` belong to Flow Tool Kit (Forms)**, the other plugin of the same marketplace. Load each by that full name with the Skill tool; a bare name finds nothing, because this plugin holds only the three site skills. When the session lists none of them, Flow Tool Kit (Forms) is not installed: say so in one line, build what needs none of them, name each step left waiting for it in the report, and never do that skill's work from memory ([references/files.md](references/files.md), The Forms plugin's skills).

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

Four facts decide most of what goes wrong with an LWR site:

1. **An LWR site serves what it had at its last publish.** A deploy, a component change or a Flow Tool Kit upgrade is not on the site until the site is published again. Every change ends with a publish.
2. **Builder's preview is not proof.** It renders from the draft, signed in, inside a frame. The proof is the published page, loaded logged out (Step 7).
3. **FlowToolKit LWR Support goes in the Theme Footer of every LWR site that shows a form, then publish.** Without it a form fails to load ("could not be loaded", LWR3008).
4. **Your own components that a form loads by name need their own support component beside it.** Why, for both: [references/lwr-and-aura.md](references/lwr-and-aura.md), Why LWR needs the support components.

And three for every change:

- **Changes in the org wait for a yes.** Each is asked in its own message, and the turn ends there. **A page's deploy and publish are one question, one yes** (Step 4); what changes who can see data (public or guest access, photos) is always its own. A refused or failed change is a stop, never retried another way ([org-changes.md](../../shared/standards/org-changes.md), Changes in the org).
- **No photo reaches the org before its own yes,** and no site is made public before its own yes (Step 4). A photo in the org is public to anyone who has its address.
- **The design is never filled in from a picture.** A missing or incomplete `page.json` stops the build and names what is missing: take it back to the design.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

Claude Code, local or on the web, with the Salesforce CLI and Node, does everything. In claude.ai chat, say in one line that **deploying and publishing need Claude Code**, and hand over the files (`references/files.md`, Where it runs).

On Claude Code on the web, install what is missing first ([references/render-check.md](references/render-check.md)); the CLI signs in from a secret the person stored in the environment's settings, never from anything typed or pasted in the conversation ([runtime.md](../../shared/standards/runtime.md)).

## Before you start

- **The design, never rebuilt by hand.** `_site/<slug>/site.json` and one `pages/<urlName>.json` per page, from design-to-blocks. For a canvas made in chat, read them from the canvas ([references/inputs.md](references/inputs.md), From the review canvas).
- **The project config,** `flow-tool-kit.json` at the project root ([project-config.md](../../shared/standards/project-config.md)): the org's edition and its audiences. A page for guests needs Step 5; a page only for signed-in members does not. Ask only what it lacks and save it there.
- **The brand.** `site.json` carries the palette and theme design-to-blocks drew with. When it does not, pass the brand kit's `brand-kit.json` (`../../shared/standards/brand-kit.md`, read from its artifact, never from the org).
- **The site exists** in the org (Setup, All Sites), Flow Tool Kit is installed, and the person has named the org to build in. The skill builds in that org; it never chooses one (creating a site: [references/lwr-and-aura.md](references/lwr-and-aura.md), Creating a site).
- **Forms on the page.** A Form Slot builds only once its Form Template exists (`flow-tool-kit:form-design`, then `flow-tool-kit:build-template`); until then the generator leaves it out and says so. A simple form or a record display needs none: `flow-tool-kit:new-record-page-form`'s pattern ([references/inputs.md](references/inputs.md), A simple form or a record display).

## Step 1: Pull the site and keep a copy

```bash
sf project retrieve start --metadata "<type>" --target-org <org-alias>
mkdir -p _site/<slug>/backups/<yyyy-mm-dd>
cp -R force-app/main/default/<folder> _site/<slug>/backups/<yyyy-mm-dd>/
```

LWR: `<type>` is `DigitalExperienceBundle:site/<Site1>`, `<folder>` is `digitalExperiences`. Aura: `ExperienceBundle:<Site1>` and `experiences`. `<Site1>` is the bundle's folder name (usually the site's name with a `1`). First set `sourceApiVersion` to the org's API version ([references/lwr-and-aura.md](references/lwr-and-aura.md), The org's API version). People edit sites in Builder: pull again right before the deploy and compare (`diff -rq`).

## Step 2: Generate

Once per page, from the project root:

```bash
python3 <skill>/scripts/design_to_site.py _site/<slug>/pages/<urlName>.json \
  --bundle force-app/main/default/digitalExperiences/site/<Site1> --page <urlName> \
  --site-config _site/<slug>/site.json [--brand-kit _brand/<brand>/brand-kit.json] [--page-brand] --target-org <org-alias>
```

- **`--page-brand`** (LWR) puts the brand's fonts and corners on this page alone: pass it for a page in their brand when no `--entire-site` run is agreed.
- **`--entire-site`** on one run (usually the home page) adds the header and footer, FlowToolKit LWR Support in the Theme Footer, the branding set, the head tokens and web font, the site's access (public only with `--public-yes`, after the yes in Step 4) and the navigation menu. Add `--footer-support c:<component>` for each support component of your own (fact 4).
- **`--target-org`** (reads only) also checks every Repeater's fields and filter values, and what a visitor of a guest page can read in the org.
- **On an Aura site the page is a page template**, one file; the person makes the page from it in Experience Builder with the steps printed. The site's bundle deploys whole, over every page and the theme: `--whole-site-yes` only after the person was told so and said yes ([references/lwr-and-aura.md](references/lwr-and-aura.md), An Aura page).

**Before the yes, settle every line** under "Settle before the yes", "Guest access" and **Deviation**: change `page.json`, or say it in the question.

It builds the 5.10 **Text** and **Heading** blocks, Heading Level, card and pill colours and Insert Field; its props check refuses them on an org below Flow Tool Kit 5.10. **A shared record card is made a Form Component first, as its own question** ([references/listings-and-record-pages.md](references/listings-and-record-pages.md), A shared card).

What it writes, refuses and prints: [references/what-it-writes.md](references/what-it-writes.md). Keep Step 7's component count, the lines every report carries (Step 8) and each **Deviation**.

## Step 3: Photos the page needs

Photos a guest loads must be public Asset Files in this org, under the names the pages use. A brand kit's pictures are loaded in one of two ways: in Claude Code, `flow-tool-kit:brand-kit` does it on the person's yes; in chat nothing uploads a picture, so the person uploads each one to the Asset Library themselves, under the name that skill gives. A site page uses a picture by that name and nothing else: the Form Images tab that skill's chat steps end with belongs to a Form Template, and is no step for a site photo.

The organization's own names the generator listed (Step 2, **Images**) are checked in the org before the deploy (Step 4, step 1). For new photos:

```bash
python3 <skill>/scripts/asset_files.py --manifest _site/<slug>/photos.json --assets-dir force-app/main/default/contentassets convert <photo folder>
```

**No photo reaches the org before its own yes.** `convert` writes files in the project only: nothing is in the org, and nothing is public, until Step 4. The manifest's shape: [references/inputs.md](references/inputs.md), The photo manifest.

## Step 4: Deploy

**Two questions come first when they apply, each alone in its message, with the turn ended there.** A request to build the page is not either yes, and neither is a yes to the page. The words to say, what the yes runs and what a no leaves: [references/questions-before-the-deploy.md](references/questions-before-the-deploy.md).

- **The photos,** when Step 3 made any: no deploy of them, `upload` or `finish` before the yes.
- **The site's public access,** when the generator's Site access line says the site is not public.

Then the page:

1. Compare the fresh pull with your copy (Step 1); merge a change someone made in between into the bundle before going on. Then read which of the organization's own pictures the pages name are in this org, visible to external users (the query: `references/inputs.md`, Images): say which are not, and what puts them there (Step 3), with step 2's question.
2. Show the person what changes: `diff -rq _site/<slug>/backups/<date>/<folder> force-app/main/default/<folder>`. Say every **Deviation**, each page Step 2 replaces, every other line it left open and every open design check, then ask once: "Deploy /<page> to <site> in <org> and publish the site?" End the turn there: asking for the page is not the yes. Say that a publish puts every other saved change live.
3. Deploy with the command the generator printed, once, after the person's yes to step 2. It never carries the photo folder. No validate-only deploy first. If the deploy is refused or fails, report its exact message, list the deploy as a follow-up and stop; never try another command or tool.

**Never deploy an incomplete whole-site folder:** that sends every file. What a deploy sends, Aura, the navigation menu, and "conflicts detected": [references/lwr-and-aura.md](references/lwr-and-aura.md), Conflicts detected and What a deploy sends.

## Step 5: Guest access (pages a guest sees)

Skip for a site only signed-in members use. Step 2 said what is missing; read [references/guest-access.md](references/guest-access.md) and go in order:

1. Field and object access for the guest profile, a guest sharing rule on each object a page shows, and the Network's guest file access. `flow-tool-kit:flow-access-fix` checks a form's guest access end to end, and `flow-tool-kit:sf-guest-audit` what the published pages expose to a guest.
2. Public access on the site, asked in Step 4: without it a guest lands on the login page whatever else is granted.
3. The guest user's permission sets, the guest sharing rules and the publish, in one helper:

```bash
python3 <skill>/../../shared/sf/guest_site_setup.py "<Site name>" --permsets FlowToolKit__Form_Flow_User[,<more>] \
  [--sharing force-app/main/default/sharingRules] --target-org <org-alias>
```

## Step 6: Publish

```bash
python3 <skill>/../../shared/sf/site_publish.py "<Site name>" --target-org <org-alias>
```

The yes to Step 4's question covers this publish: never ask again. It waits for the publish job and prints one line with the site's public address. `sf community publish` alone only starts the job; never treat it as done. Publish after every deploy the site shows, after every Flow Tool Kit upgrade and after any component change (fact 1). A site Under Construction may serve guests already: check the page (Step 7) before asking anyone to activate it.

## Step 7: Check the published page

```bash
node <skill>/../../shared/browser/render_check.cjs https://<site domain>/<prefix>/<urlName> [more pages] --expect <n>[,<n>] --shots _site/<slug>/checks/<yyyy-mm-dd>
```

Each page loads logged out, at 1440 and 390 px wide, and is checked against `--expect` (the generator's number) and for LWR Support; exit 1 on any FAIL. Details: `references/render-check.md`.

Then go down the generator's **Done** list: one record for each state, as a visitor and as a member, at both widths, beside its artboard. Look at every screenshot, top to bottom (that page, After the table). A FAIL row is fixed (and the site published again) or named as a deviation; a "note" line is no failure. Say "checked as a guest" only with this table.

## Step 8: Report

- The pages built, with their public addresses, the render check table and the Done list, each line checked or named as not.
- Each deviation the generator printed, and each FAIL left open with its reason.
- **The lines the generator prints under "Say in the report and in every follow-up list"**, word for word. They are in every report and every list of next steps, whether the site was deployed, declined or only generated, and whether or not the page has a form. What each line says: `references/what-it-writes.md`, The lines every report carries.
- What the person still owns: content to collect (photos, copy marked `[CONFIRM: ...]`), a Trusted URL only when Step 7 shows the web font did not load, and that every later change needs a publish.
- Anything new learned about the site in `_site/<slug>/notes.md`, so the next build does not rediscover it.
