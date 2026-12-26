# The header, the logo and the brand styles

**Contents**

- The header
- The logo
- Asset File names
- A picture the design draws and this org does not have
- Links, a guest's view, and an older org
- Colors
- A form takes the org's Form Style (issue 540)
- What the org's Form Style defaults say (issue 556)
- Brand styles: add-only
- Writing the org's Form Style defaults
- What was not asked follows the org

## The header

Every form gets a Banner in the Form Template header: the title, a one-line subtitle, up to three tags, a photo and the logo. Never a logo row, and never a page header repeating the title.

Flow Tool Kit ships one Banner header, **Header (Banner)** (`Form_Header_Banner`, Overlay layout), and puts it on every new template. Its Banner section merges everything from the template it heads:

| Banner setting | Merges | Set on the Form Template from |
|---|---|---|
| Title | `{{Name}}` | `template.Name` |
| Subtitle | `{{FlowToolKit__Form_Template_Subtitle__c}}` | `template.banner.subtitle` |
| Tags | `{{FlowToolKit__Header_Tags__c}}`, one pill per `;` | `template.banner.tags` |
| Image | `{{FlowToolKit__Form_Banner_Image__c}}` | `assets.banner` (an Asset File or an `https://` link), else the package's banner photo |
| Logo Override Field | `{{FlowToolKit__Logo__c}}`: the template's Logo Override, else the org Default Logo | `assets.logo` (below) |
| Logo Alt Text Override Field | `{{FlowToolKit__Logo_Alt_Text__c}}` | `assets.logo_alt` |
| Fill | the brand color, `--ftk-color-primary` | the brand styles (below) |

So one header serves every template, and nothing in a header belongs to one form.

| The form | Header | How the build gets it |
|---|---|---|
| Two or more pages (`banner.layout` overlay) | Header (Banner), Overlay | Sets `FormQualifiedApiName_Header__c` to the packaged header |
| One page (compact) | A Compact Banner | Creates `HDR_Banner_Compact` once per org, then reuses it |
| Named Split | A Split Banner | Creates `HDR_Banner_Split` once per org, then reuses it |
| `header: "metadata"` | Your own header form | Uses the name in `template.FormQualifiedApiName_Header__c` after checking it is built on Form Template |

The created headers are record components on Form Template with exactly the packaged Banner settings and only the layout changed, filed in the Headers folder. `--refresh-headers` rewrites them (after a Flow Tool Kit upgrade adds the logo fields, for example). On a site, guests read record components only through a guest sharing rule on Form Component (after-the-build.md). An org on a Flow Tool Kit release without the packaged Banner header gets an Overlay one created the same way.

A header form must be built on Form Template, never Form Submission: the template's Header/Footer tab lists only Form Template forms and clears any other the first time someone opens it.

## The logo

The Logo and Logo Alt Text fields on Form Template are formulas: the template's **Logo Override** when it is set, otherwise the org's **Default Logo** from Form Builder's Global Styles tab. Both hold an Asset File name or an `https://` link.

| The person's answer for this build | The org's Default Logo | The build |
|---|---|---|
| Org-wide (`--brand-org-wide`) | Blank | Sets the Default Logo (and alt text): every template on the Banner shows it |
| Org-wide | The same logo | Nothing |
| Org-wide | Another logo | Sets this template's Logo Override |
| Anything else, or not asked | Any | Sets this template's Logo Override |

## Asset File names

The build looks up every logo, banner and tile the plan names and writes it with **that asset's own prefix**, read from its `NamespacePrefix` and never assumed: none for the org's own file in almost every org, the org's namespace in a namespaced org, the package's for a packaged image. The plan may give the bare name, the prefixed name or its `/file-asset/` address.

In Claude Code, a name the org does not have, one that means two files, or a file that is not public stops the build and names what the org has. In chat only a name that means two files, or is not a name, stops it: a picture the org lacks, or does not show guests, is left off and the form is built without it (below). The report's `brand_images` lists what was found. In chat, the dry run takes the rows the connector read (`--asset-rows`) and says which to read when it has none.

## A picture the design draws and this org does not have

