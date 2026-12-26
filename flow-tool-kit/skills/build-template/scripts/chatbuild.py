#!/usr/bin/env python3
"""claude.ai chat's changes in the org, one request at a time, through the person's Salesforce connector.

    python3 chatbuild.py yes <requests.json> --question <id> --words "<what the person said>"
    python3 chatbuild.py next <requests.json> [--org <the org's answer to the read it gave, a JSON file>]
    python3 chatbuild.py sent <requests.json> --step <step> [--id <Id>] [--rows <what came back, a JSON file>]
    python3 chatbuild.py sent <requests.json> --answers <a folder, each answer whole in <step>.json; or one JSON file, {"<step>": what came back}>
    python3 chatbuild.py refused <requests.json> --step <step> --error "<the exact message>" [--rows <the whole answer, a JSON file>]
    python3 chatbuild.py resume <requests.json>
    python3 chatbuild.py unclear <requests.json> --step <step> [--id <Id>] --error "<what came back>"
    python3 chatbuild.py words <requests.json>
    python3 chatbuild.py reads <requests.json>
    python3 chatbuild.py check <requests.json> --rows <what came back, a JSON file>
    python3 chatbuild.py compare <before.json> <after.json> [--expect <path>=<value as JSON>]...

buildtemplate.py (--dry-run --chat) and newfields.py (--chat) write requests.json: the question to ask, then every request in
order, each with its method, path, body, what it waits for and the line to say. Each record is a request of its own in the file, and an Id
a later request needs stands in it as {{id:<step>}}. Records marked `together` (issue 361) go out two or more at once, as one collection
call (composite/sobjects, allOrNone false, up to MOST), each judged by its own result: a level of a form, the access, who gets it.

The org's namespace is read before anything else, and no file is written without it: an org with none gets no prefix, and in one
that has one what is created is stored under it. No prefix is ever assumed. Every name the org gives is read back by Id, and
that name, not the one sent, is what the next request uses.

yes       records the person's plain yes to the question just asked, by that question's id: each question is answered once, and every
          stop asks a new one. --words is their whole message, as they typed it. A vague go-ahead or a hedge is refused. `next` gives nothing
          before it. A refused answer closes its question, in this file and in any copy of it or file written again: the one to ask next has
          a new id and says the words that were refused. A second answer in the same run of a script is not taken: nobody can have
          typed between the two. How soon an answer comes, how long it is and which words it shares say nothing of who typed it, and no script can see that.
next      the one request to send now, its Ids filled in. Send it as printed: no other call, no other order.
          Reads that stand one after another go out together (`also_send`, issue 721): nothing is written between them.
sent      records what came back: the Id of a create (--id), or the rows of a read (--rows). --answers records those of several reads, in
          order, each as strictly as alone, and ends at the first stop.
          Before the first change after a yes `next` gives the Organization read, asked under a name used once, and takes its answer itself (--org): it is
          never recorded as done, and an answer saved earlier is refused (issue 748). Another org, or another namespace, than the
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

New fields go out together (issue 320): one yes for the whole list, then `next` gives every field's create at once, to send in
parallel, each with the field skill's Id printed in it (FIELD_SKILL_ID; no discover or describe). `sent` takes their answers in any
order. A field whose answer may have worked is looked for by name first, all of them in one read, and one that is not there goes
again under the same yes, once. A field the org refused is a stop once every answer is in, named with its own error. Only when the
connector refuses the skill's Id are discover and describe run, once for the file, and the same fields go again under the same yes.
Then one Tooling read gives every field's stored name; `reads` gives each definition to read back together, and one `check` says
what failed, field by field.

A form's build is compared as it goes, level by level: the form itself, every page, every section. Each level is read back in one query
(in parts when it is long), every record compared by its Id with what was sent, and the level counted, before the next level is given:
anything not as designed is a stop that names it, except a record only out of its place, which is put back once. `next` after the last
one gives the words the reply opens with, and only a comparison that ran and found nothing says the form was built as designed.

words     those words, at any moment: before the comparison is finished they say so, and that nothing is known to match. The Ids the org
          gave go into plan.json as they come, whatever happens after, so the next build updates the same form.
reads     one read by Id for every record sent, with the fields that were sent.
check     what came back, field by field, against what was sent. It must pass before it is called done. Of a form's build, reads and check
          give the same as words: its records are compared by next and sent alone.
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
import math
import pathlib
import re
import shlex
import sys
import tempfile
import urllib.parse
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # found under python3 -I too
from sforg import BuildError, quoted  # noqa: E402
from readanswer import (with_earlier, NO, announced, as_asked, build_new, later_steps, library_named, odd, offered, one_line, org_names, plain, reads, repeats, reused_by_default, unseen,
                        why_not, without_org, yes_pattern)  # noqa: E402,F401  whether an answer is a yes: the other scripts call these on this one
import headings  # noqa: E402  which org answers for its Form Style (issue 740)
import builtrecord  # noqa: E402  the plan's own record of what was built (issue 726)
import plainyes  # noqa: E402  the one rule for a yes
import samechange  # noqa: E402  what a question's yes writes, and what it offers beside it
import savedanswers  # noqa: E402  the one reader of the answers a chat saved (issue 740)
import whatiswritten  # noqa: E402  what a yes writes: the id of every question
import madesofar  # noqa: E402  what one yes has made, in all its files (issue 761)
import unmoved  # noqa: E402  what a change writes is as it was when it was asked about (issue 761)
import restates  # noqa: E402  a yes that says the plan again (issue 705)
import shortform  # noqa: E402  a section's form, short as it is written and whole as it is compared (issue 671)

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
STAMPED = ("Id", "SystemModstamp")
CHUNK = 100  # names in one query's list, so its address stays short
# What the package's own default page and section may hold, emptied when the plan has nothing for it, so no stock words stay
CLEARED = {PAGE: ("Page_Label__c", "Description__c", "Header_Title__c", "Header_Subtitle__c", "Header_Icon_Name__c", "Conditional_Logic__c"),
           SECTION: ("Title__c", "Header_Title__c", "Header_Subtitle__c", "Header_Icon_Name__c", "Conditional_Logic__c", "FormConfigJSON__c",
                     "FormQualifiedApiName__c", "Form_Component__c", "FlowApiName__c", "lwcComponentName__c", "Component_Section_Text__c",
                     "Section_Tag__c")}
# The words a build writes that a person reads. What a build wrote of these is kept in the plan (build.wrote, by the record's Id), so the next
# one empties what its design no longer has, and nothing nobody can say a build wrote. A test holds this against what a build writes
TEXTS = {TEMPLATE: ("Confirmation_Page_Label__c", "Confirmation_Page_Message__c", "Email_Template_Body_Confirmation__c", "Form_Template_Subtitle__c", "Header_Tags__c",
                    "Logo_Alt_Text_Override__c", "Offline_Message__c", "Review_Page_Label__c", "Review_Page_Subtitle__c", "Template_Footer_Text__c", "Template_Header_Text__c"),
         PAGE: ("Description__c", "Details__c", "Header_Footer__c", "Header_Kicker__c", "Header_Lead__c", "Header_Subtitle__c", "Header_Tags__c", "Header_Text__c",
                "Header_Title__c", "Page_Footer__c", "Page_Label__c", "Page_Title__c"),
         SECTION: ("Component_Section_Text__c", "Divider_Subtitle__c", "Divider_Title__c", "Edit_Action_Modal_Subtitle__c", "Edit_Action_Modal_Title__c", "Header_Footer__c",
                   "Header_Kicker__c", "Header_Lead__c", "Header_Subtitle__c", "Header_Tags__c", "Header_Text__c", "Header_Title__c", "Table_Clone_Action_Modal_Subtitle__c",
                   "Table_Clone_Action_Modal_Title__c", "Table_Delete_Action_Modal_Body__c", "Table_Delete_Action_Modal_Subtitle__c", "Table_Delete_Action_Modal_Title__c",
                   "Table_New_Action_Modal_Subtitle__c", "Table_New_Action_Modal_Title__c", "Title__c")}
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
    shared = pathlib.Path(__file__).resolve().parents[3] / "shared"  # the plugin's one shared folder, beside its skills/
    shared.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % shared)
    return shared / "standards" / "org-connector.md"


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
FIELD_PATH = METADATA_PATH + "/CustomField"  # a new field's create: type and fullName as query parameters, and in the body with its xmlRep
# The one place the Headless 360 skill that takes a new field is written: its sor_id, from that connector's own discover and describe
# (2026-12-04; it names POST, GET and PUT on FIELD_PATH, and no delete). Every field create carries it, so no discover or describe runs for
# fields. When the connector refuses it (the Id can differ by org and by release), discover and describe run once for the file and the
# same fields go again under the same yes. Empty: the fields go without one, and the same once-only fallback finds it.
FIELD_SKILL_ID = "metadata-crud-custom-field"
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
    found = {str(v) for k, v in value.items() if k.lower() in ("id", "recordid", "flowid") and RECORD_ID.match(str(v))} if isinstance(value, dict) else set()
    return found.pop() if len(found) == 1 else None


def failed_inside(node) -> bool:
    """Whether an answer says, anywhere in it, that something failed. A flow's save names its warnings (a screen with no footer, a field
    Flow Builder cannot find) in `warnings`, with error codes, on a save that was made: they are no failure. Its own `isSuccess` is."""
    if isinstance(node, dict):
        return (any(node.get(k) for k in ("errorCode", "error", "errors")) or node.get("success", True) not in (True, "true") or node.get("isSuccess", True) not in (True, "true")
                or any(failed_inside(v) for k, v in node.items() if k != "warnings"))
    return isinstance(node, list) and any(map(failed_inside, node))


def says_made(answer) -> bool:
    """Whether the answer to a change says it was made. Anything less is never taken for it."""
    statuses, value = opened(answer)
    row = value[0] if isinstance(value, list) and len(value) == 1 else value
    if not statuses <= {200, 201, 204} or row not in (None, "") and not isinstance(row, dict) or failed_inside(row):
        return False
    row = row or {}
    return "records" not in row and bool(statuses) or row.get("success") in (True, "true") or made_id(row) is not None


def read_failed(what: str, why: str = "", do: str = "") -> BuildError:
    """An error with two readers: the whole of it is the chat's, and `said`, which tells nobody what to do, is all that a stop repeats to the person (refused)."""
    error = BuildError(f"{what}. {do}" if do else f"{what}, so nothing is sent{f': {why}' if why else ''}. Say which read it was, and stop.")
    error.said = f"{what}{f': {why}' if why else ''}".rstrip(". ")
    return error


def answer_rows(value) -> list[dict]:
    """The rows of a read that did answer. An error, a page of more, a count that does not match, or anything that is not rows
    ("Service temporarily unavailable", null, an empty answer) is not an answer, and is never taken as no rows."""
    statuses, inside = opened(value)
    if not worked(statuses):
        raise read_failed("A read of the org failed", words(value))
    value = inside
    rows = value.get("records") if isinstance(value, dict) and "records" in value else value
    if isinstance(rows, dict):
        rows = [rows]
    failed = next((r for r in rows if isinstance(r, dict) and (r.get("errorCode") or r.get("error"))), None) if isinstance(rows, list) else None
    if failed:
        raise read_failed("A read of the org failed", str(failed.get('message') or failed.get('error') or failed.get('errorCode')))
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise read_failed("A read of the org did not answer", 'words came back, and no records' if str(value or '').strip() else 'nothing came back')
    if rows is not value and isinstance(value, dict) and "records" not in value and not any(k in value for k in ("Id", "attributes", "Metadata", "QualifiedApiName")):
        raise read_failed("A read of the org did not answer with a record")
    if isinstance(value, dict) and (value.get("done") is False or isinstance(value.get("totalSize"), int) and rows and value["totalSize"] != len(rows)):
        raise read_failed("A read came back with more rows than one page", do="Read the rest, save every row and run again.")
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
        raise read_failed("A read of a definition did not answer with it", words(value)[:200] or 'nothing came back')
    return [{"xmlRep": found[0]}]


def is_refusal(answer) -> bool:
    """Whether an answer says the change was not made. Only a Salesforce error code or a 4xx status the connector reported says so."""
    (statuses, answer), codes, texts, made, said_no = opened(answer), set(), [], False, False  # the envelope's address may hold an Id: it is not the answer

    def read_in(node):
        nonlocal made, said_no
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "warnings":  # a flow's save: what Flow Builder would show, on a save that was made
                    continue
                made = made or k.lower() in ("id", "recordid", "flowid") and bool(v) or k.lower() in ("success", "issuccess") and v in (True, "true")
                said_no = said_no or k == "isSuccess" and v in (False, "false")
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
    return said_no or bool(codes) or any(400 <= s < 500 for s in statuses)  # a flow's save says it was not made with isSuccess false, on a 201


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


# What a form's own new fields, their permission set and who gets it change in the org, and whether a form has this name. Every other read of the
# question still stands when the form is written under its yes (issue 712): UNTOUCHED is of guests and of Setup, unmoved.py watches the form, org_ask the org
UNTOUCHED = re.compile(r"FROM FieldPermissions WHERE PermissionsRead = true AND Parent\.IsOwnedByProfile = true |FROM PermissionSetAssignment WHERE Assignee\.UserType = 'Guest'$|"
                       r"^SELECT PermissionsViewSetup FROM UserPermissionAccess$")
CHANGES_WITH_THE_FIELDS = re.compile(r"PermissionSet|FieldPermissions|UserPermissionAccess|SetupEntityAccess|PicklistValueInfo|FROM User\b|"
                                     rf"FROM {TEMPLATE} WHERE Name|(?:FieldDefinition|EntityParticle)(?! WHERE EntityDefinition\.QualifiedApiName = '(?:{'|'.join(PACKAGE)})')")
SETTLED_FOR = datetime.timedelta(minutes=30)
JUST_READ = datetime.timedelta(minutes=5)  # how old an answer may be and still be the read made right before a change (issue 721)


def row_key(name: str) -> str:
    return "r" + hashlib.sha1(name.encode()).hexdigest()[:8]


def row_digest(rows) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:16]


class RowsOrg:
    """An org chat reads through its connector: a query is answered from the saved rows, or listed in `needs` to run."""

    library = None  # the org's component library, which answers for a new form (fromlibrary.py, issue 753)
    known = None  # what a change knows from the canvas's own design (changeknown.Known, issue 761)
    facts = None  # what was read before the canvas was drawn (orgfacts.Facts)

    def __init__(self, saved: dict | None = None, wanted: dict | None = None):
        self.saved, self.wanted, self.needs, self.settled, self.lacked = saved or {}, wanted or {}, [], {}, {}
        self.came = {}  # {object: the fields the package lacked at the last build that the org has now} (asbuilt.upgraded)
        self.package, self.own = {}, {}  # {object: its fields}, read once, or as the last build in this org left them in the plan (asbuilt)

    def ask(self, soql: str, tooling: bool = False) -> list[dict]:
        name = ("tooling " if tooling else "") + soql
        if self.library is not None and " FROM User " not in soql:  # somebody named to get the permission set is looked up by that name
            import fromlibrary
            try:
                return answer_rows(self.library.answer(soql, tooling))
            except fromlibrary.orgrows.NotHeld as what:
                raise fromlibrary.lacks(self.library, str(what)) from None
        if "FROM FlowToolKit__Form_Style_Defaults__c" in soql and row_key(name) not in self.saved and not self.styles_open():
            raise BuildError("Flow Tool Kit keeps an org's Form Style to itself (a protected setting), so no read from outside the package answers.")
        if self.facts is not None and row_key(name) not in self.saved and self.facts.of_this(self.saved) and (known := self.facts.answer(soql, tooling)) is not None:
            if soql.startswith("SELECT QualifiedApiName FROM FieldDefinition "):
                self.lacked[row_key(name)] = known  # what the first step of a yes asks again (wholebuild.still_stands)
            return known  # read with the design, and still so (orgfacts, issue 734)
        if (UNTOUCHED.search(soql) or not CHANGES_WITH_THE_FIELDS.search(soql)) and (key := row_key(name)) in self.saved:
            self.settled[key] = row_digest(self.saved[key])
        return self.look_up(name, {**apart(get(soql, tooling)), "soql": soql, "tooling": tooling})

    def now(self, soql: str) -> list[dict]:
        """The org's answer now, never the one the design was drawn from: the form may have been made since (issue 743)."""
        return self.ask(soql) if self.library is not None else self.look_up(soql, {**apart(get(soql)), "soql": soql, "tooling": False})

    def record(self, obj: str, record_id: str) -> list[dict]:
        """One record whole, by its Id."""
        path = f"{API}/sobjects/{obj}/{record_id}"
        return self.look_up("record " + path, apart(path))

    def definition(self, kind: str, full_name: str) -> list[dict]:
        """One field's or set's whole definition as XML, as the connector's metadata call answers it."""
        return self.look_up(f"definition {kind} {full_name}", {"path": METADATA_PATH, "params": {"type": kind, "fullName": full_name}}, xml_rows)

    def look_up(self, name: str, how: dict, take=answer_rows) -> list[dict]:
        key = row_key(name)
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

    def styles_open(self) -> bool:
        """Whether this org can answer for its Form Style: only the one the package is made in. Everywhere else the read failed with
        "sObject type is not supported" on the person's screen, for an answer it can never give (issue 734)."""
        rows = self.saved.get(row_key(ORGANIZATION))
        return rows is not None and headings.styles_open(answer_rows(rows)[0].get("NamespacePrefix"))

    def query(self, soql: str) -> list[dict]:
        if soql == "SELECT NamespacePrefix FROM Organization" and (row_key(ORGANIZATION) in self.saved or any(n["key"] == row_key(ORGANIZATION) for n in self.needs)):
            return self.ask(ORGANIZATION)  # that row is here already, or asked for in this very batch
        return self.ask(soql)

    def listed(self, obj: str) -> set[str]:
        """Every field of one of the package's objects, as the org lists them."""
        return {r.get("QualifiedApiName") for r in self.ask(listed_soql(obj))}

    def tooling_query(self, soql: str) -> list[dict]:
        return self.ask(soql, True)

    def fields(self, obj: str) -> set[str]:
        """The field names on an object: all of them for the template, its pages and its sections, only the plan's for a form's
        own object (a whole list is too large for chat, and a new field is in it only through the Tooling API)."""
        if obj in PACKAGE:
            import asbuilt
            if not self.package.get(obj):
                self.package[obj] = asbuilt.Fields(self.listed(obj))
            return self.package[obj]
        if obj in self.own:
            return self.own[obj]
        found, names = set(), sorted(self.wanted.get(obj) or ())
        for table, part in (("FieldDefinition", [x for x in names if x.endswith("__c")]), ("EntityParticle", [x for x in names if not x.endswith("__c")])):
            for at in range(0, len(part), CHUNK):
                found |= {r.get("QualifiedApiName") for r in self.ask(f"SELECT QualifiedApiName FROM {table} WHERE EntityDefinition.QualifiedApiName = "
                                                                     f"'{obj}' AND QualifiedApiName IN ({quoted(part[at:at + CHUNK])})", True)}
        return found


ORGANIZATION = "SELECT Id, Name, IsSandbox, NamespacePrefix FROM Organization"


def listed_soql(obj: str) -> str:
    """Every field of one of the package's objects."""
    return f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}'"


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


def mark_of(obj: str, key: str, value) -> str:
    """A text as a build wrote it, short: what is in the org now is the same text, or somebody changed it since."""
    value = str(storable(obj, N + key, value)).replace("\r\n", "\n").strip()
    if key in RICH.get(obj, ()):
        try:
            value = repr(said(value))
        except (AssertionError, ValueError):
            pass
    return hashlib.sha256(value.encode()).hexdigest()[:16]


def texts_in(obj: str, record: dict) -> dict:
    """The words a record writes: {field, by its bare name: its mark}."""
    return {k: mark_of(obj, k, record[N + k]) for k in TEXTS.get(obj, ()) if record.get(N + k) not in (None, "")}


def texts_wrote(wrote, record_id) -> dict | None:
    """What a build is known to have written on this record: None when the plan does not say, or cannot be read."""
    entry = wrote.get(record_id) or next((v for k, v in wrote.items() if len(k) != len(str(record_id)) and k[:15] == str(record_id)[:15]), None) if isinstance(wrote, dict) else None
    return entry["texts"] if isinstance(entry, dict) and isinstance(entry.get("texts"), dict) else None


BECOMES = ("emptied", "changed", "unsaid_emptied", "unsaid", "unnamed")


def blank(value) -> bool:
    """No words: what an update that sends it leaves in the org (Salesforce keeps an empty text as none)."""
    return value is None or isinstance(value, str) and not value.strip()


def worded(obj: str, record: dict) -> dict:
    """A design's record without the texts it leaves blank (issue 296): a blank text is one the design does not have, so what becomes of
    the one in the org is decided as for any other (becomes), and named, and never emptied by sending nothing."""
    return {k: v for k, v in record.items() if not (k.removeprefix(N) in TEXTS.get(obj, ()) and blank(v))}


def held_rows(rows: list) -> dict:
    """The rows read, by their record's Id, each read of one record together."""
    out: dict = {}
    for r in (x for x in rows if x.get("Id")):
        out.setdefault(str(r["Id"]), {}).update(r)
    return out


def row_of(held: dict, record_id) -> dict:
    """A record's row, by its Id as written or, where one is 15 characters and the other 18, by the first 15: the same record."""
    record_id = str(record_id)
    return {**next((v for k, v in held.items() if len(k) != len(record_id) and k[:15] == record_id[:15]), {}), **(held.get(record_id) or {})}


