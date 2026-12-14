---
name: brand-kit
description: Collects an organization's brand for Flow Tool Kit (FTK) forms and sites from its website (logos, colors, fonts, photos, tone of voice) and keeps it as a brand kit in their Claude account. Use for "pull the branding from this website", "scan our site for colors and logos", "set up our brand for forms" or "use a different brand for this form", when a brand kit needs updating, or on a yes to the offer after a first canvas; never inside a build.
---

# Brand Kit

The look and voice of one organization, gathered once from its website, chosen by a person, and kept as its **"<Organization> brand" design system** in the Claude organization of whoever is logged in, so every later form, email and site page starts from it. **The brand kit is that design system, now and always:** its `project/brand-kit.json` is the file every skill reads. No kit page is ever made. It is **optional**: without a kit, forms use their own style and nothing here runs.

The kit is published **the moment it is confirmed**. It never waits for a form, no form waits for it, and it needs no org. **No kit file is ever written, updated or deleted in a Salesforce org**: an org gets the pictures, asked first, and the style values only when the person says org-wide, which is **asked every time** (step 3). Its format, where it lives and how it is found are in [_shared/standards/brand-kit.md](_shared/standards/brand-kit.md); this skill is the one that writes it.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Surface | What it does |
|---|---|
| Claude Code, on your computer or on the web | Everything: the site crawl and stylesheet scan, an optional headless scan of the rendered page, the picker artifact, the downloads, the brand design system, and the pictures' save to the org through the Salesforce CLI. It reads a kit only when it is signed in to the same Claude organization the kit was made in |
| claude.ai chat with code execution | Everything the scripts do. **Claude in Chrome is checked first**, before the site scan: the site is read in Chrome, in one working tab closed afterward; not on, say how to turn it on, with the reminder to allow the organization's website in Chrome and in the domains Claude may reach ([_shared/standards/asking.md](_shared/standards/asking.md), Websites Claude may reach), and stop. Allowing the site for code execution, the web fetch reader and uploads are the fallbacks ([references/site-scan.md](references/site-scan.md), In chat). The picker is always an artifact that saves the picks by itself in its database (declared `{"db": {}, "user": {}}`), and the kit is the brand design system. The pictures' save goes through a Salesforce connector that can create and update records; the scripts write each call for it |
| No org connected | Everything but loading the pictures into an org, which is done later with the same step |
| Cowork | Not tried |

Python 3. `site_crawl.py`, `site_styles.py`, `brandkit.py`, `kit_artifact.py`, `make_site_copy.py`, `orgsave.py` and `brand_system.py` use the standard library only. Thumbnails, format conversion and the banner crop use Pillow: step 2 installs it when it is missing (`python3 -m pip install pillow`, in Claude Code and in chat) and says so in one line; a failed install is said plainly, and the scripts say what they skipped. Run every script by its path in this skill's `scripts/` folder.

## Before you start

1. **Was it chosen?** ftk-start asks once per org and saves the answer in `flow-tool-kit.json` (`orgs.<org Id>.brand_kit.choice`: `use`, `update`, `new` or `none`; format in `_shared/standards/project-config.md`). **It is its own step, never part of a form or site build** ([_shared/standards/brand-kit.md](_shared/standards/brand-kit.md), Its own step): run it on its own when the person asks, or on a yes to the offer under a first canvas (`new`, `update`, a custom design), a website in the form request being the kit's starting point. For `use`, only the reading runs: find the kit and read it (the standard, Finding a kit and reading it).
2. **Is there a kit already?** Look as the standard says: the link in `flow-tool-kit.json`, then the account's artifacts by the title `<Organization> brand`. Several: ask, never guess. For an update, start from its `project/brand-kit.json` as it is now (`--previous`), so the person changes only what changed. **An older `<Organization> brand kit` page is only a source:** read its `brand-kit.json` (`kit_artifact.py read`) and build the design system from it (step 5); never update or publish the page. A link that does not open may be in another Claude organization: say so and take the kit file. Never look in the Salesforce org instead.
3. **The two addresses**: the organization's main website, and the page for the program the form serves (the program page's words lead the form's copy). Ask only for what you do not have. Confirm what you found rather than asking open questions, multiple choice ([_shared/standards/asking.md](_shared/standards/asking.md)): "I'll read www.example.org and its Volunteer page at /volunteer/. A. Yes (recommended) B. Use other pages", with the addresses in Other.

