---
name: ftk-design-system
description: Explains, installs and refreshes the FlowToolKit Forms design system and an org's component library. Use only when someone asks what the design systems contain, which version this plugin ships, to install or reuse one, whether a copy is current, how a token, block card or image is defined, or to "refresh my component library".
---

# Flow Tool Kit design systems

The files the other skills draw with. FlowToolKit Forms, this plugin's one design system, lives only in the plugin's own `design-system/` folder, beside its `skills/` (the layout Claude Desktop reads as a plugin design system); any other skill prints its path with its shared sibling finder and the argument `design-system`. Nothing to download or attach: the kits ship inside the plugin, at the version that matches it.

| Folder or file | What it holds |
|---|---|
| the plugin's `design-system/` folder | **FlowToolKit Forms**: `README.md` (every component and variant, how a Form Theme and Form Style change the look), `tokens.json`, `design-system.json` (the index), `components/` (the bundle, its stylesheet, `index.d.ts` and one card per component), `components/lib/` (React, the SLDS icons and illustrations), `assets/` (the packaged photos, mascots and FlowToolKit logos) |
| `kits.json` | The kit's version and content checksum, and the plugin version it ships with |
| `images.json`, `images.html` | The packaged images by Content Asset name and preview size, and a contact sheet of the photos to show the person |
| `THIRD_PARTY_NOTICES.md` | The licences of the bundled code and art |

**FlowToolKit Site Blocks**, the site design system, ships in the **Flow Tool Kit (Sites)** plugin, in that plugin's own `design-system/` folder, with its `kits.json` in its sites-start skill. For a site page, install Flow Tool Kit (Sites) from the same marketplace. The steps below work for it too, with `--kit site-blocks --kits-dir <the sites-start folder>`.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Which surface

The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure.

## Finding this folder from another skill

The plugin's skills sit side by side, but the folder names differ by surface: `ftk-design-system/` in Claude Code and in claude.ai with the whole plugin, `<plugin name>:ftk-design-system/` where claude.ai mounts each skill on its own (Team and Enterprise chat). Each skill that reads the kits carries the shared sibling finder, `siblings.py`, in its shared library folder, and prints this folder's path in every layout by running it from its own folder with the argument `ftk-design-system`.

The scripts that read the kit (ftk-start's `ds_install.py`, form-design's `draw_plan.py` and `check_copy.py`) find it the same way, and take `--kits-dir` or `FTK_DESIGN_SYSTEMS_DIR` to point at another copy.

## Reading the kits

- Start a form design from the plugin's `design-system/README.md`. A component, variant or prop it does not name cannot be built.
- Each token in `tokens.json` has a `layer` and `set_by`: `theme-field` and `site-token` values change through the Form Theme, Form Style or site field that `set_by` names; `block-setting` through one block's setting; `derived` follows the value it names; `slds-fixed`, `package-fixed` and `platform-fixed` never change in a design.
- Name an image by its Content Asset name from `images.json` (`FlowToolKit__Background_Forest_Sunbeams` and so on). Show `images.html` when the person wants to see the photos.

## Install or reuse: the link comes before any install

A canvas never needs one: form-design (and Flow Tool Kit (Sites)' design-to-blocks) write the kit's files into the canvas themselves. A design system is installed only when the person wants to use it themselves, and each account holds one copy of each kit: one that exists is updated in place, same link, never a second copy. ftk-start's `scripts/ds_install.py decide` makes the call from the steps below (ftk-start's `references/design-systems.md`). Follow these in order and stop at the first that answers it:

