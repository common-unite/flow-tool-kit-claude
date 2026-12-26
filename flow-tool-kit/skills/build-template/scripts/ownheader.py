"""The header a form built from chat gets for itself, so that its banner shows the title it was given and not the numbered name it is saved under (issue 776).

A record component draws from child records a plain create cannot reach, so chat asks Flow Tool Kit's own action for it: Builder Request's createFormComponent (5.10 or later), with
the JSON header.py writes for Claude Code too. It is one more request of the build, right before the form, under the build's one yes, and nothing is read for it: the action takes a new
name only, saves all of it or nothing, and answers with the row it read back.

Only a form that is known to be for signed-in people gets one (buildlist.signed_in_only). A guest sees a component of the org's own only through a sharing rule, which no chat can make, and
without it the whole form is blank. Any other form keeps Flow Tool Kit's own banner, and every reply says that the saved name stands there and what the later step is.

It is never what stops a build. An org that has no such action, or an account that may not make a Form Component, answers so and nothing is saved: a new form then takes the shared header it
would have had, a form that is there already keeps the one it has, and the build's reply says what its banner shows, and why. Such a no is kept for that title. An answer that says nothing of the
org's own rules (a session that ended, a limit, a server error) is not: a build that has to be run again asks again, unless its form is there by then.

    planned   whether this build makes one, what stands in for it, and why it makes none
    is_there  what a form that is in the org already has now, which stands in from then on
    request   the request, before the form's own
    before    what the build's question says of it
    sent      its answer: made, or not, or in doubt (then it is looked for by its name, which only one record can have)
    without   the build goes on with the header that stands in
    once_more it is asked for again with a form that was not made either
    line      what the reply about the build says the banner shows
    later     the step that gives the form its title, for the follow-ups
    row       it, as the component library takes it

Python 3 standard library only.
"""
from __future__ import annotations

import json
import re

import builderrequest
import buildlist
import chatbuild as cb
import formchange
import header
import recordcomponents

N = cb.N
STEP, KEY, NOT_MADE, ROUTE = "header", "own_header", "header_not_made", "A header for one form, on Flow Tool Kit 5.10 or later"
OBJECT, FIELD = N + "Form_Component__c", N + "FormQualifiedApiName_Header__c"
NO_ACTION = "this org's Flow Tool Kit gives a chat no way to make a header (5.10 and later do)"
NOT_ALLOWED = "the account this chat is connected with may not make one: that takes the Form Builder (Administrator) or Form Builder (Manager) permission set"


GUESTS = "people can open this form without signing in, and guests see no header of your org's own before a sharing rule lets them"
UNSAID = "nobody said that only people who are signed in fill it in, and guests see no header of your org's own before a sharing rule lets them"
NOTHING = "Nothing on the form changed."
FINAL = {"NO_PERMISSION": NOT_ALLOWED, "UNKNOWN_OPERATION": NO_ACTION}  # the org's own no: the same answer tomorrow


def planned(plan: dict, head: dict, instead: str, resuming: bool) -> dict | None:
    """head: header.choice. instead: the header a new form takes when the org makes none. None: the banner shows the title without one. With a `why` none is asked for."""
    title, build = head.get("title"), plan.get("build") or {}
    if not title:
        return None
    own = {"title": title, "name": str(plan["template"]["Name"]).strip(), "shape": head["shape"], "instead": instead}
    was, there = build.get(NOT_MADE) or {}, bool(build.get("template_id"))
    if was.get("made") and was.get("title") == title:
        own["mine"] = True  # an earlier run of this very build made it
    said = there and was.get("title") == title and bool(was.get("why"))  # a form that is there: this title was settled when it was built
    if not buildlist.signed_in_only(plan):
        return {**own, "instead": N + header.PACKAGED, "why": GUESTS if buildlist.public_said(plan) else UNSAID, "guests": True, **({"quiet": True} if said and not resuming else {})}
    if not cb.route_on(ROUTE):
        return {**own, "why": "a chat makes no header for now", **({"quiet": True} if said and not resuming else {})}
    if said and (resuming or was.get("final")):
        return {**own, "why": was.get("why") or NO_ACTION, **({} if resuming else {"quiet": True})}
    return own


def is_there(own: dict | None, row: dict, fields: dict, resuming: bool) -> None:
    """row: the form as the org has it. Its header now is what it keeps when this build makes none. A form that is only being finished was never seen with it."""
    if own and row.get(FIELD):
        own.update(instead=row[FIELD], **({"kept": resuming} if row[FIELD] == named(own) else {} if resuming else {"there": row[FIELD]}))
        if own.get("why") and FIELD in fields:
            fields[FIELD] = row[FIELD]


