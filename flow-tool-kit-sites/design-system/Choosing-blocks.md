# Choosing blocks

How to decide, section by section, which block, which design and which settings a client page uses. Read this before designing any page. Each block card (Hero, Cards and the rest) shows every design for that block, numbered (Hero 01 to Hero 29), in narrower columns and at phone width, and its README says when to use each; this page says how to choose across blocks.

A page is designed in four decisions, in this order. Each one narrows the next.

1. **What is the page for?** Pick the page pattern.
2. **What is each section's job?** Pick the block.
3. **What does the client actually have?** Pick the design that fits the content.
4. **Where does it sit in the page's rhythm?** Pick background, motion and surface.

## 1. The page pattern

Start every page from the closest Page example card and change it, never from a blank page.

| The page is for | Start from | Recommended section order |
| --- | --- | --- |
| Getting people to apply (a grant, a benefit, a program) | `PageFundingOpportunity` | Hero, attached StatsBar, Cards of what it funds, eligibility Callout, Steps, Cards or Comparison Table, Quote, closing band |
| Listing many things (funds, programs, opportunities) | `ExampleListingPage`, `PageRecordCards` | Short hero, filter or intro Callout, Record Cards in a Repeater, closing band |
| Recruiting volunteers | `PageVolunteer` | Mascot or photo hero, Cards of roles, Steps to a first shift, Action Card for limited spots, Quote, closing band |
| Explaining a program | `PageProgramExamples` | Split hero with bullets, Stats, Timeline or Steps, Carousel or Gallery, Quote |
| Selling a service or product (marketing) | `PageProgramExamples` (there is no marketing Page example yet), with the product and problem heroes (`Hero` 19 to 23) | Problem hero, Cards of the solution, Stats proof, Pricing, Quote, closing band |
| Showing the work (impact, annual report) | `PageImageBlocks` | Ken Burns or tall photo hero, Stats, Facts as bars, Gallery, Quote |
| A record's own page (an application, a fund) | `ExampleParentRecordPage`, `ExampleChildRecordPage` | Banner hero, 8/4 Section with the record's form or Tabs and an Action Card |

## 2. The section's job

Every section has one job. Name it, then use the block that does that job.

