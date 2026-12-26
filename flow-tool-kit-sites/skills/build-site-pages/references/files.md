# Build Site Pages: files

The scripts and shared helpers this skill runs, and where its tests live.

| File | What it is |
|---|---|
| `scripts/design_to_site.py`, `scripts/site_views.py` | The generator: `page.json` or a block folder to the site's metadata |
| [../../shared/browser/render_check.cjs](../../../shared/browser/render_check.cjs) | The headless render check, and (at its top) how it finds Playwright and Chromium. One shared copy: `flow-tool-kit:build-template` runs the same file |
| `scripts/asset_files.py` | Photos to public Asset Files |
| [../../shared/sf/site_publish.py](../../../shared/sf/site_publish.py), [../../shared/sf/guest_site_setup.py](../../../shared/sf/guest_site_setup.py) | Publish and wait; the guest user's permission sets, sharing rules and publish |
| [../../shared/standards/](../../../shared/standards/) | Naming, documentation, the project config and the brand kit keys |
| `tests/skills/build-site-pages/` (plugin repository only) | `python3 tools/run-skill-tests.py build-site-pages` from the repository root |

## Where it runs

SKILL.md, Where it runs.

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../../shared/standards/which-surface.md), Which surface this is).

| Where | What this skill can do |
|---|---|
| Claude Code, local or on the web, with the Salesforce CLI and Node | Everything: pull the site, generate, deploy, guest access, publish, the headless render check |
| claude.ai chat | Read and check `page.json`, explain what the build will write, convert photos (`scripts/asset_files.py convert` runs in the sandbox), and generate the site files when the person attaches the retrieved site folder as a zip. Say plainly, in one line, that **deploying and publishing need Claude Code**, and hand over the files |

## The Forms plugin's skills

SKILL.md, the opening. **The skills written `flow-tool-kit:<skill>` belong to Flow Tool Kit (Forms)**, the other plugin of the same marketplace: `flow-tool-kit:form-design`, `flow-tool-kit:build-template`, `flow-tool-kit:new-record-page-form`, `flow-tool-kit:build-custom-lwc`, `flow-tool-kit:brand-kit`, `flow-tool-kit:org-catalog`, `flow-tool-kit:flow-access-fix` and `flow-tool-kit:sf-guest-audit`. Load each by that full name with the Skill tool (in chat, read its SKILL.md); a bare name finds nothing, because this plugin holds only the three site skills.

When the session lists none of them, Flow Tool Kit (Forms) is not installed: say so in one line ("Install Flow Tool Kit (Forms) from the same marketplace; Sites uses its form, brand and guest access skills."), build what needs none of them, name each step left waiting for it in the report, and never do that skill's work from memory. Steps left waiting are, for example, a Form Slot with no template or a form's guest access not checked.
