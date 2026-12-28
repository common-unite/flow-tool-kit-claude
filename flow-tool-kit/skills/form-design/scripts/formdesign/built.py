"""What build-template will write, from the code build-template writes it with, so the canvas and the draft cannot differ.

The drawing (boards.py), the rule text (conditions.py) and the parity check (parity.py) all take their values from here.
A field's keys are fieldmap.package_keys, the one design-to-package table, read in place from the build-template skill
beside this one (shared lib siblings.py). A rule, the template's switches and a page's header are the shared lib
writtenform.py. Without the field table `missing()` is an error that stops the drawing, and the other checks still run.
This module only reads: form-design never builds.

Where a value the plan leaves out gets the package's default, the default is named with its source: the field's
metadata in the Flow Tool Kit package, or the component that draws it. Python 3 standard library only.
"""
from __future__ import annotations

import functools
import importlib
import json
import pathlib
import sys

SKILL_DIR = pathlib.Path(__file__).resolve().parents[2]
_SHARED_LIB = SKILL_DIR.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import headings  # noqa: E402  how the package draws a heading
import pagewords  # noqa: E402  the words it shows around a page's sections
import rulelogic  # noqa: E402  how a rule's conditions are joined (issue 830)
import siblings  # noqa: E402
import writtenform  # noqa: E402  rules, switches and page headers as written, one copy for the drawing and the build

ENV = "BUILD_TEMPLATE_SCRIPTS"
N = "FlowToolKit__"
# Form Template field defaults (the package's field metadata): what a new record holds when the plan writes no value
TEMPLATE_DEFAULTS = {"Review_Page_Label__c": "Review", "Review_Page_Button_Label__c": "Continue to Review", "Stage_Indicator_Type__c": "vertical",
                     "Hide_Stage_Indicator__c": False, "Allow_Save_Progress__c": False, "Enable_Review_Screen__c": False,
                     "Stages_Mode__c": False}
SELECT = "Select..."  # flowFormField.placeholder: the Select label and three dots, on a dropdown with no placeholder
PHONE_MASK = "(xxx) xxx-xxxx"  # flowFormField.phoneMask: a phone with no phoneMask__c
OTHER = "Other"  # flowFormNumberInput.presetRadioOptions: the choice that opens the box for any amount


@functools.lru_cache(maxsize=1)
def _load() -> tuple:
    """(fieldmap, why not): build-template's field table, or the reason it cannot be read."""
    try:
        folder = siblings.find(str(SKILL_DIR), "build-template", subdir="scripts", markers=["fieldmap.py"], env=ENV)
        if folder not in sys.path:
            sys.path.append(folder)
        module = importlib.import_module("fieldmap")
        for name in ("package_keys", "amount_label"):
            getattr(module, name)
        return module, None
    except Exception as why:  # noqa: BLE001 - whatever stops the read is one message, and the drawing stops on it
        return None, str(why)


def missing() -> list[str]:
    """An error when the field table cannot be read: without it the canvas would be a guess at what gets built."""
    why = _load()[1]
    return [f"the canvas is drawn from what build-template writes, and its field table could not be read: {why}"] if why else []


# ---------------------------------------------------------------- one field
def keys(field: dict) -> dict:
    """The package keys build-template writes for one plan field (unprefixed, such as placeholder__c)."""
    fieldmap = _load()[0]
    return fieldmap.package_keys(field) if fieldmap else {}


def text(written: dict, key: str) -> str | None:
    """A field's wording: the long twin when the build writes it (over 255 characters), else the short key."""
    return written.get(key.replace("__c", "Long__c")) or written.get(key) or None


def presets(written: dict) -> dict:
    """A preset-amounts field's buttons as numberPresets__c stores them: {"options": [{label, value}], "other": bool}.
    flowFormNumberInput draws exactly these, and Other only when enableCustomValues is true."""
    try:
        stored = json.loads(written.get("numberPresets__c") or "{}")
    except ValueError:
        stored = {}
    return {"options": [o for o in stored.get("options") or [] if isinstance(o, dict)], "other": stored.get("enableCustomValues") is True}


def amount_label(value, number_format: str | None) -> str:
    fieldmap = _load()[0]
    return fieldmap.amount_label(value, number_format) if fieldmap else str(value)


def choices(written: dict) -> list[dict] | None:
    """A choice field's options as built: the values in picklistOptionOverrides__c's order, with the labels in
    picklistOptionSettings__c. None when the build writes none (the field's own values show)."""
    values = written.get("picklistOptionOverrides__c")
    if not values:
        return None
    try:
        settings = json.loads(written.get("picklistOptionSettings__c") or "{}")
    except ValueError:
        settings = {}
    return [{"value": v, "label": (settings.get(v) or {}).get("label") or v} for v in str(values).split(";")]


