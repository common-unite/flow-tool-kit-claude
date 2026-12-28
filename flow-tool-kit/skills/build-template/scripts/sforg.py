"""The org, through the Salesforce CLI (`sf`). Every build-template script talks to Salesforce only through this class.

    org = Org("<org-alias>")          # or Org(None) for the CLI's default org
    org.query("SELECT Id FROM Organization")

claude.ai chat has no `sf` CLI: there the build runs as a dry run (--dry-run --chat) that writes the requests, and Claude sends
them one at a time through the Salesforce connector (references/chat-build.md). Python 3 standard library only.

Every call has a time limit (READ_SECONDS, WRITE_SECONDS; FTK_ORG_CALL_SECONDS sets both). A read past it is tried once more; a
second miss, or a write past it, stops the build (OrgTimeout) with words that name the call and what was written before it. A write
is never sent twice: one that did not answer may have been saved. After a stop, every call on that Org stops the same way at once,
so nothing more is read or written, even where a caller would go on without an answer. `step` prints one line per stage of the
build on stderr, so a slow org is never silent.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import subprocess
import sys
import tempfile

_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path.insert(0, _SHARED_LIB)
import builderrequest  # noqa: E402  the shared Builder Request client (issue 585)

READ_SECONDS = 120   # a read answers in seconds; one with no answer in two minutes is tried once more
WRITE_SECONDS = 300  # a save of 200 records, or anonymous Apex that creates components, can be slow; it is never sent twice


class BuildError(RuntimeError):
    """A problem the person must fix; the message says what and how."""


class OrgTimeout(BuildError):
    """The org did not answer a call in time, so the build stopped: which call, and what was written before it."""


SAYING = {"on": False}  # a command's main turns the step lines on; a script that imports the build stays quiet


def step(words: str) -> None:
    """One line on what the build is doing now, on stderr (the report on stdout stays JSON): one per stage, never one per field."""
    if SAYING["on"]:
        print(f"build-template: {words}", file=sys.stderr, flush=True)


def seconds(write: bool) -> float:
    try:
        return float(os.environ["FTK_ORG_CALL_SECONDS"])
    except (KeyError, ValueError):
        return WRITE_SECONDS if write else READ_SECONDS


def short(text: str, most: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= most else text[:most - 3] + "..."


def _target(alias: str | None) -> list[str]:
    return ["-o", alias] if alias else []


def _run(args: list[str], limit: float | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["sf", *args], capture_output=True, text=True, timeout=limit or READ_SECONDS)
    except FileNotFoundError:
        raise BuildError("The Salesforce CLI (sf) is not installed here. In claude.ai chat the connector does it: python3 "
                         f"{pathlib.Path(__file__).resolve().parent / 'buildtemplate.py'} <plan.json> --dry-run --chat --out build-requests.json, which prints each request to send.")


def _sf(args: list[str], limit: float | None = None) -> dict:
    proc = _run([*args, "--json"], limit)
    try:
        payload = json.loads(proc.stdout or "{}")
    except ValueError:
        raise BuildError(f"sf returned non-JSON: {proc.stdout[:300]} {proc.stderr[:300]}")
    if payload.get("status") not in (0, None) or ("result" not in payload and "status" in payload):
        raise BuildError(f"sf {' '.join(args[:3])} failed: {payload.get('message') or payload}")
    return payload.get("result", payload)


class Org:
    def __init__(self, alias: str | None):
        self.alias = alias
        self.written: list[str] = []  # each write the org answered, in the person's words, for a stop's message
        self.stopped: OrgTimeout | None = None
        info = self._call(lambda limit: _sf(["org", "display", *_target(alias)], limit), "the org's details (sf org display)")
        self.version = "v" + str(info.get("apiVersion") or "62.0")
        self.instance_url = str(info.get("instanceUrl") or "").rstrip("/") or None  # the org's web address, for the link to what a build made
        self._describes: dict = {}
        self._builder: list = []  # [namespace or None] once the gate is read: Builder Request's objectSchema, or the REST describe

    def _call(self, send, what: str, write: bool = False):
        """send(limit) within the time limit: a read is tried once more, a write never. A miss stops the build, and every call after."""
        if self.stopped:
            raise self.stopped
        tries = 1 if write else 2
        for attempt in range(1, tries + 1):
            try:
                return send(seconds(write))
            except subprocess.TimeoutExpired:
                if attempt < tries:  # said whether or not the step lines are on: a wait this long is never silent
                    print(f"build-template: the org did not answer {what} within {seconds(write):.0f} s; trying it once more", file=sys.stderr, flush=True)
        if write:
            said = (f"The org did not answer {what} within {seconds(write):.0f} s, so the build stopped and did not send it again: it may or "
                    "may not have been saved. Read the org before running the build again.")
        else:
            said = f"The org did not answer {what} within {seconds(write):.0f} s, twice, so the build stopped."
        said += f" Written before it stopped: {'; '.join(self.written)}." if self.written else " Nothing was written to the org."
        self.stopped = OrgTimeout(said)
        raise self.stopped

    def query(self, soql: str) -> list[dict]:
        return self._call(lambda limit: _sf(["data", "query", *_target(self.alias), "-q", soql], limit), f"the query {short(soql)}").get("records", [])

    def tooling_query(self, soql: str) -> list[dict]:
        return self.tooling_result(soql).get("records", [])

    def tooling_result(self, soql: str) -> dict:
        """A Tooling query's whole result, with totalSize and done, for a read that has to know whether it got every row."""
        return self._call(lambda limit: _sf(["data", "query", *_target(self.alias), "--use-tooling-api", "-q", soql], limit),
                          f"the Tooling query {short(soql)}")

    def rest(self, method: str, path: str, body=None) -> object:
        args = ["api", "request", "rest", f"/services/data/{self.version}{path}", *_target(self.alias), "--method", method]
        if body is not None:
            args += ["--body", json.dumps(body)]
        write = method != "GET"
        proc = self._call(lambda limit: _run(args, limit), f"{method} {short(path)}", write)
        out = (proc.stdout or "").strip()
        try:
            result = json.loads(out) if out else None
        except ValueError:
            raise BuildError(f"{method} {path}: {out[:400]} {proc.stderr[:300]}")
        if proc.returncode != 0:
            raise BuildError(f"{method} {path}: {out[:400]}")
        if write and not path.startswith("/composite/sobjects"):  # save and delete say what they wrote themselves
            self.written.append(f"{method} {short(path, 80)}")
        return result

    def builder(self) -> str | None:
        """The Builder Request action's namespace on Flow Tool Kit 5.10 or later (one version read a run), None below it or
        when the version is not read: then every read stays on today's path."""
        if not self._builder:
            version = None
            if not builderrequest.forced_version():
                try:
                    version = builderrequest.version_from_rows(self.tooling_query(builderrequest.VERSION_SOQL))
                except OrgTimeout:
                    raise
                except BuildError:
                    version = None
            self._builder.append(builderrequest.gate(version))
        return self._builder[0]

    def action(self, body: dict) -> object:
        """One Builder Request call (a read: POST is the action's verb, nothing is written), within the read time limit."""
        args = ["api", "request", "rest", builderrequest.action_path(self.builder()), *_target(self.alias), "--method", "POST", "--body", json.dumps(body)]
        proc = self._call(lambda limit: _run(args, limit), f"Builder Request {body['inputs'][0]['operation']}")
        try:
            return json.loads(proc.stdout or "null")
        except ValueError:
            return [{"errorCode": "UNREADABLE", "message": (proc.stdout or proc.stderr or "")[:300]}]

    def schema(self, objects) -> None:
        """Read the fields of objects not read yet, several in one objectSchema read on 5.10 (pages joined), one REST describe
        each below it. An object that is not there, or that this user cannot read, has no fields ([]), as the describe gives."""
        wanted = [o for o in dict.fromkeys(objects) if o not in self._describes]
        if not wanted:
            return
        if self.builder() is None:
            for sobject in wanted:
                try:
                    self._describes[sobject] = self.rest("GET", f"/sobjects/{sobject}/describe")["fields"]
                except OrgTimeout:
                    raise
                except BuildError:
                    self._describes[sobject] = []
            return
        try:
            found, missing, _ = builderrequest.read_schema(wanted, self.action)
        except builderrequest.Refused as refused:
            raise BuildError(str(refused))
        self._describes.update(found)
        self._describes.update({sobject: [] for sobject in missing})

    def prefetch(self, objects) -> None:
        """On 5.10, the fields of every object a stage will ask about in one objectSchema read; below it nothing is read
        ahead, so today's path makes the same describes it always made."""
        if self.builder() is not None:
            self.schema(objects)

    def describe(self, sobject: str) -> list[dict]:
        """The object's field describes the running user can see (empty when the object is not there): name, label, type,
        length and picklistValues, the keys every caller reads, whichever path read them."""
        self.schema([sobject])
        return self._describes[sobject]

    def fields(self, sobject: str) -> set[str]:
        """Every field API name the running user can see on an object (empty set when the object is not there)."""
        return {f["name"] for f in self.describe(sobject)}

    def picklist_values(self, sobject: str, field: str) -> set[str] | None:
        """The active values of a picklist field, or None when the field is not there."""
        for f in self.describe(sobject):
            if f["name"] == field:
                return {v["value"] for v in f.get("picklistValues") or [] if v.get("active", True)}
        return None

    def apex(self, code: str) -> dict:
        """Run anonymous Apex; raise BuildError with the compile problem or the exception message (the package's own text)."""
        with tempfile.NamedTemporaryFile("w", suffix=".apex", prefix="buildtemplate-", delete=False) as handle:
            handle.write(code)
        try:
            proc = self._call(lambda limit: _run(["apex", "run", "--file", handle.name, *_target(self.alias), "--json"], limit),
                              "anonymous Apex (sf apex run)", write=True)
        finally:
            os.unlink(handle.name)
        try:
            payload = json.loads(proc.stdout or "{}")
        except ValueError:
            raise BuildError(f"sf apex run returned non-JSON: {proc.stdout[:300]} {proc.stderr[:300]}")
        result = payload.get("result") or {}
        if result and not result.get("compiled", True):
            raise BuildError(f"Apex did not compile: {result.get('compileProblem')}")
        if not result or not result.get("success"):
            raise BuildError(result.get("exceptionMessage") or payload.get("message") or "anonymous Apex failed")
        self.written.append("anonymous Apex that ran")
        return result

    def save(self, method: str, records: list[dict]) -> list[str]:
        """POST (create) or PATCH (update) records in chunks of 200, all or nothing per chunk."""
        ids = []
        for start in range(0, len(records), 200):
            chunk = records[start:start + 200]
            result = self.rest(method, "/composite/sobjects", {"allOrNone": True, "records": chunk})
            failed = [r for r in result or [] if not r.get("success")]
            if failed:
                # With allOrNone, every record but the bad one reports a rollback; report the real errors first.
                real = [r for r in failed if any(e.get("statusCode") != "ALL_OR_NONE_OPERATION_ROLLED_BACK" for e in r.get("errors") or [])]
                raise BuildError(f"{method} failed: {json.dumps(real or failed)[:800]}")
            ids += [r.get("id") for r in result]
            kinds = sorted({str((r.get("attributes") or {}).get("type") or "record") for r in chunk})
            self.written.append(f"{'created' if method == 'POST' else 'updated'} {len(chunk)} {', '.join(kinds)} record{'s' if len(chunk) != 1 else ''}"
                                + (f" ({', '.join(filter(None, ids[start:start + 3]))}{', ...' if len(chunk) > 3 else ''})" if method == "POST" else ""))
        return ids

    def delete(self, ids: list[str]) -> None:
        for start in range(0, len(ids), 200):
            # The CLI rejects a DELETE without a body, hence the empty raw one.
            chunk = ids[start:start + 200]
            result = self.rest("DELETE", "/composite/sobjects?allOrNone=true&ids=" + ",".join(chunk), {"mode": "raw", "raw": ""})
            failed = [r for r in result or [] if not r.get("success")]
            if failed:
                raise BuildError(f"DELETE failed: {json.dumps(failed)[:800]}")
            self.written.append(f"deleted {len(chunk)} record{'s' if len(chunk) != 1 else ''}")


class OneRead:
    """The org while one question is made (issue 701): nothing is written before its yes, so a read asked twice is sent once, and every line
    of the question is from the same answer. Everything else is the org's own."""

    def __init__(self, org):
        self._org, self._had = org, {}

    def __getattr__(self, name):
        return getattr(self._org, name)

    def _once(self, key: tuple, read):
        if key not in self._had:
            self._had[key] = read()
        return copy.deepcopy(self._had[key])

    def query(self, soql: str) -> list[dict]:
        return self._once(("query", soql), lambda: self._org.query(soql))

    def rest(self, method: str, path: str, body=None) -> object:
        return self._once((method, path), lambda: self._org.rest(method, path)) if method == "GET" else self._org.rest(method, path, body)


def quoted(values) -> str:
    """A SOQL IN list: 'a','b'. Single quotes in a value are escaped."""
    return ",".join("'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'" for v in values)
