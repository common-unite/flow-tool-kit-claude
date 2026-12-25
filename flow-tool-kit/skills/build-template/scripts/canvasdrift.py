"""What the plan about to be built changes from the canvas the person approved.

form-design keeps the plan it drew inside the canvas (design/project/plan.json beside plan.json, or plan-<slug>.json when
a canvas holds several forms, with each one's digest in ftk-settings.json). A change made to plan.json after that drawing,
by hand or by a chat between the yes to the design and the build, is not on the canvas: a whole name split into two
questions, an address moved to its own section, a choice added, a question left out. The build question names each one,
so nothing is built that the person did not see. Redrawing the canvas first (draw_plan.py, then publish) shows them there
instead, and then there is nothing to name.

Compared: each page's label and texts, each section's title and texts, and each question's section, label, control,
options, required flag, columns and object. A field's API name is not: the fields question may store a new field under another
name, and that is not a change to the form anyone sees.

Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import html
import json
import pathlib
import re

STATE = "ftk-settings.json"
HEAD = ("Changed since the canvas you approved, and not drawn on it (to see them there first, redraw the canvas and publish it "
        "before you answer):")
PAGE_TEXTS = {"Page_Label__c": "label", "Description__c": "description", "Details__c": "text"}
SECTION_TEXTS = {"Header_Subtitle__c": "subtitle", "rich_text": "text"}
TEMPLATE_TEXTS = {"Name": "name", "Template_Header_Text__c": "header text"}
BANNER_TEXTS = {"title": "title", "subtitle": "subtitle"}


def _digest(plan: dict) -> str:
    """canvas_state.py's digest: over the plan's values, not its spacing."""
    return hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def drawn(plan_path: pathlib.Path, plan: dict) -> dict | None:
    """The plan the canvas was last drawn from, or None when there is none to compare with (never drawn, drawn before the
    canvas kept its plan, or a copy that does not match its digest)."""
    project = pathlib.Path(plan_path).resolve().parent / "design" / "project"
    try:
        entries = json.loads((project / STATE).read_text()).get("plans") or []
    except (OSError, ValueError, AttributeError):
        return None
    slug = plan.get("slug") or pathlib.Path(plan_path).resolve().parent.name
    entry = next((e for e in entries if e.get("slug") == slug), entries[0] if len(entries) == 1 else None)
    if not entry or "/" in str(entry.get("file") or "/"):
        return None
    try:
        kept = json.loads((project / entry["file"]).read_text())
    except (OSError, ValueError):
        return None
    return kept if isinstance(kept, dict) and _digest(kept) == entry.get("digest") else None


def unnamed(plan: dict, drawn: dict) -> list[str]:
    """Each setting that is not the one the canvas was drawn with, where `lines` has no words for it: a yes that names a drawing is a yes to that drawing alone (issue 784). What was read from the org or
    the library since is none: what the build reuses is held against the canvas on its own (approvedlist.not_named)."""
    import whatiswritten  # the shared folder is on the path: buildtemplate puts it there
    out: list[str] = []

    def held(value: dict) -> dict:
        parts = [{k: v for k, v in c.items() if not k.startswith("library_")} for c in value.get("components") or []]
        return {**{k: v for k, v in value.items() if k not in (*whatiswritten.NOT_DESIGN, "intake")}, "components": parts}

    def walk(was, now, place: str, name: str) -> None:
        if isinstance(was, dict) and isinstance(now, dict):
            called = next((f"{t}: " for t in (_text(now.get(k)) for k in ("Header_Title__c", "Title__c", "Page_Label__c", "label", "name")) if t), place)
            for key in dict.fromkeys([*was, *now]):
                walk(was.get(key), now.get(key), called, re.sub(r"__c$", "", str(key)).replace("_", " ").strip().lower())
        elif isinstance(was, list) and isinstance(now, list) and len(was) == len(now):
            for one, other in zip(was, now):
                walk(one, other, place, name)
        elif was != now:
            out.append(f"{place}the setting {name} is not as the canvas was drawn")
    walk(held(drawn), held(plan), "", "")
    return list(dict.fromkeys(out))


def _text(value) -> str:
    """Words as a person reads them: rich text without its tags."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).split())


def _title(section: dict) -> str:
    return _text(section.get("Header_Title__c") or section.get("Title__c")) or "an untitled section"


def _options(field: dict) -> list[str]:
    return [_text(o.get("label", o.get("value")) if isinstance(o, dict) else o) for o in field.get("options") or []]


def _object(field: dict, section: dict, components: dict) -> str:
    """The object a question fills in, without a package's prefix: where newfields.new_fields and the build look for it."""
    name = field.get("object") or (components.get(section.get("component")) or {}).get("object") or section.get("object") or "Form_Submission__c"
    return re.sub(r"^(?:\*|FlowToolKit)__", "", str(name))


def _key(name: str) -> str:
    import fieldmeaning  # the shared folder is on the path: buildtemplate puts it there
    return fieldmeaning.object_key(name)


