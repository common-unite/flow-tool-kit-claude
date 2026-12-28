"""A form no design canvas has, read out of the org whole: its one template, then every page and every section of it (issue 740, for changeform.py --form "<name>" --canvas none).

It used to read the templates, pages and sections of every form of nearly that name, 200 rows of each, and hand that on as the form. Now the template is found first, by its
name, and asked about when there are two. Then its own pages and sections are counted and read, 200 rows at a time (all FIELDS(ALL) gives), until there are as many as the org
counts. Only then is the form handed on, in one file. Nothing here reads the org: it prints each read, and takes its answer by the same rule as a change's (changeanswers.py).
Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import shlex

import changeanswers
import changefind
import chatbuild as cb

MOST = 200  # the rows FIELDS(ALL) gives to one read
AT = "_org-form"  # the folder, beside _forms: the answers, and the form once it is whole
WHOLE = "org-form.json"
BATCHES = 5  # of a name's forms: with more than that a longer name is asked for


def by_name(name: str, after: str = "") -> str:
    """The templates whose name has every word of it."""
    like = " AND ".join("Name LIKE '%" + w.replace("\\", "\\\\").replace("'", "\\'").replace("%", "\\%").replace("_", "\\_") + "%'" for w in changefind.words(name)[:6])
    like = " AND ".join(x for x in (like, f"Id > '{after}'" if after else "") if x)
    return f"SELECT Id, Name, CreatedDate, LastModifiedDate FROM {cb.TEMPLATE}{f' WHERE {like}' if like else ''} ORDER BY Id LIMIT {MOST}"


OF = {cb.PAGE: f"{cb.N}Form_Template__c", cb.SECTION: f"{cb.N}Form_Template_Page__r.{cb.N}Form_Template__c"}


def counted(obj: str, template: str) -> str:
    return f"SELECT COUNT() FROM {obj} WHERE {OF[obj]} = '{template}'"


def batch(obj: str, template: str, after: str = "") -> str:
    return f"SELECT FIELDS(ALL) FROM {obj} WHERE {OF[obj]} = '{template}'{f' AND Id > {chr(39)}{after}{chr(39)}' if after else ''} ORDER BY Id LIMIT {MOST}"


def whole(statuses, value, count: bool) -> dict | None:
    """An answer to a read of rows in the one shape it is used in, {"records", "totalSize"}, whichever way the connector gave it: with an envelope, as the rows alone (an empty list is
    no row), and a count as its number. None: it is no answer. A count that is not said is -1: a list of rows with none in it says nothing of how many there are."""
    if not cb.worked(statuses) or isinstance(value, bool):
        return None
    if count and str(value).strip().isdigit():
        return {"records": [], "totalSize": int(value)}
    if isinstance(value, list):
        value = {"records": value}
    if not isinstance(value, dict) or not isinstance(value.get("records", [] if count and "totalSize" in value else None), list):
        return None
    rows, many = value.get("records") or [], value.get("totalSize")
    if any(not isinstance(r, dict) or "errorCode" in r for r in rows):
        return None
    if count and len(rows) == 1 and len(numbers := [v for v in rows[0].values() if isinstance(v, int) and not isinstance(v, bool)]) == 1:
        many = numbers[0]
    known = isinstance(many, int) and not isinstance(many, bool)
    return {"records": rows, "totalSize": many if known else -1 if count else len(rows)}


class Reads:
    """The answers so far, and the reads that are still to be made."""

    def __init__(self, folder: pathlib.Path):
        self.at, self.left = folder / "plan.json", []

    def value(self, soql: str):
        """What the org said to this read; None when it was not asked yet, which it then is."""
        data = changeanswers.accepted(self.at, cb.row_key(soql))
        value = whole(*cb.opened(data.decode("utf-8-sig")), "COUNT()" in soql) if data is not None else None
        if value is None:
            self.left.append(soql)
        return value

    def count(self, obj: str, template: str) -> int | None:
        """How many there are; -1 when the org answered and its answer does not say."""
        value = self.value(counted(obj, template))
        return None if value is None else value["totalSize"]

    def named(self, name: str) -> list | None:
        """Every template the name may mean, to the last one: one that fits among the first two hundred is no only one."""
        rows, after = [], ""
        for _ in range(BATCHES):
            value = self.value(by_name(name, after))
            if value is None:
                return None
            new = [r for r in value["records"] if str(r.get("Id") or "") > after]
            rows, after = [*rows, *new], str(new[-1]["Id"]) if new else after
            if not new or len(value["records"]) < MOST and value["totalSize"] <= len(value["records"]):
                return rows
        raise changeanswers.ToFix(f"{len(rows)} forms or more have those words in their names. Ask for the form's whole name, in one line, and end the turn; then run the first command of this with it")

    def all(self, obj: str, template: str) -> list | None:
        """Every row, in batches that each start after the last Id of the one before: a batch with fewer rows than were asked for is no sign of the end, the count is."""
        many, rows, after = self.count(obj, template), [], ""
        while many is None or many < 0 or len(rows) < many or not after and many:
            value = self.value(batch(obj, template, after))
            if value is None:
                return None
            new = [r for r in value["records"] if isinstance(r, dict) and str(r.get("Id") or "") > after]
            if not new:
                break
            rows, after = [*rows, *new], str(new[-1]["Id"])
        if many is not None and many >= 0 and (len(rows) != many or len({r["Id"] for r in rows}) != many):
            raise changeanswers.ToFix(f"The org counts {many} of the form's {'pages' if obj == cb.PAGE else 'sections'}, and {len(rows)} came: the form is not whole, so nothing is handed on. It may have been "
                                      "changed while it was read. Run the first command of this once more")
        return rows if many is not None else None


def find(name: str, record: str | None, source: str | None, command: str) -> list[str]:
    """What to print: the reads that are left, a question, or the file the whole form is in."""
    folder = pathlib.Path.cwd() / AT
    folder.mkdir(exist_ok=True)
    reads = Reads(folder)
    goes_on = record and source is None and cb.row_key(by_name(name)) in (changeanswers.state(reads.at).get("saved") or {})  # they said which of those it is: what was read then is not read again
    if source is None and not goes_on:
        changeanswers.fresh(reads.at, [])
        (folder / WHOLE).unlink(missing_ok=True)
    elif source is not None:
        left, wrong = changeanswers.take(reads.at, source)
        if left:
            return [*wrong, _ask([r for r in changeanswers.state(reads.at).get("reads") or [] if r["key"] in left], command)]
    rows = None if record else reads.named(name)
    organization = reads.value(cb.ORGANIZATION)
    if rows is not None:
        fits = changefind.fitting(name, rows, lambda r: {"template": r})
        if not fits:
            return ["No form in the org has that name either. Say so in one line, and ask what it is called there."]
        if len(fits) > 1:
            return ["Several forms in the org could be meant. Ask which, in one line, with what is said of each, and end the turn; then run the command under theirs, as it is:",
                    *(f"- {r.get('Name')}, made {str(r.get('CreatedDate'))[:10]}, last changed {str(r.get('LastModifiedDate') or r.get('CreatedDate'))[:10]}, its record {r['Id']}:\n{command} --record {r['Id']}" for r in fits)]
        record = fits[0]["Id"]
    if record:
        own = reads.value(f"SELECT FIELDS(ALL) FROM {cb.TEMPLATE} WHERE Id = '{record}' LIMIT 1")
        pages, sections = reads.all(cb.PAGE, record), reads.all(cb.SECTION, record)
    if reads.left:
        asked = [{"key": cb.row_key(q), "method": "GET", **cb.apart(cb.get(q))} for q in dict.fromkeys(reads.left)]
        changeanswers.asked(reads.at, asked, {})
        return ["No canvas has this form, so the org's own copy is read.", _ask(asked, f"{command}{f' --record {record}' if record else ''}")]
    if len(own["records"]) != 1:
        return [f"The org has no form with the record {record}. Say so in one line, and ask which form is meant."]
    if {r.get(cb.N + "Form_Template_Page__c") for r in sections} - {p["Id"] for p in pages}:
        return ["A section of this form is on a page that did not come: the form is not whole, so nothing is handed on. Run the first command of this once more."]
    (folder / WHOLE).write_text(json.dumps({"organization": organization["records"], "template": own["records"][0], "pages": pages, "sections": sections}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    changeanswers.over(reads.at)
    return [f"The form is whole, as the org counts it: 1 template, {len(pages)} page(s), {len(sections)} section(s), in {folder / WHOLE} (its keys: template, pages, sections, each row as the org has it).",
            "It is brought into a design as any form in the org is: form-migrate's references/sources/formtemplate.md (that file has its first reads), form-design draws it, and the change goes through "
            "this command. Never write to the form directly."]


def _ask(reads: list, command: str) -> str:
    return (json.dumps({"reads": reads}, indent=1, ensure_ascii=False) + "\nRun every read above in one message, as parallel tool calls, each once, " + cb.HOW_READ + ". Then this one command, a line for each answer: its key, then the "
            f"file the app saved it in, or the answer itself when it came back in the chat:\n{command} --answers - <<'ROWS'\n" + "\n".join(f"{r['key']} <the file, or the answer as it came>" for r in reads) + "\nROWS")
