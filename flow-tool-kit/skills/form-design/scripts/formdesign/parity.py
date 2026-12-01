"""The parity check: every board shows what build-template will write, or the run stops.

The boards are drawn from build-template's own values (built.py). This check reads the finished boards back and compares
them with those values: each rule's words, the progress steps, the buttons (Save Progress, Continue, the review button,
Submit), the review screen, every choice and preset amount, every placeholder, and each page's description in full. A
board that differs is an error that names the page, the question, what is drawn and what the build writes, so a later
change to the drawing cannot bring back a canvas that shows a form nobody gets. A suggestion's card is not the form: the
boards are read without the cards, each proposed one has to be drawn once on its page, and a question drawn outside a card
that the plan does not hold is an error. Run by draw_plan.py, with and without --check. Python 3 standard library only.
"""
from __future__ import annotations

from . import boards, built, conditions, planrules, sensitive, suggestions

FALSE_CHOICES = {"True", "False"}
# Every component that asks one question. Outside a suggestion's card each one is a question of the plan, and says which.
INPUTS = {"FTK." + n for n in ("TextInput", "FormattedInput", "Picklist", "MultiPicklist", "Checkbox", "NumberInput", "TextArea", "Address",
                               "DateInput", "SignaturePad", "ImageUpload", "FileUpload", "Lookup", "RichTextInput")}


def nodes_of(node, name: str | None = None):
    """Every element of a drawn tree, in order; only the component `name` when one is given."""
    if isinstance(node, list):
        for item in node:
            yield from nodes_of(item, name)
    elif isinstance(node, dict):
        if name is None or node.get("t") == name:
            yield node
        yield from nodes_of(node.get("c") or [], name)


def plain(text) -> str:
    return " ".join(boards.plain_text(text).split())


def text_of(value) -> str:
    """The words on a drawn board, plain: its raw markup (the rule tags and notes) and what its components are given."""
    if isinstance(value, str):
        return plain(value)
    if isinstance(value, list):
        return "\n".join(text_of(v) for v in value)
    if not isinstance(value, dict):
        return ""
    if "t" in value:
        return "\n".join([text_of(list((value.get("p") or {}).values())), text_of(value.get("c") or [])])
    return text_of(value["raw"]) if "raw" in value else text_of(list(value.values()))


def _field_problems(f: dict, node: dict) -> list[str]:
    """What one drawn question shows against the keys the build writes for it."""
    written, props, out = built.keys(f), node.get("p") or {}, []
    control, variant = f.get("control"), f.get("variant") or "standard"
    # `said` differs per control: the box's own placeholder, or the words the package shows when there is none
    hint = built.text(written, "placeholder__c")
    if control == "Picklist" and variant == "standard" and props.get("placeholder") != (hint or built.SELECT):
        out.append(f"its dropdown reads {props.get('placeholder')!r} and the build shows {hint or built.SELECT!r}")
    elif control in ("TextInput", "TextArea", "FormattedInput", "RichTextInput") and (props.get("placeholder") or None) != hint:
        out.append(f"its placeholder reads {props.get('placeholder')!r} and the build writes {hint!r}")
    elif control == "NumberInput" and variant in ("standard", "currency", "stepper") and (props.get("placeholder") or None) != hint:
        out.append(f"its placeholder reads {props.get('placeholder')!r} and the build writes {hint!r}")
    if control in ("Picklist", "MultiPicklist"):
        drawn, stored = props.get("options") or [], built.choices(written) or []
        if [(str(o["value"]), str(o["label"])) for o in drawn] != [(o["value"], str(o["label"])) for o in stored]:
            out.append(f"its choices read {[o['label'] for o in drawn]} and the build writes {[o['label'] for o in stored]}")
    if control == "NumberInput" and variant == "presetamounts":
        stored = built.presets(written)
        wanted = [str(o.get("label")) for o in stored["options"]] + ([built.OTHER] if stored["other"] else [])
        if node["t"] == "FTK.NumberInput":
            drawn = [built.amount_label(v, props.get("format")) for v in props.get("presets") or []] + ([built.OTHER] if props.get("allowCustom") is not False else [])
        else:
            drawn = [str(o["label"]) for o in props.get("options") or []]
        if drawn != wanted:
            out.append(f"its amounts read {drawn} and the build writes {wanted}")
    if control == "Checkbox" and variant in conditions.CHOSEN_BOOLEANS:
        labels = str(props.get("booleanLabels") or "True/False")
        stored = str(written.get("booleanPicklistTypeOverride__c") or "True/False")
        if labels != stored:
            out.append(f"its choices read {labels} and the build writes {stored}")
        elif FALSE_CHOICES & set(labels.split("/")) and not (f.get("config") or {}).get("booleanPicklistTypeOverride__c"):
            out.append("its choices read True and False: copy the reused component's own labels (such as Yes/No) into config.booleanPicklistTypeOverride__c")
    return out


