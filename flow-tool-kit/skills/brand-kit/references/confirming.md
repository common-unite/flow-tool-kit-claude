# Confirming the kit

Step 3's two questions, and what each answer runs.

## The summary

Show the name, the colors with their roles, the fonts, which images, and the tone, with the notes `confirm` printed (a color darkened to 4.5:1, a font its link does not load, people in a photo).

- **A name the person typed or kept in the picker is their answer.** Use it as read back, even when the site uses another.
- **A name nobody knows** is asked for. A placeholder ("Our Organization", or `"placeholder": true` in the picks) keeps the kit a draft: it cannot be published.
- **A web font shows only where the page loads it.** On an Experience Cloud site the font link goes in the site's head markup; in Lightning pages the stack's fallback (Arial or Georgia) shows. Say so when the kit has one.

## First: whose it is

Ask once, right after the picks:

> These picks: global for the organization, or just this form?
> A. Global: the <Organization> brand design system, its brand kit for every form (recommended when it has none yet)
> B. Just this form: kept as "<Organization> <Form or program> design"

On B, put `"design": "<Form or program>"` in the picks before `confirm`. The kit then gets its own folder (`_brand/<slug>-<design>/`) and title, and the organization's brand kit stays as it is.

## Then, with an org connected: where it goes

One question, whether to keep the kit and where the brand goes in the org:

> Keep this as your brand kit in Claude (private to you), and use it where?
> A. This form only (recommended): its pictures go into the org's Asset Library, and no other form changes.
> B. Org-wide: the same, and it becomes your org's default style: every form with no style of its own changes, now and later, like one made by hand in Form Builder. A form I build keeps its own colors, fonts and corners, from a kit or from your original, unless you said org-wide for its build. The default logo is the exception: it shows on every form that has no logo of its own, the ones I build too.
> C. Keep the kit only: nothing goes into the org.
> D. Change something first.

Then Other and Additional information.

| The answer | `confirm` again | Publish (step 5) | Pictures into the org (step 6) |
|---|---|---|---|
| A, or a yes that names none of them | with `--confirmed` | yes | without `--org-wide` |
| B | with `--confirmed` | yes | with `--org-wide` |
| C | with `--confirmed` | yes | not |
| D | change the picks, show the summary again | not yet | not yet |

Someone who picks org-wide to have the brand on the next form built here is told that the kit does that, not the org-wide answer: a later design finds the kit in this Claude account and asks whether to use it.

## With no org connected

With no org connected, or none recorded in `flow-tool-kit.json`, the second question is not asked: there is nothing in it to choose.

- After "done" in the picker, one reply asks only what the picker cannot answer: whose it is, and what to do about a picked picture that could not be taken (leaving it out recommended).
- Their picks and that answer are the yes: run `confirm --confirmed` and publish (step 5).
- Say in one line: "Kept as your <Organization> brand kit in Claude, private to you. Its pictures go into an org when one is connected, and I'll ask then where the brand goes. Tell me if you want anything changed."
- Ask the second question, and run step 6, when an org is first connected for this kit.
