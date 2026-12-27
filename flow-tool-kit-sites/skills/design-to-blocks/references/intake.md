# Research and intake

Find out what the project, the org and the web already say before asking the person anything, then ask only what is left, in one message, with what you found filled in so they confirm rather than start from nothing ("I read the Funding page at example.org/grants: four funds, two open. Should the listing show only open funds?").

Write it all into `_site/<slug>/intake.md`. It is the record the design is checked against, and the place the deviations from the design are listed for the person at handoff.

## What the project already knows

| Source | What it gives the design | Written by |
|---|---|---|
| `flow-tool-kit.json` | The Site Blocks design system link; per org the edition (paid or free), the audiences (guest, portal, internal), the platforms and the catalog's path | Flow Tool Kit's ftk-start, through sites-start (format: [../../shared/standards/project-config.md](../../../shared/standards/project-config.md)) |
| `ftk-catalog/<customer>/catalog.json` | Platforms (Outbound Funds, Nonprofit Cloud, NPSP, person accounts), the Form Templates a Form Slot can name | `flow-tool-kit:org-catalog` |
| `_brand/<slug>/brand-kit.json` and its `canvas/` images | Colours with their roles (already at 4.5:1 on white), fonts and their stacks, button corners, logo and photos by what they are for (named as this org names them, from `flow-tool-kit.json`), voice and sample headings | `flow-tool-kit:brand-kit`, or read from the kit's artifact (format: [../../shared/standards/brand-kit.md](../../../shared/standards/brand-kit.md)) |
| `_brand/<slug>/site-copy.md` | The organization's own words, page by page | `flow-tool-kit:brand-kit` |

`start_site.py` reads the first three and writes `site.json`. Anything missing is a question, asked once: run sites-start for the config (it loads Flow Tool Kit's setup), `flow-tool-kit:org-catalog` for the catalog, or ask the edition and audience questions directly and record the answers in `flow-tool-kit.json`. A missing brand kit is not: the first canvas is drawn without it, and `flow-tool-kit:brand-kit` is offered after it as its own step.

## Research

1. **The organization and its pages.** Its site, the pages being replaced (their addresses go in `site.json` pages as `currentUrl`), its programs and the records behind them. A client-rendered page (most LWR sites, most app-like pages) returns only its title to a plain fetch: read it with a headless browser in Claude Code, or the web fetch tool in chat, and save screenshots under `_site/<slug>/research/`.
2. **Three to five comparable organizations' pages, and three or four layouts worth borrowing.** For each: a screenshot and a short style brief (palette, white space, type, block rhythm), each part mapped to a Site Blocks design card ("their stats strip is Stats Bar 07").
3. **A copy deck.** Every claim names its source (the page it came from); every unknown is written `[CONFIRM: ...]`. No invented numbers, quotes or dates.

## The questions

In one message, each with what you found and your recommendation:

- **The plan.** What [plan-the-page.md](plan-the-page.md) leaves open: the pages in order, one page or one for each record, who sees each, and the states of a record.
- **Site type.** LWR or Aura. Read it from the org when one is connected (`DigitalExperienceBundle` LWR, `ExperienceBundle` Aura; Setup, All Sites shows its template), else ask. "Not sure" is an answer: draw LWR.
- **Records.** For each Repeater: the object, the filter (open funds only, this program's sessions), the sort, the card's fields and photo field, and the empty message. For each record page: the object and its photo field. Read the object's fields from the org first ([listings.md](listings.md)), and offer its card as one Form Component every page shares. A Repeater cannot be built without these. For guests, the records must be shared with the guest user (`flow-tool-kit:flow-access-fix`).
- **Forms.** Which Form Template each Form Slot shows, or that one must be designed first (`flow-tool-kit:form-design`), and how it shows when the design does not settle it: inline, a button that opens it, or a pop-up on load ([mapping.md](mapping.md), A form on the page).
- **Brand.** Use the brand kit, or which colours, fonts and photos to change for this site.
- **Photos.** Which the organization will send, and which stay package demo photos until then (listed on the Content to collect artboard).
- **Copy.** Who approves it, and which `[CONFIRM: ...]` items they can answer now.
- **Custom markup.** Anything in the design no block draws: name it, and say it would be an HTML Editor section (static markup, public to the page's audience) or, if it needs behaviour, a custom LWC.

Write each answer into `intake.md` in the person's words, with the date.

## The intake.md shape

```markdown
# <Organization> site: intake

## Pages
| Page | Route | Who sees it | Record object | States | Replaces |

## Records
<per Repeater: object, filter, sort, card fields, photo field, empty message>

## Brand
<kit used, and any change for this site>

## Research
<comparable sites, each with screenshots and the design cards it maps to>

## Copy deck
<each claim with its source; every unknown as [CONFIRM: ...]>

## Answers
<question, answer in the person's words, date>

## Where the build will differ from the design
<filled in during the review; the person sees it with the preview>
```