# ---------------------------------------------------------------- one rule
def rule(condition: dict, level: str = "section") -> dict:
    """A rule as the build writes it: {"mode", "type", "logic", "conditions": [{"field", "operator", "value"}]}. A field's
    rule (level "field") goes in the component's JSON, which only ever shows the field, so its mode is showWhen."""
    given = {**condition, "label": condition.get("label") or "",
             "conditions": [{**c, "field": c.get("field") or c.get("source_id") or ""} for c in condition.get("conditions") or []]}
    logic = str(given.get("custom") or "") or None
    if rulelogic.problem(given):
        given["custom"] = None  # logic that cannot be read is shown as it was given: the check stops on it
    if level == "field":
        entry = writtenform.field_rule(given, "rule")
    else:
        entry = writtenform.record_rule(given, given.get("object") or "Form_Submission__c")
    said = rulelogic.asked(rulelogic.held(entry) or {"mode": entry.get("ruleMode"), "type": writtenform.rule_type(given), "conditions": []})  # "does not include" in the plan's words, not as the package holds it
    names = [c["field"] for c in given["conditions"]]
    return {"mode": said["mode"] or "showWhen", "type": said["type"], "logic": said.get("custom") or (logic if rulelogic.problem(given) else None),
            "conditions": [{"field": name, "operator": c["operator"], "value": c["value"]} for name, c in zip(names, said["conditions"])]}


# ---------------------------------------------------------------- the template and its pages
def template(plan: dict) -> dict:
    """The Form Template as the build writes it, by bare field name: the plan's values, the switches build-template adds
    for the keys the plan leaves out, and the package's defaults for the rest."""
    given = plan.get("template") or {}
    out = {k.removeprefix(N): v for k, v in given.items() if (k == "Name" or k.endswith("__c")) and not isinstance(v, (dict, list)) and v is not None}
    switches, _ = writtenform.template_settings(plan)
    out.update({k: v for k, v in switches.items() if k == "Send_Save_Progress_Email__c" or k not in out})
    return {**TEMPLATE_DEFAULTS, **{k: v for k, v in out.items() if v is not None}}


def page_header(page: dict) -> dict:
    """A page's own header as the build writes it (Header_Title__c, Header_Subtitle__c...); {} when it has none."""
    return writtenform.page_header(page)


def parts(section: dict) -> list[dict]:
    """A section's inner parts as the build writes them (fieldmap.section_parts): an address is a part of its own, with its
    own title."""
    fieldmap = _load()[0]
    return fieldmap.section_parts(section) if fieldmap else []


def saved_styles(plan: dict) -> dict:
    """Every style the form shows: what it is saved with, as the build merges them (build-template brandstyles.plan_tokens),
    over the org's Form Style defaults it inherits instead of saving (style.inherited, from org-catalog's look)."""
    _load()
    brandstyles = importlib.import_module("brandstyles")
    return headings.style_tokens({**brandstyles.inherited_tokens(plan), **brandstyles.plan_tokens(plan)}, (plan.get("template") or {}).get("Style_Overrides__c"))


def address_part(section: dict, field: dict) -> dict | None:
    """The part the build gives an address, whose title the form draws as a heading; None when it writes no title. The
    address itself is drawn with its label hidden either way."""
    mine = next((p for p in parts(section) if any(f is field or f == field for f in p.get("fields") or [])), {})
    return mine if mine.get("title") else None


def banner(plan: dict) -> dict:
    """The settings of the Banner the form shows: the packaged header's, with the plan's layout (build-template header.py).
    None of them is a tag color, a scrim or a logo shape, so the package's own are drawn. A plan that names its own header
    component draws the settings it gives, because that component holds them."""
    template = plan.get("template") or {}
    given = {**(template.get("banner") or {}), **(plan.get("banner") or {})}
    if plan.get("header") == "metadata" or template.get("FormQualifiedApiName_Header__c"):
        return {k: given[k] for k in ("height", "tagColor", "scrimColor", "logoShape") if given.get(k)}
    return {}


def _header():
    _load()
    return importlib.import_module("header")


def pictures(plan: dict) -> dict:
    """{"logo": state, "banner": state}: what of each the form shows (build-template header.py pictures)."""
    return _header().pictures(plan)


NOT_FOUND = "pictures_not_found"


def look_for_pictures(plan: dict, entry: dict) -> list[str]:
    """{role: name} on the plan for each picture it names that nobody found in this org. A name in the plan is a wish until the brand kit's
    record of this org has it (flow-tool-kit.json) or a build found it: a canvas said nothing of a logo and a banner the org did not have
    (issue 712). A link and the package's own pictures are there. Returns what changed."""
    images = (((entry or {}).get("brand_kit") or {}).get("images") or {}) if isinstance((entry or {}).get("brand_kit"), dict) else {}
    known = {str(name) for names in images.values() if isinstance(names, dict) for name in names.values()}
    there = isinstance(plan.get("build"), dict) and bool(plan["build"].get("template_id"))
    named = {} if there or missing() else {role: name for role, name in _header().planned_images(plan).items() if role in ("logo", "banner")}
    lacks = {role: name for role, name in named.items() if not _header().is_link(name) and "FlowToolKit__" not in name and "/" not in name and name not in known}
    if (plan.get(NOT_FOUND) or {}) == lacks:
        return []
    plan.pop(NOT_FOUND, None)
    if lacks:
        plan[NOT_FOUND] = lacks
    return [f"{NOT_FOUND}: {', '.join(lacks.values()) or 'none'}"]


