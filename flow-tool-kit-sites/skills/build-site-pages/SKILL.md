---
name: build-site-pages
description: Builds pages designed with the Flow Tool Kit (FTK) Site Blocks design system (design-to-blocks' page.json) into a real Experience Cloud site, LWR or Aura, publishes it and checks every page as a logged-out visitor. Use after design-to-blocks, or for "build these pages in our site" or "publish the landing page". Needs Claude Code.
---

# Build Site Pages

A page design in, a published site page that a visitor can load out. The design is data (`page.json`), so nothing is placed by hand in Experience Builder and a rerun with the same design writes the same files.

**Not a front door.** When sites-start has not run in this conversation, load `flow-tool-kit-sites:sites-start` with the Skill tool first (in chat, read its SKILL.md) and come back here at its build step: it settles the project and which org, which this page takes as answered.

**The skills written `flow-tool-kit:<skill>` belong to Flow Tool Kit (Forms)**, the other plugin of the same marketplace. Load each by that full name with the Skill tool; a bare name finds nothing, because this plugin holds only the three site skills. When the session lists none of them, Flow Tool Kit (Forms) is not installed: say so in one line, build what needs none of them, name each step left waiting for it in the report, and never do that skill's work from memory ([references/files.md](references/files.md), The Forms plugin's skills).

Four facts decide most of what goes wrong with an LWR site. Hold them through every step:

1. **An LWR site serves what it had at its last publish.** A deploy, a component change or a Flow Tool Kit upgrade is not on the site until the site is published again. Every change ends with a publish.
2. **Builder's preview is not proof.** It renders from the draft, signed in, inside a frame. The proof is the published page, loaded logged out (Step 7).
3. **FlowToolKit LWR Support goes in the Theme Footer of every LWR site that shows a form, then publish.** Without it a form fails to load ("could not be loaded", LWR3008), since Flow Tool Kit loads its forms, modals and repeaters by name (`references/lwr-and-aura.md`, Why LWR needs the support components).
4. **Your own components that a form loads by name need their own support component beside it:** a small component that imports each custom section component (`flow-tool-kit:build-custom-lwc`) goes in the Theme Footer next to LWR Support.

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([asking.md](../../shared/standards/asking.md), Changes in the org).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([asking.md](../../shared/standards/asking.md), Which surface this is).

Claude Code, local or on the web, with the Salesforce CLI and Node, does everything. In claude.ai chat, say in one line that **deploying and publishing need Claude Code**, and hand over the files (`references/files.md`, Where it runs).

On Claude Code on the web, install what is missing first ([references/render-check.md](references/render-check.md)) and sign the CLI in from a secret the person stored in the environment's settings, never from anything typed or pasted in the conversation ([runtime.md](../../shared/standards/runtime.md), Signing in to Salesforce).

## Before you start

- **The design.** `_site/<slug>/site.json` and one `_site/<slug>/pages/<urlName>.json` per page, from design-to-blocks. A folder of block files (`blocks/<page>/NN-name.json`) also works. The format, and how each key reaches the site: [references/inputs.md](references/inputs.md).
- **The project config.** Read `flow-tool-kit.json` at the project root (`../../shared/standards/project-config.md`): the org's edition and its audiences. A page for guests needs Step 5; a page only for signed-in members does not. Ask only what it lacks and save it there.
- **The brand.** `site.json` carries the palette and theme design-to-blocks drew with. When it does not, pass the brand kit's `brand-kit.json`, read from its `<Organization> brand` design system artifact into `_brand/<slug>/` (`../../shared/standards/brand-kit.md`, never from the org).
- **The site exists** in the org (Setup, All Sites), Flow Tool Kit is installed, and the person has named the org to build in. The skill builds in that org; it never chooses one (creating a site: `references/lwr-and-aura.md`).
- **Forms on the page.** A Form Slot builds only once its Form Template exists (`flow-tool-kit:form-design`, then `flow-tool-kit:build-template`); until then the generator leaves it out and says so. A simple form or a record display needs no Form Template: `flow-tool-kit:new-record-page-form`'s pattern (`references/inputs.md`, A simple form or a record display).

## Step 1: Pull the site and keep a copy

```bash
sf project retrieve start --metadata "DigitalExperienceBundle:site/<Site1>" --target-org <org-alias>
cp -R force-app/main/default/digitalExperiences _site/<slug>/backups/<yyyy-mm-dd>/
```

