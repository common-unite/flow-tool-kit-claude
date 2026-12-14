# Form-type rules and house rules: header, buttons, indicator, page headings, first page, and the defaults for every form

The one table every Flow Tool Kit form follows: form-design, build-template, build-form-component, form-migrate and ftk-start's brief mode all read it. **With a source form the partner wants to look like the original** (`intake.source_fidelity` `original`, the person's answer), the original's layout, sections, order, wording and colours win: apply a row or house rule only where it does not change what the original shows (the always rules below hold either way), and list every change the online form forces in `changes_from_source`. The one house rule that always applies is the Address component for every address (below), unless the partner asks for a custom address; a question the Address component lacks, such as County, goes in its own section beside it. With the original look nothing is added that the source does not show: no question, subtitle, description or help text of our own. Variety between forms comes from sections, images, field shapes and capabilities, never from breaking a row.

Pick the row from the form's kind, page count and length. **Long** means an application or grant with three or more pages, or any other form with three or more pages and about 10 minutes or more, counted as the pages' Estimated Time added up. "Banner" always means the Banner section in the template header, never a page header repeating the title.

| # | Form | Header | Buttons | Indicator and stages mode | Page headings | First page |
|---|---|---|---|---|---|---|
| 1 | Survey, one page | Banner Compact, Small, placement `singleCardHeader` | Footer bar, `spread`. Submit label Submit Survey | Hidden (`Hide_Stage_Indicator__c`). Stages off. Each question section is a Survey Section | None | A meaningful label. No intro page |
| 2 | Survey, two or more pages | Banner Compact, Small, `singleCardHeader` without the vertical indicator; Overlay, `header` with it (row 6) | Two pages: Footer bar, `spread`. Three or more: Docked. Continue on every page, Submit Survey on the last | Two pages: hidden. Three or more and long: row 6. Three or more and shorter: plain pages, indicator hidden, review screen off | Page headings (below): the banner's subtitle or a Stacked page header | A meaningful label, never Welcome |
| 3 | Simple single-page form (contact, sign-up, request) | Banner Compact, Small, `singleCardHeader` | Footer bar, `spread` | Hidden. Stages off | None | A meaningful label; no cover page |
| 4 | Two pages (details, then a release or a second task) | Banner Compact, Small, `singleCardHeader` | Footer bar, `spread`. The forward button reads Continue | Hidden. Stages off | Page headings (below), with no Page n of m | A meaningful label |
| 5 | Three or more pages, not an application or grant, not long (registration, intake, onboarding) | Banner Compact, Small, `singleCardHeader`: the banner stays flush with square bottom corners | Docked, `spread`. Continue on every page | Hidden (`Hide_Stage_Indicator__c`). Stages off | Page headings (below): with no indicator, the page's title and Page n of m say where the respondent is | A meaningful label. As a rule no intro page |
| 6 | Long: an application or grant with three or more pages, or any form with three or more pages and about 10 minutes or more, long surveys included | Banner Overlay, Small, placement `header`, and `Stage_Mode_Layout__c` Display Template Header so the banner sits above the stage list | Docked, `center`, with Save Progress. Inside a step the package shows Return, Save Progress, Mark Complete; the overview shows Save Progress | Stages mode, Save Progress, `vertical` indicator, review screen | A Stacked page header on each step (Page headings, below); stage rows show each page's label, description and minutes; every section titled with a one-line subtitle (with the original look, only the subtitles the source prints) | The one valid place for an intro page, and only when it helps: an About the Program or Learn More page before the application, button Learn More or Get Started. Question stages are named for what they ask, button Start Step |

On every row:

- every page has a description of at least two sentences, and every section a title and a one-line description (headerless only for a follow-up or a note), except with the original look (a source form with `intake.source_fidelity` answered `original`): a page or section carries only the source's own words, so it has no description or subtitle the source does not print, and every section still has its title, the source's heading;
- a page break needs a stated reason;
- a form of consents and terms closes with the electronic signature;
- **always rules** (below): a source signature is never dropped, an application has the signature and one "I certify", a second signer is Contact 2 with their own fields, an age rule uses Age (Calculated), the client's facts stay as written;
- payment stays its own step when that is the workflow;
- no path indicator on a Form Template page, and no `footer base` or `footer path`;
- On a form of three or more pages, a Stacked page header may carry Page n of m as its kicker, never as the title. One- and two-page forms need none;
- never the same title twice, one right under the other: a first section named like the page header or the banner above it has no header of its own (Page headings, below);
- the forward button reads Continue, never Next;
- most forms need no intro page; never leave a page labelled Welcome.

