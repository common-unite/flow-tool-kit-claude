"""A component a form reuses, as the partner reads it and as the form really shows it (issue 674).

A reused component goes on the form whole: its own fields, labels and required flags, whatever the section was drawn with.
form-design's match keeps what it holds (library_match.holds); `take` writes that on the plan's section once the reuse is
chosen, so the canvas, the build question and the read-back all speak of the same questions. `differences` compares the
section with what the org itself says of the component.

One copy, used by form-design (the match, the canvas) and build-template (the answer, the read-back). Python 3 standard
library only.
"""
from __future__ import annotations

import copy
import re

import addressparts

N = "FlowToolKit__"
# A name Form Builder made (Form_ab12cd_ef34gh, Acco_bil2g79ff_bil2g7ba13h06o3l01GXNeAAO): it says nothing to a person
MACHINE_NAME = re.compile(r"^(?:FlowToolKit__)?(?:Form_(?=\w*\d)[a-z0-9]{6,}_\w{6,}|[A-Z][a-z]{1,3}_[a-z0-9]{8,}_\w{12,})$")


OWN = "submission: the reused component's own question"
WORDS = "the reused component's own words, as the reuse question said"
# A match this strong is the recommendation, and the build's plain yes reuses it (issue 693); a weaker one is only named
STRONG = 0.8
# Under this, a component asks more than it holds: a phone question and a component with a phone among its four fields is no match, and naming it
# is noise the person has to read past (issue 734: 25% and 33%, each for one question)
WORTH = 0.5


def by_default(match: dict | None) -> bool:
    return bool((match or {}).get("name")) and float(match.get("score") or 0) >= STRONG


def worth(match: dict | None) -> bool:
    """Whether a match is close enough to be named. One with no score was chosen by name."""
    return bool((match or {}).get("name")) and (not match.get("score") or float(match["score"]) >= WORTH)


def percent(match: dict) -> str:
    return f"match {round(float(match.get('score') or 0) * 100)}%"


def bare(name) -> str:
    return str(name or "").replace("*__", N).removeprefix(N)


def label(row: dict) -> str:
    """Its own label, else its name in words; never a name only a machine reads."""
    if row.get("label"):
        return str(row["label"])
    name = str(row.get("name") or "")
    return "form component" if not name or MACHINE_NAME.match(name) else re.sub(r"__c$", "", bare(name)).replace("_", " ")


def called(row: dict, asked: bool = False) -> str:
    """The component and whose it is: the org's own, or one the package ships. `asked`: the words of the reuse question, which the
    person says back in the yes, so where it comes from is a sentence of its own there."""
    if not row.get("packaged"):
        return f"your {label(row)}"
    return f"the {label(row)} component" + ("" if asked else " (comes with Flow Tool Kit)")


def named(names) -> str:
    """The names in one phrase, each without the period its own words end with: the sentence has its own."""
    names = [re.sub(r"(?<!\.)\.$", "", str(n).rstrip()) for n in names]
    return f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else "".join(names)


def some(names, most: int = 3) -> str:
    """The first few in one phrase, and how many more: for a line that has to stay short."""
    names = list(dict.fromkeys(map(str, names)))
    return f"{', '.join(names[:most])} and {len(names) - most} more" if len(names) > most else named(names)


def adds_words(adds) -> str:
    """The questions a reuse adds, each with whether people have to answer it when that is known; "" for none."""
    said = {True: " (required)", False: " (optional)"}
    return named(f"{a.get('label') or bare(a.get('field'))}{said.get(a.get('required'), '')}" for a in adds or [])


def _follow(plan: dict, entry: dict, old: str, new: str) -> None:
    """Every rule, payment line and link parameter that reads this question reads its new field."""
    sid, field = entry.get("source_id"), bare(old)
    alone = not any(bare(f.get("field")) == field for p in plan.get("pages") or [] for s in p.get("sections") or []
                    for f in s.get("fields") or [] if f is not entry)

    def walk(node):
        if isinstance(node, dict):
            if "control" not in node and bare(node.get("field")) == field and (node["source_id"] == sid if node.get("source_id") else alone):
                node["field"] = new
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    for part in ("pages", "payment", "url_parameters"):
        walk(plan.get(part))


