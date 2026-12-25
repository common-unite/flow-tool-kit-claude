# Brief mode: a form from a description

Use it when the request describes a form that does not exist yet ("a three-page form: an information page; contact, demographic and organization details; a release with an electronic signature"). It turns the brief into the same `ir.json` a conversion writes, through form-migrate's manual adapter, so form-design and the build skills run unchanged.

## 1. Read the brief, then take defaults for what is missing

First read what the brief already says (never written into the reply): purpose, pages, blocks, who signs. Then take the default for each of these that is missing, and list the defaults in one line with the drafted pages (step 5). The answer to ftk-start's one question on an open request starts the draft, never another round. None of them is a question ([../../shared/standards/asking.md](../../../shared/standards/asking.md), Draft first), and a brief has no source form, so the look is never asked. The default is what was found, else the first option:

1. **Who fills it in**: A. The public, on a site B. Signed-in site users C. Your staff (skip if the project config has the audiences and the brief fits them).
2. **Platform**, only for a grant or application: Outbound Funds, Nonprofit Cloud, or neither. Take "neither" for the draft and say so in the defaults line; the org is not read for it before the first canvas. A catalog already in this conversation (its `platforms`) answers it instead.
3. **One sitting or several**: A. One sitting B. Several, with Save Progress (decides Save Progress and stages for long forms).
4. **Who signs**: A. The respondent B. The respondent, and a parent or guardian when under 18 C. An authorized officer. Skip it when the brief says. B plans the guardian on the same page as Contact 2, with their own signature and consent fields, shown by Age (Calculated) less than 18 ([guardian-release.md](../../../shared/examples/brief-patterns/guardian-release.md)); never an emailed link or a second form unless the person asks for one.
5. **Which records it creates**: Contact, Account, Funding Request, Individual Application, your own object. Default from the platform and the blocks.

## 2. Pick the form type and the blocks

The form type (survey, simple single page, two pages, three or more short pages, long application in stages) sets the header, buttons, indicator and first page, as [../../shared/standards/form-type-rules.md](../../../shared/standards/form-type-rules.md) says, and the house rules (form-house-rules.md) and the always rules (form-always-rules.md) beside it apply: a signature or a certification statement only when the description asks for it ("they sign at the end" asks the signature, not a certification statement), an application that asks neither gets the run's one plain question, "Do you want to add a certification statement and signature?", never a section on its own (Q59), County only when asked, the client's dates, amounts, times and names stay as written, with any that look wrong listed with the draft's assumptions, the signature is required, and nothing the standards do not confirm is ever proposed. A three-page form is long only when it is an application or grant, or its counted time reaches about 10 minutes; a generic three-page form is row 5 (indicator hidden, no stages).

