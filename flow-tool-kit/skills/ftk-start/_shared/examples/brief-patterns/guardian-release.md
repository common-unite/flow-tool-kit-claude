# Pattern: a release the guardian also signs

The worked example for a youth program whose applicant signs a release, and whose parent or guardian signs too when the applicant is under 18. Names and text are invented. The capture is [guardian-release-capture.json](guardian-release-capture.json).

**The brief:** "Lakeside Camp, July 7 to August 15, Tuesdays and Thursdays. Page 1: the participant's details. Page 2: the liability and photo releases and a signature. If the participant is under 18, a parent or guardian signs there too."

## Page 1: Participant Details

| Section | Fields | Targets |
|---|---|---|
| About the Participant | First Name, Last Name, Email, Phone, Date of Birth | Contact 1 block; the date of birth is `Contact1_Birthdate__c`, with Trigger Formula Recalculations on (`"config": {"triggerFormulaRecalculation__c": true}` on the plan field), because the age rule reads it |
| Home Address | one Address component | The mailing block. County is suggested in its own section beside it |

## Page 2: Release and Signature

| Section | Fields | Targets | Shown |
|---|---|---|---|
| Liability Release | the text in full, one attestation | `Liability_Waiver_Agreement__c` | always |
| Photo and Video Release | the text in full, one attestation | `Photo_Video_Consent__c` | always |
| Participant Signature | printed name, date, signature pad | `Electronic_Signature_Print__c`, `Electronic_Signature_Date__c`, `Electronic_Signature__c` | always |
| Parent or Guardian | First and Last Name, Email, Phone, Relationship | Contact 2 block | Age rule |
| Parent or Guardian Release and Signature | their own two attestations, printed name, date, signature pad | `Guardian_Liability_Waiver__c`, `Guardian_Photo_Video_Consent__c`, `Guardian_Signature_Print__c`, `Guardian_Signature_Date__c`, `Guardian_Signature__c`: new fields, listed in `questions` | Age rule |

The age rule, on both guardian sections:

```json
{"label": "Participant is under 18", "type": "AND", "conditions": [
  {"field": "FlowToolKit__Contact1_Age_Calculated__c", "operator": "NOTBLANK"},
  {"field": "FlowToolKit__Contact1_Age_Calculated__c", "operator": "<", "value": "18"}]}
```

In the capture the same rule is each guardian section's `"show_when": "Date of Birth::under 18"` (two sections, two source rules, so the plan's two rules match the source's count).

## What it shows

- **The guardian becomes a Contact.** The Parent or Guardian section maps to the Contact 2 block, and `Conversion_Rules__c` includes `Contact2`. Only the signature and consents stay on the submission.
- **Two signers, no shared field.** The guardian's answers never land on the participant's signature or consent fields.
- **The guardian signs on page 2.** No emailed link and no second form: nothing goes off the form unless the person asks for it.
- **The dates are the client's.** "July 7 to August 15" is on the form as written. A weekday that does not fit is listed with the draft's assumptions, never asked and never a placeholder in its place.
- **Nothing the standards do not confirm is offered.**
