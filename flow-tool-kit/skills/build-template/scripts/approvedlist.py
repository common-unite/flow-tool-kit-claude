"""The yes to the first canvas's reply, taken for the build when that reply named everything the build creates (issue 721).

form-design's reply after a first canvas lists what a yes builds and ends with "Shall I build it in <org>?" (closing.creates, issue
717). The build then asked once more, for a permission set that list had named. Now the dry run is given their whole message
(--approved) and compares each thing it would create with that list, made again from the plan the canvas was drawn from, never from
the plan as it is now and never from the chat's memory:

    all of it named   the same yes goes with the build's own question, read by chatbuild.say_yes as any answer is, and nothing is asked
    anything else     the build's question is asked, and starts with exactly what the list did not name
    no plain yes      the build's question is asked, as without --approved
    another id        the same: a yes answers the one question whose id it names (--question), and that id is made of the design as it was drawn (issue 784)

A thing is named only by the list's own words. Who gets the permission set, that the org is production, a change to a form that is there and a
component nobody was told of are each a thing of their own. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import buildlist  # the list's own words: one copy, so this comparison and the list cannot drift apart
import canvasdrift
import chatbuild as cb
import formchange
import newfields
import newquestion
import orgdesign
import ownheader
import siblings
import yesgives
import whatiswritten
import whichorg

MADE = {cb.TEMPLATE, cb.PAGE, cb.SECTION}


def closing():
    """form-design's own words for the list, or None when that skill is not beside this one."""
    try:
        folder = siblings.find(str(pathlib.Path(__file__).resolve().parents[1]), "form-design", subdir="scripts", markers=["formdesign/closing.py"])
        if folder not in sys.path:
            sys.path.append(folder)
        from formdesign import closing as words
        return words if hasattr(words, "creates") and hasattr(words, "org_name") else None
    except (siblings.NotFound, ImportError):
        return None


def _counts(plan: dict) -> tuple[int, int]:
    pages = plan.get("pages") or []
    return len(pages), sum(len(p.get("sections") or []) for p in pages)


def _new_fields(plan: dict, namespace: str | None) -> dict:
    """{(its object, its name): its type} for each new field, by the builder's own list. Two objects can have a field of one name."""
    return {(formchange.plain_object(r["object"], namespace), formchange.plain_field(r["api_name"], namespace)): r["type"] for r in newfields.summary(plan)}


def _fields_not_named(covers: dict, plan: dict, drawn: dict, namespace: str | None) -> list[str]:
    drew, now, out = _new_fields(drawn, namespace), _new_fields(plan, namespace), []
    for full in covers["fields"]:
        obj, name = full.split(".", 1)
        key = (formchange.plain_object(obj, namespace), formchange.plain_field(name, namespace))
        if key not in drew:
            out.append(f"the new field {name} on {obj}")
        elif now.get(key) != drew[key]:
            out.append(f"the new field {name} on {obj} as {now.get(key)}, where the list said {drew[key]}")
    return out


def _set_named(covers: dict, drawn: dict) -> bool:
    """Whether the set is the one the list named. Under the next free number it is that one still, since another set had the name (told, issue 723)."""
    first = newfields.permission_set_name(drawn)
    return covers["set"]["name"] == first or covers["set"]["name"] in [name for name, _ in newfields.set_pairs(drawn, None)]


def _reuses(plan: dict) -> set[str]:
    return {str((c.get("library_match") or {}).get("name") or c.get("name")) for c in plan.get("components") or [] if c.get("library_match") or c.get("decision") == "reuse"}


