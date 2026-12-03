# Publishing the kit, reading it back, and an older file

The kit's home, how it is found and what to say when it is not: [_shared/standards/brand-kit.md](../_shared/standards/brand-kit.md). This page is the steps.

## Can this session publish one?

It can when it has a tool that creates artifacts (the Artifact tool, or chat's own). Without one, say so in one line and hand over `_brand/<slug>/` as files: the kit works in this project, and it is published the first time a session can. Nothing goes to the org in its place.

**No name is ever typed into a command.** "St. Mary's" ends a quote, and a name can start with a dash. A name goes in a file (written with a file tool), or in a command the script printed, which is already quoted: copy it as it is, with nothing changed but a place marked `<...>`.

## A new kit

1. **Look first.** List the account's artifacts for the title `<Organization> brand kit`. One there already: this is an update (below), or the person says it is another brand with the same name. Never publish a second one by that title without that answer.
2. Run, by itself, with nothing joined to it (its exit code is how a refusal is seen: 1, with the reason):

   ```bash
   python3 scripts/kit_artifact.py publish _brand/<slug>
   ```

   **This is the command in claude.ai chat**, and it prints chat's calls. Only Claude Code, the program on a computer or at claude.ai/code, adds `--claude-code`; a chat that runs commands is still chat. It writes `_brand/<slug>/kit/` (`index.html`, which is the page, `brand-kit.json`, the pictures in `images/`). It refuses a kit that is not confirmed, has a placeholder name, holds a value it may not, or lacks a picture's file.
3. **Publish each printed call as it is**, in order: the files it names, at the path they have under the root it names. In chat a call is one use of the chat's own publish tool with all of those files; `index.html` is the page. They are local files this run wrote: an ordinary artifact, no type, none of them copied from another artifact, because a copy asks the person for permission and the reply stops there.
   **The title goes with every call**, an update too: the run prints it. Give it in the publish tool's title field when it has one; a tool that takes none reads it from the page, or not at all, and step 4 says which. In Claude Code the printed call has `title`, and the page has the same one in its own `<title>`.
4. **Read the title back, before anything is saved.** A publish that worked can still leave the old title, and a kit is found by its exact title. List the account's artifacts, find this link, and write the title the list gives, exactly and nothing else, in `_brand/<slug>/title.txt`, with a file tool. Then the command the run printed:

   ```bash
   python3 scripts/kit_artifact.py title _brand/<slug> --url=<link> --read-from=_brand/<slug>/title.txt
   ```

   The same title: it prints the command that saves the link. Another: it ends with 1, says both titles, and prints the one call that sets it. Make that call, read the list again, write the file again and run this again. Still another, or no call takes a title: tell the person, who renames it in its own title menu, and save the link with the title it has, never with the one it should have.
5. **Save the link** (ftk-start's folder: `python3 _shared/lib/siblings.py ftk-start`, run from this skill's folder): the `set-brand-kit` command step 4 printed, copied as it is, from `<ftk-start folder>/scripts/`, with the org Id in its place. No org known: leave the Id out. In chat, the file stays in the working folder and is given only when the person asks: the next form design canvas carries the kit's link to a later chat, and the kit is found by its title in this account too.
6. Say it in one line, with the link: the kit is in the Claude account that is logged in, private until they share it, and every later form starts from it. Say **once** that a kit made in one Claude organization is seen only there.

A publish that refuses a picture: say which one, and go on with the rest only if the person agrees. The kit file is in the last call, so a kit that could not be finished is never half read.

## An update

1. Read the artifact, and its `brand-kit.json` by its path. Save that file **exactly as it came** (`_brand/<slug>/published.json`): it is `--previous`, for `make_picker.py`, `brandkit.py confirm` and the publish. **Never edit it, and never make a copy with other values**: it is how the publish knows whose kit is there. When it changed since this chat last read it, start from what it says now.
2. `confirm`, with the person's yes to the new summary. The kit takes its folder's name (`_brand/<slug>`), not the old kit's.
3. Run, by itself:

   ```bash
   python3 scripts/kit_artifact.py publish _brand/<slug> --url <link> --previous _brand/<slug>/published.json
   ```

   Read the artifact right before the first call: the version that read gives is the base version the publish asks for. The calls update the same link, set its title and take off the pictures the kit no longer has. Then steps 4 to 6 above, the title first.

**A kit whose title is not `<Organization> brand kit`** (it was renamed, or a rename left the old title): found by its link, say so, and repair it the same way: an update of the kit as it is, which sets the title, then step 4. On the person's yes, like any update.

**Another name there.** A kit of another organization is refused. It says the question to ask: "was <stored name> renamed to <new name>?" On the person's yes, the same command with the `--renamed-from=...` the refusal printed, copied as it is: the name exactly as it is stored. On a no, it is another organization's kit: leave it, and publish this one as a new one. The same for a kit here in `_brand/` (`read` and `older` take `--renamed-from` too).

**What this holds, and what it does not.** The name in the file it is given, and that a file published since the mark was added (`digest`) has not been changed or cut. It cannot see the artifact itself: a file from before the mark, one whose mark was taken off or made again, and another artifact's file are taken for what they say. So the read and the file are yours to keep as they came.

## Read one back

```bash
python3 scripts/kit_artifact.py read <file> [--images <folder>]
```

`<file>` is `brand-kit.json` as read from the artifact by its path, or the kit file a person attached (the text of **The kit file** on its page, in a file of any name). It is checked, every value, and `_brand/<slug>/` gets it. A picture that is missing is listed with its path: read it from the artifact by that path when a step needs it, save it unchanged, and run the command again with `--images` and the folder it is in. A picture whose checksum differs from the kit's is not used. One that is refused (an SVG that is more than a drawing) is said with its reason, and the rest of the kit is used: ask the person for a PNG of it. From another Claude organization the pictures come as files the person attaches.

## An older kit file in an org

org-catalog lists one in `brand_kit.older_files`. Ask once, unless `flow-tool-kit.json` has the answer (`brand_kit.older_file`) or this organization's kit is already an artifact:

> This org has an older brand kit file. Bring it into your Claude account?
> A. Yes, show me what it says first (recommended)
> B. No, leave it

- **No:** `ftk_config.py set-brand-kit <org Id> --older declined`. It is ignored, and never offered again.
- **Yes:** read it, once. Claude Code: `python3 scripts/orgsave.py older-file --org <org-alias> --id <content_version_id> --out _brand/older-kit.json`. In chat, when the connector cannot give a file's text, the person downloads it (Files, Libraries, Asset Library) and attaches it. Then `python3 scripts/kit_artifact.py older _brand/older-kit.json` prints its values and writes nothing. Show them. Only on a yes to them: the same with `--confirmed`, then the pictures' files (`brand_assets.py _brand/<slug> --file logo=<path>`, each one the person has or downloads from that org), publish it as above, and record that org's names: `ftk_config.py set-brand-kit <org Id> --images _brand/<slug>/older-images.json --older brought-in`.

The file in the org is left as it is. The person may delete it in Salesforce afterward. Tell them where it is and no more. It is a private file, so visitors never saw it. A project with an older `_brand/<slug>/brand-kit.json` is brought in the same way, from that file.
