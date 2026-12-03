# Project config: flow-tool-kit.json

One JSON file at the project root that every Flow Tool Kit skill reads. ftk-start writes it (its `scripts/ftk_config.py` reads and writes it the same way in chat and Claude Code); the other skills read it and never ask its questions again. Unknown keys are ignored, so add rather than rename.

A skill that needs an answer the file lacks asks the same single question ftk-start would, and saves the answer here.

```json
{
  "config_version": 1,
  "design_systems": {
    "forms": {"title": "FlowToolKit Forms", "url": "<this account's design system link>", "kit_version": "<shipped kit version>", "installed_on": "2026-01-15"},
    "site_blocks": {"title": "FlowToolKit Site Blocks", "url": "<link>", "kit_version": "<version>", "installed_on": "2026-01-15"}
  },
  "orgs": {
    "00D000000000001EAA": {
      "name": "Riverside Community Garden (sandbox)",
      "alias": "<org-alias>",
      "connector": "Riverside UAT",
      "edition": "paid",
      "edition_source": "asked",
      "audiences": ["guest", "internal"],
      "brand_kit": {"choice": "use", "artifact": "<the brand kit's link>", "title": "Riverside Community Garden brand kit",
                    "images": {"riverside": {"logo": "Riverside_Logo", "banner": "Riverside_Banner"}}, "older_file": "declined"},
      "platforms": {"outbound_funds": true, "nonprofit_cloud": false},
      "catalog": "<path of org-catalog's file>",
      "answered_on": "2026-01-15"
    }
  }
}
```

| Key | Rule |
|---|---|
| `design_systems` | Per claude.ai account, not per org. Only the systems installed so far; Site Blocks only when a site was needed |
| `orgs` | Keyed by the 18-character org Id, because an alias differs between computers |
| `connector` | In claude.ai chat, the Salesforce connector's name as the chat shows it, chosen by the person when more than one is on; every later step reuses it. Any org may be built in, after a yes that names it (`org-connector.md`) |
| `edition` | `paid` or `free`. `edition_source`: `asked` (the person said) or `assumed` (they did not know; paid was used) |
| `audiences` | Any of `guest`, `portal`, `internal` |
| `brand_kit.choice` | `use`, `update`, `new` or `none`: whether forms use the brand kit. `none` only when the person said so, never as a default taken. `use` holds for forms of that kit's organization. Never an answer to org-wide, which is asked for each save and each build |
| `brand_kit.artifact`, `brand_kit.title` | The brand kit's link and title (`brand-kit.md`): an artifact in the Claude organization it was made in. `brand_kit` at the top of the file holds them when no org is known |
| `brand_kit.images` | This org's Asset File names for a kit's pictures, by the kit's slug and then by role, each with its own prefix when it has one. They differ in every org, so they are never in the kit |
| `brand_kit.older_file` | `brought-in` or `declined`: the answer about an older kit file in this org, asked once |
| `platforms` | As org-catalog found them |

In chat, the file stays in the working folder, and the person gets it only when they ask. The design canvas carries a copy of this org's settings to the next chat (its Id, name, edition, audiences, brand kit link and platforms, and this account's design system links; never the alias, connector, catalog or picture names), read back by form-design's `canvas_state.py read`. A copy the person already keeps in a claude.ai Project is still read: org by org, the newer answers win (`answered_on`). In Claude Code it lives in the project folder.
