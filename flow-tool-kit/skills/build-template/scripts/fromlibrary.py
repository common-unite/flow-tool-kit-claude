"""A new form is designed and built from the org's component library, and the org is not read for it (issue 753).

A chat read the org beside the canvas, again before its question and again after the yes, each time for what the library holds or could hold: it made a field the
org had, because it asked only about its own name for it, and said there was none where the list it looked in was old. The library is the one place the org is
read into (ftk-design-system's org_components.py), and here is what a design and its build take from it and give back:

    held       the library for this plan, or None
    sync       what makes it, or makes it new: the only reads of the org there are, after a yes
    fill       the design's own questions of the org, answered (orgfacts.py asks them)
    changed    whether the design is still what the library says it is
    requests   the whole build as one file under one yes: the new fields, their permission set and who gets it, the form, its pages and its sections
    finish     what was made goes into the library, and the calls that publish it are printed; the closing words wait for them (published)
    stopped    a change the org refused because the library was not as the org is

Two reads are left in a build. Which org the connector is on (chatbuild.org_ask), once, after the yes and before the first change. And the Ids of the page and the
sections Flow Tool Kit makes by itself on a new form, which no answer to a change holds. Somebody else than the account of the last sync, named to get the permission
set, is looked up by that name. A form that is in the org already is changed by asbuilt.py and formchange.py, which read that form. Python 3 standard library only.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile

import chatbuild as cb
import askedbefore
import libraryupdates
import onequestion
import newfields
import orgfacts
import orgrows
import savedlibrary
import sentstate
import siblings
import workplace
from sforg import BuildError

N = "FlowToolKit__"
FILES_A_CALL = 25
ROWS_IN_TESTS = "FTK_TEST_ORG_ROWS"  # set by tests of the questions a build asks, which hand it rows of an org in place of a library. Nothing a chat reads names it
PARTICLE = {"Text": "string", "LongTextArea": "textarea", "TextArea": "textarea", "Html": "textarea", "Checkbox": "boolean", "Number": "double", "Lookup": "reference"}
# What the org says when a name is taken, or a thing is not there: the library was not as the org is
STALE = re.compile(r"DUPLICATE_|\balready (?:exists|in use|a field|been used)|INVALID_FIELD|No such column|INVALID_CROSS_REFERENCE_KEY|INVALID_TYPE|NOT_FOUND|ENTITY_IS_DELETED|does not exist|"
                   r"INVALID_OR_NULL_FOR_RESTRICTED_PICKLIST|bad value for restricted picklist|no \w+ named", re.I)


# ---------------------------------------------------------------- the library
def held(plan: dict, path) -> orgrows.Library | None:
    """The library this form was matched against, its newest files. One that is only in the folder can be another customer's, and is not used."""
    intake = plan.get("intake") or {}
    for folder in savedlibrary.places(pathlib.Path(path), plan) if (intake.get("library") or {}).get("title") else []:
        found = savedlibrary.read(folder)
        library = orgrows.load(found["folders"]) if found and savedlibrary.same(plan, found["index"]) else None
        if library:
            library.folder, library.of, library.plan, library.path = folder, intake.get("org_id"), plan, path
            return library
    return None


def used(plan: dict) -> bool:
    """Whether this is a new form: one that is in the org is changed from what is there."""
    return not (plan.get("build") or {}).get("template_id") and not os.environ.get(ROWS_IN_TESTS)


def age(library) -> str:
    return orgrows.synced(library.index.get("last_refresh"))


def _script(skill: str, name: str) -> str:
    folder = siblings.find(str(pathlib.Path(__file__).resolve().parents[1]), skill, subdir="scripts", markers=[name])
    return str(pathlib.Path(folder) / name)


def objects(plan: dict) -> list[str]:
    return sorted({obj for obj, _ in orgfacts._objects(plan)} - {cb.SUBMISSION})


def quote(x) -> str:
    return shlex.quote(str(x))


