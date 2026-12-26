# Site house rules

The design defaults for every site page, the twin of the form house rules. Apply them on every first draw; depart from one only when the organization asks or the content gives a clear reason, and say so in the page's `_design.notes`.

**This page holds only what is true for every organization.** One organization's preferences live with its site, in `_site/<slug>/house-rules.md`: when a canvas comment states a general preference ("no photos of children", "always sentence case", "never an em dash"), write it there with the date and the reviewer's words, and read that file after this one on every draw.

Where the two disagree, the project's file wins, and the page's `_design.notes` names the default it departs from. Nothing is added here during a project: this page ships with the plugin, is read-only in chat, and would carry one organization's taste to every other.

**Rich block use is the norm.** Site Blocks can do a lot; a page of plain blocks reads as a document. The worked sample `examples/riverside-sample/` shows every rule. The generator checks the rules marked *Checked*: it prints a line per miss and shows it as Fix in the Section jobs handoff checklist; a Note is an offer. On a rebuilt design (`_design.rebuild`, [rebuild.md](rebuild.md)) the rules of taste are Notes only: the source decides, and nothing is added to meet them. Read every line before publishing.

## Blocks

- **Start from a design card, never from a block's defaults.** Copy the block JSON of the numbered design (Hero 14, Cards 04, Quote 03) and change words, images and colours; keep its surface, gradient, texture, layout and hover settings. *Checked:* a block that sets nothing beyond words, palette and alignment.
- **Heroes use their range.** A hero can carry tags (`badges`, one with `pulse` for a deadline), a longer description (a `subheading` of two sentences or more), primary and secondary buttons, a secondary pop-up image (`imageAsset` with `imageStyle` `elevated` over the background photo, as Hero 21 does) and facts or stats (`heroMedia: "facts"` with `items`, or inline `stats` with `countUp`). The opening hero uses at least three of the five and usually four; any other hero at least two; a closing band (`heroLayout: "band"`) is exempt. *Checked.*
- **The opening hero sits on a photo with a scrim.** `backgroundImageAsset` from the Flow Tool Kit demo photos (`FlowToolKit__Background_*`, listed in the design system's `assets/Backgrounds/README.md` and in the sites-start skill's `images.json`, with thumbnails in its `images.html`) until the organization sends its own, `backgroundOverlay` `side`, `tint` or `bottom`, and `blockHeight` `tall`. On a dark photo set the hero's `brandColor` to the accent, so the eyebrow, outline button and footnote read. *Checked.*
- **Sample and placeholder images come from the Flow Tool Kit package's demo photos.** Until the organization sends its own (listed in `site.json` `assets`), every hero background, pop-up image, Image, Carousel or Gallery item and record card photo is one of the package images the design system ships: `Backgrounds/` for hero, band and record card photos (`FlowToolKit__Background_*`), `People/` and `Bears/` for profile cards and mascot images, or a `resource:` file the kit ships. Never an outside photo.

  Every sample record in a Repeater whose card draws a photo (`mediaTop`, `photoOverlay`, `dateTile`, `profile`) carries one, so no card shows an empty image slot. Name the image with its source: `imageSource: "asset"` beside `imageAsset`, and `backgroundImageSource: "asset"` beside `backgroundImageAsset`; without it the block or card draws no photo at all.

  On a record page, and in record cards, the photo may be the record's own field: `imageSource: "url"` with `imageUrl: "{{Photo__c}}"` (or `backgroundImageSource` and `backgroundImageUrl`); it counts as the photo for the hero and photo band checks, and the canvas draws a package image in its place (`_design.photoStandIn`). A record-field photo on a page with no record is flagged. *Checked.*