The plan's `images` has it and `assets` has no name for it, or `assets` names one the org lacks. A brand kit keeps the picture, never a name, because the name differs in every org.

- **Chat never uploads pictures: it tells you to upload them as Asset Files and assign them on the Images tab.** The design goes on as usual and the form is built without them.

  The question names each one, and the build's report ends with one instruction (`pictures to upload and assign`, from [../../shared/lib/brandimages.py](../../../shared/lib/brandimages.py), the same words as brand-kit's save in chat): upload each picture to Salesforce as an Asset File yourself (Files, Libraries, Asset Library, Make Asset File), with its exact name, and allow guest users to access it; then open the Form Template's **Form Images** tab and choose the logo in **Logo Override**, the banner in **Banner/Header Image** and the tile in **Form Tile Image**.

  No other way is offered from chat (no Claude in Chrome, no Claude Code).
- **Claude Code:** the report asks for it to be loaded. Ask first, load it with brand-kit (load `flow-tool-kit:brand-kit` with the Skill tool; its step 6, the picture read from the kit, not from the website again), put the name it gives in `assets`, and build.

## Links, a guest's view, and an older org

**Links.** An `https://` link is used as given, for the logo and the banner, with no Asset File check: the Banner draws it. A link over 255 characters and a tile link are left off: in Claude Code the report offers brand-kit's upload, after a yes; in chat it says to upload the picture as an Asset File yourself and choose it on the Form Images tab. A site can block pictures from another host: if one is missing for a guest, add the host to Trusted URLs, or load the file.

**Check it as a guest** once the form is on a site, signed out: `python3 scripts/header.py <site address> <each name in brand_images>` prints 200 for an image that shows.

**Before 5.4.** The Logo fields (`Logo_Override__c`, `Logo_Alt_Text_Override__c` and the `Logo__c` and `Logo_Alt_Text__c` formulas) came with Flow Tool Kit 5.4. On a 5.3 org the build puts the logo on the banner itself: the Banner's own logo image setting (`logoAsset`, with `logoAlt` for the alt text) in a header record component named after the logo, `HDR_Banner_<Layout>_<logo Asset File name>` (at most 40 characters), shared by every template with that logo.

The packaged Overlay header cannot carry a logo there, so an Overlay form on 5.3 gets its own Overlay header the same way. After the upgrade a rebuild uses the Logo fields and the usual header. An org before 5.3 cannot create record components: the build sets no logo there and says to upgrade.

## Colors

The Banner fills with the brand color, `--ftk-color-primary`, from the template's Style Overrides or the org's defaults, so a template's brand color needs no extra field.

An org that serves several brands and wants the banner's own color set per template can add a Text field `Brand_Color__c` on Form Template (a description, and Read for guests): the Compact and Split headers then merge it into Background Color, and the build fills it from the plan's brand color. An empty value, or text that is not a color, is ignored and the brand color shows. The packaged Overlay header keeps the brand color fill.

## A form takes the org's Form Style (issue 540)

The org's Form Style defaults (Global Styles tab, the Form Style Defaults custom setting) are what every template inherits. **A build saves no style of its own on the form unless someone asked for it**, so a new form looks like the org's other forms and an admin changes them all in one place. No Style Overrides, no Logo Override, no pins, no theme of its own; a rebuild takes off what an earlier build saved, and its question says so. Saved on the form, each alone (`brandstyles.form_tokens`):

| Asked | Saved on the form |
|---|---|
| Nothing: the Form Theme's own colors, or colors only read off a source the form need not look like (the canvas leaves them out too, and says so) | Nothing |
| A brand kit with its yes, or colors the person named (`style.brand`, `font`, `heading_font`, `Corner radius`, `heading_color`, `button_radius`, `heading_weight`) | Those values, the brand's hover, pressed and text colors, and section colors drawn in it |
| The original look | The source's own colors above, and its section band (`style.section_band`) |
| A value set in the review (`style.advanced`, `template.Style_Overrides__c`) | That value |

The question before the build lists each saved value; the round trip reports a saved style nobody asked for. The logo goes on the form only when the plan names one (`assets.logo`).

## What the org's Form Style defaults say (issue 556)

