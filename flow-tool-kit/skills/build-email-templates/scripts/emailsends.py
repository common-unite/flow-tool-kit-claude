"""What chatemail.py go hands over together, and the answers that come back: each recorded by chatbuild's own rules, nothing read twice. Python 3 standard library only."""
from __future__ import annotations

import json
import re

import chatchange as cc  # noqa: E402
import orgread  # noqa: E402
from emailbase import ME, place


TOGETHER = ("send all of these in one message, as parallel tool calls, each exactly as printed (Headless 360: dispatch_readonly for a read, with queryParams = params; dispatch for a "
            "change, with skillId as printed, or the sor_id of what `discover` finds; where `find` is printed, run its discover and describe calls in this same message and put each sor_id beside the answers as "
            "\"skills\": {{\"<kind>\": \"<sor_id>\"}}). "
            "Save every whole answer in one JSON file, each under its step, then: {ME} go {file} --answers <that file>. Say the say line and nothing else")


def skills_given(cb, text) -> dict:
    """{the kind of change: the connector's skill that takes it} from --skills: this chat's own describe found them, once, before the question."""
    out = {}
    for pair in filter(None, (x.strip() for x in str(text or "").split(","))):
        kind, _, skill = (x.strip() for x in pair.partition("="))
        if kind not in cb.DISCOVER or not re.fullmatch(r"[\w.:-]{1,120}", skill):
            raise ValueError(f"--skills takes record=<sor_id>,access=<sor_id>, as this chat's describe gave them, not {pair!r}")
        out[kind] = skill
    return out


def to_look_up(cb, args) -> list[dict]:
    """The skills these emails need, looked for beside the first reads and not after the yes (issue 724). Their ids are the connector's own: they can
    differ by org and by release, so none is written down here."""
    have, kinds = skills_given(cb, args.skills), {"record": [ONE_RECORD]}
    if (args.choices or args.show) and not args.no_list_field:
        kinds["access"] = ["PermissionSet", "FieldPermissions", "PermissionSetAssignment"]
    return [{"kind": k, "discover": cb.DISCOVER[k], "its_describe_names": v} for k, v in kinds.items() if k not in have]


ONE_RECORD = "the create of one record of any object (here an EmailTemplate)"  # the skill that creates one record names no object of its own: live, it was passed over for naming no EmailTemplate


def refuses_skill(cb, answer, skill: str) -> bool:
    """The connector's refusal of the skill itself. Its own sor_id is taken out first: "create" in a name is no word that something was created."""
    return answer is not None and cb.skill_refused(json.loads(json.dumps(answer).replace(skill, "this")))


def whole_back(cb, request: dict, answer) -> bool:
    """Whether a read made on the way already holds all that is compared of this record at the end."""
    try:
        rows = orgread.read(cb, answer)
    except cb.BuildError:
        return False
    return len(rows) == 1 and all(key.split(".")[0] in rows[0] for key in request.get("expect") or {})


EMAILS_BACK, ACCESS_BACK = "emails/read", "who/read"
UNDER = {"FieldPermissions": "FieldPerms", "PermissionSetAssignment": "Assignments"}  # what a permission set holds, by the names the PermissionSet object gives them


def access_together(cb, state: dict, reads: list[dict]) -> list[dict]:
    """Who can read the new fields and who has the set, in one query on the set they are under."""
    mine = [r for r in reads if r.get("of") and cb.find(state, r["of"][0]).get("object") in UNDER]
    if len(mine) < 2 or "set" not in state["ids"]:
        return reads
    parts = []
    for r in mine:
        fields = list(dict.fromkeys(k for s in r["of"] for k in cb.find(state, s)["body"]))
        parts.append(f"(SELECT Id, {', '.join(fields)} FROM {UNDER[cb.find(state, r['of'][0])['object']]})")
    soql = f"SELECT Id, {', '.join(parts)} FROM PermissionSet WHERE Id = '{state['ids']['set']}'"
    state["access_back"] = {UNDER[cb.find(state, r["of"][0])["object"]]: r for r in mine}
    return [*(r for r in reads if r not in mine), {"step": ACCESS_BACK, "of": [s for r in mine for s in r["of"]], "method": "GET", **cb.apart(cb.get(soql)), "soql": soql}]


