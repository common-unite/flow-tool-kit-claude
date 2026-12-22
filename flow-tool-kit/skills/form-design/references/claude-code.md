# Publishing the canvas from Claude Code

The Claude Code part of [drawing.md](drawing.md). A chat follows [chat.md](chat.md) instead; which one this is: [../../shared/standards/asking.md](../../../shared/standards/asking.md), Which surface this is.

## Claude Code (`--mode code`, the default)

1. Create the canvas from the **Design** artifact type, naming the person's **FlowToolKit Forms** design system when `flow-tool-kit.json` links one, so the type does not fall back to another system. With no link, install none: the run writes the design system files into the canvas itself. Follow the type's instructions that come back with the create result. Record the canvas link in the plan as `canvas_url` (later runs and the review use it) and give it to the person.
2. After the canvas exists, make the `PICTURES:` calls the run printed, in order: `upload_asset` with every picture in `uploads.json` (each already 1 MB or smaller, 25 a call), then `copy_asset` for the brand kit's pictures (10 ids a call). Both take the artifact's slug (its UUID), never a claude.ai link: when the run had only a link, a `first get_artifact` line comes first, and its slug replaces the placeholder. Then run the command the last `PICTURES:` line gives, with the returned urls by name: it records them in `design/blobs.json` and redraws ([drawing.md](drawing.md), Images).
3. Run the render check and look at every screenshot (below).
4. Publish each batch of `publish-batches.json` in order, with `root` set to the `design/` folder. The five design system files are copied server side from the person's own design system when there is a link (`{"artifact": <link>, "path": ...}`), and are local files written from the plugin's kit when there is none; `canvas.json` goes in the last batch so the canvas opens on a complete set.
5. Before every later publish, read the canvas first: a comment pinned on it makes a new version, and a publish must build on that version.
6. After the last publish, the read-back check: `list_files` on the canvas, `read_file` with `paths` for `project/canvas.json` and every `.dc.html` it shows, saved under `design/readback/` at their canvas paths, then `python3 ../../shared/lib/canvasimages.py check design/readback --blobs design/blobs.json`. Anything but PASS is fixed and published again before the canvas is handed over.

## The render check (Claude Code)

```bash
node scripts/check_render.cjs _forms/<slug>/design --write-heights
```

It renders `review.html` headless, screenshots every artboard into `design/render/`, and compares each board's real content height with its frame. A board whose content is taller than its frame fails (its button bar would be cut off); `--write-heights` records the measured heights in `design/measured-heights.json`, and the next `draw_plan.py` run uses them. Console errors and unknown components fail too. Open every screenshot and look at it: the check measures, it does not judge. Needs Node and Playwright's Chromium (`npx -y playwright@1.47.2 install chromium` once). On Claude Code on the web, allow the npm registry in the environment's network settings.

## A title or a frame that stops a run

**When a run stops on a title or a frame, the person gets a choice, never the error.** Fix what the source settles and say it among the assumptions; ask the rest in one line each, in these words:

- **A block outside its box** ("fall outside the frame"): move its questions into the box, and say "Your form has *License number* inside the *Driving* box, so I put it back inside; it still shows only after Yes. If you meant it to stand on its own under the box, tell me and I'll leave it there." On that answer, or when the source prints it outside, write their reason in the section's `outside_frame`.
- **A number written twice**: take the badge off, and say "Your form prints *1* in a badge beside *Section 1: Driving*, so the title is *Section 1: Driving*. If you want both numbers, tell me." On that answer write their reason in `title_number`.
- **A number that may be a badge** ("may have its number twice"), when the source does not settle it: ask "Is the first *1* in *1 Section 1 Review* part of the title, or a badge beside it?" Part of the title: `title_number`, with their words. A badge: the title without it. A photo or a screenshot is never asked about: look, and list what it does not show as an unknown with the draft.
- **A parent's or guardian's own section under a box** is right as it is. Nothing is asked.
