# Build Site Pages: what the generator writes, and why

Step 2. What `design_to_site.py` writes into the site bundle, and why.

- **The page's view and route.** Each section becomes an LWR section with its column widths, each item its component: a design block (`FlowToolKit:siteDesignBlock`), a divider, rich text, an HTML Editor, tabs, a form, a repeater. The page `home` fills the site's own Home page.
- **Record pages** get the object's detail, list and related-list routes together, because Builder deploys an object page only as that set. Every record-bound component reads `{!Route.recordId}`. [references/listings-and-record-pages.md](listings-and-record-pages.md).
- **On an Aura site, a page template** instead, one file (SKILL.md, Step 2).
- **Requires Login** on the route of a page no guest sees, home on LWR excepted.
- **The Theme Footer** holds FlowToolKit LWR Support once (and a Section to hold it, on a new site whose footer has none).
- **The brand.** The branding set's accent (and its darker shades) is the brand color the blocks read; the `--ftk-site-*` tokens go in one `<style>` in the head, the web font in one `<link>`; both are replaced on every run, never stacked.

  With `--page-brand` instead, the page's Flow Tool Kit components get the CSS class `ftk-brand-<page>`, and the head markup one `<style>` for that class and the font link: no other page changes, though the head markup is a site-wide file, so pull and compare it first. After the publish, check on the live page that the fonts show: a site whose components ignore the class needs the `--entire-site` run.

## What it refuses and prints

SKILL.md, Step 2.

**It refuses,** naming the section, a Repeater without its object and card, one naming a field, operator or value the org would not take, one whose shared card is not in the org yet and a section whose columns are not one to four adding to 12.

**It prints:**

- the files it wrote;
- how many Flow Tool Kit components the page should show (Step 7 checks that number);
- the page's access, and for a guest page what the visitor still lacks;
- "Settle before the yes": a page the site has already, whose content is replaced, and what the live page will not do as designed (a button that jumps nowhere);
- the **Done** list: one line for each record state and each person, at desktop 1440 px and phone 390 px, beside its artboard;
- the images it names (the organization's own must be public Asset Files in the org);
- the deploy and publish commands, and the lines every report carries (Step 8);
- each **Deviation**: something the site cannot take as drawn, including a record page or repeater the free edition will not show. Every deviation goes in the report.

## The lines every report carries

SKILL.md, Step 8. The generator prints them under "Say in the report and in every follow-up list". On an LWR site they are:

1. The FlowToolKit LWR Support status. In the Theme Footer; or, for a page with no form yet, not added yet, and it goes in the Theme Footer, followed by a publish, as soon as a form is added.
2. "Using an LWR site? Publish it again after every Flow Tool Kit upgrade so it picks up the latest package code from the LWR cache."
3. Only when a Record Card shows figures that count up (`showFigures` and `figuresCountUp`, a figure with a value, and a card type with a figures row): the figures start at 0, and counting is Flow Tool Kit's own, not something page.json can repair. They have been seen staying at 0 in desktop Chrome, cause not known. The line says how to look, that `figuresCountUp` false shows the numbers without counting, and where to set it: `page.json`, or a shared card's entry in `site.json` and its Form Component.
