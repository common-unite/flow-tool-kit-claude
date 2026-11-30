# Form-type rules and house rules: header, buttons, indicator, page headings, first page, and the defaults for every form

The one table every Flow Tool Kit form follows: form-design, build-template, build-form-component, form-migrate and ftk-start's brief mode all read it. **With a source form the partner wants to look like the original** (`intake.source_fidelity` `original`, the default), the original's layout, sections, order, wording and colours win: apply a row or house rule only where it does not change what the original shows, and list every change the online form forces in `changes_from_source`. The one house rule that always applies is the Address component for every address (below), unless the partner asks for a custom address; a question the Address component lacks, such as County, goes in its own section beside it. With the original look nothing is added that the source does not show: no question, subtitle, description or help text of our own. Variety between forms comes from sections, images, field shapes and capabilities, never from breaking a row.

Pick the row from the form's kind, page count and length. **Long** means an application or grant with three or more pages, or any other form with three or more pages and about 10 minutes or more, counted as the pages' Estimated Time added up. "Banner" always means the Banner section in the template header, never a page header repeating the title.

| # | Form | Header | Buttons | Indicator and stages mode | Page headings | First page |
|---|---|---|---|---|---|---|
| 1 | Survey, one page | Banner Compact, Small, placement `singleCardHeader` | Footer bar, `spread`. Submit label Submit Survey | Hidden (`Hide_Stage_Indicator__c`). Stages off. Each question section is a Survey Section | None | A meaningful label. No intro page |
| 2 | Survey, two or more pages | Banner Overlay, Small; `singleCardHeader` without the vertical indicator, `header` with it | Two pages: Footer bar, `spread`. Three or more: Docked. Continue on every page, Submit Survey on the last | Two pages: hidden. Three or more and long: row 6. Three or more and shorter: plain pages, indicator hidden, review screen off | A page header on each page (its label and the first sentence of its description) | A meaningful label, never Welcome |
| 3 | Simple single-page form (contact, sign-up, request) | Banner Compact, Small, `singleCardHeader` | Footer bar, `spread` | Hidden. Stages off | None | A meaningful label; no cover page |
| 4 | Two pages (details, then a release or a second task) | Banner Overlay, Small, `singleCardHeader` | Footer bar, `spread`. The forward button reads Continue | Hidden. Stages off | None | A meaningful label |
| 5 | Three or more pages, not an application or grant, not long (registration, intake, onboarding) | Banner Overlay, Small, `singleCardHeader`: the banner stays flush with square bottom corners | Docked, `spread`. Continue on every page | Hidden (`Hide_Stage_Indicator__c`). Stages off | A page header on each page (its label and the first sentence of its description): with no indicator, it says where the respondent is | A meaningful label. As a rule no intro page |
| 6 | Long: an application or grant with three or more pages, or any form with three or more pages and about 10 minutes or more, long surveys included | Banner Overlay, Small, placement `header`, and `Stage_Mode_Layout__c` Display Template Header so the banner sits above the stage list | Docked, `center`, with Save Progress. Inside a step the package shows Return, Save Progress, Mark Complete; the overview shows Save Progress | Stages mode, Save Progress, `vertical` indicator, review screen | Stage rows show each page's label, description and minutes; every section titled with a one-line subtitle (with the original look, only the subtitles the source prints) | The one valid place for an intro page, and only when it helps: an About the Program or Learn More page before the application, button Learn More or Get Started. Question stages are named for what they ask, button Start Step |

On every row:

- every page has a description of at least two sentences, and every section a title and a one-line description (headerless only for a follow-up or a note), except with the original look (a source form with `intake.source_fidelity` answered `original`): a page or section carries only the source's own words, so it has no description or subtitle the source does not print, and every section still has its title, the source's heading;
- a page break needs a stated reason;
- a form of consents and terms closes with the electronic signature;
- payment stays its own step when that is the workflow;
- no path indicator on a Form Template page, and no `footer base` or `footer path`;
- no "Page N of M" heading anywhere: the indicator or the stage list already shows position, and one- and two-page forms need none;
- the forward button reads Continue, never Next;
- most forms need no intro page; never leave a page labelled Welcome.

## Why each choice

- **Footer bar on one or two pages, Docked on three or more:** a short form ends where the card ends; on long pages the docked bar stays in reach.
- **No indicator outside stages mode:** the out-of-the-box base indicator reads as clutter on an ordinary multi-page form; each page opens with its own page header instead. The vertical indicator belongs to stages mode.
- **Stages mode for long forms:** people finish long applications over several sittings, so they need Save Progress, a start screen with each step's minutes, and a review before submitting.
- **Square bottom corners without the vertical indicator:** the banner is the top of the form card; only beside the vertical indicator does it stand alone with rounded corners.
- **Templates keep the default theme:** a brand goes in Form Style values, which an admin can still change in the Style Editor. A template never gets its own new Form Theme record.

## House rules for Flow Tool Kit forms

Defaults for every form: apply them on the first run, and depart from one only when the person asks or the source gives a clear reason, saying so in the plan's notes. The form-type rules (header, buttons, indicator, first page) are the table above.

### Structure

