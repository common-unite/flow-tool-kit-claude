# Reuse first, then extend the org

A form runs in a Salesforce org, and an org can be extended to reach any goal. Two rules follow. A field that already means the same is used before a new one is made, and a missing piece is added to the org rather than dropped, swapped for something close, or reported as a limit.

**"The package lacks X" is never the end of a reply.** Say how the org can be extended to reach the goal, and offer it.

## 1. Before any new field: the meaning check

Whatever skill plans or creates a field, on any object, first asks whether one already means the same:

```bash
python3 scripts/catalog.py meaning-check <catalog.json> --object Form_Submission__c --label "Preferred language" --type picklist
python3 scripts/catalog.py meaning-check <catalog.json> --plan plan.json    # every new field a plan proposes
```

That is org-catalog's command. build-form-component, build-custom-lwc, form-design and build-template run the same check as `fieldmeaning.py` in the plugin's shared `lib` folder (the same arguments, without `meaning-check`).

| Order | Where it looks | Example |
|---|---|---|
| 1 | The object's standard fields | A Status or Stage question is the standard `Status` (or an Opportunity's `StageName`), never a new `Status__c` |
| 2 | The packaged Flow Tool Kit fields | The applicant's language is `Contact1_Preferred_Language__c`; a ticket total is `Quantity__c` with `Total_Amount__c`; a Yes or No question has a Yes/No Question field |
| 3 | The org's own custom fields on that object | Matched on label, API name and description words |

- **Say the choice and the reason**, in the plan and in the reply: "Status: the standard Status field, same meaning, so no new field."
- **A new field only when no candidate fits.** Record why each one does not on the question, `"meaning_check": {"rejected": [{"field": "FlowToolKit__Total_Amount__c", "why": "a different meaning: one price, and this form has three"}]}`. The fair reasons are a wrong type, a wrong set of values that cannot be added to, and a different meaning. The one list of new fields shown before the yes holds only fields that passed.
- **Contact1 and Contact2 are two people**, never duplicates of each other. The applicant is Contact1.
- `name-check` follows it: it says whether the new name is free, and nothing about meaning.
- With no org read, say in one line that the check was not run, and mark the field `verify`.

## 2. What a skill may extend

