"""What each form this plugin built or changed asks, kept with the form in the org's component library (issue 770).

The library listed a form with its pages and its sections' titles, and nothing it asks, so the next chat looked through past chats for it. A sync does not read each section's own settings (they are
most of the size of an org), so the questions come from the design a build or a change was made from, and a later sync keeps them for the sections that are still there.

    of_section  a drawn section's questions, as they are kept: {"label", "field", "object", "control", "required"}
    on_form     the same on every section of a form's row, by their place
    carried     a sync's own rows with the questions of the sections that did not change since
    load        the forms of a library's folders
    asked_as    {object: {field: [the words its questions had]}}: a field's label is cut to 40 characters, and a form asks in its own words
    related     the forms a request seems to be about, with their questions, as the read prints them

Python 3 standard library only. Reads no org."""
from __future__ import annotations

import json
import pathlib
import re

import fieldmeaning

N = "FlowToolKit__"
FORMS, TABLE = "project/org-forms.json", N + "Form_Template__c"
MOST, NAMED = 2, 40  # forms the read prints, and questions of one
COMMON = set("form forms application request registration sign signup up new the a an of for our your my and in to survey salesforce need we page one it with by is that this copy organization".split())


def _object(name) -> str:
    name = str(name or "Form_Submission__c").replace("*__", N)
    return N + name if name in ("Form_Submission__c", "Form_Template__c") else name


def of_section(section: dict, component: dict | None = None) -> list[dict]:
    out, of = [], (component or {}).get("object") or section.get("object")
    for field in section.get("fields") or []:
        for f in [field, *((field.get("repeater") or {}).get("columns") or [])]:
            name = str(f.get("field") or "").replace("*__", N)
            if name and name != "Id":
                label = " ".join(re.sub(r"<[^>]+>", " ", str(f.get("label") or "")).split())
                out.append({"label": label, "field": name, "object": _object(f.get("object") or field.get("object") or of), "control": f.get("control"), "required": bool(f.get("required"))})
    return out


def by_place(plan: dict) -> dict:
    """{(page, section): its questions}, both counted from 1, as a build's steps name them. A reused component's are its own, and the library has them with it."""
    components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}
    return {(p, s): asks for p, page in enumerate(plan.get("pages") or [], 1) for s, section in enumerate(page.get("sections") or [], 1)
            if (components.get(section.get("component")) or {}).get("decision") != "reuse" and (asks := of_section(section, components.get(section.get("component"))))}


def on_form(row: dict, plan: dict) -> dict:
    asks = by_place(plan)
    return {**row, "pages": [{**page, "sections": [{**s, "questions": asks[(p, n)]} if (p, n) in asks else s for n, s in enumerate(page.get("sections") or [], 1)]}
                             for p, page in enumerate(row.get("pages") or [], 1)]}


def carried(rows: list, before: list) -> list:
    """rows: the forms as the org has them now. A section keeps its questions while its page, title, kind and component are what they were. Several that are alike in all of that, two with no title on one
    page, keep them by their order, and none does when there are more or fewer of them than before: which is which is not known."""
    def alike(form: dict) -> dict:
        out: dict = {}
        for page in form.get("pages") or []:
            for s in page.get("sections") or []:
                out.setdefault((page.get("label"), s.get("title"), s.get("kind"), s.get("component")), []).append(s)
        return out

    was, out = {str(f.get("Id"))[:15]: alike(f) for f in before}, []
    for form in json.loads(json.dumps(rows)):
        then = was.get(str(form.get("Id"))[:15]) or {}
        for key, sections in alike(form).items():
            if len(then.get(key) or []) == len(sections):
                for s, old in zip(sections, then[key]):
                    s.update({"questions": old["questions"]} if old.get("questions") else {})
        out.append(form)
    return out


def load(folders) -> list[dict]:
    for folder in folders or []:
        try:
            doc = json.loads((pathlib.Path(folder) / FORMS).read_text(encoding="utf-8"))
            return [f for f in doc["tables"][TABLE] if isinstance(f, dict)]
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return []


def _questions(form: dict):
    for page in form.get("pages") or []:
        for section in page.get("sections") or []:
            for q in section.get("questions") or []:
                yield section, q


def asked_as(forms: list) -> dict:
    out: dict = {}
    for form in forms:
        for _, q in _questions(form):
            words = out.setdefault(q["object"], {}).setdefault(q["field"], [])
            if q.get("label") and q["label"] not in words:
                words.append(q["label"])
    return out


def _words(text) -> set:
    return {w for w in fieldmeaning.words(str(text or "")) if len(w) > 2 and w not in COMMON and not w.isdigit()}


def related(forms: list, said: str) -> list[str]:
    """The forms the request names, or names most of (their names less the words every form's has), the closest first, each with its questions by section: one shared word showed a camp's medical
    questions to a chat that drew a T-shirt order. Only those whose questions are kept."""
    mine, found = _words(said), {}
    for form in forms:
        name = _words(form.get("Name"))
        shared = mine & name
        if 2 * len(shared) > len(name) and next(_questions(form), None):
            found.setdefault((re.sub(r"\s+\d+$", "", str(form.get("Name"))).casefold()), []).append((len(shared), str(form.get("Name")), form))
    best = sorted((max(rows, key=lambda r: (r[0], r[1])) for rows in found.values()), key=lambda r: (-r[0], r[1]))[:MOST]
    out = []
    for _, name, form in best:
        by: dict = {}
        rows = list(_questions(form))
        for section, q in rows[:NAMED]:
            by.setdefault(str(section.get("title") or "a section"), []).append(f"{q.get('label') or q['field']} ({q['field'].removeprefix(N)}{'' if q['object'].endswith('Form_Submission__c') else ' on ' + q['object']})")
        for page in form.get("pages") or []:
            for section in page.get("sections") or []:
                if section.get("component") and not section.get("questions"):
                    by.setdefault(str(section.get("title") or "a section"), []).append(f"what the component {section['component']} asks")
        more = f"; and {len(rows) - NAMED} more" if len(rows) > NAMED else ""
        out.append(f"THE ORG'S FORM {name!r} asks, from the library (never look for it in past chats or in the org): " + "; ".join(f"{t}: {', '.join(qs)}" for t, qs in by.items()) + more
                   + ". A question that asks the same uses the same field")
    return out
