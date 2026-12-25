# Publishing the canvas from Claude Code

1. **Create the canvas** from the **Design** artifact type, naming the person's **FlowToolKit Forms** design system when `flow-tool-kit.json` links one, so the type does not fall back to another. With no link, install none: the run writes the files into the canvas. Record the canvas link in the plan as `canvas_url` and give it to the person.
2. **Make the `PICTURES:` calls** the run printed, in order: `upload_asset` with every picture in `uploads.json` (25 a call), then `copy_asset` for the brand kit's pictures (10 ids a call). Both take the artifact's slug (its UUID), never a claude.ai link: a `first get_artifact` line gives it when the run had only the link. Then run the command the last `PICTURES:` line gives, with the returned urls by name.
3. **Run the render check** (below) and look at every screenshot. Fix what you see before publishing.
4. **Publish each batch** of `publish-batches.json` in order, with `root` set to the `design/` folder. `canvas.json` goes in the last batch, so the canvas opens on a complete set.
5. **Before every later publish, read the canvas first**: a comment pinned on it makes a new version, and a publish must build on that version.
6. **After the last publish, read it back**: `list_files` on the canvas, `read_file` with `paths` for `project/canvas.json` and every `.dc.html` it shows, saved under `design/readback/` at their canvas paths, then `python3 ../../shared/lib/canvasimages.py check design/readback --blobs design/blobs.json`. Fix and publish again until it says PASS.

## The render check

```bash
node scripts/check_render.cjs _forms/<slug>/design --write-heights
```

It screenshots every board into `design/render/`. It fails on a board whose content is taller than its frame, a console error and an unknown component. `--write-heights` records the real heights, and the next `draw_plan.py` run uses them. The check measures and does not judge, so open every screenshot.

It needs Node and Playwright's Chromium (`npx -y playwright@1.47.2 install chromium` once). On Claude Code on the web, allow the npm registry in the environment's network settings.
