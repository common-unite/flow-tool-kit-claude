# Asking the person

How every Flow Tool Kit skill asks a question, in every round. Ask only what the source, the org, the project config and the brief cannot answer.

## The shape of a question

Every question is multiple choice. No paragraph questions anywhere.

- **One line for the question.** What it decides, in plain words.
- **2 to 4 options, one line each,** lettered, the recommended one first and marked "(recommended)".
- **Other:** an optional choice the person can type into.
- **Additional information (optional):** a field the person can type into, whatever they picked.
- **The one exception: a plain two-way choice** has exactly its two options and no Other. Today that is the source form question below.

In Claude Code, use its multiple-choice question tool. In chat, use the clickable question card when it is offered. In plain-text chat, write it like this:

```
1. Who fills in this form?
   A. The public, on your website (recommended)
   B. Signed-in site users
   C. Your staff, inside Salesforce
   Other: ...
   Additional information (optional): ...
```

## With a source form, the first round always asks this

When the partner gives a source form (a PDF, a Word document, a screenshot, a photo of a paper form, a FormAssembly form, any web form), the first round asks, naming the actual source:

```
1. Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?
   A. Look like your original (recommended)
   B. Optimised for Flow Tool Kit
   Additional information (optional): ...
```

The answer is `intake.source_fidelity` (`original` or `optimised`; no answer means `original`).

## A round

- **At most 4 questions a round.** Everything else is taken as its default, listed in one line after the questions: "Unless you say otherwise: Save Progress on, confirmation email on, no staff notice."
- **Another round is fine** when an answer opens a new question or a later step finds one. Keep each round as short as the first.
- **Never repeat anything already answered,** in this conversation, the project config or an earlier round.
- **Never start a round just because another skill has its own list** (form-migrate's questions.md, form-design's gap round, a shape question). Merge whatever is known at that point into the current round, keeping the limit of 4.
- **Memory and earlier conversations are hints, not answers.** Confirm them in one line before acting on them ("Last time this was a staff-only standalone form in your live org; still right?").

## Changes in the org

A deploy, a site publish, a record build or rebuild, a delete or any other change to the person's org is its own question.

- **Ask in its own message, and end the turn there.** Say what changes, in which org, and what it touches ("Deploy the new /mentoring page to Testing LWR: two folders, nothing else on the site changes. Deploy it?"). Do the change only after the person answers yes in a later message.
- **A request that names the goal is not the yes.** "Put it on our site and publish it" or "build it in my org" starts the work: prepare everything, show what will change, then ask. An earlier yes covers the change it was given for, not every later one: a rebuild after a review change is asked again.
- **A refused or failed change is a stop.** When a deploy, publish or write is refused (by a permission, a guard or the org) or fails, report it in one line with its exact message, list it as a follow-up with the command that would do it, and stop. Never try another command, tool, script or route to make the same change.
- **A route around a refusal needs its own explicit yes that names that route,** such as "yes, create the assignment record with `sf data create record`", or a plain yes to a question that asked about that one route. An earlier yes for the change itself is not one, and a vague go-ahead is not one ("go with your recommendation", "do what you think", "continue", "I can't change the settings").
- **After a vague answer to a refusal, change nothing in the org:** not by another route, and not a smaller version of the change. Repeat the stop in two or three lines (what was refused, the command the person runs or allows, what waits on it) and end the turn. Another route may only be offered as its own question, naming the exact command and what it would change, never as the recommended choice or the default.
- **No is a full answer.** List what was not done as a follow-up, with the check that would come after it, and carry on with anything that needs no change in the org.

## What is never a question

- Which questions the partner wants on their form: every question they asked for is built as asked, sensitive or not.
- House standards (button labels, page descriptions, section titles, contrast): apply them.
- Anything the source, the org or the brief already shows: state it for correction instead.
