# Reading the website

How the brand kit reads an organization's site, where each item lands in a Flow Tool Kit form, and the checks. The scan informs the design; it is not a pixel copy of the site.

## What to collect, and where it goes

| Item | Where to look | Where it goes |
|---|---|---|
| Logo | The image in the header's home link, `og:image`, an SVG in the header, files whose name or alt text says logo and names the organization | Default Logo in the org's Form Style defaults: the banner of every template without its own logo. Keep the original file, and an SVG where one exists |
| Alternate logo | A white or one-color version, often in the footer | Dark or brand-colored backgrounds: a site footer, an email's brand bar |
| Brand color | Button backgrounds, links, the browser theme color, CSS variables named brand or primary | Form Style brand color (buttons, links, selected choices, the banner fill), at least 4.5:1 on white |
| Heading color, accent, background tint | Heading text, a second saturated color, light section backgrounds | Section titles, dividers and highlights, the area around emails |
| Fonts | Body and heading `font-family`, web font links, `@font-face` | Form Style body and heading fonts, with a fallback stack. A paid font the org cannot license for web use: pick a close Google Font and say which |
| Shape | Button and input corners, filled or outlined buttons, heading weight | Form Style corner radius, button corners, heading weight |
| Banner and tile | Wide photos on the program page first, then the home page hero | The template's banner image (wide, 1000px or more) and gallery tile (landscape, 400px or more) |
| Photos | Every page, tagged with its page | Public Asset Files for intros, confirmations and site pages. Never a photo of an identifiable person without the organization's permission |
| Tone of voice | The program page's headings and calls to action, the site's button labels | The kit's voice, then the wording of titles, help text and confirmation messages |

## Without a browser (the default)

`site_crawl.py` reads the home page and up to 4 key pages its links name (about, donate or give, programs or what we do, contact; the `--program` page takes the programs place), 5 pages at most; `--all`, only when the person asks for the whole site, reads every page the home page links to. It fetches pages with plain HTTP, politely: one request every `--delay` seconds (0.3 by default), four at a time, and a 429 or 503 waits for `Retry-After` and slows the rest of the crawl. It follows the start page's redirect first and treats `www` and the bare host as one site. It reads lazy-loaded images (`data-*` attributes, `<noscript>` copies, gallery links, image addresses in page scripts and JSON, a lazy loader's placeholder SVG that names the real file), takes the largest `srcset` entry, and counts one media file served at many sizes once.

It also keeps the home and program pages' stylesheet links and inline `<style>` blocks, which `site_styles.py` reads:

- every color with where it is used, scored by how much that place says "brand" (a button background counts far more than a border);
- a stock theme's own stylesheet (Divi, Astra, a default WordPress theme) kept behind the site's own CSS (inline, customizer, child theme), and its stock color, such as Divi's `#2ea3f2`, left out unless the site's own CSS uses it;
- a platform's untouched preset palette left out: block editor color presets at their default values, a page builder's starting kit colors, a CSS framework's default variables. A site that changed them keeps its own values. What was left out is listed in the review;
- grays, near black and near white kept apart as neutrals, offered for the heading and background picks;
- fonts by role, web font families, one Google Fonts link with every family the site loads from there, icon fonts left out; corner radius of buttons and of inputs and cards; heading weight; filled or outlined buttons.

Stylesheets give the colors a site declares. A site built mostly in a page builder's inline settings can hide its real brand from them; then offer the rendered-page scan.

## The rendered page (optional, ask first)

Ask: "Exact colors and fonts from the rendered page? It needs a headless browser in Claude Code, or a browser tool you allow. A. No, the page source is enough (recommended) B. Yes, render the page" Only on a yes:

- **Claude Code**: `node scripts/render_scan.cjs <page address> _brand/<slug>/render-home.json`, once for the home page and once for the program page. It needs Playwright with Chromium once: `npx -y playwright@1.47.2 install chromium-headless-shell`. It loads the page, scrolls so lazy styles load, and reads computed colors (with where they are used), fonts, the button style and the main colors inside the logo. It never clicks or submits anything.
- **A browser tool the person allows**: paste `scripts/site-scan.js` into its JavaScript runner wrapped in `await`, on the home page and then the program page. Read the results in parts (`__scanPart('colors')`), since some tools hide long output. Do not load other pages in hidden frames from the runner: the tool can lose the tab.

Pass each result to `make_picker.py` with `--rendered`. It counts only what a visitor sees, and the picker's guesses start from it: the fill and corners most buttons have, the color, font and weight most headings have (never white ones on a photo), the text font. They win over the stylesheets, and a theme's stock color seen only on links is offered, not guessed: with no other color, the brand color is left for the person to pick, and the run's line to say asks for it.

## In chat

### Claude in Chrome first

**Before a site scan in chat, check that Claude in Chrome is on in this chat** (its browser tools are listed). Chrome reads the site as a visitor sees it: every page, its real colors and fonts, and pictures the chat's code cannot download.

