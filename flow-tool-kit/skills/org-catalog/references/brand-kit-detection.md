# The brand it sees in the org

org-catalog reads this when the catalog finds a brand in the org's styles or an older kit file, and when ftk-start asks about one.

**The brand kit itself is not in the org.** It is an artifact in the Claude organization of whoever is logged in ([_shared/standards/brand-kit.md](../_shared/standards/brand-kit.md)), and org-catalog never looks for it. What the catalog reads is how the org's forms look:

- **The org's Form Style defaults** (the Form Style Defaults setting, org-level row): a brand color (`Color_Primary__c`) or a default logo (`Default_Logo__c`) means styles were saved org-wide. The setting is protected; if the read is refused, the Logo formula on a template without its own Logo Override still shows the default logo, and the Global Styles tab shows the rest.

`brand_kit.found` is `styles`, `logo only`, `none` or `unknown` (nothing found and the styles could not be read). `brand_kit.summary` is the sentence to say. Styles in the org are not a kit: they carry no tone and no pictures, and forms use them already.

**An older kit file.** Before the kit was an artifact it was saved in the org, as a private file titled `brand-kit` or `brand-kit-<name>`. `brand_kit.older_files` lists one by title and Id, for the brand-kit skill to offer bringing in, once. The catalog does not read what is in it, nothing else does, and no skill writes, updates or deletes it.
