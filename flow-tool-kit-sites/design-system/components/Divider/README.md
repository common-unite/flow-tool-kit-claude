# Divider

A titled rule between parts of a page, or a plain titled header: Form (Header) placed on the site. With Display as Divider on it takes any of its twelve Divider Styles.

**Maps to:** `header` (Form (Header)) with `displayAsDivider` true. Without it, the same component draws its header card: a plain titled header with its icon, subtitle and rich text (page.json `divider` with `displayAsDivider` left out). The canvas draws either one. It draws through `formSectionDivider`, the same divider FlowToolKit forms use. The preview is the package's own component.

| Prop | Builder property | Values |
| --- | --- | --- |
| `dividerStyle` | Divider Style | `line`, `compact`, `centered`, `label`, `bookmark`, `ornament`, `pill`, `chevron`, `double`, `icon`, `fade`, `tag` |
| `title` | Title | text |
| `subtitle` | Subtitle | text |
| `iconName` | Icon Name | any SLDS icon name, such as `utility:knowledge_base` |
| `richText` | Rich Text | rich text under the divider |
| `topMargin` | Top Margin | `slds-m-top_none` to `slds-m-top_xx-large` |
| `bottomMargin` | Bottom Margin | `slds-m-bottom_none` to `slds-m-bottom_xx-large` |
| `displayAsDivider` | Display as Divider | `true` for a divider; `false` (the default) for the header card |
| `themeOverrideId` | Theme Override Name | a Theme record's QualifiedApiName, to draw it in that theme instead of the default |
| `recordId` | Record Id | the record a Visibility rule reads. A record page binds the page's record; elsewhere a `?recordId=` in the address is used |
| `visibility` | Configure Properties | a Visibility rule that shows or hides it (references/page-json.md in design-to-blocks), saved in `properties` |

The divider's colors follow the site brand. Use it inside a column, between blocks or above a form; don't use it as a block heading, which every block draws itself.

## On LWR

The same component (`FlowToolKit:header`) with the same settings. In an LWR column it is spaced like any other component.
