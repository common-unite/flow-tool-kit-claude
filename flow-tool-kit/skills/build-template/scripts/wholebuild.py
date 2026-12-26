"""One question for a whole chat build (issue 676).

A form with new fields used to be four questions, each with its own yes: the fields, the permission set, who gets it, the form. The dry
run (buildtemplate.py --dry-run --chat) now names all of it in the build's own question, and one yes covers exactly what that question
named:

    prepare   while the fields are not in the org yet: what the build will create first, read from the org and worded (its `lines`),
              and what those words cover, exactly (`covers`): every field's whole definition, the permission set's name and label, who gets it
    carried   each step's own file (newfields.py --chat fields, access and assign, then the dry run again) is written as before and
              compared with that, and the form with the plan the question was about (`as_planned`). Nothing in it that the question did
              not name: the same yes goes with it. Anything else, or a yes too old: the step asks its own question, which starts with what was not named

The yes is believed only from the sealed file of this chat it was given in (chatbuild.py). Somebody who is not signed in, and a set of
another's making, are never part of it: newfields.py stops or asks about each on its own. Python 3 standard library only.
"""
from __future__ import annotations

import contextlib
import re
import datetime
import hashlib
import json
import pathlib
import shlex
import sys
import time

import chatbuild as cb
import madesofar
import newfields
import savedanswers
import orgfacts
import orgsets
import unmoved
from sforg import BuildError

ONE_YES = ("One yes covers everything named here and nothing else. Whatever comes up that is not named here, I ask about first.")
ASK = ("ask it, as written, in its own message, and end the turn. On the yes: chatbuild.py yes with this question's id, which prints the steps in order. Somebody's name "
       "instead of a yes, or nobody: run this again with --give-to \"<name>\" (or nobody), and ask the question it prints")
COVERED = "Nothing to ask: the yes to the whole build named all of this. chatbuild.py next gives what to do now"
OWN, NOBODY = "the account this chat is connected with", "nobody"


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:16]


def drawn(plan: dict, namespace: str | None = None) -> dict:
    """What the plan draws, part by part: {part: digest}. Left out is what the steps write themselves: the build's own record, a
    component's check, and a new field's name under the org's namespace."""
    def same(node, key=None):
        if isinstance(node, dict):
            return {k: same(v, k) for k, v in node.items() if k not in ("checked", "built_shape")}
        if isinstance(node, list):
            return [same(v) for v in node]
        return node.removeprefix(f"{namespace}__") if key == "field" and namespace and isinstance(node, str) else node

    return {**{f"the plan's {k}": digest(same(v)) for k, v in plan.items() if k not in ("build", "components")},
            **{f"the plan's component {c.get('key')}": digest(same(c)) for c in plan.get("components") or []}}


def redrawn(now: dict, then: dict, namespace: str | None = None) -> list[str]:
    """What the plan draws now that is not what the question was about. `then`: the plan as it was asked about, with the reuse its yes named."""
    a, b = drawn(now, namespace), drawn(then, namespace)
    return [f"{part} changed since you answered" for part in sorted({*a, *b}) if a.get(part) != b.get(part)]


