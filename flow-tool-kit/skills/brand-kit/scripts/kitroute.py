"""The way to a confirmed kit, one step after another: `brandkit.py start` and `brandkit.py confirm` (issue 788).

Every run prints the next command with everything in it, and every refusal says what is missing and prints the command that goes on.
`confirm` asks whose a new kit is (a saved one says it), shows the draft with one question, and saves only when the person's reply to it is
a plain yes: `--their-words`, with the draft's id, read by the plugin's one rule (plainyes.py). The id is made from every value the save
writes, so a draft that changed is shown again. What no script here can see is whether the chat showed the draft, or whether the
person typed those words.
"""
import hashlib
import json
import pathlib
import re
import shlex
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # found under python3 -I too
import brandkit  # noqa: E402
import brandvalues  # noqa: E402
import kitupdate  # noqa: E402
import plainyes  # noqa: E402  shared: the one rule for a yes
import siblings  # noqa: E402
import theirreply  # noqa: E402
SHOWN = "picker-shown.json"  # the link of the picker the person was given, beside it; a new picker takes it away
ASKED = "draft-shown.json"  # the id of the draft whose question is open, and each reply to it that was no plain yes
STARTED = "organization.json"  # whose folder it is, written by start
SAVED_COPY, SAVED_RECEIPT = "saved-kit.json", "saved-confirmed.json"
ANSWERED = "answered.json"  # whose it is, said before the picks are made again: the next run of make_picker.py prints it back, once
PICKED = ("picker", "recommendations", "numbers")  # picks.json's `from`: the picker page, or `brandkit.py picks`
NAME_OPTIONS = ("--org", "--design", "--name")
SYSTEM_FILES = ("design-system.json", "tokens.json", "README.md", "brand.json")
Stop = brandkit.Stop


# ---- commands and names ---------------------------------------------------------------------------------------------------

CONNECTED = "An org is connected when a Salesforce connector is in this chat's tools, used so far or not, or this project works with an org. A project with no flow-tool-kit.json says nothing about it."
NO_AND_MORE = re.compile(r"(?:no|nope|not|don'?t|do not|leave)\b", re.I)


def script(name, *parts):
    """One command to print: this skill's script by its path, each part quoted for the shell."""
    return " ".join(["python3", shlex.quote(str(HERE / name)), *(shlex.quote(str(p)) for p in parts)])


def near(path):
    """A path as a command prints it: from the working folder when it is in it."""
    path = pathlib.Path(path).resolve()
    return path.relative_to(pathlib.Path.cwd()) if pathlib.Path.cwd() in path.parents else path


def names_joined(argv):
    """The arguments with each name read from its file when it is given as @file. A name that starts with a dash, apart from its option, is
    refused with the command written right."""
    out = list(argv)
    for n, part in enumerate(argv[:-1]):
        if part in NAME_OPTIONS and re.match(r"-(?!-[a-z]+(?:=|$))", argv[n + 1]):
            right = [*argv[:n], f"{part}={argv[n + 1]}", *argv[n + 2:]]
            raise Stop(f"A name that starts with a dash is joined to {part} with =. Run:\n  " + script("brandkit.py", *right))
    for n, part in enumerate(out):
        option, joined, value = part.partition("=") if part.startswith("--") else ("", "", part)
        named = (joined and option in NAME_OPTIONS) or (n and out[n - 1] in NAME_OPTIONS)
        if value.startswith("@") and named:
            file = pathlib.Path(value[1:])
            if not file.is_file():
                raise Stop(f"{value}: there is no such file. Write the name in {value[1:]} with a file tool, and run the same command again:\n  " + script("brandkit.py", *argv))
            value = file.read_text(encoding="utf-8-sig").strip()
            out[n] = option + joined + value
        why = named and value and not value.startswith("--") and brandvalues.text_problem(value, brandvalues.MAX_NAME)
        if why:
            raise Stop("A name is one line of plain text, with no < > { } in it. Ask the person for it, or put it right"
                       + (f" in {part.partition('@')[2]}, and run the same command again:\n  " + script("brandkit.py", *argv) if "@" in part else ", and run the command again with it."))
    return out


# ---- the folder --------------------------------------------------------------------------------------------------------------

def same_name(one, other):
    return " ".join(str(one or "").split()).casefold() == " ".join(str(other or "").split()).casefold()


