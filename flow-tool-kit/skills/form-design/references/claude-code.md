# Publishing the canvas from Claude Code

The Claude Code part of [drawing.md](drawing.md). A chat follows [chat.md](chat.md) instead; which one this is: [_shared/standards/asking.md](../_shared/standards/asking.md), Which surface this is.

## Claude Code (`--mode code`, the default)

1. Create the canvas from the **Design** artifact type, naming the person's **FlowToolKit Forms** design system (the link in `flow-tool-kit.json`) so the type does not fall back to another system. Follow the type's instructions that come back with the create result. Record the canvas link in the plan as `canvas_url` (later runs and the review use it) and give it to the person.
2. Upload the images in `uploads.json` (`file_paths`, 25 a call), record each url in `design/blobs.json`, run `draw_plan.py` again.
3. Run the render check and look at every screenshot (below).
4. Publish each batch of `publish-batches.json` in order, with `root` set to the `design/` folder. The five design system files are copied server side from the person's own design system (`{"artifact": <link>, "path": ...}`); `canvas.json` goes in the last batch so the canvas opens on a complete set.
5. Before every later publish, read the canvas first: a comment pinned on it makes a new version, and a publish must build on that version.

## The render check (Claude Code)

```bash
node scripts/check_render.cjs _forms/<slug>/design --write-heights
```

It renders `review.html` headless, screenshots every artboard into `design/render/`, and compares each board's real content height with its frame. A board whose content is taller than its frame fails (its button bar would be cut off); `--write-heights` records the measured heights in `design/measured-heights.json`, and the next `draw_plan.py` run uses them. Console errors and unknown components fail too. Open every screenshot and look at it: the check measures, it does not judge. Needs Node and Playwright's Chromium (`npx -y playwright@1.47.2 install chromium` once). On Claude Code on the web, allow the npm registry in the environment's network settings.
