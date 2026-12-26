# The review canvas: create, upload, publish, check

## What start_site.py writes

It writes `_site/<slug>/site.json`: the site type (LWR or Aura, from the org or the person's answer: every page is drawn with that type's own stylesheet), palette, fonts, logo and photos from the brand kit (the images listed in `assets` for upload), the edition, the audiences per page, and the navigation. It prints what it took from where and what is still open, including the pages the org's platforms suggest.

## What a run writes

| File | What it is |
|---|---|
| `design/project/*.dc.html`, `design/project/canvas.json` | The artboards and the canvas layout |
| `design/project/sb-tokens.css`, `sb-site.js`, `sb-1280.js`, `sb-390.js` | The design system's tokens as CSS, the image map, and the two preview widths |
| `design/project/site.json`, `objects.json`, `pages/*.json` | The design itself, copied from the site folder on every draw and published with the artboards, so build-site-pages starts from the canvas link and rebuilds nothing by hand (`canvas_pages.py read`). Anyone the canvas is shared with can read them |
| `design/publish-batches.json` | The publish, in order, as `files` maps with `root` the `design/` folder, each within the per-call limit |
| `design/uploads.json`, `design/uploads/` | The images still to upload, staged in one folder so one call sends 25. Keep `uploads/` out of version control |
| `design/review.html` | The self-contained fallback page with every artboard |
| `design/heights.json` | The measured height of every artboard and section (Claude Code, with Playwright) |

Keep the whole `design/` folder in the project beside `site.json`, never in a temporary folder: the Artifact tool's `root` must sit inside the session's working folder, and anything a person reviews is a file in their project plus the canvas.

## How the canvas mounts the real components

Each page artboard loads the design system (`ds/sb/components/bundle.js` and its stylesheet, icons and illustrations) and mounts `<x-import component-from-global-scope="SB.Page">` > `SB.Section` > `SB.Column` > `SB.Block` (and `SB.Tabs`, `SB.RichContent`, `SB.HtmlEditor`, `SB.Repeater`, `SB.FormSlot`, `SB.Divider`), each one's props from `renderVals()` through `dc-props`. `sb-1280.js` and `sb-390.js` call `SB.previewAt(width)`, which settles the bundle's width media queries in JavaScript, so the phone artboard is a real 390px layout.

An LWR site loads `bundle-lwr.css` and an Aura site `bundle.css`, never both, and `sb-site.js` draws the LWR page structure for an LWR site. Three details the generator handles: no whitespace between nested `x-import` tags (a text child makes `SB.Page` throw); the canvas wraps each mounted component in a `display: contents` element, so `sb-site.js` hands `SB.Section` its Columns directly; and `SB.assetBase` is absolute.

## Create the canvas, once per site

