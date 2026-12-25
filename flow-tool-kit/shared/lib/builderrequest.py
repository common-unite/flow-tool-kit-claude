"""Flow Tool Kit 5.10's Builder Request action, one client for every skill (issue 583, slice 1 of 582).

The package ships one invocable action, Flow Tool Kit: Builder Request (``<ns>__FormBuilderRequest_Invocable``), with
seven operations. Chat calls it through the Salesforce connector's dispatch, Claude Code through the sf CLI; both send
the same body to the same path, and both read the answer with ``parse``.

* ``available(version)``: true at Flow Tool Kit 5.10 or later (the version ``orgreads/ftkversion.py`` reads). Below
  it, the skill keeps its old path and says once ``SLOWER``.
* ``action_path(namespace)``: the REST path; the namespace is read from the org (``namespace_from_actions``), never
  assumed, so an unnamespaced copy of the package works too.
* ``batch(requests)``: the requests in calls of at most 10, a deployMetadataForm alone in its own call.
* ``body(batch)``: one call's JSON body, each request as a ``requestJson`` string with ``schemaVersion`` 1.
* ``parse(response)``: a ``Result`` per request, with ``.ok``, ``.code``, ``.message`` and ``.data``.
* ``pages(op, request, send)``: a paged read (formCatalog, objectSchema) followed to its end and joined into one
  Result, ``send(body) -> response`` being the transport.
* ``stop_text(result)``: the one plain line a refusal says. Every refusal stops; only ``NOT_RUN`` is sent again, in a
  new call. A write (``WRITES``) is a change in the org and waits for the yes its skill already asks.
* ``schema(data)`` and ``template_rows(data, namespace)``: objectSchema and getFormTemplate answers in the shapes the
  skills already read (the REST describe's field list; SOQL rows), so only the read changes (issue 585).
* Metadata forms (issue 586): ``deploy_request``, ``deployed_record`` (the org's names: a new form never keeps the name
  sent), ``for_update`` (a later deploy updates through them), ``form_object_for``, ``deployment_soql`` and
  ``deployment_states`` (DeployRequest by Id), ``wait_deployments`` (Claude Code only, bounded), ``deploy_form`` (Claude
  Code: Form Object first, then the form). Chat deploys through build-form-component's ``chatform.py``, which carries
  the route with its question, its yes and its read back. CLI: ``deploy-form``, ``ensure-object``, ``deployments``.
* ``gate(version)`` / ``org_gate(org)``: the namespace when the action path runs, None for today's path; the test-only
  override (``FORCE_VERSION``, ``FORCE_NAMESPACE``) wins. ``read_schema(objects, send)``: several objects in one read,
  with the missing ones named as a describe per object would; ``one(op, request, send)``: getFormTemplate as a Result;
  ``cli_send(org, namespace)``: the send for Claude Code.

CLI (Claude Code): ``python3 builderrequest.py call --target-org <alias> --op <op> --request-file <json>`` sends the
request (one JSON object, or a list of them for the same operation) through ``sf api request rest`` and prints the
parsed results as JSON, with the number of calls and bytes. A paged read is followed to its end.

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cardstop  # noqa: E402  no form asks for a card's details (issue 743)

API_VERSION = "v67.0"
ACTION = "FormBuilderRequest_Invocable"
MINIMUM = (5, 10)
MAX_PER_CALL = 10
SCHEMA_VERSION = 1
OPERATIONS = ("ensureFormObject", "createFormComponent", "createFormTemplate", "formCatalog", "getFormTemplate",
              "objectSchema", "deployMetadataForm")
WRITES = ("ensureFormObject", "createFormComponent", "createFormTemplate", "deployMetadataForm")
ALONE = ("deployMetadataForm",)
PAGED = ("formCatalog", "objectSchema")
CODES = ("INVALID_REQUEST", "UNKNOWN_OPERATION", "NOT_FOUND", "ALREADY_EXISTS", "NO_PERMISSION", "TOO_LARGE", "NOT_RUN",
         "FAILED")
RESEND = "NOT_RUN"
SLOWER = "This is faster on Flow Tool Kit 5.10 or later."
MAX_PAGES = 200  # a guard against a page that never ends, far past any real catalog

STOPS = {
    "INVALID_REQUEST": "Stopped: the org refused the request as it was written ({message}).",
    "UNKNOWN_OPERATION": "Stopped: this org's Flow Tool Kit does not offer that operation ({message}).",
    "NOT_FOUND": "Stopped: something the request names is not in the org, or your user cannot see it ({message}).",
    "ALREADY_EXISTS": "Stopped: that name is already used in the org ({message}); it needs another name.",
    "NO_PERMISSION": "Stopped: your user lacks the permission this needs ({message}). An admin can give you the Form "
                     "Builder (Administrator) or Form Builder (Manager) permission set.",
    "TOO_LARGE": "Stopped: it is too large to save ({message}); it has to be split.",
    "NOT_RUN": "Not run yet ({message}). It goes again in a new call.",
    "FAILED": "Stopped: the org could not finish it ({message}).",
}
NOTHING_SAVED = " Nothing was saved."


class Result:
    """One request's answer: ok, the error code (None when ok), the plain message and the parsed resultJson"""

    def __init__(self, ok, code=None, message="", data=None, operation=None):
        self.ok, self.code, self.message, self.data, self.operation = bool(ok), code, message or "", data, operation
        self.calls = 1

    def as_dict(self):
        return {"operation": self.operation, "ok": self.ok, "code": self.code, "message": self.message, "data": self.data}

    def __repr__(self):
        return f"Result(ok={self.ok}, code={self.code!r}, operation={self.operation!r})"


def version_tuple(version):
    """'5.10.0.2' -> (5, 10, 0, 2); None or unreadable -> None"""
    parts = re.findall(r"\d+", str(version or ""))
    return tuple(int(p) for p in parts) if parts else None