def saved_here(plan: dict, path) -> tuple | None:
    """(folder, the library in it) of the one in the working folder that is known to be this form's own; another customer's is never taken for it."""
    return next(((f, lib) for f in savedlibrary.places(pathlib.Path(path), plan) if (lib := savedlibrary.read(f)) and savedlibrary.verified(plan, lib["index"])), None)


def matched(path, folder) -> list[str]:
    """The two commands that give a drawn form the library in `folder`: its match, and its drawing."""
    form = pathlib.Path(path).resolve().parent
    return [f"python3 {quote(_script('form-design', 'spec_plan.py'))} {quote(form)} --rematch {quote(folder)}",
            f"python3 {quote(_script('form-design', 'draw_plan.py'))} {quote(form / 'plan.json')} --mode chat --published all, and do what it prints, to its end: the form is drawn from the library now."]


def sync(plan: dict, path) -> list[str]:
    """The commands of the one read of the org, in order, as they are run. Each sync has a folder of its own, with its answers and its library: one that found an earlier sync's asked nothing."""
    path = pathlib.Path(path)
    home, saved = savedlibrary.home(path), saved_here(plan, path)
    of, first = savedlibrary.free(home, "_sync"), savedlibrary.free(home, "_library")
    tool, raw, answers = f"python3 {quote(_script('ftk-design-system', 'org_components.py'))}", quote(of / "raw.json"), quote(of / "answers")
    library, out = f" --library {quote(saved[0])}" if saved else "", of / "library" if saved else first
    match, draw = matched(path, saved[0] if saved else out)
    also = "".join(f" --object {x}" for x in objects(plan))
    name = str(saved[1]["index"].get("title") or "the component library") if saved else ""
    return [f"1. {tool} next-queries {raw}{library}{also}", "   Run every query it prints, read only, as parallel calls, and save each answer whole as <its key>.json (a dash for each of / : ,) in a new "
            f"folder, {answers}.", f"2. {tool} add {raw} --answers {answers}{library}", "   It prints what is left to run, if anything: those go the same way, until nothing is left.",
            f"3. {tool} build {raw} --out {quote(out)}{library}", f"   Publish the files it lists to {name + ', the same artifact' if name else 'a new Design System artifact, titled as its index says'}.",
            f"4. {match}", f"5. {draw}"]


class NotReady(cb.Steps):
    """Nothing is wrong: something else comes first. Printed, and the command ends well."""


def first_the_library(plan: dict, path) -> NotReady:
    said, here = "NOT READY: a form is built from its org's component library, and this one was drawn without it. ", saved_here(plan, path)
    if here:
        return NotReady(said + "That library is in this folder. The org is not read for it. Run both:\n" + "\n".join(matched(path, here[0])))
    copy_to = savedlibrary.free(savedlibrary.home(pathlib.Path(path)), "_library")
    other = "" if copy_to.name == "_library" else "The library that is in this folder already is not known to be this org's, so it is not used and not written over. "
    return NotReady(said + other + "Look in the person's Design System artifacts for \"<Org> component library\", with the name of the org this form is for, first. When it is there, copy its project/ "
                    f"files (org-components.json, fields.json, design-principles.json and every org-*.json) into {copy_to / 'project'}/ and run these two, and nothing below:\n" + "\n".join(matched(path, copy_to))
                    + "\nElse, on the person's yes to making it (a yes to a reply that says a build makes it first is one), read the org once:\n" + "\n".join(sync(plan, path)))


def there(plan: dict, path) -> None:
    """No library: that comes before any other question of a new form's build."""
    if used(plan) and held(plan, path) is None:
        raise first_the_library(plan, path)


def for_build(plan: dict, path, audiences=None):
    """The library a new form is built from, or what comes first."""
    library = held(plan, path)
    if library is None:
        raise first_the_library(plan, path)
    if not library.whole:
        raise lacks(library, "all that a build asks")
    if not savedlibrary.of_org(library.index, library.organization()["Id"]):
        raise lacks(library, f"the org this form is for as it is now, because it was last synced with {(library.index.get('org') or {}).get('name') or 'another one'}")
    if changed(plan, library, audiences):
        raise NotReady("NOT READY: your org's library has changed since this form was drawn, and it is drawn another way from it now. Draw it again:\n"
                       + sync(plan, path)[-1].removeprefix("5. ").replace(" --published all, and", " (--published all when the last draw's calls went through), and"))
    return library