Work in the project folder `_brand/<slug>/`, where `<slug>` is the brand's name in lowercase with hyphens (`_brand/riverside-community-garden/`). One folder per brand. If the project is under version control, keep `brand-kit.json`, `picks.json` and `site-copy.md`, and leave out the generated `brand-picker.html` (it embeds every thumbnail), `brand/`, `canvas/` and the crawl files.

## 1. Read the website

```bash
python3 scripts/site_crawl.py https://www.example.org/ --program https://www.example.org/volunteer/ --out _brand/<slug>/site-crawl.json
python3 scripts/site_styles.py --crawl _brand/<slug>/site-crawl.json --out _brand/<slug>/site-styles.json
python3 scripts/make_site_copy.py _brand/<slug>/site-crawl.json _brand/<slug>/site-copy.md
```

- **Key pages plus uploads, not the whole site.** The crawl reads the home page and up to 4 key pages it links to (about, donate, programs or the `--program` page, contact) and keeps every image, tagged with its page, measured, grouped (logo, banners, site photos, people, partner logos, icons, documents) and given a size fit (banner, tile, square). `--all` only when the person asks.
- **Colors and fonts from the stylesheets, no browser.** `site_styles.py` reads the site's own CSS: where each color is used, the fonts by role, button and input corners, heading weight. It leaves out a site platform's untouched preset palette and lists what it left out.
- **A rendered-page scan is optional and asked first** in Claude Code: "Exact colors and fonts from the rendered page? It needs a headless browser in Claude Code, or a browser tool you allow. A. No, the page source is enough (recommended) B. Yes, render the page" Only on a yes; how: [references/site-scan.md](references/site-scan.md). **In chat, Claude in Chrome is the scan**, checked before anything is read, and nothing is asked about it: the home page and up to 4 key pages (about, donate, programs, contact), the pages about this form first, then one line saying which pages were read ([references/site-scan.md](references/site-scan.md), In chat).
- **Exit code 3** from either script means the site cannot be reached from here (usual in a chat sandbox). Use the web fetch path, and recommend allowing the site, as [references/site-scan.md](references/site-scan.md) says (In chat). Both scripts, and `brand_assets.py` when a picture's site cannot be reached, print those steps with the site's own domain: give them to the person.
- A site that answers slowly or with 429 is crawled more slowly by itself; a 403 on images means bot protection, handled at the download step.

## 2. The review

```bash
python3 -c "import PIL" 2>/dev/null || python3 -m pip install pillow
python3 scripts/make_picker.py _brand/<slug> --chat --tone "warm, plain, neighborly" [--tone "<another>"] [--captured captured.json] [--rendered render-home.json] [--previous <the kit read from its design system>]
```

**The picker is the interface,** in chat and in Claude Code: never a numbered list, and never a request for numbers. The run writes `brand-picker.html`, thumbnails embedded and **every recommendation pre-selected**, and prints the steps: publish it as an artifact titled `<Organization> brand picker`, declare its capabilities as exactly `{"db": {}, "user": {}}`, and give its link with the one line it prints, then end the turn. The picks save themselves; the person only says they are done. Then read the document `picks/<slug>` from the picker's database into `picks.json` and say each pick back by its name. **"Go with your recommendations"**, or no document saved, is the pre-selected picks: `brandkit.py picks _brand/<slug>/candidates.json --numbers "" --out _brand/<slug>/picks.json`. The numbers in `candidates.json` are internal, for that command only. With no artifact tool, open the file in a browser: **Copy my picks** or **Download picks**. A logo the scan missed, or a better recommendation? Change `candidates.json` (`images`, `colors`, `defaults`) and run `make_picker.py _brand/<slug> --edited --chat --tone "..."`. How, and what the person picks: [references/review-and-picks.md](references/review-and-picks.md).

