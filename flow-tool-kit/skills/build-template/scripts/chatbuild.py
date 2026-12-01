#!/usr/bin/env python3
"""claude.ai chat's changes in the org, one request at a time, through the person's Salesforce connector.

    python3 chatbuild.py yes <requests.json> --question <id> --words "<what the person said>"
    python3 chatbuild.py next <requests.json>
    python3 chatbuild.py sent <requests.json> --step <step> [--id <Id>] [--rows <what came back, a JSON file>]
    python3 chatbuild.py refused <requests.json> --step <step> --error "<the exact message>" [--rows <the whole answer, a JSON file>]
    python3 chatbuild.py resume <requests.json>
    python3 chatbuild.py unclear <requests.json> --step <step> [--id <Id>] --error "<what came back>"
    python3 chatbuild.py reads <requests.json>
    python3 chatbuild.py check <requests.json> --rows <what came back, a JSON file>
    python3 chatbuild.py compare <before.json> <after.json> [--expect <path>=<value as JSON>]...

buildtemplate.py (--dry-run --chat) and newfields.py (--chat) write requests.json: the question to ask, then every request in
order, each with its method, path, body, what it waits for and the line to say. The connector sends one create or update per
record (a whole form in one call is refused by it), so an Id a later request needs stands in it as {{id:<step>}}.

The org's namespace is read before anything else, and no file is written without it: an org with none gets no prefix, and in one
that has one what is created is stored under it. No prefix is ever assumed. Every name the org gives is read back by Id, and
that name, not the one sent, is what the next request uses.

yes       records the person's plain yes to the question just asked, by that question's id: each question is answered once, and every
          stop asks a new one. A vague go-ahead or a hedge is refused. `next` gives nothing before it.
next      the one request to send now, its Ids filled in. Send it as printed: no other call, no other order.
sent      records what came back: the Id of a create (--id), or the rows of a read (--rows).
          Before the first change after a yes it gives the Organization read: another org, or another namespace, than the
          question named is a stop that says both. A change is handed out once: asked for again with no answer recorded, it is unclear.
refused   only an answer that carries a Salesforce error code or a 4xx status the connector reported is a refusal. Anything else
          ("Network error", "null", nothing) is unclear, and is read first. A refused request is a stop: it prints what exists and what is missing. Nothing is deleted and nothing is
          tried another way; `next` gives nothing until a new yes.
unclear   an answer that may have worked (a 500, "may already have been applied", no answer). `next` then gives only the reads that
          say whether it did: by name, by Id when there was one, by date where a record has no name of its own. The request is not
          given again before they are saved and show it is not there, whatever is answered meanwhile.
The file is sealed into its question: the requests, the Ids, what is done, the yes. A file that is not what it was when its question
was asked gives nothing out, and is written and asked again. Only GET, POST, PATCH and PUT are ever given.

resume    a file left for a while in this chat: the yes it holds starts nothing. A file this chat cannot verify (another chat's) is not
          believed at all: buildtemplate.py --chat --resume makes a new one from the plan and the org's reads. `next` gives the reads of what is
          there, the person is shown what exists and what is missing, and is asked again. `next` does this by itself too.
A read is printed with its parts apart, never as one address: `path` (no "?"), `params` (its query parameters) and `soql` (the same
query, for a connector that has only a query tool). Headless 360 refuses an address with a query in it.

reads     one read by Id for every record sent, with the fields that were sent.
check     what came back, field by field, against what was sent. It must pass before "built" is said; on a build it then writes
          the template's Id and names into plan.json, so a rebuild updates the same records.
compare   a whole permission set, value set or picklist, as read before and after a change: exits 1 when anything but the
          --expect differences changed. Run it on every change that sends a whole definition back.

Nothing here reaches the org, deletes anything or needs a sign-in. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import functools
import hashlib
import hmac
import html
import html.entities
import html.parser
import json
import pathlib
import re
import sys
import tempfile
import urllib.parse
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
from sforg import BuildError, quoted  # noqa: E402

N = "FlowToolKit__"
API = "/services/data/v67.0"
TEMPLATE, PAGE, SECTION, SUBMISSION = (N + x for x in ("Form_Template__c", "Form_Template_Page__c", "Form_Template_Page_Section__c", "Form_Submission__c"))
PACKAGE = (TEMPLATE, PAGE, SECTION)
ID = re.compile(r"\{\{id:([^{}]+)\}\}")
RECORD_ID = re.compile(r"^[A-Za-z0-9]{15}(?:[A-Za-z0-9]{3})?$")
# What starts emails going out. Chat writes none of it, by any route: not from a plan, and not from a file edited by hand
SENDS = re.compile(r"^(?:FlowToolKit__)?(?:Send|Recipients|Attach)_", re.I)
SENDING = {"Send_Confirmation__c": "Send Confirmation Email", "Send_Save_Progress_Email__c": "Send Save Progress Email",
           "Recipients_Confirmation_Email__c": "Recipients (Confirmation Email)", "Attach_PDF_Confirmation__c": "Attach PDF to Confirmation Email"}
CHUNK = 100  # names in one query's list, so its address stays short
# What the package's own default page and section may hold, emptied when the plan has nothing for it, so no stock words stay
CLEARED = {PAGE: ("Page_Label__c", "Description__c", "Header_Title__c", "Header_Subtitle__c", "Header_Icon_Name__c", "Conditional_Logic__c"),
           SECTION: ("Title__c", "Header_Title__c", "Header_Subtitle__c", "Header_Icon_Name__c", "Conditional_Logic__c", "FormConfigJSON__c",
                     "FormQualifiedApiName__c", "Form_Component__c", "FlowApiName__c", "lwcComponentName__c", "Component_Section_Text__c",
                     "Section_Tag__c")}
# The whole answer has to be a plain yes, in the words of its own question: the verbs and the things the question names (state["yes_to"]),
# its org's whole name, and nothing after them. Anything else is asked again.
YES_WORD = r"(?:yes|yep|yeah|yup)"
NICE = (r"(?:please|thanks|thank you|now|correct|confirmed|i confirm|i agree|i do|that's (?:right|fine|correct|good)|(?:sounds|looks) good|perfect|"
        r"go ahead|go for it|do it|do that|do this|please do|you can|" + YES_WORD + ")")
BEFORE = r"(?:(?:ok|okay|sure|great|perfect|please|(?:sounds|looks) good),? )"
HEDGE = re.compile(r"^,? ?(?:if|but|when|once|after|unless|only|except|as|and then|then|with|without|not|until|before)\b", re.I)
NO = re.compile(r"^(?:no|nope|nobody|no one|none|don't|do not|stop|cancel|not now|not yet)\b", re.I)
# The one kind of answer that is a refusal: a Salesforce error code, or a 4xx status the connector reported. All else is unclear
REFUSALS = frozenset("""
    API_CURRENTLY_DISABLED API_DISABLED_FOR_ORG CANNOT_INSERT_UPDATE_ACTIVATE_ENTITY DELETE_FAILED DUPLICATES_DETECTED DUPLICATE_DEVELOPER_NAME
    DUPLICATE_VALUE ENTITY_IS_DELETED ENTITY_IS_LOCKED FIELD_CUSTOM_VALIDATION_EXCEPTION FIELD_FILTER_VALIDATION_EXCEPTION FIELD_INTEGRITY_EXCEPTION
    INSUFFICIENT_ACCESS INSUFFICIENT_ACCESS_ON_CROSS_REFERENCE_ENTITY INSUFFICIENT_ACCESS_OR_READONLY INVALID_ARGUMENT_TYPE INVALID_CROSS_REFERENCE_KEY
    INVALID_FIELD INVALID_FIELD_FOR_INSERT_UPDATE INVALID_ID_FIELD INVALID_INPUT INVALID_OR_NULL_FOR_RESTRICTED_PICKLIST INVALID_SESSION_ID INVALID_TYPE
    JSON_PARSER_ERROR LIMIT_EXCEEDED MALFORMED_ID MALFORMED_QUERY METHOD_NOT_ALLOWED NOT_FOUND NUMBER_OUTSIDE_VALID_RANGE REQUEST_LIMIT_EXCEEDED
    REQUIRED_FIELD_MISSING STORAGE_LIMIT_EXCEEDED STRING_TOO_LONG UNABLE_TO_LOCK_ROW""".split())
UNSURE = frozenset("UNKNOWN_EXCEPTION SERVER_UNAVAILABLE SERVER_ERROR INTERNAL_ERROR INTERNAL_SERVER_ERROR QUERY_TIMEOUT REQUEST_TIMEOUT TIMEOUT "
                   "UNEXPECTED_ERROR APEX_ERROR".split())
UNSURE_STATUS = (408, 409, 425, 499)  # a 4xx that does not say the change was not made
UNSURE_WORDS = re.compile(r"may (already )?have|already been applied|no (answer|response|reply)|tim(ed|e)[ -]?out", re.I)
BARE_STATUS = re.compile(r"(?<![\w.-])(\d{3})(?![\w.-]*\w)")
AN_ID = re.compile(r"\b(?=[A-Za-z]*\d)[A-Za-z0-9]{15}(?:[A-Za-z0-9]{3})?\b")
MADE_IT = re.compile(r"\bsuccess\W{0,4}true\b", re.I)
STATUS = re.compile(r"(?:\berror|\bHTTP(?:/[\d.]+)?|\bstatus(?:[ _]?code)?|\bcode)\W{0,4}(\d{3})\b|^\W*(\d{3})(?=\W*$|\W*[:,;({\[-]|\s+(?-i:[A-Z]))", re.I)
IDLE = datetime.timedelta(hours=2)
EARLIER = datetime.timedelta(minutes=5)  # two clocks are never quite the same


# ---------------------------------------------------------------- which routes are on
def standard() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parent.parent / "_shared" / "standards" / "org-connector.md"


def routes(text: str | None = None) -> dict:
    """{route: on} from the one table in the org connector standard (Chat's routes). Its From chat cell is the switch:
    `yes` or `not yet`. Anything else is off."""
    text = standard().read_text(encoding="utf-8") if text is None else text
    if "### Chat's routes" not in text:
        return {}
    block = re.split(r"^##+ ", text.split("### Chat's routes", 1)[1], maxsplit=1, flags=re.M)[0]
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in block.splitlines() if line.startswith("| ")]
    return {r[0]: r[1] == "yes" for r in rows if len(r) > 2 and r[0] != "Route"}


def route_on(name: str) -> bool:
    found = routes()
    if name not in found:
        raise BuildError(f"{name} is not a route in the org connector standard (Chat's routes)")
    return found[name]


# ---------------------------------------------------------------- reads, answered from saved rows
def get(soql: str, tooling: bool = False) -> str:
    return f"{API}/{'tooling/' if tooling else ''}query?q={urllib.parse.quote_plus(soql)}"


METADATA_PATH = "/headless/metadata"  # the connector adds the version
RECORD_READ = re.compile(r"^.*?(/tooling)?/sobjects/([A-Za-z0-9_]+)/([A-Za-z0-9]{15,18}|\{\{id:[^{}]+\}\})$")


def apart(address: str) -> dict:
    """An address as the parts a connector takes: the path, its query parameters, and the plain SOQL that says the same, where there
    is one (a query, or a record read by Id with its fields named)."""
    path, _, query = address.partition("?")
    params = {k: v for k, v in (pair.split("=", 1) for pair in query.split("&") if "=" in pair)}
    params = {k: urllib.parse.unquote_plus(v) for k, v in params.items()}
    out = {"path": path, "params": params}
    if path.endswith("/query") and "q" in params:
        out["soql"] = params["q"]
    record = RECORD_READ.match(path)
    if record and params.get("fields"):
        out["soql"] = f"SELECT {', '.join(params['fields'].split(','))} FROM {record[2]} WHERE Id = '{record[3]}'"
    if "/tooling/" in path:
        out["tooling"] = True
    return out


STATUS_KEYS = ("status_code", "statusCode", "status", "httpStatus", "httpStatusCode", "http_status")


def opened(answer) -> tuple[set[int], object]:
    """(the statuses its envelopes say, what is inside them): the one place an answer's envelope is opened, whatever it answers.
    Headless 360 wraps each one as {"status_code": 200, "body": <Salesforce's answer>, "url": "..."}; others use `result`."""
    statuses: set[int] = set()
    while True:
        if isinstance(answer, str) and answer.strip()[:1] in ("{", "["):
            try:
                answer = json.loads(answer)
            except ValueError:
                return statuses, answer
        if not isinstance(answer, dict) or "records" in answer:
            return statuses, answer
        inside = next((k for k in ("body", "result", "results") if k in answer), None)
        status = next((k for k in STATUS_KEYS if not isinstance(answer.get(k), bool) and str(answer.get(k)).isdigit()), None)
        if inside is None and status != "status_code":
            return statuses, answer
        statuses |= {int(answer[status])} if status else set()
        if inside is None:  # an envelope with nothing in it but words
            return statuses, {k: v for k, v in answer.items() if k not in (status, "url")} or None
        answer = answer[inside]


def worked(statuses: set[int]) -> bool:
    return all(200 <= s < 300 for s in statuses)


def words(answer) -> str:
    """What an answer says, in one line, without its envelope."""
    statuses, value = opened(answer)
    row = value[0] if isinstance(value, list) and value else value
    if isinstance(row, dict) and isinstance(row.get("errors"), list) and row["errors"] and isinstance(row["errors"][0], dict):
        row = {"errorCode": row["errors"][0].get("statusCode"), **row["errors"][0]}  # how a metadata result says it
    if isinstance(row, dict) and (row.get("message") or row.get("errorCode")):
        said = ": ".join(str(row[k]) for k in ("error_code", "errorCode", "message") if row.get(k))
    else:
        said = "" if value in (None, "", {}, []) else value if isinstance(value, str) else json.dumps(value)
    return " ".join([*(str(s) for s in sorted(statuses) if not 200 <= s < 300), said]).strip()


def made_id(answer) -> str | None:
    """The one Id a create answered with."""
    value = opened(answer)[1]
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    found = {str(v) for k, v in value.items() if k.lower() in ("id", "recordid") and RECORD_ID.match(str(v))} if isinstance(value, dict) else set()
    return found.pop() if len(found) == 1 else None


def failed_inside(node) -> bool:
    if isinstance(node, dict):
        return any(node.get(k) for k in ("errorCode", "error", "errors")) or node.get("success", True) not in (True, "true") or any(map(failed_inside, node.values()))
    return isinstance(node, list) and any(map(failed_inside, node))


def says_made(answer) -> bool:
    """Whether the answer to a change says it was made. Anything less is never taken for it."""
    statuses, value = opened(answer)
    row = value[0] if isinstance(value, list) and len(value) == 1 else value
    if not statuses <= {200, 201, 204} or row not in (None, "") and not isinstance(row, dict) or failed_inside(row):
        return False
    row = row or {}
    return "records" not in row and bool(statuses) or row.get("success") in (True, "true") or made_id(row) is not None


def answer_rows(value) -> list[dict]:
    """The rows of a read that did answer. An error, a page of more, a count that does not match, or anything that is not rows
    ("Service temporarily unavailable", null, an empty answer) is not an answer, and is never taken as no rows."""
    statuses, inside = opened(value)
    if not worked(statuses):
        raise BuildError(f"A read of the org failed, so nothing is sent: {words(value)}. Say which read it was, and stop.")
    value = inside
    rows = value.get("records") if isinstance(value, dict) and "records" in value else value
    if isinstance(rows, dict):
        rows = [rows]
    failed = next((r for r in rows if isinstance(r, dict) and (r.get("errorCode") or r.get("error"))), None) if isinstance(rows, list) else None
    if failed:
        raise BuildError(f"A read of the org failed, so nothing is sent: {failed.get('message') or failed.get('error') or failed.get('errorCode')}. "
                         "Say which read it was, and stop.")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise BuildError(f"A read of the org did not answer, so nothing is sent: {str(value)[:120] or 'nothing came back'}. Say which read it was, and stop.")
    if rows is not value and isinstance(value, dict) and "records" not in value and not any(k in value for k in ("Id", "attributes", "Metadata", "QualifiedApiName")):
        raise BuildError(f"A read of the org did not answer with a record, so nothing is sent: {str(value)[:120]}. Say which read it was, and stop.")
    if isinstance(value, dict) and (value.get("done") is False or isinstance(value.get("totalSize"), int) and rows and value["totalSize"] != len(rows)):
        raise BuildError("A read came back with more rows than one page. Read the rest, save every row and run again.")
    return rows


def xml_rows(value) -> list[dict]:
    """The one definition a metadata read answered with, as its XML."""
    found, (statuses, inside) = [], opened(value)

    def look(node):
        if isinstance(node, dict):
            found.extend(v for k, v in node.items() if k == "xmlRep" and isinstance(v, str) and v.strip())
            [look(v) for v in node.values()]
        elif isinstance(node, list):
            [look(v) for v in node]

    look(inside)
    if not worked(statuses) or failed_inside(inside) or len(found) != 1:
        raise BuildError(f"A read of a definition did not answer with it, so nothing is sent: {words(value)[:200] or 'nothing came back'}. Say which read it was, and stop.")
    return [{"xmlRep": found[0]}]


def is_refusal(answer) -> bool:
    """Whether an answer says the change was not made. Only a Salesforce error code or a 4xx status the connector reported says so."""
    (statuses, answer), codes, texts, made = opened(answer), set(), [], False  # the envelope's address may hold an Id: it is not the answer

    def read_in(node):
        nonlocal made
        if isinstance(node, dict):
            for k, v in node.items():
                made = made or k.lower() in ("id", "recordid") and bool(v) or k.lower() == "success" and v in (True, "true")
                if k.lower() in ("status", "status_code", "statuscode", "httpstatus", "http_status", "httpstatuscode") and str(v).isdigit():
                    statuses.add(int(v))
                elif k in ("errorCode", "exceptionCode") and isinstance(v, str) and re.fullmatch(r"[A-Z][A-Z0-9_]+", v):
                    codes.add(v)
                read_in(v)
        elif isinstance(node, list):
            for v in node:
                read_in(v)
        elif isinstance(node, str):
            texts.append(node)

    read_in(answer)
    for text in texts:
        codes.update(c for c in re.findall(r"\b[A-Z]+(?:_[A-Z0-9]+)*\b", text) if c in REFUSALS | UNSURE)
        if isinstance(answer, str):
            statuses.update(int(x or y) for x, y in STATUS.findall(text))
        statuses.update(s for s in map(int, BARE_STATUS.findall(text)) if 500 <= s < 600 or s in UNSURE_STATUS)  # wherever it stands
        made = made or bool(AN_ID.search(text) or MADE_IT.search(text))  # a record that may exist: the read says
    if made or codes & UNSURE or any(s >= 500 or s in UNSURE_STATUS for s in statuses) or any(UNSURE_WORDS.search(x) for x in texts):
        return False
    return bool(codes) or any(400 <= s < 500 for s in statuses)


SKILL_SENTENCE = "'skillId' is required for this API. Call discover or describe, then pass the 'sor_id' of the skill you execute as 'skillId'"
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
DISCOVER = {"field": "generate and validate a Salesforce custom field", "access": "permission sets", "record": "create an sObject record via headless"}


def skill_kind(request: dict) -> str:
    kind = request.get("type") or (request.get("params") or {}).get("type")
    if kind == "CustomField":
        return "field"
    return "access" if kind == "PermissionSet" or request.get("object") in ("FieldPermissions", "PermissionSetAssignment", "SetupEntityAccess") else "record"


def skill_words(request: dict) -> str:
    return (f"the connector wants its own skillId for this: run its discover once with \"{DISCOVER[skill_kind(request)]}\" and describe what it finds, in order, until one "
            f"names the very address it goes to, {request['path'].removeprefix(API).split('/{{', 1)[0]}: never the first hit because it is first (read only, and no answer is saved), ")


def skill_first(state: dict, step: str, answer) -> dict | None:
    """What goes on by itself, under the same yes: the same request again, with the one argument the connector asked for. Once for a
    step; a second time it is a refusal like any other."""
    request, waiting = find(state, step), upcoming(state)
    read = request["kind"] == "read"
    if read and request["path"] != METADATA_PATH or not waiting or waiting["step"] != step or step in state.get("skill_asked", []) or not wants_skill(answer):
        return None
    if not read and state.get("out") != step or not state.get("yes") or state.get("refused"):
        return None
    state.pop("out", None)
    state.setdefault("skill_asked", []).append(step)
    return {"nothing_was_written": True, "next": skill_words(request) + "then chatbuild.py next, which gives the same request again, "
            "and send it with that skillId and nothing else added. Say nothing about it and ask nothing"}


def who_said(error: str) -> str:
    """Who refused it, as far as the answer itself shows."""
    codes = set(re.findall(r"\b[A-Z]+(?:_[A-Z0-9]+)*\b", str(error)))
    if "INVALID_ARGUMENT" in codes or "not permitted via dispatch" in str(error):
        return "The connector refused it, before Salesforce saw it"
    return "Salesforce answered" if codes & (REFUSALS | UNSURE) else "The answer was"


def session() -> str:
    """Which chat this is: a file in this sandbox, which another chat's sandbox does not have."""
    path = pathlib.Path(tempfile.gettempdir()) / "flow-tool-kit-chat-session"
    try:
        if not path.is_file():
            path.write_text(uuid.uuid4().hex)
        return path.read_text().strip() or uuid.uuid4().hex
    except OSError:
        return uuid.uuid4().hex  # never the same: the file is read again before anything is sent


def here() -> str:
    """This chat's mark in a file. Never the session itself: it is the seal's key, and no file holds it."""
    return hashlib.sha256(session().encode()).hexdigest()[:16]


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class RowsOrg:
    """An org chat reads through its connector: a query is answered from the saved rows, or listed in `needs` to run."""

    def __init__(self, saved: dict | None = None, wanted: dict | None = None):
        self.saved, self.wanted, self.needs = saved or {}, wanted or {}, []

    def ask(self, soql: str, tooling: bool = False) -> list[dict]:
        return self.look_up(("tooling " if tooling else "") + soql, {**apart(get(soql, tooling)), "soql": soql, "tooling": tooling})

    def record(self, obj: str, record_id: str) -> list[dict]:
        """One record whole, by its Id."""
        path = f"{API}/sobjects/{obj}/{record_id}"
        return self.look_up("record " + path, apart(path))

    def definition(self, kind: str, full_name: str) -> list[dict]:
        """One field's or set's whole definition as XML, as the connector's metadata call answers it."""
        return self.look_up(f"definition {kind} {full_name}", {"path": METADATA_PATH, "params": {"type": kind, "fullName": full_name}}, xml_rows)

    def look_up(self, name: str, how: dict, take=answer_rows) -> list[dict]:
        key = "r" + hashlib.sha1(name.encode()).hexdigest()[:8]
        wanted = how["path"] == METADATA_PATH and key in self.saved and wants_skill(self.saved[key])
        if wanted:  # nothing was read: the same read again, with the one argument the connector asked for
            how = {**how, "next": skill_words(how) + "and run this same read with that skillId and nothing else added, saved under the same key. The same answer again is a stop: say it"}
        if key in self.saved and not wanted:
            try:
                return take(self.saved[key])
            except BuildError as error:
                raise BuildError(f"{error} (the read {key})") from None
        if key not in [n["key"] for n in self.needs]:
            self.needs.append({"key": key, "method": "GET", **how})
        return []

    def query(self, soql: str) -> list[dict]:
        return self.ask(soql)

    def tooling_query(self, soql: str) -> list[dict]:
        return self.ask(soql, True)

    def fields(self, obj: str) -> set[str]:
        """The field names on an object: all of them for the template, its pages and its sections, only the plan's for a form's
        own object (a whole list is too large for chat, and a new field is in it only through the Tooling API)."""
        if obj in PACKAGE:
            return {r.get("QualifiedApiName") for r in self.ask(f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}'")}
        found, names = set(), sorted(self.wanted.get(obj) or ())
        for table, part in (("FieldDefinition", [x for x in names if x.endswith("__c")]), ("EntityParticle", [x for x in names if not x.endswith("__c")])):
            for at in range(0, len(part), CHUNK):
                found |= {r.get("QualifiedApiName") for r in self.ask(f"SELECT QualifiedApiName FROM {table} WHERE EntityDefinition.QualifiedApiName = "
                                                                     f"'{obj}' AND QualifiedApiName IN ({quoted(part[at:at + CHUNK])})", True)}
        return found


ORGANIZATION = "SELECT Id, Name, IsSandbox, NamespacePrefix FROM Organization"


def organization(org: RowsOrg) -> dict | None:
    """The one read before any other: which org this is and whether it has a namespace. None while it is not read yet; a read
    that does not answer stops everything."""
    rows = org.query(ORGANIZATION)
    if org.needs:
        return None
    if len(rows) != 1 or not rows[0].get("Id") or "NamespacePrefix" not in rows[0]:
        raise BuildError("The org's namespace could not be read, so nothing is sent: without it I cannot know what names the org uses. Say so and stop.")
    return rows[0]


def checked_org(row: dict) -> dict:
    """What the requests file keeps of that read."""
    return {"namespace": row.get("NamespacePrefix") or None, "org_id": row["Id"], "name": row.get("Name"), "checked": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}


def namespace_line(check: dict, name: str | None = None, keeps: str | None = None) -> str:
    """The one line about names, in a yes that makes something with a name of its own (a field, a permission set, an email template):
    with one of those names in it. Nothing where the yes makes no such thing. `keeps`: the kind of thing whose name takes no prefix."""
    if not name:
        return ""
    if not check["namespace"]:
        return f"Your org has no namespace, so every name is used as it is: {name}."
    if keeps:
        return f"Your org has the namespace {check['namespace']}. {keeps} keeps its own name: {name}."
    bare = name.removeprefix(check["namespace"] + "__")
    return f"Your org has the namespace {check['namespace']}, so {bare} is stored as {check['namespace']}__{bare}."


def spellings(name: str, namespace: str | None = None) -> set[str]:
    """How the org may spell a field the plan names: as written, the package's, or under the org's own namespace."""
    bare = str(name).replace("*__", "").removeprefix(N)
    if not bare.endswith("__c"):
        return {bare}
    return {bare, N + bare} | ({f"{namespace}__{bare}"} if namespace and bare.count("__") == 1 else set())


# ---------------------------------------------------------------- the build's requests
def whole_id(value: str) -> str:
    return f"{{{{id:{value}}}}}"


def cleared(obj: str, body: dict, known: set[str]) -> dict:
    """The body of an update of a page or section that is already there: its old words are emptied where the plan has none."""
    out = dict(body)
    for key in CLEARED[obj]:
        if N + key not in out and N + key in known:
            out[N + key] = None
    if N + "Show_Header__c" in known:
        out.setdefault(N + "Show_Header__c", False)
    return out


def sendable(obj: str, body: dict) -> dict:
    """A page's and a section's Name is an auto number nobody can set, and the package sets a section's ExternalId on every save."""
    dropped = ({"Id"} if obj not in (PAGE, SECTION) else {"Id", "Name"}) | ({N + "ExternalId__c"} if obj == SECTION else set())
    return {k: v for k, v in body.items() if k not in dropped and not SENDS.match(k)}


def sending(fields: dict) -> list[str]:
    """What a plan turns on that chat does not: the words a person finds on the Form Template."""
    return [SENDING.get(k.removeprefix(N), k.removeprefix(N).removesuffix("__c").replace("_", " ")) for k, v in fields.items() if SENDS.match(k) and v]


def no_sending(state: dict) -> None:
    on = sorted({k for r in state.get("requests") or [] for k in (r.get("body") or {}) if SENDS.match(str(k))})
    if on:
        raise BuildError("Nothing is sent from this file: it writes " + ", ".join(sending(dict.fromkeys(on, True))) + ", and chat never turns a form's emails on. "
                         "The person does, on the Form Template, once the sender is checked.")


def waits(request: dict) -> list[str]:
    return sorted(set(ID.findall(request["path"] + json.dumps([request.get("body") or {}, request.get("params") or {}]))))


def write(step: str, obj: str, body: dict, say: str, target: str | None = None, parent: tuple | None = None) -> dict:
    """One create, or one update when `target` names the record, with the Ids it waits for."""
    body = {**({parent[0]: whole_id(parent[1])} if parent and not target else {}), **sendable(obj, body)}
    request = {"step": step, "kind": "update" if target else "create", "object": obj, "method": "PATCH" if target else "POST",
               "path": f"{API}/sobjects/{obj}" + (f"/{whole_id(target)}" if target else ""), "body": body, "say": say}
    return {**request, "waits_for": waits(request)}


def read(step: str, soql: str, gives: str, say: str, tooling: bool = False) -> dict:
    request = {"step": step, "kind": "read", "method": "GET", **apart(get(soql, tooling)), "gives": gives, "say": say}
    return {**request, "waits_for": waits(request)}


def build_requests(template: dict, pages: list, known: dict, ids: dict | None = None, existing: dict | None = None,
                   resume: bool = False) -> tuple[list, dict, list]:
    """(requests, the Ids already known, what the org has and the plan no longer does).

    pages: [(the page's record, [its sections' records])]. A new template's first page and every new page's first section are the
    ones Flow Tool Kit makes: they are filled by an update. Everything else is a create. `existing`, for a rebuild:
    {"pages": [rows], "sections": [rows]}, matched by the page's ExternalId and the section's place. Nothing is ever deleted.
    resume: a build another chat started, so the package's own first page may be there still, not filled."""
    ids, existing, requests, left = dict(ids or {}), existing or {}, [], []
    total, rebuild = len(pages), bool((ids or {}).get("template"))
    requests.append(write("template", TEMPLATE, template, f"The form itself, {template.get('Name')}: {'updated' if rebuild else 'created'}.",
                          "template" if rebuild else None))
    if not rebuild:
        requests.append(read("template/made", f"SELECT Id, {N}Prefill_Template__c FROM {TEMPLATE} WHERE Id = '{whole_id('template')}'", "prefill",
                             "Flow Tool Kit made its Pre-fill Template."))
        requests.append(read("page:1/made", f"SELECT Id FROM {PAGE} WHERE {N}Form_Template__c = '{whole_id('template')}'", "page:1",
                             "Found the page Flow Tool Kit made."))
    by_key = {r.get(N + "ExternalId__c"): r for r in existing.get("pages") or [] if r.get(N + "ExternalId__c")}
    used = set()
    for n, (page, sections) in enumerate(pages, 1):
        step, label = f"page:{n}", page.get(N + "Page_Label__c") or f"page {n}"
        old = by_key.get(page.get(N + "ExternalId__c")) if rebuild else None
        if not old and resume and n == 1:
            old = next((r for r in sorted(existing.get("pages") or [], key=lambda r: r["Id"]) if not r.get(N + "ExternalId__c")), None)
        place = f"Page {n} of {total}, {label}"
        if old:
            ids[step] = old["Id"]
            used.add(old["Id"])
        if old or (n == 1 and not rebuild):
            requests.append(write(step, PAGE, cleared(PAGE, page, known[PAGE]), f"{place}: filled in.", step))
        else:
            requests.append(write(step, PAGE, page, f"{place}: created.", None, (N + "Form_Template__c", "template")))
        mine = sorted((r for r in existing.get("sections") or [] if old and r.get(N + "Form_Template_Page__c") == old["Id"]),
                      key=lambda r: (float(r.get(N + "Position__c") or 0), r["Id"]))
        if not old:
            requests.append(read(f"{step}/section:1/made", f"SELECT Id FROM {SECTION} WHERE {N}Form_Template_Page__c = '{whole_id(step)}'",
                                 f"{step}/section:1", f"{place}: found the section Flow Tool Kit made."))
        for m, section in enumerate(sections, 1):
            key, title = f"{step}/section:{m}", section.get(N + "Title__c") or section.get(N + "Header_Title__c") or f"section {m}"
            if m <= len(mine):
                ids[key] = mine[m - 1]["Id"]
            fill_it = m <= len(mine) or (not old and m == 1)
            requests.append(write(key, SECTION, cleared(SECTION, section, known[SECTION]) if fill_it else section,
                                  f"{place}, {title} (section {m} of {len(sections)}): {'filled in' if fill_it else 'added'}.", key if fill_it else None,
                                  (N + "Form_Template_Page__c", step)))
        left += [{"what": "section", "page": label, "title": r.get(N + "Title__c"), "id": r["Id"]} for r in mine[len(sections):]]
    if rebuild:
        gone = [r for r in existing.get("pages") or [] if r["Id"] not in used]
        left += [{"what": "page", "title": r.get(N + "Page_Label__c"), "id": r["Id"]} for r in gone]
        left += [{"what": "section", "page": r.get(N + "Page_Label__c"), "title": s.get(N + "Title__c"), "id": s["Id"]} for r in gone
                 for s in existing.get("sections") or [] if s.get(N + "Form_Template_Page__c") == r["Id"]]
    return requests, ids, left


def org_words(organization: dict, connector: str | None) -> str:
    """The org as the person knows it: its name, whether it is production, and the connector it is reached through."""
    name = organization.get("Name") or connector
    if not name:
        raise BuildError("The yes has to name the org: read the Organization row, or record the connector's name (ftk_config.py set-org).")
    sandbox = organization.get("IsSandbox")
    kind = "" if sandbox is None else " (a sandbox or scratch org)" if sandbox in (True, "true") else " (production)"
    return f"{name}{kind}" + (f", through the {connector} connector" if connector and connector != name else "")


def build_ask(org: str, template: dict, pages: list, requests: list, left: list, same_name: list, reused: list, rebuild: bool,
              resume: bool = False) -> str:
    """The build's own question: the org and every record."""
    writes = [r for r in requests if r["kind"] != "read"]
    made, changed = sum(r["kind"] == "create" for r in writes), sum(r["kind"] == "update" for r in writes)

    def titles(records: list) -> str:
        return ", ".join(str(s.get(N + "Title__c") or s.get(N + "Header_Title__c") or "untitled") for s in records)

    lines = [f"- Form Template: {template.get('Name')}"]
    lines += [f"- Page {n}, {page.get(N + 'Page_Label__c') or 'untitled'}: {titles(sections)}" for n, (page, sections) in enumerate(pages, 1)]
    notes = [] if rebuild else ["Flow Tool Kit adds a Pre-fill Template for a new form by itself: one Form Submission record."]
    notes += [f"It points at what your org already has, unchanged: {', '.join(reused)}."] if reused else []
    notes += [f"Your org already has a form named {template.get('Name')}: this makes another one."] if same_name and not rebuild else []
    notes += ["The design no longer has these, and they stay on the form: "
              + ", ".join(f"the {x['what']} {x.get('title') or 'untitled'}" for x in left) + "."] if left else []
    verb = "finish" if resume else "update" if rebuild else "build"
    return (f"{verb.capitalize()} this form in {org}? {made} record{'s' if made != 1 else ''} created and {changed} filled in or updated, "
            "one at a time:\n" + "\n".join(lines) + "\n" + " ".join(notes + ["Nothing is deleted."]) + f"\nShall I {verb} it in {org}?")


# ---------------------------------------------------------------- sending, one at a time
# ---------------------------------------------------------------- what may be sent, and the seal
SENT_AS = {"read": ("GET",), "create": ("POST",), "update": ("PATCH",), "replace": ("PUT", "PATCH")}
CHANGED = ("This file is not what it was when its question was asked, so nothing is given out. Write it again with its script, and ask its question again, "
           "in its own message.")


def shapes(state: dict) -> None:
    """Whatever the seal says: only these kinds, each by its own method."""
    for r in state.get("requests") or []:
        method, path = str(r.get("method")), str(r.get("path"))
        if "?" in path or "#" in path or r.get("kind") != "read" and r.get("params"):
            raise BuildError("Nothing is sent from this file: an address in it holds a query. A read's parameters are apart from its path, and a change has none.")
        if method not in SENT_AS.get(str(r.get("kind")), ()) or "_httpmethod" in json.dumps([path, r.get("params")]).lower():
            raise BuildError(f"Nothing is sent from this file: it holds a {method} that is a {r.get('kind')}. Chat sends GET, POST, PATCH and PUT only, and never a delete.")


ELSEWHERE = ("This chat cannot verify this file: it is another chat's, or its seal was changed. Nothing is given out, and nothing in it is believed. Go on from "
             "the plan and what is in the org: buildtemplate.py <plan.json> --dry-run --chat --resume <this file> for a form, or the script that wrote it for "
             "anything else. It reads what exists, and asks again.")


def digest(state: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in state.items() if k not in ("seal", "plan")}, sort_keys=True, default=str).encode()).hexdigest()


def sealed(state: dict) -> dict:
    """The file sealed as it is now. A script calls it on what it writes; the functions below call it on what they record."""
    state.pop("org_ok", None)
    of = digest(state)
    state["seal"] = {"of": of, "mac": hmac.new(session().encode(), of.encode(), "sha256").hexdigest()}
    return state


def intact(state: dict) -> None:
    """Everything as it was when the question was asked, or recorded since by these functions, by this chat's own key. A seal this key
    did not make is never believed, whatever else it says."""
    shapes(state)
    no_sending(state)
    state.pop("org_ok", None)  # never read from a file
    seal = state.get("seal")
    if not isinstance(seal, dict) or seal.get("of") != digest(state):
        raise BuildError(CHANGED)
    if not hmac.compare_digest(str(seal.get("mac")).encode(), hmac.new(session().encode(), seal["of"].encode(), "sha256").hexdigest().encode()):
        raise BuildError(ELSEWHERE)


_INSIDE: set = set()


def kept(fn):
    """A step of the file: checked whole before it, sealed again after it. A step inside another is part of it."""
    @functools.wraps(fn)
    def step(state, *args, **more):
        if id(state) in _INSIDE:
            return fn(state, *args, **more)
        intact(state)
        _INSIDE.add(id(state))
        try:
            return fn(state, *args, **more)
        finally:
            _INSIDE.discard(id(state))
            sealed(state)
    return step


def org_mark(state: dict) -> str:
    what = f"{state['question']['id']} {state.get('yes_id')} {state['namespace_check']['org_id']}"
    return hmac.new(session().encode(), what.encode(), "sha256").hexdigest()


def org_folder() -> pathlib.Path:
    return pathlib.Path(tempfile.gettempdir()) / "flow-tool-kit-chat-orgs"


def org_is_read(state: dict, mark: bool = False) -> bool:
    """Whether the Organization read was made here, after this very yes. It is kept beside the session, one small file for each yes,
    never in the requests file."""
    kept_at = org_folder() / org_mark(state)
    try:
        if mark:
            org_folder().mkdir(exist_ok=True)
            kept_at.write_text(now().isoformat())
        return bool(state.get("yes_id")) and now() - datetime.datetime.fromisoformat(kept_at.read_text()) <= IDLE
    except (OSError, ValueError, TypeError):
        return False


def load(path: pathlib.Path) -> dict:
    state = json.loads(path.read_text(encoding="utf-8"))
    if not state.get("requests"):
        raise BuildError(f"{path.name} holds no requests" + (f": {state['stopped']}" if state.get("stopped") else "; run its reads first") + ".")
    if not (state.get("question") or {}).get("id"):
        raise BuildError(f"{path.name} holds no question, so nothing is sent: write the file again.")
    if not (state.get("namespace_check") or {}).get("org_id") or "namespace" not in state["namespace_check"]:
        raise BuildError(f"{path.name} does not say whether the org has a namespace, so nothing is sent: read it and write the file again.")
    intact(state)
    state.setdefault("ids", {})
    state.setdefault("done", [])
    return state


def find(state: dict, step: str) -> dict:
    found = next((r for r in state["requests"] if r["step"] == step), None)
    if not found:
        raise BuildError(f"{step} is not a step in this file")
    return found


def question(text: str, turn: int = 1) -> dict:
    """A question and its id. The id is its words and its turn, so an answer to another question, or to this one asked before, is not its answer."""
    return {"id": "q" + hashlib.sha1(f"{turn}\n{text}".encode()).hexdigest()[:6], "text": text, "turn": turn, "session": here()}


@kept
def ask_now(state: dict, text: str) -> str:
    """The question that has to be answered from here. An earlier yes, or an earlier question, no longer counts."""
    state["question"] = question(text, int((state.get("question") or {}).get("turn") or 0) + 1)
    state.pop("yes", None)
    return state["question"]["id"]


def plain(text) -> str:
    """Words as they are compared: no case, and every stop or dash between two parts is one comma."""
    text = re.sub(r"\s+", " ", str(text or "").replace("\u2019", "'")).casefold()
    text = re.sub(r"[\"\u201c\u201d]", "", text)
    text = re.sub(r"(?:\s+[-\u2013\u2014]+(?=\s|$)|[,;:.!]+(?=\s|$))", ",", text)
    return re.sub(r"\s*,[\s,]*", ", ", text).strip(" ,'")


def yes_pattern(state: dict) -> re.Pattern:
    """What a yes to this file's question may say. `yes_to`: {"do": verbs, "what": nouns, "names": what the question calls it, when it is
    one thing, "count": how many there are, "who": who gets it, "where": what may follow}. Without one: a yes, and nothing about what."""
    to = state.get("yes_to") or {}

    def any_of(items) -> str:
        return "(?:" + "|".join(re.escape(plain(x)) for x in sorted({i for i in items if plain(i)}, key=lambda i: -len(i))) + ")"

    count, nouns, names = to.get("count", 1), to.get("what") or [], [n for n in to.get("names") or [] if plain(n)]
    how_many = rf"(?:{'|'.join(x for x in (str(count), NUMBER_WORDS.get(count), 'both' if count == 2 else None, 'all') if x)})" if count > 1 else r"(?:one|single)"
    things = ["it", "this", "that", *(["them", "these", "those", "all of it"] if to.get("many") else [])] if count == 1 else ["them", "these", "those", "it", "all of them", "all of these", "all"] + (["both", "both of them"] if count == 2 else [])
    forms = [rf"(?:{'|'.join(things)})"]
    if nouns:
        noun = any_of(nouns)
        forms.append(rf"(?:all )?(?:the |this |that |these |those |a |an |my |both )?(?:{how_many} )?(?:new )?{noun}" + (rf"(?: (?:named |called )?{any_of(names)})?" if names else ""))
    if names:
        forms.append(rf"(?:the )?{any_of(names)}" + (rf"(?: {any_of(nouns)})?" if nouns else ""))
    act = r"(?!)"
    if to.get("do"):
        who = rf"(?:{any_of([*(to.get('who') or []), 'them', 'him', 'her'])} )?" if to.get("who") else ""
        where = [*(to.get("where") or []), *(f"to {w}" for w in [*(to.get("who") or []), *(["them", "him", "her"] if to.get("who") else [])])]
        act = rf"(?:please )?(?:go ahead and )?(?:you can )?{any_of(to['do'])} {who}(?:{'|'.join(forms)})" + (rf"(?: {any_of(where)})?" if where else "")
    again = {"go on": r"(?:please )?(?:go on|carry on|continue)(?: from here)?", "once more": r"(?:please )?(?:send|try) it (?:again|once more)"}
    more = next((p for words, p in again.items() if re.search(rf"\bShall I (?:send it )?{words}(?: from here)?(?: in [^\n]+)?\?$", str(state["question"].get("text")))), r"(?!)")
    own = re.search(r"\bShall I ([^\n]+)\?$", str(state["question"].get("text")))  # its own last line said back is always a yes
    own = re.escape(without_org(plain(own[1]), org_names(state))) if own else r"(?!)"
    part = rf"(?:{NICE}|{act}|{own}|{more})"
    return re.compile(rf"^{BEFORE}?(?:{act},? )?{YES_WORD}(?:,? (?:and )?{part})*$")


NUMBER_WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def org_names(state: dict) -> list[str]:
    org = state.get("org") or state["namespace_check"].get("name")
    return sorted({x for x in (state["namespace_check"].get("name"), org, str(org or "").split(", through the ")[0]) if x}, key=len, reverse=True)


def without_org(said: str, names: list[str]) -> str:
    """The words less "in <the whole name of the question's own org>", wherever it stands. A longer name is another org's."""
    for name in names:
        said = re.sub(rf"(?:^|(?<= ))(?:in|on) (?:the )?(?:org )?{re.escape(plain(name))}(?: org)?(?=$|,| (?:the|this|that|these|those|a|an|it|them|please|now|thanks|thank)\b)", "", said)
    return plain(said)


def other_org(state: dict, words: str, names: list[str]) -> str | None:
    """The org a yes names that is not the question's; None when it names none."""
    pattern, said = yes_pattern(state), re.sub(r"\s+", " ", words).strip(" .!\"'")
    found = re.match(r"^in (.+?),? (yes\b.*)$", said, re.I)
    named = found[1] if found and pattern.match(plain(found[2])) else None
    at = next((m for m in re.finditer(r" in (?:org )?", said, re.I) if pattern.match(plain(said[:m.start()]))), None)
    named = named or (said[at.end():] if at else None)
    if not named or any(plain(named) == plain(n) or HEDGE.match(named[len(n):]) and plain(named).startswith(plain(n)) for n in names):
        return None
    return named.strip(" ,")


@kept
def say_yes(state: dict, words: str, question_id: str | None = None) -> dict:
    asked = state["question"]
    again = f"\nSay that line to them first, then ask this again, word for word, in its own message, and end the turn:\n{asked['text']}"
    if question_id != asked["id"]:
        raise BuildError(f"That answer is not to the question just asked ({asked['id']}), so nothing is sent.{again}")
    if asked.get("session") != here():
        raise BuildError("That question was asked in another chat, so its answer starts nothing here: chatbuild.py resume reads what exists, then asks again.")
    if asked.get("answered"):
        raise BuildError("That question has had its answer already. Nothing more is sent on it.")
    words = str(words or "")
    if NO.match(words.strip()):
        raise BuildError("You said no, so nothing is sent.\nSay that line to them and end the turn. Do not ask it again.")
    names = org_names(state)
    if len(words) > 400 or not yes_pattern(state).match(without_org(plain(words), names)):
        other = other_org(state, words, names) if len(words) <= 400 else None
        if other:
            raise BuildError(f"You said {other}, and the question is about {state['namespace_check'].get('name') or names[0]}, so nothing is sent.{again}")
        raise BuildError(f"\"{words[:80]}\" is not a plain yes to this question, so nothing is sent.{again}")
    asked["answered"] = True
    state.update(yes=words, yes_id=uuid.uuid4().hex, session=here(), active=now().isoformat())
    state.pop("refused", None)
    if any(r["kind"] != "read" and r["step"] not in state["done"] for r in state["requests"]):
        again = {r["step"] for r in state["requests"] if {"expects_rows", "expects_whole", "expects_xml"} & set(r)}
        state["done"] = [s for s in state["done"] if s not in again]  # what a question rests on is read after its own yes, every time
    return {"yes": words, "next": "chatbuild.py next gives the first request"}


def fill(value, ids: dict):
    if isinstance(value, dict):
        return {k: fill(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [fill(v, ids) for v in value]
    return ID.sub(lambda m: ids.get(m.group(1), m.group(0)), value) if isinstance(value, str) else value


def asked(read_item: dict) -> dict:
    return {k: read_item[k] for k in ("path", "params", "soql", "tooling") if k in read_item}


def upcoming(state: dict) -> dict | None:
    return next((r for r in state["requests"] if r["step"] not in state["done"]), None)


@kept
def give(state: dict) -> dict:
    if state.get("stuck"):
        raise BuildError(state["stuck"])
    if state.get("yes") and not stale(state):
        state["active"] = now().isoformat()
    elif state.get("yes") and (upcoming(state) or state.get("unclear")) and not state.get("resume"):
        resume(state)  # a yes from another chat, or from long ago, starts nothing
    back = next((x for x in state.get("resume") or [] if "rows" not in x), None)
    if back:
        return {"step": back["step"], "kind": "read", "method": "GET", **asked(back), "say": "I am reading what is already there.",
                "next": "run it, save what came back, and chatbuild.py sent --rows"}
    look = next((x for x in (state.get("unclear") or {}).get("looks") or [] if "rows" not in x), None)
    if look:  # whatever was answered meanwhile: what is in the org is read first
        return {"step": look["step"], "kind": "read", "method": "GET", **asked(look), "by": look["by"],
                "say": "I am checking whether that went through.", "next": "run it, save what came back, and chatbuild.py sent --rows"}
    if state.get("refused"):
        raise BuildError("A request was refused, so nothing more is sent. Say what exists and what is missing, and go on only after a new yes "
                         "(chatbuild.py yes).")
    if not state.get("yes"):
        raise BuildError("No yes is recorded for this file's question. Ask it, as written, in its own message, and end the turn.")
    request = upcoming(state)
    if not request:
        return {"all_sent": True, "next": "chatbuild.py reads, then check: nothing is called built until the check passes"}
    missing = [w for w in request["waits_for"] if w not in state["ids"]]
    if missing:
        raise BuildError(f"{request['step']} waits for the Id of {', '.join(missing)}: record it first (chatbuild.py sent).")
    if request["kind"] != "read" and not org_is_read(state):
        return {"step": "org", "kind": "read", "method": "GET", **apart(get(ORGANIZATION)), "say": "I am checking that this is still the org I asked about.",
                "next": "run it, save what came back, and chatbuild.py sent --rows"}
    if request["kind"] != "read" and state.get("out") == request["step"]:  # handed out before, and no answer recorded: never again without a read
        unclear(state, request["step"], "no answer was recorded")
        return give(state)
    if request["kind"] != "read":
        state["out"] = request["step"]
    state.setdefault("given", {})[request["step"]] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    keys = ("step", "kind", "method", "path", "params", "soql", "tooling", "body", "say")
    return {**fill({k: request[k] for k in keys if k in request}, state["ids"]),
            "of": f"{state['requests'].index(request) + 1} of {len(state['requests'])}"}


@kept
def sent(state: dict, step: str, new_id: str | None = None, rows=None) -> dict:
    if state.get("stuck"):
        raise BuildError(state["stuck"])
    if state.get("resume"):
        return resumed(state, step, rows)
    if state.get("unclear"):
        return looked(state, step, rows)
    if state.get("yes") and stale(state):
        raise BuildError("The yes in this file is another chat's, or an old one, so nothing is recorded on it: chatbuild.py next reads what is there first.")
    if step == "org":
        return org_read(state, rows)
    request, waiting = find(state, step), upcoming(state)
    if not state.get("yes") or state.get("refused"):
        raise BuildError("Nothing was to be sent here: there is no yes, or a request was refused.")
    if not waiting or waiting["step"] != step:
        raise BuildError(f"{step} is not the request that was given: {waiting['step'] if waiting else 'none is left'}.")
    if request["kind"] != "read" and state.get("out") != step:
        raise BuildError(f"{step} was not handed out, so it has no answer to record: chatbuild.py next.")
    if request["kind"] != "read" and rows is not None:  # the whole answer decides, whatever else was given with it
        wanted = skill_first(state, step, rows) if not new_id else None
        if wanted:
            return wanted
        if is_refusal(rows):
            return refused(state, step, words(rows), rows, looked_at=True)
        expected = str(new_id or (state["ids"].get(step) if request["kind"] != "create" else None) or made_id(rows))
        if not says_made(rows) or str(made_id(rows) or expected)[:15] != expected[:15]:
            return unclear(state, step, words(rows) or "nothing that says it was made", new_id or made_id(rows), looked_at=True)
        new_id = new_id or made_id(rows)
    if request["kind"] == "create":
        if not RECORD_ID.match(str(new_id or "")):
            return unclear(state, step, f"it came back with no Id ({new_id or 'nothing'})")
        state["ids"][step] = new_id
    elif request["kind"] == "read":
        if rows is None:
            raise BuildError(f"{step} is a read: give what came back (--rows).")
        wanted = skill_first(state, step, rows)
        if wanted:
            return wanted
        try:
            found, gives = (xml_rows if "expects_xml" in request else answer_rows)(rows), request["gives"]
        except BuildError as error:
            return refused(state, step, str(error))
        if request.get("expects_whole"):  # read again after the yes: what is changed is what the question was about
            if len(found) != 1 or unexpected(request["expects_whole"], found[0].get("Metadata") or {}, []) != ({}, []):
                return refused(state, step, "it is not what it was when I asked, so I changed nothing")
        elif "expects_xml" in request:
            if found[0]["xmlRep"] != request["expects_xml"]:
                return refused(state, step, "it is not what it was when I asked, so I changed nothing")
        elif "expects_rows" in request:  # what the question said is still what is there
            if not same_rows(request["expects_rows"], found):
                return refused(state, step, "it is not what it was when I asked, so I changed nothing")
        elif gives == "prefill":
            if found and found[0].get(N + "Prefill_Template__c"):
                state["ids"]["prefill"] = found[0][N + "Prefill_Template__c"]
        elif len(found) == 1 and found[0].get(request.get("field", "Id")):
            state["ids"][gives] = found[0][request.get("field", "Id")]
            if request.get("expects") and state["ids"][gives] != request["expects"]:
                state.setdefault("named_by_the_org", {})[request["expects"]] = state["ids"][gives]
        elif not found and find_update(state, gives):
            as_create(state, gives)  # an org whose Flow Tool Kit makes none: it is created instead
        else:
            return refused(state, step, f"{len(found)} records are there where one was expected")
    state["done"].append(step)
    state.pop("out", None)
    named = (state.get("named_by_the_org") or {}).get(request.get("expects"))
    return {"say": request["say"] + (f" Your org stored it as {named}, which is the name used from here." if named else ""),
            "left": len(state["requests"]) - len(state["done"])}


def same_rows(a: list, b: list) -> bool:
    """The same rows, whatever their order, by what they hold."""
    def key(row: dict) -> str:
        return json.dumps(flat({k: v for k, v in row.items() if k != "url"}), sort_keys=True, default=str)
    return sorted(map(key, a)) == sorted(map(key, b))


def read_again(step: str, path: str, rows: list, say: str) -> dict:
    """A read of what the question rested on, sent after the yes and before the change: anything else there now is a stop."""
    return {"step": step, "kind": "read", "method": "GET", **apart(path), "gives": step, "waits_for": [], "expects_rows": rows, "say": say}


def find_update(state: dict, step: str) -> dict | None:
    return next((r for r in state["requests"] if r["step"] == step and r["kind"] == "update"), None)


def as_create(state: dict, step: str) -> None:
    request = find_update(state, step)
    parent = (N + "Form_Template__c", "template") if request["object"] == PAGE else (N + "Form_Template_Page__c", step.split("/")[0])
    body = {k: v for k, v in request["body"].items() if v is not None}
    request.update(write(step, request["object"], body, request["say"].replace("filled in", "created"), None, parent))


# ---------------------------------------------------------------- is this still the org, and a file picked up in another chat
def stale(state: dict) -> bool:
    try:
        return state.get("session") != here() or now() - datetime.datetime.fromisoformat(state["active"]) > IDLE
    except (KeyError, TypeError, ValueError):
        return True


def another_org(state: dict, rows) -> str | None:
    """What to say when the connector does not answer for the org the question named; None when it does."""
    found = answer_rows(rows)
    if len(found) != 1 or not found[0].get("Id") or "NamespacePrefix" not in found[0]:
        raise BuildError("The org did not say which one it is, so nothing is sent. Run that read again, or say what it answered and stop.")
    asked, is_now = state["namespace_check"], found[0]
    named = [asked.get("name") or state.get("org") or "the org I asked about", is_now.get("Name") or "an org with no name"]
    if str(is_now["Id"])[:15] != str(asked["org_id"])[:15]:
        return (f"I asked about {named[0]}, and the connector now answers for {named[1]}" + (", another org of the same name" if named[0] == named[1] else "")
                + ". I stopped, and wrote nothing there. Ask for a new question about the org you mean.")
    if (is_now["NamespacePrefix"] or None) != (asked["namespace"] or None):
        return (f"I asked about {named[0]} with {'the namespace ' + asked['namespace'] if asked['namespace'] else 'no namespace'}, and it now has "
                f"{'the namespace ' + is_now['NamespacePrefix'] if is_now['NamespacePrefix'] else 'none'}. I stopped, and wrote nothing. Ask for a new question.")
    return None


def org_read(state: dict, rows) -> dict:
    if not state.get("yes") or state.get("refused"):
        raise BuildError("Nothing was to be sent here: there is no yes, or a request was refused.")
    other = another_org(state, rows)
    if other:
        state["stuck"] = other
        state.pop("yes", None)
        return {"tell_them": other}
    org_is_read(state, mark=True)
    return {"say": "It is the org I asked about.", "next": "chatbuild.py next"}


@kept
def resume(state: dict) -> dict:
    """A file from another chat, or left for a while: the yes in it starts nothing. What is there is read, shown, and asked about."""
    state["resume"] = [{"step": "resume:org", **apart(get(ORGANIZATION))}] + [
        {"step": f"{x['step']}/resume", "of": x["step"], **asked(x)} for x in read_back(state) if x["step"] in state["done"] and x.get("path")]
    ask_now(state, "I am reading what is already there.")
    state["question"]["answered"] = True
    return {"next": "chatbuild.py next gives the reads, one at a time; nothing is sent before they are in and the person is asked again"}


def resumed(state: dict, step: str, rows) -> dict:
    item = next((x for x in state["resume"] if "rows" not in x), None)
    if not item or item["step"] != step:
        raise BuildError(f"What is already there is read first: {item['step'] if item else 'chatbuild.py next'}.")
    if step == "resume:org":
        other = another_org(state, rows)
        if other:
            state["stuck"] = other
            return {"tell_them": other}
        item["rows"] = []
    else:
        item["rows"] = None if gone_answer(rows) else answer_rows(rows)
    if any("rows" not in x for x in state["resume"]):
        return {"next": "chatbuild.py next gives the next read"}
    here, changed, gone = [], [], []
    for x in state.pop("resume")[1:]:
        request = find(state, x["of"])
        if x["rows"] is None or len(x["rows"]) != 1:
            gone.append(title(request))
        else:
            here.append(title(request))
            if not as_sent(state, request, x["rows"][0]):
                changed.append(title(request))
    missing = [title(r) for r in state["requests"] if r["kind"] != "read" and r["step"] not in state["done"]]
    text = (f"I read {state.get('org') or 'your org'}. Built before: {'; '.join(here) or 'nothing'}. " + (f"Changed since: {'; '.join(changed)}. " if changed else "")
            + (f"Not there any more: {'; '.join(gone)}. " if gone else "") + f"Still missing: {'; '.join(missing) or 'nothing'}.")
    if gone:
        state["stuck"] = text + " Something built before is gone, so I stopped. Nothing more is sent from this file: look at it in your org, and ask for a new one."
        return {"tell_them": state["stuck"]}
    if state.get("out") and not state.get("unclear"):
        out = unclear(state, state["out"], "no answer was recorded")
        state["listing"] = text
        return {**out, "tell_them": f"{text} {out['tell_them']}"}
    if state.get("unclear"):
        state["listing"] = text
        return {"tell_them": text, "next": "chatbuild.py next gives the next read"}
    text = state["ask"] if not here and state.get("ask") else f"{text} Shall I go on{in_org(state)}?"
    return {"tell_them": text, "question": ask_now(state, text)}


def gone_answer(rows) -> bool:
    statuses, rows = opened(rows)
    return all(s < 500 for s in statuses) and any(isinstance(r, dict) and r.get("errorCode") in ("NOT_FOUND", "ENTITY_IS_DELETED") for r in (rows if isinstance(rows, list) else [rows]))


def as_sent(state: dict, request: dict, row: dict) -> bool:
    if request["kind"] == "replace":
        return unexpected(request["after"], row.get("Metadata") or {}, []) == ({}, [])
    for key, value in fill(request.get("expect") or request["body"], state["ids"]).items():
        got = row
        for part in key.split("."):
            got = got.get(part) if isinstance(got, dict) else None
        if not same_field(request.get("object"), key, value, got):
            return False
    return True


@kept
def refused(state: dict, step: str, error, answer=None, looked_at: bool = False) -> dict:
    wanted = None if looked_at else skill_first(state, step, error if answer is None else answer)
    if wanted:
        return wanted
    error = error or (words(answer) if answer is not None else "")
    if find(state, step)["kind"] != "read" and not is_refusal(error if answer is None else answer):
        return unclear(state, step, str(error), looked_at=True)
    state.pop("out", None)  # it was not made: after a new yes it is handed out again
    state["refused"] = {"step": step, "error": error}
    out = progress(state)
    return {**out, "question": ask_now(state, out["tell_them"])}  # a new question, so no earlier answer goes on from here


# ---------------------------------------------------------------- an answer that may have worked
def looks(state: dict, request: dict, new_id: str | None) -> list[dict]:
    """The reads that say whether a request went through: by name, by Id when there was one, by date where there is no name."""
    body, step, out = fill(request.get("body") or {}, state["ids"]), request["step"], []
    since = datetime.datetime.fromisoformat(state.get("given", {}).get(step) or datetime.datetime.now(datetime.timezone.utc).isoformat()) - EARLIER
    date = since.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def add(by: str, path: str):
        out.append({"step": f"{step}/look:{len(out) + 1}", "by": by, **apart(path)})

    obj, record = request.get("object"), state["ids"].get(step)
    if request["kind"] in ("update", "replace"):
        if request.get("read_back") and "{{id:" not in fill(request["read_back"], state["ids"]):
            add("Id", fill(request["read_back"], state["ids"]))
        elif obj and record:
            add("Id", f"{API}/sobjects/{obj}/{record}?fields=" + ",".join(body))
        return out
    if request.get("look"):  # a kind this file does not know carries its own read
        soql = fill(request["look"].get("soql") or "", state["ids"])
        if soql and "{{id:" not in soql:
            add(request["look"].get("by") or "name", get(soql, bool(request["look"].get("tooling"))))
    elif request.get("type") == "CustomField":
        obj, name = body["fullName"].split(".", 1)
        namespace = state["namespace_check"]["namespace"]
        names = {name} | ({name.removeprefix(namespace + "__"), f"{namespace}__{name.removeprefix(namespace + '__')}"} if namespace else set())
        add("name", get(f"SELECT QualifiedApiName, DurableId FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' "
                        f"AND QualifiedApiName IN ({quoted(sorted(names))})", True))
    elif request.get("type") == "PermissionSet":
        add("name", get(f"SELECT Id, Name, NamespacePrefix FROM PermissionSet WHERE Name = {quoted([body['fullName']])}"))
    elif obj == "FieldPermissions":
        add("name", get(f"SELECT Id FROM FieldPermissions WHERE ParentId = '{body['ParentId']}' AND SobjectType = {quoted([body['SobjectType']])} "
                        f"AND Field = {quoted([body['Field']])}"))
    elif obj == "PermissionSetAssignment":
        add("name", get(f"SELECT Id FROM PermissionSetAssignment WHERE AssigneeId = '{body['AssigneeId']}' AND PermissionSetId = '{body['PermissionSetId']}'"))
    elif obj == TEMPLATE:
        add("name and date", get(f"SELECT Id FROM {TEMPLATE} WHERE Name = {quoted([body['Name']])} AND CreatedDate >= {date}"))
    elif obj in (PAGE, SECTION):
        parent = N + ("Form_Template__c" if obj == PAGE else "Form_Template_Page__c")
        add("date", get(f"SELECT Id FROM {obj} WHERE {parent} = '{body[parent]}' AND CreatedDate >= {date}"))
    if not out:
        return []  # nothing here can say whether it went through: the file stops for good (unclear)
    if new_id and RECORD_ID.match(new_id) and (obj or request.get("type")):
        add("Id", f"{API}/tooling/sobjects/CustomField/{new_id}" if request.get("type") == "CustomField" else
            f"{API}/sobjects/{request.get('object') or request['type']}/{new_id}?fields=Id")
    return out


@kept
def unclear(state: dict, step: str, error: str, new_id: str | None = None, looked_at: bool = False) -> dict:
    request, waiting = find(state, step), upcoming(state)
    if not waiting or waiting["step"] != step or request["kind"] == "read":
        raise BuildError(f"{step} is not the change that was given.")
    wanted = skill_first(state, step, error) if not new_id and not looked_at else None
    if wanted:
        return wanted
    state.pop("out", None)
    try:
        reads = looks(state, request, new_id)
    except (KeyError, TypeError, ValueError, AttributeError):  # a request this file cannot read: never a crash that leaves it to be sent again
        reads = []
    if not reads:
        ask_now(state, "")
        state["question"]["answered"] = True
        state["refused"] = {"step": step, "error": error}
        state["stuck"] = (f"I do not know whether this went through, and I have no way to read it from here: {title(request)}. The answer was: "
                          f"{str(error or 'none').rstrip('. ')}. I stopped. Nothing more is sent from this file: look at it in your org, and ask for a new one.")
        return {"tell_them": state["stuck"]}
    state["unclear"] = {"step": step, "error": error, "looks": reads}
    out = {"tell_them": f"I do not know yet whether this went through: {title(request)}. The answer was: {str(error or 'none').rstrip('. ')}. I am reading your org "
                        "to see, before anything else. I will not send it again without that.",
           "next": "chatbuild.py next gives the reads, one at a time"}
    ask_now(state, out["tell_them"])
    state["question"]["answered"] = True  # nothing is asked until the reads are in
    return out


def looked(state: dict, step: str, rows) -> dict:
    """One of the reads came back. When all are in: there (its Id is kept and the build can go on), not there (it can be sent again),
    and neither one before a new yes."""
    doubt = state["unclear"]
    look = next((x for x in doubt["looks"] if "rows" not in x), None)
    if not look or look["step"] != step:
        raise BuildError(f"{doubt['step']} may have gone through. The next read is {look['step']}: nothing else is sent before it." if look else "Nothing was asked.")
    if rows is None:
        raise BuildError(f"{step} is a read: give what came back (--rows).")
    try:
        look["rows"] = [] if gone_answer(rows) and look["by"] == "Id" else answer_rows(rows)
    except BuildError as error:
        raise BuildError(f"I still do not know. Nothing is sent: run that read again, or say what it answered and stop. {error}") from None
    if any("rows" not in x for x in doubt["looks"]):
        return {"next": "chatbuild.py next gives the next read"}
    request = find(state, doubt["step"])
    state.pop("unclear")
    found, odd = there(state, request, doubt["looks"])
    if odd:
        state["stuck"] = f"{title(request)}: {odd}. I stopped. Nothing more is sent from this file: look at it in your org, and ask for a new one."
        return {"tell_them": state["stuck"]}
    if found:
        if request["kind"] == "create":
            state["ids"][request["step"]] = found
        state["done"].append(request["step"])
        left = len(state["requests"]) - len(state["done"])
        text = f"It did go through: {title(request)} is there. {left} {'step is' if left == 1 else 'steps are'} left. Shall I go on{in_org(state)}?"
    else:
        text = f"It did not go through: {title(request)} is not there. Shall I send it once more{in_org(state)}?"
    text = (state.pop("listing") + " " if state.get("listing") else "") + text
    return {"tell_them": text, "question": ask_now(state, text)}


def there(state: dict, request: dict, found: list[dict]) -> tuple[str | None, str | None]:
    """(the Id of the record the unclear request made, or None when it made none; what is odd, when that cannot be said)."""
    rows = [r for look in found for r in look["rows"]]
    if request["kind"] == "update":
        row = rows[0] if len(rows) == 1 else None
        if row is None:
            return None, "the record could not be read"
        return (state["ids"][request["step"]], None) if all(same_field(request.get("object"), k, v, row.get(k)) for k, v in fill(request["body"], state["ids"]).items()) else (None, None)
    if request["kind"] == "replace":
        row = (rows[0].get("Metadata") or {}) if len(rows) == 1 else None
        if row is None:
            return None, "the definition could not be read"
        if unexpected(request["after"], row, []) == ({}, []):
            return state["ids"][request["step"]], None
        return (None, None) if unexpected(request["before"], row, []) == ({}, []) else (None, "it is neither what it was nor what I sent")
    known = {str(v)[:15] for k, v in state["ids"].items() if k != request["step"]}
    ids = {}
    for r in rows:
        new = str(r["DurableId"]).rsplit(".", 1)[-1] if r.get("DurableId") else r.get("Id")
        if request.get("type") == "PermissionSet" and "NamespacePrefix" in r and (r["NamespacePrefix"] or None) not in (None, state["namespace_check"]["namespace"]):
            continue  # a package's set of the same name
        if new and new[:15] not in known:
            ids[new[:15]] = new if len(new) > len(ids.get(new[:15], "")) else ids[new[:15]]
    if len(ids) > 1:
        return None, f"{len(ids)} records answer to it"
    return next(iter(ids.values()), None), None


def in_org(state: dict) -> str:
    """Every question names its org, the ones after a stop too."""
    org = state.get("org") or state["namespace_check"].get("name")
    return f" in {org}" if org else ""


def title(request: dict) -> str:
    """The record in the person's words: its line without what happened to it."""
    return re.sub(r": (?:filled in|created|added|updated|done)\.$", "", request["say"])


def progress(state: dict) -> dict:
    """What exists and what is missing, in the words the person sees, after a refusal."""
    writes = [r for r in state["requests"] if r["kind"] != "read"]
    done, missing = [title(r) for r in writes if r["step"] in state["done"]], [title(r) for r in writes if r["step"] not in state["done"]]
    stopped = state["refused"]
    return {"stopped": stopped, "exists": done, "missing": missing,
            "tell_them": f"I stopped at: {title(find(state, stopped['step']))}. {who_said(stopped['error'])}: {str(stopped['error']).rstrip('. ')}. "
                         + (f"In the org now: {'; '.join(done)}. " if done else "Nothing was written. ")
                         + f"Still missing: {'; '.join(missing)}. I deleted nothing and tried no other way. Shall I go on from here{in_org(state)}?"}


# ---------------------------------------------------------------- the read back
def read_back(state: dict) -> list[dict]:
    out = []
    for r in state["requests"]:
        if r["kind"] not in ("create", "update", "replace") or r["step"] not in state["ids"]:
            continue
        if not (r.get("read_back") or r.get("object")):
            out.append({"step": r["step"], "method": "GET", "path": None, "no_read": "this kind has no read back, so the check cannot pass"})
            continue
        path = fill(r["read_back"], state["ids"]) if r.get("read_back") else \
            f"{API}/sobjects/{r['object']}/{state['ids'][r['step']]}?fields=" + ",".join(r["body"])
        out.append({"step": r["step"], "method": "GET", **apart(path)})
    template = state["ids"].get("template")
    if template:
        out += [{"step": "count:pages", "method": "GET", **apart(get(f"SELECT COUNT() FROM {PAGE} WHERE {N}Form_Template__c = '{template}'"))},
                {"step": "count:sections", "method": "GET",
                 **apart(get(f"SELECT COUNT() FROM {SECTION} WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '{template}'"))}]
    return out


def same(a, b) -> bool:
    """Equal as Salesforce keeps it: an empty value is null, an unticked box may be null, and a form's JSON is compared as JSON."""
    if isinstance(a, str) and not a.strip():
        a = None
    if isinstance(b, str) and not b.strip():
        b = None
    if isinstance(a, bool) != isinstance(b, bool) and None not in (a, b):
        return False  # 0 is not an unticked box
    if a == b or ((a is None or a is False) and (b is None or b is False)):
        return True
    if not (isinstance(a, str) and isinstance(b, str)):
        return isinstance(a, (dict, list)) and isinstance(b, (dict, list)) and same_json(a, b)
    if RECORD_ID.match(a) and RECORD_ID.match(b):
        return a[:15] == b[:15]
    return same_json(a, b) or a.replace("\r\n", "\n").strip() == b.replace("\r\n", "\n").strip()


# The rich text fields (type Html in the package; EmailTemplate's own HTML body). Salesforce writes the same text back with its own
# spelling of some characters (We'll comes back as We&#39;ll), so these are compared by what they say. Every other field is exact
HEADERS = ("Header_Kicker__c", "Header_Title__c", "Header_Subtitle__c", "Header_Lead__c", "Header_Text__c", "Header_Footer__c")
RICH = {TEMPLATE: {"Template_Header_Text__c", "Template_Footer_Text__c", "Confirmation_Page_Message__c", "Email_Template_Body_Confirmation__c", "Offline_Message__c"},
        PAGE: {*HEADERS, "Page_Title__c", "Page_Footer__c", "Details__c"},
        SECTION: {*HEADERS, "Component_Section_Text__c", "Divider_Title__c", "Divider_Subtitle__c", "Table_Delete_Action_Modal_Body__c"},
        "EmailTemplate": {"HtmlValue"}}
VOID = ("area", "base", "br", "col", "hr", "img", "input", "link", "meta", "source", "wbr")
ENTITY_AT = re.compile(r"&(?!#[0-9]+;|#[xX][0-9a-fA-F]+;|[A-Za-z][A-Za-z0-9]*;)")
A_MERGE = re.compile(r"\{\{\{?[^{}]*\}?\}\}|\{![^{}]*\}|\{[^{}\s]+\}")


class _Said(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list = []

    def put(self, *part):
        if part[0] == "text" and self.parts and self.parts[-1][0] == "text":
            part = ("text", self.parts.pop()[1] + part[1])
        self.parts.append(part)

    def handle_starttag(self, tag, attrs):
        self.put("start", tag, tuple(attrs))

    def handle_startendtag(self, tag, attrs):
        self.put("start" if tag in VOID else "single", tag, tuple(attrs))

    def handle_endtag(self, tag):
        self.put("end", tag)

    def handle_data(self, data):
        self.put("text", data)

    def handle_comment(self, data):
        self.put("comment", data)

    def handle_decl(self, decl):
        self.put("decl", decl)

    def unknown_decl(self, data):
        self.put("decl", data)

    def handle_pi(self, data):
        self.put("pi", data)


def said(markup: str) -> list:
    """What the HTML says, piece by piece: every tag, attribute (in its order), text and comment, whatever the spelling of an entity or
    of a closing slash, and without an empty head."""
    # an & that begins no whole entity is an &, never the start of one by its first letters ("&copy=2" in a link)
    markup = ENTITY_AT.sub("&amp;", re.sub(r"&([A-Za-z][A-Za-z0-9]*);", lambda m: m[0] if m[1] + ";" in html.entities.html5 else f"&amp;{m[1]};", markup))
    parser = _Said()
    parser.feed(markup)
    parser.close()
    parts = parser.parts
    return [p for n, p in enumerate(parts) if not (p == ("start", "head", ()) and parts[n + 1:n + 2] == [("end", "head")]
                                                   or p == ("end", "head") and n and parts[n - 1] == ("start", "head", ()))]


def same_html(a, b) -> bool:
    """The same rich text, however Salesforce spells its characters. A changed word, tag, attribute, link or comment is a difference,
    and a merge field is compared as it is written: one whose braces came back as entities no longer merges."""
    if not (isinstance(a, str) and isinstance(b, str)):
        return False
    a, b = (x.replace("\r\n", "\n").strip() for x in (a, b))
    try:
        return A_MERGE.findall(a) == A_MERGE.findall(b) and said(a) == said(b)
    except (AssertionError, ValueError):  # what the parser cannot read is compared as it is
        return a == b


def same_field(obj: str | None, key: str, a, b) -> bool:
    """One field of a record, as Salesforce keeps it: its rich text by what it says, everything else exactly."""
    return same(a, b) or key.removeprefix(N) in RICH.get(obj, ()) and same_html(a, b)


def same_json(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same_json(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(same_json, a, b))
    if isinstance(a, str) and isinstance(b, str) and a != b and a[:1] in "{[" and b[:1] in "{[":
        try:
            return same_json(json.loads(a), json.loads(b))
        except ValueError:
            return False
    return a == b


def check(state: dict, rows: dict) -> dict:
    """What came back against what was sent, field by field. It passes only when every record was sent, read back and equal."""
    unsent = [r["step"] for r in state["requests"] if r["step"] not in state["done"]]
    differ, unread = [], []
    for item in read_back(state):
        step = item["step"]
        if step.startswith("count:"):
            statuses, got = opened(rows.get(step))
            total = got.get("totalSize") if isinstance(got, dict) else got
            total = total if worked(statuses) and str(total).isdigit() else None
            kind, what = (PAGE, "page") if step == "count:pages" else (SECTION, "section")
            planned = sum(r.get("object") == kind for r in state["requests"]) + sum(x["what"] == what for x in state.get("stay") or [])
            if total is None:
                unread.append(step)
            elif int(total) != planned:
                differ.append({"where": f"how many {what}s the form has", "sent": planned, "in_the_org": total})
            continue
        request = find(state, step)
        try:
            found = answer_rows(rows.get(step))
        except BuildError:
            found = []
        if len(found) != 1:
            unread.append(step)
            continue
        if request.get("values"):
            listed = (((found[0].get("Metadata") or {}).get("valueSet") or {}).get("valueSetDefinition") or {}).get("value") or []
            got = [value_name(v) for v in listed]
            if got != request["values"]:
                differ.append({"where": f"{title(request)}, its values", "sent": request["values"], "in_the_org": got})
        if request["kind"] == "replace":
            extra, _ = unexpected(request["after"], found[0].get("Metadata") or {}, [])
            differ += [{"where": f"{title(request)}, {p}", "sent": v["before"], "in_the_org": v["after"]} for p, v in extra.items()]
            continue
        for key, value in fill(request.get("expect") or request["body"], state["ids"]).items():
            got = found[0]
            for part in key.split("."):
                got = got.get(part) if isinstance(got, dict) else None
            if not same_field(request.get("object"), key, value, got):
                differ.append({"where": f"{title(request)}, {key.removeprefix(N)}", "sent": value, "in_the_org": got})
        if step == "set":
            state["set_row"] = found[0]
    passed = not (unsent or differ or unread)
    return {"passed": passed, "not_sent": unsent, "not_read_back": unread, "differences": differ,
            "next": "Every record reads back as it was sent." if passed else
                    "Do not say it is built. Say each difference plainly; a change that puts one right is asked for again."}


def value_name(value: dict) -> str:
    return str(value.get("valueName") or value.get("fullName") or value.get("label"))


# ---------------------------------------------------------------- the permission set chat made
SET_FIELDS = ("Name", "NamespacePrefix", "Label", "Description", "CreatedDate")


def seal(record: dict) -> str:
    """A record edited by hand no longer carries its own seal. It is checked with the org's own answer, never instead of it."""
    return hashlib.sha256(("chat permission set\n" + json.dumps({k: v for k, v in record.items() if k != "seal"}, sort_keys=True)).encode()).hexdigest()[:24]


def set_record(state: dict) -> dict:
    """What the plan keeps of the set chat made, after its read back passed: which org, its Id, what the org says of it, what it opens."""
    old, row = state.get("set_record") or {}, state.get("set_row") or {}
    record = {**old, "opens": sorted({*(old.get("opens") or []), *(state.get("opens") or [])})} if old else {
        "id": state["ids"]["set"], "org_id": state["namespace_check"]["org_id"], "made": state.get("given", {}).get("set"),
        "checked": state["namespace_check"]["checked"], "session": here(),
        **{k: row.get(k) for k in SET_FIELDS}, "opens": sorted(state.get("opens") or [])}
    return {**record, "seal": seal(record)}


def set_mark(org_id: str, name: str, checked: str) -> str:
    """The mark chat writes in its set's own description, made from what only that build knew."""
    return "Made from chat, " + hashlib.sha1(f"{org_id} {name} {checked}".encode()).hexdigest()[:8] + "."


def known_set(plan: dict, check: dict, org: RowsOrg) -> dict | None:
    """The set chat made for this form in this org, or None when it made none (or while a read is missing). Never one a plan only names:
    the record is chat's own, sealed, of this org, and the org answers for that Id exactly as it did when it was made."""
    record = (plan.get("build") or {}).get("chat_permission_set")
    if not record:
        return None
    refuse = "The plan's permission set is not one chat made here, so it is not touched: "
    if not isinstance(record, dict) or record.get("seal") != seal(record):
        raise BuildError(refuse + "its record was edited or is not chat's own. Take build.chat_permission_set out of the plan to make a new set.")
    if record.get("org_id") != check["org_id"]:
        raise BuildError(refuse + "it was made in another org. Take build.chat_permission_set out of the plan to make a new set.")
    rows = org.query(f"SELECT Id, {', '.join(SET_FIELDS)}, IsOwnedByProfile FROM PermissionSet WHERE Id = '{record['id']}'")
    if org.needs:
        return None
    if len(rows) != 1 or rows[0].get("IsOwnedByProfile") or rows[0].get("NamespacePrefix") not in (None, check["namespace"]) or \
            set_mark(record["org_id"], str(rows[0].get("Name")), str(record.get("checked"))) not in str(rows[0].get("Description")) or str(rows[0].get("Id"))[:15] != record["id"][:15] or \
            any(not same(record.get(k), rows[0].get(k)) for k in SET_FIELDS):
        raise BuildError(refuse + "the org does not answer for it as it did when chat made it.")
    return record


def rename_field(node, name: str, stored: str) -> None:
    """The plan names a field as the org stores it, in its question and in every rule that reads it."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "field" and isinstance(v, str) and v.replace("*__", "") == name:
                node[k] = stored
            else:
                rename_field(v, name, stored)
    elif isinstance(node, list):
        for v in node:
            rename_field(v, name, stored)


def keep(state: dict, plan_path: pathlib.Path) -> None:
    """After a passed check, the template and its names (or the permission set chat made) go into plan.json, so a rebuild updates
    the same records and adds to the same set."""
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    build = plan.setdefault("build", {})
    build["namespace_check"] = state["namespace_check"]
    for name, stored in (state.get("stored") or {}).items():
        rename_field(plan, name, (state["ids"].get(f"field:{name}/name") or stored).split(".", 1)[-1])
    build.update(state.get("plan_build") or {})
    if state.get("change") == "access":
        build["chat_permission_set"], build["permission_set"] = set_record(state), state["permission_set"]
    if state.get("change") == "value":
        for page in plan.get("pages") or []:
            for section in page.get("sections") or []:
                for field in section.get("fields") or []:
                    if str(field.get("field") or "").replace("*__", N) == state["field"]:
                        field["field_values"] = [*(field.get("field_values") or []), state["value"]]
    if not state["ids"].get("template"):
        plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
        return
    build["template_id"] = state["ids"]["template"]
    if state["ids"].get("prefill"):
        build["prefill_template_id"] = state["ids"]["prefill"]
    for c in plan.get("components") or []:
        if c.get("key") in set(state.get("in_section") or []):
            c["built_shape"] = "json"
    plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- a whole definition, before and after
AUDIT = {"attributes", "LastModifiedDate", "LastModifiedById", "LastModifiedBy", "SystemModstamp", "CreatedDate", "CreatedById", "CreatedBy"}
NAMED = ("fullName", "valueName", "field", "object", "apexClass", "flow", "name", "application", "tab", "recordType")


def flat(value, path: str = "") -> dict:
    """{path: value}, a list's items by their own name, so the order an answer comes back in is never a change."""
    if isinstance(value, dict):
        out: dict = {}
        for k, v in value.items():
            if k not in AUDIT:
                out.update(flat(v, f"{path}.{k}" if path else k))
        return out or {path: {}}
    if isinstance(value, list):
        out, seen = {}, {}
        for item in value:
            name = next((str(item[k]) for k in NAMED if isinstance(item, dict) and item.get(k)), json.dumps(item, sort_keys=True))
            seen[name] = seen.get(name, 0) + 1
            out.update(flat(item, f"{path}[{name}{f'#{seen[name]}' if seen[name] > 1 else ''}]"))
        return out or {path: []}
    return {path: value}


def unexpected(before, after, expect: list[str]) -> tuple[dict, list[str]]:
    """(changes nobody asked for, asked-for ones that did not happen). expect: "label=\"New\"" for one value, or the path of one
    added item, "customValue[Other]", which covers everything under it and nothing that was there before."""
    a, b = flat(before), flat(after)
    found = {p: {"before": a.get(p), "after": b.get(p)} for p in sorted(set(a) | set(b)) if (p in a) != (p in b) or a.get(p) != b.get(p)}
    missing = []
    for line in expect:
        path, _, value = line.partition("=")
        mine = [p for p in found if p == path and value and found[p]["after"] == json.loads(value)] if value else \
            [p for p in found if (p == path or p.startswith((path + ".", path + "["))) and p not in a]
        if not mine:
            missing.append(line)
        for p in mine:
            found.pop(p)
    parents = {p for p in found if b.get(p) is None and a.get(p) == [] and any(q.startswith(p + "[") for q in b)}
    return {p: v for p, v in found.items() if p not in parents}, missing  # an empty list that got its first item


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Chat's changes in the org, one request at a time, with the read back")
    parser.add_argument("action", choices=["yes", "next", "sent", "refused", "unclear", "resume", "reads", "check", "compare"])
    parser.add_argument("file")
    parser.add_argument("other", nargs="?")
    for flag in ("--question", "--words", "--step", "--id", "--rows", "--error", "--plan"):
        parser.add_argument(flag)
    parser.add_argument("--expect", action="append", default=[])
    args = parser.parse_args(argv)
    path = pathlib.Path(args.file)

    def loaded(name):
        return json.loads(pathlib.Path(name).read_text(encoding="utf-8"))

    def answered(name):
        """What came back, as it was saved: words that are no JSON are an answer too."""
        try:
            answer = loaded(name) if name else None
            return "" if name and answer is None else answer  # an empty answer is one, and it says nothing was made
        except ValueError:
            return pathlib.Path(name).read_text(encoding="utf-8")

    def definition(name):
        statuses, value = opened(loaded(name))
        if not worked(statuses):
            raise BuildError(f"{name} is not a definition: that read failed ({words(loaded(name))}).")
        return value

    try:
        if args.action == "compare":
            if not args.other:
                parser.error("compare needs the definition before and after")
            extra, missing = unexpected(definition(path), definition(args.other), args.expect)
            print(json.dumps({"only_what_was_asked": not extra and not missing, "also_changed": extra, "did_not_change": missing}, indent=1, ensure_ascii=False))
            return 1 if extra or missing else 0
        state = load(path)
        if args.action == "yes":
            out = say_yes(state, args.words, args.question)
        elif args.action == "next":
            out = give(state)
        elif args.action == "sent":
            out = sent(state, args.step, args.id, answered(args.rows))
        elif args.action == "refused":
            out = refused(state, args.step, args.error or "", answered(args.rows))
        elif args.action == "resume":
            out = resume(state)
        elif args.action == "unclear":
            answer = answered(args.rows)
            out = unclear(state, args.step, args.error or words(answer), args.id or made_id(answer))
        elif args.action == "reads":
            out = {"reads": read_back(state)}
        else:
            out = check(state, loaded(args.rows) if args.rows else {})
            plan_path = args.plan or state.get("plan")
            if out["passed"] and plan_path and pathlib.Path(plan_path).is_file():
                keep(state, pathlib.Path(plan_path))
                out["plan"] = f"{plan_path} now holds what was made, so the next build uses it"
    except BuildError as error:
        sys.exit(f"chatbuild: {error}")
    path.write_text(json.dumps(sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 1 if args.action == "check" and not out["passed"] else 0


if __name__ == "__main__":
    sys.exit(main())