def lacks(library, what: str) -> NotReady:
    return NotReady(f"NOT READY: {age(library)} It does not hold {what}, which this build needs. Say so in a line, and offer the resync. On their yes (a yes to a reply that says the build starts with it is one):\n" + "\n".join(sync(library.plan, library.path)))


def _whole_lists(library, rows: list) -> list:
    """Every choice of the fields these rows are of."""
    of, out = "EntityParticle.", {}
    for r in rows:
        out.setdefault(orgrows.part(r, of + "EntityDefinition.QualifiedApiName"), set()).add(orgrows.part(r, of + "QualifiedApiName"))
    return [x for obj, names in sorted(out.items()) for x in library.answer(
        f"SELECT {of}EntityDefinition.QualifiedApiName, {of}QualifiedApiName, {of}Label, {of}DataType, Value, Label FROM PicklistValueInfo WHERE "
        f"{of}EntityDefinition.QualifiedApiName = '{obj}' AND {of}QualifiedApiName IN ({cb.quoted(sorted(names))})", False)]


def fill(plans: list, folder, library) -> list[str]:
    """The design's questions of the org, answered from the library and kept beside the plan as any answers were. What it holds is used, object by object; what it does not is no answer at all, never
    one that failed: the objects are kept with the answers (`lacks`), and the rest is returned (issue 770)."""
    asked, rows, missing, lacks, shut = [], {}, [], set(), set()
    for r in orgfacts.reads(plans):
        try:
            rows[r["key"]], without = library.part(r["soql"], r["tooling"])
            (shut if r["kind"] in ("opens", "sets", "guests") else lacks if r["kind"] != "exact" else set()).update(without)
            r["covers"] = orgfacts.less(r["covers"], r["kind"], without, {obj: names for obj in without if r["kind"] in ("fields", "values") and (names := library.known_of(obj))})
            if r["covers"] is None and without:
                continue
            if r["kind"] == "holding" and rows[r["key"]]:  # a field that has the question's choices: its whole list says whether it has others too
                rows[r["key"]], r["kind"] = _whole_lists(library, rows[r["key"]]), "alike"
        except orgrows.NotHeld as what:
            missing.append(str(what))
            continue
        asked.append(r)
    orgfacts._save(folder, {"asked": asked, "lacks": sorted(lacks), "shut": sorted(shut)})
    orgfacts.keep(folder, rows)
    return missing


def changed(plan: dict, library, audiences=None) -> bool:
    """Whether the library, as it is now, would have the design drawn another way: a field was made since that this one makes too, or its name was taken."""
    import orgdesign
    trial = copy.deepcopy(plan)
    with tempfile.TemporaryDirectory() as at:
        fill([trial], at, library)
        try:
            orgdesign.settle(trial, orgfacts.load(at), audiences, True)
        except BuildError:
            return False  # what it does not hold is the build's own stop, by name
    say = lambda p: json.dumps({k: v for k, v in p.items() if k not in ("intake", "build")}, sort_keys=True)  # noqa: E731
    return say(trial) != say(plan)


def owner(library) -> dict:
    """Who gets a new permission set when nobody was named: the account of the last sync, by its own record."""
    me = library.me()
    if not me or not all(me.get(k) for k in ("Id", "Name", "Username")):
        return {"people": [], "said": "nobody, because the library does not say who you are", "users": {}}
    return {"people": [me["Id"]], "said": f"{me['Name']} ({me['Username']}), the account your library was synced with", "users": newfields.identities([me])}