def available(version):
    """True when the installed Flow Tool Kit version is 5.10 or later; False for none or an unreadable one"""
    parts = version_tuple(version)
    return bool(parts) and parts[:2] + (0,) * (2 - len(parts[:2])) >= MINIMUM


def action_name(namespace):
    return f"{namespace}__{ACTION}" if namespace else ACTION


def action_path(namespace):
    return f"/services/data/{API_VERSION}/actions/custom/apex/{action_name(namespace)}"


def namespace_from_actions(listing):
    """The action's namespace from GET /services/data/v67.0/actions/custom/apex: '' unnamespaced, None when absent"""
    actions = listing.get("actions") if isinstance(listing, dict) else listing
    for action in actions or []:
        name = (action or {}).get("name") or ""
        if name == ACTION:
            return ""
        if name.endswith("__" + ACTION) and name.count("__") == 1:
            return name.split("__")[0]
    return None


def _request(item):
    """(operation, request) from a tuple or a {"operation", "request"} dict"""
    if isinstance(item, dict):
        return item["operation"], item.get("request", {})
    operation, request = item
    return operation, request


def batch(requests):
    """The requests in calls: at most 10 a call, each deployMetadataForm alone, the order kept"""
    calls, current = [], []
    for item in requests:
        operation, request = _request(item)
        if operation in ALONE:
            if current:
                calls.append(current)
                current = []
            calls.append([(operation, request)])
            continue
        current.append((operation, request))
        if len(current) == MAX_PER_CALL:
            calls.append(current)
            current = []
    if current:
        calls.append(current)
    return calls


def request_json(request):
    """The requestJson string: schemaVersion 1 added when missing; a string is sent as it is"""
    if isinstance(request, str):
        return request
    return json.dumps({"schemaVersion": SCHEMA_VERSION, **(request or {})}, separators=(",", ":"))


def body(one_call):
    """One call's body: {"inputs": [{"operation", "requestJson"}]}"""
    if len(one_call) > MAX_PER_CALL:
        raise ValueError(f"one call takes at most {MAX_PER_CALL} requests; batch() splits them")
    inputs = []
    for item in one_call:
        operation, request = _request(item)
        inputs.append({"operation": operation, "requestJson": request_json(request)})
    return {"inputs": inputs}


def _loads(text):
    try:
        return json.loads(text) if isinstance(text, str) else text
    except ValueError:
        return None


def _one(entry, operation):
    if not isinstance(entry, dict):
        return Result(False, "FAILED", f"unreadable answer: {str(entry)[:200]}", None, operation)
    if "errorCode" in entry and "outputValues" not in entry:  # the REST layer's own error, before the action ran
        return Result(False, "FAILED", f"{entry.get('errorCode')}: {entry.get('message', '')}", None, operation)
    outputs = entry.get("outputValues")
    if outputs is None:  # the platform failed the request: errors in the envelope
        errors = entry.get("errors") or []
        words = "; ".join(str((e or {}).get("message") or e) for e in errors) or "no answer from the action"
        return Result(False, "FAILED", words, None, operation)
    data = _loads(outputs.get("resultJson"))
    if outputs.get("resultJson") not in (None, "") and data is None:
        return Result(False, "FAILED", "the result was not JSON", None, operation)
    if outputs.get("isSuccess"):
        return Result(True, None, "", data, operation)
    code = ((data or {}).get("error") or {}).get("code") if isinstance(data, dict) else None
    return Result(False, code if code in CODES else "FAILED", outputs.get("errorMessage") or "", data, operation)


def parse(response, sent=None):
    """A Result per request from the action's answer (a list, a JSON string, or a connector's wrapper of either).
    ``sent``, the call's batch or body, names each result's operation."""
    response = _loads(response)
    if isinstance(response, dict):
        for key in ("body", "result", "results", "data", "response"):
            if key in response and isinstance(_loads(response[key]), (list, dict)):
                return parse(response[key], sent)
        response = [response]
    if not isinstance(response, list):
        return [Result(False, "FAILED", "no answer from the action", None, None)]
    if isinstance(sent, dict):
        operations = [i.get("operation") for i in sent.get("inputs") or []]
    else:
        operations = [_request(i)[0] for i in sent or []]
    return [_one(entry, operations[i] if i < len(operations) else None) for i, entry in enumerate(response)]


def one(op, request, send):
    """One request that is not paged (getFormTemplate), sent alone in its own call, as a Result"""
    sent = [(op, request)]
    return parse(send(body(sent)), sent)[0]


def _join(op, joined, page):
    if joined is None:
        return dict(page)
    if op == "formCatalog":
        joined["components"] = (joined.get("components") or []) + (page.get("components") or [])
    else:
        objects = joined.setdefault("objects", [])
        for entry in page.get("objects") or []:
            last = objects[-1] if objects else None
            if entry.get("continued") and last is not None and last.get("name") == entry.get("name"):
                last["fields"] = (last.get("fields") or []) + (entry.get("fields") or [])
            else:
                objects.append({k: v for k, v in entry.items() if k != "continued"})
    return joined


def pages(op, request, send):
    """Follow a paged read to its end, joined into one Result (.calls is the number of calls). ``send(body)`` posts one
    call's body and returns the action's answer. A refused page stops the read with that page's Result."""
    if op not in PAGED:
        raise ValueError(f"{op} is not a paged read ({', '.join(PAGED)})")
    request = dict(request or {})
    request.setdefault("offset", 0)
    joined, calls = None, 0
    while True:
        one = [(op, dict(request))]
        result = parse(send(body(one)), one)[0]
        calls += 1
        if not result.ok:
            result.calls = calls
            return result
        page = result.data or {}
        joined = _join(op, joined, page)
        following = page.get("nextOffset")
        if following is None or calls >= MAX_PAGES:
            break
        request["offset"] = following
        if op == "formCatalog" and "asOf" not in request:
            request["asOf"] = page.get("asOf") or page.get("serverTime")
    joined["nextOffset"] = None
    if op == "formCatalog":
        joined["returned"] = len(joined.get("components") or [])
    else:
        joined["returned"] = sum(1 + len(o.get("fields") or []) for o in joined.get("objects") or [])
    done = Result(True, None, "", joined, op)
    done.calls = calls
    return done