The rule above is for an org that saves Form Style defaults. In the org Flow Tool Kit is made in, the question's reads include one of the setting's org-level row, whole (`brandstyles.defaults_query`); nowhere else is it asked; the package reads only that row and skips blank tokens, and the two logo fields are not tokens.

| The plan's `build.org_style` | What is saved on the form |
|---|---|
| `set` | The table above |
| `none` (no row, or only blanks and the logo) | What the canvas drew differently from the package's own defaults, and the question says so |
| `unknown` (every org that installed the package: the setting is protected) | The table above too: only what was asked, nothing when nobody asked. The question says the form takes the org's own Form Style, which could not be read, so colors, text size and borders may differ from the canvas |

For text and input size, label color and border width nobody asked for, the canvas draws the package's own defaults (100%, `#032d60`, 1px), and for a brand nobody asked for the colors of the Form Theme the form wears: Form Default's green `#52b552` on buttons and the Banner, `#2e8616` on section frames, `#3ba91d` on section icons, `#032d60` on section titles. White text on that green is weak (2.6:1); the look's line says so, and nothing is changed.

## Brand styles: add-only

An asked brand goes on **this form's Form Template** (Style Overrides and Logo Override) unless the person says org-wide. **Ask for each build that carries a brand**: "Use this brand where? A. This form only (recommended) B. Org-wide: it becomes your org's default style, and every form with no style of its own changes, now and later, and its logo shows on every form with no logo of its own".

Only an answer that says org-wide adds `--brand-org-wide`; silence, an unclear reply, a brand kit or a saved `brand_kit.choice` is this form only. The round trip reports any brand value the built form does not show.

Org-wide, for each brand value in `styleTokens` and the brand kit's heading color, button corners and heading weight (`style.heading_color`, `button_radius`, `heading_weight`, read when `style.brand_kit` is set):

| The org's value | The build |
|---|---|
| Blank | Adds the brand value to the org defaults |
| The same | Nothing |
| Different | Keeps the org's value; the brand value goes on this template's Style Overrides |

Only brand values go org-wide: the brand color with its hover, active and text-on colors, the heading color, the fonts and heading weight, and the corner radii. A layout value asked in the review (text, input and border size, spacing, label and border colors, section frame colors) and a section band's title color go on the template only, whatever the answer.

## Writing the org's Form Style defaults

It is a protected custom setting. Writing it through the REST API was tested in a subscriber org (Flow Tool Kit 5.2, a System Administrator): insert, update, read and delete all worked. If an org refuses the write or the read:

- the brand values go on the template, so the form looks right now;
- with the org's current values readable, the build writes `global-styles-import.json`: the current values plus the brand, because **Import replaces every saved org style**. Paste it in Form Builder, Global Styles, Import, then Preview import and Save org defaults;
- with nothing readable, it writes `global-styles-additions.json`. Export the Global Styles first, save the JSON, then `python3 scripts/brandstyles.py merge --export exported.json --additions global-styles-additions.json` writes the import file;
- set the Default Logo in the same tab's Logo group with Select Image.

## What was not asked follows the org

A value the design leaves out is not saved, so the org's default shows there, and so does the org's default logo on a form with no logo of its own.

The question before a new form's build says whose look it has (a kit by its title, colors of its own, or your original) and what it saves, or that it saves nothing and takes the org's Form Style; a rebuild's says each brand value it changes, which ones followed the org until now, and what changes in what it still saves ("its heading band goes from #032d60 (your org's style default) to none"), or that it is not known when the org's values cannot be read.

A plan that carries a kit with no yes for this form is not built, and the stop gives the words to ask; a form a version before 2.2.4 built with its kit is rebuilt, when the form in the org wears that kit's color. With a kit the question also says where the plan says its yes came from: a plan cannot prove it, the person can ([../../shared/standards/plan-format.md](../../../shared/standards/plan-format.md), `intake.brand`).

The template keeps the packaged default theme, whatever the org gives new forms, and labels are saved at regular weight only when the plan sets it. A brand never becomes a new Form Theme: only the default theme yields to the Style Editor, so a theme of its own would freeze frames, radius and colors.