def kit_on(plan: dict) -> bool:
    """The plan wears a brand kit: its pictures are the kit's, or none."""
    return bool((plan.get("style") or {}).get("brand_kit") or plan.get("images_from_kit"))


def banner_drawn(plan: dict, state: str | None = None) -> str:
    """The photo the canvas draws in the banner: "own" (the plan's or its kit's), "package" (Flow Tool Kit's own photo, as the form shows
    it) or "" for none. A kit's picture is drawn before it is in the org, as its logo is, and with a kit on the package's photo never stands
    in for one: a live canvas of a kit with a banner showed a forest (issue 754)."""
    state = state or ("shown" if missing() else pictures(plan)["banner"])
    if kit_on(plan):
        return "own" if state in ("shown", "not built") else ""
    return {"shown": "own", "none": "package", "not built": "package"}.get(state, "")


KIT_BANNER = ("Your brand kit's banner picture is drawn on the canvas. The built form shows Flow Tool Kit's own photo in its place until the picture is loaded into "
              "your Salesforce org; the steps to load it come with the build.")
NO_KIT_BANNER = ("Your brand kit has no banner picture, so the banner is drawn with no photo. The built form shows Flow Tool Kit's own photo there until "
                 "a picture of yours is loaded into your Salesforce org.")
# A picture the canvas could not take in: the note never says it is drawn
NOT_COPIED = {"logo": "Your logo could not be brought onto this canvas, so its place is marked in the banner. It is not on the form until it is loaded into your "
                      "Salesforce org; the steps to load it come with the build.",
              "banner": "Your brand kit's banner picture could not be brought onto this canvas, so the banner is drawn with no photo. The built form shows Flow Tool "
                        "Kit's own photo there until the picture is loaded into your Salesforce org; the steps to load it come with the build."}


def picture_notes(plan: dict, images: dict | None = None) -> list[str]:
    """What has to be said beside a picture the canvas cannot draw as the form shows it. images: the pictures this canvas has, by role, when
    that is known, so no line says a picture is drawn that is not."""
    lacks, notes = plan.get(NOT_FOUND) or {}, []
    for role, state in pictures(plan).items():
        note = _header().picture_note(role, state, lacks.get(role))
        if state == "not built" and (role == "logo" or kit_on(plan)):
            note = NOT_COPIED[role] if images is not None and not images.get(role) else KIT_BANNER if role == "banner" else note
        elif role == "banner" and state == "none" and kit_on(plan):
            note = NO_KIT_BANNER
        notes += [note] if note else []
    return notes


def pictures_short(plan: dict, notes: list) -> str:
    """The same in the reply's few words."""
    if notes == [NO_KIT_BANNER]:
        return "Your brand kit has no banner picture, so the form shows a photo of a forest at the top."
    waits = [_header().WORD[role] for role, state in pictures(plan).items() if state != "none"]
    return f"Your {' and '.join(waits) or 'picture'} {'goes' if len(waits) < 2 else 'go'} on the form in a step of {'its' if len(waits) < 2 else 'their'} own, after the build."


def part_label(field: dict) -> str | None:
    """An address part's label as the form shows it (flowFormFieldAddress.js 235 to 340): the label the build writes, as plain
    text. With none the form shows the field's own Salesforce label, which a plan does not hold."""
    return pagewords.plain(text(keys(field), "customLabel__c")) or None


def label_weight(tokens: dict):
    """The weight every question's label is saved with, as the kit takes it."""
    value = str(tokens.get(headings.LABEL) or headings.LABEL_WEIGHT)
    return int(value) if value.isdigit() else value


def indicator(written: dict, page_count: int) -> str | None:
    """The progress indicator the form shows, or None. formTemplate (showVerticalIndicators, showHeaderIndicators,
    showFooterIndicators): none when Hide_Stage_Indicator__c is on; vertical on any number of pages; base, path and the
    two footer styles only with three or more, the review screen counted."""
    if written.get("Hide_Stage_Indicator__c"):
        return None
    kind = written.get("Stage_Indicator_Type__c")
    total = page_count + (1 if written.get("Enable_Review_Screen__c") else 0)
    if kind == "vertical":
        return kind
    return kind if kind in ("base", "path", "footer base", "footer path") and total >= 3 else None


def step_labels(written: dict, labels: list) -> list:
    """The steps the indicator names: every page's label, and the review screen's when the form has one. In stages mode the vertical list names the
    pages alone: formTemplate's stageIndicatorSteps leaves the review screen out there, and the other kinds list every page it has, that one too."""
    pages_alone = not written.get("Enable_Review_Screen__c") or written.get("Stages_Mode__c") and written.get("Stage_Indicator_Type__c") == "vertical"
    return labels if pages_alone else [*labels, written["Review_Page_Label__c"]]
