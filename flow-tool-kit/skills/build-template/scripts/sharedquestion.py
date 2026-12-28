"""A change to a question that is in a component other forms share (issue 761, the review of it).

A section that reuses a component holds its name and nothing of its questions, so "make Email required", or a question added there, had nothing to write, and the reply said "Nothing to change". The person hears where the question
is, which forms ask it (from the org's component library), and the two real ways to have it, and nothing is written before they pick one:

    everywhere   the component itself is changed, for every form that uses it: build-form-component's work, with a question of its own
    copied       this form gets its own copy of the component's questions, and the change is made on that: `copy` gives the edit. The component may ask more by now
                 than this form's design knows, or less: `today` compares the two, from a read of the org made for it (componentnow.py), and the person hears it before they
                 choose. When that read says nothing, no copy is offered

Python 3 standard library only.
"""
from __future__ import annotations

import json
import re

import onequestion  # the shared folder is on the path: chatbuild puts it there
import orgdesign
import orgrows
import reusedcomponent

N = orgrows.N
BECOMES = {"placeholder": "gets another placeholder", "label": "gets other words", "help": "gets another help text", "options": "gets other choices"}


def _bare(name) -> str:
    return re.sub(r"_v\d+$", "", str(name or ""))


def _said(action: str, key: str, field: dict, value) -> str:
    """What one edit does to a question, for the person: "becomes required", "is added"."""
    if action == "append" and not key:
        return "is added"
    if action == "remove" and not key:
        return "is taken out"
    if key == "required":
        return "becomes required" if value and action == "set" else "becomes optional"
    if key == "condition":
        return "is shown always, with no rule" if action == "remove" or not value else "gets another rule for when it is shown"
    return BECOMES.get(key) or f"is changed ({re.sub(r'__c$|[*_]+', ' ', key).strip().lower()})"


def found(plan: dict, edits: list) -> list[dict]:
    """What these edits (addressed) do to the questions of a reused component: [{"label", "becomes", "component", "at"}]. at: the component's place in the plan. Whatever is under the section's `fields`
    counts, a question added or taken out, its rule, a placeholder: the section holds the component's name, so none of it can be written. None of a component the same edits set to something of its own."""
    components = {c.get("key"): (n, c) for n, c in enumerate(plan.get("components") or []) if isinstance(c, dict) and c.get("decision") == "reuse"}
    left = {str(e.get("at")).split("]")[0] + "]" for e in edits if isinstance(e, dict) and str(e.get("at")).startswith("components[")}
    lists, byid = {}, {}
    for p, page in enumerate(plan.get("pages") or []):
        for s, section in enumerate(page.get("sections") or []):
            of = components.get(section.get("component"))
            if of and f"components[{of[0]}]" not in left:
                lists[f"pages[{p}].sections[{s}]."] = (section, of)
                byid.update({str(f["source_id"]): (f, of) for f in section.get("fields") or [] if f.get("source_id")})
    out = []
    for edit in (e for e in edits if isinstance(e, dict)):
        at = str(edit.get("at") or "")
        action = next((a for a in ("append", "remove", "set") if a in edit), "set")
        field, of, rest = None, None, ""
        if one := re.match(r"field\[([^\]]+)\]\.?(.*)", at):
            (field, of), rest = byid.get(one[1]) or (None, None), one[2]
        elif under := next((k for k in lists if at.startswith(k + "fields") and not re.match(r"\w", at[len(k) + 6:])), None):
            section, of = lists[under]
            fields = section.get("fields") or []
            if one := re.match(r"\[([^\]]*)\]\.?(.*)", at[len(under) + 6:]):
                name, _, value = one[1].partition("=")
                field = next((f for n, f in enumerate(fields) if (str(f.get(name)) == value if value else str(n) == name)), None)
                rest = one[2]
            elif action == "append":
                field = edit["append"] if isinstance(edit["append"], dict) else {}
            else:
                out.append({"label": "", "becomes": "the section's questions are replaced" if action == "set" else "all the section's questions are taken out", "component": of[1], "at": of[0]})
                continue
        if not of or field is None:
            continue
        key = re.split(r"[.\[]", rest)[0]
        value = edit.get("set")
        same = action == "set" and key == rest and (field.get(key) == value or key == "required" and bool(field.get(key)) == bool(value))
        if same and key not in ("required", "label"):
            continue  # what the component says of it is not read, and the design has it so
        out.append({**({"same": {"field": field, "key": key, "value": value, "edit": edit}} if same else {}), "label": str(field.get("label") or field.get("field") or "a question").rstrip(" :*"), "becomes": _said(action, key, field, value), "edit": edit, **({} if action == "append" and not key else {"field": field}), "component": of[1], "at": of[0]})
    return out