def leaves(own: dict | None) -> dict:
    """What the plan keeps for the next build of this form."""
    return {} if not own else {NOT_MADE: {"title": own["title"], "why": own["why"], "final": True} if own.get("why") else {"title": own["title"], "made": True} if own.get("mine") else None}


def named(own: dict) -> str:
    return recordcomponents.versioned_name(header.component_name(own["shape"], title=own["title"]), "record")


def request(own: dict, fields: set) -> dict:
    """fields: those the Form Template has in this org."""
    name, body = header.component_json(own["shape"], N + "Logo__c" in fields, header.BRAND_COLOR_FIELD in fields, title=own["title"])
    look = f"SELECT Id FROM {OBJECT} WHERE {N}VersionId__c = {cb.quoted([named(own)])}"
    return {"step": STEP, "kind": "create", "object": OBJECT, "method": "POST", "path": builderrequest.action_path("FlowToolKit"),
            "body": builderrequest.body([("createFormComponent", {"component": body})]), "waits_for": [], "say": f"A header that shows {own['title']}: created.",
            "look": {"soql": look, "by": "name"}, "read_back": f"{cb.API}/sobjects/{OBJECT}/{{{{id:{STEP}}}}}?fields={N}VersionId__c", "expect": {N + "VersionId__c": named(own)}}


def add(requests: list, own: dict | None, fields: set) -> list:
    """The requests with it, when the form's own record is about to be given it: a form that has it already is not given it again."""
    at = next((n for n, r in enumerate(requests) if r["step"] == "template" and own and not own.get("why") and "kept" not in own and r["body"].get(FIELD) == named(own)), None)
    return requests if at is None else [*requests[:at], request(own, fields), *requests[at:]]


def before(requests: list, own: dict | None) -> list[str]:
    if any(r["step"] == STEP for r in requests):
        rest = "its banner stays as it is" if own.get("there") else f"the banner shows {own['name']}"
        return [f"The form also gets a header that shows {own['title']}, one Form Component, so that its banner shows {own['title']} and not {own['name']}. If your org can't make it, the build goes on, and {rest}."]
    if not own or not own.get("why") or own.get("quiet"):
        return []
    return [f"The title in its banner does not change to {own['title']}: {own['why']}."] if own.get("there") else \
        [f"Its banner shows {own['name']}, the name it is saved under, and visitors read that and not {own['title']}: {own['why']}."]


def is_it(request: dict) -> bool:
    return request["step"] == STEP and request.get("object") == OBJECT


def _answer(request: dict, answer) -> tuple[str, str]:
    """("made", its Id), ("there", ""), ("no", why) or ("doubt", what it said)."""
    statuses, inside = cb.opened(answer)
    entry = inside[0] if isinstance(inside, list) and len(inside) == 1 else inside
    if isinstance(entry, dict) and "outputValues" in entry and entry["outputValues"] is not None and cb.worked(statuses):
        got = builderrequest.parse([entry], request["body"])[0]
        data = got.data if isinstance(got.data, dict) else {}
        if got.ok:
            right = data.get("versionId") == request["expect"][N + "VersionId__c"] and cb.RECORD_ID.match(str(data.get("componentId") or ""))
            return ("made", data["componentId"]) if right else ("doubt", f"it came back as {data.get('versionId') or 'nothing'}")
        if got.code == "ALREADY_EXISTS":
            return "there", ""
        return "no", FINAL.get(got.code) or f"your org could not make it ({(got.message or got.code).strip().rstrip('.')})"
    if not cb.is_refusal(answer):
        return "doubt", cb.words(answer) or cb.NO_ANSWER
    gone = 404 in statuses or "NOT_FOUND" in cb.words(answer)
    if re.search(r"INSUFFICIENT_ACCESS|\bno access\b|do(?:es)? not have (?:access|permission)", cb.words(answer), re.I):
        return "no", NOT_ALLOWED
    return "no", NO_ACTION if gone else f"your org did not take it ({cb.words(answer).strip().rstrip('.')})"


def sent(state: dict, request: dict, answer) -> dict | None:
    """None: it is there already, from a build that stopped, or nobody knows, so chatbuild looks for it by its name. The connector's own ask for a skillId is chatbuild's, before this."""
    how, what = _answer(request, answer)
    if how == "made":
        state["ids"][STEP] = what
        state["done"].append(STEP)
        state.pop("out", None)
        state[KEY].pop("found", None)
        state.setdefault("plan_build", {})[NOT_MADE] = {"title": state[KEY]["title"], "made": True}
        return {"say": request["say"], "left": len(state["requests"]) - len(state["done"])}
    if how == "there":
        state[KEY]["found"] = True  # the org has one by this name, from before
    return without(state, request, what) if how == "no" else None


