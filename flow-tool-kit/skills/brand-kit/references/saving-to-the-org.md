# Loading the kit's pictures into an org

The kit is the "<Organization> brand" design system ([brand-design-system.md](brand-design-system.md)). An org gets only what the person said yes to: the pictures, and, org-wide, the style values. **No kit file is ever written, updated or deleted there.** `orgsave.py` plans it from the org's current state, so a second run changes nothing that is already right. In an org that does not have the pictures yet, they come from the kit (`kit_artifact.py read --images`), not from the website again. **Chat never uploads pictures: it tells you to upload them as Asset Files and assign them on the Images tab** ([In chat](#in-chat-the-person-uploads-the-pictures)); the writes below are Claude Code's.

## What the save needs

- A user who can create files and Asset Files, and, org-wide, edit the Form Style Defaults setting: a System Administrator, or a user with Customize Application and access to the Asset Library.
- Flow Tool Kit installed. The Default Logo fields came with a recent release; on an older org the plan lists them under `notInThisVersion` and the logo stays on each template until Flow Tool Kit is upgraded.
- The Asset Library (the Files library `sfdc_asset_company_assets`). Salesforce creates it; the plan stops if it is missing.

## The reads

`orgsave.py collect` (Claude Code) or the queries from `orgsave.py queries` (a connector) read:

| Read | Why |
|---|---|
| `SELECT Id, NamespacePrefix FROM Organization` | The org row of the Form Style Defaults setting is keyed by the org Id; the prefix (`orgNamespace` in the state, null in almost every org) is what a new image's name carries |
| The Asset Library (`ContentWorkspace`) | Where every image goes |
| Every `ContentAsset`, and the `Checksum` of each one's latest `ContentVersion` | `Checksum` is the file's MD5, so an image already in the org is found without downloading anything |
| `ContentWorkspaceDoc` for the library | Which of those files are already in the library |
| The fields of `FlowToolKit__Form_Style_Defaults__c` and its org row (`SetupOwnerId` = the org Id) | Add-only needs the current values. It is a protected setting, asked only in the org Flow Tool Kit is made in; in every other org nothing is asked and the save writes the import file |

