# Runtime

Where the skills run, how each place signs in to Salesforce, what the skills fetch from the internet, and the optional tools. Every skill follows this page; a skill's own page says only what it needs beyond it. Which of these places a session is in: the claude.ai app is chat, whatever it has, and so is a session that is not sure ([which-surface.md](which-surface.md), Which surface this is).

## Signing in to Salesforce

**A sign-in never comes through the conversation.** Each route below is set up by the person, outside it. No skill asks for, offers or accepts an auth URL, password, token, session id, consumer key or secret, as a question, a choice or an attachment ([org-changes.md](org-changes.md), Never a credential in the conversation).

| Where | How | Never |
|---|---|---|
| Claude Code on your computer | The Salesforce CLI: `sf org login web --alias <org-alias>` once, in a browser on that computer. Then `--target-org <org-alias>` on each command, or the project's saved alias from `flow-tool-kit.json` ([project-config.md](project-config.md)) | |
| Claude Code on the web (a cloud session) | The Salesforce CLI, signed in from a secret in the cloud environment, because the session has no browser. The person stores it in the environment's settings before the session starts; the session never asks for it. Either an SFDX auth URL: in their own terminal, on a computer already signed in, they run `sf org display --target-org <org-alias> --verbose --json` themselves (Claude never runs it), take `sfdxAuthUrl` and save it in the environment's variables as `SFDX_AUTH_URL`; the session runs `echo "$SFDX_AUTH_URL" \| sf org login sfdx-url --sfdx-url-stdin --alias <org-alias> --set-default`. Or a JWT login (`sf org login jwt --client-id <consumer key> --jwt-key-file <key file> --username <user> --instance-url https://<your-domain>.my.salesforce.com --alias <org-alias>`) with the key file written from a secret at the start of the session | `sf org login web`: no browser can open there. Never paste the auth URL or a key into the chat or a project file. Anyone who uses an environment can read its variables, so keep the secret in your own environment, never a shared one, and sign in again when it is revoked |
| claude.ai chat (and voice) | A Salesforce connector added to the account. It reads the org and, after a yes that names the org, changes it: what chat does and how is What chat builds in the org connector standard | The CLI: chat's code sandbox never signs in to an org, whatever it has installed, and a secret has no place to be stored there. Never ask how to sign in from chat. What only a deploy can do, a skill says and hands over |

Without any sign-in, a skill still designs and writes files, marks every Salesforce name it could not check as to be verified, and says what to run once an org is connected.

## What the skills fetch

On Claude Code on the web, choose **Limited** network access, keep **Allow package managers** on (npm and PyPI, for the Salesforce CLI, Playwright and Pillow), and allow these domains. On your computer nothing needs setting up. In claude.ai chat a public FormAssembly form is fetched by the chat's own code first, when it can reach `tfaforms.com`; no other form is fetched from its link: the link is opened in Claude in Chrome, checked first, nobody is asked for a saved page, and the only fallback is a pasted copy of the questions and choices ([which-surface.md](which-surface.md), A form link in chat). For the chat's own code, an Owner adds the organization's website, and `tfaforms.com` for a FormAssembly form, to the domains Claude is allowed to reach ([which-surface.md](which-surface.md), Websites Claude may reach).

| Domains | Fetched by | For |
|---|---|---|
| `*.salesforce.com`, `*.force.com`, `*.site.com`, `*.salesforce-sites.com` | Every skill that reads or deploys to the org; build-site-pages and flow-access-fix for the live site check | The org, its sites and their files |
| `*.formassembly.com`, `*.tfaforms.com`, `*.tfaforms.net` | form-migrate, formassembly-capture | FormAssembly forms and their API |
| `docs.google.com` | form-migrate | A public Google Form |
| `fonts.googleapis.com`, `fonts.gstatic.com` | form-design, design-to-blocks, build-site-pages, brand-kit | Web fonts in the drawings and the headless checks |
| The organization's own website | brand-kit, design-to-blocks | Logos, colors, fonts and wording, read once with the person's agreement |
| `playwright.azureedge.net`, `playwright-akamai.azureedge.net`, `playwright-verizon.azureedge.net` | The headless browser install, once per session | The Chromium download for Playwright 1.47 |

## Optional tools

| Tool | Version | Used by | Without it |
|---|---|---|---|
| Playwright with Chromium (Node) | `playwright@1.47.2`, installed once with `npx -y playwright@1.47.2 install chromium` (or `chromium-headless-shell`) | form-design, design-to-blocks, build-site-pages, brand-kit and flow-access-fix, for headless render checks | The skill skips the render check and says so; the files it writes are the same |
| Pillow (Python) | Any current version, `pip install Pillow` | brand-kit (thumbnails, format conversion, the banner crop), build-site-pages (`asset_files.py convert`) | brand-kit installs it (`python3 -m pip install pillow`) before its picks page and says so; elsewhere images are used as they are and the skill names the steps it skipped. Their tests skip the Pillow cases |
| poppler (`pdftotext`), or the `pypdf` library | Any | form-migrate, for PDF forms | form-migrate's `pdf_text.py --check` first tells a fillable PDF from a flat one with no package at all. A fillable PDF needs pypdf for its own fields: without it the skill stops and offers `pip install pypdf`, and reads only the printed text if the person declines. A flat PDF's text comes from poppler, then pypdf; with neither, it is transcribed by hand into a capture file and marked as hand-authored |
| The Salesforce CLI | Current | Every step that reads or writes the org from Claude Code | Chat uses a connector; with neither, see the last line of the sign-in section |

Every other script is Python 3 standard library only. Nothing needs a local web server, a desktop browser or a tool that runs only on one operating system: browser checks run headless, and a page for review is a file in the project (or an artifact where chat offers one).
