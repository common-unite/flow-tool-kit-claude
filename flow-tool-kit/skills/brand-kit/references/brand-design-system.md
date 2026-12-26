# Publishing the brand design system

The kit is one Design System artifact per organization, titled **"<Org> brand"**, in the person's own account, built on FlowToolKit Forms: its `tokens.json` uses the Forms token names, so the Forms components draw in the brand when it is linked beside them. A design kept for one form is titled `<Org> <Form or program> design`. `scripts/brand_system.py` builds it, and each command is in its header.

**Contents**
- What it holds
- 1. Can this session publish one?
- 2. Find it, or make it
- 3. Refresh, only when asked
- 4. Read it back
- 5. Editing it in chat
- 6. In a form build

## What it holds

| Path in the artifact | What it is |
|---|---|
| `project/brand-kit.json` | The kit, the file every skill reads: each value, each picture by its path under `project/`, and its checksum |
| `project/README.md` | Which picture is for what, the colors and the fonts |
| `project/tokens.json`, `project/tokens.css` | The brand on the Forms token names, and its own (`accent`, `page-background`, `button-radius`) |
| `project/assets/Logos/` | `logo` (the default), `logo-alternate`, `favicon` |
| `project/assets/Header/` | `header`: the kit's banner cropped 3:1, across the top of every form |
| `project/assets/Banners/<purpose>/` | One banner per purpose: `form`, `program`, `thank-you`, `email-header`, or any the person names |
| `project/assets/Photos/` | The other photos the person picked (the kit's tile as `tile`) |
| `project/fonts/` | A font file the person gives; a hosted web font is only named in `tokens.json` |
| `project/brand.json`, `project/design-system.json` | What the last refresh wrote, and the index. The script writes both |

A slot is `logo`, `logo-alternate`, `favicon`, `header`, `banner/<purpose>` or `photo/<name>`.

## 1. Can this session publish one?

It can when it has a tool that creates artifacts of the Design System type. Without one, say so in one line and hand over `_brand/<slug>/` as files: the kit works in this project, and is published the first time a session can. Nothing goes to the org in its place.

## 2. Find it, or make it

1. **Find.** List the account's Design System artifacts (every page of the list), save the list as `list.json` and run the `find` command `start` printed:
   - `use`: read its `project/design-system.json`, `tokens.json`, `README.md`, `brand.json` and `brand-kit.json` into `current/project/`.
   - `ask`: list them by title and last change, and ask which.
   - `create`: go on. An older `<Org> brand kit` page may come with it as `source`: it is only read, never updated. Save its `brand-kit.json` unchanged and run `kit_artifact.py read <file> --images <folder>`; for an update, give `make_picker.py` the kit it wrote as `--previous`. A page a person saved and attached is read the same way.
2. **Build,** with the command `confirm` printed, and `--org-id <Id>` when the org is known. It writes the files and `publish.json` into the `--out` folder.
   - `--system` is only in an update's: a design for one form is a system of its own, and one built over another is refused.
   - `--image <slot>=<file>` puts a picture for a purpose in its slot (`banner/thank-you=uploads/thanks.jpg`). The kit's own pictures (the logos, the favicon, the header and form banner, the tile, a photo) are picks, never an `--image`: it is refused, with the commands. One that is not here stops `build`, with the command that takes its file.
   - `--font "<Family>=<file>"` puts in a font file the person gave.
3. **Fix every value first.** A wrong color, font or contrast seen now is fixed in the picks, confirmed and built again before the system is created. After that a fix is an update to it: say "I corrected the button color in your kit", never "before I save".
4. **Publish, in the order `publish.json` has.**
   - New: create it from the Design System type, titled as `build` printed (`system`), with no files.
   - Send each `upload` as an asset of the system (`asset: true`, all in one call) and put each returned `/_blob/<id>` in `blobs.json` by its path, in the shape `build` printed (`{}` when there is nothing to upload).
   - Run the `finish` command `build` printed, then send the `write` files (`project/brand-kit.json` after its pictures), and `last` in the last call.
   - Say in one line which pictures went in and which purposes are still empty, and each line of `say` (a file the person gave in place of one that could not be read).
5. **Read the title back, before anything is saved**, because a later chat finds the kit by its exact title. List the account's artifacts, find this link, write the title the list gives, and nothing else, in `_brand/<slug>/title.txt` with a file tool, and run `kit_artifact.py title _brand/<slug> --url=<link> --read-from=_brand/<slug>/title.txt`. It prints the command that saves the link, or the one call that sets the title first.
6. **Save the link** with the `set-brand-kit` command step 5 printed, from ftk-start's `scripts/` (`python3 ../../shared/lib/siblings.py ftk-start`), with the org Id in its place, or none when no org is known.
7. **Give the person the link**, in one line: the kit is saved in Claude, private to them until they share it, and every later form starts from it. Say nothing else about who can see it.

**Another organization's name** in a kit here is refused, with the question to ask ("was <stored name> renamed to <new name>?"). On the person's yes, run the same command with the `--renamed-from=...` it printed. A refresh from a renamed kit takes the new title, and step 5 sets it.

## 3. Refresh, only when asked

"Refresh our brand" reads the website again and takes any new uploads, through the skill's steps 1 to 4 (`--previous` is the system's `project/brand-kit.json` as it was read), then section 2 with `--system current/`. Only what changed is written, and what the person changed on the page is kept unless the draft listed a change of it: say what `build` lists in `kept`, in one line. When the page changed after the draft, `build` refuses and prints the command for a new draft.