def read_json(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def slug_of(name):
    """A name as a folder; one with no letter from a to z and no digit is told apart by a short mark of the name."""
    return brandkit.slugify(name) if re.search(r"[a-z0-9]", str(name).lower()) else f"brand-{mark(name)}"


def mark(name):
    return hashlib.sha256(" ".join(str(name).split()).casefold().encode()).hexdigest()[:8]


def free_folder(brands, base, name, design=None):
    """`base`, unless that folder is another organization's or another form's: then `base` with a mark of this one's name."""
    kit, started = read_json(pathlib.Path(brands) / base / "brand-kit.json"), read_json(pathlib.Path(brands) / base / STARTED)
    owners = [(k.get("brandName") or k.get("name"), k.get("design")) for k in (kit, started) if k.get("brandName") or k.get("name")]
    if not owners or any(same_name(n, name) and same_name(d, design) for n, d in owners):
        return base
    return f"{base[:60].strip('-')}-{mark(f'{name} {design}' if design else name)}"


def folder_name(brands, name, design=None, previous=None, gathered=None):
    """The brand folder's name, which is the kit's slug. The kit that exists keeps its own; a new one's comes from the organization's
    name; a design for one form has its own beside it. Never chosen by hand."""
    previous = previous or {}
    if previous.get("slug") and same_name(previous.get("design"), design):
        return previous["slug"]
    if previous.get("slug") and not previous.get("design"):
        base = previous["slug"]
    elif not previous and gathered and (gathered / STARTED).is_file():
        base = gathered.name
    else:
        base = free_folder(brands, slug_of(name), name)
    return free_folder(brands, f"{base[:39].strip('-')}-{slug_of(design)[:40].strip('-')}", name, design) if design else base


def saved_kit(path, again):
    """The kit an update starts from. Raises Stop with the way on."""
    if not pathlib.Path(path).is_file():
        raise Stop(f"The saved kit is not at {path}. Read it from its design system again (project/brand-kit.json, by its path), save it there, then run:\n  {again}")
    kit = brandkit.load(path)
    problems = brandvalues.problems(kit)
    if problems:
        raise Stop("the previous kit cannot be used:\n" + "\n".join(problems) + f"\nRead it from its design system again, unchanged, into {path}, then run:\n  {again}")
    return kit


def start(org, site=None, program=None, previous_file=None, brands="_brand"):
    """The lines `start` prints, and the folder it makes. Raises Stop with what to ask and the command that goes on."""
    options = [*([f"--site={site}"] if site else []), *([f"--program={program}"] if program else [])]
    kept = [f"--previous={previous_file}"] if previous_file else []
    previous = saved_kit(previous_file, script("brandkit.py", "start", *options, *kept)) if previous_file else None
    if previous and org and not same_name(org, previous.get("brandName")):
        raise Stop(f"The saved kit is {previous.get('brandName')}'s, and the name given is {org}. Ask the person which it is, and run one of these.\n"
                   f"It is {previous.get('brandName')}'s kit, or {org} is its new name (they change it in the picker):\n  " + script("brandkit.py", "start", *options, *kept)
                   + f"\n{org} is another organization, with a kit of its own:\n  " + script("brandkit.py", "start", f"--org={org}", *(options or ["--site=<its main website>"])))
    org = (org or (previous or {}).get("brandName") or "").strip()
    site = site or (previous or {}).get("source")
    if not org or not site and not previous:
        raise Stop("Ask the person for " + " and ".join(x for x, there in (("the organization's name", org), ("its main website", site)) if not there)
                   + f". That reply opens with this line, by itself: {siblings.version_line()}\nThen run:\n  "
                   + script("brandkit.py", "start", f"--org={org or '<name>'}", f"--site={site or '<website>'}", *([f"--program={program}"] if program else []), *kept))
    folder = pathlib.Path(brands) / folder_name(brands, org, (previous or {}).get("design"), previous)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ANSWERED).unlink(missing_ok=True)  # said of an earlier draft, which was left
    (folder / STARTED).write_text(json.dumps({"name": org, **({"design": previous["design"]} if (previous or {}).get("design") else {}), "site": site}, ensure_ascii=False) + "\n", encoding="utf-8")
    crawl = folder / "site-crawl.json"
    lines = [f"Your first reply in this chat opens with this line, by itself, before anything else you say: {siblings.version_line()}",
             f"The brand's folder, for every command: {folder}"]
    if previous:
        lines += [f"An update of version {previous.get('version')}: what the kit has stays, unless the person changes it.",
                  f"Your first reply says which kit this is, \"{brandkit.title(previous)}\". Other kits are in the account: it names them too (\"You also have <its title>.\"), and gives no reason for the pick that the person did not give. "
                  "They named none, and there is more than one: ask which first, by their titles, never one you worked out."]
        if in_a_system(previous_file):
            lines += ["They named what to change (a color, the corners, a font): no website and no picker. Run this, and go on with what it prints:",
                      "  " + script("make_picker.py", folder, "--no-page", *kept), "They want to look at the website or choose again:"]
    else:
        lines += ["1. Look for the kit that exists: its link in flow-tool-kit.json, else list the account's artifacts, save the list as list.json and run",
                  "  " + script("brand_system.py", "find", "--artifacts", "list.json", f"--org={org}"),
                  "  Found: read its files into current/project/ and run this, which updates it. None: go on.",
                  "  " + script("brandkit.py", "start", *options, "--previous=current/project/brand-kit.json")]
    if previous:
        lines.append(f"The website {'cannot be reached, or they do not want it read' if site else 'is not in the kit, and nobody knows it'}: go to {2 if site else 'the picker'}, which is then made from the saved kit alone.")
    if not site:
        return [*lines, "Make the picker. It prints how to show it:", "  " + script("make_picker.py", folder, "--chat", *kept), "They know the website, and want it read:", "  " + script("brandkit.py", "start", "--site=<website>", *kept)]
    lines += [f"{'1' if previous else '2'}. Read the website. In chat with Claude in Chrome: references/site-scan-chat.md. In Claude Code, and in chat when the person chose to go without Chrome:",
              "  " + script("site_crawl.py", site, *([f"--program={program}"] if program else []), f"--name={org}", f"--out={crawl}"),
              "  " + script("site_styles.py", f"--crawl={crawl}", f"--out={folder / 'site-styles.json'}"),
              "  " + script("make_site_copy.py", crawl, folder / "site-copy.md"),
              f"{'2' if previous else '3'}. Make the picker, with the tone you read in site-copy.md. It prints how to show it:",
              "  " + script("make_picker.py", folder, "--chat", *kept) + ' --tone="<adjectives>"']
    return lines


