"""A new choice field beside one the org already has under nearly the same name (issue 729): "Workshops" next to its own "Garden
Workshops". A list with other choices is another field, so the new one stays; the person is told the near one is there, and is
asked only when it already offers every choice of the question. Python 3 standard library only.
"""
from __future__ import annotations

import re

import fieldmeaning

CHOICES = ("Picklist", "MultiPicklist")


def _words(name: str) -> set:
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in fieldmeaning.name_words(name) if len(w) > 3}


def said(entry: dict, known: dict, sid: str | None, fits) -> list:
    """At most one LIBRARY entry: the org's own choice field whose name holds every word of the new one's. `fits(entry, info)`:
    the spec's own rule for a field that takes a question's answer (its type, how many choices it holds, and every choice)."""
    if entry.get("control") not in CHOICES or not entry.get("field"):
        return []
    mine, near = _words(entry["field"]), []
    for name, info in known.items():
        if mine and not name.startswith("FlowToolKit__") and name.lower() != entry["field"].lower() and "picklist" in str(info.get("type")).lower() and mine <= _words(name):
            near.append((not fits(entry, info), len(_words(name)), name))
    if not near:
        return []
    other, _, name = min(near)
    line = (f"LIBRARY: {sid or 'the added line'} {entry.get('label')!r} gets a new field, {entry['field']}. The org also has {name}, "
            + ("which cannot hold this answer (other choices, or one choice where this asks several): say so with the draft, no question to ask." if other
               else f"which offers every choice here. Ask with the draft: save on {name} instead of a new field?"))
    return [{"kind": "near", "auto": True, "source_id": sid, "field": name, "object": entry.get("object"),
             "why": "a near name that cannot hold the answer" if other else "a near name with every choice", "line": line}]


CUT = "its label is this question cut at 40 characters, and may be another question that begins the same"


def cut_unsure(plan: dict, entry: dict, settings: dict, info: dict, heard: list | None) -> bool:
    others = [f.get("label") for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if f is not entry]
    return fieldmeaning.cut_unsure([entry.get("label"), settings.get("asked")], info.get("label"), others, heard or [])


ASKED = "another form asks the same question there"


def asked_there(entry: dict, name: str, sid: str | None, cut: bool = False) -> list:
    """The offer of a field that another form asks this very question in, under a label that is not about it (issue 770), or whose label is this question cut short (issue 779)."""
    if cut:
        return [{"kind": "near", "auto": True, "source_id": sid, "field": name, "object": entry.get("object"), "why": CUT,
                 "line": f"LIBRARY: {sid or 'the added line'} {entry.get('label')!r} gets a new field, {entry['field']}. The org also has {name}: {CUT}. Ask with the draft: save on {name} instead of a new field?"}]
    return [{"kind": "near", "auto": True, "source_id": sid, "field": name, "object": entry.get("object"), "why": ASKED,
             "line": f"LIBRARY: {sid or 'the added line'} {entry.get('label')!r} gets a new field, {entry['field']}. The org also has {name}, where another form asks the same question. "
                     f"Ask with the draft: save on {name} instead of a new field?"}]
