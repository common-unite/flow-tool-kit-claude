# FlowToolKit Site Blocks

The visual reference for designing whole Experience Cloud sites built with FlowToolKit. Implementation partners lay out a client's pages here, then hand the design to Claude Code, which builds them in the site with the real package. Every block here is the package's own component, so a design converts to block files with nothing to translate.

It extends the **FlowToolKit Forms** design system (__FTK_FORMS_DESIGN_SYSTEM_URL__). A page's forms and FlowToolKit components are designed there; here a `FormSlot` draws the real form where it sits in a column, with the Forms system's own bundle, built in from the same repository.

## Aura and LWR

Design every page once. The cards draw it as an Aura page and have no site-type switch; `/design-to-blocks` draws its review as the site's own type, with that type's stylesheet. The conversion scripts (`/design-to-blocks`, `/build-site-pages`, `tools/design_to_site.py`) place the same design on an Aura or an LWR site. `Page`'s `site` prop can still draw a page as LWR when a design must show LWR-only markup. Blocks are the same component with the same JSON on both. What differs is the page around them: LWR sections and columns instead of Flexible Layout, the Build Your Own (LWR) theme layout, the LWR names of the standard components, and theme hooks from the branding set. Each card's README ends with an **On LWR** section saying where that component differs.

## How a site page is drawn

| Layer | What it is | What a design can change |
| --- | --- | --- |
| SLDS | Grid, spacing, type, the reset | Nothing. |
| Theme layout | Aura: the Build Your Own or Customer Service theme, Flexible Layout Sections and their columns. LWR: the Build Your Own (LWR) layout and LWR sections | The Theme panel or branding set (brand, accent, fonts) and each Section's columns. |
| Blocks | Form (Design Block), one per part of the page | The block's JSON: its type, content and every Property Editor setting. |
| Forms | Form Templates and FlowToolKit components in a column | Designed in the Forms design system. |

Colors come in three layers: the site's branding (the `site-brand`, `site-accent`, `site-text` tokens, or `Page`'s `theme`), the `--ftk-site-*` tokens a site sets in its head, and a block's own colors. Leave a block's colors empty and it follows the site.

## Designing a page

**Read `Choosing blocks` first.** It is the design decision guide: the page pattern for what the page is for, the block for each section's job, the design that fits what the client can actually supply, and the background, motion and surface rhythm across the page, with a checklist a page must pass before handoff.

**Then start from the examples.** The demo sites' designs are here as cards, drawn by the package's own blocks on a test site:
- **Designs (134, inside the block cards):** each block card (Hero, Cards, Stats Bar, Record Card and the rest) shows every design the package offers for that block, hover one for its name (Hero 01 to Hero 29, Cards 01 to Cards 16), then the block in 1 of 2, 1 of 3, 1 of 4 and 8 and 4 columns and at phone width. The block's README has a Designs section: when to use each design, why it works, the content it needs, its settings and its JSON.
- `Features*` (22): one setting's whole range across real designs: card surfaces, background gradients and textures, image styles, button styles, borders, width modes, icon styles, column ratios, dark backgrounds, stats options, motion, background photos.
- `Page*` (14): whole demo pages (funding, program, volunteer, image blocks, record cards, marketing) with their sections and column widths: the starting shape for a page of that kind.

A page made only of default variants is not finished. Every page should use the range: a photo hero with motion (`backgroundEffect: "kenburns"`, an `entrance` on the opening block only), a `parallax` photo band behind a section the page already needs, attached stats (`attachToPrevious`), mixed column widths (7/5, 8/4), deep colour fields alternating with white and a light tint, record cards for anything that is a record, and the packaged photos and bears.