def _bar_problems(node: dict | None, wanted: dict) -> list[str]:
    if node is None:
        return ["the button bar is not drawn"]
    props, out = node.get("p") or {}, []
    for key, value in wanted.items():
        if (props.get(key) or None) != (value or None):
            out.append(f"the button bar's {key} is {props.get(key)!r} and the build shows {value!r}")
    return out


def _steps_problems(tree, kind: str | None, labels: list) -> list[str]:
    drawn = list(nodes_of(tree, "FTK.StageIndicator"))
    if kind is None:
        return [f"progress steps are drawn and the built form shows none ({n['p'].get('type')})" for n in drawn[:1]]
    if not drawn:
        return [f"no progress steps are drawn and the built form shows them ({kind})"]
    return [f"the progress steps read {n['p'].get('type')}, {n['p'].get('stages')} and the built form shows {kind}, {labels}"
            for n in drawn if (n["p"].get("type"), n["p"].get("stages")) != (kind, labels)]


def _suggestion_problems(plan: dict, drawn: list) -> list[str]:
    """Each proposed suggestion drawn once, as one, on its page; none that is answered; no question of the form inside one."""
    spots, out = suggestions.places(plan), suggestions.problems(plan)
    cards = [(b, n) for b in drawn for n in nodes_of(b["tree"]) if n.get("suggestion")]
    for kind in suggestions.KINDS:
        on = [b.get("page") for b, n in cards if n["suggestion"] == kind]
        wanted = [spots[kind][0]] if kind in spots else []
        if on != wanted:
            out.append(f"suggestions: the {suggestions.name(kind)} suggestion is drawn on pages {[n if n is None else n + 1 for n in on]} and "
                       f"belongs on {[n + 1 for n in wanted]}")
    out += [f"suggestions: a question of the form is drawn inside the {suggestions.name(card['suggestion'])} suggestion"
            for _, card in cards if any(n.get("field") for n in nodes_of(card))]
    for n, page in enumerate(planrules.pages(plan)):
        boxed = {k for b in drawn if b.get("page") == n for node in nodes_of(b["tree"]) for k in node.get("early") or []}
        out += [f"suggestions: {kind} is not answered and is drawn on page {n + 1} as part of the form"
                for s in page.get("sections") or [] for kind in suggestions.early(plan, s) if kind not in boxed]
    return out


def _mark_drawn(f: dict, section: dict, trees: list) -> bool:
    """True when a sensitive question's mark is beside it, or names it above the one component that draws several."""
    if section.get("Component_Type__c") in ("Flow", "Lightning Web Component"):
        return True  # a placeholder: its questions are not drawn
    together = section.get("component_type") in planrules.REPEATING or section.get("inner_type") == "likertSection"
    columns, named = list(nodes_of(trees, "FTK.Column")), boards.sensitive_tag(f, named=True)
    if together or f not in (section.get("fields") or []):
        return any(named in n["c"] for n in columns)
    alone, key = boards.sensitive_tag(f), boards.field_key(f)
    return any(alone in n["c"] for n in columns if any(isinstance(c, dict) and c.get("field") == key for c in n["c"]))


