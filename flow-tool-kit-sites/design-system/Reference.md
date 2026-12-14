# FlowToolKit Site Blocks: reference

The detail `README.md` leaves out, so that page stays short. Nothing here changes a rule there.

## What you are looking at

Unlike the Forms design system, which redraws each field, the blocks here are not redrawn. The bundle compiles the package's `siteDesignBlock` component from the package's own source with the LWC compiler, with small stand-ins for the Salesforce base components (`lightning-layout`, `lightning-formatted-rich-text`, `lightning-icon`, `lightning-button`) and nothing reaching an org. A block's markup, CSS and every option are therefore the site's own. The side-by-side check holds this to account: every design on the Testing Aura design library page is drawn here and on the live site, and compared pixel by pixel.

Aura is the base and LWR the second site type. Each has its own pinned stylesheet: `bundle.css` is what an Aura site loads (SLDS, the theme tokens and the Flexible Layout section rules from Testing Aura, the Customer Service theme and standard components from Testing CS); `bundle-lwr.css` is what a Build Your Own (LWR) site loads (SLDS, the `--dxp` styling hooks and the platform's own styles, from Testing LWR). The theme layouts, the standard components and the column layouts are checked side by side against the three sites the same way, at desktop and phone width.

## From design to site

A page designed here is built by the Flow Tool Kit plugin, nothing translated: the design-to-blocks skill reads the design back into `page.json` (sections, columns, every block's JSON, standard components, tabs, Form Slots, the Page's theme and navigation), and the build-site-pages skill writes the page's view and route for an Aura or an LWR site plus one block file per block, deploys the page on its own or with the whole site (theme layout, branding, navigation menu), publishes the site and checks the live page against the design. A Form Slot becomes the real Form Template once that form is built from the Forms design system. A Repeater must carry its `object` and `card` (with `filter`, `sortField` and `emptyMessage` as the page needs): The build refuses a page whose Repeater has only sample records, naming the section.

The generator's other inputs, for an LWR site:

| Option | What it does |
|---|---|
| `--record-object <Object>` | Builds the page as that object's record page: the detail route and view, plus the list and related-list routes Experience Builder deploys with it (a missing one gets a one-block stub page; an existing one is kept). Every record-bound component reads `{!Route.recordId}`. Route types follow Builder: a standard object's key prefix (`detail-001` for Account), a custom object's API name (`detail-FlowToolKit__Form_Template__c`). The key comes from the object's route in the bundle, then the standard objects (Account, Asset, Contact, Opportunity, Case), then `--record-prefix`, then a custom object's API name. A page title another page already uses is refused. |
| `--blocks <dir>` | Also writes the page as a block folder: `NN-type.json` per item, numbered by section (`04a` and `04b` share section 4), and `_sections.json` with each section's widths and settings. The folder is an output; given back as the design (`design_to_site.py <dir> ...`) it rebuilds the same view. |
| `--entire-site --site-config site.json` | Writes the design's Page theme as `--ftk-site-*` head tokens (`brand`, `accent`, `font`, `headingFont`; `text` goes to the branding set), plus the site config's `title`, `branding` values, extra `headTokens` and `authenticationType`. Works on any theme layout; on one that is not Build Your Own's, the header and footer are left as they are and listed as a deviation. |
| `--palette palette.json` | Named colours: any `"$name"` value in the design or the site config becomes the colour. |

build-site-pages also takes `--brand-kit brand-kit.json` (colors, fonts and button corners from a saved brand kit) and `--footer-support c:<component>`, and prints the `sf project deploy start` command for the page's folders and the `site_publish.py` command (one of the plugin's shared `sf` helpers) that publishes the site.

## Built from

The Flow Tool Kit package's own site components and block option lists, and the Aura and LWR stylesheets of a working test site.