def stop_text(result):
    """The one plain line a refused request says: every code stops, NOT_RUN goes again in a new call; '' when ok"""
    if result.ok:
        return ""
    words = (result.message or result.code or "no reason given").strip().rstrip(".")
    text = STOPS.get(result.code, STOPS["FAILED"]).format(message=words)
    read = result.operation in OPERATIONS and result.operation not in WRITES
    return text if result.code == RESEND or read else text + NOTHING_SAVED


# ---- reads mapped into the shapes the skills already consume (issue 585) ------------------------------------------

# objectSchema names a type as Apex's DisplayType does; the REST describe writes it in lower case, with two exceptions
REST_TYPES = {"INTEGER": "int", "ANYTYPE": "anyType"}
RECORD_COMPONENT = "Record_Component"
# What getFormTemplate returns of each page and section, by bare column name. A caller that needs another column (a page's
# or section's Conditional_Logic__c, Header_Title__c, FlowApiName__c ...) keeps its own SOQL for pages and sections.
PAGE_COLUMNS = frozenset({"Id", "Name", "Form_Template__c", "Position__c", "Page_Label__c", "Page_Title__c", "Hide__c", "Visibility__c"})
SECTION_COLUMNS = frozenset({"Id", "Name", "Form_Template_Page__c", "Position__c", "Title__c", "Component_Type__c", "FormQualifiedApiName__c",
                             "Form_Component__c", "Form_Component__r", "FormConfigJSON__c"})


def rest_type(apex_type):
    """'STRING' -> 'string', 'INTEGER' -> 'int': objectSchema's type as the REST describe names it"""
    return REST_TYPES.get(apex_type or "", (apex_type or "").lower())


def describe_fields(entry):
    """One objectSchema object as the REST describe's field list: name, label, type, length, required and the active
    picklistValues ({value, label, active}). objectSchema gives no nillable: callers that kept one read it as not required."""
    out = []
    for f in (entry or {}).get("fields") or []:
        values = [{"value": v.get("value"), "label": v.get("label", v.get("value")), "active": True} for v in f.get("picklistValues") or []]
        out.append({"name": f.get("name"), "label": f.get("label"), "type": rest_type(f.get("type")), "length": f.get("length") or 0,
                    "required": bool(f.get("required")), "picklistValues": values})
    return out


def schema(data):
    """A joined objectSchema result as {object API name: REST-describe field list}"""
    return {o.get("name"): describe_fields(o) for o in (data or {}).get("objects") or [] if o.get("name")}


# Apex's JSON writes a date-time in UTC as ...Z; the REST API's SOQL answer writes the same instant as ...+0000
APEX_DATETIME = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)Z$")


def _as_soql(value):
    return APEX_DATETIME.sub(r"\1+0000", value) if isinstance(value, str) else value


def template_rows(data, namespace):
    """A getFormTemplate result as the rows SOQL gives: {"template": row, "pages": [rows], "sections": [rows]}, keys
    namespaced as the org spells them. The template row is every populated field (a blank one is absent, as None);
    pages and sections carry only PAGE_COLUMNS and SECTION_COLUMNS."""
    n = f"{namespace}__" if namespace else ""
    head = (data or {}).get("template") or {}
    template = {**{k: _as_soql(v) for k, v in (head.get("settings") or {}).items()}, "Id": head.get("id"), "Name": head.get("name")}
    pages, sections = [], []
    for page in (data or {}).get("pages") or []:
        pages.append({"Id": page.get("id"), "Name": page.get("name"), n + "Form_Template__c": head.get("id"), n + "Position__c": page.get("position"),
                      n + "Page_Label__c": page.get("pageLabel"), n + "Page_Title__c": page.get("pageTitle"), n + "Hide__c": page.get("hide"),
                      n + "Visibility__c": page.get("visibility")})
        for section in page.get("sections") or []:
            row = {"Id": section.get("id"), "Name": section.get("name"), n + "Form_Template_Page__c": page.get("id"),
                   n + "Position__c": section.get("position"), n + "Title__c": section.get("title"), n + "Component_Type__c": section.get("componentType"),
                   n + "FormQualifiedApiName__c": None, n + "Form_Component__c": None}
            if section.get("source") == "recordComponent":
                row[n + "FormQualifiedApiName__c"] = section.get("versionId")
                row[n + "Form_Component__c"] = section.get("componentId")
                row[n + "Form_Component__r"] = {"RecordType": {"DeveloperName": RECORD_COMPONENT}, n + "Label__c": section.get("componentLabel")}
            elif section.get("source") == "metadataComponent":
                row[n + "FormQualifiedApiName__c"] = section.get("componentName")
            if "formConfigJson" in section:
                row[n + "FormConfigJSON__c"] = section.get("formConfigJson")
            sections.append(row)
    return {"template": template, "pages": pages, "sections": sections}


# ---- the gate in Claude Code ----------------------------------------------------------------------------------------