def prepare(plan: dict, missing: set, org: str, check: dict, reader, give_to: str | None = None, create: bool = False) -> dict | None:
    """What the build creates before the form: {"covers", "lines"}. {} when where the answers go is the person's choice first (a generic
    field fits one, or chat cannot create one yet): newfields.py --home asks it, and `create` says they chose new fields. None while a
    read is missing."""
    only = sorted(missing)
    try:
        if not all(newfields.chat_creates(f) for _, f in newfields.chosen(plan, only)) or not all(cb.route_on(newfields.ROUTE[x]) for x in ("access", "assign")):
            return {}
        fits = {} if create else newfields.generic_fits(plan, reader, only)
        have = cb.known_set(plan, check, reader)
        pairs = newfields.set_pairs(plan, None)
        taken = [] if have else reader.query(orgsets.taken_soql(pairs))
        library = getattr(reader, "library", None)  # who has a set is not in it: the question says whoever has it
        people = newfields.holders(have["id"], reader) if have and not library else []
        who = person(give_to, reader) if not have else None
        made = newfields.chat_fields(plan, org, check, reader, only)
        if reader.needs:
            return None
        if fits or not made:
            return {}
        name, label = (have["Name"], have["Label"]) if have else orgsets.free(pairs, taken)
    except newfields.NotYet as what:
        raise BuildError(newfields.not_yet_words(what)) from None
    except ValueError as error:
        raise BuildError(str(error)) from None
    creates = [r for r in made["requests"] if r["kind"] == "create"]
    held = newfields.held_by(people)
    covers = {"fields": {r["body"]["fullName"]: digest(r["body"]) for r in creates},
              "set": {"name": name, "label": label, **({"id": have["id"], "held": held} if have else {})},
              "people": None if have else who["people"], "users": {} if have else who["users"]}
    these = "this field" if len(creates) == 1 else f"these {len(creates)} fields"
    rows = newfields.summary(plan, only)
    lines = [f"- The new field {r['label']}: {r['api_name']}, {r['type']}, on {r['object']}" + newfields.short_said(r) for r in rows]
    if have:
        lines += [f"- Read and Edit on {these} and nothing else, added to the permission set {name}, which I made for this form before"
                  + (f". Whoever has it will see and fill in {these}" if library else f". {newfields.said_held(held)} {'has' if len(held) == 1 else 'have'} it, and will see and fill in {these}" if held else ". Nobody has it yet")]
    else:
        lines += [f"- The permission set {label} (API name {name}), with Read and Edit on {these} and nothing else",
                  f"- That permission set given to {who['said']}" + ("" if who["people"] else f": nobody sees {these} until somebody has it"),
                  f"To give it to somebody{' else' if who['people'] else ''}, say their name instead of yes" + (", or say nobody." if who["people"] else ".")]
    full = creates[0]["body"]["fullName"].split(".", 1)[1]
    prefixed = [f"Your org puts {space}__ in front of every new name, so {full.removeprefix(f'{space}__')} is stored as {full}."] if (space := check["namespace"]) else []
    change = ["Before the form, it creates what the form needs and your org does not have:", *lines, *([] if have else filter(None, [newfields.for_whom(plan)])),
              *newfields.left_out(plan, space),  # the form's other fields of the org's own, never opened (issue 679)
              *([cb.namespace_line(check, full)] if only else []), ONE_YES]
    return {"covers": covers, "creates": creates, "rows": rows, "new_form": [*(x.partition(": nobody sees")[0] for x in lines), *prefixed], "lines": change}  # new_form: said in a new form's own question (newquestion, which says who sees them once), lines: in a change's


def person(give_to: str | None, reader) -> dict:
    """Who the question names: the account this chat is connected with (the org says whose it is only once that account made the set),
    the one active user of the name Setup shows (or of that username), or nobody. The yes is to that user's record: its Id, name and
    username are kept, and each is compared again before anything is given."""
    if not give_to and getattr(reader, "library", None):
        import fromlibrary
        return fromlibrary.owner(reader.library)
    if not give_to or give_to.casefold() == NOBODY:
        return {"people": [] if give_to else OWN, "said": NOBODY if give_to else OWN, "users": {}}
    user = newfields.person_named(give_to, reader)
    users = reader.query(newfields.users_soql([user])) if user else []
    if reader.needs:
        return {"people": [], "said": "", "users": {}}
    if any(u.get("UserType") == "Guest" for u in users):
        raise newfields.NotYet("giving something to anyone who is not signed in (a guest user)", "The person does it in Setup")
    found = newfields.known_people([user], users, "", OWN)
    if not all(active for *_, active in newfields.identities(users).values()):
        raise ValueError(f"{found['said'][0].replace(', not active in the org', '')} is not active in this org, so nothing is asked and nothing is given. Ask who else gets it")
    return {"people": found["people"], "said": ", ".join(found["said"]), "users": newfields.identities(users)}