Write the **voice** yourself from `site-copy.md` (a few adjectives, three or four "do" and "avoid" lines, sample headings and button labels in the site's own words) and pass its adjectives as `--tone`, so the tone is pre-selected in the picker too. Never invent wording the site does not support.

## 3. Confirm the kit

```bash
python3 scripts/brandkit.py confirm _brand/<slug>/candidates.json _brand/<slug>/picks.json --out _brand/<slug>/brand-kit.json [--previous <the kit read from its design system>]
```

**Never invent the organization's name.** Not known from the site, the org or the person: ask for it. A name the person typed or kept in the picker is their answer: use it as read back, and never ask which name again, even when the site uses another. A placeholder ("Our Organization") is written with `"placeholder": true`, and a kit with one is not published.

It writes `brand-kit.json` in the shared format (each picture by what it is for, no org's name for it) and `picked-files.json` (each picked image's address), and prints notes to pass on:

- **Contrast.** The brand color and the heading color must reach **4.5:1 against white**, because white text sits on buttons and the banner and headings sit on white. A lighter color is darkened in the same hue until it does; the original is kept as the accent, unless the person picked an accent. Say so: "Your green #7fbf6a is too light for button text, so buttons use #3d6f31; #7fbf6a stays as the accent."
- **People in photos.** A picked photo of an identifiable person needs the organization's permission before it goes public. Ask.
- **Fonts.** A web font shows only where the page loads it. On an Experience Cloud site, add the font link to the site's head markup; in Lightning pages the fallback in the stack (Arial or Georgia) shows. The kit stores the full stack for that reason.

Show the person a short summary (name, colors with their roles, fonts, which images, tone). **First, whose it is**, once, right after the picks:

> These picks: global for the organization, or just this form?
> A. Global: the <Organization> brand design system, its brand kit for every form (recommended when it has none yet)
> B. Just this form: kept as "<Organization> <Form or program> design"

On B, put `"design": "<Form or program>"` in the picks before `confirm`: the kit is then kept under its own folder (`_brand/<slug>-<design>/`) and its design system is titled `<Organization> <Form or program> design`, and the organization's brand kit is left as it is. **The next form for an organization that has a kit asks instead** "Use your <Organization> brand kit as is, or a custom design for this form?" (the kit as is recommended), as a question that waits for the answer, first in the first reply (before what the form is for), never "I'll use it unless you say otherwise"; a custom design runs this skill from step 2 with that kit as `--previous`.

With an org connected, then ask, in one question, whether to keep it and where the brand goes in the org. It is **asked every time**, for every kit and every update, and an earlier answer never stands in for it:

> Keep this as your brand kit in Claude (private to you), and use it where?
> A. This form only (recommended): its pictures go into the org's Asset Library, and no other form changes.
> B. Org-wide: the same, and it becomes your org's default style: every form with no style of its own changes, now and later, like one made by hand in Form Builder. A form I build keeps its own colors, fonts and corners, from a kit or from your original, unless you said org-wide for its build. The default logo is the exception: it shows on every form that has no logo of its own, the ones I build too.
> C. Keep the kit only: nothing goes into the org.
> D. Change something first.

Then Other and Additional information. With no org connected, or none recorded in `flow-tool-kit.json`, this question is not asked, because there is nothing in it to choose: the person asked for a kit, and their "done" in the picker with their answer to whose it is (above) is the yes `--confirmed` needs. Ask whose it is first, then run `confirm --confirmed` and publish (step 5); step 6 waits, and this question is asked when an org is first connected for this kit. Say in one line: "Kept as your <Organization> brand kit in Claude, private to you. Its pictures go into an org when one is connected, and I'll ask then where the brand goes. Tell me if you want anything changed." So after "done" with no org, one reply asks only what the picker cannot answer: whose it is, and a picked picture that could not be taken (leaving it out recommended). Never recommend org-wide, and never take it from silence, an unclear reply, "go with your recommendations" or an answer given for another form: **only words that say org-wide mean org-wide; anything else is this form only.** Someone who wants the brand on the next form built here is told that the kit does that, not the org-wide answer: a later design finds the kit in this Claude account and asks whether to use it ([_shared/standards/brand-kit.md](_shared/standards/brand-kit.md), What org-wide reaches).

| The answer | `confirm` again | Step 5 | Step 6 |
|---|---|---|---|
| A, or a yes that names none of them | with `--confirmed` | yes | without `--org-wide` |
| B | with `--confirmed` | yes | with `--org-wide` |
| C | with `--confirmed` | yes | not |
| D | change the picks, show the summary again | not yet | not yet |

`--confirmed` dates the kit (`confirmedOn`) and keeps the yes beside it (`confirmed.json`). It goes in only on the person's picks and their yes to this summary; without it the kit is a draft: it is not published, and nothing of it goes to an org. **`brand_system.py build` refuses a kit the confirm step did not write, or one changed since**, whatever date `confirmedOn` holds: a `brand-kit.json` written by hand is never a kit. The answer about the org is never kept in the kit. `brandkit.py validate` must pass before publishing.

## 4. Download the images

```bash
python3 scripts/brand_assets.py _brand/<slug> [--file logo=<path>]
```

Only the picked files, into `assets/`, converted to PNG or JPEG when the site serves WebP (the Flow Tool Kit image picker lists PNG, JPG and SVG only), at most 2000px wide, with an MD5 for each. A kit read from its design system, or from an older kit page, needs no download: its pictures come from the kit. `canvas/` gets the review copies a design canvas uploads (the banner cropped to 3:1 around its focal point, SVG fills written inline). A site that refuses downloads (403): ask the person for the file and pass `--file role=path`. In chat, files the person uploads go in the same way.

## 5. Publish the brand design system

The confirmed kit is published **as the "<Organization> brand" design system, directly**: no kit page, and no question whether to make it.

```bash
python3 scripts/brand_system.py find --artifacts list.json --org "<Organization>"
python3 scripts/brand_system.py build _brand/<slug> --out _brand/<slug>/brand --org-id <Id> [--system current/]
python3 scripts/brand_system.py finish _brand/<slug>/brand --blobs blobs.json [--system current/]
```

1. **Find or make, by the title.** List the account's Design System artifacts (every page), save the list and run `find`. `use`: read its files into `current/project/` (the reference lists them) and build with `--system current/`, a refresh that keeps the person's edits. `create`: make it from the Design System type with the title `build` prints. `source`: an older `<Organization> brand kit` page, only read. `ask`: list them and ask which.
2. **Build, then publish in order**: each `upload` as an asset of the system, the blobs into `blobs.json`, `finish`, the `write` files (`project/brand-kit.json` among them, after its pictures), then `last`.
3. **Read the title back** (`kit_artifact.py title _brand/<slug> --url <its link> --read-from _brand/<slug>/title.txt`), save the link with ftk-start's `ftk_config.py set-brand-kit`, and give it to the person.

Details, refresh and a session that cannot publish: [references/brand-design-system.md](references/brand-design-system.md), read before the first publish.

## 6. Load the pictures into the org, when the person said so

Claude Code:

```bash
python3 scripts/orgsave.py collect --org <org-alias> --out _brand/<slug>/org-state.json
python3 scripts/orgsave.py plan _brand/<slug> --state _brand/<slug>/org-state.json
python3 scripts/orgsave.py apply _brand/<slug> --org <org-alias> --state _brand/<slug>/org-state.json
```

Add `--org-wide` to `plan` and `apply` only when the person answered org-wide for this save (step 3).

Show the plan before applying: which images are new and which the org already has, and, org-wide, which Form Style fields get the brand and which keep the org's own value. Apply when the person says go ahead. **Chat never uploads pictures: it tells you to upload them as Asset Files and assign them on the Images tab.** In chat: `orgsave.py queries` lists the reads, then `orgsave.py chat _brand/<slug> --state org-state.json` (`--org-wide` only on that answer): say its `say` as it is (each picture to upload by hand with its exact name, then where to choose it on the Form Template's Form Images tab), attach `attach`, send `ops` (only the org-wide style write) after the yes. It writes `org-save.json` with the names the person will use. No other way is offered (no Claude in Chrome, no Claude Code). The details, and what was proven in an org: [references/saving-to-the-org.md](references/saving-to-the-org.md).

