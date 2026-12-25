"""Whether a saved answer of a connector, or of the sf CLI, is a whole one: the one test every read the email scripts take goes through (issue 732).

An answer that is an error, one page of several, a count that does not match its rows (none among them), rows of another object, or another record than the one asked
for is no answer, and is never taken for "none". A bare list of rows, as a person or a script puts it down, says nothing of pages: its rows are looked at all the same.
Python 3 standard library only."""
from __future__ import annotations

import json
import re

INSIDE = ("body", "result", "results")
STATUS = ("status_code", "statusCode", "status", "httpStatus", "httpStatusCode", "http_status")
ONE_ID = re.compile(r"\bWHERE Id = '(\w+)'\s*(?:LIMIT 1)?$", re.I)


def same_id(one, other) -> bool:
    """One record, by either spelling of its Id: 15 characters, or 18 with the three that only say which are capitals."""
    a, b = str(one or ""), str(other or "")
    return all(re.fullmatch(r"[A-Za-z0-9]{15}(?:[A-Za-z0-9]{3})?", x) for x in (a, b)) and a[:15] == b[:15] and (len(a) != len(b) or a == b)


def object_of(soql: str) -> str:
    """The object a query reads: the FROM that is in no bracket."""
    text, was = re.sub(r"'(?:[^'\\]|\\.)*'", "''", soql), None
    while text != was:
        text, was = re.sub(r"\([^()]*\)", " ", text), text
    found = re.search(r"\bFROM\s+(\w+)", text, re.I)
    return found[1] if found else ""


def of_several(node: dict) -> bool:
    """Whether a list the org gave is not all of it."""
    total, rows = node.get("totalSize"), node.get("records")
    count = int(total) if not isinstance(total, bool) and re.fullmatch(r"\d+", str(total)) else None
    return node.get("done") in (False, "false") or bool(node.get("nextRecordsUrl")) or count is not None and count != len(rows if isinstance(rows, list) else [rows] if rows else [])


def whole(answer, soql: str = "", keys=(), of: str = "") -> tuple[list[dict] | None, str]:
    """(its rows, "") or (None, what is wrong with it). `soql`: the read it answers, for the object and the one record it asks for; `of`: that object, where no query is
    at hand; `keys`: what every row has to have."""
    while True:
        if isinstance(answer, str) and answer.strip()[:1] in ("{", "["):
            try:
                answer = json.loads(answer)
            except ValueError:
                return None, "it is no JSON"
        if not isinstance(answer, dict):
            break
        said = [int(answer[k]) for k in STATUS if not isinstance(answer.get(k), bool) and re.fullmatch(r"\d+", str(answer.get(k)))] if "attributes" not in answer and "Id" not in answer else []
        if any(s and not 200 <= s < 300 for s in said) or any(answer.get(k) for k in ("errorCode", "error", "errors")) or answer.get("success") is False or answer.get("isSuccess") is False:
            return None, "it is an error"
        inside = next((k for k in INSIDE if k in answer), None)
        if "records" in answer or inside is None:
            break
        answer = answer[inside]
    rows = answer
    if isinstance(answer, dict) and "records" in answer:
        rows = [answer["records"]] if isinstance(answer["records"], dict) else answer["records"]
        if isinstance(rows, list) and of_several(answer):
            return None, "it is one page of several, or its count is not the number of its rows"
    elif isinstance(answer, dict) and any(k in answer for k in ("Id", "attributes", "Metadata", "QualifiedApiName")):
        rows = [answer]
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return None, "it is no list of rows"
    if any(r.get("errorCode") or r.get("error") for r in rows):
        return None, "it is an error"
    if any(isinstance(v, dict) and "records" in v and of_several(v) for r in rows for k, v in r.items() if k != "Definition"):  # that one is an answer of its own, put beside the flow (staffflow.defined)
        return None, "a list inside a row is one page of several"
    wanted = of or object_of(soql)
    others = {str(r["attributes"]["type"]) for r in rows if isinstance(r.get("attributes"), dict) and r["attributes"].get("type")} if wanted else set()
    if strange := sorted(t for t in others if t.casefold() != wanted.casefold()):
        return None, f"its rows are of {', '.join(strange)}, not {wanted}"
    if (one := ONE_ID.search(soql)) and not all(same_id(r.get("Id"), one[1]) for r in rows):
        return None, f"it is not the record that was asked for, {one[1]}"
    if missing := [k for k in keys if any(r.get(k) is None for r in rows)]:
        return None, f"a row has no {' and no '.join(missing)}"
    return rows, ""


WHO = "who_reads"  # the name the user's own is asked under in the first read of the org


def read(cb, answer, soql: str = "") -> list[dict]:
    """The rows of an answer a chat saved: chatbuild's own rules, with its own words for each, and then these. Every reader of this skill goes through here."""
    if '"uiapi"' in json.dumps(answer):  # the org and who reads it, in one answer
        import whichorg  # build-template's, found with chatbuild
        if row := whichorg.row(answer, WHO):
            return [row]
    rows = cb.answer_rows(answer)
    _, why = whole(answer, soql)
    if why:
        raise cb.BuildError(f"What came back for a read of the org is no whole answer ({why}), so nothing is sent on it. Run that very read again, and save the whole of what it gives")
    return rows


def reader(cb):
    """chatbuild's reader of saved answers, with every answer looked at here first."""
    class Checked(cb.RowsOrg):
        def look_up(self, name: str, how: dict, take=None) -> list[dict]:
            return super().look_up(name, how, take or (lambda answer: read(cb, answer, how.get("soql") or "")))
    return Checked


def expected(cb, state: dict, step: str) -> str | None:
    """The query a step of a requests file reads with, or one like it that names the object; None where the step is a change."""
    if step == "org":
        return "FROM AggregateResult"  # asked under a name of its own (chatbuild.org_ask), so its row is one of a grouped read
    if step in ("emails/read", "who/read"):
        return "FROM " + ("EmailTemplate" if step == "emails/read" else "PermissionSet")
    request = next((r for r in state.get("requests") or [] if r["step"] == step), None)
    if request is None:
        return ""
    if request["kind"] == "read":
        return request.get("soql") or cb.apart(str(request.get("path") or "")).get("soql") or ""
    return "" if state.get("comparing") else None


def not_whole(cb, state: dict, given: dict) -> dict:
    """{step: why} for each read among these answers that chatbuild would take and that is no whole one. They are dropped, so the very read is given out again."""
    out = {}
    for step, answer in given.items():
        if step == "org" and '"uiapi"' in json.dumps(answer):
            continue  # the org and the user in one answer, which is no list of rows: build-template's whichorg.py reads it (issue 773)
        soql = expected(cb, state, step) if step != "skills" else None
        if soql is None:
            continue
        try:
            cb.answer_rows(answer)
        except cb.BuildError:
            continue  # chatbuild says what is wrong, and stops or asks again by its own rules
        if why := whole(answer, soql)[1]:
            out[step] = why
    for step in out:
        given.pop(step)
    return out