| What is missing | What is added | How |
|---|---|---|
| A choice the question offers ("Prefer to self-describe", a Master's degree, Parent as a relationship) | The value, on the field and on each record type the form uses. Standard, packaged and custom picklists all take added values | Claude Code: a source deploy of the field's own retrieved file, never a field file written from scratch, and only as the steps under this table say. From chat only when that route is on (the org connector standard, Chat's routes). Refused, or not from chat yet: the person adds it in Setup (Object Manager, the field's values, then the record type's). Use the org's own field instead when its values already fit |
| A field for a question, a multi-select included | A field on Form Submission, another Flow Tool Kit object or the record's own object, after the meaning check | build-template's `newfields.py`, in chat too (its requests go through the connector, in the one yes to the whole build), or a source deploy |
| A field whose values fit (a donation's How often is not the Never to Always Frequency Question) | A field with the right values, never a field whose values do not match | The same |
| A way to tell records apart (which Accounts are counties) | A field or a record type on that object (a County checkbox, an Account Type value), and the filter reads it | A source deploy. Never match on a name that happens to end in the right word |
| Different conversion or prefill behavior | An override or a clone of the packaged flow | new-mapping-flow |
| An org setting (the Default Workflow User, Deliverability) | The setting, or the exact Setup step for the person | Named before the step that needs it |

**Adding a value to a picklist: the deploy can drop values.** A source deploy of a field's file or a record type's file replaces its whole value list, so a file retrieved earlier drops every value added in the org since. That is the risk these steps are for; the deploy itself has not been tried in an org yet, so the first one is done in a scratch org or a sandbox.

1. **Retrieve fresh, right before the deploy:** the field, and the record type the form uses. Never a file from an earlier turn, from the project or from another org.
2. **Look at where the values are.** The file holds only `valueSetName`: the values are in a global value set. An edit of the field's file adds nothing; the value goes in the GlobalValueSet, and only as the next part says.
3. **Keep a copy of each retrieved file, and add only the approved value** to the other. A value the field has and the record type lacks: the record type's file only. Restricted or not, the value is added: a restricted picklist refuses a value that is not on it, and a form offers only the values the field has.
4. **Compare each copy with the file to be deployed** (`diff`). Anything but the added value differs, or a value is missing: stop, deploy nothing, and say what differs.
5. **Deploy those files and nothing else.** Afterwards read the values back and record them (`field_values`, `record_type_values`). A refusal or a failure is a stop.

**A global value set is its own yes.** A value added to one reaches every field that uses the set. In Claude Code, build-template's `globalsets.py` offers it; nothing else does, and no skill edits a set on its own.

- **Tell them plainly, name every field, ask on its own.** The question says it updates a global value set used across several fields, names each of them (object and label), and asks "Are you sure you want to add this value?". It is alone in its message, never in the list of new fields, and no other yes covers it. The partner decides; we make sure they know.
- **Every field, or no question.** The fields come from the org, read fresh across every object. A read that fails or cannot be shown to be complete: say the list may be incomplete and offer nothing. A package's set: say the org does not change it and offer nothing.
- **A vague go-ahead is not a yes, and no is a full answer.** On a no the value stays out, the question is listed as a follow-up, and the rest goes on.
- **The write:** `sf project retrieve start --metadata "GlobalValueSet:<name>"` right before, `globalsets.py prepare` (it keeps a copy, reads the fields again and adds only that value), `globalsets.py compare`, then `sf project deploy start --source-dir <that one file>`. Anything but the added value differs, or the fields are not the ones they said yes to: stop. A refused or failed deploy is a stop. Afterwards offer the value to the record type the form uses, where it lacks it.
- **A draft is never held up by it.** form-design says in the plan that the value goes in a global value set; nothing is asked before the build. In claude.ai chat nothing is offered, because chat cannot list every field that uses the set: name the value, and say it is added in Claude Code, or in Setup by someone who sees every field (the org connector standard, Chat's routes).

This deploy has not been tried in an org yet either.

- **Never substitute silently.** Mother and Father are not Parent; a generic text slot is not a multi-select. Offer the extension.
- **On a form, none of this is asked before the draft or after it** ([asking.md](asking.md), Draft first). Each gap is taken as its recommendation: the field that already means the same, the choice added (`add_values` on the question), the new field with its reason. Each is one line of the assumptions, and the one list waits for the build. The Anonymous offer (section 3) reads the same way under a draft: A is drawn, and said in a line.
- **Nothing here is done without a yes.** List every change in one list and ask once, in its own message ([org-changes.md](org-changes.md), Changes in the org). In claude.ai chat each change is its own question, and only a route that is on is offered (the org connector standard, Chat's routes).
- **A packaged component or flow is never edited.** A packaged picklist takes new values (in Setup or by Claude Code's deploy, never from chat), a packaged flow is overridden or cloned, and a component is extended into a new version.

## 3. Anonymous: what the package does, and what people usually mean

The packaged **Anonymous** field (`FlowToolKit__Anonymous__c`) is for a survey nobody should be able to trace. When it is checked, the save clears the names, emails, phones and addresses and the links to a Contact or Account, sets the last names and the company to Anonymous, and the conversion creates no Contact, Account or Lead of their own. Unchecking it later brings nothing back.

"List my gift as anonymous" is usually a different goal: record the donor, and do not name them in public. Say the difference in one line, then offer the extension:

> The packaged Anonymous field would erase who the donor is, so the gift could not be recorded against them. To keep the donor and leave them off public lists, I recommend a checkbox, Do Not List Publicly, saved on the Opportunity (or the Contact, for every gift). A. Add that checkbox (recommended) B. Use the packaged Anonymous field: no donor is recorded C. Change what Anonymous does with an override of the conversion flow

The meaning check runs on that checkbox like any other: an existing field with the same meaning is used first.
