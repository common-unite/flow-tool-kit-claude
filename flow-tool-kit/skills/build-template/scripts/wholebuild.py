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

import datetime
import hashlib
import json
import pathlib
import shlex

import chatbuild as cb
import newfields
import orgsets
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
        people = newfields.holders(have["id"], reader) if have else []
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
    lines = ["Before the form, it creates what the form needs and your org does not have:"]
    lines += [f"- The new field {r['label']}: {r['api_name']}, {r['type']}, on {r['object']}" + newfields.short_said(r) for r in rows]
    if have:
        lines += [f"- Read and Edit on {these} and nothing else, added to the permission set {name}, which I made for this form before"
                  + (f". {newfields.said_held(held)} {'has' if len(held) == 1 else 'have'} it, and will see and fill in {these}" if held else ". Nobody has it yet")]
    else:
        lines += [f"- The permission set {label} (API name {name}), with Read and Edit on {these} and nothing else",
                  f"- That permission set given to {who['said']}" + ("" if who["people"] else f": nobody sees {these} until somebody has it"),
                  "To give it to somebody else, say their name instead of yes" + (", or say nobody." if who["people"] else "."), newfields.for_whom(plan)]
    lines += newfields.left_out(plan, check["namespace"])  # the form's other fields of the org's own, never opened (issue 679)
    lines += [x for x in (cb.namespace_line(check, only and creates[0]["body"]["fullName"].split(".", 1)[1]),) if x]
    return {"covers": covers, "lines": [*lines, ONE_YES]}


def person(give_to: str | None, reader) -> dict:
    """Who the question names: the account this chat is connected with (the org says whose it is only once that account made the set),
    the one active user of the name Setup shows (or of that username), or nobody. The yes is to that user's record: its Id, name and
    username are kept, and each is compared again before anything is given."""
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
def unnamed(state: dict, covers: dict, asked_lines=(), done_lines=()) -> list[str]:
    """What this step would do that the question did not name, in words. Empty: the yes covers all of it."""
    creates = [r for r in state["requests"] if r["kind"] != "read"]
    if state.get("change") == "fields":
        return [f"the field {r['label']}" for r in creates if covers["fields"].get(r["body"]["fullName"]) != digest(r["body"])]
    if state.get("change") == "access":
        wanted, out = covers["set"], []
        if "id" in wanted:
            same = (state.get("set_record") or {}).get("id") == wanted["id"] and state.get("held_by") == wanted["held"]
        else:
            same = not state.get("set_record") and (state.get("permission_set"), state.get("set_label")) == (wanted["name"], wanted["label"])
        out += [] if same else [f"the permission set {state.get('set_label') or state.get('permission_set')} as it is now"]
        return out + [f"access to {r['body']['Field']}" for r in creates if r.get("object") == "FieldPermissions" and r["body"]["Field"] not in covers["fields"]]
    if state.get("change") == "assign":
        gives, people = state.get("gives") or {}, covers["people"]
        out = [] if gives.get("set") == covers["set"]["name"] and "id" not in covers["set"] else [f"the permission set {gives.get('set') or 'your org has'}"]
        # the very user records the question named, each as it was then: never a name alone (issue 689)
        if people is None or not (gives.get("own") if people == OWN else gives.get("users") and gives["users"] == covers.get("users")
                                  and {p[:15] for p in gives.get("people") or []} == set(gives["users"])):
            out.append(f"giving it to {', '.join(gives.get('names') or ['them'])}")
        return out + [f"that it lets them {x}" for x in gives.get("opens") or ["do anything"] if x not in {f"see and change {f}" for f in covers["fields"]}]
    if "build_mode" in state:
        known = {*asked_lines, *done_lines}
        return [x.removeprefix("- ") for x in cb.as_asked(state["ask"]).split("\n") if x not in known]
    return ["this change"]


def fewer(new: dict, old: dict) -> list[str]:
    """What a whole build written again (its yes named components to reuse) would create that the question did not name."""
    now, then = new["whole"]["covers"], old["whole"]["covers"]
    out = [f"the field {f.split('.', 1)[1]}" for f, of in now["fields"].items() if then["fields"].get(f) != of]
    out += [f"the permission set {now['set']['label']} as it is now"] if now["set"] != then["set"] else []
    whom = ", ".join(f"{name} ({username})" for name, username, _ in now["users"].values()) or now["people"] or NOBODY
    return out + ([f"giving that permission set to {whom}"] if (now["people"], now["users"]) != (then["people"], then.get("users")) else [])


def unasked(new: dict, old: dict, done_lines=()) -> list[str]:
    """The lines of the form's own question, written again with the reuse its yes named, that the person was not shown. What the build only
    points at is that reuse itself, so that sentence is no news."""
    def lines(state: dict) -> list[str]:
        text = "\n".join((state.get("whole") or {}).get("asked") or cb.as_asked(state["ask"]).split("\n"))
        text = text.replace(cb.reused_line(state["reused"]), "") if state.get("reused") else text
        return [" ".join(x.split()) for x in text.split("\n") if x not in (state.get("who_can") or [])]  # who can fill it in is no act of this build's
    known = {*lines(old), *done_lines}
    return [x.removeprefix("- ") for x in lines(new) if x not in known]


