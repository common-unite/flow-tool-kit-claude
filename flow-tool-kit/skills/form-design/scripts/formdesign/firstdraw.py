"""What a form's first canvas is drawn from, loaded before it, and the small ledger that says so (issue 717).

A first canvas was drawn plain and drawn again, branded and matched, two minutes later. Now everything the account already
holds is read while the source is, and the canvas is drawn once:

    _library/project/   the "<Org> component library" artifact: org-components.json, fields.json, design-principles.json
    _kit/project/       the "<Organization> brand" design system: brand-kit.json, design-system.json

`loaded` names what is here, `brand` puts the kit on the plan when the request asked for it, `record` writes plan["ledger"],
and `problems` refuses a first draw that left one of them out. The ledger is written here and nowhere else:

    read_started, plan_written, first_draw    this run's clock, UTC. first_draw is the draw whose publish calls were printed
                                              When the canvas was on the screen is not here: a script only hears of it at its next run (issue 726)
    asked       whose words brand it: asked, organization, saved, or "" for nobody's
    branded     whether that first draw wore the kit
    kit         the kit's title, "" with none on the form; kit_found says one of theirs was in the account
    library     {title, components, principles, fields}, null with none. principles is true, false, or "none in the library"
    sections    [{title, common, how, with}]: common is the catalog's section it is, how is reused, matched or new
    later       {each of library, sections, branded, kit that differs}: what a later spec uses, never the first canvas's

The library's name in a section's `with` is an offer or a reuse as the plan's own component says; nothing here decides one.
Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import pathlib
import re
import sys
import time

from . import planrules  # noqa: F401  it puts the shared lib on the path
import brandlook  # noqa: E402
import buildlist  # noqa: E402
import askedbefore  # noqa: E402
import builtrecord  # noqa: E402
import orgprinciples  # noqa: E402
import savedlibrary  # noqa: E402
import siblings  # noqa: E402

KIT, LIBRARY, CLOCK = "_kit", "_library", "read-started.txt"
ASKED = ("asked", "organization", "saved")
NONE = "none in the library"
SUFFIX = " component library"
UNSURE = "?"  # before a library folder that is not known to be the connected org's: no folder is named so
SKILL = pathlib.Path(__file__).resolve().parents[2]


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def no_read(folder: pathlib.Path) -> str:
    """What reads the source when nothing did yet, each kind with its command (issue 828)."""
    here = pathlib.Path(__file__).resolve().parents[1]
    skills = here.parents[1]
    return (f"{folder / 'ir.json'} is not written yet: the source is read first. A PDF: python3 {here / 'first_pass.py'} {folder} --pdf <the file>. A FormAssembly link: python3 -I "
            f"{skills / 'form-migrate' / 'scripts' / 'capture_public.py'} <form id> _forms/formassembly-<form id> \"<form name>\". A description: python3 "
            f"{skills.parent / 'shared' / 'lib' / 'patterns.py'} --brief \"<their words>\", which prints the next command.")


def start(folder: pathlib.Path) -> None:
    """The read begins: the last read's start is the one kept, so a wait for the person's answer is never counted."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / CLOCK).write_text(now() + "\n")


def _json(path: pathlib.Path) -> dict | None:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def place(folder: pathlib.Path, name: str) -> pathlib.Path:
    """_kit or _library beside the _forms/ that holds this form."""
    return savedlibrary.home(folder / "plan.json") / name


def _name(text) -> str:
    """An org's or a customer's name to compare: no suffix, no bracket ("Garden Club (uat)"), no case."""
    words = re.sub(r"\s*\([^)]*\)\s*$", "", str(text or "").strip().removesuffix(SUFFIX))
    return re.sub(r"[^a-z0-9]+", " ", words.lower()).strip()


def customers():
    """org-catalog's occustomer.py, the one rule for which customer an org is; None when that skill is not here."""
    try:
        folder = siblings.find(str(SKILL), "org-catalog", subdir="scripts", markers=["occustomer.py"])
    except siblings.NotFound:
        return None
    if folder not in sys.path:
        sys.path.append(folder)
    import occustomer
    return occustomer


