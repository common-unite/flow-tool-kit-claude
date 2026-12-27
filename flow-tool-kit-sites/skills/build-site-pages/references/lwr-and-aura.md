# LWR and Aura sites

The same blocks render on both; the page around them differs. The generator reads the site type from the retrieved folder and converts a design drawn for the other type.

| Concern | LWR | Aura |
|---|---|---|
| Metadata | `DigitalExperienceBundle`: `sfdc_cms__*` folders, each with `content.json` and `_meta.json` | `ExperienceBundle`: `views/*.json`, `routes/*.json`, `themes/*.json` |
| Deploy unit | One page alone (its view and route folders), or the whole site | One page template alone, or the whole site |
| Component in the page JSON | `definition` and `attributes` | `componentName` and `componentAttributes` |
| Page record binding | `{!Route.recordId}` | `{!recordId}` |
| Section | `community_layout:section` | `forceCommunity:section` |
| Brand | Branding set values, read by blocks as `--dxp-g-*` | Theme, read as `--lwc-*` |
| Page width | Each section's own width | The theme's **Set max page width**: 1200, or the Page's `maxWidth`, written only by `--entire-site`. Any other run keeps the site's own width and, when the design was drawn at another, says both under Settle before the yes. Block backgrounds bleed to the window's edges; Builder's canvas shows the page boxed |
| Custom CSS and tokens | Head markup: one `<style>` | Theme `customCss` |
| Head markup | Editable, holds the `<title>`. A `data-` attribute on a `<link>` is refused, so the font link is marked with a comment. A page with a Visibility rule adds one `<style>` line, or a hidden block pulls the next one up 24 px (a package fault); the rest stays as pulled, and the run lists the line before the yes | Not exposed |
| Flow Tool Kit support | FlowToolKit LWR Support in the Theme Footer, required | Not needed |
| Your own components a form loads by name | A support component that imports them, in the Theme Footer | Not needed |
| Record pages | The object's detail, list and related-list pages together; one page for each object, no variations | The object's page and its variations; Form Template Detail and Form Submission Detail page variations for Flow Tool Kit records |
| Publish | Serves the code and pages of the last publish; publish after every change and upgrade | Changes show without the freeze, but a publish still makes them public |
| Guest access | The site's public access (`authenticationType` in `sfdc_cms__site`), plus profile, field access and a guest sharing rule | The site's public access (`isAvailableToGuests` in `config/<site>.json`), plus profile, field access and a guest sharing rule |

## Why LWR needs the support components

An LWR site is compiled when it is published. Since Winter '27 the publisher includes only components a page reaches by a static reference. Flow Tool Kit renders forms, modals, repeaters and custom section components by name, so the publisher cannot see them. FlowToolKit LWR Support imports the package's own; a support component of yours imports yours (`flow-tool-kit:build-custom-lwc` ships one). Each renders nothing and sits in an empty column of the Theme Footer, which is on every page. Publish after changing either.

## After a Flow Tool Kit upgrade

An upgraded package is not on an LWR site until the site is published again. When a form looks blank after one, check in this order: the last publish date against the upgrade date, LWR Support in the theme layout, the page itself. Read code last.

## The Builder canvas

- Builder's canvas and preview render the draft, signed in: never proof of what a visitor sees.
- A block with an entrance animation is invisible until it scrolls into view, and may never appear in the canvas.
- A "Something went wrong" dialog (LWR3008) for a design component can appear once on the first canvas load after a deploy. Refresh and carry on. If it stays, or appears on the published page, LWR Support is missing or the site was not published after the change.
- To open Builder for a site from the CLI: `sf org open --target-org <org-alias> --url-only --path "/sfsites/picasso/core/config/commeditor.jsp?siteId=<Site Id>"` (the link it prints signs in: pass it to the browser, never repeat it in a reply or a file), where the Site Id is the 15-character `0DM` Id from `SELECT Id FROM Site WHERE Name = '<Site1>'` (the Network Id, `0DB`, is refused).

## Conflicts detected

SKILL.md, Step 4, item 3. In an org with source tracking (a scratch org), a deploy can stop on "conflicts detected" when the org's copy changed since the pull. Pull again and compare: when only `_meta.json` files differ (a newer API version adds a `contentKey`), take the new `_meta.json` files and deploy with `--ignore-conflicts`; when content differs, merge it first.

## What a deploy sends

SKILL.md, Step 4. On LWR a page deploys on its own: its view and route folders change only that page, and pages your folder lacks stay in the org. Never deploy an incomplete whole-site folder (`DigitalExperienceBundle:site/<Site1>` or the site folder as a source dir): that sends every file, so every file must be there. An Aura site's bundle always goes whole (next section). The navigation menu deploys after the pages it links to.

## An Aura page

An Aura site deploys only as its whole bundle, over every page, the theme and later changes in Builder, and **a page the folder lacks is deleted from the site**, with no error. So the generator writes the page as a **page template** (`flexipages/<Site>_<page>.flexipage-meta.xml`), which deploys alone and changes nothing on the site. The person then makes the page in Experience Builder:

1. **Page or variation.** A page of its own: New Page, the template, the address the run printed. A record page: Object Pages, the object, a page variation from the template. Home: a page variation.
2. **Page Access** to Requires Login when the run says so. A record page has none: on a public site anyone opens it, and only the record's sharing keeps its details from a visitor. Set a variation as the default when it is for everyone.
3. **Publish.**

- **The page is a copy.** A later change to the template does not reach it: deploy the template again and make the page from it again, or change the page in Builder.
- **A template carries no brand:** the theme's fonts, colors and corners apply, and its Home layout may add its own banner. **Override the default theme layout for this page** in the page's properties takes another layout.
- The navigation menu shows about four items before More.

`--whole-site-yes` writes the page into the bundle instead, so nobody makes a page by hand: with `--record-object` it is the object's own record page, with the list and related list pages a deploy needs beside it. Say first, in these words, what it overwrites (the run prints them), pull again right before the deploy, and use it only on a new site or on the person's yes.

## The org's API version and the public address

SKILL.md, Steps 1 and 6. First set `sourceApiVersion` in `sfdx-project.json` to the org's API version: a site pulled at an older version can carry properties that version's deploy refuses. `sf org display --target-org <org-alias>` shows the org's API version. The publish helper prints the site's public address, `https://<domain>/<prefix>`.

## Creating a site

SKILL.md, Before you start. Experience Builder sites are created in Setup or with `sf community create --name "<Site name>" --template-name "Build Your Own (LWR)" --url-path-prefix <prefix> --target-org <org-alias>`.
