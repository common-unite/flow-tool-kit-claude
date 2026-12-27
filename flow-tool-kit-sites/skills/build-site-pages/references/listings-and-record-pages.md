# Listings, record pages and forms on a page

## A listing is a repeater, not a block

A list of records (programs, plots, events) is a Form (Dynamic Repeater) showing each record as a card. In `page.json` it is an item of kind `repeater`:

```json
{"kind": "repeater", "object": "Program__c", "cardType": "photoOverlay", "columns": 3, "pageSize": 6, "recordSpacingBottom": "large",
 "card": {"title": "{{Name}}", "eyebrow": "{{Season__c}}", "imageSource": "url", "imageUrl": "{{Photo__c}}", "link": "/{{Id}}"},
 "filter": {"conditionType": "AND", "conditions": [{"position": 1, "fieldApiName": "Status__c", "operator": "eq", "value": "Open"}]},
 "sortField": "Start_Date__c", "sortDirection": "ASC", "emptyMessage": "No programs are open right now. Check back in the spring."}
```

- The generator writes the repeater's settings as the component stores them: an inline form on the object with one record card section, the card as a JSON string inside it, and the column counts (`columns` on desktop; 2 on a tablet and 1 on a phone unless `mediumColumns` or `smallColumns` is set).
- **Card spacing.** `recordSpacingBottom` is the gap between rows and twice `recordSpacingHorizontal` the gap between columns. Copy the design's gaps; with none to copy, `recordSpacingBottom: "large"` makes the rows sit as far apart as the columns do by default (1.5rem).
- **Names are checked against the org.** Pass `--target-org` (or `--objects`, the `objects.json` design-to-blocks read). A filter, sort or card field the object does not have stops the build and names the nearest one; so do an operator or value the package does not take and a SOQL date literal such as `THIS_MONTH` or `LAST_N_DAYS:30` (write `TODAY()` or `NOW()` with an offset instead: `TODAY(-30)`, `NOW(+3h)`; Flow Tool Kit 5.11 takes them on a Date or Date/Time field, Now never with `eq`). One of these would stop the whole list on the live page. With neither option the build stops too.
- Card slots take `{{Field}}` and parent paths (`{{Account.Name}}`). **A card's link or button is `/{{Id}}`**, the card's own "This record" choice: the package turns it into the record's address on that site. A fixed path to the record (`/program/{{Id}}`) stops the build. Write a custom address only for an external page, or to pre-fill URL parameters (`/apply?programId={{Id}}`). A site with no page for the object leaves the link off: add the object's page.
- A repeater without `object` and a `card` (or `formQualifiedApiName`, an existing Form Component) stops the build, naming its section: a listing drawn only from sample records would otherwise vanish from the page.
- **Its object is fixed once saved:** Builder's editor shows it as text. For another object, change `page.json` and build again, or add a new Repeater.
- A color set on the repeater (`brandColor`, `accentColor`) reaches every card.
- **A card photo from a rich text field.** `imageUrl` takes a link field as written, or a rich text or formula field: the card shows the first image in the value. A rich text Photo field where staff paste a picture works as the card photo, with no separate link field.
- **Blank numbers.** A `$number.` or `$currency.` token turns a blank into 0, so an unset price shows `$0.00`. A text formula on the object (`IF(ISBLANK(Price__c) || Price__c <= 0, "", "$" & TEXT(FLOOR(Price__c)))`) shows nothing instead.
- On the free edition, a block or card bound to a record of any object other than Account, Contact, Case, Lead or Form Template shows a notice instead of its content. Check the edition in `flow-tool-kit.json` before designing a listing on a custom object.
- Guests need read access to the object and every field a card shows, and a guest sharing rule that shares the records ([guest-access.md](guest-access.md)).

## A shared card is one Form Component

A Repeater with `recordCard` shows a card kept once in `site.json` `recordCards`. Make it a Form Component before the build:

1. `python3 scripts/record_card.py choices --site _site/<slug> --out _site/<slug>/cards` writes each card not in the org yet as a choices file.
2. Load `flow-tool-kit:build-form-component`: it builds the JSON (`component.py build`), recommends the shape and creates the component **after its own yes**, naming the org and the pages that will show it.
3. `python3 scripts/record_card.py created --site _site/<slug> --card <key> --name <its name> --target-org <alias>` reads it back and writes its name in `site.json`. A record component's name ends in `_v0`.

The Repeater then builds in Form Component mode. With `--target-org` the build checks the component is there and is for the same object; the page is not done until that read passes. On a no, set `"inline": true` on the card: each Repeater gets its own copy, and the report says a change means editing each page.

## Record pages (LWR)

`--record-object <Object>` builds the page as that object's record page.

- **One page for each object.** LWR has no page variations: every record of the object uses this page, and its states differ by Visibility rules.
- **Three routes go together.** Builder deploys an object page only with its detail, list and related-list routes. The generator fills the detail view with the design, keeps a list or related-list route the site already has, and writes a missing one with a one-block stub page.
- **Route names follow Builder.** A standard object's routes are keyed by its record Id prefix (`detail-001` for Account), a custom object's by its API name (`detail-Program__c`). The key comes from the object's route in the site, then the built-in standard objects (Account, Asset, Contact, Opportunity, Case), then `--record-prefix` (the first three characters of one of its record Ids), then a custom object's API name.
- **Page titles are unique across the site.** A record page titled "Home" is refused; pass `--title`.
- **Bindings.** Every record-bound component reads `{!Route.recordId}`. LWR rewrites the address to `/<prefix>/<record Id>/<slug>`.
- **A repeater of the page record's children** filters on the lookup with value `{!recordId}`. Builder expands `{!...}` inside a text setting, so the generator stores it escaped and the repeater resolves it at run time. A `{!recordId}` typed into a block's own text (a button link) is left as written.
- A page with no record of its own can still show one record: give the item a `recordId`.

On an Aura site `--record-object` writes the object's page template (SKILL.md, Step 2). Record pages for Form Templates and Form Submissions come from the packaged **Form Template Detail** and **Form Submission Detail** page variations: create the object pages in Builder from those templates, so every template has its own link and a resume link has a page to land on.

## Forms on a page

- A Form Slot becomes Form (Template) bound to its Form Template's record Id, once the template exists, or Form (Dynamic Flow) running that template when it shows as a button or a pop-up on load (`displayType`, [inputs.md](inputs.md)). Until then the generator leaves it out and names it.
- A form saving records for guests needs guest access set up (`flow-tool-kit:flow-access-fix`) and LWR Support in the Theme Footer.
- **Form (Dynamic Component)** on a site shows a success message after each save. To turn it off for one form: in Builder, the component's **Confirmation Settings**, check **Hide Success Messages**, then publish. Error and validation messages still show.
- A form that loads a custom section component also needs that component's support component in the Theme Footer (`--footer-support c:<name>`; `flow-tool-kit:build-custom-lwc` ships one).

## Navigation

`navItems` becomes the site's default navigation menu. Salesforce refuses a menu item whose page the site does not have, so the generator leaves those out and names them: build the page, then run `--entire-site` again. Deploy the menu after the pages it links to.

## Dividers and standard components

- A divider between chapters is `FlowToolKit:header` with `displayAsDivider: true` and a `dividerStyle`.
- Tabs, Rich Content and the HTML Editor become the LWR standard components; their Aura names are converted.

## Which pages are record pages

SKILL.md, Step 2. A page whose `site.json` entry has a `recordObject` is built as that object's record page; `--record-object <Object>` does the same for a page without one.
