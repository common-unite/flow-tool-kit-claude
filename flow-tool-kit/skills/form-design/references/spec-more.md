# The compact spec: the rarer words

Read only when the person says later who fills the form in, or the source or the brief has a matrix, payment, dates the form opens and closes, a link that fills a question, a page rule, a lookup or record picker, logic a Flow Section or custom component must do, a control the request itself asks for, or a library that is not the org's own or has no design principles. The other lines are in spec.md. Each word keeps what the source has: a matrix, page rule or lookup the source shows is written, never left out.

```text
payment: when tfa_40 = Member
prefill: pv1 tfa_12; utm_source tfa_15
open: 2027-01-15T09:00-05:00 to 2027-03-01T17:00-05:00 | applications open January 15, close March 1
page: Guardian Details | show when tfa_3 = No
section: How did we do? | likert
tfa_51
tfa_52
section: Pick a shift | flow Form_Section_Shift_Picker
tfa_60
section: Your School
tfa_70 | picker Account | field School__c | filter Type = School
tfa_80 | radio | asked "show the grade as radio buttons"
```

- **`payment: always`** or **`payment: when <q> = <value>`** (head line): the template's Payment Required, and its Payment Conditions when a rule is given. The canvas says the payment step on its board of notes for the builder. **`payment: later`**: the person leaves it for later.
  - The payment page stays with every question but the card's own (a total due stays), a billing address stays too, and the reply asks once whether it goes with the payment (the `BILLING:` line has both answers' edits), the step is on the builder's board, and Payment Required stays off in the build. Never take the page out, and never edit `payment` after the yes.
- **`who: <their words>`** (head line): who fills the form in (signed-in people, members, staff, the public), only when the person says it after the description. The description's own words are read by the run, and when nobody said it, it stays unknown.
- **`prefill: <parameter> <q>`** (head line, `;` between pairs): a link fills that question (URL Parameter Mapping). Parameters: `pv1` to `pv9`, `utm_source`, `utm_content`, `utm_medium`, `utm_term`, `utm_campaign`, `payment_intent`, `eventType`; never `sourceId` or a resume link. The question saves on a Form Submission field.
- **`open: <start> to <close> | <the person's words>`** (head line; `from <start>` or `until <close>` for one end): the form's Start Date and Close Date, each a date and time with its zone; outside them the form shows its closed message. Only the person's words set it, written after `|`: never a date of your own. A source's format check (a pattern) comes across by itself; one the person asks for goes in the plan as the field's `format_check`.
- **`page: <title> | show when <q> = <value>`**: a page rule, the page shown only while it holds. A source rule on a whole page that the read gives only in words is written this way.
- **`| likert`** on a section (`| likert number` for numbers): a Likert matrix. Its questions are the rows and share one scale, the first row's choices; a source that gives none adds `| options A; B; C` to the first row. A matrix the read marked is kept as one when its rows are a section of their own, with or without the word.
- **`| lookup <Object>`** or **`| picker <Object>`** on a question: a lookup, or a Record Picker, that searches that object. It saves into a lookup field the org already has, so add `| field <ApiName>`; a new field cannot be a lookup. On a picker, `| filter <Field> = <value>` (`;` between two) offers only the records that match.
- **`| flow <what it does>`** or **`| lwc <name or what it is>`** on a section: a Flow Section or a custom Lightning web component, the page keeps its place and the notes board describes it; Claude Code builds it from the canvas. In plain words: no flow's name is needed, and which flow does what is never asked. `| does <what it does>`, `| looks <what it looks like>` and `| updates <the data it changes>` give the rest. List the question it answers under it.
- **`build: design only`** at the top: the person said they want the design alone ("this is a design review", "do not build yet"), so no reply says how to have it built. Without it every reply with a canvas says so in one line, and never asks.
- **`site: <where>`** at the top: the form goes on a site page. That is a site deploy, so the reply names it for Claude Code.
- **`| asked "<their words>"`** after a control the request itself asks for: its words, whole and as they wrote them, the question's name and the control's in one sentence.
  - Past the design system's limit, the first canvas draws it only when that sentence, whole, has this question's full name and this control, no other question's or control, and no word that turns it down.
  - Anything else is held and offered in the reply.
- **The library in `_library/`** is used with no line when it is that org's, else the run says so. **`principles: none`**: its artifact holds no `design-principles.json`.
- **`library: <folder>`** names another component library than the one in `_library/`, or says that one is the connected org's; never another customer's; **`library: none`** leaves it out.