| Job | Block | Not this |
| --- | --- | --- |
| Open the page, say what it is | `Hero` | A Callout or Cards as the first section |
| Title a section, or a group of blocks | `Heading` (H2; H3 for a smaller title inside a section; one H1 per page) | A Callout, a Hero or a Divider used as a title |
| Long text from the record: a description, eligibility, how to apply | `Text` (paragraphs in columns, an accordion or tabs; empty items are left off) | A Callout or Cards description stretched to hold paragraphs |
| Answer "can I, when, how much" fast | `Hero` with `heroMedia: "facts"`, or `Facts` | Paragraphs of body copy |
| Prove it with numbers | `StatsBar` (Stats in the type picker): 4 or 5 stats with `countUp: true`, attached to the hero with `attachToPrevious` | Numbers buried in Cards or body copy |
| Show proportions or a split | `Facts` with `factsDisplay: "bars"` or `"segmented"` | A table of percentages |
| Offer choices of equal weight | `Cards` | A Tag Cloud |
| Compare options on the same attributes | `ComparisonTable` | Cards with repeated fields |
| Sell tiers or levels | `Pricing` | Cards |
| Explain a process people follow | `Steps` | A Timeline |
| Show dates or stages over time | `Timeline` (horizontal for up to 5, vertical for more or for long text) | Steps |
| Ask for one thing, now | `ActionCard` (with a countdown or a limit) or `Callout` | A second Hero |
| Warn or remind | `Callout` with a border | A colored Hero band |
| Show many records | `RecordCard` in a `Repeater`, its `cardType` picked from [Which Record Card](#which-record-card) for what the record is | Hand-written Cards, or one card type for every kind of record |
| Show one record's status, a notice or a next step | `RecordCard` `strip` (tone Info, Warning, Success or Error), or `fieldList` for the record's values | A Callout for something that changes per record |
| Take an application or registration (the page's purpose) | `FormSlot` inline (`displayType: "component"`) | A button to a form the page is about |
| Offer a side action (Ask a question, Contact us, Report a problem) | `FormSlot` with `displayType: "button"` and a `buttonLabel` | A full form inline on a page about something else |
| Stop people for a must-see notice or gate | `FormSlot` with `displayType: "modal"` (opens on load), sparingly | A pop-up on load for a routine form |
| Create or edit one record, no Flow (Contact Us) | `DynamicComponent` or `RecordForm` | A one-step Form Template |
| Say a page or tab is empty on purpose | `Illustration` with a title | An Illustration under a Repeater, which draws its own |
| Let people feel the work | `Quote`, `Carousel`, `ImageGallery`, `Image` | Stock photos in Cards |
| List topics, places or keywords | `TagCloud` | Bullets in a Callout |
| End the page with the next step | `Hero` with `heroLayout: "band"` | Nothing (a page never just stops) |

### Jobs to blocks, by kind of organization

Read the rows for the organization's kind of work before the first draw, and reach for these blocks on your own: the brief will rarely name a block, and a page of only Hero, Cards and Callout reads as a document. Read the other rows too. Each row: the need, the blocks that fit (with a numbered design where there is one), and why or the limit. A block takes no more items than its maximum.

| Area | They need | Use | Why, or the limit |
| --- | --- | --- | --- |
| Any | Numbers to be proud of (people served, hours, dollars, years) | `StatsBar` with `countUp: true` (Stats 02, 03, 04, 06, 07), attached under the hero | The count-up motion makes the page feel alive. 4 or 5 stats is the sweet spot; the block takes at most 5. Never count up a price or a date |
| Any | A few numbers inside the opening hero | `Hero` inline `stats` with `countUp` (Hero 03, 21) | At most 5 inline stats; three reads best beside a claim |
| Any | Mission or about page opener | `Hero` statement (Hero 09, 16), or `Callout` statement (Callout 03) | One strong sentence, nothing to click yet |
| Any | Mini FAQ, three questions | `Cards` 03 | Short answers only; a long FAQ goes in a `Text` accordion |
| Any | A long FAQ or guidelines | `Text` accordion (Text 02, 04) | Every item needs a title |
| Any | A record's long fields in parts | `Text` tabs (Text 03) or columns (Text 01) | Bodies merge `{{Field}}`; an empty one is left off |
| Any | A numbered stage title | `Heading` with `headingNumber` (Heading 02) | Type the number |
| Any | Ask a question, contact us, report a problem | `FormSlot` with `displayType: "button"` | A side action, so a button, not an inline form |
| Any | Must-see notice or gate on arrival | `FormSlot` with `displayType: "modal"` | Opens on load; at most one, and never for a routine form |
| Any | Chapter breaks on a long page | `Divider` (style `icon`, with a label and subtitle) | Between chapters, not between every block |
| Any | An embedded map or video | `HtmlEditor` | Last resort: static markup only, at most two a page |
| Any | Long copy the organization already wrote | `RichContent` | Takes the theme's fonts; break it up with blocks around it |
| Any | Site search, language choice | `Search`, `LanguageSelector` | Standard components; the theme header often carries them already |
| Any | A record's own page (a fund, a program, an event) | `Tabs` with record cards, Facts or Cards in each tab, beside an `ActionCard` | Every tab holds a block, never one line of text |
| Grants and funding | Whether to apply at all | `Hero` with `heroMedia: "facts"` (Hero 10, 12, 13), or `Facts` rows | Up to 6 facts in a hero, up to 10 in a Facts block |
| Grants and funding | Open funding opportunities | `Repeater` of `RecordCard` `valueSpotlight` (the award amount) or `countdown` (the close date) | One card per record, so the list never goes out of date |
| Grants and funding | Award sizes or grant tiers | `Pricing` 06 | Up to 6 tiers; full width or 1 of 2, never 1 of 4 |
| Grants and funding | Which fund is right for me | `ComparisonTable` 03 | Up to 6 columns; highlight the row most people want |
| Grants and funding | Scoring rubric or weighted criteria | `Facts` with `factsDisplay: "bars"` (Facts 01) | The first number in each value reads as the percentage |
| Grants and funding | The grant cycle (opens, info session, closes, decisions) | horizontal `Timeline` (Timeline 02, 04), or `StatsBar` 05 as a key-dates strip (`countUp: false`) | Timeline: up to 8 milestones, horizontal for up to 5, states upcoming, current, done, warning. Dates never count up |
| Grants and funding | The deadline is close | `ActionCard` with `deadline` (Action Card 05), or `RecordCard` `countdown` per opportunity | Action Card counts to one date for the page; a Countdown card counts to each record's own date |
| Grants and funding | Applications not open yet | `ActionCard` 03 (opening countdown) | Set `opensOn` too, and the bar tracks the open window |
| Grants and funding | What we fund and what we don't | `Callout` 04, or `TagCloud` 05 for eligible expenses | Points that need a title and copy each move to `Cards` |
| Grants and funding | How to apply | `Steps` (Steps 01, 05) | Numbered, each step can link; Steps 06 for what happens after an award |
| Grants and funding | Documents to have ready | `Callout` 02 (documents checklist) | Place it before the form, not after |
| Grants and funding | An applicant's application in progress | `RecordCard` `fieldList` (stage, submitted date, next deadline as rows), with a `strip` for the next step | No stage-tracker card yet: `progress` needs a number and a goal, so a stage name goes in a Field List row or a badge |
| Grants and funding | A grantee's report coming due | `RecordCard` `strip`, tone Warning, subtitle `{{$due.Due_Date__c}}` | Reads "Due in 3 days"; tone is one choice per card, not set by a field value |
| Grants and funding | Where the grants went | `Carousel` 05, `Facts` `segmented` for the split by area | One outcome per slide |
| Programs and services | A program's logistics (days, times, cost, place) | `Hero` 08 facts, or `Facts` 04 rows | Answers "can I go" before the description |
| Programs and services | Apply-for-help page (housing, food, legal, health) | `Hero` 04 or 05 facts, `Hero` 07 where motion would feel wrong (crisis, legal, medical) | No Ken Burns or entrances on a page for people in crisis |
| Programs and services | List of programs or classes | `Repeater` of `RecordCard` `mediaTop` (with photos) or `headerBand` (a category band, no photo) | Static `Cards` 04 only when the programs are not records |
| Programs and services | Workshops and trainings | `RecordCard` `headerBand` (format left, length right, level tags) | The band carries the format and length at a glance |
| Programs and services | Locations and opening hours | `Repeater` of `RecordCard` `iconLead` (Today and Phone rows, Directions and Call buttons); `ComparisonTable` 04 for hours by site | Up to 6 detail rows a card |
| Programs and services | Places or neighborhoods served | `TagCloud` with `pillTicker: true` (Tag Cloud 06) | Eight or more names as a moving strip; fewer sit still (Tag Cloud 01) |
| Programs and services | A course or class with limited seats | `RecordCard` `progress` (seats filled of total), `ActionCard` 06 for the page's one class | Progress needs a numeric current and goal |
| Programs and services | Who to call | `RecordCard` `profile` or `iconLead` | Profile for people, Icon Lead for a desk or a line |
| Programs and services | Resources and downloads | `Repeater` of `RecordCard` `iconLead` (file icon) | One card per file record |
| Programs and services | A client's open request or case | `RecordCard` `fieldList`, with a `strip` (tone Info, Warning or Success) for its status line | A card is one record: a list of cases is a Repeater |
| Programs and services | A day in the life of the program | `Carousel` 01, or `ImageGallery` | Carousel slides take a photo, eyebrow, headline and a link |
| Volunteers | Roles to choose from | `Cards` 01 (outlined) | Three or four roles; more go in a Repeater of record cards |
| Volunteers | Upcoming shifts | `Repeater` of `RecordCard` `dateTile` | The calendar tile reads its date from one date field |
| Volunteers | Compare shifts by time, place and role | `ComparisonTable` 02 | Up to 6 columns; hide the least useful at tablet width |
| Volunteers | Spots left this Saturday | `ActionCard` 02 | `progressCurrent` and `progressTotal` for a count, not a date |
| Volunteers | Shift details (date, time, place, crew size) | `StatsBar` 01 (inline with icons), or `Facts` 04 | Set `countUp: false` on dates and times, as Stats 05 does |
| Volunteers | Volunteer impact (hours given, meals packed) | `StatsBar` with `countUp: true` | 4 or 5 numbers, attached under the hero |
| Volunteers | Coordinators, volunteer of the month | `RecordCard` `profile` | Up to 3 stats under the photo (hours, years, shifts) |
| Volunteers | Getting started | `Steps` 03 | A first shift in three or four steps |
| Events | Event listing | `Repeater` of `RecordCard` `dateTile`, or `photoOverlay` when the photos sell it | Photo Overlay needs a strong photo per record |
| Events | Countdown to the big day | `RecordCard` `countdown`, `Hero` 18 (Ken Burns banner) | Units: days, hours, minutes, with seconds if wanted; set an ended message |
| Events | Day-of schedule | vertical `Timeline` (Timeline 03) | Up to 8 milestones; the current one lit |
| Events | Tickets | `Pricing` 05 | Up to 6 ticket types; mark one featured |
| Events | Sponsorship levels | `Pricing` 03 | Four levels reads best |
| Events | Sponsor and partner logos | `TagCloud` with logo pills (`iconImage`, no label) | A logo alone is a pill; link each to the partner's site |
| Events | Venue and getting there | `Hero` 02 (location with detail cards) | Address, parking, transit, accessibility |
| Events | Recap photos | `ImageGallery` (mosaic for many, filmstrip for a sequence) | Mosaic leads with one photo beside four smaller ones |
| Payments and donations | Campaign goal | `ActionCard` 04 (goal progress), or `RecordCard` `progress` for each campaign | The bar fills to current out of goal |
| Payments and donations | Giving or membership levels | `Pricing` 02 | Up to 6 levels, one featured |
| Payments and donations | Where the money goes | `Facts` `segmented` (one bar split by share) or `bars` (Facts 05) | Shares that add up to a whole read as one segmented bar |
| Payments and donations | Donor impact | `StatsBar` with `countUp: true` | 4 or 5 numbers; never count up a price |
| Payments and donations | An invoice, pledge or balance due | `RecordCard` `valueSpotlight` (one big number and a full-width Pay button), with a `strip` tone Warning when overdue | Value Spotlight is for one key number |
| Payments and donations | Give now, on the page | `FormSlot` inline (`displayType: "component"`) | The page's purpose, so the form sits on it |
| Payments and donations | A running campaign or a giving streak | `RecordCard` `countdown` with `countdownDirection: "up"` | Counts the time since a date |
| Membership | Membership tiers | `Pricing` 01 | Three tiers that people compare |
| Membership | What each plan includes | `ComparisonTable` 05 | Feature rows by plan; badges for prices |
| Membership | Member directory | `Repeater` of `RecordCard` `profile` or `iconLead` | Profile for people, Icon Lead for member organizations |
| Membership | A member's own status and renewal | `RecordCard` `fieldList` (level, since, renews), `countdown` to the renewal date, `strip` to renew | Each is one card on the member's record page |
| Membership | Member benefits | `Cards` 13 (split, two by two) | Four benefits beside a heading |
| Advocacy | A campaign where the numbers are the story | `Hero` 03 (counting stats) | Inline stats count up; at most 5 |
| Advocacy | Take action now (sign, call, write) | `FormSlot` inline for the petition, closing band `Hero` 29 | One action per page, repeated at the end |
| Advocacy | Issues we work on | `TagCloud` (Tag Cloud 03), or `Cards` with icons | Tags for many short terms, Cards when each needs a sentence |
| Advocacy | Where a bill or campaign stands | horizontal `Timeline` with states (Timeline 06) | Done, current, upcoming and warning states |
| Advocacy | Voices of the people affected | `Quote` (Quote 03, 06) | One strong quote a page, from a real person |
| Advocacy | A changed date or urgent alert | `Callout` 05 (deadline alert) | One action with it |
| Advocacy | Coalition members | `TagCloud` with logo pills, or `Repeater` of `RecordCard` `iconLead` | Logos for a wall, cards when each needs detail |
| Education and scholarships | Scholarships open now | `Repeater` of `RecordCard` `valueSpotlight` | The award amount is the headline |
| Education and scholarships | Mentors, faculty, staff | `Repeater` of `RecordCard` `profile` | Up to 3 stats each |
| Education and scholarships | Courses with progress | `RecordCard` `progress` (lessons done of total) | Numeric current and goal |
| Impact and annual report | Headline results | `StatsBar` with `countUp: true`, `Hero` 16 (tall photo) | The page opens on a photo and proves it with numbers |
| Impact and annual report | Budget split | `Facts` `segmented` | One bar with a legend |
| Impact and annual report | Results by program | `ComparisonTable` 06 | Up to 6 columns |
| Impact and annual report | Our history | vertical `Timeline` | Up to 8 milestones; long text goes vertical |
| Impact and annual report | Stories and photos | `Carousel` 03, `ImageGallery`, `Quote` | One photo motion per page |
| Marketing a service or product | The reader's problem | `Hero` 22, or `Cards` 08 (joined, a problem in three parts) | Name the problem before the solution |
| Marketing a service or product | Selling points | `StatsBar` 08 (five short points with icons), `Cards` 09 for eight | 5 is the Stats block's most; more go in Cards |
| Marketing a service or product | Many features as short terms | `TagCloud` 02 or 04 | A ticker for a long run of terms |

### Which Record Card

A Record Card draws one record; a `Repeater` draws one card per record. Pick the `cardType` for what the record is and what the person must see first. All eleven types:

| `cardType` | Fits | Draws | Watch for |
| --- | --- | --- | --- |
| `mediaTop` | Listings with a photo: programs, jobs, articles, products | Photo on top, badge and corner tag on it, eyebrow, title, subtitle, up to 6 detail rows, tags, a value or footer note | Every sample record needs a photo |
| `photoOverlay` | Events, places, properties where the photo sells it | Copy over a full photo, a badge, a large value, a footer line on each side | Needs a strong photo per record; set the scrim |
| `dateTile` | Events, shifts, deadlines where the date matters most | A calendar tile read from one date field, optional photo, eyebrow, title, footer note | Reads month, day and weekday from one date or date and time value |
| `countdown` | Deadlines, launches, campaigns | Days, hours, minutes (seconds optional) that tick to a date, or up from it; an ended message | Set `countdownEnded`, or the tiles just go when the date passes |
| `strip` | Notices, next steps, to-do rows, status lines, alerts | One band: an icon or thumbnail, a badge, a line of copy and a button, tone Info, Warning, Success or Error | Tone is one choice per card; a `{{$due.Field__c}}` subtitle words a deadline |
| `progress` | Fundraisers, capacity, courses, goals | A current value, its goal and a bar, optional photo, a corner tag counting the days left | Needs a numeric current and goal; a stage name has no home here |
| `headerBand` | Workshops, cases, job postings, anything with a category | A brand band with a label on each side, then title, description, tags | Works with no photo: right for a logo-and-colors organization |
| `iconLead` | Contacts, speakers, locations, files | A photo, icon or initials beside the title, up to 6 detail rows, tags, buttons | Pick the icon for the record (location, file, phone) |
| `profile` | People: staff, members, mentors, sponsors | A centered photo or initials, title, subtitle, tags, up to 3 stats | Initials when the organization has no headshots |
| `fieldList` | Any record at a glance: an application summary, a case, a membership | A title and badge over label and value rows, tags, buttons | Up to 6 rows; the honest choice when several values matter equally |
| `valueSpotlight` | One key number: an award, an invoice, a price, hours given | One large value with its title, a qualifying line, detail rows, a full-width button | One number only; two numbers are a `profile` or a `fieldList` |

A Record Card is one record, never a list inside a card. Its buttons open a link, a Form Template, a Form Submission, a Flow or a Record Form; a button that starts a new record is not offered. Two card types on one listing page are fine when the records differ (events as `dateTile`, the one open grant as `countdown`).

## 3. What the client has

A design is only right if the client can fill it. Before choosing a design, list what the client actually has for that section. Each variant card says what it needs.

| The client has | Use | Avoid |
| --- | --- | --- |
| Good photos of their own people and places | Photo heroes (`backgroundEffect`), `Quote` on a photo, `Carousel`, `ImageGallery`, `RecordCard` `photoOverlay` | Mascots and gradients that hide the photos |
| Only a logo and colors, no photos | Gradient and texture backgrounds, mascot heroes, `iconStyle: "tile"` Cards, `cardLayout: "banner"` Cards (a colored header band, no photo), and for records `RecordCard` `headerBand`, `iconLead`, `fieldList`, `strip` or `profile` with initials | Photo heroes with a stock image that is not theirs |
| Hard numbers (served, raised, hours) | `StatsBar` with `countUp`, hero inline stats, `Facts` bars | Writing the numbers into body copy |
| Dates and deadlines | `RecordCard` `dateTile` or `countdown`, `ActionCard` countdown, horizontal `Timeline` | Dates hidden in paragraphs |
| Salesforce records (programs, shifts, funds, people) | `RecordCard` in a `Repeater`, the card type matched to the record ([Which Record Card](#which-record-card) lists all eleven): `mediaTop` or `photoOverlay` with photos, `dateTile` for events, `countdown` for deadlines, `progress` for goals, `headerBand` for a category, `strip` for notices and to-do rows, `iconLead` for contacts, places and files, `profile` for people, `fieldList` for detail, `valueSpotlight` for an amount | Static Cards that go out of date |
| Quotes from real people | `Quote` (one strong one per page, cinematic) | Inventing a quote |
| A long list (8 or more items) | `Cards` `cardLayout: "inline"` in 4 columns, `TagCloud` | 8 big cards |
| Two to three items | `Cards` with `arrangement: "split"` so the heading sits beside them | A 3-column grid with one item missing |

## 4. Rhythm: background, motion and surface

These settings make a page look designed instead of assembled. Decide them across the whole page, not block by block.

### Backgrounds

Alternate three grounds down the page: a deep brand color, white, and a light tint (`#EEF1F4` or the client's light tint). Never put two sections with the same ground next to each other unless the second is attached to the first.

| Background | Use it for | Why |
| --- | --- | --- |
| Photo (`backgroundImageAsset`) with `backgroundOverlay` | The opening hero, one mid-page band, the strongest quote | A photo is the most emotional ground; more than three per page and nothing stands out |
| `backgroundOverlay: "tint"` | Text centered over a photo | Brand-colored wash keeps text readable anywhere on the photo |
| `"side"` | Text on one side, subject on the other | Keeps the photo's subject clear |
| `"bottom"` | Tall photo with text at the bottom | Darkens only where the text sits |
| `backgroundGradient` `diagonal`, `vertical`, `horizontal` | Deep-color sections that need depth without a photo | Reads designed, costs nothing to source |
| `radial`, `spotlight`, `corner` | One section that must draw the eye (a feature, a closing band) | A focused light pulls attention; use one per page |
| `backgroundTexture` `crosshatch`, `dots`, `grid`, `stripes` | Light or deep sections that sit between two similar ones | Separates sections without a new color; `grid` suits schedules and maps, `dots` suits friendly copy, `crosshatch` suits statements |

### Motion

Motion is a budget, not a default. A page gets one motion moment above the fold and at most two below it.

| Setting | Use it | Do not |
| --- | --- | --- |
| `backgroundEffect: "kenburns"` | The opening hero or the closing quote, when the client has one great photo | Use it on two blocks on one page |
| `backgroundEffect: "parallax"` | One mid-page photo band | Use it under dense text |
| `entrance` `rise` | The default for the opening block | Put an entrance on every block |
| `cascade` | Lists that should arrive in order (bullets, steps, tags) | Use it on a single item |
| `wipe`, `blur`, `zoom` | A statement hero, a product shot, a quote | Use them on forms or tables |
| `countUp` | Stats that are achievements | Use it on prices or dates |
| `hoverStyle` `lift` | Anything clickable in a grid | Use `tilt` outside playful marketing pages |

### Surfaces (`cardStyle`, `imageStyle`)

| Surface | Means | Use it for |
| --- | --- | --- |
| `clean`, `flat` | Quiet | Cards inside a busy or dark section |
| `outlined` | Plain and honest | Choices, reassurance, lists of equal options |
| `elevated` | Pick me | Options to click, product shots |
| `deep` | Dramatic | One feature or urgent card |
| `glow` | Special | An event or opening date on a dark section |
| `topbar`, `siderule` | Status or category | Goals, notices, five small items in a row |
| `ghost` | Part of the section | Results on a gradient |
| `joined` | One idea in parts | Three parts of a problem, four ingredients |
| `mascot` (image only) | Personality | Marketing and volunteer heroes with a bear |

### Layout

- **Columns:** mix widths. A page of all 12-column sections looks like a document. Use 7/5 or 8/4 for copy beside a form or an Action Card, 6/6 for paired content.
- **`arrangement: "split"`:** put the heading beside the content when the content is short (two to four items) or the heading needs an intro paragraph.
- **`blockHeight`:** `tall` for one cinematic opening, `band` for thin strips (stats, closing band), `auto` for everything else.
- **`width`:** `full` for photo and color bands, `contained` for text-heavy sections, `inset` for a band that should read as a panel on the page.
- **`attachToPrevious`:** a StatsBar or Facts under a hero joins it, so the proof belongs to the promise.

### Column limits

A 1 of 4 column is about 300px; some designs fall apart there. Each block README's **Column limits** section lists them with the reason. At a glance, never put these in a 1 of 4 column (1 of 3 or wider only):

| Block | Designs that need 1 of 3 or wider | Also weak at phone width |
| --- | --- | --- |
| Pricing | every design (prefer full width or 1 of 2) | Pricing 06 |
| Hero | 03, 05, 07, 08, 10, 12, 13, 14, 21, 23 | |
| Callout | 02, 04, 05 | |
| Cards | 04, 06 | |
| Carousel | 06 | Carousel 06 |
| Facts | 04 | |
| Tag Cloud | 06 | Tag Cloud 06 |
| Comparison Table | 05 | |

Action Card, Quote, Stats, Timeline, Steps, Image, Image Gallery and Record Card designs hold up at every width. The usual cause is a large centered heading that breaks inside a word: on a phone-first page, shorten the heading or pick another design.

## Before you hand a design over

A page passes when all of these are true:

- [ ] It started from a Page example card, and each section names its job.
- [ ] The organization's area in [Jobs to blocks](#jobs-to-blocks-by-kind-of-organization) was read, and every job there that the page has uses a block from it (numbers they have are a Stats block with count-up, records a matched card type).
- [ ] Every block was chosen from the designs in its block card, not left at the block's defaults.
- [ ] The grounds alternate; no two neighbors share a background unless attached.
- [ ] At most one photo motion and one entrance above the fold.
- [ ] Every photo, number, date and quote is something the client has (or is listed as content to collect).
- [ ] Records come from Record Cards, not hand-written cards.
- [ ] The page ends with a closing band or Action Card.
- [ ] Column widths vary somewhere on the page.
- [ ] No design sits in a column narrower than its block README's Column limits allow.
- [ ] Every value passes the props check (the preview shows no props error).