- **A full-bleed photo band is an offer, never a filler.** On a new design, when a section the page already needs (a real quote, the organization's numbers) would carry it, draw that block at `width: "full"` on a photo with a scrim and `backgroundEffect: "parallax"`. Never add a Quote, Stats Bar or Callout only to have a band: every section has a job someone asked for. *Noted*, never a Fix.
- **Tabs carry rich content, never a line of text.** Each tab holds at least one block or Repeater: record cards, Facts (bars for a rubric), Cards, a hero with bullets and a framed photo, a Callout checklist. Draw every tab: add a `_design.states` entry `{id, title, section, activeTab}` for each tab after the first. *Checked.*
- **Vary designs down the page**, following `Choosing-blocks.md`'s rhythm: alternate deep, white, tint and photo grounds, mix block types (a page uses at least five), and never repeat a design card on one page. *Checked:* a repeated design card, and two neighbours on the same ground.
- **The thing they came to do sits high.** On a listing page the records come straight after the hero, with the next deadline or action beside them (an Action Card and a Facts card in a 4 column beside an 8 column Repeater). The audience the organization names first gets the first screen.
- **Pick blocks by the job, unasked.** Before the first draw, read the organization's area (and the Any rows) in `Choosing-blocks.md`'s *Jobs to blocks, by kind of organization* table, and use the blocks it names for every job the page has, whether or not the brief names a block. Numbers the organization has (people served, hours, dollars, years) go in a Stats block (`statsBar`) with `countUp: true`, 4 or 5 stats (the block takes 5 at most), attached under the hero; never into body copy, and never a count-up on a price or a date.
- **Records come from record cards on live records** (a Repeater, or `sectionType: recordCard`), never hand-written cards.

  Pick the card type for what the record is, from all eleven in `Choosing-blocks.md`'s *Which Record Card*: `mediaTop` or `photoOverlay` with photos, `dateTile` for events and shifts, `countdown` for deadlines, `progress` for a goal, `headerBand` for a category (no photo needed), `strip` for notices, next steps and to-do rows (tone Info, Warning, Success or Error), `iconLead` for contacts, places and files, `profile` for people, `fieldList` for a record at a glance (an application in progress), `valueSpotlight` for one key amount.

  Cards of one object are one shared card ([listings.md](listings.md)). A card is one record; a list is a Repeater.
- **Custom markup is the last resort.** The HTML Editor only where no block does the job, with `_design.reason`, at most two a page, static markup only ([html-editor.md](html-editor.md)). *Checked.*

## What a page left at its defaults looks like

Each of these is a miss of a rule above, and the generator names most of them:

- A hero with a heading, one sentence and nothing else on a plain gradient.
- A record page hero with no photo.
- Record cards with an empty image slot: `imageAsset` set without `imageSource: "asset"`.
- A tab whose content is one rich text paragraph.
- A Callout or Facts block left at its defaults: white, no texture, no surface, no layout choice.
- A closing Callout where a closing band (Hero 27 to 29) belongs.

## Layout, motion and colour

- A supplied design is followed: its sections, order and words stay as the organization drew them. Where it leaves a choice open (a photo, motion, how records are shown), use the package's range: photos, record cards, dividers and mixed columns.
- One photo band with motion: Ken Burns on the hero, parallax on a mid-page band. One entrance on the opening block only; none below it. A block with an entrance stays hidden until it scrolls into view, and on a phone every block fills the screen, so entrances on every block read as content disappearing and fading back at every scroll. Ken Burns, parallax and count-up hide nothing and are fine (a counting figure reads 0 until it is on screen). At most two loops per page. *Checked:* at most one entrance.
- Dividers between chapters (a Flow Tool Kit header with `displayAsDivider`, style `icon`), each with a label and a subtitle worth reading.
- Unequal columns for copy beside media (7/5, 5/7, 8/4); a page of all 12-column sections reads as a document. *Checked:* widths vary somewhere.
- Colour comes from the site's palette: the deep colour for the serious sections, one accent, and white, tint, deep and photo bands in turn. Padding is `x-large` top and bottom for full sections and `medium` for strips and paired blocks.
- Header and footer come from the design system's sections or the site's standard theme header, menu and footer; no custom component for them.
- Every page ends with a closing band or an Action Card. *Checked.*
- A record card's link or button is This record, `/{{Id}}`: never a fixed path to the record. *Checked.*
- Other buttons point to `#` until their target page exists: a link to a page that does not exist fails in the preview.

## Copy and numbers

- Numbers that may be blank or zero go through a text formula field on the object, so an unset amount shows nothing rather than `$0.00`.
- A number, quote or date the organization has not confirmed is written in place as `[CONFIRM: ...]`; the canvas lists every one.
- Copy comes from the organization's own pages and the brand kit's voice; nothing invented is presented as fact.
- Punctuation, spelling and capitals follow the organization's own pages and the brand kit's voice.
