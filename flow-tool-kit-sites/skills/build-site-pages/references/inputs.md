# What the build reads

This skill builds from design-to-blocks' data and nothing else. Change the design in `page.json` (or `site.json`), never in the generated site files: the next run overwrites them.

**Contents**

- The project folder
- From the review canvas
- page.json
- site.json
- brand-kit.json
- Images
- A folder of block files
- The format, and design-to-blocks
- The photo manifest
- A simple form or a record display

## The project folder

```
_site/<slug>/
    site.json                 the site: pages, palette, brand, shared header and footer, site settings
    pages/<urlName>.json      one page.json per page
    photos.json               optional: photos to turn into public Asset Files (SKILL.md, Step 3)
    backups/<yyyy-mm-dd>/     the site as pulled before a build
    checks/<yyyy-mm-dd>/      render check screenshots
    built.json                what a build wrote
    notes.md                  what the build learned
```

`<slug>` is the site's name in lowercase with hyphens (`riverside-garden`).

## From the review canvas

A canvas made in chat carries its design: every draw saves `project/site.json`, one `project/pages/<urlName>.json` per page and, when the org's fields were read, `project/objects.json`. With the canvas link and the Artifact tool, read `project/site.json` first, then each page it names in `pages` and `project/objects.json`, all into one folder (`out_dir`), then from the project root:

```bash
python3 -I <skill>/../design-to-blocks/scripts/canvas_pages.py read <that folder>
```

It writes them to `_site/<slug>/` and lists every check still open on the design, to say with the question in SKILL.md, Step 4. It keeps a file here that differs from the canvas's and names it (`--use-canvas` takes the canvas's, on the person's word). A canvas drawn before this holds no page.json: ask for one more draw in the chat that made it. **Never rebuild page.json from the picture or the org**: the canvas shows sample cards, and draws no filter, sort or flow name.

**What the build refuses to guess**, each named with its section: a Repeater that does not say its `filter`, `sortField` or `emptyMessage` (write `"filter": null` for every record and `"sortField": null` for no order), and a button of type `flow` with no `flowApiName` or `formTemplate` with no `templateId`.

## page.json

| Key | What the build does with it |
|---|---|
| `title` | The page title and route title, unless `--title` is given. Builder refuses two pages with one title, so the generator stops on a clash |
| `sections[]` | `{attributes, columns[{width, items[]}]}`, top to bottom. One to four columns adding up to 12. `attributes` may set `sectionVerticalAlign`, `maxContentWidth`, `sectionColumnGutterWidth` |
| `theme` | `brand`, `accent`, `font`, `headingFont` become `--ftk-site-*` head tokens; `brand` also sets the branding set's accent; `text` the text color |
| `header`, `footerContent` | Sections for the theme layout's header and footer (Build Your Own (LWR) layout only) |
| `navItems` | The default navigation menu, links only to pages the site has |
| `site` | `lwr` or `aura`: the type the page was drawn for. A design drawn for the other type is converted and named as a deviation |
| `_design` | Review notes for the design canvas. The build ignores it |

Each item has a `kind`:

