# Form-type rules: the header, buttons, indicator and first page of each kind of form

Every Flow Tool Kit form follows the row of its own type. Find the row, read its section, then Every type. The rules that hold whatever the type are on two more pages, read with every row, both rows' when a form is two types: signatures, a second signer, ages and the client's facts in [form-always-rules.md](form-always-rules.md), and structure, words, frames, controls and style in [form-house-rules.md](form-house-rules.md).

**Contents**

- Find the row
- Row 1: a survey on one page
- Row 2: a survey on two or more pages
- Row 3: a simple single-page form
- Row 4: two pages
- Row 5: three or more pages, not long
- Row 6: a long form
- Every type
- Page headings
- The banner

## Find the row

| The form | Row |
|---|---|
| A survey on one page | 1 |
| A survey on two or more pages | 2, and 6 when it is long |
| A contact, sign-up or request form on one page | 3 |
| Two pages: the details, then a release or a second task | 4 |
| Three or more pages, not an application or grant, not long: registration, intake, onboarding | 5 |
| Long | 6 |

**Long** is an application or grant with three or more pages, or any other form with three or more pages and about 10 minutes or more, counted as the pages' Estimated Time added up.

**With a source form the partner wants to look like the original** (`intake.source_fidelity` `original`, the person's answer), the original's layout, sections, order, wording and colours win: a row or a house rule applies only where it does not change what the original shows, and every change the online form forces is in `changes_from_source`.

The always rules hold either way, and so does the Address component for every address, unless the partner asks for a custom one. Nothing is added that the source does not show: no question, section subtitle, page description or help text of our own (Q58).

Variety between forms comes from sections, images, field shapes and capabilities, not from breaking a row.

## Row 1: a survey on one page

The always rules ([form-always-rules.md](form-always-rules.md)) and the house rules ([form-house-rules.md](form-house-rules.md)) apply with this row.

- **Header:** the Banner Compact, Small, placement `singleCardHeader`. No page heading.
- **Buttons:** Footer bar, `spread`. The submit label is Submit Survey.
- **Indicator:** hidden (`Hide_Stage_Indicator__c`), stages off.
- Each question section is a Survey Section. No intro page.

## Row 2: a survey on two or more pages

The always rules ([form-always-rules.md](form-always-rules.md)) and the house rules ([form-house-rules.md](form-house-rules.md)) apply with this row.

- **Header:** the Banner Compact, Small, `singleCardHeader` without the vertical indicator; Overlay, `header` with it (row 6). A page heading on each page (Page headings).
- **Buttons:** Continue on every page, Submit Survey on the last. Two pages: Footer bar, `spread`. Three or more: Docked.
- **Indicator:** two pages: hidden. Three or more and long: row 6. Three or more and shorter: plain pages, indicator hidden, review screen off.

## Row 3: a simple single-page form

The always rules ([form-always-rules.md](form-always-rules.md)) and the house rules ([form-house-rules.md](form-house-rules.md)) apply with this row.

- **Header:** the Banner Compact, Small, `singleCardHeader`. No page heading and no cover page.
- **Buttons:** Footer bar, `spread`.
- **Indicator:** hidden, stages off.

## Row 4: two pages

The always rules ([form-always-rules.md](form-always-rules.md)) and the house rules ([form-house-rules.md](form-house-rules.md)) apply with this row.

- **Header:** the Banner Compact, Small, `singleCardHeader`. Page headings, with no Page n of m.
- **Buttons:** Footer bar, `spread`. The forward button reads Continue.
- **Indicator:** hidden, stages off.

## Row 5: three or more pages, not long

The always rules ([form-always-rules.md](form-always-rules.md)) and the house rules ([form-house-rules.md](form-house-rules.md)) apply with this row.

- **Header:** the Banner Compact, Small, `singleCardHeader`: flush with the card, square bottom corners. Page headings: with no indicator, the page's title and Page n of m say where the respondent is.
- **Buttons:** Docked, `spread`: on long pages the docked bar stays in reach. Continue on every page.
- **Indicator:** hidden (`Hide_Stage_Indicator__c`), stages off: the packaged base indicator reads as clutter on an ordinary form.
- As a rule no intro page.

## Row 6: a long form

The always rules ([form-always-rules.md](form-always-rules.md)) and the house rules ([form-house-rules.md](form-house-rules.md)) apply with this row.

People finish a long application over several sittings, so they need Save Progress, a start screen with each step's minutes, and a review before submitting. Long surveys are here too.

- **Header:** the Banner Overlay, Small, placement `header`, and `Stage_Mode_Layout__c` Display Template Header, so the banner sits above the stage list.
- **Buttons:** Docked, `center`, with Save Progress. Inside a step the package shows Return, Save Progress, Mark Complete; the overview shows Save Progress.
- **Indicator:** stages mode, Save Progress, the `vertical` indicator, the review screen.
- **Page headings:** a Stacked page header on each step. Stage rows show each page's label, description and minutes; every section is titled with a one-line subtitle (original look: only the source's own).
- **First page:** the one place for an intro page, and only when it helps: an About the Program or Learn More page before the application, button Learn More or Get Started. Question stages are named for what they ask, button Start Step.

## Every type

- **A page's label says what the page asks,** the first one too: never Welcome. Most forms need no intro page.
- **A page's description** is the source's or the person's words about that page, at least two sentences, or none: a generic intro ("Please answer the questions below") adds nothing.
- **A section's title and one-line description,** when the build is optimised (a brief, or a source with the optimised look): every section has both, headerless only for a follow-up or a note.
  - The description gives that section's context: the source's line under its heading, else the common section's own (`patterns/common-sections.json`) when the section asks every part it names, or a short line from what it asks. It is not filler and not the title again (Q56).
- **The original look adds none:** a page and a section carry only the source's words, a subtitle only where the source prints one, and each section keeps the source's heading (Q58).
- **A page break needs a stated reason.** Payment stays its own step when that is the workflow.
- **The forward button reads Continue,** not Next.
- **No path indicator** on a Form Template page, and no `footer base` or `footer path`.
- On a form of three or more pages, a Stacked page header may carry Page n of m as its kicker, never as the title. One- and two-page forms need none.
- **The template keeps the default theme** (form-house-rules.md, Style).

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
- **Never the same title twice.** When the banner's, page or page header's title matches the first section's title right under it, that section has no header of its own and a clean frame (`Title__c` keeps its name); its subtitle moves up (page header, or `page.subtitle` under a banner). An untitled section is never named for its page. form-design's check stops on a repeated title.

## The banner

Every form gets a banner: the Banner section in the Form Template header, not a logo row and not a page header repeating the title. It carries the form's title and a one-line subtitle in the organization's voice, up to three tags (season, time to complete, audience), a background photo with a scrim so the text stays readable, and the logo on a white card at the right.

- **No vertical indicator** (every form outside stages mode, one page or several): layout Compact, height Small, placement `singleCardHeader`, flush on the form card with square bottom corners, unless the person asks for another: it blends into the card as the form's title and leaves the page's own heading the room. On a very simple multi-page form its subtitle is the page's title (Page headings, above).
- **Vertical indicator or stages mode:** Overlay at Small height, placement `header`, rounded on all corners, with one or two tags. The scrim, the tags' color and the logo's card are the package's own: no header the build uses sets them.
- **Split** only for a very simple title, never the default. Medium and Large only for a form that features its photo.
- The banner does not show on the confirmation or inactive screens (package behavior), so the canvas does not draw it there.
