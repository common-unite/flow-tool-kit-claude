# Confirming the kit

Step 3 is one command run three times: the draft, the answer to whose it is, and the save. Each run prints the next command, with the draft's id in it: run it as printed.

## The summary

The first run saves nothing. It prints the draft, the question and the command for each answer. **For a kit that exists it lists only what changes:** show those lines and nothing else of the kit. For a new kit it lists everything the save writes, in groups: show every line, with the notes (a color darkened to 4.5:1, a font no link loads, people in a photo).

- **The id is made from every value the save writes.** When anything changed since the draft, the id is refused and the draft is printed again: show it again and ask again.
- **A value changed on the kit's page** is what the draft starts from: it stays, unless the draft lists a change of it.
- **What no script can see** is whether you showed the draft or the picker. Never run the next command before the person answered.
- **A name the person typed or kept in the picker is their answer.** Use it as read back, even when the site uses another.
- **A name nobody knows** is asked for. A placeholder ("Our Organization", or `"placeholder": true` in the picks) stops the save, and the two commands that set the real name are printed.
- **A web font shows only where the page loads it.** On an Experience Cloud site the font link goes in the site's head markup; in Lightning pages the stack's fallback (Arial or Georgia) shows. Say so when the kit has one.

## First: whose it is

Ask once, in the same reply as the draft, on an update too, and end the turn:

> These picks: global for the organization, or just this form?
> A. Global: the <Organization> brand design system, its brand kit for every form (recommended when it has none yet)
> B. Just this form: kept as "<Organization> <Form or program> design"

- **A** is `--whose=organization`.
- **B** is `--whose=form` with `--design="<Form or program>"`, its name in place. The design has its own folder, title and design system: the organization's brand kit stays as it is.

## Then, with an org connected: where it goes

The second run prints this question. Ask it in the next reply, on its own: whether to keep the kit and where the brand goes in the org.

> Keep this as your brand kit in Claude (private to you), and use it where?
> A. This form only (recommended): its pictures go into the org's Asset Library, and no other form changes.
> B. Org-wide: the same, and it becomes your org's default style: every form with no style of its own changes, now and later, like one made by hand in Form Builder. A form I build keeps its own colors, fonts and corners, from a kit or from your original, unless you said org-wide for its build. The default logo is the exception: it shows on every form that has no logo of its own, the ones I build too.
> C. Keep the kit only: nothing goes into the org.
> D. Change something first.

Then Other and Additional information.

| The answer | `confirm` again, as printed | Publish (step 5) | Pictures into the org (step 6) |
|---|---|---|---|
| A, or a yes that names none of them | `--where=this-form` | yes | without `--org-wide` |
| B | `--where=org-wide` | yes | with `--org-wide` |
| C | `--where=claude` | yes | not |
| D | change the picks (`brandkit.py picks`, `--set`), show the draft again | not yet | not yet |

Someone who picks org-wide to have the brand on the next form built here is told that the kit does that, not the org-wide answer: a later design finds the kit in this Claude account and asks whether to use it.

## With no org connected

With no org connected, or none recorded in `flow-tool-kit.json`, the second question is not asked: there is nothing in it to choose.

- After "done" in the picker, one reply shows the draft and asks only what the picker cannot answer: whose it is.
- That answer is the yes to the values they were shown: run the second command, then the one it prints for no org (`--where=claude`), and publish (step 5).
- Say in one line: "Kept as your <Organization> brand kit in Claude, private to you. Its pictures go into an org when one is connected, and I'll ask then where the brand goes. Tell me if you want anything changed."
- Ask the second question, and run step 6, when an org is first connected for this kit.

## The options of confirm

| Option | Use |
|---|---|
| `--picker=<link>` | The published picker's link, given once, after the person had it |
| `--as-found` | In place of the picker, only when the person said to use the pictures as found |
| `--whose=organization` or `--whose=form` | Their answer to whose it is |
| `--design=<name>` | With `--whose=form`: the form's or program's name |
| `--where=this-form`, `org-wide` or `claude` | Their answer to where it goes |
| `--draft=<id>` | The id in the printed command, never one you write |
| `--confirmed` | The save, only on their yes to that draft |
| `--previous=<file>` | The saved kit; left out, the one the picker was made with |

A refusal saves nothing, says what is missing and prints the command to run next. After `--confirmed` it prints the commands of steps 4 and 5.