# ---------------------------------------------------------------- the whole build as one file, under one yes
def requests(plan: dict, facts: dict, form: list, library) -> tuple[list, dict, dict]:
    """(every change in its order, the Ids known already, what the file keeps): the new fields, their permission set, Read and Edit, who gets it, then the form (`form`, chatbuild.build_requests).
    What the form's own steps read back is left out: the answer to each change says it was made, and with which Id."""
    make, check, ids, out, more = facts.get("make"), facts["check"], {}, [], {}
    if make:
        covers, creates = make["covers"], make["creates"]
        out += creates
        ids.update({f"{r['step']}/name": r["body"]["fullName"] for r in creates})
        if covers["set"].get("id"):
            ids["set"] = covers["set"]["id"]
        else:
            out.append(newfields.set_request(plan, check, covers["set"]["name"], covers["set"]["label"]))
        out += newfields.grants([(r, r["body"]["fullName"]) for r in creates])
        names = [f"{name} ({username})" for name, username, _ in covers["users"].values()]
        for r in newfields.assignments(cb.whole_id("set"), {"people": covers["people"] or [], "names": names}):
            out.append({**r, "waits_for": cb.waits(r)})
        more = {"permission_set": covers["set"]["name"], "set_label": covers["set"]["label"], "opens": [r["label"] for r in creates]}
        out = [{**r, "covered": True} for r in out]
    writes = [r for r in form if r["kind"] != "read"]
    pages, sections = ([r for r in writes if r["object"] == kind] for kind in (cb.PAGE, cb.SECTION))
    first, others, form = pages[:1], pages[1:], [r for r in writes if r["object"] not in (cb.PAGE, cb.SECTION)]  # its own header, when it gets one, and the form
    lookup = f"{N}Form_Template_Page__r.{N}Form_Template__"
    made = cb.read("form/made", f"SELECT Id, {N}Form_Template_Page__c, {lookup}r.{N}Prefill_Template__c FROM {cb.SECTION} WHERE {lookup}c = '{cb.whole_id('template')}'",
                   "form/made", "Found the page and the sections Flow Tool Kit makes by itself on a new form.")
    made = {**made, "what": "Looking for the page and the sections Flow Tool Kit makes by itself on a new form", "package_made": [r["step"] for r in others], "waits_for": ["template", *(r["step"] for r in others)]}
    out += [*form, *others, made, *({k: v for k, v in r.items() if k != "together"} for r in first), *sections]
    index = library.index
    return out, ids, {**more, "from_library": {"synced": index.get("last_refresh"), "title": index.get("title"), "folder": str(library.folder), "orgs": sorted(savedlibrary.known(index)), "me": owner(library)}}


def given(facts: dict, row: dict) -> dict:
    """Who can fill the new fields in, once this build has made the set and given it."""
    covers = facts["make"]["covers"]
    whom = ", ".join(f"{name} ({username})" for name, username, _ in covers["users"].values())
    now = "Whoever had it can fill them in" if covers["people"] is None else f"This build gave it to {whom}" if whom else "Nobody has it yet"
    return {**row, "skill": "the person, in Setup", "what": f"The new fields are opened by the permission set {covers['set']['label']}. {now}. Whoever else fills in the form, and the site's guest user when people "
            "open it signed out, sees those questions only once they have that set, or another that opens them: that is given in Setup."}


def package_made(state: dict, request: dict, found: list) -> str | None:
    """The page and the sections the package made, by the page each is on. A text is why it stops."""
    mine, on = {state["ids"][s][:15]: s for s in request["package_made"]}, {}
    for row in found:
        on.setdefault(str(row.get(N + "Form_Template_Page__c"))[:15], []).append(row)
    theirs = [page for page in on if page not in mine]
    if len(theirs) > 1:
        return f"{len(theirs)} pages are there that Flow Tool Kit made, where one was expected"
    if theirs:
        mine[theirs[0]] = "page:1"
        state["ids"]["page:1"] = str(on[theirs[0]][0][N + "Form_Template_Page__c"])
    else:
        cb.as_create(state, "page:1")  # an org whose Flow Tool Kit makes none: it is created instead
        cb.as_create(state, "page:1/section:1")
    for page, step in mine.items():
        rows = on.get(page, [])
        if len(rows) > 1:
            return f"{len(rows)} sections are on {cb.title(cb.find(state, step))} where one was expected"
        if rows:
            state["ids"][f"{step}/section:1"] = rows[0]["Id"]
        elif cb.find_update(state, f"{step}/section:1"):
            cb.as_create(state, f"{step}/section:1")
    prefill = next((x for r in found if (x := orgrows.part(r, f"{N}Form_Template_Page__r.{N}Form_Template__r.{N}Prefill_Template__c"))), None)
    if prefill:
        state["ids"]["prefill"] = prefill
    return None