What it does:

1. **Images** (Claude Code) become **public Asset Files** in the org's **Asset Library**, labelled so a person recognizes them, never static resources. An image the org already has (same file checksum) is reused, made public and filed in the library if it is not. Only then can the FTK image picker list it. When the library uses folders, the images go in a folder named for the brand, with a subfolder for each kind (`logos`, `banners`, `photos`), which the picker shows as groups. Each name is saved with **its own prefix, read from the org**: a packaged image's, or the org's namespace in a namespaced org. Most orgs have none, so no prefix is ever assumed or typed in.
2. **Org-wide only: style values** go into the org's **Form Style defaults** (Form Builder's Global Styles), **add-only**: a blank field takes the brand's value, the same value does nothing, a different value stays and is reported. Forms with no style of their own follow them, like the ones made by hand in Form Builder; a form the plugin builds keeps its own colors, fonts and corners. The logo goes into **Default Logo** and its alt text the same way, so every template without its own logo shows it, a form the plugin builds too.
3. Org-wide only: if the org refuses that write, the brand is not lost: `global-styles-import.json` is written for Form Builder, Global Styles, **Import**, with the org's current values first, because Import replaces every saved org style. The person also sets Default Logo there with Select Image.
4. **The names this org serves the pictures by** are in `org-save.json` (`images`). Nothing else is written: no kit file.