def becomes(obj: str, record: dict, texts: dict | None, row: dict, always: tuple = ()) -> dict:
    """What a rebuild does with each text that is on a record and that its design does not have: {field: one of BECOMES}.
    One a build wrote and that is still as it wrote it is emptied. One somebody changed since is theirs, and so is one that only a hand put
    in the plan: its mark is not the text's. Where the plan does not say (texts is None), only what every rebuild emptied is (always)."""
    out = {}
    for k in TEXTS[obj]:
        there = row.get(N + k)
        if record.get(N + k) is not None or there in (None, ""):
            continue
        if texts is not None:
            out.update({k: "emptied" if texts[k] == mark_of(obj, k, there) else "changed"} if k in texts else {})
        else:
            out[k] = "unsaid_emptied" if k in always else "unsaid"
    return out


def cleared(obj: str, body: dict, known: set[str], empty: set | None = None) -> dict:
    """The body of an update of a page or section that is already there. One Flow Tool Kit made, or one the plan does not say who wrote
    (empty is None): its old words are emptied where the plan has none. Any other: the words in `empty`, and no others."""
    out = dict(body)
    for key in [*(k for k in CLEARED[obj] if empty is None or k not in TEXTS[obj]), *(empty or ())]:
        if N + key not in out and N + key in known:
            out[N + key] = None
    if N + "Show_Header__c" in known:
        out.setdefault(N + "Show_Header__c", False)
    return out


def sendable(obj: str, body: dict) -> dict:
    """A page's and a section's Name is an auto number nobody can set, and the package sets a section's ExternalId on every save."""
    dropped = ({"Id"} if obj not in (PAGE, SECTION) else {"Id", "Name"}) | ({N + "ExternalId__c"} if obj == SECTION else set())
    return {k: storable(obj, k, v) for k, v in body.items() if k not in dropped and not SENDS.match(k)}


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


def compare(request: dict, say: str) -> dict:
    """The read back of one record, as a request of its own. Its Id and SystemModstamp are the org's own answer, and nothing sent holds
    them: what was sent, written down again, is no answer to it."""
    step = request["step"]
    back = f"{API}/sobjects/{request['object']}/{whole_id(step)}?fields=" + ",".join([*STAMPED, *request["body"]])
    found = {"step": f"{step}/compare", "kind": "read", "method": "GET", **apart(back), "gives": f"{step}/compare", "compares": step, "say": f"{say}: compared with the design."}
    return {**found, "waits_for": waits(found)}


def made_and_compared(request: dict, say: str) -> dict:
    """The new form as it was saved, its Pre-fill Template and the page Flow Tool Kit made for it, in one read: three reads were two too many (issue 734)."""
    of = N + "Form_Template__r"
    fields = ", ".join(["Id", *(f"{of}.{k}" for k in dict.fromkeys([*STAMPED, N + "Prefill_Template__c", *request["body"]]))])
    return {**read("template/compare", f"SELECT {fields} FROM {PAGE} WHERE {N}Form_Template__c = '{whole_id('template')}'", "template/compare", f"{say}: compared with the design."),
            "compares": "template", "through": of, "brings": "page:1"}


def listing(kind: str, records: list = ()) -> dict:
    """Every page, or section, of the form with when it last changed: what changed since it was compared is compared again, and a record
    nobody planned is found. records: the pages this build wrote. Putting a section on a page changes the page, so each would be read once more after this
    list: they are compared in it instead."""
    small = kind == "page" and records and sum(len(json.dumps(r["body"])) for r in records) <= LEVEL_SIZE
    more = "".join(f", {k}" for k in dict.fromkeys(k for r in records for k in r["body"]) if k != "Id") if small else ""
    soql = (f"SELECT Id, SystemModstamp, {N}Form_Template__r.SystemModstamp{more} FROM {PAGE} WHERE {N}Form_Template__c = '{whole_id('template')}'" if kind == "page" else
            f"SELECT Id, SystemModstamp, {N}Title__c FROM {SECTION} WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '{whole_id('template')}'")
    return {**read(f"every:{kind}", soql, f"every:{kind}", f"Every {kind} of the form: counted."), "lists": kind,
            **({"level": PAGE, "compares_all": [r["step"] for r in records]} if small else {})}


LEVEL_SIZE = 45000  # what one level's read back holds, as sent: well under what a connector gives in one answer, so only a long form's sections are read in parts (issue 721: at 9 KB, 19 sections took 14 reads)
PLACE = N + "Position__c"
LEVELS = {PAGE: "page", SECTION: "section"}


def of_template(obj: str) -> str:
    return f"{N}Form_Template__c = '{whole_id('template')}'" if obj == PAGE else f"{N}Form_Template_Page__r.{N}Form_Template__c = '{whole_id('template')}'"


def level_reads(obj: str, records: list, name: str, counts: bool = True, listed_next: bool = False) -> list[dict]:
    """The read back of one level, every page or every section (issue 361): each record compared with what was sent, and the level counted, so a
    record the package added or moved is found before the next level is written. One query when the level is small: every record of the form at
    that level. A larger one in parts by Id, and its count in one more, unless the list of them all is read right after (listed_next)."""
    kind = LEVELS[obj]
    fields = ", ".join(dict.fromkeys(["Id", "SystemModstamp", *(k for r in records for k in r["body"])]))

    def level(step: str, soql: str, recs: list, counted: bool, say: str) -> dict:
        return {**read(step, soql, step, say), "level": obj, "group": name, "compares_all": [r["step"] for r in recs], "counts": counted}

    if counts and sum(len(json.dumps(r["body"])) for r in records) <= LEVEL_SIZE:
        return [level(name, f"SELECT {fields} FROM {obj} WHERE {of_template(obj)}", records, True, f"Every {kind} of the form: compared with the design, and counted.")]
    parts, part, carried = [], [], 0
    for r in records:
        size = len(json.dumps(r["body"]))
        if part and (carried + size > LEVEL_SIZE or len(part) >= CHUNK):
            parts.append(part)
            part, carried = [], 0
        part.append(r)
        carried += size
    parts += [part] if part else []
    out = [level(f"{name}:{n}" if len(parts) > 1 else name, f"SELECT {fields} FROM {obj} WHERE Id IN ({', '.join(repr(whole_id(r['step'])) for r in p)})", p, False,
                 f"The {kind}s, {'part ' + str(n) + ' of ' + str(len(parts)) if len(parts) > 1 else 'each one'}: compared with the design.") for n, p in enumerate(parts, 1)]
    if counts and not listed_next:
        named = N + ("Page_Label__c" if obj == PAGE else "Title__c")
        out.append(level(f"{name}:count", f"SELECT Id, SystemModstamp, {named} FROM {obj} WHERE {of_template(obj)}", [], True, f"Every {kind} of the form: counted."))
    return out


def build_requests(template: dict, pages: list, known: dict, ids: dict | None = None, existing: dict | None = None,
                   resume: bool = False, empty: dict | None = None) -> tuple[list, dict, list]:
    """(requests, the Ids already known, what the org has and the plan no longer does).

    pages: [(the page's record, [its sections' records])]. A new template's first page and every new page's first section are the
    ones Flow Tool Kit makes: they are filled by an update. Everything else is a create. `existing`, for a rebuild:
    {"pages": [rows], "sections": [rows]}, matched by the page's ExternalId and by what the section holds (formchange). Nothing is ever deleted.
    resume: a build another chat started, so the package's own first page may be there still, not filled.
    empty: {a record's Id: the texts to empty on it}, for the records the plan says a build wrote (becomes).

    Level by level (issue 361): the template, then every page, then every section. A level's records are saved together, its updates in one
    collection call and its creates in another (`together`), and the level is read back and compared in one query before the next one is written."""
    import formchange
    ids, existing, requests, left = dict(ids or {}), existing or {}, [], []
    total, rebuild = len(pages), bool((ids or {}).get("template"))
    empty = empty or {}
    pages = [(worded(PAGE, page), [worded(SECTION, s) for s in sections]) for page, sections in pages]
    template = {**worded(TEMPLATE, template), **{N + k: None for k in empty.get(ids.get("template")) or () if N + k in known[TEMPLATE]}}
    requests.append(write("template", TEMPLATE, template, f"The form itself, {template.get('Name')}: {'updated' if rebuild else 'created'}.",
                          "template" if rebuild else None))
    requests.append((compare if rebuild else made_and_compared)(requests[0], f"The form itself, {template.get('Name')}"))
    by_key = {r.get(N + "ExternalId__c"): r for r in existing.get("pages") or [] if r.get(N + "ExternalId__c")}
    used, page_writes, section_writes, new_pages = set(), [], [], []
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
            page_writes.append(write(step, PAGE, cleared(PAGE, page, known[PAGE], empty.get(ids.get(step))), f"{place}: filled in.", step))
        else:
            page_writes.append(write(step, PAGE, page, f"{place}: created.", None, (N + "Form_Template__c", "template")))
        mine = sorted((r for r in existing.get("sections") or [] if old and r.get(N + "Form_Template_Page__c") == old["Id"]),
                      key=lambda r: (float(r.get(N + "Position__c") or 0), r["Id"]))
        if not old:
            new_pages.append(step)
        mine, over = formchange.kept_with(mine, sections)
        for m, section in enumerate(sections, 1):
            key, title = f"{step}/section:{m}", section.get(N + "Title__c") or section.get(N + "Header_Title__c") or f"section {m}"
            if mine[m - 1]:
                ids[key] = mine[m - 1]["Id"]
            fill_it = bool(mine[m - 1]) or (not old and m == 1)
            section_writes.append(write(key, SECTION, cleared(SECTION, section, known[SECTION], empty.get(ids.get(key))) if fill_it else section,
                                        f"{place}, {title} (section {m} of {len(sections)}): {'filled in' if fill_it else 'added'}.", key if fill_it else None,
                                        (N + "Form_Template_Page__c", step)))
        left += [{"what": "section", "page": label, "title": r.get(N + "Title__c"), "id": r["Id"]} for r in over]
    if rebuild:
        gone = [r for r in existing.get("pages") or [] if r["Id"] not in used]
        left += [{"what": "page", "title": r.get(N + "Page_Label__c"), "id": r["Id"]} for r in gone]
        left += [{"what": "section", "page": r.get(N + "Page_Label__c"), "title": s.get(N + "Title__c"), "id": s["Id"]} for r in gone
                 for s in existing.get("sections") or [] if s.get(N + "Form_Template_Page__c") == r["Id"]]
    for r in page_writes + section_writes:
        r["together"] = "pages" if r["object"] == PAGE else "sections"
    requests += page_writes + level_reads(PAGE, page_writes, "level:page")
    if new_pages:  # the section Flow Tool Kit makes on each new page, all of them in one read
        soql = f"SELECT Id, {N}Form_Template_Page__c FROM {SECTION} WHERE {N}Form_Template_Page__c IN ({', '.join(repr(whole_id(s)) for s in new_pages)})"
        requests.append({**read("sections/made", soql, "sections/made", "Found the section Flow Tool Kit made on each new page."), "what": "Looking for the section Flow Tool Kit makes on each new page",
                         "parents": {s: f"{s}/section:1" for s in new_pages}})
    requests += section_writes + (level_reads(SECTION, section_writes, "level:section", listed_next=True) if section_writes else [])
    requests += [listing("page", page_writes), listing("section")]
    return requests, ids, left


def org_words(organization: dict, connector: str | None) -> str:
    """The org as the person knows it: its name, whether it is production, and the connector it is reached through."""
    name = organization.get("Name") or connector
    if not name:
        raise BuildError("The yes has to name the org: read the Organization row, or record the connector's name (ftk_config.py set-org).")
    sandbox = organization.get("IsSandbox")
    kind = "" if sandbox is None else " (a sandbox or scratch org)" if sandbox in (True, "true") else " (production)"
    return f"{name}{kind}" + (f", through the {connector} connector" if connector and connector != name else "")


def texts_to_read(requests: list, ids: dict, known: dict, wrote) -> dict:
    """{object: (the records, the fields)}: the texts an update's design does not have, where it has to be known what is there now. For a
    record a build wrote, only what it wrote; for one the plan does not say, every text."""
    out: dict = {}
    for r in (x for x in requests if x["kind"] == "update" and x.get("object") in TEXTS and x["step"] in ids):
        texts = texts_wrote(wrote, ids[r["step"]])
        fields = [k for k in TEXTS[r["object"]] if r["body"].get(N + k) is None and N + k in known[r["object"]] and (texts is None or k in texts)]
        if fields:
            at = out.setdefault(r["object"], ([], []))
            at[0].append(ids[r["step"]])
            at[1].extend(k for k in fields if k not in at[1])
    return out


def not_read(to_read: dict, rows: list) -> list[str]:
    """The records whose texts were asked for (texts_to_read) and did not come back, by their Id. A read that came back empty says
    nothing of what is on them, so it can never be taken as "no words there" (issue 274)."""
    held = held_rows(rows)
    return [str(record_id) for records, fields in to_read.values() for record_id in records if any(N + k not in row_of(held, record_id) for k in fields)]


def what_becomes(requests: list, ids: dict, wrote, rows: list) -> tuple[dict, dict]:
    """({a record's Id: the texts to empty on it}, {one of BECOMES: each text, with its place and its name}) for a rebuild."""
    held, empty, lines = held_rows(rows), {}, {x: [] for x in BECOMES}
    for r in (x for x in requests if x["kind"] == "update" and x.get("object") in TEXTS and x["step"] in ids):
        texts = texts_wrote(wrote, ids[r["step"]])
        found = becomes(r["object"], r["body"], texts, row_of(held, ids[r["step"]]), CLEARED.get(r["object"], ()))
        if texts is not None:
            empty[ids[r["step"]]] = {k for k, v in found.items() if v == "emptied"}
        for k, v in found.items():
            lines[v].append(f"{title(r)}: its {named_plainly(k)}")
    return empty, lines


def updates_of(requests: list, ids: dict) -> list:
    """Each update of a record with texts: (its object, its record's Id, its place in words, its body)."""
    return [(r["object"], str(ids[r["step"]]), title(r), r["body"]) for r in requests if r["kind"] == "update" and r.get("object") in TEXTS and r["step"] in ids]


def emptying(records: list):
    """(object, the record's Id, its place, the text) for each text an update leaves with no words. records: as updates_of gives them."""
    for obj, record_id, place, body in records:
        yield from ((obj, record_id, place, k) for k in TEXTS[obj] if N + k in body and blank(body[N + k]))


def emptied_unread(records: list, rows: list) -> dict:
    """{object: (the records, the fields)}: the texts the updates empty that were not read, so the org is asked first (issue 296)."""
    held, out = held_rows(rows), {}
    for obj, record_id, _, k in emptying(records):
        if N + k not in row_of(held, record_id):
            at = out.setdefault(obj, ([], []))
            at[0].extend([record_id] if record_id not in at[0] else [])
            at[1].extend([k] if k not in at[1] else [])
    return out


def name_every_emptied(records: list, rows: list, lines: dict) -> None:
    """The last check before the question, or before Claude Code writes (issue 296): every text an update empties that has words in the
    org is named among what it empties, whatever put it in the body. One that could not be read, or that is said to stay, stops it."""
    held, says = held_rows(rows), {x for k in ("emptied", "unsaid_emptied", "unnamed") for x in lines.get(k) or []}
    stays = {x for k in ("changed", "unsaid") for x in lines.get(k) or []}
    for _, record_id, place, k in emptying(records):
        row, line = row_of(held, record_id), f"{place}: its {named_plainly(k)}"
        if N + k not in row:
            raise BuildError(f"{line} would be emptied, and it could not be read, so this update cannot say what it empties. Nothing was written.")
        if row[N + k] in (None, "") or line in says:
            continue
        if line in stays:
            raise BuildError(f"{line} would be emptied, and the question says it stays. Nothing was written.")
        lines.setdefault("unnamed", []).append(line)
        says.add(line)


def becomes_words(lines: dict) -> list[str]:
    """What the question says of them, each by its place and its name."""
    words = {"emptied": "It empties these texts, which an earlier build wrote, nobody changed since, and the design no longer has: {}.",
             "unsaid_emptied": "It empties these texts, as every update of a form has. The design does not have them, and this plan does not say whether a build or a person wrote them: {}. "
                               "To keep one, say no.",
             "changed": "These texts stay, though the design does not have them: they are not as a build wrote them, so they may be somebody's own: {}. Take out in Form Builder what you do not want.",
             "unsaid": "These texts stay, though the design does not have them: this plan does not say whether a build or a person wrote them: {}. Take out in Form Builder what you do not want.",
             "unnamed": "It empties these texts too, which the design does not have: {}. To keep one, say no."}
    return [words[k].format("; ".join(lines[k])) for k in words if lines.get(k)]


def stays_line(left: list) -> list[str]:
    return ["The design no longer has these, and they stay on the form: " + ", ".join(f"the {x['what']} {x.get('title') or 'untitled'}" for x in left) + "."] if left else []


def reused_line(reused: list) -> str:
    """The components the build only points at, each in the words buildtemplate.reused_words gives (issue 439): one sentence, the same
    in the build's question, a rebuild's and the build's result."""
    return f"It points at what your org already has, unchanged: {'; '.join(reused)}."


def redraw_line(state: dict) -> str:
    """A section drawn as the design's own shows the component's questions once it is reused, and so does the canvas (issue 705)."""
    import canvasdrift
    plan = state.get("plan") or "<the plan's file>"
    differs = canvasdrift.after_build(pathlib.Path(plan))
    if differs == []:  # the boards were drawn with the component's own questions already (issue 734)
        return f"the canvas shows the reused component as it is built, so draw nothing: run form-design's canvas_state.py write {plan} and publish the one call it prints"
    return ("".join(f"{x}; " for x in differs or []) + "the form shows the reused component's own questions, and the canvas may still show the design's: before the reply, run form-design's "
            f"draw_plan.py {plan} --mode chat (with --published all when every call of the last draw went through) and publish the calls it prints, in place of canvas_state.py write (plan.json is in them)")


# Settings of the form that no board of the canvas shows: a change to these alone draws nothing (issue 723)
NOT_DRAWN = {N + k for k in ("Description__c", "IsActive__c", "Send_Confirmation__c", "Conversion_Type__c", "Submission_Map__c", "URL_Parameter_Mapping__c", "Prefill_Flow_Api_Name__c",
                             "Enable_Autosave__c", "Email_Template_Name_Confirmation__c", "Email_Template_Name_Resume_Form__c", "Email_Template_Name_Saved__c", "Email_Template_Name_Start_Form__c")}


def canvas_after(state: dict, writes: list) -> str:
    """The canvas after a change that is in the org, in one publish (issue 723). A draw is under a second and types nothing, and its publish is a step of its own: plan.json
    goes back to the canvas after every build, so the boards that changed go with it, and nobody waits for them before the question."""
    plan = state.get("plan") or "<the plan's file>"
    if all(r.get("object") == TEMPLATE and set(r["body"]) <= NOT_DRAWN for r in writes):  # a header of its own comes with the form's Name, which is drawn
        return (f"no board shows this setting, so only the canvas's own copy of the plan follows: run build-template's scripts/changeform.py {plan} --after <this file> and publish what it "
                "prints. It prints the reply too")
    return (f"the canvas follows now, once, by one command that stands alone: run build-template's scripts/changeform.py {plan} --after <this file> and publish the calls it prints, "
            "in place of canvas_state.py write (plan.json is in them). It prints the reply too")


def open_line(name: str | None, org: str | None = None, link: str | None = None) -> str:
    """Where the person opens the form a build made (issue 436): its name and the place, never its record Id alone. link: the record's
    Lightning address, which only a Claude Code build knows (sf org display); chat knows no web address, so it gives the words alone."""
    place = f"in {org or 'Salesforce'}: the Form Templates tab, then {name or 'the form'}, then Preview Form."
    return f"Open it: {link}. Or {place}" if link else f"Open it {place}"


def page_name(n: int, label) -> str:
    """"Page 2, Your details", or "Page 1" alone when the page's label is that (never "Page 1, Page 1")."""
    label = " ".join(str(label or "").split()) or "untitled"
    return f"Page {n}" if label.lower() == f"page {n}" else f"Page {n}, {label}"


# "Draft" was the skill's word for a form that opens (issue 712): an inactive one shows Not Available, so nobody could look at it
ACTIVE = "The form is saved active, so that you can open and try it. This build puts it on no page and in no email: until you do, only its own link opens it."


def another_form_line(name: str) -> str:
    return f"Your org already has a form named {name}: this makes another one."