`<Site1>` is the bundle's folder name (the site's API name, usually the name with a `1`). First set `sourceApiVersion` to the org's API version (`references/lwr-and-aura.md`). People edit sites in Builder, so the org is the only copy of their work: pull again right before the deploy and compare (`diff -rq`) the two pulls. For an Aura site the type is `ExperienceBundle:<Site1>`.

## Step 2: Generate

Once per page, from the project root:

```bash
python3 <skill>/scripts/design_to_site.py _site/<slug>/pages/<urlName>.json \
  --bundle force-app/main/default/digitalExperiences/site/<Site1> --page <urlName> \
  --site-config _site/<slug>/site.json [--brand-kit _brand/<brand>/brand-kit.json] [--page-brand] --target-org <org-alias>
```

**`--page-brand`** (LWR) puts the brand's fonts and corners on this page alone: pass it for a page in their brand when no `--entire-site` run is agreed.

Add `--entire-site` on one run (usually the home page) to write the site-wide parts: the header and footer, FlowToolKit LWR Support in the Theme Footer, the branding set, the head tokens and web font, the site's access (public only with `--public-yes`, passed after the person's yes in Step 4; without it a **Site access** line says a guest lands on the login page) and the navigation menu. Add `--footer-support c:<component>` for each support component of your own (fact 4).

It builds the 5.10 **Text** and **Heading** blocks, Heading Level, card and pill colours and Insert Field; its props check refuses them on an org below Flow Tool Kit 5.10. `--target-org` (reads only) also checks every Repeater's fields and filter values. **A shared record card is made a Form Component first, as its own question** (`references/listings-and-record-pages.md`, A shared card).

What it writes and refuses: [references/what-it-writes.md](references/what-it-writes.md); record pages: `references/listings-and-record-pages.md`. It prints Step 7's component count, the lines every report carries (Step 8) and each **Deviation**.

## Step 3: Photos the page needs

Photos a guest loads must be public Asset Files in this org. A brand kit's pictures are in an org only once someone put them there (`references/inputs.md`, Images): in Claude Code, `flow-tool-kit:brand-kit` loads them on the person's yes; in chat nothing uploads a picture, so the person uploads each one to the Asset Library themselves, under the name that skill gives. A site page uses a picture by that name and nothing else: the Form Images tab that skill's chat steps end with belongs to a Form Template, and is no step for a site photo.

A name only another org has, or never uploaded, shows guests a broken picture, so the organization's own names the generator listed (Step 2, **Images**) are checked in the org before the deploy (Step 4, step 1). For new photos:

```bash
python3 <skill>/scripts/asset_files.py --manifest _site/<slug>/photos.json --assets-dir force-app/main/default/contentassets convert <photo folder>
```

The manifest's shape, and what each photo becomes: `references/inputs.md`, The photo manifest. `convert` writes files in the project only: nothing is in the org, and nothing is public, until Step 4. Record who owns each photo and where it came from.

**No photo reaches the org before its own yes.** A deployed or uploaded photo is public: anyone on the internet who has its address can load it, signed in or not. So the photos are their own question in Step 4, and no deploy, `upload` or `finish` runs before the person's yes to it.

## Step 4: Deploy

0. **The photos first, when Step 3 made any, as their own question.** Show the photo folder: each photo's name and label, and the Asset Library folder they are filed in. Name the org, and say in these words that the photos become public: anyone who has a photo's address can load it without signing in. Ask whether to put them in that org, and end the turn there; a request to build the page is not that yes, and a yes to the page in step 2 is not one either. On the yes, once: `sf project deploy start --source-dir force-app/main/default/contentassets --target-org <org-alias>`, then `asset_files.py ... finish --target-org <org-alias>`. For an org you do not deploy source to, `asset_files.py ... upload --target-org <org-alias> --public-yes` does both; the script refuses without `--public-yes`, which is passed only after that yes. On a no, no photo goes in, and the pages that name them show a broken picture until one does: say so.

**The site's public access is its own question too, asked before step 1 when the generator's Site access line says the site is not public.** Name the site and the org, and say in these words what the yes does: once the site is public, anyone on the internet can open every page that follows the site's default access, without signing in. Ask whether to make the site public, and end the turn there; a request to build a guest page is not that yes. On the yes, run the `--entire-site` run again with `--public-yes`. On a no, nothing is written: a guest lands on the login page, and the report says so. A pulled folder without the setting: [references/guest-access.md](references/guest-access.md), The site and the guest user.

