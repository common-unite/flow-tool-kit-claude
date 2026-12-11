# The org's brand design system

The brand kit's colors, fonts and pictures as a design system, so every form build for the org picks up its look with no question. One per org, titled **"<Org> brand"**, in the person's own account, namespace the org's initials plus B (`RCGB` for Riverside Community Garden), so it never shares a canvas folder with the org's component library (`RCG`). It builds on FlowToolKit Forms: its `tokens.json` uses the Forms token names, so the Forms components draw in the brand when it is linked beside them. The script is `scripts/brand_system.py`; every command is in its header.

**Nothing here is automatic.** It is made when the person says yes to the offer or asks, and refreshed only when they ask. The one exception is a picture the person gives for it in a form chat (section 4): it goes in at once.

## What it holds

| Path in the artifact | What it is |
|---|---|
| `project/README.md` | For Claude: which picture is for what, the colors and fonts, and that edits are kept |
| `project/tokens.json`, `project/tokens.css` | The brand on the Forms token names (`brand`, `on-brand`, `heading`, `radius-medium`, the `sans` family, the `header-title` and `stacked-title` styles in the heading font) and the brand's own (`accent`, `page-background`, `button-radius`) |
| `project/assets/Logos/` | `logo` (the default), `logo-alternate`, `favicon` |
| `project/assets/Header/` | `header`: the default header across the top of every form, the kit's banner cropped 3:1 |
| `project/assets/Banners/<purpose>/` | One banner per purpose: `form` (the kit's banner, full size), `program` (a program or campaign), `thank-you` (the confirmation page), `email-header`, or any purpose the person names |
| `project/assets/Photos/` | The other site photos the person picked |
| `project/fonts/` | A font file the person gives; a hosted web font is named in `tokens.json` only |
| `project/brand.json` | What the last refresh wrote (values, each picture's checksum and blob), so an edit made on the page is told apart. Never edited by hand |
| `project/design-system.json` | The index, written last: the title, the namespace, `createdOnFiles`, `lastRefresh`, the org, FlowToolKit Forms as the system it builds on, and each picture's asset record |

Pictures are PNG, JPG or SVG, the kinds the Flow Tool Kit image picker lists. A slot is `logo`, `logo-alternate`, `favicon`, `header`, `banner/<purpose>` or `photo/<name>`, in small letters with hyphens.

## 1. The offer

Asked one time, after the kit is published, and only when the person has no "<Org> brand" yet (section 2's look). It never holds up a canvas or a build:

> Want this as your <Org> brand design system too, so every form built here starts with its header, logo and banners? You can add banners for a program, a thank-you page or emails, and change anything in it later.
>
> A. Yes, make it (recommended)
> B. Not now

"Not now" is not asked again in the same chat. The person can also ask for it at any time ("make our brand design system").

## 2. Find it, or make it

1. List the account's Design System artifacts (every page of the list), save the list as JSON and run `find --artifacts list.json --org "<Org>"`. `use`: read its `project/design-system.json`, `tokens.json`, `README.md` and `brand.json` into `current/project/`, never a second system. `ask`: list them by title and last change, and ask which. `create`: go on.
2. `build _brand/<slug> --out brand/ --org "<Org>" --org-id <Id>` (add `--system current/` for one that exists; `--image <slot>=<kit role or file>` puts a picture in a slot, as `banner/thank-you=uploads/thanks.jpg` or `banner/email-header=photos/harvest-day`). It writes the files and `brand/publish.json`.
3. New: create it from the Design System type, titled as `build` printed (`system`), with no files.
4. Publish each `upload` as an asset of the system (`asset: true`), put each returned `/_blob/<id>` in `blobs.json` by its path, then `finish brand/ --blobs blobs.json --system current/`. Send the `write` files, then `last`, the index in the last call. Say in one line which pictures went in and which purposes are still empty.

A read of another org's system stops (exit 3); a system with no `brand.json` is not one this skill made: ask which to use.

## 3. Refresh, only when asked

"Refresh our brand" reads the website again and takes any new uploads, through the skill's steps 1 to 4, then section 2 with `--system current/`. Only what changed is written. **What the person changed on the page is kept**: a token they edited, added or deleted, a picture they replaced or deleted, an asset group or key they added, and the README when they edited it (what the page adds below its notes is kept too). `build` lists each in `kept`: say them in one line.

## 4. Editing it in chat

A picture the person gives for it ("use this for the thank-you page") goes in at once, with no website read: `build --out brand/ --org "<Org>" --system current/ --image banner/thank-you=<the upload>`, then section 2's step 4. The tokens and `lastRefresh` stay as they are.

## 5. Every form build, when the org has one

Found by section 2's look, used with **no question asked**, and said in one line by its title:

- **On the canvas**: `link-canvas design/project/canvas.json --system current/ --url <its link>` links it beside FlowToolKit Forms (and the component library, when the org has one; four systems at most). A redraw keeps it.
- **In the plan**: `plan-style --system current/ --plan-dir _forms/<slug> --org <org Id>` prints the `style`, `assets`, `images` and `brand_board` keys, as `brandkit.py plan-style` does for a kit: the default header is the banner, the default logo the logo, and the person's edited colors win.
- **Other pictures by purpose**: the README says which file is for what; the thank-you image goes on the confirmation page and the email header on the emails, when the build has them.