# ---------------------------------------------------------------- what was made goes into the library
def built(state: dict) -> dict:
    """What this file has made so far, as org_components.py add-built takes it."""
    ids, out, rows = state["ids"], {"fields": {}, "sets": [], "opens": {}, "forms": []}, {cb.TEMPLATE: [], cb.PAGE: [], cb.SECTION: []}
    for r in state["requests"]:
        if r["kind"] == "read" or r["step"] not in state["done"]:
            continue
        body = cb.fill(r.get("body") or {}, ids)
        if r.get("type") == "CustomField":
            obj, name = body["fullName"].split(".", 1)
            held = r["held"]
            out["fields"].setdefault(obj, []).append({"name": name, "label": held["label"], "type": PARTICLE.get(held["type"], held["type"].lower()), "help": held["help"],
                                                      "values": [{"value": v, "label": label} for v, label in held["values"]]})
        elif r.get("type") == "PermissionSet":
            out["sets"].append({"Id": ids["set"], "Name": r["expect"]["Name"], "Label": r["expect"]["Label"], "Description": r["expect"]["Description"],
                                "NamespacePrefix": r["expect"]["NamespacePrefix"], "IsOwnedByProfile": False, "Type": "Regular"})
        elif r.get("object") == "FieldPermissions":
            out["opens"].setdefault(ids["set"], []).append(body["Field"])
        elif r.get("object") in rows:
            rows[r["object"]].append({"Id": ids[r["step"]], **body})
    keep = lambda r, *names: {"Id": r["Id"], **{N + k if k != "Name" else k: r.get(N + k if k != "Name" else k) for k in names}}  # noqa: E731
    pages = [{**keep(p, "Page_Label__c", "Position__c"), N + "Form_Template__c": ids.get("template")} for p in rows[cb.PAGE]]
    on = {r["step"]: ids[r["step"].split("/")[0]] for r in state["requests"] if r.get("object") == cb.SECTION and r["step"].split("/")[0] in ids}
    asks = askedbefore.by_place(_plan(state))
    asked = lambda step: asks.get(tuple(int(x) for x in re.findall(r"\d+", step)[:2]))  # noqa: E731  "page:2/section:1"
    sections = [{**body, N + "Form_Template_Page__c": on.get(step), "questions": asked(step)} for step, body in zip([r["step"] for r in state["requests"] if r.get("object") == cb.SECTION and r["kind"] != "read" and r["step"] in state["done"]], rows[cb.SECTION])]
    out["components"] = [x for x in [cb.ownheader.row(state)] if x]
    out["forms"] = orgrows.with_pages([keep(t, "Name", "IsActive__c", "Theme__c") for t in rows[cb.TEMPLATE]], pages, sections)
    return {k: v for k, v in out.items() if v}


def folder(state: dict) -> pathlib.Path:
    """Where this library's update is written: no other library's is, though it is in the same working folder (issue 753)."""
    of = state["from_library"]
    return libraryupdates.folder(savedlibrary.base_of(of["folder"]).parent, of["title"], of.get("orgs") or [], of["folder"])


def _mine(state: dict) -> str:
    """This build among those that wait for a publish: its form's folder."""
    return str(pathlib.Path(str(state.get("plan") or "plan.json")).resolve().parent)


