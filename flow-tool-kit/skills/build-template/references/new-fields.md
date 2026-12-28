# New fields

The fields a plan proposes, before the build, in Claude Code. In claude.ai chat: [chat-fields.md](chat-fields.md).

## What holds in both modes

- **Drafts are complete.** If the plan proposes fields (`new_field: true`, listed in its questions and answered), create them before the build, so every question and every rule is in the draft. Never leave a question out on your own.
- **Every skill's new-field ask is made here, once.** form-migrate and form-design name the new fields in the plan and ask for nothing; this skill asks for all of them from the finished plan. When this skill loads because another one reached new fields first, start here, and only after the plan holds every one of them.

## 1. Nothing already means the same

`newfields.py` and the build run the meaning check against the org catalog, and list and write nothing while a field that may already mean the same is not ruled out.

- **The field read comes first:** org-catalog's, for this plan. Its first read reads no field: `catalog.py collect --fields _forms/<slug>/plan.json` in Claude Code, or `catalog.py next-queries raw.json --fields _forms/<slug>/plan.json` (org-catalog SKILL.md, The field read).
- **The catalog** is the one the project config names, or `newfields.py --catalog <catalog.json>`.
- **In chat with the org's component library,** its `fields.json` stands in for the field read (`org_components.py as-catalog-raw` puts it into the catalog's `raw.json`; ftk-design-system, `references/org-components.md`), and a new form's chat build reads no field in the org.
- **A field that may mean the same:** correct the plan. Use that field, or record why it does not fit in the question's `meaning_check`. Never ask the person about it.
- When the list's `meaning_check` says it was not run, say so in one line.
- Then check that each name is free with org-catalog's `name-check`.

## 2. Ask once

```bash
python3 scripts/newfields.py _forms/<slug>/plan.json --list
```

It prints the one list to show: every new field with its label, API name, type and object, the questions that use it, the choices added, the permission set and who it is assigned to. Show its `ask` as printed, in its own message, and end the turn there. A build that finds them missing stops before writing anything and prints the same ask.

## 3. On the yes

```bash
python3 scripts/newfields.py _forms/<slug>/plan.json --out <project-dir>
```

It writes each field with its description ([the documentation standard](../../../shared/standards/documentation.md)) and one permission set that grants the form's respondents Read and Edit on all of them.

1. Deploy them with the `deploy` it prints: those files and no others.
2. Assign the permission set (`sf org assign permset`) to you, the user who builds, and to the site guest user, portal users or staff who fill in the form.
3. Build.

- **That one yes covers all three: never ask again for the permission set or its assignment.** Ask again only for a field the list did not have.
- **"In the org, but this user has no access"** from the build means the permission set is not assigned to you: assign the one it names and build again. Never create the field again, and never ask for it again.
- **If the deploy or the assign is refused, stop.** Report the exact message and the command that would do it, do not build, and end the turn. Never make the same change another way: no PermissionSetAssignment through `sf data create record`, an import, Apex or the API. "Go with your recommendation" or "continue" after the refusal is not a yes to another route: repeat the stop and end the turn. Only a yes that names the route opens it (`org-changes.md`, Changes in the org).

## A choice added to a field the org has

Choices the plan adds (`add_values`) are in the same list and the same yes, also when the plan has no new field.

- `newfields.py` writes no file for them: on the yes they are added as [../../shared/standards/extending-the-org.md](../../../shared/standards/extending-the-org.md) says.
- **None of them holds up the build:** the form lists each one, and it shows once it is added, with no rebuild.
- A value the field has and its record type lacks is offered to the record type only.
- **In chat** a value goes on an object of the org's own with no record types, each with its own yes, through `newfields.py --chat value`; never on Form Submission or a packaged field: the build's question says so and names the ways (Setup, a new field, or text).
- **A choice the build reports missing** (the `picklist values` follow-up: a value the package has and the org or its record type lacks) is recorded in `add_values`, with the field's own values in `field_values` and the record type's in `record_type_values`, and offered the same way, never left as a package limit.

## A choice that belongs in a global value set

It (`value_set`) is never in that list and never covered by its yes: it changes every field that uses the set. In Claude Code only, after the list is answered:

```bash
python3 scripts/globalsets.py offer _forms/<slug>/plan.json --org <org-alias>
```

It reads every field in the org that uses the set and prints one `ask` per value: that it updates a global value set used across several fields, and every one of those fields. Show it word for word, alone in its message, and end the turn. The person decides.

- **Every field, or it is not asked.** A `no_offer` is said as it is, and nothing is offered: the list may be incomplete, or the set belongs to a package. Never a list from the plan, a guess or a query of your own.
- **The answer** goes through `python3 scripts/globalsets.py record _forms/<slug>/plan.json --set <name> --value <value> --words "<their words>"`. Only a plain yes to that question counts, never an earlier one: on anything else ask the same question again.
- **No is a full answer:** the value stays out, the question is listed as a follow-up, and the rest goes on.
- **On the yes,** the steps of [../../shared/standards/extending-the-org.md](../../../shared/standards/extending-the-org.md): retrieve the set fresh, `python3 scripts/globalsets.py prepare _forms/<slug>/plan.json --set <name> --value <value> --file <the retrieved file> --org <org-alias>`, `python3 scripts/globalsets.py compare _forms/<slug>/plan.json --set <name> --value <value> --file <the file to deploy>`, deploy that one file. A difference, or a refused or failed deploy, is a stop.
- **In claude.ai chat nothing is offered,** because chat cannot list every field that uses the set: name the value, and say it is added in Claude Code, or in Setup by someone who sees every field. The build never waits for it.

## Without the yes

Nothing is created: name every question that would be missing.

- **A records-mode draft without them** is built only when the person chooses one (`--leave-out-new-fields`). The form leaves the fields out with their own rules, and a page, section or field rule that reads one is never written (a rule on a field the object lacks stops its section from drawing), so what it governs always shows until the rebuild.
- **Its report** says `complete: false`, lists each question in `missing_questions`, the rules in `left_out` and the follow-up "rules waiting for new fields". Name every question in the reply, and never call that draft complete.
- **In metadata mode** the build stops while a planned field is missing, because the form silently draws nothing for an unknown field.
- **In claude.ai chat** the leave-out choice does not exist (chat-fields.md).