def _exact(name) -> str:
    return str(name or "").replace("*__", "").removeprefix(N).casefold()


def _asks(held: dict, component: dict, field: dict):
    """The component's own question on this very field, "City" and never "Street"; False when it asks nothing there any more; None when that is not sure. A plan may say the Form Submission field one is copied to."""
    want = {_exact(field.get("field"))}
    for ours, its in [*(held.get("map") or {}).items(), *((b, a) for a, b in ((component.get("form_template_mapping") or {}).get("fields") or {}).items())]:
        want |= {_exact(its)} if _exact(ours) in want else set()
    asks = [x for x in held.get("asks") or [] if x["field"]]
    if one := next((x for x in asks if _exact(x["field"]) in want), None):
        return one
    parts = {_exact(x["field"]) for x in asks if _key(x["field"]) == _key(field.get("field"))}
    whole = lambda names: all(re.search(r"address(?:__c)?$", x) for x in names)  # noqa: E731  an address asked as one question, which may hold this part of it
    return None if not field.get("field") or parts and (whole(parts) or whole(want)) else False


def so_already(rows: list, now: dict, plan: dict | None = None, library=None) -> tuple[list, list, list]:
    """(the rows that change something, the ones the component has as they were asked for, the ones on a question it does not ask any more). This form's design may say "required" of a question the component asks as optional: the component is what the
    form shows, so a design that has it already is no answer (issue 779: that one was never told it was a shared question, and 19 reads went by before the two ways were)."""
    left, so, gone = [], [], []
    for r in rows:
        held, one = now.get(str(r["component"].get("name"))), r.get("same")
        held = held if plan is None or today(plan, r["component"], library, now) else None  # it speaks of other fields altogether, so it says nothing of this one
        field = r.get("field") or (one or {}).get("field")
        ask = _asks(held, r["component"], field) if held and field else None
        if ask is False:
            gone.append(r)
        elif one and ask and (bool(ask["required"]) == bool(one["value"]) if one["key"] == "required" else ask["label"] is not None and _words(ask["label"]) == _words(one["value"])):
            so.append(r)
        else:
            left.append(r)
    return left, so, gone


def not_asked(rows: list) -> str:
    return " ".join(dict.fromkeys(f"{_bare(r['component'].get('name')).replace('_', ' ')} does not ask \"{r['label']}\" any more, though this form's design still shows it there, so there is nothing to change about it." for r in rows))


def is_so(rows: list) -> str:
    one = lambda r: f"\"{r['label']}\" " + (f"is {'required' if r['same']['value'] else 'optional'}" if r["same"]["key"] == "required" else "has those words")  # noqa: E731
    return f"{'; '.join(map(one, rows))} already on every form that shows it, so {'that needs' if len(rows) == 1 else 'those need'} no change."


# ---------------------------------------------------------------- what the component asks today
ADDRESS = re.compile(r"_?(?:Street|City|State(?:_?Code)?|Province|Postal_?Code|Zip|Country(?:_?Code)?|Address)(?:__c|__pc)?$", re.I)
CONTROL = {"Text": ("TextInput", "standard"), "Email": ("FormattedInput", "email"), "Phone": ("FormattedInput", "phone"), "Url": ("FormattedInput", "url"), "TextArea": ("TextArea", "standard"),
           "LongTextArea": ("TextArea", "standard"), "Number": ("NumberInput", "standard"), "Currency": ("NumberInput", "currency"), "Percent": ("NumberInput", "percent"), "Date": ("DateInput", "standard"),
           "Checkbox": ("Checkbox", "standard"), "Picklist": ("Picklist", "standard"), "MultiselectPicklist": ("MultiPicklist", "multiselectcheckbox")}  # what a question of its own can be made from by its field's type alone