# ---------------------------------------------------------------- each step, against what the yes named
def unnamed(state: dict, covers: dict, asked_lines=(), done_lines=(), learned=()) -> list[str]:
    """What this step would do that the question did not name, in words. Empty: the yes covers all of it."""
    creates = [r for r in state["requests"] if r["kind"] != "read"]
    if state.get("change") == "fields":
        return [f"the field {r['label']}" for r in creates if covers["fields"].get(r["body"]["fullName"]) != digest(r["body"])]
    if state.get("change") == "access":
        wanted, out = covers["set"], []
        if "id" in wanted:
            same = (state.get("set_record") or {}).get("id") == wanted["id"] and state.get("held_by") == wanted["held"]
        else:
            same = not state.get("set_record") and ((state.get("permission_set"), state.get("set_label")) == (wanted["name"], wanted["label"]) or renamed(state, wanted))
        out += [] if same else [f"the permission set {state.get('set_label') or state.get('permission_set')} as it is now"]
        out += [f"giving it to {OWN}" for r in creates if r.get("object") == "PermissionSetAssignment" and (covers["people"] != OWN or r["body"]["AssigneeId"] != cb.whole_id("owner"))]
        return out + [f"access to {r['body']['Field']}" for r in creates if r.get("object") == "FieldPermissions" and r["body"]["Field"] not in covers["fields"]]
    if state.get("change") == "assign":
        gives, people = state.get("gives") or {}, covers["people"]
        out = [] if gives.get("set") in (covers["set"]["name"], covers["set"].get("made_as")) and "id" not in covers["set"] else [f"the permission set {gives.get('set') or 'your org has'}"]
        # the very user records the question named, each as it was then: never a name alone (issue 689)
        if people is None or not (gives.get("own") if people == OWN else gives.get("users") and gives["users"] == covers.get("users")
                                  and {p[:15] for p in gives.get("people") or []} == set(gives["users"])):
            out.append(f"giving it to {', '.join(gives.get('names') or ['them'])}")
        return out + [f"that it lets them {x}" for x in gives.get("opens") or ["do anything"] if x not in {f"see and change {f}" for f in covers["fields"]}]
    if "build_mode" in state:
        facts = [*(state.get("learned") or []), *learned]
        known = {x for line in (*asked_lines, *done_lines) for x in without_learned(facts, line)}
        return [x.removeprefix("- ") for x in without_learned(facts, state.get("full") or cb.as_asked(state["ask"])) if x not in known and not only_counts(state, x)]
    return ["this change"]


def given_at_once(state: dict, old: dict) -> dict:
    """The access step, giving the new set to the account that has just made it, when the yes named that account (issue 734). The set was made in this very file, so all it
    opens is what this file sent, and reading its contents before giving it said nothing new: ten reads for one. Any other set, or person, has its own step."""
    covers = ((old.get("whole") or {}).get("covers") or {})
    if not old.get("yes") or covers.get("people") != OWN or "id" in (covers.get("set") or {"id": ""}) or state.get("set_record") or not any(r["step"] == "set" for r in state["requests"]):
        return state
    name = state["permission_set"]
    if user := who_is(old).get("signed_in"):  # who makes a set is the account that is signed in, and the read after this yes said who that is
        state["ids"]["owner"] = user["Id"]
    who = cb.read("owner", f"SELECT Id, CreatedById FROM PermissionSet WHERE Id = '{cb.whole_id('set')}'", "owner", "Which account made it.")
    give = {**newfields.assignments(cb.whole_id("set"), {"people": [cb.whole_id("owner")], "names": [OWN]})[0], "say": f"The permission set {name} for {OWN}: added."}
    return {**state, "requests": [*state["requests"], *([] if user else [{**who, "field": "CreatedById"}]), {**give, "waits_for": cb.waits(give)}]}


def who_is(old: dict) -> dict:
    """What the one read after this yes said of the account, from the last step that has it."""
    for file in reversed(list((old.get("steps") or {}).values())):
        try:
            at = cb.load(pathlib.Path(file))
        except (BuildError, OSError, ValueError):
            continue
        if at.get("org_yes") == old.get("yes_id") and at.get("as_user"):
            return {k: at[k] for k in ("signed_in", "as_user") if k in at}
    return {}


