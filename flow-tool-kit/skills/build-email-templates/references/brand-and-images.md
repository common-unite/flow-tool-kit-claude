# Brand, letterhead and images

Every email of an organization shares one letterhead: the brand bar with the logo and the organization's name, an optional banner photo, a 16px body, one button, and a footer with the tagline and contact details. It is the same markup form-design draws on the review canvas, so what was reviewed is what is deployed.

## Where the look comes from (first match wins, key by key)

1. The plan's own `style`, `assets` and `emails.letterhead` (form-design wrote them from the brand kit the person chose).
2. The brand kit's `brand-kit.json`, read from its artifact ([../../shared/standards/brand-kit.md](../../../shared/standards/brand-kit.md)): `colors` (`primary`, `heading`, `background`), `fonts` (`body`, `heading`), `style` (`cornerRadius`, `buttonRadius`, `headingWeight`), `images.logo.alt` and `brandName`. Pass it with `--brand`. It has no name for the logo or banner, because the name differs in every org: those come from the plan's `assets`, or from `flow-tool-kit.json` for this org (found above the plan, or `--config`). One this org does not have yet is a warning, and is left out.
3. The org's Default Logo and its alt text, from the catalog's Form Style defaults. Never the org's Brand color, Font or Heading font: a form built without a brand kit has its own look, and its emails, which have no Form Theme, a plain one (blue and Arial, or its plan's style), even after a brand was saved for the whole org, so its emails wear that look too.
4. Flow Tool Kit's neutral palette, the same one form-design falls back to. No brand kit is fine.

`style` keys: `brand` (the bar and button), `heading_color` (headings and footer), `background` (around the card), `font`, `heading_font` (or the full `font_css`, `heading_font_css`), `Corner radius` (the card, and the button unless `button_radius` is set), `heading_weight` (the organization's name and the heading).

Without them: 8px and 600. **The accent color is not used in an email.** The letterhead has two colored areas, the brand bar with the button and the footer, and both hold white text; a kit's accent is for highlights and dividers, no email has either, and nothing holds it to a contrast. A strip of it would also change the look of every email the organization has already. White text sits on `brand` and `heading_color`, so both need at least **4.5:1** contrast with white; the build warns below that and the fix is a darker shade in the plan's style.

## Images: Public Asset Files only

A mail client loads an image from the open internet, without signing in. The address that works is a **Public Asset File**'s:

```
<My Domain URL>/file-asset-public/<asset name>?oid=<org Id>
```

- `<My Domain URL>` is the org's address up to `.my.salesforce.com` (in a sandbox it includes the sandbox name). In Claude Code, `sf org display --target-org <org-alias>` shows it as the Instance Url (take that line only; never repeat the rest, which can hold an access token). In chat, `chatemail.py all` with short answers takes it from the form's own banner address, and asks the person (Setup, My Domain) only when the form has none.
- `<asset name>` is the Asset File's name. A packaged asset carries the namespace (`FlowToolKit__Background_Forest_Sunbeams`); the bare name redirects and draws nothing. The build adds it from the asset's NamespacePrefix.
- The asset must be visible to external users (`IsVisibleByExternalUsers`). The build refuses one that is not.
- The address contains the org's own domain and Id, so a template built for a sandbox shows the sandbox's images. **Build again for each org**, from that org's context, before deploying there.

Put new images in the Asset Library first: in Claude Code brand-kit does this, asked first, as Public Asset Files (load `flow-tool-kit:brand-kit` with the Skill tool). Chat never uploads pictures: in chat, brand-kit's save (read its SKILL.md) gives the person the steps to upload them as Asset Files by hand, with the names the emails look for. Then read them for the org context:

```sql
SELECT DeveloperName, NamespacePrefix, IsVisibleByExternalUsers FROM ContentAsset
```

`emailbuild.py check-images build.json` fetches each address and fails unless it answers with an image. It needs network access to the org's domain: run it in Claude Code; in chat, the test email is the check.

Never point an email image at a Lightning or site address (`/sfsites/c/file-asset/...`, `lightning.force.com`) or at a static resource: those need a signed-in session or a site, and the image is blank in the inbox. An image already on the organization's public website can be used as a full `https://` address in `assets`; the build accepts it with a warning. It disappears from every email, the ones already sent too, if that website moves or removes it: the preview, the template's description and chat's question say so, and so do you.

## Letterhead keys (`emails.letterhead`)

| Key | What it is |
|---|---|
| `org` | The organization's name in the brand bar |
| `logo_alt`, `banner_alt` | Alt text for the logo and banner |
| `tagline` | One line in the footer |
| `address`, `email`, `site`, `site_label` | Footer contact details; `site_label` is the link text |

Keep the letterhead identical across an organization's forms. A shared Save Progress template is only shared when its letterhead matches in every plan; the build says so when it does not.