def _key(name) -> str:
    """One question by its field; the parts of an address are one."""
    name = str(name or "").replace("*__", "").removeprefix(N)
    return (re.sub(ADDRESS, "", name).rstrip("_") + " address" if ADDRESS.search(name) else name).lower()


def today(plan: dict, component: dict, library, now: dict) -> dict | None:
    """What the component asks now, as the org was just read (componentnow.taken), beside what this form's plan has of it: {"adds": the questions the plan does not have, each as a question of the plan's,
    "cannot": those that cannot be made from what was read, "gone": fields it asks no more, "differs": [(a question, what, how it is now)], "rules": questions whose rule is not the same}. The library
    gives a type or choices the read does not say, and never a question. None: the org did not say what it asks, or nothing of it is of this form."""
    held = now.get(str(component.get("name")))
    if not held:
        return None
    row = next((c for c in (library.index.get("components") or [] if library else []) if _bare(c.get("name")) == _bare(component.get("name"))), {})
    mine = [f for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == component.get("key") for f in s.get("fields") or [] if f.get("field")]
    maps = [(row.get("submission_map") or {}).items(), held["map"].items(), ((ours, its) for its, ours in ((component.get("form_template_mapping") or {}).get("fields") or {}).items())]
    to = {_key(ours): _key(its) for one in maps for ours, its in one}  # a plan may say the Form Submission field one of them is copied to
    theirs, no_field = {}, []
    for ask in held["asks"]:
        if ask["field"]:
            theirs.setdefault(_key(ask["field"]), ask)
        else:
            no_field.append({"label": ask["label"] or "a part that is no question of a field", "required": ask["required"]})
    known = {to.get(_key(f["field"]), _key(f["field"])) if _key(f["field"]) not in theirs else _key(f["field"]): f for f in mine}
    if not set(known) & set(theirs):
        return None  # it speaks of other fields, so nothing here can be set beside this form
    out: dict = {"adds": [], "cannot": no_field, "gone": [f for k, f in known.items() if k not in theirs], "differs": [], "rules": []}
    parts = lambda rows: {_exact(x["field"]): x for x in rows if x.get("field") and " address" in _key(x["field"]) and not re.search(r"address(?:__c)?$", _exact(x["field"]))}  # noqa: E731
    ours, its = parts(mine), parts(held["asks"])
    if ours and its:  # an address is asked part by part on both sides, and a part can come or go by itself
        out["gone"] += [f for name, f in ours.items() if name not in its and _key(f["field"]) in theirs]
        out["cannot"] += [{"label": x["label"] or x["field"], "required": x["required"]} for name, x in its.items() if name not in ours and _key(x["field"]) in known]
    for key, ask in theirs.items():
        name, obj = ask["field"], ask["object"] or str(row.get("object") or component.get("object") or "")
        objects = (library.fields.get("objects") or {}) if library else {}
        info = next((x for o in (obj, N + obj, obj.removeprefix(N)) if (x := ((objects.get(o) or {}).get("fields") or {}).get(name))), {})
        label = ask["label"] or info.get("label") or re.sub(r"__c$", "", name.removeprefix(N)).replace("_", " ")
        if key in known:
            f = known[key]
            if " address" in key:
                continue
            if bool(f.get("required")) != ask["required"]:
                out["differs"].append((f, "required", ask["required"]))
            if ask["label"] and _words(ask["label"]) != _words(f.get("label")):
                out["differs"].append((f, "label", ask["label"]))
            if bool(f.get("condition")) != ask["rule"]:
                out["rules"].append((f, ask["rule"]))
            continue
        kind = orgdesign.design("usefield")._kind(ask["type"] or info.get("type"))
        options = [v.get("value") if isinstance(v, dict) else v for v in info.get("values") or []]
        if " address" in key or ask["rule"] or kind not in CONTROL or "icklist" in kind and not options:
            out["cannot"].append({"label": label, "required": ask["required"]})
            continue
        control, variant = CONTROL[kind]
        place = "source-object" if obj and not obj.endswith("Form_Submission__c") else "submission"
        out["adds"].append({"object": obj.removeprefix(N) or "Form_Submission__c", "field": name, "label": label, "control": control, "variant": variant, "required": ask["required"], "widths": [6, 6, 12], "status": "supported",
                            "placement": f"{place}: a question of {_bare(component.get('name'))}", "source_id": f"copied_{name}", **({"options": options} if "icklist" in kind else {})})
    return out


