# Common mistakes

Read when a run went wrong or the person corrects a step.

| Mistake | Instead |
|---|---|
| Asking how many pages or rules the form has | Read them and show them for correction |
| Drawing the canvas with the read never shown | Show the counts first: with the look question, or in the first canvas's reply when the look is said |
| Asking "Is that read right?", beside the look or on its own | The counts as a statement; the first canvas is the check |
| A "signed paper form received" box because staff key the form in | The source signs, so plan the built-in signature ([../../shared/standards/form-always-rules.md](../../../shared/standards/form-always-rules.md), Signatures) |
| A guardian writing the applicant's signature or consent fields | The guardian is Contact 2, with signature and consent fields of their own |
| An emergency contact on generic slots, or references as numbered fields | Each source section is matched to the common sections first (`formmigrate/commonsections.py`, the design system's `patterns/`): the emergency contact is Contact 2, references are one Repeater's row; the source keeps its questions, wording and order |
| An under-18 rule on a birthdate and a fixed date, or a new "Are you under 18?" question | Age (Calculated) less than 18 |
| Declaring `none_exist` for something nobody read | `not_captured`, named in the confirmation |
| Asking the edition again when the project config has it | Read `flow-tool-kit.json` |
| Treating names from the shipped list as checked | Rows stay Verify In Org until an org is read |
| A custom LWC where a formula would do | Lowest rung first; explain why a rung does not fit before climbing |
| Treating a blank row in the mappings file as accepted | Blank means not reviewed |
| A new field because a packaged picklist lacks values | Add the values in this org, when the field otherwise fits |
| Asking to create or deploy new fields, or writing a field file, from here | Name each new field in the plan; build-template makes the one ask and its `newfields.py` writes the files |