## Why each choice

- **Footer bar on one or two pages, Docked on three or more:** a short form ends where the card ends; on long pages the docked bar stays in reach.
- **No indicator outside stages mode:** the out-of-the-box base indicator reads as clutter on an ordinary multi-page form; each page says what it is instead (Page headings, below). The vertical indicator belongs to stages mode.
- **Compact banner without the vertical indicator:** it blends into the card as the form's title and leaves the page's own heading the room; Overlay stands alone beside the vertical indicator.
- **Stages mode for long forms:** people finish long applications over several sittings, so they need Save Progress, a start screen with each step's minutes, and a review before submitting.
- **Square bottom corners without the vertical indicator:** the banner is the top of the form card; only beside the vertical indicator does it stand alone with rounded corners.
- **Templates keep the default theme:** a brand goes in Form Style values, which an admin can still change in the Style Editor. A template never gets its own new Form Theme record.

## Page headings

How each page of a multi-page form says what it is. Every page header the run writes is the package's **Stacked** header (`Header_Style__c` `hero`, shown with `Show_Header__c`), and it fills itself from the page's merge fields, so it stays right when an admin renames or reorders a page:

| Part | Field | Written |
|---|---|---|
| Title | `Header_Title__c` | `{{$Page.FlowToolKit__Page_Label__c}}` |
| Kicker (pretitle) | `Header_Kicker__c` | `Page {{$Page.Number}} of {{$Page.Count}}`, only on a form of three or more pages |
| Body | `Header_Lead__c` | `{{$Page.FlowToolKit__Description__c}}`, when the page has a description: what people need to know to fill the page in |
| Badges | `Header_Tags__c` | In stages mode, the step's minutes (`{{$Page.FlowToolKit__Estimated_Time__c}} min`); others only where they help |

`{{$Page.Number}}` and `{{$Page.Count}}` count the visible pages. Packaged fields keep their `FlowToolKit__` prefix; a custom page field works the same way. Page n of m is the kicker only, never the title and never a badge.

- **Stages mode:** a Stacked page header on every step.
- **Multi-page without stages:** one of two patterns, chosen for the form and recorded in the plan's `page_headings` with its reason, which the canvas notes show so a reviewer can flip it (set `page_headings.pattern` and add `page_headings` to `keep`):
  1. `banner`, a very simple form (the template needs no subtitle of its own, and every page is short: two sections or fewer, about two minutes or less): the Compact banner's title is the form's title and its subtitle is the current page's title by merge field (`{{$Page.FlowToolKit__Page_Label__c}}`). No page headers.
  2. `page`, a template with its own title and subtitle, or a page that needs explaining: a Stacked page header on each page as above.

  Pattern 1 needs the template header to read the page, which a later Flow Tool Kit release brings. Until then the design may show pattern 1, and build-template builds pattern 2 and says so.
- **A plain review request** ("can we switch out the header", "add a page title and numbering here", "show which page they are on") is answered with this Stacked header and its merge fields, never a title typed into one page.
- **Never the same title twice.** When the banner's title, its page title or the page header's title says the same as the first section's title right under it, that section has no header and a clean frame (its title stays as its name in Form Builder, `Title__c`). An untitled section is never named for its page. form-design's check stops on a repeated title.

## House rules for Flow Tool Kit forms

Defaults for every form: apply them on the first run, and depart from one only when the person asks or the source gives a clear reason, saying so in the plan's notes. The form-type rules (header, buttons, indicator, first page) are the table above.

### Structure