- **The source's page structure, when the partner wants the original look.** With `source_fidelity` `original` the source's pages are kept: a one-page paper form becomes one page, each of its blocks a section, and splitting it is a question, never the design. With `optimised` the house structure from the table above applies (pages by topic, the row's indicator and buttons), and every page change is listed in `changes_from_source` as a design change.
- **Keep the source's blocks.** Each block in the source (a fieldset, a titled text block, a consent) is its own page section with its own title. Combine two only when it adds real value, and say why. Unrelated blocks (a photo request and an emergency text opt-in) never share a section.
- **One block, one page section.** Each framed block is its own page section with its own frame, title and icon, so an admin edits it in one place and the build makes it a separate section.
- **One consent, one section.** Its text goes in the section's rich text above the choice, never in help text under the field, which renders too small.
- **A signature in the source is the built-in signature.** A signature line, "electronic signature" or "type your name to sign" becomes one section with Printed Name (`Electronic_Signature_Print__c`), Date (`Electronic_Signature_Date__c`) and the signature pad (`Electronic_Signature__c`, control `SignaturePad`), in that order, never a typed name alone (form-design's check stops on it). Its "I certify" statement is one attestation: the statement is the card's text, and a label it already opens with is not repeated as a title.
- **The source's own heading stays.** With the original look, the organization name, tagline and form label the source prints at the top go in the banner (record them in `source.header`), and a logo the source shows is cut from it into `images.logo` when there is no brand kit, so it becomes an Asset File and the template's Logo Override.
- **A form of consents and terms closes with the electronic signature**, even when the source records agreement only by submitting: a last Signature section with Printed Name (`Electronic_Signature_Print__c`), Date (`Electronic_Signature_Date__c`) and the signature pad (`Electronic_Signature__c`). When the source signs with a typed name, add the pad and the date under it in the same section. Note it as an addition in the plan's notes.
- **A follow-up question sits right under the field it qualifies.** If that field is in a shared block, the follow-up gets its own clean section right after the block, with no header, the source's question as the section text and the source's own option label.
- **Every source text block stays on the form**, the closing "what happens next" block too; never move one to the confirmation message.

### Words

- **Use the source's own words, in full**: instructions, notes and long labels word for word. Leave out only a line the rebuild makes untrue (a date-format note above a date picker), and say so.
- **Legal and policy text keeps the source's formatting**: headings, numbering, indented items, underlines and blank lines, inside a 16px body.
- **No em-dashes in copy.** Use a colon, a comma or a new sentence.
- **Rich text a respondent reads is 16px or larger**, set inside the rich text itself (`<p style="font-size: 16px; line-height: 1.5">`, the same on `<li>`). The stored copy is scaled by the form's Text size (24px at 150%), because the package's font scale reaches labels and inputs but not an inline size; draw_plan.py does this.
- **Dividers carry a title, a subtitle that explains the next block, and an icon.** Leave out a divider with nothing to say.

### Frames and headers

- **Every section that holds fields has a frame** (`box`). `clean` is only for a headerless section: a follow-up, a lone question on a highlight bar, or a standalone note on a highlight bar.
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
- **Counts use the number stepper. Money uses currency;** calculated amounts are read-only with the rate in help text.
- **Joined radio buttons only for short option sets.** **Short choice sets sit side by side** (four or fewer options of a few words: `columns` `auto`, which wraps at content width); **longer multi-select lists stack one per row.** With the original look the source's layout wins. An "Other" write-in sits on the row of its choices (the choices at width `shrink`, the write-in beside them, its label hidden and a placeholder).
- **An answer that may run past one line** (allergies, medications, accommodations) is a text area.
- **One photo uses Image Upload** (a Rich Text Area field with the image upload type; `Contact1_Profile_Photo__c` is the packaged home for a person's photo). File Upload is for documents or several files.
- **Draw only what the live form shows, in the state it opens in**: an image upload empty, a signature pad blank, a picker unchosen. Every setting on the canvas must exist in the package, or the plan marks it a gap.

### Style

- **Inputs need edges people can find**: Style Editor Borders `#8A8A8A` and Border thickness 150% on every first run. Section frames keep their brand border through the section tokens, so this changes inputs only.
- **Text and inputs at 150%, field spacing 125%** unless the brand kit says otherwise.
- **Templates keep the default theme.** The brand goes in Form Style values, never a new Form Theme record.
- **Sample images come from the package's photos** (the design system's `assets/`), never an empty image slot or an outside photo; the organization's own photos replace them once chosen. How an image reaches the canvas is form-design's job (its drawing reference, Images): in Claude Code as an upload to the canvas, in claude.ai chat as a canvas file the drawing script writes into the publish batches itself, never an upload or a copy by hand.

### The banner is the template header

Every form gets a banner in the Form Template header, not a logo row and not a page header repeating the title. It carries the form's title and a one-line subtitle in the organization's voice, up to three tags (season, time to complete, audience), a background photo with a scrim so the text stays readable, and the logo on a white card at the right.

- **Single-page form:** layout Compact, height Small, placement `singleCardHeader`, unless the person asks for another.
- **No vertical indicator** (every form outside stages mode): the banner sits flush on the form card with square bottom corners, placement `singleCardHeader`.
- **Vertical indicator or stages mode:** Overlay at Small height, placement `header`, rounded on all corners; the scrim is the brand color, with one or two tags.
- **Split** only for a very simple title, never the default. Medium and Large only for a form that features its photo.
- The banner does not show on the confirmation or inactive screens (package behavior), so the canvas does not draw it there.