def _words(text) -> str:
    return " ".join(re.findall(r"\w+", str(text or "").casefold()))


def unread(plan: dict, rows: list, library, now: dict) -> list[str]:
    """The components of these that no copy can be made of: the org did not say what they ask."""
    return [_bare(c.get("name")).replace("_", " ") for c in {r["at"]: r["component"] for r in rows}.values() if today(plan, c, library, now) is None]


def _named(fields: list) -> str:
    return reusedcomponent.adds_words(fields)


def beside(plan: dict, rows: list, library, now: dict) -> list[str]:
    """What a copy would have, or lack, that this form's design does not say: said before they choose."""
    out = []
    for component in {r["at"]: r["component"] for r in rows}.values():
        called, it = _bare(component.get("name")).replace("_", " "), today(plan, component, library, now)
        if it is None:
            continue
        word = lambda f: str(f.get("label") or f.get("field")).rstrip(" :*")  # noqa: E731
        lines = [f"{called} also asks {_named(it['adds'])}, which this form's design did not have: the copy asks {'it' if len(it['adds']) == 1 else 'them'} too." if it["adds"] else "",
                 f"It asks {_named(it['cannot'])} as well, and I cannot copy {'that one' if len(it['cannot']) == 1 else 'those'}: after a copy this form no longer asks {'it' if len(it['cannot']) == 1 else 'them'}." if it["cannot"] else "",
                 f"It no longer asks {_named(it['gone'])}, so the copy does not either." if it["gone"] else "",
                 *(f"\"{word(f)}\" is {'required' if v else 'optional'} there now, and in the copy." if what == "required" else f"\"{word(f)}\" is asked as \"{v}\" there now, and in the copy." for f, what, v in it["differs"]),
                 *(f"\"{word(f)}\" is shown by a rule there now, and I cannot copy that rule: the copy always shows it." if rule else f"\"{word(f)}\" is always shown there now, and the copy shows it by this design's rule." for f, rule in it["rules"])]
        out.append(" ".join(x for x in lines if x))
    return [x for x in out if x]


def forms(library, name: str, own: str) -> list[str] | None:
    """The other forms that show this component, as the library lists them. None: it cannot say."""
    rows = (library.held.get("tables") or {}).get(N + "Form_Template__c") if library else None
    if rows is None:
        return None
    using = [str(f.get("Name")) for f in rows if any(_bare(s.get("component")) == _bare(name) for p in f.get("pages") or [] for s in p.get("sections") or [])]
    return sorted({x for x in using if x != own})


def asked(plan: dict, rows: list, library, now: dict) -> list[str]:
    """The reply, whole: why nothing was written, and the one question."""
    own, out = str((plan.get("template") or {}).get("Name") or "this form"), []
    names = list(dict.fromkeys(str(r["component"].get("name")) for r in rows))
    for name in names:
        mine = [r for r in rows if r["component"].get("name") == name]
        said = "; ".join(f"\"{r['label']}\" {r['becomes']}" if r["label"] else r["becomes"] for r in mine)
        called = _bare(name).replace("_", " ")
        others = forms(library, name, own)
        when = orgrows.age(library.index.get("last_refresh")) if library else ""
        by = "I could not read a library of this org, so I cannot name the other forms that use it" if others is None else (
            f"From your org library, synced {when or 'at a time it does not say'}, the other forms that use it: {', '.join(others)}" if others else
            f"Your org library, synced {when or 'at a time it does not say'}, lists no other form that uses it")
        out.append(f"I wrote nothing yet: {said}, and that section is {called}, a component that forms share. This form only shows it, so none of them can be changed, added or taken out for this "
                   f"form alone. {by}.")
    one = "the component" if len(names) == 1 else "the components"
    if closed := unread(plan, rows, library, now):
        what = " and ".join(closed)
        return [*out, f"I could not read from your org what {what} {'asks' if len(closed) == 1 else 'ask'} now, so I offer no copy: a question could be missing from it.",
                *onequestion.put(["On a no, nothing is changed."], "change", f"{one}, for every form that uses {'it' if len(names) == 1 else 'them'}")["text"].split("\n")]
    return [*out, *beside(plan, rows, library, now), f"There are two ways:\n1. Change {one}, so that every form that uses {'it' if len(names) == 1 else 'them'} changes too.\n2. Copy {'its' if len(names) == 1 else 'their'} questions onto {own} and change "
            f"only this form. A later change to {one} then does not reach it.", "Which one do you want?"]