- **The source's page structure, when the partner wants the original look.** With `source_fidelity` `original` the source's pages are kept: a one-page paper form becomes one page, each of its blocks a section, and splitting it is a question, never the design. With `optimised` the house structure from the table above applies (pages by topic, the row's indicator and buttons), and every page change is listed in `changes_from_source` as a design change.
- **Keep the source's blocks.** Each block in the source (a fieldset, a titled text block, a consent) is its own page section with its own title. Combine two only when it adds real value, and say why. Unrelated blocks (a photo request and an emergency text opt-in) never share a section.
- **Titles are the source's words, never ids.** Each page and section takes its title from the read's labels (plan_form.py's `TITLES` and `REPEATS` lines), and a group with none is named from its questions, never a source id such as `tfa_193` (the draw stops on one).
- **One block, one page section.** Each framed block is its own page section with its own frame, title and icon, so an admin edits it in one place and the build makes it a separate section.
- **A framed block holds all its questions.** What the source prints in one framed block is drawn and built in one frame: a part shown on an answer is that section's own fields, in the source's order, each with the rule as its own condition, and a line of text above the part is the first one's help. A question moved into a section of its own under the frame stands outside its box. form-design's check names each one, and stops on it with the original look; a block the source prints outside the frame, or the person says is meant to stand there, says so in `outside_frame`. A parent, guardian or co-signer's own section (Contact 2, their signature) is not such a block: it may stand under the frame.
- **A section's number is written once.** When the source prints a number in a badge and the words beside it already say it, the title is the words: "Section 1: Applicant Information", never "1 Section 1: Applicant Information". A badge that is the only number stays in the title ("1 Applicant Information"). A title only a person can tell ("1 Section 1 Review", "1 Step 1 of 4") is asked, never changed (what a photo or a screenshot does not show is an unknown with the draft instead). A title that really repeats its number says why in `title_number`.
- **One consent, one section.** Its text goes in the section's rich text above the choice, never in help text under the field, which renders too small. An agreement, waiver or policy it names is linked, or its full text sits closed under its own title (`rich_text_collapsed`, an accordion), whichever the source gives; with neither, ask for it. Never a bare reference to text that is not there.
- **An intro page is never empty.** A page with no questions (About the Program, About the Role) holds its detailed description: what it is, who it is for, what to expect, what to have ready, written from the website, the source or the documents given (with the original look, the source's own words). It goes in a section's rich text or the page's body text (`Details__c`, shown above the page's sections); both are drawn and built.
- **A signature in the source is the built-in signature.** A signature line, "electronic signature" or "type your name to sign" becomes one section with Printed Name (`Electronic_Signature_Print__c`), Date (`Electronic_Signature_Date__c`) and the signature pad (`Electronic_Signature__c`, control `SignaturePad`), in that order, never a typed name alone (form-design's check stops on it). Its "I certify" statement is one attestation: the statement is the card's text, and a label it already opens with is not repeated as a title.
- **The source's own heading stays.** With the original look, the organization name, tagline and form label the source prints at the top go in the banner (record them in `source.header`), and a logo the source shows is cut from it into `images.logo` when there is no brand kit, so it becomes an Asset File and the template's Logo Override.
- **A form of consents and terms closes with the electronic signature**, even when the source records agreement only by submitting: a last Signature section with Printed Name (`Electronic_Signature_Print__c`), Date (`Electronic_Signature_Date__c`) and the signature pad (`Electronic_Signature__c`). When the source signs with a typed name, add the pad and the date under it in the same section. Note it as an addition in the plan's notes.
- **A follow-up question sits right under the field it qualifies**, in the same section, with the rule as its own condition. Only when that field is in a shared block, the follow-up gets its own clean section right after the block, with no header, the source's question as the section text and the source's own option label.
- **Every source text block stays on the form**, the closing "what happens next" block too; never move one to the confirmation message.

### Always rules: signatures, a second signer, ages and facts

These hold on every form, the original look included, whoever fills it in.

- **A source signature is never dropped, and never becomes something else.** When the source has a signature line, the plan has the built-in signature from the start, whoever keys the form in: staff entering signed paper forms changes nothing. Never offer a "signed paper form received" box, an upload of the signed page or a typed name in its place. **The signature is required**, guardian's included, as an assumption listed with the draft; only a source that says it is optional, or the person's own answer, changes it. It is never asked, whoever keys the form in. A signature inside a block the form drops (a card payment block) stays: it moves to its own last section.
- **Every application has the built-in signature and one "I certify".** An application, grant or registration that a person signs ends with the built-in signature section and one attestation. When the source or the brief has neither, show each on the design as a suggestion the person approves or declines (the reader writes them as `suggestion` findings in `ir.json` and as Suggested additions in questions.md). Never add one silently, the original look included. build-template refuses a draft while a suggestion is neither approved nor declined.
- **County sits in its own section beside the address.** County is never added or suggested by default: it appears only when the source form has it or the person asks for it.
- **A parent, guardian or co-signer beside the respondent is Contact 2, with their own signature and consent fields.** Their name, email, phone and relationship are the packaged Contact 2 block (`Contact2_First_Name__c`, `Contact2_Last_Name__c`, `Contact2_Email__c`, `Contact2_Phone__c`, `Contact2_Relationship_to_Contact1__c`), never new submission fields, and they become a Contact: on a paid edition the section is a Contact form whose Form Template Mapping fills that block, on a free one a Form Submission form, and `Conversion_Rules__c` includes `Contact2` either way (with Contact 2 Add to Account only when the Account is their household, never a school or referring organization). Saying the guardian's details stay on the submission is wrong. Their signature and consents are fields of their own. The package has none for Contact 2, so they are new fields, named for the role and listed in `questions` like any new field: `Guardian_Signature__c` (Rich Text, control SignaturePad), `Guardian_Signature_Print__c`, `Guardian_Signature_Date__c`, `Guardian_Liability_Waiver__c`, `Guardian_Photo_Video_Consent__c`, `Guardian_Consent__c`. They never write the respondent's `Electronic_Signature*`, waiver or consent fields: both answer on one submission, so the second would replace the first. A form draws as many signature pads as it has Rich Text fields for them. When the parent is the only person who signs, theirs is the built-in signature; when someone else on the form agrees to something too, the parent's agreements stay on the Guardian consent fields.
- **The guardian signs on the form.** When the brief or source says a guardian signs if the respondent is under 18, the guardian's section goes on that page, shown by the age rule. Nothing moves off the form (an emailed link, a second form) unless the person asks for it.
- **An under-18 rule is Age (Calculated) less than 18, everywhere.** Every age rule ("under 18", "18 or older", "65 and over") reads the package's calculated age of the person it is about, `FlowToolKit__Contact1_Age_Calculated__c` (or `FlowToolKit__Contact2_Age_Calculated__c`), a formula on that person's birthdate that stays right every day. Write it as two conditions joined by AND: the age `NOTBLANK`, and the age `<` `18`; an empty number compares as 0, so without the first the section shows before the birthdate is answered. The birthdate question is `Contact1_Birthdate__c`, or a Contact form's Birthdate mapped to it, with Trigger Formula Recalculations on (the plan field's `"config": {"triggerFormulaRecalculation__c": true}`), or the age does not change until the form is saved. Never a birthdate compared with a date fixed on the day of the build, a deadline or a program date, and never an extra "Are you under 18?" question beside the date of birth; a question the source itself asks stays.
- **Offer only what is documented.** A recommended option is something these standards, the references or the package's own notes say Flow Tool Kit does. If the person asks for something they do not cover, say it is not confirmed and what would have to be checked. Never propose it.
- **The client's facts stay as written.** Dates, amounts, times and names are copied from the brief or the source, never replaced with a placeholder. A suspected mistake ("July 7 is not a Tuesday in 2027") is kept as written and listed with the draft's assumptions, for the person to correct; it is never asked.

### Words

- **Use the source's own words, in full**: instructions, notes and long labels word for word. Leave out only a line the rebuild makes untrue (a date-format note above a date picker), and say so.
- **Legal and policy text keeps the source's formatting**: headings, numbering, indented items, underlines and blank lines, inside a 16px body.
- **No em-dashes in copy.** Use a colon, a comma or a new sentence.
- **Rich text a respondent reads is 16px or larger**, set inside the rich text itself (`<p style="font-size: 16px">`, the same on `<li>`). No `line-height` in a rich text field (the confirmation message, the closed message, a page's text, a header): Salesforce takes it out when it saves one, and the form's own line spacing is a style. A section's own text (`rich_text`) is part of its form and keeps it. The stored copy is scaled by the form's Text size (24px at 150%), because the package's font scale reaches labels and inputs but not an inline size; draw_plan.py does this.
- **Dividers carry a title, a subtitle that explains the next block, and an icon.** Leave out a divider with nothing to say.

### Frames and headers

- **Every section that holds fields has a frame** (`box`). `clean` is only for a headerless section: a follow-up to a shared block, a lone question on a highlight bar, a standalone note on a highlight bar, or a first section whose title the page header or banner right above it already says.
- **Framed sections use the Outlined header** (title on the border), the icon at the large size, transparent behind it.
- **Inside a frame:** 20px from the border to the fields and header text, even left and right, 24px under the last field; title, subtitle and fields share one left edge.
- **Section frames sit 68px apart**, border to border: Top Margin `xx-large` on every page section after the first, and Bottom Margin `none` (a bottom margin lands inside a framed section, under its last field). The first section of a page has Top Margin `none`, so it sits right under the banner or page header. Flow Tool Kit has no Form Styles setting for the gap between sections yet; when it has one, the gap moves there and the per-section margins go.
- **A question with a long label, or a note that stands alone, may go without a section header**: the source's text in the section text, the field's label hidden. A note uses the rich text `highlight` variant (a brand bar on the left), never an info message card.
- **One field under the section's own text hides its label** (`label-hidden`); the label stays for screen readers. A plain checkbox keeps its label, which is the option beside the box.
- **Two long questions, two sections**, each with its paragraph as the section text and the label hidden.
- **Icons are always `utility:` icons**, never `standard:`, `custom:`, `action:` or `doctype:`, and not the same icon on neighboring sections.

### Controls and widths

- **Width fields by their expected answer**: first name narrower than last name, email wider than phone. Phones span 12. A field whose label runs more than a few words, and any choice under it, spans 12.
- **Addresses use the Address component** (it has address search), never separate text fields, for every address, a second one too. On Text address fields the canvas draws no country list. Every address is its row and all five parts, Country included: the package draws one blank box for an address missing a part.
- **Never ask how an address is stored, and never claim it needs State and Country/Territory Picklists.** Build separate fields mapped into the standard Contact address, which works with or without the picklists. Only custom Address fields depend on the picklists being configured (and on the org setting Use custom address fields); mention that only when the org already uses them.
- **Use pickers that enforce the rule** rather than the source's workaround (a Primary/Alternate checkbox grid becomes a required primary choice plus an optional alternate).
- **A date asked as Month, Day and Year is one date question** (`DateInput`) on one date field, the other two parts in `dropped` (the `DATES` line); three picklists are refused.
- **A question picked several at a time is one `MultiPicklist`** on one field (the `MULTI` line), never a box or a field per choice.
- **Counts use the number stepper. Money uses currency;** calculated amounts are read-only with the rate in help text.
- **Joined radio buttons only for short option sets.** **Short choice sets sit side by side** (six or fewer options of a few words: `columns` `auto`, which wraps at content width), the original look included: a source that prints them in a row stays side by side, never a number of fixed-width columns copied from the page; **longer multi-select lists stack one per row.** With the original look the source's layout wins for longer lists. An "Other" write-in sits on the row of its choices (the choices at width `shrink`, the write-in beside them, its label hidden and a placeholder).
- **An answer that may run past one line** (allergies, medications, accommodations, an answer in your own words) is a text area, opened taller than the package's two lines: its minimum height (`textAreaMinHeight__c`, 120px), which the run writes.
- **A list whose length an organization may change** (references, household members, past jobs) is one Repeater with its minimum and maximum, never numbered copies (the repeating rows standard, which build-repeater and repeating-data carry).
- **One photo uses Image Upload** (a Rich Text Area field with the image upload type; `Contact1_Profile_Photo__c` is the packaged home for a person's photo). File Upload is for documents or several files.
- **Draw only what the live form shows, in the state it opens in**: an image upload empty, a signature pad blank, a picker unchosen. Every setting on the canvas must exist in the package, or the plan marks it a gap.

### Style

- **Inputs need edges people can find**: Style Editor Borders `#8A8A8A` and Border thickness 150% on every first run. Section frames keep their brand border through the section tokens, so this changes inputs only.
- **Text and inputs at 150%, field spacing 125%** unless the brand kit says otherwise.
- **Templates keep the default theme.** The brand goes in Form Style values, never a new Form Theme record.
- **Sample images come from the package's photos** (the design system's `assets/`), never an empty image slot or an outside photo; the organization's own photos replace them once chosen. How an image reaches the canvas is form-design's job (its drawing reference, Images): in Claude Code as an upload to the canvas, in claude.ai chat as a canvas file the drawing script writes into the publish batches itself, never an upload or a copy by hand.

### The banner is the template header

Every form gets a banner in the Form Template header, not a logo row and not a page header repeating the title. It carries the form's title and a one-line subtitle in the organization's voice, up to three tags (season, time to complete, audience), a background photo with a scrim so the text stays readable, and the logo on a white card at the right.

- **No vertical indicator** (every form outside stages mode, one page or several): layout Compact, height Small, placement `singleCardHeader`, flush on the form card with square bottom corners, unless the person asks for another. On a very simple multi-page form its subtitle is the page's title (Page headings, above).
- **Vertical indicator or stages mode:** Overlay at Small height, placement `header`, rounded on all corners, with one or two tags. The scrim, the tags' color and the logo's card are the package's own: no header the build uses sets them.
- **Split** only for a very simple title, never the default. Medium and Large only for a form that features its photo.
- The banner does not show on the confirmation or inactive screens (package behavior), so the canvas does not draw it there.