def not_named(state: dict, plan: dict, drawn: dict | None, told: set = frozenset()) -> list[str]:
    """What this build does that the reply after the canvas did not name, each in words. Empty: its yes covers all of it."""
    words = closing()
    if words is None or drawn is None:
        return ["what the list after the canvas named, which I cannot read here"]
    named, org = words.creates(drawn), words.org_name(drawn)
    ours, out = str(state["namespace_check"].get("name") or ""), []
    if not org or org.casefold() != ours.casefold():
        out.append(f"the org, {ours or 'which has no name'}")
    elif (seen := str(((drawn.get("intake") or {}).get("org_read") or {}).get("org_id") or "")) and seen[:15] != str(state["namespace_check"].get("org_id") or "")[:15]:
        out.append(f"that this is another org named {ours} than the one the design was checked against")
    if not state["org"].startswith(f"{ours} (a sandbox or scratch org)") and not ("(production)" in state["org"] and (buildlist.PRODUCTION in named or "production" in told)):
        out.append(f"that {ours} is " + ("production, not a sandbox" if "(production)" in state["org"] else "a sandbox or not, which I cannot tell"))
    writes = [r for r in state["requests"] if r["kind"] != "read"]
    if any(r.get("object") == cb.TEMPLATE and r["kind"] != "create" for r in writes) or not any(r.get("object") == cb.TEMPLATE for r in writes):
        out.append("changing a form your org has already")
    out += [f"{cb.title(r)}" for r in writes if r.get("object") not in MADE and not r.get("covered") and not ownheader.on_the_list(r, drawn, state.get(ownheader.KEY) or {})]
    made = tuple(sum(r.get("object") == obj for r in writes) for obj in (cb.PAGE, cb.SECTION))
    if made != _counts(drawn):
        out.append(f"{made[0]} pages and {made[1]} sections, where the canvas had {_counts(drawn)[0]} and {_counts(drawn)[1]}")
    ask = state["ask"].split("\n")
    if canvasdrift.HEAD in ask:
        after = ask[ask.index(canvasdrift.HEAD) + 1:]
        out += [x.removeprefix("- ") for x in after[:next((n for n, x in enumerate(after) if not x.startswith("- ")), len(after))]]
    out += [f"reusing {m.get('label') or m['name']} for {m.get('section')}" for m in state.get("library") or [] if m["name"] not in _reuses(drawn)]
    covers = (state.get("whole") or {}).get("covers")
    if covers:
        out += _fields_not_named(covers, plan, drawn, state["namespace_check"].get("namespace"))
        if "id" in covers["set"]:
            out.append(f"access to the new fields added to the permission set {covers['set']['label']}, which was made for this form before")
        elif buildlist.ONE_SET not in named or not _set_named(covers, drawn):
            out.append(f"the permission set {covers['set']['label']}")
        me = (state.get("from_library") or {}).get("me") or {}
        if covers["people"] and not (covers["people"] == "the account this chat is connected with" and buildlist.GIVEN_TO in named or covers["people"] == me.get("people") and f"given to {me['said']}" in named):
            who = covers["people"] if isinstance(covers["people"], str) else ", ".join(f"{name} ({username})" for name, username, _ in covers["users"].values())
            out.append(f"giving that permission set to {who}")
    return out


def _told_before(state: dict, drawn: dict | None) -> tuple:
    """How the build's own lines begin that say what the reply said before the yes (issue 734): what guests will not see, when it is the same fields on the same
    sites with the same sets to open them, and that the org's Form Style cannot be read."""
    if not _said_from_the_org(state, drawn):
        return ()
    read = drawn["intake"]["org_read"]
    then, now = (read.get("guests") or {}).get("facts"), state.get("guest_facts")
    return (*([whichorg.SIGNS_IN, whichorg.NOT_SAID] if read.get("signs_in") else []), *(["Signed out on ", newquestion.NOT_SEEN] if then and then == now else []),
            *(["For every style not asked for here, this form takes your org's own Form Style"] if read.get("styles_shut") else []))


def told_now(state: dict, already: str = "", before: tuple = ()) -> list[str]:
    """What the build's question says beside the things it makes: said as statements, since the question itself is not asked."""
    lines = [" ".join(x.replace(already, " ").split()) if already and already in x else x for x in cb.as_asked(state["ask"]).split("\n")[1:-1]]
    return [x for x in lines if x and not x.startswith(("- ", "One yes covers", "To give it to", "To build it new instead", *before)) and not x.endswith(":")]


def _said_from_the_org(state: dict, drawn: dict | None) -> list[str]:
    """The lines about the org the canvas reply was given to say, made again from what was read for the draw (issue 734): the one source, whatever the chat passes on.
    None of another org's: the answers must be of the org this build writes to, by its Id."""
    read, ours = ((drawn or {}).get("intake") or {}).get("org_read") or {}, str((state.get("namespace_check") or {}).get("org_id") or "")[:15]
    return orgdesign.said(drawn) if read.get("org_id") and str(read["org_id"])[:15] == ours and not read.get("other") else []


def _told(state: dict, plan: dict, drawn: dict | None, lines: str | None) -> set[str]:
    """What the canvas reply's lines about the org said, those the draw made from its own reads, or an ORG READ's passed on (--org-read, issue 726). A line counts
    only whole, and only with this org's own name or this form's: "<org> is production, not a sandbox." and buildlist.SAME_NAME."""
    lines = "\n".join([lines or "", *_said_from_the_org(state, drawn)])
    said = {re.sub(r"\s+", " ", x).strip(" -*\t\"\u201c\u201d").casefold() for x in re.split(r"\n|(?<=[a-z]\.)\s+(?=[A-Z])", lines or "")}
    org, form = str(state["namespace_check"].get("name") or ""), str((plan.get("template") or {}).get("Name") or "")
    whole = {"production": f"{org} is {buildlist.PRODUCTION.removeprefix('this is ')}.", "same name": buildlist.SAME_NAME.format(form=form)}
    return {k for k, x in whole.items() if org and form and x.casefold() in said}