def update(state: dict, made: dict | None = None) -> None:
    """What was made since the last time goes into the library's files here, and the calls that publish them are written down. One that failed is not tried again for the same steps once the person's
    chat has said that it cannot be made. made: what a change to a form made (changelibrary.py)."""
    of, made, out, done = state["from_library"], made or built(state), folder(state), sorted(state["done"])
    if not made or of.get("holds") == done or of.get("published") and of.get("failed_at") == done:
        return
    out.mkdir(parents=True, exist_ok=True)
    libraryupdates.begin(out, of["folder"])
    what = out / "built.json"
    what.write_text(json.dumps(made, indent=1, ensure_ascii=False), encoding="utf-8")
    run = subprocess.run([sys.executable, _script("ftk-design-system", "org_components.py"), "add-built", str(what), "--org", str(state["namespace_check"]["org_id"]), "--library", of["folder"], "--out", str(out)], capture_output=True, text=True)
    if run.returncode:
        of.update(failed=(run.stderr or run.stdout).strip()[-300:], failed_at=done, published=False)
        return
    for gone in ("failed", "failed_at", "not_there"):
        of.pop(gone, None)
    files = [*(f for f in libraryupdates.owed(out) if f != orgrows.INDEX), orgrows.INDEX]  # the index last: it says the rest is there
    files = [f for f in files if (out / f).is_file()]  # a call lists what is there to send (issue 770)
    calls = [{f: f for f in files[n:n + FILES_A_CALL]} for n in range(0, len(files), FILES_A_CALL)]
    of.update(holds=done, published=False, calls=calls, sends={f: sentstate.digest(out, f, f) for f in files})
    libraryupdates.wait(out, _mine(state))


def calls(state: dict) -> list[str]:
    of = state["from_library"]
    if of.get("failed"):
        return [f"The library's files could not be written here ({of['failed']}), so nothing is there to publish: --published no."]
    root = workplace.attachable(folder(state), [f for files in of["calls"] for f in files])
    lines = [f"Publish to the person's own artifact \"{of['title']}\", root {root}. Each call is one publish tool call, with the files listed, as they are:"]
    lines += [f"  call {n}: " + json.dumps([{"as": f, "path": f"{root}/{f}"} for f in files]) for n, files in enumerate(of["calls"], 1)]
    return [*lines, sentstate.LIVE.replace("the canvas's", "the artifact's")]


def published(state: dict, said: str) -> None:
    """The publish went through (all), or could not be made (no): the closing words then say that the library does not have this yet, and its files go with this library's next publish."""
    of = state["from_library"]
    if said not in ("all", "no"):
        raise BuildError("--published takes all, once every one of its calls went through, or no when they cannot be made")
    if said == "all" and of.get("failed"):
        raise BuildError("The library's files could not be written, so nothing of it was published: --published no")
    if said == "all":
        libraryupdates.sent(folder(state), of.get("sends") or {})
        of.pop("not_there", None)
    else:
        of["not_there"] = True
        if of.get("stop") and isinstance(of["stop"].get("say"), str) and BEHIND not in of["stop"]["say"]:
            of["stop"]["say"] = onequestion.with_line(of["stop"]["say"], BEHIND)
    libraryupdates.go_on(folder(state), _mine(state))
    of["published"] = True


BEHIND = ("Your org's component library does not have what I just made yet, because it could not be saved to it: until it does, a new design does not know of it.")
OFFER = onequestion.put(["A sync reads your org and changes nothing in it."], "sync", "the library with your org again")["text"].replace("\n", " ")
ASK = ("ask it, as written, in its own message, and end the turn. On the yes: chatbuild.py yes with this question's id, then next, which gives each change until all are made: first it asks the org which one it is, "
       "once for this build. Somebody's name instead of a yes, or nobody: run this again with --give-to \"<name>\" (or nobody), and ask the question it prints")
THEN = "make these publish calls, in this order, then chatbuild.py words <this file> --published all (--published no when one cannot be made, after one more try)"


