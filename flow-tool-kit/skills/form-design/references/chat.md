# Designing in claude.ai chat: few steps, and a reply that opens with the answer

## Few steps

A chat reply stops after a limited number of steps ("This response ended early"), and a long form can use them all before the canvas is drawn. Every command, file read or publish sent on its own is one step, so:

1. **Read together, one page per command.** Open [before-drawing.md](before-drawing.md), [decisions.md](decisions.md), [_shared/standards/plan-format.md](../_shared/standards/plan-format.md), [_shared/standards/plan-components-emails.md](../_shared/standards/plan-components-emails.md), [_shared/standards/form-type-rules.md](../_shared/standards/form-type-rules.md) and the design system README in one step, each once and each with its own command: never two pages in one command, and never the file a cut output was kept in ([_shared/standards/asking.md](../_shared/standards/asking.md), Reading the plugin's pages in chat). [drawing.md](drawing.md) is for a step that fails: a run prints every error, every publish call and the reply's opening by itself.
2. **The source in one run:** `python3 scripts/source_brief.py _forms/<slug>/ir.json`. Nothing else is printed from `ir.json`, unless a script listed there looks like form logic.
3. **Write the whole `plan.json` in one step, then draw it:** `python3 scripts/draw_plan.py _forms/<slug>/plan.json --mode chat`. One command can do both. No `--check` first: the run checks before it draws.
4. **Every error in one command.** A run lists them all. Put every fix in one list, and the same command applies it, checks again and draws:

   ```bash
   python3 scripts/draw_plan.py _forms/<slug>/plan.json --mode chat --edits - <<'EDITS'
   [{"at": "pages[0].sections[1].Header_Subtitle__c", "remove": true},
    {"at": "field[tfa_12].required", "set": true},
    {"at": "dropped", "append": {"source_id": "tfa_99", "reason": "A spam timer, not a question"}}]
   EDITS
   ```

   Paths count from 0: the error's "page 1, section 5" is `pages[0].sections[4]`. `field[tfa_12]` is the question placed from that source id, wherever it is. An edit of `plan.json` was refused: [_shared/standards/asking.md](../_shared/standards/asking.md), A refused write to a local file.
5. **Publish the calls the run printed**, one after another. `publish-batches.json` never has to be opened. Every file is a local one the run wrote: copy none from another artifact, the person's installed design system included, even when the bytes are identical, because a copy asks the person for permission and the reply stops there. The files are the design system's install, so skip that step of the Design type's instructions and compare nothing with the installed copy.
6. **When the steps may run out, `plan.json` comes first.** Write it before anything else that takes steps. A reply that has to stop ends with what is done and the one next step: "The plan is written. Say continue and I'll draw the canvas."

## What the person sees

claude.ai shows a line written between two steps as the reply's heading, so a working note ("Now upload the banner photo to the canvas.") becomes the first thing the partner reads.

- **Write nothing between steps.** No "Now I'll", no "Next", no progress line, before, between or after the tool calls. When a step takes long, it still needs no line. A decision made on the way ("Details__c isn't drawn, so the intro moves into the page description") is a working note too, never a line of the reply: what it changed for their form is one of the assumptions under the draft, in plain words. The one exception is the line that says what was refused.
- **The reply starts with its own first sentence, the result:** "The <form> design is ready to review on its canvas." The run prints it for you.
- **Never name the workings** in anything the person reads, a command's or a file's own description included: no skill (the form design, migration, catalog and build skills have names the person never needs), no script, adapter, batch, gap list, plan key or plugin folder. Say what it means for them: "the questions I still need answered", "your form's questions".
- A step's description, when the tool asks for one, is plain too: "Drawing your form", "Publishing the canvas".
