"""The parity check: every board shows what build-template will write, or the run stops.

The boards are drawn from build-template's own values (built.py). This check reads the finished boards back and compares
them with those values: each rule's words, the progress steps, the buttons (Save Progress, Continue, the review button,
Submit), the review screen, every choice and preset amount, every placeholder, an address's part labels, the logo and the banner
picture, the weight of the labels, each page's description in full, its own words and the footer, and every heading's style, band and color
(a page's, a section's, an address's own). A board that differs is an error that names the page, the question, what is drawn and what the build writes, so a later
change to the drawing cannot bring back a canvas that shows a form nobody gets. A suggestion's card is not the form: the
boards are read without the cards, each proposed one has to be drawn once on its page, and a question drawn outside a card
that the plan does not hold is an error. Run by draw_plan.py, with and without --check. Python 3 standard library only.
"""
from __future__ import annotations

from . import askedfor, boards, built, conditions, planrules, sensitive, suggestions
import reusedcomponent  # noqa: E402  the shared lib, on the path through built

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


def _part_problems(f: dict, fields: list, nodes: list) -> list[str]:
    """An address's part labels against the ones the build writes. A part with none shows the field's own Salesforce label,
    which nobody can draw."""
    run = next((r for kind, r in planrules.addressparts.groups(fields) if kind == "address" and any(p is f for p in r)), [])
    wanted = {boards.ADDRESS_PARTS[p["variant"]]: built.part_label(p) for p in run if p.get("variant") in boards.ADDRESS_PARTS}
    out = [f"its {name} part has no label, so the form shows the field's own Salesforce label: give it one" for name, label in wanted.items() if not label]
    drawn = [n["p"].get("labels") or {} for n in nodes if n.get("t") == "FTK.Address"]
    named = {k: v for k, v in wanted.items() if v}
    return out + [f"its parts read {d} and the build writes {named}" for d in drawn if d != named][:1]


PICTURES = {"logo": "the logo", "banner": "the banner picture", "package-banner": "the package's photo"}  # stand-ins for the urls


def _picture_problems(plan: dict, where: str, tree) -> list[str]:
    """One board's banner against what the form shows: the logo, its marked place and the picture."""
    shown = built.pictures(plan)
    tops = [n for n in nodes_of(tree) if n.get("t") == "FTK.Banner" or (n.get("p") or {}).get("class", "").startswith("ftk-banner-host")]
    out = []
    for top in tops:
        marks = [n for n in nodes_of(top) if str((n.get("p") or {}).get("class") or "").startswith("ftk-banner-logo ")]
        images = {n["p"]["class"]: n["p"]["src"] for n in nodes_of(top, "img")}
        logo, picture = (top["p"].get("logo"), top["p"].get("image")) if top["t"] == "FTK.Banner" else (
            images.get("ftk-banner-logo-image"), images.get("ftk-banner-image"))
        wanted = PICTURES["logo"] if shown["logo"] in ("shown", "not built") else None  # not built: drawn, and said (picture_notes)
        if logo != wanted:
            out.append(f"{where}: the banner draws {logo or 'no logo'} and the form shows {wanted or 'none'}")
        if any("Logo" in n["c"] for n in marks):
            out.append(f"{where}: the place of a logo is marked, and " + ("its picture is there to draw" if wanted else "there is none"))
        wanted = {"shown": PICTURES["banner"], "none": PICTURES["package-banner"], "not built": PICTURES["package-banner"]}.get(shown["banner"])
        if built.kit_on(plan):  # a kit's own picture, drawn before it is in the org, or none
            wanted = PICTURES["banner"] if built.banner_drawn(plan) else None
        if picture != wanted:
            out.append(f"{where}: the banner draws {picture or 'no picture'} and the form shows {wanted or 'none that can be drawn'}")
    return out


def _weight_problems(plan: dict, where: str, tree) -> list[str]:
    wanted = built.label_weight(built.saved_styles(plan))
    return [f"{where}: labels are drawn at weight {n['p'].get('labelWeight') or 'the kit default'} and the form saves {wanted}"
            for n in nodes_of(tree, "FTK.FormStyle") if n["p"].get("labelWeight") != wanted][:1]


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
    out = suggestions.problems(plan)
    cards = [(b, n) for b in drawn for n in nodes_of(b["tree"]) if n.get("suggestion")]
    for kind in suggestions.KINDS:
        on = [b.get("page") for b, n in cards if n["suggestion"] == kind]
        wanted = []  # a suggestion's card is never on a page board (suggestions.under; issue 481)
        if on != wanted:
            out.append(f"suggestions: the {suggestions.name(kind)} suggestion is drawn on pages {[n if n is None else n + 1 for n in on]} and "
                       f"belongs on {[n + 1 for n in wanted]}")
    out += [f"suggestions: a question of the form is drawn inside the {suggestions.name(card['suggestion'])} suggestion"
            for _, card in cards if any(n.get("field") for n in nodes_of(card))]
    for n, page in enumerate(planrules.pages(plan)):
        boxed = {k for tree in boards.buildernotes.of_page(drawn, n) for node in nodes_of(tree) for k in node.get("early") or []}
        out += [f"suggestions: {kind} is not answered and is drawn on page {n + 1} as part of the form"
                for s in page.get("sections") or [] for kind in suggestions.early(plan, s) if kind not in boxed]
    return out


