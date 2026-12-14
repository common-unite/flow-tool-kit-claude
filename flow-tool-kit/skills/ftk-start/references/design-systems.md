# Design systems: none for a canvas, one copy per account, updated in place

form-design draws with **FlowToolKit Forms**, this plugin's one design system; Flow Tool Kit - Sites' design-to-blocks with **FlowToolKit Site Blocks**, that plugin's one. Each ships inside its plugin, in the plugin's own `design-system/` folder, at the version that matches the plugin: the bundles, stylesheets, tokens, cards and packaged photos. Beside it, one skill holds `kits.json`: **ftk-design-system** here, **sites-start** in Flow Tool Kit - Sites. There is nothing to download or attach. `ds_install.py` finds ftk-design-system beside this one in every install layout (`ftk-design-system/`, or `<plugin>:ftk-design-system/` where claude.ai mounts each skill on its own); for Site Blocks, pass `--kits-dir <the sites-start folder>` on every command below. The folders may be read-only: `prepare` copies the files out before it changes anything.

**A canvas never needs an installed design system.** The canvas run writes the design system files from the plugin's own kit into the canvas, once: a form canvas in chat and in Claude Code when the project config has no link, a site canvas in chat. So drawing never installs, updates or looks for a copy.

**A copy is installed only when the person wants to use the design system themselves** (to design with it in claude.ai, or to share it), and **never a second copy**: one that exists is updated in place, same artifact, same link.

## Finding the copy

`python3 <this skill>/scripts/ds_install.py decide --kit ftk-forms --listing <file> --config flow-tool-kit.json --wanted` (or `--no-listing` when the account cannot be listed; `--kit site-blocks` for Site Blocks). With neither, it takes the account as not listed, so a missing listing never leads to a second copy. It finds the copies:

- **The link in `flow-tool-kit.json`** (`design_systems.forms.url`, `design_systems.site_blocks.url`): a copy even when the listing does not show it (renamed, or listed under another name).
- **The listing:** the person's artifacts, saved as a JSON list of `{"url", "title", "type", "updated_at"}`. A copy is titled exactly **FlowToolKit Forms** (or **FlowToolKit Site Blocks**) and is of the Design System type (a canvas of the Design type with that title is not one). When its `project/design-system.json` was read, its `namespace` confirms it: `FTK` for Forms, `SB` for Site Blocks.
- **Several copies:** the newest (by its updated time) is used and the others are named by link and kept. Offer to tidy them up; delete none without a yes that names each one.

It prints the action and the line to tell the person:

| Action | When | Then |
|---|---|---|
| `nothing` | The person did not ask to use the design system | Nothing to do: the canvas carries the plugin's files |
| `ask-link` | Asked for, no link, and the account cannot be listed | Ask for the link (the ftk-design-system skill's question); answer B is the only start to an install |
| `install` | Asked for, and the listing found none | A new artifact (below) |
| `check` | Asked for, and a copy exists | Run form-design's `scripts/check_copy.py` on that copy (the ftk-design-system skill, Is an installed copy current), then `decide` again with `--verdict` |
| `reuse` | The copy is current | Save its link and the kit_version the check printed |
| `update` | The copy is older, or its files could not all be read | Update it in place (below) |

## Install, or update in place

1. **Install only:** find the Design System type in the Artifact types listing and create one artifact from it with the title `FlowToolKit Forms` (or `FlowToolKit Site Blocks`) and no files. The create result carries the type's own instructions; follow them where this page is silent. An update skips this: it publishes into the copy `decide` named.
2. **Prepare the folder.**
   - Claude Code: `python3 <this skill>/scripts/ds_install.py prepare --kit ftk-forms --out <scratch folder> --surface code`.
   - Chat: the same with `--surface chat` and `--out` set to the system's own folder that the type's instructions name (an empty folder for that artifact).
   - Site Blocks: `--kit site-blocks --kits-dir <the sites-start folder> --forms-url <the person's FlowToolKit Forms link>`. Install Forms first: Site Blocks links to it.
   - **Update:** add `--update <the copy's link>`, and `--existing <file>` with the copy's own file list (one path per line) when it can be read, so the files the kit no longer has are removed.

   It copies the kit's files into `<out>/project/`, fills in the Forms link, stamps the index with this time, and writes `<out>/install-plan.json` with the `kit_version` to save (and, for an update, `artifact` and `remove`).
3. **Send the files** in the plan's `batches`, one call per batch, to the new artifact or, for an update, into the copy's own link: Claude Code with `root` set to `<out>` (up to 255 paths a call); chat with absolute paths, one `file_path` plus up to 15 more. An update's first call also removes the plan's `remove` paths. Pictures are sent as files at their paths like everything else, because the previews and the Site Blocks bundle load them by relative path.
4. **Send the index last**: `project/design-system.json` alone, in the final call.
5. **Save** the link and the version with `scripts/ftk_config.py set-design-system forms --url <link> --kit-version <the plan's kit_version>` (or `site_blocks`), and give the person the link: for an update, the same link as before. Read its `project/README.md` once to confirm it opens.

`ds_install.py status --config flow-tool-kit.json` prints, per kit, the version this plugin ships, whether the bundled files match their checksum, and the `kit_version` saved for the person's copy. A bundled kit reported damaged means the plugin install is incomplete: ask the person to update or reinstall the plugin.

Sizes: Forms is 140 files and about 6 MB (9 calls from chat, one from Claude Code); Site Blocks 227 files and about 9 MB, the Forms libraries and photos included (15 calls from chat, one from Claude Code). An update sends the same.

If the account has no Design System or Design type (some organizations turn them off), say so and continue: form-design can still write `plan.json` and `review.html`, and the canvas waits until the type is available.
