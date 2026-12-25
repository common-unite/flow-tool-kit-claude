# House rules: structure, words, frames, controls and style on every form

Defaults for every form, whatever its type ([form-type-rules.md](form-type-rules.md)): apply them on the first run, and depart from one only when the person asks or the source gives a clear reason, saying so in the plan's notes. Signatures, a second signer, ages and the client's facts: [form-always-rules.md](form-always-rules.md).

**Contents**

- Structure
- Words
- Frames and headers
- Addresses
- Controls and widths
- Style

## Structure

- **The source's page structure, when the partner wants the original look.** With `source_fidelity` `original` the source's pages are kept: a one-page paper form becomes one page, each of its blocks a section, and splitting it is a question, never the design. With `optimised` the form's own row applies (pages by topic, the row's indicator and buttons), and every page change is listed in `changes_from_source` as a design change.
- **Keep the source's blocks.** Each block in the source (a fieldset, a titled text block, a consent) is its own page section with its own frame, title and icon, so an admin edits it in one place. Combine two only when it adds real value, and say why. Unrelated blocks (a photo request and an emergency text opt-in) never share a section.
- **Titles are the source's words, never ids.** Each page and section takes its title from the read's labels (plan_form.py's `TITLES` and `REPEATS` lines), and a group with none is named from its questions, never a source id such as `tfa_193` (the draw stops on one).
- **A framed block holds all its questions.** What the source prints in one framed block is drawn and built in one frame: a part shown on an answer is that section's own fields, in the source's order, each with the rule as its own condition, and a line of text above the part is the first one's help.
  - form-design's check names each question that stands outside its box, and stops on it with the original look. A block the source prints outside the frame, or the person says is meant to stand there, says so in `outside_frame`.
  - A parent, guardian or co-signer's own section (Contact 2, their signature) is not such a block: it may stand under the frame.
- **A section's number is written once.** When the source prints a number in a badge and the words beside it already say it, the title is the words: "Section 1: Applicant Information", never "1 Section 1: Applicant Information". A badge that is the only number stays in the title ("1 Applicant Information").
  - A title only a person can tell ("1 Section 1 Review", "1 Step 1 of 4") is asked, never changed (what a photo or a screenshot does not show is an unknown with the draft instead). A title that really repeats its number says why in `title_number`.
- **One consent, one section.** Its text goes in the section's rich text above the choice, never in help text under the field, which renders too small. An agreement, waiver or policy it names is linked, or its full text sits closed under its own title (`rich_text_collapsed`, an accordion), whichever the source gives; with neither, ask for it. Never a bare reference to text that is not there.
- **An intro page is never empty.** A page with no questions (About the Program, About the Role) holds its detailed description: what it is, who it is for, what to expect, what to have ready, written from the website, the source or the documents given (with the original look, the source's own words). It goes in a section's rich text or the page's body text (`Details__c`, shown above the page's sections).
- **The source's own heading stays.** With the original look, the organization name, tagline and form label the source prints at the top go in the banner (record them in `source.header`), and a logo the source shows is cut from it into `images.logo` when there is no brand kit, so it becomes an Asset File and the template's Logo Override.
- **A form of consents and terms keeps how its source records agreement.** A typed-name signature gets the pad and the date under it in the same section; agreement only by submitting gets no signature of ours, only the question of the always rules (Q59).
- **A follow-up question sits right under the field it qualifies**, in the same section, with the rule as its own condition. Only when that field is in a shared block, the follow-up gets its own clean section right after the block, with no header, the source's question as the section text and the source's own option label.
- **Every source text block stays on the form**, the closing "what happens next" block too; never move one to the confirmation message.

## Words

- **Use the source's own words, in full**: instructions, notes and long labels word for word. Leave out only a line the rebuild makes untrue (a date-format note above a date picker), and say so.
- **Legal and policy text keeps the source's formatting**: headings, numbering, indented items, underlines and blank lines, inside a 16px body.
- **No em-dashes in copy.** Use a colon, a comma or a new sentence.
- **Rich text a respondent reads is 16px or larger**, set inside the rich text itself (`<p style="font-size: 16px">`, the same on `<li>`). The stored copy is scaled by an asked Text size (24px at 150%), because the package's font scale reaches labels and inputs but not an inline size; draw_plan.py does this.
- **No `line-height` in a rich text field** (the confirmation message, the closed message, a page's text, a header): Salesforce takes it out when it saves one, and the form's own line spacing is a style. A section's own text (`rich_text`) is part of its form and keeps it.
- **Dividers carry a title, a subtitle that explains the next block, and an icon.** Leave out a divider with nothing to say.

## Frames and headers

- **Every section that holds fields has a frame** (`box`). `clean` is only for a headerless section: a follow-up to a shared block, a lone question on a highlight bar, a standalone note on a highlight bar, or a first section whose title the page header or banner right above it already says.
- **Framed sections use the Outlined header** (title on the border), the icon at the large size, transparent behind it.
- **Inside a frame:** 20px from the border to the fields and header text, even left and right, 24px under the last field; title, subtitle and fields share one left edge.
- **Section frames sit 68px apart**, border to border: Top Margin `xx-large` on every page section after the first, and Bottom Margin `none` (a bottom margin lands inside a framed section, under its last field). The first section of a page has Top Margin `none`, so it sits right under the banner or page header.
- **A question with a long label, or a note that stands alone, may go without a section header**: the source's text in the section text, the field's label hidden. A note uses the rich text `highlight` variant (a brand bar on the left), never an info message card.
- **One field under the section's own text hides its label** (`label-hidden`); the label stays for screen readers. A plain checkbox keeps its label, which is the option beside the box.
- **Two long questions, two sections**, each with its paragraph as the section text and the label hidden.
- **Icons are always `utility:` icons**, never `standard:`, `custom:`, `action:` or `doctype:`, and not the same icon on neighboring sections.

## Addresses

- **Addresses use the Address component** (it has address search), never separate text fields, for every address, a second one too. On Text address fields the canvas draws no country list. Every address is its row and its parts, Country only if the source asks it: one missing another part draws one blank box. A question the component lacks, such as County, goes in its own section beside it.
- **Never ask how an address is stored, and never claim it needs State and Country/Territory Picklists.** Build separate fields mapped into the standard Contact address, which works with or without the picklists. Only custom Address fields depend on the picklists being configured (and on the org setting Use custom address fields); mention that only when the org already uses them.
- **A second address used only when it is different** ("Mailing address (if different)", a question "Is your mailing address different?", or "a home address and a mailing address if different"), on every route: two regular Address blocks, each in its own section, and between them one plain question, a checkbox on the packaged `Mailing_Same_As_Physical__c` ("Mailing address is the same as home address"; the source's words with the original look).
  - With the optimised look the question is an untitled section of its own; with the original look it ends the source's section. A rule on the second address's section hides it when they are the same (shows it when a question that asks "different" is ticked): the package shows and hides whole sections only.
  - The question is UX only (`ux_only`): saved to no record, never a new field, skipped by the build and the mapping flows; the field audit says "not saved, only shows or hides the next section". Each address lands as the address mapping says (Q54).

## Controls and widths

- **Width fields by their expected answer**: first name narrower than last name, email wider than phone. Phones span 12. A field whose label runs more than a few words, and any choice under it, spans 12.
- **Use pickers that enforce the rule** rather than the source's workaround (a Primary/Alternate checkbox grid becomes a required primary choice plus an optional alternate).
- **A date asked as Month, Day and Year is one date question** (`DateInput`) on one date field, the other two parts in `dropped` (the `DATES` line); three picklists are refused.
- **A question picked several at a time is one `MultiPicklist`** on one field (the `MULTI` line), never a box or a field per choice.
- **Counts use the number stepper. Money uses currency;** calculated amounts are read-only with the rate in help text.
- **Joined radio buttons only for short option sets.** **Short choice sets sit side by side** (six or fewer options of a few words: `columns` `auto`, which wraps at content width), the original look included: a source that prints them in a row stays side by side, never a number of fixed-width columns copied from the page.
- **Longer multi-select lists stack one per row.** With the original look the source's layout wins for longer lists. An "Other" write-in sits on the row of its choices (the choices at width `shrink`, the write-in beside them, its label hidden and a placeholder).
- **An answer that may run past one line** (allergies, medications, accommodations, an answer in your own words) is a text area, opened taller than the package's two lines: its minimum height (`textAreaMinHeight__c`, 120px), which the run writes.
- **A list whose length an organization may change** (references, household members, past jobs) is one Repeater with its minimum and maximum, never numbered copies (the repeating rows standard, which build-repeater and repeating-data carry).
- **One photo uses Image Upload** (a Rich Text Area field with the image upload type; `Contact1_Profile_Photo__c` is the packaged home for a person's photo). File Upload is for documents or several files.
- **Draw only what the live form shows, in the state it opens in**: an image upload empty, a signature pad blank, a picker unchosen. Every setting on the canvas must exist in the package, or the plan marks it a gap.

## Style

- **The canvas draws the package's own Text size, Input size, Border thickness and Field spacing (100%), label color (`#032d60`), border color and line spacing** unless someone asked for others, because a form saves only what was asked. With no brand asked, colors are the Form Theme's (brand `#52b552`).
- **Templates keep the default theme.** The brand goes in Form Style values, which an admin can still change in the Style Editor, never a new Form Theme record.
- **Sample images come from the package's photos** (the design system's `assets/`), never an empty image slot or an outside photo; the organization's own photos replace them once chosen. How an image reaches the canvas is form-design's job (its drawing reference, Images): in Claude Code as an upload to the canvas, in claude.ai chat as a canvas file the drawing script writes into the publish batches itself, never an upload or a copy by hand.
