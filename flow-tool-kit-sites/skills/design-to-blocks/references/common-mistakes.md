# Design to Blocks: common mistakes

Read this before reporting a design done. Each row is a mistake seen on a real design and what to do instead.

| Mistake | Instead |
|---|---|
| Leaving the brand's fonts or logo off because they are "site-wide settings" | On LWR both go on this page alone ([brand-on-the-page.md](brand-on-the-page.md)) |
| Asking for a yes with Fix rows on the checklist the person was not told about | Fix each, or say it in that message and record the answer in `_design.accepted` |
| A hero button that opens a form on a guest LWR page | A Record Card's button, and say why before the build: publishing does not fix it |
| Editing the canvas and forgetting `page.json` | Change `page.json`; redraw. Pull canvas edits back before a review round |
| A page of block defaults | Start from a numbered design card and change only words, images and colours |
| A card button linking to `#`, or an Action Card with no deadline or progress count | The package leaves them off: give the button This record (`/{{Id}}`), the Action Card a deadline or a count. The generator names each one |
| A card button with a fixed path to its record (`/funding/{{Id}}`) | `/{{Id}}`, This record: the site's own address for that record. A fixed path is a guess at the site's route, and a wrong one opens Invalid Page |
| Hand-written cards for records | A Repeater or record card on live records |
| A Repeater's fields written from memory, without their prefix | Read the object first ([listings.md](listings.md)): one wrong filter name stops the whole list on the live page |
| A record page drawn for one kind of record | Its states first ([plan-the-page.md](plan-the-page.md)): each has its artboard and its rules |
| The same card written on every Repeater | One entry in `site.json` `recordCards`, named with `recordCard` |
| A Callout or band added to fill a rule | Nothing the person did not ask for; offer it instead |
| Repeater cards stacked with no space between rows when the source shows a gap | Set `recordSpacingBottom` (and `recordSpacingHorizontal` for columns) to the source's gaps; the Repeater card lists the sizes |
| A photo copied into the canvas as a file | Upload it (`asset: true`) and record its `/_blob/` url |
| Custom HTML where a block exists | A block; the HTML Editor only with a named reason, at most two a page |
| A script, iframe or form in the HTML Editor | A custom LWC, a Form Slot, or the site's head markup owned by its admin |
| Personal or internal data in markup on a guest page | Markup is public; record data goes through blocks and the org's sharing |
| Pointing at someone else's design system, or installing one for a canvas | None in chat: the run writes the kit's own files into the canvas. The person's own copy only when they want one (sites-start) |
| A record page or Repeater on a custom object in a free org | Ask about the edition. On the free edition, blocks read records of Account, Contact, Case, Lead and Form Template only, and a Repeater's cards need an object a free form can use. A sandbox shows everything, so the limit appears only in the live org |
| `imageSource` or `backgroundImageSource` `cms` (the showcaseImage or backgroundImage CMS picker) | `asset` (a packaged or uploaded Asset File) or `url`. The build cannot create CMS content, so the props check refuses `cms`; to use a CMS image, leave the image out and pick it in Builder after the build |
