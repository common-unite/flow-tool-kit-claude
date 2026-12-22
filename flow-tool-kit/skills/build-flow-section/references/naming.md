# Build Flow Section: names and descriptions

Step 3. From [../../shared/standards/documentation.md](../../../shared/standards/documentation.md) section 2, applied to Flow Sections:

- Label `Form Section | <What it does>` (Form Section | Household Contact Picker), API name `Form_Section_<What_It_Does>`. Every Flow Section then sorts together in the Flows list, beside the `Form | ` flows. Name it for its purpose, not for one form, so another template can use it.
- Screens `Pascal_Snake` with no `_Screen` suffix; every decision labelled `Switch` with the meaning in its outcome labels; Get Records `get<WhatItReturns>`; assignments `Assign_*` or `Set_*`; your own variables `Pascal_Snake` with no type prefix.
- **The contract variables keep their exact names** (`record`, `recordId`, `relatedRecords`, `review`, `buttonLabel_Back`, `buttonLabel_Next`, `buttonLabel_Finish`, `buttonLabel_SaveProgress`, `stage`, `section`, `buttonTriggerName`, `hidePageButtons`, `isValid`, `buttonClickedLabel`). The form finds them by name and type; renaming one silently disconnects it.
- **Descriptions on everything** when you create it: the flow (what it does, where it runs, what it hands back, what to edit to change it), every element, variable, formula and choice set. Summary first, written for the admin who opens it next, no issue numbers, no history, no em-dashes.