Then record them, `ftk_config.py set-brand-kit <org Id> --images _brand/<slug>/org-save.json --slug <slug>`, with the choice (`set-org <org Id> --brand-kit use`), and check the result as the image picker does: `SELECT ContentAsset.DeveloperName FROM ContentDocument WHERE Id IN (SELECT ContentDocumentId FROM ContentWorkspaceDoc WHERE ContentWorkspace.Name = 'Asset Library') AND ContentAsset.IsVisibleByExternalUsers = TRUE AND FileType IN ('PNG','JPG','JPEG','SVG') AND Owner.UserType = 'Standard'` lists every new asset.

## 7. Hand off

**Canvas before kit.** A form or site is never held for a kit: it is drawn with the plain look, and the kit restyles it once it is published. When the kit cannot be made yet (Claude in Chrome is off, the picks are not in), say so, with the reason and the fix. Nothing is drawn with half a kit. **End by telling the person** their forms and sites use it from now on: "Your <Organization> brand kit is saved in your Claude account. Your next forms and sites use it.", and restyle a canvas that is open. **Picks and later changes flow into the form being designed:** a pick changed in the picker after the kit was confirmed is read back, confirmed again and published to the design system, and the canvas is restyled in one pass (form-design's chat notes, Restyle with the kit).

- **form-design**: `python3 scripts/brandkit.py plan-style _brand/<slug>/brand-kit.json --plan-dir _forms/<form-slug> --org <org Id>` prints the `style`, `assets`, `images` and `brand_board` keys for `plan.json`, in its key names. The picture names in `assets` are this org's; one it does not have yet is drawn, and loaded (step 6) before the build. Copy every key as printed: `style.brand_kit`, `heading_color`, `button_radius` and `heading_weight` are how the heading color and the button corners reach the built form. The program voice (`programs/<program-slug>.md`) sets the form's words when there is one: page descriptions, section subtitles, question labels, help text and the confirmation message; otherwise the kit's voice and `site-copy.md` do.
- **build-template** puts the brand on this form's Form Template: the styles on Style Overrides and the logo on Logo Override. Org-wide is asked again for each build. With no kit in its plan a form has the plugin's own look, or its original's, whatever the org's default is, but the org's default logo shows on it when it has none.
- **build-email-templates** reads the design system's `brand-kit.json` (colors, fonts, brand name) for the letterhead, and the logo and banner under this org's names.
- Flow Tool Kit - Sites' **design-to-blocks** and **build-site-pages** use the same colors, fonts and pictures on a site.

## Program voice, per form

The brand kit is the organization's look and general voice, kept once per organization. Each form also serves a **program**. When the source, the brief or the person names one, write that program's voice so the form, its emails and any site blocks sound like the program, not only like the organization:

1. **Read the program page.** If the kit's crawl already has it (`site-copy.md`, "Program page, in full"), use that. Otherwise read the page with the web fetch path in [references/site-scan.md](references/site-scan.md), or, for a page on the organization's site, crawl again with `--program <address>` and rerun `make_site_copy.py`.
2. **Write `_brand/<slug>/programs/<program-slug>.md`**: the program's own name and the names it uses for people, steps and things (applicants or participants, sessions or shifts); three or four "do" and "avoid" lines; and sample copy in its words for an intro description, a short blurb, a site or form block heading, question labels and help text, and a confirmation message. Quote or closely follow the page; never invent claims, dates, prices or contacts it does not state.
3. **Show it** with the draft's assumptions, for the person to correct, then record its path in the plan's `intake` (`program`).

No program named, or no page for it: the forms use the organization's general voice from the kit, and without a kit, warm and plain. This needs no kit: a program voice can be written where no brand kit was chosen.

## Several brands

Each brand is its own design system and its own folder. An org's Form Style defaults hold one brand, the one the person said goes org-wide there, if any; the others change no org style. A form for another brand gets its colors, fonts and logo on the template (Style Overrides, Logo Override) from build-template, never from a new Form Theme.

## Common mistakes

| Mistake | Fix |
|---|---|
| Home page only, or a handful of pages | Every page in the navigation; the picker is where it narrows |
| A platform's preset palette taken as the brand | `site_styles.py` leaves untouched presets out and lists them in the review |
| A light brand color on white buttons | Darkened to 4.5:1 by `confirm`; the original kept as the accent |
| Picks asked for as a numbered list, bullets or a table, or "reply with the numbers" | The picker artifact, recommendations pre-selected, and one line; the picks come back from its database |
| A pick said back as a number | Its name |
| Saying the picks are saved before reading them back | Read them back from the picker artifact first ([references/review-and-picks.md](references/review-and-picks.md), In chat) |
| A picker in chat whose pictures come from outside addresses, or "download the file and open it" | An artifact with every picture embedded (`--chat`, `--captured`), each thumbnail checked before it is handed over |
| Reading the site in chat before checking Claude in Chrome | Check it first; not on, say how to turn it on and stop |
| A kit written by hand, or a canvas drawn before the kit | Only `confirm --confirmed` on the person's picks and yes makes a kit; ask "draw now in neutral styling, or wait?" |
| Saving org-wide without being told to | Asked every time; only an answer that says org-wide changes other forms |
| Saying that org-wide puts the brand on the next form built here | It does not: the kit does, on a yes. Org-wide reaches forms with no style of their own, and its logo every form with none of its own |
| A made-up organization name, or a date the person never confirmed | Ask for the name; `--confirmed` only on their yes |
| `FlowToolKit__` typed in front of the org's own image | The prefix is read from each Asset File; most have none |
| Waiting for a form, or an org, before publishing the kit | Publish at confirmation; a confirmed kit never waits |
| A kit web page, an offer to make the design system, or an older `<Organization> brand kit` page updated | The design system is the kit, published at step 5; an older page is only read, as its source |
| A kit file saved in the Salesforce org, or looked for there | The kit is a design system in Claude; an org gets only pictures and, org-wide, styles |
| Copying the kit's files from its design system | Read them by their path: a copy asks for permission and the reply stops |
| Guessing between two kits, or taking another organization's | Ask which |
| Brand images as static resources, or uploaded but outside the Asset Library | Public Asset Files in the Asset Library; check with the image picker's query |
| Loading an image the org already has | `orgsave.py` matches checksums and reuses it |
| An image's name in the kit, or one org's name used in another | Names are per org: `flow-tool-kit.json` and the plan |
| Overwriting the org's style values | Add-only; a different org value stays and is reported |
| A new Form Theme for a brand | Never: the default theme yields to the style values; a theme of its own would freeze them |
| A web font that never shows | Load it in the site's head markup; the stack's fallback shows elsewhere |
| A photo of identifiable people used without asking | Ask for the organization's permission first |
