# In chat, after the first canvas

The first canvas runs on ftk-start's first-canvas.md. This page is for everything after it. A chat reply has a limited number of steps ("This response ended early"), and every command, file read or publish sent on its own is one step: put several in one message.

**Contents**
- Change a drawn form
- A page for one case
- Publish
- The component library
- What the person sees
- The files stay in the canvas
- Restyle with the kit, in one pass
- A canvas link in a new chat
- A change to a form that is in the org

## Change a drawn form

Put every change in one list, on the command each draw prints under `CHANGES`, with the shape of each kind of change: new words, a part less, a move, a new question. It applies the list, checks the whole plan and draws. A refused list changes nothing: send it again with the fixes in it, or the file named after `CORRECTED:`.

- **`--published all`** when every call of the last draw went through (`--published 2` when only the first two did), so this draw sends only what changed since.
- **`--their-words "<what they wrote>"`** beside `--edits`, for a change the person asked for in a later message: it is drawn whatever reply went before, and its reply carries what is still owed. A control past the design system's limit is drawn from it only when those words have the question's full name and the control ("the grade as radio buttons"), or are a plain yes to the one offer in a reply they had; else it is offered.
- **An `--edits` that stops with a reply to send:** no reply of this design was READY yet. Send that reply, or run the command it prints when the person asked for the change.
- **Paths count from 0:** the error's "page 1, section 5" is `pages[0].sections[4]`. `field[tfa_12]` is the question placed from that source id. `python3 scripts/draw_plan.py _forms/<slug>/plan.json --list` prints each part with its path.
- **They want a field their org already has:** `--use-field "<question id>=<Field__c>"` in place of the edits puts the question on it. The draw prints the command for each field it could not match itself.
- **"Put these two on one row", in two boxes:** a row cannot cross two boxes. Say which box each is in and ask one plain A or B question, as the draw prints it (A: each stays beside that person's answers, your pick). Two people's questions stay apart.
- **The source is read once:** nothing opens the form's link again. What the read lacks is said as not captured, and the person adds it.
- An edit of `plan.json` was refused: [../../shared/standards/refused-commands.md](../../../shared/standards/refused-commands.md), A refused write to a local file.
- **When the steps may run out,** end with what is done and the one next step: "The plan is written. Say continue and I'll draw the canvas."

## A page for one case

Open one only when its case comes up.

| The case | Its page |
|---|---|
| A run that stops on a title or a frame: the person gets a choice, never the error | [titles-and-frames.md](titles-and-frames.md) |
| A canvas that opens too small to see | [canvas-too-small.md](canvas-too-small.md) |
| "Why is this not on my form?", or a `DIFFERENCE` line you cannot settle | [correcting.md](correcting.md) |
| Their answer about a certification statement or a signature | [drawing.md](drawing.md), Suggestions |
| Comments pinned on the canvas | [../SKILL.md](../SKILL.md), During the review |
| A change that needs a decision: a shape, where an answer saves, reuse | [decisions.md](decisions.md) |
| "Build it" | build-template's `SKILL.md`, before anything else |

## Publish

Make the calls the run printed, in order. `publish-batches.json` never has to be opened, and "Nothing changed" means no call.

- **Local files only.** Copy none from another artifact, the person's installed design system included, even when the bytes are identical, because a copy asks the person for permission and the reply stops there. The files are the design system's install, so skip that step of the Design type's instructions.
- **A new canvas,** or one changed somewhere else, takes `--full`.
- **Pictures:** make the `PICTURES:` calls, then the command the last line gives. On a first draw they come before any publish call; on a later one, after. Then run the read-back check it prints.

## The component library

Checked once "All sections drawn", from what the spec run printed. **The org is never read for a design**: its library has the fields, their choices, the form names and who can open what.

- **It was read:** say which component each section could reuse, with its score, and which fields already existed, in plain words from the run's `LIBRARY:` lines. A component you recommend (80% or more) is reused at the build unless they say to build it new; a weaker one is built new unless they name it.
- **None, for an org that is known:** its one offer, in a reply that asks nothing else. The org is read only after a yes. **No org known yet:** nothing is said about a library until one is named.
- **What the source or the library can answer is never asked.** A choice a field lacks is said as a statement in the build list.
- **Once the org is read and no kit was chosen,** offer the org's look, never apply it unasked. On a yes, `catalog.py look <catalog.json> --plan _forms/<slug>/plan.json --edits` (org-catalog) prints it as edits for the next draw.

The reuse answers, `intake.catalog` and the rest go in one `--edits` list.

## What the person sees

claude.ai shows a line written between two steps as the reply's heading, so a working note becomes the first thing the person reads.

- **Write nothing between steps.** No progress line and no decision made on the way ("Description__c shows only on the stages overview, so the intro goes into Details__c"): what it changed for their form is one of the assumptions, in plain words. The one exception is the line that says what was refused.
- **No note to yourself, before the first step either** ("Same fix as before").
- **The reply says the run's lines, as printed** ([../../shared/standards/asking.md](../../../shared/standards/asking.md), The reply says the run's lines). A draw prints the finished reply: the result, the canvas link under it, at most five points, how many more are on the board, and how to go on. Run the check it prints (`reply_check.py`) on your reply: it says READY, or prints the reply whole with the lines you left out put in, which you check too. Send it once it is READY, and write no list of your own in its place.
- **Say a change you made** only once the run has applied it.
- **Differences from your original are the run's own too.** While a `Round` line says so, every `DIFFERENCE` line is fixed first, in this same turn, one `--edits` command a round. What is left goes under "Differences from your original", in plain words, never left out, and none is added from memory.
- **Never name the workings**: no skill, script, batch, plan key or folder. Say what it means for them ("your form's questions"). A step's description is plain too: "Drawing your form".
- **Name only what this form uses.** The org's other forms, components and fields are not listed to the person.

