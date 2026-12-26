# The review and the picks

The picker shows everything the scan found, and the person narrows it. `brand-review.md` holds the same list for your own reference, and the numbers in `candidates.json` are for `brandkit.py picks` only: the person sees names and pictures, never a numbered list.

## Publish it and read the picks back

1. **Make it,** with the command `start` printed. In chat, add the pictures Chrome took from the page (`--captured captured.json`). An artifact viewer blocks images from other sites, so every picture is embedded in the page.
2. **Check the pictures before handing it over.** The run names each image it has no thumbnail for: take it again from its page, or leave it out and say so in one line.
3. **Publish it** as an artifact titled `<Organization> brand picker`, then declare its capabilities as exactly `{"db": {}, "user": {}}`, as the run prints. Without that the page cannot save, and shows **Copy my picks** instead. Open it and look that every picture shows.
4. **Give the link with the one line the run prints,** and end the turn. The picks save themselves.
5. **Read the picks back before saying they are saved.** When the person says they are done, read the document `picks/<slug>` with the artifact tool's database read, write it to `picks.json` as it came, `savedAt` included, and say each pick by its name.
   - **"Go with your recommendations"**, or no document because nothing was changed, is the pre-selected picks: `brandkit.py picks _brand/<slug>/candidates.json --numbers "" --out _brand/<slug>/picks.json` (`--name "<name>"` when the person corrected the organization's name).
   - The database cannot be read: ask the person to press **Copy my picks** and paste.
   - Never write the picks yourself: `confirm` refuses a file the picker or `brandkit.py picks` did not write. What the person asked for beyond the picker goes in with `brandkit.py picks _brand/<slug>/candidates.json --out _brand/<slug>/picks.json --set <key>=<value>`, one `--set` for each; on a new kit the voice lines too (`--set 'voice={"do": ["..."]}'`).
6. **No artifact tool** (some Claude Code sessions): open `brand-picker.html` in the browser, and give `confirm` `--picker=opened`. **Copy my picks** puts the picks on the clipboard; **Download picks** saves `picks.json`.
7. **Confirm,** with the command the run printed (step 3).

**The person said to use the pictures as found, with no picker:** skip 3 to 6 and run `confirm` with `--as-found`, as the run printed. It takes the recommendations, and says in the draft that nobody chose them one by one. Nothing else skips the picker for a new kit: not a short request, not a table of your own.

**They named the change of a saved kit in the chat** ("make the button corners square"): no picker is made, shown or published. Run `make_picker.py _brand/<slug> --no-page --previous current/project/brand-kit.json`, then the two commands it prints: the change goes in with `--set`, and the draft lists only that.

**A picture the person gives as a file,** a logo from a website that has none included: `brandkit.py picks _brand/<slug>/candidates.json --out _brand/<slug>/picks.json --set logo=<path>` before `confirm` (with `--numbers=` when nothing is picked yet). `--set photos/<name>=<path>` puts one photo in, in the place of the saved one of that name, which it keeps; `--set 'photos=[...]'` replaces the whole list.

**A logo the scan missed, or a better recommendation:** change `candidates.json` (`images`, `colors`, `defaults`) and run `make_picker.py _brand/<slug> --edited --chat --tone "..."`.

**On an update** (`--previous`), everything the kit has is pre-selected, its pictures too ("Your saved logo"), and what the scan found new is offered beside it. An untouched picker changes nothing: a value the kit does not have, such as a tone, is added only when the person asks for it. An address the scan read that differs from the kit's is said as a note.

## The options of make_picker.py

| Option | Use |
|---|---|
| `--tone "warm, plain"` | A tone to offer, the first pre-selected; repeat it for another |
| `--chat` | The page is an artifact: pictures only from embedded thumbnails, and the run names each image without one |
| `--captured captured.json` | The pictures Chrome took from the pages |
| `--rendered render-home.json` | A rendered page's scan, whose colors and fonts win over the stylesheets; repeat it for another page |
| `--previous current/project/brand-kit.json` | The saved kit, on an update |
| `--no-page` | No picker: a change of the saved kit that the person named in the chat |
| `--edited` | Write the page again from a `candidates.json` you corrected |
| `--crawl`, `--styles` | The two scans, only when they are not `site-crawl.json` and `site-styles.json` in the brand folder |
| `--no-thumbs` | No embedded thumbnails: never in chat |

## What to know about a pick

- **Banner:** 1000px wide or more; 700 to 999px stretches and softens. None keeps the package photo.
- **Tile:** landscape, 400px or more.
- **More photos** are kept in the kit and become public images in an org when the person says so.
- **A paid font** the org cannot license for web use: offer a close Google font and say which.
- **Tone** is a few adjectives; you add the do and avoid lines and the sample wording.

## picks.json

```json
{
 "brandName": "Riverside Community Garden",
 "logo": 10, "logoAlternate": 11, "favicon": 1, "banner": 3, "tile": 4, "photos": [20, 21],
 "primary": "#2f6b3a", "heading": "#1d2b22", "accent": "#f2c14e", "background": "#f7f5ef",
 "bodyFont": "Source Sans 3", "headingFont": "Merriweather",
 "cornerRadius": "6px", "buttonRadius": "pill", "headingWeight": "700",
 "voice": {"adjectives": ["warm", "plain", "neighborly"], "do": ["Say what happens next"], "avoid": ["Jargon"],
           "sampleHeadings": ["Volunteer at the garden"], "sampleButtons": ["Sign up for a shift"]},
 "logoAltText": "Riverside Community Garden"
}
```

- `notes` and `extra` are what the person wrote in the picker. They change nothing by themselves, and `--set` takes neither: the draft prints them, and what they ask for is a pick.
- `bannerFocal`: the point of the banner a crop keeps, `[0.5, 0.4]`, from the top left, 0 to 1.
- An image is its index in `candidates.json`, its address or the path of a file the person gave.
- A key left out keeps the recommendation; `null` picks nothing.
- `placeholder`: `true` when the brand name is made up or not known yet.
- `design`: the form's or program's name, on a design for one form. `confirm --design` gives it.
- `buttonStyle`: `filled` or `outline`.
- `voice`: its lists, each replacing the whole list. On an update, a list left out stays.
- `fontsHref`: the web font link, only when the person gives another. Left out, an update with the same fonts keeps the kit's own link, and a new kit takes the site's.
- `source` and `programPage`: the website and the program's page. A new kit takes the scan's, and an update keeps the kit's.
- `savedAt`, `from`, `names`, `set`, `askedWith`, `of`, `photoFor`: written by the picker or by `brandkit.py picks`. Leave them. `of` is the mark of the scan the picks were made from: `make_picker.py` sets picks of another scan aside, and `confirm` refuses them.
- Optional: `logoAltText` (the brand name by default), `bannerAltText`, `bannerFocal` (`[x, y]` from the top left, 0 to 1), and `assetPrefix`, the first word of the pictures' names in an org.