def is_theirs(index: dict, named: list, config: dict | None = None, org_id: str | None = None) -> bool:
    """Whether a saved library is the intended org's: that org is one of its environments, or the customer is the one named (its
    production and every sandbox share the library). named: who the form is for and the org, in the spec's words."""
    of = customers()
    saved = index.get("customer") or {}
    if org_id and str(org_id)[:15] in savedlibrary.known(index):
        return True
    entry = _entry(config, org_id)
    theirs = {_name(x) for x in (index.get("title"), (index.get("org") or {}).get("name"), saved.get("my_domain_name"))} - {""}
    domains = {(of.parse(x) or {}).get("customer") for x in named if x} if of else set()
    return bool({_name(x) for x in [*named, entry.get("name")]} & theirs or saved.get("my_domain_name") and saved["my_domain_name"] in domains)


def not_theirs(index: dict, named: list, config: dict | None = None, org_id: str | None = None) -> str:
    """Why a library cannot be the intended org's, whoever names it: it was read from other orgs than that one, or from another customer's address. "" when nothing says so."""
    if is_theirs(index, named, config, org_id):
        return ""
    of, mine = customers(), (index.get("customer") or {}).get("my_domain_name")
    domains = {(of.parse(x) or {}).get("customer") for x in named if x} - {None} if of else set()
    if org_id and savedlibrary.known(index) or mine and domains:
        return f"{str(index.get('title') or 'this library')[:120]} was read from another org than the one this form is for"
    return ""


def library_line(folder: pathlib.Path, named: list, config: dict | None = None, org_id: str | None = None, connected: bool = False) -> tuple[str, str]:
    """(the spec's library when it names none, why one that is here is not used). A working folder can hold another customer's, so only one that is known to be the intended
    org's is taken (issue 753). `connected`: the form is built in the org this chat is connected to, which its line does not name. In a chat's own
    folder the front door loads one library, that org's, and it is this form's whoever the form is for (issue 748: a waitlist for a customer was drawn without it); the build
    still holds the org's own Id to it before the first change. Where orgs are set up here, or two customers' libraries are, that says nothing: UNSURE before the folder has it
    asked before anything is drawn."""
    here = savedlibrary.home(folder / "plan.json")
    all_here = [(p, lib) for p in dict.fromkeys([here / LIBRARY, *savedlibrary.places(folder / "plan.json", {})]) if (lib := savedlibrary.read(p))]
    if not all_here:
        return "", ""
    mine = next((p for p, lib in all_here if is_theirs(lib["index"], named, config, org_id)), None)
    if mine:
        return savedlibrary.called(folder / "plan.json", mine) or LIBRARY, ""
    at, found = all_here[0]
    customers_here = [savedlibrary.known(lib["index"]) or {str(lib["index"].get("title"))} for _, lib in all_here]
    alone = all(x & customers_here[0] for x in customers_here)
    if connected and not org_id and alone and not (config or {}).get("orgs"):
        return savedlibrary.called(folder / "plan.json", at) or LIBRARY, ""
    if connected and not org_id:
        return UNSURE + (savedlibrary.called(folder / "plan.json", at) or LIBRARY), str(found["index"].get("title") or "the component library")[:120]
    title = str(found["index"].get("title") or "the component library")[:120]
    return "", (f"LIBRARY: {title} is in {LIBRARY}/ and was not used: nothing here says this form is for its organization. Add \"library: {LIBRARY}\" to "
                "the spec only when it is the connected org's own")


def _entry(config: dict | None, org_id) -> dict:
    orgs = (config or {}).get("orgs")
    return next((v for k, v in (orgs if isinstance(orgs, dict) else {}).items() if org_id and str(k)[:15] == str(org_id)[:15] and isinstance(v, dict)), {})


def _words(*texts) -> frozenset:
    """Every word that tells one org from another, "sandbox", "uat" and "production" included."""
    return frozenset(re.findall(r"[a-z0-9]+", " ".join(str(t or "") for t in texts).lower())) - {"the", "org"}


