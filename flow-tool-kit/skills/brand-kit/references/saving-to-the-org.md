# Loading the pictures from Claude Code

`orgsave.py` plans from the org's current state, so a second run changes nothing that is already right. In an org that lacks the pictures they come from the kit (`kit_artifact.py read --images`), not from the website again.

```bash
python3 scripts/orgsave.py collect --org <org-alias> --out _brand/<slug>/org-state.json
python3 scripts/orgsave.py plan _brand/<slug> --state _brand/<slug>/org-state.json
python3 scripts/orgsave.py apply _brand/<slug> --org <org-alias> --state _brand/<slug>/org-state.json
```

1. **Collect and plan.** Add `--org-wide` to `plan` and `apply` only when the person answered org-wide for this save (asked after step 5).
2. **Ask, then apply.** The first `apply` writes nothing: it lists what it would write, with one question that names the org and says whether it is production. Show it with the plan's own points (which images the org already has and, org-wide, which Form Style fields keep the org's own value), ask the question and end the turn. Then run the printed command with their reply (`--draft=<id> --their-words="<reply>"`): only a plain yes writes.
   It reads which org the alias reaches and who is signed in before the question, and again before it writes. When either is another than was asked about, or than the state file is of, it writes nothing and prints the commands to read and ask again.
3. **Record the names**: `python3 <ftk-start folder>/scripts/ftk_config.py set-brand-kit <org Id> --images _brand/<slug>/org-save.json --slug <slug>`, and `set-org <org Id> --brand-kit use`.
4. **Check it as the image picker does.** This lists every new asset: `SELECT ContentAsset.DeveloperName FROM ContentDocument WHERE Id IN (SELECT ContentDocumentId FROM ContentWorkspaceDoc WHERE ContentWorkspace.Name = 'Asset Library') AND ContentAsset.IsVisibleByExternalUsers = TRUE AND FileType IN ('PNG','JPG','JPEG','SVG') AND Owner.UserType = 'Standard'`. Then open a guest form or a site page that shows the logo, to see that guests can load it.

## What it needs

- A System Administrator, or a user with Customize Application and access to the Asset Library.
- A Flow Tool Kit version with the Default Logo fields. On an older one the plan lists them under `notInThisVersion`, and the logo stays on each template.

## What it writes

- **Images** become public Asset Files in the Asset Library, the only place the Flow Tool Kit image picker lists. An image the org already has is reused by its checksum. A static resource never shows there, and guests cannot open it.
- **Each name carries its own prefix, read from the org**: none in almost every org. `org-save.json` lists the names this org serves (`images`); they belong to this org and never go in the kit.
- **Org-wide only, the org's Form Style defaults** (Form Builder's Global Styles), add-only: a blank field takes the kit's value, and a different one stays and is reported (`keptOrgValue`). The values are the brand and heading colors, the fonts, the heading weight, the corners, and the logo with its alt text. A form the plugin builds keeps its own colors, fonts and corners, and shows the default logo when it has no logo of its own.

Without `--org-wide`, build-template puts the brand on this form's own Form Template.

## When the org refuses the style values

The setting is protected in every org that installed the package, so the save writes `global-styles-import.json` and carries on. Give the person these steps:

1. In Form Builder, open **Global Styles**, select **Import**, paste the file, **Preview import**, then **Save org defaults**. Import replaces every saved org style, so the file holds the org's current values plus the brand.
2. Set the Default Logo in the same tab with **Select Image**.

When the org's current values could not be read, the file holds only the brand. Export the Global Styles first, then merge: `python3 scripts/brandkit.py global-styles brand-kit.json --org-wide --export exported.json --out global-styles-import.json`.
