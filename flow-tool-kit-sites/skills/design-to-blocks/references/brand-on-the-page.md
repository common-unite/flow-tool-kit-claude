# The organization's brand on the page

SKILL.md, Before drawing and Done when; `sites-start`, The brand kit. What carries the brand, what it reaches, and what to say before a yes.

## The rule

**Someone who asks for their brand gets a page that carries it: colors, fonts, corners and logo.** Never advise leaving the fonts or the logo off, never call them site-wide settings and move on, and never report the page as branded without them. Three of the four can go on one page of an LWR site, so start there: this page only, nothing else on the site changes.

## What can be set where

| Part | LWR, this page only | Aura, this page only | The whole site |
|---|---|---|---|
| Colors | Yes: on each block, and with `--page-brand` | Yes: on each block (`brandColor`, `accentColor`) | LWR: the branding set and head tokens. Aura: the theme |
| Fonts | Yes, with `--page-brand`: a CSS class on this page's Flow Tool Kit components, which sets the heading font and the body font. No block has a font setting of its own | No: fonts come from the site's theme | LWR: head tokens. Aura: the theme, by hand in Builder |
| Corners (cards and buttons) | Yes, with `--page-brand` | No | LWR: head tokens and the branding set. Aura: the theme |
| Logo | Yes: the page's own first section holds it | Yes: the same | The site's header (LWR `site.json` `page.header`; Aura's Company Logo) |

`--page-brand` is build-site-pages' option. The class rule and the font link sit in the site's head markup, which is one file for the site, so say so; no other page uses the class, so no other page changes. The rule reaches the Flow Tool Kit components.

The site's own components on the page (Rich Content, the HTML Editor) keep the site's fonts, and the generator names them. A CSS class on an LWR component is a documented Builder setting (the Style tab); seen working on a published LWR site (colors, corners, heading font). Look at the body text too: a hero's words, figures, card text and card buttons.

## The logo on the page

On LWR `page.logo` draws nothing: it is the Aura Customer Service header's. Put the logo in a section:

```json
{"_design": {"id": "s00-logo", "job": "The organization's logo"},
 "columns": [{"width": "2", "items": [{"kind": "block", "props": {"sectionType": "image", "imageSource": "asset", "imageAsset": "Riverside_Logo",
   "imageAlt": "Riverside Community Fund", "imageFit": "fit", "imageStyle": "clean", "imageCaption": "none", "paddingTop": "xx-small", "paddingBottom": "xx-small"}}]},
  {"width": "10", "items": []}]}
```

- **One page:** the first entry of that page's `sections`.
- **A new site, or a yes to the whole site:** `site.json` `page.header`, drawn on every page.
- **The site's own header already shows this logo:** no second one. Look at the live page first, then record it in `_design.accepted`.

The Image block draws at 16:9 as wide as its column, so a narrow column keeps the logo small; on a phone the column is the full width, so look at the phone board. Use the logo version that reads on the section's background.

## When a part can only change the whole site

An Aura site's fonts and corners, or a person who wants the site's own header changed. It is its own question, never part of another yes, and it says three things:

1. **What changes:** "This changes every page of <site>, not only this one."
2. **The recommendation**, fitted to what was asked. A new site, or a site that should look like the brand: yes. One page on a live site with its own look: no, keep the site's fonts and carry the brand with colors, logo and photos.
3. **What the page looks like without it:** "Without it, this page keeps the site's font, <font>; the colors and logo are still yours."

On an LWR site ask it only when the person wants more than this page.

## Checks still open, before a yes

The canvas's checklist (the Section jobs board) marks each miss **Fix**, and the generator prints every one, with the line "Before asking for a yes, N open check(s)". The person never finds one alone:

1. Fix it in `page.json` and redraw.
2. When it stays (the person's design has no closing band, no hero photo yet), say it in the same message that asks for the yes: one line each, what is missing and what it does to the page.
3. Record the answer in that page's `_design.accepted`, by the check's name: `{"Column widths vary somewhere": "One width kept, Dana's call, 2 March"}`. The board then shows **Accepted** with the words. Never write one the person did not say.

A yes asked with an unmentioned Fix row is not a yes to that row.

## Buttons that open a form, for logged-out visitors

**Known limit (LWR, seen on Flow Tool Kit 5.11):** a button on a hero that opens a Form Template does nothing for a logged-out visitor. Every block but the Record Card draws its buttons the same way, so treat them all as affected. **Publishing does not fix it**, nor does guest access: it is a Flow Tool Kit problem, and only a package release ends it.

- **Say it at the design**, before drawing one, or with the canvas, never after the person finds it: "On this site the hero's Sign up button would do nothing for visitors who aren't signed in, a known Flow Tool Kit problem. I've put the button on a card, where it works."
- **Use a Record Card's button**, which opens the form for guests on the same page: a card on a Repeater, or one card pinned to a record. Or put the form on the page itself (a Form Slot, `displayType: component`). No block has an anchor setting, so never promise a button that jumps to a section of the same page.
- **A Form Slot shown as a button** (`displayType: button`) opens the form for logged-out visitors too (seen on a published LWR site). It does not look like the brand: a default blue button on a white strip, whatever `backgroundColor` says. Offer it only with that said.

The generator marks such a button Fix on a guest page, and build-site-pages prints it as a Deviation.
