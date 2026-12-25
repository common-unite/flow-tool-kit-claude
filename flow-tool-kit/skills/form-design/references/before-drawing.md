# Before drawing, in Claude Code

What to gather before the plan is written. In chat the spec run does this. Paths to a script outside this skill run from this skill's folder.

**Contents**
- 1. The project config
- 2. The org catalog or component library
- 3. The source
- 4. The design system
- 5. The rules
- 6. The brand
- 7. The look of a source form
- 8. The gaps, taken as recommendations
- The org's design principles

## 1. The project config

Read `flow-tool-kit.json` at the project root: the org's edition, the catalog's file, and the link to the person's own **FlowToolKit Forms** design system (`design_systems.forms.url`). With no link, go on: the run writes the design system's files into the canvas. A design system on anyone else's account is never used.

- **A copy's `kit_version`** is written only from what `scripts/check_copy.py` prints after comparing the copy with the shipped files; its title, date or README do not show that it is current.
- **Several copies with the same name:** check each, use the current one, name it by its link and offer to tidy up the rest; delete none without a yes that names it.
- **What memory or an earlier chat says** about the org, the form or who fills it in is a hint: list it first in the assumptions, for the person to correct.

## 2. The org catalog or component library

- **The org has a component library** (ftk-design-system, `references/org-components.md`): reuse comes from its `org-components.json`, fields from its `fields.json`, and the org's way of designing forms from its `design-principles.json` (last section). Refresh it only when the person asks.
- **A catalog and no library:** org-catalog's file lists the org's Form Components, Form Templates and repeating sections.
- **Neither:** say so in one line, mark every component `reason: "no catalog"` and list that in the plan's `questions`. With an org connected, offer the library before any build: build-template stops on a design nothing checked for reuse.

## 3. The source

`python3 scripts/source_brief.py _forms/<slug>/ir.json` prints every question, choice, rule, text block and proposed field in one go. Keep the source ids.

## 4. The design system

Read `README.md` in the plugin's `design-system/` folder (`python3 ../../shared/lib/siblings.py design-system`). It names every component and variant as stored; a name it does not list cannot be built. The photos packaged with Flow Tool Kit are listed in that skill's `images.json`, and its `images.html` shows them.

**The common sections** (`design-system/patterns/`): a section the source or request has that a common section names (signature, address, parent or guardian, consents) takes that pattern's parts in order, in both looks. A section a common form suggests and nobody asked for is offered, never added.

## 5. The rules

Read the form's own row in [form-type-rules.md](../../../shared/standards/form-type-rules.md), the house rules in [form-house-rules.md](../../../shared/standards/form-house-rules.md), the always rules in [form-always-rules.md](../../../shared/standards/form-always-rules.md), and where answers save in [mapping-preference.md](../../../shared/standards/mapping-preference.md).

## 6. The brand

The canvas never waits for a kit, and nothing is drawn with half of one.

- **A kit was chosen, or the request asked for their brand or named their organization:** find it and read its `project/brand-kit.json` as [../../shared/standards/brand-kit.md](../../../shared/standards/brand-kit.md) says.
  - It is the `<Organization> brand` design system in this Claude account: none or several is a question, never a guess, and it is never looked for in the Salesforce org. A design of this form's own (`<Organization> <Form or program> design`) comes before it.
  - Then, from the brand-kit skill's folder (`python3 ../../shared/lib/siblings.py brand-kit`), run `kit_artifact.py read <file>` and `brandkit.py plan-style _brand/<slug>/brand-kit.json --plan-dir _forms/<form-slug> --org <org Id>`, and copy its keys into the plan as printed.
  - Read the logo and the banner: the run stops when the kit has one and the plan's `images` does not.
- **It cannot be opened:** draw in the form's own style and say in one line that the kit may be in another Claude organization, whose kit file they can attach.
- **It is not ready** (not made yet, picks not in, not confirmed): draw with the plain look and say that the kit restyles the form once it is published.
- **No brand named:** list this Claude account's artifacts once for titles that are exactly `<Organization> brand`, write what was found, and whose each is, in `intake.brand` and draw with the form's own look. The run prints the line and the question, or the offer to make a kit, that go under the draft.
- **None found:** draw with the plain look for either look. A brand-kit run is its own step after the first canvas, never inside this drawing.

**With no kit on the form, the source's own look:**

- Original look: the source's colors, logo and fonts go into the plan and are drawn without asking, the brand and heading colors darkened to 4.5:1 on white. One line says where they came from ("Colors from your intake sheet's maroon header").
- Optimised look: none of them is drawn unless the person asks. Then `intake.brand` gets `answer` `none` and `yes` `named`.

## 7. The look of a source form

`intake.source_fidelity` holds the person's answer, asked once in ftk-start's first reply or said in the request: use that and never ask again. Not answered, ask it now, as a plain two-way choice with no Other, and end the turn, naming the real source:

> Do you want the form to look like your original (the PDF), or optimised for Flow Tool Kit?
> A. Look like your original (recommended)
> B. Optimised for Flow Tool Kit

A brief has no source form, so it is not asked. A fillable PDF's read is a statement beside it, never a question of its own.

## 8. The gaps, taken as recommendations

Check this list against the source, the brief, the catalog, the brand kit and the project config. What none of them answers is taken as its default, drawn, and listed under the draft as an assumption. **Ask none of it, before or after the draft.** Only what blocks the build is asked ([../../shared/standards/asking.md](../../../shared/standards/asking.md), What blocks the build). form-migrate's `questions.md` is taken the same way.

- **Confirmation message.** Default: thanks, why it matters and the next step, in the brand kit's tone or warm and plain. With the original look, the source's own message, or, when it has none, one written from the form and everything else given, with no next step none of them confirms. No contact known: "reply to this email", never a made-up one.
- **Emails.** Default: a confirmation email when the form collects an email, from the org's usual sender, and no staff notice.
- **Save Progress and the resume link.** Default: the form-type row's setting, on for a long form.
- **The program** the form serves, when the source, the brief or the request names one: brand-kit writes its voice for the form's words. Default: the organization's general voice.
- **Build mode,** picked and stated in one plan line. Default: metadata when there is a Claude Code project folder; records and JSON in chat, and when the person says prototype or try it.
- **Header, banner and logo.** Default: the brand kit's, else the source's logo and the package's banner photo, except with the original look, where no stock photo is added.
- **Who reviews submissions,** for an internal audience. Default: none named; the org's own process.
- **Anything else the build needs** that the source did not give (the closed-form contact, whether a fee applies, who owns consent wording), each with its default.

Record what was asked and the defaults taken in the plan's `intake.gap`, the program in `intake.program`, the build mode in `intake.build_mode`, and each choice in `decisions`.

## The org's design principles

The run follows each clear principle of `design-principles.json` before the first draw (`formdesign/consistency.py`), and prints what it followed. You never apply one by hand. Two limits to know when the person asks why:

- **A section the spec, the plan or the source named is never split,** nor is an address, a signature block, a table or the original look. The org's usual rows per section only guide how the run groups fields it grouped itself.
- **A tab set or a carousel** has no plan section, so the notes say the org uses one.