| `kind` | Becomes |
|---|---|
| `block` | Form (Design Block), `FlowToolKit:siteDesignBlock`, with `props` as its JSON. Collections (`items`, `buttons`, `badges`, `bullets`, `stats`, `tableColumns`, `columns`) may be arrays; the block stores them as JSON strings, so the generator turns them into strings. Every other key is stored as given: the Flow Tool Kit 5.10 Text block (`textDisplay`, `columns`, `accordionMultiple`, `accordionBorders`, an item's `open`), Heading block (`headingNumber`, `numberColor`, `borderLeft`, `borderColor`), `headingLevel`, the Record Card colours (`dateColor`, `dateInk` and the rest), a pill's `backgroundColor` and `textColor`, and `visibility.objectApiName`. Before writing, the props check refuses a key or value the package does not take, and an org below 5.10 refuses these |
| `divider` | `FlowToolKit:header` shown as a divider, `attributes` as written |
| `richText` | The standard Rich Content Editor (`richTextValue`) |
| `htmlEditor` | The standard HTML Editor. On LWR it is written as the site stores it: `community_builder:htmlEditor` with `richTextValue` (the markup) and `imageInfos: ""`; on Aura `forceCommunity:htmlBlock`. design-to-blocks has already checked the markup (no scripts, frames, forms or outside hosts); its `_design.reason` is not built |
| `search`, `languageSelector` | The standard search box and language picker |
| `tabs` | The standard tabs, each tab holding its own items. On Aura the Tab Layout (`forceCommunity:tabLayout`), never the retired Tabs (`forceCommunity:tabset`); on LWR `dxp_layout:tabs`. Neither has a content padding setting, so on both each Flow Tool Kit component in a tab pads itself through its own settings, added only where the design left them unset: a Repeater, a Form (Dynamic Component) or Form (Dynamic Flow) drawn as a component gets `horizontalPadding` small and `verticalPadding` x-small in its `properties`; a Record Card design block gets `paddingTop` and `paddingBottom` xxx-small (8px) and `paddingLeft` and `paddingRight` xx-small (16px), other design blocks already pad themselves; the Aura CustomFlow gets `horizontalPadding` `slds-p-horizontal_small`. A component with no padding setting (a Form Template, a divider, rich text, an HTML Editor, search) keeps its own spacing on Aura and gets a small Style panel padding on LWR (0.5rem top and bottom, 0.75rem left and right), so nothing is padded twice |
| `formSlot` | Once `formTemplate` holds the Form Template's record Id, by its `displayType`: `component` (or none) is Form (Template), `FlowToolKit:formTemplate`; `button` and `modal` are Form (Dynamic Flow), `FlowToolKit:customFlowDynamicDisplay`, whose `properties` run the package's `FlowToolKit__Form_Template` flow on that Id with `displayType`, `modalSize` (default `large`) and, for a button, `buttonLabel` (the form's name when none is given). `button` shows a button that opens the form in a modal; `modal` opens it over the page when the page loads. Without `formTemplate` the slot is left out and named |
| `repeater` | Form (Dynamic Repeater) with an inline record card form ([listings-and-record-pages.md](listings-and-record-pages.md)) |
| `component` | Any other component: `definition` and its `attributes` |

An item may carry `recordId` to pin it to one record (a featured record on a page with no record of its own).

## site.json

design-to-blocks' `start_site.py` writes the first version from `flow-tool-kit.json` and the brand kit. The keys the build reads are below; it ignores the rest (`canvasTitle`, `canvasUrl`, `brand.colors`, `brand.tone`, `brand.copy`).

| Key | What the build does with it |
|---|---|
| `title` | The site's `<title>` in the head markup |
| `palette` | Named colors: `"$name"` anywhere in a page or in `site.json` becomes the color |
| `brand.theme` | The theme every page gets unless the page sets its own |
| `brand.fonts.body_css`, `brand.fonts.heading_css` | The font stacks, as the theme's `font` and `headingFont` when `brand.theme` does not set them |
| `brand.fonts.href` | The web font stylesheet, linked once in the head. Many sites already allow it. Only if the font does not show on the published page, add the font's hosts as Trusted URLs (style-src and font-src) |
| `recordCards` | The record cards Repeaters share by name (`recordCard`): `label`, `object`, `cardType`, `card`, and `formQualifiedApiName` once the card is a Form Component, or `inline: true` ([listings-and-record-pages.md](listings-and-record-pages.md)) |
| `page` | Settings every page shares: `header`, `footerContent`, `navItems`, `theme`, `siteName`. A page's own value wins |
| `branding` | Branding set values written as given (`ButtonBorderRadius`, `TextColor` and the rest) |
| `headTokens` | More `--ftk-site-*` tokens for the head, such as `--ftk-site-radius-shell` (inset bands). The cards' and buttons' corners come from the brand |
| `authenticationType` | Optional. `AUTHENTICATED_WITH_PUBLIC_ACCESS_ENABLED` opens the site to guests; `AUTHENTICATED` keeps it to signed-in members. Without the key, the pages' audience decides: a page for guests asks for a public site. Either way the site is opened only by the `--entire-site` run with `--public-yes`, after the person's yes (SKILL.md, Step 4); on an Aura site the same answer is written as `isAvailableToGuests` in the site's config file |
| `pages[]` | Per page, matched by `urlName` to `--page`: `title` (when the page has none), `recordObject` (builds the object's record page, as `--record-object` would; the command line wins), `audience` (`guest`, `portal`, `internal`: who sees it). `route` and `currentUrl` are for the canvas |
| `edition` | `paid` or `free`, from `flow-tool-kit.json`. On `free`, a record page or repeater on any object other than Account, Contact, Case, Lead or Form Template is named as a deviation: it shows a notice instead of its content |
| `audiences` | The default audience for pages without their own. A page a guest sees gets the reminder to set up guest access (SKILL.md, Step 5) and decides the site's access (the Site access line); a members-only page should land on the login page in the logged-out render check |
| `assets` | Ignored by the build. Its `file` entries are the review canvas's copies (for the brand kit's images, the cropped copies in `_brand/<slug>/canvas/`) and `blob` the canvas uploads. The site uses the images already in the org, by Asset File name |

## brand-kit.json

With `--brand-kit`, the brand kit fills only what `site.json` and the page leave empty (the page wins, then `site.json`, then the kit):

| Brand kit key | Becomes |
|---|---|
| `colors.primary` | Palette `$primary` and `$brand`; the theme's brand (branding set accent, `--ftk-site-brand-override`) |
| `colors.accent` | Palette `$accent`; `--ftk-site-accent-override` |
| `colors.heading`, `colors.background` | Palette `$heading`, `$background` |
| `fonts.bodyStack`, `fonts.headingStack` | `--ftk-site-font-override`, `--ftk-site-heading-font-override` (the family name when no stack is saved) |
| `fonts.href` | The web font link |
| `style.buttonRadius` | The branding set's `ButtonBorderRadius`, and `--ftk-site-radius-sm` and `--ftk-site-radius-md`, which the blocks' buttons read |
| `style.cornerRadius` | `--ftk-site-radius`, which the cards and record cards read |

`site.json` `brand` takes the same two as `cornerRadius` and `buttonRadius`. All of it goes on every page with `--entire-site`, or on one page of an LWR site with `--page-brand`; a run with neither prints what it left off. On Aura only the brand color and logo are written, on the `--whole-site-yes` run.

The kit's primary and heading colors already pass 4.5:1 against white, so text in them stays readable on white.

## Images

Blocks name images by Asset File name (`backgroundImageAsset`, `imageAsset`, `iconImage`, `logo`), never by file. The generator lists every name a page uses: packaged ones (`FlowToolKit__Background_Farmland_Aerial`) are in every org with Flow Tool Kit; the organization's own must already be public Asset Files in the org, under the name this org serves them by.

The originals get there in one of two ways: in Claude Code, `flow-tool-kit:brand-kit` loads them on the person's yes; in chat nothing uploads a picture, so the person uploads them to the Asset Library themselves, under the names that skill gives. A site uses them by name only (the Form Images tab is for a Form Template, not a site photo). The files in `_brand/<slug>/canvas/` are only cropped review copies for the canvas, so they are never the ones to upload. New photos go through `scripts/asset_files.py` (SKILL.md, Step 3).

Before the deploy (SKILL.md, Step 4, step 1). Read which of the organization's own pictures the pages name are in this org: `sf data query --query "SELECT DeveloperName, IsVisibleByExternalUsers FROM ContentAsset WHERE DeveloperName IN ('<name>', ...)" --target-org <org-alias>`. A name that is missing or not visible to external users shows guests a broken picture: say which, and what puts it there (Step 3).

## A folder of block files

The generator also reads a folder instead of `page.json`, and `--blocks <folder>` writes one:

- `NN-name.json` per item, in page order. Files with the same number (`04a`, `04b`) share section 4, one column each.
- `_sections.json`: per number, `widths` out of 12 (`{"04": {"widths": ["7", "5"]}}`), `attributes`, and `columns` when a column stacks several files.
- A design block's file is its props. `_component` names another component (its other keys are attributes), `_kind` another item kind, `_recordId` pins it to a record.

The folder is an output of `page.json`: a hand edit there is overwritten the next time the page is generated from `page.json`.

## The format, and design-to-blocks

This is the format design-to-blocks writes (its `references/page-json.md`). `tests/skills/build-site-pages/fixtures/riverside-sample/` in the plugin repository is a copy of its worked example, and the tests build it unchanged. Two things that example shows:

- **Every listing arrives with its card.** Each Repeater carries its object, `card`, filter, sort and empty message, so the example builds as it is. A Repeater drawn only from sample records, with no `card`, is refused, naming the section: design-to-blocks refuses it too.
- **A design drawn for Aura builds on LWR.** The sample's record page is drawn as `site: aura`; on an LWR site its sections and standard components are converted and the generator says so. Its `layout: customerService` and `footer` are Aura-only and named as deviations on LWR.

A key the build does not know is ignored, so check a new key reaches the site before relying on it.

## The photo manifest

SKILL.md, Step 3. Record who owns each photo and where it came from. The manifest is `{"folder": "<Asset Library folder>", "photos": [{"name", "label", "description", "source", "width"}]}`. Each photo becomes a progressive JPEG under 700 KB at its width, with metadata that makes it public once it is in the org. After the deploy (SKILL.md, Step 4, step 0), `asset_files.py ... finish` sets titles and descriptions and files them in the Asset Library folder, where the Flow Tool Kit image picker lists them.

## A simple form or a record display

SKILL.md, Before you start. **A simple form or a record display.** A Contact Us form creating a Case, a mailing-list signup creating a Lead, or Account or Campaign details on a page need no Form Template: follow `flow-tool-kit:new-record-page-form`'s pattern and place the package's Form (Dynamic Component) as a `component` item (`FlowToolKit:lightningRecordFormDynamicDisplay`, its settings under `properties`).

It takes the same three display types in `properties.displayType` (`component`, `button`, `modal`, which also opens on load), with `modalSize`; its opening button's words are `openModalButtonLabel` (its `buttonLabel` is the Save button).
