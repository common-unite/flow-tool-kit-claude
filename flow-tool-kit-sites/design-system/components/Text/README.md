# Text

Long rich text, typed or merged from the page's record, shown three ways: paragraphs side by side in columns, an accordion, or tabs. Use it for a program description, eligibility, what is funded and how to apply, where the words live on the record and one page serves every record.

**Maps to:** a Form (Design Block) whose `sectionType` is `text` (Text in the type picker). The preview is the package's own `siteDesignBlock`, compiled from `siteDesignBlock`, so what you see is what the site renders.

## Props

Every prop is a key of the block's JSON (the Configure Properties value). Write collections as arrays; they are stored as JSON strings. Full types: `index.d.ts`, `BlockProps`.

### Content

| Prop | Property Editor | Notes |
| --- | --- | --- |
| `sectionLabel` | Heading: Section Label | Rich text. |
| `heading` | Heading: Heading | Rich text. |
| `subheading` | Heading: Supporting Copy | Rich text. |
| `footnote` | Footnote | Rich text, below the items. |
| `items` | Items | Each item: `title` (Title), `description` (Body, rich text with lists, headings, alignment and indents; Insert Field once the block's object is chosen), `open` (Open on Load, Accordion only). |

### Settings

| Prop | Property Editor | Values |
| --- | --- | --- |
| `textDisplay` | Items: Display | `text` (default), `accordion`, `tabs` |
| `columns` | Items: Columns | `1` (default), `2`, `3`, `4`. Text display only: lays the items side by side. Accordion and Tabs have no Columns and ignore a saved value. Steps down by the block's width: 4 to 2 at tablet width, 3 to 2 below 900px, any count to 1 on a phone. |
| `accordionMultiple` | Items: Behaviour | `false` Single, one row open at a time (default); `true` Multiple, rows open on their own |
| `accordionBorders` | Items: Borders | Accordion only. `all` lines above, between and below the rows (default); `dividers` lines between the rows only; `none` no lines |
| `headingAlign`, `bodyAlign`, `footnoteAlign` | Heading, Footnote | `left` (default), `center`, `right` |
| `headerGap` | Heading: Space Below Heading | `default`, `none`, `xxx-small` ... `xx-large` |
| `labelColor` | Items: Title Color | color for every item title, tab label and accordion row |
| `textColor` | Body Text Color | color for every body |

Background colour, brand and accent colour, Border, Spacing (width, margins, padding), Motion (entrance) and Visibility are shared by all blocks: see the Block card. A Text block takes no background image, gradient, texture or overlap, and has no buttons, badges or card styles.

## Rules

- On the live page, an item whose body comes out empty on the record is left off, with its tab or accordion row; a block with every item empty is left off whole, heading included. Experience Builder always shows every item, an empty one dimmed.
- In Accordion and Tabs every item needs a title; an untitled item is left off. In Text display the title is optional.
- A tab label is plain text: bold or a link in a title shows only on Text and Accordion.
- Guests see only what the site's guest access lets them read; an item whose field a guest cannot read is left off for that guest. Nothing runs in system mode.
- Don't use em dashes in copy.

## Designs

4 designs, all in this card's preview in the order below (each numbered in its corner; hover for its name), then the block in a 1 of 2 column and at phone width. The first three are the starter designs Next Design cycles through in the Property Editor.

| # | Design | Use it when |
| --- | --- | --- |
| 01 | Text in three columns | A program's description in a few short parts, read side by side. |
| 02 | Accordion | Questions or long sections a reader only needs some of. |
| 03 | Tabs | Parallel sections of the same weight, such as eligibility, funding and how to apply. |
| 04 | Accordion with no lines | Guidelines on a page that already has its own rules or a card around the block. |

### Text 01: Text in three columns

**Use it when:** A program's description in a few short parts, read side by side.

**Why it works:** The columns put the parts in one view; each takes the small title above its body.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `bodyAlign` | Body Alignment | `left` |
| `columns` | Items: Columns | `3` |
| `headingAlign` | Heading: Heading Alignment | `left` |
| `textDisplay` | Items: Display | `text` |

JSON (the Configure Properties value):

```json
{"sectionType": "text", "headingAlign": "left", "bodyAlign": "left", "textDisplay": "text", "columns": "3", "sectionLabel": "About this opportunity", "heading": "Community Resilience Fund", "items": "[{\"title\": \"Eligibility\", \"description\": \"<p>Registered nonprofits and fiscally sponsored groups serving the tri-county region. Organizations with an annual budget under $2 million are given priority.</p>\"}, {\"title\": \"What we fund\", \"description\": \"<p>Programs that keep families housed, fed and connected:</p><ul><li>Food access and pantries</li><li>Rent and utility help</li><li>Digital access for older adults</li></ul>\"}, {\"title\": \"How to apply\", \"description\": \"<p>Start with the two-minute eligibility check. If it is a fit, the full application opens with your answers already filled in. Most organizations hear back within six weeks.</p>\"}]"}
```

### Text 02: Accordion

**Use it when:** Questions or long sections a reader only needs some of.

**Why it works:** Titles scan like a list and one open at a time keeps the page short.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `bodyAlign` | Body Alignment | `left` |
| `headingAlign` | Heading: Heading Alignment | `left` |
| `textDisplay` | Items: Display | `accordion` |

JSON (the Configure Properties value):

```json
{"sectionType": "text", "headingAlign": "left", "bodyAlign": "left", "textDisplay": "accordion", "sectionLabel": "Before you apply", "heading": "Questions applicants ask", "items": "[{\"title\": \"Eligibility\", \"description\": \"<p>Registered nonprofits and fiscally sponsored groups serving the tri-county region. Organizations with an annual budget under $2 million are given priority.</p>\", \"open\": true}, {\"title\": \"What we fund\", \"description\": \"<p>Programs that keep families housed, fed and connected:</p><ul><li>Food access and pantries</li><li>Rent and utility help</li><li>Digital access for older adults</li></ul>\", \"open\": false}, {\"title\": \"How to apply\", \"description\": \"<p>Start with the two-minute eligibility check. If it is a fit, the full application opens with your answers already filled in. Most organizations hear back within six weeks.</p>\", \"open\": false}]"}
```

### Text 03: Tabs

**Use it when:** Parallel sections of the same weight, such as eligibility, funding and how to apply.

**Why it works:** The platform tabset puts extra tabs into its More menu on a phone, so the row never overflows.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `bodyAlign` | Body Alignment | `left` |
| `headingAlign` | Heading: Heading Alignment | `left` |
| `textDisplay` | Items: Display | `tabs` |

JSON (the Configure Properties value):

```json
{"sectionType": "text", "headingAlign": "left", "bodyAlign": "left", "textDisplay": "tabs", "sectionLabel": "The details", "heading": "Community Resilience Fund", "items": "[{\"title\": \"Eligibility\", \"description\": \"<p>Registered nonprofits and fiscally sponsored groups serving the tri-county region. Organizations with an annual budget under $2 million are given priority.</p>\"}, {\"title\": \"What we fund\", \"description\": \"<p>Programs that keep families housed, fed and connected:</p><ul><li>Food access and pantries</li><li>Rent and utility help</li><li>Digital access for older adults</li></ul>\"}, {\"title\": \"How to apply\", \"description\": \"<p>Start with the two-minute eligibility check. If it is a fit, the full application opens with your answers already filled in. Most organizations hear back within six weeks.</p>\"}]"}
```

### Text 04: Accordion with no lines

**Use it when:** Guidelines on a page that already has its own rules or a card around the block.

**Why it works:** With Borders set to None the rows sit on the page with no lines, and the chevrons alone mark what opens.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `accordionBorders` | Items: Borders (None) | `none` |
| `accordionMultiple` | Items: Behaviour (Multiple) | `true` |
| `bodyAlign` | Body Alignment | `left` |
| `headingAlign` | Heading: Heading Alignment | `left` |
| `textDisplay` | Items: Display | `accordion` |

JSON (the Configure Properties value):

```json
{"sectionType": "text", "headingAlign": "left", "bodyAlign": "left", "textDisplay": "accordion", "accordionMultiple": true, "accordionBorders": "none", "heading": "Program guidelines", "items": "[{\"title\": \"Eligibility\", \"description\": \"<p>Registered nonprofits and fiscally sponsored groups serving the tri-county region. Organizations with an annual budget under $2 million are given priority.</p>\", \"open\": true}, {\"title\": \"What we fund\", \"description\": \"<p>Programs that keep families housed, fed and connected:</p><ul><li>Food access and pantries</li><li>Rent and utility help</li><li>Digital access for older adults</li></ul>\", \"open\": true}]"}
```