def resolve(org: str, config: dict | None, index: dict | None) -> tuple[str | None, bool]:
    """(the Id of the org the spec's org line names, whether it can be built in from here). Chosen before anything is read for an org:
    the config's only org was taken, so a form for a named sandbox asked to be built in production (issue 717, second review).

    The line is matched whole, never in part: to a configured org's name, connector or Id, and to an environment the library was read
    from (its customer and its name, its address or its Id). One org must answer to all of it. An environment only the library knows is
    not buildable while the config is of other orgs: the connector points at one of those."""
    orgs = {str(k): v for k, v in ((config or {}).get("orgs") or {}).items() if isinstance(v, dict)}
    index, of, said = index or {}, customers(), _words(org)
    at = of.parse(org) if of else None
    names = [str(x).removesuffix(SUFFIX) for x in (index.get("title"), (index.get("org") or {}).get("name"), (index.get("customer") or {}).get("my_domain_name")) if x]
    hits = {}
    for key, entry in orgs.items():
        if org.strip()[:15] == key[:15] or said and said in (_words(entry.get("name")), _words(entry.get("connector"))):
            hits[key[:15]] = key
    for env in index.get("environments") or []:
        key, name = str(env.get("org_id") or ""), str(env.get("name") or "")
        kinds = ("sandbox",) if env.get("is_sandbox") else ("production", "prod") if name.lower() == "production" else ()
        forms = {_words(n, name) for n in names} | {_words(n, name, k) for n in names for k in kinds} | ({_words(n, "prod") for n in names} if "prod" in kinds else set())
        there = of.parse(env.get("my_domain")) if of else None
        if key and (org.strip()[:15] == key[:15] or name and said in forms or at and there and at["host"] == there["host"]):
            hits.setdefault(key[:15], key)
    if len(hits) != 1:
        return None, False
    (short, key), = hits.items()
    return key, not orgs or any(k[:15] == short for k in orgs)


NO_ORG = frozenset("salesforce mcp connector claude headless 360 our my".split())  # a line of these names whatever is connected, not one org
SANDBOX, LIVE = frozenset(("sandbox", "scratch")), frozenset(("production", "prod"))


def org_line(folder: pathlib.Path) -> str:
    """The org as the spec names it. Read again each time and never saved: it can be a connector's name, and the canvas carries the plan."""
    try:
        line = next((x.partition(":")[2].strip() for x in (folder / "spec.txt").read_text().splitlines() if x.strip().lower().startswith("org:")), "")
    except OSError:
        line = ""
    return " ".join(line.split()).rstrip("?.")[:120]


def asked_org(line: str) -> tuple[str, bool]:
    """(the org's name in the spec's line, whether the request itself named it). "connected: <the connector's name>" is a request that named none: the org that
    is connected is the one meant, whatever its connector is called."""
    found = re.match(r"connected\b\s*[:,-]?\s*(.*)", str(line or "").strip(), re.I)
    return (found[1].strip(), False) if found else (str(line or "").strip(), bool(str(line or "").strip()))


def answers_to(line: str, organization: dict, address: str) -> bool:
    """Whether the org that answered is the one the line names (issue 734): by its Id, its My Domain address, or its name with the sandbox's own.
    A word that tells one org from another and is not this one's leaves it unmatched: production and its sandboxes share one name."""
    if not asked_org(line)[1]:
        return True
    of, said, sandbox = customers(), _words(line), organization.get("IsSandbox") in (True, "true")
    if re.fullmatch(r"00D[A-Za-z0-9]{12}(?:[A-Za-z0-9]{3})?", line.strip()):
        return line.strip()[:15] == str(organization.get("Id"))[:15]
    at, here = (of.parse(line), of.parse(address)) if of else (None, None)
    if at:
        return bool(here) and at["host"] == here["host"]
    if buildlist.kind_named(line) == "production" and sandbox:
        return False
    own, kinds = _words((here or {}).get("sandbox")), SANDBOX if sandbox else LIVE
    left = said - NO_ORG - kinds
    names = [_words(n) for n in (organization.get("Name"), (here or {}).get("customer")) if n]
    return not left or said in names or any(left in (n - kinds, (n | own) - kinds) for n in names) or bool(own) and left == own


def build_in(index: dict | None, config: dict | None, org_id: str | None) -> dict | None:
    """The org a yes would build in, as the person can tell it apart: {"name", "says", "production" when it is known to be}. A
    customer's name alone is shared by its production and every sandbox, so it is never enough: the environment is the library's
    record of that org's Id, else its connector, else the config's own words when they are more than the customer's name. `says` can hold the connector's name, so it is made when
    the reply is printed and never saved: the canvas carries the plan (project-config.md)."""
    index, entry = index or {}, _entry(config, org_id)
    env = next((e for e in index.get("environments") or [] if org_id and str(e.get("org_id") or "")[:15] == str(org_id)[:15]), None)
    customer = {_name(x) for x in (index.get("title"), (index.get("org") or {}).get("name"), (index.get("customer") or {}).get("my_domain_name"))}
    called = str(entry.get("name") or "").strip()
    if env and env.get("name"):
        name = str((index.get("org") or {}).get("name") or called or index.get("title") or "").removesuffix(SUFFIX)
        live = env["name"] == "Production" and not env.get("is_sandbox")
        return {"name": name, **({"production": True} if live else {}), "says": f"{name} ({'production' if live else 'the ' + env['name'] + ' sandbox' if env.get('is_sandbox') else env['name']})"}
    name = re.sub(r"\s*\([^)]*\)\s*$", "", called)
    if entry.get("connector"):
        return {"name": name, "says": f"{called or 'the org'}, through the connector {entry['connector']}"}
    return {"name": name, "says": called} if called and (name != called or index and _name(called) not in customer) else None


