# The review and the picks

Images, colors and fonts are chosen by eye, so the review shows everything the scan found and the person picks. The scan never trims the list to "the best few"; the picker is where it narrows.

## The picker is the interface

`make_picker.py` writes `brand-picker.html` from `candidates.json`, and it is where the person picks, **in chat and in Claude Code**. Never a numbered list in the reply, never bullets or a table of choices, and never "reply with the numbers": the numbers in `candidates.json` (`chatPicks`) are internal, for `brandkit.py picks` only. `brand-review.md` holds everything the scan found, for your own reference.

The page is self-contained: every image is a thumbnail embedded in the page, because an artifact viewer blocks images from other sites, and nothing is served from the computer. **Every recommendation is pre-selected**, the first `--tone` too, so the person changes only what they want. Every pick carries its name (`names` in the picks: "Riverside logo, header", a color's hex, a font's name). It is about 15 KB plus the thumbnails (around 700 KB for 50 images); with `--no-thumbs` it lists addresses instead.

The starting picks are guesses: the logo in the header's home link, a white logo as the alternate, the largest favicon, a wide program-page photo as the banner, the most-used button color as the brand color, the heading text color, the most-used fonts, each as the rendered page shows it when it was scanned, and a brand color too light for white text as its own accent. On an update (`--previous`), the kit's colors, fonts, style and voice are the starting picks; images are picked again from the fresh scan.

## Publishing it and reading the picks back

1. **Make it**: `make_picker.py _brand/<slug> --chat --tone "..."`, in chat with the pictures Chrome took from the page (`--captured captured.json`, [site-scan.md](site-scan.md), In chat). Every picture is embedded; none comes from an outside address.
2. **Check every thumbnail before handing it over.** The run lists each image it has no thumbnail for, by number and name: take it again from its page, or leave it out and say so in one line. Then publish the page as an artifact titled `<Organization> brand picker`, and right after the first publish **declare its capabilities as exactly `{"db": {}, "user": {}}`** (the artifact tool's declare step, which makes a new version; the run prints this line too). Without it the page cannot save and shows Copy my picks instead. Open it (in Chrome when it is on) and look that every picture shows. Never say "download the file and open it".
3. **Give the link with the one line the run prints,** and end the turn: "Pick your logos, colors, fonts, corners, photos and tone in the picker; my recommendations are already selected, so change only what you want and tell me when you are done." The picks save themselves as they are made; there is nothing else to press.
4. **Read the picks back before saying they are saved.** When the person says they are done, read the document `picks/<slug>` (the run prints it) with the artifact tool's database read (`read_db`, or `db_get` with the picker's slug). Write it to `picks.json` as it came, and say each pick by its name. **"Go with your recommendations"**, or no document because nothing was changed, is the pre-selected picks: `brandkit.py picks _brand/<slug>/candidates.json --numbers "" --out _brand/<slug>/picks.json`. When the database cannot be read (the page showed Copy my picks), ask for the pasted picks; never ask for numbers, and never say they were saved.
5. **No artifact tool** (a Claude Code session without one): open `brand-picker.html` in the browser, where **Copy my picks** puts them on the clipboard to paste into the conversation, and **Download picks** saves `picks.json`.
6. **Later changes flow in the same way:** a pick changed in the picker is read back, confirmed again and published to the brand design system, and the form being designed is restyled from it.

## What the person picks

| Pick | Notes |
|---|---|
| Logo | Logo-like images are shown first, with a switch to show all |
| Alternate logo, favicon | Optional |
| Banner | Banner-sized pictures first (1000px wide or more; 700 to 999px stretch and soften). None keeps the package photo |
| Tile | Landscape, 400px or more. Optional |
| More photos | Each is kept in the kit and, when the person says so, becomes a public image in the org. Photos of identifiable people are marked and need the organization's permission |
| Brand color | Shows its contrast on white. Under 4.5:1 it is darkened when the kit is confirmed; the preview shows the darkened color and names the original |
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

- An image is its index in `candidates.json` or its address, as the picker writes it.
- Leave a key out to keep the guess; set it to `null` to pick nothing. The picker writes `null` for a pick set to None, so the guess does not come back.
- `placeholder`: `true` when the brand name is made up or not known yet. The kit then cannot be published, and nothing of it goes to an org. Names such as "Our Organization" are marked by themselves.
- `logoAltText` defaults to the brand name; `bannerAltText` and `bannerFocal` (`[x, y]` from the top left, 0 to 1) are optional.
- `names` is each pick by its name, written by the picker and by `brandkit.py picks`, for saying them back; the kit does not keep it.
- `design`: set only when the person said the picks are for this form only. Its design system is then `<Organization> <design> design`, beside the organization's `<Organization> brand`, never replacing it.
- `assetPrefix` overrides the first word of the names the pictures get when an org loads them (`Riverside_Logo`); by default it is the brand's first distinctive word, or its initials.
