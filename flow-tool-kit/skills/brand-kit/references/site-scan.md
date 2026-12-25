# Reading the website in Claude Code

The three commands of step 1 are the whole default read. `site_crawl.py` stops at 5 pages; `--all` reads every page the home page links to, only when the person asks for the whole site. The review lists what `site_styles.py` left out as a platform's or theme's own colors.

- **A page that failed** is listed with its reason: say so.
- **Every color offered comes from the site, the logo or the person.** One taken from anywhere else is said.
- **The site cannot be reached** (exit code 3): the run prints what to do. Read the pages with a web fetch tool, or ask the person for the logo file and the brand color and build the kit from those.

## The rendered page: optional, asked first

A site built mostly in a page builder's inline settings can hide its real brand from the stylesheets. Ask: "Exact colors and fonts from the rendered page? It needs a headless browser in Claude Code, or a browser tool you allow. A. No, the page source is enough (recommended) B. Yes, render the page". Only on a yes, for the home page and then the program page:

- **Headless:** `node scripts/render_scan.cjs <page address> _brand/<slug>/render-home.json`. It needs Playwright with Chromium once: `npx -y playwright@1.47.2 install chromium-headless-shell`. It reads, and never clicks or submits.
- **A browser tool the person allows:** paste `scripts/site-scan.js` into its JavaScript runner wrapped in `await`, and read the results in parts (`__scanPart('colors')`), since some tools hide long output. Open each page in the tab itself: loading one in a hidden frame can lose the tab.

Pass each result to `make_picker.py` with `--rendered`: what a visitor sees then wins over the stylesheets.