def finish(state: dict, file: str = "<this file>") -> dict:
    """Everything is sent. The library gets it before a word is said of it."""
    update(state)
    of = state["from_library"]
    if not of.get("published"):
        then = THEN if not of.get("failed") else "run chatbuild.py next <this file> once more, which tries again. The same answer: chatbuild.py words <this file> --published no"
        return {"publish": calls(state), "next": then + ": it gives the words the reply opens with. Nothing is called built before that"}
    out = cb.closing(state)
    if of.get("not_there"):
        out["say_first"] += f"\n\n{BEHIND}"
        out.update(behind="Your library in Claude does not have this form yet, because it could not be saved there.", library_offer=OFFER)
        out["on_a_yes_to_the_sync"] = sync(_plan(state), state.get("plan") or "plan.json")
    return out


def stopped(state: dict, out: dict) -> dict:
    """The org refused a change. When that is because it is not as the library says, one line says so, with how old the library is and the way on; and what was made before it goes into the library."""
    failed, made = (state.get("refused") or {}).get("error"), cb.progress(state)["exists"] if state.get("refused") else []
    if failed and STALE.search(str(failed)) and not state["from_library"].get("said_stale"):
        what = cb.title(cb.find(state, state["refused"]["step"]))
        line = (f"{orgrows.synced(state['from_library'].get('synced'))} Your org has changed since: {what} was not taken "
                f"({str(failed).removeprefix(what + ': ').rstrip('. ')}). " + (f"Made before that: {'; '.join(made)}. " if made else "Nothing was made. ") + onequestion.put([], "sync", "the library with your org again, and show you what changes")["text"])
        plan = _plan(state)
        out = {"tell_them": line, "next": "say that line and nothing else of it, and end the turn. On their yes to the resync:\n" + "\n".join(sync(plan, state.get("plan") or "plan.json"))}
        if not state["ids"].get("template"):  # the form is drawn and asked about again from the library as it is then; one that is there already goes on from this file
            state["stuck"] = line
            state.pop("yes", None)
            cb.ask_now(cb.sealed(state), None)
    before = state["from_library"].get("holds")
    state["from_library"]["stop"] = {"say": out["tell_them"], "next": out.get("next") or "say it, ask its question and end the turn"}
    update(state)
    if state["from_library"].get("failed") and BEHIND not in str(out["tell_them"]):  # nothing is there to publish, and the reply is ready: it says so
        state["from_library"]["published"] = state["from_library"]["not_there"] = True
        if isinstance(out["tell_them"], str):
            out = {**out, "tell_them": onequestion.with_line(out["tell_them"], BEHIND)}
            state["from_library"]["stop"]["say"] = out["tell_them"]
    if state["from_library"].get("holds") != before:
        out = {**out, "publish": calls(state), "next": THEN + ". Then " + str(out.get("next") or "say tell_them, ask its question and end the turn")}
    return out


def _plan(state: dict) -> dict:
    try:
        return json.loads(pathlib.Path(str(state.get("plan"))).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return state.get("as_planned") or {}


def keep(state: dict, plan: dict) -> None:
    """The names the new fields have in the org and the permission set made for them, in the plan, so a change to this form adds to the same set."""
    build = plan.setdefault("build", {})
    fields = [r for r in state["requests"] if r.get("type") == "CustomField" and r["step"] in state["done"]]
    for r in fields:
        cb.rename_field(plan, r["step"].removeprefix("field:").split(".")[-1], r["body"]["fullName"].split(".", 1)[1])
    made = next((r for r in state["requests"] if r["step"] == "set" and "set" in state["done"]), None)
    if made:
        opened = [r["say"].removeprefix("Access to ").removesuffix(": added.") for r in state["requests"] if r.get("object") == "FieldPermissions" and r["step"] in state["done"]]
        record = {"id": state["ids"]["set"], "org_id": state["namespace_check"]["org_id"], "made": state.get("given", {}).get("set"), "checked": state["namespace_check"]["checked"], "session": cb.here(),
                  **made["expect"], "opens": sorted(opened)}
        build["chat_permission_set"], build["permission_set"] = {**record, "seal": cb.seal(record)}, state["permission_set"]
