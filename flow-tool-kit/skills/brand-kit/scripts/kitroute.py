"""The way to a confirmed kit, one step after another: `brandkit.py start` and `brandkit.py confirm` (issue 788).

Every run prints the next command with everything in it, and every refusal says what is missing and prints the command that goes on.
Nothing is saved before the last one: `confirm` shows the draft and asks whose the kit is; with that answer it asks where it goes;
with that one, `--confirmed` and the draft's id write it. The id is made from every value the save writes, so a draft that changed is
shown again. What no script here can see is whether the chat showed the draft or the picker to the person.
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
import siblings  # noqa: E402
SHOWN = "picker-shown.json"  # the link of the picker the person was given, beside it; a new picker takes it away
STARTED = "organization.json"  # whose folder it is, written by start
SAVED_COPY = "saved-kit.json"
PICKED = ("picker", "recommendations", "numbers")  # picks.json's `from`: the picker page, or `brandkit.py picks`
NAME_OPTIONS = ("--org", "--design", "--name")
SYSTEM_FILES = ("design-system.json", "tokens.json", "README.md", "brand.json")
Stop = brandkit.Stop


# ---- commands and names ---------------------------------------------------------------------------------------------------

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
    if not org or not site:
        raise Stop("Ask the person for " + " and ".join(x for x, there in (("the organization's name", org), ("its main website", site)) if not there)
                   + f". That reply says this line: {siblings.version_line()}\nThen run:\n  "
                   + script("brandkit.py", "start", f"--org={org or '<name>'}", f"--site={site or '<website>'}", *([f"--program={program}"] if program else []), *kept))
    folder = pathlib.Path(brands) / folder_name(brands, org, (previous or {}).get("design"), previous)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / STARTED).write_text(json.dumps({"name": org, **({"design": previous["design"]} if (previous or {}).get("design") else {}), "site": site}, ensure_ascii=False) + "\n", encoding="utf-8")
    crawl = folder / "site-crawl.json"
    lines = [f"The first reply in this chat says this line, once, whatever else it says: {siblings.version_line()}",
             f"The brand's folder, for every command: {folder}"]
    if previous:
        lines.append(f"An update of version {previous.get('version')}: what the kit has stays, unless the person changes it.")
    else:
        lines += ["1. Look for the kit that exists: its link in flow-tool-kit.json, else list the account's artifacts, save the list as list.json and run",
                  "  " + script("brand_system.py", "find", "--artifacts", "list.json", f"--org={org}"),
                  "  Found: read its files into current/project/ and run this, which updates it. None: go on.",
                  "  " + script("brandkit.py", "start", *options, "--previous=current/project/brand-kit.json")]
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


def saved_copy(folder, previous_file):
    """The saved kit's file, absolute. One in this brand's own folder (kit_artifact.py read) is where the new kit is written, so it is
    kept beside it under another name first."""
    file, copy = pathlib.Path(previous_file).resolve(), pathlib.Path(folder).resolve() / SAVED_COPY
    if file == copy.with_name("brand-kit.json"):
        copy.write_bytes(file.read_bytes())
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


def md5(path):
    return hashlib.md5(pathlib.Path(path).read_bytes()).hexdigest() if path and pathlib.Path(path).is_file() else None


class Route:
    """One `confirm` run: what was given, and the commands that go on from it."""

    def __init__(self, a):
        self.a, self.candidates_file, self.picks_file = a, pathlib.Path(a.candidates), pathlib.Path(a.picks)
        self.gathered = self.candidates_file.resolve().parent
        self.notes = []

    def command(self, *more, picker=False, as_found=True):
        """`confirm` again, with what every run needs."""
        a = self.a
        return "  " + script("brandkit.py", "confirm", near(self.candidates_file), near(self.picks_file), *([f"--previous={near(self.previous_file)}"] if self.previous_file else []),
                             *(["--as-found"] if a.as_found and as_found else []), *([f"--picker={a.picker}"] if picker and a.picker else []), *more)

    def picks_command(self, *more):
        return "  " + script("brandkit.py", "picks", near(self.candidates_file), "--out", near(self.picks_file), *more)

    def read(self):
        a = self.a
        self.previous_file = a.previous
        if not self.candidates_file.is_file():
            raise Stop(f"{self.candidates_file} is not there: the picker was not made. Run:\n  " + script("make_picker.py", near(self.gathered), "--chat", *([f"--previous={a.previous}"] if a.previous else [])))
        self.candidates = self.json(self.candidates_file, "Make the picker again:\n  " + script("make_picker.py", near(self.gathered), "--chat", *([f"--previous={a.previous}"] if a.previous else [])))
        made_with = self.candidates.get("previousFile")
        if a.previous and made_with and pathlib.Path(made_with).name == SAVED_COPY and pathlib.Path(a.previous).resolve() == self.gathered / "brand-kit.json":
            a.previous = made_with  # that file may be the new kit by now
        self.previous_file = a.previous or made_with
        self.previous, self.edits = saved_now(self.previous_file, self.command().strip()) if self.previous_file else (None, {})
        self.whole_system()
        if self.previous and (self.candidates.get("defaults") or {}) and self.candidates.get("kitMark") != kit_mark(self.previous):
            raise Stop("The picker was not made from this saved kit as it is now, so it does not show what the kit has. Make it again, and show it:\n  "
                       + script("make_picker.py", near(self.gathered), "--chat", f"--previous={near(self.previous_file)}"))
        self.see_picker()
        self.picks = self.json(self.picks_file, "Read the document the picker saved into it again, as it came. On \"go with your recommendations\" run:\n" + self.picks_command("--numbers=")
                               + "\nThen run:\n" + self.command())
        by_page = self.by_page()
        if self.picks.get("of") != brandkit.candidates_mark(self.candidates) and (self.picks.get("of") or by_page or (self.gathered / "brand-picker.html").is_file() and self.picks.get("from") in PICKED):
            raise Stop("picks.json was made from another scan's pictures, and its numbers mean others here. Show the person the picker that is here now, and read its document. "
                       "On \"go with your recommendations\", or when the picker saved nothing, run:\n" + self.picks_command("--numbers=") + "\nThen run:\n" + self.command()
                       + "\nThe picker and how to show it:\n  " + script("make_picker.py", near(self.gathered), "--chat", *([f"--previous={near(self.previous_file)}"] if self.previous_file else [])))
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
                          + script("make_picker.py", near(self.gathered), "--chat", f"--previous={page / 'brand-kit.json'}") if len(missing) == len(SYSTEM_FILES) else ""))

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
        a, picks = self.a, self.picks
        self.org = picks.get("brandName") or (self.previous or {}).get("brandName") or self.candidates.get("brandName") or "<Organization>"
        if a.whose == "form":
            design = a.design or picks.get("design") or (self.previous or {}).get("design")
            if not design:
                raise Stop("Just this form: the kit is named after the form or the program. Run:\n" + self.command("--whose=form") + f' --design="<its name>" --draft={a.draft}')
            saved = (self.previous or {}).get("design")
            self.picks = {**picks, "design": saved if saved and same_name(saved, design) else design}
        elif a.whose == "organization":
            self.picks = {k: v for k, v in picks.items() if k != "design"}
        else:  # not asked yet: the values are shown as the kit they come from
            self.picks = {**{k: v for k, v in picks.items() if k != "design"}, **({"design": self.previous["design"]} if (self.previous or {}).get("design") else {})}

    def build(self):
        """The kit as it would be saved, its new pictures, and where every picture comes from."""
        design = self.picks.get("design")
        name = folder_name(self.gathered.parent, self.org, design, self.previous, self.gathered)
        self.folder = self.gathered if self.gathered.name == name else self.gathered.parent / name
        self.kit, self.new, self.notes = brandkit.confirm(self.candidates, self.picks, self.previous, self.a.today, False, name)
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

    def id(self, *answers):
        """The mark of everything a save writes. Before the answers: every value and picture, whoever's it is."""
        own = () if answers else ("version", "slug", "design")
        content = {"kit": {k: v for k, v in self.kit.items() if k not in ("confirmedOn", *own)}, "files": self.files if answers else self.new, "how": self.how(), "answers": answers,
                   "system": self.home(), "sums": self.sums if answers else {}, "bytes": self.bytes if answers else {}}
        if not answers:
            content["kit"]["images"] = {r: {k: v for k, v in e.items() if k not in ("file", "md5")} for r, e in self.kit["images"].items()}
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
        return "as-found" if self.a.as_found else self.picks["from"] if self.picks.get("from") in PICKED else came

    def whose(self, answer, design=None):
        return self.command(f"--whose={answer}", *([f"--design={design}"] if design else []), f"--draft={self.id()}")

    # -- what is printed

    def draft(self):
        """The first run, and what a refused id shows again: the values, then whose the kit is."""
        lines = [f"note: {note}" for note in self.notes]
        if self.edits:
            lines.append("note: changed on the kit's page since it was saved, and kept unless it is listed below: " + "; ".join(
                f"{kitupdate.LABELS.get(k, brandkit.ROLE_LABELS.get(k.removeprefix('images.'), k.removeprefix('images.')))}"
                + (f" {self.previous[k.split('.')[0]][k.split('.')[1]]}" if not k.startswith("images.") else ", picture deleted" if v == "gone" else ", picture replaced")
                for k, v in self.edits.items() if not k.endswith("Stack")))
        for key in ("source", "programPage"):
            if self.previous and key not in self.picks and self.candidates.get(key) and self.candidates[key] != self.previous.get(key):
                lines += [f"Only when the person wants this scan's address for the {kitupdate.LABELS[key].lower()}:", self.picks_command(f"--set={key}={self.candidates[key]}"), self.command()]
        if self.previous:
            changed = kitupdate.changes(self.previous, self.kit, self.new)
            if not changed:
                return [*lines, "Nothing changes in the saved kit: say so, and publish nothing.",
                        *(["Only when the person wants it as the organization's kit, a design system of its own:", self.whose("organization")] if self.previous.get("design") else []),
                        "Only when the person wants it for one form or program, as a design of its own:", self.whose("form") + ' --design="<its name>"']
            lines += [f"DRAFT, nothing is saved yet. What this changes in the saved kit, version {self.previous.get('version')}:", *(f"  {x}" for x in changed),
                      "Everything else stays as it is: show the person these changes and nothing else of the kit."]
        else:
            lines += ["DRAFT, nothing is saved yet. Show the person:", *(f"  {x}" for x in kitupdate.everything(self.kit, self.files))]
        if self.kit.get("placeholder"):
            return [*lines, "Nothing can be saved under a placeholder name. Ask for the organization's real name first, and end the turn. Then run both:", *self.name_commands()]
        if not self.same:
            lines += self.twin(brandkit.title({**self.kit, "design": None}) if not self.previous else "")
        lines += ["Pictures and values: " + {"as-found": "as found, with no picker: the person did not choose them one by one", "picker": "as saved by the picker",
                                             "recommendations": "the recommended ones, taken as they are", "numbers": "the recommended ones, with the changes the person named",
                                             "by-hand": "written in the picks file, with no picker: the person did not choose them there"}[self.how()]
                  + (f"; changed after that: {', '.join(self.picks['set'])}" if self.picks.get("set") else "") + ".",
                  "In the same reply ask this one question, and end the turn:", question("First: whose it is", self.org),
                  "On A run:", self.whose("organization"), "On B run:"]
        design = (self.previous or {}).get("design")
        return [*lines, self.whose("form", design) + ("" if design else ' --design="<the form or program>"')]

    def name_commands(self):
        return [self.picks_command() + ' --name="<the real name>"', self.command()]

    def where(self):
        """The second run: where it goes, each answer with the command that saves it."""
        a, design = self.a, self.picks.get("design")
        run = lambda where: self.command(f"--whose={a.whose}", *([f"--design={design}"] if design else []), f"--where={where}", f"--draft={self.id(a.whose, design, where)}", "--confirmed")
        return [f"DRAFT, nothing is saved yet: {brandkit.title(self.kit)}.", *([] if self.same else self.twin(brandkit.title(self.kit))),
                "No org connected: ask nothing more. Their answer was the yes to the values they were shown. Run:", run("claude"),
                "An org connected: ask this one question in your next reply, and end the turn:", question("Then, with an org connected: where it goes", self.org),
                "On A run:", run("this-form"), "On B, only when their words say org-wide, run:", run("org-wide"), "On C run:", run("claude"),
                "On D put the change in the picks, then show the draft again:", self.picks_command() + " --set=<key>=<value>", self.command()]

    def save(self):
        a, kit, folder = self.a, self.kit, self.folder
        if kit.get("placeholder"):
            raise Stop(f"Nothing is saved: {kit['brandName']} is a placeholder, not the organization's name. Ask for the real one, then run both:\n" + "\n".join(self.name_commands()))
        kit["confirmedOn"] = a.today or brandkit.datetime.date.today().isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "brand-kit.json").write_text(json.dumps(kit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / "picked-files.json").write_text(json.dumps(self.files, indent=1) + "\n", encoding="utf-8")
        brandkit.write_receipt(folder, kit, "picks", pictures=self.how(), whose=a.whose, where=a.where, draft=a.draft, sums=self.sums, tooLight=self.too_light,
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
        if a.where != "claude":
            lines.append("Then the pictures into the org (step 6), " + ("with --org-wide." if a.where == "org-wide" else "without --org-wide."))
        return lines


def confirm(a):
    """`brandkit.py confirm`. Exit code 1, with nothing saved, whenever it stops."""
    route = Route(a)
    route.read()
    answered = bool(a.confirmed or a.whose or a.draft)
    if not a.draft:
        a.whose = None  # an answer to a draft nobody was shown: the draft comes first
    try:
        route.answer()
        route.build()
    except Stop:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise Stop(f"{str(error)[:1500]}\nPut it right in the picks, asking the person for what is missing, and run both:\n" + route.picks_command() + " --set=<key>=<value>\n"
                   + route.command(picker=True)) from error
    changed = not route.previous or kitupdate.changes(route.previous, route.kit, route.new)
    if changed and a.whose and not a.confirmed and a.draft == route.id():
        print("\n".join(route.where()))
        return 0
    if changed and a.confirmed and a.whose and a.where and a.draft == route.id(a.whose, route.picks.get("design"), a.where):
        print("\n".join(route.save()))
        return 0
    if answered:
        why = "there is no draft id" if not a.draft else "the id is not this draft's: a value, a picture or an answer is not what it was when it was shown"
        print(f"Nothing is saved: {why if changed else 'nothing changes'}. The draft as it is now, for the person to see before their yes:")
        a.whose = None
        route.answer()
        route.build()
    print("\n".join(route.draft()))
    return 1 if answered else 0
