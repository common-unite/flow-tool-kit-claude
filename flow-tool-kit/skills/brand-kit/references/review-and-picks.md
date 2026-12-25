# The review and the picks

The picker shows everything the scan found, and the person narrows it. `brand-review.md` holds the same list for your own reference, and the numbers in `candidates.json` are for `brandkit.py picks` only: the person sees names and pictures, never a numbered list.

## Publish it and read the picks back

1. **Make it.** In chat, add the pictures Chrome took from the page (`--captured captured.json`). An artifact viewer blocks images from other sites, so every picture is embedded in the page.
2. **Check the pictures before handing it over.** The run names each image it has no thumbnail for: take it again from its page, or leave it out and say so in one line.
3. **Publish it** as an artifact titled `<Organization> brand picker`, then declare its capabilities as exactly `{"db": {}, "user": {}}`, as the run prints. Without that the page cannot save, and shows **Copy my picks** instead. Open it and look that every picture shows.
4. **Give the link with the one line the run prints,** and end the turn. The picks save themselves.
5. **Read the picks back before saying they are saved.** When the person says they are done, read the document `picks/<slug>` with the artifact tool's database read, write it to `picks.json` as it came, and say each pick by its name.
   - **"Go with your recommendations"**, or no document because nothing was changed, is the pre-selected picks: `brandkit.py picks _brand/<slug>/candidates.json --numbers "" --out _brand/<slug>/picks.json`.
   - The database cannot be read: ask the person to press **Copy my picks** and paste.
6. **No artifact tool** (some Claude Code sessions): open `brand-picker.html` in the browser. **Copy my picks** puts the picks on the clipboard; **Download picks** saves `picks.json`.

**A logo the scan missed, or a better recommendation:** change `candidates.json` (`images`, `colors`, `defaults`) and run `make_picker.py _brand/<slug> --edited --chat --tone "..."`.

On an update (`--previous`), the kit's colors, fonts, style and voice are the starting picks; images are picked again from the fresh scan.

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
 "logoAltText": "Riverside Community Garden",
 "notes": {"banner": "Use the spring photo, not the winter one"}
}
```

- An image is its index in `candidates.json` or its address.
- A key left out keeps the recommendation; `null` picks nothing.
- `placeholder`: `true` when the brand name is made up or not known yet.
- `design`: only when the person said the picks are for this form only.
- Optional: `logoAltText` (the brand name by default), `bannerAltText`, `bannerFocal` (`[x, y]` from the top left, 0 to 1), and `assetPrefix`, the first word of the pictures' names in an org.