def _questions(plan: dict) -> list[dict]:
    out, components = [], {c.get("key"): c for c in plan.get("components") or []}
    for p, page in enumerate(plan.get("pages") or []):
        for section in page.get("sections") or []:
            for field in section.get("fields") or []:
                out.append({"page": p, "section": _title(section), "label": _text(field.get("label")) or _text(field.get("field")),
                            "field": str(field.get("field") or ""), "object": _object(field, section, components), "control": " ".join(str(field.get(k) or "") for k in ("control", "variant")).strip(),
                            "options": _options(field), "required": bool(field.get("required")), "columns": field.get("columns"),
                            "new": bool(field.get("new_field"))})
    return out


def _pair(before: list[dict], after: list[dict], same) -> list[tuple[dict, dict]]:
    """Each question in before matched with the first unmatched one in after that `same` accepts; both lists lose them."""
    pairs = []
    for b in list(before):
        a = next((a for a in after if same(b, a)), None)
        if a is not None:
            pairs.append((b, a))
            before.remove(b)
            after.remove(a)
    return pairs


def _names(rows: list[dict]) -> str:
    return ", ".join(repr(r["label"]) for r in rows)


def _sections(plan: dict) -> dict:
    return {(p, _title(s)): s for p, page in enumerate(plan.get("pages") or []) for s in page.get("sections") or []}


def changes(before: dict, after: dict) -> list[str]:
    """Each change from the drawn plan (before) to the plan to be built (after), one plain line each."""
    out = []
    old, new = _questions(before), _questions(after)
    pairs = _pair(old, new, lambda b, a: (b["page"], b["section"], b["label"]) == (a["page"], a["section"], a["label"]))
    moved = _pair(old, new, lambda b, a: b["label"] == a["label"])
    relabelled = _pair(old, new, lambda b, a: bool(b["field"]) and (_key(b["object"]), b["field"]) == (_key(a["object"]), a["field"]))
    was, now = _sections(before), _sections(after)
    for key in now.keys() - was.keys():
        out.append(f"page {key[0] + 1}: a new section, {key[1]}")
    for key in was.keys() - now.keys():
        out.append(f"page {key[0] + 1}: the section {key[1]} is not built")
    by_move: dict = {}
    for b, a in moved:
        by_move.setdefault((b["section"], a["section"]), []).append(a)
    for (frm, to), rows in by_move.items():
        out.append(f"{_names(rows)} moved from {frm} to {to}")
    for b, a in relabelled:
        out.append(f"{b['section']}: {b['label']!r} is asked as {a['label']!r}")
    for section, rows in _grouped(old).items():
        out.append(f"{section}: {_names(rows)} {'is' if len(rows) == 1 else 'are'} left out")
    for section, rows in _grouped(new).items():
        out.append(f"{section}: {_names(rows)} {'is' if len(rows) == 1 else 'are'} new")
    for b, a in pairs + moved + relabelled:
        name = f"{a['section']}: {a['label']!r}"
        added = [o for o in a["options"] if o not in b["options"]]
        gone = [o for o in b["options"] if o not in a["options"]]
        if added:
            out.append(f"{name} gains the choice{'s' if len(added) > 1 else ''} {', '.join(added)}")
        if gone:
            out.append(f"{name} loses the choice{'s' if len(gone) > 1 else ''} {', '.join(gone)}")
        if b["required"] != a["required"]:
            out.append(f"{name} is {'now' if a['required'] else 'no longer'} required")
        if _key(b["object"]) != _key(a["object"]):
            out.append(f"{name} is saved on {b['object']} on the canvas and on {a['object']} when built")
        if b["control"] != a["control"]:
            out.append(f"{name} is drawn as {b['control'] or 'a field'} and built as {a['control'] or 'a field'}")
        if str(b["columns"]) != str(a["columns"]):
            out.append(f"{name} lays out its choices as {_columns(b['columns'])} on the canvas and {_columns(a['columns'])} when built")
    out += _texts(before, after)
    out += _counts(before, after)
    return out


def _counts(before: dict, after: dict) -> list[str]:
    """The counts the canvas reply said, when the plan to be built says others (chat test F1/C2: the canvas said 3 new fields
    and submitting creates a Contact, the build question 0 new fields and no conversion; issue 636): each named with what changed."""
    import conversionwords  # the shared folder is on the path: buildtemplate puts it there
    import paymentstep

    out = []
    pays = [bool((p := paymentstep.step(plan)) and paymentstep.required(p)) for plan in (before, after)]
    if pays[0] != pays[1]:  # switched off after the yes, and nobody was asked (issue 743)
        out.append("people have to pay to finish the form, which the canvas did not say" if pays[1] else "the payment the canvas requires is not required when built")
    was, now = [q for q in _questions(before) if q["new"]], [q for q in _questions(after) if q["new"]]
    if len(was) != len(now):
        kept = {(q["section"], q["label"]) for q in now}
        placed = [q for q in was if (q["section"], q["label"]) not in kept]
        out.append(f"the canvas counted {len(was)} new field{'' if len(was) == 1 else 's'}, and this build counts {len(now)}"
                   + (f": {_names(placed)} {'is' if len(placed) == 1 else 'are'} now on {'a field' if len(placed) == 1 else 'fields'} your org has" if placed else ""))
    said, built = conversionwords.not_built(before), conversionwords.not_built(after)
    if conversionwords.set_by_plan(before) and not conversionwords.set_by_plan(after) and built:
        out.append(f"the canvas had the submissions create {conversionwords.records(conversionwords.targets(before))}; this build does not: {built}")
    elif said and not built and conversionwords.set_by_plan(after):
        out.append(f"this build sets the conversion (Conversion Type {(after.get('template') or {}).get('Conversion_Type__c')}), which the canvas left for later")
    return out