def width(config: dict):
    """How wide the component draws a question beside others, in columns of 12 (a number, or "shrink"); None when what was read does not say it."""
    value = str(next((v for k, v in (config or {}).items() if str(k).endswith("widthLarge__c")), None) or "")
    return int(value) if value.isdigit() else value or None


TAKEN = "the reused component leaves it"


def _before(entry: dict) -> bool:
    """The design's own required flag, before any reuse. A plan taken over before issue 743 kept only the words that it changed."""
    return entry.get("required_before", bool(entry.get("required")) != str(entry.get("required_change") or "").startswith(TAKEN))


def _mark(entry: dict, required: bool) -> None:
    """The component's own required flag. One that is not the original's is the person's answer to the reuse question, which says it.
    The design's own flag stays beside it: required_change may hold a reason the person gave before any reuse (issue 743)."""
    entry.setdefault("required_before", _before(entry))
    if bool(entry.get("required")) != bool(required) and not entry.get("required_change"):
        entry["required_change"] = f"{TAKEN} {'required' if required else 'optional'}, as the reuse question said"
    entry["required"] = bool(required)


def follow_row(fields: list) -> None:
    """An address's own row decides what the form marks required (addressparts), so over a reused component's parts it follows them. The
    original's row stayed required over parts the component leaves optional, and the canvas could not be drawn again (issue 705)."""
    for kind, run in addressparts.groups(fields):
        row = next((f for f in run if addressparts.plan_variant(f) == "Address"), None) if kind == "address" else None
        parts = [f for f in run if f is not row]
        if row is not None and parts and all("required" in f for f in parts):
            _mark(row, any(f["required"] for f in parts))