def renamed(state: dict, wanted: dict) -> bool:
    """Whether the set this step makes is the one the question named under the next free name, because somebody made one of that name since: a set of its own as
    before, with the same fields, given to nobody the question did not name. It is told, and never asked about again (issue 723). Adding to a set that is there is not this."""
    return bool(state.get("change") == "access" and "id" not in wanted and not state.get("set_record") and state.get("permission_set") != wanted["name"]
                and re.fullmatch(re.escape(wanted["name"]) + r"_\d+", str(state.get("permission_set"))))


def without_learned(learned: list, text: str) -> list[str]:
    """The lines of the form's question that say what this build does. Left out is what it only learned from the org (`learned`: who can fill it in, a choice the org's
    list lacks, a form of the same name): it creates nothing more, so it is told and never asked about again (issue 723). A changed plan is redrawn's."""
    for fact in sorted((x for x in learned if x.strip()), key=len, reverse=True):
        text = text.replace(fact, "")
    return [" ".join(x.split()) for x in text.split("\n") if x.strip()]


def learned_since(state: dict, asked: str) -> list[str]:
    return [x for x in state.get("learned") or [] if x.strip() and x not in asked]


def only_counts(state: dict, line: str) -> bool:
    """A line of an update's question that says how many records it saves and where. Each change has a line of its own under it, and those are what is compared (issue 723)."""
    return (state.get("yes_to") or {}).get("do") == ["update"] and bool(re.match(r"Update this form in .*\d+ .*:$|- Page \d+(?:, |$)(?!of )", line))


def usable(old: dict, new: dict) -> str | None:
    """Why the yes in that file starts nothing here, or None. What is no yes to a whole build at all is an error, never a question."""
    asked = old.get("question") or {}
    if not old.get("whole") or not old.get("yes") or not asked.get("answered"):
        raise BuildError("--answered takes the file whose question named the whole build and had its yes (chatbuild.py yes); this one has none. Ask its question first.")
    if (old.get("namespace_check") or {}).get("org_id") != (new.get("namespace_check") or {}).get("org_id"):
        raise BuildError("The yes was given for another org, so it starts nothing here.")
    return "that yes was given in another chat, or more than two hours ago" if cb.stale(old) else None


def read_since(rows: str | None, old: dict) -> bool:
    """Whether the answers in this file came after that very yes, and just now: next_steps names a step's file of rows by the yes, whose id is made when
    it is given, and the oldest of its answers was saved within cb.JUST_READ (in a folder, one new answer makes no other one new). Each file counts once: used again, its older answers are not known to be new."""
    path, yes_id = pathlib.Path(str(rows or "")), str(old.get("yes_id") or "")
    try:
        new = bool(yes_id) and path.stem.endswith(f"-{yes_id[:6]}") and path.name not in old.get("rows_used", []) and time.time() - savedanswers.oldest(path) <= cb.JUST_READ.total_seconds()
    except OSError:
        return False
    old["rows_used"] = [*old.get("rows_used", []), path.name]
    return new


def past(old: dict, step: str, out: str | None) -> None:
    """Nothing is written past a step that stopped, or that was not read back as it was sent, whatever yes came before (refused-commands.md): each step under this yes is looked at in its own file. Then
    this step is one of them."""
    steps = old.get("steps") or {}
    for name, file in steps.items():
        try:
            at = cb.load(pathlib.Path(file))
        except (BuildError, OSError, ValueError):
            at = {}
        stopped = not at or any(at.get(k) for k in ("refused", "stuck", "unclear", "look_again")) or at.get("checked") is False
        if stopped or name != step and not at.get("checked"):
            raise BuildError(f"{'the ' + name + ' step stopped' if stopped else 'the ' + name + ' step was not read back and checked'} ({pathlib.Path(file).name}), so nothing more is written under that yes. "
                             + (f"Say what is there and what is missing (chatbuild.py next {shlex.quote(str(file))} says it), then run buildtemplate.py's dry run again and ask its question"
                                if stopped else f"Finish it first: chatbuild.py next, sent (next --org for the read of the org), reads and check with {shlex.quote(str(file))}, then this command again"))
    if out:
        old["steps"] = {**steps, step: str(pathlib.Path(out).resolve())}
        cb.sealed(old)