**A note the person asks for** goes in the system's `README.md`, below its line `<!-- end of the brand notes`. Take `brand/project/README.md` when `build` wrote one, else a copy of `current/project/README.md`, add the note below that line, and send it with the `write` files. A refresh writes only above the line, and leaves the file alone when the part above was edited (`kept` says so).

## 4. Read it back

```bash
python3 scripts/kit_artifact.py read <file> [--images <folder>] [--brands <folder>]
```

`<file>` is the system's `project/brand-kit.json` read by its path and saved unchanged, or a kit file a person attached. Every value is checked, and `_brand/<slug>/` gets the kit (`--brands` is another place than `_brand`). A file that is not as a publish wrote it is read for its values and never published: the run prints the command that drafts the whole of it. For a picture it lists as missing, read that path when a step needs it, save it unchanged, and run again with `--images`. Say which picture it refuses; the rest of the kit is used.

Read files by their path, never copy them from the artifact: a copy asks for permission and the reply stops.

**An older kit file in the project** is brought in only when the person asks: `kit_artifact.py older <file>` prints a draft of the whole of it with one question, and makes no kit. Go on as with any draft (SKILL.md, step 3): only a plain yes saves it. Then section 2. **Nothing looks for an older kit file in a Salesforce org, and nothing offers one:** the brand kit lives in Claude.

## 5. Editing it in chat

**A picture for a purpose** ("use this for the thank-you page") goes in at once, with no website read: `build --out brand/ --org "<Org>" --system current/ --image banner/thank-you=<the upload>`, then section 2's step 4.

**Another logo, header, banner, tile or photo** is a change of the kit: a pick (`--set logo=<the upload>`), a draft and the person's yes, by the commands `build` prints when it refuses it.

## 6. In a form build

On the person's yes to using it:

- **On the canvas:** `link-canvas design/project/canvas.json --system current/ --url <its link>` links it beside FlowToolKit Forms and the component library.
- **In the plan:** `plan-style --system current/ --plan-dir _forms/<slug> --org <org Id> --url <the system's link>` prints the `style`, `assets`, `images`, `brand_board` and `images_from_kit` keys. `--config` is the project config when it is not `flow-tool-kit.json` here. Copy every key as printed: a canvas copies the pictures from the system in one `copy_asset` call, and does not load a blob url or the website's address.
- **Other pictures by purpose:** the thank-you image goes on the confirmation page and the email header on the emails, when the build has them.
