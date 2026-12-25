# Reading the website in chat

## Claude in Chrome first

**The person already said to read it without Chrome:** go to Without Chrome, below, with no question.

**Before a site scan in chat, check that Claude in Chrome is on in this chat** (its browser tools are listed). Chrome sees each page as a visitor does, and gives pictures the chat's own code cannot download.

**Not on: stop and say so**, before reading anything, in one short reply that ends the turn, naming the organization's own site:

> To read your website I need Claude in Chrome. Install the Claude in Chrome extension, turn it on for this chat, and allow www.example.org in it so it can open every page without asking. Also ask an Owner to add example.org to the domains Claude is allowed to reach (Organization settings, Capabilities), so I can download your logo and photos. Tell me when Chrome is on.

Offer the way without Chrome (below) as the second choice in the same reply: the allowed domains alone, or uploading the logo and a photo.

**On:**

1. **Use one new working tab** for every page, and close it when the scan ends or stops early. The person's own tabs stay as they are.
2. **Read 5 pages at most:** the home page, then up to 4 key pages its menu and footer link to (`links` and `footerLinks` in the scan): about, donate, programs, contact. Pages about the form being built come first; mark their pictures `"program": true`. The whole site only when the person asks.
3. **On each page** paste `scripts/site-scan.js` into the tab's JavaScript runner, wrapped in `await`, and read the results in parts (`__scanPart('images')`, `__scanPart('colors')`). Write the titles, headings, button labels and readable text to `site-crawl.json` (its shape is below), and the scans of the home and program pages to `render-home.json` and `render-program.json` for `make_picker.py --rendered`. Then run `python3 scripts/make_site_copy.py _brand/<slug>/site-crawl.json _brand/<slug>/site-copy.md`.
4. **Take each picture from the page.** `await __thumb(<its number in __scan.images>)`, on the page that has it, returns its address and a thumbnail as a data URL. Collect them in `_brand/<slug>/captured.json` (`{"<address>": "<data URL>"}`) for `make_picker.py ... --chat --captured captured.json`. One it cannot read: take it from another page, or leave it out and say so.
5. **Say in one line which pages were read:** "I read 5 pages: Home, Volunteer, About, Donate, Contact".

## Without Chrome

**When the person chose this way,** run the three commands `start` printed, `site_crawl.py` first: chat runs them too, and they read the home page and up to 4 key pages. Say in one line which pages were read, then go on to the picker.

- `--name` is the organization's name, for telling its logo from its partners'. `--program` is the page of the program the form serves. `--all` reads every page the site links to, only when the person asks for the whole site.
- `site_styles.py --crawl <site-crawl.json>` reads the colors and fonts from the stylesheets the crawl found.

When the sandbox cannot reach the site it stops with exit code 3 and prints the steps to allow that one site: give them to the person in the same reply. Meanwhile go on with the **web fetch** tool and the person's own files:

1. Fetch the home page, the program page, then the pages their navigation links to. Note each page's title, headings, button labels and readable text, and every image address with its alt text.
2. When a stylesheet's address is visible, fetch it, save the text to a file, and run `python3 scripts/site_styles.py --css <file> --out _brand/<slug>/site-styles.json`. Pass any Google Fonts link with `--google-fonts`.
3. Write `site-crawl.json` by hand (its shape is below), so the later steps run unchanged. Then run `python3 scripts/make_site_copy.py _brand/<slug>/site-crawl.json _brand/<slug>/site-copy.md`.
4. **The reader gives text only** (no stylesheet, no picture file): start from what it gave and ask, in one multiple-choice question, for exactly what is missing: the logo file, one wide photo, the brand colors (hex) and fonts, or a page of their brand guidelines. **A guessed color is never shown as the brand's.**

Pictures then come from the person's uploads: `brand_assets.py --file role=path`. The picker shows a picture without a thumbnail by its name only.

## site-crawl.json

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

- `group`: `logo`, `favicon`, `banners`, `site photos`, `people`, `partner logos`, `icons and badges`, `documents`, `shop and catalog`.
- `fit`: `banner`, `banner (small)`, `wide block`, `tile`, `square`, `portrait`, `small`, `unknown size`, or the group for logos and icons.