def org_kind(org: str, index: dict | None, org_id: str | None) -> str:
    """Whether the org named is a sandbox or production: the library's record of it, else what its own words say; the build's first
    read of the org is held to it (buildlist.wrong_org)."""
    env = next((e for e in (index or {}).get("environments") or [] if org_id and str(e.get("org_id") or "")[:15] == str(org_id)[:15]), None)
    if env and isinstance(env.get("is_sandbox"), bool):
        return "sandbox" if env["is_sandbox"] else "production"
    return buildlist.kind_named(org)


def not_checked(plan: dict, folder: pathlib.Path, config: dict | None) -> str:
    """What the reply says of an org they named that nobody has checked, "" when there is none: from this folder's own files, the config, the library and the spec's org line, in the
    person's own words, never another org's. A fresh chat has no config, and the build's first read settles which org it is."""
    intake = plan.get("intake") or {}
    if (intake.get("org_read") or {}).get("name") or not intake.get("org_unresolved"):  # the org's own answer (issue 734)
        return ""
    met = intake.get("library") if isinstance(intake.get("library"), dict) else {}
    index = (savedlibrary.read(place(folder, str(met.get("folder") or LIBRARY))) or {}).get("index")
    line = asked_org(org_line(folder))[0]
    if not line:
        return ""
    here = [(build_in(index, config, k) or {}).get("says") or str((v or {}).get("name") or k) for k, v in ((config or {}).get("orgs") or {}).items()]
    return (f"I have not checked {line} yet" + (f": it is not one of the orgs set up here ({', '.join(here)})" if here else "")
            + ". The build reads which org it is, and whether it is a sandbox or production, before anything is written.")


def loaded(folder: pathlib.Path) -> list[str]:
    """What is here to draw with, printed by the read, so a file left out is read before the spec is written."""
    out = []
    library = savedlibrary.read(place(folder, LIBRARY))
    if library:
        rules = any(orgprinciples.load(f) is not None for f in library["folders"])
        missing = [n for n, here in ((savedlibrary.FIELDS, library["fields"]), (orgprinciples.JSON_FILE, rules)) if not here]
        out.append(f"LOADED: {library['index'].get('title') or 'the component library'}, {len(library['index'].get('components') or [])} component(s)"
                   + (f". Not here: {', '.join(missing)}: read from the same artifact into {LIBRARY}/project/ before the spec" if missing
                      else ", with its fields and design principles"))
        source, index = _json(folder / "ir.json") or {}, library["index"]
        if other := savedlibrary.elsewhere(index, resolve(org_line(folder), None, index)[0]):
            out.append(f"NOTE: {other}. What it says of that org's fields and forms may not hold for this one")
        else:
            out += askedbefore.related(askedbefore.load(library["folders"]), " ".join(str(x or "") for x in ((source.get("form") or {}).get("name"), (source.get("source") or {}).get("description"))))
    kit = _json(place(folder, KIT) / "project" / "brand-kit.json")
    if kit:
        out.append(f"LOADED: the brand kit of {str(kit.get('brandName') or 'no name')[:80]!r}")
    return out


# ---------------------------------------------------------------- the brand kit
def called(kits: list, said: str) -> list:
    """The kits a brand's name in the request can mean: titled just so, else one whose name holds every word of it, is held by it, or has
    it as its initials ("Riverbend", "the RCG brand")."""
    words = lambda text: [w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if w not in ("the", "our", "brand", "kit", "of", "and", "s")]  # noqa: E731
    name = words(said)
    if not name:
        return []
    exact = [k for k in kits if words(k["title"]) == name]
    return exact or [k for k in kits if words(k["title"]) and (
        set(name) <= set(words(k["title"])) or set(words(k["title"])) <= set(name) or "".join(w[0] for w in words(k["title"])) == "".join(name))]