def _grouped(rows: list[dict]) -> dict:
    out: dict = {}
    for r in rows:
        out.setdefault(r["section"], []).append(r)
    return out


def _columns(value) -> str:
    text = str(value if value is not None else "auto").strip().lower()
    return {"auto": "side by side", "none": "side by side", "": "side by side", "grow": "one row"}.get(text, f"{text} columns")


def _texts(before: dict, after: dict) -> list[str]:
    out = []
    banner = lambda plan: (plan.get("template") or {}).get("banner") or {}  # noqa: E731
    pairs = [("the banner's " + n, banner(before).get(k), banner(after).get(k)) for k, n in BANNER_TEXTS.items()]
    pairs += [("the form's " + n, (before.get("template") or {}).get(k), (after.get("template") or {}).get(k)) for k, n in TEMPLATE_TEXTS.items()]
    old_pages, new_pages = before.get("pages") or [], after.get("pages") or []
    for p in range(min(len(old_pages), len(new_pages))):
        pairs += [(f"page {p + 1}'s {n}", old_pages[p].get(k), new_pages[p].get(k)) for k, n in PAGE_TEXTS.items()]
    was, now = _sections(before), _sections(after)
    for key in sorted(was.keys() & now.keys()):
        pairs += [(f"{key[1]}'s {n}", was[key].get(k), now[key].get(k)) for k, n in SECTION_TEXTS.items()]
    for where, b, a in pairs:
        if _text(b) != _text(a):
            out.append(f"{where} {'is new' if not _text(b) else 'is removed' if not _text(a) else 'changed'}" + (f": {_text(a)[:120]}" if _text(a) else ""))
    return out


def as_reused(before: dict, after: dict) -> dict:
    """The drawn plan with the components a yes has reused since then: their own words and required flags take the section's place, and the
    build's question said each of them before that yes. Named again as changes, they made one yes into two (issue 712)."""
    import libraryreuse
    reused = {c.get("key"): c["library_match"].get("name") for c in after.get("components") or []
              if c.get("decision") == "reuse" and (c.get("library_match") or {}).get("answer") == "reuse"}
    out = json.loads(json.dumps(before))
    for c in libraryreuse.unanswered(out):
        if reused.get(c.get("key")) == c["library_match"]["name"]:
            libraryreuse.reuse_it(out, c)
    return out


def after_build(plan_path: pathlib.Path) -> list[str] | None:
    """What the canvas shows otherwise than the form just built, in words (issue 734): a component reused that the boards drew with the design's own questions, and
    anything else changed since they were drawn. None when there is no drawing to compare with. New fields made on the way are no difference."""
    import reusedcomponent
    try:
        plan = json.loads(pathlib.Path(plan_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    before = drawn(plan_path, plan)
    if before is None:
        return None
    shown = {c.get("key") for c in before.get("components") or [] if c.get("decision") == "reuse"
             or reusedcomponent.by_default(c.get("library_match")) and not c["library_match"].get("answer") and c["library_match"].get("holds")}
    titles = {s.get("component"): _title(s) for p in plan.get("pages") or [] for s in p.get("sections") or []}
    out = [f"{titles.get(c.get('key')) or 'a section'} is drawn with the design's questions, and the form asks the component's" for c in plan.get("components") or []
           if c.get("decision") == "reuse" and c.get("key") not in shown]
    was = as_reused(before, plan)
    counts = _counts(was, plan)
    return out + [x for x in changes(was, plan) if x not in counts]


def lines(plan_path: pathlib.Path, plan: dict, before: dict | None = None, whole: bool = False) -> list[str]:
    """The lines the build question says, above its last line: none when the plan is the one drawn, or nothing was drawn. `before`: that drawing with what the yes gave (yesgives)."""
    before = before or drawn(plan_path, plan)
    found = changes(as_reused(before, plan), plan) if before is not None else []
    if whole and not found and before is not None:  # for a yes that names this drawing: every setting of it
        found = unnamed(plan, as_reused(before, plan))
    return [HEAD, *(f"- {line}" for line in found)] if found else []
