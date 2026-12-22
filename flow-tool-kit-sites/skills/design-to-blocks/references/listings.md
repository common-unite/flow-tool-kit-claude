# A listing's Repeater: names from the org, and one shared card

In the package one wrong filter field, operator or value stops the **whole** Repeater on the live page, and an unknown card field is left blank. The canvas draws sample records, so it cannot show either. Both generators check every Repeater instead, and stop on what the live page would refuse.

## Read the names, never write them from memory

Before writing a Repeater, read its object:

```bash
python3 ../../shared/lib/repeaterquery.py read --site _site/<slug> --target-org <alias> --object Funding_Opportunity__c
```

It only reads. It prints every field (API name, label, type) and keeps them in `_site/<slug>/objects.json`. Copy each API name exactly, prefix included: a packaged field is `FlowToolKit__Deadline__c`, never `Deadline__c`. Run it again without `--object` once the pages are written: it follows the parents a card shows (`{{Program__r.Name}}`).

In chat, read the object through the Salesforce connector (its describe, its UI API object info or Builder Request's `objectSchema`), save the answer to a file and run `repeaterquery.py add --site _site/<slug> --object <Object> --answer <file>`.

**No org connected:** draw the page and ask. Content to collect lists every object and field name still to confirm, and build-site-pages does not build the page until they are read.

## What a filter can hold

- **Fields** on the Repeater's own object, never a parent path. Long and rich text fields cannot be filtered on.
- **Operators** by field type:

| Field | Operators |
|---|---|
| Checkbox | `isTrue`, `isFalse`, `eq`, `ne` |
| Picklist, lookup, Id | `eq`, `ne`, `in`, `nin`, `BLANK`, `NOTBLANK` |
| Multi-select picklist | `eq`, `ne`, `BLANK`, `NOTBLANK` |
| Text, email, phone, link | `eq`, `ne`, `like`, `in`, `nin`, `CONTAINS`, `DOESNOTCONTAIN`, `BLANK`, `NOTBLANK` |
| Number, currency, date, date and time | `eq`, `ne`, `lt`, `gt`, `lte`, `gte`, `BLANK`, `NOTBLANK` |

- **Values** as plain text, a list for `in` and `nin`, or `{!recordId}` for the page's record.
- **Today and Now, never a SOQL date literal.** On a Date or Date/Time field Flow Tool Kit 5.11 takes `TODAY()` and `NOW()`, with a day offset (`TODAY(+30)`, `NOW(-7)`) or an hour offset (`NOW(+3h)`), and works each out on the live page: open records are `EndDate` `gte` `NOW()`. A Date/Time field never takes Now with `eq` (Now is an exact moment). `THIS_MONTH`, `LAST_N_DAYS:30` and the other SOQL literals are refused; write them with an offset instead.

## One card for an object's records

A record card is a design people change later, so it is made once, as a Form Component, and every Repeater that lists those records shows it. Put each card design in `site.json`:

```json
"recordCards": {"funding-opportunity": {"label": "Funding Opportunity Card", "object": "Funding_Opportunity__c", "cardType": "mediaTop",
  "card": {"title": "{{Name}}", "subtitle": "{{Award_Range__c}}", "buttons": [{"label": "View fund", "url": "/{{Id}}", "style": "link"}]}}}
```

The button opens the record with `/{{Id}}`, the card's own **This record** choice, right on every site. That is the default for every card link and button. A custom address is only for an external page, or to pre-fill URL parameters (`/apply?fundId={{Id}}`); a fixed path to the record is refused.

Name the card on the Repeater: `{"kind": "repeater", "recordCard": "funding-opportunity", "columns": 3, "filter": ...}`, with no `card`, `cardType` or `object` of its own. Two designs for one object (open funds with photos, past ones as a strip) are two entries.

At hand-off, say which cards will become Form Components and what that gives: one change reaches every page. build-site-pages creates each one after its own yes. If the person says no, set `"inline": true` on the entry and each page keeps its own copy.
