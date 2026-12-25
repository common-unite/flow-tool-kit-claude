# Asking the person

How every Flow Tool Kit skill asks a question, in every round. Ask only what the source, the org, the project config and the brief cannot answer. **For a form, read Draft first before asking anything:** it is drafted with every gap taken as its recommendation, and only what blocks the build is asked. Which surface this is and how a chat reads: [which-surface.md](which-surface.md). A change in the org and a sign-in: [org-changes.md](org-changes.md). A read or a file edit that was refused, or a command that stopped: [refused-commands.md](refused-commands.md).

**Contents**

- Do what was asked, and ask once
- The reply says the run's lines
- The shape of a question
- With a source form, the look is asked first, once
- Draft first
- What blocks the build
- A round
- What is never a question

## Do what was asked, and ask once

- **A direct question is answered first,** in the reply's opening lines, before any other step or question.
- **The asked thing is done first.** Anything else noticed on the way (a missing kit, an org not connected, a better route) follows it in one line, never before it and never instead of it.
- **A question or a caveat is said once.** Once asked or said, it is carried as a stated assumption in one line ("Assuming your Testing org, as before."), never asked or explained again in this conversation. An answer from the person replaces it.
- **Which org the form is built in is asked at build time only.** Design, restyling and the brand kit never wait for it: until then the design is drawn unchecked against an org, said once with the draw's printed build line, as printed, never as an ask ("Tell me which org").

## The reply says the run's lines