def usable(old: dict, new: dict, reuse: bool = False) -> str | None:
    """Why the yes in that file starts nothing here, or None. What is no yes to a whole build at all is an error, never a question."""
    asked = old.get("question") or {}
    if not (old.get("whole") or reuse) or not old.get("yes") or not asked.get("answered"):
        raise BuildError("--answered takes the file whose question named the whole build and had its yes (chatbuild.py yes); this one has none. Ask its question first.")
    if (old.get("namespace_check") or {}).get("org_id") != (new.get("namespace_check") or {}).get("org_id"):
        raise BuildError("The yes was given for another org, so it starts nothing here.")
    return "that yes was given in another chat, or more than two hours ago" if cb.stale(old) else None


def carried(new: dict, old: dict, done_lines=(), then: dict | None = None, reuse: bool = False) -> dict:
    """The step's file with the whole build's yes, when that question named all it does. Else its own question, which says first what was not named.
    `then`, for the form: the plan that question was about, with the reuse its yes named. `reuse`: this is that same question written again
    with the reuse, whether or not a field is still missing, so its age, its plan and its words are checked all the same (issue 689)."""
    old_yes = usable(old, new, reuse)
    left = [] if old_yes else [*(fewer(new, old) if new.get("whole") else []), *unasked(new, old, done_lines)] if reuse else unnamed(new, old["whole"]["covers"], old["whole"]["asked"], done_lines)
    if not old_yes and "build_mode" in new:  # the form itself: its question names pages and sections, so each question on them is held to the plan
        left += redrawn(new.get("as_planned") or {}, then or {}, (new.get("namespace_check") or {}).get("namespace"))
    if not old_yes and not left:
        new.update(question=old["question"] if reuse else {**new["question"], "answered": True}, yes=old["yes"], yes_id=cb.uuid.uuid4().hex, session=old["session"], active=cb.now().isoformat(),
                   next=COVERED)
        old["active"] = cb.now().isoformat()  # the build goes on, so its yes is not one left for hours
        cb.sealed(old)
        return cb.sealed(new)
    why = f"I ask again, because {old_yes}." if old_yes else f"Your yes did not name this, so I ask about it on its own: {'; '.join(left)}."
    new["question"] = cb.question(f"{why}\n{cb.as_asked(new['ask'])}")
    new["ask"] = new["question"]["text"]
    return cb.sealed(new)


def still_stands(file: str | None) -> dict:
    """{key: rows}: the answers the question with this yes was made of that nothing the yes started can have changed, so the form's own run does not
    ask the org for them again (issue 712: 27 of its 27 reads were the question's own, on a form with two new fields). Only this chat's file, its
    rows as they were when it was asked, for half an hour; the org's identity, its fields, its lists and its access are read again every time."""
    try:
        old = cb.load(pathlib.Path(file)) if file else {}
        settled = (old.get("whole") or {}).get("settled") or {}
        if not settled or not old.get("yes") or cb.stale(old) or cb.now() - datetime.datetime.fromisoformat(old["whole"]["settled_at"]) > cb.SETTLED_FOR:
            return {}
        rows = json.loads(pathlib.Path(old["rows_file"]).read_text(encoding="utf-8"))
    except (BuildError, OSError, KeyError, TypeError, ValueError):
        return {}
    return {k: rows[k] for k, of in settled.items() if k in rows and cb.row_digest(rows[k]) == of}


def next_steps(state: dict, file: str = "<this file>") -> str:
    """What the yes starts, in order, each command whole: it runs as it is printed, and none writes over the file that holds the yes
    (issue 689). The form's own requests wait: they are written again once the fields are there."""
    plan, answered = shlex.quote(str(state.get("plan") or "plan.json")), f"--answered {shlex.quote(file) if file != '<this file>' else file}"
    people, fields = state["whole"]["covers"]["people"], ",".join(sorted(f.split(".", 1)[1] for f in state["whole"]["covers"]["fields"]))
    out = {step: cb.another_file(f"{step}.json", file) for step in ("fields", "access", "assign", "form-requests")}
    rows = {step: f"rows-{step}-{str(state.get('yes_id') or 'new')[:6]}.json" for step in out}  # of this yes alone: an earlier round's answers are never read again
    newer = f"python3 scripts/newfields.py {plan} --chat"
    steps = [f"{newer} fields --only {fields} --rows {rows['fields']} {answered} --out {out['fields']}",
             f"{newer} access --from {out['fields']} --rows {rows['access']} {answered} --out {out['access']}"]
    steps += [f"{newer} assign{'' if people == OWN else ''.join(f' --person {p}' for p in people)} --rows {rows['assign']} {answered} --out {out['assign']}"] if people else []
    steps += [f"python3 scripts/buildtemplate.py {plan} --dry-run --chat{cb.run_with(state)} --org-rows {rows['form-requests']} {answered} --out {out['form-requests']}"]
    return ("That yes covers all of it, and no step asks again unless it prints a question. Run these in order, as printed, each file it writes through chatbuild.py "
            "next, sent, reads and check before the one after it. Each has its own new file of rows (save the answers of the reads it prints there), since every step changes what the org answers: "
            + "; ".join(f"{n}. {x}" for n, x in enumerate(steps, 1)))
