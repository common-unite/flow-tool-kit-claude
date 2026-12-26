"""A change to a form goes into the org's component library as a build does (issue 761).

A design starts from the library, and the library showed a form as it was before its last change: only a new form's build wrote to it (fromlibrary.py). Now the change's own first command reads what it needs of
the library with the canvas's files, in the same message, and its last one writes the form as it is now, and prints the calls that publish it beside the canvas's.

    files      which of the library's files are read, when this chat does not have it: none for a form that was drawn without one
    awaited    whether they are still to come
    saved      where the library is, this chat's own or the one that was read for this change
    folder     the same, when what it says is said of this form's org: another's is neither read nor written
    shown      the form as the library lists it: its pages, and on each its sections
    update     that, and the fields the change made, into the library's files; the calls. sent: they went through

Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib

import changeanswers
import chatbuild as cb
import askedbefore
import fromlibrary
import guestread
import libraryupdates
import newfields
import orgrows
import savedlibrary

N = cb.N
NAME, KEPT, HERE = "library", "library-change.json", "library"  # an answer's name; what the last update was, beside plan.json; the folder the library is read into
LISTED = "library_form"  # in the requests file
WRITTEN = (orgrows.INDEX, orgrows.FIELDS, "project/design-system.json", orgrows.FORMS)  # what an update writes: each is read first, or the artifact would lose what it holds
BEHIND = "Your org's component library does not have this change yet, because it could not be read or saved from here: until it does, a new design does not know of it."

UNREAD = "Your org's component library does not have this change yet, because this chat has not read it: until it does, a new design does not know of it."


def title(plan: dict) -> str:
    return str(((plan.get("intake") or {}).get("library") or {}).get("title") or "")


def saved(plan: dict, path) -> pathlib.Path | None:
    """path: the plan's file."""
    found = fromlibrary.saved_here(plan, path)
    if found:
        return found[0]
    here = pathlib.Path(path).resolve().parent / HERE
    library = savedlibrary.read(here)
    return here if library and savedlibrary.verified(plan, library["index"]) else None


def folder(plan: dict, path, org=None) -> pathlib.Path | None:
    at = saved(plan, path)
    of = org or ((plan.get("build") or {}).get("namespace_check") or {}).get("org_id")
    return at if at and savedlibrary.of_org((savedlibrary.read(at) or {}).get("index"), of) else None


def load(plan: dict, path):
    at = folder(plan, path)
    return orgrows.load((savedlibrary.read(at) or {}).get("folders") or [at]) if at else None


def files(plan: dict, path, whole: bool) -> dict:
    """{what an answer is called: where it is saved}. whole: a question is new, so all of the library is read, for what the org has."""
    if not title(plan) or saved(plan, path):
        return {}
    at = pathlib.Path(path).resolve().parent / HERE
    return {f"{NAME}{n}": str(at / f) for n, f in enumerate(dict.fromkeys([*WRITTEN, *(orgrows.FILES if whole else ())]), 1)}


def of_library(name: str) -> bool:
    return name.startswith(NAME)


def apart(files: dict) -> dict:
    """The files of the canvas alone."""
    return {k: v for k, v in files.items() if not of_library(k)}


def to_read(plan: dict, names: dict) -> str:
    return "\n".join([f"- {name}: project/{pathlib.Path(at).name} of the artifact \"{title(plan)}\", among this account's Design System artifacts, by its path" for name, at in names.items()])


def awaited(path) -> bool:
    held = changeanswers.state(pathlib.Path(path))
    return any(of_library(n) and n not in (held.get("saved") or {}) and n not in (held.get("without") or []) for n in held.get("files") or {})


# ---------------------------------------------------------------- after the change
def shown(form: str, by_page: list, stay: list) -> dict:
    """The form as the library lists it (orgrows.with_pages), with what stays on it though the design has it no more. by_page: [(a page's record, its sections' records)]."""
    def section(r: dict) -> dict:
        return {"title": r.get(N + "Header_Title__c") or r.get(N + "Title__c"), "kind": r.get(N + "Component_Type__c"), "component": r.get(N + "FormQualifiedApiName__c")}
    pages = [{"label": p.get(N + "Page_Label__c"), "sections": [*map(section, sections), *({"title": x.get("title"), "kind": None, "component": None} for x in stay
                                                                                           if x["what"] == "section" and x.get("page") == p.get(N + "Page_Label__c"))]} for p, sections in by_page]
    return {"Name": form, "pages": [*pages, *({"label": x.get("title"), "sections": []} for x in stay if x["what"] == "page")]}