**Start from the common sections.** Give the description, as the person wrote it, to the matcher: `python3 ../../shared/lib/patterns.py --brief "<the description>"` (in chat, the same file, or read the design system's `patterns/common-sections.json` and `common-forms.json` by hand). It returns:

- `asked`: the common sections the description names, in its order, each with the parts it asks (`added`: parts its common section does not have, such as a parent's relationship to the child, or a camper's age when only the age is asked, never their birthdate: write each in that page's own `fields`, beside `common`). A description that asks for contact details (or contact information) asks the Address too, right after the person's own section. A second address used only when different ("a home address and a mailing address if different") is two address entries; the second's first part is the one plain question between them, captured as written ([../../shared/standards/form-house-rules.md](../../../shared/standards/form-house-rules.md), A second address used only when it is different). The draft has these sections with these parts, and only these with what else the description asks, each shaped by its common section (its parts, controls and widths): a signature is Printed Name, Date and the pad, in that order; an emergency contact is Contact 2; references are one Repeater. Who a parent fills the form in for (a camper, a child: `second_person participant`) is Contact 2, the parent is Contact 1, and an emergency contact beside them stays as answers on the submission, unless the person said it becomes a Contact record. A section's `more_parts` ("which days they can come" asks Days, never Times of day) are not drawn.
- `suggested` and `more_parts`: the nearest common form's other sections, and the parts the description did not ask. Never said by you: the draw prints them in its closing lines, from the description kept in `capture.json` (step 4), as the one ask or a statement, never into the draft: each is added only on a yes. The catalog is a reference, never a form to copy.
- `contact_records`, when an emergency contact or references are asked: written to the plan by the starter (pass the description as `--words`); only the build asks, and only when nobody said.

**The suggested sections are on the board.** The draw writes each as a plan suggestion (`{"kind": "section", ...}`, proposed; never the signature, which the Q59 question asks) and draws it as a card on the For you to decide board with a one-line why; no page draws it. Its closing ask points at the board ("Add any of the suggested sections on the board?"), still the reply's one ask. Each the answer names is approved and added to `pages` in its common section's shape; the rest are declined. A reply that goes on without naming any, a build yes included, declines them all: write `declined` before the build, which stops while one is neither.

**A starter template.** The common forms are the package's starter templates (its Explore Templates tab). When the description names one, the draw prints one line saying so, naming Explore Templates and Import Template (paste template JSON): a note on the board and a statement in the reply, said as printed, never a second ask.

What the matcher does not cover (a funding request, demographics, an information page) comes from the blocks in [../../shared/examples/brief-patterns/README.md](../../../shared/examples/brief-patterns/README.md). An information page's detailed description is written from the website or the documents given.

## 3. The org's fields wait for the first canvas

Nothing is read from the org before the first canvas: no describe, no query, not even of the target objects (after-first-canvas.md, The component library). Every target is drawn from the mappings and marked `verify`; the chosen objects are read in step 6, after "All sections drawn".

## 4. Write capture.json and build ir.json

Write `_forms/<slug>/capture.json` with `"platform": "brief"` and `"description"`, the person's description word for word: each asked section with its asked parts as its questions, once. References are one capture page titled References with `"repeat": true` and their four parts once, however many the description asks ("two references" is that Repeater's minimum, said with the defaults), never a "Reference 1" and a "Reference 2" block. Then build the IR with form-migrate's manual adapter: in chat, `first_pass.py _forms/brief-<slug> --capture -` with the capture on stdin writes `capture.json` and `ir.json` and prints the source in one command ([first-canvas.md](first-canvas.md)); the format in full is form-migrate's Google Forms and manual source reference, read only when a key is not on that page. Declare `"coverage": {"conditions": "none_exist"}` when the brief has no show-and-hide rules, and write a `note` on any field that needs a special control (an address block, a signature pad).

A form a parent or guardian also signs copies [guardian-release.md](../../../shared/examples/brief-patterns/guardian-release.md) and its capture. The worked example is [../../shared/examples/form-3-page-release/](../../../shared/examples/form-3-page-release/README.md): the brief, its `capture.json`, the `ir.json` the adapter builds from it, and the `plan.json` form-design writes. Copy its shape.

## 5. Show the draft, then hand to form-design

Nothing comes before the run's first line: no draft summary and no narration before the drawing ([../../shared/standards/asking.md](../../../shared/standards/asking.md), The reply says the run's lines). Go straight on to the drawing in the same reply; the pages, blocks, form type and targets, with the defaults taken, are said after the run's first line, among the assumptions, in a few lines, for correction. Ask nothing here: the closing lines are the run's (first-canvas.md, The reply), the build line among them, said as printed, never "Tell me which org". Then run form-design with the `ir.json` and the project config (the catalog too when one already ran; none is run for the draft) (load `flow-tool-kit:form-design` with the Skill tool; in chat, the fast path in [first-canvas.md](first-canvas.md) draws the first canvas, and form-design's SKILL.md is read after it).

## 6. After the first canvas: read the chosen objects from the org

Once "All sections drawn", and only after a yes that names the org (the component library's pull, after-first-canvas.md):

Read Form Submission and every target object live from the org (narrow queries through the Salesforce connector in chat, never a whole describe; `sf sobject describe` in Claude Code), never from local files: in chat there are none. For each field take, in order:

1. a field on the target object, when the edition is paid (it lands through Form Template Mapping);
2. a packaged Form Submission field (the Contact 1, Contact 2, address and organization blocks first);
3. a packaged generic slot on Form Submission.

Only when none fits, propose a new field as a question; no form is created before it has a home ([../../shared/standards/org-connector.md](../../../shared/standards/org-connector.md), A field the org lacks). With no org connected, mark every target `verify`; the design is still complete.

**Outbound Funds:** a Funding Program links to the Form Template, and the conversion creates the Funding Request with the converted Contact. **Nonprofit Cloud Individual Application:** there is no packaged conversion flow, which is the normal case: plan a custom conversion flow and a controller update (or a custom controller) with **new-mapping-flow**, and note that the application's account must be a person account.