def asks_digest(now: dict, name: str) -> str:
    """What the org said the component asks, in a few letters: a copy is made of that, or not at all (issue 779)."""
    import asbuilt
    return asbuilt.digest(now.get(name))


def copy(plan: dict, rows: list, library, now: dict) -> tuple[list[dict], list[dict]]:
    """The edits that put each component's questions, as it asks them now, on this form's own section, each still saved where it was, with its map to the Form Submission: those that go before what was
    asked for, and those that go after it, which take a question out and would move the others' places."""
    out, last = [], []
    for n, component in {r["at"]: r["component"] for r in rows}.items():
        obj = str(component.get("object") or "Form_Submission__c")
        own = {"key": component["key"], "decision": "form-only", "copied_from": {"name": str(component.get("name")), "asks": asks_digest(now, str(component.get("name")))}, "object": obj, "shape": "json", "shape_asked": {"question": "", "recommended": "json", "answer": "json"},
               "reason": f"A copy of {component.get('name')} for this form alone, as they chose"}
        if not obj.endswith("Form_Submission__c"):
            listed = next((c for c in (library.index.get("components") or [] if library else []) if _bare(c.get("name")) == _bare(component.get("name"))), {})
            held = {str(theirs): ours for ours, theirs in (listed.get("submission_map") or {}).items()} | ((component.get("form_template_mapping") or {}).get("fields") or {})
            packaged = {theirs: N + ours for ours, theirs in _own_fields(obj).items()}
            held |= {theirs: ours for ours, theirs in ((now.get(str(component.get("name"))) or {}).get("map") or {}).items() if theirs not in held}
            asks = [str(f.get("field")) for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == component["key"] for f in s.get("fields") or [] if f.get("field")] + [f["field"] for f in (today(plan, component, library, now) or {}).get("adds") or []]
            mapped = {f: held.get(f) or packaged[f] for f in asks if f in held or f in packaged}
            own["form_template_mapping"] = {"apply_to": "all records", "fields": mapped}
        out.append({"at": f"components[{n}]", "set": own})
        it = today(plan, component, library, now)
        for p, page in enumerate(plan.get("pages") or []) if it else []:
            for s, section in enumerate(page.get("sections") or []):
                if section.get("component") != component["key"]:
                    continue
                fields = section.get("fields") or []
                out += [{"at": f"pages[{p}].sections[{s}].fields[{fields.index(f)}].{key}", "set": value} for f, key, value in it["differs"] if f in fields]
                out += [{"at": f"pages[{p}].sections[{s}].fields", "append": f} for f in it["adds"]]
                last += [{"at": f"pages[{p}].sections[{s}].fields[field={f['field']}]", "remove": True} for f in it["gone"] if f in fields]
    return out, last


def _own_fields(obj: str) -> dict:
    import orgdesign
    return orgdesign.design("planrules").OWN_FIELDS.get(obj) or {}


def ways(plan: dict, rows: list, edits: list, library, now: dict, command: str) -> str:
    """What the chat runs on the answer."""
    names = ", ".join(dict.fromkeys(str(r["component"].get("name")) for r in rows))
    everywhere = f"build-form-component changes {names} (an update of it, with its own question, which names these forms again); this form needs no change after it."
    if unread(plan, rows, library, now):
        return f"Nothing is written or drawn. On a yes to changing it for every form: {everywhere} There is no copy to offer: never make one from the library or from this design. On stop, nothing more is done."
    first, last = copy(plan, rows, library, now)
    return (f"Nothing is written or drawn. On \"this form only\", or 2, in one command:\n{command} <<'EDITS'\n{json.dumps([*first, *edits, *last], ensure_ascii=False)}\nEDITS\n"
            f"On \"every form\", or 1: {everywhere}")
