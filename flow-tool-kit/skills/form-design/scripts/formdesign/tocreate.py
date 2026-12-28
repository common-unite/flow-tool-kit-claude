"""What a design asks for that the org does not have, in words the canvas shows and Claude Code builds from (issue 753).

    mark        each new field's shape and where its data lives, on the field in plan.json (`to_create`) and in the Field audit board's row (words)
    part        what a Flow Section or a custom component should look like, do and update: nobody has to know a flow's name to draw a form
    handed      what of this design a chat cannot put in the org, so it goes to Claude Code from this canvas

Python 3 standard library only."""
from __future__ import annotations

from . import built, conditions, orgread, planrules
import reusedcomponent  # noqa: E402  names in one phrase

NEEDS = "Needs to be created"
FROM_CANVAS = 'open Claude Code and say: "get this canvas"'
SPOKEN = {"MultiPicklist": "a choice of several", "Picklist": "a choice of one"}


def _title(section: dict) -> str:
    return str(section.get("Header_Title__c") or section.get("Title__c") or "").strip()


def _of(field: dict, section: dict, plan: dict) -> str:
    component = next((c for c in plan.get("components") or [] if c.get("key") and c.get("key") == section.get("component")), {})
    return str(field.get("object") or component.get("object") or section.get("object") or "Form_Submission__c").removeprefix("FlowToolKit__")


def shape(field: dict) -> dict:
    """The kind of field, its length or its choices, and whether the question must be answered: the builder's own words for the type."""
    fields = orgread.builder("newfields")
    try:
        kind = fields.type_text(field) if fields else ""
    except ValueError:  # a control that has no field of its own
        kind = ""
    choices = [str(o["label"]) for o in conditions.options_of(field)]
    return {"kind": (kind.partition(": ")[0] if choices else kind) or SPOKEN.get(str(field.get("control")), str(field.get("control") or "a field")), **({"choices": choices} if choices else {}),
            "required": bool(field.get("required"))}


def mark(plan: dict) -> list[str]:
    """`to_create` on every new field, and off one that is there now. Returns what changed."""
    out = []
    for _, section, field in conditions.iter_fields(plan):
        for one in [field, *((field.get("repeater") or {}).get("columns") or [])]:
            want = {**shape(one), "object": _of(one, section, plan), "field": str(one.get("field") or "").replace("*__", "")} if one.get("new_field") and not one.get("ux_only") else None
            if one.get("to_create") != want:
                one.pop("to_create", None)
                if want:
                    one["to_create"] = want
                out.append(f"{one.get('label') or one.get('field')}: {words(one) or 'nothing to create'}")
    return out


def words(field: dict) -> str:
    """"Needs to be created: Picklist (Eastside, Westside), required. The answers live on Contact, as Garden_Site__c"."""
    new = field.get("to_create")
    if not new:
        return ""
    choices = f" ({', '.join(new['choices'])})" if new.get("choices") else ""
    return f"{NEEDS}: {new['kind']}{choices}, {'required' if new['required'] else 'not required'}. The answers live on {new['object'].removesuffix('__c').replace('_', ' ')}, as {new['field']}"


def part(section: dict, plan: dict) -> dict:
    """{"looks", "does", "updates"} of a section somebody builds: the spec's words, and where it has none what the design itself shows."""
    component = next((c for c in plan.get("components") or [] if c.get("key") and c.get("key") == section.get("component")), {})
    flow = section.get("Component_Type__c") == "Flow"
    saved = []
    for f in section.get("fields") or []:
        if f.get("field"):
            label = str(f.get("label") or f["field"]).rstrip(" :*")
            saved.append(f"{label} ({words(f)})" if f.get("to_create") else f"{label} (saved in {str(f['field']).replace('*__', '')} on {_of(f, section, plan).removesuffix('__c').replace('_', ' ')})")
    return {"looks": component.get("looks_like") or ("Its screens take the form's own look." if flow else "The form's own look, like the sections around it."),
            "does": component.get("what_it_does") or f"What the {_title(section) or 'section'} section asks for; not described yet.",
            "updates": "; ".join([*([str(component["updates"])] if component.get("updates") else []), *saved]) or "No field is named yet."}


def handed(plan: dict) -> tuple[str, str]:
    """(the one line for the person that names what Claude Code makes from this canvas, the same in the reply's few words); "" for a design with nothing of the kind."""
    sections = [s for p in planrules.pages(plan) for s in p.get("sections") or []]
    of = lambda kind: [_title(s) or "a section" for s in sections if s.get("Component_Type__c") == kind]  # noqa: E731
    flows, own = of("Flow"), of("Lightning Web Component")
    prefill = (plan.get("template") or {}).get("Prefill_Flow_Api_Name__c")
    pictures = list((plan.get(built.NOT_FOUND) or {}).values())
    site = str((plan.get("intake") or {}).get("site") or "").strip()
    count = lambda names, one, many: f"the {one if len(names) == 1 else many} for {_and(names)}"  # noqa: E731
    parts = [*([count(flows, "flow", "flows")] if flows else []), *(["the flow that fills the form in when it opens"] if prefill and not str(prefill).startswith("FlowToolKit__") else []),
             *([count(own, "custom component", "custom components")] if own else []), *([f"uploading {'a picture' if len(pictures) == 1 else f'{len(pictures)} pictures'} ({', '.join(pictures)})"] if pictures else []),
             *([f"putting the form on {site}"] if site else [])]
    if not parts:
        return "", ""
    made = [*(f"“{x}”" for x in dict.fromkeys([*flows, *own])), *(["what fills the form in when it opens"] if any("fills the form in" in x for x in parts) else []), *([" and ".join(pictures) if len(pictures) < 3 else "the pictures"] if pictures else []), *([f"its place on {site}"] if site else [])]
    return f"I can build the form itself here. Claude Code makes the rest from this canvas: {_and(parts)}. For that, {FROM_CANVAS}.", f"I can build the form here. Claude Code makes the rest from this canvas: {reusedcomponent.some(made)}."


def _and(names: list) -> str:
    names = list(dict.fromkeys(names))
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def name(plan: dict) -> list[str]:
    """A name for each flow or component that was only described, so nobody is asked for one: the skill that builds it can take another."""
    import apiname
    out, sections = [], [s for p in planrules.pages(plan) for s in p.get("sections") or []]
    for section in sections:
        flow, title = section.get("Component_Type__c") == "Flow", _title(section)
        key = "FlowApiName__c" if flow else "lwcComponentName__c"
        if section.get("Component_Type__c") not in ("Flow", "Lightning Web Component") or section.get(key):
            continue
        taken, spoken = {str(s.get(key)) for s in sections}, apiname.words(title) or ["Section"]
        base = apiname.make("Form Section " + " ".join(spoken), limit=70) if flow else "c:" + "".join(w[:1].upper() + w[1:].lower() if n else w.lower() for n, w in enumerate(apiname.words(apiname.make(" ".join(spoken), lead="form", limit=30).replace("_", " ")))) + "Section"
        section[key] = next(x for x in (base, *(f"{base}{n}" for n in range(2, 99))) if x not in taken)
        section["name_proposed"] = True
        out.append(f"{title or 'a section'}: {section[key]}, a name to build it under")
    return out