**Do**
- Build a page as `Page` > `Section` > `Column` > blocks, the way Experience Builder stacks it.
- Use columns wherever content sits side by side: copy beside a form, facts beside an application, cards three across. Columns add up to 12, one to four of them.
- Pick blocks by what the content is: a Heading titles a section, Text holds long copy from the record, a Hero opens the page, Facts and Stats Bar give figures, Steps explain a process, Cards and Pricing compare, a Callout asks for one thing.
- Set props with the block's own keys and only the package's values. The props check fails on anything else.
- Use the packaged photos in `assets/Backgrounds`, `assets/People` and `assets/Bears` by their Asset File names (`backgroundImageAsset: "FlowToolKit__Background_Forest_Sunbeams"`).
- Put forms in a `FormSlot` and design them in the Forms design system. Show the form inline when the page is for it, as a `button` for a secondary action (Ask a question), and as a pop-up on load (`modal`) only for a must-see notice or gate (the FormSlot card).
- Use the standard components where a client's site already does: Tabs for a record's detail, Rich Content for a page's own copy, the HTML Editor only for an embed or one-off markup.

**Don't**
- Don't add classes or styles to a block, or wrap one in your own markup. A look a block can't give is a design question to raise.
- Don't use the soft-retired CTA type; a Hero without media opens a page, and a Callout asks for an action.
- Don't borrow a Callout, a Hero or a Divider for a plain section title; that is the Heading's job.
- Don't use em dashes in copy.

## Components

| Group | Components |
| --- | --- |
| Page layout | `Page`, `ThemeLayout` (the Customer Service layout), `Section`, `Column`, `Divider`, `FormSlot`, `Repeater` |
| Package components | `DynamicComponent` (Form (Dynamic Component)), `RecordForm` (Form (Component), `lightningRecordForm`), `Illustration`: page.json `component` items |
| Standard components | `Tabs`, `RichContent` (Rich Content Editor), `HtmlEditor`, `Search`, `LanguageSelector` |
| Examples | `ExampleListingPage`, `ExampleParentRecordPage`, `ExampleChildRecordPage`: the three page shapes a client site is built from |

| Features | `FeaturesMotion`, `FeaturesBackgroundPhotos`, `FeaturesEveryImageStyle` and the rest: one setting's whole range |
| Page examples | `PageVolunteer`, `PageFundingExamples` and the rest: whole demo pages |
| Blocks | Every design in each block's card, with column widths and phone width: `Heading`, `Text`, `Hero`, `StatsBar`, `Facts`, `Timeline`, `Quote`, `ActionCard`, `Carousel`, `Image`, `Gallery`, `Cards`, `Steps`, `Pricing`, `Callout`, `Table`, `Pills`, `RecordCard`, and `Block` for any type plus the shared settings |
| Shared parts | `SectionHeader`, `Buttons`, `Badges`, `Footnote`, `Icon` |

## Files

Everything else is found from here. Paths are from this folder.

| Path | What it holds |
| --- | --- |
| `Choosing-blocks.md` | The design decision guide: the page pattern, the block for each section's job, the design that fits the content, and the checklist a page passes before handoff. Read it before designing a page. |
| `Reference.md` | What this page leaves out: how the blocks are compiled from the package, and how a design becomes a site page, with the generator's options. Read it before a build. |
| `tokens.json` | The site's colors, text styles, spacing and radius by name, each with when to use it and what sets it. |
| `tokens.css` | The same values as a stylesheet. It also loads the DM Sans font from the fonts folder. |
| `components/<Component>/README.md` | One card per block or component in the table above: its props, its numbered designs, column limits and phone behavior. `preview.html` beside it draws them. The Hero and Cards cards keep each design in its own `design-NN.md`. |
| `components/index.d.ts` | Every block's props as types. |
| `components/bundle.js` | The blocks themselves. |
| `components/bundle.css`, `components/bundle-lwr.css` | The stylesheet an Aura site loads, and the one a Build Your Own (LWR) site loads. |
| `components/lib/` | The libraries the bundle needs: React, ReactDOM, the SLDS icons and the illustrations. |
| `assets/Backgrounds/`, `assets/People/`, `assets/Bears/`, `assets/Logos/` | The photos, mascots and FlowToolKit logos the package ships, each file named by its Content Asset name. Each folder's `README.md` lists them. |
| `assets/resources/` | The volunteer art the demo pages use. |
| `design-system.json` | The index of this design system: its title, namespace and libraries. |