PACKAGE_NAMESPACE = "FlowToolKit"
PREFIX = PACKAGE_NAMESPACE + "__"
# The extensions (Duplicate Checker, V4S, Surveys and the rest) share the namespace; only this one is Flow Tool Kit itself
BASE_PACKAGE = "Flow Tool Kit: Form and Table Builder"
# org-catalog's packages read (ocqueries.CONVERSION "packages"), for a skill that has no catalog to take the version from
VERSION_SOQL = ("SELECT SubscriberPackage.NamespacePrefix, SubscriberPackage.Name, SubscriberPackageVersion.MajorVersion, SubscriberPackageVersion.MinorVersion, "
                "SubscriberPackageVersion.PatchVersion, SubscriberPackageVersion.BuildNumber FROM InstalledSubscriberPackage")
# TEST ONLY, never set in a person's session: force the version the gate reads (a package dev org has no installed package
# row, so the version reads "not installed" there) and the action's namespace with it. Slice 584's org_components.py
# reads the same two names.
FORCE_VERSION, FORCE_NAMESPACE = "FTK_BUILDER_REQUEST_VERSION", "FTK_BUILDER_REQUEST_NAMESPACE"


def forced_version():
    """TEST ONLY: the version FORCE_VERSION names, or None"""
    return os.environ.get(FORCE_VERSION) or None


def version_from_rows(rows):
    """The Flow Tool Kit version from VERSION_SOQL's rows (the sf CLI's nested records), or None: the base package's row,
    whatever extensions are beside it; with no row of that name, the highest version (an extension's is far lower)"""
    found = []
    for row in rows or []:
        package = row.get("SubscriberPackage") or {}
        if (package.get("NamespacePrefix") or "") == PACKAGE_NAMESPACE:
            version = row.get("SubscriberPackageVersion") or {}
            parts = [version.get(k) for k in ("MajorVersion", "MinorVersion", "PatchVersion", "BuildNumber")]
            text = ".".join(str(p) for p in parts if p is not None)
            found.append((package.get("Name") == BASE_PACKAGE, version_tuple(text) or (), text))
    return (max(found)[2] or None) if found else None


def gate(version):
    """The action's namespace when the read goes through Builder Request, None when today's path runs (below 5.10, or
    the version unknown). The test-only override wins over the version read."""
    if forced_version():
        return os.environ.get(FORCE_NAMESPACE, PACKAGE_NAMESPACE) if available(forced_version()) else None
    return PACKAGE_NAMESPACE if available(version) else None


def installed_version(org):
    """The org's Flow Tool Kit version through the sf CLI (Tooling API), or None when it is not read"""
    done = subprocess.run(["sf", "data", "query", "--use-tooling-api", "--query", VERSION_SOQL, *_target(org), "--json"],
                          capture_output=True, text=True)
    answer = _loads(done.stdout) or {}
    return version_from_rows(((answer.get("result") or {}).get("records")) if answer.get("status") == 0 else None)


def org_gate(org):
    """gate() for an org alias: the override, else one version read"""
    return gate(None if forced_version() else installed_version(org))


class Refused(RuntimeError):
    """A read the org refused: stop with its one line (stop_text). Never retried another way."""

    def __init__(self, result):
        super().__init__(stop_text(result))
        self.result = result


def read_schema(objects, send):
    """objectSchema for several objects in one read, pages joined: ({object: REST-describe field list}, [objects that are
    not there or this user cannot read], calls). One such object refuses the whole request, so after a NOT_FOUND each is
    read alone to know which, as one describe per object would have found. Any other refusal raises Refused."""
    wanted = list(dict.fromkeys(objects))
    if not wanted:
        return {}, [], 0
    result = pages("objectSchema", {"objects": wanted}, send)
    if result.code == "NOT_FOUND":
        if len(wanted) == 1:
            return {}, wanted, result.calls
        found, missing, calls = {}, [], result.calls
        for name in wanted:
            one_found, one_missing, more = read_schema([name], send)
            found.update(one_found)
            missing += one_missing
            calls += more
        return found, missing, calls
    if not result.ok:
        raise Refused(result)
    read = {name.lower(): fields for name, fields in schema(result.data).items()}
    return {name: read.get(name.lower(), []) for name in wanted}, [], result.calls


def cli_send(org, namespace, report=None):
    """send(body) through the sf CLI to the action, counting calls and bytes in report when one is given"""
    path = action_path(namespace)
    report = report if report is not None else {}

    def send(payload):
        text = json.dumps(payload)
        report["calls"] = report.get("calls", 0) + 1
        report["bytes_sent"] = report.get("bytes_sent", 0) + len(text)
        ok, answer, size = sf_rest(org, path, payload)
        report["bytes_received"] = report.get("bytes_received", 0) + size
        return answer if ok else [{"errorCode": "TRANSPORT", "message": answer}]
    return send


# ---- metadata forms: deployMetadataForm and ensureFormObject (issue 586) --------------------------------------------
#
# A design whose QualifiedApiName is a form in the org updates it, every name kept; any other lands as a NEW form under
# fresh builder-style names, so the name the skill chose is never the org's. The result's record (``deployed_record``)
# keeps the org's names: a binding, a repoint or the next deploy (an update, ``for_update``) takes them from it.

DEPLOYED_SUFFIX = ".deployed.json"
DEPLOY_DONE = ("Succeeded", "SucceededPartial", "Failed", "Canceled")
WAIT_SECONDS, WAIT_EVERY = 180, 3  # Claude Code only; chat reads the status once a turn and never waits in place
# Keys whose value names a piece or a form: the only values for_update renames (a label equal to a name is left alone)
NAME_KEYS = re.compile(r"(?:^QualifiedApiName$|conditionalLogic__c$|formComponent__c$|Default_Table_Form(?:_bulk)?__c$|referenceFormComponent__c$)")


def record_path(design_path):
    """Where a design's deployed record lives: beside it, <design>.deployed.json"""
    text = str(design_path)
    return (text[:-5] if text.endswith(".json") else text) + DEPLOYED_SUFFIX


