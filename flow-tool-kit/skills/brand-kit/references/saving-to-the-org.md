# Loading the kit's pictures into an org

The kit is the "<Organization> brand" design system ([brand-design-system.md](brand-design-system.md)). An org gets only what the person said yes to: the pictures, and, org-wide, the style values. **No kit file is ever written, updated or deleted there.** `orgsave.py` plans it from the org's current state, so a second run changes nothing that is already right. In an org that does not have the pictures yet, they come from the kit (`kit_artifact.py read --images`), not from the website again.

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
| The fields of `FlowToolKit__Form_Style_Defaults__c` and its org row (`SetupOwnerId` = the org Id) | Add-only needs the current values. It is a protected setting; when the read is refused, the save falls back to the import file |

In chat, put the results in `org-state.json` in the shape `orgsave.py queries` prints (`stateShape`), then run `orgsave.py plan _brand/<slug> --state org-state.json --inline`, with `--org-wide` only when the person answered org-wide for this save.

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

Only with `--org-wide`: the person, asked for this save, said org-wide, because these values change every form that has no style of its own ([_shared/standards/brand-kit.md](../_shared/standards/brand-kit.md), What org-wide reaches: a form the plugin builds keeps its own colors, fonts and corners, and shows the default logo when it has no logo of its own). Without it nothing here runs, and build-template puts the brand on this form's Form Template. Each value maps to one field of the setting, named after its Global Styles token (`--ftk-color-primary` is `FlowToolKit__Color_Primary__c`):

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

**When the org refuses** the read or the write, the save writes `global-styles-import.json` and carries on. In Form Builder, open **Global Styles**, select **Import**, paste the file, **Preview import**, then **Save org defaults**. Import replaces every saved org style, so the file holds the org's current values plus the brand. When even the current values could not be read, the file holds only the brand: export the Global Styles first, then `python3 scripts/brandkit.py global-styles brand-kit.json --org-wide --export exported.json --out global-styles-import.json` merges them. Set Default Logo in the same tab with **Select Image**.

## When chat cannot load the pictures

A picture's upload through a connector can fail in chat (a file too large for the call, a refusal, a connector that cannot send a file's data). Stop the save there, write nothing more, and run:

```bash
python3 scripts/orgsave.py fallback _brand/<slug> --state org-state.json --why "<what the org or the connector said>" [--chrome]
```

`--chrome` only when this chat has Claude in Chrome. Say what it prints as it is, and attach the files it names so the person can download them. It says plainly that the pictures were not loaded and nothing else was changed, then offers, in this order:

1. **Claude in Chrome** (only with `--chrome`): it loads them in Salesforce in the person's browser, signed in as them, following the steps below.
2. **Claude Code**: the same step with the Salesforce CLI (`orgsave.py apply`), on the person's computer.
3. **By hand**: in Salesforce, Files, Libraries, Asset Library, upload each file, make it an Asset File with the exact name printed, label it, and allow guest users to access it. A picture the org has already gets only what it lacks (made public, or added to the Asset Library).

The names are the ones the forms and emails look for; in a namespaced org the step also says the name the org serves. When the person says it is done, read the org again and run `plan`: each picture is found by its checksum, nothing is uploaded twice, and `images` holds the names for `flow-tool-kit.json`. A picture still missing is named by the build's question, as before.

## What was proven in an org

In a scratch org (API version 62.0, a System Administrator): a version inserted with `IsAssetEnabled` and the Asset Library as its first location became an Asset File filed in the library; the rename, label and public flag took; the image picker's query listed it; a second save found both images by checksum and uploaded nothing. The org reads (`collect`) ran against an org with Flow Tool Kit installed: the protected setting's fields and org row were readable through the API. Writing the setting through the API was proven by build-template in a subscriber org (insert, update, read). Not yet run in an org: the full save into a Flow Tool Kit org's setting, the brand folder step and its subfolders (no library in the test orgs had folders switched on; creating a folder with the library as its parent is refused), and a connector-driven save in chat.

## After the save

- `org-save.json` lists what was uploaded, reused, added, kept and any fallback, and the names (`images`).
- Record this org's names and the choice: `python3 <ftk-start folder>/scripts/ftk_config.py set-brand-kit <org Id> --images _brand/<slug>/org-save.json --slug <slug>`, and `set-org <org Id> --brand-kit use`.
- Check the images with the image picker's own query (SKILL.md) and in Form Builder's image picker.
- Open a site page or a guest form that shows the logo, to confirm guests can load it.