def _kind(why: str) -> str:
    """What was wrong with an answer, with none of its words: the dry run's report is printed, and an answer can hold anything (issue 723)."""
    if why.startswith("I read ") and " in your answer as " in why:
        return f"That answer holds {why.rsplit(' in your answer as ', 1)[1]}, so it is no plain yes to this build"
    if why.startswith("There is no yes") or why.startswith("There are no words"):
        return "That answer holds no yes"
    return "That was a no" if why == "That was a no" else "That answer is no plain yes to this question"


NOW_ASK = ": ask the question in this report, in its own message"


def goes_with(args, parser) -> None:
    if args.org_read is not None and args.approved is None:
        parser.error("--org-read goes with --approved: the lines about the org in the reply they said yes to")
    if args.question is not None and args.approved is None:
        parser.error("--question goes with --approved: the id the draw printed for the reply they said yes to")
    if args.approved is not None and (not (args.chat and args.out) or args.answered or args.resume):
        parser.error("--approved goes with --dry-run --chat --out, for a form's first build: never with --answered or --resume")


def take(state: dict, words: str | None, plan: dict, drawn: dict | None, file: str | None, org_lines: str | None = None, not_reused: str = "", this_one: bool = False) -> dict:
    """The build's file with the yes the canvas's reply had, or with its own question. No words: as it is.
    this_one: whether that yes names the question the canvas asks as it is drawn now, by its id."""
    if words is None:
        return state
    if not this_one:
        return cb.sealed({**state, "approved_not_taken": ("That yes names no question, or one about an earlier drawing" if drawn else "The canvas that yes was about cannot be read here") + NOW_ASK})
    on_canvas = drawn  # as it was drawn, which the question's id is made of
    wanted, got = yesgives.asked(drawn), {"name": "", "fields": []}
    if wanted["name"] or wanted["fields"]:  # what the reply asked for or offered, and this plan now has
        state["asked_for"] = {**wanted, "now": yesgives._name(plan), "on": yesgives.on_fields(plan, wanted)}
        got = yesgives.given(words, wanted)[0] if yesgives.less(state, words) != words else got
        drawn = yesgives.take(json.loads(json.dumps(drawn)), got)
    if not_reused:  # a rule on it compares with a choice that field does not have (issue 748)
        state["question"] = cb.question(f"{not_reused}\n{cb.as_asked(state['ask'])}", like=state["question"])
        state["ask"] = state["question"]["text"]
        return cb.sealed(state)
    cb.sealed(state)
    why = cb.why_not(state, words)
    if why or cb.NO.match(words.strip().replace("\u2019", "'")):
        return cb.sealed({**state, "approved_not_taken": _kind(why or "That was a no") + NOW_ASK,
                          **({"say_now": yesgives.said(got)} if got["name"] or got["fields"] else {})})  # sealed as it is written: the next yes is to this very file (issue 748)
    asked_at = whatiswritten.canvas_asked(pathlib.Path(state["plan"]).parent, whatiswritten.of_canvas(on_canvas)) if state.get("plan") else None
    if any(x["how"] != "yes" and (asked_at is None or x["at"] >= asked_at) for x in cb.heard()):  # refused or stopped since this question was asked. What was refused before it closed what was asked before it (issue 821)
        return cb.sealed({**state, "approved_not_taken": "A question in this chat was refused after that yes" + NOW_ASK})
    told = _told(state, plan, drawn, org_lines)
    told_already = cb.another_form_line((plan.get("template") or {}).get("Name")) if "same name" in told else ""
    left = not_named(state, plan, drawn, told)
    if left:
        state["question"] = cb.question(f"Your yes to the canvas covered everything its list named. It did not name this, so I ask once more: {'; '.join(left)}.\n{cb.as_asked(state['ask'])}", like=state["question"])
        state["ask"] = state["question"]["text"]
        return cb.sealed(state)
    said = cb.say_yes(state, words, state["question"]["id"], file)
    return cb.sealed({**state, "next": said["next"], "say_now": yesgives.said(got) + told_now(state, told_already, _told_before(state, drawn))})
