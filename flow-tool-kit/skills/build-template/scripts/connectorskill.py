"""The skillId the Salesforce connector wants with a change: which kind of change it is, the words that find its skill, and the connector's own refusal for want of one.
And how a call of a package's own action goes out, which no skill of the connector names (issue 814). chatbuild.py uses it. Python 3 standard library only."""
from __future__ import annotations

import json
import re

SKILL_SENTENCE = "'skillId' is required for this API. Call discover or describe, then pass the 'sor_id' of the skill you execute as 'skillId'"
# How a printed read goes out, said beside every list of them (issue 828: a chat looked for it in the scripts)
HOW_READ = ("each as printed (Headless 360: dispatch_readonly with url = path, method GET, queryParams = params and userType = builder; another connector: its query tool with soql)")
AN_ADDRESS = re.compile(r"(?:https://[^\s?#]+)?/[^\s?#]*")


def wants_skill(answer) -> bool:
    """Only the connector's own refusal, as it was recorded: an object with error_code INVALID_ARGUMENT, status_code 400 and that one
    sentence as its message, in the connector's envelope or not, and nothing else in any value. The connector refused before Salesforce
    saw anything, so nothing was written. Anything more, or in any other shape, is an answer like any other."""
    statuses: list = []
    while True:
        if isinstance(answer, str):
            try:
                answer = json.loads(answer)
            except ValueError:
                return False
        if isinstance(answer, list):
            if len(answer) != 1:
                return False
            answer = answer[0]
            continue
        if not isinstance(answer, dict):
            return False
        answer = {k: v for k, v in answer.items() if v is not None and v != "" and v != [] and v != {}}
        if "status_code" in answer:
            statuses.append(answer.pop("status_code"))
        if not AN_ADDRESS.fullmatch(str(answer.pop("url", "/"))) or answer.pop("isError", True) is not True:
            return False
        if set(answer) == {"type", "text"} and answer["type"] == "text":
            answer = answer["text"]
        elif len(answer) == 1 and set(answer) <= {"body", "result", "error", "content"}:
            answer = next(iter(answer.values()))
        else:
            return bool(statuses) and all(type(s) is int and s == 400 for s in statuses) and answer in ({"error_code": "INVALID_ARGUMENT", "message": SKILL_SENTENCE + end} for end in (".", ""))


# The words that find the connector's skill for each kind of change (run 3): words only, its Id is always the connector's own answer
DISCOVER = {"field": "generate and validate a Salesforce custom field", "access": "permission sets", "record": "create an sObject record via headless",
            "flow": "Flow Builder save and flow activation", "action": "run a custom invocable Apex action"}


def skill_kind(request: dict) -> str:
    kind = request.get("type") or (request.get("params") or {}).get("type")
    if kind == "CustomField":
        return "field"
    if request.get("object") in ("Flow", "FlowDefinition"):
        return "flow"
    if "/actions/custom/" in str(request.get("path")):
        return "action"
    return "access" if kind == "PermissionSet" or request.get("object") in ("FieldPermissions", "PermissionSetAssignment", "SetupEntityAccess") else "record"


def skill_words(request: dict) -> str:
    return (f"the connector wants its own skillId for this: run its discover once with \"{DISCOVER[skill_kind(request)]}\" and describe what it finds, in order, until one "
            f"names the very address it goes to, {re.sub(r'^/services/data/v[0-9.]+', '', request['path']).split('/{{', 1)[0]}: never the first hit because it is first (read only, and no answer is saved), ")


# Live on 2.2.114 no skill named the address of the package's own action, the chat took that for a stop, and the person was asked for a second yes. The connector takes the call with none
NO_SKILL = ("Headless 360: dispatch with url = path, method = POST, body as printed (its JSON typed in the call) and userType = builder, and no skillId: no skill names this address and none is needed, "
            "so run no discover and no describe for it. Record its whole answer with chatbuild.py sent <this file> --step {step} --rows <its answer>")


def how_sent(request: dict) -> dict:
    """{"send": how the call goes out} for the package's own action, {} for a change whose skill the page says how to find."""
    return {"send": NO_SKILL.format(step=request["step"])} if request["kind"] != "read" and skill_kind(request) == "action" else {}


# Never sent for want of a skill, the one case seen: said so from its first words, and with no word of a person's no or of an answer. Anything else is not known, and is asked about
NEVER_SENT = re.compile(r"^\W*(?:(?:i|it|this) )?(?:(?:was|did|has) )?(?:not|never|didn.t|wasn.t)(?: been)? sen[dt]\b(?: it| this)?[\s:,;.-]*(?:(?:because|since|as) )?"
                        r"(?:there (?:is|was) |i (?:found|have) |(?:i )?(?:could not|couldn.t|cannot|can.t|did not|didn.t) find )?(?:no|a|any|the|its)(?: \w+){0,2} skill(?:id)?s?\b", re.I)
SOMEBODYS_NO = re.compile(r"declin|den(?:y|ied|ial)|reject|cancel|stop|refus|permi|privileg|access|allow|approv|consent|disabl|block|want|person|user|\bthey\b|\bwait|error|fail|\b[45]\d\d\b|\b[A-Z]+_[A-Z_]+\b", re.I)


def never_sent(state: dict, request: dict, error, answer) -> bool:
    """Whether the chat says that it never sent this for want of a skill, and nothing of this file is in the org yet: no refusal then, so the yes stands. The org is read all the same, before it is given again. Once for a step."""
    changes = {r["step"] for r in state["requests"] if r["kind"] != "read"}
    return (answer is None and request["kind"] != "read" and bool(state.get("yes")) and not state.get("refused") and state.get("out") == request["step"] and bool(NEVER_SENT.match(str(error or ""))) and not SOMEBODYS_NO.search(re.sub(r"\S*/\S*", "", str(error)))
            and not changes & {*state["done"]} and request["step"] not in (state.get("not_there") or []))