def mend(plan: dict) -> list[str]:
    """A plan that reused a component before issue 705: its questions say where they are saved in words no drawing takes, its address row
    kept the original's required flag, and its own words read as mistakes. One line per section put right."""
    reused, lines = {c.get("key") for c in plan.get("components") or [] if isinstance(c, dict) and c.get("decision") == "reuse"}, []
    for section in (s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") in reused):
        old = [f for f in section.get("fields") or [] if f.get("placement") == OWN.split(": ", 1)[1]]
        for f in old:
            f.update(placement=OWN)
            f.setdefault("label_change", WORDS)
        if old:
            follow_row(section["fields"])
            lines.append(f"{section.get('Header_Title__c') or section.get('Title__c') or 'a section'}: drawn as the component it reuses")
    return lines


def take(plan: dict, component: dict, section: dict, holds: dict) -> None:
    """The section's questions become the component's own: its fields, labels and required flags, in place. A whole name the
    component asks as First and Last becomes those two. What it asks besides goes in component["adds"], named and never drawn as
    a question of the design. The form's help text goes: the component shows its own."""
    fields = section.get("fields") or []
    for question in (holds or {}).get("questions") or []:
        sid = question.get("source_id")
        at = next((i for i, f in enumerate(fields) if (f.get("source_id") == sid if sid else bare(f.get("field")) == bare(question.get("field")))), None)
        if at is None or not question.get("to"):
            continue
        entry = fields[at]
        for n, own in enumerate(question["to"]):
            if n:
                entry = copy.deepcopy(fields[at])
                entry.pop("source_id", None)
                fields.insert(at + n, entry)
            old = entry.get("field")
            for key in ("new_field", "meaning_check", "help"):
                entry.pop(key, None)
            if not n and old and bare(old) != bare(own["field"]):
                _follow(plan, entry, old, own["field"])
            if " ".join(str(entry.get("label") or "").split()).casefold() != " ".join(str(own["label"] or "").split()).casefold():
                entry.setdefault("label_change", WORDS)
                entry.setdefault("label_before", entry.get("label"))  # said in the reply with the component's own (`worded`)
            entry["object"] = bare(own.get("object") or "Form_Submission__c")  # the field's own object goes with it: a Contact question reused here is no longer one of the Contact's
            entry.update(field=own["field"], label=own["label"], placement=OWN if bare(own.get("object") or "Form_Submission__c") == "Form_Submission__c" else OWN.replace("submission", "source-object", 1))
            if own.get("width") and entry.get("widths"):  # the canvas draws the component's own width (issue 816)
                entry["widths"] = [own["width"], *entry["widths"][1:]]
            if "required" in own:
                _mark(entry, own["required"])
    adds = [{k: a[k] for k in ("field", "label", "required") if k in a} for a in (holds or {}).get("adds") or []]
    follow_row(fields)
    component.pop("adds", None)
    if adds:
        component["adds"] = adds


def shown_as(plan: dict) -> set:
    """The keys of the components whose sections the canvas draws as the org's own (`as_reused`)."""
    if isinstance(plan.get("build"), dict) and plan["build"].get("template_id"):
        return set()
    return {c.get("key") for c in plan.get("components") or [] if isinstance(c, dict) and by_default(c.get("library_match")) and not c["library_match"].get("answer")
            and c.get("decision") != "reuse" and c["library_match"].get("holds")}


def as_reused(plan: dict) -> dict:
    """The plan as the canvas draws it: a section whose match is close enough that the build reuses it on a plain yes is drawn with the component's own
    labels, required flags and, in an address, its Country, before any yes (issue 712: the first canvas drew the original's, and the build then
    made something else). The plan itself keeps the original's until the yes. A form in the org keeps its sections, so nothing is drawn otherwise."""
    keys = shown_as(plan)
    if not keys:
        return plan
    out = copy.deepcopy(plan)
    components = {c.get("key"): c for c in out["components"]}
    for section in (s for p in out.get("pages") or [] for s in p.get("sections") or [] if s.get("component") in keys):
        component = components[section["component"]]
        take(out, component, section, component["library_match"]["holds"])
        fields = section.get("fields") or []
        row = next((f for f in fields if addressparts.plan_variant(f) == "Address"), None)
        for own in component.get("adds") or []:
            if row is not None and bare(own.get("field")).endswith("Country__c"):
                fields.append({**{k: row[k] for k in ("object", "widths") if k in row}, "control": "Address", "variant": "Country", "field": own["field"],
                               "label": own.get("label") or "Country", "required": bool(own.get("required")), "placement": OWN, "status": "supported"})
    return out


def required_words(names: list, required: bool) -> str:
    """What reusing it does to who must answer. The canvas draws the component's own marks (`as_reused`), so the line says what the board shows, and what it would be without
    the component: "optional in your design" was said of questions the board drew as required (issue 769)."""
    here, there = ("required", "optional") if required else ("optional", "required")
    one = len(names) == 1
    return f"{named(names)} {'is' if one else 'are'} {here} in it, and drawn so; built new, {'it' if one else 'they'} would be {there}."


def flags(section: dict, match: dict) -> list[dict]:
    """Each question the component marks required or optional: {"field", "label", "required" there, "before": as the design had it}."""
    fields, out = section.get("fields") or [], []
    for q in (match.get("holds") or {}).get("questions") or []:
        entry = _entry(fields, q)
        out += [{"field": bare(o.get("field")), "label": str(o.get("label") or bare(o.get("field")).removesuffix("__c").replace("_", " ")), "required": bool(o["required"]), "before": _before(entry)}
                for o in q.get("to") or [] if entry and "required" in o]
    return out


def _entry(fields: list, q: dict) -> dict | None:
    sid = q.get("source_id")
    return next((f for f in fields if (f.get("source_id") == sid if sid else bare(f.get("field")) in {bare(q.get("field")), *(bare(o.get("field")) for o in q.get("to") or [])})), None)


def changes(section: dict, match: dict) -> str:
    """What the reuse changes on this section, in sentences for the reply before the yes (issue 743: an address the original requires became
    optional, and the person read it after the build). What the org itself says of the component is in match["holds"]."""
    holds, fields = match.get("holds") or {}, section.get("fields") or []
    softer, harder = ([x["label"] for x in flags(section, match) if x["required"] == to != x["before"]] for to in (False, True))
    out = [required_words(softer, False)] if softer else []
    out += [required_words(harder, True)] if harder else []
    adds = adds_words(holds.get("adds"))
    return " ".join(out + ([f"It also asks {adds}."] if adds else []))


def worded(section: dict, match: dict) -> list[str]:
    """Each question the component words otherwise than the original or the person did: "“State” reads “State/Province”" (issue 776: never silent, and the way back beside it)."""
    out, same = [], lambda x: " ".join(str(x).strip(" :*").split()).casefold()  # noqa: E731
    for q in (match.get("holds") or {}).get("questions") or []:
        entry = _entry(section.get("fields") or [], q)
        theirs = [str(o.get("label") or "") for o in q.get("to") or []]
        mine = str((entry or {}).get("label_before") or (entry or {}).get("label") or "").strip(" :*")
        if entry and theirs and all(theirs) and same(mine) not in {same(x) for x in theirs}:
            out.append(f"“{mine}” reads {' and '.join(f'“{x}”' for x in theirs)}")
    return out


def _both(section: dict, component: dict, real: list) -> tuple[dict, dict]:
    """({field: the plan's question}, {field: the component's own}), by the same names."""
    mapped = {bare(k).lower(): bare(v).lower() for k, v in ((component.get("catalog_match") or {}).get("submission_map") or {}).items()}
    planned = {mapped.get(key, key): f for f in [*(section.get("fields") or []), *(component.get("adds") or [])]
               if (key := bare(f.get("field")).lower()) not in ("", "id")}  # a mapped component's own fields are its object's
    return planned, {bare(f["field"]).lower(): f for f in real if bare(f.get("field")).lower() not in ("", "id")}


def widths(section: dict, component: dict, real: list) -> tuple[str, bool]:
    """(the questions the component draws wider or narrower than the design does, as one line, "" for none; whether some width was not read). The width beside other questions
    alone, which is what the canvas shows. Nothing is wrong on the form: a reused component keeps its own (issue 816: a check that compared none of them said "0 mismatches")."""
    planned, theirs = _both(section, component, real)
    drawn = [(planned[k], f.get("width")) for k, f in theirs.items() if planned.get(k, {}).get("widths") and planned[k].get("control") != "Address"]  # an address draws its own parts
    other = [f"{f.get('label')} {own} (drawn {f['widths'][0]})" for f, own in drawn if own and own != f["widths"][0]]
    return f"its questions keep the component's own widths, in columns of 12: {named(other)}" if other else "", any(own is None for _, own in drawn)


def differences(section: dict, component: dict, real: list) -> list[str]:
    """What the org's component has and the plan's section does not say, one line each; [] when they agree. `real`: its
    questions as the org gives them, {"field", "label" (None when it uses the field's own), "required"}. Their widths are a line of their own (`widths`)."""
    planned, theirs = _both(section, component, real)
    out = []
    for key, f in theirs.items():
        said = f.get("label") or bare(f["field"]).removesuffix("__c").replace("_", " ")
        if key not in planned:
            out.append(f"it also asks {said}{' (required)' if f.get('required') else ''}")
            continue
        plan_label = str(planned[key].get("label") or "")
        if f.get("label") and "{{" not in f["label"] and " ".join(f["label"].split()).casefold() != " ".join(plan_label.split()).casefold():
            out.append(f"“{plan_label}” reads “{f['label']}” there")
        if "required" in planned[key] and bool(planned[key]["required"]) != bool(f.get("required")):
            out.append(f"{plan_label or said} is {'required' if f.get('required') else 'optional'} there, and {'required' if planned[key]['required'] else 'optional'} in the design")
    out += [f"it does not ask {planned[k].get('label') or k}" for k in planned if k not in theirs]
    return out