def build_ask(org: str, template: dict, pages: list, requests: list, left: list, same_name: list, reused: list, rebuild: bool,
              resume: bool = False, texts: dict | None = None, dropped: list | None = None) -> str:
    """The build's own question: the org and every record. dropped: the questions it takes off sections that are there (questions_dropped)."""
    writes = [r for r in requests if r["kind"] != "read"]
    made, changed = sum(r["kind"] == "create" for r in writes), sum(r["kind"] == "update" for r in writes)

    def titles(records: list) -> str:
        return ", ".join(str(s.get(N + "Title__c") or s.get(N + "Header_Title__c") or "untitled") for s in records)

    lines = [f"- Form Template: {template.get('Name')}"]
    steps = {r["step"] for r in writes}
    if rebuild:  # only what is written: a page with nothing to save is not listed (issue 723)
        pages = [(n, page, [s for m, s in enumerate(sections, 1) if f"page:{n}/section:{m}" in steps]) for n, (page, sections) in enumerate(pages, 1)
                 if any(x == f"page:{n}" or x.startswith(f"page:{n}/") for x in steps)]
    else:
        pages = [(n, page, sections) for n, (page, sections) in enumerate(pages, 1)]
    lines += [f"- {page_name(n, page.get(N + 'Page_Label__c'))}" + (f": {titles(sections)}" if sections else "") for n, page, sections in pages]
    notes = [] if rebuild else ["Flow Tool Kit adds a Pre-fill Template for a new form by itself: one Form Submission record."]
    notes += [reused_line(reused)] if reused else []
    notes += [ACTIVE] if not rebuild and template.get(N + "IsActive__c") else []
    notes += [another_form_line(template.get("Name"))] if same_name and not rebuild else []
    notes += stays_line(left)
    notes += [f"It takes {'this question' if len(dropped) == 1 else 'these questions'} off the form, as the design no longer has "
              f"{'it' if len(dropped) == 1 else 'them'}: {'; '.join(dropped)}."] if dropped else []
    notes += becomes_words(texts or {})
    verb = "finish" if resume else "update" if rebuild else "build"
    count = f"{changed} record{'s' if changed != 1 else ''} updated:\n" if verb == "update" and not made else \
        f"{made} record{'s' if made != 1 else ''} created and {changed} filled in or updated, one at a time:\n"
    return (f"{verb.capitalize()} this form in {org}? {count}" + "\n".join(lines) + "\n" + " ".join(notes + ["Nothing is deleted."]) + f"\nShall I {verb} it in {org}?")


# ---------------------------------------------------------------- sending, one at a time
# ---------------------------------------------------------------- what may be sent, and the seal
SENT_AS = {"read": ("GET",), "create": ("POST",), "update": ("PATCH",), "replace": ("PUT", "PATCH")}
CHANGED = ("This file is not what it was when its question was asked, so nothing is given out. Write it again with its script, and ask its question again, "
           "in its own message.")


def field_params(r: dict) -> bool:
    """The one change that takes query parameters: a new field's create, with the very type and name its body holds."""
    return (r.get("kind") == "create" and r.get("type") == "CustomField" and r.get("path") == FIELD_PATH
            and r.get("params") == {"type": "CustomField", "fullName": (r.get("body") or {}).get("fullName")})


def shapes(state: dict) -> None:
    """Whatever the seal says: only these kinds, each by its own method."""
    for r in state.get("requests") or []:
        method, path = str(r.get("method")), str(r.get("path"))
        if "?" in path or "#" in path or r.get("kind") != "read" and r.get("params") and not field_params(r):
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
    with_its_id(state)
    asked_last().drawn(state)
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
            out = madesofar.whole(state, fn(state, *args, **more))  # a stop says all that is made, whichever step wrote it
            return whatiswritten.put_right(out, *(with_its_id(state) or ("", "")))
        finally:
            _INSIDE.discard(id(state))
            madesofar.keep(state)
            sealed(state)
    return step


def org_mark(state: dict) -> str:
    """One for each yes, and one for all the steps of a yes that covers several (wholebuild.carried)."""
    of = state.get("org_yes") if state.get("part_of_a_whole") else None
    what = f"{of or state['question']['id'] + ' ' + str(state.get('yes_id'))} {state['namespace_check']['org_id']}"
    return hmac.new(session().encode(), what.encode(), "sha256").hexdigest()


def org_folder() -> pathlib.Path:
    return pathlib.Path(tempfile.gettempdir()) / "flow-tool-kit-chat-orgs"


def org_is_read(state: dict, mark: bool = False) -> bool:
    """Whether the Organization read was made here after this file's yes and within JUST_READ: what each change waits for (give). The steps of one
    yes share it (issue 803), and before a change is sent again it is read again (issue 734). It is kept beside the session, one small file for each yes, never in the requests file. org_read alone marks it (issue 748)."""
    kept_at = org_folder() / org_mark(state)
    try:
        if mark:
            org_folder().mkdir(exist_ok=True)
            kept_at.write_text(now().isoformat())
        if state.get("from_library"):  # one identity read for the build: it stands for this yes, whatever it takes (issue 753)
            return bool(state.get("yes_id")) and bool(kept_at.read_text())
        return bool(state.get("yes_id")) and now() - datetime.datetime.fromisoformat(kept_at.read_text()) <= JUST_READ
    except (OSError, ValueError, TypeError):
        return False


ORG_ONCE = "SELECT Id {name}, Name org_name, IsSandbox org_sandbox, NamespacePrefix org_prefix FROM Organization GROUP BY Id, Name, IsSandbox, NamespacePrefix"


def org_ask(state: dict) -> dict:
    """The read a yes's changes wait for, asked under a name made for it now. The org gives its Id back under that name, so its answer is the answer to this read:
    one saved before does not hold it (issue 748, where a chat recorded the last step's answer here)."""
    kept_at = org_folder() / (org_mark(state) + ".ask")
    try:
        held = json.loads(kept_at.read_text())
        name = held["name"] if now() - datetime.datetime.fromisoformat(held["at"]) <= JUST_READ else ""
    except (OSError, ValueError, TypeError, KeyError):
        name = ""
    if not name:
        name = f"asked_{uuid.uuid4().hex[:10]}"
        org_folder().mkdir(exist_ok=True)
        kept_at.write_text(json.dumps({"name": name, "at": now().isoformat()}))
    import whichorg
    if whichorg.asks(state) and state.get("as_user") != whichorg.UNREAD and not (kept_at.parent / (kept_at.name + ".plain")).exists():  # the user too, in the same read (issue 770)
        return {"step": "org", "kind": "read", "method": "GET", **whichorg.ask(name)}
    soql = ORG_ONCE.format(name=name)
    return {"step": "org", "kind": "read", "method": "GET", **apart(get(soql)), "soql": soql}


def org_answer(state: dict, rows) -> list[dict]:
    """The org's answer to that very read, as the Organization row it is. Anything else is refused, and the read is asked again."""
    kept_at = org_folder() / (org_mark(state) + ".ask")
    try:
        held = json.loads(kept_at.read_text())
        name = held["name"] if now() - datetime.datetime.fromisoformat(held["at"]) <= JUST_READ else ""
    except (OSError, ValueError, TypeError, KeyError):
        name = ""
    if not name:
        raise BuildError("No read of the org is open for this step, or it was asked too long ago, so that answer counts for nothing: chatbuild.py next gives the read to run now.")
    import whichorg
    if whichorg.asks(state):
        whole, plain, again = whichorg.row(rows, name), *(kept_at.parent / (kept_at.name + end) for end in (".plain", ".again"))
        if whole:
            return [whole]
        if whichorg.busy(rows) and not plain.exists() and not again.exists():
            again.write_text("")
            raise Steps("The org could not answer that read just now, so nothing is sent. Run chatbuild.py next, which gives the same read once more.")
        if whichorg.refused(rows) and not plain.exists():
            plain.write_text("")
            raise Steps("The connector does not take the read that names the user too, so chatbuild.py next now gives the plain read of the org. Run that one.")
    found = answer_rows(rows)
    if len(found) == 1 and name not in found[0]:
        raise BuildError(f"That is not the org's answer to this step's own read, which comes back with {name} in it. An answer saved before, by another step or for the design, does "
                         "not stand for it, and nothing is sent. Run the read chatbuild.py next gives, exactly as printed, and give what comes back.")
    return [{**{to: r[k] for k, to in (("org_name", "Name"), ("org_sandbox", "IsSandbox"), ("org_prefix", "NamespacePrefix")) if k in r}, "Id": r.get(name)} for r in found]


file_name = savedanswers.file_name


def saved_answers(path, keys=()) -> dict:
    """The answers a chat saved, in one file or in a folder (savedanswers.py), or a stop that names what could not be read."""
    try:
        return savedanswers.saved(path, keys)
    except ValueError as error:
        raise BuildError(str(error)) from None


def named(form: str) -> str:
    """Whether the org has a form of this name."""
    return f"SELECT Id FROM {TEMPLATE} WHERE Name = {quoted([form])}"


def org_answers(path, form: str | None = None) -> dict:
    """The answers a command works from. In a folder each has its own age: one that no longer stands is read again, and a form's name that was not looked for with the
    org's own read is looked for again beside it (issues 740 and 743)."""
    try:
        answers = savedanswers.recent(path, SETTLED_FOR.total_seconds())
    except ValueError as error:
        raise BuildError(str(error)) from None
    org = row_key(ORGANIZATION)
    if pathlib.Path(path).is_dir() and org in answers:
        since = savedanswers.saved_at(path, org) - JUST_READ.total_seconds()
        name = row_key(named(form)) if form else None
        answers = {k: v for k, v in answers.items() if k != name or savedanswers.saved_at(path, k) >= since}
    return answers


def org_again(state: dict) -> None:
    """A change is looked for before it is sent again: the org says once more which one it is. A build from the library asks it once (issue 753)."""
    for end in () if state.get("from_library") else ("", ".ask"):
        try:
            (org_folder() / (org_mark(state) + end)).unlink()
        except (OSError, KeyError):
            pass


AGAINST = ("expects_rows", "expects_whole", "expects_xml", "unmoved")  # a read of what the question rested on, compared with what it was


def just_read(state: dict) -> None:
    """The answers this file was written from came after its yes, just now, and are those its question rested on. If the first change does not follow within
    JUST_READ, they are read again after all (give). Which org answers is never taken from them: that is this step's own read (org_ask)."""
    steps = [r["step"] for r in state["requests"] if set(AGAINST) & set(r) and "unmoved" not in r and r["step"] not in state.get("done", [])]  # whether a record moved is in no answer it was made of
    if steps:
        state["done"] = [*state.get("done", []), *steps]
        state["just_read"] = {"at": now().isoformat(), "steps": steps}


def no_longer_just_read(state: dict) -> None:
    kept_so = state.get("just_read")
    if kept_so and now() - datetime.datetime.fromisoformat(kept_so["at"]) > JUST_READ:
        state["done"] = [s for s in state["done"] if s not in kept_so["steps"]]
        state.pop("just_read")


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


AGAIN = "I did not take that as a yes, so I am asking again:"


def question(text: str, turn: int = 1, does: list | None = None, like: dict | None = None) -> dict:
    """A question and its id. The id is its words and its turn, so an answer to another question, or to this one asked before, is not its answer.
    One that had a refused answer in this chat says those words, and has another id in every file that asks it, one written again too.
    does, offers: what the gate goes by (samechange), never the text. like: the question this one asks again, with a line more or less."""
    text, like = plainyes.with_reply(as_asked(text)), like or {}
    more = {k: v for k, v in (("does", does or like.get("does")), ("offers", samechange.offered(text) or like.get("offers"))) if v}
    before = [x for x in heard() if x["of"] == text_mark(text)]
    closed = sum(x["how"] != "yes" for x in before)
    if closed and before[-1]["how"] != "yes":
        text = f"You answered: \"{before[-1]['said']}\". {AGAIN}\n{text}"
    key = f"{turn}\n{closed}\n{text}" if closed else f"{turn}\n{text}"
    return {"id": "q" + hashlib.sha1(key.encode()).hexdigest()[:6], "text": text, "turn": turn, "session": here(), **more}


def text_mark(text) -> str:
    return hashlib.sha256(as_asked(text).encode()).hexdigest()[:16]


def heard_at() -> pathlib.Path:
    return org_folder() / f"answers-{here()}.json"


def asked_last() -> "whatiswritten.Asked":
    return whatiswritten.Asked(org_folder() / f"asked-{here()}.json")


def with_its_id(state: dict) -> tuple[str, str] | None:
    """The open question with its id, which is a digest of all that a yes to it writes (whatiswritten). One in the words of a question that was closed, for other writes, is not that one asked again."""
    if not whatiswritten.is_open(state):
        return None
    asked, of = state["question"], whatiswritten.digest(state)
    before = [x for x in heard() if x["of"] == text_mark(asked["text"]) and x.get("writes") in (None, of)]
    if asked["text"].startswith("You answered: ") and AGAIN in asked["text"] and not before:
        was, asked["text"] = asked["text"], plainyes.with_reply(as_asked(asked["text"]))
        state.update({"ask": asked["text"]} if state.get("ask") == was else {})
    was, bare = asked["text"], whatiswritten.without_line(asked["text"])
    asked["text"] = whatiswritten.with_line(bare, str(state.get("change")).startswith("email")) if asked_last().changed(state, as_asked(bare)) else bare
    state.update({"ask": asked["text"]} if state.get("ask") and as_asked(state["ask"]) == as_asked(was) else {})  # the chat says ask, and it is this question
    return whatiswritten.stamp(state, sum(x["how"] != "yes" for x in before))


def heard() -> list[dict]:
    """The answers this chat was handed, kept beside the session and never in a requests file, so a file written again, or a copy of one,
    does not open a question that was closed."""
    try:
        kept_at = heard_at()
        found = json.loads(kept_at.read_text(encoding="utf-8")) if kept_at.exists() else []
        if not isinstance(found, list) or any(datetime.datetime.fromisoformat(x["at"]).tzinfo is None for x in found):
            raise ValueError("not a list of answers")
        return [{"at": datetime.datetime.fromisoformat(x["at"]), **{k: str(x[k]) for k in ("of", "id", "how", "said")}, **({"writes": str(x["writes"])} if x.get("writes") else {})} for x in found]
    except (OSError, ValueError, TypeError, KeyError):  # what was refused cannot be told: as if it was this very moment
        return [{"at": now(), "of": "", "id": "", "how": "unreadable", "said": ""}]


def hear(asked_now: dict, how: str, words: str) -> None:
    row = {"at": now().isoformat(), "of": text_mark(asked_now["text"]), "id": asked_now["id"], "how": how, "said": one_line(words), **({"writes": asked_now["of"]} if asked_now.get("of") else {})}
    before = [{**x, "at": x["at"].isoformat()} for x in heard() if x["how"] != "unreadable"]
    try:
        org_folder().mkdir(exist_ok=True)
        heard_at().write_text(json.dumps([*before, row]), encoding="utf-8")
    except OSError:
        raise BuildError("This answer could not be kept beside the session, so nothing is sent. Say that and stop.") from None


@kept
def ask_now(state: dict, text: str) -> str:
    """The question that has to be answered from here. An earlier yes, or an earlier question, no longer counts."""
    was = state.get("question") or {}
    state.update({"listed_does": was["does"]} if was.get("does") else {})  # what the first question listed, for the one line after a stop
    state["question"] = question(text, int(was.get("turn") or 0) + 1, like=was if as_asked(text) == as_asked(was.get("text")) else None)
    state.pop("yes", None)
    with_its_id(state)
    return state["question"]["id"]


def asks(state: dict, text: str) -> dict:
    """A stop's own question, as it is said and as it is kept."""
    return {"question": ask_now(state, text), "tell_them": state["question"]["text"]}


def not_listed(plan: dict, state: dict) -> list[str]:
    """How the library matches a plan asks differ from the ones this file's question listed, a sentence each: the library was refreshed after
    it was asked. A match is its component, its section and its words, so one that came, one that went and another component under the same
    words are each a difference."""
    def one(m: dict) -> tuple:
        return m.get("name"), m.get("section"), m.get("question")
    matches = [(c, c["library_match"]) for c in plan.get("components") or [] if (c.get("library_match") or {}).get("name")]
    listed, there = {one(m) for m in state.get("library") or []}, {one(m) for _, m in matches}
    listed |= {one(c["library_match"]) for c in (state.get("as_planned") or {}).get("components") or [] if (c.get("library_match") or {}).get("answer") == "new"}  # said new, before this question
    import libraryreuse
    listed |= {one(c["library_match"]) for c in libraryreuse.offered_before(state.get("as_planned") or {})}  # a build of this form offered it, so this question did not
    new = [m for c, m in matches if not m.get("answer") and c.get("decision") != "reuse" and one(m) not in listed]
    return [m.get("question") or m["name"] for m in new] + [f"{m.get('label') or m['name']} is not offered for {m.get('section') or 'its section'} any more."
                                                           for m in state.get("library") or [] if one(m) not in there]


def of_plan(plan: dict) -> str:
    """A digest of the design in a plan, its build record aside."""
    return hashlib.sha256(json.dumps({k: v for k, v in plan.items() if k != "build"}, sort_keys=True).encode()).hexdigest()[:16]


def bound_to(plan: dict) -> str:
    """The same, the canvas's link and the times a draw notes aside: what the finished requests are held to (issue 740)."""
    return of_plan({k: v for k, v in plan.items() if k not in ("canvas_url", "ledger")})


def settled(state: dict) -> bool:
    """Whether the question said what becomes of a strong match, reused or built new as they said, which the plan's file does not hold yet."""
    return any((c.get("library_match") or {}).get("by_default") for c in (state.get("as_planned") or {}).get("components") or [])


def take_defaults(state: dict) -> None:
    """The yes settles each strong match as its question said: the plan's file says so from here on, so every later step and rebuild has it. Only when
    the design in the file is still the one the question was made from."""
    if not settled(state) or not state.get("plan") or not pathlib.Path(state["plan"]).is_file():
        return
    path = pathlib.Path(state["plan"])
    there = json.loads(path.read_text(encoding="utf-8"))
    if of_plan(there) == of_plan(state["as_planned"]):
        return
    if of_plan(there) != state.get("planned_from"):
        raise BuildError("The design changed after that question, so nothing is sent. Run buildtemplate.py's dry run again and ask its question.")
    path.write_text(json.dumps({**state["as_planned"], "build": {**(state["as_planned"].get("build") or {}), **(there.get("build") or {})}}, indent=1, ensure_ascii=False), encoding="utf-8")


def another_file(name: str, file: str) -> str:
    """A file name a printed command writes, never the name of the file that holds the yes: that one is still read by every later step."""
    return name if pathlib.Path(file).name.casefold() != name.casefold() else name.removesuffix(".json") + "-2.json"


def run_with(state: dict) -> str:
    """The options the question was written with, as the commands after its yes have to repeat them."""
    return "".join(f" {shlex.quote(str(x))}" for x in state.get("run_with") or [])


def ask_short(state: dict, why: str = "") -> str:
    """What is asked after an answer that was not taken: one thing, never the whole list again (issue 723). A yes to it is a yes to the list as it was."""
    without = ", without that? If you want it changed, tell me how." if why.startswith("I read ") else "?"
    return plainyes.with_reply(f"Shall I go ahead with exactly what I listed{in_org(state)}{without}")


_REFUSED_IN_THIS_RUN: list = []


class Steps(BuildError):
    """Nothing is wrong and nothing is sent from this file: what it says is which commands come next. The command line prints it and ends well (exit 0)."""


class NotThis(BuildError):
    """An answer to another question than the one that is open: nothing is taken, and the open one is asked."""


class NotTaken(BuildError):
    """An answer that was refused. Its question is closed, and the file holds the one to ask next. whole: that one is said in full, since it is not what they were last asked about."""

    def __init__(self, said: str, whole: str | None = None):
        super().__init__(said)
        self.whole = whole


def not_yet_a_change(state: dict) -> bool:
    """Whether a no to this question leaves all of the org as it was: a change to a form or an email, of which nothing is written."""
    done = state.get("done") or []
    return ((state.get("yes_to") or {}).get("do") == ["update"] or str(state.get("change")).startswith("email")) and not any(r["kind"] != "read" and r["step"] in done for r in state["requests"])


def another_design(state: dict, plan: dict) -> bool:
    """Whether the design in the plan's file is another one than the question was about: what a script notes in it since is no other design, and neither is a new field's name under the org's namespace."""
    import wholebuild
    then = state.get("as_planned")
    if not then or not plan or of_plan(plan) in (state.get("planned_from"), of_plan(then)):
        return False
    apart = lambda p: {k: v for k, v in p.items() if k not in whatiswritten.NOT_DESIGN}  # noqa: E731
    return bool(wholebuild.redrawn(apart(plan), apart(then), (state.get("namespace_check") or {}).get("namespace")))


def next_after(state: dict, file: str) -> str:
    """What a yes that settled everything starts."""
    if not state.get("whole") or state.get("from_library"):
        return "chatbuild.py next gives the first request"
    import wholebuild
    return wholebuild.next_steps(state, file)


