# The Flow Section contract: the second host, the packaged template and the traps

The rest of [contract.md](contract.md), on a page of its own so each prints whole in one command.

## Where a Flow Section lives

- A **Form Template Page Section** whose **Component Type** is **Flow** (`FlowToolKit__Component_Type__c` = `Flow`) and whose **Flow API Name** (`FlowToolKit__FlowApiName__c`) names the flow. The section's header, frame and visibility rule work as on any section; on the review page a Flow section draws no header (the section, `showContentHeader`).
- The section editor's **Flow** picklist lists active screen flows (not templates) whose active version has the three outputs `isValid`, `buttonClickedLabel` and `record`, each available for output, spelled exactly so: the query matches names case for case (the input probe, `Form_Flow_Utility.queryActiveFlowSectionFlows`). A flow without them is not listed (a value saved earlier still shows, marked as not listed). A flow activated a moment ago appears after the page reloads.
- A flow name without a namespace matches your own flow first (`Form_Flow_Utility.queryActiveFlowVersion`, unmanaged before managed), so `Form_Section_Shift_Picker` finds the flow in your org.

## The second host: a flow inside a form component

A form component (Form Builder) section of type flow screen runs a flow named in its `flowApiName__c`. There the form passes only `record` (on the component's own object) and `SectionQualifiedApiName`, reads back only `isValid` (false holds the form), and hands no record back; it gets no labels and no trigger name, and its finish restarts the interview (`lwc/flowForm/flowForm.html`, `c-flow-form-screen-flow`; the host, `flowFinishBehavior`).

Inside a repeater's row form it runs once per row with that row's record. Use it only for a self-contained check. Everything else on this page is about page sections, which is what this skill builds.

## What the packaged template carries

`(Form) Flow Section | Template` (`FlowToolKit__Form_Flow_Section_Template`) is a gallery template: Draft, marked as a template, never listed in the section picklist and never run. Create your flow from it (Flow Builder, New Flow, the Templates tab) or scaffold the same shape with `scripts/flowsection.py`. It holds:
- every variable above;
- a read of the Form Template (Allow Save Progress, Stages Mode) so the section's Save Progress button follows the template;
- a review route to a read-only screen;
- one sample screen with the package's sample form and repeater (replace both), the docked buttons component bound to the label variables, the page's trigger name and three hide formulas;
- Save Progress as a screen action that runs the packaged save flow, debounced by the click time;
- a row template built from the section's Prefill Template (Id cleared, parent submission and section Id stamped);
- a Switch after the screen: Back skips the outputs (the page goes back with the record as it was), forward assigns them.

Flows created from the template before 5.2 lack `buttonTriggerName` and `hidePageButtons`; they keep working with two bars. Add both variables, bind the buttons' Trigger Listener Name to `buttonTriggerName`, and add the hide formulas to adopt one bar.

## Traps

Each follows from the source above; `flowsection.py check` catches the ones marked *checked*.

| Trap | What happens | What to do |
|---|---|---|
| A System Mode read shown to a guest unsanitized | Every queried field reaches the guest's browser, whatever their field access | Pass it through the FLS Record(s) Sanitizer before any screen or component. *Checked* as a warning |
| A required native input on the first screen | Back from the first screen is a Next, and the Flow runtime holds it on an empty required native input whatever the buttons component says, so the person cannot go back | Leave the first screen's native inputs not required and ask for the answer on the forward path after the Back outcome (the scaffold's `Switch_<Screen>_Answers`). Flow Tool Kit form components skip their own checks for Back. *Checked* as a warning |
| A repeater on the first screen, page driving | The page's Back does not skip the repeater's validation; an invalid row holds Back | Let the section drive, or put the repeater on a later screen |
| No `buttonClickedLabel` at the finish | The page ignores the finish; the section shows a spinner and the page never moves | Assign the buttons component's `buttonClickedLabel` to the output on every path that finishes. *Checked* |
| A typed Back or Save Progress label | The finish carries words the page did not pass, so it counts as forward: Back submits, Save Progress moves on | Bind Back to `buttonLabel_Back` and Save Progress to `buttonLabel_SaveProgress`. *Checked* |
| Back type `BACK` on the first screen | Flow has no earlier screen, so the button is hidden; with the section driving, nobody can reach the previous page | Leave the first screen's Back as a Next carrying the Back label. *Checked* |
| No Finish type button | With the section driving, the last screen shows no forward button | Keep the Finish button bound to `buttonLabel_Finish`. *Checked* |
| No Switch for Back | Back from the first screen hands half-finished edits back | A Switch on the clicked label after the first screen; Back skips the outputs. *Checked* as a warning |
| No Switch for Save Progress on a middle screen | Save Progress moves to the next screen and saves nothing | A Save Progress outcome that assigns the outputs and ends. *Checked* as a warning |
| Outputs assigned before the last screen | The form takes them at the next screen; Back cannot undo them | Assign `record` and `relatedRecords` only on the forward finish |
| Two buttons components listening on one screen | Each one moves the flow on the page's click | One listening buttons component per screen. *Checked* as a warning |
| Two Flow Sections on one page | Both listen under the same trigger name, so one page click runs both, and each finish is handled as its own click | One page-driven Flow Section per page, or let each drive its own bar |
| A multi-screen section with the page driving | The page's Submit steps through the section one screen per click | Let the section drive (`hidePageButtons` true) |
| A previous page named like a button | The Back label is matched first, so that button routes as Back | Keep page names different from the button labels |
| Expecting live data from the page | The flow sees the page as it was when it opened | Read what it needs at the start; anything that must react while the person types elsewhere is an LWC |
| A saved row removed from the collection | It is not deleted; it stays as a child of the submission | Keep it with `IsDeleted` true, as the repeater does; drop only rows with no Id. *Checked* as a warning |
| Blanking a field from the section | Blank values are dropped from the returned record | Clear it with a rule on the form, or in the conversion |
| Input names in another case (`Record`) | The probe matches case for case, so the input is not passed and the flow is not listed | Keep the contract's exact spelling. *Checked* |
| Two long flow names that start alike | The cache key is the name without underscores, cut to 50 characters with `v4` in front, so names that agree in their first 48 letters (or differ only by underscores) share one cached answer (the input probe) | Keep Flow Section names short and distinct in their first 30 letters |
| Inputs changed after the form first ran the flow | The cache still lists the old inputs | Reset Form Cache |
