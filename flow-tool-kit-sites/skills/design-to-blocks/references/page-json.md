# page.json and site.json

`page.json` is the design as data, one file per page at `_site/<slug>/pages/<urlName>.json`. Every draw saves it in the canvas too ([canvas.md](canvas.md)), and build-site-pages builds the page from it. `_design` keys are for the canvas only. Add nothing else: the build drops a key it does not know.

**Contents**

- A page
- site.json
- Flow Tool Kit 5.10

## A page

| Key | What |
|---|---|
| `title`, `currentNav` | The page's title and its place in the navigation |
| `layout`, `logo`, `siteName`, `navItems`, `searchPlaceholder`, `loginLabel`, `footer`, `theme`, `maxWidth`, `headerBackground`, `headerText` | The `SB.Page` settings (the design system's Page card), shared ones once in `site.json` `page`: Page settings, below. `logo` is the Asset File's name as the org serves it, with its own prefix when it has one (`SELECT DeveloperName, NamespacePrefix FROM ContentAsset`) |
| `header`, `footerContent` | Sections in the theme layout's header and footer regions. Shared ones go in `site.json` `page` |
| `sections[]` | `{attributes, columns[{width, items[]}], _design}`, top to bottom; one to four columns adding up to 12 |
| `_design` | `rebuild` (what design the page is drawn from, when the person gave one: [rebuild.md](rebuild.md)), `notes` (lines for the canvas's sticky note), `contentToCollect` (photos, copy, numbers still owed), `states` (extra artboards: `{id, title, record}` for each state of a record, with the field values that make it that state and `viewer` `visitor` or `member` when it matters; `{id, title, emptyRepeaters}`, `{id, title, sections}`, or `{id, title, section, activeTab}` to draw one section with another tab open, one per tab after the first), `oneState` (`true` when every record looks the same), `sampleRecord` (below) |

Each item has a `kind`:

| `kind` | Fields |
|---|---|
| `block` | `props`: the block's JSON (`sectionType` and the block's own keys; collections may be arrays or JSON strings; colours may be `"$name"` from the palette). The props check refuses a key that is not a block key and a value the package does not offer (the kit's `tools/schema.json`). A photo, a gallery's too, is `imageSource` `asset` with `imageAsset`, or `url` with `imageUrl`. `headingLevel` (`1`, `2`, `3`) sets any titled block's heading tag; `visibility: {"objectApiName": "<Object>"}` names the block's object, so its rich text takes the record's fields as `{{Field}}` |
| `divider` | `attributes`: Form (Header)'s own settings, `title`, `subtitle`, `iconName`, `richText`, `displayAsDivider` (`true` for a divider; `false` or left out, the header card, a plain titled header), `dividerStyle`, `topMargin` and `bottomMargin` (`slds-m-top_none` to `slds-m-top_xx-large`, `slds-m-bottom_none` to `slds-m-bottom_xx-large`) and `themeOverrideId` (a Theme's QualifiedApiName); `visibility` (a Visibility rule, below), and `recordId` only to name another record: a record page binds the page's record, which the rule reads |
| `richText` | `richTextValue`: formatted page copy in the Rich Content Editor |
| `htmlEditor` | `richTextValue`: markup in the standard HTML Editor, and `_design.reason` (why no block does it). Rules: [html-editor.md](html-editor.md) |
| `search`, `languageSelector` | `placeholder` |
| `tabs` | `tabs[{tabName, tabKey, items}]`, `activeTab` |
| `formSlot` | A form on the page: Form Slot, below |
| `repeater` | A list of records: Repeater, below |
| `component` | `definition` (the component's name, such as `FlowToolKit:displayIllustration`) and `attributes` (its settings as the component stores them). Three are drawn and checked: **Form (Dynamic Component)** `FlowToolKit:lightningRecordFormDynamicDisplay` keeps every setting in `attributes.properties` (written as an object; the build stores the one JSON string the component reads), with `recordId` and `objectApiName` beside it; **Form (Component)** `FlowToolKit:lightningRecordForm` and **Illustration** `FlowToolKit:displayIllustration` take flat attributes (`formQualifiedApiName`, `readOnly`, `buttonAlignment` and the rest; `type`, `size`, `title`, `subtitle`, margins), the Illustration's Visibility rule in `properties: {visibility}`. The Site Blocks cards DynamicComponent, RecordForm and Illustration list the settings; any other stops the build |

### Page settings

- `layout` and the navigation settings are Aura only; an LWR header is built from Sections.
- `headerBackground`, `headerText`: the header of Aura's Customer Service layout, drawn only. The site's theme owns both, so the build writes neither.
- `maxWidth`: an Aura page is 1200 wide without it. The live theme takes the width only from an `--entire-site` run; any other run says, before the yes, when the site's own width differs. An LWR section has its own width.

### Form Slot

`form`, `formKind`, `formTemplate` once the Form Template exists, and `displayType`: `component` (inline, the default), `button` (opens it in a modal) or `modal` (opens over the page when it loads), with `buttonLabel` and `modalSize` (`small`, `medium`, `large`, `full`). When to use which: [mapping.md](mapping.md), A form on the page. A `formKind: "Flow"` slot names its screen flow in `flowApiName`, prefix included, and builds as Form (Dynamic Flow) in any `displayType`, on the page's record.

- **Form (Dynamic Flow) settings,** for a button, a pop-up or a Flow slot, never an inline Form Template: `buttonAlignment` (`left`, `center`, `end`; button), `hideModalHeader` (button and pop-up), `minHeight` (an inline Flow), the four spacings below, `fontSize`, `labelSize`, `headingSize`, `backgroundColor`, `borderRadius` (text, such as `"16px"`).
- **Form (Template) settings,** for an inline Form Template: `relatedFieldName` (a Form Template or Form Submission lookup on the page's record, such as `Form_Template__c`; on a record page it replaces `formTemplate`), `disableAll` (Read Only).

A setting the built component does not have is listed and left out.

### Repeater

Name `recordCard` (a card in `site.json` `recordCards`, shared by every Repeater that names it: [listings.md](listings.md)), or give its own `object` and `card`, or `formQualifiedApiName` (a Form Component draws every record). One with only samples is refused.

- **`card`**: each slot a `{{Field}}` merge field: `title`, `eyebrow`, `subtitle`, `badge`, `value`, `imageUrl` with `imageSource: "url"` (a link field, or a rich text or formula field, whose first image shows), `items`, `buttons`. A button's address is `/{{Id}}`, This record, unless it opens an external page, another page or a form, or pre-fills URL parameters; an empty one or `#` is left off the page.
- **`cardType`** decides what is drawn; content it does not draw is refused, naming what it does. `figures`, `date`, the progress bar and the band wait for `showFigures`, `showDate`, `showProgressBar`, `showBand` `true`. A Location card's `locationAddress` is one address field.
- **Grid**: `columns` (a desktop: `1`, `2`, `3`, `4`, `6`; default 3), `mediumColumns`, `smallColumns` (default 2 and 1).
- **Length**: `pageSize` (1 to 100; default 12), `maxRecords` (1 to 4000), `navigationMode` (`loadMore`, the default, `pagination`, `carousel`; all drawn, and live only with more than `pageSize` records), `loadMoreAlignment` (`start`, `center`, `end`), `carouselAutoScroll`, `carouselInterval` (seconds, 3 to 60; default 5).
- **Space between cards**: `recordSpacing`, `recordSpacingBottom`, `recordSpacingHorizontal` (`none` to `xx-large`), from the source design's gaps: cards never touch when the source shows space.
- **Records**: `filter` (`{"conditionType": "AND", "conditions": [{"position": 1, "fieldApiName": "Status__c", "operator": "eq", "value": "Open"}]}`; `{!recordId}` as the value for a record page's children), `sortField`, `sortDirection`, `emptyMessage`. Every name, operator and value is checked. Give `filter`, `sortField` and `emptyMessage` every time, `null` for none on purpose: a missing one is marked Fix, and the build refuses the page.
- **`liveFilter`**: `{"object": "Contact", "sourceId": "filters", "conditionType": "AND", "conditions": [{"fieldApiName": "City__c", "operator": "eq", "value": "MailingCity"}]}`: a form on the page with that Filter Source ID filters the cards as it is filled.
- **`_design.sampleRecords`**: the cards the canvas draws; the build queries the object.

Both take `visibility` and the four spacings `horizontalPadding`, `verticalPadding`, `topMargin`, `bottomMargin` (`none` to `xx-large`).

### `_design` on a section and a record page

A section's `_design`: `id` (stable; names the section on its tag and in comments; default `sNN-<job>`), `does` (`records`, `input` or `copy`), `with` (the feature: [plan-the-page.md](plan-the-page.md)) and `job` (what for, in a few words), all three from the plan; `designCard` (the design it was chosen from: "Hero 14", "Cards 08", or "HTML Editor"), `source` (where its copy came from; a web address shows as a link on the tag), `photoStandIn` (the package image drawn for a record-field photo; default `FlowToolKit__Background_Volunteer_Build_Day`), `photoStandIns` (several, which a record carousel's slides take in turn).

A record page's `_design.sampleRecord`: field values the canvas fills into its blocks' `{{Field}}` text, such as `{"Name": "[SAMPLE] Community Resilience Fund"}`. Without it a heading reads "The story of" with the name missing. Mark text values `[SAMPLE]`, and leave photo fields out (they get stand-ins). Repeater cards use their own `sampleRecords`. The live page fills from the record.

### Visibility

A block (in its `props`), a `repeater`, `formSlot`, `divider` or component shows or hides by one rule, as the package's editor saves it:

```json
{"ruleMode": "showWhen", "conditionType": "AND", "customLogic": null, "conditions": [{"position": 1, "fieldApiName": "Status__c", "operator": "==", "value": "Open"}]}
```

- `ruleMode` `showWhen` or `hideWhen`; `conditionType` `AND`, `OR` or `CUSTOM`, with `customLogic` as `"AND(1,OR(2,3))"` over the conditions' `position`.
- Operators: `==`, `!=`, `>`, `<`, `>=`, `<=`, `BLANK`, `NOTBLANK`, `TRUE`, `FALSE`, `CONTAINS`, `DOESNOTCONTAIN`, `INCLUDES`. A Repeater's `filter` has its own words (`eq`, `ne`): one in place of the other never matches.
- A condition reads the page's own record, never through a lookup, or `User.IsGuest`, `User.Profile`, `User.Role`, `User.LanguageLocaleKey`, `Device.DeviceSize`. A date takes `TODAY()` and `NOW()`, with an offset.

The page's artboard draws every component; a state's artboard follows the rules. A rule the live page would not follow stops the build, naming the item.

Copy not yet confirmed is written in place as `[CONFIRM: ...]`; the canvas lists every one.

## site.json

`start_site.py` writes the first version from the plan, the project config and the brand kit.

```json
{
  "slug": "riverside-fund", "title": "Riverside Community Fund", "canvasTitle": "Riverside Community Fund site review",
  "siteType": "lwr", "edition": "paid", "audiences": ["guest"],
  "pages": [{"urlName": "funding", "title": "Funding", "route": "/funding", "recordObject": null, "audience": ["guest"],
             "currentUrl": "https://www.example.org/grants"}],
  "palette": {"brand": "#2e844a", "accent": "#F4BE45", "deep": "#032D60", "tint": "#EEF1F4"},
  "brand": {"logo": "<asset name>", "theme": {"brand": "#2e844a", "accent": "#F4BE45", "font": "<stack>", "headingFont": "<stack>"},
            "colors": [{"name": "Brand", "hex": "#2e844a", "role": "buttons, links"}],
            "fonts": {"heading": "", "body": "", "heading_css": "", "body_css": "", "href": "<Google Fonts css2 link>"},
            "cornerRadius": "8px", "buttonRadius": "4px", "tone": "<tone paragraph>", "copy": ["<general copy>"], "images": [{"asset": "", "alt": "", "caption": ""}]},
  "page": {"siteName": "Riverside Community Fund", "logo": "<asset name>", "navItems": ["Home", "Funding"], "header": [], "footerContent": []},
  "canvasUrl": "<the canvas's link, once created>",
  "assets": {"<AssetName>": {"file": "<path from the site folder>", "blob": "/_blob/<id>"}}
}
```

| Key | What |
|---|---|
| `pages` | The artboard order, and what the build needs per page: `route`, `recordObject` (a record page's object, `null` for one page), `audience` (`guest`, `portal`, `internal`: who sees it; without `guest` the build gives the page Requires Login) and `currentUrl` (the page it replaces, linked on the artboard) |
| `siteType` | `lwr` or `aura`, the type of the site the pages go to, from the org or the person's answer. Every page is drawn as it, with that type's stylesheet, sections and standard components. `drawAs` overrides it only to preview the other type |
| `edition`, `audiences` | The org's Flow Tool Kit edition (paid or free) and the default audience, from `flow-tool-kit.json` |
| `ftkVersion` | The org's installed Flow Tool Kit version, from `flow-tool-kit:org-catalog`'s catalog (its field read). Not there: no org read yet. See Flow Tool Kit 5.10 below |
| `palette` | Named colours; page.json refers to them as `"$name"`, and build-site-pages swaps them for the hex |
| `brand` | What the Brand artboard shows: only what was chosen. Its `theme` needs the site's own `brand`, `font` and `headingFont` (without them the canvas draws the kit's); with no `accent`, a darker step of the brand is drawn, as on the site. `theme` colors, `cornerRadius` (cards) and `buttonRadius` (buttons) win over the design system's own on every artboard and in the build |
| `page` | Settings, header and footer every page shares |
| `canvasUrl` | The review canvas's link, written once the canvas exists |
| `assets` | The organization's own images with their local `file`, and each uploaded image's `blob`. Packaged FlowToolKit images are found in the kit by name and keep only their `blob` |

`_design.accepted`, on a page: the open checks the person answered, `{"<the check's name>": "<what they said>"}`. The row then shows Accepted, except "page.json says everything the build needs": only the setting itself (`null` for none) clears that one ([brand-on-the-page.md](brand-on-the-page.md), Checks still open).

## Flow Tool Kit 5.10

These first ship in Flow Tool Kit 5.10; the generator and build-site-pages find them in the props:

| What | Keys |
|---|---|
| Text block | `sectionType: "text"`, `items[{title, description, open}]` (`open` is Open on Load), `textDisplay` `text`, `accordion` or `tabs`, `columns` `1` to `4` (Text display), `accordionMultiple`, `accordionBorders` `all`, `dividers`, `none` |
| Heading block | `sectionType: "heading"`, the Classic layout: `sectionLabel`, `heading`, `subheading`; Pills `badges`; Number `headingNumber`, `numberColor`; Side Rule `borderLeft`, `borderColor` |
| Heading Level | `headingLevel` `1`, `2`, `3` on any titled block |
| Record Card colours | `dateColor`, `dateInk` (the Date Tile badge), `tileColor`, `progressColor`, `stripColor`, `bandColor`, `avatarColor`, each with its `...Opacity` |
| Pill colours | a badge's `backgroundColor`, `textColor` |
| The object choice | `visibility: {"objectApiName": "<Object>"}` with no conditions: rich text offers Insert Field |

With `ftkVersion` below 5.10 the generator refuses them, naming each section: use older blocks there. With no version read yet, draw them; the generator and the checklist say once that the build needs 5.10 or later, never as a question.

Image names: a packaged photo is named as the org knows it, `FlowToolKit__Background_Farmland_Aerial`; the organization's own image by its Asset File name, `Riverside_Logo`; a design system resource as `resource:<path>`.