def access_apart(cb, state: dict, answers: dict) -> list[dict]:
    """The answer of access_together, each kind under its own step. Where the org did not give one, those reads by themselves, once: never a value left uncompared."""
    parts = state.pop("access_back", None)
    if not parts:
        return []
    row, answer = {}, answers.pop(ACCESS_BACK, None)
    try:
        row = next(iter(orgread.read(cb, answer, "FROM PermissionSet")), None) or {}
    except cb.BuildError:
        pass
    left = []
    for child, read in parts.items():
        held = row.get(child)
        if isinstance(held, dict) and held.get("done") is not False and isinstance(held.get("records"), list):
            answers[read["step"]] = {"records": held["records"]}
        else:
            left.append(read)
    return left


def read_together(cb, state: dict, reads: list[dict]) -> list[dict]:
    """The read back, with nothing read twice: what a read on the way gave already is kept, and the emails come in one query."""
    reads = access_together(cb, state, [r for r in reads if r["step"] not in (state.get("read_early") or {})])
    emails = [r for r in reads if not r.get("of") and cb.find(state, r["step"]).get("object") == "EmailTemplate"]
    if len(emails) < 2:
        return reads
    fields = list(dict.fromkeys(k for r in emails for k in cb.find(state, r["step"])["body"]))
    soql = f"SELECT Id, {', '.join(fields)} FROM EmailTemplate WHERE Id IN ({cc.quoted([state['ids'][r['step']] for r in emails])})"
    state["emails_back"] = [r["step"] for r in emails]
    return [*(r for r in reads if r not in emails), {"step": EMAILS_BACK, "of": state["emails_back"], "method": "GET", **cb.apart(cb.get(soql)), "soql": soql}]


def told_apart(cb, state: dict, answers: dict) -> dict:
    """Every record's own answer under its own step, as the comparison takes them."""
    out = {**(state.get("read_early") or {}), **answers}
    if steps := state.get("emails_back"):
        try:
            rows = {str(r.get("Id"))[:15]: r for r in orgread.read(cb, out.pop(EMAILS_BACK, None), "FROM EmailTemplate")}
        except cb.BuildError:
            rows = {}
        for step in steps:
            if row := rows.get(str(state["ids"][step])[:15]):
                out[step] = {"records": [row]}
    return out


def pending(cb, state: dict) -> list[dict]:
    return [r for r in state["requests"] if r["step"] not in state["done"]]


def standing(cb, step: str, answer) -> int:
    """0 made, 1 refused, 2 not known: the order the answers of changes sent together are recorded in, so a stop says all that was made."""
    if answer is None:
        return 2
    if cb.says_made(answer) and not cb.is_refusal(answer):
        return 0
    return 1 if cb.is_refusal(answer) else 2


