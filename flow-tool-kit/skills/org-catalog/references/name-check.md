# Meaning check, then name check, before any new field

## With a library, no catalog

Both commands below read a catalog, never a library. With the org's component library, answer from its `project/fields.json`, the object's own `fields`, with no read of the org:

- **Meaning:** a field whose label or help text asks the same is the answer. Name it and recommend it.
- **Name:** the name is there: it exists, reuse it. The same name is there with `FlowToolKit__` before it: a `twin`, never created. Neither: say it is not among the library's fields, with the library's age.
- **An object the file does not list** was not read. Say so, and offer the resync; never "it has no such field".

## The meaning check

Does a field that means the same already exist? Run it for each question before any field is planned or created, on any object:

```bash
python3 scripts/catalog.py meaning-check ftk-catalog/<customer>/catalog.json --object Form_Submission__c \
  --label "Preferred language" --intent "the applicant's language" --type picklist
python3 scripts/catalog.py meaning-check ftk-catalog/<customer>/catalog.json --plan plan.json
```

| Answer | Exit | Do |
|---|---|---|
| `reuse` | 4 | Use the field it names. Say it and why, in the plan and the reply: "Status: the standard Status field, same meaning, so no new field." |
| `slot` | 8 | No field means it, but a packaged answer slot of the right type holds it (Yes/No Question, Text Question). Use it, or say why the answer needs a field of its own |
| `choose` | 7 | Fields that may mean the same. Use one, or say why each does not fit: wrong type, wrong values, a different meaning |
| `none` | 0 | A new field is right. Check its name (below) |
| `unknown` | 6 | The object's fields are not in the catalog yet, so nothing was checked. Run the field read for it (SKILL.md, What is read later), then check again |

- **Contact1 and Contact2 are two people.** The pair is never reported as duplicates; the answer is the right person's field, the applicant being Contact1. `--person 2` (or words such as "alternate" or "emergency contact") asks about the other person.
- **Standard first:** a Status or Stage question is the object's standard Status or Stage field. Form Submission's own Status is the package's and never holds an answer.
- **Types are read, values are not.** A picklist answer says to check its values on the record type the form uses; a missing value is added to the field, with a yes, and is no reason for a new field.
- **The parts of compound fields are fields too.** FieldDefinition lists Name and MailingAddress and never FirstName or MailingStreet, so the catalog adds them to `fields_index`, each with its `compound_parent`, and with `needs` when the org has it only with a setting on (MiddleName, MailingStateCode).
- **Descriptions** of the org's own fields are matched too when the catalog was collected in Claude Code; in chat the match is on labels and API names.
- **In a plan**, a new field's question records each candidate ruled out, or `--plan` fails (exit 1): `"meaning_check": {"rejected": [{"field": "FlowToolKit__Quantity__c", "why": "a different meaning: one count, and this form has three"}]}`.

## The name check

Then, before any skill creates a field on Form Submission (or any object the catalog read), check the name:

```bash
python3 scripts/catalog.py name-check ftk-catalog/<customer>/catalog.json --object Form_Submission__c --field Shirt_Size__c
```

It answers `free`, `exists` (reuse it), or `twin`: a name that matches a packaged Form Submission field without its prefix, such as your Submitted_By__c beside FlowToolKit__Submitted_By__c. The Conversion Setup action leaves such a field out of the record it hands a flow, because inside the package the bare name means the packaged field; never create one, and read an existing one with your own Get Records.

Field existence comes from FieldDefinition (Tooling API) or a metadata list of CustomField, never from a describe: a describe silently leaves out any field the running user cannot read, so a field you cannot see looks like a field that does not exist.
