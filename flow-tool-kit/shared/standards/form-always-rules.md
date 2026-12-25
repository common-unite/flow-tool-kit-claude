# Always rules: signatures, a second signer, ages and facts

These hold on every form, whatever its type ([form-type-rules.md](form-type-rules.md)), the original look included, whoever fills it in.

## Signatures

- **A source signature is never dropped, and never becomes something else.** When the source has a signature line, the plan has the built-in signature from the start, whoever keys the form in: staff entering signed paper forms changes nothing. Never offer a "signed paper form received" box, an upload of the signed page or a typed name in its place.
- **The signature is required**, guardian's included, as an assumption listed with the draft; only a source that says it is optional, or the person's own answer, changes it. It is never asked.
- **A signature inside a block the form drops** (a card payment block) stays: it moves to its own last section.
- **A signature in the source is the built-in signature.** A signature line, "electronic signature" or "type your name to sign" becomes one section with Printed Name (`Electronic_Signature_Print__c`), Date (`Electronic_Signature_Date__c`) and the signature pad (`Electronic_Signature__c`, control `SignaturePad`), in that order, never a typed name alone (form-design's check stops on it).
  - Its "I certify" statement is one attestation: the statement is the card's text, and a label it already opens with is not repeated as a title.
- **Never add a certification statement or a signature nobody asked for (Q59).** Either goes on a form only when the source has it or the person asked, in either look, not from a form type or a catalog form (Q53). "They sign at the end" asks the signature, not a statement, and nothing more is asked. The plan check refuses one added unasked, and build-template leaves it out while the question is unanswered, and its own question names it.
  - An application, grant or registration with neither is asked once, on the For you to decide board and in the run's closing lines: "Do you want to add a certification statement and signature?" It is not drawn on a page, in either look.

## A parent, guardian or co-signer

- **A parent, guardian or co-signer beside the respondent is Contact 2, with their own signature and consent fields.** Their name, email, phone and relationship are the packaged Contact 2 block (`Contact2_First_Name__c`, `Contact2_Last_Name__c`, `Contact2_Email__c`, `Contact2_Phone__c`, `Contact2_Relationship_to_Contact1__c`), never new submission fields.
- **They become a Contact.** On a paid edition the section is a Contact form whose Form Template Mapping fills that block, on a free one a Form Submission form, and `Conversion_Rules__c` includes `Contact2` either way, with Contact 2 Add to Account only when the Account is their household, never a school or referring organization. Saying the guardian's details stay on the submission is wrong.
- **Their signature and consents are new fields,** because the package has none for Contact 2: named for the role and listed in `questions` like any new field: `Guardian_Signature__c` (Rich Text, control SignaturePad), `Guardian_Signature_Print__c`, `Guardian_Signature_Date__c`, `Guardian_Liability_Waiver__c`, `Guardian_Photo_Video_Consent__c`, `Guardian_Consent__c`.
  - They never write the respondent's `Electronic_Signature*`, waiver or consent fields: both answer on one submission, so the second would replace the first. A form draws as many signature pads as it has Rich Text fields for them.
- **When the parent is the only person who signs,** theirs is the built-in signature; when someone else on the form agrees to something too, the parent's agreements stay on the Guardian consent fields.
- **The guardian signs on the form.** When the brief or source says a guardian signs if the respondent is under 18, the guardian's section goes on that page, shown by the age rule. Nothing moves off the form (an emailed link, a second form) unless the person asks for it.

## Ages

- **An under-18 rule is Age (Calculated) less than 18, everywhere.** Every age rule ("under 18", "18 or older", "65 and over") reads the package's calculated age of the person it is about, `FlowToolKit__Contact1_Age_Calculated__c` (or `FlowToolKit__Contact2_Age_Calculated__c`), a formula on that person's birthdate that stays right every day.
- **Two conditions joined by AND:** the age `NOTBLANK`, and the age `<` `18`. An empty number compares as 0, so without the first the section shows before the birthdate is answered.
- **The birthdate question** is `Contact1_Birthdate__c`, or a Contact form's Birthdate mapped to it, with Trigger Formula Recalculations on (the plan field's `"config": {"triggerFormulaRecalculation__c": true}`), or the age does not change until the form is saved.
- Never a birthdate compared with a date fixed on the day of the build, a deadline or a program date, and never an extra "Are you under 18?" question beside the date of birth; a question the source itself asks stays.

## Facts, County and what is documented

- **The client's facts stay as written.** Dates, amounts, times and names are copied from the brief or the source, never replaced with a placeholder. A suspected mistake ("July 7 is not a Tuesday in 2027") is kept as written and listed with the draft's assumptions, for the person to correct; it is never asked.
- **County sits in its own section beside the address,** and only when the source form has it or the person asks for it: it is not added or suggested by default.
- **Offer only what is documented.** A recommended option is something these standards, the references or the package's own notes say Flow Tool Kit does. If the person asks for something they do not cover, say it is not confirmed and what would have to be checked. Never propose it.