@kept
def say_yes(state: dict, words: str, question_id: str | None = None, file: str = "<this file>") -> dict:
    asked = state["question"]

    last = asked_last()

    def close(how: str):
        state["not_taken"] = True  # until a yes is taken (issue 740)
        _REFUSED_IN_THIS_RUN.append(asked["id"])
        asked["answered"] = True
        hear(asked, how, words)

    def refuse(why: str, how: str = "soon"):
        same = last.same(state, words)
        close(how)
        ask_now(state, asked["text"])
        if why.endswith(samechange.NOT_PLAIN) and not same:  # the chat drew it again since: their words may be in it, or older than it
            last.put(state, words)
            raise NotTaken(f"{why}, and what a yes writes is not what they were last asked about, so nothing is sent and nothing is said to be left out.\nAsk this one now, word for word, in its own message, and "
                           f"end the turn. Their next message, whole, is the answer (--question {state['question']['id']}):\n{state['question']['text']}", state["question"]["text"])
        if why.endswith(samechange.NOT_PLAIN):
            last.beside(state, words)
            raise NotTaken(f"{why}. {samechange.next_step(state, words)}")
        raise NotTaken(f"{why}, so nothing is sent.\nSay that line to them, then ask only the question below, and end the turn: never the list again, they have it. "
                       f"Nothing of this answer, cut, joined or put in other words, is a yes: their next message, whole, is the answer (--question {state['question']['id']}). "
                       f"If they do want a change, make it in the design and ask the new list.\n{ask_short(state, why)}")

    if question_id != asked["id"]:
        if not asked.get("answered"):
            last.put(state, str(words or ""))
        raise NotThis(f"That answer is not to the question just asked ({asked['id']}), so nothing is sent.\nSay that line to them first, then ask this again, word for word, in its own message, and end the turn:\n{asked['text']}")
    if asked.get("of") != whatiswritten.digest(state):  # no script asks one without it: a new kind that does writes nothing
        raise BuildError("What a yes to that question writes is not known from its id, so nothing is sent. Write the file again and ask its question.")
    if asked.get("session") != here():
        raise BuildError("That question was asked in another chat, so its answer starts nothing here" + (f". {samechange.anew(state)}" if str(state.get("change")).startswith("email") else ": chatbuild.py resume reads what exists, then asks again."))
    if asked.get("answered"):
        raise BuildError(f"That question has had its answer already. Nothing more is sent on it. {samechange.later(state)}")
    plan = json.loads(pathlib.Path(state["plan"]).read_text(encoding="utf-8")) if state.get("plan") and pathlib.Path(state["plan"]).is_file() else {}
    missed = not_listed(plan, state) if plan else []
    if missed:  # the plan was matched again after this question (issue 668), so its yes answers less than there is to answer
        raise BuildError(f"The component library was refreshed after that question, and what it fits is not the same now: {' '.join(missed)} So nothing is sent. Run "
                         "buildtemplate.py's dry run again and ask its question.")
    words, before = str(words or ""), heard()
    if another_design(state, plan):
        raise BuildError("The design changed after that question, so nothing is sent. Run buildtemplate.py's dry run again and ask its question.")
    if NO.match(words.strip().replace("\u2019", "'")) and not samechange.is_offered(state, words) and not build_new(state, words):  # "No, build References new" is an answer
        close("no")
        last.over(state, done=False)
        state["declined"] = True  # whatever else it says, the next ask does not carry this one
        if state.get("plan") and pathlib.Path(state["plan"]).is_file():
            __import__("onlyasked").dropped(state["plan"], state, at_the_no=True)
        raise NotTaken((plainyes.DROPPED if not_yet_a_change(state) else "You said no, so nothing is sent.") + "\nSay that line to them and end the turn. Do not ask it again.")
    if any(x["id"] == asked["id"] and x["how"] != "yes" for x in before):  # a copy of the file, from before its question was closed
        refuse("That question was closed by the answer it had")
    why = why_not(state, words)
    new = build_new(state, words) if why else None
    if new is not None:  # no yes to this question, and an answer to it all the same: another question, never this one again
        close("refused")
        raise NotTaken("They ask to build a section new, so nothing is sent on this question. Run the same dry run again with "
                       + (" ".join(f"--new {shlex.quote(x)}" for x in new) if new else "--new \"<the section they mean>\" (all when they mean every one; ask which when it is not clear)")
                       + " added, and ask the question it prints in place of this one.")
    if why:
        refuse(why, "refused")
    if _REFUSED_IN_THIS_RUN:
        refuse("An answer was refused in this same run of a script, so nobody can have read the question since: each answer is a chatbuild.py yes of its own, after their next message")
    if any(x["how"] == "unreadable" for x in before):  # whether this question was closed cannot be told
        refuse("What was answered before in this chat cannot be read")
    hear(asked, "yes", words)
    state["beside"] = [*(state.get("beside") or []), *last.beside(state)]  # what the one line was about, for this very question: a yes to it writes nothing of them
    last.over(state)
    take_defaults(state)
    asked["answered"] = True
    state.setdefault("root", uuid.uuid4().hex)  # every file of this build or change has it (wholebuild.carried)
    state.update(yes=words, yes_id=uuid.uuid4().hex, session=here(), active=now().isoformat())
    state.pop("refused", None)
    state.pop("not_taken", None)
    state.pop("org_yes", None)  # this file has a yes of its own now
    if state.get("batch"):  # the fields that were not created go again under this yes, each counted anew
        batch_of(state).update(failed={}, tries={})
    if state.get("together"):  # so do the records of a collection call the org refused
        together_of(state).update(failed={}, tries={})
    if compares(state):  # what was listed before a stop says nothing about what changed during it: the lists, and what they asked for, come again
        state["requests"] = [r for r in state["requests"] if not r.get("again")]
        state.pop("listed", None)
        state["done"] = [s for s in state["done"] if not s.startswith("every:") and not s.endswith("/compare:again") and not (s.startswith("level:") and ":again" in s)]
    if any(r["kind"] != "read" and r["step"] not in state["done"] for r in state["requests"]):
        again = {r["step"] for r in state["requests"] if set(AGAINST) & set(r) and r.get("until") not in state["done"]}
        state["done"] = [s for s in state["done"] if s not in again]  # what a question rests on is read after its own yes, every time
    if state.get("whole") and not state.get("from_library"):
        return {"yes": words, "next": next_after(state, file)}
    return {"yes": words, "next": "chatbuild.py next gives the first request"}


