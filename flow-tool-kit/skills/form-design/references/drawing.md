# Drawing the canvas

What the canvas shows, the checks, and the files a run writes.

**Contents**
- What the canvas shows
- Suggestions
- The design checks
- Images
- What a run writes
- With no Design type

## What the canvas shows

`draw_plan.py` draws every board from `plan.json`, with the plan's stored values: nothing is reworded at draw time.

- **A form's boards show the form as a visitor sees it, and nothing else.** Every page and state is drawn, hidden branches included, with empty inputs, the way the build writes it into Salesforce.
- **Notes for the builder** are on one board after them: the source, each rule in words ("Shows when “Pronouns” is “Other”"), each component's decision and shape, a library match, Flow Sections and custom LWCs, words no page shows, and a mark on each sensitive question, named by its question and never a field name. A sensitive question is built as asked.
- **For you to decide** holds only what the person has to act on: a suggestion, a difference left, a question.
- **A control the package cannot draw** is a red gap card.
- **Then** the confirmation and the closed message, the emails as they arrive, the field audit (yellow is verify, red is a gap), the stages overview and the review screen when the form has them, and the original form when there is one. The design notes open with every `changes_from_source` entry.
- **Values the run changes in the plan**, so the canvas and the build agree, are printed; a `keep` entry leaves one as it is.
- **Headings** are drawn as the form shows them. The built form saves only the styles asked for and takes the org's Form Style for the rest.
- **A page taller than 8000px** is split at section boundaries into numbered parts.
- **Notes and shapes a person added** on the canvas stay.

## Suggestions

A certification statement or a signature goes on only when the source has it or the person asked. An application that signs nowhere is asked once, in both looks: "Do you want to add a certification statement and signature?" The run writes it into the plan's `suggestions`.

| Status | On the canvas | In `pages` |
|---|---|---|
| `proposed` | The one question on the For you to decide board, and a closing ask the run prints | Never. It is not built, not counted, and not in the field audit |
| `approved` | Part of the form, drawn like any section | Its section, added in the same run as the status |
| `declined` | Nothing | Never |

- **Only the person approves or declines,** in a comment or their reply; silence is no answer. Write their answer as the status, with `--their-words "<what they wrote>"` beside the `--edits` (refused without), and in `decisions`. One nobody answered stops nothing: the build leaves it out and its question names it.
- **On a yes,** add its section with the same `--edits`: the signature last (Printed Name, Date and the signature pad), with the statement as one attestation in it, in their words. With the original look, also list each added question in `changes_from_source` with its `source_id` and `approved` true.

## The design checks

An **error** stops the run and nothing is drawn; a **warning** is printed and the run goes on. Each message says what to change in `plan.json`, and every error is listed in the same run. `--check` runs them without changing anything, for a plan someone else edited.

They cover the copy (the confirmation, page descriptions, subtitles, buttons, placeholders), everything the source asks against the plan (questions, rules, required flags, rows, signatures), each control and its options against the design system, where answers save, the reuse and shape answers, emails, payment and link parameters, card and bank details, and the contrast of every color on its background. A message about a board that differs from what the build writes (the parity check) is a fault in the drawing, not in the plan: report it.

Fix them in one run. `--edits` takes a JSON list from a file, or from the command's input with `-`, and applies all of it or nothing:

- An edit is `{"at": path, "set": value}`, `{"at": path, "append": value}` or `{"at": path, "remove": true}`. A move, a new question and a new page have a line of their own, which every draw prints under `CHANGES`.
- A path counts from 0 (the error's "page 1, section 5" is `pages[0].sections[4]`), names a list item by a key (`fields[source_id=q12]`), or starts at a question's source id (`field[q12].required`).

Some warnings need your judgement:

- **No confirmation email and no `no_email_reason`.** The draft goes on; build-template stops on it, and on a missing or stock confirmation message.
- **A confirmation or closed message that promises a next step** (a review, a call, a time): keep it only when the source or the org confirms it.
- **No catalog read, or fewer rules than the source:** say it with the draft.
- **A heading over a photo:** the scrim is measured as solid, so look at the drawn banner.

## Images

The canvas draws the logo and banner the form has, and each source screenshot. The run makes each picture 1 MB or smaller, and leaves out one it cannot, with a `warning: picture left out:` line. A picture is uploaded, then named only by the `/_blob/<id>` url the reply gives: never a file name, a web address or a `data:` url.

- **The `PICTURES:` lines** are the upload and copy calls, in order. The command the last line gives records the urls and redraws; until then a board draws the picture's place.
- **Read-back check:** after the last publish, read `project/canvas.json` and the `.dc.html` files into `design/readback/project/` and run `python3 ../../shared/lib/canvasimages.py check design/readback --blobs design/blobs.json`: PASS, or one `REFUSED:` line each.
- **A publish refuses an image:** tell the person which one is missing from the canvas.

## What a run writes

| File | What it is |
|---|---|
| `_forms/<slug>/plan.json` | Updated in place with the values the rules decide |
| `_forms/<slug>/field-audit.csv` | One row per field, for the admin |
| `design/project/` | The boards, the canvas layout and the design system files |
| `design/publish-batches.json` | The publish, in order: only files changed since the last confirmed one |
| `design/uploads.json`, `design/blobs.json` | Pictures still to upload, and each one's url |
| `design/review.html` | The fallback page |
| `design/render/` | The render check's screenshots (Claude Code) |

## With no Design type

Some organizations turn it off. `design/review.html` holds every board on one page with the same components. Publish it as an ordinary artifact or hand it over as a file. Publishing it from chat has not been tried yet: say so.
