# The compact spec: what chat writes in place of plan.json

Chat writes only what needs judgement; what the brand kit, the component library, its principles and the catalog already hold is taken from them, never typed. `scripts/spec_plan.py` expands it with the source (`ir.json`) and its mappings into the full `plan.json` and draws it strictly. Widths, frames, styles, header settings, the Address and signature blocks, Month, Day and Year as one date, the confirmation, the emails and the field audit are derived: never write them. A missing piece is refused, one `ERROR: spec:` line each: fix all.

## The lines

```text
form: Harbor Valley University Application
kind: application
look: original
objects: Form_Submission, Contact
brand: none
signers: none
submit: Submit Application

page: Page 1
section: Your Information
tfa_1
tfa_935 | show when tfa_930 = Other
tfa_980 | multi
page: Page 2
section: Address | common address
```

- **Head lines.** `look:` `original` or `optimised` (the person's answer; required for a source form). `objects:` the records the form creates or updates (required). `brand:` what this account's artifact list showed (required): `none`, `unlisted` (list not read) or `<title> | own, shared or unknown | <link>`, `;` between kits: the run prints its question or offer. `organization:` who the form is for. `branding:` `asked <the brand it names, if any>` (the request asks for it), `organization` (it names who the form is for) or `saved` (this org's saved choice): with exactly one kit of theirs, read into `_kit/`, the first draw wears it. `signers:` `respondent`, `guardian` or `none` (required when the source signs, and the same people; a signature the source lacks is a suggestion with the draft). `form:`, `kind:` (registration, application, survey, intake, consent, request, donation, feedback, other), `submit:` (a button from chat.md, step 4) and `contact:` (the confirmation's contact) are optional. `org:` the connected org, as its connector names it. The library in `_library/` is used with no line when it is that org's, else the run says so; `principles: none`: its artifact holds no `design-principles.json`.
- **`page: <title>`**, optionally `| button <label>`; original look: one per source page, in order; **`section: <title>`**, the source's printed title, never an id; none named (a brief, a source without them): a bare `section:`, never invented; the run groups them. Section settings: `repeater` (`min N`, `max N`, `add <label>`), `table`, `once`, `show when <q> = <value>`, `reuse <Component>`, `new` (never a library match).
- **A catalog section: name it, never type its questions**: `section: <title> | common <name>` (names: first-canvas.md) lists every question the source asks there. Under it, only one whose setting differs; no headings in the source (a PDF): its first question too.
- **A question: its source id** (its printed label works when only one question has it), in the order the form asks. Add a setting only when the source does not settle it: a control (`text`, `long`, `email`, `phone`, `url`, `number`, `currency`, `date`, `select`, `radio`, `buttons`, `multi`, `checkbox`, `consent`, `file`, `image`, `signature`, or `Control/variant`), `field <ApiName>` or `new [<ApiName>]`, `req` or `opt`, `show when <q> = <value>` (`!=`; several values with `or`), `always` (no rule), `label <text>`, `options A; B; C`.
- **`drop: <q> | <why>`** only for card details `payment:` takes, or a Repeater's other row, the why naming its section. List every other question; one shown on a hidden value takes `always`.
- Matrix, payment, prefill, another library or none, page rule, lookup, Flow Section or LWC: `spec-more.md`.

## The calls that decide a line

- The look: original keeps the source's pages, sections, order and words; optimised takes the house structure ([decisions.md](decisions.md)).
- Repeating rows: a person typed in full is a `repeater`; a record in short cells, or a printed table with the original look, a `table` ([form-type-rules.md](../../../shared/standards/form-type-rules.md)).
- An address: list its lines in the source's own section; the script builds the Address block, a second one on its own fields.
- A source signature is never dropped; a parent or guardian signs on their own fields, in their own section, shown under 18 (`signers: respondent, guardian`).
- A follow-up sits under the question it qualifies with its own `show when`; a rule the source states only in words is written out or `always`.
- Separate boxes of one question ("Available Monday") are listed one by one; they become one multi-select.
- Where answers save: the mappings' field unless the person says otherwise; `new` only when no field means the same ([plan-format.md](../../../shared/standards/plan-format.md)).
- With a library, the run matches before drawing: a library component holding a section's questions is a suggestion, asked by name at build, and a new field the library already has is that field. Each match prints one `LIBRARY:` line: tell the person; `| new`, on their no, drops it. `reuse` names one by hand, never silently ([plan-components-emails.md](../../../shared/standards/plan-components-emails.md)).
- The draw also follows each clear design principle of the org ([before-drawing.md](before-drawing.md), The org's design principles) and prints one `PRINCIPLES:` line. A setting the spec names is never changed.
- What nothing settles is the default, drawn and listed under the draft as an assumption.

## The command

One command writes the plan and draws the whole form, once:

```bash
python3 scripts/spec_plan.py _forms/<slug> --spec - <<'SPEC'
...the whole spec...
SPEC
```

Publish what it prints. The spec is kept as `spec.txt` beside the plan; a later change to the drawn plan is an `--edits` list ([chat.md](chat.md), step 5), never a new spec over a plan the person has changed.

A refused draw names a rule: open the full page it names ([drawing.md](drawing.md), The design checks; [plan-format.md](../../../shared/standards/plan-format.md); [form-type-rules.md](../../../shared/standards/form-type-rules.md)), one page per command.
