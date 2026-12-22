# The brand it sees in the org

org-catalog reads this when the catalog finds a brand in the org's styles, and when ftk-start asks about one.

**The brand kit itself is not in the org.** It is an artifact in the Claude organization of whoever is logged in ([../../shared/standards/brand-kit.md](../../../shared/standards/brand-kit.md)), and org-catalog never looks for it. What the catalog reads is how the org's forms look:

- **The org's Form Style defaults** (the Form Style Defaults setting, org-level row): a brand color (`Color_Primary__c`) or a default logo (`Default_Logo__c`) means styles were saved org-wide. The setting is protected; if the read is refused, the Logo formula on a template without its own Logo Override still shows the default logo, and the Global Styles tab shows the rest.

`brand_kit.found` is `styles`, `logo only`, `none` or `unknown` (nothing found and the styles could not be read). `brand_kit.summary` is the sentence to say. Styles in the org are not a kit: they carry no tone and no pictures, and forms use them already.

**The Form Themes the templates wear** (`look`) are read with the styles, so a new form can look like the org's other forms (`catalog.py look`). They are part of the org's forms, not a kit.