1. **A link in `flow-tool-kit.json`** (`design_systems.forms.url`, `design_systems.site_blocks.url`): reuse that copy.
2. **The account can be listed** (this session has the Artifact tool and the listing works): list the person's artifacts made from the Design System type and look for the title **FlowToolKit Forms** (or **FlowToolKit Site Blocks**); save the listing for `decide --listing`. Found: that copy, checked below, then reused or updated in place, and its link saved. Several: the newest, the others named by link and kept. An install is offered only when none is found.
3. **It cannot be listed** (no Artifact tool, or the listing is refused or fails): say so plainly and ask for the link, in this shape. The reply ends at the question: no install option, steps or versions to compare come with it.

   > I can't see your claude.ai artifacts from this session, so I can't check for an existing copy myself.
   >
   > Do you already have a **FlowToolKit Forms** design system in your claude.ai account? If so, paste its link.
   >
   > A. I have one (paste the link)
   > B. No, install it (recommended if you're not sure)

   Ask it once for the kit the request needs; when both are needed, name both in the one question.
4. **A pasted link** is saved at once, with **ftk-start**'s `python3 <ftk-start>/scripts/ftk_config.py set-design-system forms --url <link>` (or `site_blocks`). Then check the copy (Is an installed copy current, below) and save again with `--kit-version <the version the check printed>`. When its files cannot be read in this session, the link is saved without a version and the reply says the copy was not checked. An older copy is updated in place, same link (Is an installed copy current, step 6).
5. **Answer B, or a listing that found none**, is the only start to an install: load `flow-tool-kit:ftk-start` with the Skill tool (in chat, read its SKILL.md) and follow its design system step. A second copy is never made without the person saying none exists: a copy that exists is updated in place instead.

## Are the plugin's own kits intact

One command, no other step: `python3 -I <ftk-start>/scripts/ds_install.py status` checks every bundled kit file against `kits.json` and prints one line per kit, such as `ftk-forms: plugin ships 2.2.4; bundled kit ok` (add `--kits-dir <the sites-start folder>` for Site Blocks, in Flow Tool Kit (Sites)). Report each line as printed. It reads no account and no org.

## Is an installed copy current

A copy is current only when its files are the shipped ones. Its title, its date, its README and its tokens prove nothing: an older copy can hold the same README and tokens and still draw with an older component bundle.

1. Find the copies: the link in `flow-tool-kit.json`, then the person's artifacts made from the Design System type with the title FlowToolKit Forms (or FlowToolKit Site Blocks). Several can share one name and one file count.
2. The check is **form-design**'s `scripts/check_copy.py` (this folder holds only the kits): `python3 <form-design>/scripts/check_copy.py --kit ftk-forms` (or `--kit site-blocks --kits-dir <the sites-start folder>`) lists the files to read. Read them from each copy in one call (the Artifact read takes all the paths), saved into a folder of that copy's own, at their published paths.
3. `python3 <form-design>/scripts/check_copy.py --kit ftk-forms --copy <folder> [--copy <folder> ...]` compares every file by its checksum and gives one verdict per copy: **current**, **older** (the files that differ are named) or **not checked** (a listed file was not read).
4. Tell the person what it printed, with the number of files compared. Never call a copy current, or exactly a version, on anything else. When the files cannot be read in this session, say the copy was not checked.
5. Save `kit_version` in `flow-tool-kit.json` only when the script printed "kit_version to save", on the copy whose link is saved, in every chat and session alike. Otherwise save the link without a version, and remove a version that a check did not give.
6. Several copies: use the newest (`decide` names it), say which, by its link, and offer to tidy up the rest. Delete none without a yes that names each one. An older copy is updated in place with the shipped files, same artifact, same link: ftk-start's `ds_install.py prepare --update <link>`, never a new artifact.

A canvas published from claude.ai chat draws with this plugin's own files whatever the copy is; one published from Claude Code draws with the installed copy's when the project config links one, and with the plugin's own files when it does not.

## The org's component library

An org's own Form Components, metadata and record, as a design system of their own ("<Org> component library"), one per customer in the person's account (its production and every sandbox, keyed on the My Domain name they share), drawn with FlowToolKit Forms, whose bundle it copies so its previews render. Follow [references/org-components.md](references/org-components.md) exactly; in short:

- **Offered, never automatic.** In a form-building chat, only when the org has no library yet: "This org has no component library yet. Want me to generate one from your org, so these forms reuse your existing form components and fields?" The org is read only after a yes (`scripts/org_components.py`, paged reads through the org's connector, [../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)), and published as a new artifact.
- **Refreshed only on request** ("refresh my component library"): the same reads of the connected environment only, only the changed files published to the same artifact; it adds and merges and never removes a component. A sandbox of the same customer says so in one line and uses the same library; another customer stops. A probe that sees a change asks "Do you want to refresh your component library?" and nothing more.
- **Every form chat that uses it says how long since the last refresh**, whatever the number, and offers one.
- **What a build creates goes in at once** (`add-built`), with no read of the org.
- **The org's design principles come with it** (`DESIGN-PRINCIPLES.md`, `design-principles.json`, `scripts/org_principles.py`): how the org shows, lays out, heads, labels and helps its fields, each with its evidence (n of N and examples); under 60% or fewer than 5 cases, the house default stays. form-design follows the clear ones.
- **Chat reads `fields.json` instead of the field read**; the build still confirms each real field before it writes. Every question follows [../../shared/standards/asking.md](../../shared/standards/asking.md).

## Rules

- This folder may be read-only. Never write into it: copy a file out before changing it (ds_install.py and the canvases already do).
- The kits are previews of what the package renders, not the package. Production forms and pages come from the Flow Tool Kit components in the org.
- A person who wants a design system of their own installs it from these files once, and it is updated in place after that (ftk-start's design system step). Never point anyone at a design system on another account.