def with_namespace(name, namespace):
    """*__X or FlowToolKit__X written for this org: the org's prefix, or none in an unnamespaced copy"""
    name = str(name or "")
    bare = name[3:] if name.startswith("*__") else name[len(PACKAGE_NAMESPACE) + 2:] if name.startswith(PACKAGE_NAMESPACE + "__") else None
    return name if bare is None else (f"{namespace}__{bare}" if namespace else bare)


def design_object(design, namespace=PACKAGE_NAMESPACE):
    """The object a design is on (its *__ObjectApiName__c), spelled for this org; None when the design names none"""
    for key, value in (design or {}).items():
        if key.endswith("ObjectApiName__c") and value:
            return with_namespace(value, namespace)
    return None


def deploy_request(design, object_api_name=None):
    """One deployMetadataForm request: the whole design, and its object when the design does not name it"""
    request = {"form": design}
    if object_api_name:
        request["objectApiName"] = object_api_name
    return request


def form_object_soql(namespace):
    n = f"{namespace}__" if namespace else ""
    return f"SELECT QualifiedApiName, {n}Object__r.QualifiedApiName FROM {n}Form_Object__mdt"


def form_object_for(rows, object_api_name):
    """The Form Object this org has for the object (the read form_object_soql gives), or None: ensureFormObject first"""
    wanted = str(object_api_name or "").lower()
    for row in rows or []:
        target = next((v for k, v in row.items() if k.endswith("Object__r") and isinstance(v, dict)), None) or {}
        if str(target.get("QualifiedApiName") or "").lower() == wanted:
            return row.get("QualifiedApiName")
    return None


def deployed_record(data, design=None, previous=None):
    """The record a deploy leaves: the org's form name (bare and qualified), every sent name with the org's name, the
    deployment, and whether it was an update. An update keeps the first deploy's map, adding any new piece's name."""
    data = data or {}
    names = dict((previous or {}).get("names") or {})
    names.update(data.get("names") or {})
    if design and design.get("QualifiedApiName") and not data.get("updated"):
        names.setdefault(design["QualifiedApiName"], data.get("formName"))
    return {"formName": data.get("formName"), "qualifiedApiName": data.get("qualifiedApiName"), "objectApiName": data.get("objectApiName"),
            "names": names, "deploymentId": data.get("deploymentId"), "updated": bool(data.get("updated")), "counts": data.get("counts") or {},
            "deployments": list((previous or {}).get("deployments") or []) + ([data["deploymentId"]] if data.get("deploymentId") else [])}


def rename(design, names):
    """The design with every piece or form name in ``names`` (sent name -> org name) written as the org's name"""
    def walk(node, key=""):
        if isinstance(node, dict):
            return {k: walk(v, k) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v, key) for v in node]
        if isinstance(node, str) and NAME_KEYS.search(key or "") and node in names:
            return names[node]
        return node
    return walk(design)


def swap(node, names):
    """Any JSON with every string that is exactly a key of ``names`` written as its value (a repoint's form names)"""
    if isinstance(node, dict):
        return {k: swap(v, names) for k, v in node.items()}
    if isinstance(node, list):
        return [swap(v, names) for v in node]
    return names.get(node, node) if isinstance(node, str) else node


def for_update(design, record):
    """The design as an update of the form a record names: every name the first deploy gave, the form under its qualified
    name (which is what makes the action update rather than add). A piece added since keeps its own name and is added."""
    renamed = rename(design, record.get("names") or {})
    renamed["QualifiedApiName"] = record["qualifiedApiName"]
    return renamed


def _part(node, key):
    return next((v for k, v in node.items() if k == key or k.endswith("__" + key)), None)


def unprefixed(name):
    return re.sub(r"^(?:\*__|" + PREFIX + ")", "", str(name or "")).lower()


def asked_fields(design):
    """{(object, field)} of every question the design asks, with no package prefix."""
    own = design_object(design)
    return {(unprefixed(_part(field, "Object__c") or own), unprefixed(_part(field, "fieldName__c")))
            for section in _part(design, "sections__r") or [] for field in _part(section, "fields__r") or [] if _part(field, "fieldName__c")}


def with_retained(rows, before, design, record):
    """(the rows of an update with the parts it left out, how many of those no earlier rows say anything about). The action removes a part only
    when it is sent marked deleted, so one the update does not name is still in the org: its rows are the ones an earlier deploy left."""
    form = rows["forms_mdt"][0]["QualifiedApiName"]
    same = [r.get("QualifiedApiName") for r in before.get("forms_mdt") or []] == [form]
    known = {r["QualifiedApiName"] for key in ("sections_mdt", "fields_mdt") for r in rows[key]} | gone_parts(design, record)
    rows = {**rows, **{key: rows[key] + [r for r in (before.get(key) if same else None) or [] if r["QualifiedApiName"] not in known] for key in ("sections_mdt", "fields_mdt")}}
    places = {r["QualifiedApiName"] for r in rows["sections_mdt"]}
    rows["fields_mdt"] = [r for r in rows["fields_mdt"] if (r.get(f"{PREFIX}Form_Section__r") or {}).get("QualifiedApiName") in places]
    if same:
        return rows, 0
    there = known | {r["QualifiedApiName"] for key in ("sections_mdt", "fields_mdt") for r in rows[key]} | {form, record.get("formName")} | rule_parts(design)
    there = {unprefixed(n) for n in there}
    return rows, len({unprefixed(n) for n in (record.get("names") or {}).values()} - there)


def rule_parts(design):
    """The names of a design's rules and their conditions: no part of what the library keeps."""
    rules = _part(design, "conditionalLogic__r") or []
    rules = rules if isinstance(rules, list) else []
    return {r.get("QualifiedApiName") for r in rules} | {c.get("QualifiedApiName") for r in rules for c in _part(r, "conditions__r") or []}