def record(cb, state: dict, answers: dict) -> dict | None:
    """Every answer that came back, each by chatbuild's own rules. What it says when the work stops there, or None to go on."""
    skills = answers.pop("skills", None)
    if isinstance(skills, dict):  # which of the connector's skills takes each kind of change: found once, printed with every request after
        state["skills"] = {**(state.get("skills") or {}), **{k: v for k, v in skills.items() if k in cb.DISCOVER and re.fullmatch(r"[\w.:-]{1,120}", str(v))}}
    handed, held = state.pop("handed", None) or [], {**(state.pop("held", None) or {}), **answers}
    strange = sorted(set(answers) - set(handed))
    if strange:
        state["handed"] = handed
        cb.sealed(state)
        raise cb.BuildError(f"{', '.join(strange)} was not given out, so it has no answer to record. Given out: {', '.join(handed) or 'nothing'}.")
    writes = {r["step"]: r for r in state["requests"] if r["kind"] != "read" and not r.get("batch")}
    mine = sorted([s for s in handed if s in writes], key=lambda s: standing(cb, s, held.get(s)))
    if len(mine) > 1:  # sent side by side, so none waits for another: recorded in the order that leaves nothing unsaid
        at = sorted(state["requests"].index(writes[s]) for s in mine)
        for place, step in zip(at, mine):
            state["requests"][place] = writes[step]
    todo = [*(s for s in handed if s not in writes), *mine]
    cb.sealed(state)
    while todo:
        step = todo[0]
        if step in writes:
            if (cb.upcoming(state) or {}).get("step") != step:
                break  # another one is settled first; this one keeps its answer
            state["out"] = step
            cb.sealed(state)
            if held.get(step) is None:
                break  # sent, with no answer: the next step reads the org before it is sent again
        elif step not in held:
            break  # a read nobody answered is given again
        todo.pop(0)
        answer = held.pop(step)
        printed = (state.get("printed") or {}).get(step) if step in writes and step not in state.get("skill_asked", []) else None
        if printed and refuses_skill(cb, answer, printed):
            kind = cb.skill_kind(writes[step])  # the connector took nothing: the same request again, with the skill its describe names
            state.pop("out", None)
            state.setdefault("skill_asked", []).append(step)
            if (state.get("skills") or {}).get(kind) == printed:
                state["skills"].pop(kind)
            state["first"] = REFUSED_SKILL.format(words=cb.DISCOVER[kind], path=writes[step]["path"].removeprefix(cb.API), kind=kind)
            cb.sealed(state)
            continue
        try:
            said = cb.sent(state, step, rows=answer)
        except cb.Steps:  # the org was busy, or takes no read that names the user: the read it gives next goes out (build-template's whichorg.py)
            came = [s for s in todo if s not in writes and s in held]  # what came back beside it is kept, and not read again
            state.update({"handed": came, "held": {s: held[s] for s in came}} if came else {})
            cb.sealed(state)
            return None
        request = next((r for r in state["requests"] if r["step"] == step), {})
        if request.get("reads_back") and step in state["done"] and whole_back(cb, cb.find(state, request["reads_back"]), answer):
            state.setdefault("read_early", {})[request["reads_back"]] = answer
            cb.sealed(state)
        if said.get("nothing_was_written"):
            state["first"] = said["next"].split("then chatbuild.py next")[0].strip(" ,")
        if state.get("unclear") and step in writes:
            break
        if not state.get("yes") or state.get("refused") or state.get("stuck"):
            left = [s for s in todo if s in writes and standing(cb, s, held.get(s)) == 2]  # a refused one was not made: the new yes sends it again
            state.update({"handed": left, "held": {s: held[s] for s in left if s in held}} if left else {})
            cb.sealed(state)
            return {**said, **({"not_known_yet": [cb.title(writes[s]) for s in left]} if left else {})}
    left = [s for s in todo if s in writes and s != state.get("out") and s != (state.get("unclear") or {}).get("step")]
    state.update({"handed": left, "held": {s: held[s] for s in left if s in held}} if left else {})
    cb.sealed(state)
    return None


def as_sent_now(cb, state: dict, r: dict) -> dict:
    """One request as it is sent, with the words that find its skill where none is printed."""
    out = cb.fill({k: r[k] for k in ("step", "kind", "method", "path", "params", "soql", "tooling", "body", "skillId") if k in r}, state["ids"])
    if r["kind"] == "read" or "skillId" in r:
        return out
    kind = cb.skill_kind(r)
    skill = (state.get("skills") or {}).get(kind)
    if skill:
        state.setdefault("printed", {})[r["step"]] = skill
    return {**out, "skillId": skill} if skill else {**out, "discover": cb.DISCOVER[kind]}