- **Not on: stop and say so**, before reading anything, in one short reply that ends the turn: "To read your website I need Claude in Chrome. Install the Claude in Chrome extension, turn it on for this chat, and allow www.example.org in it so it can open every page without asking. Also ask an Owner to add example.org to the domains Claude is allowed to reach (Organization settings, Capabilities), so I can download your logo and photos. Tell me when Chrome is on." Name the organization's own site; both places are in [../../shared/standards/asking.md](../../../shared/standards/asking.md), Websites Claude may reach. Offer the fallbacks below as the second choice in the same reply: the allowed domains alone, or uploading the logo and a photo.
- **One working tab.** Open the site in one new tab, read every page in it, one after another, and close that tab when the scan is done (also when it stops early). Never leave tabs behind, and never use the person's own tabs.
- **A few key pages, 5 at most.** The home page first, then up to 4 key pages its main menu and footer link to (`links` and `footerLinks` in the scan): about, donate or give, programs or what we do, contact; the whole site only when the person asks. **Pages about the form being built come first**: the program's own page and any page the form serves. Their pictures lead the picker (mark them `"program": true`) and their words are the examples for tone and copy. Say in one line which pages were read: "I read 5 pages: Home, Volunteer, About, Donate, Contact"
- **On each page**: paste `scripts/site-scan.js` into the tab's JavaScript runner, wrapped in `await`, and read the results in parts (`__scanPart('images')`, `__scanPart('colors')`). Note each page's title, headings, button labels and readable text, then write `site-crawl.json` in the crawler's shape (below), and save the home page's and the program page's scan as `render-home.json` and `render-program.json` for `make_picker.py --rendered`.
- **Pictures from the page as Chrome shows it.** For each image the picker offers, run `await __thumb(<its number in __scan.images>)` on the page that has it: it returns the image's address and a small thumbnail as a data URL. Collect them in `_brand/<slug>/captured.json` (`{"<address>": "<data URL>"}`) and run `make_picker.py ... --chat --captured captured.json`. An image `__thumb` cannot read (another site that refuses it) is said by the run, by number and name: take it from another page, or leave it out and say so. The picker then holds every picture inside itself, with no outside address.

### Without Chrome (the fallbacks)

A chat sandbox often cannot reach outside websites. `site_crawl.py` and `site_styles.py` then stop with exit code 3, and `brand_assets.py` cannot download a picture; each prints the steps below with the site's own domain.

**Recommend allowing that one site**, in the same reply: an Owner opens Organization settings > Capabilities, under Code execution and file creation sets Allow network egress to Package managers and specific domains, adds the site as both `example.org` and `*.example.org`, saves, and starts a new chat (a running chat keeps its old access). Only an Owner can change it, and All domains is not needed. Meanwhile the kit goes on from the page reader and the person's files. Read the site with the **web fetch** tool instead:

1. Fetch the home page and the program page, then the pages their navigation links to. From what comes back, note each page's title, headings, button labels and readable text, and every image address with its alt text.
2. When a stylesheet address is visible (a `<link rel="stylesheet">`, or the theme's `style.css`), fetch it, save the text to a file in the sandbox, and run `python3 scripts/site_styles.py --css <file> --out _brand/<slug>/site-styles.json`. Pass any Google Fonts link with `--google-fonts`.
3. Write `site-crawl.json` by hand in the crawler's shape, so the rest of the steps run unchanged. The keys the later steps read:

```json
{
 "start": "https://www.example.org/", "organization": "Riverside Community Garden", "programPage": "https://www.example.org/volunteer/",
 "crawledOn": "2026-01-15",
 "pages": {"/": {"title": "Home", "headings": ["Growing food together"], "buttons": ["Volunteer with us"],
                 "copy": [{"tag": "p", "text": "Riverside Community Garden turns empty lots into shared gardens."}]}},
 "images": [{"url": "https://www.example.org/media/logo.png", "label": "Riverside Community Garden logo", "group": "logo",
             "fit": "logo", "size": "", "pages": ["/"], "page": "/", "program": false, "people": false}]
}
```

4. **The reader gives text only** (no stylesheet, no picture file: chat's code execution reaches package managers only, by default). Start from what the reader gave (logo and photo addresses, tone, words) and ask, in one multiple-choice question, for exactly what is missing: the logo file, one wide photo, the brand colors (hex) and fonts, or a page of their brand guidelines. **A guessed color is never shown as the brand's.**

Groups: `logo`, `favicon`, `banners`, `site photos`, `people`, `partner logos`, `icons and badges`, `documents`, `shop and catalog`. Fit: `banner`, `banner (small)`, `wide block`, `tile`, `square`, `portrait`, `small`, `unknown size`, or the group for logos and icons.

Thumbnails need the image files: from Chrome (`--captured`, above), from a site the sandbox may reach, or from files the person uploads. Never hand over a picker whose pictures come from outside addresses, and never tell the person to download the page and open it: with `--chat` a picture without a thumbnail shows its name only, and the run lists each one. For the images picked, the files come the same way, or from the person's uploads: `brand_assets.py --file role=path`.

## Done when

- The home page and the key pages were read (about, donate, programs, contact, 5 at most; every linked page with `--all`; in Chrome the form's own pages first, said in one line), or each one that failed is listed with its reason.
- In Chrome: one working tab, closed when the scan ended.
- Every color offered traces back to a place on the site, the logo, or a person's choice; nothing is added without saying so.
- The brand and heading colors reach 4.5:1 against white.
- A form drawn with the kit and the site, side by side, look like the same organization.
- Site unreachable even with web fetch: say so, ask the person for the logo file and the brand color, and build the kit from those.