def carried(new: dict, old: dict, done_lines=(), then: dict | None = None, rows: str | None = None) -> dict:
    """The step's file with the whole build's yes, when that question named all it does. Else its own question, which says first what was not named.
    `then`, for the form: the plan that question was about.
    rows: the step's own file of answers. When they came after that yes, just now, they are the read that follows a yes, and the first change does
    not wait for the same ones a second time (issue 721: a new permission set was read three times)."""
    old_yes = usable(old, new)
    if new.get("change") == "fields":  # the first thing this yes writes: the form's own records are looked at before it too
        new["requests"] = [*unmoved.ahead(old), *new["requests"]]
    left = [] if old_yes else unnamed(new, old["whole"]["covers"], old["whole"]["asked"], done_lines, old.get("learned") or ())
    if not old_yes and "build_mode" in new:  # the form itself: its question names pages and sections, so each question on them is held to the plan
        left += redrawn(new.get("as_planned") or {}, then or {}, (new.get("namespace_check") or {}).get("namespace"))
    if not old_yes and not left:
        cb.asked_last().over(new)  # the step's own question is never asked
        unmoved.as_asked(new, old)
        new.update(root=old.get("root"), part_of_a_whole=True, **({"beside": old["beside"]} if old.get("beside") else {}), then=madesofar.then(old, new.get("change")))
        new.update(question={**new["question"], "answered": True}, yes=old["yes"], yes_id=cb.uuid.uuid4().hex, org_yes=old["yes_id"], **who_is(old), session=old["session"], active=cb.now().isoformat(),
                   next=COVERED)
        if new.get("change") == "fields":  # the read of each field, which is made anyway, says its stored name (chatbuild.check)
            names = next((r for r in new["requests"] if "names_of" in r), None)
            new["requests"] = [r for r in new["requests"] if r is not names]
            new.update({"names_of": names["names_of"]} if names else {})
        news = learned_since(new, "\n".join([*((old.get("whole") or {}).get("asked") or []), old.get("full") or "", cb.as_asked((old.get("question") or {}).get("text"))])) if "build_mode" in new else []
        if renamed(new, old["whole"]["covers"]["set"]) if old.get("whole") else False:
            was = old["whole"]["covers"]["set"]
            was["made_as"] = new["permission_set"]  # the step that gives it to the person the question named looks for this one
            news = [f"Your org has another permission set named {was['label']} now, made since your yes. I leave that one alone and make this form's own as {new['set_label']}, with the same access and nothing more."]
        new.update({"say_now": news, "next": f"Say each line of say_now, asking nothing. {COVERED}"} if news else {})
        folder = pathlib.Path(str(old.get("plan") or "plan.json")).parent
        if read_since(rows, old) and new["namespace_check"].get("namespace") == old["namespace_check"].get("namespace"):  # the same org: usable
            if "build_mode" not in new:  # the form's file can hold answers of the question itself (still_stands)
                cb.just_read(new)
            orgfacts.checked(folder, old, rows)
        elif orgfacts.checked(folder, old):  # the names were read after this very yes; one taken since is refused by the org itself. Which org this step writes to is read again (cb.give)
            new["done"] = [*new.get("done", []), *(r["step"] for r in new["requests"] if r["step"] == "names" and "names" not in new.get("done", []))]
        if new.get("whole"):
            orgfacts.same_yes(folder, old, new)
        old["active"] = cb.now().isoformat()  # the build goes on, so its yes is not one left for hours
        cb.sealed(old)
        return cb.sealed(new)
    why = f"I ask again, because {old_yes}." if old_yes else f"Your yes did not name this, so I ask about it on its own: {'; '.join(left)}."
    new["question"] = cb.question(f"{why}\n{cb.as_asked(new['ask'])}", like=new["question"])
    new["ask"] = new["question"]["text"]
    return cb.sealed(new)


