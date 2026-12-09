# The review and the picks

Images, colors and fonts are chosen by eye, so the review shows everything the scan found and the person picks. The scan never trims the list to "the best few"; the picker is where it narrows.

## The three forms of the review

`make_picker.py` writes them from the same `candidates.json`. The first is always shown, in the reply itself; the other two are extras:

| File | Use it when | How the picks come back |
|---|---|---|
| `brand-picks.md` | Always: the first reply after the scan. Every pick in one run of numbers, a few options each, the recommended one marked | The person answers with numbers: "2, 8 and 11". `brandkit.py picks` writes `picks.json`; a pick with no number keeps the recommendation, and the later of two numbers for one pick wins (photos keep them all) |
| `brand-picker.html` | Always in chat, published as an artifact (`--chat`); in Claude Code, the file opened in a browser | In chat, the picks save themselves in the artifact's database as they are made, and the conversation reads them back (In chat, below). Opened as a file: **Copy my picks** puts them on the clipboard to paste into the conversation; **Download picks** saves `picks.json` |
| `brand-review.md` | The person wants everything the scan found, not the few best of each | The person answers with numbers: "logo 10, banner 3, brand color 2, heading font 1, corner radius 8px". Write `picks.json` from the answer |

The page is self-contained: every image is a thumbnail embedded in the page, because an artifact viewer blocks images from other sites, and nothing is served from the computer. Every pick carries its name (`names` in the picks: "3. Riverside logo, header", a color's hex, a font's name). It keeps the person's picks in their browser until they clear them. It is about 15 KB plus the thumbnails (around 700 KB for 50 images); with `--no-thumbs` it lists addresses instead.

The starting picks are guesses: the logo in the header's home link, a white logo as the alternate, the largest favicon, a wide program-page photo as the banner, the most-used button color as the brand color, the heading text color, the most-used fonts. On an update (`--previous`), the kit's colors, fonts, style and voice are the starting picks; images are picked again from the fresh scan.

## In chat

1. **Make it** with the pictures Chrome took from the page: `make_picker.py _brand/<slug> --chat --captured captured.json --tone "..."` ([site-scan.md](site-scan.md), In chat). Every picture is embedded; none comes from an outside address.
2. **Check every thumbnail before handing it over.** The run lists each image it has no thumbnail for, by number and name: take it again from its page, or leave it out and say so in one line. Then publish the page as an artifact titled `<Organization> brand picker`, and right after the first publish **declare its capabilities as exactly `{"db": {}, "user": {}}`** (the artifact tool's declare step, which makes a new version; the run prints this line too). Without it the page cannot save and shows Copy my picks instead. Open it (in Chrome when it is on) and look that every picture shows. Never say "download the file and open it".
3. **Give the link with the numbered list,** and end the turn. The person picks in the artifact; there is no Save or Copy to press. The numbered list stays the other way to answer.
4. **Read the picks back before saying they are saved.** When the person says they are done, read the picker's saved picks from the artifact's database: the document `picks/<slug>` (the run prints it), with the artifact tool's database read (`read_db`, or `db_get` with the picker's slug). Write them to `picks.json` as they came, and say each pick by its name. Picks are saved only once they were read back. When they cannot be read back (no document, or the page showed Copy my picks), say so plainly and take the numbers from the list, or the pasted picks, instead; never say they were saved.
5. **Later changes flow in the same way:** a pick changed in the artifact is read back, confirmed again and published, and the form being designed is restyled from it.

## What the person picks

| Pick | Notes |
|---|---|
| Logo | Logo-like images are shown first, with a switch to show all |
| Alternate logo, favicon | Optional |
| Banner | Banner-sized pictures first (1000px wide or more; 700 to 999px stretch and soften). None keeps the package photo |
| Tile | Landscape, 400px or more. Optional |
| More photos | Each is kept in the kit and, when the person says so, becomes a public image in the org. Photos of identifiable people are marked and need the organization's permission |
| Brand color | Shows its contrast on white. Under 4.5:1 it is darkened when the kit is confirmed |
| Heading color, accent, background tint | Optional. The tint must keep dark text readable |
| Body and heading fonts | The fonts found, or a name typed in |
| Corner roundness, button corners | The values found on the site are marked |
| Tone of voice | A few adjectives. Claude adds the do and avoid lines and the sample wording from `site-copy.md` |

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
 "logoAltText": "Riverside Community Garden",
 "notes": {"banner": "Use the spring photo, not the winter one"}
}
```

- An image is its number in `candidates.json` (the number in the review) or its address.
- Leave a key out to keep the guess; set it to `null` to pick nothing.
- `placeholder`: `true` when the brand name is made up or not known yet. The kit then cannot be published, and nothing of it goes to an org. Names such as "Our Organization" are marked by themselves.
- `logoAltText` defaults to the brand name; `bannerAltText` and `bannerFocal` (`[x, y]` from the top left, 0 to 1) are optional.
- `names` is each pick by its number and name, written by `brandkit.py picks` and by the picker, for saying them back; the kit does not keep it.
- `design`: set only when the person said the picks are for this form only. The kit is then `<Organization> <design> design`, beside the organization's brand kit, never replacing it.
- `assetPrefix` overrides the first word of the names the pictures get when an org loads them (`Riverside_Logo`); by default it is the brand's first distinctive word, or its initials.
