# What already runs, and what goes with the files

Read before saying anything about what a form converts today, and again before a new flow is handed over. Two scripts carry it: `scripts/submission_automations.py` (the read) and `scripts/hand_over.py` (the words that go with the files).

## What runs today

A form's count ("4 of 18 fields reach the Contact") says what its own mapping carries. It never says what the org makes. A flow with any name can be on for Form Submission and make a Contact from every submission, so **until the read below has printed its report, say nothing about what is, or is not, created today.**

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/asking.md](../../../shared/standards/asking.md), Which surface this is).

| Where | Run |
|---|---|
| Claude Code, with the Salesforce CLI signed in | `python3 scripts/submission_automations.py --object Contact --template <Form Template Id> --org <org-alias> --out automations.json` |
| Chat, through the Salesforce connector | The same without `--org`. It prints the reads, each with its key: run each through the connector, save what came back under its key in one JSON file, with `taken_at` as printed (the report's age counts from it), and run it again with `--rows reads.json`. Two to four rounds, more when what it finds sets off more. Names that are null or empty may be left out of what is saved; nothing else may |

Leave `--template` out only when the form is not in the org yet: it reads the form's conversion rules and matching rules.

- **What it lists:** every active flow that starts by itself on Form Submission, on an object that looks up to it, on its conversion event, or on an object of the org's own that one of those flows, a trigger or a class creates, whatever its name and whoever's it is; process builders; Apex triggers on the same objects, with the classes they call; and the conversion rules of the template and of its Repeater and Table sections. Each with when it runs, what it creates or updates, and whether it looks for an existing record first.
- **Not read is said, never left out.** A managed flow or class that hides its contents, a refused read, an object this user cannot see: each is named with its reason. While one is, the words are "Nothing I could read makes a Contact, but these were not read", never "nothing gets created".
- **A list that could not be read** (the flows, the triggers) stops it: say so, and say nothing about what converts today.
- **Say its first line in the reply,** as printed, beside the count. `mapping_coverage.py` and `mapping_plan.py` take the report too (`--automations`), and then count the answers an active flow already carries.

## An overlap is the person's choice

When something that is on makes the same record as the new flow, one submission can make two. `hand_over.py` names it and asks what should happen to it: change it, turn it off, or keep both. For a step of the packaged conversion, the rule or section it runs for is no overlap; a rule for another person or other rows is named as going on beside it; any other rule that makes the same record is asked about like a flow. **This skill never turns off, changes or deletes the other flow by itself**, and never calls the new flow ready before that is answered. A change to it that the person chooses is its own yes ([../../shared/standards/asking.md](../../../shared/standards/asking.md), Changes in the org).

**A condition that carries.** What keeps the other flow off this form has to be true in a sandbox, in production and in the next org, so it tests a setting, never a record Id and never the template's title:

| The new flow | The other flow goes on only when | Why |
|---|---|---|
| A step of the packaged conversion | `{!$Record.FlowToolKit__Form_Template__r.FlowToolKit__Conversion_Type__c}` equals `Bypass` | Every form that converts through Flow Tool Kit is left alone, this one included. So is a submission with no Form Template |
| Its own record-triggered flow | `NOT(INCLUDES({!$Record.FlowToolKit__Form_Template__r.FlowToolKit__Data_Conversion_Tag_s__c}, '<a value for this form>'))` | Data Conversion Tag(s) on the Form Template is there for the org's own automation. Read it from the template: the package does not copy it onto the submission by itself |

A Form Template has no API name field, so none is ever suggested. The script offers a setting only when the org's Form Template has it; otherwise a checkbox of the org's own or a custom metadata value.

## The risk of every matching rule

Every rule that decides "this is the same person" can be wrong both ways, for the person who fills in the form as much as for the attendees on it. `hand_over.py` prints one line for each: every Get Records the flow matches with, every Duplicate Check, and the matching rules set on the template and on each section. Say them all. A create with no matching gets its line too.

## The files, with their steps

```bash
python3 scripts/hand_over.py <Flow_Api_Name>.flow-meta.xml [other files] --automations automations.json --org-alias <org-alias> [--runs-for <where>]
```

**Where a conversion step runs.** `--runs-for Contact1` is a conversion rule of the form: the flow is chosen on the Form Template. `--runs-for "Attendees"` is a Repeater or Table section: the flow is chosen on that section (Conversion Map Flow, under its Conversion Rule), and one chosen on the Form Template never runs for its rows. With several files, `<Flow_Api_Name>=<where>`. The script stops and lists the places when the form has more than one it could be; the design says which, so answer it yourself.

It stops, and nothing is handed over, while the read of the org is missing, failed or over a day old, while a record Id is written into the flow, or while the file is not a draft. Otherwise give the files and say what it prints, word for word, in the same reply: what already runs with the choice, the matching risks, and each step with its exact `sf` command, from an empty folder to a tested flow and how to undo it. "Deploy them from Claude Code" is never the whole hand-over, and nobody has to ask for the commands. In Claude Code, with the CLI signed in, say the first two parts, and run the steps yourself after the yes that names the org.

When chat saved the flow as a draft instead ([flow-save-api.md](flow-save-api.md)), the first two parts are still said before turning it on is offered.
