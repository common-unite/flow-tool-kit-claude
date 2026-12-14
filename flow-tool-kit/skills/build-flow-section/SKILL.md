---
name: build-flow-section
description: Builds a Flow Tool Kit Flow Section, the screen flow inside a Form Template page section, for logic a form component or formula cannot do: picking from records in the org, branching on org data, a short multi-step process, or calculating across records. Use to build, fix or upgrade a Flow Section.
---

# Build Flow Section

A Flow Section is a screen flow that the form runs inside one of its page sections. The form hands it the Form Submission and the page's buttons; the flow shows its screens and hands back what it changed. It is the middle rung of the ladder every form skill climbs, lowest first:

1. **Native**: a form component control, a setting, a formula field or a conditional rule. The admin changes it in Form Builder.
2. **Flow Section** (this skill): logic that needs records from the org, branches on them, takes several steps, or calculates across records. The admin changes it in Flow Builder.
3. **Custom LWC** (build-custom-lwc): an interaction no control or flow screen covers, such as options that must change as the person types, a live total over a table while they type, a map or a third-party widget.

Pick the lowest rung that does the job, and say why the rung below is not enough. A Flow Section reads the org when it opens and when the person moves between its screens; anything that must react on every keystroke is an LWC.

**Called by** form-design and form-migrate (they mark the section `decision: flow-section` with the flow's name), handed over by build-template after the template is built, and directly ("build a flow section that picks the household's primary contact"). **Hands over** to flow-access-fix for every guest or portal audience, and to build-custom-lwc when a screen needs a component no flow screen has (load each with the Skill tool, `flow-tool-kit:flow-access-fix`, `flow-tool-kit:build-custom-lwc`; in chat, read its SKILL.md).

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([_shared/standards/asking.md](_shared/standards/asking.md), Changes in the org).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Runtime | What works |
|---|---|
| claude.ai chat, with or without a Salesforce connector | Design the section, write its spec, and run `scripts/flowsection.py scaffold` and `check` in the code sandbox to produce a checked flow file. With a connector: read the org (the template, its sections, the records the flow will read). **Not from chat yet: saving the flow** (Chat's routes): say so, and give the person the Flow Builder steps below. When that route is on, save that flow **as a draft** after its own yes that names the org and the flow, asked and answered first, alone in its message (the connector's "approve" is only the mechanical step after it), always in user mode, and read it back by Id against the checked file ([_shared/standards/org-connector.md](_shared/standards/org-connector.md), Chat's routes). Not from chat yet: turning it on. The person activates it in Flow Builder; then the page section is pointed at it through the plan and build-template's chat build, or by the person (step 6). Until then, with no connector, or when the save is refused: give the person the Flow Builder steps in [references/flow-builder-steps.md](references/flow-builder-steps.md) to build it by hand from the gallery template, or the files for Claude Code. |
| Claude Code, local or on the web, with the Salesforce CLI | Everything: scaffold, edit, check, deploy, activate, wire the section, hand over to flow-access-fix (load `flow-tool-kit:flow-access-fix` with the Skill tool; in chat, read its SKILL.md), and check it in the form. |

Read on demand, beside this file:
- [references/contract.md](references/contract.md): **read first.** The form's side of the contract, each fact traced to the package source, with [references/contract-traps.md](references/contract-traps.md) (the traps, the second host, the packaged template).
- [references/buttons-and-saving.md](references/buttons-and-saving.md): the button bar, Back and Save Progress, several screens, saved Ids.
- [references/access.md](references/access.md): guest, portal and internal users; what the flow may read; when flow-access-fix runs.
- [references/pitfalls.md](references/pitfalls.md): the traps and their fixes.
- [references/spec-format.md](references/spec-format.md): the section spec `scripts/flowsection.py` reads.
- [examples/README.md](examples/README.md): worked examples.
- [_shared/standards/extending-the-org.md](_shared/standards/extending-the-org.md): the meaning check before any new field, read in step 2.
- Plugin standards: `_shared/standards/documentation.md` (section 2, the flow standard; section 6, Naming), `_shared/standards/project-config.md`. Where this skill and a standard disagree, the standard wins, except where this page says the contract needs otherwise and why.

## 1. Start from what exists

1. **The project config.** Read `flow-tool-kit.json` (`_shared/standards/project-config.md`): the org, its edition and its **audiences** (guest, portal, internal). No audiences saved: ask the one question ftk-start asks ("Who fills this form in: the public without signing in, signed-in community members, staff, or a mix?") and save the answer. The audiences decide the access work in step 7.
2. **The handover.** From build-template's report (`handoffs`, skill `build-flow-section`) or form-design's `plan.json`: the section's title, the flow's API name (`FlowApiName__c`) and `what_it_does`. Read the section's fields, questions and placement in `plan.json` too: the fields the flow sets are listed there as `submission: set by the Flow Section`.
3. **The org.** List the org's Flow Sections before building a new one; another template may already have one that does this job:

   ```bash
   sf data query -q "SELECT FlowToolKit__FlowApiName__c, FlowToolKit__Title__c FROM FlowToolKit__Form_Template_Page_Section__c WHERE FlowToolKit__Component_Type__c = 'Flow'" -o <org-alias>
   ```

   A flow already doing the job: **ask, naming it**: "Form Section | Shift Picker already lists open shifts on two templates. Reuse it here, or build a new one?" Never reuse or duplicate silently. In chat, run the same query through the connector.
4. **Confirm the ladder.** State in one sentence why a native control or a formula cannot do it. If one can, stop and hand the section back to build-form-component (load `flow-tool-kit:build-form-component` with the Skill tool; in chat, read its SKILL.md).

## 2. Design the section

Write down, before any flow, the six things in [references/design.md](references/design.md): what it reads and as whom, how it finds the right records, what it asks, what it hands back, who drives the buttons, and Save Progress. Read it before designing. Every record a guest or portal user sees through this flow is exposure: read only what the screen shows.

A Flow Section **hands values back and never writes records itself**. The form saves the submission and the conversion creates the records. The one write it may make is Save Progress, through the packaged save flow, which the scaffold wires for you.

## 3. Name it

From `_shared/standards/documentation.md` section 2, applied to Flow Sections. Label `Form Section | <What it does>`, API name `Form_Section_<What_It_Does>`, named for its purpose, not for one form. **The contract variables keep their exact names**: the form finds them by name and type, and renaming one silently disconnects it. Everything you create gets its description in the same edit. The rules in full (elements, variables, the contract variable list, what a description says): [references/naming.md](references/naming.md), read before naming anything.

## 4. Build it

**Claude Code, or chat with code execution: scaffold from a spec.** Write the section spec ([references/spec-format.md](references/spec-format.md)), then:

```bash
python3 scripts/flowsection.py scaffold <section-spec.json> --out <project-dir>
```

It writes `force-app/main/default/flows/<api_name>.flow-meta.xml` in the shape of the packaged template and runs `check` on what it wrote. It refuses to overwrite a file: retrieve the org's copy first and merge.

Then add what the spec cannot say (a Get Records the screen needs, a formula, a component from build-custom-lwc), following section 2 of the documentation standard, and keep the shape. The shape, rule by rule: [references/build-shape.md](references/build-shape.md), read before editing the file. Two of its rules are never skipped:
- a saved row the section removes goes back in `relatedRecords` with `IsDeleted` true, never just left out;
- the flow runs as the user. A System Mode read for a guest or portal user is built only after the person agreed to system mode for this flow, asked alone with what it exposes; it then goes through the **FLS Record(s) Sanitizer** before any screen or form component (contract.md, "Guest prefill").

**By hand in Flow Builder** (chat without Claude Code): [references/flow-builder-steps.md](references/flow-builder-steps.md) walks through creating it from the gallery template and making the same changes.

## 5. Check it

```bash
python3 scripts/flowsection.py check force-app/main/default/flows/<api_name>.flow-meta.xml --audiences guest,portal
```

Errors stop the work; fix every one. It checks the contract, the button handoff, rows handed back, a System Mode read that reaches a screen without the FLS Record(s) Sanitizer, records written from the section, descriptions and names, and, for guest or portal audiences, that the flow requires permission to run; the full list is in [references/check-and-walk.md](references/check-and-walk.md), What the check reads. Read every warning.

## 6. Deploy, activate and point the section at it

1. **Retrieve before you deploy** when the flow already exists in the org, and merge: never overwrite changes someone made in Flow Builder.
2. **Deploy, then activate, each on its own yes**: `sf project deploy start --source-dir force-app/main/default/flows/<api_name>.flow-meta.xml -o <org-alias>`. The scaffold writes the flow as **Draft**, so the deploy adds a version and turns nothing on; a version already running keeps running. The form reads the **active** version's variables, and the section picklist lists only active flows, so the section works only once the flow is on. Turning it on is its own question: name the org and the flow, and say that it goes live for everyone the section reaches and replaces the version running now, when there is one. On the yes, the person activates it in Flow Builder, or set `<status>Active</status>` in the file (`scaffold --active` writes it) and deploy again. An Active file can turn the flow on at the deploy (it depends on the org's Process Automation Settings), so write one only after a question that says the deploy turns the flow on, never by default.
3. **Open it once in Flow Builder** in Auto-Layout and save; retrieve again and diff. Flow Builder can rewrite parts of a file.
4. **Point the section at it.** When the template came from `plan.json`, the plan is the source of truth: the section's `Component_Type__c` is `Flow` and its `FlowApiName__c` is this flow's API name, and build-template writes both. Rebuild rather than editing by hand; a hand edit is erased by the next rebuild. With no plan, set them in the org, in the section's **Customize** (Component Type **Flow**, then pick the flow), or as a record update in Claude Code (the command: [references/build-shape.md](references/build-shape.md), Pointing a section with no plan). In chat, a section is pointed at a flow only through the plan: put the two keys on the section in `plan.json` and rebuild with build-template, whose `chatbuild.py` carries the question, the yes and the read back. With no plan, this update is not available from chat yet (no script carries it, and the connector standard turns a route on only when one does): the person sets it in the section's **Customize**, or Claude Code runs that update.
5. **Reset Form Cache** (Form Builder footer) whenever the flow's input variables changed since the form last ran it: the form caches which inputs a flow declares, per flow name.

## 7. Access, for every audience

Run **flow-access-fix** for each audience in the project config other than internal users with Run Flows. In short ([references/access.md](references/access.md)):
- A guest or portal user runs the flow only when the flow **requires permission to run** (the scaffold sets it for those audiences) **and** a permission set of theirs grants it. The packaged permission sets cannot grant your flow; use the org's own set for that audience.
- The flow runs as the person filling the form. A guest reads nothing without a guest sharing rule; a portal user reads what their sharing gives them. Read the minimum; prefer a sharing rule for records meant to be public. A read in System Mode is the last resort and the org's own choice: offer it, and build it only on the person's yes to system mode for this flow. Then filter it to exactly the records this person may see, and pass the result through the FLS Record(s) Sanitizer before any screen or form component, so field access still follows the user's profile and permission sets (contract.md, "Guest prefill").

## 8. Check it in the form

A Flow Section is not done until it has been walked in the form, as each audience:
The eight checks of the walk: [references/check-and-walk.md](references/check-and-walk.md), The walk in the form. Do every one.

A guest or portal walk that shows "You do not have the level of access" goes straight to flow-access-fix. A guest walk that prefills a record shows only the fields the guest's profile and permission sets can read.

In Claude Code with a headless browser, walk it there; otherwise give the person this list.

## Done when

- The ladder was stated: why native was not enough, and why this is not an LWC.
- The flow keeps the full contract, returns only what it sets on a fresh record, gives the page one bar, routes Back and Save Progress by label, and has a read-only review screen.
- `flowsection.py check` reports no errors, and every element carries a description to the standard.
- The flow is active (turned on by its own yes), the section points at it, the form cache was reset after input changes, and flow-access-fix ran for every guest and portal audience.
- The walk in step 8 passed for each audience.

## Common mistakes

Before reporting the section done, check it against [references/common-mistakes.md](references/common-mistakes.md).