def problems(plan: dict, base=None) -> tuple[list[str], list[str]]:
    """(errors, warnings): every board against the values build-template writes."""
    gone = built.missing()
    if gone:
        return gone, []
    try:
        ctx = boards.Ctx(plan, {}, plan.get("slug") or "form", planrules.load_ir(plan, base))
        drawn = boards.form_boards(ctx)
    except (TypeError, ValueError, KeyError, AttributeError, IndexError):
        return [], []  # a plan that cannot be drawn yet: the other checks name why
    written = built.template(plan)
    pages = planrules.pages(plan)
    labels = [p.get("Page_Label__c") or f"Page {n}" for n, p in enumerate(pages, 1)]
    review, stages, save = written.get("Enable_Review_Screen__c"), written.get("Stages_Mode__c"), bool(written.get("Allow_Save_Progress__c"))
    steps = labels + ([written["Review_Page_Label__c"]] if review else [])
    kind = built.indicator(written, len(pages))
    submit = (plan.get("template") or {}).get("Submit_Button_Label__c") or planrules.submit_default(plan)
    errors: list[str] = _suggestion_problems(plan, drawn)
    drawn = [{**b, "tree": suggestions.without(b["tree"])} for b in drawn]  # what is left is the form

    for n, page in enumerate(pages):
        where = f"page {n + 1} ({labels[n]})"
        trees = [b["tree"] for b in drawn if b.get("page") == n]
        text = text_of(trees)
        shown = lambda rule, level="section": plain(conditions.describe(rule, ctx.index, level)) in text
        if page.get("condition") and not shown(page["condition"]):
            errors.append(f"{where}: its rule is not drawn as the build writes it ({conditions.describe(page['condition'], ctx.index)})")
        description = plain(page.get("Description__c"))
        everywhere = text_of([b["tree"] for b in drawn if b["name"].endswith("-stages.dc.html")]) if stages else text
        if description and description not in everywhere:
            errors.append(f"{where}: its description is not drawn in full ({description!r})")
        errors += [f"{where}: {p}" for p in _steps_problems(trees, kind, steps)]
        last = n == len(pages) - 1
        wanted = {"saveProgress": save, "backLabel": "Return" if stages else labels[n - 1] if n else None}
        if stages:
            wanted["nextLabel"] = "Mark Complete"
        elif not last:
            wanted["nextLabel"] = page.get("Button_Label__c") or "Continue"
        elif review:
            wanted.update(lastPage=True, reviewNext=True, reviewLabel=written["Review_Page_Button_Label__c"])
        else:
            wanted.update(lastPage=True, reviewNext=None, submitLabel=submit)
        bars = list(nodes_of(trees, "FTK.Buttons"))
        errors += [f"{where}: {p}" for p in _bar_problems(bars[-1] if bars else None, wanted)]
        asked = {boards.field_key(f) for section in page.get("sections") or [] for f in section.get("fields") or []}
        errors += [f"{where}: a question the plan does not hold is drawn as part of the form ({(node.get('p') or {}).get('label')!r})"
                   for node in nodes_of(trees) if node.get("t") in INPUTS and node.get("field") not in asked]
        for s, section in enumerate(page.get("sections") or [], 1):
            here = f"{where}, section {s}"
            if section.get("condition") and not shown(section["condition"]):
                errors.append(f"{here}: its rule is not drawn as the build writes it ({conditions.describe(section['condition'], ctx.index)})")
            errors += [f"{here}, field {f.get('label', '')!r}: it is marked sensitive and the mark is not drawn"
                       for f in sensitive.marked(section) if not _mark_drawn(f, section, trees)]
            if section.get("Component_Type__c") in ("Flow", "Lightning Web Component"):
                continue
            together = section.get("component_type") == "Repeater" or section.get("inner_type") == "likertSection"  # one component draws them all
            for f in section.get("fields") or []:
                if f.get("status") == "gap" or planrules.is_address_part(f):
                    continue
                named = f"{here}, field {f.get('label', '')!r}"
                for key in ("condition", "component_rule"):
                    if f.get(key) and f[key] != section.get("condition") and not (key == "component_rule" and f.get("condition")) and not shown(f[key], "field"):
                        errors.append(f"{named}: its rule is not drawn as the build writes it ({conditions.describe(f[key], ctx.index, 'field')})")
                if together or f.get("control") == "Repeater":
                    continue
                found = [_field_problems(f, node) for node in nodes_of(trees) if node.get("field") == boards.field_key(f)]
                if not found:
                    errors.append(f"{named}: it is not drawn")
                elif all(found):  # a question drawn twice (a Table's window) matches when one drawing does
                    errors += [f"{named}: {p}" for p in found[0]]

    screens = [b["tree"] for b in drawn if b.get("review")]
    if bool(screens) != bool(review):
        errors.append("a review screen is drawn and the built form has none" if screens else "the built form ends on a review screen and none is drawn")
    if screens and review:
        errors += [f"review screen: {p}" for p in _steps_problems(screens, kind, steps)]
        bars = list(nodes_of(screens, "FTK.Buttons"))
        errors += [f"review screen: {p}" for p in _bar_problems(bars[-1] if bars else None, {
            "saveProgress": save, "backLabel": "Return" if stages else labels[-1], "lastPage": True, "submitLabel": submit})]
        heads = [n["p"] for n in nodes_of(screens, "FTK.ReviewPage")]
        wanted = tuple(boards.plain_text(written[k]) for k in ("Review_Page_Label__c", "Review_Page_Subtitle__c"))
        if any((h.get("title"), h.get("subtitle")) != wanted for h in heads):
            errors.append(f"review screen: its heading reads {heads[0].get('title')!r}, {heads[0].get('subtitle')!r} and the build writes {wanted[0]!r}, {wanted[1]!r}")
    return errors, suggestions.warnings(plan)
