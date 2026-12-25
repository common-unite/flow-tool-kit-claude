# A form's first canvas in chat: load, then draw once

Read right after ftk-start's page, in chat, for a form to convert or describe. This page and the spec guide are all a first canvas reads; a refused draw names its own page. `<ftk-start>` is this skill's folder; `<form-design>` and `<form-migrate>` are beside it. One command each, as many as fit in one message.

## 1. The first reply: the source and what the account holds, together

**The source, read whole:**

- **A PDF:** `python3 <form-migrate>/scripts/pdf_text.py --check <file>`. Fillable: `python3 <form-design>/scripts/first_pass.py _forms/<slug> --pdf <file>` too, with `--look <original or optimised>` when the request says which and `--request` as in section 2; its STOP line is a wait, never a failure. The read is never a question of its own. No pypdf: offer `pip install pypdf` beside the look question.
- **A public FormAssembly link:** `python3 -I <form-migrate>/scripts/capture_public.py <form id> _forms/formassembly-<form id> "<form name>"`. A STOP line: read it in Claude in Chrome as it prints (`<form-migrate>/references/chat-extraction.md` if stuck).
- **Any other link:** open it in Claude in Chrome, checked first (off: say how to turn it on, beside the look question). The page is read from its link, so nobody downloads, saves or attaches it; the only fallback is pasting the questions and choices.
- **A link:** one line says what the form creates in Salesforce.
- **A brief:** `python3 <ftk-start>/../../shared/lib/patterns.py --brief "<the description>"`. No look question: go on in this reply. A guardian, a grant platform or a section the matcher lacks: read `references/brief-mode.md`.

**What the account holds:** ToolSearch for the artifacts tools, then list this account's artifacts once. These are artifacts, not the org: no org read before the canvas, no describe, query or catalog. Read each file by its path, all in one step, saved as it came.

| In the list | Read, into | When |
|---|---|---|
| "<Org> component library" | `project/org-components.json`, `project/fields.json`, `project/design-principles.json` and every `project/org-*.json`, into `_library/project/`; never opened by you: the spec's command reads them and prints what fits | The org is known: named, in the project config, or one connector is on and the list holds one library |
| "<Organization> brand" | `project/brand-kit.json`, `project/design-system.json`, into `_kit/project/` | The request names that brand; or asks for theirs and one kit is their own; or names that organization. Never by the name the source prints. Any other kit: its title only |

The catalog's common sections need no read: the source's read matches them. No org known: nothing about a library.

**Then the printed look question,** when the look is not said, and the turn ends there. The look is said: go on; the first canvas is the check of the read.

## 2. The read, the spec, one draw

1. **The read:** `python3 <form-design>/scripts/first_pass.py _forms/<slug> --pdf <file> --look <original or optimised> --request -`, with `<<'REQUEST'` ... `REQUEST` after it around their first message, word for word; the same for a link: no `--pdf`, its one read is done. A brief: `_forms/brief-<slug> --capture - <<'CAPTURE'` ... `CAPTURE`, the capture `{"platform": "brief", "form_name", "description": "<their words>", "coverage": {"conditions": "none_exist"}, "pages": [{"name", "intro", "show_when": "Date of Birth::under 18", "repeat": true, "fields": [{"label", "type", "required", "options", "help", "note"}]}]}`: only the `asked` sections, in order, their asked parts once; an `asked` section is its `pattern`, never its questions: `{"common": "emergency_contact"}`; consents are its `common` lines, a page each (`{"common": "consents waiver"}`, the person's own statement in `"intro"`); plus only what differs (`"without"`: its `more_parts`; `"labels": {"Phone": "Best phone"}`; `"fields"`: questions added); contact details bring the Address after the person's section; references: one page "References", `"repeat": true`, four parts once; a signature: Printed Name, Date, the pad; no certification or signature unasked; dates, amounts and names as written.
   It prints the source once, the lines to follow (`TITLES`, `REPEATS`, `DATES`, `MULTI`) and `LOADED:` for what is here: a file it says is missing is read now. In the same message read the spec guide, `<form-design>/references/spec.md`. A source section that is one of the catalog's is named there (`section: <title> | common <name>`), its questions and their ids never typed or guessed: `contact`, `address`, `emergency_contact`, `second_person` (who a parent fills it in for, a camper or a child: `second_person participant`; the parent is then `contact`), `household_members`, `references`, `organization`, `consents` (one alone: `consents photo`, `consents waiver`), `signature` (a guardian's: `signature guardian`), `optional_identity`, `food_and_access`, `availability`, `files`, `survey_ratings`.
2. **The whole spec, one command:** `python3 <form-design>/scripts/spec_plan.py _forms/<slug> --spec -`. It writes `plan.json` (never by hand), puts on their brand, matches the library, follows its principles and draws every section. Its `org:` line is the org the request names, in its words; when it names none, `connected: <the connector's name>`, and the form is checked against the library that is here. A control the request itself asks for is marked with its words, whole and as they wrote them, the question's name and the control's in one sentence (`grade | radio | asked "show the grade as radio buttons"`): past the design system's limit, this first canvas draws it only when that sentence, whole, has this question's full name and this control, no other question's or control, and no word that turns it down; anything else is held and offered in the reply. Words that they want the design alone ("this is a design review") are its line `build: design only`. The published canvas is the preview: never look for a preview tool or a browser. A `REPAIRED:` line is done, never a reason to run again; a refusal lists every line only you or the person can fix: fix all, run again.
3. **Publish:** create the canvas from the Design type (skip its design system copy) and make the calls it prints, in order, local files only. With their kit those are first the `PICTURES:` lines, then the command that draws the logo in and prints the publish calls. A `Round` line: its `DIFFERENCE` lines are fixed in one `--edits -` list, this turn. The org is never read for a design: everything about it comes from its library. Nothing else redraws before the reply, and a changed spec, or an edit once the canvas is published, is refused with the reply to send: wording, order, a suggested component or a box of its own for some questions is offered in the reply.
4. **Steps running out:** the spec first, then "The plan is written. Say continue and I'll draw the canvas."

## 3. The reply

**Say the finished reply the draw prints,** first line to last (its output cut off before it: the first line has the command that prints it whole), with your assumptions and any difference left as short lines where it says. It holds the one ask, the build line and the canvas link, so nothing is added after it: no second question, no file, no "Tell me which org". Nothing is written between steps, no note to yourself, no long dash, and no name of the workings (skill, script, file, folder).

## After "All sections drawn"

The library offer or what it reused (form-design's `references/chat.md`, The component library), a brief's objects (`references/brief-mode.md`, step 6), the rest (`references/after-first-canvas.md`). The reply says when the library was last synced and offers a resync: only on their yes, run what the draw printed under `IF THEY SAY YES TO A RESYNC` (or `TO MAKING THE LIBRARY`). A design reads the org in no other way.
