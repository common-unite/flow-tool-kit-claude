# Heading

A simple title for any section: an eyebrow, a title and a subtitle, with optional pills, a typed number beside the title and a side rule. Use it where a section needs a title and nothing else, instead of borrowing another block for the job.

**Maps to:** a Form (Design Block) whose `sectionType` is `heading` (Heading in the type picker). The preview is the package's own `siteDesignBlock`, compiled from `siteDesignBlock`, so what you see is what the site renders.

## Props

Every prop is a key of the block's JSON (the Configure Properties value). Write collections as arrays; they are stored as JSON strings. Enumerated props take only the package's values, and the props check fails on anything else. Full types: `index.d.ts`, `BlockProps`.

### Content

| Prop | Property Editor | Notes |
| --- | --- | --- |
| `sectionLabel` | Heading: Eyebrow | Rich text. |
| `heading` | Heading: Title | Rich text. Drawn as the heading element Heading Level names. |
| `subheading` | Heading: Subtitle | Rich text. |
| `headingNumber` | Heading: Number | Plain text such as `01`. Empty means no number. |
| `badges` | Badges | Pills. Empty by default; `badgePosition` `top` puts them above the eyebrow, `bottom` under the heading. |

### Settings

| Prop | Property Editor | Values |
| --- | --- | --- |
| `headingLevel` | Heading: Heading Level | `1`, `2` (default), `3`. Sets the tag and the size. One H1 per page. |
| `headingAlign` | Heading: Heading Alignment | `left`, `center`, `right` |
| `badgeAlign` | Badges: Badge Alignment | `left`, `center` (default), `right` |
| `headerGap` | Heading: Space Below Heading | `default`, `none`, `xxx-small` ... `xx-large`. The only space under the heading's last line; at `none` it sits on the padding. |
| `numberColor` | Heading: Number Color | color; empty follows the accent color |
| `numberColorOpacity` | Heading: Number Color Opacity | opacity of the Number Color |
| `borderLeft` | Heading: Side Rule (the Border pane's Left) | `true`, `false` |
| `borderColor` | Heading: Side Rule Color (the Border Color) | color; empty follows the brand color |

Background colour, brand and accent colour, Border, Spacing (width, margins, padding), Motion (entrance) and Visibility are shared by all blocks: see the Block card. A Heading takes no background image, gradient, texture or overlap, and has no body text, buttons or footnote. Put paragraphs in a Text block under it.

## Rules

- One Heading per section title. Put the content (Facts, Cards, a form) in the blocks under it.
- Use H2 for section titles. Set H1 only on the one Heading that is the page's title, and H3 for a smaller title inside a section.
- The Side Rule is the Border's left side. Leave the other sides off, or they share its colour.
- Type the number; it does not count itself, so it stays right when blocks are moved or hidden.
- Don't use em dashes in copy.

## Designs

5 designs, all in this card's preview in the order below (each numbered in its corner; hover for its name), then the block in 1 of 2 and 1 of 3 columns and at phone width. The first three are the starter designs Next Design cycles through in the Property Editor.

| # | Design | Use it when |
| --- | --- | --- |
| 01 | Classic | A section's title with a line of support. |
| 02 | With a number | A numbered stage in a process, one Heading per step. |
| 03 | With the Side Rule and pills | A title that needs a status beside it, such as open now or weekly. |
| 04 | Centred band | A title band that opens a page or a major part of one. |
| 05 | Small section title | A small title over a group of blocks, such as a Facts block beside Cards. |

### Heading 01: Classic

**Use it when:** A section's title with a line of support.

**Why it works:** Left aligned, the eyebrow names the topic and the subtitle carries the one line of detail, so the section below can start straight in.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `badgePosition` | Badges: Badge Position | `top` |
| `badgeAlign` | Badges: Badge Alignment | `left` |
| `headerGap` | Heading: Space Below Heading | `xx-small` |
| `headingAlign` | Heading: Heading Alignment | `left` |

JSON (the Configure Properties value):

```json
{"sectionType": "heading", "headingAlign": "left", "badgeAlign": "left", "badgePosition": "top", "headerGap": "xx-small", "sectionLabel": "Funding", "heading": "Open Funding Opportunities", "subheading": "Grants for community organizations across the tri-county region."}
```

### Heading 02: With a number

**Use it when:** A numbered stage in a process, one Heading per step.

**Why it works:** The typed number leads the eye down the page and stays right when steps are reordered or hidden, because the admin types it.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `badgePosition` | Badges: Badge Position | `top` |
| `badgeAlign` | Badges: Badge Alignment | `left` |
| `headerGap` | Heading: Space Below Heading | `xx-small` |
| `headingAlign` | Heading: Heading Alignment | `left` |
| `headingNumber` | Heading: Number | `01` |

JSON (the Configure Properties value):

```json
{"sectionType": "heading", "headingAlign": "left", "badgeAlign": "left", "badgePosition": "top", "headerGap": "xx-small", "headingNumber": "01", "sectionLabel": "Step one", "heading": "Check that you are eligible", "subheading": "Three questions, about a minute."}
```

### Heading 03: With the Side Rule and pills

**Use it when:** A title that needs a status beside it, such as open now or weekly.

**Why it works:** The rule anchors the title to the left edge and the pills say the status before the words do.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `badgePosition` | Badges: Badge Position | `top` |
| `badgeAlign` | Badges: Badge Alignment | `left` |
| `borderLeft` | Heading: Side Rule (Border: Left) | `true` |
| `borderWidth` | Border: Border Width (px) | `4` |
| `headerGap` | Heading: Space Below Heading | `xx-small` |
| `headingAlign` | Heading: Heading Alignment | `left` |

JSON (the Configure Properties value):

```json
{"sectionType": "heading", "headingAlign": "left", "badgeAlign": "left", "badgePosition": "top", "headerGap": "xx-small", "borderLeft": true, "borderWidth": 4, "sectionLabel": "Volunteer", "heading": "Saturday Food Distribution Crew", "subheading": "Pack and hand out fresh grocery boxes alongside a small team.", "badges": [{"title": "Open now", "style": "brand"}, {"title": "Weekly", "style": "neutral"}]}
```

### Heading 04: Centred band

**Use it when:** A title band that opens a page or a major part of one.

**Why it works:** A full bleed brand colour with large padding reads as a band without a photo; the 7-of-12 measure keeps long titles from running edge to edge.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `background` | Background: Background | `#032D60` |
| `brandColor` | Background: Brand Color | `#53B95B` |
| `headerGap` | Heading: Space Below Heading | `xx-small` |
| `headingAlign` | Heading: Heading Alignment | `center` |
| `paddingBottom` | Spacing: Padding Bottom | `large` |
| `paddingTop` | Spacing: Padding Top | `large` |
| `width` | Spacing: Width | `full` |

JSON (the Configure Properties value):

```json
{"sectionType": "heading", "width": "full", "background": "#032D60", "brandColor": "#53B95B", "paddingTop": "large", "paddingBottom": "large", "headingAlign": "center", "headerGap": "xx-small", "sectionLabel": "Funding", "heading": "Open Funding Opportunities", "subheading": "Grants for community organizations across the tri-county region."}
```

### Heading 05: Small section title

**Use it when:** A small title over a group of blocks, such as a Facts block beside Cards.

**Why it works:** Heading Level H3 sits under the page's H2 titles, so the page keeps a valid heading order.

| Prop | Property Editor | Value |
| --- | --- | --- |
| `headerGap` | Heading: Space Below Heading | `none` |
| `headingAlign` | Heading: Heading Alignment | `left` |
| `headingLevel` | Heading: Heading Level | `3` |

JSON (the Configure Properties value):

```json
{"sectionType": "heading", "headingAlign": "left", "headingLevel": "3", "headerGap": "none", "sectionLabel": "At a glance", "heading": "Community Resilience Fund"}
```

## Column limits

Checked by rendering the designs in a 1 of 2 (6) and 1 of 3 (4) Section column on a 1280px page, and at phone width (390px).

## On LWR

The same component (`FlowToolKit:siteDesignBlock`) with the same JSON; the conversion scripts place it on an LWR site. Checked side by side on the Testing Aura and Testing LWR sites.

- **Placement:** in a column of an LWR section (`community_layout:section`), not an Aura Flexible Layout section.
- **Theme:** brand and fonts come from the LWR branding set's `--dxp-g-*` hooks instead of the Aura Theme panel.
- **Headings:** the block draws its own heading element, so the LWR Rich Content rule that renders headings at body size does not reach it.
- **Publish:** an LWR site serves what it had at its last publish, so publish after placing or changing a block.