## The files stay in the canvas

A chat's working folder is emptied between chats, so the run keeps the plan and this org's settings inside the canvas (`project/plan.json`, or one `project/plan-<slug>.json` for each form, and `project/ftk-settings.json`). The next chat starts from the canvas link alone.

- **The reply names no file.** Write files to the outputs only when the person asks for them.
- **After a build writes the form's Ids into the plan**, put it back in the canvas before the reply, or the next chat builds a second form: `python3 scripts/canvas_state.py write _forms/<slug>/plan.json` (with `--published all` when every call of the last draw went through), then the one publish call it prints.

## Restyle with the kit, in one pass

When a brand kit arrives after the form was drawn, or a pick in it changes, the canvas is restyled once, with nothing asked on the way:

1. **Read the kit with its pictures:** `kit_artifact.py read <file> --images <folder>` in the brand-kit skill's folder.
2. **Take every key it gives:** `brandkit.py plan-style _brand/<slug>/brand-kit.json --plan-dir _forms/<slug> --from-kit <the kit's link> --index <its project/design-system.json>`. Put all of them in one `--edits` list, with `intake.brand`'s `answer` and `yes`.
3. **Draw once** and publish to the same canvas. The run stops when the kit has a logo or a banner and the plan shows none: read the pictures and run plan-style again.

## A canvas link in a new chat

The person pastes a canvas link, or names a canvas or a form, and asks for a redraw or the build. **Named without a link, it is found among this account's canvases by the form's name, never in the org.**

**When the form is in the org already, step 2 says so and prints one command, `changeform.py` with this canvas's files in it. That is the whole change:** one question, one yes, the form, then this same canvas. Nothing is drawn with `draw_plan.py` and nothing is written before it.

1. **Read its `project/ftk-settings.json` and `project/plan.json` by their paths, in one step**, and save each exactly as it came into `_canvas/`, one file for each read. A canvas of several forms has no `project/plan.json`: the run names the files to read.
2. **`python3 scripts/canvas_state.py read _canvas`** checks them and writes `_forms/<slug>/plan.json` and `flow-tool-kit.json`:
   - Exit 1: a file was not saved as it came; read it again by its path.
   - Exit 2: a canvas drawn before it kept its plan. Say so, and offer to draw the form again from what the canvas shows or from the original.
   - Exit 3: read the files it names, save them, and run it again.
   - Exit 4: a plan the person attached differs from the canvas's. Ask which to keep (the canvas's: run it again with `--use-canvas`).
3. **A `flow-tool-kit.json` the person attached** or their claude.ai Project holds is merged, the newer answers winning. Tell them when the run printed that it chose. The connector is never in the canvas: with more than one on, ask which.
4. **Open the reply with the line it prints,** with the plugin's version line under it when this is the conversation's first reply. Then do what was asked, by the step it prints: for a form that is not built yet, `draw_plan.py` on the restored plan, which publishes to the same canvas.

**Before the first edit,** read [chat-rules.md](chat-rules.md).

## A change to a form that is in the org

**A change to a form that is in the org already goes one way, however small** (one label, a required switch, a button's words), by `changeform.py`: two commands to its question, with no read of the org before them, and after the yes the form, then its canvas. With the canvas's files read in this chat, run the command `canvas_state.py read` printed. With none, list the account's artifacts once, read the two files of each design canvas of that name (`project/ftk-settings.json`, `project/plan.json`) in one message, then:

```bash
python3 ../build-template/scripts/changeform.py --form "<the form's name, in their words>" --edits - <<'EDITS'
canvas <its link>
settings <the file the app saved it in, or the answer as it came>
plan <the same>
edit {"question": "<its label>", "label": "<new words>"}
EDITS
```

(build-template's scripts folder: `python3 ../../shared/lib/siblings.py build-template`.)

- **Edit lines name what the person asked for and nothing else:** what differs on the live form it lists by itself. A new question is `{"section": "<title>", "add": {"label": "<its words>", "type": "date", "after": "<a label>"}}`: the command finds its field, its control and its row.
- **A move** is `{"question": "<its label>", "after": "<the question it goes right after>"}`, with `"after": null` for first in its section.
- **With no edit line,** or one that fits nothing, it prints the form with each part's address.
- **It prints every read at once, with the second command**, which takes the answers and prints the question. Each read runs once, however long its answer. Files of the library it asks for are read from that artifact, by their paths.
- **A form this chat has already** needs no canvas lines.
- **What it prints for the person is given whole, line by line**, and the reply says what changed first.
- **The canvas follows in the same turn as the change**, with the calls it prints: never ask whether to update it, and publish nothing before the change is in the org unless they ask to see it.
- **A part they do not want**, or a repair the question lists that they leave for now: `changeform.py <plan> --without "<its name>"` asks again without it. Never by sending one of the requests alone.
- **Never update the Form Template, a page or a section with a call of your own.** When a check refuses the value, say in one line what it takes and ask which; never write the value past the check.
- **"Leave that for now", of a placeholder or a suggestion, is a full answer:** never ask about it again in this chat.
