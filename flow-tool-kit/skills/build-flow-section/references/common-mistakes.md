# Build Flow Section: common mistakes

Read this before reporting a Flow Section done. Each row is a mistake seen on a real build and what to do instead. The traps, each with its symptom and fix: [pitfalls.md](pitfalls.md).

| Mistake | Instead |
|---|---|
| Building a Flow Section for something a control, formula or rule can do | Native first, and state why it is not enough |
| Setting values on `record` and returning it on a version before 5.3 | Set them on `New_Values` and assign `record = New_Values` last; it is safe on every version |
| A typed Back, Save Progress or Finish label | Bind it to its `buttonLabel_` variable; the form routes the finish by label, and an unknown label always moves forward |
| A finish path that never sets `buttonClickedLabel` | Set it from the buttons component on every path; without it the page ignores the finish and shows a spinner |
| A guest shown a System Mode read as it came back | Pass it through the FLS Record(s) Sanitizer first |
| A System Mode read built because a guest could not see a record | Ask first, alone: the flow, the records and fields it reaches. Build it only on that yes |
| Renaming or deleting a contract variable, or leaving out `isValid` | Keep every one; without the three outputs the flow is not even listed |
| A required native input on the first screen | Not required in Flow; ask for it on the forward path after the Back outcome, as the scaffold does |
| Leaving a removed saved row out of `relatedRecords` | Keep it with `IsDeleted` true; only flagged rows are deleted |
| Leaving the template's sample form and repeater on the screen | Your own form component, or none |
| Writing records from the section | Hand values back; the form saves and the conversion writes |
| A page that shows two button bars | Declare `buttonTriggerName` and `hidePageButtons` (flows cloned before the one-bar release lack them) |
| Pointing the section at the packaged template | Clone it; the template is never active |
| A guest flow that "does nothing" or shows the access message | flow-access-fix: require permission to run and grant it |
| Calling it done after the deploy | After the walk in the form, for every audience |