def theirs(plan: dict, asked: str, saved: dict | None = None) -> dict | None:
    """The one kit this form wears with no question: the request asked for a brand, and it is the one it named or, with none named, the one
    kit of theirs in the account; or the request named the organization the form is for, and exactly one kit is titled for it; or it is the choice saved for this org. None asks as before."""
    kits, org = brandlook.found(plan), brandlook.whose(plan)
    if asked == "saved":
        named = [k for k in kits if (saved or {}).get("choice") == "use" and k["title"] == (saved or {}).get("title")]
    elif asked == "asked":  # the brand the request names, else the one that is there. Never the name the source prints (issue 726)
        said = str(brandlook.record(plan).get("asked_for") or "")
        named = called(kits, said) if said else [k for k in kits if k.get("owner") == "own"]
    else:
        named = [k for k in kits if org and k["title"] == org + brandlook.SUFFIX]
    if asked == "organization" and (brandlook.originallook.is_original(plan) or any(k.get("owner") != "own" for k in named)):
        return None  # they chose their original's look, or the kit is somebody else's: it is asked about
    return named[0] if asked in ASKED and len(named) == 1 else None


OURS = re.compile(r"\b(?:our|my)(?: (?:own|company|organi[sz]ation|org)(?:['’]s)?)? (?:branding|colou?rs|brand(?:'s)?(?![\s-]*(?:new|ambassador|manager|partner|sponsor)))\b", re.I)  # with a name between the words it names one ("our Riverbend brand")
NO_BRAND = "no brand"  # the spec's branding line for that answer


def asks_theirs(ir: dict) -> bool:
    """Whether the request asks for "our brand" and names none. A run that left the branding line out drew the form in a brand somebody had worked out (issue 821)."""
    return bool(OURS.search(str((ir.get("source") or {}).get("description") or "")))


def which(plan: dict) -> list[str]:
    """Their brand was asked for, more than one is saved, and nobody said which: the one question before the first canvas. Whose it is comes from them alone."""
    kits = [brandlook.shown(k["title"]) + (f", shared by {brandlook.shown(k['by'], '')}" if k.get("by") else ", shared with you" if k.get("owner") == "shared" else "") for k in brandlook.found(plan)]
    rows = "".join(f"\n   {letter}. {row}" for letter, row in zip("ABCDEFGHIJKLMNOPQRSTUVWXY", [*kits, "No brand: Flow Tool Kit's default look"]))
    return [f"brand: they asked for their brand, {len(kits)} are saved in this account, and nothing they said names one. Ask this alone, as written, and end the turn. Nothing is drawn before their answer, and "
            "you never work it out from the account's owner, an email, memory, a company or another design system:\nWhich brand should this form wear?" + rows
            + f"\nThen run this again with \"branding: asked <the one they name>\", or \"branding: {NO_BRAND}\" for the last one"]


def brand(plan: dict, folder: pathlib.Path, asked: str, saved: dict | None = None) -> list[str]:
    """Put their kit on the plan, through brand-kit's own scripts; the errors that stop the draw, none when it is on or not theirs to wear."""
    if asked == "asked" and not brandlook.record(plan).get("asked_for") and len(brandlook.found(plan)) > 1:
        if (saved or {}).get("choice") != "use" or not any(k["title"] == saved.get("title") for k in brandlook.found(plan)):
            return which(plan)
        asked = "saved"  # this org's settings hold their choice
    kit = theirs(plan, asked, saved)
    if kit is None:
        # The look they chose stays, and their kit is asked about under it (brand-kit.md, The first canvas): never left out unsaid
        if asked == "organization" and brandlook.originallook.is_original(plan) and any(k["title"] == str(brandlook.whose(plan)) + brandlook.SUFFIX for k in brandlook.found(plan)):
            plan["intake"]["brand"]["over_original"] = True
        return []
    base = place(folder, KIT)
    source = base / "project" / "brand-kit.json"
    held = _json(source)
    title = str((held or {}).get("brandName") or "") + brandlook.SUFFIX
    if held is None or title != kit["title"]:
        return [f"brand: this form wears {brandlook.shown(kit['title'])} from its first draw: read that artifact's project/brand-kit.json and "
                f"project/design-system.json, saved as they came into {KIT}/project/, and run this again"]
    try:
        sys.path.insert(0, siblings.find(str(SKILL), "brand-kit", subdir="scripts", markers=["kit_artifact.py"]))
        import brandkit  # noqa: E402
        import kit_artifact  # noqa: E402
        made, _, _, _ = kit_artifact.read(source, base / "read", images=base / "project")
    except (siblings.NotFound, ValueError) as why:  # KitError is a ValueError: what the kit may not hold, in its own words
        return [f"brand: {brandlook.shown(kit['title'])} cannot be used as it is: {why}"]
    index = base / "project" / "design-system.json"
    org = str((plan.get("intake") or {}).get("org_id") or "")
    said, notes = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(notes):
        code = brandkit.main(["plan-style", str(made / "brand-kit.json"), "--plan-dir", str(folder), *(["--org", org] if org else []),
                              *(["--from-kit", kit["link"], "--index", str(index)] if kit.get("link") and index.exists() else [])])
    if code:
        return [f"brand: {brandlook.shown(kit['title'])} cannot be used as it is: {notes.getvalue().strip()}"]
    for key, value in json.loads(said.getvalue()).items():
        plan[key] = {**(plan.get(key) or {}), **value} if isinstance(value, dict) else value
    plan["intake"]["brand"].update(answer=kit.get("link") or kit["title"], yes="saved" if asked == "saved" else "named")
    if asked == "organization":
        plan["intake"]["brand"]["by_name"] = True
    return []


