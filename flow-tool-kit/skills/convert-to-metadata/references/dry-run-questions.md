# Convert to Metadata: the questions a dry run can raise

Step 2 of SKILL.md. Ask only what the run raises, all in one message with the list itself, each with a recommendation. When build-form-component sits beside this skill, the dry run also runs its checker on every converted design and lists its errors as problems.

Changing a component's shape (record or JSON to metadata) is the person's decision ([component-shapes.md](../../../shared/standards/component-shapes.md)): the yes to the list is that decision.

- **A missing description** (problem). A metadata component needs one ([documentation.md](../../../shared/standards/documentation.md)). Draft it (what it collects, where the answers go) and pass `--describe <Name>="<text>"`.
- **Proposed without a plan.** Each record component marked "confirm": was it built for this form? `--exclude <Name>` leaves one alone; `--include <Name>` converts one the run left alone (never one the plan only references).
- **A name.** A JSON section is named after its title (`Plot preferences` becomes `Plot_Preferences`), named for its purpose ([documentation.md](../../../shared/standards/documentation.md), section 6, Naming); offer a better one with `--rename <section Id>=<Name>`. A record component keeps its name; when the org already has a metadata component of that name the run stops rather than overwrite it, and `--rename <Name>=<New_Name>` picks another.
- **A section placing a record component that stays a record** (problem). Metadata cannot point at a record component: convert that one too, or leave this one as it is.
- **Form Managers and preview data** (warnings). User Ids in Form Managers mean the same people only in this org and its sandboxes; preview data is often copied from a real record. Recommend `--clear-managers` when the components will go to another org and `--clear-prefill` before the files go into any shared repository.