def _mark_drawn(f: dict, section: dict, trees: list) -> bool:
    """True when a sensitive question's mark is among its page's notes, by its name."""
    if section.get("Component_Type__c") in ("Flow", "Lightning Web Component"):
        return True  # its questions are asked by the flow
    mark = boards.sensitive_note(f)
    return any(n.get("text") == mark["note"] and boards.buildernotes.lead_of(mark["about"]) in str(n.get("raw")) for n in trees)


def _heading_problem(where: str, look: dict, nodes: list, plan: dict) -> list[str]:
    """One heading as the form draws it (headings.py) against the ones drawn with its words: the header style, the band
    behind it, and the color of its words."""
    drawn = [n["p"] for n in nodes if plain(n["p"].get("title")) == plain(look["title"])]
    if not drawn:
        return [f"{where}: its heading {look['title']!r} is not drawn"]
    brand = planrules.style(plan)["brand"]
    color = lambda value: str(brand if value is boards.BRAND else value or "").lower()
    out = []
    for p in drawn:
        style = "divider" if p.get("headerDisplay") == "Divider" else p.get("headerStyle") or "classic"
        wrong = [f"its {name} is {shown or 'none'} on the canvas and {written or 'none'} on the form" for name, shown, written in (
            ("header style", style, look["style"]), ("band", color(p.get("headerBackground")), color(look["band"])),
            ("title color", color(p.get("titleColor")), color(look["title_color"])),
            ("divider line", color(p.get("dividerColor")), color(boards.pagewords.line(plan, built.saved_styles(plan))["color"]
                                                                 if look["style"] == "divider" else "")),
            ("divider shape", color(p.get("brandColor")), color(look.get("brand"))),
            ("line under the title", plain(p.get("subtitle")), plain(look["subtitle"])),
            ("pretitle", plain(p.get("kicker")), plain(look.get("kicker"))), ("body", plain(p.get("lead")), plain(look.get("lead"))),
            ("badges", "; ".join(p.get("tags") or []), "; ".join(look.get("tags") or [])),
            ("line color", color(p.get("subtitleColor")), color(look["subtitle_color"])),
            ("icon", p.get("icon") or "", look["icon"] or ""),
            ("icon color", color(p.get("iconColor")) if p.get("icon") else "", color(look["icon_color"]) if look["icon"] else "")) if shown != written]
        if not wrong:
            return []
        out = out or wrong
    return [f"{where}, heading {look['title']!r}: {p}" for p in out]


def _headings_problems(plan: dict, page: dict, where: str, trees: list) -> list[str]:
    """Every heading of one page, from the records the build writes and the styles it saves: the page's own, each
    section's, and the one an address draws for itself."""
    tokens, found, theme = built.saved_styles(plan), {}, planrules.headings.theme(plan)
    for node in nodes_of(trees):
        found.setdefault(node.get("heading"), []).append(node)
    look, out = boards.page_look(plan, page, tokens), []  # merge fields filled in, as the canvas shows them
    if look:
        out += _heading_problem(where, look, found.get("page") or [], plan)
    for s, section in enumerate(page.get("sections") or [], 1):
        here = f"{where}, section {s}"
        look = planrules.headings.section(section, tokens, theme)
        if look:
            out += _heading_problem(here, look, found.get("section") or [], plan)
        if (section.get("component_type") in planrules.REPEATING or section.get("inner_type") == "likertSection"
                or section.get("Component_Type__c") in ("Flow", "Lightning Web Component")):
            continue
        for part in built.parts(section):
            if part.get("title") and part.get("type") == planrules.addressparts.SECTION_TYPE:
                out += _heading_problem(here, planrules.headings.inner(part, tokens, theme), found.get("address") or [], plan)
    return out


