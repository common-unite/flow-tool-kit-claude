# The compact spec: what chat writes in place of plan.json

Chat writes only what needs judgement; what the brand kit, the component library, its principles and the catalog already hold is taken from them, never typed. `scripts/spec_plan.py` expands it with the source (`ir.json`) and its mappings into the full `plan.json` and draws it strictly. Widths, frames, styles, header settings, who signs, the Address and signature blocks, Month, Day and Year as one date, the confirmation, the emails and the field audit are derived: never write them.

What the source answers is put right by the run (`REPAIRED:` lines: go on). Only the person's own choice, or words it cannot read, is refused, one `ERROR: spec:` line each: fix all.

## The lines

```text
form: Harbor Valley University Application
kind: application
look: original
objects: Form_Submission, Contact
brand: none
submit: Submit Application

page: Page 1
section: Your Information
tfa_1
tfa_935 | show when tfa_930 = Other
tfa_980 | multi
page: Page 2
section: Address | common address
```

- **Head lines.** `look:` `original` or `optimised` (the person's answer; required for a source form). `objects:` the records it creates or updates; Contact when it asks who the person is. `brand:` this account's artifact list (required): `none`, `unlisted` (list not read) or `<title> | own, shared or unknown | <link>`, `;` between kits, all listed: the run prints its question. `organization:` who the form is for.
- `branding:` `asked <the brand it names, if any>` (it asks for one; "our brand" names none), `no brand`, `organization` (it names who the form is for) or `saved` (this org's choice): exactly one kit of theirs, read into `_kit/`, is worn from the first draw.
- `form:`, `kind:` (registration, application, survey, intake, consent, request, donation, feedback, other), `submit:` (their words, else Submit) and `contact:` (the confirmation's contact) are optional. `org:` the org the request names, else `connected: <its connector>`.
- **`page: <title>`**, optionally `| button <label>`; original look: one per source page, in order; **`section: <title>`**, the source's printed title, never an id; none named (a brief, a source without them): a bare `section:`, never invented; the run groups them. Section settings: `repeater` (`min N`, `max N`, `add <label>`), `table`, `once`, `show when <q> = <value>`, `reuse <Component>`, `new` (never a library match).
- **A catalog section: name it, never type its questions**: `section: <title> | common <name>` (names: first-canvas.md) lists every question the source asks of it, with or without that heading. Under it, only one whose setting differs.
- **A question: its source id** (its printed label works when only one question has it), in the order the form asks. A setting only when the source does not settle it: a control (`text`, `long`, `email`, `phone`, `url`, `number`, `currency`, `date`, `select`, `radio`, `buttons`, `multi`, `checkbox`, `consent`, `file`, `image`, `signature`, or `Control/variant`), `field <ApiName>` or `new [<ApiName>]`, `req` or `opt`, `show when <q> = <value>` (`!=`; several values with `or`), `always` (no rule), `label <text>`, `options A; B; C`, `asked "<their words>"`, `statement <a consent's words>`.
- **`drop: <q> | <why>`** only for a card's own fields, never a billing address, or a Repeater's other row, its section named. List all others; shown on a hidden value: `always`.
- Matrix, payment, prefill, a control they asked for, another library or none, page rule, lookup, Flow Section or LWC: `spec-more.md`.

## The calls that decide a line

- The look: original keeps the source's pages, sections, order and words; optimised takes the house structure ([decisions.md](decisions.md)).
- Rows: a person typed in full is a `repeater`; a record in short cells, or a printed table with the original look, a `table` ([form-house-rules.md](../../../shared/standards/form-house-rules.md)). A row that is a person asks the Contact 2 fields (`birth_date | field Contact2_Birthdate__c`), never Contact 1: each row is its own submission.
- An address: list its lines in the source's own section; the script builds the block.
- A source signature is never dropped; a parent or guardian signs on their own fields, in their own section, shown under 18; one who fills in the form for a child is the respondent.
- A follow-up sits under the question it qualifies with its own `show when`; a rule only in words is written out or `always`.
- Separate boxes of one question ("Available Monday") are listed one by one; they become one multi-select.
- Where answers save: the mappings' field unless the person says otherwise; `new` only when no field means the same ([Fields](../../../shared/standards/plan-pages-fields.md)).
- With a library, the run matches before drawing: a library component holding a section's questions is a suggestion, asked by name at build, and a new field the library already has is that field. Each match prints one `LIBRARY:` line: tell the person; `| new`, on their no, drops it. `reuse` names one by hand, never silently ([plan-components-emails.md](../../../shared/standards/plan-components-emails.md)).
- The draw follows each clear design principle of the org ([before-drawing.md](before-drawing.md), The org's design principles) and prints one `PRINCIPLES:` line. The spec's own settings stay.
- What nothing settles is the default, drawn and listed under the draft as an assumption.

## The command

One command writes the plan and draws the whole form, once:

```bash
python3 scripts/spec_plan.py _forms/<slug> --spec - <<'SPEC'
...the spec...
SPEC
```

Publish what it prints. A later change to the drawn plan is an `--edits` list ([chat.md](chat.md)), never a new spec over a plan the person has changed.

A refused spec: run the file named after `CORRECTED:`; with none, settle its lines in yours. A refused draw names a rule: open the full page it names ([drawing.md](drawing.md), The design checks; [fields](../../../shared/standards/plan-pages-fields.md) or plan-format.md; [form types](../../../shared/standards/form-type-rules.md)), one page per command.
