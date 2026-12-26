# Build Flow Section: the check and the walk

Step 5 (what `flowsection.py check` reads) and step 8 (the walk in the form) in full. SKILL.md keeps the rule for each: errors stop the work, and a Flow Section is not done until it has been walked in the form, as each audience.

## The walk in the form

Step 8. Walk the section in the form, as each audience:

1. Open the template's **Preview Form** (and the site page for guests or portal users) and reach the section's page.
2. **One bar**: only one set of buttons shows (the page's, or the section's when it drives).
3. **Forward**: answer, continue, and confirm on the next page (or the Form Submission record after Save Progress) that only the fields the section sets changed; fields answered on other sections are untouched.
4. **Back** from the section's first screen returns to the previous page (Return to the stages overview in Stages mode) without keeping the section's unsaved edits. Try it once with nothing answered: Back must still leave. Then continue with nothing answered: the section stays, with the message under each blank question. Back on a later screen steps back a screen. The page's own clicks take about a second to reach the section; that is expected.
5. **Labels**: the section's last screen shows the page's forward label (Next, Submit or Mark Complete); a middle screen shows its own words or the same label.
6. **Save Progress** saves and keeps the person where they were (a screen action), or saves and restarts the section (page drives): match what the design said.
7. **Review**: on the review page, the section shows read-only.
8. **Another section invalid**: leave a required field empty elsewhere on the page and continue; the page stays and the section comes back filled in.

A guest walk that prefills a record shows only the fields the guest's profile and permission sets can read.

## What the check reads

Step 5:

```bash
python3 scripts/flowsection.py check force-app/main/default/flows/<api_name>.flow-meta.xml --audiences guest,portal
```

Errors stop the work; fix every one. It checks:

- the contract (names, types, input and output), the three outputs the page section picklist needs;
- a write onto `record.<Field>` (a warning: safe from 5.3);
- the review route, and buttons that listen to the page (one listener per screen);
- the button handoff (the clicked label returned on finish, the first screen's Back left as a Next with the Back label and routed by a Switch, a required native input on the first screen, a Finish button bound to `buttonLabel_Finish`, typed Back or Save Progress labels, a Save Progress Switch on several screens);
- rows handed back in a way that can drop saved rows without `IsDeleted`;
- a System Mode read that reaches a screen without the FLS Record(s) Sanitizer;
- the template's sample forms left in place, decision labels, descriptions, em-dashes and issue numbers;
- every reference resolving (a rename that missed a formula), names that differ only in case (Flow rejects them);
- records written from the section;
- for guest or portal audiences, that the flow requires permission to run.

Read every warning.
