# Emails from claude.ai chat

`chatemail.py start` takes the request's words and prints the reads, `all` the draft and one question that names every change, `go` takes the yes and gives the prepared requests. **Everything they take is here: do not read the scripts, `--help` or the design's files.** Never write an email or its access yourself.

**The switch** is the `Email templates` row of [the connector page](../../../shared/standards/org-connector.md), read by the script. While it says `not yet`, none of the below runs: say so, hand over `build.json` and the template files, stop.

## 1. Before the first command

Steps 1 and 2 of [SKILL.md](../SKILL.md): read the canvas, and save each exactly as it came into `_canvas/`, one file for each read; the brand kit; the ids for `--skills`. Two canvases: `_canvas/1/`, `_canvas/2/`. A canvas of several forms has no `plan.json`: every `plan-<slug>.json` its `ftk-settings.json` lists. The brand kit: [brand-kit.md](../../../shared/standards/brand-kit.md).

## 2. The reads: the first command, from their words

```bash
# a confirmation, and a staff notice with every answer
python3 scripts/chatemail.py start --form "<the form's name>" --emails confirmation,staff --show "confirmation:<an answer they want in it>" --show staff:all --staff-to <address> --brand brand-kit.json --skills record=<sor_id>,access=<sor_id> --connector "<name>"
# a staff notice with answers they listed, and a line
python3 scripts/chatemail.py start --form "<the form's name>" --emails staff --show "staff:<an answer they want in it>" --add "staff:<the line, word for word>" --staff-to <address> --brand brand-kit.json --skills record=<sor_id>,access=<sor_id> --connector "<name>"
# one change to an email the form has (part 5)
python3 scripts/chatemail.py start --form "<the form's name>" --emails confirmation --change "confirmation:<the words now>=><the new words>" --brand brand-kit.json --skills record=<sor_id>,access=<sor_id> --connector "<name>"
# emails already written in a plan (emails-format.md): no --show
python3 scripts/chatemail.py start _forms/<slug>/plan.json --brand brand-kit.json --skills record=<sor_id>,access=<sor_id> --connector "<name>"
```

Leave out what they did not say. One `--show` for each answer, **in their own words** ("the child's name"): the script finds the question, and lists its choices one on each line (`--choices-as list`: commas; `--choices "<question>"`: the same as `--show`; `--no-list-field`: no new field).

**`confirmation:` or `staff:` before one keeps it to that email**; one with neither is in both. What is listed for staff is all it shows; with none, the contact answers. A [blank] in their line stays in it: the question asks for it. `--body` and `--add` once for each paragraph or line. **The order typed is the order in the email**, a `--show` between two `--body` too.

- **Type no color, font, name or plan**, and no words they did not give.
- **Never stop to ask who gets the staff notice**: without `--staff-to` the question proposes the form's own address.
- **`--emails` takes `resume` and `saved` too:** one email for the organization. A resume email shows no answers. `--use-resume` names it on the form, only when they said so. **An email the form names already is live once it is made:** a resume email always, a confirmation when its sending is on.
- **They ask for a change to an email the form has:** the one it names now, whatever the design calls it. Only what they ask for changes in it. `--redraw`: all of it drawn again, only when they ask.
- **Several forms of one name:** the newest, and the question says so. They mean another: `--form-id`. Never ask for a rename.

## 3. The draft and its question: one command, with every answer

Send every read it printed in one message, each once, and save each answer whole, as it came back, under its key in `answers.json`. Then the command `next` prints:

```bash
python3 scripts/chatemail.py all --out email.json --rows answers.json
```

It keeps the first command's answers: **type only what is new.** It prints `ask`, with each changed line and the proof that nothing else does (compare nothing yourself); or `reads` once more (the definitions of the org's own flows, a field's formula: they need the first answers), until it prints no `reads`; make no read it did not print, never a list of every field. `to_fix`: put it right in the command it prints. `look_at` (no canvas): take from that answer what it says. `ask_them`: ask it and end the turn. They changed the org: `--fresh`.

**The reply:** `say_first`, as printed, opens it. Then `preview.html` with each subject: no picture of it. Then `say_with_the_preview`. Last `ask`, word for word, last in the same reply, and the only question. It names the org, every template with its form and subject, the new field, the permission set **and who gets it**, each blank, and whether real people then get the new email. Then the turn ends.

## 4. On their answer