def fill(value, ids: dict):
    if isinstance(value, dict):
        return {k: fill(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [fill(v, ids) for v in value]
    return ID.sub(lambda m: ids.get(m.group(1), m.group(0)), value) if isinstance(value, str) else value


def asked(read_item: dict) -> dict:
    return {k: read_item[k] for k in ("path", "params", "soql", "tooling") if k in read_item}


def reads_back(state: dict) -> dict:
    """What compares everything sent with the org, in one call: the last answer recorded prints it, so no call goes only to ask for it (issue 705)."""
    return {"reads": read_back(state), "next": "nothing is called built until the check passes: send these reads together, in one message, as parallel tool calls; save each "
            "answer whole under its step in one file, then chatbuild.py check with --rows <that file>: one check for all of them, which names each one that failed"}


def upcoming(state: dict) -> dict | None:
    return next((r for r in state["requests"] if r["step"] not in state["done"]), None)


@kept
def give(state: dict, file: str = "<this file>") -> dict:
    if state.get("look_again"):  # nobody's mistake: the form was changed since the question (unmoved.py)
        raise Steps(state["look_again"])
    if state.get("stuck"):
        raise BuildError(state["stuck"])
    if state.get("whole") and state.get("yes") and not state.get("from_library"):
        import wholebuild
        raise Steps(wholebuild.next_steps(state, file))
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
        org_again(state)
        return {"step": look["step"], "kind": "read", "method": "GET", **asked(look), "by": look["by"],
                "say": "I am checking whether that went through.", "next": "run it, save what came back, and chatbuild.py sent --rows"}
    if state.get("refused"):
        raise BuildError("A request was refused, so nothing more is sent. Say what exists and what is missing, and go on only after a new yes "
                         "(chatbuild.py yes).")
    if not state.get("yes") and state.get("not_taken"):  # a chat runs yes and next in one line
        raise Steps("Their last answer was no yes, so nothing is sent: say what chatbuild.py yes printed, and end the turn.")
    if not state.get("yes"):
        raise BuildError("No yes is recorded for this file's question. Ask it, as written, in its own message, and end the turn.")
    no_longer_just_read(state)
    request = upcoming(state)
    if unmoved.due(state, request):
        request = upcoming(state)
    if request and request["kind"] != "read" and org_is_read(state):
        state.pop("just_read", None)  # the first change goes out now
    if not request and compares(state):
        return {"all_sent": True, **closing(state)}
    if not request and state.get("from_library"):
        import fromlibrary
        return {"all_sent": True, **fromlibrary.finish(state, file)}
    if not request:
        return {"all_sent": True, **reads_back(state)}
    if "unmoved" in request and not org_is_read(state):  # in one message with the read that says which org this is
        return {**org_ask(state), "say": "I am checking that this is still the org I asked about, and that nothing I am about to change was changed since.",
                "also_send": [{"step": r["step"], "method": "GET", **asked(r)} for r in [request, *reads_with(state, request)]], "next": READS_TOGETHER}
    missing = [w for w in request["waits_for"] if w not in state["ids"]]
    if missing:
        raise BuildError(f"{request['step']} waits for the Id of {', '.join(missing)}: record it first (chatbuild.py sent).")
    if request["kind"] != "read" and not org_is_read(state):
        return {**org_ask(state), "say": "I am checking that this is still the org I asked about.",
                "next": "run it, save its whole answer in a new file, then chatbuild.py next <this file> --org <that file>: that command takes the answer and gives the change"}
    once_more = not_answered(state) if request["kind"] != "read" and request["step"] not in unmoved.watched(state) else None  # one that writes over a record is looked for first: somebody may have changed it since
    if once_more:
        return once_more
    if batched(request):
        return give_batch(state, request["batch"])
    if together_now(state, request):
        out = give_together(state, request)
        if out:
            return out
    if request["kind"] != "read" and state.get("out") == request["step"]:  # handed out before, and no answer recorded: never again without a read
        look_first(state, request["step"])
        return give(state)
    if request["kind"] != "read":
        state["out"] = request["step"]
    state.setdefault("given", {})[request["step"]] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    keys = ("step", "kind", "method", "path", "params", "soql", "tooling", "body", "say")
    out = {**fill({k: request[k] for k in keys if k in request}, state["ids"]), "of": f"{state['requests'].index(request) + 1} of {len(state['requests'])}"}
    more = reads_with(state, request)
    if request["kind"] != "read":
        handed(state, [request], out)
    return {**out, "also_send": [{"step": r["step"], "method": "GET", **fill(asked(r), state["ids"])} for r in more], "next": READS_TOGETHER} if more else out


# ---------------------------------------------------------------- a request that was printed, and no answer to it is recorded (issue 748)
NO_ANSWER = "no answer was recorded"
THE_SAME = "No answer to this is recorded, so here it is again, unchanged: send it, and record what comes back. Your org takes it once, however often it is sent"
IS_THERE = re.compile(r"\bDUPLICATE_|\balready (?:exists|in use|a field|been used|assigned)|\bduplicate\b", re.I)


def takes_once(request: dict) -> bool:
    """Whether the org itself makes no second one of it: an update of one record, or a thing whose name or pair can be there only once. A form, a page and a section can
    be made twice, so those are looked for before they are sent again."""
    return request["kind"] == "update" or request.get("type") in ("CustomField", "PermissionSet") or request.get("object") in ("FieldPermissions", "PermissionSetAssignment")


def handed(state: dict, requests: list[dict], out: dict) -> None:
    """What `next` printed, kept as it is until its answer is in: live, its output was thrown away, and the change was never sent (issue 748)."""
    unmoved.used(state)
    if any(r["step"] in unmoved.watched(state) for r in requests):
        out["next"] = " ".join(x for x in (out.get("next"), unmoved.NOW_ONLY) if x)
    state["unanswered"] = {"of": [r["step"] for r in requests], "as": out, "yes": state.get("yes_id")} if all(map(takes_once, requests)) else None


def not_answered(state: dict) -> dict | None:
    """The request that was printed and has no answer yet, again as it was; None when there is none, or it could be made twice."""
    last, out = state.get("unanswered") or {}, {state.get("out"), *(state.get("batch") or {}).get("out", []), *(state.get("together") or {}).get("out", [])}
    left = [s for s in last.get("of") or [] if s in out]
    if not left or last.get("yes") != state.get("yes_id") or "handed" in state:  # a new yes reads first; the email steps keep their own list of what went out
        return None
    state["sent_again"] = sorted({*(state.get("sent_again") or []), *left})
    same = {k: v for k, v in last["as"].items() if k != "requests"}
    return {**same, **({"requests": [r for r in last["as"]["requests"] if r["step"] in left]} if "requests" in last["as"] else {}), "again": THE_SAME}


def there_before(state: dict, step: str, said) -> bool:
    """Whether a refusal says only that it is there: it was printed twice, so it may be the first one that went through. It is read, never counted as refused."""
    return step in (state.get("sent_again") or []) and bool(IS_THERE.search(str(said)))


def look_first(state: dict, step: str) -> dict:
    """No answer to this change is recorded: the org says whether it is there, and the build goes on under the same yes."""
    kept_so = {k: state[k] for k in ("yes", "question") if k in state}
    out = unclear(state, step, NO_ANSWER, looked_at=True)
    if (state.get("unclear") or {}).get("step") == step and "yes" in kept_so:
        state.update(kept_so)
        state["unclear"]["same_yes"] = True
        return {"say": "I am checking whether that went through.", "next": "chatbuild.py next"}
    return out


READS_TOGETHER = ("send this read and every one under also_send in one message, as parallel tool calls. Save every answer whole, as it came back, in a file of its own, in one new "
                  "folder: <its step, with a dash for : and />.json. One the app saved as a file already is copied there with cp, never typed again. Then in one run: "
                  "python3 scripts/chatbuild.py sent <this file> --answers <that folder> && python3 scripts/chatbuild.py next <this file>")


def reads_with(state: dict, request: dict) -> list[dict]:
    """The reads that can go out with this one: those right after it, whose Ids are known. The lists at the end say what changed since each level
    was compared, so they go together, after the last level's own answers are in."""
    alone = lambda r: r["kind"] != "read" or r["path"] == METADATA_PATH  # noqa: E731  that one needs a skillId of its own
    out: list[dict] = []
    if alone(request):
        return out
    for r in state["requests"][state["requests"].index(request) + 1:]:
        if r["step"] in state["done"]:
            continue
        if alone(r) or ("lists" in r) != ("lists" in request) or any(w not in state["ids"] for w in r["waits_for"]):
            break
        out.append(r)
    return out


def sent_all(state: dict, answers: dict) -> dict:
    """The answers of the reads given together, recorded in the order they were given, each by `sent`. It ends at the first stop, and at the first
    whose turn has not come (a level found out of its place is put right before what follows it is read)."""
    recorded, said, out = [], "", {}
    while True:
        waiting = "org" if "org" in answers and "org" not in recorded else (upcoming(state) or {}).get("step")
        if waiting not in answers or waiting in recorded:
            break
        if waiting != "org" and find(state, waiting)["kind"] != "read":
            raise BuildError(f"{waiting} is a change, and --answers records reads: record it alone (chatbuild.py sent --step {waiting} --rows <its answer>).")
        try:
            out = sent(state, waiting, None, answers[waiting])
        except BuildError as error:
            if not recorded:
                raise
            return {"say": said, "recorded": recorded, "not_recorded": waiting, "why": str(error), "next": "chatbuild.py next gives that read again"}
        if "say" not in out or any(state.get(k) for k in ("refused", "stuck", "unclear", "resume")):
            return {**out, "recorded": recorded}
        recorded.append(waiting)
        said = out["say"]
    if not recorded:
        raise BuildError(f"No answer in that file is for the read that was given ({(upcoming(state) or {}).get('step') or 'none is left'}): give each under its own step.")
    return {**out, "recorded": recorded}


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
    if in_batch(state, step):
        return batch_sent(state, step, new_id, rows)
    if in_together(state, step):
        return together_sent(state, step, rows)
    if step == "org":
        return org_read(state, rows)
    request, waiting, renamed = find(state, step), upcoming(state), []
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
        if ownheader.is_it(request):
            return ownheader.sent(state, request, rows) or look_first(state, step)
        if is_refusal(rows):
            if there_before(state, step, words(rows)):
                return look_first(state, step)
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
        if "compares" in request or "lists" in request or "compares_all" in request:
            return compared(state, request, rows)
        try:
            found, gives = (xml_rows if "expects_xml" in request else answer_rows)(rows), request["gives"]
        except BuildError as error:
            return refused(state, step, getattr(error, "said", str(error)))
        if set(AGAINST) & set(request):
            unmoved.read(state, step)
        if request.get("expects_whole"):  # read again after the yes: what is changed is what the question was about
            if len(found) != 1 or unexpected(request["expects_whole"], found[0].get("Metadata") or {}, []) != ({}, []):
                return refused(state, step, NOT_AS_IT_WAS)
        elif "expects_xml" in request:
            if found[0]["xmlRep"] != request["expects_xml"]:
                return refused(state, step, NOT_AS_IT_WAS)
        elif "unmoved" in request:  # what this writes is as it was when the question was asked, or nothing is written
            if what := unmoved.moved(state, request, found):
                return unmoved.stop(state, what)
        elif "expects_rows" in request:  # what the question said is still what is there
            if request.get("no_way_on") and not same_rows(request["expects_rows"], found):  # no yes to this question can be carried out any more
                state["stuck"] = request["no_way_on"]
                state.pop("yes", None)
                state["stuck"] += f" {madesofar.said(state)}" if madesofar.made(state) else ""
                return {"tell_them": state["stuck"], "next": "say it, then run the script that wrote this file again, with a new file of rows: it asks a new question"}
            if not same_rows(request["expects_rows"], found):
                return refused(state, step, NOT_AS_IT_WAS)
        elif "names_of" in request:  # every new field's stored name, in one read
            lost, renamed = stored_names(state, request, found)
            if lost:
                return refused(state, step, f"the org has no field by the Id it gave for {', '.join(lost)}")
        elif "package_made" in request:
            import fromlibrary
            wrong = fromlibrary.package_made(state, request, found)
            if wrong:
                return refused(state, step, wrong)
        elif "parents" in request:  # the section Flow Tool Kit made on each new page: one on each, or a stop
            on: dict = {}
            for row in found:
                on.setdefault(str(row.get(N + "Form_Template_Page__c"))[:15], []).append(row)
            for page_step, section_step in request["parents"].items():
                there_now = on.get(state["ids"][page_step][:15], [])
                if len(there_now) == 1 and RECORD_ID.match(str(there_now[0].get("Id"))):
                    state["ids"][section_step] = there_now[0]["Id"]
                elif not there_now and find_update(state, section_step):
                    as_create(state, section_step)  # an org whose Flow Tool Kit makes none: it is created instead
                elif there_now or find_update(state, section_step):
                    return refused(state, step, f"{len(there_now)} sections are on {title(find(state, page_step))} where one was expected")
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
    renamed = "".join(f" Your org stored {sent_as} as {kept_as}, which is the name used from here." for sent_as, kept_as in renamed)
    return {"say": request["say"] + (f" Your org stored it as {named}, which is the name used from here." if named else "") + renamed,
            "left": len(state["requests"]) - len(state["done"])}


NOT_AS_IT_WAS = "it is not what it was when I asked, so I changed nothing after that"  # true whether or not something was made before it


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
    made = f" Made before that: {'; '.join(x)}." if (x := madesofar.made(state)) else ""
    named = [asked.get("name") or state.get("org") or "the org I asked about", is_now.get("Name") or "an org with no name"]
    if str(is_now["Id"])[:15] != str(asked["org_id"])[:15]:
        return (f"I asked about {named[0]}, and the connector now answers for {named[1]}" + (", another org of the same name" if named[0] == named[1] else "")
                + f". I stopped, and wrote nothing there.{made} Ask for a new question about the org you mean.")
    if (is_now["NamespacePrefix"] or None) != (asked["namespace"] or None):
        return (f"I asked about {named[0]} with {'the namespace ' + asked['namespace'] if asked['namespace'] else 'no namespace'}, and it now has "
                f"{'the namespace ' + is_now['NamespacePrefix'] if is_now['NamespacePrefix'] else 'none'}. I stopped.{made or ' Nothing was written.'} Ask for a new question.")
    return None


@kept
def org_read(state: dict, rows) -> dict:
    """The one way a step's changes are let out: the org's own answer to the read this step was given (org_ask), of the org the yes named."""
    if not state.get("yes") or state.get("refused"):
        raise BuildError("Nothing was to be sent here: there is no yes, or a request was refused.")
    found = org_answer(state, rows)
    other = another_org(state, found)
    if other:
        state["stuck"] = other
        state.pop("yes", None)
        return {"tell_them": other}
    import whichorg
    someone = whichorg.another_user(state, found[0].get("User")) if whichorg.asks(state) else None
    if someone:
        return asks(state, someone)
    if "set" not in state["done"] and state["ids"].get("owner") and state.get("signed_in"):
        state["ids"]["owner"] = state["signed_in"]["Id"]  # who makes the set gets it (wholebuild.given_at_once)
    if not org_is_read(state):  # given a second time it lets nothing out for longer
        org_is_read(state, mark=True)
    return {"say": "It is the org I asked about.", "next": "chatbuild.py next"}


@kept
def resume(state: dict) -> dict:
    """A file from another chat, or left for a while: the yes in it starts nothing. What is there is read, shown, and asked about."""
    if state.get("whole") and not state.get("from_library"):
        raise BuildError("This file asks about the whole build, and nothing is sent from it. Run the dry run again: it reads what is there and asks about what is left.")
    if state.get("batch"):  # fields handed out with no answer recorded are looked for by name before any is sent again
        b = batch_of(state)
        for step in b["out"]:
            b["unclear"].setdefault(step, {"error": "no answer was recorded", "id": None})
        b["out"] = []
    if state.get("together"):  # records handed out together with no answer recorded are looked for before any is sent again
        t = together_of(state)
        for step in t["out"]:
            t["unclear"].setdefault(step, {"error": "no answer was recorded", "id": None})
        t["out"], t["step"] = [], None
    state["resume"] = [{"step": "resume:org", **apart(get(ORGANIZATION))}] + [
        {"step": f"{x['step']}/resume", "of": x["step"], **asked(x)} for x in read_back(state, one_each=True) if x["step"] in state["done"] and x.get("path")]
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
    return {**asks(state, text)}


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
    if step in (batch_now(state).get("out") or []):  # one of the fields sent together: its answer is recorded, and the stop comes when all are in
        return batch_sent(state, step, None, answer if answer is not None else error, refusal=True)
    if in_together(state, step):  # a collection call: each record by its own result, and what is not one is read first
        return together_sent(state, step, answer if answer is not None else error, refusal=True)
    wanted = None if looked_at else skill_first(state, step, error if answer is None else answer)
    if wanted:
        return wanted
    error = error or (words(answer) if answer is not None else "")
    if find(state, step)["kind"] != "read" and not is_refusal(error if answer is None else answer):
        return unclear(state, step, str(error), looked_at=True)
    if ownheader.is_it(find(state, step)):  # never what stops a build
        return ownheader.sent(state, find(state, step), error if answer is None else answer) or look_first(state, step)
    state.pop("out", None)  # it was not made: after a new yes it is handed out again
    ownheader.once_more(state, step)
    state["refused"] = {"step": step, "error": error}
    out = progress(state)
    return {**out, **asks(state, out["tell_them"])}  # a new question, so no earlier answer goes on from here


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
        names = field_names(name, state["namespace_check"]["namespace"])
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
    if step in (batch_now(state).get("out") or []):
        return batch_sent(state, step, new_id, error, doubt=True)
    if in_together(state, step):
        return together_sent(state, step, error, doubt=True)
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
        if doubt.get("same_yes") and state.get("yes"):  # it was printed and never answered: nobody is asked about that
            return {"say": f"It did go through: {title(request)} is there.", "next": "chatbuild.py next"}
        text = f"It did go through: {title(request)} is there. {left} {'step is' if left == 1 else 'steps are'} left. Shall I go on{in_org(state)}?"
    elif request.get("hand_over") and SERVER_ERROR.search(str(doubt.get("error") or "")):
        # Issue 633: a change the connector answers with a server error (a flow save: 500 "Internal error" on every create) is never sent
        # again. What it would have made is not there; the file stops here, and the person gets the work by another way
        hand = request["hand_over"]
        state["stuck"] = hand["words"]
        return {"tell_them": hand["words"], **{k: hand[k] for k in ("validate", "file") if k in hand}, "next": hand["next"]}
    elif doubt.get("same_yes") and state.get("yes") and request["step"] not in (state.get("not_there") or []):  # once: a second time is a stop
        state["not_there"] = [*(state.get("not_there") or []), request["step"]]
        return {"say": f"Not there, so it goes once more under the same yes: {title(request)}.", "next": "chatbuild.py next"}
    elif ownheader.is_it(request) and doubt.get("same_yes") and state.get("yes"):
        return ownheader.without(state, request, "your org did not make it, and did not say why")
    else:
        text = f"It did not go through: {title(request)} is not there. Shall I send it once more{in_org(state)}?"
    text = (state.pop("listing") + " " if state.get("listing") else "") + text
    return {**asks(state, text)}


SERVER_ERROR = re.compile(r"(?<!\d)5\d\d(?!\d)|internal.error|INTERNAL_ERROR", re.I)  # what a server error says (issue 633)


def there(state: dict, request: dict, found: list[dict]) -> tuple[str | None, str | None]:
    """(the Id of the record the unclear request made, or None when it made none; what is odd, when that cannot be said)."""
    rows = [r for look in found for r in look["rows"]]
    if request["kind"] == "update":
        row = rows[0] if len(rows) == 1 else None
        if row is None:
            return None, "the record could not be read"
        return (state["ids"][request["step"]], None) if as_sent(state, request, row) else (None, None)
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


# ---------------------------------------------------------------- new fields, sent together (issue 320)
SEND_TOGETHER = ("send every request below in one message, as parallel tool calls, each exactly as printed (Headless 360: dispatch with url = path, method, "
                 "queryParams = params, body, userType = builder and skillId as printed). Save each answer whole, in a file of its own, record each with "
                 "chatbuild.py sent --step <its step> --rows <its file>, in any order, then chatbuild.py next. Say the say line, and nothing else")
ONCE_MORE = 2  # a field that was sent and is not there by its name goes once more under the same yes; not there a second time is a stop


def batch_now(state: dict) -> dict:
    return state.get("batch") or {}


def batch_of(state: dict) -> dict:
    """What the fields sent together are waiting for: handed out, refused, not known, refused for the skill's Id, sent how often, the reads by name."""
    b = state.setdefault("batch", {})
    for key, empty in (("out", []), ("failed", {}), ("unclear", {}), ("skill", []), ("tries", {}), ("looks", []), ("described", False)):
        b.setdefault(key, empty)
    return b


def batched(request: dict | None) -> bool:
    return bool(request and request.get("batch") and request.get("kind") == "create")


def in_batch(state: dict, step: str) -> bool:
    b = batch_now(state)
    return step in (b.get("out") or []) or any(x["step"] == step for x in b.get("looks") or [])


def printed(state: dict, request: dict) -> dict:
    """One create as it is sent. After the connector refused the printed skill Id, the one its describe named goes in its place."""
    out = fill({k: request[k] for k in ("step", "kind", "method", "path", "params", "body", "skillId", "say") if k in request}, state["ids"])
    if batch_now(state).get("described"):
        out.pop("skillId", None)
    return out


def field_skill_words() -> str:
    return (f"the connector refused the field skill's Id, so nothing of these was written. Run its discover once, for all of them, with \"{DISCOVER['field']}\", "
            f"and describe what it finds, in order, until one names the very address they go to, {FIELD_PATH}: never the first hit because it is first (read "
            "only, and no answer is saved). Then send every request below with that skill's sor_id as its skillId, and nothing else added, under the same yes. "
            "Say nothing about it and ask nothing")


def result_errors(answer) -> str | None:
    """A metadata write's own word on its component: results[].success, whatever the status around it. A false one, with its errors."""
    _, value = opened(answer)
    rows = value if isinstance(value, list) else [value]
    bad = [r for r in rows if isinstance(r, dict) and "success" in r and r["success"] not in (True, "true")]
    if not bad:
        return None
    said = [": ".join(str(x) for x in (e.get("statusCode") or e.get("errorCode"), e.get("message")) if x) for r in bad for e in (r.get("errors") or []) if isinstance(e, dict)]
    return "; ".join(filter(None, said)) or "the org answered success: false, with no error"


def skill_refused(answer) -> bool:
    """The connector refused the skill Id itself, before Salesforce saw anything: its own sentence, or a 400 INVALID_ARGUMENT about the skill with no Id."""
    if wants_skill(answer):
        return True
    statuses, _ = opened(answer)
    text = words(answer)
    return (statuses == {400} or not statuses and re.match(r"\W*400\b", text) is not None) and "INVALID_ARGUMENT" in text \
        and re.search(r"skill|sor_id", text, re.I) is not None and not made_id(answer) and not re.search(r"sav|creat|success|appl|\d{3}.*\d{3}", text, re.I | re.S)


def field_names(name: str, namespace: str | None) -> set[str]:
    return {name} | ({name.removeprefix(namespace + "__"), f"{namespace}__{name.removeprefix(namespace + '__')}"} if namespace else set())


def batch_looks(state: dict, requests: list[dict]) -> list[dict]:
    """The fields whose answer may have worked, looked for by name: one read for each object, for all of them."""
    wanted: dict = {}
    for r in requests:
        obj, name = r["body"]["fullName"].split(".", 1)
        wanted.setdefault(obj, set()).update(field_names(name, state["namespace_check"]["namespace"]))
    return [{"step": f"fields/look:{n}", "object": obj, **apart(get(f"SELECT QualifiedApiName, DurableId FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName "
                                                                     f"= '{obj}' AND QualifiedApiName IN ({quoted(sorted(names))})", True))}
            for n, (obj, names) in enumerate(sorted(wanted.items()), 1)]


def give_batch(state: dict, name: str) -> dict:
    """Every field of the yes still to send, at once; before them, the reads that say whether one sent before went through."""
    b, group = batch_of(state), [r for r in state["requests"] if r.get("batch") == name]
    for step in b["out"]:  # handed out, and no answer recorded: never again without a read
        b["unclear"].setdefault(step, {"error": "no answer was recorded", "id": None})
    b["out"] = []
    if b["unclear"] and not b["looks"]:
        b["looks"] = batch_looks(state, [find(state, s) for s in b["unclear"]])
    waiting = [x for x in b["looks"] if "rows" not in x]
    if waiting:
        org_again(state)
        return {"reads": [{"step": x["step"], "kind": "read", "method": "GET", **asked(x)} for x in waiting], "say": "I am checking whether those went through.",
                "next": "send these reads together, save each answer whole, record each with chatbuild.py sent --step <its step> --rows <its file>, then chatbuild.py next"}
    first_skill = bool(b["skill"]) and not b["described"]
    if b["skill"]:
        for step in b["skill"] if b["described"] else []:  # the skill describe named was refused too: a refusal like any other
            b["failed"][step] = b.get("skill_said") or SKILL_SENTENCE
        b["described"], b["skill"] = True, []
    to_send = [r for r in group if r["step"] not in state["done"] and r["step"] not in b["failed"]]
    if to_send:
        at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        b["out"] = [r["step"] for r in to_send]
        for r in to_send:
            b["tries"][r["step"]] = b["tries"].get(r["step"], 0) + 1
            state.setdefault("given", {})[r["step"]] = at
        out = {"requests": [printed(state, r) for r in to_send], "say": "I am creating the field." if len(to_send) == 1 else f"I am creating {len(to_send)} fields together.",
               "next": SEND_TOGETHER}
        out = {"first": field_skill_words(), **out} if first_skill else out
        handed(state, to_send, out)
        return out
    if b["failed"]:
        return batch_stop(state, group)
    return give(state)


def batch_stop(state: dict, group: list[dict]) -> dict:
    """Once every answer is in: each field that was not created, with what was said of it, and a new question."""
    b = state["batch"]
    failed = [(find(state, s), e) for s, e in b["failed"].items()]
    made = [title(r) for r in group if r["step"] in state["done"]]
    lines = "\n".join(f"- {title(r)}: {who_said(e)}: {str(e).rstrip('. ')}." for r, e in failed)
    one = len(failed) == 1
    text = (f"{'This field was' if one else f'These {len(failed)} fields were'} not created{in_org(state)}:\n{lines}\n"
            + (f"Created: {'; '.join(madesofar.made(state))}. " if madesofar.made(state) else "Nothing was created. ") + not_made(state, b["failed"])
            + f"I deleted nothing and tried no other way. Shall I send {'it' if one else 'them'} once more{in_org(state)}?")
    state["refused"] = {"step": failed[0][0]["step"], "error": "; ".join(f"{title(r)}: {e}" for r, e in failed)}
    return {"failed": [{"field": r.get("label") or title(r), "step": r["step"], "error": str(e)} for r, e in failed], "exists": made,
            **asks(state, text)}


def batch_sent(state: dict, step: str, new_id: str | None, answer, refusal: bool = False, doubt: bool = False) -> dict:
    """One answer of the fields sent together, in whatever order they come. Nothing stops before every answer is in."""
    if not state.get("yes") or state.get("refused"):
        raise BuildError("Nothing was to be sent here: there is no yes, or a request was refused.")
    b = batch_of(state)
    look = next((x for x in b["looks"] if x["step"] == step), None)
    if look:
        return batch_looked(state, look, answer)
    request = find(state, step)
    b["out"].remove(step)
    errors = None if answer is None or doubt else result_errors(answer)
    if errors and (there_before(state, step, errors) or set(re.findall(r"\b[A-Z]+(?:_[A-Z0-9]+)*\b", errors)) & UNSURE or UNSURE_WORDS.search(errors)
                   or any(s >= 500 or s in UNSURE_STATUS for s in opened(answer)[0])):
        doubt, answer = True, words(answer)  # success false, and its error may have been applied all the same: read first
    if doubt:
        b["unclear"][step] = {"error": str(answer or "none"), "id": new_id}
    elif answer is not None and not new_id and skill_refused(answer):
        b["skill"].append(step)
        b["tries"][step] -= 1  # nothing was written: it is not a try
        b["skill_said"] = words(answer)
    elif errors:
        b["failed"][step] = errors
    elif answer is not None and is_refusal(answer):
        b["failed"][step] = answer if isinstance(answer, str) else words(answer)
    elif refusal:  # called a refusal, and the answer is not one: read first
        b["unclear"][step] = {"error": str(answer if isinstance(answer, str) else words(answer)) or "none", "id": new_id}
    else:
        got = made_id(answer) if answer is not None else None
        new_id = new_id or got
        if answer is not None and (not says_made(answer) or str(got or new_id)[:15] != str(new_id)[:15]) or not RECORD_ID.match(str(new_id or "")):
            b["unclear"][step] = {"error": (words(answer) if answer is not None else "") or f"it came back with no Id ({new_id or 'nothing'})", "id": new_id}
        else:
            state["ids"][step] = new_id
            state["done"].append(step)
    line = (request["say"] if step in state["done"] else f"{title(request)}: not created: {b['failed'][step]}." if step in b["failed"] else
            f"{title(request)}: not sent yet, the connector wants its skill's Id." if step in b["skill"] else f"{title(request)}: not known yet whether it went through.")
    return {"say": line, **({"waiting_for": list(b["out"]), "next": "record the other answers the same way, then chatbuild.py next"} if b["out"] else {"next": "chatbuild.py next"})}


def batch_looked(state: dict, look: dict, answer) -> dict:
    """A read by name came back. When all are in: a field that is there is kept, one that is not goes once more under the same yes."""
    b = state["batch"]
    if answer is None:
        raise BuildError(f"{look['step']} is a read: give what came back (--rows).")
    try:
        look["rows"] = answer_rows(answer)
    except BuildError as error:
        raise BuildError(f"I still do not know. Nothing is sent: run that read again, or say what it answered and stop. {error}") from None
    if any("rows" not in x for x in b["looks"]):
        return {"next": "record the other reads, then chatbuild.py next"}
    found: dict = {}
    for x in b["looks"]:
        for row in x["rows"]:
            found.setdefault((x["object"], str(row.get("QualifiedApiName"))), []).append(row)
    there, again = [], []
    for step, doubt in b["unclear"].items():
        request = find(state, step)
        obj, name = request["body"]["fullName"].split(".", 1)
        rows = [r for n in field_names(name, state["namespace_check"]["namespace"]) for r in found.get((obj, n), [])]
        field_id = str((rows[0].get("DurableId") or "") if len(rows) == 1 else "").rsplit(".", 1)[-1]
        if len(rows) == 1 and RECORD_ID.match(field_id):
            state["ids"][step] = field_id
            state["done"].append(step)
            there.append(title(request))
        elif rows:
            b["failed"][step] = f"{len(rows)} fields answer to its name, or its Id could not be read"
        elif b["tries"].get(step, 0) >= ONCE_MORE:
            b["failed"][step] = f"it is not there, after it was sent {b['tries'][step]} times; the last answer was: {doubt['error']}"
        else:
            again.append(title(request))
    b["unclear"], b["looks"] = {}, []
    said = " ".join(filter(None, [f"It did go through: {'; '.join(there)}." if there else "",
                                  f"Not there, so it goes once more under the same yes: {'; '.join(again)}." if again else ""]))
    return {"say": said or "Read.", "next": "chatbuild.py next"}


# ---------------------------------------------------------------- records saved together, in one collection call (issue 361)
TOGETHER_PATH = f"{API}/composite/sobjects"  # up to MOST records of any objects in one call; allOrNone false answers for each record
MOST = 200  # Salesforce's own limit for one collection call
WRITE_SIZE = 60000  # what one collection call carries, as sent
SECTIONS_SIZE = 20000  # and one of sections, whose forms the model writes letter by letter: a call that fails costs about a minute, not three (issue 671)
A_LITTLE_OVER = 1.4  # how far over that a call goes when it saves a call for a few records left (issue 712: 25 KB of sections went in two calls, 48 KB in three)
TOGETHER_NEXT = ("send it as printed, in one call (Headless 360: dispatch with url = path, method and body, the JSON itself typed in the call: the connector takes no file; no skillId is printed for it). Save the whole answer, "
                 "the list with one result for each record, and record it with chatbuild.py sent --step <its step> --rows <that file>, then chatbuild.py next. "
                 "Say the say line, and nothing else")
KEYS = {"FieldPermissions": ("Field",), "PermissionSetAssignment": ("AssigneeId",), PAGE: (N + "ExternalId__c", N + "Page_Label__c"),
        SECTION: (N + "Form_Template_Page__c", N + "Title__c", N + "Header_Title__c")}  # what tells a record of the call from another, when an answer may have worked
UNDER = {"FieldPermissions": "ParentId", "PermissionSetAssignment": "PermissionSetId", PAGE: N + "Form_Template__c", SECTION: N + "Form_Template_Page__c"}


def together_of(state: dict) -> dict:
    """What the records saved together are waiting for: handed out (and as which call), refused, not known, sent how often, the reads that look."""
    t = state.setdefault("together", {})
    for key, empty in (("out", []), ("step", None), ("failed", {}), ("unclear", {}), ("tries", {}), ("looks", []), ("calls", 0)):
        t.setdefault(key, empty)
    return t


def together_group(state: dict, request: dict) -> list[dict]:
    """The records that go in the same call as this one: of its level, of its kind, not sent yet, not refused, their Ids known."""
    failed = (state.get("together") or {}).get("failed") or {}
    return [r for r in state["requests"] if r.get("together") == request.get("together") and r["kind"] == request["kind"] and r["step"] not in state["done"]
            and r["step"] not in failed and all(w in state["ids"] for w in r["waits_for"])]


def together_now(state: dict, request: dict | None) -> bool:
    """Whether `next` gives a collection call: two records or more of one level to save, or an earlier call still to settle."""
    if not request or not request.get("together") or request["kind"] not in ("create", "update"):
        return False
    t = state.get("together") or {}
    return bool(t.get("out") or t.get("unclear") or t.get("looks") or request["step"] in (t.get("failed") or {}) or len(together_group(state, request)) > 1)


def in_together(state: dict, step: str) -> bool:
    t = state.get("together") or {}
    return bool(step) and (step == t.get("step") or any(x["step"] == step for x in t.get("looks") or []))


def chunked(group: list[dict], size) -> list[dict]:
    """The first call's records: at most MOST, and about `size` of them by what they carry (one record always goes), shared out evenly over as few
    calls as `size` allows, so no call goes for the little that is left."""
    out, carried, whole = [], 0, sum(len(json.dumps(r.get("body") or {})) for r in group)
    size = max(size, whole / max(1, math.ceil(whole / (size * A_LITTLE_OVER))))
    for r in group[:MOST]:
        carried += len(json.dumps(r.get("body") or {}))
        if out and carried > size:
            break
        out.append(r)
    return out


def target_id(state: dict, request: dict) -> str:
    """The Id of the record an update changes, as its own path names it (a place put back is an update of its own of that record)."""
    return fill(request["path"], state["ids"]).rsplit("/", 1)[-1]


def as_record(state: dict, request: dict) -> dict:
    """One record of a collection call: its object, its Id when it is an update, and the very body a call of its own would send."""
    return {"attributes": {"type": request["object"]}, **({"Id": target_id(state, request)} if request["kind"] == "update" else {}),
            **fill(request.get("body") or {}, state["ids"])}


def give_together(state: dict, request: dict) -> dict:
    """Every record of the level still to save, of one kind, in one collection call; before it, the reads that say whether one sent before went through."""
    t = together_of(state)
    for step in t["out"]:  # handed out, and no answer recorded: never again without a read
        t["unclear"].setdefault(step, {"error": "no answer was recorded", "id": None})
    t["out"], t["step"] = [], None
    if t["unclear"] and not t["looks"]:
        try:
            t["looks"] = together_looks(state, [find(state, s) for s in t["unclear"]])
        except (KeyError, TypeError, ValueError, AttributeError):
            t["looks"] = []
        if not t["looks"]:
            names = "; ".join(title(find(state, s)) for s in t["unclear"])
            ask_now(state, "")
            state["question"]["answered"] = True
            state["refused"] = {"step": next(iter(t["unclear"])), "error": "not known whether it went through"}
            state["stuck"] = (f"I do not know whether these went through, and I have no way to read them from here: {names}. I stopped. Nothing more is sent from "
                              "this file: look at it in your org, and ask for a new one.")
            return {"tell_them": state["stuck"]}
    waiting = [x for x in t["looks"] if "rows" not in x]
    if waiting:
        org_again(state)
        return {"reads": [{"step": x["step"], "kind": "read", "method": "GET", **asked(x)} for x in waiting], "say": "I am checking whether those went through.",
                "next": "send these reads together, save each answer whole, record each with chatbuild.py sent --step <its step> --rows <its file>, then chatbuild.py next"}
    if t["failed"]:
        return together_stop(state, request["together"])
    group = together_group(state, request)
    if len(group) == 1:
        return {}  # one record goes by itself, as any other
    to_send = chunked(group, SECTIONS_SIZE if request.get("object") == SECTION else WRITE_SIZE)
    at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    t["calls"] += 1
    t["out"], t["step"] = [r["step"] for r in to_send], f"{request['together']}/{request['kind']}:{t['calls']}"
    for r in to_send:
        t["tries"][r["step"]] = t["tries"].get(r["step"], 0) + 1
        state.setdefault("given", {})[r["step"]] = at
    saying = "saving" if request["kind"] == "update" else "creating"
    out = {"step": t["step"], "kind": "together", "method": "PATCH" if request["kind"] == "update" else "POST", "path": TOGETHER_PATH,
            "body": {"allOrNone": False, "records": [as_record(state, r) for r in to_send]},
            "say": f"I am {saying} {len(to_send)} records together: {'; '.join(title(r) for r in to_send)}.", "records": len(to_send), "next": TOGETHER_NEXT}
    handed(state, to_send, out)
    return out


def together_looks(state: dict, requests: list[dict]) -> list[dict]:
    """The records whose answer may have worked, looked for: an update by its Id, a create by what tells it apart, under its parent; one read for
    each object and kind."""
    out, by = [], {}
    for r in requests:
        by.setdefault((r["object"], r["kind"]), []).append(r)
    for (obj, kind), rs in sorted(by.items()):
        bodies = [fill(r.get("body") or {}, state["ids"]) for r in rs]
        if kind == "update":
            fields = list(dict.fromkeys(k for b in bodies for k in b))
            soql = f"SELECT Id, {', '.join(fields)} FROM {obj} WHERE Id IN ({quoted(sorted(target_id(state, r) for r in rs))})"
            by_what = "Id"
        else:
            keys = [k for k in KEYS[obj] if any(k in b for b in bodies)]
            parents = sorted({str(b[UNDER[obj]]) for b in bodies})
            if not keys or any("{{id:" in p for p in parents):
                raise ValueError("nothing tells them apart")
            soql = f"SELECT Id, {', '.join(dict.fromkeys([UNDER[obj], *keys]))} FROM {obj} WHERE {UNDER[obj]} IN ({quoted(parents)})"
            if obj in (PAGE, SECTION):  # what was there before is not what this call made
                first = min(datetime.datetime.fromisoformat(state.get("given", {}).get(r["step"]) or now().isoformat()) for r in rs) - EARLIER
                soql += f" AND CreatedDate >= {first.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}"
            by_what = "name"
        out.append({"step": f"together/look:{len(out) + 1}", "object": obj, "kind": kind, "of": [r["step"] for r in rs], "by": by_what, **apart(get(soql))})
    return out


def together_sent(state: dict, step: str, answer, refusal: bool = False, doubt: bool = False) -> dict:
    """The answer of one collection call: each record by its own result, in the order sent. A record the org refused is said with its own error;
    one whose answer may have worked is read first. Never all of them counted as saved on the call's status alone."""
    if not state.get("yes") or state.get("refused"):
        raise BuildError("Nothing was to be sent here: there is no yes, or a request was refused.")
    t = together_of(state)
    look = next((x for x in t["looks"] if x["step"] == step), None)
    if look:
        return together_looked(state, look, answer)
    if step != t["step"] or not t["out"]:
        raise BuildError(f"{step} is not the call that was given: chatbuild.py next.")
    members = [find(state, s) for s in t["out"]]
    t["out"], t["step"] = [], None
    statuses, value = opened(answer) if answer is not None else (set(), None)
    results = value if isinstance(value, list) and len(value) == len(members) and all(isinstance(x, dict) and "success" in x for x in value) else None
    if answer is not None and not doubt and results is None and wants_skill(answer) and not t.get("skill_asked"):
        t["skill_asked"] = True
        for r in members:
            t["tries"][r["step"]] -= 1  # nothing was written: it is not a try
        return {"nothing_was_written": True, "next": skill_words({**members[0], "path": TOGETHER_PATH}) + "then chatbuild.py next, which gives the same call again: send "
                "it with that skillId and nothing else added. Say nothing about it and ask nothing"}
    unsure = doubt or answer is None or any(s >= 500 or s in UNSURE_STATUS for s in statuses)
    for n, r in enumerate(members):
        result = results[n] if results is not None and not unsure else None
        if result is None:
            whole = "" if answer is None else answer if isinstance(answer, str) else words(answer)
            if not unsure and answer is not None and is_refusal(answer):
                t["failed"][r["step"]] = whole or "the org refused the call"
            else:
                t["unclear"][r["step"]] = {"error": whole or "nothing that says what was saved", "id": None}
            continue
        got = str(result.get("id") or "")
        if result.get("success") in (True, "true"):
            if r["kind"] == "create" and not RECORD_ID.match(got) or r["kind"] == "update" and got and got[:15] != target_id(state, r)[:15]:
                t["unclear"][r["step"]] = {"error": f"it came back with no Id of its own ({got or 'nothing'})", "id": None}
                continue
            if r["kind"] == "create":
                state["ids"][r["step"]] = got
            state["done"].append(r["step"])
            continue
        said = "; ".join(": ".join(str(x) for x in (e.get("statusCode") or e.get("errorCode"), e.get("message")) if x)
                         for e in result.get("errors") or [] if isinstance(e, dict)) or "the org answered success: false, with no error"
        if there_before(state, r["step"], said) or set(re.findall(r"\b[A-Z]+(?:_[A-Z0-9]+)*\b", said)) & UNSURE or UNSURE_WORDS.search(said):
            t["unclear"][r["step"]] = {"error": said, "id": None}
        else:
            t["failed"][r["step"]] = said
    lines = [r["say"] if r["step"] in state["done"] else f"{title(r)}: not saved: {t['failed'][r['step']]}." if r["step"] in t["failed"]
             else f"{title(r)}: not known yet whether it went through." for r in members]
    if t["failed"] and not t["unclear"]:  # every answer is in: the stop comes now, each record named
        return {"say": " ".join(lines), **together_stop(state, members[0]["together"])}
    return {"say": " ".join(lines), "saved": sum(r["step"] in state["done"] for r in members), "of": len(members),
            "left": len(state["requests"]) - len(state["done"]), "next": "chatbuild.py next"}


def together_looked(state: dict, look: dict, answer) -> dict:
    """A read that looks came back. When all are in: a record that is there is kept, one that is not goes once more under the same yes."""
    t = state["together"]
    if answer is None:
        raise BuildError(f"{look['step']} is a read: give what came back (--rows).")
    try:
        look["rows"] = answer_rows(answer)
    except BuildError as error:
        raise BuildError(f"I still do not know. Nothing is sent: run that read again, or say what it answered and stop. {error}") from None
    if any("rows" not in x for x in t["looks"]):
        return {"next": "record the other reads, then chatbuild.py next"}
    there, again = [], []
    for x in t["looks"]:
        known = {str(v)[:15] for k, v in state["ids"].items() if k not in x["of"]}
        for step in x["of"]:
            request, doubt = find(state, step), t["unclear"].get(step) or {}
            body = fill(request.get("body") or {}, state["ids"])
            if x["kind"] == "update":
                rows = [r for r in x["rows"] if str(r.get("Id"))[:15] == target_id(state, request)[:15]]
                is_there = len(rows) == 1 and all(same_field(request.get("object"), k, v, rows[0].get(k)) for k, v in body.items())
                found = target_id(state, request) if is_there else None
            else:
                keys = [k for k in KEYS[request["object"]] if k in body]
                rows = [r for r in x["rows"] if str(r.get("Id"))[:15] not in known and all(same_field(request.get("object"), k, body[k], r.get(k)) for k in [UNDER[request["object"]], *keys])]
                found = str(rows[0]["Id"]) if len(rows) == 1 else None
                if len(rows) > 1:
                    t["failed"][step] = f"{len(rows)} records answer to it, so I cannot say which one it is"
                    continue
            if found:
                if x["kind"] == "create":
                    state["ids"][step] = found
                state["done"].append(step)
                known.add(found[:15])
                there.append(title(request))
            elif t["tries"].get(step, 0) >= ONCE_MORE:
                t["failed"][step] = f"it is not there, after it was sent {t['tries'][step]} times; the last answer was: {doubt.get('error') or 'none'}"
            else:
                again.append(title(request))
    t["unclear"], t["looks"] = {}, []
    said = " ".join(filter(None, [f"It did go through: {'; '.join(there)}." if there else "",
                                  f"Not there, so it goes once more under the same yes: {'; '.join(again)}." if again else ""]))
    return {"say": said or "Read.", "next": "chatbuild.py next"}


def together_stop(state: dict, name: str) -> dict:
    """Once a call's answers are in: each record that was not saved, with what the org said of it, and a new question. Nothing more is sent before it."""
    t = state["together"]
    failed = [(find(state, s), e) for s, e in t["failed"].items()]
    made = [title(r) for r in state["requests"] if r.get("together") == name and r["step"] in state["done"]]
    one = len(failed) == 1
    lines = "\n".join(f"- {title(r)}: {who_said(e)}: {str(e).rstrip('. ')}." for r, e in failed)
    text = (f"{'This record was' if one else f'These {len(failed)} records were'} not saved{in_org(state)}:\n{lines}\n"
            + (f"Saved: {'; '.join(made)}. " if made else "Nothing of these was saved. ") + "".join(f"{madesofar.said(state)} " for _ in [0] if set(madesofar.made(state)) - set(made)) + not_made(state, t["failed"])
            + f"I deleted nothing and tried no other way. Shall I send {'it' if one else 'them'} once more{in_org(state)}?")
    state["refused"] = {"step": failed[0][0]["step"], "error": "; ".join(f"{title(r)}: {e}" for r, e in failed)}
    return {"failed": [{"record": title(r), "step": r["step"], "error": str(e)} for r, e in failed], "exists": made, **asks(state, text)}


def stored_names(state: dict, request: dict, found: list[dict]) -> tuple[list[str], list[tuple[str, str]]]:
    """(the fields the read did not find by their Id, [(the name sent, the name the org stored)] where they differ). The stored name is
    the org's own answer for that Id, never the one sent."""
    lost, renamed = [], []
    for step, full in request["names_of"].items():
        field_id = str(state["ids"].get(step) or "")
        row = next((r for r in found if field_id and str(r.get("Id") or "")[:15] == field_id[:15] and r.get("DeveloperName")), None)
        if row is None:
            lost.append(title(find(state, step)))
            continue
        obj = full.split(".", 1)[0]
        kept_as = f"{obj}.{row['NamespacePrefix'] + '__' if row.get('NamespacePrefix') else ''}{row['DeveloperName']}__c"
        state["ids"][f"{step}/name"] = kept_as
        if kept_as != full:
            state.setdefault("named_by_the_org", {})[full] = kept_as
            renamed.append((full, kept_as))
    return lost, renamed


def in_org(state: dict) -> str:
    """Every question names its org, the ones after a stop too."""
    org = state.get("org") or state["namespace_check"].get("name")
    return f" in {org}" if org else ""


def title(request: dict) -> str:
    """The record in the person's words: its line without what happened to it."""
    return re.sub(r": (?:filled in|created|added|updated|done|compared with the design|counted|read again|read whole again|saved as a draft|turned on|found in the org|read)\.$", "", request.get("what") or request["say"]).rstrip(".")


def not_made(state: dict, named) -> str:
    """What a stop leaves undone beside those it names one by one."""
    left = madesofar.left(state, named)
    return f"Not made either: {'; '.join(left)}. " if left else ""


def progress(state: dict) -> dict:
    """What exists and what is missing, in the words the person sees, after a refusal."""
    done, missing, stopped = madesofar.made(state), madesofar.left(state), state["refused"]
    who = "" if str(stopped["error"]).startswith("A read ") else who_said(stopped["error"]) + ": "
    return {"stopped": stopped, "exists": done, "missing": missing,
            "tell_them": f"I stopped at: {title(find(state, stopped['step']))}. {who}{str(stopped['error']).rstrip('. ')}. {madesofar.said(state)} "
                         + f"Still missing: {'; '.join(missing)}. I deleted nothing and tried no other way. Shall I go on from here{in_org(state)}?"}


# ---------------------------------------------------------------- the read back
def read_back(state: dict, one_each: bool = False) -> list[dict]:
    """One read by Id for every record sent. New fields too, one each, read together: a Tooling query that selects Metadata or FullName answers
    for one record at most (an error otherwise), so their definitions cannot be folded into one query. Their stored names are (stored_names).
    Records saved together (issue 361), access and assignments, are read in one query for each kind, by their Ids (`of` names them), unless
    one_each (what a resume reads, record by record)."""
    out, together = [], {}
    for r in state["requests"]:
        if r["kind"] not in ("create", "update", "replace") or r["step"] not in state["ids"]:
            continue
        if not one_each and r.get("together") and r.get("object") and not r.get("read_back") and r["object"] not in PACKAGE:
            together.setdefault((r["together"], r["object"]), []).append(r)
            continue
        if not (r.get("read_back") or r.get("object")):
            out.append({"step": r["step"], "method": "GET", "path": None, "no_read": "this kind has no read back, so the check cannot pass"})
            continue
        path = fill(r["read_back"], state["ids"]) if r.get("read_back") else \
            f"{API}/sobjects/{r['object']}/{state['ids'][r['step']]}?fields=" + ",".join(r["body"])
        out.append({"step": r["step"], "method": "GET", **apart(path)})
    for (name, obj), rs in together.items():
        fields = list(dict.fromkeys(k for r in rs for k in r["body"]))
        for n in range(0, len(rs), CHUNK):
            part = rs[n:n + CHUNK]
            soql = f"SELECT Id, {', '.join(fields)} FROM {obj} WHERE Id IN ({quoted([state['ids'][r['step']] for r in part])})"
            out.append({"step": f"{name}/read" + (f":{n // CHUNK + 1}" if len(rs) > CHUNK else ""), "method": "GET", "of": [r["step"] for r in part], **apart(get(soql))})
    template = state["ids"].get("template")
    if template:
        out += [{"step": "count:pages", "method": "GET", **apart(get(f"SELECT COUNT() FROM {PAGE} WHERE {N}Form_Template__c = '{template}'"))},
                {"step": "count:sections", "method": "GET",
                 **apart(get(f"SELECT COUNT() FROM {SECTION} WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '{template}'"))}]
    return out


def equal(a, b) -> bool:
    """One value against another: a yes or no only against a yes or no (to Python, true is 1 and false is 0), and 1 is 1.0. The org keeps
    a form's JSON as the text it was given, and Form Builder writes a yes or no as one, so no field has 1 for a true (read in the package)."""
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def same(a, b) -> bool:
    """Equal as Salesforce keeps it: an empty value is null, an unticked box may be null, and a form's JSON is compared as JSON."""
    if isinstance(a, str) and not a.strip():
        a = None
    if isinstance(b, str) and not b.strip():
        b = None
    if equal(a, b) and not isinstance(a, (dict, list)) or ((a is None or a is False) and (b is None or b is False)):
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
# What Salesforce takes out of a style in a saved rich text field: the one list, each with its proof. A property gets here by a read
# back of one that was sent, never by a guess. It is taken out before a record is sent, so the comparison lets nothing through for it.
# line-height: sent as "font-size: 16px; line-height: 1.5" in Details__c and Confirmation_Page_Message__c, stored as "font-size: 16px;"
#   (chat run of 2026-12-01). None of the 2,043 styles in that org's 1,101 rich text values has one; font-size, margin, margin-bottom and
#   color are in them, and stay. A section's own JSON is a long text: it keeps line-height, and nothing is taken out of it.
STRIPPED = ("line-height",)
A_TAG = re.compile(r"<[A-Za-z][^<>]*>")
A_STYLE = re.compile(r"""\sstyle\s*=\s*("|')(.*?)\1""", re.I | re.S)
A_DECLARATION = re.compile(r"""(?:&quot;.*?&quot;|&#39;.*?&#39;|&[#\w]+;|\([^)]*\)|"[^"]*"|'[^']*'|[^;])+""")
VOID = ("area", "base", "br", "col", "hr", "img", "input", "link", "meta", "source", "wbr")
ENTITY_AT = re.compile(r"&(?!#[0-9]+;|#[xX][0-9a-fA-F]+;|[A-Za-z][A-Za-z0-9]*;)")
A_MERGE = re.compile(r"\{\{\{?[^{}]*\}?\}\}|\{![^{}]*\}|\{[^{}\s]+\}")


def declared(style: str) -> list[tuple[str, str]]:
    """A style's declarations, in their order: (property, what it says)."""
    parts = [d.partition(":") for d in A_DECLARATION.findall(style) if d.strip()]
    return [(name.strip(), value.strip()) for name, _, value in parts]


def storable_record(obj: str, record: dict) -> dict:
    return {k: storable(obj, k, v) for k, v in record.items()}


def storable(obj: str | None, key: str, value):
    """A form's rich text as Salesforce keeps it: without the properties of STRIPPED, and every style in the one spelling it stores ("a: b; c: d;",
    all 2,043 of them), so what comes back is what was sent and the comparison stays exact. Everything that is not a style is left as it is
    written, and so is an email's own HTML, which Salesforce keeps."""
    if not isinstance(value, str) or obj not in PACKAGE or key.removeprefix(N) not in RICH.get(obj, ()):
        return value

    def style(found):
        if not declared(found[2]) or not all(name and value for name, value in declared(found[2])):
            return found[0]  # not one this can read: it goes as it is, and the comparison says what came of it
        left = [(name, value) for name, value in declared(found[2]) if name.lower() not in STRIPPED]
        return f" style={found[1]}{' '.join(f'{name}: {value};' for name, value in left)}{found[1]}" if left else ""

    return A_TAG.sub(lambda tag: A_STYLE.sub(style, tag[0]), value)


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
    """One field of a record, as Salesforce keeps it: its rich text by what it says, a section's form as the package holds it, everything else exactly."""
    return same(a, b) or key.removeprefix(N) in RICH.get(obj, ()) and same_html(a, b) or \
        key == N + "FormConfigJSON__c" and same_json(whole_form(a), whole_form(b)) and isinstance(whole_form(a), dict)


def whole_form(value):
    """A section's FormConfigJSON__c with its own form opened and every value left out of it said, so the full design is compared whatever
    shape either side is stored in; any other value as it is."""
    found = shortform.opened(value)
    return value if found is None else found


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
    return equal(a, b)


def check(state: dict, rows: dict) -> dict:
    """What came back against what was sent, field by field. It passes only when every record was sent, read back and equal."""
    unsent = [r["step"] for r in state["requests"] if r["step"] not in state["done"] and not {"compares", "lists"} & set(r)]
    differ, (unread, stored) = [], __import__("wholebuild").names_read(state, rows) if state.get("names_of") else ([], [])
    for item in read_back(state):
        step = item["step"]
        if step.startswith("count:"):
            statuses, got = opened(rows.get(step))
            total = got.get("totalSize") if isinstance(got, dict) else got
            total = total if worked(statuses) and str(total).isdigit() else None
            kind, what = (PAGE, "page") if step == "count:pages" else (SECTION, "section")
            planned = sum(r.get("object") == kind for r in state["requests"]) + sum(x["what"] == what for x in [*(state.get("stay") or []), *(state.get("as_is") or [])])
            if total is None:
                unread.append(step)
            elif int(total) != planned:
                differ.append({"where": f"how many {what}s the form has", "sent": planned, "in_the_org": total})
            continue
        if "of" in item:  # records saved together: one query for all of them, each matched by its Id
            try:
                found = {str(r.get("Id"))[:15]: r for r in answer_rows(rows.get(step))}
            except BuildError:
                found = {}
            for member in item["of"]:
                request, row = find(state, member), found.get(state["ids"][member][:15])
                if row is None:
                    unread.append(member)
                    continue
                differ += [{"where": f"{title(request)}, {key.removeprefix(N)}", "sent": value, "in_the_org": row.get(key)}
                           for key, value in fill(request["body"], state["ids"]).items() if not same_field(request.get("object"), key, value, row.get(key))]
            continue
        request = find(state, step)
        try:
            found = answer_rows(rows.get(step))
        except BuildError:
            found = []
        if len(found) != 1:
            unread += [step] if step not in unread else []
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
                said = FLOW_WORDS.get(key) if request.get("object") in ("Flow", "FlowDefinition") else None
                differ.append({"where": f"{title(request)}, {said or key.removeprefix(N)}", "sent": value, "in_the_org": got})
        if "metadata_sent" in request:  # a flow: its whole definition as the org keeps it, against the file it came from
            differ += [{"where": f"{title(request)}, {p}", "sent": v["before"], "in_the_org": v["after"]}
                       for p, v in kept_as_sent(request["metadata_sent"], found[0].get("Metadata") or {}).items()]
        if step == "set":
            state["set_row"] = found[0]
    state["checked"] = passed = not (unsent or differ or unread)  # a step under the same yes goes on only after a check that passed (wholebuild.past)
    if state.get("seal"):
        sealed(state)
    fields = [{"field": r.get("label") or title(r), "name": state["ids"].get(f"{r['step']}/name"),
               "problems": (["not created" + (f": {failed[r['step']]}" if r["step"] in failed else "")] if r["step"] in unsent else
                            ["not read back"] if r["step"] in unread else []) + [f"{d['where'].removeprefix(title(r) + ', ')}: sent {shown(d['sent'])}, stored {shown(d['in_the_org'])}"
                                                                                for d in differ if d["where"].startswith(title(r) + ",")]}
              for r in state["requests"] if r.get("batch") and r["kind"] == "create" for failed in [(state.get("batch") or {}).get("failed") or {}]]
    return {"passed": passed, "not_sent": unsent, "not_read_back": unread, "differences": differ, **({"fields": fields} if fields else {}),
            **({"stored_as": stored} if stored else {}),
            **({"say_too": who} if (who := __import__("whichorg").told(state)) else {}), "next": "Every record reads back as it was sent." if passed else
                    "Do not say it is built. Say each difference plainly; a change that puts one right is asked for again."}


# ---------------------------------------------------------------- a build is compared as it goes
def compares(state: dict) -> bool:
    return any("compares" in r or "compares_all" in r for r in state.get("requests") or [])


def of_form(state: dict) -> bool:
    """Whether this file is a form's build: one that is compared as it goes, or one built from the library."""
    return compares(state) or bool(state.get("from_library"))


def compared(state: dict, request: dict, rows) -> dict:
    """One record's answer against what was sent, or one list's against the records of the plan. An answer that is not whole is asked for
    again and changes nothing; one the org refused is a stop like any other."""
    step = request["step"]
    statuses, inside = opened(rows)
    if not worked(statuses) or any(isinstance(r, dict) and r.get("errorCode") for r in (inside if isinstance(inside, list) else [inside])):
        return refused(state, step, words(rows), rows)
    again = "Nothing is compared yet: run the same read again and save its answer whole, as it came back, then chatbuild.py sent with it."
    try:
        found = answer_rows(rows)
    except BuildError as error:
        raise BuildError(f"{error} {again}") from None
    if "lists" in request:
        listed(state, request, found, again)
        if "compares_all" in request:
            levelled(state, request, found, again)
    elif "compares_all" in request:
        levelled(state, request, found, again)
    elif "through" in request:
        stop = brought(state, request, found, again)
        if stop:
            return stop
    else:
        one(state, request, found, again)
    state["done"].append(step)
    if step == "every:section":
        second_look(state)
    stop = level_settled(state, request)
    if stop:
        return stop
    if "compares_all" in request:
        bad = [s for s in request["compares_all"] if (state["compared"].get(s) or {}).get("differences")]
        return {"say": title(request) + (f": {len(bad)} not as sent." if bad else f": {len(request['compares_all'])} the same as the design." if request["compares_all"] else ": done."),
                "left": len(state["requests"]) - len(state["done"])}
    bad = (state["compared"].get(request.get("compares")) or {}).get("differences")
    return {"say": title(request) + (": something in it is not as it was sent, and I read it once more at the end." if bad and not request.get("again") else
                                     ": something in it is not as it was sent." if bad else ": done." if "lists" in request else ": the same as the design."),
            "left": len(state["requests"]) - len(state["done"])}


def levelled(state: dict, request: dict, found: list[dict], again: str) -> None:
    """A level's answer (issue 361): every record it compares, by its Id, against what was sent, as strictly as one record's own read (one): its Id,
    its SystemModstamp and every field sent must be in the answer. A record that is not there is a difference. When it counts, every record of
    the level the design does not have (the package's own page or section, left over) and every one missing is named too."""
    obj, kind = request["level"], LEVELS[request["level"]]
    if not all(RECORD_ID.match(str(r.get("Id"))) and stamp_of(r) for r in found):
        raise BuildError(f"That is not the org's whole answer: every row has an Id and a SystemModstamp. {again}")
    if not found and request["compares_all"] or len({str(r["Id"])[:15] for r in found}) != len(found):
        raise BuildError(f"That is not the org's whole answer: {'no rows came back for the records just written' if not found else 'a record is in it twice'}. {again}")
    rows = {str(r["Id"])[:15]: r for r in found}
    for step in request["compares_all"]:
        sent_as, record = find(state, step), state["ids"][step][:15]
        row = rows.get(record)
        if row is not None and [k for k in sent_as["body"] if k not in row]:
            lacking = [k for k in sent_as["body"] if k not in row]
            raise BuildError(f"That is not the org's whole answer: {', '.join(lacking)} {'is' if len(lacking) == 1 else 'are'} not in it. {again}")
    for step in request["compares_all"]:
        sent_as, row = find(state, step), rows.get(state["ids"][step][:15])
        state.setdefault("compared", {})[step] = {"stamp": stamp_of(row), "differences": differences(state, sent_as, row)} if row is not None else \
            {"stamp": "", "differences": [{"where": title(sent_as), "sent": "a record", "in_the_org": None, "plain": f"{title(sent_as)}: it is not in the org."}]}
    if request.get("counts"):
        planned = {state["ids"][r["step"]][:15]: r for r in state["requests"] if r.get("object") == obj and r["kind"] != "read" and not r.get("fix") and r["step"] in state["ids"]}
        stay = {str(x.get("id"))[:15] for x in [*(state.get("stay") or []), *(state.get("as_is") or [])] if x["what"] == kind}
        lines = [f"The form has a {kind} the design does not have: {r.get(N + 'Page_Label__c') or r.get(N + 'Title__c') or r.get(N + 'Header_Title__c') or 'untitled'} "
                 f"({r['Id']})." for k, r in rows.items() if k not in planned and k not in stay]
        lines += [f"{title(r)}: it is not in the org." for k, r in planned.items() if k not in rows and r["step"] not in request["compares_all"]]
        many = len(planned) + len(stay)
        if len(rows) != many:
            lines.append(f"The form has {len(rows)} {kind}{'s' if len(rows) != 1 else ''} in the org, and the design has {many}.")
        state.setdefault("counted", {})[request["step"]] = lines


def level_settled(state: dict, request: dict) -> dict | None:
    """Once every read of a level is in, before the next level is written: a record only out of its place (the package moves what it adds) is put
    back by one update of its place, and the whole level is read and counted again. Anything else not as designed, or a place still wrong after
    that, is a stop, each thing named, and the next level waits for a new yes. A read made at the end (again) only records."""
    if request.get("again") or "lists" in request or "compares" not in request and "compares_all" not in request:
        return None
    if "compares" in request:  # the form itself, the first level: its own read
        if request["compares"] != "template" or not state["compared"]["template"]["differences"]:
            return None
        lines = [d.get("plain") or d["where"] for d in state["compared"]["template"]["differences"]]
        return level_stop(state, request, "form itself", lines)
    group = request.get("group") or request["step"]
    reads = [r for r in state["requests"] if "compares_all" in r and (r.get("group") or r["step"]) == group]
    if any(r["step"] not in state["done"] for r in reads):
        return None
    obj, kind = request["level"], LEVELS[request["level"]]
    steps = [s for r in reads for s in r["compares_all"]]
    found = [d for s in steps for d in (state["compared"].get(s) or {}).get("differences") or []]
    counted = [x for r in reads for x in (state.get("counted") or {}).get(r["step"]) or []]
    if not found and not counted:
        return None
    moved = [s for s in steps if (state["compared"].get(s) or {}).get("differences") and all(d.get("key") == PLACE for d in state["compared"][s]["differences"])]
    if not counted and all(d.get("key") == PLACE for d in found) and kind not in state.get("placed", []):
        state.setdefault("placed", []).append(kind)
        fixes = [{**write(f"{s}/place", obj, {PLACE: fill(find(state, s)["body"], state["ids"])[PLACE]}, f"{title(find(state, s))}: put back in its place.", s),
                  "together": f"{kind}s/places", "fix": True} for s in moved]
        level = [r for r in state["requests"] if r.get("object") == obj and r["kind"] != "read" and not r.get("fix")]
        again = level_reads(obj, level, f"level:{kind}:placed")
        at = max(state["requests"].index(r) for r in reads) + 1
        state["requests"][at:at] = fixes + again
        return None
    return level_stop(state, request, f"{kind}s", [d.get("plain") or d["where"] for d in found] + counted)


def level_stop(state: dict, request: dict, what: str, lines: list[str]) -> dict:
    """A level not as designed: each thing named, and nothing more written before a new yes."""
    org = in_org(state)
    text = (f"I compared the {what} with the design{org} before writing anything more, and {len(lines)} thing{'s are' if len(lines) != 1 else ' is'} not as designed:\n"
            + "\n".join(f"- {x}" for x in lines) + f"\nI deleted nothing and wrote nothing more. Shall I go on{org}?")
    state["refused"] = {"step": request["step"], "error": "; ".join(lines)}
    return {"differences": lines, **asks(state, text)}


def stamp_of(row) -> str:
    got = str((row or {}).get("SystemModstamp") or "") if isinstance(row, dict) else ""
    return got if re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", got) else ""


def brought(state: dict, request: dict, found: list[dict], again: str) -> dict | None:
    """The new form's own read, taken through its first page: the page's Id, the Pre-fill Template's, and the form compared. An org whose Flow Tool Kit makes no page
    gives no row: the page is created instead, and the form is read by itself."""
    say = request["say"].removesuffix(": compared with the design.")
    if not found and find_update(state, request["brings"]):
        as_create(state, request["brings"])
        for k in ("soql", "params", "path", "through", "brings"):
            request.pop(k, None)
        request.update(compare(find(state, request["compares"]), say))
        return {"say": f"{say}: saved.", "left": len(state["requests"]) - len(state["done"])}
    if len(found) != 1:
        return refused(state, request["step"], f"{len(found)} pages are there where one was expected")
    page, row = found[0], found[0].get(request["through"])
    if not RECORD_ID.match(str(page.get("Id"))) or not isinstance(row, dict):
        raise BuildError(f"That is not the org's whole answer: the page's Id or the form's own values are not in it. {again}")
    one(state, request, [row], again)
    state["ids"][request["brings"]] = page["Id"]
    if row.get(N + "Prefill_Template__c"):
        state["ids"]["prefill"] = row[N + "Prefill_Template__c"]
    return None


def one(state: dict, request: dict, found: list[dict], again: str) -> None:
    step = request["compares"]
    sent_as = find(state, step)
    if len(found) != 1:
        raise BuildError(f"{len(found)} records came back where one was asked for. {again}")
    row = found[0]
    lacking = [k for k in sent_as["body"] if k not in row]
    if str(row.get("Id"))[:15] != state["ids"][step][:15] or not stamp_of(row) or lacking:
        what = "its Id is not that record's" if str(row.get("Id"))[:15] != state["ids"][step][:15] else \
            "it has no SystemModstamp" if not stamp_of(row) else f"{', '.join(lacking)} {'is' if len(lacking) == 1 else 'are'} not in it"
        raise BuildError(f"That is not the org's whole answer: {what}. {again}")
    state.setdefault("compared", {})[step] = {"stamp": stamp_of(row), "differences": differences(state, sent_as, row)}


def differences(state: dict, request: dict, row: dict) -> list[dict]:
    return [{"where": f"{title(request)}, {key.removeprefix(N)}", "key": key, "sent": value, "in_the_org": row.get(key), "plain": plainly(request, key, value, row.get(key)),
             **({"below": json_below(value, row.get(key))} if key.endswith("JSON__c") else {})}
            for key, value in fill(request["body"], state["ids"]).items() if not same_field(request.get("object"), key, value, row.get(key))]


def named_plainly(key: str) -> str:
    """A field's or a setting's name in words, with no prefix and no underscore."""
    bare = re.sub(r"__c$", "", key.removeprefix("*__").removeprefix(N))
    return {"FormConfigJSON": "questions and settings", "Details": "text", "Conditional_Logic": "rule for when it shows",
            "Enable_Delete_Action": "Remove button on each row", "Enable_New_Action": "button for one more row"}.get(
        bare, re.sub(r"(?<=[a-z])(?=[A-Z])", " ", bare).replace("_", " ").strip().lower())


def opened_json(value):
    """A JSON text opened, whatever JSON text is in it left as it is."""
    if isinstance(value, str) and value[:1] in ("{", "["):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


NOTHING = object()


def json_changes(a, b, at: tuple = ()) -> list[tuple]:
    """Every place two forms' JSON differ, JSON inside it as text included: (where, the one, the other)."""
    a, b = opened_json(a), opened_json(b)
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in [*a, *(k for k in b if k not in a)] for x in json_changes(a.get(k, NOTHING), b.get(k, NOTHING), (*at, k))]
    if isinstance(a, list) and isinstance(b, list):
        return [x for n in range(max(len(a), len(b))) for x in json_changes(a[n] if n < len(a) else NOTHING, b[n] if n < len(b) else NOTHING, (*at, n))]
    return [] if a is not NOTHING and b is not NOTHING and same_json(a, b) else [(at, a, b)]


def json_below(sent_value, got) -> str:
    """The same, with the keys and the values as they are stored, for the end of the reply."""
    changes = json_changes(whole_form(sent_value), whole_form(got))
    value = lambda v: "nothing" if v is NOTHING else shown(v, 120)
    return "; ".join(f"{' > '.join(map(str, at)) or 'all of it'}: designed {value(a)}, in the org {value(b)}" for at, a, b in changes[:20]) + (
        f"; and {len(changes) - 20} more" if len(changes) > 20 else "")


# What a person calls a question's settings. One that is not here is "another setting"
SETTING = {"required": "whether it has to be answered", "readOnly": "whether it can be changed", "customLabel": "its words", "customLabelLong": "its words", "Label": "its words",
           "helpText": "its help text", "helpTextLong": "its help text", "picklistOptionOverrides": "its choices", "conditionalLogic": "when it shows", "displayType": "when it shows",
           "widthLarge": "its width", "widthMedium": "its width", "widthSmall": "its width", "position": "its place", "fieldName": "the field it fills in"}
bare_key = lambda key: re.sub(r"__[cr]$", "", str(key).removeprefix("*__").removeprefix(N))  # noqa: E731


def filled_in(part: dict) -> str:
    """The field a question fills in, whatever prefix it is written with."""
    return next((bare_key(v) for k, v in part.items() if bare_key(k) == "fieldName" and isinstance(v, str)), "")


def parts_of(node, found: dict, rest: list, at: tuple = ()):
    """A form's questions and rules, each under its own name, and everything that is neither."""
    node = opened_json(node)
    kind = {"fields": "question", "conditionalLogic": "rule"}.get(bare_key(at[-1]) if at else "")
    if isinstance(node, list) and kind and all(isinstance(x, dict) for x in node):
        for x in node:
            key, again = (kind, str(x.get("QualifiedApiName") or filled_in(x) or ""), 0), 0
            while key in found:  # two of one name are two
                again += 1
                key = (*key[:2], again)
            found[key] = x
    elif isinstance(node, dict):
        for k, v in node.items():
            parts_of(v, found, rest, (*at, k))
    elif isinstance(node, list):
        for n, v in enumerate(node):
            parts_of(v, found, rest, (*at, n))
    else:
        rest.append((at, node))


def as_stored(value) -> dict:
    """{the key parts_of gives a part: the part as it is stored}. A form opened to be compared leaves out what the package reads nowhere, a
    question's own Label with it (issue 671), and that may be the only words an older build gave it."""
    found: dict = {}
    parts_of(value, found, [])
    return found


def said_of(kind: str, part: dict, stored: dict | None = None) -> str:
    """A question by its label, a rule by its name, as the design has them, or as the org stores them."""
    part = {**{k: v for k, v in (stored or {}).items() if bare_key(k) == "Label"}, **part}
    by = {bare_key(k): v for k, v in part.items()}
    name = next((str(by[k]) for k in ("customLabelLong", "customLabel", "Label") if by.get(k)), "")
    name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", name))).strip()
    return f"the {kind} \"{name[:80]}\"" if name else f"a {kind} with no label"


def questions_dropped(requests: list, ids: dict, sections: list, moved: dict | None = None) -> list[str]:
    """Each question an update takes off a section that is there, by its section's place and its label as the org has it (issue 294):
    one whose field no question of the section's new form fills in. A section whose form is not sent keeps its questions. moved: {a
    section's step: the fields still asked, in another section or by a component} (formchange.moved)."""
    held, out = held_rows(sections), []
    for r in (x for x in requests if x["kind"] == "update" and x.get("object") == SECTION and x["step"] in ids):
        old, new = row_of(held, ids[r["step"]]).get(N + "FormConfigJSON__c"), (r.get("body") or {}).get(N + "FormConfigJSON__c")
        if not old or new is None:
            continue
        was, now, stored = {}, {}, as_stored(old)
        parts_of(whole_form(old), was, [])
        parts_of(whole_form(new), now, [])
        kept = {filled_in(x).casefold() for k, x in now.items() if k[0] == "question"} | set((moved or {}).get(r["step"]) or ())
        for k, x in was.items():
            field = filled_in(x)
            if k[0] == "question" and field and field.casefold() not in kept:
                said = said_of("question", x, stored.get(k))
                out.append(f"{title(r)}: {said if not said.startswith('a question with no label') else f'the question for {field}'}")
    return out


def form_in_words(sent_value, got) -> list[str]:
    """What differs in a section's form, by its questions' labels and its rules' names: no key and no stored value."""
    a, b, rest_a, rest_b, stored = {}, {}, [], [], as_stored(got)
    sent_value, got = whole_form(sent_value), whole_form(got)
    parts_of(sent_value, a, rest_a)
    parts_of(got, b, rest_b)
    for key in [k for k in a if k not in b and k[0] == "question" and filled_in(a[k])]:  # its own name is gone there: it is the one that fills in the same field
        same_place = [k for k in b if k not in a and k[0] == "question" and filled_in(b[k]) == filled_in(a[key])]
        if len(same_place) == 1:
            b = {key if k == same_place[0] else k: v for k, v in b.items()}
    order = [k for k in a if k[0] == "question"]
    labels = [said_of("question", a[k]) for k in order]

    def named(key) -> str:
        """A question by its designed label, with its place when two have the same one."""
        words = said_of(key[0], a[key])
        return f"{words} (question {order.index(key) + 1} of {len(order)})" if key[0] == "question" and labels.count(words) > 1 else words

    out = []
    for key in [*a, *(k for k in b if k not in a)]:
        if key not in b:
            out.append(f"{named(key)} is not there")
        elif key not in a:
            out.append(f"{said_of(key[0], b[key], stored.get(key))} is there, and the design does not have it")
        elif not same_json(a[key], b[key]):
            what = list(dict.fromkeys(SETTING.get(bare_key(at[0]), "another setting") if at else "another setting" for at, _, _ in json_changes(a[key], b[key])))
            out.append(f"{named(key)} is not the same" + (f" ({', '.join(what[:4])})" if key[0] == "question" else ""))
    if len(rest_a) != len(rest_b) or not all(p == q and equal(x, y) for (p, x), (q, y) in zip(sorted(rest_a, key=str), sorted(rest_b, key=str))):
        out.append("something in the section's form other than a question is not the same")
    if not out and not same_json(sent_value, got):
        out.append("the order of its questions or rules is not the same")
    return out


def plainly(request: dict, key: str, sent_value, got) -> str:
    """One difference as a person reads it: the place, and what changed there. The values themselves are said below, never here, unless
    they are a few plain words."""
    where = f"{title(request)}, its {named_plainly(key)}"
    empty = lambda v: v is None or isinstance(v, str) and not v.strip()
    if key.endswith("JSON__c") and not empty(sent_value) and not empty(got):
        found = form_in_words(sent_value, got) if key.endswith("FormConfigJSON__c") else []
        return f"{where}: " + ("; ".join(found[:5]) + (f"; and {len(found) - 5} more" if len(found) > 5 else "") if found else "not the same") + "."
    if empty(sent_value) != empty(got):
        return f"{where}: " + ("empty in the org." if empty(got) else "something is there that the design does not have.")
    if isinstance(sent_value, bool) or isinstance(got, bool):
        on = lambda v: "on" if v is True else "off" if v is False or v is None else "not a yes or no"
        return f"{where}: {on(got)} in the org, {on(sent_value)} in the design."
    if key.removeprefix(N) in RICH.get(request.get("object"), ()) and isinstance(sent_value, str) and isinstance(got, str):
        text = lambda v: re.sub(r"\s+", " ", " ".join(p[1] for p in said(v) if p[0] == "text")).strip()
        looks = lambda v: [d for p in said(v) if p[0] in ("start", "single") for k, x in p[2] if k == "style" and x for d in declared(x)]
        if text(sent_value) != text(got):
            return f"{where}: the words are not the same."
        a, b = looks(sent_value), looks(got)
        names = list(dict.fromkeys(named_plainly(n.replace("-", "_")) for n, _ in [*(d for d in a if d not in b), *(d for d in b if d not in a)]))
        return f"{where}: the words are the same, the formatting is not" + (f" ({', '.join(names)})." if names else ".")
    if RECORD_ID.match(str(sent_value)) or RECORD_ID.match(str(got)):
        return f"{where}: it points at another record."
    if len(str(sent_value)) + len(str(got)) <= 120 and not re.search(r"[<>{}]", f"{sent_value}{got}"):
        return f"{where}: {shown(got)} in the org, {shown(sent_value)} in the design."
    return f"{where}: not the same."


def listed(state: dict, request: dict, found: list[dict], again: str) -> None:
    kind = request["lists"]
    over = f"{N}Form_Template__r"
    if not found or not all(RECORD_ID.match(str(r.get("Id"))) and stamp_of(r) and (kind != "page" or stamp_of(r.get(over))) for r in found):
        raise BuildError(f"That is not the org's whole answer: every row has an Id and a SystemModstamp. {again}")
    state.setdefault("listed", {})[kind] = {r["Id"][:15]: stamp_of(r) for r in found}
    state["listed"][f"{kind} names"] = {r["Id"][:15]: str(r.get(N + ("Page_Label__c" if kind == "page" else "Title__c")) or "untitled") for r in found}
    if kind == "page":
        state["listed"]["template"] = {state["ids"]["template"][:15]: max(stamp_of(r[over]) for r in found)}


def second_look(state: dict) -> None:
    """Once, at the end: a record that changed since it was compared, or that was not as sent, is read and compared again; the pages and the
    sections that did, in one read for each level (issue 361)."""
    changed: dict = {}
    for step, was in list((state.get("compared") or {}).items()):
        request = find(state, step)
        kind = {TEMPLATE: "template", PAGE: "page", SECTION: "section"}[request["object"]]
        is_now = state["listed"][kind].get(state["ids"][step][:15])
        if is_now and (was["differences"] or is_now != was["stamp"]):
            if request["object"] in LEVELS:
                changed.setdefault(request["object"], []).append(request)
                continue
            read_it = compare(request, find(state, f"{step}/compare")["say"].removesuffix(": compared with the design."))
            state["requests"].append({**read_it, "step": f"{step}/compare:again", "gives": f"{step}/compare:again", "again": True})
    for obj, records in changed.items():
        state["requests"] += [{**x, "again": True} for x in level_reads(obj, records, f"level:{LEVELS[obj]}:again", counts=False)]


def found_out(state: dict) -> dict:
    """What the comparison says: every record compared, how many there are, and each difference."""
    writes = [r for r in state["requests"] if r["kind"] != "read" and not r.get("fix")]
    unsent = [title(r) for r in writes if r["step"] not in state["done"]]
    if state.get("from_library"):  # the org's answer to each change is its proof: made, or changed, and its Id
        return {"passed": not unsent, "not_sent": unsent, "not_read_back": [], "differences": []}
    reads = [(r, [r["compares"]] if "compares" in r else r["compares_all"]) for r in state["requests"] if "compares" in r or "compares_all" in r]
    looked_at = {s for r, of in reads if r["step"] in state["done"] for s in of}
    waiting = {s for r, of in reads if r["step"] not in state["done"] for s in of}
    unread = [title(r) for r in writes if r["step"] in state["done"] and not ownheader.is_it(r) and (r["step"] in waiting or r["step"] not in looked_at)]
    differ = [d for x in (state.get("compared") or {}).values() for d in x["differences"]]
    for kind in ("page", "section"):
        if not any(r["step"] == f"every:{kind}" for r in state["requests"]):
            continue  # nothing was made and nothing moved, so nothing is counted (asbuilt.only_changes)
        planned = [r for r in writes if r.get("object") == (PAGE if kind == "page" else SECTION)]
        many = len(planned) + sum(x["what"] == kind for x in [*(state.get("stay") or []), *(state.get("as_is") or [])])
        there_now = (state.get("listed") or {}).get(kind) if f"every:{kind}" in state["done"] else None
        if there_now is None:
            unread.append(f"how many {kind}s the form has")
            continue
        differ += [{"where": title(r), "sent": "a record", "in_the_org": None, "plain": f"{title(r)}: it is not in the org."} for r in planned if state["ids"].get(r["step"], "")[:15] not in there_now]
        if len(there_now) != many:
            known = {state["ids"].get(r["step"], "")[:15] for r in planned} | {str(x.get("id"))[:15] for x in [*(state.get("stay") or []), *(state.get("as_is") or [])]}
            over = [name for i, name in state["listed"].get(f"{kind} names", {}).items() if i not in known]
            differ.append({"where": f"how many {kind}s the form has", "sent": many, "in_the_org": len(there_now), **({"not_in_the_design": over} if over else {}),
                           "plain": f"The form has {len(there_now)} {kind}{'s' if len(there_now) != 1 else ''} in the org, and the design has {many}.{' Not in the design: ' + ', '.join(over) + '.' if over else ''}"})
    return {"passed": not (unsent or unread or differ), "not_sent": unsent, "not_read_back": unread, "differences": differ}


def pictures_not_set(later: list) -> str | None:
    """The opening's own line for a picture of the design the form is without, so a built form is never told as whole while
    its banner has no logo (issue 652); the steps are the last follow-up's."""
    words = next((row["not_set"] for row in later if row.get("not_set")), None)
    if not words:
        return None
    one = len(words) == 1
    photo = " Until the banner is loaded, the form shows Flow Tool Kit's own photo, a forest, across the top." if "banner" in words else ""
    return (f"Not set on this form yet: the {' and the '.join(words)}.{photo} Chat cannot upload {'a picture' if one else 'pictures'}, so the steps to load and assign "
            f"{'it' if one else 'them'} are at the end of this reply.")


def as_designed(later: list) -> str:
    """How the opening's own sentence ends. A section that reuses a component holds only its name, so its read back says nothing of what the
    component asks: that comparison is the follow-up's (buildtemplate.py reused_follow_up), and "designed" is said only when it found nothing."""
    row = next((r for r in later if "not_as_designed" in r), {})
    differ, unseen = row.get("not_as_designed") or [], row.get("not_compared") or []
    if not differ and not unseen:
        return "designed, field by field."
    return ("sent, field by field." + ("\nNot as designed, because a reused component shows its own questions:\n" + "\n".join(f"- {d}" for d in differ) if differ else "")
            + (f"\nNot compared with the design: what the reused component asks in {', '.join(unseen)}." if unseen else ""))


def closing(state: dict) -> dict:
    """The words a reply about this build opens with, from what the comparison found and from nothing else. What was built, or changed, comes
    first (issues 761 and 770), then a placeholder that went onto the form (issue 740). On a form that is not as designed, the placeholder leads."""
    out = _closing(state)
    if state.get("placeholders") and not out["compared"]["not_sent"] and state["placeholders"] not in out["say_first"]:
        out["say_first"] = "\n\n".join(x for x in (state["placeholders"], out["say_first"]) if x)
    return out


def _closing(state: dict) -> dict:
    found, org = found_out(state), state.get("org") or state["namespace_check"].get("name")
    if found["passed"]:
        madesofar.finished(state)
        if not state.get("ask_written"):  # once: a later look at this file says nothing of an ask made since
            state["ask_written"] = True
            __import__("onlyasked").written(state.get("plan"))
    writes = [r for r in state["requests"] if r["kind"] != "read" and not r.get("fix")]
    pages, sections = (sum(r.get("object") == kind for r in writes) for kind in (PAGE, SECTION))
    whole = f"the form, {pages} page{'s' if pages != 1 else ''} and {sections} section{'s' if sections != 1 else ''}"
    later = state.get("follow_ups") or []
    if not found["passed"]:  # none of them is about a form that is there as designed, and none may read as if it were
        now = "the form is not finished" if state.get("from_library") else "the form is not compared with the design yet" if found["not_sent"] or found["not_read_back"] else "the form is not as designed"
        later = [{**row, "form": now, "what": f"Not yet: {now}. Once it is built as designed: {row.get('what') or ''}"} for row in later]
    if state.get("updated") and found["passed"]:  # what changed, in a line each, and nothing of what did not (issue 723)
        only_settings = all(r.get("object") in (TEMPLATE, ownheader.OBJECT) for r in writes)
        first = [f"{'Looked at' if state['updated'] == [ownheader.NOTHING] else 'Changed'} in {org}{__import__('whichorg').after(state)}, and read back as it was {as_designed(later).split(',')[0]}:\n" + "\n".join(state["updated"]), ownheader.line(state), plainyes.not_acted_on(state.get("beside")), pictures_not_set(later), state.get("placeholders"),
                 None if only_settings else state.get("before_you_share_it")]
        return {"compared": found, "say_first": "\n\n".join(x for x in first if x), "follow_ups": later, "open_it": open_line(state.get("form"), org),
                **({"reused": reused_line(state["reused"])} if state.get("reused") else {}), "canvas": canvas_after(state, writes),
                "next": "do canvas first, then the reply: its first line is the first line of say_first, all of it word for word, then open_it and the follow_ups, when there are any. "
                        "Nothing goes before it, and it asks nothing of yours: a placeholder is said there, never asked about"}
    if found["passed"]:
        first = [f"Built in {org}{__import__('whichorg').after(state)}: {whole}. Your org took every record as it was sent, and answered each with its Id." + as_designed(later).partition("field by field.")[2]
                 if state.get("from_library") else f"Built in {org}{__import__('whichorg').after(state)}, and compared with the design: {whole} read back as they were " + as_designed(later),
                 ownheader.line(state), plainyes.not_acted_on(state.get("beside")), state.get("placeholders"), pictures_not_set(later), state.get("before_you_share_it")]  # what was built comes first (issue 770)
        then = "open the reply with say_first, word for word, then open_it, the follow_ups, and the next step"
    elif found["not_sent"] or found["not_read_back"]:
        first = [" ".join(["Not finished." if state.get("from_library") else f"Not compared with the design: I can't say that anything in {org} matches it.",
                           *([f"Not sent: {'; '.join(found['not_sent'])}."] if found["not_sent"] else []),
                           *([f"Not read back yet: {'; '.join(found['not_read_back'])}."] if found["not_read_back"] else [])]), state.get("before_you_share_it")]
        then = "chatbuild.py next goes on. A reply before it is finished opens with say_first, word for word, and never says built, done or matches"
    else:
        first = [f"Not as designed: I compared {whole} in {org} with the design, and {len(found['differences'])} "
                 f"thing{'s differ' if len(found['differences']) != 1 else ' differs'}.\n" + "\n".join(f"- {d['plain']}" for d in found["differences"]),
                 state.get("before_you_share_it")]
        then = "open the reply with say_first, word for word, put values_below at its end, under everything else, and never say it was built as designed; a change that puts one right is asked for again (the dry run again, on this plan)"
    made = next((r for r in state["requests"] if r.get("object") == TEMPLATE and r["kind"] != "read"), {})
    return {"compared": found, "say_first": "\n\n".join(x for x in first if x), "follow_ups": later,
            **({"open_it": open_line((made.get("body") or {}).get("Name"), org)} if made and state["ids"].get("template") else {}),
            **({"reused": reused_line(state["reused"])} if state.get("reused") else {}),
            **({"canvas": redraw_line(state)} if state.get("reused") and found["passed"] else {}),
            **({"values_below": [f"{d['where']}: " + (d.get("below") or f"designed {shown(d['sent'], 400)}, in the org {shown(d['in_the_org'], 400)}") for d in found["differences"]]}
               if found["differences"] and not (found["not_sent"] or found["not_read_back"]) else {}), "next": then}


def shown(value, most: int = 80) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return "nothing" if value in (None, "") else f"\"{text[:most]}{'...' if len(text) > most else ''}\""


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
    rows = org.query(f"SELECT Id, {', '.join(k for k in SET_FIELDS if k in record)}, IsOwnedByProfile FROM PermissionSet WHERE Id = '{record['id']}'")
    if org.needs:
        return None
    if len(rows) != 1 or rows[0].get("IsOwnedByProfile") or rows[0].get("NamespacePrefix") not in (None, check["namespace"]) or \
            set_mark(record["org_id"], str(rows[0].get("Name")), str(record.get("checked"))) not in str(rows[0].get("Description")) or str(rows[0].get("Id"))[:15] != record["id"][:15] or \
            any(not same(record.get(k), rows[0].get(k)) for k in SET_FIELDS if k in record):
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
    with_ids(plan, state)
    plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    import orgfacts
    orgfacts.wrote(plan_path.parent, state)  # what this step made joins the answers read with the design (issue 734)


def with_ids(plan: dict, state: dict) -> None:
    """The form's own Ids and names, so a rebuild updates the same records. `chat_unfinished` while a record of a new form is not sent: the
    page Flow Tool Kit made may be there still, not filled, and the next build fills it."""
    if not state["ids"].get("template"):
        return
    build = plan.setdefault("build", {})
    build["template_id"] = state["ids"]["template"]
    if state["ids"].get("prefill"):
        build["prefill_template_id"] = state["ids"]["prefill"]
    for c in plan.get("components") or []:
        if c.get("key") in set(state.get("in_section") or []):
            c["built_shape"] = "json"
    for r in state["requests"]:  # what this build wrote that a person reads, so the next one empties what its design no longer has
        if r["kind"] != "read" and r["step"] in state["done"] and r.get("object") in TEXTS and r["step"] in state["ids"]:
            wrote = build["wrote"] if isinstance(build.get("wrote"), dict) else build.setdefault("wrote", {})
            wrote[state["ids"][r["step"]]] = (state.get("texts") or {}).get(r["step"]) or {"of": "template" if r["object"] == TEMPLATE else r["body"].get(N + "ExternalId__c"), "texts": texts_in(r["object"], r["body"])}
    if state.get("signed") and found_out(state)["passed"]:
        import asbuilt
        written = {r["step"] for r in state["requests"]}
        for step, of in (state.get("texts") or {}).items():  # a record with nothing to save: what is on it is as this design has it, or somebody else's
            if step not in written and state["ids"].get(step):
                build.setdefault("wrote", {})[state["ids"][step]] = of
        asbuilt.keep(state, plan)
    build.pop("chat_unfinished", None)
    if next((r["kind"] for r in state["requests"] if not ownheader.is_it(r)), "") == "create" and any(r["kind"] != "read" and r["step"] not in state["done"] for r in state["requests"]):
        build["chat_unfinished"] = True
    else:
        builtrecord.built(plan)


def keep_ids(state: dict, plan_path: pathlib.Path) -> bool:
    """A build's Ids go into plan.json as the org gives them: they depend on no later step, the comparison included."""
    if not of_form(state) or not plan_path.is_file() or not state["ids"].get("template") and not state.get("from_library"):
        return False
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    before = json.dumps(plan)
    build = plan.setdefault("build", {})
    build["namespace_check"] = state["namespace_check"]
    build.update(state.get("plan_build") or {})
    if state.get("from_library"):
        import fromlibrary
        fromlibrary.keep(state, plan)
    with_ids(plan, state)
    if json.dumps(plan) != before:
        plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    return True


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
    found = {p: {"before": a.get(p), "after": b.get(p)} for p in sorted(set(a) | set(b)) if (p in a) != (p in b) or not equal(a.get(p), b.get(p))}
    missing = []
    for line in expect:
        path, _, value = line.partition("=")
        mine = [p for p in found if p == path and value and equal(found[p]["after"], json.loads(value))] if value else \
            [p for p in found if (p == path or p.startswith((path + ".", path + "["))) and p not in a]
        if not mine:
            missing.append(line)
        for p in mine:
            found.pop(p)
    parents = {p for p in found if b.get(p) is None and a.get(p) == [] and any(q.startswith(p + "[") for q in b)}
    return {p: v for p, v in found.items() if p not in parents}, missing  # an empty list that got its first item


# ---------------------------------------------------------------- a flow, as the org keeps it (issue 332)
FLOW_WORDS = {"Status": "its state (Draft, or InvalidDraft when the org found errors that stop it being turned on: open it in Flow Builder to see them)",
              "RunInMode": "how it runs", "ProcessType": "what kind of flow it is", "ActiveVersionId": "the version that is on", "IsActive": "whether it is on"}
# What the org writes into a saved flow when the file says nothing of it (a test org on API 68.0, 2026-12-06): a screen field's own layout.
# A value the org adds that is not one of these is a difference, never taken for the same.
ORG_FILLS = {"styleProperties.verticalAlignment.stringValue": "top", "styleProperties.width.stringValue": 12.0}
A_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def kept_form(value):
    """A flow's definition as it is compared: what is empty, null or false is left out (the org answers with every name, most of them
    empty, and a file names few), a number is a number whether it came as text or not, and a yes or no the same."""
    if isinstance(value, dict):
        out = {k: kept_form(v) for k, v in value.items()}
        return {k: v for k, v in out.items() if v not in (None, "", [], {}) and v is not False}
    if isinstance(value, list):
        return [kept_form(v) for v in value]
    if isinstance(value, str):
        text = value.replace("\r\n", "\n").strip()
        return text == "true" if text in ("true", "false") else float(text) if A_NUMBER.fullmatch(text) else text
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else value


def kept_as_sent(sent: dict, stored: dict) -> dict:
    """{where: {before: sent, after: stored}} for every difference between a flow's definition as sent and as the org keeps it. Lists of
    named things are matched by name (the org sorts them), and a value the org fills in on its own (ORG_FILLS) is no difference."""
    found, _ = unexpected(kept_form(sent), kept_form(stored), [])
    return {p: v for p, v in found.items()
            if not (v["before"] is None and any(p.endswith("." + tail) and equal(v["after"], kept) for tail, kept in ORG_FILLS.items()))}


def laid_out(out: dict) -> str:
    """What is printed: one part to a line to read, and every body with no space or line of its own, because chat writes it out as it is printed (issue 721)."""
    bodies: list = []
    mark = uuid.uuid4().hex

    def held(node):
        if isinstance(node, dict):
            return {k: f"{mark}{bodies.append(v) or len(bodies) - 1}." if k == "body" and isinstance(v, dict) else held(v) for k, v in node.items()}
        return [held(x) for x in node] if isinstance(node, list) else node

    text = json.dumps(held(out), indent=1, ensure_ascii=False)
    return re.sub(rf'"{mark}(\d+)\."', lambda m: shortform.packed(bodies[int(m[1])]), text)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Chat's changes in the org, one request at a time, with the read back")
    parser.add_argument("action", choices=["yes", "next", "sent", "refused", "unclear", "resume", "words", "reads", "check", "compare"])
    parser.add_argument("file")
    parser.add_argument("other", nargs="?")
    for flag in ("--question", "--words", "--step", "--id", "--rows", "--answers", "--error", "--plan", "--org", "--published"):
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
        plan_file = pathlib.Path(str(args.plan or state.get("plan") or ""))
        own_plan = plan_file.is_file() and state.get("plan_is") == bound_to(json.loads(plan_file.read_text(encoding="utf-8")))
        if args.action == "yes":
            out = say_yes(state, args.words, args.question, str(path))
        elif args.action == "next":
            out = org_read(state, answered(args.org)) if args.org else {}
            out = out if "tell_them" in out else give(state, str(path))
        elif args.action == "sent":
            if args.step == "org":
                raise BuildError("Nothing records that read as done: chatbuild.py next <this file> --org <its answer> takes the answer itself, and gives the change.")
            out = sent_all(state, saved_answers(args.answers, ["org", *(r["step"] for r in state.get("requests") or [])])) if args.answers else sent(state, args.step, args.id, answered(args.rows))
            if not compares(state) and state.get("yes") and state.get("requests") and not upcoming(state) and not any(state.get(k) for k in ("refused", "resume", "stuck", "unclear")):
                out.update(give(state, str(path)))  # all sent: its reads come with this answer
        elif args.action == "refused":
            out = refused(state, args.step, args.error or "", answered(args.rows))
        elif args.action == "resume":
            out = resume(state)
        elif args.action == "unclear":
            answer = answered(args.rows)
            out = unclear(state, args.step, args.error or words(answer), args.id or made_id(answer))
        elif args.action == "words":
            if not of_form(state):
                raise BuildError("This file is not a form's build: its words are the check's (chatbuild.py reads, then check).")
            if args.published and state.get("from_library"):
                import fromlibrary
                fromlibrary.published(state, args.published)
                sealed(state)
            stop = (state.get("from_library") or {}).get("stop") if state.get("refused") or state.get("stuck") else None
            out = dict(stop) if stop else give(state) if state.get("from_library") and not upcoming(state) else closing(state)
        elif args.action in ("reads", "check") and of_form(state):  # a build's comparison is its own steps: no rows given here stand in for one
            out = {"passed": found_out(state)["passed"], **closing(state)}
        elif args.action == "reads":
            out = reads_back(state)
        else:
            out = check(state, saved_answers(args.rows, [r["step"] for r in reads_back(state)["reads"]]) if args.rows else {})
            plan_path = args.plan or state.get("plan")
            if out["passed"] and plan_path and pathlib.Path(plan_path).is_file():
                keep(state, pathlib.Path(plan_path))
                out["plan"] = f"{plan_path} now holds what was made, so the next build uses it"
        if of_form(state):
            plan_path = args.plan or state.get("plan")
            if state.get("from_library") and "tell_them" in out:
                import fromlibrary
                out = fromlibrary.stopped(state, out)
            if state["ids"].get("template"):
                out["plan"] = (f"{plan_path} holds the form's Ids, so the next build updates it: give the person that file"
                               if plan_path and keep_ids(state, pathlib.Path(plan_path)) else "the plan's file is not here, so it does not hold the form's Ids: put it back and "
                               "run chatbuild.py words with --plan <the plan's file>")
            if "tell_them" in out and not state.get("look_again"):  # a build that stopped: what is there is named, and where to open it (issue 436)
                out.update({k: v for k, v in closing(state).items() if k in ("say_first", "open_it")})
            if args.action == "sent" and not args.answers and "left" in out and (upcoming(state) or {}).get("kind") == "read":
                try:
                    out["then"] = give(state)  # its read back, so it needs no call of its own
                except BuildError:
                    pass  # chatbuild.py next says it; what was recorded is kept
        if own_plan:  # what these steps write in it is theirs; an edit of anybody else's since leaves another design (issue 740)
            state["plan_is"] = bound_to(json.loads(plan_file.read_text(encoding="utf-8")))
        for part in (out, out.get("then") or {}):
            for k in ("next", "canvas"):
                if isinstance(part.get(k), str):
                    part[k] = part[k].replace("<this file>", shlex.quote(str(path)))
    except Steps as error:  # a person watching sees a failed step for any other exit code
        print(laid_out({"next": str(error).replace("<this file>", shlex.quote(str(path)))}))
        return 0
    except NotTaken as error:  # its question is closed, in the file too
        path.write_text(json.dumps(sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
        print("chatbuild: " + samechange.with_file(str(error), state, shlex.quote(str(path))))  # an answer to a question, and no failed step (issue 740): nothing is sent without a yes, whatever this ends with
        return 0
    except BuildError as error:
        sys.exit(f"chatbuild: {error}".replace("<this file>", shlex.quote(str(path))))
    path.write_text(json.dumps(sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    print(laid_out(out))
    return 1 if args.action == "check" and not out["passed"] else 0


import ownheader  # noqa: E402  it takes this module's own words, so it comes after them (issue 776)

if __name__ == "__main__":
    sys.exit(main())
