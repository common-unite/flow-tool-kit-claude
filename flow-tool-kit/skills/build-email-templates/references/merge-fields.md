# Merge fields

Write merges in `plan.json` as `{{Field__c}}`; `emailbuild.py` writes the Lightning form into the template. Verified by rendering built templates in an org with the package's own render step.

| Written in the plan | In the template | What it shows |
|---|---|---|
| `{{FlowToolKit__Contact1_First_Name__c}}` | `{{{FlowToolKit__Form_Submission__c.FlowToolKit__Contact1_First_Name__c}}}` | A packaged Form Submission field: what the respondent typed |
| `{{Project_Title__c}}` | `{{{FlowToolKit__Form_Submission__c.Project_Title__c}}}` | The org's own Form Submission field |
| `{{Name}}` | `{{{FlowToolKit__Form_Submission__c.Name}}}` | The submission number, such as 000123 |
| `{{Recipient.FirstName}}` | `{{{Recipient.FirstName}}}` | The Contact or Lead the email renders against (the converted record, not the typed answer) |
| `{{FlowToolKit__Internal_Resume_Link__c}}` | `{{{FlowToolKit__Form_Submission__c.FlowToolKit__Internal_Resume_Link__c}}}` | Save Progress Resume Link: the single-use link back to a saved form |

## Rules

- **Direct Form Submission fields only.** A Lightning template cannot follow a relationship: `{{Form_Template__r.Name}}` or `{{Contact_1__r.Email}}` is refused when the template is saved ("The merge field ... doesn't look right"). The build stops on it before anything reaches the org. Write the form's name into the copy, or copy the value onto a Form Submission field first.
- **Every merged field must exist in the org.** `emailbuild.py` checks each one against the org's Form Submission fields (from org-catalog's catalog or the org context) and stops on a name it does not find.
- **The resume link** is only for the Save Progress, stages resume and start emails. In a confirmation it is blank (the link ends on submit). It arrived in Flow Tool Kit 5.3; on an older version the build stops and says to upgrade. Never build a link by hand with `pv9` or `recordId`.
- **`Recipient.*`** works in the confirmation (Contact 1 or Lead 1), the Save Progress email (Contact 1) and the stages email (a portal Contact, Contact 1 or the owner). Never in a staff notification: it renders with no recipient.
- **Dates, numbers and currency** render in the format of the user the email is rendered as: a Submission Date shows as `11/17/2026, 9:16 PM` for a US-English user. Do not add a currency symbol before a currency merge; check the test email for the exact format and write the words around it.
- **Blank answers** render as nothing. Write sentences that still read well when an optional answer is empty, or merge only required answers.
- **No field names in the words a respondent reads**, no em-dashes, and no `[placeholder]` left when building: the build stops on all three.

## Several choices in one answer

Salesforce keeps the answer to a multi-select picklist as one text, `Composting;Seed Starting`, and the merge prints it like that: a Lightning template only puts a value in, and the package has no field that holds the list. What Salesforce documents for it is a formula field with one `INCLUDES` for each choice (Knowledge article 000381324). So for each such answer an email merges, the build:

- merges `<Field>_List__c` instead, a Text formula on Form Submission that shows the choices with a comma between them (a semicolon and a space when a choice has a comma in it), and shows that in the preview. A long name is cut, and a cut name, or one two answers would share (`FlowToolKit__Topics__c` and the org's own `Topics__c`), carries six characters of its own (`Topics_7bb5b0_List__c`): one field never shows two answers;
- writes the field and a permission set with Read on it alone, `<Form>_Email_Fields`, or `_2` and on when the org has a set by that name. Whoever the email is rendered as needs it: Salesforce leaves out a field that user cannot read. The one question about the email names both, from chat and in `ask --step deploy`;
- **one on each line**, when that is what they asked (`"choices_as": "lines"`): merges `<Field>_Lines__c` instead, the same formula with `BR()` after each choice, so a choice more never takes a field more. Write the merge at the end of its paragraph ("You signed up for: {{Topics__c}}"): the first choice starts a line of its own, and a full stop after it is dropped. Never in a subject or heading: the build stops. `BR()` is Salesforce's line break for a text formula.

  **Proven by a render:** the field and the template as this build makes them, rendered in an org with the call the package renders with (`Messaging.renderStoredEmailTemplate`), with and without a recipient, gave `You signed up for:<br />Composting Basics<br>Fruit Tree Pruning &amp; Care<br></p>`: real line breaks, no `_BR_ENCODED_`, no `&lt;br&gt;`, and nothing for a choice not picked.

  It was rendered, not sent, and no submission there had such an answer, so another field's value stood in for the two picks. A query of the field returns that same HTML (`<br>`, `&amp;`), which is not a fault. `emailbuild.py verify` still fails an email whose break shows as text; then `"list"`, and build again;
- names a list field the org has already, in the first reply and in the question: the same kind is used as it is, the other kind stays as it is and this email gets its own, since changing a field's formula changes every email that shows it;
- lists the choices in the form's own order, in the formula and in the preview: the question's `options` in the plan, else the order the field was set up with;
- uses the field again when the org has it, in the order its formula has, which is read so that the preview has it too (not read, or not a formula of this plugin's shape: a warning says the preview's order is not verified). A choice added to the picklist later shows only once it is added to the formula: the field's description says so.

**No new field wanted** (`--no-list-field`), a formula over 3,900 characters, another field by that name, or choices that were not read: the email keeps the stored text, says "(a semicolon separates each choice)" beside it, and the build warns why. `choices_note` in the email holds those words in another language. In a subject or heading there is no such note: move the merge into the body. If the org refuses the formula (its compiled size has a limit of its own), nothing after it is made: build with `--no-list-field` and ask again.

## What a phrase names

`--show` takes the person's own words. They name what is shown and nothing besides; where they fit nothing or several things, the command says so and it is asked.

| Words | What they give | Asked when |
|---|---|---|
| A question, alone or with its section ("the helper's first name") | That question. Every word that tells it from another counts: first, last, middle, preferred, home, mobile, mailing | None has all the words, or several do |
| A whole name ("the helper's name") | The first and the last name of that one person | Several people fit; a middle or preferred name is given only when it is named |
| A whole address ("address", "the mailing address") | Every part of that one address, also where one part is labelled Address | Several addresses fit, or there is no evidence of one |
| Part of an address ("street address", "the address line", "the mailing city and zip") | Those parts only | Several addresses have it |
| A phone ("the helper's phone", "mobile phone") | That one number, never an extension or a country code with it | Several fit |
| A date | The one question with those words. A month, a day and a year asked apart are three questions, each named by itself | Several fit |

An address is known by a street or address line, by a part of the package's Address component, or by a city and a postal code together. "Code" counts as its postal code only right after its city or
state where it has no other, and "Unit" only right after its street; one of them anywhere else beside it is asked about.

## Sample values for the preview

`emails.sample_merge` maps each merge to a realistic invented value for the preview and the review canvas (`"FlowToolKit__Contact1_First_Name__c": "Jordan"`). A merge with no sample shows as its label in brackets, which tells the reviewer a value goes there.
