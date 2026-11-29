# The brand kit it detects

org-catalog reads this when the catalog finds a saved brand kit, and when ftk-start asks about one.

A saved brand kit lives in two places, and the catalog reads both:

- **The org's Form Style defaults** (the Form Style Defaults setting, org-level row): a brand color (`Color_Primary__c`) or a default logo (`Default_Logo__c`) means styles were saved. The setting is protected; if the read is refused, the Logo formula on a template without its own Logo Override still shows the default logo, and the Global Styles tab shows the rest.
- **`brand-kit.json` in the Asset Library**: the brand file with tone of voice, asset names by role and the confirmed colors and fonts. Several brands mean several files.

`brand_kit.found` is `saved` (styles and a file), `partial` (one of them; styles alone carry no tone), `logo only`, `none` or `unknown` (nothing found and the styles could not be read). ftk-start uses `brand_kit.summary` to ask "use your saved brand kit, update it, or ignore it?"
