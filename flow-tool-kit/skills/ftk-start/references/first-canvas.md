# A form's first canvas in chat: the fast path

Read right after ftk-start's page, in chat, for a form to convert or describe (a PDF, a form link, a brief). Before the canvas read only this page and the spec guide (`<form-design>/references/spec.md`): no other SKILL.md, no chat.md, no brief-mode.md for a plain brief, no standard. Those come after "All sections drawn", or when their case does (a refused draw names its page). `<ftk-start>` is this skill's folder; `<form-design>` and `<form-migrate>` are beside it. One page or command per step, several steps in one message.

## The first reply

- **A PDF:** `python3 <form-migrate>/scripts/pdf_text.py --check <file>`, its own command, its line said as printed. Fillable: `python3 <form-design>/scripts/first_pass.py _forms/<slug> --pdf <file>`, no `--read-confirmed`, prints the READ line and a STOP line (a wait, never a failure). No pypdf: offer `pip install pypdf` beside the look question; nothing is read until it is answered.
- **A public FormAssembly link:** `python3 -I <form-migrate>/scripts/capture_public.py <form id> _forms/formassembly-<form id> "<form name>"`, once. A STOP line: read it in Claude in Chrome (`<form-migrate>/references/chat-extraction.md`, read then), then the same script with `--chrome`.
- **Any other link:** Claude in Chrome, checked first (off: how to turn it on, beside the look question). Never ask for a download; the only fallback is pasting the questions.
- **The look question**, when the look is not said: "Do you want the form to look like your original (the <source>), or optimised for Flow Tool Kit?" A. Look like your original (recommended) B. Optimised for Flow Tool Kit. No Other; the turn ends there. A fillable PDF's counts go above it, with "If a count is off, say which with your answer." (look said: "Is that right?").
- **While it is out:** ToolSearch for the artifacts tools. Only when the org is named: read its "<Org> component library" artifact's `project/org-components.json` and `project/fields.json` in one step, saved as they came into `_library/project/` (no org read). No org known: nothing about a library.
- **A brief:** no look question, one reply. `python3 <ftk-start>/_shared/lib/patterns.py --brief "<the description>"`, then the read. Defaults (the public fills it in, platform neither, one sitting, the respondent signs, records from the blocks) are assumptions. A guardian, a grant platform or a section the matcher lacks: read `references/brief-mode.md`.

## The read, then the spec

1. **The read, one command**, after the look answer (a brief: now). No org read before it: no describe, query or catalog.
   - PDF: `python3 <form-design>/scripts/first_pass.py _forms/<slug> --pdf <file> --read-confirmed "<their words, a fillable PDF only>"`. Link: the same, no `--pdf`; the link is never opened again.
   - Brief: `python3 <form-design>/scripts/first_pass.py _forms/brief-<slug> --capture - <<'CAPTURE'` ... `CAPTURE`, the capture: `{"platform": "brief", "form_name", "description": "<their words>", "coverage": {"conditions": "none_exist"}, "pages": [{"name", "intro", "show_when": "Date of Birth::under 18", "repeat": true, "fields": [{"label", "type", "required", "options", "help", "note"}]}]}`. Only the `asked` sections, in order, their asked parts once; contact details bring the Address after the person's section; references: one page "References", `"repeat": true`, four parts once; a signature: Printed Name, Date, the pad; no certification or signature unasked; dates, amounts and names as written.
   It prints the read's lines (follow `TITLES`, `REPEATS`, `DATES`, `MULTI`), then the source. Never print it again.
2. **The spec guide**, `<form-design>/references/spec.md`, one command. No brand named: list this account's artifacts in the same message (the list only, no kit opened): it is the spec's `brand:` line, `organization:` under it when known.
3. **The shell:** `spec_plan.py _forms/<slug> --spec - --shell`, real titles only. Create the canvas from the Design type (skip its design system copy) and publish the calls printed, local files only.
4. **The whole spec, one step:** `spec_plan.py _forms/<slug> --spec - --published all --next` (`library: _library` when read); never `plan.json` by hand. Fix every refusal in one run. Then `draw_plan.py _forms/<slug>/plan.json --mode chat --published all --next` and publish, with nothing between, until "All sections drawn". Errors: one `--edits -` list. `DIFFERENCE` lines are fixed this turn while a `Round` line says so. `PICTURES:` lines as printed.
5. **Steps running out:** the spec first, then "The plan is written. Say continue and I'll draw the canvas."

## The reply

- **No line between steps**, no note to yourself ("Same fix as before"), no long dash.
- **The run's lines, as printed:** its first line first; every count and difference printed. Then a few lines of assumptions.
- **One ask:** the run's "The reply's one ask", last before the canvas link (a found kit, else certification and signature, else the kit offer). Other closing lines are statements, the build line too, never "Tell me which org".
- **The first draw is plain:** no kit or org style before a yes naming it.
- **Never name the workings** (skill, script, file, folder). End with the canvas link and what chat does not do yet, never a file.

## After "All sections drawn"

Then: the library offer or what it reused (form-design's `references/chat.md`, step 6), the org work, a brief's objects (`references/brief-mode.md`, step 6), the rest (`references/after-first-canvas.md`). The org is read only after a yes.