# ---- confirm -----------------------------------------------------------------------------------------------------------------

def question(heading, org):
    """A question's own words, from the page that holds them (references/confirming.md)."""
    page = (HERE.parent / "references" / "confirming.md").read_text(encoding="utf-8").split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
    return "\n".join("  " + x[2:] for x in page.splitlines() if x.startswith("> ")).replace("<Organization>", org)


def system_folder(previous_file):
    """The folder of the design system the saved kit was read from, or None: an older kit page, or a file a person attached."""
    folder = pathlib.Path(previous_file).resolve().parent if previous_file else None
    return folder.parent if folder and folder.name == "project" else None


def in_a_system(previous_file):
    """The saved kit was read from its design system: what an update goes onto."""
    system = system_folder(previous_file)
    return bool(system and (system / "project" / "design-system.json").is_file())


def not_vouched_for(previous_file):
    """Why nothing here shows that a person said yes to this kit's values, as one sentence; None when its publish or its confirm step does."""
    file = pathlib.Path(previous_file).resolve()
    kit, receipt = read_json(file), read_json(file.with_name(SAVED_RECEIPT if file.name == SAVED_COPY else brandkit.RECEIPT))
    if kit.get("digest") and kit["digest"] == brandkit.digest_of(kit):
        return None
    if receipt.get("from") in ("picks", "artifact") and receipt.get("mark") == brandkit.confirmation_mark(kit):
        return None
    return ("The kit's file was changed after it was published, and not on its page, so this lists the whole kit and not only what changes." if kit.get("digest") else
            "The kit's file does not show that anyone said yes to it (an older version of this plugin made it, or it was written by hand), so this lists the whole kit and not only what changes.")


def saved_copy(folder, previous_file):
    """The saved kit's file, absolute. One in this brand's own folder (kit_artifact.py read) is where the new kit is written, so it is
    kept beside it under another name first."""
    file, copy = pathlib.Path(previous_file).resolve(), pathlib.Path(folder).resolve() / SAVED_COPY
    if file == copy.with_name("brand-kit.json"):
        copy.write_bytes(file.read_bytes())
        receipt = copy.with_name(brandkit.RECEIPT)
        copy.with_name(SAVED_RECEIPT).write_bytes(receipt.read_bytes() if receipt.is_file() else b"{}")  # the new kit's takes its place
        return copy
    return file


def saved_now(previous_file, again):
    """(the saved kit with what was changed on its page since, {value changed there: the saved one}). Of a kit in no design system, the
    file as it is."""
    import brand_system  # it imports brandkit
    kit, system = saved_kit(previous_file, again), system_folder(previous_file)
    if not system or not (system / "project" / "brand.json").is_file():
        return kit, {}
    return brand_system.page_kit({**brand_system.read_system(system), "kit": kit})