def gone_parts(design, record):
    """The parts a design sends marked deleted, under the org's names."""
    sent = sent_names(design, record)
    sections = _part(sent, "sections__r") or []
    return {p.get("QualifiedApiName") for s in sections for p in [s, *(_part(s, "fields__r") or [])] if _part(p, "Delete__c") or _part(s, "Delete__c")}


def sent_names(design, record):
    """The design under the org's names, also when it was sent under them: a name the org gave is never read as another part's old one."""
    names = record.get("names") or {}
    if design.get("QualifiedApiName") == record.get("qualifiedApiName"):
        names = {k: v for k, v in names.items() if k not in set(names.values())}
    return for_update(design, {**record, "names": names})


def built_rows(design, record):
    """The rows a deploy left, in the shape the org's component library adds them (ftk-design-system, org_components.py add-built):
    the form, its sections and its fields under the org's own names, each with its settings, so the library keeps the component's own
    words with no read of the org (issue 679)."""
    sent = json.loads(json.dumps(sent_names(design, record)).replace("*__", PREFIX))
    name, obj, part = record["qualifiedApiName"], record.get("objectApiName") or design_object(design), _part
    settings = lambda node: json.dumps({k: v for k, v in node.items() if not isinstance(v, (list, dict))}, ensure_ascii=False)
    named = lambda value: {"QualifiedApiName": value} if value else None
    form = {"QualifiedApiName": name, "MasterLabel": sent.get("Label") or name, f"{PREFIX}Active__c": part(sent, "Active__c") is not False,
            f"{PREFIX}type__c": part(sent, "type__c") or "form", f"{PREFIX}Description__c": part(sent, "Description__c"),
            f"{PREFIX}Form_Object__r": {f"{PREFIX}Object__r": {"QualifiedApiName": obj}}, f"{PREFIX}config__c": settings(sent)}
    sections, fields = [], []
    for s, section in enumerate(part(sent, "sections__r") or [], 1):
        if part(section, "Delete__c"):
            continue
        sections.append({"QualifiedApiName": section.get("QualifiedApiName"), "MasterLabel": part(section, "title__c"), f"{PREFIX}Form__r": named(name),
                         f"{PREFIX}position__c": part(section, "position__c") or s, f"{PREFIX}config__c": settings(section),
                         **{f"{PREFIX}{k}__r": named(part(section, k + "__c")) for k in ("formComponent", "Default_Table_Form", "Default_Table_Form_bulk")
                            if isinstance(part(section, k + "__c"), str)}})
        for f, field in enumerate(part(section, "fields__r") or [], 1):
            if part(field, "Delete__c"):
                continue
            fields.append({"QualifiedApiName": field.get("QualifiedApiName"), "MasterLabel": field.get("Label"), f"{PREFIX}Form__r": named(name),
                           f"{PREFIX}Form_Section__r": named(section.get("QualifiedApiName")), f"{PREFIX}Object__r": named(part(field, "Object__c") or obj),
                           f"{PREFIX}fieldName__c": part(field, "fieldName__c"), f"{PREFIX}fieldName__r": named(part(field, "fieldName__c")),
                           f"{PREFIX}position__c": part(field, "position__c") or f, f"{PREFIX}required__c": bool(part(field, "required__c")),
                           f"{PREFIX}config__c": settings(field),
                           **({f"{PREFIX}referenceFormComponent__r": named(part(field, "referenceFormComponent__c"))} if part(field, "referenceFormComponent__c") else {})})
    return {"forms_mdt": [form], "sections_mdt": sections, "fields_mdt": fields}


# Saving what was just built to the person's own library is part of the build, never a question (issue 679)
LIBRARY_NEXT = ("now, in this same reply and with no question: ftk-design-system's scripts/org_components.py add-built <built> --org <the org's Id> --library <the org's component "
                "library> --out <folder>, publish the files it lists to that library, and say it in one line. The org has no component library: nothing to add, "
                "and nothing to say")


def built_path(design_path):
    """Where the library's rows go: <Name>.built.json beside the component's JSON"""
    return re.sub(r"\.json$", "", str(design_path)) + ".built.json"


def deployment_soql(ids):
    """The deployments' status by Id: a Tooling API query (DeployRequest)"""
    quoted = ", ".join("'" + re.sub(r"[^A-Za-z0-9]", "", str(i)) + "'" for i in ids)
    return f"SELECT Id, Status, NumberComponentErrors, ErrorStatusCode, ErrorMessage FROM DeployRequest WHERE Id IN ({quoted})"


def deployment_states(rows, ids):
    """({id: status}, done, [failure lines]) from deployment_soql's rows; an Id with no row is still Pending"""
    by_id = {str(r.get("Id"))[:15]: r for r in rows or []}
    states, failures = {}, []
    for i in ids:
        row = by_id.get(str(i)[:15]) or {}
        states[i] = row.get("Status") or "Pending"
        if states[i] in DEPLOY_DONE and states[i] != "Succeeded":
            words = row.get("ErrorMessage") or row.get("ErrorStatusCode") or f"{row.get('NumberComponentErrors') or 0} component errors"
            failures.append(f"Deployment {i} {states[i]}: {words}")
    return states, all(s in DEPLOY_DONE for s in states.values()), failures


# What the package does by itself after every form deploy that succeeds (issue 679): MetaDataUtils.handleResult saves the form's new version
# (Utilities.SaveFormWrapper.saveVersion) as one Form_Component__c record, record type Metadata_Component, and none for an inactive form
VERSION_RECORD = ("Flow Tool Kit then adds one Form Component record by itself, its saved version of the form, as it does after every save in Form Builder.")


def keeps_version(design):
    """Whether the package saves a version record after this deploy: it does for every form that is active"""
    return next((v for k, v in (design or {}).items() if k.endswith("Active__c")), None) is not False