- **The reply's first line is the printed one,** as printed: before the look question, the READ line the read prints (every reader prints it; the fillable check gives no count of its own); after a draw, the opening the run prints. Nothing comes before it: not a skill's name ("ftk-start is the front door"), not what runs next, not a note. A reply nothing printed for (an open request's one question) opens with its question.
- **The first reply that stays in view says the plugin's version and the read's line,** as printed: the version under its first line ("Flow Tool Kit (Forms), version 2.2.112."). Words before a clickable question card fold away, so the reply after its answer says both. Nothing was read: `python3 ../../shared/lib/siblings.py --version` prints it.
- **Every count and every ask is a printed line, said as printed.** A printed line has no label to say (the READ line starts "I read"), and a FormAssembly page's scripts are its one printed sentence, the same in every reply.
- **Whose count it is:** the source's counts are the READ line's; the form's are the draw's facts line. The closing ask is the one line the draw prints as "The reply's one ask", and each line it prints as a statement is said as that statement. Nothing else in a reply states a count or asks a question: no count worked out from the source, no second "Want any of them?", "Tell me which to add" or "Tell me which org".

## The shape of a question

Every question is multiple choice.

- **One line for the question.** What it decides, in plain words.
- **2 to 4 options, one line each,** lettered, the recommended one first and marked "(recommended)".
- **Other:** an optional choice the person can type into.
- **Additional information (optional):** a field the person can type into, whatever they picked.
- **The one exception: a plain two-way choice** has exactly its two options and no Other. Today those are the source form question below and the question about one brand kit (Draft first).
- **No long dash** in a question, an option, a reply or a board: a colon, a comma or a new sentence.

In Claude Code, use its multiple-choice question tool. In chat, use the clickable question card when it is offered. In plain-text chat, write it like this:

```
1. Who fills in this form?
   A. The public, on your website (recommended)
   B. Signed-in site users
   C. Your staff, inside Salesforce
   Other: ...
   Additional information (optional): ...
```

## With a source form, the look is asked first, once

When the partner gives a source form (a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form, an existing Form Template being cleaned up or redesigned), the look decides the whole design, so it is asked before anything is drawn, naming the actual source:

```
1. Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?
   A. Look like your original (recommended)
   B. Optimised for Flow Tool Kit
   Additional information (optional): ...
```

- **It is the first reply's one question,** and the turn ends there. Nothing is drawn and no catalog is taken before the answer. A vague request with a source form gets this question instead of "what is the form for?", so there is one round. Beside it, in the same message, only the read of a fillable PDF (next line) and what stops the source or the org from being read at all (below). A brand kit is never beside it (Draft first).
- **A fillable PDF's read is said, never asked about.** Read the fields first (no catalog, no drawing). The look to ask: one message says the read as a statement, its READ line ("2 pages, 43 fillable fields (26 text, 15 choices, 2 signatures), 9 required"), then the look question, then "If a count is off, say which with your answer." A count they correct is fixed before any design.
- **The look already said:** nothing is asked, and the first canvas is the check of the read, whose reply says the line. Only one specific thing the read is unsure of is asked first, as the run prints it. Where pypdf is missing, the install offer takes the read's place beside the look.
- **Not asked when the request already says which** ("keep it looking like our PDF", "just like the paper one": original; "redesign it", "modernise it", "in your design": optimised). Record it and go on.
- **Asked once.** The answer holds for the whole conversation, later forms included, and is never asked again by another skill. "Take your recommendations" or "you choose" is an answer: the original.
- **A brief has no source form,** so the look is never asked.

The answer is `intake.source_fidelity` (`original` or `optimised`). It is the person's answer, never a default taken: form-design's check refuses a plan with a source form and no recorded answer.

## Draft first

Apart from the look of a source form and the read of a fillable PDF, a form is drafted before anything about it is asked. Whatever the source, the brief, the org and the project config do not say is a **gap**, and every gap is taken as its recommendation. Show the draft, then list the gaps under it as assumptions, one short line each, the answer taken and the word that changes it:

> I assumed, so just tell me what to change:
> - A confirmation email goes to the respondent from your org's usual sender; no staff notice.
> - Save Progress is off.
> - The public fills it in, on your site.

- **No round of questions about the gaps before the draft, and none after it.** A gap is never turned into a question because it feels important: the wording, the senders, Save Progress, images, reviewers, the program, the edition, the audience, requiredness, shapes and page structure all have a recommendation.
- **A correction is one line.** Change the plan and the draft, never ask back about the rest.
- **Whose look the form has is always one of the assumptions.** A brand kit that was found and is not on the form, or the offer to make one, is the reply's one ask: a closing line of the first canvas's reply, before its link, printed by the drawing. It blocks nothing, and no answer is a no: the form keeps the look it was drawn with. When it is asked, when a kit is on the first draw, and when it is offered: [brand-kit.md](brand-kit.md), Finding a kit and reading it.

## What blocks the build

Only these are asked, and only when one is real for this form, after the draft and its assumptions. Each is here because a script or a standard refuses to go on without the person's own answer:

| What is open | What refuses without it | Ask |
|---|---|---|
| A section matches a component the org already has | build-template and build-form-component's check refuse a matched section with no answer: reuse is never silent | With the draft: reuse, extend or new, the recommendation drawn |
| The org's type is unknown and the form saves people | The conversion setup returns no values: adding a Contact to an Account means something different in NPSP, Nonprofit Cloud and regular Salesforce | With the draft, only with an org connected. No org connected: an assumption (regular Salesforce), checked when one is |
| NPSP or Nonprofit Cloud without the Flow Tool Kit extension, no earlier answer, and the form saves people | The conversion setup returns no values until it is installed or declined | With the draft: install it first (recommended), or build your own |
| A shared component would be changed in place | It changes every form that uses it; never a default | Its own question, naming everything it reaches |
| A suggestion (the signature, I certify): "Do you want to add a certification statement and signature?" has no answer | build-template writes nothing while it is unanswered; the draft is never stopped | With the draft, once: on the For you to decide board and in the closing lines |
| New fields the org lacks | build-template stops and writes nothing | When the build starts, once, with every field listed: it is the build's own yes ([org-changes.md](org-changes.md)). In chat, where the answers go is asked first when a generic field fits ([org-connector.md](org-connector.md), A field the org lacks) |
| A `[placeholder]` still in an email's words | build-email-templates refuses to build the email | When the emails are built. The draft avoids it ("reply to this email") where it can |

Before the draft there is one message of questions at most, and only these are in it: the look of a source form (With a source form), or, with no source form, an open request's one question (ftk-start, step 2). A brand kit is not among them (Draft first). Beside them, only what stops the source or the org from being read at all: a fillable PDF with no pypdf, a form link in chat with Claude in Chrome off (how to turn it on is said there, and the page is never asked for), more than one Salesforce connector.

Nothing on the list is real: end on the draft and the assumptions, and say the next step in one line. Two or more are real: ask them together, once.

## A round

Drafting a form has no other round (Draft first). Where another skill does ask:

- **An open request starts with one question,** never a round (ftk-start, step 2). Skill names never appear in a question.
- **At most 4 questions a round.** Everything else is taken as its default, listed in one line after the questions: "Unless you say otherwise: Save Progress on, confirmation email on, no staff notice."
- **Another round is fine** when an answer opens a new question or a later step finds one. Keep each round as short as the first.
- **Never repeat anything already answered,** in this conversation, the project config or an earlier round; an open one is carried as an assumption (Do what was asked, and ask once).
- **Never start a round just because another skill has its own list** (form-migrate's questions.md, a shape question). On a form, that list is taken as recommendations and shown as assumptions (Draft first); elsewhere, merge whatever is known at that point into the current round, keeping the limit of 4.
- **Memory and earlier conversations are hints, not answers.** On a form, say them first in the assumptions ("Going on last time: a staff-only standalone form. Tell me if that changed."). Elsewhere, confirm them in one line before acting on them.

## What is never a question

- Which questions the partner wants on their form: every question they asked for is built as asked, sensitive or not.
- House standards (button labels, page descriptions, section titles, contrast): apply them.
- Anything the source, the org or the brief already shows: state it for correction instead.