REFUSED_SKILL = ("the connector refused the skill printed with this, so nothing of it was written. Run its discover once with \"{words}\" and describe what it finds, in order, until one names "
                 "the very address it goes to, {path}. Send what is below with that skill's sor_id as its skillId, and put it beside the answers as \"skills\": {{\"{kind}\": \"<sor_id>\"}}. "
                 "Say nothing about it and ask nothing")


def to_find(cb, state: dict) -> list[dict]:
    """The connector's skills the changes to come need, one for each kind, with the words that find it and every address its describe has to name:
    looked up beside the reads, so no step waits for it."""
    kinds: dict = {}
    for r in pending(cb, state):
        if r["kind"] != "read" and "skillId" not in r and cb.skill_kind(r) not in (state.get("skills") or {}):
            path = r["path"].removeprefix(cb.API)
            kinds.setdefault(cb.skill_kind(r), set()).add(path.rsplit("/", 1)[0] if r["method"] == "PATCH" else path)
    return [{"kind": k, "discover": cb.DISCOVER[k], "its_describe_names": [*sorted(v), *(["or " + ONE_RECORD] if k == "record" else [])]} for k, v in kinds.items()]


def group(cb, state: dict, file: str) -> dict:
    """What goes out now: chatbuild's next request, with those behind it that wait for nothing this one gives."""
    waiting = list(state.get("handed") or [])
    first = cb.upcoming(state)
    org_read = bool(state.get("yes")) and not cb.stale(state) and not state.get("unclear") and first is not None and first["kind"] == "read" and not cb.org_is_read(state)
    got = cb.give(state, file)
    if got.get("tell_them"):
        return got
    say = [got.get("say")]
    if got.get("all_sent"):
        send, say = [{"kind": "read", **r} for r in read_together(cb, state, got["reads"])], ["Everything was sent. I am reading it all back."]
        state["comparing"] = True
    elif "requests" in got or "reads" in got:
        send = got.get("requests") or got["reads"]
    elif first is None or got["step"] != first["step"]:  # a read of chatbuild's own: which org this is, or whether something went through
        send = [{k: v for k, v in got.items() if k not in ("say", "next", "by")}]
    else:
        kept = org_read and first["step"] in waiting and first["step"] in (state.get("held") or {})  # its answer is here, and waits for the org's own
        send = [] if kept else [as_sent_now(cb, state, first)]
        behind = [] if kept else pending(cb, state)[1:]
        for r in behind:
            alike = r["kind"] == "read" == first["kind"] or r["kind"] == first["kind"] and r["kind"] in ("create", "update") and r.get("wave") and r.get("wave") == first.get("wave")
            if not alike or r["step"] in waiting or any(w not in state["ids"] for w in cb.waits(r)):
                break
            if r["kind"] != "read":
                state.setdefault("given", {})[r["step"]] = cb.now().astimezone().isoformat(timespec="seconds")
            send.append(as_sent_now(cb, state, r))
            say.append(r["say"])
        if org_read:
            send.insert(0, cb.org_ask(state))
        say = ["I am reading your org once more, to see that it is as it was when I asked."] if first["kind"] == "read" and org_read else say
    state["handed"] = [*(r["step"] for r in send), *waiting]
    skill = state.pop("first", None)
    find = to_find(cb, state) if send and all(r["kind"] == "read" for r in send) and not state.get("comparing") and not state.get("looked_up") else []
    state.update({"looked_up": True} if find else {})
    say = [re.sub(r": (created|added|filled in|updated)\.$", "", x) for x in say if x] if send and send[0]["kind"] != "read" else [x for x in say if x]
    return {**({"first": skill} if skill else {}), **({"find": find} if find else {}), "send": send, "say": "; ".join(dict.fromkeys(say)), "next": TOGETHER.format(file=file, ME=ME)}
