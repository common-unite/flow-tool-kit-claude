# Tabs

A set of tabs in a column, each holding its own components: blocks, rich text, a Form Slot.

**Maps to:** Tab Layout (`forceCommunity:tabLayout`), the tabs component Builder offers now. The retired Tabs (`forceCommunity:tabset`, shown in Builder as "Tabs (Deprecated)") is never written. Drawn with the markup and theme styles an Aura site renders (captured from the Testing CS site), not the SLDS Tabs blueprint, because that is what Aura draws.

| Prop | Builder setting | Notes |
| --- | --- | --- |
| `tabs` | Tabs | `[{ tabName, tabKey }]`, stored in `tabsetConfig.tabs`. `tabKey` is `tab1`, `tab2` and so on. |
| `activeTab` | (the tab that opens first) | A `tabKey`. Default the first tab. |
| `useOverflowMenu` | Show overflow menu | Stored with the component, but it does not decide the More menu on an Aura site (see Notes). |
| children | (each tab's region) | One child per tab, in order. Wrap a tab with several components in a `React.Fragment`. |

## Notes
- On the site each tab is a region; the active tab underline and label colors come from the theme.
- With two tabs or more, names that do not fit the row go into a More menu, whatever `useOverflowMenu` says: the open tab stays, the others are kept in order while they fit, and More lists the rest. The row is fitted again when its width changes. On a phone four names are usually two and More.
- A name takes at most 30% of the row, on a phone too; a longer one is cut with an ellipsis.
- In a narrow column (the 4 of an 8/4) the labels run out of room fast; keep them to one or two words.
- Clicking a tab in the preview switches it, as on the site.

## On LWR

Tabs on LWR is `dxp_layout:tabs`, drawn as Testing LWR renders it at Builder's default settings: bold active label over a brand underline, a thin line under the bar.

- `tabsetConfig` is stored as a JSON string, and each tab's region is named by its `tabKey`.
- Every tab is drawn on the page; the inactive ones are hidden until chosen.
- `useOverflowMenu` is Aura's name; LWR's setting is Enable Overflow Menu (`enableOverflowMenu`), off by default.
- Components inside a tab are not spaced by the column's component spacer. When the page is built, each one gets a small Style panel padding (0.5rem top and bottom, 0.75rem left and right) so it clears the tab edges; the preview does not draw it. Aura's Tab Layout has no padding setting.
