# The brand kit: the org's "<Org> brand" design system

**The brand kit is the "<Org> brand" design system, now and always.** It holds the kit's colors, fonts and pictures, and `brand-kit.json`, the file every skill reads, so every form build for the org picks up its look. One per org, titled **"<Org> brand"**, in the person's own account, namespace the org's initials plus B (`RCGB` for Riverside Community Garden), so it never shares a canvas folder with the org's component library (`RCG`). A design kept for one form only is titled `<Org> <Form or program> design`, namespace the initials plus D. It builds on FlowToolKit Forms: its `tokens.json` uses the Forms token names, so the Forms components draw in the brand when it is linked beside them. The script is `scripts/brand_system.py`; every command is in its header. Where a kit lives and how every skill finds it: [../../shared/standards/brand-kit.md](../../../shared/standards/brand-kit.md).

**It is published when the person confirms the kit** (SKILL.md, step 5), with no question whether to make it, and refreshed only when they ask. No kit web page is ever made. The one other change is a picture the person gives for it in a form chat (section 5): it goes in at once.

## What it holds

| Path in the artifact | What it is |
|---|---|
| `project/brand-kit.json` | The kit, in the shared format: every value the readers take, each picture by its path under `project/` (`assets/Logos/logo.png`) and its checksum, and `digest`. The person's token edits are in it from the next refresh |
| `project/README.md` | For Claude: which picture is for what, the colors and fonts, and that edits are kept |
| `project/tokens.json`, `project/tokens.css` | The brand on the Forms token names (`brand`, `on-brand`, `heading`, `radius-medium`, the `sans` family, the `header-title` and `stacked-title` styles in the heading font) and the brand's own (`accent`, `page-background`, `button-radius`) |
| `project/assets/Logos/` | `logo` (the default), `logo-alternate`, `favicon` |
| `project/assets/Header/` | `header`: the default header across the top of every form, the kit's banner cropped 3:1 |
| `project/assets/Banners/<purpose>/` | One banner per purpose: `form` (the kit's banner, full size), `program` (a program or campaign), `thank-you` (the confirmation page), `email-header`, or any purpose the person names |
| `project/assets/Photos/` | The other site photos the person picked (the kit's tile as `tile`) |
| `project/fonts/` | A font file the person gives; a hosted web font is named in `tokens.json` only |
| `project/brand.json` | What the last refresh wrote (values, each picture's checksum and blob), so an edit made on the page is told apart. Never edited by hand |
| `project/design-system.json` | The index, written last: the title, the namespace, `createdOnFiles`, `lastRefresh`, the org, FlowToolKit Forms as the system it builds on, and each picture's asset record |

Pictures are PNG, JPG or SVG, the kinds the Flow Tool Kit image picker lists, and only ones a reader would take (an SVG that is only a drawing). A slot is `logo`, `logo-alternate`, `favicon`, `header`, `banner/<purpose>` or `photo/<name>`, in small letters with hyphens.

## 1. Can this session publish one?

It can when it has a tool that creates artifacts of the Design System type. Without one, say so in one line and hand over `_brand/<slug>/` as files: the kit works in this project, and it is published the first time a session can. Nothing goes to the org in its place.

**No name is ever typed into a command.** "St. Mary's" ends a quote, and a name can start with a dash. `build` takes the name from the kit; a name goes in a file (written with a file tool), or in a command a script printed, which is already quoted: copy it as it is.

## 2. Find it, or make it

1. List the account's Design System artifacts (every page of the list), save the list as JSON and run `find --artifacts list.json --org "<Org>"`. `use`: read its `project/design-system.json`, `tokens.json`, `README.md`, `brand.json` and `brand-kit.json` into `current/project/`, never a second system. `ask`: list them by title and last change, and ask which. `create`: go on.
2. **An older `<Org> brand kit` page** (`find` names it as `source`): it is only the source. Read its `brand-kit.json` by its path (and its pictures, `images/`, when a step needs them), save it unchanged, run `kit_artifact.py read <file> --images <folder>`, and build from that brand folder. Never create, update or republish a kit page. A page a person saved and attached is read the same way.
3. `build _brand/<slug> --out brand/ --org-id <Id>` (add `--system current/` for one that exists; `--image <slot>=<kit role or file>` puts a picture in a slot, as `banner/thank-you=uploads/thanks.jpg` or `banner/email-header=photos/harvest-day`). It refuses a kit the confirm step did not write, or one changed since. It writes the files and `brand/publish.json`.
4. **Every value is final before it is created.** A wrong color, font or contrast seen now is fixed in the picks, confirmed and built again first. Once the design system exists, a fix is an update to it: say "I corrected the button color in your kit", never "before I save" or "before I save anything". New: create it from the Design System type, titled as `build` printed (`system`), with no files.
5. Every `upload` is already 1 MB or smaller: `build` shrinks a larger PNG or JPEG and refuses an SVG over 1 MB (issue 492). Publish each `upload` as an asset of the system (`asset: true`, all of them in one call), put each returned `/_blob/<id>` in `blobs.json` by its path, then `finish brand/ --blobs blobs.json --system current/`. Send the `write` files (`project/brand-kit.json` goes after its pictures), then `last`, the index in the last call. Say in one line which pictures went in and which purposes are still empty.
6. **Read the title back, before anything is saved.** A kit is found by its exact title. List the account's artifacts, find this link, write the title the list gives, exactly and nothing else, in `_brand/<slug>/title.txt` with a file tool, then run `kit_artifact.py title _brand/<slug> --url=<link> --read-from=_brand/<slug>/title.txt`. The same title: it prints the command that saves the link. Another: it ends with 1 and prints the one call that sets it; still another after it, tell the person, who renames it in its title menu, and save the link with the title it has.
7. **Save the link**: the `set-brand-kit` command step 6 printed, from ftk-start's `scripts/` (`python3 ../../shared/lib/siblings.py ftk-start`), with the org Id in its place, or none when no org is known. Say it in one line, with the link: the kit is saved in Claude, private to them until they share it, and every later form starts from it. Say nothing else about who can see it: another account or organization comes up only when a kit cannot be found.

A read of another org's system stops (exit 3); a system with no `brand.json` is not one this skill made: ask which to use. **Another organization's name** in a kit here is refused by `read`, with the question to ask ("was <stored name> renamed to <new name>?"); on the person's yes, the same command with the `--renamed-from=...` it printed. A refresh from a renamed kit takes the new title, and step 6 sets it.

## 3. Refresh, only when asked

"Refresh our brand" reads the website again and takes any new uploads, through the skill's steps 1 to 4 (`--previous` is the system's `project/brand-kit.json` as it was read), then section 2 with `--system current/`. Only what changed is written. **What the person changed on the page is kept**: a token they edited, added or deleted, a picture they replaced or deleted, an asset group or key they added, and the README when they edited it (what the page adds below its notes is kept too). `build` lists each in `kept`: say them in one line. `brand-kit.json` takes the edited tokens that are values a kit may hold; a picture replaced on the page keeps its path without the old checksum, one deleted there has no file.

## 4. Read it back

```bash
python3 scripts/kit_artifact.py read <file> [--images <folder>]
```

`<file>` is the system's `project/brand-kit.json` read by its path, or a kit file a person attached. It is checked, every value, and `_brand/<slug>/` gets it. A missing picture is listed with its path under `project/`: read it by that path when a step needs it, save it unchanged, and run again with `--images` and the folder. A picture whose checksum differs is not used; one refused (an SVG that is more than a drawing) is said, and the rest of the kit is used. Read files by their path, never copy them from the artifact: a copy asks for permission and the reply stops.

**An older kit file in the project** (from before the kit was in Claude) is brought in only when the person asks: `kit_artifact.py older <file>` prints its values and writes nothing. Only on a yes to them: the same with `--confirmed`, then section 2. **Nothing looks for an older kit file in a Salesforce org, and nothing offers one:** the brand kit lives in Claude.

## 5. Editing it in chat

A picture the person gives for it ("use this for the thank-you page") goes in at once, with no website read: `build --out brand/ --org "<Org>" --system current/ --image banner/thank-you=<the upload>`, then section 2's step 5. The tokens and `lastRefresh` stay as they are.

## 6. Every form build, when the org has one

Found by its title and used on the person's yes, as the standard says (Finding a kit and reading it; A new design with no brand named), and said in one line by its title:

- **On the canvas**: `link-canvas design/project/canvas.json --system current/ --url <its link>` links it beside FlowToolKit Forms (and the component library, when the org has one; four systems at most). A redraw keeps it.
- **In the plan**: `plan-style --system current/ --plan-dir _forms/<slug> --org <org Id> --url <the system's link>` prints the `style`, `assets`, `images`, `brand_board` and `images_from_kit` keys (the kit's pictures, which a canvas copies from the system in one `copy_asset` call: never the kit's own blob url or the website's address), as `brandkit.py plan-style` does for a kit: the default header is the banner, the default logo the logo, and the person's edited colors win.
- **Other pictures by purpose**: the README says which file is for what; the thank-you image goes on the confirmation page and the email header on the emails, when the build has them.