1. Artifact tool `quickstart` with intent `design`, then publish with the Design type's `type_url`, a `title` (`site.json` `canvasTitle`) and `auto_open: "after_first_write"`, naming the person's **FlowToolKit Site Blocks** design system (the link in `flow-tool-kit.json`, when there is one; with none, the run's own files are the design system) so the type does not fall back to another system. Follow the type's own instructions that come back with the create result.
2. Write the canvas link into `site.json` as `canvasUrl` and give it to the person. The canvas is private to them until they share it.

## Upload the images, then publish

The canvas serves an image only as an upload to it (`/_blob/<id>`), never as a file copied from a design system: a package photo copied into the canvas draws as a broken image there even though a local check passes. So every image an artboard draws, the packaged photos and logo as much as the organization's own, is uploaded:

1. Read `design/uploads.json`. `files` lists each image with no `blob` in `site.json` yet (`name`, `source` the kit's or the organization's copy, `file` the staged copy, already 1 MB or smaller: the shared step [../../shared/lib/canvasimages.py](../../../shared/lib/canvasimages.py) shrinks a larger one, and leaves out a web address or an SVG over 1 MB with its own warning, issue 492); `file_paths` holds them in batches of 25.
2. Upload each batch with one Artifact call: `publish`, `url` the canvas, `asset: true`, `file_paths` the batch (the canvas declares the `assets` capability).
3. Record what came back and redraw:

   ```bash
   python3 -I scripts/build_site_review.py --site _site/<slug> --record-blobs '{"Background_Farmland_Aerial.jpg": "/_blob/<id>", ...}'
   ```

   Map each uploaded file (or its `name` in `uploads.json`) to its `/_blob/` url exactly as returned. `uploads.json` should now list nothing.
4. Publish the calls the run printed, in order, one after another: `url` the canvas, `root` and `files` as written (each call's `files` map is a batch of `design/publish-batches.json`). `canvas.json` is in the last call, so the canvas opens on a complete set.
   - **Claude Code (`--mode code`) with a Site Blocks link in `flow-tool-kit.json`:** the design system's bundle, stylesheet, libraries and `tokens.json` are copied server side from the person's own design system (`{"artifact": <link>, "path": ...}` entries), never its images. Up to 255 files a call, so usually one call.
   - **Chat (`--mode chat`), or Claude Code with no link:** the run writes those files from the Site Blocks kit the plugin ships (its `design-system/` folder) into `design/project/ds/sb/`, so a canvas never needs an installed design system, and `canvas.json` names no design system link. Chat cannot copy between artifacts, so each chat batch holds at most 16 files.

## Redraws send only what changed

A redraw prints only the files that changed since the last publish it was told went through: the design system files go once, and an unchanged artboard is never sent again. "Nothing changed" means no publish call. When every call of the last draw went through, add `--published all` to the next run (`--published 2` when only the first two did); nothing is recorded without it, so a failed publish is sent again in full:

```bash
python3 -I scripts/build_site_review.py --site _site/<slug> [--mode chat] --published all
```

A new canvas (a different `canvasUrl` in `site.json`), or one changed somewhere else and not pulled back, takes `--full`, which sends every file again. Each publish adds to the canvas, never replacing it. What the canvas holds is kept in `design/publish-state.json` and `design/publish-pending.json`, never published.

Later redraws reuse the blobs in `site.json`: only an image a page newly draws is listed, so only it uploads. A changed image is a new upload: remove its `blob` from `site.json` and rerun.

Before every later publish, read the canvas first (`read`, `project/canvas.json`): a comment pinned on it makes a new version, and a publish must build on that version.

## Check it

**In Claude Code**, two headless checks (Node and Playwright):

- `node scripts/site_review.cjs check _site/<slug>/design` draws each artboard of `review.html` alone in a window of its own width, so the phone artboard gets a real 390px viewport, and measures it.

  It fails, naming the artboard, the width, the section and the element, on: anything past the right or left edge; text cut off by a box that hides its overflow; cards more than one across on a phone (a Repeater, or a Cards, Pricing or Record Card grid); a heading, a button, a card's title, value or button, or a Repeater's empty message that was given and is not drawn; console errors, unknown components and broken images. "0 problem(s)" means every artboard passed all of them. It screenshots each one into `design/render/` and needs nothing from the canvas.
- After publishing, read the canvas's own runtime once (Artifact `read`, `path` `artifact-type/dc-runtime.js`), then `node scripts/site_review.cjs site _site/<slug>/design <dc-runtime.js> <screenshot folder>`.

  It plays every artboard at its frame size, serving uploads from `site.json` as the canvas serves `/_blob/` urls, and prints one line each: console errors, missing files, broken images, any image that is not an upload, unresolved components, clipped content, whether each section's height matches the measured render, and the edge, cut-off text and card measurements above. Every line must say `ok`.

Then open every screenshot and look. **In chat**, open the published canvas and look at every artboard at both widths, top to bottom. A canvas swapped while open can show a stale render; reload before judging. Look once, at the end of a round of changes (after its last publish), never after each publish in between.

## No Design type

Some organizations turn the Design and Design System types off. The run still writes `design/review.html`: the brand board, every page at the chosen width (a Desktop 1280 and Phone 390 switch at the top), the states, the Section jobs checklist and Content to collect, with React, the bundle, the styles, only the icons used and the images drawn inlined. Publish it as an ordinary artifact or hand it over as a file; the review then happens in comments on that artifact or in the conversation, and every change still goes into `page.json` first.

## What the generator refuses

It refuses, naming the section, a block key or value the package does not take, a 5.10 block in an older org, an unknown type, a column set that is not one to four adding to 12, a Repeater without its object and card or with a field or filter the org would refuse, and HTML Editor or Rich Content markup that runs code or loads another document. Exit 3 means only that the Site Blocks kit itself is missing (install the whole plugin, or pass `--kit`).

## What the generator draws

SKILL.md, step 2, item 3: `python3 -I scripts/build_site_review.py --site _site/<slug> [--mode chat]`. It draws a Brand artboard, each page at 1280 and beside it at 390, each `_design.states` entry, the page under each Form Slot that opens as a pop-up on load (`<page>-popup-<form>`, the pop-up drawn open over the whole page), a Section jobs artboard with the handoff checklist, and a Content to collect artboard; it writes `design/publish-batches.json`, `design/uploads.json` and `design/review.html`.

## Where it runs

**Is Design on?** On any Claude plan, the review canvas is a Design artifact, so the person needs Design turned on for their claude.ai account (in an organization, an admin may enable it) to see and comment on it. Check it then: a session with no Artifact tool, or whose tool lists no Design type, cannot publish the canvas, so say which of the two in one line, with where the canvas works (claude.ai chat, or Claude Code signed in to claude.ai), and never offer to publish it. With both, publish, and report a refusal in its own words before handing over the page.

Node and Playwright (`npx -y playwright@1.47.2 install chromium` once; on Claude Code on the web, allow the npm registry in the environment's network settings) run the measure and render checks; without them the generator estimates heights and says so.

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../../shared/standards/which-surface.md), Which surface this is).

| Runtime | What works |
|---|---|
| Claude Code, local or on the web | Everything: the generator, the headless measure of every artboard, the render checks, server-side copying of the design system into the canvas (`--mode code` with a Site Blocks link; with none, its files are written from the plugin's kit as in chat) |
| claude.ai chat (code execution on) | The generator with `--mode chat` (the design system's files are written from the kit the plugin ships in its `design-system/` folder and published 16 to a call), the uploads and the publish. No headless browser: look at the canvas yourself before saying it is done |
| No Design type (some organizations turn it off) | `design/review.html`, one self-contained page with the same components at both widths (about 6 MB with the photos). Publish it as an ordinary artifact or hand it over as a file. It passes a headless render in Claude Code; it has not yet been tried as a published artifact from chat, so say so |