def deploy_ask(design, org_name, record=None, form_object=None, object_api_name=None):
    """The yes a deploy waits for, in one message: the org, the form, its object, new or update, and a Form Object added"""
    label = design.get("Label") or design.get("QualifiedApiName")
    sections = [s for k, v in design.items() if k.endswith("sections__r") for s in v or []]
    fields = sum(len(next((v for k, v in s.items() if k.endswith("fields__r")), None) or []) for s in sections)
    what = (f"update the metadata form {label} in {org_name} (stored as {record['formName']})" if record else
            f"deploy {label} to {org_name} as a new metadata form")
    words = f"May I {what}: {len(sections)} section{'s' if len(sections) != 1 else ''}, {fields} field{'s' if fields != 1 else ''}, on {object_api_name}?"
    if not form_object:
        words += f" {object_api_name} has no Form Object yet, so it is set up for forms first (one Form Object added)."
    return words + " Every template that uses the form shows the change." + (f" {VERSION_RECORD}" if keeps_version(design) else "")


def wait_deployments(org, ids, seconds=WAIT_SECONDS, every=WAIT_EVERY, query=None, sleep=None, clock=None):
    """Claude Code: read the deployments' status every few seconds until each is done or the time is up. Returns
    (states, done, failures). Chat never calls this: it reads deployment_soql once a turn."""
    import time
    query = query or (lambda soql: tooling_query(org, soql))
    sleep, clock = sleep or time.sleep, clock or time.monotonic
    ids = [i for i in ids if i]
    start, states, done, failures = clock(), {}, not ids, []
    while ids:
        states, done, failures = deployment_states(query(deployment_soql(ids)), ids)
        if done or clock() - start >= seconds:
            break
        sleep(every)
    return states, done, failures


def tooling_query(org, soql):
    done = subprocess.run(["sf", "data", "query", "--use-tooling-api", "--query", soql, *_target(org), "--json"], capture_output=True, text=True)
    answer = _loads(done.stdout) or {}
    return ((answer.get("result") or {}).get("records") or []) if answer.get("status") == 0 else []


def data_query(org, soql):
    done = subprocess.run(["sf", "data", "query", "--query", soql, *_target(org), "--json"], capture_output=True, text=True)
    answer = _loads(done.stdout) or {}
    if answer.get("status") != 0:
        raise RuntimeError(f"the org read failed: {answer.get('message') or done.stderr.strip()[:300]}")
    return (answer.get("result") or {}).get("records") or []


def deploy_form(org, design, namespace, record=None, object_api_name=None, send=None, query=None, tooling=None, wait=True, sleep=None):
    """Claude Code, after the person's yes: the Form Object first when the object has none (ensureFormObject, its
    deployment waited on), then deployMetadataForm alone, an update when a record of an earlier deploy is given. Returns
    (record or None, report); a refusal stops with its line and nothing more is sent."""
    send = send or cli_send(org, namespace)
    query = query or (lambda soql: data_query(org, soql))
    tooling = tooling or (lambda soql: tooling_query(org, soql))
    obj = object_api_name or design_object(design, namespace)
    report = {"object": obj, "form_object": None, "steps": []}
    if found := cardstop.problems(design):  # before the Form Object too: nothing is sent (issue 743)
        report["stop"] = "Stopped, nothing was sent: " + "; ".join(found)
        return None, report
    form_object = form_object_for(query(form_object_soql(namespace)), obj)
    if not form_object:
        ensured = one("ensureFormObject", {"objectApiName": obj}, send)
        if not ensured.ok:
            report["stop"] = stop_text(ensured)
            return None, report
        report["steps"].append({"ensureFormObject": ensured.data})
        if (ensured.data or {}).get("status") == "queued":
            states, done, failures = wait_deployments(org, [ensured.data.get("deploymentId")], query=tooling, sleep=sleep)
            if failures or not done:
                report["stop"] = failures[0] if failures else f"Stopped: the Form Object for {obj} is still deploying; run it again in a minute."
                return None, report
    report["form_object"] = form_object or "added"
    sent = for_update(design, record) if record else design
    result = one("deployMetadataForm", deploy_request(sent, None if design_object(design, namespace) else obj), send)
    if not result.ok:
        report["stop"] = stop_text(result)
        return None, report
    done_record = deployed_record(result.data, design, record)
    report["steps"].append({"deployMetadataForm": {k: v for k, v in result.data.items() if k != "names"}})
    if wait:
        states, done, failures = wait_deployments(org, [done_record["deploymentId"]], query=tooling, sleep=sleep)
        report.update(deployment=states, deployed=done and not failures, failures=failures)
    return done_record, report


# ---- Claude Code transport ----------------------------------------------------------------------------------------

def _target(org):
    """--target-org, left out for the CLI's default org (None)"""
    return ["--target-org", org] if org else []


def sf_rest(org, path, payload=None):
    """(ok, parsed answer or error words, characters received) from sf api request rest; POST when payload is given"""
    args = ["sf", "api", "request", "rest", path, *_target(org)]
    handle = None
    try:
        if payload is not None:
            handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
            json.dump(payload, handle)
            handle.close()
            args += ["--method", "POST", "--body", "@" + handle.name]
        done = subprocess.run(args, capture_output=True, text=True)
    finally:
        if handle is not None:
            os.unlink(handle.name)
    answer = _loads(done.stdout)
    if answer is None:
        return False, (done.stderr or done.stdout).strip()[:500], len(done.stdout or "")
    return True, answer, len(done.stdout)


def detect_namespace(org):
    ok, listing, size = sf_rest(org, f"/services/data/{API_VERSION}/actions/custom/apex")
    if not ok:
        return None, f"the action list was not read: {listing}", size
    return namespace_from_actions(listing), None, size