def _words_problems(page: dict, where: str, trees: list) -> list[str]:
    """The page's own words (pagewords.py) against the ones drawn: each one the form shows, once, as it is stored, above the
    sections or below them as the form has it, and none it does not show."""
    words, out = boards.pagewords, []
    wanted = {**dict(words.around(page, words.ABOVE)), **dict(words.around(page, words.BELOW))}
    order = [n for n in nodes_of(trees) if n.get("t") == "FTK.Section" or n.get("heading") == "page" or n.get("words") in words.ABOVE + words.BELOW]
    places = [n.get("words") or ("heading" if n.get("heading") == "page" else "section") for n in order]
    for key in words.ABOVE + words.BELOW:
        drawn = [(n["c"][0].get("p") or {}).get("html") for n in order if n.get("words") == key]
        if drawn != ([wanted[key]] if key in wanted else []):
            out.append(f"{where}: its {key} reads {drawn} on the canvas and {wanted.get(key)!r} on the form")
        elif drawn and "section" in places and (key in words.BELOW) != (places.index(key) > places.index("section")):
            out.append(f"{where}: its {key} is drawn {'above' if key in words.BELOW else 'below'} its sections, and the form shows it on the other side")
    above = [k for k in places if k == "heading" or k in words.ABOVE]
    if above != [k for k in ("heading", *words.ABOVE) if k in above]:
        out.append(f"{where}: its heading and its words are drawn in another order ({', '.join(above)})")
    return out


def _footer_problems(plan: dict, where: str, trees: list) -> list[str]:
    """The footer the form shows under a page or the review screen against the one drawn: its words, its line and their size."""
    tokens = built.saved_styles(plan)
    foot, drawn = boards.pagewords.footer(plan, tokens), [n for n in nodes_of(trees) if n.get("footer")]
    if len(drawn) != bool(foot):
        return [f"{where}: {len(drawn)} footers are drawn and the form shows {'one' if foot else 'none'}"]
    if not foot:
        return []
    rule = [(n["p"].get("variant"), str(n["p"].get("borderColor") or "").lower(), n["p"].get("ruleSize")) for n in nodes_of(drawn, "FTK.Divider")]
    words = [n["p"].get("html") for n in nodes_of(drawn, "FTK.RichText")]
    out = [] if words == [foot["text"]] else [f"{where}: the footer reads {words} and the form shows {foot['text']!r}"]
    if rule != [("line", (foot["color"] or "").lower(), 2)]:
        out.append(f"{where}: the footer's line is drawn {rule} and the form shows a 2px line in {foot['color'] or 'a color not known here'}")
    return out


def _divider_problems(plan: dict, where: str, trees: list) -> list[str]:
    """A section's own divider takes its line's color where the footer's line does."""
    brand = planrules.headings.divider_brand(planrules.headings.theme(plan), built.saved_styles(plan)).lower()
    color = (boards.pagewords.line(plan, built.saved_styles(plan))["color"] or "").lower()
    return [f"{where}: a divider is drawn in {n['p'].get('borderColor') or 'the kit gray'} and the form shows it in {color or 'a color not known here'}"
            for n in nodes_of(trees) if n.get("divider") and str(n["p"].get("borderColor") or "").lower() != color][:1] + [
        f"{where}: a divider's shape is drawn in {n['p'].get('brandColor') or 'the brand'} and the form shows it in {brand}"
        for n in nodes_of(trees) if n.get("divider") and str(n["p"].get("brandColor")).lower() != brand][:1]


def _size_problems(plan: dict, where: str, trees: list) -> list[str]:
    scale = f"--ftk-font-scale: {boards.pagewords.scale(built.saved_styles(plan)):g}"
    return [f"{where}: its {n['words']} is drawn at another size than the form's ({n['p'].get('style')}, not {scale})"
            for n in nodes_of(trees) if n.get("words") and n["p"].get("style") != scale]


def _reuse_problems(plan: dict) -> list[str]:
    """What the reply says a reused component does to who must answer, against the board that draws it, both ways (issue 769: names and a phone were said to be optional
    under a board that drew them required). Each question the component marks is drawn with that mark, and the line names exactly the ones it changes."""
    held = {c.get("key"): c["library_match"] for c in plan.get("components") or [] if isinstance(c, dict) and isinstance(c.get("library_match"), dict) and c["library_match"].get("holds")
            and c["library_match"].get("answer") != "new" and (c.get("decision") == "reuse" or reusedcomponent.by_default(c["library_match"]))}
    if not held or planrules.is_built(plan):
        return []
    now, out = reusedcomponent.as_reused(plan), []
    boxes = {s.get("component"): s for p in planrules.pages(plan) for s in p.get("sections") or []}
    drawn = {n["field"]: n for b in boards.form_boards(boards.Ctx(now, PICTURES, now.get("slug") or "form")) if b.get("page") is not None for n in nodes_of(b["tree"])
             if n.get("field") and n.get("t") in INPUTS}
    for section in (s for p in planrules.pages(now) for s in p.get("sections") or [] if s.get("component") in held):
        match, home = held[section["component"]], boxes[section["component"]]
        said, marks, title = reusedcomponent.changes(home, match), [], askedfor.title_of(section)
        for flag in reusedcomponent.flags(home, match):
            f = next((f for f in section.get("fields") or [] if planrules._bare(f.get("field")) == flag["field"] and f.get("control") != "Address"), None)
            node = drawn.get(boards.field_key(f)) if f else None
            if node is not None and bool(node["p"].get("required")) != flag["required"]:
                out.append(f"{title}: {flag['label']!r} is drawn {'optional' if flag['required'] else 'required'}, and the component it reuses has it the other way")
            marks += [flag] if flag["before"] != flag["required"] else []
        for mark in (False, True):
            names = [x["label"] for x in marks if x["required"] == mark]
            if names and reusedcomponent.required_words(names, mark) not in said:
                out.append(f"{title}: the reply does not say that {', '.join(names)} {'is' if len(names) == 1 else 'are'} {'required' if mark else 'optional'} in the component it reuses")
    return out


