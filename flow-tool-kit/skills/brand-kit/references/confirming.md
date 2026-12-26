# Confirming the kit

Step 3 is one command, `brandkit.py confirm`, run again with each answer. Each run prints the next command with everything in it: run it as printed.

| The kit | Its turns |
|---|---|
| New | Whose it is, then the draft and its yes |
| Saved before | The draft and its yes. The saved kit says whose it is: never ask it again |

## The draft

It prints the values, one question and the command for the reply. **For a kit that exists it lists only what changes:** show those lines and nothing else of the kit. For a new kit it lists everything the save writes, in groups: show every line, with the notes (a color darkened to 4.5:1, a font no link loads, people in a photo).

- **A value changed on the kit's page** is what the draft starts from: it stays, unless the draft lists a change of it.
- **A name the person typed or kept in the picker is their answer.** Use it as read back, even when the site uses another.
- **A name nobody knows** is asked for. A placeholder ("Our Organization", or `"placeholder": true` in the picks) stops the save, and the two commands that set the real name are printed.
- **A web font shows only where the page loads it.** On an Experience Cloud site the font link goes in the site's head markup; in Lightning pages the stack's fallback (Arial or Georgia) shows. Say so when the kit has one.

**A saved kit's file that nobody can vouch for** (an older version of the plugin made it, someone wrote it by hand, or it was changed outside its page) gets a draft that lists the whole kit, with the reason. Show every line. After that yes and its publish, later changes list only themselves.

## First: whose it is

Only for a new kit, after the picker, on its own and never folded into another question. The person already said it: ask nothing and run that answer's command.

> These picks: global for the organization, or just this form?
> A. Global: the <Organization> brand design system, its brand kit for every form (recommended when it has none yet)
> B. Just this form: kept as "<Organization> <Form or program> design"

- **A** is `--whose=organization`.
- **B** is `--whose=form` with `--design="<Form or program>"`, its name in place. The design has its own folder, title and design system: the organization's brand kit stays as it is.
- **The answer saves nothing.** It prints the draft, and the yes to that draft saves.
- **From a saved kit, a design for one form** that the person asked for: run `confirm` with B's two options at once.

## Then: the draft and its yes

Shown in the same reply as the draft, for a new kit and for an update, and it ends the turn:

> Shall I save this as the design system "<Title>" in your Claude account?

The run adds how to reply. **The person's reply goes back word for word** in `--their-words`, whatever it says:

| Their reply | What `confirm` does |
|---|---|
| A plain yes ("yes", "ok, go ahead") | Saves, and prints steps 4 and 5 |
| A plain no | Saves nothing and drops the draft with its picks |
| A no to one change of several ("no, leave the buttons alone") | Saves nothing. Only the change it names is dropped, by the command the run prints (`brandkit.py picks` with `--drop=<key>`), and what is left is a new draft with its own question in the same reply |
| Anything else ("yes, and make the font bigger") | Saves nothing. What it asks for goes into the picks, and a new draft gets its own yes |
| No reply given, `<their reply>` left as it is, or an id that is not this draft's | Saves nothing, and prints the draft and its question again |

**What no script can see** is whether you showed the draft or the picker, or whether the person typed those words. A draft you just printed has no reply yet: end the turn. A request ("make the corners square") is never the yes to the draft it leads to.

## With an org connected: where it goes

Asked in the reply that says the kit is published, on its own. It is a question about the org and saves nothing in the kit.

> Your brand kit is kept in Claude, private to you. Where should the brand go in your org?
> A. This form only (recommended): its pictures go into the org's Asset Library, and no other form changes.
> B. Org-wide: the same, and it becomes your org's default style: every form with no style of its own changes, now and later, like one made by hand in Form Builder. A form I build keeps its own colors, fonts and corners, from a kit or from your original, unless you said org-wide for its build. The default logo is the exception: it shows on every form that has no logo of its own, the ones I build too.
> C. Keep the kit only: nothing goes into the org.
> D. Change something first.

Then Other and Additional information.

| The answer | Pictures into the org (step 6) |
|---|---|
| A | after its own yes, without `--org-wide` |
| B, in words that say org-wide | after its own yes, with `--org-wide` |
| C | not |
| D | not yet: change the picks, and show a new draft of the saved kit |
| Anything else ("thanks", another subject) | not: nothing goes into the org. Ask again when the org comes up |

Someone who picks org-wide to have the brand on the next form built here is told that the kit does that, not the org-wide answer: a later design finds the kit in this Claude account and asks whether to use it.

**An org is connected** when a Salesforce connector is in this chat's tools, used so far or not, or the project works with an org. A missing `flow-tool-kit.json` says nothing about it. **With none,** this question is not asked: there is nothing in it to choose. Say in one line, once it is published: "Kept as your <Organization> brand kit in Claude, private to you. Its pictures go into an org when one is connected, and I'll ask then where the brand goes. Tell me if you want anything changed." Ask it, and run step 6, when an org is first connected for this kit.

## The options of confirm

| Option | Use |
|---|---|
| `--picker=<link>` | The published picker's link, given once, after the person had it |
| `--as-found` | In place of the picker, only when the person said to use the pictures as found |
| `--whose=organization` or `--whose=form` | Their answer to whose it is |
| `--design=<name>` | With `--whose=form`: the form's or program's name |
| `--draft=<id>` | The id in the printed command, never one you write |
| `--their-words="<reply>"` | The person's reply to that draft, word for word. |
| `--their-words-file=<file>` | In its place, when the reply has a quote, a `$` or a backtick, which break a command: write the reply in that file with a file tool |
| `--previous=<file>` | The saved kit; left out, the one the picker was made with |

A refusal saves nothing, says what is missing and prints the command to run next. After a plain yes it prints the commands of steps 4 and 5.
