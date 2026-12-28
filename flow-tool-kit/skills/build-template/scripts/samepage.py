"""Which page of the form in the org is which page of the design (issue 830).

A page was known by its number. A new page put before the others made every page after it another one: each record got the next page's words, its sections stayed behind on it, and people were asked the
same questions twice. A page is what it holds now. Its number only says where it stands, so it comes last.

    known(plan)                  {a record: where the design has it now}, of each page and section the last build left in the plan and the design says the same of
    matched(pages, there, plan)  the record of each page of the design, or None for a new one
    after_the_rest(...)          the pages the design no longer has, put after its own: two pages with one number are put in order by Flow Tool Kit, and not as the design has them

Salesforce moves no section to another page (Form_Template_Page__c is a master-detail that cannot be reparented), so a page and its sections are one thing here, and formchange.kept_with goes on inside it.
Python 3 standard library only.
"""
from __future__ import annotations

import chatbuild as cb

N = cb.N
KEY, LABEL, PAGE_OF = f"{N}ExternalId__c", f"{N}Page_Label__c", f"{N}Form_Template_Page__c"
TITLED, ENOUGH = 1.5, 0.5  # a page's own title counts as a section and a half, and half a section is the least that makes two pages one


def _short(value) -> str:
    return str(value or "")[:15]


def _place(row: dict) -> tuple:
    return float(row.get(cb.PLACE) or 0), str(row["Id"])


def _title(record: dict) -> str:
    return " ".join(str(record.get(LABEL) or "").split()).casefold()


def known(plan: dict | None) -> dict:
    import asbuilt
    was = ((plan or {}).get("build") or {}).get("as_built")
    if not isinstance(was, dict) or not was:
        return {}
    at: dict = {}
    for step, of in asbuilt.says(plan).items():
        at.setdefault(of, []).append(step)
    return {_short(record): steps[0] if len(steps := at.get(kept[1]) or []) == 1 else None for record, kept in was.items()}


def _held(rows: list, sections: list, n: int, is_at: dict) -> tuple[float, int]:
    """(how much of a page's sections, each once, is on this record's page, how many of the record's would be left on it)."""
    import formchange
    pairs = sorted(((1.0 if is_at.get(_short(r["Id"])) == f"page:{n}/section:{m}" else min(1.0, formchange._alike(r, s) / 2), a, m) for a, r in enumerate(rows) for m, s in enumerate(sections, 1)), reverse=True)
    score, of, to = 0.0, set(), set()
    for much, a, m in pairs:
        if much and a not in of and m not in to:
            score, of, to = score + much, of | {a}, to | {m}
    return score, len(rows) - len(sections)


def matched(pages: list, there: dict, plan: dict | None = None, resuming: bool = False) -> list:
    """pages: [(the page's record, [its sections' records])] of the design. there: {"pages": [rows], "sections": [rows]}. A page of somebody's own, with no key of ours, is never one of the design's.
    What the last build left says it first, then its title and what is on it, then its number, where nothing of another page would be left on it. resuming: a form that was never finished is as its
    own build named it, by the keys it wrote, and the page Flow Tool Kit made may be there still, not filled."""
    rows = sorted(there.get("pages") or [], key=_place)
    if resuming:
        by_key = {r[KEY]: r for r in rows if r.get(KEY)}
        first = next((r for r in sorted(rows, key=lambda r: r["Id"]) if not r.get(KEY)), None)
        return [by_key.get(page.get(KEY)) or (first if not n else None) for n, (page, _) in enumerate(pages)]
    is_at, out, used = known(plan), [None] * len(pages), set()
    on = {_short(r["Id"]): sorted((s for s in there.get("sections") or [] if _short(s.get(PAGE_OF)) == _short(r["Id"])), key=_place) for r in rows}
    said, last = [], []
    for a, row in enumerate(rows, 1):
        for n, (page, sections) in enumerate(pages, 1) if row.get(KEY) else ():
            score, over = _held(on[_short(row["Id"])], sections, n, is_at)
            score += TITLED * bool(_title(row) and _title(row) == _title(page)) + ENOUGH * (is_at.get(_short(row["Id"])) == f"page:{n}")
            said += [(-score, abs(a - n), a, n)] if score >= ENOUGH else []
            last += [(0, 0, a, n)] if a == n and over <= 0 and (not is_at or _short(row["Id"]) in is_at) else []
    for *_, a, n in [*sorted(said), *last]:
        if out[n - 1] is None and a not in used:
            out[n - 1] = rows[a - 1]
            used.add(a)
    return out


def after_the_rest(requests: list, ids: dict, left: list, there: list) -> list:
    """The requests, with each page that stays and that the design no longer has after the design's own, under a key of its new place. One that is after them already is left alone,
    and so is a page of somebody's own that has no number, or one after theirs."""
    held, writes = cb.held_rows(there), [n for n, r in enumerate(requests) if r.get("object") == cb.PAGE and r["kind"] != "read"]
    more, place, taken = [], len(writes), {requests[n]["body"].get(KEY) for n in writes}
    past = len(writes) + len(held)  # a number no page has while they are written one after another: with one of theirs, it would go before that page
    for x in sorted((x for x in left if x["what"] == "page"), key=lambda x: _place({**cb.row_of(held, x["id"]), "Id": x["id"]})):
        row, step = cb.row_of(held, x["id"]), f"page:stays:{x['id']}"
        if not row.get(KEY) and not 0 < float(row.get(cb.PLACE) or 0) <= len(writes):
            continue
        place = max(place + 1, int(float(row.get(cb.PLACE) or 0)))
        if not more and float(row.get(cb.PLACE) or 0) == place and row.get(KEY) not in taken:
            continue
        ids[step], key = x["id"], str(row.get(KEY) or "").rpartition(":p")[0]
        more.append({**cb.write(step, cb.PAGE, {cb.PLACE: past + place, **({KEY: f"{key}:p{place}"} if key else {})}, f"The page {x.get('title') or 'untitled'}: it stays, after the pages of the design.", step),
                     "together": "pages", "fix": True})
    return [*requests[:writes[-1] + 1], *more, *requests[writes[-1] + 1:]] if more else requests
