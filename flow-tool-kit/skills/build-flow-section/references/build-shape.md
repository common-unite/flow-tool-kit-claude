# Build Flow Section: what the scaffold writes, and the shape to keep

Step 4. Read this before editing the flow file the scaffold wrote.

```bash
python3 scripts/flowsection.py scaffold <section-spec.json> --out <project-dir>
```

It writes `force-app/main/default/flows/<api_name>.flow-meta.xml` in the shape of the packaged template: the full contract, the template read, the review route, one screen per spec screen with the docked buttons bound to the contract, a Switch wherever a button can end the section, the form component and repeater wiring, record choice sets for picks, Save Progress as a screen action beside a form, a row template from the section's Prefill Template, and `Assign_Outputs`, which returns only what the section set on a fresh record (`New_Values`).

It runs `check` on what it wrote. It refuses to overwrite a file: retrieve the org's copy first and merge.

Then add what the spec cannot say (a Get Records the screen needs, a formula, a component from build-custom-lwc), following section 2 of the documentation standard, and keep the shape:
- set returned values on `New_Values` (safe on every version; setting them on `record` is safe only from Flow Tool Kit 5.3), and assign `record` and `relatedRecords` only on the forward finish, because the form reads them on every new screen;
- bind Back, Save Progress and the last screen's Finish to their `buttonLabel_` variables, never typed text; a middle screen's Next may carry its own words, since the form never sees it;
- the first screen's native inputs stay **not required** in Flow, by default: Back there is a Next under the hood, and the Flow runtime holds a Next on an empty required input whatever the buttons component's skip validation says. The scaffold asks for those answers on the forward path instead (`Switch_<Screen>_Answers`, after the Back outcome, skipped for Save Progress), sending a blank answer back to the screen with a message under the question. Required fields inside a Flow Tool Kit form component stay as they are: the form skips its own checks for Back;
- a saved row the section removes goes back in `relatedRecords` with `IsDeleted` true, by default, never just left out: the save and the conversion delete only flagged rows, and a dropped row stays. The repeater's output already does this; in your own logic, flag the row before you leave it out (buttons-and-saving.md, "Removing rows");
- the flow runs as the user. A System Mode read for a guest or portal user is built only after the person agreed to system mode for this flow, asked alone with what it exposes; it then goes through the **FLS Record(s) Sanitizer** before any screen or form component (contract.md, "Guest prefill");
- keep the Section Review screen in step with the editable screens;
- every element you add gets its description in the same edit.

## Pointing a section with no plan

Step 6, item 4. With no plan, set them in the org, in the section's **Customize** (Component Type **Flow**, then pick the flow), or as a record update:

```bash
sf data update record -s FlowToolKit__Form_Template_Page_Section__c -i <section Id> -v "FlowToolKit__Component_Type__c=Flow FlowToolKit__FlowApiName__c=<api_name>" -o <org-alias>
```

This is a change in the org: it waits for its own yes, like every other. In chat this update is not available yet (no script carries it, and the connector standard turns a route on only when one does): the person sets it in the section's **Customize**, or Claude Code runs that update.