```bash
python3 scripts/chatemail.py go email.json --question <id> --words "<their whole message>"       # the yes, and the first group
python3 scripts/chatemail.py go email.json --answers answers.json                               # what came back; the next group
```

It prints `send`: all of it in one message, as parallel calls. Headless 360: a read is `dispatch_readonly` with `url` = `path`, `method` GET, `queryParams` = `params`; a change is `dispatch` with `url` = `path`, `method`, `body` and `skillId`, a field's `params` as `queryParams`; both with `userType` `builder` (another connector: the table at the top of build-template's `references/chat-build.md`).

**Every request is whole.** Only when it prints `find` or `first`: that `discover` and its `describe`, once, and the sor_id as `"skills": {"record": "<sor_id>"}` beside the answers. Save each whole answer under its step, in one file. Their words are never cut or restated. **Every answer goes to `go`, whole.** Only a plain yes writes.

A yes with a change in it, one the question offered too ("yes, and greet them by name"), is a new ask: `all` with it (part 5), then its question. Other words for yes: say `tell_them`, the one line it prints, or `ask`, whole, when the draft changed since. A no drops the changes it declined: what they ask for with it goes in `all` alone.

- **Done** is `passed`: every value read back by Id and equal. The reply is `say_with_it`, every line in its order, nothing before the first, a **Left out:** line marked as it is, then each `hand_over`: the staff notification's flow, which chat cannot make. Attach the ZIP, with its commands and `say` lines.
- **A stop** prints `tell_them`: say it word for word, and do its `next`.
- **A real difference** prints one more question, with the request that puts it right in a file of its own: ask it, and on its yes `go` with that file. `still_differs`: say each line.

## 5. What they can ask of an email

`python3 scripts/chatemail.py all --out email.json` and the option, a draft too. Words as the email has them. **None of these needs `--redraw`.**

| They ask | Option |
|---|---|
| Other words; nothing after `=>`: that sentence, paragraph or item goes, one just added too | `--change "<the words now>=><the new words>"` |
| A new subject, heading, whole text | `--subject`, `--heading`, `--body` |
| Greet by name | `--person "<First name>"`; a copy: `--heading "Hello, {{<field>}}"` |
| Words made a link; where one leads | `--link "<the words>=><web address, email or number>"`; off: `=>off` |
| Bold, or not | `--bold "<the words>"`, `--plain "<the words>"` |
| One more sentence, right after that one | `--after "<a sentence there>=><the new one>"` |
| One more paragraph or list item | `--below "<words of the one above>=><the new one>"` |
| Another order | `--move "<words of it>=><words of the one above>"`; nothing after `=>`: first |
| An answer; who to write to; a blank filled | `--show "<the question>"`; `--contact "<who>"`; `--fill "[<blank>]=<words>"` |
| The kit's logo or banner; a picture out | `--picture logo`; `--no-picture "<what it shows>"` |
| Anything else (sender, colors, a file, another picture, the day) | `--also "<what they ask>"`: what to tell them |

An address or a number in new words is a link by itself. One template, or the form's fields, alone: [from-chat-parts.md](from-chat-parts.md).

## What it keeps to

- **The kind of template a deploy makes**: a Lightning template (`UiType` SFX, `TemplateType` custom, `TemplateStyle` none) on Form Submission, in Public Email Templates.
- **Never a second one.** This form's own email is changed in place, and its flow's file names that very template: edit no file. One that another form names or another flow sends, or whose description this skill did not write (made by hand), is never changed: the change goes in a copy under the next free name, and the question says why.
- **The right names.** A merged field is read in the org and written the way the org stores it, its namespace too. One it lacks stops it.
- **Two lines on its limits**, in the question and again with the result. Not checked from chat: the Default Workflow User and Deliverability ("Check them in Setup, or in Claude Code"). Not shown from chat: the answers filled into the email.
- **Only the four fields that name a template** (`Email_Template_Name_Confirmation__c`, `_Saved__c`, `_Resume_Form__c`, `_Start_Form__c`) are written on the Form Template. Anything else in the build's settings is refused.
- **Never from chat:** what turns sending on or decides who gets it (Send switches, Recipients, Attach PDF); a test email or a test submission, whoever asks and whatever address they give; deleting a template, or changing one that is not this form's own; a staff notification's flow (the `hand_over`) and the answers PDF's running user (hand over the file and the steps).
- **Another chat's** requests file is refused ("cannot verify this file").
- **A refusal is a stop:** say what is in the org and what is missing.
