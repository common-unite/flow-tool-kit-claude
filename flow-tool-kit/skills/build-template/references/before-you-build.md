# What has to be ready before a build

Read it before the first build in a conversation, and again at any step that stops. New fields have a page of their own: [new-fields.md](new-fields.md).

## The plan

It comes from form-design, normalized (`draw_plan.py` has run, so `form_type`, `styleTokens` and the template's switches are written) and reviewed.

## The project config

`flow-tool-kit.json` (ftk-start writes it) gives the org's **edition**, **audiences** and **brand kit** choice. The build finds it beside the plan or in a folder above it. Without it the build says so and assumes the paid edition with no brand kit.

Only the plan's own org (`intake.org_id`) is read: an org the file does not hold takes nothing of another, and the build warns naming the Id. A cut-off file stops in words.

## Form Labels (metadata mode)

If the plan's words use `{{$Label.X}}` tokens, each needs a Form Label in the org (and a Form Label Translation per language). This writes the ones the plan defines under `form_labels`; deploy them once the person agrees:

```bash
python3 scripts/formlabels.py _forms/<slug>/plan.json --out <project-dir>
```

The build stops while one is missing, because the package shows nothing for an unknown label.

## Pictures

The plan's `assets` name public Asset Files or, for the logo and banner, `https://` links. In Claude Code brand-kit loads them, asked first, from the kit's pictures; the name is this org's, and the build looks up each file's own prefix. **Chat never uploads pictures: it tells you to upload them as Asset Files and assign them on the Images tab.** A picture the org lacks, and what each surface does then: `headers-and-brand.md` (SKILL.md, step 4), A picture the design draws and this org does not have.

## Each specialist check is recorded in the plan

The build refuses, before it reads the org, what a specialist has not checked. The refusal names the skill and the command. Never write those keys or that record by hand.

- **A Repeater or Table section** whose keys build-repeater's `repeater.py` or build-table's `table.py` did not write. Their `section` command runs the full check and records it as `checked` among the keys; form-design's draw does the same for a Repeater it drew whole.
- **A `shared-new` or `extend` component** built as a record component that build-form-component's `component.py check-plan` has not checked. It records `checked` on the component's entry, after the reuse question.
- **A covered key changed by hand afterwards** counts as unchecked: change the spec or the plan and run the check again.
- **A repeating field with no section spec yet** goes to repeating-data first (load `flow-tool-kit:repeating-data` with the Skill tool; in chat, read its SKILL.md), which hands the spec to `flow-tool-kit:build-repeater` or `flow-tool-kit:build-table`.
- **A new or extended component** goes to build-form-component (load `flow-tool-kit:build-form-component` with the Skill tool).

## The name family

When the person asks for one (B1, BT_F8_orig), check it first: `python3 scripts/formnames.py <family> --org "<organization>"`. One that cannot be used gets a proposal: ask it in its one line, and use it only on the yes. Never pick another name on your own; the build stops on an unusable one with the same line.

## Suggested additions

What the design suggested (the signature, I certify, a section: the plan's `suggestions`, or a suggestion in `ir.json`) and nobody approved or declined is left out by the script, and the build question names it: "Not included: <names>." It stays offered in the design. `draw_plan.py --edits` takes an `approved` or `declined` only with `--their-words "<what they wrote>"`.

## No stock text and no blank one

The package fills a blank confirmation message and confirmation email body with its own words, which nobody approved.

- When the source gives none, write a good confirmation message (`template.Confirmation_Page_Message__c`) and confirmation email (`emails.confirmation`) from the form and everything else you were given (the website, the program, the organization), never a promise none of them confirms.
- Draw them, so the person sees and edits them before the build. The build stops without them.
- The build writes the email body and the review page's line from what was drawn (what-it-builds.md, The texts the package fills in by itself).
