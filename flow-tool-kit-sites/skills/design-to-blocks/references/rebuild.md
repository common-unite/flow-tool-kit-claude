# Rebuilding a design someone gives you

A canvas, a mockup or a page the client has already agreed to. The source decides the layout, the order and the look. The blocks reproduce it as closely as their settings allow.

## Say it is a rebuild

Set `"rebuild": "<what was given>"` in the page's `_design`. The generator then shows the house rules of taste (a photo band, varied designs, a fuller hero, a closing band) as Notes: **never add a section, callout, photo or band the source does not have**.

## Keep what it shows

- **Arrangement.** A title over cards stays a title over cards: the block's heading above its items, never a split with the title on the left and the cards on the right. Side-by-side rows stay side by side, with the section's columns or the block's own. Widescreen rows stay full width.
- **Order.** Every section and item, in the source's order. None merged, dropped or added.
- **Colours.** A section's background is the source's colour as a plain colour, with no pattern, texture or gradient the source does not have. Cards keep the source's card colour: a white card stays white.
- **Gaps.** Measure the padding, the space between cards and the space between sections, and pick the nearest size. On a Repeater the space between cards is `recordSpacing`, `recordSpacingBottom` and `recordSpacingHorizontal` (the Repeater card lists the sizes). Cards never touch when the source shows a gap.

## Look up the settings before calling anything a gap

Every setting a block takes is in `tools/schema.json` of the sites-start skill (its folder: `python3 ../../shared/lib/siblings.py sites-start`): each type's `features`, the `fields` with their options, and `recordCard`. The block's card README says how to use it, and the Block card lists which layout each width and arrangement setting gives. A width, ratio, gap, colour or layout setting usually exists: the Hero's `copyWidth` and `splitRatio` set how wide its text runs.

Only a part no setting can draw is a **gap**. Draw the closest block, and name the gap in the canvas note and the hand-off: what the source shows, and what the closest block does. Never redesign the part.

## Improvements are offered

A better layout or a stronger colour goes beside the faithful version, as a note or a second artboard the person can pick. It never replaces what the source shows.

## Check it

Put each section of the canvas next to the same section of the source and compare the arrangement, order, background, card colour and gaps. Fix every difference that is not a named gap before showing it.