def made(plan: dict, state: dict, held) -> dict:
    """What add-built takes: the form as it is now, and each field a change made that the library does not have yet, with the set that opens it."""
    out = {"forms": [{"Id": state["ids"]["template"], **askedbefore.on_form(state[LISTED], plan)}]}
    if header := cb.ownheader.row(state):
        out["components"] = [header]
    new: dict = {}
    for obj, field in newfields.new_fields(plan):
        obj, name = guestread.object_of(obj, None), str(field["field"]).replace("*__", "")
        if name not in (((held.fields.get("objects") or {}).get(obj) or {}).get("fields") or {}):
            keeps = newfields.held_as(field, newfields.metadata_json(field, str(state.get("form") or "")))
            new.setdefault(obj, []).append({"name": name, "label": keeps["label"], "type": fromlibrary.PARTICLE.get(keeps["type"], str(keeps["type"] or "").lower()), "help": keeps["help"],
                                            "values": [{"value": v, "label": label} for v, label in keeps["values"]]})
    if new:
        out["fields"] = new
        ours = (plan.get("build") or {}).get("chat_permission_set") or {}
        if ours.get("id") and "PermissionSet" in (held.held.get("tables") or {}):
            out["sets"] = [{"Id": ours["id"], **{k: ours.get(k) for k in ("Name", "Label", "Description", "NamespacePrefix")}, "IsOwnedByProfile": False, "Type": "Regular"}]
            out["opens"] = {ours["id"]: list(ours.get("opens") or [])}
    return out


def _tried(path) -> bool:
    """Whether a read of it was asked for and its answer is in, a failure included: only then could it not be read."""
    held = changeanswers.state(pathlib.Path(path))
    asked = [n for n in held.get("files") or {} if of_library(n)]
    return bool(asked) and all(n in (held.get("saved") or {}) or n in (held.get("without") or []) for n in asked)


def _state(path) -> pathlib.Path:
    return pathlib.Path(path).resolve().parent / KEPT


def update(plan: dict, path, state: dict) -> tuple[list[str], str | None]:
    """(the calls that publish it, what the reply says when they cannot be made). No library, and none that this form was drawn from: nothing."""
    if not state.get(LISTED):
        return [], None  # a requests file of an earlier version
    org = state["namespace_check"]["org_id"]
    at = folder(plan, path, org)
    if at is None and (other := saved(plan, path)):
        return [], f"{savedlibrary.of_another((savedlibrary.read(other) or {}).get('index'))}, so this change is not in it: a resync with this org brings it in."
    held = orgrows.load((savedlibrary.read(at) or {}).get("folders") or [at]) if at else None
    read_here = at is not None and at.name == HERE and at.parent == pathlib.Path(path).resolve().parent
    if held is None or N + "Form_Template__c" not in (held.held.get("tables") or {}) or not held.fields or read_here and not all((at / f).is_file() for f in WRITTEN):
        return [], (BEHIND if _tried(path) else UNREAD) if title(plan) else None
    was, index = _load(path), held.index
    done = sorted([*state["done"], str((state.get("question") or {}).get("id"))])
    of = {"title": index.get("title"), "folder": str(at), "orgs": sorted(savedlibrary.known(index)), **{k: v for k, v in was.items() if k not in ("title", "folder", "orgs")}}
    pretend = {"from_library": of, "done": done, "plan": str(pathlib.Path(path).resolve()), "namespace_check": {"org_id": org}}
    fromlibrary.update(pretend, made(plan, state, held))
    libraryupdates.go_on(fromlibrary.folder(pretend), fromlibrary._mine(pretend))  # the reply is printed beside its calls, so nothing waits for them
    _state(path).write_text(json.dumps(of, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if of.get("failed"):
        return [], BEHIND
    return ["THE LIBRARY: the change goes into it too, so the next design knows of it.", *fromlibrary.calls(pretend),
            "When every one of THE LIBRARY's calls went through, the next change in this chat takes --library-published all beside --edits, whatever became of the canvas's. When one did not, leave that out: all "
            f"of it is sent again with the next change, and this line goes at the end of the reply: {BEHIND}"], None


def _load(path) -> dict:
    try:
        return json.loads(_state(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def sent(path) -> None:
    """The library's own calls of the last change went through, all of them (changeform.py --library-published all): what they sent is not sent again. The canvas's going through says nothing of these:
    a library whose calls failed was marked as sent, and never got the change."""
    of = _load(path)
    if of.get("sends"):
        libraryupdates.sent(fromlibrary.folder({"from_library": of}), of["sends"])
