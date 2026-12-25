# The original look adds nothing, and the check that corrects itself

Read this when a draw prints a `DIFFERENCE` line, when the person asks why something on the canvas is not on their form, or before adding anything to a form that keeps its original's look.

## One rule, two sources of truth

| Who decides | What |
|---|---|
| **The source form** | The content: every question, statement, section, title, number, label and choice, whether a question is required, the order, and the section each question sits in |
| **The design system** (FlowToolKit Forms: its README and each component's page) | Which component asks a question and how a section, a page and the banner are drawn |

With the original look the run invents no content, drops none, rewords none and moves no question out of its section, on the first draw or any later one. Where the design system defines the component, it wins over copying the source's drawing, and that is said once in the reply as how Flow Tool Kit asks that item, never listed as a difference:

| The source has | The form has | The design system's page |
|---|---|---|
| Street, city, state and ZIP lines | The Address component with its row and parts, and Country only when the source asks it, inside the source's own section, with the source's own label on the street line and no heading of its own | Address: "Always draw an address with this component" |
| A line to agree to | The consent card, with the statement's exact words | Checkbox: "Consent and authorization belong in `attestation`" |
| A signature line | The signature section: Printed Name, Date and the signature pad, in that order, the pad required; a parent or guardian who co-signs signs in a section of their own, shown by the source's age rule | SignaturePad: "if a design needs a printed name or signing date, add them as their own TextInput and DateInput fields beside the pad"; form-always-rules.md, Signatures |
| Sections | The design system's frame, header style and icon; the title is the source's words, with a number only when the source prints one; no subtitle the source lacks; no section the source lacks | Section, House default for form conversions |
| Pages | The banner and page headings the form-type rules pick; a page the source does not name is called "Page 1", and such a name is never drawn as a heading | README, Form-type rules; PageHeader |

Three things an online form cannot do the source's way are recognised the same way: Month, Day and Year lists are one date; the check boxes of one question are one question that still shows a box for each choice, under the words the boxes share on the source or no label; a page with no name takes its number.

## What the person can add by name

Nothing else is added unless the person asks for it. The spec's head takes it as `add:`, one or more of these, and the check then reports it as a note, never corrects it back:

| `add:` | Adds |
|---|---|
| `section_numbers` | Numbered sections |
| `page_headers` | A heading at the top of each page the source does not name |

A single question added on the person's word is recorded in `changes_from_source` with `"approved": true`; any other difference they want, with `"difference": "<the line's code>"`. A label the person rewords carries `label_change`, a required mark `required_change`.

## A question moved, or two on one row

One `--edits` list, no script: a question goes elsewhere by its own `{"at": "<path>", "remove": true}` and one `{"at": "pages[0].sections[1].fields", "set": [...]}` with that section's questions in their new order, each whole as the plan has it (`--list` prints each path). Two share a row when they stand next to each other in one section and their `widths` (`[desktop, tablet, phone]` of 12) add up to 12, such as `[6, 6, 12]` each. One section saves on one object: a question that joins a section of another object takes that object's `object`, `field` and `placement`, and the reply says so.

## The check, and the loop

Every draw that ends a form compares the plan with the source as it was read: each question's presence, words, kind of answer, order, required mark, choices and section; each page and section's title, number, order and count; the show rules; save and resume, repeating blocks and uploads. No part of the form is exempt.

1. **Before the first canvas** the run corrects what a script can decide (a label, a required mark, a choice list, a number beside a title, a subtitle, a label that repeats its section's heading). Nothing to do: it prints one `corrected to match your original` line.
2. **After the draw** it prints the lines that are left and one of three verdicts:
   - **`Round n: ... Correct them now`**: in this same turn, with no reply first, put every fix in one `--edits` list on the command the draw printed (`draw_plan.py <plan> --mode chat --published all --edits -`). It applies them, redraws only the boards that changed and checks again. Go on round after round while the line says so: there is no round to save.
   - **`Stop correcting`**: a round fixed nothing, or six rounds went by. What is left is the person's to decide.
   - No line: nothing is left.
3. **A fix follows the source,** never the check: put the question back in its section, write the source's words, take out what the source does not ask. Record a difference as wanted only when the person said so in this conversation.

`source-check.json` beside the plan holds the last check for a tool to read: each finding with its fix as edits, the known changes, what was corrected, the rounds and the two times.

## What the reply says

- **"Corrected to match your original"**: each correction the run printed, in plain words, one line each.
- **How Flow Tool Kit asks it**: each recognised line the run printed (the Address component, the consent card, the signature pad, one date, one question for its boxes), once each, with the assumptions.
- **"Differences from your original"**: only what is left after the loop stopped, each in plain words, and they are the reply's one question.
- **The run report** is the run's own line: the finished canvas's time after the first, the rounds and the count corrected. Say no other figure.
- **One ask.** The run prints the reply's one ask and, for anything else it could have asked, a statement to say instead. Ask nothing more, and say the next step as a statement.

The canvas shows the same: the board "For you to decide" beside the pages holds only what the person has to act on (a difference left, a suggestion to approve or decline, a question), in large type, and never a plan key or a setting's name; under it are the lists the reply only counts.

A line they confirm or correct leaves the board for good with the next draw: `--answered <key>`, alone or beside `--edits`, with the key the draw prints (`draw_plan.py <plan> --list` has every line's). A question about words in brackets leaves when its answer is written over them, and in no other way.