In chat, put the results in `org-state.json` in the shape `orgsave.py queries` prints (`stateShape`), then run `orgsave.py chat _brand/<slug> --state org-state.json`, with `--org-wide` only when the person answered org-wide for this save ([In chat](#in-chat-the-person-uploads-the-pictures)).

The plan stops, with nothing to write, when the kit has a placeholder name or the person has not confirmed it (no `confirmedOn`).

## The writes, in order

### 1. Images: public Asset Files in the Asset Library

For an image the org already has (same checksum), nothing is uploaded: that Asset File's name is used. If it is not public, `IsVisibleByExternalUsers` is set to true; if it is outside the Asset Library, a `ContentWorkspaceDoc` files it there.

**The name carries the asset's own prefix**, as the org reports it (`NamespacePrefix`), because that is the name a page serves the file by: without it a guest gets a 404. Three cases, never assumed:

| The Asset File | Its name |
|---|---|
| The org's own, in an org with no namespace (almost every org) | `Riverside_Logo` |
| The org's own, in a namespaced org (a package's development org) | `<org namespace>__Riverside_Logo` |
| A packaged one | its package's prefix: `FlowToolKit__Background_Forest_Sunbeams` |

An upload sends the bare name; Salesforce adds the org's prefix itself. A packaged file is only named, never made public or filed by the save. The names differ in every org, so `org-save.json` lists them (`images`) and they go in `flow-tool-kit.json`, never in the kit.

A new image:

1. `POST /sobjects/ContentVersion` with `Title` (the asset name), `PathOnClient`, `VersionData` (base64), `FirstPublishLocationId` (the Asset Library's Id) and `IsAssetEnabled: true`. This creates the file in the library and turns it into an Asset File in one call.
2. Read the new version's `ContentDocumentId`, then the document's `ContentAssetId`.
3. `PATCH /sobjects/ContentAsset/<Id>` with `DeveloperName` (the asset name), `MasterLabel` (a label a person recognizes, "Riverside Community Garden logo") and `IsVisibleByExternalUsers: true`, so guests on a site can see it.

An Asset File's `ContentDocumentId` cannot be set on insert, so creating a `ContentAsset` record directly fails; the flag on the version is the way. Asset names are letters, digits and single underscores, starting with a letter; a name the org already uses for another file gets `_2`.

Only PNG, JPG and SVG files appear in the Flow Tool Kit image picker. `brand_assets.py` converts anything else first.

**Why the Asset Library:** the image picker lists only files in it. A file outside the library, or an image deployed as a static resource, never shows up there, and a static resource is not public to guests.

**Folders.** The image picker groups images by their folder in the Asset Library. When the library already has folders (its `RootContentFolderId` is set), the save puts the brand's images in a folder named for the brand, each kind in its own subfolder so the picker is easy to browse: `<Brand>/logos` (the logo, the alternate logo and the favicon), `<Brand>/banners` (the banner) and `<Brand>/photos` (the tile and the other photos picked to load). An image of any other kind stays in the brand's folder. It creates each folder that is missing (the brand's under the library's root, the subfolders under the brand's) and reuses one of the same name in the same place, then moves each file by updating its `ContentFolderMember.ParentContentFolderId`. `collect` reads the library's folders and their subfolders, so a second save files into the folders the first one made. A library with no folders yet has no root to create one under through the API, so the images stay unfoldered and the plan says so; creating any folder once in Files, Libraries, Asset Library switches folders on. A folder failure is reported and stops nothing: the picker lists every image either way. Labels carry the brand's name, so brands stay easy to tell apart without folders too.

### 2. Style values: the org's Form Style defaults, add-only, org-wide only

Only with `--org-wide`: the person, asked for this save, said org-wide, because these values change every form that has no style of its own ([../../shared/standards/brand-kit.md](../../../shared/standards/brand-kit.md), What org-wide reaches: a form the plugin builds keeps its own colors, fonts and corners, and shows the default logo when it has no logo of its own). Without it nothing here runs, and build-template puts the brand on this form's Form Template. Each value maps to one field of the setting, named after its Global Styles token (`--ftk-color-primary` is `FlowToolKit__Color_Primary__c`):

| Kit value | Token | Field |
|---|---|---|
| `colors.primary` | `--ftk-color-primary` | Color Primary |
| white text on it | `--ftk-color-on-primary` | Color On Primary |
| `colors.heading` | `--ftk-header-title-color` | Header Title Color |
| `fonts.bodyStack` | `--ftk-font-family` | Font Family |
| `fonts.headingStack` | `--ftk-font-family-heading` | Font Family Heading |
| `style.headingWeight` | `--ftk-font-weight-heading` | Font Weight Heading |
| `style.cornerRadius` | `--ftk-radius-medium` | Radius Medium |
| `style.buttonRadius` (when it differs) | `--ftk-button-radius` | Button Radius |
| The logo's name in this org, `images.logo.alt` | (not tokens) | Default Logo, Default Logo Alt Text |

The hover and pressed shades follow the brand color by themselves. Layout values (text size, spacing, border thickness) are not brand values; build-template sets those on each template.

For each field: blank takes the kit's value; the same value does nothing; a different value stays, and the plan reports it under `keptOrgValue`. The write is one `POST /sobjects/FlowToolKit__Form_Style_Defaults__c` (with `SetupOwnerId` = the org Id) when the org has no row yet, or one `PATCH` of the row.

**In every org that installed the package** (the setting is protected), the save writes `global-styles-import.json` and carries on. In Form Builder, open **Global Styles**, select **Import**, paste the file, **Preview import**, then **Save org defaults**. Import replaces every saved org style, so the file holds the org's current values plus the brand. When even the current values could not be read, the file holds only the brand: export the Global Styles first, then `python3 scripts/brandkit.py global-styles brand-kit.json --org-wide --export exported.json --out global-styles-import.json` merges them. Set Default Logo in the same tab with **Select Image**.

## In chat: the person uploads the pictures

Chat never uploads pictures, makes one public or files one in the library: a picture's data is not sent through a connector. Run:

```bash
python3 scripts/orgsave.py chat _brand/<slug> --state org-state.json [--org-wide]
```

Say its `say` as it is, and attach the files in `attach` so the person can download them. The words come from [../../shared/lib/brandimages.py](../../../shared/lib/brandimages.py) (`upload_and_assign`), the same as build-template's chat build:

1. **Upload each picture by hand**: in Salesforce, Files, Libraries, Asset Library, upload the file, choose Make Asset File, name it exactly as printed (in a namespaced org the words also say the name the org serves), label it, and allow guest users to access it. A picture the org has already gets only what it lacks (made public, or added to the Asset Library).
2. **Assign it on the Form Template's Form Images tab**: the logo in **Logo Override**, the banner in **Banner/Header Image**, the tile in **Form Tile Image**, on each form that shows them. A form built after the upload finds each one by its name and assigns it itself.

No other way to load them is offered from chat: no Claude in Chrome, no Claude Code. `org-save.json` holds the names the person will use (`images`), recorded with `ftk_config.py set-brand-kit` as after a Claude Code save, so later builds find them. `ops` holds only the org-wide style write, sent after the yes; while the logo is not a public Asset File yet, the Default Logo is left out of it and the words say to set it in Form Builder's Global Styles tab once it is uploaded.

## What was proven in an org

In a scratch org (API version 62.0, a System Administrator): a version inserted with `IsAssetEnabled` and the Asset Library as its first location became an Asset File filed in the library; the rename, label and public flag took; the image picker's query listed it; a second save found both images by checksum and uploaded nothing. The org reads (`collect`) ran against an org with Flow Tool Kit installed: the protected setting's fields and org row were readable through the API. Writing the setting through the API was proven by build-template in a subscriber org (insert, update, read). Not yet run in an org: the full save into a Flow Tool Kit org's setting, the brand folder step and its subfolders (no library in the test orgs had folders switched on; creating a folder with the library as its parent is refused), and a connector-driven save in chat.

## After the save

- `org-save.json` lists what was uploaded, reused, added, kept and any fallback, and the names (`images`); after a chat save, what the person is to upload (`chat`) and the names they will use.
- Record this org's names and the choice: `python3 <ftk-start folder>/scripts/ftk_config.py set-brand-kit <org Id> --images _brand/<slug>/org-save.json --slug <slug>`, and `set-org <org Id> --brand-kit use`.
- Check the images with the image picker's own query (SKILL.md) and in Form Builder's image picker.
- Open a site page or a guest form that shows the logo, to confirm guests can load it.
