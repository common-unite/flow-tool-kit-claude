# Brief: a three-page form with a release and signature

The worked example for a form described in plain words, with no source form and no org connected. All names and text are invented.

**The brief:** "A three-page form: page 1 an information screen; page 2 contact, demographic and organization information; page 3 a release with electronic signature."

**Copy it when** a request describes a short multi-page form that collects a person, optional demographics, an organization and a signed release: registrations, workshop sign-ups, program enrollments.

## Files

| File | What it is | Written by |
|---|---|---|
| `capture.json` | The brief as pages and fields, `platform: "brief"` | ftk-start brief mode |
| `ir.json` | The same document a converted form produces (schema 2.1, the signature's parts marked) | form-migrate's manual adapter (`build_from_file`), from `capture.json`; regenerate it, never patch it |
| `plan.json` | The design as data: pages, sections, controls, widths, copy and targets | form-design |

## What it shows

- **Form type.** Three pages, not an application or grant, counted at about 6 minutes: row 5 of the form-type rules. Stage indicator hidden, stages off, docked buttons that say Continue, Banner Compact Small, and on each page the Stacked page header filled by merge fields: the page's title, Page n of m as its kicker and its description as the body (`page_headings` says why).
- **The information page.** Kept because the brief asks for it and it carries real information. Labelled for its purpose ("About the Program", never "Welcome"), button Get Started, visible to respondents only, so staff reviewing a submission land on the questions. Its detailed description is its section's text, which the canvas draws and the build writes.
- **The mapping preference, on either edition.** The person's questions are a form on Contact and the organization's a form on Account, each field mapped with Form Template Mapping to the packaged Form Submission field it stands for (the Contact 1 block, the mailing fields behind one Address component, the organization block), so the packaged conversion flows fill the Contact and Account with no conversion rule changed. The demographic fields with their "prefer not to" values, the release's agreement box and the electronic signature stay on Form Submission. Every field named exists in every org, so nothing else needed checking with no org connected.
- **An address in its own section.** The mailing address is its own Mailing Address section beside Contact Information: an address section holds only its address.
- **The signature, whole.** The brief asks for an electronic signature, so page 3 has a Signature section of Printed Name, Date and the signature pad, in that order and all required, below the Release section's agreement box. Never a typed name alone, and nothing the brief does not have: no certification statement, no suggestion card.
- **Copy, optimised look.** A brief is built optimised for Flow Tool Kit: every page has a description of at least two sentences, every section a title and a subtitle that gives it context, and the confirmation runs three paragraphs. Facts the brief does not give are bracketed placeholders listed in `questions`.
- **Reuse and shape asked, even with no org.** Every component says `reason: "no catalog"` and records the shape question and its answer (JSON on the section), so build-template builds exactly what was agreed.
- **A confirmation email.** Every form that collects an email address gets one (`emails.confirmation`), with the same placeholders as the confirmation message.
- **No invented logic.** The brief has no show-and-hide rules, so the capture says `"conditions": "none_exist"` and the plan has none.

## With an org connected

org-catalog may find an existing Contact or Account form. form-design then offers to reuse it in place of the form-only one, mapped to the same Contact 1 and organization fields.