# ---------------------------------------------------------------- the ledger
def record(plan: dict, folder: pathlib.Path, asked: str, saved: dict | None = None, no_principles: bool = False) -> None:
    """plan["ledger"], from the plan just written. Once the first draw is made its record is kept whole, since test rounds are graded
    from it: what a later spec loads or matches goes under `later`, never into what the first canvas used."""
    before = (_json(folder / "plan.json") or {}).get("ledger") or {}
    met = (plan.get("intake") or {}).get("library")
    sections = builtrecord.sections(plan)
    try:
        read = (folder / CLOCK).read_text().strip()
    except OSError:
        read = ""
    kit = brandlook.case(plan) == "kit"
    ledger = {"read_started": read, "plan_written": now(), "first_draw": "", "asked": asked, "branded": kit,
              "kit": brandlook.kit_title(plan) if kit else "", "kit_found": theirs(plan, asked, saved) is not None,
              "library": {"title": met.get("title"), "components": met.get("components"), "fields": bool(met.get("fields")),
                          "principles": "principles" in plan or (NONE if no_principles else False)} if isinstance(met, dict) else None,
              "sections": sections}
    if before.get("first_draw"):
        now_uses = {k: ledger[k] for k in ("library", "sections", "branded", "kit")}
        ledger = {k: v for k, v in before.items() if k != "later"}
        if any(ledger.get(k) != v for k, v in now_uses.items()):
            ledger["later"] = {k: v for k, v in now_uses.items() if ledger.get(k) != v}
    plan["ledger"] = ledger


def drawn(plan: dict) -> bool:
    """The first draw's time, once; True when it was written now."""
    ledger = plan.get("ledger")
    if not isinstance(ledger, dict) or ledger.get("first_draw"):
        return False
    ledger["first_draw"] = now()
    return True


def spec_digest(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:16]


def second(folder: pathlib.Path, text: str, words: str | None) -> str:
    """Why a changed spec is not drawn over a form already drawn, "" when it is. In a test chat the spec was written again twice before the
    first reply: a suggested component was undone and a section split, which nobody asked for (issue 726)."""
    plan = _json(folder / "plan.json") or {}
    if not (plan.get("ledger") or {}).get("first_draw") or (plan.get("spec") or {}).get("shell") or str(words or "").strip():
        return ""
    if plan["spec"].get("digest") in (None, spec_digest(text)):
        return ""
    return ("Stopped: this form is drawn, and a changed spec draws it again. Nothing was written or drawn. Publish the draw you have and say its reply: what you "
            "would change, a suggested component or an order of your own included, is offered there. After the reply, a change they ask for goes in with "
            "draw_plan.py --edits, or here with --their-words \"<what they said>\".")


def problems(plan: dict) -> list[str]:
    """What the first draw left out of what was asked for or loaded. Read from the ledger alone, so a canvas's plan.json is graded by it."""
    ledger = plan.get("ledger")
    if not isinstance(ledger, dict):
        return []
    out = []
    if ledger.get("asked") and ledger.get("kit_found") and not ledger.get("branded"):
        out.append("the first draw is unbranded, and the person's brand was asked for and is in this account: draw it with the kit (firstdraw.brand)")
    for library in (ledger.get("library"), (ledger.get("later") or {}).get("library")):
        if not library or library.get("principles"):
            continue
        out.append(f"{library.get('title') or 'the component library'} was loaded without its design principles: read its {orgprinciples.JSON_FILE} into "
                   f"{LIBRARY}/project/ (\"principles: none\" in the spec only when the artifact holds no such file)")
    return out