def kit_mark(kit):
    return hashlib.sha256(json.dumps(kit, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def answered(folder):
    """Whose it is, as `confirm` was told before it had the picks made again. Good for one run."""
    file = pathlib.Path(folder) / ANSWERED
    try:
        said = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    file.unlink()
    return [x for x in said if isinstance(x, str) and x.startswith(("--whose=", "--design="))] if isinstance(said, list) else []


def set_aside(picks_file):
    """The picks under another name, so no later draft carries them. The name, or None when there were none."""
    file = pathlib.Path(picks_file)
    if not file.is_file():
        return None
    number = next(n for n in range(1, 10_000) if not file.with_name(f"picks-older-{n}.json").exists())
    return file.rename(file.with_name(f"picks-older-{number}.json")).name


def md5(path):
    return hashlib.md5(pathlib.Path(path).read_bytes()).hexdigest() if path and pathlib.Path(path).is_file() else None


class Route:
    """One `confirm` run: what was given, and the commands that go on from it."""

    def __init__(self, a):
        self.a, self.candidates_file, self.picks_file = a, pathlib.Path(a.candidates), pathlib.Path(a.picks)
        self.gathered = self.candidates_file.resolve().parent
        self.notes, self.picks = [], {}

    def command(self, *more, picker=False, as_found=True):
        """`confirm` again, with what every run needs, whose it is among it once the person said so."""
        a = self.a
        more = more if any(x.startswith("--whose=") for x in more) else (*self.answers(), *more)
        return "  " + script("brandkit.py", "confirm", near(self.candidates_file), near(self.picks_file), *([f"--previous={near(self.previous_file)}"] if self.previous_file else []),
                             *(["--as-found"] if a.as_found and as_found else []), *([f"--picker={a.picker}"] if picker and a.picker else []), *more)

    def picks_command(self, *more):
        return "  " + script("brandkit.py", "picks", near(self.candidates_file), "--out", near(self.picks_file), *more)

    def remake(self, *options):
        """The command that makes the picks again. It prints a `confirm` of its own, which must carry whose it is too."""
        if self.a.whose and self.gathered.is_dir():
            (self.gathered / ANSWERED).write_text(json.dumps(self.answers(), ensure_ascii=False) + "\n", encoding="utf-8")
        return script("make_picker.py", near(self.gathered), *options)

    def read(self):
        a = self.a
        self.previous_file = a.previous
        if not self.candidates_file.is_file():
            raise Stop(f"{self.candidates_file} is not there: the picker was not made. Run:\n  " + self.remake("--chat", *([f"--previous={a.previous}"] if a.previous else [])))
        self.candidates = self.json(self.candidates_file, "Make the picker again:\n  " + self.remake("--chat", *([f"--previous={a.previous}"] if a.previous else [])))
        made_with = self.candidates.get("previousFile")
        if a.previous and made_with and pathlib.Path(made_with).name == SAVED_COPY and pathlib.Path(a.previous).resolve() == self.gathered / "brand-kit.json":
            a.previous = made_with  # that file may be the new kit by now
        self.previous_file = a.previous or made_with
        self.previous, self.edits = saved_now(self.previous_file, self.command().strip()) if self.previous_file else (None, {})
        self.whole_system()
        if self.previous and (self.candidates.get("defaults") or {}) and self.candidates.get("kitMark") != kit_mark(self.previous):
            again = f"--previous={near(self.previous_file)}"
            raise Stop("The picker was not made from this saved kit as it is now, so it does not show what the kit has.\n"
                       + ("" if not in_a_system(self.previous_file) else "They named the change in this chat: they need no picker, and none is published. Run these three, with the change in the second, and show the draft the last one prints:\n  "
                       + self.remake("--no-page", again) + "\n" + self.picks_command("--numbers=") + " --set=<key>=<value>\n" + self.command() + "\n")
                       + "They choose in the picker: make it again, publish it and give its link before any draft:\n  " + self.remake("--chat", again))
        self.see_picker()
        self.picks = self.json(self.picks_file, "Read the document the picker saved into it again, as it came. On \"go with your recommendations\" run:\n" + self.picks_command("--numbers=")
                               + "\nThen run:\n" + self.command())
        by_page = self.by_page()
        if self.picks.get("of") != brandkit.candidates_mark(self.candidates) and (self.picks.get("of") or by_page or (self.gathered / "brand-picker.html").is_file() and self.picks.get("from") in PICKED):
            raise Stop("picks.json was made from another scan's pictures, and its numbers mean others here. Show the person the picker that is here now, and read its document. "
                       "On \"go with your recommendations\", or when the picker saved nothing, run:\n" + self.picks_command("--numbers=") + "\nThen run:\n" + self.command()
                       + "\nThe picker and how to show it:\n  " + self.remake("--chat", *([f"--previous={near(self.previous_file)}"] if self.previous_file else [])))
        if a.as_found and by_page:
            shown = (self.gathered / SHOWN).is_file()
            raise Stop("The person chose these in the picker, so they are not \"as found\". Go on with their picks:\n" + self.command(as_found=False) + ("" if shown else " --picker=<its link>"))
        if not a.as_found and (self.gathered / "brand-picker.html").is_file() and not (self.picks.get("savedAt") or self.picks.get("from") in PICKED):
            raise Stop("picks.json does not hold the person's picks: it was written by hand. Read the document the picker saved into it (its own keys, as they came, with savedAt). "
                       "On \"go with your recommendations\", or when the picker saved nothing, run:\n" + self.picks_command("--numbers=")
                       + "\nWhat the person asked for beyond the picker goes in with --set=<key>=<value>. Then run:\n" + self.command())

    def whole_system(self):
        """The page's own values are in its other files: without them a draft would list the wrong ones."""
        system = system_folder(self.previous_file)
        missing = [f for f in SYSTEM_FILES if system and not (system / "project" / f).is_file()]
        if missing:
            page = near(system.parent / "older-page")
            raise Stop(f"This kit is in a design system whose other files are not here. Read them from it into {near(system)}/project/ ({', '.join(missing)}), then run:\n"
                       + self.command(picker=True)
                       + ("\nOnly when it was read from an older \"<Organization> brand kit\" page, which has none of them and is never updated: its kit goes into a new design system. Run both:\n"
                          f"  cp -R {shlex.quote(str(near(system / 'project')))} {shlex.quote(str(page))}\n  "
                          + self.remake("--chat", f"--previous={page / 'brand-kit.json'}") if len(missing) == len(SYSTEM_FILES) else ""))

    def json(self, path, way_on):
        try:
            data = brandkit.load(path)
        except ValueError as error:
            raise Stop(f"{near(path)} is not whole ({str(error)[:200]}). {way_on}") from error
        if not isinstance(data, dict):
            raise Stop(f"{near(path)} is not one set of values. {way_on}")
        return data

    def by_page(self):
        """The picks are the ones the picker page saved."""
        picks = read_json(self.picks_file)
        return bool(picks.get("savedAt") or picks.get("from") == "picker")

    def see_picker(self):
        """The picker was shown, or the person said to do without; then the picks are there."""
        a, shown = self.a, self.gathered / SHOWN
        if a.as_found:
            if not self.picks_file.is_file():
                self.picks_file.write_text(json.dumps(brandkit.picks_from_numbers(self.candidates, ""), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            return
        if (self.gathered / "brand-picker.html").is_file():
            if a.picker and a.picker != "opened" and not re.fullmatch(r"https://[!-~]{1,500}", a.picker):
                raise Stop("--picker is the published picker's link, one address that starts with https:// (or `opened`: no artifact tool here, so the page was opened in their browser). Run:\n"
                           + self.command() + " --picker=<its link>")
            if a.picker:
                shown.write_text(json.dumps({"link": a.picker}) + "\n", encoding="utf-8")
            if not shown.is_file():
                raise Stop(f"The picker was made and the person has not seen it. Publish {near(self.gathered / 'brand-picker.html')} as an artifact, give its link, end the turn, and when they are "
                           "done read their picks into picks.json (the steps make_picker.py printed). Then run:\n" + self.command() + " --picker=<its link>"
                           + ("" if self.by_page() else "\nOnly when the person said to use the pictures as found, without the picker:\n" + self.command("--as-found")))
        if not self.picks_file.is_file():
            raise Stop(f"{near(self.picks_file)} is not there yet. When the person is done, read the document the picker saved into it, as it came. On \"go with your recommendations\", or when the "
                       "picker saved nothing, run:\n" + self.picks_command("--numbers=") + "\nThen run:\n" + self.command())

    def answer(self):
        """Whose kit it is: `design` for one form's, none for the organization's."""
        a, picks, saved = self.a, self.picks, (self.previous or {}).get("design")
        self.org = picks.get("brandName") or (self.previous or {}).get("brandName") or self.candidates.get("brandName") or "<Organization>"
        self.known = bool(a.whose or self.previous)  # a saved kit says whose it is, so it is not asked again
        self.unvouched = not_vouched_for(self.previous_file) if self.previous else None
        self.titled = self.title_now()
        if a.whose == "form":
            design = a.design or picks.get("design") or saved
            if not design:
                raise Stop("Just this form: the kit is named after the form or the program. Run:\n" + self.command("--whose=form") + ' --design="<its name>"')
        else:
            design = None if a.whose else saved
        if self.titled and design and same_name(self.titled, f"{self.previous['brandName']} {design} design"):
            self.previous["design"] = saved = design  # the design system's own title, and the person, say so: the file had lost it
        design = saved if saved and design and same_name(saved, design) else design
        self.picks = {**{k: v for k, v in picks.items() if k != "design"}, **({"design": design} if design else {})}

    def title_now(self):
        """The design system's title, when it is not the one this kit has: whose the kit is, is then the person's to say."""
        system = system_folder(self.previous_file)
        title = read_json(system / "project" / "design-system.json").get("title") if self.previous and system else None
        if not title or same_name(title, brandkit.title(self.previous)):
            return None
        found = re.fullmatch(rf"{re.escape(str(self.previous.get('brandName')))} (.+) design", str(title), re.I)
        if not self.a.whose:
            raise Stop(f"Nothing is saved: the design system is titled \"{title}\", and the kit in it is \"{brandkit.title(self.previous)}\". Ask the person whose it is, and end the turn: the whole organization's, or one form's.\n"
                       "The organization's. Run:\n" + self.command("--whose=organization") + "\nOne form's or program's. Run:\n"
                       + self.command("--whose=form", *([f"--design={found[1]}"] if found else [])) + ("" if found else ' --design="<its name>"'))
        return title

    def build(self):
        """The kit as it would be saved, its new pictures, and where every picture comes from."""
        design = self.picks.get("design")
        name = folder_name(self.gathered.parent, self.org, design, self.previous, self.gathered)
        self.folder = self.gathered if self.gathered.name == name else self.gathered.parent / name
        self.kit, self.new, self.notes = brandkit.confirm(self.candidates, self.picks, self.previous, self.a.today, False, name)
        self.notes = [*(self.candidates.get("leftOut") or []), *self.notes]
        self.too_light = [k for k in brandkit.too_light(self.kit) if self.kit["colors"][k] == ((self.previous or {}).get("colors") or {}).get(k)]
        problems = brandkit.validate(self.kit, self.too_light)
        if problems:
            raise ValueError("\n".join(problems))
        self.same = bool(self.previous) and self.previous.get("design") == design  # the saved kit itself, not another one started from it
        system = system_folder(self.previous_file) if self.same else None
        self.system = system
        kept = [role for role in self.kit["images"] if role not in self.new] if self.previous else []
        self.files, self.kept = dict(self.new), [] if system else kept  # kept: the saved pictures a design system of its own takes along
        self.sums, self.bytes = {}, {}
        for role, address in self.files.items():
            if address.startswith("saved kit: "):  # a saved picture picked for another use
                self.from_saved(role, address.removeprefix("saved kit: "))
            elif "://" not in address:  # a file the person gave
                self.sums[role] = md5(address)
        if self.same and self.previous.get("bannerFocal") != self.kit.get("bannerFocal") and "banner" in self.kit["images"] and "banner" not in self.new:
            self.from_saved("banner", "banner")  # the header is cut from it again
        for role in self.kept:  # a design system of its own: the saved pictures go in as new
            self.from_saved(role, role)
            for key in ("file", "md5"):
                self.kit["images"][role].pop(key, None)

    def from_saved(self, role, source):
        """A saved picture as a new one's file, with the checksum it must have when it is read."""
        file, entry = self.saved_file(source), self.previous["images"].get(source) or {}
        own = pathlib.Path(self.previous_file).resolve().parent / (entry.get("file") or "-") == pathlib.Path(file)
        self.files[role], self.bytes[role] = file, md5(file)
        self.sums[role] = entry["md5"] if own and entry.get("md5") else md5(file)

    def saved_file(self, role):
        """Where a picture of the saved kit is, or is to be read to."""
        import brand_system  # it imports brandkit
        beside = pathlib.Path(self.previous_file).resolve().parent
        found = brand_system.kit_file(beside, self.previous, role)
        return str(found or beside / ((self.previous["images"].get(role) or {}).get("file") or f"{role.replace('/', '-')}.png"))

    def id(self):
        """The mark of everything a save writes, and of where it goes."""
        content = {"kit": {k: v for k, v in self.kit.items() if k != "confirmedOn"}, "files": self.files, "how": self.how(), "system": self.home(), "sums": self.sums, "bytes": self.bytes}
        return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]

    def home(self):
        """Where the saved kit is and what its files hold: the same kit read from another place is another target."""
        import brand_system
        folder = system_folder(self.previous_file)
        return [str(folder), brand_system.page_mark(folder)] if folder else [str(pathlib.Path(self.previous_file).resolve())] if self.previous_file else []

    def twin(self, title):
        """One line when this project already has a kit of that title which this run does not update."""
        updated = pathlib.Path(self.previous_file).resolve() if self.previous_file else None
        for file in [*sorted(self.gathered.parent.glob("*/brand-kit.json")), pathlib.Path("current/project/brand-kit.json")]:
            kit = read_json(file)
            if kit.get("brandName") and kit.get("confirmedOn") and file.resolve() != updated and not (updated and self.kit.get("slug") == kit.get("slug") and self.same) and same_name(brandkit.title(kit), title):
                return [f"Say this too: a design titled {title} already exists here. This one would be a second one beside it, not a change to it."]
        return []

    def how(self):
        """How the pictures were taken: what the receipt keeps, and what the draft says."""
        came = "picker" if self.picks.get("savedAt") else "by-hand"  # a page published before the mark, or no picker at all
        if self.previous and not self.a.as_found and came != "picker" and self.picks.get("from") in PICKED[1:] and not (self.gathered / "brand-picker.html").is_file():
            return "asked"  # make_picker.py --no-page: a change the person named in the chat
        return "as-found" if self.a.as_found else self.picks["from"] if self.picks.get("from") in PICKED else came

    def answers(self):
        """The answer to whose it is, as the next command has it; a saved kit's own needs none."""
        design = self.a.design or self.picks.get("design")
        return [f"--whose={self.a.whose}", *([f"--design={design}"] if design and self.a.whose == "form" else [])] if self.a.whose else []

    # -- what is printed

    def whose(self):
        """A new kit's first run: whose it is. Its answer saves nothing."""
        return [*self.nameless(), "Nothing is saved, and there is no draft yet: a new kit has to say whose it is. Ask this one question by itself, in no other question, and end the turn.",
                "When the person already said whose it is, ask nothing and run that answer's command now:", question("First: whose it is", self.org),
                "On A run:", self.command("--whose=organization"), "On B run:", self.command("--whose=form") + ' --design="<the form or program>"',
                "Neither saves: it prints the draft, and the question whose yes does."]

    def nameless(self):
        if not self.kit.get("placeholder"):
            return []
        raise Stop("\n".join([*(f"note: {note}" for note in self.notes), f"Nothing is saved, and nothing can be: {self.kit['brandName']} is a placeholder, not the organization's name. "
                              "Ask for the real one first, and end the turn. Then run both:", *self.name_commands()]))

    def others(self):
        """The saved kit's values for somebody else: only on the person's own words."""
        if not self.same:
            return []
        return [*(["Only when the person asked for it as the organization's kit, a design system of its own:", self.command("--whose=organization")] if self.previous.get("design") else []),
                "Only when the person asked for it for one form or program, as a design of its own:", self.command("--whose=form") + ' --design="<its name>"']

    def changes(self):
        return kitupdate.changes(self.previous, self.kit, self.new)

    def draft(self):
        """The values, and the one question whose plain yes saves them."""
        self.nameless()
        title = brandkit.title(self.kit)
        lines = [f"note: {note}" for note in self.notes]
        if self.edits:
            lines.append("note: changed on the kit's page since it was saved, and kept unless it is listed below: " + "; ".join(
                f"{kitupdate.LABELS.get(k, brandkit.ROLE_LABELS.get(k.removeprefix('images.'), k.removeprefix('images.')))}"
                + (f" {self.previous[k.split('.')[0]][k.split('.')[1]]}" if not k.startswith("images.") else ", picture deleted" if v == "gone" else ", picture replaced")
                for k, v in self.edits.items() if not k.endswith("Stack")))
        for key in ("source", "programPage"):
            if self.previous and not self.unvouched and key not in self.picks and self.candidates.get(key) and self.candidates[key] != self.previous.get(key):
                lines += [f"Only when the person wants this scan's address for the {kitupdate.LABELS[key].lower()}:", self.picks_command(f"--set={key}={self.candidates[key]}"), self.command(*self.answers())]
        written = [f"{key}: {text}" for key, text in (self.picks.get("notes") or {}).items()] if isinstance(self.picks.get("notes"), dict) else []
        written += [str(self.picks["extra"])] if self.picks.get("extra") else []
        if written:
            lines.append("note: written in the picker, and no value by itself: " + "; ".join(written) + ". What it asks of a kit is a change of the picks, made before this is shown. Tell them what a kit cannot hold.")
        if self.titled and self.same:
            lines.append(f"note: the design system is titled \"{self.titled}\" now, and gets the title \"{title}\"." if not same_name(self.titled, title) else f"note: the kit's file did not say it is for {self.kit.get('design')}, as the design system's title does. It says so again.")
        if self.previous and self.unvouched:
            changed = self.changes()
            lines += [f"DRAFT, nothing is saved yet: {title}. {self.unvouched} Show the person every line:", *(f"  {x}" for x in kitupdate.everything(self.kit, self.where_from()))]
            lines += ["What is different in it from that file:", *(f"  {x}" for x in changed)] if changed else []
        elif self.previous:
            changed = self.changes()
            if not changed:
                return [*lines, "Nothing changes in the saved kit: say so, and publish nothing.", *self.others()]
            lines += [f"DRAFT, nothing is saved yet. What this changes in the saved kit, version {self.previous.get('version')}:" if self.same else
                      f"DRAFT, nothing is saved yet. {title}, a design system of its own: the saved kit it starts from is not touched. What is different from it:",
                      *(f"  {x}" for x in changed), "Everything else stays as it is: show the person these changes and nothing else of the kit."]
        else:
            lines += [f"DRAFT, nothing is saved yet: {title}. Show the person:", *(f"  {x}" for x in kitupdate.everything(self.kit, self.files))]
        if not self.same:
            lines += self.twin(title)
        (self.gathered / ASKED).write_text(json.dumps({"id": self.id(), "replies": self.replies()}, ensure_ascii=False) + "\n", encoding="utf-8")
        named = ", ".join(self.picks.get("set") or [])
        lines += ["Pictures and values: " + {"as-found": "as found, with no picker: the person did not choose them one by one", "picker": "as saved by the picker",
                                             "recommendations": "the recommended ones, taken as they are", "numbers": "the recommended ones, with the changes the person named",
                                             "asked": "as the file has them, with no picker" if self.unvouched else "the saved kit's, with no picker: only what the person named in this chat is changed",
                                             "by-hand": "written in the picks file, with no picker: the person did not choose them there"}[self.how()]
                  + (f"; changed after that: {named}" if named and self.how() != "asked" else "") + ".",
                  "Show the draft and ask this one question in the same reply, word for word, and end the turn. The person answers it, never you:",
                  plainyes.with_reply(question("Then: the draft and its yes", self.org).replace("<Title>", title)),
                  "On their reply, whatever it says, run this with it word for word. Only a plain yes saves. " + theirreply.FILE_NOTE + ":", self.yes()]
        return [*lines, *self.others()]

    def where_from(self):
        """{role: where its picture comes from}, in words for the person."""
        orgs = self.candidates.get("orgNames") or {}
        out = {}
        for role in self.kit["images"]:
            source = self.files.get(role) or self.saved_file(role)
            out[role] = source if "://" in source else "the one the kit has" if role not in self.new and pathlib.Path(source).is_file() else source if pathlib.Path(source).is_file() else (
                "its file is not here, and is asked for after the yes" + (f"; that org calls it {orgs[role]}" if role in orgs else ""))
        return out

    def yes(self):
        return self.command(*self.answers(), f"--draft={self.id()}") + ' --their-words="<their reply>"'

    def replies(self):
        """What was said to the draft that is open, when it is this one, and was no plain yes."""
        asked = read_json(self.gathered / ASKED)
        return [x for x in asked.get("replies") or [] if isinstance(x, str)] if asked.get("id") == self.id() else []

    def reply(self):
        """(exit code, what is printed) for the person's reply to a draft."""
        words, asked = self.words, self.gathered / ASKED
        if plainyes.is_plain_no(words):
            asked.unlink(missing_ok=True)
            set_aside(self.picks_file)
            return 0, ["Nothing is saved: they said no, and the draft is dropped with its picks. Say so in one line, and end the turn. What they ask for next starts from the "
                       + ("saved kit." if self.previous else "picker's document, or from new picks.")]
        why = None
        if self.no_words:
            why = self.no_words
        elif not self.a.draft:
            why = "there is no draft id"
        elif self.a.draft != self.id():
            why = "the id is not this draft's: a value, a picture or an answer is not what it was when it was shown"
        elif read_json(asked).get("id") != self.a.draft:
            why = "that draft's question is not open: it was not shown here, or it was dropped"
        if why or not self.changed:
            return 1, [f"Nothing is saved: {why if self.changed else 'nothing changes'}. The draft as it is now, for the person to see before their yes:", *self.draft()]
        if plainyes.is_plain(words):
            return 0, self.save()
        if self.same and (asked_for := self.asked_for()) and NO_AND_MORE.match(words):
            asked.unlink(missing_ok=True)
            return 1, self.no_to_some(words, asked_for)
        said = [*dict.fromkeys([*self.replies(), words])]
        asked.write_text(json.dumps({"id": self.id(), "replies": said}, ensure_ascii=False) + "\n", encoding="utf-8")
        does = f"save \"{brandkit.title(self.kit)}\" with " + (f"what the draft lists: {'; '.join(self.changes())}" if self.previous and not self.unvouched else "the values the draft lists")
        return 1, [f"Nothing is saved: \"{plainyes.quoted(words)}\" is not a plain yes.",
                   "It asks for a value a kit holds: that is a new draft. Put it in the picks, and show the draft and the question the second one prints:",
                   self.picks_command() + " --set=<key>=<value>", self.command(*self.answers()),
                   "It asks for nothing a kit holds, or you cannot tell what: say this, word for word, and end the turn:", "  " + plainyes.one_line(words, does),
                   "On their next reply run:", self.yes()]

    def asked_for(self):
        """{pick: the line of the draft it makes}, for each change they named in this chat."""
        lines, out = self.changes(), {}
        for key in self.picks.get("set") or []:
            label = kitupdate.LABELS.get(kitupdate.PICKS.get(key, key)) or brandkit.ROLE_LABELS.get(key) or key
            out[key] = next((x for x in lines if x.startswith((f"{label}:", f"{label},"))), None)
        return {key: x for key, x in out.items() if x}

    def no_to_some(self, words, asked_for):
        """A no that says what it is about (issue 817: "no, leave the buttons alone" dropped the corners too, which had to be asked for again). Which change it names is the chat's to read: a line
        says the words a change was asked with, which are often the ones the no uses."""
        with_words = self.picks.get("askedWith") or {}
        each = [x for key, line in asked_for.items() for x in (f"  {line}" + (f' (they asked for it with: "{plainyes.quoted(with_words[key])}")' if with_words.get(key) else ""), "  " + self.picks_command(f"--drop={key}"))]
        return [f"Nothing is saved: \"{plainyes.quoted(words)}\" is a no, and it says to what.",
                "Drop the change it names, and that one alone: run the command under it.", *each,
                "Then run this. What is left gets its own draft and its own question: show both in this reply, and say in one line what you dropped. Nothing is left: say that nothing is saved, and end the turn.", self.command(*self.answers()),
                "It asks for another value in its place: write that one instead, and run the same command after it:", self.picks_command() + " --set=<key>=<value>",
                "It names none of them, or you cannot tell which: ask which one to leave out, by its name, and end the turn. It says no to all of them: run each command, say that nothing is saved, and end the turn."]

    def name_commands(self):
        return [self.picks_command() + ' --name="<the real name>"', self.command()]

    def save(self):
        a, kit, folder = self.a, self.kit, self.folder
        kit["confirmedOn"] = a.today or brandkit.datetime.date.today().isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "brand-kit.json").write_text(json.dumps(kit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / "picked-files.json").write_text(json.dumps(self.files, indent=1) + "\n", encoding="utf-8")
        before = read_json(folder / brandkit.RECEIPT)  # a picture picked again from the same place is read once
        same = [r for r, source in self.files.items() if (before.get("files") or {}).get(r) == source and (before.get("sums") or {}).get(r) == self.sums.get(r)]
        brandkit.write_receipt(folder, kit, "picks", got={r: x for r, x in (before.get("got") or {}).items() if r in same}, pictures=self.how(), whose="form" if kit.get("design") else "organization", draft=a.draft, words=self.words, answers=self.answers(), files=self.files, sums=self.sums, tooLight=self.too_light,
                               route=[str(self.candidates_file.resolve()), str(self.picks_file.resolve())],
                               system=str(self.system) if self.system else None, page=self.home()[1] if self.system else None)
        out = near(folder)
        lines = [f"{out / 'brand-kit.json'}: {brandkit.title(kit)}, version {kit['version']}, confirmed, {len(kit['images'])} pictures"]
        if self.previous and not self.system:
            lines += ["It is a design system of its own, never an update of another. First see that the account has none with this title: list its artifacts, save the list as list.json and run"
                      if not kit.get("design") else f"It is a design system of its own, titled {brandkit.title(kit)}: the one it started from is not touched.",
                      *(["  " + script("brand_system.py", "find", "--artifacts", "list.json", f"--org={kit['brandName']}"), "  It says use: stop, and ask the person which of the two stays. It says create: go on."]
                        if not kit.get("design") else [])]
        lines += ["Next, in this order:", "  " + script("brand_assets.py", out),
                  "  " + script("brand_system.py", "build", out, "--out", out / "brand", *([f"--system={near(self.system)}"] if self.system else []))]
        lines += [x for x in [plainyes.not_acted_on(self.replies())] if x]
        lines += [f"{CONNECTED} No such org: when it is published, say so and ask nothing more. One is there: in the reply that says it is published, ask this one question, and end the turn:",
                  question("With an org connected: where it goes", self.org), "Only A or B leads to the org: A is step 6 without --org-wide; B, only when their words say org-wide, is step 6 with --org-wide. Step 6 asks for its own yes before it writes. "
                  "C: nothing more. D: a change of the saved kit, with a draft of its own. Anything else (a thank you, another subject) is none of them: nothing goes into the org, and you ask again when it comes up."]
        return lines


def confirm(a):
    """`brandkit.py confirm`. Exit code 1, with nothing saved, whenever it stops."""
    route = Route(a)
    route.read()
    route.words, route.no_words = theirreply.given(a)
    answered = bool(a.confirmed or a.draft or a.their_words is not None or a.their_words_file is not None)
    try:
        route.answer()
        route.build()
    except Stop:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise Stop(f"{str(error)[:1500]}\nPut it right in the picks, asking the person for what is missing, and run both:\n" + route.picks_command() + " --set=<key>=<value>\n"
                   + route.command(picker=True)) from error
    route.changed = not route.previous or bool(route.unvouched or route.changes())
    if answered and (route.known or plainyes.is_plain_no(route.words)):
        code, lines = route.reply()
        print("\n".join(lines))
        return code
    print("\n".join(route.draft() if route.known else route.whose()))
    return 1 if answered else 0