def problems(plan: dict, base=None) -> tuple[list[str], list[str]]:
    """(errors, warnings): every board against the values build-template writes."""
    gone = built.missing()
    if gone:
        return gone, []
    try:
        ctx = boards.Ctx(plan, PICTURES, plan.get("slug") or "form", planrules.load_ir(plan, base))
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
    errors: list[str] = _suggestion_problems(plan, drawn) + _reuse_problems(plan)
    drawn = [{**b, "tree": suggestions.without(b["tree"])} for b in drawn]  # what is left is the form

    for b in drawn:
        errors += _picture_problems(plan, b["title"], b["tree"]) + _weight_problems(plan, b["title"], b["tree"])
    if any(True for b in drawn for _ in nodes_of(b["tree"], "FTK.Banner")) or any("ftk-banner-host" in str(b["tree"]) for b in drawn):
        noted = text_of([b["tree"] for b in drawn if b.get("builder")])
        errors += [f"{boards.buildernotes.TITLE}: the canvas does not say what it has to about a picture ({note})" for note in built.picture_notes(plan) if plain(note) not in noted]

    for n, page in enumerate(pages):
        where = f"page {n + 1} ({labels[n]})"
        on_page = [b for b in drawn if b.get("page") == n]
        errors += [f"{where}: its board shows a note a visitor would not see, which belongs on the {boards.buildernotes.TITLE} board: {stray}"
                   for b in on_page for stray in boards.buildernotes.strays(b)]
        trees = [b["tree"] for b in on_page] + boards.buildernotes.of_page(drawn, n)  # the page, and what the notes' board says of it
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
        errors += _headings_problems(plan, page, where, trees)
        errors += _words_problems(page, where, trees) + _footer_problems(plan, where, trees) + _size_problems(plan, where, trees)
        errors += _divider_problems(plan, where, trees)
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
                if f.get("control") == "Address":
                    errors += [f"{named}: {p}" for p in _part_problems(f, section.get("fields") or [], [n for n in nodes_of(trees) if n.get(
                        "field") == boards.field_key(f)])]
                if not found:
                    errors.append(f"{named}: it is not drawn")
                elif all(found):  # a question drawn twice (a Table's window) matches when one drawing does
                    errors += [f"{named}: {p}" for p in found[0]]

    screens = [b["tree"] for b in drawn if b.get("review")]
    if bool(screens) != bool(review):
        errors.append("a review screen is drawn and the built form has none" if screens else "the built form ends on a review screen and none is drawn")
    if screens and review:
        errors += [f"review screen: {p}" for p in _steps_problems(screens, kind, steps)] + _footer_problems(plan, "review screen", screens)
        bars = list(nodes_of(screens, "FTK.Buttons"))
        errors += [f"review screen: {p}" for p in _bar_problems(bars[-1] if bars else None, {
            "saveProgress": save, "backLabel": "Return" if stages else labels[-1], "lastPage": True, "submitLabel": submit})]
        heads = [n["p"] for n in nodes_of(screens, "FTK.ReviewPage")]
        wanted = tuple(boards.plain_text(written[k]) for k in ("Review_Page_Label__c", "Review_Page_Subtitle__c"))
        if any((h.get("title"), h.get("subtitle")) != wanted for h in heads):
            errors.append(f"review screen: its heading reads {heads[0].get('title')!r}, {heads[0].get('subtitle')!r} and the build writes {wanted[0]!r}, {wanted[1]!r}")
    everything = [text_of(b["tree"]) for b in drawn]
    errors += [f"the canvas has to say this once, and says it {times} times: {note}" for note in boards.pagewords.notes(plan, built.saved_styles(plan))
               if (times := sum(text.count(plain(note)) for text in everything)) != 1]
    return errors, suggestions.warnings(plan)