1. Compare the fresh pull with your copy (Step 1); merge a change someone made in between into the bundle before going on. Then read which of the organization's own pictures the pages name are in this org, visible to external users (the query: `references/inputs.md`, Images): say which are not, and what puts them there (Step 3), with step 2's question.
2. Show the person what changes: `diff -rq _site/<slug>/backups/<date>/digitalExperiences force-app/main/default/digitalExperiences`, usually the page's view and route, plus the site-wide folders for an `--entire-site` run. Say every **Deviation** (a font left off, a form button that does nothing for guests), confirm the org, ask whether to deploy, and end the turn there: the request to put the page on the site is not the yes.
3. Deploy with the command the generator printed, once, after the person's yes to step 2. It never carries the photo folder (step 0). No validate-only deploy first. If the deploy is refused or fails, report its exact message, list the deploy as a follow-up and stop; never try another command or tool. A deploy that stops on "conflicts detected" in an org with source tracking: [references/lwr-and-aura.md](references/lwr-and-aura.md), Conflicts detected.

On LWR a page deploys on its own. Never deploy an incomplete whole-site folder (`DigitalExperienceBundle:site/<Site1>` or the site folder as a source dir): that sends every file, so every file must be there. Aura, and the navigation menu: `references/lwr-and-aura.md`, What a deploy sends.

## Step 5: Guest access (pages a guest sees)

Skip for a site only signed-in members use. Otherwise, in order:

1. Field and object access for the guest profile, a guest sharing rule on each object a page shows, and the Network's guest file access. `references/guest-access.md` has each change; `flow-tool-kit:flow-access-fix` checks a form's guest access end to end, and `flow-tool-kit:sf-guest-audit` what the published pages expose to a guest.
2. Public access on the site: asked and written in Step 4. While the generator's Site access line says the site is not public, a guest lands on the login page whatever else is granted: go back to that question first. A members-only page on a public site is a deviation: it needs Requires Login in its page properties (that page, The site and the guest user).
3. The guest user's permission sets, the guest sharing rules and the publish, in one helper:

```bash
python3 <skill>/../../shared/sf/guest_site_setup.py "<Site name>" --permsets FlowToolKit__Form_Flow_User[,<more>] \
  [--sharing force-app/main/default/sharingRules] --target-org <org-alias>
```

## Step 6: Publish

```bash
python3 <skill>/../../shared/sf/site_publish.py "<Site name>" --target-org <org-alias>
```

It waits for the publish job and prints one line with the site's public address. `sf community publish` alone only starts the job; never treat it as done. Publish after every deploy the site shows, after every Flow Tool Kit upgrade and after any component change (fact 1). The site must also be Live (Setup, All Sites), or its address sends visitors to a login page.

## Step 7: Check the published page

```bash
node <skill>/../../shared/browser/render_check.cjs https://<site domain>/<prefix>/<urlName> [more pages] --expect <n>[,<n>] --shots _site/<slug>/checks/<yyyy-mm-dd>
```

Point it at the public address, never the Builder or live-preview address. Each page loads logged out, at 1440 and 390 px wide, and is checked against `--expect` (the generator's number) and for LWR Support; exit 1 on any FAIL. Details: `references/render-check.md`.

Then look at every screenshot, top to bottom (that page, After the table). A FAIL row is fixed (and the site published again) or named as a deviation. Say "checked as a guest" only with this table. Checking a page behind a login as a member needs a person to sign in as a test member, so ask before doing that.

## Step 8: Report

- The pages built, with their public addresses, and the render check table.
- Each deviation the generator printed, and each FAIL left open with its reason.
- **The lines the generator prints under "Say in the report and in every follow-up list"**, word for word. They are in every report and every list of next steps, whether the site was deployed, declined or only generated, and whether or not the page has a form. What each line says: `references/what-it-writes.md`, The lines every report carries.
- What the person still owns: content to collect (photos, copy marked `[CONFIRM: ...]`), Trusted URLs for a web font, and that every later change needs a publish.
- Anything new learned about the site (a value a block refused, a step done by hand twice) in `_site/<slug>/notes.md`, so the next build does not rediscover it.

## LWR, Aura and the files

An Aura site takes the same blocks, with no publish freeze and no LWR Support: `references/lwr-and-aura.md`. The scripts: `references/files.md`.
