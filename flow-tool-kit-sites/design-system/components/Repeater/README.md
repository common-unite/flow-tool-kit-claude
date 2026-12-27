# Repeater

A list of records drawn as record cards: one card per record, in columns.

**Maps to:** Form (Dynamic Repeater), `formDynamicRepeater`, showing a Record Card form. Each card is the package's own `recordCard`, compiled from the package, with the record's values typed in.

| Prop | Notes |
| --- | --- |
| `cardType` | The Record Card type every record uses: `mediaTop`, `photoOverlay`, `progress`, `strip`, `countdown`, `iconLead`, `profile`, `stub`, `pass`, `location`, `tracker` (what each draws: the RecordCard card). |
| `columns` | Cards across at desktop width: 1, 2, 3, 4 or 6 (the component's `largeColumns`, Cards per Row, Large). Default 3. |
| `mediumColumns`, `smallColumns` | Cards across on a tablet and on a phone, the same choices. Default 2 (or fewer when `columns` is 1) and 1. |
| `records` | One object per record, keyed as a Record Card block is (`eyebrow`, `title`, `subtitle`, `badge`, `items`, `buttons` and the rest; see the RecordCard card). `imageAsset` takes a packaged image name. With none, the component's empty state is drawn. |
| `object` | The object the repeater queries (Object). Required for the build. |
| `filter` | The query's filter rule (Filter): `{"conditionType": "AND", "conditions": [{"position": 1, "fieldApiName": "Status__c", "operator": "eq", "value": "Open"}]}`; `{!recordId}` as a value on a record page lists the record's children. |
| `sortField`, `sortDirection` | The order (Sort By): a sortable field, default `Id`; `ASC` (default) or `DESC`. |
| `pageSize` | Cards loaded at once (Page Size), 1 to 100. Default 12: the first cards, then each Load more, each page, or each carousel page. |
| `maxRecords` | The most records the list holds (Maximum records). |
| `navigationMode` | How a visitor reaches more cards (Navigation): `loadMore` (default, a Load more button), `pagination` (Previous and Next beside the page number) or `carousel`. The canvas draws the first page and, when a design names a navigation or gives more samples than `pageSize`, the navigation under it. |
| `loadMoreAlignment` | Where the Load more button sits: `start`, `center` (default) or `end`. |
| `carouselAutoScroll`, `carouselInterval` | A carousel turns its pages by itself when `true` (default `false`), every `carouselInterval` seconds, 3 to 60 (default 5). |
| `formQualifiedApiName` | Instead of a card built from `card`: an existing Form Component (Form Selection Mode: Component) draws every record. |
| `liveFilter` | A form on the same page filters the cards as it is filled: `{"object", "sourceId" (that form's Filter Source ID), "conditionType", "conditions": [{"fieldApiName" (on the repeater's object), "operator", "value" (the form field's API name)}]}`. |
| `horizontalPadding`, `verticalPadding`, `topMargin`, `bottomMargin` | Repeater Padding / Margin round the whole grid, in the spacing sizes below. Default `none`; in a tab the build pads it `small` and `x-small` unless set. |
| `visibility` | A Visibility rule that shows or hides the repeater (references/page-json.md in design-to-blocks). The canvas draws it either way. |
| `brandColor`, `accentColor` | A color every card takes unless the card sets its own. |
| `emptyMessage` | The line under "No records found" when no record matches. Left empty, the component says "Try changing your filters." |
| `recordSpacing` | Record Card Spacing, above: the space above every card, the first row included. Default `none`. |
| `recordSpacingBottom` | Record Card Spacing, below: the space below every card, which is the gap between rows. Default `small` (0.75rem). |
| `recordSpacingHorizontal` | Record Card Spacing, beside: the space on each side of a card when cards sit side by side; the gap between columns is twice it. Default `small` (a 1.5rem gap). |

The spacing props take the package's sizes: `none` (0), `xxx-small` (0.125rem), `xx-small` (0.25rem), `x-small` (0.5rem), `small` (0.75rem), `medium` (1rem), `large` (1.5rem), `x-large` (2rem), `xx-large` (3rem). Match the source design's gaps: measure the space between two rows of cards and between two columns, and pick the nearest size for `recordSpacingBottom` and for half the column gap in `recordSpacingHorizontal`. A design whose rows sit as far apart as its columns (the usual grid) is `recordSpacingBottom: "large"` with `recordSpacingHorizontal: "small"` (1.5rem both ways). Never leave cards touching when the source shows a gap.

A card's button needs an address: `/{{Id}}`, the card's **This record** choice, which opens the record at the address each site gives it. Write a custom address only for an external page, another page or a form, or to pre-fill URL parameters; never a fixed path to the record. The package leaves a button whose address is empty or `#` off the card, on the live page and here.

## Notes
The cards and the grid are the package's: each card is `recordCard` mounted standalone, as a form's Record Card section mounts it (the elevated frame: 1px border, 16px corners, a soft shadow), and the grid is `flowFormRepeat`'s (the gap between columns is twice `recordSpacingHorizontal`, the gap between rows is `recordSpacing` above each card plus `recordSpacingBottom` below it, each card `(100% + gap) / 12 * span - gap` wide, the span changing at 768 and 1024px). Both are checked against a live repeater on the Testing Aura and Testing LWR `/live-repeater` pages, at desktop, tablet and phone width, with the cards drawn from the records the live query returns. Use the Repeater for a listing page (all open opportunities); for one record, use a RecordCard block.

## On LWR

The same component (`FlowToolKit:formDynamicRepeater`) and cards. In an LWR column it is spaced like any other component.
