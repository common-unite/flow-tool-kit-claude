# Writing the words of an email

For an email nobody has written yet, in Claude Code. What form-design drew was reviewed on its canvas: build it as drawn, and do not rewrite approved words.

## A form with no plan

Read the Form Template from the org (Name, Stages Mode, Allow Save Progress, Send Save Progress Email, Attach PDF, Recipients, Web Form URL, and its pages' fields), then write the emails into `_forms/<slug>/emails.json` with the plan's keys (emails-format.md).

**An email for a form that exists has no review canvas of its own:** the person sees `preview.html` in the reply.

## Each email, in the organization's voice

The brand kit's tone, and the program page's words.

- **Confirmation**: a subject that names the form; a heading; at least two paragraphs: thanks with what was received (the key answers as merges), what happens next and when (or what to bring), and who to contact. One button to something useful (the program page), never back to the form.
- **A next step nobody confirmed.** The partner's approved wording is never refused: a next step the check does not recognise is only a warning. With the original look (`intake.source_fidelity` `original` on a source form), write only what is known: thanks with what was received and who to contact, no next step the source or the org does not confirm (one the copy states is a warning).
- **Save Progress and resume**: short. The button merges `{{FlowToolKit__Internal_Resume_Link__c}}`. Tell them the link works once and for seven days, and that they can ignore an email they did not ask for. One shared template per organization, worded for any form, since it cannot merge the form's name.
- **Staff notification**: who sent what (direct submission fields), and the submission number (`{{Name}}`) to find it.

## Merges and blanks

- Merges are direct Form Submission fields only (merge-fields.md). Merge an answer with several choices as it is: the build offers a list field, or with `"choices_as": "lines"` one choice on each line.
- No em-dashes. Unknown facts go in as `[placeholders]` the person fills before the build: the build refuses a placeholder.

## Before the build

Show the person the subject and words of each email, and confirm them in one message.

What the build then checks, before it writes anything: developer names; every merge against the org's fields, and no relationship merge; the resume link where it belongs, and only there; the confirmation's next step (none asked for with the original look) and contact; the email that fits the form's mode (Save Progress for ordinary pages, Resume Form for stages); public images; and contrast.