def without(state: dict, request: dict, why: str) -> dict:
    """The build goes on, under the same yes, with the header it would have had."""
    own = state[KEY]
    cb.find(state, "template")["body"][FIELD] = own["instead"]
    state["requests"] = [r for r in state["requests"] if r["step"] != STEP]
    state.pop("out", None)
    own["why"], final = why, why in FINAL.values()
    state.setdefault("plan_build", {})[NOT_MADE] = {"title": own["title"], "why": why, "final": final}
    if not final:
        own["again"] = request
    if own.get("there") and state.get("updated"):  # the reply says what changed, and this did not
        state["updated"] = unsaid(state["updated"], own)
    rest = "its banner stays as it is" if own.get("there") else f"the banner shows {own['name']}"
    return {"say": f"No header that shows {own['title']}: {why}. The build goes on, and {rest}.", "left": len(state["requests"]) - len(state["done"])}


def unsaid(lines: list, own: dict) -> list[str]:
    """The lines of what changes, without the header that was not made."""
    part = formchange.from_to(f"its {formchange._called(FIELD)}", own["there"], named(own))
    out = [line.replace(f"; {part}", "", 1) if f"; {part}" in line else line.replace(f"{part}; ", "", 1) for line in lines if part not in line or "; " + part in line or part + "; " in line]
    return out or [NOTHING]


def once_more(state: dict, step: str) -> None:
    """The form was not made: the header an answer of no meaning took off this build goes before it again, under the yes that form is asked for again."""
    own = state.get(KEY) or {}
    if step != "template" or not own.get("again") or own.get("there") or state["ids"].get("template"):
        return
    request, at = own.pop("again"), next(n for n, r in enumerate(state["requests"]) if r["step"] == "template")
    state["requests"].insert(at, request)
    state["requests"][at + 1]["body"][FIELD] = named(own)
    own.pop("why")
    state["plan_build"][NOT_MADE] = None


def line(state: dict) -> str | None:
    """What the banner of the built form shows, when its saved name is not its title."""
    own = state.get(KEY)
    if not own or own.get("quiet"):
        return None
    if own.get("why"):
        said = f"The title in its banner was not changed to {own['title']}: {own['why']}." if own.get("there") else \
            f"Its banner shows {own['name']}, the name it is saved under, and visitors read that and not {own['title']}: {own['why']}."
        return f"{said} {'The step that shows it there is one of the follow-ups.' if own.get('guests') else _later(own)}"
    if STEP not in state["done"] and not own.get("kept"):
        return None
    saved = f"The form is saved as {own['name']}."
    return f"Its header is the one your org has by the name of this title, \"Header: {own['title']}\"; I did not read what it shows. {saved}" if own.get("found") and not own.get("mine") else \
        f"Its banner shows {own['title']}, from a header made for that title. {saved}"


def _later(own: dict) -> str:
    """Who can give the form that title, and what its guests need for it."""
    who = "in Claude Code, signed in to this org as someone who may make a Form Component, or by an admin in Form Builder"
    now = f"Nothing is wrong with the form as it is now: its banner is Flow Tool Kit's own and shows {own['name']}. " if own.get("guests") else ""  # what is true now, then the later step (issue 785)
    return (f"{now}To show {own['title']} there, a header that shows it is made {who}, and set as this form's header."
            + (f" Your org needs {buildlist.GUEST_RULE}, before that header is set: with the header and no such rule, people who are not signed in could not open the form." if own.get("guests") else ""))


def later(own: dict | None) -> list[dict]:
    """The follow-up of a form that guests may open, whose banner shows its saved name."""
    return [{"follow_up": f"a header that shows {own['title']}", "names": [own["title"]], "skill": "build-template in Claude Code, or an admin", "what": _later(own)}] \
        if own and own.get("guests") and not own.get("quiet") else []


def row(state: dict) -> dict | None:
    """The new component's record, as a read of the org gives it, for the library."""
    request = next((r for r in state["requests"] if is_it(r) and STEP in state["done"]), None)
    if not request:
        return None
    body = json.loads(request["body"]["inputs"][0]["requestJson"])["component"]
    return {"Id": state["ids"][STEP], N + "QualifiedApiName__c": body["QualifiedApiName"], N + "VersionId__c": request["expect"][N + "VersionId__c"], N + "ObjectApiName__c": body[N + "ObjectApiName__c"], N + "Version__c": 0, N + "Active__c": True,
            N + "Label__c": body["Label"], N + "FormConfigJSON__c": json.dumps(body), "RecordType": {"DeveloperName": "Record_Component"}}


def on_the_list(request: dict, drawn: dict, own: dict) -> bool:
    """Whether the list after the canvas named it (closing.creates), so that its yes covers it."""
    return is_it(request) and buildlist.own_header(drawn) == own.get("title")