def names_read(state: dict, rows: dict) -> tuple[list, list]:
    """(the fields whose own definition, read back after they were made, does not say the name the org stored them under, a line for each stored under another name than was sent): no read of its own
    asks for the names (issue 803)."""
    got = []
    for step in state["names_of"]:
        with contextlib.suppress(BuildError):
            got += cb.answer_rows(rows.get(step))
    renamed = cb.stored_names(state, state, got)[1]
    return [x for x in state["names_of"] if x in state["done"] and f"{x}/name" not in state["ids"]], [f"Your org stored {a} as {b}, which is the name used from here." for a, b in renamed]


def still_stands(file: str | None, first: bool = False) -> dict:
    """{key: rows}: the answers the question with this yes was made of that nothing the yes started can have changed, so the form's own run does not
    ask the org for them again (issue 712: 27 of its 27 reads were the question's own, on a form with two new fields). Only this chat's file, its
    rows as they were when it was asked, for half an hour; its fields, its lists and its access are read again every time. first: nothing is written under this
    yes yet, so all it was made of stands (issue 803)."""
    try:
        old = cb.load(pathlib.Path(file)) if file else {}
        settled = (old.get("whole") or {}).get("read" if first else "settled") or {}
        if not settled or not old.get("yes") or cb.stale(old) or cb.now() - datetime.datetime.fromisoformat(old["whole"]["settled_at"]) > cb.SETTLED_FOR:
            return {}
        try:
            rows = cb.saved_answers(old["rows_file"])
        except BuildError as error:  # said by its name, and the org is asked again: nothing is taken for an answer
            print(f"warning: {error}. The org is read again for them", file=sys.stderr)
            return {}
    except (BuildError, OSError, KeyError, TypeError, ValueError):
        return {}
    return {**(old["whole"].get("lacked") or {} if first else {}), **{k: rows[k] for k, of in settled.items() if k in rows and cb.row_digest(rows[k]) == of}}


def next_steps(state: dict, file: str = "<this file>") -> str:
    """What the yes starts, in order, each command whole: it runs as it is printed, and none writes over the file that holds the yes
    (issue 689). The form's own requests wait: they are written again once the fields are there."""
    plan, answered = shlex.quote(str(state.get("plan") or "plan.json")), f"--answered {shlex.quote(file) if file != '<this file>' else file}"
    people, fields = state["whole"]["covers"]["people"], ",".join(sorted(newfields.called(state.get("as_planned") or {}, f) for f in state["whole"]["covers"]["fields"]))
    out = {step: cb.another_file(f"{step}.json", file) for step in ("fields", "access", "assign", "form-requests")}
    rows = {step: f"rows-{step}-{str(state.get('yes_id') or 'new')[:6]}.json" for step in out}  # of this yes alone: an earlier round's answers are never read again
    newer = f"python3 scripts/newfields.py {plan} --chat"
    steps = [f"{newer} fields --only {fields} --rows {rows['fields']} {answered} --out {out['fields']}",
             f"{newer} access --from {out['fields']} --rows {rows['access']} {answered} --out {out['access']}"]
    if people == OWN and "id" not in state["whole"]["covers"]["set"]:
        people = []  # the access step gives it (given_at_once), or prints that its own step does
    steps += [f"{newer} assign{'' if people == OWN else ''.join(f' --person {p}' for p in people)} --rows {rows['assign']} {answered} --out {out['assign']}"] if people else []
    steps += [f"python3 scripts/buildtemplate.py {plan} --dry-run --chat{cb.run_with(state)} --org-rows {rows['form-requests']} {answered} --out {out['form-requests']}"]
    return ("That yes covers all of it, and no step asks again unless it prints a question. Run these in order, as printed, each file it writes through chatbuild.py "
            "next, sent (next --org for the read of the org), reads and check before the one after it. Each has its own new file of rows (save the answers of the reads it prints there), since every step changes what the org answers: "
            + "; ".join(f"{n}. {x}" for n, x in enumerate(steps, 1)))
