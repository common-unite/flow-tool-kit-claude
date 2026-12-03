# A canvas that opens too small to see

Every run prints the canvas's size and the zoom a view of 700 by 800px (about chat's side panel) opens it at, with the boards or notes that set its four edges: "the canvas is 9620 by 14300px, so a view of 700 by 800px opens it at about 5.6%". A canvas of one or two forms opens between about 5 and 15%; under 2% is a canvas nobody can see.

When the person says the canvas opened at 1% or shows a speck, read its own `project/canvas.json` back from the canvas (the publish tool's read of that file), save it exactly as it came, and run:

```bash
python3 scripts/check_canvas.py <the saved canvas.json>
```

It names each board or note out of place (exit 1): move or delete it (a note a person put there is theirs, so ask first), or draw again. It says "The places are not the cause" (exit 0) when everything is within the size it prints: then the viewer opened it zoomed out. Tell the person to zoom to fit in the canvas view, and report it with the script's output. It reads the published copy, so it also sees anything put on the canvas after the drawing.