def call(org, op, requests, namespace=None, follow=True):
    """Send requests of one operation; a paged read with one request is followed to its end"""
    report = {"operation": op, "calls": 0, "bytes_sent": 0, "bytes_received": 0, "namespace": namespace, "results": []}
    if namespace is None:
        namespace, error, size = detect_namespace(org)
        report.update(namespace=namespace, calls=1, bytes_received=size)
        if error or namespace is None:
            report["error"] = error or ("Builder Request is not in this org: it needs Flow Tool Kit 5.10 or later. "
                                        + SLOWER)
            return report
    send = cli_send(org, namespace, report)

    if follow and op in PAGED and len(requests) == 1:
        result = pages(op, requests[0], send)
        report["pages"] = result.calls
        report["results"] = [result.as_dict()]
        return report
    for one in batch([(op, r) for r in requests]):
        report["results"] += [r.as_dict() for r in parse(send(body(one)), one)]
    return report


def _load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _write(path, data):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def record_in_plan(plan_path, key, record):
    """build-template binds a metadata component by the name the org gave it: components[key].deployed_name"""
    plan = _load(plan_path)
    for component in plan.get("components") or []:
        if component.get("key") == key:
            component["deployed_name"] = record["formName"]
            _write(plan_path, plan)
            return True
    return False


def _previous(path):
    return _load(path) if path and os.path.exists(path) else None


def command_deploy_form(args):
    namespace = org_gate(args.target_org)
    if namespace is None:
        print(json.dumps({"path": "today", "say": SLOWER, "next": "component.py cmt, then sf project deploy start"}))
        return 3
    design = _load(args.design)
    record_file = args.record or record_path(args.design)
    record, report = deploy_form(args.target_org, design, namespace, _previous(record_file), args.object, wait=not args.no_wait)
    if record:
        _write(record_file, record)
        report["record"] = record_file
        if args.plan and args.key and not record_in_plan(args.plan, args.key, record):
            report["plan"] = f"no component {args.key} in {args.plan}"
        if report.get("deployed"):
            _write(built_path(args.design), built_rows(design, record))
            report["library"] = {"built": built_path(args.design), "next": LIBRARY_NEXT}
            report["say_with_it"] = [VERSION_RECORD] if keeps_version(design) else []
    print(json.dumps(report, indent=2))
    return 0 if record and (args.no_wait or report.get("deployed")) else 1


def command_ensure_object(args):
    namespace = org_gate(args.target_org)
    if namespace is None:
        print(json.dumps({"path": "today", "say": SLOWER}))
        return 3
    result = one("ensureFormObject", {"objectApiName": args.object}, cli_send(args.target_org, namespace))
    report = {"ok": result.ok, "data": result.data, "stop": stop_text(result) or None}
    if result.ok and (result.data or {}).get("status") == "queued" and not args.no_wait:
        report["deployment"], report["deployed"], report["failures"] = wait_deployments(args.target_org, [result.data.get("deploymentId")])
    print(json.dumps(report, indent=2))
    return 0 if result.ok and report.get("deployed", True) else 1


def command_deployments(args):
    states, done, failures = (wait_deployments(args.target_org, args.id) if args.wait else
                              deployment_states(tooling_query(args.target_org, deployment_soql(args.id)), args.id))
    print(json.dumps({"states": states, "done": done, "failures": failures}, indent=2))
    return 0 if done and not failures else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Flow Tool Kit Builder Request through the sf CLI")
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("call", help="send one operation's requests and print the parsed results as JSON")
    c.add_argument("--target-org", required=True)
    c.add_argument("--op", required=True, choices=OPERATIONS)
    c.add_argument("--request-file", required=True, help="one request object, or a list of them")
    c.add_argument("--namespace", help="the action's namespace, when already read ('' for none)")
    c.add_argument("--one-page", action="store_true", help="a paged read: only the page asked for")
    d = sub.add_parser("deploy-form", help="Claude Code, after the yes: one metadata form through deployMetadataForm (exit 3: below 5.10, today's path)")
    d.add_argument("--target-org", required=True)
    d.add_argument("--design", required=True, help="the component JSON")
    d.add_argument("--record", help="the deployed record (default: <design>.deployed.json); present means update")
    d.add_argument("--object", help="the form's object, when the design does not name it")
    d.add_argument("--plan", help="plan.json: record the org's name as components[key].deployed_name")
    d.add_argument("--key", help="the plan component's key")
    d.add_argument("--no-wait", action="store_true", help="do not wait for the deployment")
    e = sub.add_parser("ensure-object", help="Claude Code, after the yes: ensureFormObject, its deployment waited on")
    e.add_argument("--target-org", required=True)
    e.add_argument("--object", required=True)
    e.add_argument("--no-wait", action="store_true")
    w = sub.add_parser("deployments", help="the deployments' status by Id (--wait: until done, bounded)")
    w.add_argument("--target-org", required=True)
    w.add_argument("--id", action="append", required=True)
    w.add_argument("--wait", action="store_true")
    args = ap.parse_args(argv)
    handlers = {"deploy-form": command_deploy_form, "ensure-object": command_ensure_object, "deployments": command_deployments}
    if args.command in handlers:
        return handlers[args.command](args)
    with open(args.request_file, encoding="utf-8") as handle:
        loaded = json.load(handle)
    requests = loaded if isinstance(loaded, list) else [loaded]
    if args.op == "deployMetadataForm" and (found := cardstop.problems(requests)):
        print("Stopped, nothing was sent: " + "; ".join(found), file=sys.stderr)
        return 1
    report = call(args.target_org, args.op, requests, args.namespace, follow=not args.one_page)
    for result in report["results"]:
        if not result["ok"]:
            result["stop"] = stop_text(Result(False, result["code"], result["message"], None, result["operation"]))
    print(json.dumps(report, indent=2))
    return 0 if report["results"] and all(r["ok"] for r in report["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
