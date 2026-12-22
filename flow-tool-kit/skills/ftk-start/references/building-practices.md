# Building practices

How every form is built, step by step. ftk-start's SKILL.md keeps the short form of each; read this when the design has a section marked `flow-section` or `custom-lwc`, for its hand-off.

- **Look before building.** The org is looked at before anything is built in it, never before a form's first canvas: the draft comes first, then the library check or org-catalog (step 3). Every section in the design is marked reuse (an existing component, named), extend (an existing component plus fields) or new, and the person chooses. Never reuse silently.
- **Sections local first.** Each section starts as its own section on its page; a shared component is made only when the design really repeats across forms (build-template's review pass proposes it).
- **Draw before building.** The design is drawn with the FlowToolKit Forms design system and reviewed before anything is built, so it can be seen and changed cheaply.
- **Flow Sections and custom LWCs.** form-design marks a section `flow-section` when it needs logic a flow does better (lookups, branching on org data, calculations across records) and `custom-lwc` when it needs an interaction no control covers (a live total over a table, a drawing). Hand each such section to **build-flow-section** or **build-custom-lwc** after the template is built (load `flow-tool-kit:build-flow-section` or `flow-tool-kit:build-custom-lwc` with the Skill tool; in chat, read its SKILL.md). Both need Claude Code; in chat, say so and list the sections.
- **Describe everything you create** as [../../shared/standards/documentation.md](../../../shared/standards/documentation.md) says: a description on every field, flow and element when it is created.

## Confirm, don't ask: examples

- Good: "Your form has 3 pages and 24 questions. Page 2 shows the fiscal sponsor block only when 'Registered nonprofit?' is No. Tell me if any of it is wrong; here is the draft."
- Not this: "How many pages does your form have? Does it have any conditional logic?"
- Apply house standards without asking: button labels (Continue, never Next), page descriptions of at least two sentences, a title on every section, counted estimated times, a multi-paragraph confirmation message. Asking implies they are open to negotiation.

## The plan: an example

> Here's how I'll do it: read your FormAssembly form (every question, choice and rule), design it as a three-page form you can review before anything is built, then build the form, the conversion to Contact and Opportunity, and guest access, asking you before each change in your org. I'm assuming the paid edition and a public site form; tell me if either is wrong. Starting with the form now.
