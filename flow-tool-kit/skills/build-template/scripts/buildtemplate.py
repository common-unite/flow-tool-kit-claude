#!/usr/bin/env python3
"""Build a draft Form Template as records from form-design's plan.json.

    python3 buildtemplate.py <plan.json> [--org <org-alias>] [--config flow-tool-kit.json] [--dry-run] [--out <file>]
                             [--missing-fields <Field__c,...>] [--asked <id> --words "<the person's answer>"]

Records only: the template, its pages and sections (each section's form as component JSON or a reference to a
component), and the record components the plan owns. No metadata is deployed, so a rebuild takes seconds.

The plan's intake.build_mode picks the build mode: "metadata" (the default, and every plan written before modes) builds
each component in the shape the plan names and hands metadata components to build-form-component; "records" builds
records and JSON only, so the whole build can run from claude.ai chat with a Salesforce connector: a component the plan
marks metadata becomes a record component (recorded as components[].built_shape for convert-to-metadata), and what
needs a deploy (Flow Sections, custom LWCs, the PDF running user) is listed as a follow-up for Claude Code. New fields
the org lacks stop the build before any write: Claude Code asks once and creates them; chat asks where each answer goes.

Rerunnable. The first run writes build.template_id, build.key, build.prefix and build.form_ids back into plan.json.
Later runs update the template and its pages in place (pages are matched by ExternalId__c within this template),
delete pages the plan dropped, and delete and recreate every section, because the package overwrites a section's
ExternalId__c with its own Id on every save. A run that fails after it created a new template deletes that template,
so no half-built template is left behind. The package gives each new template a Pre-fill Template (a Form Submission):
the report and build.prefill_template_id name it, and it is deleted with a template the build created and removes.

Without --asked it builds nothing: it prints the question to ask, on its first line that nothing was built, and exits 4.
On a plain yes, the same command with the --asked it printed builds; --words reads the answer as chat's yes is read (chatbuild.why_not). Exit codes: 0 built (or a dry run), 1 built and the
rendered check failed, or stopped with an error, 2 wrong arguments, 4 asked: nothing was built, nothing failed.

--dry-run needs no org: it prints every record and component the build would write (and --out saves them).
--dry-run --chat is how claude.ai chat builds through a Salesforce connector (references/chat-build.md): it prints the reads
to run, then, with their rows saved (--org-rows), the ordered list of single requests, each with its method, path, body and
the Ids it waits for, and the one question to ask first. chatbuild.py gives them out one at a time. A chat build creates and
updates the template, its pages and sections, and nothing else: it deletes nothing and creates no component. Standard
library only.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import apiname  # noqa: E402  the names Salesforce takes (issue 712)
import yesgives
import approvedlist  # noqa: E402  the yes to the first canvas (issue 721)
import availability  # noqa: E402  the window and format checks (issue 544), one copy shared with form-design
import brandlook  # noqa: E402
import brandstyles  # noqa: E402
import asbuilt  # noqa: E402  an update reads the org once and writes only what changes (issue 723)
from setupsteps import check_theme, setup_steps  # noqa: E402  what the org needs beside the records
import changeanswers  # noqa: E402  the answers of one change's reads, each taken once (issue 740)
import handanswers  # noqa: E402
import chatbuild  # noqa: E402  the requests claude.ai chat sends, one at a time
import rowspec  # noqa: E402  everything the repeating rows' check read
import checked  # noqa: E402  the record a specialist skill's check leaves in plan.json
import conversionwords  # noqa: E402  what submissions create, said as the canvas said it
import fieldmap  # noqa: E402
import formchange  # noqa: E402  what an update changes, from the org as it is (issue 694)
import formchoices  # noqa: E402  every form, section and header JSON, made by the Python Form Builder from choices
import formlabels  # noqa: E402
import formnames  # noqa: E402
import chatcreates  # noqa: E402  what a chat can add to a list, and which choices the plan changed (issue 705)
import builtrecord  # noqa: E402  the plan's own record of what was built (issue 726)
import stopfirst  # noqa: E402  why it stopped, in the first line
import buildlist  # noqa: E402  the list a yes covers, and the org it was for
import canvasdrift  # noqa: E402  what the plan changes from the approved canvas, named in the build question
import header  # noqa: E402
import headings  # noqa: E402  how the package draws a heading, and whether it can be read: one copy shared with form-design
from libraryreuse import (NOT_CHECKED_LINE, NOT_CHECKED_SOME, SAY_NEW, default_lines, library_asks, library_lines, newest_library, offered, offered_before, reuse_checked, reuse_stop,
                          reused_by_default, reuse_words, take_library_answers, unanswered, with_defaults)  # noqa: E402,F401
import fromlibrary  # noqa: E402  the org's component library, which a new form is built from (issue 753)
import orgfacts  # noqa: E402  what was read before the canvas was drawn (issue 734)
import newfields  # noqa: E402
import placeholders  # noqa: E402  the words still in brackets, named before the yes and after the build (issue 740)
import partwords  # noqa: E402  what the form does while a flow or a component is not there (issue 712)
import cardstop  # noqa: E402  no form asks for a card's details, whatever the plan says (issue 743)
import paymentstep  # noqa: E402  the payment step, one rule shared with form-design's canvas and drop check (issue 626)
import picklists  # noqa: E402
import picklistvalues  # noqa: E402  the PicklistValueInfo query and its URL budget, one copy shared with ftk-design-system
import recordcomponents  # noqa: E402
import rendered  # noqa: E402
import reuseyes  # noqa: E402  a yes that names a component settles it by itself (issue 705)
import reusedcomponent  # noqa: E402  a reused component as the form really shows it (issue 674)
import respondenttexts  # noqa: E402
import reviewpage  # noqa: E402
import wholebuild  # noqa: E402  one question for the whole chat build
import writtenform  # noqa: E402  rules, switches and page headers as written, one copy shared with form-design
import copyrules  # noqa: E402  the words a page and a section need, one copy shared with form-design
import guestread  # noqa: E402  which questions a site's guest user cannot read, and what opens them
import sforg  # noqa: E402
import shortform  # noqa: E402  a section's form as Form Builder itself saves it: what chat has to write (issue 671)
from sforg import BuildError, OneRead, Org, OrgTimeout, quoted, step  # noqa: E402

N = "FlowToolKit__"
STAR = "*__"
CHECK_IT = rendered.CHECK_IT  # said until the rendered check, at the end of a real build, has read what draws
PACKAGE_OBJECTS = {"Form_Submission__c", "Form_Template__c", "Form_Template_Page__c", "Form_Template_Page_Section__c", "Form_Component__c"}
FREE_OBJECTS = {"Form_Submission__c", "Account", "Contact", "Lead", "Case", "Campaign", "CampaignMember"}
DECISIONS = ("reuse", "extend", "update", "shared-new", "form-only", "flow-section", "custom-lwc", "shared-record")
REFERENCED = ("reuse", "update")  # components the build only points at; it cannot put a field rule inside them
# The component shapes standard: how a component's questions are stored. The person chooses it for a form-only, shared-new
# or extend component (form-design records shape and shape_asked); reuse and update keep the existing component's shape.
# A plan written before shapes has none, and is built as plans always were (LEGACY_SHAPE)
SHAPES = ("metadata", "record", "json")
CHOSEN_SHAPE = ("form-only", "shared-new", "extend")
LEGACY_SHAPE = {"form-only": "json", "shared-new": "record", "extend": "record", "shared-record": "record"}
OWNED = ("form-only", "shared-new", "extend", "shared-record")  # components this plan builds, in the shape it names


def shape_of(c: dict) -> str | None:
    """The shape the build makes a component in: the plan's shape, else what plans before shapes were built as."""
    return c.get("shape") or LEGACY_SHAPE.get(c.get("decision"))


def check_shape(c: dict, where: str) -> tuple[list[str], list[str]]:
    """(problems, warnings) for a component's shape: one of the three, asked and answered, JSON only on one section."""
    problems, warnings = [], []
    decision, shape = c.get("decision"), c.get("shape")
    if shape is None:
        if decision in CHOSEN_SHAPE:
            warnings.append(f"{where}: the plan records no shape, so it is built as {LEGACY_SHAPE[decision]}, as plans before shapes "
                            "were. Recommend metadata, record or JSON in form-design, ask, and record shape and shape_asked")
        return problems, warnings
    if shape not in SHAPES:
        return [f"{where}: shape {shape!r} is not one of {', '.join(SHAPES)}"], warnings
    if decision in ("flow-section", "custom-lwc"):
        problems.append(f"{where}: a {decision} section has no shape; remove shape")
    elif shape == "json" and decision != "form-only":
        problems.append(f"{where}: JSON is fixed to one section, so only a form-only component can be JSON; a {decision} component "
                        "is a metadata or record component")
    elif decision == "shared-record" and shape != "record":
        problems.append(f"{where}: a promoted section (consolidate-sections) is a record component; shape must be record")
    if decision in CHOSEN_SHAPE and str((c.get("shape_asked") or {}).get("answer") or "").strip().lower() != shape:
        problems.append(f"{where}: shape {shape!r} has no matching answer in shape_asked; the shape is recommended and asked, "
                        "never decided silently")
    return problems, warnings


def owned_name(c: dict, family: str, form_ids: dict) -> str:
    """The name a component this plan builds goes by: an extend copy's new_name, a shared one's name, else the generated
    name a section's own form would have had (kept in build.form_ids, so a rebuild keeps it). A metadata component
    Builder Request deployed is bound by the name the org gave it (deployed_name, issue 586): a new form never keeps the
    name it was sent under."""
    if c.get("deployed_name"):
        return c["deployed_name"]
    if c.get("decision") == "extend":
        return c.get("built_name") or c.get("new_name") or formnames.form_name(family, c.get("key") or c["name"], form_ids)
    return c.get("name") or formnames.form_name(family, c.get("key"), form_ids)


# Build modes (intake.build_mode, picked by ftk-start and form-design without asking and stated in one plan line).
# metadata: each component in the shape the plan names. records: records and JSON only, never
# a metadata deploy, so the whole build can run from chat; a component this plan builds as metadata is built as a
# record component instead. A plan without the key (every plan before modes) builds as metadata, exactly as before.
BUILD_MODES = ("metadata", "records")


def build_mode(plan: dict) -> str:
    return str((plan.get("intake") or {}).get("build_mode") or "metadata").strip().lower()


def built_shape(c: dict, mode: str = "metadata") -> str | None:
    """The shape this build makes a component in: the plan's (shape_of), except that records mode builds a component
    this plan owns as a record component where the plan says metadata. Reused and updated components are never built
    here, only referenced, so their shape never changes."""
    shape = shape_of(c)
    if mode == "records" and shape == "metadata" and c.get("decision") in OWNED:
        return "record"
    return shape


def placed_name(c: dict, family: str, form_ids: dict, mode: str = "metadata") -> str:
    """The component name a page section points at: a one-off component's generated name, an extend copy's new name,
    else the component's own name (a reused one by the name the org knows it by)."""
    decision = c.get("decision")
    if decision == "form-only" or (decision == "extend" and built_shape(c, mode) == "metadata"):
        return owned_name(c, family, form_ids)
    return c.get("deployed_name") or c.get("built_name") or c["name"]


def reused_words(plan: dict, components: dict) -> list[str]:
    """Each component the build only points at, in words the person knows (issue 439): the title its section shows and how many
    questions it holds ("your Emergency Contact component, 4 questions"). A record component's stored name is machine-made, so it
    is said only when the plan gives nothing else, and then as what it is."""
    words: dict = {}
    for c in sorted((c for c in components.values() if c.get("decision") in REFERENCED and c.get("name")), key=lambda c: c["name"]):
        sections = [s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == c.get("key")]
        title = next((str(t).strip() for s in sections for t in (s.get("Title__c"), s.get("Header_Title__c"))
                      if str(t or "").strip() and not API_NAME_LIKE.match(str(t).strip())), None)
        asks = len(next((s["fields"] for s in sections if s.get("fields")), [])) + len(c.get("adds") or [])
        held = f"{asks} question{'s' if asks != 1 else ''}" if asks else ""
        title = re.sub(r"^your\s+", "", title, flags=re.I) if title else title  # "your Your organization component" reads as a slip
        whose = "the" if (c.get("catalog_match") or {}).get("packaged") else "your"
        words.setdefault(c["name"], f"{whose} {title} component" + (f", {held}" if held else "") if title
                         else f"a component with {held}" if held else f"the component stored as {c['name']}")
    return list(words.values())


def open_it(org, template_object: str, template_id: str | None, name: str | None) -> str:
    """The line that opens the form this build made (issue 436): its Lightning address when the org gave its own (sf org display), under
    the object name this build read and wrote the template through in this org, then the place in words."""
    base = getattr(org, "instance_url", None)
    return chatbuild.open_line(name, link=f"{base}/lightning/r/{template_object}/{template_id}/view" if base and template_id else None)


def bare_field(name: str | None) -> str:
    return str(name or "").replace(STAR, N).removeprefix(N)


# The answers that mean "update the shared component in place", as build-form-component's composition.py reads them
UPDATE_ANSWERS = {"update", "update the shared component", "update shared"}


def check_update(c: dict, where: str) -> list[str]:
    """update changes a shared component in place, and every template and component that uses it. It is never the
    default: it needs its own question, answered update, naming everything it reaches (build-form-component's keys:
    asked, usage.status, usage.consumers, shared_change_reason, changes), and a packaged component can never be updated.
    build-template only points the section at the component; build-form-component makes the change."""
    problems = []
    name = c.get("name") or c.get("component_id") or ""
    match = c.get("catalog_match") or {}
    if c.get("packaged") or match.get("packaged") or match.get("editable") is False or name.startswith(N):
        problems.append(f"{where}: {name} is a Flow Tool Kit component, which can never be updated; answer extend for a new version")
    asked = c.get("asked") or {}
    question = str(asked.get("question") or "")
    if str(asked.get("answer") or "").strip().lower() not in UPDATE_ANSWERS:
        problems.append(f"{where}: updating the shared component in place needs its own question, answered update; it is never the default")
    usage = c.get("usage") or {}
    consumers = [str(x) for x in usage.get("consumers") or []]
    if usage.get("status") != "complete" or not consumers:
        problems.append(f"{where}: the update's reach is not recorded: usage.status complete and usage.consumers, every template and component it changes")
    unnamed = [x for x in consumers if x not in question]
    if unnamed:
        problems.append(f"{where}: the update question must name every template and component it reaches; it does not name {', '.join(unnamed)}")
    if not c.get("shared_change_reason") or not c.get("changes"):
        problems.append(f"{where}: an update needs shared_change_reason and changes (what changes for everyone who uses it)")
    return problems
OPERATORS = {"TRUE", "FALSE", "==", "!=", "CONTAINS", "INCLUDES", "EXCLUDES", "BLANK", "NOTBLANK", "<", ">", "<=", ">="}
NO_VALUE = {"TRUE", "FALSE", "BLANK", "NOTBLANK"}
LABEL_LIMIT = 40  # the Label length Form Builder stores
API_NAME_LIKE = re.compile(r"^[A-Za-z0-9]+(_[A-Za-z0-9]+)+$")
DESIGN_ONLY_KEYS = {"Likert_Mode__c"}  # plan keys that shape the inner form, not page-section fields
URL_PARAMETERS = {f"pv{i}" for i in range(1, 10)} | {"utm_source", "utm_content", "utm_medium", "utm_term", "utm_campaign", "payment_intent", "eventType"}
FLOW_API_NAME = re.compile(r"^([A-Za-z][A-Za-z0-9]*__)?[A-Za-z][A-Za-z0-9_]*$")
SECTION = N + "Form_Template_Page_Section__c"
NOT_BUILT_CONTROLS = {"Repeater": "a repeating field: load `flow-tool-kit:repeating-data` with the Skill tool (in chat, read its SKILL.md), "
                                   "which writes the Repeater or Table spec, then put the section keys build-repeater or build-table writes on its section"}


# ---------------------------------------------------------------- names
def star(name: str) -> str:
    return STAR + name[len(N):] if name.startswith(N) else name


def ns_object(name: str) -> str:
    """Package objects carry the namespace; the org's own and standard objects keep their names."""
    name = name.replace(STAR, N)
    return N + name if name in PACKAGE_OBJECTS else name


class Names:
    """Resolves the API names the plan writes against the org. Without an org (a dry run), package record keys get the
    namespace and field names are used exactly as the plan writes them: packaged fields as FlowToolKit__X__c, the org's
    own as X__c (references/plan-keys.md)."""

    def __init__(self, org=None):
        self.org = org
        self.unknown: list[str] = []
        self.missing_optional: list[str] = []
        self.namespace: str | None = None  # chat: the org's own namespace, read before anything is written

    def object_fields(self, obj: str) -> set[str]:
        return self.org.fields(obj) if self.org else set()

    def record_key(self, obj: str, key: str, optional: bool = False) -> str | None:
        """A Form Template, page or section field from the plan: package field, or the org's own field on that object.
        optional: a value the build adds itself, left out (not an error) when this org's Flow Tool Kit has no such field."""
        if not key.endswith("__c") or key.startswith(N):
            return key
        if self.org is None:
            return N + key
        fields = self.object_fields(obj)
        if N + key in fields:
            return N + key
        if key in fields:
            return key
        if self.namespace and f"{self.namespace}__{key}" in fields:
            return f"{self.namespace}__{key}"
        if optional:
            self.missing_optional.append(key)
        else:
            self.unknown.append(f"{obj}.{key}")
        return None

    def field(self, obj: str, name: str) -> str:
        """A field a form or rule uses, as the org spells it (a plan written with bare package names still resolves)."""
        name = name.replace(STAR, N)
        if self.org is None or name.startswith(N) or not name.endswith("__c"):
            return name
        fields = self.object_fields(obj)
        if self.namespace and name not in fields and f"{self.namespace}__{name}" in fields:
            return f"{self.namespace}__{name}"
        return name if name in fields or N + name not in fields else N + name

    def exists(self, obj: str, name: str) -> bool:
        return self.org is None or self.field(obj, name) in self.object_fields(obj)


def record_fields(entry: dict, obj: str, names: Names) -> dict:
    out = {}
    for key, value in entry.items():
        if key in DESIGN_ONLY_KEYS or isinstance(value, (dict, list)) or value is None:
            continue
        if key == "Name" or key.endswith("__c"):
            resolved = names.record_key(obj, key)
            if resolved:
                out[resolved] = value
    return out


def plain(markup: str | None) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", markup or "")).strip()


# ---------------------------------------------------------------- checks
def check_label(label: str | None, where: str) -> list[str]:
    """Rules and sections show their Label in Form Builder, so it names their purpose, never an API name."""
    if not label or not label.strip():
        return [f"{where} needs a label that says its purpose, for example \"Over 18\" or \"Is a major donor\""]
    if len(label) > LABEL_LIMIT:
        return [f"{where} label {label!r} is over {LABEL_LIMIT} characters"]
    if API_NAME_LIKE.match(label) or label.endswith("__c"):
        return [f"{where} label {label!r} looks like an API name; write its purpose in plain words"]
    return []


def check_rule(condition: dict, where: str) -> list[str]:
    """Every planned rule must be buildable exactly; a rule that is not is a build error, never a warning."""
    if condition.get("show_when") and not condition.get("conditions"):
        return [f"{where}: the rule is only text ({condition['show_when']!r}); form-design must write field, operator and value"]
    problems = []
    if not condition.get("conditions"):
        problems.append(f"{where}: the rule has no conditions")
    for c in condition.get("conditions") or []:
        op = c.get("operator", "==")
        if not c.get("field"):
            problems.append(f"{where}: a condition has no field")
        if op not in OPERATORS:
            problems.append(f"{where}: operator {op!r} is not one the package evaluates")
        if op not in NO_VALUE and c.get("value") in (None, ""):
            problems.append(f"{where}: the condition on {c.get('field')} has no value")
        if re.search(r" (?:\||&) \S+ !?= ", str(c.get("value") or "")):
            problems.append(f"{where}: the value {c.get('value')!r} holds a second question; split the rule into one condition per question")
    if (condition.get("type") or "AND").upper() not in ("AND", "OR", "CUSTOM"):
        problems.append(f"{where}: type must be AND, OR or CUSTOM")
    if (condition.get("type") or "").upper() == "CUSTOM" and not condition.get("custom"):
        problems.append(f"{where}: a CUSTOM rule needs its logic in custom, for example \"(1 OR 2) AND 3\"")
    return problems + check_label(condition.get("label"), f"{where}: rule")


def required_when_problems(field: dict, where: str) -> list[str]:
    """A required-when question (issue 549) as the package can hold it: one rule per question, so never beside a show
    rule, and not required on every submission (the rule makes it required)."""
    problems = []
    if field.get("condition"):
        problems.append(f"{where}: a question holds one rule (show, hide, require or disable); it has a show rule and a "
                        "required-when rule, so form-design leaves the required-when for the person to decide")
    if field.get("required"):
        problems.append(f"{where}: required is true with required_when; set required to false, the rule makes it required")
    return problems


def check_copy(plan: dict) -> list[str]:
    """The words each page and section needs, by the rule the design was drawn with (shared/lib/copyrules.py, issue 726)."""
    return copyrules.problems(plan)


def check_components(plan: dict, edition: str, components: dict) -> tuple[list[str], list[str]]:
    """(problems that stop the build, warnings) for the components the sections name."""
    problems, warnings = [], []
    used = {s.get("component") for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component")}
    for key in sorted(used - set(components)):
        problems.append(f"a section names component {key!r}, which is not in components[]")
    for key, c in components.items():
        decision = c.get("decision")
        obj = (c.get("object") or "Form_Submission__c").replace(N, "")
        where = f"component {key}"
        if decision not in DECISIONS:
            problems.append(f"{where}: decision {decision!r} is not one of {', '.join(DECISIONS)}")
            continue
        if c.get("catalog_match") and not (c.get("asked") or {}).get("answer"):
            problems.append(f"{where}: the org has a matching component ({(c['catalog_match'] or {}).get('name')}) and the reuse question has no answer in asked")
        if decision == "update" and not c.get("name") and c.get("component_id"):
            c["name"] = c["component_id"]  # build-form-component's key for the same thing
        if decision == "update":
            problems += check_update(c, where)
        shape_problems, shape_warnings = check_shape(c, where)
        problems += shape_problems
        warnings += shape_warnings
        if decision in ("reuse", "extend", "update", "shared-new", "shared-record") and not c.get("name"):
            problems.append(f"{where}: a {decision} component needs the component's name")
        if decision == "extend" and not c.get("add_fields"):
            problems.append(f"{where}: extend needs add_fields, the fields the new version adds")
        if decision == "extend" and c.get("new_name") and str(c["new_name"]).replace(N, "") == str(c.get("name") or "").replace(N, ""):
            problems.append(f"{where}: extend builds a new version under its own new_name, never the original's name; changing the original is update")
        if decision in ("flow-section", "custom-lwc") and key in used:
            section = next(s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == key)
            need = "FlowApiName__c" if decision == "flow-section" else "lwcComponentName__c"
            kind = "Flow" if decision == "flow-section" else "Lightning Web Component"
            if not section.get(need) or section.get("Component_Type__c") != kind:
                problems.append(f"{where}: its section needs Component_Type__c {kind!r} and {need}")
        on_other = obj != "Form_Submission__c" and decision in ("form-only", "extend", "shared-new", "shared-record")
        # Both editions: Form Submission and the free edition's objects are all on free, so the map works there too
        # (Campaign Members take no map yet)
        mapped_here = edition == "paid" or (edition == "free" and obj in FREE_OBJECTS and obj != "CampaignMember")
        if mapped_here and on_other and not (c.get("form_template_mapping") or {}).get("fields") and decision != "extend":
            template_id = (plan.get("build") or {}).get("template_id")
            if edition == "free" and template_id:  # a free form built before 2.2.4: its conversion flow maps it, so it still rebuilds
                warnings.append(f"{where}: this form is built (build.template_id {template_id}): its form on {obj} has no "
                                "form_template_mapping and keeps working, because its conversion flow already reads its answers. To move "
                                f"it to a mapped form when the person wants to: map each {obj} field to the packaged Form Submission field "
                                "it stands for in form_template_mapping, and rebuild; its answers then reach the same records")
            else:
                problems.append(f"{where}: a form on {obj} needs form_template_mapping (each field's Form Submission field), "
                                "or nothing it collects reaches the submission")
        if edition == "free" and obj not in FREE_OBJECTS:
            warnings.append(f"{where}: the free edition shows forms only on {', '.join(sorted(FREE_OBJECTS))}; {obj} needs the paid edition")
    return problems, warnings


check_page_header = writtenform.page_header  # one copy, read by form-design's drawing too


# ---------------------------------------------------------------- the form-type switches
template_settings = writtenform.template_settings  # one copy, read by form-design's drawing too


# ---------------------------------------------------------------- component JSON
def global_value_lines(plan: dict) -> list[str]:
    """One line per choice that belongs in a global value set. It never holds up the build: the form lists it, and shows it once it is added."""
    lines = []
    for g in newfields.global_values(plan):
        start = f"{g['label']}: {g['value']} is not in the global value set {g['set']}, so the form does not show it."
        lines.append(start + {"no": " The person said no to adding it. Follow-up: change the question's choices, or leave it out of the form.",
                              "yes": " The person said yes: add it now (globalsets.py prepare, compare, then the deploy of that one file)."}.get(
            g["answer"], " Ask for it on its own in Claude Code: globalsets.py offer, one question per value, naming every field that uses the set."))
    return lines


def new_field_rows(plan: dict, missing) -> list[dict]:
    try:
        return newfields.summary(plan, missing)
    except ValueError as error:
        raise BuildError(str(error)) from None


class NewFieldsNeeded(BuildError):
    """Records mode in Claude Code: the plan's new fields are not in the org, so the draft would be missing their questions.
    Drafts are complete: the build writes nothing and hands back the one ask (every field with its label, API name, type
    and object) and every question that waits on it. On the yes the fields are created and the build runs again; without
    it, the person may choose a draft with those questions missing (leave_out_new_fields)."""

    def __init__(self, plan: dict, missing: set, no_access: set = frozenset()):
        self.fields = new_field_rows(plan, missing)
        self.questions = [q for row in self.fields for q in row["questions"]]
        self.ask = newfields.ask(plan, self.fields)
        hidden = no_access_text(plan, no_access) + "\n" if no_access else ""
        super().__init__(
            f"{hidden}Nothing was written: {len(self.questions)} question{'s' if len(self.questions) != 1 else ''} would be missing from the draft, "
            f"because {len(self.fields)} new field{'s are' if len(self.fields) != 1 else ' is'} not in the org yet. Drafts are complete, so ask once, "
            "in its own message, and end the turn there:\n" + self.ask + "\n"
            "On the yes: python3 scripts/newfields.py <plan.json> --out <project-dir>, deploy what it writes, assign the permission set, then "
            "build again; every question and every rule is then in the draft.\n"
            "Without the yes nothing is created. These questions would be missing: " + "; ".join(self.questions) + ". Build a draft "
            "without them only if the person chooses that (--leave-out-new-fields), and report it as not complete.")


def no_access_text(plan: dict, names: set) -> str:
    """New fields that are in the org but that this user cannot see: a new field has no field access for anyone until a
    permission set grants it, so describe leaves it out, and the fix is the permission set, never creating it again."""
    one, name = len(names) == 1, newfields.permission_set_name(plan)
    return (f"{'This field is' if one else 'These fields are'} in the org, but this user has no access to {'it' if one else 'them'}: "
            f"{', '.join(sorted(names))}. Assign the permission set newfields.py wrote, {name}, then build again: "
            f"sf org assign permset --name {name} --target-org <org-alias>. Nothing needs to be created, and nothing needs asking again when "
            "the person's yes was to newfields.py's list, which names the permission set and this user.")


def in_org(org, names: list[str]) -> set[str]:
    """Which of these fields ("Object__c.Field__c") the org has, whatever this user may see: the Tooling API's
    FieldDefinition is not filtered by field access, as describe and the data API's FieldDefinition are."""
    by_object: dict = {}
    for name in names:
        obj, field = name.split(".", 1)
        by_object.setdefault(obj, []).append(field)
    found = set()
    for obj, wanted in by_object.items():
        spellings = sorted({s for f in wanted for s in (f, bare_field(f), N + bare_field(f))})
        try:
            rows = org.tooling_query(f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' "
                                     f"AND QualifiedApiName IN ({quoted(spellings)})")
        except Exception:  # noqa: BLE001 - a user without the Tooling API: the fields are then reported as not in the org
            rows = []
        have = {bare_field(r.get("QualifiedApiName")) for r in rows}
        found |= {f"{obj}.{f}" for f in wanted if bare_field(f) in have}
    return found


class NewFieldsNeedAHome(NewFieldsNeeded):
    """claude.ai chat: the plan's new fields are not in the org. Every field has a home before chat creates the Form Template,
    so nothing is written and no short draft is offered: the stop names every field and question, and newfields.py --home asks
    the one question about where the answers go (chat creates them, the generic fields, by hand, Claude Code)."""

    def __init__(self, plan: dict, missing: set):
        self.fields = new_field_rows(plan, missing)
        self.questions = [q for row in self.fields for q in row["questions"]]
        self.ask = None  # newfields.py --home words it, once it has read which generic fields are free
        self.command = "python3 scripts/newfields.py <plan.json> --home --only " + ",".join(newfields.called(plan, f"{r['object']}.{r['api_name']}") for r in self.fields)
        many = len(self.fields) != 1
        BuildError.__init__(
            self, f"Nothing was written: {len(self.fields)} field{'s this form needs are' if many else ' this form needs is'} not in the org yet, "
                  "and every field needs a home before the form is created:\n"
                  + "\n".join(f"- {r['label']}: {r['api_name']}, {r['type']}, on {r['object']}" + newfields.short_said(r) for r in self.fields)
                  + "\nThe questions that wait on them: " + "; ".join(self.questions) + ".\nSend no request from any earlier dry run. Ask where the "
                  f"answers go, in its own message, and end the turn: {self.command}")

    def report(self) -> dict:
        """What --out holds after the stop, in place of an earlier dry run's requests, so none of them can be sent."""
        return {"stopped": "every field needs a home first", "nothing_written": True, "complete": False, "fields": self.fields,
                "missing_questions": self.questions, "next": self.command}


class Build:
    """One build: the plan, the names it resolves, and what it learns from the org."""

    def __init__(self, plan: dict, names: Names, edition: str = "paid", mode: str = "metadata"):
        self.plan = plan
        self.names = names
        self.edition = edition
        self.mode = mode
        self.pending: set[str] = set()   # records mode: proposed new fields the org lacks, left out until deployed
        self.left_out: list[str] = []
        self.missing_questions: list[dict] = []  # the questions a draft without its new fields is missing, each named
        self.parked: list[dict] = []     # records mode: page, section and field rules that read a left-out field
        build = plan.setdefault("build", {})
        self.form_ids = build.setdefault("form_ids", {})
        self.family = build.get("prefix") or ""
        intake = plan.get("intake") or {}
        self.form = form_name(plan)
        self.workstream = intake.get("workstream") or ""
        self.folder = build.get("folder") or self.workstream or self.form
        self.kinds: dict = {}        # {component name: ("record" | "metadata", Id)}
        self.designs: dict = {}      # {component name: stored JSON root} for extend
        self.not_built: list[str] = []
        self.untagged: set[str] = set()  # records mode: Section Tags the org's picklist lacks, left off until added
        self.labels_pending: dict = {}   # records mode: Form Labels (and translations) the org lacks, {label: [languages]}
        self.prefill_state: str | None = None  # the prefill flow in the org: active, inactive, missing or unknown
        self.picklist_gaps: list[dict] = []  # planned options the field lacks for the form's record type
        self.banner_there = False  # chat: whether the org has its own header component of the banner's shape
        self.picklists_read = False  # chat: every planned choice was read from the org's lists (issue 631), so nothing is "to check"
        self.picklist_values: dict = {}  # chat: {(object, field): the field's own values}, as that read gave them
        self.picklists_unread: list[str] = []  # chat: choice fields whose list came back with no values, named as not checked
        self.picklists_field_wide: list[str] = []  # chat: the choice fields checked against the field's whole list, never its record type's
        self.payment_waits: dict | None = None  # the flow or component that gives the payment's amount, while the org does not have it turned on
        self.parts_missing: dict = {}  # chat: {section place (p1.s2): name} for a custom LWC (issue 630) or Flow Section (issue 656) the org does not have
        self.parts_left_out: set = set()  # chat: the places of those sections with no question the org has fields for, left out of the build
        self.long_text = True        # the org has the long twins of label, help text and placeholder (fieldmap.LONG_TEXT)
        self.cut_text: list[str] = []  # wording an org without them cut at 255 characters
        self.map_left_out: list[str] = []  # Submission Field Map entries whose question the section no longer has
        self.resuming = False        # chat: a build another chat started, gone on with from the plan and the org
        self.chat = False            # claude.ai chat: a component this plan builds goes into its section as JSON
        self.in_section: list[dict] = []  # chat: the components built into their section, offered later as reusable ones
        self.builder_notes: list[str] = []  # choices the Python Form Builder did not take (a required plain checkbox)

    # ---- fields and rules: choices for the Python Form Builder (formchoices), which writes every key, name and default
    def field_choice(self, field: dict, obj: str, where: str = "", rules: list | None = None) -> dict:
        """One question as the Form Builder's choices: the field, its type, required, read only, widths, the display keys
        of the one design-to-package table (fieldmap.package_keys) and its rule. Never component JSON."""
        cut: list = []
        choice = {"field": self.names.field(obj, field["field"]), "type": fieldmap.data_type(field),
                  "required": bool(field.get("required")), "read_only": bool(field.get("read_only")),
                  "widths": [str(v) for v in field.get("widths") or [12, 12, 12]],
                  "settings": fieldmap.package_keys(field, self.long_text, cut)}
        self.cut_text += [f"{field.get('label') or field.get('field')} ({key.removesuffix('__c')})" for key in cut]
        # A show rule, or a required-when rule (issue 549: package_keys sets the question's Display to REQUIRED); never both
        own = field.get("condition") or field.get("required_when")
        if rules is not None and own and self.keeps_rule(own, "field", field_where(where, field)):
            key = f"rule{len(rules) + 1}"
            rules.append(self.rule_choice(own, key, obj))
            choice["rule"] = key
        return choice

    def rule_choice(self, condition: dict, key: str, obj: str) -> dict:
        """A field rule as the Form Builder's choices: its label, AND / OR / custom logic and conditions. A field rule only
        ever shows its field (the plan's hideWhen rows come inverted from writtenform.rows)."""
        types = self.field_types()
        conditions = []
        for row in writtenform.rows(condition, lambda name: self.names.field(obj, name)):
            entry = {"field": row["field"], "type": types.get(bare_field(row["field"]), "string"), "operator": row["operator"]}
            if row["operator"] not in writtenform.NO_VALUE:
                entry["value"] = str(row["value"])
            conditions.append(entry)
        return {"key": key, "label": condition["label"], "type": writtenform.rule_type(condition),
                **({"custom": condition["custom"]} if condition.get("custom") else {}), "conditions": conditions}

    def field_types(self) -> dict:
        """Every planned field's data type, by its bare name: a rule may read a field on another page."""
        return {bare_field(f.get("field")): fieldmap.data_type(f) for p in self.plan.get("pages") or [] for s in p.get("sections") or []
                for inner in fieldmap.section_parts(s) for f in inner.get("fields") or [] if f.get("field")}

    def built(self, choices: dict) -> dict:
        """The component the choices describe, made by the Python Form Builder; a choice it did not take is reported."""
        notes: list = []
        root = formchoices.build_component(choices, notes=notes)
        self.builder_notes += [n for n in notes if n not in self.builder_notes]
        return root

    def written_as(self, obj: str, name: str) -> str:
        """The field a question of the plan is written on, as this org spells it."""
        return self.names.field(ns_object(obj), name)

    def kept(self, field: dict) -> bool:
        """False for a proposed new field that records mode leaves out until it is deployed."""
        return not (self.pending and field.get("new_field") and bare_field(field.get("field")) in self.pending)

    def waits_for(self, condition: dict | None) -> list[str]:
        """The left-out fields a rule reads (records mode). The renderer cannot draw a section whose rule names a field
        the object does not have, so such a rule is never written."""
        if not self.pending or not condition:
            return []
        return [c.get("field") for c in condition.get("conditions") or [] if bare_field(c.get("field")) in self.pending]

    def keeps_rule(self, condition: dict, level: str, where: str) -> bool:
        """False for a page, section or field rule that reads a left-out field: the rule is parked (left_out, follow-ups)
        and what it governs is built without it, so it always shows until the field is deployed and the form rebuilt."""
        reads = self.waits_for(condition)
        if not reads:
            return True
        entry = {"level": level, "where": where, "label": condition.get("label"), "reads": reads}
        if entry not in self.parked:
            self.parked.append(entry)
            self.left_out.append(f"{where}: the {level} rule {condition.get('label')!r} reads {', '.join(reads)} (a new field, not in "
                                 "the org yet), so it is built without that rule and always shows until the field is deployed")
        return False

    def leave_out(self, where: str, field: dict) -> None:
        question = field.get("label") or field.get("field")
        note = f"{where}: the question {question!r} ({field.get('field')}, a new field, not in the org yet)"
        if note not in self.left_out:
            self.left_out.append(note)
            self.missing_questions.append({"question": question, "field": field.get("field"), "where": where})

    def buildable(self, fields: list, where: str) -> list:
        out = []
        for f in fields or []:
            if f.get("control") in NOT_BUILT_CONTROLS:
                self.not_built.append(f"{where}: {f.get('label') or f.get('field')} is {NOT_BUILT_CONTROLS[f['control']]}")
                continue
            if not self.kept(f):
                self.leave_out(where, f)
                continue
            out.append(f)
        return out

    def section_choice(self, inner: dict, obj: str, where: str, rules: list) -> dict:
        """One inner section as the Form Builder's choices: its type, title, settings and questions."""
        section_type = inner.get("type") or "inputSection"
        label = section_label(inner)
        fields = self.buildable(inner.get("fields"), where)
        settings: dict = {}
        for key, target in {"subtitle": "subtitle__c", "icon": "iconName__c", "frame": "sectionTheme__c", "header_style": "Header_Style__c",
                            "rich_text": "richText__c", "variant": "Message_Variant__c", "banner": "Banner__c", "record_card": "Record_Card__c",
                            "likert_mode": "Likert_Mode__c", "likert_scale": "Likert_Scale__c"}.items():
            value = inner.get(key)
            if value is not None:
                settings[target] = json.dumps(value) if isinstance(value, (dict, list)) else value
        # Section Title (title__c) is required in Form Builder and names the part in a few plain words; a visible inner
        # header only when the plan gives an explicit title.
        settings["showHeader__c"] = bool(inner.get("title"))
        if inner.get("accordion"):
            settings["enableAccordion__c"] = True  # formSectionTheme: closed under its title until opened (accordionOpen__c off)
        return {"type": section_type, "title": inner.get("title") or label or "", "settings": settings,
                "fields": [self.field_choice(f, obj, where, rules) for f in fields]}

    def component_json(self, section: dict, component: dict | None, name: str, kind: str = "Template section") -> tuple[str, dict]:
        """A section's form, built by the Python Form Builder from the plan's choices: a page section's own JSON, or (kind
        "Shared component") the body of a record component. Field rules travel inside it either way; a paid org's map
        travels on its root."""
        component = component or {}
        obj = ns_object(component.get("object") or section.get("object") or "Form_Submission__c")
        where = section.get("Header_Title__c") or section.get("Title__c") or name
        rules: list = []
        sections = [self.section_choice(inner, obj, where, rules) for inner in fieldmap.section_parts(section)]
        title = plain(section.get("Header_Title__c") or section.get("Title__c")) or "Section"
        fields = [f for inner in fieldmap.section_parts(section) for f in (inner.get("fields") or [])]
        subtitle = plain(section.get("Header_Subtitle__c"))
        shared = kind == "Shared component"
        if shared:
            used_by = component.get("used_by") or []
            description = component.get("description") or (f"{title}, shared by {len(used_by) or 'several'} forms" + (f": {subtitle}" if subtitle else "."))
            label = component.get("label") or title
            filed = fieldmap.filing(f"{self.folder}/Shared" if self.folder else "Shared", kind, fields, bool(section.get("condition")),
                                    bool(section.get("rich_text")), self.workstream)
        else:
            description = f"The {title} section of the {self.form} form" + (f": {subtitle}" if subtitle else ".")
            label = component_label(self.form, title)
            filed = fieldmap.filing(self.folder, kind, fields, bool(section.get("condition")), bool(section.get("rich_text")), self.workstream)
        settings: dict = {}
        if obj != N + "Form_Submission__c":
            mapped = fieldmap.submission_map(component.get("form_template_mapping")) or component.get("submission_field_map")
            mapped, gone = fieldmap.asked_only(mapped if mapped is None or isinstance(mapped, str) else json.dumps(mapped), [f.get("field") for f in fields])
            self.map_left_out += [f"{where}: {x}" for x in gone]
            if mapped:
                settings["Submission_Field_Map__c"] = mapped if isinstance(mapped, str) else json.dumps(mapped)
                settings["Has_Submission_Map__c"] = True
        root = self.built({"name": name, "label": label, "object": obj, "description": description,
                           "category": "Component(s)" if shared else "Template(s)", "folder": filed["Folder__c"], "tags": filed["Tags__c"],
                           "form": settings, "sections": sections, "rules": rules})
        return obj, root

    def extend_json(self, component: dict, section: dict) -> dict:
        """The new version an extend answer builds: the named component cloned as it is under its own name, plus add_fields
        from the section's design, both by the Python Form Builder. The original is never changed, so every template
        already using it keeps it."""
        original = component["name"]
        new_name = component.get("new_name") or formnames.form_name(self.family, component.get("key") or original, self.form_ids)
        component["built_name"] = new_name
        design = self.designs.get(original)
        if design is None:
            raise BuildError(f"component {component.get('key')}: {original} was not found in the org, or its design could not be read. "
                             "Open it in Form Builder, Export it, and save the JSON as components[].design_file, or answer form-only")
        obj = ns_object(component.get("object") or section.get("object") or "Form_Submission__c")
        by_name = {self.names.field(obj, f["field"]): f for f in section.get("fields") or []}
        added, labels = [], []
        for wanted in component.get("add_fields") or []:
            field = by_name.get(self.names.field(obj, wanted))
            if field is None:
                raise BuildError(f"component {component.get('key')}: add_fields names {wanted}, which is not one of its section's fields")
            if not self.kept(field):
                self.leave_out(f"component {component.get('key')}", field)
                continue
            added.append(self.field_choice(field, obj, f"component {component.get('key')}"))
            labels.append(field.get("label") or wanted)
        label = f"{design.get('Label') or original} with {', '.join(labels)}"
        description = (f"A version of {design.get('Label') or original} with {', '.join(labels)} added for the {self.form} form. "
                       "The original component is unchanged, so the templates that use it keep it.")
        notes: list = []
        try:
            root = formchoices.extend_component(design, new_name, added, label, description, notes=notes)
        except formchoices.ChoiceError as error:
            raise BuildError(f"component {component.get('key')}: {error}") from error
        self.builder_notes += notes
        mapping = component.get("form_template_mapping")
        if mapping:
            stored = next((v for k, v in root.items() if k.endswith("Submission_Field_Map__c")), None)
            merged = json.loads(stored) if stored else {"lookupField": "ALL", "fields": {}}
            extra = json.loads(fieldmap.submission_map(mapping))
            merged["fields"].update(extra["fields"])
            if mapping.get("apply_to") and not stored:
                merged["lookupField"] = extra["lookupField"]
            for k in [k for k in root if k.endswith("Submission_Field_Map__c") or k.endswith("Has_Submission_Map__c")]:
                root.pop(k)
            root[N + "Submission_Field_Map__c"] = json.dumps(merged)
            root[N + "Has_Submission_Map__c"] = True
        return {"name": new_name, "json": root, "kind": "extend", "original": original}

    def own_json(self, section: dict, component: dict, page_key: str, index: int) -> dict:
        """Chat creates no component: the one this plan builds is written into its section, design and rules as they are. An
        extended one is the stored design with the added fields; the original is read, never changed."""
        decision = component.get("decision")
        if decision == "extend":
            root = self.extend_json(component, section)["json"]
            obj = ns_object(component.get("object") or section.get("object") or "Form_Submission__c")
        else:
            design = (component.get("section") or section) if decision == "shared-record" else section
            design = {**design, **{k: section[k] for k in ("Title__c", "Header_Title__c") if section.get(k)}}
            place = f"{component.get('key') or 'section'}_{page_key.rsplit(':p', 1)[-1]}_{index + 1}"
            obj, root = self.component_json(design, component, formnames.form_name(self.family, place, self.form_ids))
        self.in_section.append({"key": component.get("key"), "where": section_where(section), "decision": decision})
        return {N + "FormConfigJSON__c": self.form_json(obj, root)}

    def form_json(self, obj: str, root: dict) -> str:
        """A section's own form. In chat the model writes every character of it, so it goes in the short shape (shortform.py); the form is the same."""
        if self.chat:
            return shortform.wrapper(obj, shortform.filed(root))
        return json.dumps({"formSelectionMode": "custom", "object": obj, "formJsonConfig": json.dumps(root)})

    # ---- sections
    def section_record(self, section: dict, components: dict, page_key: str, index: int, place: str | None = None) -> dict:
        record = record_fields(section, N + "Form_Template_Page_Section__c", self.names)
        record.pop("Name", None)  # an auto number: nobody can set it
        record[N + "Position__c"] = index + 1
        record[N + "ExternalId__c"] = f"{page_key}:s{index + 1}"
        tag = section_tag(section)
        record.pop(N + "Section_Tag__c", None)
        if tag and tag not in self.untagged:
            # A prefill flow's Related Records step finds this section by its tag (Prefill From Mapped Record)
            resolved = self.names.record_key(SECTION, "Section_Tag__c")
            if resolved:
                record[resolved] = tag
        record.setdefault(N + "Component_Type__c", section.get("component_type") or "Field Set")
        if section.get("condition") and self.keeps_rule(section["condition"], "section", section_where(section)):
            record[N + "Conditional_Logic__c"] = self.rule_json(section["condition"])
        if record.get(N + "Header_Title__c"):
            record.setdefault(N + "Show_Header__c", True)  # it defaults to false, which hides a planned title
        if section.get("display_text"):
            record[N + "Component_Type__c"] = "Display Text"
            record[N + "Component_Section_Text__c"] = section["display_text"]
            record[N + "Message_Variant__c"] = section.get("variant") or "default"
            return record
        if self.chat and record[N + "Component_Type__c"] in ("Flow", "Lightning Web Component") and place in self.parts_missing:
            # issue 630: the org has no such component, so the section would draw blank: it asks its questions directly until it is built
            record[N + "Component_Type__c"] = "Field Set"
            record.pop(N + "lwcComponentName__c", None)
            record.pop(N + "FlowApiName__c", None)
        elif record[N + "Component_Type__c"] in ("Flow", "Lightning Web Component"):
            return record  # the flow or LWC is built by its own skill; the section only names it
        component = components.get(section.get("component") or "") or {}
        decision = component.get("decision")
        shape = built_shape(component, self.mode)
        if self.chat and decision == "extend" and owned_name(component, self.family, self.form_ids) in self.kinds:
            component["built_name"] = owned_name(component, self.family, self.form_ids)  # the new version is in the org already
        elif self.chat and decision == "extend":
            component.pop("built_name", None)
        if self.chat and decision in OWNED and shape != "json" and (
                decision == "extend" and not component.get("built_name") or
                placed_name(component, self.family, self.form_ids, self.mode).removesuffix("_v0") not in self.kinds):
            record.update(self.own_json(section, component, page_key, index))
        elif decision == "form-only" and shape in ("record", "metadata"):
            # questions only this form asks, built as a one-off record or metadata component instead of JSON on the section
            obj = ns_object(component.get("object") or section.get("object") or "Form_Submission__c")
            name = placed_name(component, self.family, self.form_ids, self.mode)
            kind, component_id = self.kinds.get(name, (shape, None))
            record.update(recordcomponents.component_reference(name, kind, obj, component_id))
        elif decision in ("reuse", "update", "shared-new", "shared-record", "extend") and component.get("name"):
            # A reused or updated component is only referenced, never copied: by its plain name when it is metadata, as
            # <Name>_v0 with its Id when it is a record component. The org says which; without one (a dry run), the
            # catalog's shape the plan carries does
            obj = ns_object(component.get("object") or "Form_Submission__c")
            name = placed_name(component, self.family, self.form_ids, self.mode)
            unread = shape if decision in OWNED else (shape if shape in ("record", "metadata") else "metadata")
            kind, component_id = self.kinds.get(name, (unread, None))
            record.update(recordcomponents.component_reference(name, kind, obj, component_id))
        elif section.get("fields") or section.get("inner_sections") or section.get("rich_text"):
            # A text-only section still needs its own form, or the package fills in a default form
            key = component.get("key") or section.get("component") or f"s{index + 1}"
            obj, root = self.component_json(section, component, formnames.form_name(self.family, key, self.form_ids))
            record[N + "FormConfigJSON__c"] = self.form_json(obj, root)
        return record

    def rule_json(self, condition: dict, default_object: str = "Form_Submission__c") -> str:
        """A page, section or payment rule, in the shape the package evaluates."""
        obj = ns_object(condition.get("object") or default_object)
        rule = writtenform.record_rule(condition, obj, lambda name: self.names.field(obj, name))
        return shortform.packed(rule) if self.chat else json.dumps(rule)


def section_where(section: dict) -> str:
    return f"section {section.get('Header_Title__c') or section.get('Title__c') or section.get('component')}"


def section_place(page_index: int, section_index: int) -> str:
    """A section's own place in the plan (p2.s3): two sections may share a title, never a place."""
    return f"p{page_index + 1}.s{section_index + 1}"


def field_where(where: str, field: dict) -> str:
    return f"{where}, field {field.get('label') or field.get('field')}"


def reads_any(condition: dict | None, fields) -> bool:
    return bool(condition) and any(bare_field(c.get("field")) in fields for c in condition.get("conditions") or [])


def component_label(form: str, title: str) -> str:
    """"<form>: <section>" within the Label a component is stored with (40 characters in the org), each part cut at a word: the form's name
    gives way first, since the section is what tells one of its components from another (issue 693: "Volunteer Tutor Application: Availabilit")."""
    whole, room = f"{form}: {title}", LABEL_LIMIT - len(title) - 2
    if len(whole) <= LABEL_LIMIT:
        return whole
    short = newfields.short_label(form, room) if room >= len(form.split(" ", 1)[0]) else ""
    return f"{short}: {title}" if short else newfields.short_label(title, LABEL_LIMIT)


def section_label(inner: dict) -> str | None:
    """A section's Label is its title, cut readably to the stored limit (newfields.short_label: at a word boundary)."""
    return newfields.short_label(inner.get("label") or plain(inner.get("title")), LABEL_LIMIT) or None


# ---------------------------------------------------------------- project config
def find_config(plan_path: pathlib.Path | None, explicit: str | None) -> dict:
    if explicit and pathlib.Path(explicit).is_file():  # a chat's folder may have none: then the one the first draw saved beside the plan, or none (issue 740)
        return newfields.read_config(pathlib.Path(explicit))
    folder = plan_path.resolve().parent if plan_path else pathlib.Path.cwd()
    for candidate in [folder, *folder.parents]:
        path = candidate / "flow-tool-kit.json"
        if path.exists():
            return newfields.read_config(path)
    return {}


def org_settings(plan: dict, config: dict) -> dict:
    """The org's answers from ftk-start: edition, audiences and brand kit choice. The plan's intake.edition wins. Only the plan's own
    org's entry is read (newfields.org_entry): a plan whose org the config does not hold takes nothing of another org, and
    `not_held` names its Id for the warning."""
    entry = {} if (plan.get("intake") or {}).get("org_unresolved") else newfields.org_entry(config, plan)  # it named an org that is none of these (issue 717)
    org_id = str((plan.get("intake") or {}).get("org_id") or "")
    return {"edition": (plan.get("intake") or {}).get("edition") or entry.get("edition") or "paid",
            "audiences": entry.get("audiences") or [], "brand_kit": (entry.get("brand_kit") or {}).get("choice"),
            "org_name": entry.get("name"), "connector": entry.get("connector"), "known": bool(entry), "saved_kit": brandlook.saved_kit(config, plan),
            "not_held": org_id if org_id and not entry and (config.get("orgs") if isinstance(config, dict) else None) else None}


# ---------------------------------------------------------------- prefill
def section_tag(section: dict) -> str | None:
    """The Section Tag a prefill flow finds this section by: the plan's section_tag (or the field itself)."""
    tag = section.get("section_tag") or section.get("Section_Tag__c")
    return str(tag).strip() if tag else None


prefill_flow = paymentstep.prefill_flow


def check_prefill(plan: dict) -> tuple[list[str], list[str]]:
    """(problems, warnings) for the prefill flow and the Section Tags: a flow API name, each tag once in the template."""
    problems, warnings = [], []
    prefill = plan.get("prefill")
    if prefill is not None and not isinstance(prefill, dict):
        return ["prefill must be an object: {\"flow\": \"<flow API name>\"}"], warnings
    flow = prefill_flow(plan)
    if flow and flow != "Bypass" and not FLOW_API_NAME.match(flow):
        problems.append(f"prefill flow {flow!r} is not a flow API name (Letters_Digits_Underscores, a packaged flow as Namespace__Name)")
    seen: dict = {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            tag = section_tag(section)
            if not tag:
                continue
            where = f"page {page.get('Page_Label__c')}, section {section.get('Title__c') or section.get('Header_Title__c') or section.get('component')}"
            if len(tag) > 255:
                problems.append(f"{where}: section_tag is over 255 characters")
            if tag in seen:
                problems.append(f"{where}: section_tag {tag!r} is already on {seen[tag]}; a Section Tag is unique within the Form Template")
            seen.setdefault(tag, where)
    if seen and (not flow or flow == "Bypass"):
        warnings.append("Sections carry Section Tags (" + ", ".join(seen) + ") but the plan names no prefill flow (prefill.flow); the tags "
                        "do nothing until a prefill flow's Related Records step uses them")
    return problems, warnings


def section_tags(plan: dict) -> list[str]:
    return list(dict.fromkeys(t for p in plan.get("pages") or [] for s in p.get("sections") or [] for t in [section_tag(s)] if t))


def prefill_flow_state(org, name: str) -> str:
    """active, inactive, missing, or unknown (the user cannot read flow definitions)."""
    if name == "Bypass":
        return "active"
    namespace, _, bare = name.rpartition("__") if "__" in name else ("", "", name)
    where = f"ApiName = '{bare}'" + (f" AND NamespacePrefix = '{namespace}'" if namespace else "")
    try:
        rows = org.query(f"SELECT ApiName, IsActive FROM FlowDefinitionView WHERE {where}")
    except Exception:  # noqa: BLE001 - the step is listed either way
        return "unknown"
    if not rows:
        return "missing"
    return "active" if rows[0].get("IsActive") else "inactive"


def payment_waits(plan: dict, run, org) -> dict | None:
    """The flow or custom component that gives the payment's amount, when this org does not have it turned on (paymentstep.waits_for);
    None when it does, or no org was read (a dry run by Claude Code says what the canvas says). A read that fails counts as not there."""
    waits = paymentstep.waits_for(plan)
    if not waits or waits["kind"] in ("nothing", "later"):  # nothing in the plan fills the amount in, or the person left it for later: no org can change that
        return waits
    if run is not None and run.chat:
        return waits if waits["place"] in run.parts_missing else None
    if org is None:
        return None
    if "flow" in waits["kind"]:
        return None if prefill_flow_state(org, waits["name"]) == "active" else waits
    try:
        return None if org.tooling_query(LWC_BUNDLES.format(names=quoted([lwc_parts(waits["name"])[1]]))) else waits
    except Exception:  # noqa: BLE001 - not known to be there, so nobody is made to pay an amount that may not come
        return waits


# ---------------------------------------------------------------- the build
def written_fields(plan: dict, components: dict, names: Names):
    """(where, object, field) for every planned field the build writes: not a reused or updated component's (only
    referenced), not a Flow Section's or custom LWC's, and of an extend copy only its added fields."""
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            component = components.get(section.get("component") or "") or {}
            if component.get("decision") in ("reuse", "update", "flow-section", "custom-lwc") or section.get("Component_Type__c") in ("Flow", "Lightning Web Component"):
                continue
            design = component.get("section") if component.get("decision") == "shared-record" else section
            obj = ns_object(component.get("object") or (design or {}).get("object") or "Form_Submission__c")
            wanted = (design or {}).get("fields") or []
            if component.get("decision") == "extend":
                wanted = [f for f in wanted if names.field(obj, f["field"]) in {names.field(obj, a) for a in component.get("add_fields") or []}]
            for f in wanted:
                if f.get("control") not in NOT_BUILT_CONTROLS and f.get("field"):
                    yield section_where(section), obj, f


CONVERSION_PICKLISTS = ("Conversion_Type__c", "Conversion_Rules__c", "Account_Record_Type__c", "Contact_Record_Type__c", "Contact_Matching_Rules__c")


def conversion_value_gaps(org, template: dict) -> list[str]:
    """The Form Template's conversion values (Conversion Type, each Conversion Rule, the record types, the matching rules, a
    Conversion Map Flow) that the org's restricted picklists lack. The NPSP and Nonprofit Cloud extensions' install plans add
    them on a first install (`../../shared/standards/org-types-and-households.md`), so a missing one means that setup did not run
    here. Never added in silence: a restricted picklist rejects the template's save, and a value added by hand hides the gap."""
    gaps = []
    for key, value in template.items():
        if key not in CONVERSION_PICKLISTS and not key.startswith("Conversion_Map_Flow_"):
            continue
        offered = org.picklist_values(N + "Form_Template__c", N + key)
        if offered is None:
            offered = org.picklist_values(N + "Form_Template__c", key)
        if offered is None:
            continue
        wanted = [v for v in str(value or "").split(";") if v] if key == "Conversion_Rules__c" else [str(value)] if value else []
        missing = [v for v in wanted if v not in offered]
        if missing:
            gaps.append(f"{key}: {', '.join(repr(v) for v in missing)}")
    return gaps


def check_picklists(org, choices: list, wanted: str | None, report: dict) -> list[dict]:
    """Each planned choice field's options against the org's values for the record type the form uses (picklists.py).
    A planned value the field lacks never shows: it is reported (warnings, setup, and a records-mode follow-up), never
    dropped in silence."""
    types, gaps, unread = {}, [], []
    for where, obj, field, f in choices:
        if obj not in types:
            types[obj] = picklists.record_type(org, obj, wanted if obj.endswith("Form_Submission__c") else None)
            if types[obj][2]:
                report["warnings"].append(types[obj][2])
        record_type_id, record_type_name, _ = types[obj]
        offered = picklists.org_options(org, obj, field, record_type_id)
        if offered is None:
            unread.append(f"{obj}.{field}")
            continue
        found = picklists.gap(picklists.planned(f), offered)
        if found:
            gaps.append({"where": where, "field": f"{obj}.{field}", "label": f.get("label") or bare_field(f["field"]), "record_type": record_type_name, "offered": [v for v, _ in offered], **found})
    report["picklists"] = {"record_types": {o: t[1] for o, t in types.items()}, "gaps": gaps, "unread": unread}
    for g in gaps:
        stored = "".join(f"; the org stores {v!r} as {g['stored_as'][v]!r}, so write {{\"value\": {g['stored_as'][v]!r}, \"label\": {v!r}}}"
                         for v in g["stored_as"])
        report["warnings"].append(f"{g['where']}: {g['field']} has no value {', '.join(map(repr, g['missing']))} for the {g['record_type']} "
                                  "record type, so the form does not offer it" +
                                  (" and, offering none of the planned values, shows every value the field has" if g["shows_all"] else "") + stored)
    if unread:
        report["warnings"].append("The picklist values of " + ", ".join(unread) + " could not be read, so their planned options were not "
                                  "checked; the round trip compares them with what the form shows")
    return gaps


def plan_problems(plan: dict, edition: str, mode: str = "metadata", pending: frozenset | set = frozenset(), saved_kit: dict | None = None) -> tuple[dict, list[str], list[str], dict]:
    """Everything that can be checked without an org. Returns (components, problems, warnings, planned rule counts).
    pending: proposed new fields records mode leaves out, so their own rules, and every rule that reads one, are not counted."""
    components = {c["key"]: c for c in plan.get("components") or [] if c.get("key")}
    problems, warnings = check_components(plan, edition, components)
    problems += cardstop.problems(plan)
    if mode not in BUILD_MODES:
        problems.append(f"intake.build_mode {(plan.get('intake') or {}).get('build_mode')!r} is not one of {', '.join(BUILD_MODES)}")
    planned = {"page": 0, "section": 0, "field": 0}
    for page in plan.get("pages") or []:
        if page.get("condition"):
            planned["page"] += 0 if reads_any(page["condition"], pending) else 1
            problems += check_rule(page["condition"], f"page {page.get('Page_Label__c')}")
        for section in page.get("sections") or []:
            where = f"section {section.get('Header_Title__c') or section.get('Title__c') or section.get('component')}"
            if section.get("condition"):
                planned["section"] += 0 if reads_any(section["condition"], pending) else 1
                problems += check_rule(section["condition"], where)
            component = components.get(section.get("component") or "") or {}
            decision = component.get("decision")
            owned = decision == "shared-record"
            design = component.get("section") if owned else section
            if owned and not (design or {}).get("fields") and not (design or {}).get("inner_sections"):
                problems.append(f"component {component.get('key')}: a shared-record component needs its design in components[].section")
            if decision in ("flow-section", "custom-lwc") or section.get("Component_Type__c") in ("Flow", "Lightning Web Component"):
                continue
            for field in (design or {}).get("fields") or []:
                if field.get("required_when"):  # issue 549: the question's own rule, with Display "Require when conditions are met"
                    problems += required_when_problems(field, f"{where}, field {field.get('field')}")
                if field.get("format_check") and decision in REFERENCED + ("extend",):  # issue 544: as a rule, below
                    problems.append(f"{where}, field {field.get('field')}: a format check on one field of a component this build does "
                                    f"not change ({decision}) cannot be built here; answer form-only for this section")
                if not field.get("condition") and not field.get("required_when"):
                    continue
                if field.get("condition") and field.get("condition") == section.get("condition") and not owned:
                    field["condition"] = None  # the section rule already governs it
                    continue
                own = field.get("condition") or field.get("required_when")
                if decision in REFERENCED + ("extend",):
                    problems.append(f"{where}, field {field.get('field')}: a rule on one field of a component this build does not change "
                                    f"({decision}) cannot be built here; put it on the section, or answer form-only")
                    continue
                if field.get("control") in NOT_BUILT_CONTROLS:
                    continue
                problems += check_rule(own, f"{where}, field {field.get('field')}")
                if field.get("new_field") and bare_field(field.get("field")) in pending or reads_any(own, pending):
                    continue  # the field, or the field its rule reads, is left out until it is deployed, and the rule with it
                if not (decision in OWNED and built_shape(component, mode) == "metadata"):
                    planned["field"] += 1  # a metadata component's rules are deployed by build-form-component, not counted here
            if decision not in REFERENCED + ("extend",) and not section.get("display_text"):
                for n, inner in enumerate(fieldmap.section_parts(design or {})):
                    problems += check_label(section_label(inner), f"{where}, inner section {n + 1} (give the section a Header_Title__c or label)")
                problems += fieldmap.address_problems(design or {}, where)
    payment = plan.get("payment") or {}
    if payment.get("condition"):
        problems += check_rule(payment["condition"], "payment condition")
    prefill_problems, prefill_warnings = check_prefill(plan)
    problems += prefill_problems + formlabels.problems(plan)
    warnings += prefill_warnings
    for i, p in enumerate(plan.get("url_parameters") or [], 1):
        if p.get("param") not in URL_PARAMETERS:
            problems.append(f"url_parameters[{i}]: {p.get('param')!r} is not a parameter the package reads ({', '.join(sorted(URL_PARAMETERS))})")
        if not p.get("field"):
            problems.append(f"url_parameters[{i}]: no Form Submission field")
    problems += check_copy(plan) + respondenttexts.problems(plan) + availability.problems(plan)
    unreadable, unmeasured = heading_problems(plan)
    return components, problems + unreadable + brandlook.problems(plan, saved_kit)[0], warnings + unmeasured, planned


def heading_problems(plan: dict) -> tuple[list[str], list[str]]:
    """(problems, warnings): every heading, measured on what its header style draws behind it, in the styles this build saves."""
    saved = headings.style_tokens(brandstyles.plan_tokens(plan), (plan.get("template") or {}).get("Style_Overrides__c"))
    return headings.problems(plan, saved, fieldmap.section_parts)


NOT_ASKED = 4  # the command printed its question and built nothing. 0 built, 1 built wrong or stopped, 2 wrong arguments


def look_lines(plan: dict, row: dict | None, org_id: str, org) -> list[str]:
    """What the question before a build says about the form's heading band, card, section color and label weight, by the script
    that asks it. row: the form as the org has it, None for a new one. A new form: nothing here, since it saves only the styles
    asked for and the brand line says which (issue 540). A rebuild: what it changes in what the form saves, what it takes off
    (the org's Form Style then shows), or that the org's values could not be read, or nothing when nothing changes.
    Either one: each picture of the design that will not be on the form (in chat, chat_report adds that the words to upload
    and assign it come after the build)."""
    pictures = header.picture_lines(plan)
    if row is None:
        return pictures
    pictures = formchange.news(plan, pictures, header.no_picture_line(plan))
    new = headings.style_tokens(brandstyles.form_tokens(plan), (plan.get("template") or {}).get("Style_Overrides__c"))
    field, stored = N + "Style_Overrides__c", None
    if field in row:
        stored = {k: v for k, v in headings.style_tokens({}, row[field]).items() if isinstance(v, str)}
    worn = headings.theme(plan)
    gone = [word for token, word in headings.LOOK if (stored or {}).get(token) and not new.get(token)]
    off = [f"This update takes off the form's own {headings._listed(gone)}, so your org's Form Style defaults show there from then on."] if gone else []

    def orgs(fields: dict, needed: bool) -> dict | None:
        """The org's own values, read when the form lacks one; None when they are not known."""
        soql = headings.look_query(org_id, fields)
        if not needed:
            return {}
        try:
            brandstyles.open_here(org)
            found = headings.org_look(org.query(soql), fields)
        except BuildError:  # refused, or it did not answer: unknown is said, never unchanged
            return None
        for read in getattr(org, "needs", []):
            if read.get("soql") == soql:
                read["if_refused"] = "Save the answer as it came and go on: the question then says it is not known. A refusal of this one read stops nothing."
        return found

    if not any(new.get(t) for t, _ in headings.LOOK):
        return pictures + off  # it saves none of them: nothing of the org's is read for it
    lacks = lambda token: stored is None or not stored.get(token)
    theirs = orgs(headings.LOOK_FIELDS, any(lacks(t) and new.get(t) for t, _ in headings.LOOK if t != headings.LABEL))
    weight = orgs(headings.LABEL_FIELDS, lacks(headings.LABEL) and new.get(headings.LABEL) and not worn.get("labelSize__c"))
    on_pages = any(headings.page({**p, **check_page_header(p)}, new) for p in plan.get("pages") or [])
    return pictures + headings.look_changes(stored, theirs, new, worn, on_pages, weight, saved_only=True) + off


def brand_lines(plan: dict, row: dict | None, settings: dict) -> list[str]:
    """What the question before a build says about the form's brand: whose look a new form has, and on a rebuild what it changes.
    Whether the org saves style defaults at all is build.org_style (issue 556); their values are not read for it. A kit that is
    on the plan only because its form was built with it is looked for on that form first: the build stops when the form does
    not wear it."""
    org_wide = brandstyles.org_wide((settings or {}).get("brand_org_wide"))
    field = N + "Style_Overrides__c"
    stored = headings.style_tokens({}, row[field]) if row and field in row else None
    stop = brandlook.not_worn(plan, stored)
    if stop:
        raise BuildError("Not built: " + stop)
    tokens = brandstyles.form_tokens(plan)  # issue 540: only the styles asked for (issue 556: every drawn one where the org saves none)
    org_style = brandstyles.org_style(plan)
    if row is None and org_style == "none":
        line = brandlook.look(plan) + (brandlook.origin(plan) if brandlook.case(plan) == "kit" else "")
        return [line + ("" if org_wide else " " + brandstyles.NO_DEFAULTS) + brandlook.logo_line(plan)]
    unread = [brandstyles.UNREAD] if org_style == "unknown" else []
    new = headings.style_tokens(tokens, (plan.get("template") or {}).get("Style_Overrides__c"))
    if row is None:
        return unread + brandlook.new_lines(plan, org_wide, new)
    elsewhere = brandstyles.split(tokens, org_wide)[0]
    # An update that changes no style says nothing of the form's look (issue 713)
    return unread + brandlook.rebuild_lines(plan, stored, new, elsewhere) if brandlook.changes(stored, new, elsewhere) else []


def with_look(ask: str, lines: list[str]) -> str:
    """The lines in the build's own question, each its own line, above the line that asks."""
    words, _, last = ask.rpartition("\n")
    return "\n".join([words, *lines, last]) if lines else ask


def under_first(ask: str, lines: list[str]) -> str:
    """Lines right under the question's first line (what it builds, and where), before its list."""
    first, _, rest = ask.partition("\n")
    return "\n".join([first, *lines, rest]) if lines else ask


def conversion_lines(plan: dict) -> list[str]:
    """The records the design says the answers reach, when this build does not set the conversion that makes them (issue 613:
    the design and the build question said "saves to the Contact", and only after the build did chat say the Conversion Type
    was Bypass). The conversion's values depend on the org type and the extension (new-mapping-flow's household_setup.py),
    so the build never guesses them: the question says plainly that it is the next step. The canvas facts say the same
    sentence (conversionwords), so the build question never takes back what the canvas said."""
    template = plan.get("template") or {}
    names = [] if conversionwords.set_by_plan(plan) else conversionwords.targets(plan)
    if not names:
        return []
    if not template.get("Conversion_Type__c") and (plan.get("build") or {}).get("template_id"):  # an update leaves the org's value as it is (issue 620)
        return [f"This build leaves the form's conversion settings (Conversion Type) as they are in your org: creating or updating "
                f"{conversionwords.records(names)} from each submission depends on them."]
    return [conversionwords.not_built(plan)]


def carry_yes(new: dict, old: dict, names: list[str], made: list[str] = (), rows: str | None = None) -> dict:
    """Chat (issue 545): the build question listed the library matches and the yes named some, so the requests are written again with
    them reused (--reuse) and that same yes goes with them (--answered <the file it was given in>): nothing is asked again. Only the
    file whose question had that yes, in this chat (its seal), for the same org and the same names."""
    if "requests" not in new:
        return new  # its reads first, then the same command again
    wanted, asked = list(old.get("reuse") or []), old.get("question") or {}
    if old.get("whole") and not wanted and not names:  # the form, after what it needed was created under the same yes (issue 676)
        return wholebuild.carried(new, old, made, old.get("as_planned"), rows=rows)
    if not (asked.get("answered") and old.get("yes") and wanted):
        raise BuildError("--answered takes the file whose build question had a yes naming library matches to reuse; this one has none, "
                         "so ask the new file's own question.")
    words = reuse_words([m for m in [*(old.get("library") or []), *(old.get("offered_before") or [])] if m.get("name")])

    def picked(said: list[str]) -> set:
        """What these name, by the reading the plan's own update uses. A word that names nothing stays itself, so it is never the yes's."""
        return set().union(*(words.get(n.strip().lower(), {n}) for n in said))
    if picked(names) != picked(wanted):
        raise BuildError(f"The yes named {', '.join(wanted)} to reuse: --reuse names the same, or the question is asked again.")
    then = json.loads(json.dumps(old.get("as_planned") or {}))
    take_library_answers(then, names)  # what the yes itself changes on the plan is no change nobody was asked about
    return wholebuild.carried(new, old, made, then, reuse=True)


def source_words(plan: dict, folder) -> str:
    """Everything the source form says (ir.json beside the plan), so its own words are told from the draft's; "" for a brief."""
    source = plan.get("source") or {}
    if str(source.get("platform") or "").lower() == "brief" or folder is None:
        return ""
    try:
        return " ".join(re.findall(r'"((?:[^"\\]|\\.)*)"', (pathlib.Path(folder) / str(source.get("ir") or "ir.json")).read_text()))
    except OSError:
        return ""


def template_words(plan: dict, names: Names) -> tuple[dict, list]:
    """(what the build writes on the form from the plan's own keys, the form-type rules' switches and the texts a person reads, the notes)."""
    out = record_fields(plan.get("template") or {}, N + "Form_Template__c", names)
    switches, notes = template_settings(plan)
    if writtenform.fallback(plan):
        notes = [*notes, writtenform.FALLBACK_NOTE]
    for key, value in switches.items():
        resolved = names.record_key(N + "Form_Template__c", key, optional=not value or key in respondenttexts.KEYS)
        if resolved and (key == "Send_Save_Progress_Email__c" or resolved not in out):
            out[resolved] = value  # the Save Progress email is forced off in stages mode
    for key, value in respondenttexts.fields(plan).items():  # never the package's stock text, never blank
        resolved = names.record_key(N + "Form_Template__c", key, optional=True)
        if resolved:
            out[resolved] = value
    return out, notes


def banner_words(plan: dict, assets: dict | None, names: Names, template_fields: dict) -> None:
    """What the header shows that lives on the form, where the plan's own keys do not say it."""
    for field, value in header.template_fields(header_choice(plan)["banner"], plan.get("template") or {}, assets).items():
        resolved = names.record_key(N + "Form_Template__c", field, optional=True)
        if resolved:
            template_fields.setdefault(resolved, value)


def page_words(page: dict, index: int, key: str, names: Names, plan: dict | None = None) -> dict:
    """A page as the build writes it, but for its rule. With the plan, a page whose title the design puts in the banner gets the
    Stacked page header while the template header cannot read the page (writtenform.fallback)."""
    record = record_fields({**page, **check_page_header(page, plan)}, N + "Form_Template_Page__c", names)
    called = record.pop("Name", None)  # a page's Name is an auto number nobody can set; its name is the Page Label
    if called:
        record.setdefault(N + "Page_Label__c", called)
    return {**record, N + "Position__c": index + 1, N + "ExternalId__c": f"{key}:p{index + 1}"}


def form_name(plan: dict) -> str:
    return (plan.get("template") or {}).get("Name") or "Draft template"


def plan_key(plan: dict) -> str:
    return (plan.get("build") or {}).get("key") or f"plan:{re.sub(r'[^a-z0-9]+', '-', form_name(plan).lower()).strip('-')[:40]}"


class AskedAgain(BuildError):
    """What the build would empty, or leave, is not what its question named. written: what it had written by then, never on the form."""

    def __init__(self, written: list):
        super().__init__("Not built: the texts on the form are not what the question named.")
        self.written = written


def update_lines(plan: dict, org, settings: dict, texts: dict | None) -> list[str]:
    """What this update changes, for Claude Code's question, in the lines chat's has (issue 701). A new form (texts is None): only what a reused component shows otherwise."""
    plan = json.loads(json.dumps(plan))
    planned = build(plan, org, settings=dict(settings), to_ask=True, **(settings.get("build_with") or {})) if texts is not None else None
    return formchange.for_claude_code(plan, org, planned, texts, library_asks(plan))


def on_the_form(plan: dict, org, namespace: str | None) -> list[str]:
    """What chat's question says of the form whether it is new or not, for Claude Code's own, by the same functions (issue 701): the choices the org's
    lists do not have, the new fields that are there by now, and the fields the org already had with who can fill them in."""
    components, names = {c["key"]: c for c in plan.get("components") or [] if c.get("key")}, Names(org)
    choices = [(where, obj, names.field(obj, f["field"]), f) for where, obj, f in written_fields(plan, components, names) if picklists.is_choice(f) and names.exists(obj, f["field"])]
    new_ones, report = [(obj, f) for _, obj, f in written_fields(plan, components, names) if f.get("new_field")], {"warnings": []}
    gaps = check_picklists(org, choices, (plan.get("intake") or {}).get("record_type"), report)
    unread = {f"{obj}.{field}": f"{f.get('label') or bare_field(field)} ({obj}.{bare_field(field)})" for _, obj, field, f in choices}
    return (picklist_lines(gaps, [unread[x] for x in report["picklists"]["unread"]], plan, chat=False) + (made_field_lines(plan) if all(names.exists(obj, f["field"]) for obj, f in new_ones) else [])
            + access_lines(plan, namespace, open_to(plan, namespace, org)))


def yes_to_form(verb: str, names: list, pages: int, records: int = 2) -> dict:
    """What a yes to the question about the whole form may say, in chat and in Claude Code."""
    return {"do": {"build": ["build", "create", "make"], "update": ["update"], "finish": ["finish", "complete"]}[verb],
            "what": ["form", "form template", "template", "record" if records == 1 else "records", "page" if pages == 1 else "pages", "whole form"], "names": names, "many": True, "said": ["one at a time"]}


def library_named_in(plan: dict) -> list[dict]:
    """The component library matches the question names, as a yes is read against them."""
    return [{**{k: c["library_match"].get(k) for k in ("name", "label", "question", "section")}, **({"by_default": True} if c["library_match"].get("by_default") else {})}
            for c in [*reused_by_default(plan), *library_asks(plan)]]


def earlier_offers(plan: dict) -> dict:
    """The matches an earlier build of this form offered: this question does not show them, and a yes that names one to reuse still takes it (readanswer.with_earlier)."""
    found = [{k: c["library_match"].get(k) for k in ("name", "label", "question", "section")} for c in offered_before(plan)]
    return {"offered_before": found} if found else {}


def ask_first(plan: dict, org, settings: dict) -> dict:
    """The question a build in Claude Code waits for: {"ask", "texts", "asked"}. `asked` names this question, this org and this plan:
    the build runs only with it, so a plan, an org, a look or a text that changed since is asked again, and so is a build.wrote
    changed by hand. texts: what the question says becomes of the texts the design does not have, which the build holds itself to."""
    problems = plan_problems(json.loads(json.dumps(plan)), settings.get("edition") or "paid", build_mode(plan), saved_kit=settings.get("saved_kit"))[1]
    if problems:  # nobody is asked about a build that cannot run
        raise BuildError("The plan cannot be built exactly:\n  " + "\n  ".join(problems))
    step("reading the org for the question: the pictures, the form and its theme")
    org, keyed = OneRead(org), {c["key"]: c for c in plan.get("components") or [] if c.get("key")}
    header.brand_images(plan, org)  # a logo or a picture the org does not have stops the build, so it is named before anybody is asked
    info = org.query("SELECT Id, Name, NamespacePrefix, OrganizationType FROM Organization")[0]
    org.prefetch([chatbuild.TEMPLATE, chatbuild.PAGE, chatbuild.SECTION, N + "Form_Component__c", N + "Form_Component_Field__c", *(obj for _, obj, _ in written_fields(plan, keyed, Names(org)))])
    template_id = (plan.get("build") or {}).get("template_id")
    rows = org.query(f"SELECT Id, {N}Theme__c, {N}Style_Overrides__c FROM {N}Form_Template__c WHERE Id = '{template_id}'") if template_id else []
    row = rows[0] if rows else None
    check_theme(plan, str(row.get(N + "Theme__c") or "") if row else None, org)  # what the question says rests on the theme the form wears
    plan.setdefault("build", {})["org_style"] = brandstyles.read_org_style(org, info["Id"])  # issue 556: what the form saves rests on it
    where = settings.get("org_name") or info.get("Name")
    pages = plan.get("pages") or []
    lines = [f"- Form Template: {(plan.get('template') or {}).get('Name')}"]
    lines += [f"- {chatbuild.page_name(n, p.get('Page_Label__c'))}: " +
              ", ".join(str(s.get("Title__c") or s.get("Header_Title__c") or "untitled") for s in p.get("sections") or []) for n, p in enumerate(pages, 1)]
    verb = "update" if row else "build"
    note = ("The template and its pages are updated, every section is written again, and a page the plan no longer has is deleted." if row
            else "Flow Tool Kit adds a Pre-fill Template for a new form by itself: one Form Submission record.")
    texts = rebuild_texts(plan, org, settings) if row else {}
    reused, form = reused_words(plan, keyed), (plan.get("template") or {}).get("Name")
    twin = not row and org.query(f"SELECT Id FROM {chatbuild.TEMPLATE} WHERE Name = {quoted([form])}")
    ask = with_look(f"{verb.capitalize()} this form in {where}?\n" + "\n".join(lines) + f"\n{note}\nShall I {verb} it in {where}?",
                    ([chatbuild.reused_line(reused)] if reused else []) + ([] if row or (plan.get("template") or {}).get("IsActive__c") is False else [chatbuild.ACTIVE]) + ([chatbuild.another_form_line(form)] if twin else []) + chatbuild.becomes_words(texts) + update_lines(plan, org, settings, texts if row else None)
                    + ([paymentstep.left_off(waits)] if (waits := payment_waits(plan, None, org)) else []) + on_the_form(plan, org, info.get("NamespacePrefix") or None) + brand_lines(plan, row, settings) + look_lines(plan, row, info["Id"], org)
                    + list(settings.get("canvas_changes") or []) + placeholders.before(plan) + library_lines(plan))
    ask = under_first(ask, conversion_lines(plan))
    basis = [ask, info["Id"], {k: v for k, v in plan.items() if k != "build"}, template_id, bool(settings.get("brand_org_wide")),
             (plan.get("build") or {}).get("wrote")]
    answer_to = {"question": {"text": ask}, "namespace_check": {"name": where}, "org": where, "as_planned": plan, "yes_to": yes_to_form(verb, [form], len(pages)),
                 "library": library_named_in(plan), **earlier_offers(plan)}
    return {"ask": ask, "texts": texts, "answer_to": answer_to, "asked": hashlib.sha256(json.dumps(basis, sort_keys=True, default=str).encode()).hexdigest()[:12]}


def canvas_question(plan: dict) -> dict:
    """The canvas's own "Shall I build it in <org>?", as chatbuild.why_not reads a question."""
    read = (plan.get("intake") or {}).get("org_read") or {}
    name = str(read.get("name") or "the org")
    where = name + (f" ({'a sandbox or scratch org' if read.get('sandbox') else 'production'})" if read.get("name") else "")
    return {"question": {"text": f"Shall I build it in {where}?"}, "namespace_check": {"name": name}, "org": where, "as_planned": plan,
            "yes_to": yes_to_form("build", [(plan.get("template") or {}).get("Name")], len(plan.get("pages") or [])), "library": library_named_in(plan), **earlier_offers(plan)}


def header_choice(plan: dict) -> dict:
    template = plan.get("template") or {}
    banner = {**(template.get("banner") or {}), **(plan.get("banner") or {})}
    if plan.get("header") == "metadata" or template.get("FormQualifiedApiName_Header__c"):
        return {"mode": "named", "name": template.get("FormQualifiedApiName_Header__c"), "banner": banner}
    stages = template.get("Stages_Mode__c")
    if stages is None and plan.get("form_type"):
        stages = plan["form_type"] == "long"
    shape = header.shape_of(banner, len(plan.get("pages") or []), stages)
    return {"mode": "packaged" if shape == "overlay" else "created", "shape": shape, "banner": banner}


def map_left_out(run) -> list[str]:
    """The warnings for the Submission Field Map entries a build left out because their question is gone (issue 294), and for
    each choice the Python Form Builder did not take (a required plain checkbox)."""
    gone = ["The submission map leaves out these fields, because their section no longer asks them: " + "; ".join(dict.fromkeys(run.map_left_out))
            + ". Take them out of form_template_mapping in plan.json too."] if run.map_left_out else []
    return gone + list(dict.fromkeys(run.builder_notes))


def build_record(plan: dict) -> None:
    """The plan's `build` is what a build writes into it, an object, or nothing (issue 274): a hand-made one of another kind stops here, with
    nothing read or written, never part way through."""
    if "build" in plan and not isinstance(plan["build"], dict):
        raise BuildError(f"The plan's build is {type(plan['build']).__name__} {json.dumps(plan['build'], default=str)[:60]}, and a build writes an object there "
                         "(its form's Id, its names and what it wrote). Take it out of a hand-made plan, or put back the one the last build wrote. Nothing was read or written.")


READ_ON = ("run these reads in one message, as parallel tool calls, save each answer whole in a file of its own, as it came, in one folder (org-rows/<its key>.json; one the app saved as a file already is copied there with cp, never typed again), and run the dry run again with --chat --org-rows <that folder>; "
           "repeat while it prints reads. Nothing is asked or sent before they are all in")


def build(plan: dict, org=None, dry_run: bool = False, settings: dict | None = None, out_dir: pathlib.Path | None = None,
          on_template=None, refresh_headers: bool = False, missing_fields=None, leave_out_new_fields: bool = False,
          asset_rows: list | None = None, chat: dict | None = None, resume: dict | None = None, asked_texts: dict | None = None,
          to_ask: bool = False) -> dict:
    """to_ask (a real build's question, issue 701): everything is read as for the build, and the records it would write come back with nothing written.
    missing_fields (records mode, a dry run): the plan's proposed new fields the org does not have yet, which chat
    found through its connector. Every field has a home before chat creates a Form Template, so the build stops with the
    fields and the question to ask (NewFieldsNeedAHome) and writes nothing.
    chat (a dry run): the rows chat read through its connector, by key ({} on the first run). The report holds the reads
    still to run, or the one question and the ordered single requests chatbuild.py gives out.
    resume (with chat): the requests file of a build another chat started. Only its template's Id is taken from it, and only to be
    read in the org; the requests, what is done and the question all come from the plan and the org's reads.
    asked_texts (a real build): what its question said becomes of the texts the design does not have (ask_first's texts). The build reads
    them again, before its first write and before the form's, and stops (AskedAgain) when they are not what was asked.
    The plan's own build record is checked first (build_record).
    leave_out_new_fields (records mode, Claude Code only): the person chose a draft without the questions whose new fields
    the org lacks. Without it the build stops before writing anything and hands back the one ask (NewFieldsNeeded)."""
    build_record(plan)
    apiname.mend_plan(plan)
    settings = settings or {"edition": "paid", "audiences": [], "brand_kit": None}
    started = time.time()
    out_dir = out_dir or pathlib.Path.cwd()
    names = Names(None if dry_run else org)
    edition = settings.get("edition") or "paid"
    build_info = plan.setdefault("build", {})
    if dry_run and chat is None:
        build_info.pop("org_style", None)  # issue 556: a dry run reads no org, so what an earlier read found is not known now
    if not build_info.get("prefix"):
        build_info["prefix"] = formnames.default_family(settings.get("org_name") or (plan.get("emails") or {}).get("letterhead", {}).get("org"),
                                                        (plan.get("template") or {}).get("Name"))
    try:
        formnames.check_family(build_info["prefix"])
    except ValueError:  # the family the person asked for is never changed without their yes
        raise BuildError("Not built. " + formnames.family_stop(build_info["prefix"], settings.get("org_name")))
    mode = build_mode(plan)
    specialist_gate(plan, mode)
    suggestion_gate(plan, out_dir)
    reader = chatbuild.RowsOrg(chat) if chat is not None and dry_run else None
    if reader is not None:
        reader.library = settings.get("library")
        reader.facts = None if reader.library else orgfacts.load(out_dir, settings.get("answered_file"))
        names, mode = Names(reader), chat_mode(plan, mode)
    run = Build(plan, names, edition, mode)
    run.chat = reader is not None
    run.resuming = run.chat and resume is not None
    if run.chat and build_info.get("chat_unfinished") is True and build_info.get("template_id"):
        run.resuming = True  # this plan's own new form, stopped before every record was sent: its first page may be there still, not filled
    if run.resuming and resume is not None and not build_info.get("template_id") and chatbuild.RECORD_ID.match(str((resume.get("ids") or {}).get("template") or "")):
        build_info["template_id"] = resume["ids"]["template"]
    report = {"created": {}, "updated": {}, "deleted": {}, "warnings": [], "setup": [], "handoffs": [], "edition": edition, "build_mode": mode}
    if settings.get("not_held"):
        report["warnings"].append(f"intake.org_id {settings['not_held']} is not in flow-tool-kit.json, so nothing saved for another org is used for it "
                                  f"(edition, audiences, name prefix, catalog): built as the {edition} edition with no brand kit. Run ftk-start for "
                                  "this org, or correct intake.org_id.")
    elif not settings.get("known"):
        report["warnings"].append(f"No project config for this org (flow-tool-kit.json): built as the {edition} edition with no brand kit. Run ftk-start first to record the org's answers.")

    components, problems, warnings, planned = plan_problems(plan, edition, mode, saved_kit=settings.get("saved_kit"))
    report["warnings"] += warnings
    proposed = {bare_field(f["field"]): f"{obj}.{f['field']}" for obj, f in newfields.new_fields(plan)}
    if newfields.global_values(plan):
        report["global_values"] = global_value_lines(plan)
    if missing_fields and mode == "records":
        wanted = {bare_field(str(x).split(".")[-1]) for x in missing_fields if str(x).strip()}
        problems += [f"--missing-fields names {x}, which the plan does not propose as a new field (new_field); a field the plan "
                     "uses as existing must be in the org" for x in sorted(wanted - set(proposed))]
        run.pending = wanted & set(proposed)
    elif missing_fields:
        report["warnings"].append("--missing-fields is for records mode; in metadata mode create the new fields first (newfields.py)")
    if problems:
        raise BuildError("The plan cannot be built exactly:\n  " + "\n  ".join(problems))
    if run.pending and not leave_out_new_fields:
        raise NewFieldsNeedAHome(plan, run.pending)
    if run.pending:
        planned = plan_problems(plan, edition, mode, run.pending, settings.get("saved_kit"))[3]
    report["rules"] = planned
    facts = None
    if reader is not None:
        facts = chat_facts(plan, components, run, reader, settings)
        if reader.needs:
            return {"build_mode": mode, "reads": reader.needs, "next": READ_ON}
        facts["look"] = brand_lines(plan, facts["template"][0] if facts.get("template") else None, settings) + (facts.get("look") or [])
        on_now = bool(facts["template"] and facts["template"][0].get(N + "Send_Confirmation__c")) if facts.get("template") else False
        facts["promised"] = respondenttexts.settle_promise(plan, on_now, source_words(plan, out_dir))
        settings = {**(settings or {}), "canvas_changes": [*((settings or {}).get("canvas_changes") or []), *formchange.news(plan, facts["promised"])]}
    if mode == "records" and not run.chat:
        mark_records_mode(components, run, report)

    template = plan.get("template") or {}
    template_fields, notes = template_words(plan, names)
    report["warnings"] += notes
    template_fields.setdefault(N + "IsActive__c", True)  # an inactive draft previews as Not Available
    if not build_info.get("template_id"):  # a new form wears the theme it was drawn with, whatever the org gives new forms
        theme_field = names.record_key(N + "Form_Template__c", "Theme__c", optional=True)
        if theme_field:
            template_fields.setdefault(theme_field, headings.DEFAULT_THEME)
    template_fields["Name"] = run.form
    key = plan_key(plan)
    payment = plan.get("payment") or {}
    if payment:
        run.payment_waits = payment_waits(plan, run, org)  # never required while nothing on the form gives its amount (issue 712)
        template_fields[N + "Payment_Required__c"] = paymentstep.required(payment) and not run.payment_waits
        if run.payment_waits and mode != "records":  # records mode says it in its follow-ups
            report["warnings"].append(paymentstep.left_off(run.payment_waits))
        template_fields[N + "Payment_Conditions__c"] = run.rule_json(payment["condition"]) if payment.get("condition") else None
    if plan.get("url_parameters"):
        template_fields[N + "URL_Parameter_Mapping__c"] = json.dumps([{"param": p["param"], "field": names.field(N + "Form_Submission__c", p["field"])}
                                                                       for p in plan["url_parameters"]])
    flow = prefill_flow(plan)
    if flow and "Prefill_Flow_Api_Name__c" not in template:
        resolved = names.record_key(N + "Form_Template__c", "Prefill_Flow_Api_Name__c")
        if resolved:
            template_fields[resolved] = flow
    if flow or section_tags(plan):
        report["prefill"] = {"flow": flow, "section_tags": section_tags(plan)}
    if formlabels.wanted(plan):
        report["form_labels"] = {"tokens": formlabels.tokens(plan), "defined": sorted(formlabels.entries(plan))}
    head = header_choice(plan)
    # The logo, banner and tile: each Asset File looked up, so its name carries its own prefix, or a link used as given
    # In chat a picture the org lacks is left off, and the report ends with the words to upload and assign it (issue 410)
    assets, report["brand_images"], notes = header.brand_images(plan, reader if run.chat else None if dry_run else org, asset_rows,
                                                                settings.get("asset_namespace"), bool(run.chat))
    if run.chat:
        report["picture_files"] = {p["role"]: str((out_dir or pathlib.Path.cwd()) / plan["images"][p["role"]])
                                   for p in header.to_upload(plan, report["brand_images"], run.form)
                                   if p["do"] == "upload" and (plan.get("images") or {}).get(p["role"])}
    report["warnings"] += notes
    banner_words(plan, assets, names, template_fields)

    if assets.get("tile") and "Form_Tile_Image__c" not in template:
        template_fields[N + "Form_Tile_Image__c"] = header.image_address(assets["tile"])

    # Record components this plan owns: promoted shared components and new shared ones (created when missing), extend copies
    def owned_specs() -> list[dict]:
        specs = []
        for c in components.values():
            if built_shape(c, mode) != "record":
                continue  # JSON goes on the section; a metadata component is written and deployed by build-form-component
            if c.get("decision") == "shared-record" or (c.get("decision") == "shared-new" and c["name"] not in run.kinds):
                design = c.get("section") or next((s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == c["key"]), {})
                _, body = run.component_json(design, c, c["name"], "Shared component")
                specs.append({"name": c["name"], "json": body, "kind": "shared"})
            elif c.get("decision") == "form-only":
                design = next((s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == c["key"]), {})
                name = owned_name(c, run.family, run.form_ids)
                _, body = run.component_json(design, c, name)
                specs.append({"name": name, "json": body, "kind": "one-off"})
        return specs

    def extend_specs() -> list[dict]:
        specs = []
        for c in components.values():
            if c.get("decision") == "extend" and built_shape(c, mode) == "record":
                section = next((s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == c["key"]), {})
                specs.append(run.extend_json(c, section))
        return specs

    def records() -> tuple[list, list]:
        pages, sections = [], []
        for page_index, page in enumerate(plan.get("pages") or []):
            record = page_words(page, page_index, key, names, plan)
            page_key = record[N + "ExternalId__c"]
            if page.get("condition") and run.keeps_rule(page["condition"], "page", f"page {page.get('Page_Label__c')}"):
                record[N + "Conditional_Logic__c"] = run.rule_json(page["condition"])
            pages.append(record)
            # issue 630: a missing custom component with no questions of its own is left out, found by its place, never its title
            kept = [(section_place(page_index, n), s) for n, s in enumerate(page.get("sections") or [])
                    if not (run.chat and section_place(page_index, n) in run.parts_left_out)]
            for section_index, (place, section) in enumerate(kept):
                sections.append((page_key, run.section_record(section, components, page_key, section_index, place)))
        return pages, sections

    if dry_run:
        for c in components.values():
            if c.get("decision") == "extend" and c.get("design_file"):
                run.designs[c["name"]] = json.loads((out_dir / c["design_file"]).read_text())
        specs = [] if run.chat else owned_specs()
        try:
            specs += [] if run.chat else extend_specs()
        except BuildError as error:
            report["warnings"].append(f"{error} (a dry run cannot read the org; the extend copy is made on a real build)")
        if run.chat:
            head = {**head, **chat_header(head, run.banner_there, report)}
        if head["mode"] == "created":
            name, body = header.component_json(head["shape"])
            specs.append({"name": name, "json": body, "kind": "header"})
            template_fields[N + "FormQualifiedApiName_Header__c"] = recordcomponents.versioned_name(name, "record")
        elif head["mode"] == "packaged":
            template_fields[N + "FormQualifiedApiName_Header__c"] = N + header.PACKAGED
        else:
            template_fields[N + "FormQualifiedApiName_Header__c"] = head["name"]
        report["header"] = {k: v for k, v in head.items() if k != "banner"}
        pages, sections = records()
        report["warnings"] += map_left_out(run)
        planned_tokens = brandstyles.form_tokens(plan)  # issue 540: only the styles asked for
        candidates, template_only = brandstyles.split(planned_tokens, settings.get("brand_org_wide"))
        report["styles"] = {"org_wide_candidates": candidates, "template_only": template_only,
                            "note": ("A real build reads the org's Form Style defaults and adds only blank brand values there. " if candidates else "") +
                                    (brandlook.INHERITS if not planned_tokens else "Without an org, every asked value is on this template's Style Overrides.")}
        tokens = {**planned_tokens, **json.loads(template_fields.get(N + "Style_Overrides__c") or "{}")}
        if tokens:
            template_fields[N + "Style_Overrides__c"] = json.dumps(tokens)
        elif build_info.get("template_id"):
            template_fields[N + "Style_Overrides__c"] = None  # a rebuild takes off what an earlier build saved (its question says so)
        for asset_key, field in (("logo", "Logo_Override__c"), ("logo_alt", "Logo_Alt_Text_Override__c")):
            if assets.get(asset_key):
                template_fields[N + field] = assets[asset_key]
        if run.chat:
            return chat_report(plan, components, run, report, template_fields, pages, sections, facts, key, settings, proposed)
        report["before_you_share_it"] = CHECK_IT
        if build_info.get("template_id"):
            report["empties"] = may_become(template_fields, pages, build_info.get("wrote"))
        report["components_to_create"] = [{"name": s["name"], "kind": s["kind"], "json": s["json"]} for s in specs]
        report["not_built"] = run.not_built
        report["handoffs"] = handoffs(plan, components, run)
        if mode == "records":
            report["left_out"] = run.left_out
            report.update(completeness(run))
            report["follow_ups"] = follow_ups(plan, components, run, template_fields, report["handoffs"], proposed, dry_run=True)
        return {"template": template_fields, "pages": pages, "sections": [dict(s, page_key=k) for k, s in sections], **report}

    # ---- a real build: read the org, create components, then write the template
    build_info.pop("chat_unfinished", None)
    for c in components.values():
        if c.get("built_shape") == "json":
            c.pop("built_shape")  # chat built it into its section; this build makes the component
    step("reading the org: Form Template, its theme and the form's objects and fields")
    info = org.query("SELECT Id, Name, NamespacePrefix, OrganizationType FROM Organization")[0]
    report["org"] = {"name": info.get("Name"), "namespace": info.get("NamespacePrefix") or None}
    template_object = N + "Form_Template__c"
    org.prefetch([template_object, N + "Form_Component_Field__c", *(obj for _, obj, _ in written_fields(plan, components, names))])
    template_known = org.fields(template_object)
    if not template_known:
        raise BuildError("Form Template is not visible in this org: is Flow Tool Kit installed, and does this user have Form Builder (Administrator)?")
    stored = org.query(f"SELECT Id, {N}Theme__c FROM {template_object} WHERE Id = '{build_info['template_id']}'") if build_info.get("template_id") else []
    check_theme(plan, str(stored[0].get(N + "Theme__c") or "") if stored else None, org)
    has_logo_fields = N + "Logo__c" in template_known
    field_keys = org.fields(N + "Form_Component_Field__c")
    run.long_text = not field_keys or N + "customLabelLong__c" in field_keys  # unreadable: assume a current release
    brand_color_field = header.BRAND_COLOR_FIELD in template_known

    # Objects and fields: the renderer silently draws nothing for an unknown object or field, so every one is checked
    missing_objects, missing_fields, new_fields, choices = set(), [], [], []
    for where, obj, f in written_fields(plan, components, names):
        if not org.fields(obj):
            missing_objects.add(obj)
        elif not names.exists(obj, f["field"]):
            (new_fields if f.get("new_field") else missing_fields).append(f"{obj}.{f['field']}")
        elif picklists.is_choice(f):
            choices.append((where, obj, names.field(obj, f["field"]), f))
    if missing_objects:
        raise BuildError(f"Objects not in this org: {sorted(missing_objects)}. Package objects carry the FlowToolKit__ namespace; "
                         "the org's own keep their names (Form_Submission__c in the plan becomes FlowToolKit__Form_Submission__c).")
    hidden = in_org(org, sorted(set(new_fields + missing_fields))) if new_fields or missing_fields else set()
    no_access = {bare_field(newfields.called(plan, x)) for x in new_fields if x in hidden}
    if no_access and all(x in hidden for x in new_fields):
        raise BuildError("Nothing was written. " + no_access_text(plan, no_access))
    if new_fields and mode == "records":
        # Drafts are complete: the build never drops a question on its own. It stops here, before anything is written, with the
        # one ask for the fields; only the person's choice of a draft without them (leave_out_new_fields) builds one
        missing = {bare_field(newfields.called(plan, name)) for name in new_fields}
        if not leave_out_new_fields:
            unanswered = newfields.meaning_problems(plan, settings.get("catalog"), missing - no_access)[1]
            if unanswered:  # the one ask holds only fields that passed the meaning check
                raise BuildError("Nothing was written. " + newfields.meaning_stop(unanswered))
            raise NewFieldsNeeded(plan, missing - no_access, no_access)
        run.pending = {bare_field(x.rsplit(".", 1)[-1]) for x in missing}
        report["rules"] = planned = plan_problems(plan, edition, mode, run.pending, settings.get("saved_kit"))[3]
    elif new_fields:
        raise BuildError((no_access_text(plan, no_access) + "\n" if no_access else "") + "The plan's new fields are not in the org yet: " +
                         ", ".join(sorted({x for x in new_fields if x not in hidden})) + ". Create them first: "
                         "python3 scripts/newfields.py <plan.json> --out <project-dir>, then deploy what it writes (Claude Code).")
    if missing_fields:
        seen, gone = sorted({x for x in missing_fields if x in hidden}), sorted({x for x in missing_fields if x not in hidden})
        raise BuildError(" ".join(
            ([f"Fields the plan names are in the org, but this user has no access to them: {', '.join(seen)}. Assign a permission set that "
              "grants Read and Edit on them, then build again."] if seen else []) +
            ([f"Fields the plan names are not in this org: {', '.join(gone)}."] if gone else [])))
    if choices:
        step(f"reading the picklist values of {len(choices)} choice question{'s' if len(choices) != 1 else ''}, one read per object")
    run.picklist_gaps = check_picklists(org, choices, (plan.get("intake") or {}).get("record_type"), report)
    misfits =[g for g in run.picklist_gaps if g["shows_all"] and g["offered"]]
    if misfits:
        raise BuildError("Not built: these questions' choices do not fit their field, so the form would show the field's own values:\n  " +
                         "\n  ".join(f"{g['where']}: {g['field']} offers {', '.join(g['offered'][:6])}{' and more' if len(g['offered']) > 6 else ''}, "
                                     f"and none of the planned {', '.join(g['missing'])}" +
                                     (f" (the org stores {', '.join(f'{v!r} as {w!r}' for v, w in g['stored_as'].items())}: write each option "
                                      "as {value, label})" if g["stored_as"] else "") for g in misfits) +
                         "\nUse a field whose values are the planned ones, or a new field, then draw and build again.")

    step("checking the conversion values, section tags, prefill flow and Form Labels")
    gaps = conversion_value_gaps(org, template)
    if gaps:
        raise BuildError("The Form Template's conversion values are not offered by this org: " + "; ".join(gaps) + ". In an NPSP or Nonprofit Cloud "
                         "org the Flow Tool Kit extension's install plan adds them (and the Conversion Rules dependencies) on a first install: install "
                         "or re-run it, never add a value by hand (../../shared/standards/org-types-and-households.md, section 2). In another org, "
                         "check the value's spelling and the Conversion Type that offers it.")

    # Section Tags: a restricted picklist sharing the Data Conversion Tag(s) value set, so each tag must be a value there
    tags = section_tags(plan)
    if tags:
        allowed = org.picklist_values(SECTION, N + "Section_Tag__c")
        if allowed is None:
            raise BuildError("This org's Flow Tool Kit has no Section Tag on Form Template Page Section: upgrade it, or take section_tag out of the plan.")
        absent = [t for t in tags if t not in allowed]
        if absent and mode == "records":
            run.untagged = set(absent)
        elif absent:
            raise BuildError(f"Section Tags not in this org's Data Conversion Tag(s) values: {', '.join(absent)}. Section Tag is a restricted picklist "
                             "sharing that value set: add each value in Setup, Picklist Value Sets, Data Conversion Tag(s), then build again.")
    flow = prefill_flow(plan)
    if flow:
        run.prefill_state = prefill_flow_state(org, flow)
        report["prefill"]["flow_state"] = run.prefill_state

    # Form Labels: every {{$Label.X}} the copy uses must be a Form Label in the org, or one the plan defines to deploy
    try:
        lacking, undefined = formlabels.missing(org, plan)
    except BuildError as error:
        lacking, undefined = {}, []
        report["warnings"].append(f"The Form Labels could not be read ({str(error)[:160]}); check each token in the plan has a Form Label.")
    if undefined:
        raise BuildError("The plan's words use Form Labels that neither this org nor the plan's form_labels has: " + ", ".join(undefined) +
                         ". Add each to form_labels with its value (and translations), or take the token out; a missing label shows as nothing.")
    if lacking and mode == "records":
        run.labels_pending = lacking
    elif lacking:
        raise BuildError("Form Labels the plan defines are not in this org yet: " + ", ".join(
            f"{name} ({', '.join(langs)})" if langs else name for name, langs in sorted(lacking.items())) +
                         ". Create them first: python3 scripts/formlabels.py <plan.json> --out <project-dir>, then deploy what it writes (Claude Code).")

    # Components: what each referenced name is, the designs extend copies, then create everything the plan owns
    referenced = [c["name"] for c in components.values() if c.get("decision") in ("reuse", "update", "shared-new", "extend") and c.get("name")]
    as_metadata = {c["key"]: owned_name(c, run.family, run.form_ids) for c in components.values()
                   if c.get("decision") in OWNED and built_shape(c, mode) == "metadata"}
    step("reading the components the form uses")
    run.kinds.update(recordcomponents.component_kinds(org, referenced + list(as_metadata.values())))
    waiting = [f"{key} ({name})" for key, name in as_metadata.items() if run.kinds.get(name, ("",))[0] != "metadata"]
    if waiting:
        raise BuildError("The plan builds these as metadata components, which build-template does not deploy: " + ", ".join(waiting) +
                         ". build-form-component writes and deploys them: on Flow Tool Kit 5.10 or later through Builder Request "
                         "(builderrequest.py deploy-form --plan, which records the name the org gives it), else component.py cmt, "
                         "sf project deploy start, then Reset Form Cache. Build them first, or answer record or JSON for them, "
                         "then run the build again.")
    for c in components.values():
        if c.get("decision") in ("reuse", "update") and c.get("name") not in run.kinds:
            raise BuildError(f"component {c['key']}: {c['name']} is not in this org's Form Components. Check the name (org-catalog), or answer form-only.")
        if c.get("decision") == "update":
            stored = recordcomponents.component_design(org, c["name"])
            if stored is not None:
                have = {formchoices.field_name(f).replace(STAR, N).removeprefix(N) for sec in next((v for k, v in stored.items() if k.endswith("sections__r")), []) or []
                        for f in next((v for k, v in sec.items() if k.endswith("fields__r")), []) or []}
                section = next((x for p in plan.get("pages") or [] for x in p.get("sections") or [] if x.get("component") == c["key"]), {})
                waiting = [f["field"] for f in section.get("fields") or [] if f.get("field") and f["field"].replace(STAR, N).removeprefix(N) not in have]
                if waiting:
                    report["warnings"].append(f"component {c['key']}: {c['name']} does not have {', '.join(waiting)} yet. Run build-form-component's "
                                              "approved update first, then rebuild; until then the section shows the component as it is.")
        if c.get("decision") == "shared-new" and c.get("name") in run.kinds:
            section = next((s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == c["key"]), {})
            if any(f.get("condition") for f in section.get("fields") or []):
                raise BuildError(f"component {c['key']}: {c['name']} already exists, so a rule on one of its fields cannot be added from this plan; "
                                 "put the rule on the section")
        if c.get("decision") == "extend":
            run.designs[c["name"]] = (json.loads((out_dir / c["design_file"]).read_text()) if c.get("design_file")
                                      else recordcomponents.component_design(org, c["name"]))
        if c.get("decision") == "reuse" and edition == "paid" and (c.get("object") or "Form_Submission__c").replace(N, "") != "Form_Submission__c":
            design = recordcomponents.component_design(org, c["name"]) or {}
            if not any(k.endswith("Submission_Field_Map__c") and v for k, v in design.items()):
                report["warnings"].append(f"component {c['key']}: {c['name']} has no Form Template Mapping, so nothing it collects reaches the submission. "
                                          "Map it in Form Builder (Form Template Mapping tab), or answer extend.")
    specs = owned_specs() + extend_specs()
    row_forms = [name for name in table_row_forms(plan) if name not in run.kinds]
    if row_forms:
        step("reading the row forms the Tables name")
        run.kinds.update(recordcomponents.component_kinds(org, row_forms))
    row_form_gate(plan, run.kinds, [s["name"] for s in specs])
    head_name = None
    # Flow Tool Kit 5.3 has no Logo fields on Form Template (5.4): the logo goes on the banner's own logo image setting,
    # in a header named after the logo. The packaged Overlay header cannot carry it, so an Overlay form gets its own too.
    # Before 5.3 no record component can be made, so the packaged header stays and the banner has no logo, as before.
    banner_logo = None
    if not has_logo_fields and assets.get("logo") and head["mode"] != "named" and recordcomponents.import_available(org):
        banner_logo = {"asset": assets["logo"], "alt": assets.get("logo_alt")}
    if banner_logo and head["mode"] == "packaged":
        head["mode"] = "created"
    if head["mode"] == "packaged":
        found = org.query(f"SELECT QualifiedApiName FROM {N}Form__mdt WHERE DeveloperName = '{header.PACKAGED}'")
        if found:
            head_name = found[0]["QualifiedApiName"]
        else:
            head["mode"] = "created"  # an older Flow Tool Kit with no packaged Banner header: create the Overlay one too
    if head["mode"] == "created":
        name, body = header.component_json(head["shape"], has_logo_fields, brand_color_field, banner_logo)
        existing = recordcomponents.component_kinds(org, [name]).get(name)
        if existing and existing[0] == "record" and not refresh_headers:
            run.kinds[name] = existing
            report["header_reused"] = True
        else:
            specs.append({"name": name, "json": body, "kind": "header"})
        head_name = recordcomponents.versioned_name(name, "record")
    elif head["mode"] == "named":
        rows = org.query(f"SELECT Form_Object__r.QualifiedApiName FROM {N}Form__mdt WHERE QualifiedApiName = '{head['name']}'")
        on = rows[0].get("Form_Object__r", {}).get("QualifiedApiName", "") if rows else ""
        if rows and not on.endswith("Form_Template"):
            raise BuildError(f"Header {head['name']} is built on {on}, not Form Template: the Header/Footer tab lists only Form Template "
                             "forms and clears any other the first time someone opens it. Rebuild it on Form Template.")
        head_name = head["name"]
    template_fields[N + "FormQualifiedApiName_Header__c"] = head_name
    report["header"] = {"mode": head["mode"], "shape": head.get("shape"), "component": head_name}
    brand = brandstyles.form_tokens(plan).get(brandstyles.PRIMARY)  # issue 540: an asked brand only; otherwise the header follows the org
    if brand_color_field and brand:
        template_fields.setdefault(header.BRAND_COLOR_FIELD, brand)

    if specs and not recordcomponents.import_available(org):
        # Flow Tool Kit before 5.3 cannot create record components. The header is a nicety the template can live without;
        # a shared or extended component is the design itself, so that stops the build.
        if any(s["kind"] != "header" for s in specs):
            raise BuildError("This org's Flow Tool Kit cannot create record components (FormComponentImport arrived in 5.3): "
                             f"{', '.join(s['name'] for s in specs if s['kind'] != 'header')}. Upgrade Flow Tool Kit, or answer form-only for those sections.")
        specs = []
        template_fields.pop(N + "FormQualifiedApiName_Header__c", None)
        report["header"] = {"mode": "org default", "shape": head.get("shape"), "component": None}
        report["warnings"].append(f"This org's Flow Tool Kit cannot create the {head.get('shape')} Banner header (record components arrived in 5.3), "
                                  "so the template keeps the header the org gives new templates. Upgrade Flow Tool Kit and rebuild for the planned banner.")

    def dressed(overrides: dict, logo_fields: dict) -> None:
        planned_overrides = json.loads(template_fields.get(N + "Style_Overrides__c") or "{}")
        if overrides or planned_overrides:
            template_fields[N + "Style_Overrides__c"] = json.dumps({**overrides, **planned_overrides})
        elif build_info.get("template_id"):
            template_fields[N + "Style_Overrides__c"] = None  # issue 540: a rebuild takes off what an earlier build saved (its question says so)
        template_fields.update({N + field: value for field, value in logo_fields.items()})

    if to_ask:
        run.kinds.update({**{s["name"]: ("record", None) for s in specs}, **recordcomponents.component_kinds(org, [s["name"] for s in specs])})
        dressed(brandstyles.form_tokens_saved(org, brandstyles.form_tokens(plan), settings.get("brand_org_wide")),
                brandstyles.form_logo(org, {"logo": assets.get("logo"), "logoAlt": assets.get("logo_alt")}, settings.get("brand_org_wide"), has_logo_fields))
        pages, sections = records()
        _, template_fields, pages = texts_now(build_info["template_id"], template_fields, pages, build_info.get("wrote"), org)
        return {"template": template_fields, "pages": pages, "sections": sections, "specs": specs, "components": components}
    if asked_texts is not None and chatbuild.becomes_words(rebuild_texts(plan, org, settings) if stored else {}) != chatbuild.becomes_words(asked_texts):
        raise AskedAgain([])  # the last look before the first write
    if specs:
        step(f"creating {len(specs)} component{'s' if len(specs) != 1 else ''}")
        try:
            created = recordcomponents.create_components(org, specs, "" if info.get("NamespacePrefix") == "FlowToolKit" else "FlowToolKit.")
        except RuntimeError as error:
            raise BuildError(str(error))
        for name, row in created.items():
            run.kinds[name] = ("record", row["id"])
        report["components"] = {name: {"id": row["id"], "rules": row["rules"], "kind": next(s["kind"] for s in specs if s["name"] == name)}
                                for name, row in created.items()}

    logo_on_banner = bool(banner_logo and head["mode"] == "created" and template_fields.get(N + "FormQualifiedApiName_Header__c"))
    if logo_on_banner:
        report["header"]["logo"] = "on the banner"
        report["warnings"].append(f"This org's Flow Tool Kit predates the Logo fields on Form Template (5.4), so the logo is set on the banner "
                                  f"header itself ({head_name}, shared by every template with this logo). After upgrading, rebuild: the "
                                  "template then takes its Logo Override or the org Default Logo.")
    elif not has_logo_fields:
        report["warnings"].append("This org's Flow Tool Kit predates the Logo fields: the banner shows no logo until Flow Tool Kit is upgraded.")
    overrides, logo_fields = brandstyles.apply(org, brandstyles.form_tokens(plan), {"logo": assets.get("logo"), "logoAlt": assets.get("logo_alt")},
                                               settings.get("brand_org_wide"), report, out_dir, has_logo_fields, logo_on_banner)
    dressed(overrides, logo_fields)
    if not brandstyles.form_tokens(plan):
        report.setdefault("styles", {})["note"] = brandlook.INHERITS
    if names.unknown:
        raise BuildError("Plan keys that are not fields in this org: " + ", ".join(sorted(set(names.unknown))) +
                         ". A Flow Tool Kit field the org lacks means an older release: upgrade it, or take the key out of the plan.")
    if names.missing_optional:
        report["warnings"].append("This org's Flow Tool Kit has no " + ", ".join(sorted(set(names.missing_optional))) +
                                  " on Form Template, so the build left them out; upgrade Flow Tool Kit to use them.")
    pages, sections = records()
    if run.cut_text:
        report["warnings"].append("This org's Flow Tool Kit has no long label, help text or placeholder fields, so wording past 255 characters "
                                  "was cut: " + "; ".join(dict.fromkeys(run.cut_text)) + ". Upgrade Flow Tool Kit and rebuild for the whole text.")
    report["warnings"] += map_left_out(run)

    template_id = build_info.get("template_id")
    prefill_field = N + "Prefill_Template__c" if N + "Prefill_Template__c" in template_known else None
    found = org.query(f"SELECT Id{', ' + prefill_field if prefill_field else ''} FROM {template_object} WHERE Id = '{template_id}'") if template_id else []
    if template_id and not found:
        template_id = None  # gone: this one is new, so it wears the theme it was drawn with
        if N + "Theme__c" in template_known:
            template_fields.setdefault(N + "Theme__c", headings.DEFAULT_THEME)
        # The template this plan built is gone: its Pre-fill Template, which nothing else uses, goes with it
        gone = build_info.pop("prefill_template_id", None)
        if gone and remove_prefill(org, gone):
            report["deleted"]["prefill_template"] = 1
    lines: dict = {}
    if template_id:
        lines, template_fields, pages = texts_now(template_id, template_fields, pages, build_info.get("wrote"), org)
        if asked_texts is not None and any(set(lines[x]) - set(asked_texts.get(x) or ()) for x in lines):
            # A text changed while the components were written. One that is gone, or that the form now gets after all, needs no yes
            raise AskedAgain([f"the component {name}" for name in report.get("components") or {}]
                             + (["your org's style defaults"] if report["styles"].get("added_org_wide") else []))
    report["empties"] = chatbuild.becomes_words(lines)
    prefill_before = found[0].get(prefill_field) if found and prefill_field else None
    created_now, new_prefill = False, None
    step(f"writing the template, its {len(pages)} page{'s' if len(pages) != 1 else ''} and {len(sections)} section{'s' if len(sections) != 1 else ''}")
    try:
        if template_id:
            org.save("PATCH", [{"attributes": {"type": template_object}, "Id": template_id, **chatbuild.storable_record(template_object, template_fields)}])
            report["updated"]["template"] = 1
        else:
            template_id = org.save("POST", [{"attributes": {"type": template_object}, **chatbuild.storable_record(template_object, template_fields)}])[0]
            created_now = True
            report["created"]["template"] = 1
        if prefill_field and prefill_field not in template_fields:
            # The package gives a template with no Pre-fill Template a new one (a Form Submission) on every save
            prefill_after = (org.query(f"SELECT Id, {prefill_field} FROM {template_object} WHERE Id = '{template_id}'") or [{}])[0].get(prefill_field)
            if prefill_after and prefill_after != prefill_before:
                new_prefill = prefill_after
                report["created"]["prefill_template"] = 1
        written = write_pages_and_sections(org, template_id, pages, sections, report)
        report["rules_built"] = count_rules(org, template_id, report.get("components") or {}, run.kinds)
        if report["rules_built"] != planned:
            raise BuildError(f"Conditional rules in the org {report['rules_built']} differ from the plan {planned}")
    except OrgTimeout as error:  # the org is not answering, so nothing is deleted or sent again: what is there is said, and where it opens
        opens = open_it(org, template_object, template_id, template_fields.get("Name"))
        raise OrgTimeout(f"{error} " + (f"The new template {template_id} is in the org, not finished: delete it in Form Builder before you build again. {opens}"
                                        if created_now else f"The template {template_id} may be partly rebuilt: run the build again once the org answers. {opens}")) from None
    except BuildError as error:
        if created_now:
            org.delete([template_id])  # pages and sections go with it
            if new_prefill:
                remove_prefill(org, new_prefill)
            raise BuildError(f"{error}\nThe new template was deleted, with its Pre-fill Template, so no half-built template is left. "
                             "Fix the problem and run the build again.")
        raise BuildError(f"{error}\nThe template {template_id} may be partly rebuilt: fix the problem and run the build again; never patch it by hand. "
                         + open_it(org, template_object, template_id, template_fields.get("Name")))
    if new_prefill:
        build_info["prefill_template_id"] = new_prefill
    build_info["told"] = formchange.told_of([*header.picture_lines(plan), *(settings.get("promised") or [])])
    build_info["wrote"] = {template_id: {"of": "template", "texts": chatbuild.texts_in(chatbuild.TEMPLATE, template_fields)}, **written}
    if on_template:
        on_template(template_id, key)
    report["template_id"] = template_id
    report["open_it"] = open_it(org, template_object, template_id, template_fields.get("Name"))  # never the bare Id alone (issue 436)
    if build_info.get("prefill_template_id"):
        report["prefill_template_id"] = build_info["prefill_template_id"]
    report["not_built"] = run.not_built
    report["record_components"] = sorted(name for name, (kind, _) in run.kinds.items() if kind == "record")
    used = {*report["record_components"], str(head_name or "").removesuffix("_v0")} - {""}
    step("checking what the form still needs: active components, guest access, setup")
    report["inactive_components"] =recordcomponents.inactive(org, used) if used else []
    if report["inactive_components"]:
        report["warnings"].append("Not active, so a guest cannot see them (Form Load Error, \"Form Name is Not Valid\"): "
                                  f"{', '.join(report['inactive_components'])}. Ask before changing one, because other templates may use it: "
                                  "turn on Active on its Form Component record, or for a Banner header build again with --refresh-headers, "
                                  "which rewrites it as active.")
    report["setup"] = setup_steps(org, plan, template_fields, components, settings, report)
    report["handoffs"] = handoffs(plan, components, run)
    if run.pending:
        # The round trip reads this, so the fields and rules the build left out are reported as such, never as mismatches
        build_info["left_out"] = {"fields": sorted(run.pending), "rules": run.parked}
    else:
        build_info.pop("left_out", None)
    if mode == "records":
        report["left_out"] = run.left_out
        report.update(completeness(run))
        report["follow_ups"] = follow_ups(plan, components, run, template_fields, report["handoffs"], proposed)
    else:
        for c in components.values():
            c.pop("built_shape", None)  # built in its planned shape now; convert-to-metadata has nothing left to convert
    report["before_you_share_it"] = CHECK_IT
    report["seconds"] = round(time.time() - started, 1)
    return report


# ---------------------------------------------------------------- claude.ai chat: single requests through a connector
def chat_mode(plan: dict, mode: str) -> str:
    """Chat builds records and JSON. A component the person chose as metadata is theirs to change: the build says so and stops."""
    if not chatbuild.route_on("Form Template, pages and sections"):
        raise BuildError("Not from chat yet: building the form. Nothing was written.")
    waiting = [c.get("key") for c in plan.get("components") or [] if c.get("decision") in OWNED and shape_of(c) == "metadata"]
    if mode != "records" and waiting:
        raise BuildError("This plan builds metadata components (" + ", ".join(map(str, waiting)) + "), which only a deploy makes. Ask once: build the form "
                         "from here now, with those sections' own form on each section (recommended; set intake.build_mode to records), or wait for the "
                         "deploy from Claude Code.")
    return "records"


def chat_facts(plan: dict, components: dict, run, reader, settings: dict | None = None) -> dict:
    """Everything chat has to read before it asks for the yes, in narrow queries, and the stops a read can bring. While a read
    is missing (reader.needs), the rest waits."""
    row = chatbuild.organization(reader)
    # In the same batch, before anything is written: a form may have taken this name since the canvas was drawn (issue 743). Under a yes that read stands for this one
    ask_now = run.resuming or bool(reader.needs) or chatbuild.row_key(chatbuild.ORGANIZATION) in reader.saved
    same_name = [] if (plan.get("build") or {}).get("template_id") else (reader.now if ask_now else reader.query)(chatbuild.named(run.form))
    kept = row is None and asbuilt.kept_org(plan)
    if row is None and not kept:
        return {}  # the namespace decides every other read's names, so it comes first, on its own
    check = {**(plan["build"]["namespace_check"])} if kept else chatbuild.checked_org(row)
    row = kept or row  # a form that was built: its reads go out in one batch with the org's own, whose answer then counts (issue 740)
    namespace = run.names.namespace = check["namespace"]
    if (plan.get("build") or {}).get("template_id") and not run.resuming:
        reader.facts = orgfacts.of_a_change(plan, reader)
    if asbuilt.use_kept(plan, check, reader):
        asbuilt.upgraded(plan, reader)  # the package's own fields only: what an administrator can change since is read for every change (issue 740)
    wanted: dict = {}
    for _, obj, field in written_fields(plan, components, Names()):
        wanted.setdefault(obj, set()).update(chatbuild.spellings(field["field"], namespace))
    for parameter in plan.get("url_parameters") or []:
        wanted.setdefault(chatbuild.SUBMISSION, set()).update(chatbuild.spellings(parameter.get("field") or "", namespace))
    for _, section, _ in part_sections(plan):  # a custom LWC's or Flow Section's own questions, asked directly when the org lacks it (issue 630)
        for f in section.get("fields") or []:
            if f.get("field"):
                wanted.setdefault(ns_object(section.get("object") or "Form_Submission__c"), set()).update(chatbuild.spellings(f["field"], namespace))
    for page in plan.get("pages") or []:  # a rule's field is spelled as the org spells it, so it is read too
        for holder in [page, *(page.get("sections") or []), *(f for s in page.get("sections") or [] for f in s.get("fields") or [])]:
            rule = holder.get("condition") or {}
            for c in rule.get("conditions") or []:
                wanted.setdefault(ns_object(rule.get("object") or "Form_Submission__c"), set()).update(chatbuild.spellings(c.get("field") or "", namespace))
    reader.wanted = wanted
    wrong = None if kept else buildlist.wrong_org(plan, row)
    if wrong:  # a sandbox was named and this is production: never built by fallback (issue 717)
        raise BuildError(wrong)
    facts = {"organization": row, "check": check,
             "known": {obj: reader.fields(obj) for obj in chatbuild.PACKAGE}, "existing": {}, "same_name": []}
    have = {obj: reader.fields(obj) for obj in sorted(wanted)}
    facts["says"] = asbuilt.says(plan)
    named = {c["name"] for c in components.values() if c.get("decision") in ("reuse", "update", "extend", "shared-new", "shared-record") and c.get("name")}
    named |= {owned_name(c, run.family, run.form_ids) for c in components.values() if c.get("decision") in OWNED and shape_of(c) != "json"}
    named = sorted({n.removesuffix("_v0") for n in named if n} | set(table_row_forms(plan)))  # a Table's row form is read too
    if named:
        for row in reader.query(f"SELECT Id, {N}QualifiedApiName__c, RecordType.DeveloperName FROM {N}Form_Component__c "
                                f"WHERE {N}QualifiedApiName__c IN ({quoted(named)})"):
            kind = (row.get("RecordType") or {}).get("DeveloperName") or row.get("RecordType.DeveloperName")
            if kind == recordcomponents.RECORD:
                run.kinds[row.get(N + "QualifiedApiName__c")] = ("record", row["Id"])
            else:
                run.kinds.setdefault(row.get(N + "QualifiedApiName__c"), ("metadata", None))
    reused = [c["name"] for c in components.values() if c.get("decision") == "reuse" and c.get("name")]
    facts["reused_fields"] = recordcomponents.metadata_fields(reader, reused)  # what each really asks, and that the org has it (issue 674)
    for name in facts["reused_fields"]:
        run.kinds.setdefault(name, ("metadata", None))
    template_id = (plan.get("build") or {}).get("template_id")
    if template_id:
        facts["template"], facts["existing"] = [], {"pages": [], "sections": []}
        if all(facts["known"].values()):  # each record once, with every field this update may send (issue 723)
            facts["template"] = reader.query(f"SELECT {', '.join(asbuilt.fields_for(chatbuild.TEMPLATE, plan, facts['known'][chatbuild.TEMPLATE]))} FROM {chatbuild.TEMPLATE} WHERE Id = '{template_id}'")
            facts["existing"] = asbuilt.existing(plan, facts["says"], template_id, facts["known"], reader)
    else:
        facts["same_name"] = same_name
    for c in components.values():
        if c.get("decision") == "extend" and not c.get("design_file"):
            rows = reader.query(f"SELECT {N}FormConfigJSON__c FROM {N}Form_Component__c WHERE {N}QualifiedApiName__c = "
                                f"{quoted([c['name'].removesuffix('_v0')])} ORDER BY {N}Version__c DESC NULLS LAST LIMIT 1")
            stored = next((r[N + "FormConfigJSON__c"] for r in rows if r.get(N + "FormConfigJSON__c")), None)
            run.designs[c["name"]] = json.loads(stored) if stored else None
    if any(not header.is_link(v) for v in header.planned_images(plan).values()):
        bare = sorted({m.group(2) for m in (header.SERVED_NAME.match(header.asset_name(v)) for v in header.planned_images(plan).values()
                                            if not header.is_link(v)) if m})
        header.asset_read(reader, header.ASSET_QUERY.format(names=quoted(bare)), plan, chat=True)
        header.asset_read(reader, "SELECT NamespacePrefix FROM Organization", plan, chat=True)
    drawn_with = headings.theme(plan)["name"]
    if template_id and not facts["template"] and not (plan.get("template") or {}).get("Theme__c"):
        reader.query(headings.theme_query(drawn_with))  # most likely the form's own still: in this batch. The template's answer then says which theme is checked
    else:
        check_theme(plan, str(facts["template"][0].get(N + "Theme__c") or "") if template_id and facts["template"] else None, reader)
    found = brandstyles.read_org_style(reader, facts["organization"]["Id"])  # issue 556: in the same reads as the rest
    plan.setdefault("build", {}).pop("org_style", None)
    if found:
        plan["build"]["org_style"] = found
    if not template_id or facts["template"]:
        facts["look"] = look_lines(plan, facts["template"][0] if template_id else None, facts["organization"]["Id"], reader)
    choice = header_choice(plan)
    if choice["mode"] == "created":
        run.banner_there = bool(reader.query(chat_header_soql(choice["shape"])))
    facts["open_to"] = open_to(plan, namespace, reader)
    facts["guest_read"] = guestread.check(plan, namespace, reader, (settings or {}).get("audiences"))
    chat_parts(plan, run, reader)
    if not reader.needs:  # first which sections are built as planned, asked directly or left out: the choice check reads what is written
        for place, section, _ in part_sections(plan):
            obj = ns_object(section.get("object") or "Form_Submission__c")
            asks = [f for f in section.get("fields") or [] if f.get("field")]
            if place in run.parts_missing and (not asks or any(not chatbuild.spellings(f["field"], namespace) & have.get(obj, set()) for f in asks)):
                run.parts_left_out.add(place)
    chat_picklists(plan, components, run, namespace, reader)
    if reader.needs:
        return facts
    reader.own = have
    if not facts["known"][chatbuild.TEMPLATE]:
        raise BuildError("Form Template is not visible in this org: is Flow Tool Kit installed, and can this user see it?")
    if template_id and not facts["template"]:
        raise BuildError("The Form Template this plan built is not in this org any more. Take build.template_id out of the plan to build a new one.")
    if template_id and run.resuming and facts["template"][0].get("Name") != run.form:
        raise BuildError(f"The form that file points at is {facts['template'][0].get('Name')}, not {run.form}, so nothing in it is believed and nothing was written.")
    if run.resuming and facts["same_name"]:
        raise BuildError(f"That file holds no form's Id, and your org has a form named {run.form}, which may be the one the other chat started. Ask which: go on with it "
                         "(put its Id in the plan's build.template_id and run this again), or make another (run the dry run without --resume). Nothing was written.")
    gone, lacking = set(), set()
    for _, obj, f in written_fields(plan, components, Names()):
        if not chatbuild.spellings(f["field"], namespace) & have[obj]:
            (gone.add(newfields.called(plan, f"{obj}.{f['field']}")) if f.get("new_field") else lacking.add(f"{obj}.{f['field']}"))
    if lacking:
        raise BuildError("Fields the plan uses as existing are not in this org: " + ", ".join(sorted(lacking)) + ". Correct the plan; nothing was written.")
    if gone:  # created first, and named in the one question about the whole build (issue 676), unless where the answers go is a choice still
        unanswered = newfields.meaning_problems(plan, (settings or {}).get("catalog"), gone)[1]
        if unanswered:
            raise BuildError("Nothing was written. " + newfields.meaning_stop(unanswered))
        facts["make"] = wholebuild.prepare(plan, gone, chatbuild.org_words(facts["organization"], (settings or {}).get("connector")), check, reader,
                                           (settings or {}).get("give_to"), bool((settings or {}).get("create_fields")))
        if reader.needs:
            return facts
        if not facts["make"]:
            raise NewFieldsNeedAHome(plan, gone)
        for full in facts["make"]["covers"]["fields"] if reader.library else ():  # made by this very file, before the form names it
            have[full.split(".", 1)[0]].add(full.split(".", 1)[1])
    empty = [str(p.get("Page_Label__c") or p.get("Name")) for p in plan.get("pages") or [] if not p.get("sections")]
    if empty:
        raise BuildError("These pages have no section, and Flow Tool Kit puts an empty one on every page: " + ", ".join(empty) + ". Give each a section or drop "
                         "the page; nothing was written.")
    emptied = [str(p.get("Page_Label__c") or p.get("Name")) for i, p in enumerate(plan.get("pages") or [])
               if all(section_place(i, n) in run.parts_left_out for n in range(len(p.get("sections") or [])))]
    if emptied:  # the sections left out above were the page's only ones, so the guard on the plan alone never saw it
        raise BuildError("On these pages every section is a custom component or Flow Section this org does not have and asks no question of its own, so the page "
                         "would be empty: " + ", ".join(emptied) + ". Have the component (build-custom-lwc) or the flow (build-flow-section) built first, or "
                         "drop the page; nothing was written.")
    for c in components.values():
        if c.get("decision") == "shared-new" and c.get("name") in run.kinds and any(
                f.get("condition") for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == c["key"] for f in s.get("fields") or []):
            raise BuildError(f"component {c['key']}: {c['name']} is in this org already, so a rule on one of its fields cannot be added from this plan; put "
                             "the rule on the section; nothing was written.")
    missing = [c["name"] for c in components.values() if c.get("decision") in REFERENCED and c["name"].removesuffix("_v0") not in run.kinds]
    if missing:
        raise BuildError("Components the plan reuses are not in this org's Form Components: " + ", ".join(missing) + ". Check the name (org-catalog), or "
                         "answer form-only; nothing was written.")
    row_form_gate(plan, run.kinds, chat=True)
    return facts


def no_new_fields(plan: dict) -> list[str]:
    """None planned is said too (issue 668: a partner read the question for the count and found no word of it)."""
    asked = [f for page in plan.get("pages") or [] for section in page.get("sections") or [] for f in section.get("fields") or [] if f.get("field")]
    return ["This build creates 0 new fields: every question saves on a field your org already has."] if asked and not any(f.get("new_field") for f in asked) else []


def made_field_lines(plan: dict) -> list[str]:
    """The canvas counted the plan's new fields (planrules.facts); by the build question chat has read every one in the org (a
    missing one stops it before here), so the question says where they went instead of a count that differs (chat test F1/C2:
    "3 new fields" on the canvas, then a build with none)."""
    labels = list(dict.fromkeys(str(f.get("label") or f.get("field")) for page in plan.get("pages") or [] for section in page.get("sections") or []
                                for f in section.get("fields") or [] if f.get("new_field")))
    if not labels:
        return no_new_fields(plan)
    one = len(labels) == 1
    return [f"The {'new field' if one else f'{len(labels)} new fields'} the canvas counted ({', '.join(labels)}) {'is' if one else 'are'} in your org "
            f"now, so this build creates no field: it puts {'that question' if one else 'those questions'} on {'it' if one else 'them'}."]


def chat_picklists(plan: dict, components: dict, run, namespace: str | None, reader) -> None:
    """Issue 631: every planned choice of a field the org has, against that field's own list, read in chat before the question (one read
    per object, PicklistValueInfo: the field's active values; a global value set's fields answer with the set's). A choice the list lacks
    is named exactly, never "likely": the question says it, and each one can be added from here after its own yes, or in Setup. A field
    whose read holds no values is named as not checked. A plan whose choices are none of the field's values (the form would show the
    field's own) is a stop, as on a real build.
    Critic round 1 on 2.2.72: every choice field the build writes is checked, a new field the org has by now and the questions a missing
    custom component asks directly too; each against the field the writer resolves (Names.field: an explicit FlowToolKit__ name is the
    package's, a bare one the org's own when it has one); the reads go in batches inside the connector's URL budget (picklistvalues).
    PicklistValueInfo is field-wide: whether the form's record type has each value is not read here, and the follow-ups say so."""
    wanted: dict = {}
    fallback = [(section_where(section), ns_object(section.get("object") or "Form_Submission__c"), f, place)
                for place, section, _ in part_sections(plan) for f in section.get("fields") or [] if f.get("field")]
    for where, obj, f, place in [(w, o, f, None) for w, o, f in written_fields(plan, components, Names())] + fallback:
        if picklists.is_choice(f) and run.kept(f):
            wanted.setdefault(obj, []).append((where, f, place))
    if not wanted:
        run.picklists_read = True
        return
    gaps, unread, checked = [], [], []
    for obj, items in sorted(wanted.items()):
        names = sorted({n for _, f, _ in items for n in chatbuild.spellings(f["field"], namespace)})  # the same reads whatever the LWC read says
        rows = [r for batch in picklistvalues.batches(obj, names) for r in reader.query(picklistvalues.soql(obj, batch))]
        if reader.needs:
            continue
        values: dict = {}
        for r in rows:
            name = (r.get("EntityParticle") or {}).get("QualifiedApiName") or r.get("EntityParticle.QualifiedApiName")
            values.setdefault(name, []).append((html.unescape(str(r.get("Value"))), html.unescape(str(r.get("Label") or r.get("Value")))))
        run.picklist_values.update({(obj, name): [v for v, _ in listed] for name, listed in values.items()})
        for where, f, place in items:
            if place is not None and (place not in run.parts_missing or place in run.parts_left_out):
                continue  # the custom component draws it, or its section is left out: the form writes no such question
            stored = run.names.field(obj, f["field"])
            offered = values.get(stored)
            if f.get("new_field") and not chatbuild.spellings(f["field"], namespace) & reader.fields(obj):
                continue  # not in the org yet: it is created with the plan's own choices
            if offered is None:  # never named as checked against the whole list (critic round 1 on 2.2.73)
                unread.append(f"{f.get('label') or bare_field(f['field'])} ({obj}.{bare_field(f['field'])})")
                continue
            checked.append(f"{obj}.{stored}")
            found = picklists.gap(picklists.planned(f), offered)
            if found:
                gaps.append({"where": where, "field": f"{obj}.{stored}", "label": f.get("label") or bare_field(f["field"]), "record_type": None,
                             "offered": [v for v, _ in offered], **found})
    if reader.needs:
        return
    misfits = [g for g in gaps if g["shows_all"] and g["offered"]]
    if misfits:
        raise BuildError("Not built: these questions' choices are none of their field's values, so the form would show the field's own:\n  " +
                         "\n  ".join(f"{g['where']}: {g['field']} offers {', '.join(g['offered'][:6])}{' and more' if len(g['offered']) > 6 else ''}, "
                                     f"and none of the planned {', '.join(g['missing'])}" for g in misfits) +
                         "\nPut the question on a field whose values fit, or change its choices to the field's values. Nothing was written.")
    run.picklist_gaps, run.picklists_unread, run.picklists_read = gaps, unread, True
    run.picklists_field_wide = sorted(set(checked))


def picklist_lines(gaps: list, unread: list, plan: dict, own: str | None = None, chat: bool = True) -> list[str]:
    """The build question's own lines for choices the org's lists lack (issue 631): each field and exactly the values it lacks, and in chat
    what is true of each (issue 705). Before them, each choice the design changed from the original. own: the org's own namespace."""
    lines = []
    changed = chatcreates.changed_choices(plan)
    if changed:
        lines.append(f"Choices that are not your original's: {'; '.join(changed)}.")
    if gaps:
        lines.append("Choices your org's lists do not have, so the form does not show them until each is added (one added in Setup shows with no rebuild): "
                     + "; ".join(f"{g['label']} ({g['field']}): {', '.join(g['missing'])}" for g in gaps) + ".")
        # What can be done about each is this surface's own: Claude Code reaches a field's list and its record types, a chat does not
        lines += [f"- {chatcreates.choice_ways(g['label'], g['field'], g['missing'], own)}." for g in gaps] if chat else ["I can add each from here, after its own yes."]
    if unread:
        one = len(unread) == 1
        lines.append(f"Not checked: the list{'' if one else 's'} of " + ", ".join(unread) + f" came back with no values, so whether "
                     f"{'its' if one else 'their'} choices show is not known.")
    return lines


PART_NAME = {"Lightning Web Component": "lwcComponentName__c", "Flow": "FlowApiName__c"}
FLOWS_THERE = "SELECT ApiName, NamespacePrefix, IsActive FROM FlowDefinitionView WHERE ApiName IN ({names})"
LWC_BUNDLES = "SELECT DeveloperName, NamespacePrefix FROM LightningComponentBundle WHERE DeveloperName IN ({names})"


def lwc_parts(name: str) -> tuple[str | None, str]:
    """("c" or the namespace, the bundle's name) from a section's lwcComponentName__c: c:feeSummary, c-fee-summary or ns:feeSummary."""
    text = str(name or "").strip()
    if ":" in text:
        space, _, bundle = text.partition(":")
    elif "-" in text:
        space, _, rest = text.partition("-")
        bundle = re.sub(r"-([a-z0-9])", lambda m: m.group(1).upper(), rest)
    else:
        space, bundle = "c", text
    return (None if space in ("", "c") else space), bundle


def part_sections(plan: dict) -> list[tuple[str, dict, str]]:
    """(place, section, the name it points at) for each section that names a custom LWC or a flow."""
    return [(section_place(p, n), section, str(section[PART_NAME[section["Component_Type__c"]]])) for p, page in enumerate(plan.get("pages") or [])
            for n, section in enumerate(page.get("sections") or [])
            if section.get("Component_Type__c") in PART_NAME and section.get(PART_NAME[section["Component_Type__c"]])]


def is_flow(section: dict) -> bool:
    return section.get("Component_Type__c") == "Flow"


def flow_parts(name: str) -> tuple[str | None, str]:
    """(the namespace or None, the flow's own name) from a section's FlowApiName__c."""
    space, _, bare = str(name).strip().rpartition("__")
    return space or None, bare


def chat_parts(plan: dict, run, reader) -> None:
    """Issue 630: a custom LWC a section names is looked for in the org (Tooling, LightningComponentBundle) before the question. One the
    org lacks would draw a blank section, and chat cannot deploy code: its section asks its own questions directly instead (or, with none,
    is left out of the build), and the question says so in plain words. Issue 656: a Flow Section's flow the same way, and one that is not
    turned on counts as not there, since the section cannot run it."""
    found = part_sections(plan)
    bundles = sorted({lwc_parts(name)[1] for _, s, name in found if not is_flow(s)})
    waits = paymentstep.waits_for(plan)
    fills = waits["name"] if waits and waits["kind"] == paymentstep.PREFILL else None  # the prefill flow the payment's amount comes from (issue 716)
    flows = sorted({flow_parts(name)[1] for _, s, name in found if is_flow(s)} | ({flow_parts(fills)[1]} if fills else set()))
    rows = reader.tooling_query(LWC_BUNDLES.format(names=quoted(bundles))) if bundles else []
    running = reader.query(FLOWS_THERE.format(names=quoted(flows))) if flows else []
    if reader.needs:
        return

    def own(part: tuple) -> tuple:  # an org with a namespace answers its own parts with it, and a plan names them without
        return (None if part[0] == run.names.namespace else part[0]), part[1]

    there = {own(((r.get("NamespacePrefix") or None), r.get("DeveloperName"))) for r in rows}
    on = {own(((r.get("NamespacePrefix") or None), flow_parts(r.get("ApiName") or "")[1])) for r in running if r.get("IsActive")}
    run.parts_missing = {place: name for place, s, name in found if (own(flow_parts(name)) not in on if is_flow(s) else own(lwc_parts(name)) not in there)}
    if fills and own(flow_parts(fills)) not in on:
        run.parts_missing[waits["place"]] = fills


def part_lines(plan: dict, run) -> list[str]:
    """The build question's words for each custom component (issue 630) or Flow Section (issue 656) the org does not have."""
    lines = []
    for place, section, name in part_sections(plan):
        if place not in run.parts_missing:
            continue
        component = next((c for c in plan.get("components") or [] if c.get("key") and c.get("key") == section.get("component")), {})
        what = str(section.get("what_it_does") or component.get("what_it_does") or "").strip().rstrip(".")
        lines.append(partwords.missing(section, name, what, place in run.parts_left_out))
    return lines


VIEW_SETUP = "SELECT PermissionsViewSetup FROM UserPermissionAccess"


def texts_on(template_id: str, org, template_known: set) -> list[dict]:
    """The words on a form and on its pages, as the org has them now (a build by Claude Code makes every section again)."""
    out = []
    for obj, at, known in ((chatbuild.TEMPLATE, f"Id = '{template_id}'", template_known), (chatbuild.PAGE, f"{N}Form_Template__c = '{template_id}'", org.fields(chatbuild.PAGE))):
        if not known:
            raise BuildError(f"The words on the form cannot be read: {obj} is not visible to this user. Give the user access to it (Form Builder "
                             "(Administrator)), then run it again.")
        fields = [N + k for k in chatbuild.TEXTS[obj] if N + k in known]
        out += org.query(f"SELECT Id, {', '.join(fields)} FROM {obj} WHERE {at}") if fields else []
    return out


def texts_now(template_id: str, template_fields: dict, pages: list, wrote, org) -> tuple[dict, dict, list]:
    """(the lines, the template and the pages as they are written) of a form as the org has it now: becomes_by_claude_code, with a blank text
    the design's none, and the guard of issue 296 on what is written."""
    there = {p.get(N + "ExternalId__c"): p["Id"] for p in org.query(f"SELECT Id, {N}ExternalId__c FROM {chatbuild.PAGE} WHERE {N}Form_Template__c = '{template_id}'")}
    ids, rows = {**there, "template": template_id}, texts_on(template_id, org, org.fields(chatbuild.TEMPLATE))
    held = chatbuild.held_rows(rows)
    unread = [place for obj, of, place, _ in told(template_fields, pages) if ids.get(of) and not chatbuild.row_of(held, ids[of])
              and any(N + k in org.fields(obj) for k in chatbuild.TEXTS[obj])]
    if unread:  # an empty read (issue 274): what is on them is not known, so nothing can be said of their words
        raise BuildError(f"The texts on {'; '.join(unread)} could not be read (the org gave no row), so this rebuild cannot say what becomes of their words. "
                         "Nothing was written.")
    empty, lines = becomes_by_claude_code(template_fields, pages, ids, wrote, rows)
    template_fields = {**chatbuild.worded(chatbuild.TEMPLATE, template_fields), **{N + k: None for k in empty["template"]}}
    pages = [{**chatbuild.worded(chatbuild.PAGE, p), **{N + k: None for k in empty[p[N + "ExternalId__c"]]}} for p in pages]
    chatbuild.name_every_emptied([(obj, ids[of], place, record) for obj, of, place, record in told(template_fields, pages) if ids.get(of)], rows, lines)
    return lines, template_fields, pages


def rebuild_texts(plan: dict, org, settings: dict) -> dict:
    """What a rebuild by Claude Code does with the texts its design does not have, before it writes anything: the lines of becomes_words.
    The records are put together by what the build puts them together with, so the question says what the build does."""
    names, build_info = Names(org), plan.get("build") or {}
    template_fields = template_words(plan, names)[0]
    banner_words(plan, None, names, template_fields)
    logo = brandstyles.form_logo(org, {"logoAlt": (plan.get("assets") or {}).get("logo_alt")}, settings.get("brand_org_wide"), N + "Logo__c" in org.fields(chatbuild.TEMPLATE))
    template_fields.update({N + k: v for k, v in logo.items()}, Name=form_name(plan))
    pages = [page_words(page, n, plan_key(plan), names, plan) for n, page in enumerate(plan.get("pages") or [])]
    return texts_now(build_info["template_id"], template_fields, pages, build_info.get("wrote"), org)[0]


def told(template_fields: dict, pages: list) -> list:
    """The form and its pages: (object, how the plan knows it, its place in words, the record)."""
    return [(chatbuild.TEMPLATE, "template", f"The form itself, {template_fields.get('Name')}", template_fields)] + [
        (chatbuild.PAGE, p[N + "ExternalId__c"], f"Page {n} of {len(pages)}, {p.get(N + 'Page_Label__c') or f'page {n}'}", p) for n, p in enumerate(pages, 1)]


def becomes_by_claude_code(template_fields: dict, pages: list, ids: dict, wrote, rows: list) -> tuple[dict, dict]:
    """({how the plan knows a record: the texts to empty on it}, the lines) for a build by Claude Code. It empties nothing a plan does not
    say a build wrote: it never has."""
    held, empty, lines = chatbuild.held_rows(rows), {}, {x: [] for x in chatbuild.BECOMES}
    for obj, of, place, record in told(template_fields, pages):
        found = chatbuild.becomes(obj, chatbuild.worded(obj, record), chatbuild.texts_wrote(wrote, ids.get(of)), chatbuild.row_of(held, ids.get(of)))
        empty[of] = [k for k, v in found.items() if v == "emptied"]
        for k, v in found.items():
            lines[v].append(f"{place}: its {chatbuild.named_plainly(k)}")
    return empty, lines


def may_become(template_fields: dict, pages: list, wrote) -> list[str]:
    """What a dry run by Claude Code, which reads no org, can say of them before the question: never less than the build does."""
    if not isinstance(wrote, dict):
        return ["This plan does not say which texts an earlier build wrote on this form. A text that is on the form or a page and that the design does not have stays, and the build's report "
                "names each one."]
    entries = {v["of"]: v["texts"] for v in wrote.values() if isinstance(v, dict) and isinstance(v.get("of"), str) and isinstance(v.get("texts"), dict)}
    lines = [f"{place}: its {chatbuild.named_plainly(k)}" for obj, of, place, record in told(template_fields, pages) for k in chatbuild.TEXTS[obj]
             if k in entries.get(of, {}) and N + k not in chatbuild.worded(obj, record)]
    return [f"It empties these texts, which an earlier build wrote and the design no longer has, unless somebody changed them since: those stay, and the build's report names them: {'; '.join(lines)}."] \
        if lines else []


def open_to(plan: dict, namespace: str | None, reader) -> dict | None:
    """{"sets": [(label, API name, how many of this form's own fields it opens to fill in)], "all": whether this connection's account can see
    every set}, or None when it could not be read: who can fill the form in is said in the reply, and is never a reason not to build it.
    Salesforce lets only an account with View Setup and Configuration read FieldPermissions, and an account can always read what it has itself
    (UserPermissionAccess): without it, no set is never taken for none there is. Counted by set: two sets can have one label."""
    found, fields_by = {}, newfields.own_by_object(plan, namespace)
    if not fields_by:
        return {"sets": [], "all": False}
    asked = [VIEW_SETUP]
    try:
        mine = reader.query(VIEW_SETUP)
    except BuildError:
        mine = []
    for obj, fields in sorted(fields_by.items()):
        try:
            asked.append("SELECT ParentId, Parent.Label, Parent.Name, COUNT(Id) n FROM FieldPermissions WHERE "
                         f"SobjectType = '{obj}' AND Parent.IsOwnedByProfile = false AND PermissionsEdit = true AND Field IN ({quoted(fields)}) "
                         "GROUP BY ParentId, Parent.Label, Parent.Name")
            rows = reader.query(asked[-1])
        except BuildError:
            return None
        for r in rows:
            if not all(r.get(k) for k in ("ParentId", "Label", "Name")) or not str(r.get("n")).isdigit():
                return None
            label, name, n = found.get(r["ParentId"], (r["Label"], r["Name"], 0))
            found[r["ParentId"]] = (label, name, n + int(r["n"]))
    for need in getattr(reader, "needs", []):  # Claude Code's own read has none
        if need.get("soql") in asked:
            need["if_refused"] = "Save the answer as it came and go on: the reply then says who can fill these fields in was not checked. A refusal of this read stops nothing."
    return {"sets": list(found.values()), "all": len(mine) == 1 and mine[0].get("PermissionsViewSetup") is True}


def access_lines(plan: dict, namespace: str | None, opened: dict | None) -> list[str]:
    """The build question's own words on access (issue 693: six reused fields needed a permission set, and only the closing reply said so): the
    fields the org already had, the sets that open them, and that this build opens none of them. With new fields the question has this beside their set
    (newfields.left_out)."""
    own = newfields.asked_fields(plan, namespace)
    if not own or newfields.new_fields(plan):
        return []
    one = len(own) == 1
    return [f"This form asks {'a field' if one else f'{len(own)} fields'} your org already had: "
            + "; ".join(f"{label} ({name.split('.', 1)[1]}, on {name.split('.', 1)[0]})" for name, label in sorted(own.items()))
            + f". Whoever fills in the form needs a permission set with Read and Edit on {'it' if one else 'them'}. {who_opens(opened)}"
            f"This build opens {'it' if one else 'none of them'}{' for nobody' if one else ''}: a field your org already had is never opened from here, so that is done in Setup."]


def who_opens(opened: dict | None) -> str:
    if opened is None:
        said = "Who can fill them in was not checked: the org did not answer that read. "
    elif not opened["sets"]:
        said = ("No permission set in the org lets anyone fill them in. " if opened["all"] else
                "None that this connection can see lets anyone fill them in: the account it signs in with has no View Setup and Configuration, or that could not be read, so "
                "there may be one. ")
    else:
        labels = [label for label, _, _ in opened["sets"]]
        each = [f"{label}{f', API name {name}' if labels.count(label) > 1 else ''} ({n} of them)" for label, name, n in sorted(opened["sets"], key=lambda x: (-x[2], x[0], x[1]))]
        said = (f"Permission sets that open them to fill in: {', '.join(each)}. " if opened["all"] else
                f"Permission sets this connection can see that open them to fill in: {', '.join(each)}. There may be others. ")
    return said


def access_follow_up(plan: dict, namespace: str | None, opened: dict | None) -> dict | None:
    """What the reply says about who can fill in this form's own fields: from the org, or that it was not checked. None without any."""
    own = newfields.asked_fields(plan, namespace)
    if not own:
        return None
    many, said = f"{len(own)} field{'s' if len(own) != 1 else ''} of your org's own {'are' if len(own) != 1 else 'is'} on this form. ", who_opens(opened)
    return {"follow_up": "access to this form's own fields", "names": sorted(set(own.values())), "skill": "build-template (scripts/newfields.py --chat assign)",
            "what": f"{many}{said}Who has none of those does not see these questions; which profiles open them was not checked. Before anyone else opens the form, see who needs "
                    "it: newfields.py --chat assign asks about giving the form's own set, and a set that opens more is given in Setup."}


def chat_header_soql(shape: str) -> str:
    return f"SELECT Id, {N}QualifiedApiName__c FROM {N}Form_Component__c WHERE {N}QualifiedApiName__c = {quoted([header.component_name(shape)])}"


def chat_header(head: dict, banner_there: bool, report: dict) -> dict:
    """Chat creates no header component: the org's own one of that shape when it has it, else Flow Tool Kit's packaged Banner."""
    if head["mode"] != "created":
        return {}
    if banner_there:
        return {"mode": "named", "name": recordcomponents.versioned_name(header.component_name(head["shape"]), "record")}
    report["warnings"].append(f"The {head['shape']} banner is a component this org does not have, and chat creates none, so the form takes Flow Tool Kit's "
                              "own Banner with this form's words, image and colors. The other layout can be added later.")
    return {"mode": "packaged"}


# What chat does about a follow-up, by the route it needs: (route, what to say while it is on, what to say while it is not)
CHAT_FOLLOW_UPS = {
    "Flow Sections": ("A flow, saved as a draft", "The sections already name them. Each can be saved as a draft from here, after its own yes; the person turns it on in Flow "
                      "Builder.", "The sections already name them. " + partwords.BY_FILE + "."),
    "prefill flow": ("A flow, saved as a draft", "The template names it. It can be saved as a draft from here, after its own yes; the person turns it on before the form is opened.",
                     partwords.BY_FILE + ". Turn it on before the form is opened."),
    "email templates": ("Email templates", "The template already names them; until they exist the package sends its built-in emails. Each can be built from here, after its own yes.",
                        "Not from chat yet: email templates. Until they exist the package sends its built-in emails; they are built in Claude Code."),
    "picklist values": ("A value on a field's own list, on an object with no record types", "These choices are not on their field's list in the org (read from it): "
                        "the form does not show them until they are added. Each can be added from here, after its own yes: newfields.py --chat value --field "
                        "<the field> --value <the value>, which says when it cannot (an object with record types, a package's or a standard field, a global "
                        "value set); then the person adds that one in Setup. It shows with no rebuild.",
                        "These choices are not on their field's list in the org (read from it): the form does not show them until they are added. Not from "
                        "chat yet: adding one. The person adds each in Setup, and it shows with no rebuild."),
}


def chat_follow_up(row: dict) -> dict:
    """A follow-up as chat says it: what it can do from here comes first, and what is not from chat yet is said plainly."""
    if row["follow_up"] not in CHAT_FOLLOW_UPS:
        return row
    route, on, off = CHAT_FOLLOW_UPS[row["follow_up"]]
    if row["follow_up"] == "Flow Sections" and row.get("not_there"):  # the sections do not name a flow the org lacks (issue 656)
        return {**row, "what": row["what"] + (" Each can be saved as a draft from here, after its own yes; the person turns it on in Flow Builder." if chatbuild.route_on(route) else f" {partwords.BY_FILE}.")}
    return {**row, "what": on if chatbuild.route_on(route) else off}


def chat_report(plan: dict, components: dict, run, report: dict, template_fields: dict, pages: list, sections: list, facts: dict, key: str,
                settings: dict, proposed: dict) -> dict:
    """The one question and the ordered single requests, in place of the records a dry run prints."""
    known = facts["known"]
    written = asbuilt.bodies(plan, pages, sections, run.parts_left_out)
    signed = asbuilt.signed(facts["says"], written)
    for field in [f for f in template_fields if f.startswith(N) and f not in known[chatbuild.TEMPLATE]]:
        template_fields.pop(field)
        report["warnings"].append(f"This org's Flow Tool Kit has no {field.removeprefix(N)} on Form Template, or this user cannot see it, so it is left out.")
    if run.names.unknown:
        raise BuildError("Plan keys that are not fields in this org: " + ", ".join(sorted(set(run.names.unknown))) + ". Nothing was written.")
    by_page = [(page, [record for page_key, record in sections if page_key == page[N + "ExternalId__c"]]) for page in pages]
    template_id = (plan.get("build") or {}).get("template_id")
    reader = run.names.org
    if template_id:
        facts["existing"] = asbuilt.filled(facts["existing"], plan, written, known, reader)
        if reader.needs:
            return {"build_mode": "records", "reads": reader.needs, "next": READ_ON}
    requests, ids, stay = chatbuild.build_requests(template_fields, by_page, known, {"template": template_id} if template_id else {}, facts["existing"],
                                                     run.resuming)
    wrote, texts, dropped, same, new_fields, changes = (plan.get("build") or {}).get("wrote"), {}, [], [], set(), []
    whole_texts = {}
    default_left: list = []  # sections that keep the package's default component, which nobody asked to clear
    if template_id:  # the words the design does not have, as they are now: whose they are decides what becomes of them
        there = [*facts["template"], *facts["existing"]["pages"], *facts["existing"]["sections"]]
        rows, before = [], chatbuild.held_rows(there)

        def read_texts(to_read: dict) -> None:
            for obj, (records_there, fields) in sorted(to_read.items()):
                records_there = [i for i in records_there if any(N + k not in chatbuild.row_of(before, i) for k in fields)]
                if not records_there:
                    continue
                soql = f"SELECT Id, {', '.join(N + k for k in fields)} FROM {obj} WHERE Id IN ({quoted(records_there)})"
                rows.extend(reader.query(soql))

        reads_first = {"build_mode": "records", "next": "run these reads in one message, as parallel tool calls, save each answer whole in a file of its own, as it came, in one folder (org-rows/<its key>.json; one the app saved as a file already is copied there with cp, never typed again), and "
                       "run the dry run again with --chat --org-rows <that folder>: what is on the form now decides what this update empties"}
        to_read = chatbuild.texts_to_read(requests, ids, known, wrote)
        read_texts(to_read)
        told_now = []  # what is there now of everything else it sends, in the same round: the question says each thing that changes (issue 694)
        for obj, (records_there, fields) in sorted(formchange.unread(requests, ids, [*there, *rows]).items()):
            told_now += reader.query(f"SELECT Id, {', '.join(fields)} FROM {obj} WHERE Id IN ({quoted(records_there)})")
        left_behind = formchange.left_behind(reader, requests, ids, there)
        if reader.needs:
            return {**reads_first, "reads": reader.needs}
        rows = [*there, *rows]
        missing = chatbuild.not_read(to_read, rows)
        if missing:  # an empty read: what is on them is not known, so the question cannot say what becomes of their words
            places = [place for _, record_id, place, _ in chatbuild.updates_of(requests, ids) if record_id in missing]
            raise BuildError(f"The read of the texts on {'; '.join(places)} came back without {'it' if len(places) == 1 else 'them'}, so this update cannot say what "
                             "becomes of their words. Nothing was written. Run that read again and save every row it gives (no access to the record, or "
                             "an empty answer, is said to the person as it is).")
        empty, texts = chatbuild.what_becomes(requests, ids, wrote, rows)
        requests, ids, stay = chatbuild.build_requests(template_fields, by_page, known, {"template": template_id}, facts["existing"], run.resuming, empty)
        read_texts(chatbuild.emptied_unread(chatbuild.updates_of(requests, ids), rows))  # the guard (issue 296): no text is emptied unread, or unnamed
        if reader.needs:
            return {**reads_first, "reads": reader.needs}
        chatbuild.name_every_emptied(chatbuild.updates_of(requests, ids), rows, texts)
        by_step = formchange.by_step(plan, components, run.parts_left_out)
        library = formchange.section_answers(by_step, library_asks(plan), bool(settings.get("library_yes")))
        formchange.follow_the_field(requests, ids, there, left_behind, run.picklist_values)
        if not run.resuming and not settings.get("clear_default"):
            requests, default_left = asbuilt.leave_default(requests, ids, [*rows, *told_now])
        requests, changes, dropped = formchange.told(requests, ids, there, stay, [*rows, *told_now], texts, library, formchange.shows(by_step, facts.get("reused_fields")), left_behind)
        now = [*rows, *told_now]
        new_fields = asbuilt.newly_asked(requests, ids, now, facts["check"]["namespace"], left_behind.values())
        whole_texts = asbuilt.texts_of(requests)
        kept, same = asbuilt.only_changes(requests, ids, now)
        if not kept and not facts.get("make") and not run.resuming:
            return asbuilt.nothing(run.form, same, [*chatbuild.stays_line(stay), *chatbuild.becomes_words(texts)])
        requests, same = (kept, same) if kept else (requests, [])  # one that stopped part way is finished by its own steps, whatever is there already
        again = asbuilt.texts_again(requests, ids, now) if texts["emptied"] or texts["unsaid_emptied"] or texts["unnamed"] else []
        requests = [*(again if texts["emptied"] or texts["unsaid_emptied"] or texts["unnamed"] else []), *requests]
    org = chatbuild.org_words(facts["organization"], settings.get("connector"))
    reused = reused_words(plan, components)
    later = [chat_follow_up(f) for f in follow_ups(plan, components, run, template_fields, handoffs(plan, components, run), proposed, dry_run=True)
             if f["follow_up"] != "new fields"]
    updates = bool(template_id) and not run.resuming
    asks_new = asbuilt.only_asking(plan, new_fields, facts["check"]["namespace"], run.written_as) if updates else plan
    access = access_follow_up(asks_new, facts["check"]["namespace"], facts.get("open_to"))
    later += [fromlibrary.given(facts, access) if run.names.org.library and facts.get("make") else access] if access else []
    guests = guestread.follow_up(facts.get("guest_read"))  # chat opens no form, so this read is its one warning before the link is shared
    signed_out = [guests["what"]] if guests else []
    later += [guests] if guests and (not updates or formchange.news(plan, signed_out)) else []  # read for every change, said again when it is not what the last question said
    tidy = asbuilt.default_left(default_left)
    later += [{"follow_up": asbuilt.DEFAULT_LEFT, "names": default_left, "what": tidy[0], "on_a_yes": "changeform.py <the plan> --clear-default, in chat: its own reads and question, then its own yes"}] if formchange.news(plan, tidy) else []
    own = formchange.reused_follow_up(plan, components, facts.get("reused_fields"))
    later += [own] if own else []
    on = chatbuild.sending(template_fields)
    emails = [f"emails to turn on: {', '.join(on)}"] if on else []
    if formchange.news(plan, emails):
        later.append({"follow_up": "turning the form's emails on", "names": on, "skill": "the person, on the Form Template",
                      "what": f"To start sending, turn on {', '.join(on)} on the Form Template, once the sender is checked. Chat never turns them on, and a rebuild "
                              "leaves them as they are."})
    reusable = sorted({c["key"] for c in run.in_section if c["decision"] != "form-only"})
    if reusable:
        later.append({"follow_up": "reusable components", "names": reusable, "skill": "build-form-component",
                      "what": "Each goes whole on its own section. Offer to make it one shared component afterwards: its checked "
                              "JSON goes in through Form Builder's Import, then the section points at it."})
    pictures = header.chat_picture_lines(plan, report.get("brand_images"), run.form)
    picture_notes = formchange.news(plan, pictures, header.no_picture_line(plan, header.to_upload(plan, report.get("brand_images"), run.form)))
    look = [x for x in facts.get("look") or [] if not (picture_notes and x.startswith(header.NO_NEW_PICTURE))]  # said once
    left_off = header.to_upload(plan, report.get("brand_images"), run.form) if formchange.news(plan, pictures, []) else []
    if left_off:  # last, so the report ends with it: chat never uploads pictures (issue 410)
        files = report.get("picture_files") or {}
        later.append({"follow_up": "pictures to upload and assign", "names": [p.get("served") or p["name"] for p in left_off],
                      "not_set": [header.WORD.get(p["role"], p["role"]) for p in left_off], "skill": "the person, in Salesforce", "what": header.upload_words(left_off, run.form),
                      **({"attach": [files[p["role"]] for p in left_off if p["role"] in files]} if files else {})})
    if updates:  # what an update does not touch was said when it was built (issue 723)
        later, reused = asbuilt.about(changes, later, new_fields), []
    ask = chatbuild.build_ask(org, template_fields, by_page, requests, stay, facts["same_name"], reused, bool(template_id),
                              run.resuming and bool(template_id), texts, dropped)
    make = facts.get("make")
    who_can = access_lines(asks_new, facts["check"]["namespace"], facts.get("open_to")) if new_fields or not updates else []
    differ = (own or {}).get("not_as_designed") or []  # before the yes, not only after the build (issue 694)
    ask = with_look(ask, formchange.before_the_yes(changes, differ) if template_id else formchange.not_as_drawn(differ))
    choices = picklist_lines(run.picklist_gaps, run.picklists_unread, plan, run.names.namespace)  # read for every change; said again only when it is not what the last question said
    parts = (part_lines(plan, run) + ([paymentstep.left_off(run.payment_waits)] if run.payment_waits else [])
             + formchange.news(plan, choices, choices if new_fields else picklist_lines([], [], plan)))
    anyone = [guests["what"]] if (guests or {}).get("sites") and guests in later else []  # what somebody not signed in reads today (issue 726)
    learned = [*who_can, *anyone, *parts, *picture_notes, *([] if template_id else [*look, *formchange.not_as_drawn(differ)]), *([chatbuild.another_form_line(run.form)] if facts["same_name"] else []), *([chatbuild.reused_line(reused)] if reused else [])]  # a changed plan is asked about by itself (wholebuild.redrawn)
    ask = with_look(ask, parts + ([] if make or updates else made_field_lines(plan)) + who_can + anyone + look + picture_notes
                    + list(settings.get("canvas_changes") or []) + placeholders.before(plan) + library_lines(plan))  # never a silent change after the canvas's yes
    ask = under_first(ask, conversion_lines(plan) if not updates or "onversion" in "".join(changes) else [])
    whole = {"whole": {"covers": make["covers"], "asked": ask.split("\n")}} if make else {}
    planned = {k: settings[k] for k in ("as_planned", "planned_from", "run_with") if settings.get(k)}
    if make:  # what the form's own run after the yes need not read again
        whole["whole"].update(settled=run.names.org.settled, settled_at=chatbuild.now().isoformat())
    ask = with_look(ask, make["lines"]) if make else ask
    writes, verb = sum(r["kind"] != "read" for r in requests), "finish" if run.resuming and template_id else "update" if template_id else "build"
    yes_to = yes_to_form(verb, [run.form], len(by_page), writes)
    kept_for = {}
    if run.names.org.library:
        requests, ids, kept_for = fromlibrary.requests(plan, facts, requests, run.names.org.library)
    asked = chatbuild.question(ask)  # it says what was refused, when an answer to it was
    return chatbuild.sealed({"build_mode": "records", "yes_to": yes_to, "ask": asked["text"], "question": asked, **whole, **kept_for, **planned,
            "org": org, "namespace_check": facts["check"], "guest_facts": guestread.facts(facts.get("guest_read")), "requests": requests, "ids": ids, "done": [], "stay": stay, "as_is": same, "texts": whole_texts, "form": run.form, "signed": signed, "updated": changes[1:-1] if updates and len(changes) > 2 else [], "reused": reused, "learned": learned,
            "library": library_named_in(plan), **earlier_offers(plan), "in_section": sorted({c["key"] for c in run.in_section if c["key"]}),
            "plan_build": {**asbuilt.leaves(reader), "offered": offered(plan), "key": key, "prefix": run.family, "form_ids": run.form_ids, "told": formchange.told_of([*header.picture_lines(plan), *pictures, *emails, *choices, *signed_out, *tidy, *(facts.get("promised") or [])])}, "warnings": report["warnings"], "rules": report["rules"],
            "header": report.get("header"), "brand_images": report.get("brand_images"), "follow_ups": later, "not_built": run.not_built,
            "before_you_share_it": CHECK_IT, "placeholders": placeholders.after(plan), "edition": report["edition"],
            "next": (fromlibrary.ASK if kept_for else wholebuild.ASK if make else "ask it, as written, in its own message, and end the turn. On the yes: chatbuild.py yes with this question's id, then next (the read of the org goes back with next --org) and sent, one request at a time, saying "
                     "each request's line and no Id, to the end: each record is compared as it is sent, and next then gives the words the reply opens with. A refused or failed request: chatbuild.py refused, say its line, and stop")
                    + (SAY_NEW if any("in place of yes" in x for x in default_lines(plan)) else "")})


def remove_prefill(org, prefill_id: str) -> bool:
    """Delete the Pre-fill Template the package made with a template this build created, once that template is gone.
    Only while it is still a Pre-fill Template and no template or section names it (templates can share one)."""
    submission = N + "Form_Submission__c"
    if not re.fullmatch(r"[a-zA-Z0-9]{15,18}", prefill_id or ""):
        return False
    if not org.query(f"SELECT Id FROM {submission} WHERE Id = '{prefill_id}' AND {N}IsPrefillTemplate__c = true"):
        return False
    for obj in (N + "Form_Template__c", N + "Form_Template_Page_Section__c"):
        if N + "Prefill_Template__c" in org.fields(obj) and org.query(f"SELECT Id FROM {obj} WHERE {N}Prefill_Template__c = '{prefill_id}' LIMIT 1"):
            return False
    org.delete([prefill_id])
    return True


# The specialist checks. A Repeater or Table section, and a new shared or extended record component, are built only with
# the record their own skill's script leaves in plan.json (../../shared/lib/checked.py), so that skill's rules run however
# the route reached this build: never from keys written by hand, or from a skill read as a plain file and skipped.
SPECIALIST_SECTIONS = {"Repeater": ("build-repeater", "repeater.py"), "Table": ("build-table", "table.py")}
NEW_RECORD_COMPONENTS = {"shared-new": "a new shared", "extend": "an extended (new version)"}


def specialist_problems(plan: dict, mode: str = "metadata") -> list[str]:
    """Each Repeater or Table section, and each shared-new or extend component built as a record component, whose
    owning script has not checked it, or whose plan entry changed since that check. Each names the skill and the command."""
    problems = []
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            kind = section.get("Component_Type__c") or section.get("component_type")
            if kind not in SPECIALIST_SECTIONS:
                continue
            skill, script = SPECIALIST_SECTIONS[kind]
            reason = checked.problem(section, script, rowspec.basis(plan, section))
            if reason:
                problems.append(f"{section_where(section)} is a {kind} section, and {reason}. Load `flow-tool-kit:{skill}` with the "
                                f"Skill tool (in chat, read its SKILL.md), then run: python3 {skill}/scripts/{script} check <spec.json>, "
                                f"then python3 {skill}/scripts/{script} section <spec.json> --out <file>, and put every key it writes "
                                "(checked included) on this section")
    for c in plan.get("components") or []:
        decision = c.get("decision")
        if decision not in NEW_RECORD_COMPONENTS or built_shape(c, mode) != "record":
            continue
        reason = checked.problem(c, "component.py", checked.component_basis(plan, c))
        if reason:
            problems.append(f"component {c.get('key')} is {NEW_RECORD_COMPONENTS[decision]} record component, and {reason}. Load "
                            "`flow-tool-kit:build-form-component` with the Skill tool (in chat, read its SKILL.md), ask its reuse "
                            "question, then run: python3 build-form-component/scripts/component.py check-plan <plan.json> "
                            f"--component {c.get('key')} --catalog <catalog.json>")
    return problems


# A Table's New and Edit window loads its row form by name (Edit_FormQualifiedApiName__c; the Page Section Preview reads
# Alternate, bulk edit reads Bulk). A name the org lacks opens an empty window, so the build reads each one first.
ROW_FORM_KEYS = ("Edit_FormQualifiedApiName__c", "Alternate_FormQualifiedApiName__c", "Bulk_FormQualifiedApiName__c")


def table_row_forms(plan: dict) -> dict:
    """{component name, without _v0: where} for every form a Table section's window loads by name."""
    named: dict = {}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            if (section.get("Component_Type__c") or section.get("component_type")) != "Table":
                continue
            for key in ROW_FORM_KEYS:
                name = section.get(key) or section.get(N + key)
                if name:
                    named.setdefault(str(name).removesuffix("_v0"), section_where(section))
    return named


def row_form_gate(plan: dict, in_org, made=(), chat: bool = False) -> None:
    """Refuse the build, before anything is written, while a Table names a row form that is neither in the org's Form
    Components (in_org: the names found there) nor created by this same build (made)."""
    here = {str(n).removesuffix("_v0") for n in [*in_org, *made]}
    missing = sorted(f"{name} ({where})" for name, where in table_row_forms(plan).items() if name not in here)
    if not missing:
        return
    said = ("A Table's New and Edit window loads its row form by name, and this org's Form Components have none by these names: " +
            ", ".join(missing) + ". The window would open empty, so nothing was written. ")
    if chat:
        raise BuildError(said + "Chat creates no new form component, so a Table from chat needs a row form the org already has. Ask the person "
                         "which they want: import the checked row form first (Form Components, Import Form Component) and build again, or "
                         "build these rows as a Repeater now, whose questions go on the section itself.")
    raise BuildError(said + "Build the row form first (build-form-component, as a record or metadata component), or correct table.row_form "
                     "in the Table spec and run table.py section again.")


def specialist_gate(plan: dict, mode: str = "metadata") -> None:
    """Refuse the build, before anything is read or written, while a specialist check is missing."""
    problems = specialist_problems(plan, mode)
    if problems:
        raise BuildError("Not built: a specialist skill's check is missing, so its rules never ran:\n  " + "\n  ".join(problems))


SUGGESTED = {"signature": "the built-in signature", "certify": "one I certify statement", "county": "County in its own section"}


def suggestion_problems(plan: dict, ir: dict | None = None) -> list[str]:
    """What the design suggested adding to an application (the plan's `suggestions`, and the reader's suggestion findings
    in ir.json) and nobody has approved or declined yet. Each is one line: what it is and where its answer stands."""
    answers: dict = {}
    for s in plan.get("suggestions") or []:
        if isinstance(s, dict) and s.get("kind"):  # a brief's suggested section is one answer each (issue 542)
            key = f"section {s.get('title') or s.get('section')}" if s["kind"] == "section" else s["kind"]
            answers[key] = str(s.get("status") or "").strip().lower()
    found = [f["kind"] for f in (ir or {}).get("findings") or [] if isinstance(f, dict) and f.get("source") == "suggestion" and f.get("kind")]
    kinds = [k for k in dict.fromkeys([*answers, *found]) if answers.get(k) not in ("approved", "declined")]
    return [f"{k} ({SUGGESTED.get(k, 'a suggested addition')}): " +
            (f"its status is {answers[k]!r}" if answers.get(k) else "it has no answer in the plan's suggestions") for k in kinds]


def suggestion_gate(plan: dict, folder: pathlib.Path | None = None) -> None:
    """Refuse the build while a suggested addition has no answer: built, it would be added silently; left out, dropped so."""
    ir, path = None, folder / "ir.json" if folder else None
    if path and path.exists():
        try:
            ir = json.loads(path.read_text())
        except ValueError:
            ir = None
    problems = suggestion_problems(plan, ir if isinstance(ir, dict) else None)
    if problems:
        raise BuildError("Not built: the design suggests additions nobody has approved or declined yet:\n  " + "\n  ".join(problems) +
                         "\nShow each on the design and ask the person to approve or decline it, record the answer in the plan's "
                         "suggestions ({kind, status}, approved or declined), then build again.")


def write_pages_and_sections(org, template_id: str, pages: list, sections: list, report: dict) -> dict:
    """Writes them, and answers with what it wrote that a person reads, by each record's Id (build.wrote)."""
    page_object, section_object = N + "Form_Template_Page__c", N + "Form_Template_Page_Section__c"
    pages = [chatbuild.storable_record(page_object, p) for p in pages]  # what Salesforce takes out of a rich text is not written
    sections = [(key, chatbuild.storable_record(section_object, record)) for key, record in sections]
    existing_pages = org.query(f"SELECT Id, {N}ExternalId__c FROM {page_object} WHERE {N}Form_Template__c = '{template_id}'")
    page_ids = {p.get(N + "ExternalId__c"): p["Id"] for p in existing_pages if p.get(N + "ExternalId__c")}
    to_update = [{"attributes": {"type": page_object}, "Id": page_ids[p[N + "ExternalId__c"]], **p} for p in pages if p[N + "ExternalId__c"] in page_ids]
    to_insert = [{"attributes": {"type": page_object}, N + "Form_Template__c": template_id, **p} for p in pages if p[N + "ExternalId__c"] not in page_ids]
    if to_update:
        org.save("PATCH", to_update)
    if to_insert:
        for record, new_id in zip(to_insert, org.save("POST", to_insert)):
            page_ids[record[N + "ExternalId__c"]] = new_id
    report["updated"]["pages"], report["created"]["pages"] = len(to_update), len(to_insert)
    # Every section is recreated: the package overwrites a section's ExternalId__c on every save. This also clears the
    # default section the package adds to each new page.
    existing_sections = org.query(f"SELECT Id FROM {section_object} WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '{template_id}'")
    if existing_sections:
        org.delete([s["Id"] for s in existing_sections])
    inserts = [{"attributes": {"type": section_object}, **record, N + "Form_Template_Page__c": page_ids[page_key]} for page_key, record in sections]
    made = org.save("POST", inserts) if inserts else []
    wrote = {page_ids[p[N + "ExternalId__c"]]: {"of": p[N + "ExternalId__c"], "texts": chatbuild.texts_in(page_object, p)} for p in pages}
    wrote.update({new_id: {"of": r.get(N + "ExternalId__c"), "texts": chatbuild.texts_in(section_object, r)} for new_id, r in zip(made, inserts)})
    report["deleted"]["sections"], report["created"]["sections"] = len(existing_sections), len(inserts)
    wanted = {p[N + "ExternalId__c"] for p in pages}
    # The default page a new template gets has no ExternalId__c, so it goes here too
    stale = [p["Id"] for p in existing_pages if p.get(N + "ExternalId__c") not in wanted]
    if stale:
        org.delete(stale)
    report["deleted"]["pages"] = len(stale)
    counts: dict = {}
    for row in org.query(f"SELECT {N}Form_Template_Page__c FROM {section_object} WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '{template_id}'"):
        counts[row[N + "Form_Template_Page__c"]] = counts.get(row[N + "Form_Template_Page__c"], 0) + 1
    planned: dict = {}
    for page_key, _ in sections:
        planned[page_ids[page_key]] = planned.get(page_ids[page_key], 0) + 1
    differs = {pid: counts.get(pid, 0) - planned.get(pid, 0) for pid in set(counts) | set(planned) if counts.get(pid, 0) != planned.get(pid, 0)}
    if differs:
        raise BuildError(f"Section counts in the org differ from the plan on pages {differs}")
    return wrote


def count_rules(org, template_id: str, created: dict, kinds: dict) -> dict:
    built = {"page": 0, "section": 0, "field": 0}
    for row in org.query(f"SELECT {N}Conditional_Logic__c FROM {N}Form_Template_Page__c WHERE {N}Form_Template__c = '{template_id}'"):
        built["page"] += 1 if row.get(N + "Conditional_Logic__c") else 0
    for row in org.query(f"SELECT {N}Conditional_Logic__c, {N}FormConfigJSON__c FROM {N}Form_Template_Page_Section__c "
                         f"WHERE {N}Form_Template_Page__r.{N}Form_Template__c = '{template_id}'"):
        built["section"] += 1 if row.get(N + "Conditional_Logic__c") else 0
        config = shortform.section_form(row.get(N + "FormConfigJSON__c"))
        inner = config.get("formJsonConfig") or {}
        built["field"] += len(next((v for k, v in inner.items() if k.endswith("__conditionalLogic__r")), None) or [])
        if config.get("formSelectionMode") == "component":
            name = (config.get("formQualifiedApiName") or "").removesuffix("_v0")
            # A shared component the plan owns carries the plan's field rules; an extend copy's rules are the original's own
            built["field"] += (created.get(name) or {}).get("rules", 0) if (created.get(name) or {}).get("kind") in ("shared", "one-off") else 0
    return built


def mark_records_mode(components: dict, run, report: dict) -> None:
    """Records mode: each component the plan marks metadata is built as a record component instead. Say so, and record
    it on the plan (components[].built_shape) and in the report (convert_later), so convert-to-metadata can convert it
    once the project moves to metadata."""
    report["convert_later"] = []
    for c in components.values():
        if built_shape(c, run.mode) != shape_of(c):
            name = placed_name(c, run.family, run.form_ids, run.mode)
            c["built_shape"] = "record"
            report["convert_later"].append({"key": c.get("key"), "component": name, "decision": c.get("decision"),
                                            "planned_shape": shape_of(c), "built_shape": "record"})
            report["warnings"].append(f"component {c.get('key')}: planned as a metadata component; records mode builds {name} as a record "
                                      "component instead (convert-to-metadata converts it later)")


def completeness(run) -> dict:
    """Records mode: whether every question is in the draft. A draft missing a question is never reported as complete,
    and each missing question is named, so the reply can name them too."""
    out = {"complete": not run.missing_questions, "missing_questions": run.missing_questions}
    if run.missing_questions:
        out["incomplete"] = (f"This draft is not complete: {len(run.missing_questions)} question{'s are' if len(run.missing_questions) != 1 else ' is'} "
                             "missing until their new fields are created: " + "; ".join(q["question"] for q in run.missing_questions) + ".")
    return out


def follow_ups(plan: dict, components: dict, run, template_fields: dict, handoff_list: list, proposed: dict, dry_run: bool = False) -> list[dict]:
    """Records mode: what cannot be done without a metadata deploy, named for Claude Code instead of failing the build.
    Nothing here is done by this build."""
    out = []
    if run.pending:
        out.append({"follow_up": "new fields", "names": sorted({f"{obj}.{f['field']}" for obj, f in newfields.new_fields(plan) if bare_field(f["field"]) in run.pending}), "skill": "build-template (scripts/newfields.py)",
                    "what": "Ask once (newfields.py --list prints the fields and the ask), and on the yes create the fields and their permission "
                            "set, deploy them, then rebuild: until then the draft is not complete, the form leaves them out (missing_questions), "
                            "and any rule that reads them waits for them."})
        if run.parked:
            out.append({"follow_up": "rules waiting for new fields", "skill": "build-template (rebuild once the new fields are deployed)",
                        "names": [f"{p['where']}: {p['label']} (reads {', '.join(p['reads'])})" for p in run.parked],
                        "what": "Each rule reads a new field the form leaves out. A rule on a field the object does not have stops its "
                                "section from drawing, so the build left the rule out: until the rebuild, what it shows or hides always shows."})
    elif dry_run and proposed:
        out.append({"follow_up": "new fields", "names": sorted(f"{obj}.{f['field']}" for obj, f in newfields.new_fields(plan)), "skill": "build-template (scripts/newfields.py)",
                    "what": "The plan proposes these fields. Check each in the org (FieldDefinition through the connector) before writing any "
                            "record; if it lacks any, run the dry run again with --missing-fields naming them: it stops, and newfields.py --home "
                            "asks where their answers go. Never create a form while a field it needs has no home."})
    if run.picklist_gaps and run.chat:  # issue 631: read from the org, each field with exactly the values it lacks
        out.append({"follow_up": "picklist values", "skill": "build-template (newfields.py --chat value), or Setup",
                    "names": [f"{g['label']} ({g['field']}): {', '.join(g['missing'])}" for g in run.picklist_gaps],
                    "values": [{"field": g["field"], "value": v} for g in run.picklist_gaps for v in g["missing"]],
                    "what": "These choices are not on their field's list in the org, so the form does not show them until they are added."})
    elif run.picklist_gaps:
        out.append({"follow_up": "picklist values", "skill": "Setup, Object Manager: the field's values, then the record type's picklist values",
                    "names": [f"{g['field']}: {', '.join(g['missing'])} ({g['record_type']} record type)" for g in run.picklist_gaps],
                    "what": "The form offers only the planned values the field has for that record type, so these do not show until they "
                            "are added (a picklist value is metadata). The form already lists them, so no rebuild is needed."})
    elif dry_run and not run.picklists_read:
        planned_choices = sorted({f"{obj}.{f['field']}" for _, obj, f in written_fields(plan, components, run.names)
                                  if picklists.is_choice(f) and run.kept(f)})
        if planned_choices:
            out.append({"follow_up": "picklist values", "skill": "the Salesforce connector (picklist values by record type)", "names": planned_choices,
                        "what": "Check each planned option is a value of the field for the record type the form uses (on Form Submission, "
                                "the one named Default): a value the field lacks never shows. List each missing one to add in Setup."})
    if run.chat and run.picklists_field_wide:  # PicklistValueInfo is the field's whole list: a record type can still leave a value out
        out.append({"follow_up": "picklist values by record type", "skill": "Setup, Object Manager: the record type's picklist values",
                    "names": run.picklists_field_wide,
                    "what": "Chat checked each planned choice against the field's whole list in the org. Whether the record type the form uses (on "
                            "Form Submission, the one named Default) has each value was not checked: a value the record type leaves out never shows."})
    by_name = {c.get("name"): c for c in components.values() if c.get("name")}

    def kind(name: str) -> str | None:  # what the org says, else the catalog's shape the plan carries
        return (run.kinds.get(name) or (None,))[0] or (by_name.get(name) or {}).get("shape")

    updates = [h["component"] for h in handoff_list if h.get("action") == "update" and kind(h["component"]) == "metadata"]
    if updates:
        out.append({"follow_up": "update a shared metadata component", "names": updates, "skill": "build-form-component",
                    "what": "The approved update changes a metadata component, which is a deploy; until then the section shows it as it is."})
    for skill, label in (("build-flow-section", "Flow Sections"), ("build-custom-lwc", "custom LWCs")):
        names = [h.get("flow") or h.get("component") for h in handoff_list if h.get("skill") == skill]
        if names and skill == "build-custom-lwc" and run.chat:  # issue 630: never a deploy "from Claude Code" told to someone in chat
            missing = {h["component"] for h in handoff_list if h.get("skill") == skill} & set(run.parts_missing.values())
            out.append({"follow_up": label, "names": names, "skill": skill,
                        "what": ("Not from chat: a custom component is code, and no connector route deploys code. " +
                                 (f"{', '.join(sorted(missing))} {'is' if len(missing) == 1 else 'are'} not in the org yet: until a developer builds "
                                  "and deploys it (build-custom-lwc), its section asks its questions directly, or is left out when it has none; then the "
                                  "section is pointed at it in Form Builder." if missing else "The org has them, and the sections point at them."))})
        elif run.chat and (missing := sorted(set(names) & set(run.parts_missing.values()))):  # issue 656: a form never points at a flow the org lacks
            one = len(missing) == 1
            out.append({"follow_up": label, "names": names, "skill": skill, "not_there": missing,
                        "what": f"{', '.join(missing)} {'is' if one else 'are'} not in the org, turned on, yet: until {'it is' if one else 'they are'} built and "
                                f"turned on (build-flow-section), {'its section asks its' if one else 'their sections ask their'} questions directly, or "
                                f"{'is' if one else 'are'} left out with none; then point the section at the flow in Form Builder."})
        elif names:
            out.append({"follow_up": label, "names": names, "skill": skill,
                        "what": f"The sections already name them; the {label} themselves are metadata, built and deployed from Claude Code."})
    if run.payment_waits:
        out.append({"follow_up": "payment", "names": [run.payment_waits["name"] or run.payment_waits["label"]], "skill": paymentstep.SKILLS.get(run.payment_waits["kind"], "build-custom-lwc"),
                    "what": paymentstep.left_off(run.payment_waits)})
    elif dry_run and not run.chat and (waits := paymentstep.waits_for(plan)):
        out.append({"follow_up": "payment", "names": [waits["name"] or waits["label"]], "skill": "build-template", "what": paymentstep.waiting(waits) + "."})
    emails = next((h["emails"] for h in handoff_list if h.get("skill") == "build-email-templates"), None)
    if emails:
        out.append({"follow_up": "email templates", "names": sorted(set(emails.values())), "skill": "build-email-templates",
                    "what": "The template already names them; until they exist the package sends its built-in emails. Build them from "
                            "Claude Code when they need a deploy."})
    labels = run.labels_pending or ({name: [] for name in formlabels.wanted(plan)} if dry_run else {})
    if labels:
        out.append({"follow_up": "Form Labels", "names": [f"{name} ({', '.join(langs)})" if langs else name for name, langs in sorted(labels.items())],
                    "skill": "build-template (scripts/formlabels.py)",
                    "what": ("Check each in the org (Form Label by API name, and its translations); " if dry_run and not run.labels_pending else "") +
                            "Form Labels and their translations are custom metadata, written by formlabels.py and deployed from Claude Code. "
                            "Until then the words show nothing where the token is."})
    if run.untagged:
        out.append({"follow_up": "Section Tags", "names": sorted(run.untagged), "skill": "Setup, Picklist Value Sets, Data Conversion Tag(s)",
                    "what": "Section Tag is a restricted picklist: add each value, then rebuild. Until then those sections carry no tag, so the "
                            "prefill flow's Related Records step finds no section for them."})
    if run.prefill_state in ("missing", "inactive"):
        out.append({"follow_up": "prefill flow", "names": [prefill_flow(plan)], "skill": "Flow Builder (Claude Code for a deploy)",
                    "what": "The template names it; build and activate it before the form is opened, or the form shows that its default answers "
                            "could not be loaded."})
    if template_fields.get(N + "Attach_PDF_Confirmation__c"):
        out.append({"follow_up": "answers PDF running user", "names": ["Form Submission Convert trigger"], "skill": "build-template (scripts/runninguser.py)",
                    "what": "The Platform Event Subscriber Config is metadata; until it is deployed the confirmation email goes without the PDF."})
    return out


def handoffs(plan: dict, components: dict, run=None) -> list[dict]:
    """What other skills do: a metadata component the plan names and the org does not have yet, and an approved update to
    a shared component, first (build-form-component makes them, before the template is walked), then Flow Sections,
    custom LWCs, then the emails."""
    out = []
    for c in components.values():
        if run is not None and c.get("decision") in OWNED and built_shape(c, run.mode) == "metadata":
            name = owned_name(c, run.family, run.form_ids)
            if run.kinds.get(name, ("",))[0] != "metadata":
                out.append({"skill": "build-form-component", "action": "build metadata", "component": name, "key": c.get("key"),
                            "decision": c.get("decision"), "extends": c.get("name") if c.get("decision") == "extend" else None})
    out += [{"skill": "build-form-component", "action": "update", "component": c["name"], "changes": c.get("changes"),
             "shared_change_reason": c.get("shared_change_reason"), "reaches": (c.get("usage") or {}).get("consumers") or []}
            for c in components.values() if c.get("decision") == "update" and c.get("name")]
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            if section.get("Component_Type__c") == "Flow":
                out.append({"skill": "build-flow-section", "section": section.get("Title__c"), "flow": section.get("FlowApiName__c"),
                            "what": (components.get(section.get("component")) or {}).get("what_it_does")})
            elif section.get("Component_Type__c") == "Lightning Web Component":
                out.append({"skill": "build-custom-lwc", "section": section.get("Title__c"), "component": section.get("lwcComponentName__c"),
                            "what": (components.get(section.get("component")) or {}).get("what_it_does")})
    emails = {k: v.get("name") for k, v in (plan.get("emails") or {}).items() if isinstance(v, dict) and v.get("name") and k in ("confirmation", "saved", "resume")}
    if emails:
        out.append({"skill": "build-email-templates", "emails": emails})
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a draft Form Template from plan.json")
    parser.add_argument("plan")
    parser.add_argument("--org", help="the org alias; the Salesforce CLI's default org when left out")
    parser.add_argument("--config", help="flow-tool-kit.json (default: found beside the plan or in a folder above it)")
    parser.add_argument("--dry-run", action="store_true", help="no org: print every record and component the build would write")
    parser.add_argument("--out", help="write the full report (with --dry-run, every record) to this file")
    parser.add_argument("--refresh-headers", action="store_true", help="rewrite the org's Compact or Split header component from the current settings")
    parser.add_argument("--chat", action="store_true", help="with --dry-run: the reads, then the question and the ordered single requests chat sends")
    parser.add_argument("--resume", help="with --chat: the requests file of a build another chat started, to go on from the plan and the org's reads")
    parser.add_argument("--org-rows", help="with --chat: the rows the reads brought back: a folder with a file for each, or one JSON file by key")
    parser.add_argument("--missing-fields", help="records mode, with --dry-run (chat): comma-separated proposed new fields the org lacks; "
                                                 "the build writes nothing and says what to ask")
    parser.add_argument("--leave-out-new-fields", action="store_true",
                        help="records mode, Claude Code only, never in chat: only when the person chose a draft without the questions "
                             "whose new fields the org lacks")
    parser.add_argument("--brand-org-wide", action="store_true",
                        help="only when the person, asked for this build, said the brand goes org-wide: it changes every form with no style of its own. Any other "
                             "answer, or none, leaves this out and the brand stays on this Form Template")
    parser.add_argument("--form-url", help="the form's own public address, for the rendered check (default: found on the org's active sites)")
    parser.add_argument("--asked", help="the id this command printed with its question, once the person said yes to that question. Without it, or "
                                        "when the plan, the org or the form changed since, a build writes nothing and prints the question to ask")
    parser.add_argument("--words", help="with --asked: the person's whole answer, as they typed it. It is read as chat's is: one that is not a plain yes builds "
                                        "nothing, and the words the question does not say are named")
    parser.add_argument("--answered", help="with --dry-run --chat: the requests file whose build question had the yes, with --reuse for the matches it "
                                           "named; the new file carries that yes, and only what the question did not name is asked")
    parser.add_argument("--org-read", help="with --approved: the lines that reply gave from the ORG READ (production, a form of the same name), as it gave them")
    parser.add_argument("--approved", help="with --dry-run --chat --out: their whole message that said yes to the reply after the first canvas (approvedlist.py)")
    parser.add_argument("--reuse", default="", help="with --asked: comma-separated component library matches the person's yes named to reuse "
                                                    "(the component's name or label, as the question listed them); every match it does not name is built new")
    parser.add_argument("--new", action="append", default=[], help="a section the person said to build new, of those the build question reuses by default (once for "
                                                                   "each; all for every one). The question it prints is asked again")
    parser.add_argument("--give-to", help="with --dry-run --chat, when the form needs new fields: who the question names for their permission set, by the name "
                                          "Setup shows, or nobody (default: the account this chat is connected with)")
    parser.add_argument("--create-fields", action="store_true", help="with --dry-run --chat: the person chose new fields over the generic ones that fit")
    parser.add_argument("--clear-default", action="store_true", help="with --dry-run --chat, on a form that is built: they asked to clear Flow Tool Kit's default "
                                                                    "component from the sections that never show it")
    parser.add_argument("--no-library", action="store_true", help="with --dry-run --chat: the person said not now to the reuse "
                                                                   "question; every section is built new, and the build question says so")
    parser.add_argument("--asset-rows", help='with --dry-run (chat): a JSON file, {"assets": [<ContentAsset rows>], "namespace": <the org\'s '
                                             "NamespacePrefix or null>}, so each image name gets its own prefix")
    args = parser.parse_args(argv)
    approvedlist.goes_with(args, parser)
    args.org_rows = newfields.rows_there(args.org_rows)
    if args.chat and not args.dry_run:
        parser.error("--chat goes with --dry-run: the requests are sent through the connector, never by this command")
    path = pathlib.Path(args.plan)
    try:
        newfields.keeps_its_inputs(args.out, answered=args.answered, org_rows=args.org_rows, plan=args.plan, resume=args.resume)
    except ValueError as error:
        raise BuildError(str(error)) from None
    past = changeanswers.by_hand(path, args.org_rows) if args.chat else []
    if past:  # a copy of an answer from the change before looks as new as any (issue 740)
        return handanswers.stop(past, path, args.org_rows, args.out)
    plan = json.loads(path.read_text())
    build_record(plan)
    if apiname.mend_plan(plan):  # the form is saved with these names, and the email step makes its templates under them (issue 712)
        path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    plan = newest_library(path, plan)
    review, not_reused = None, ""
    drift = canvasdrift.lines(path, plan) if not args.approved else None  # what the plan changes from the approved canvas: before the redraw below draws it again
    if args.approved:  # a name or a field the reply asked for, given in that same yes, is no change to ask about (issue 748)
        plan, drift, not_reused = yesgives.into_build(path, plan, args.approved, canvasdrift.drawn(path, plan), lambda now, before: canvasdrift.lines(path, now, before), canvas_question(plan))
    promised = []
    if not args.chat:  # chat knows whether the emails are on once it has read the form (chat_facts)
        sends = respondenttexts.given(plan, "Send_Confirmation__c")
        promised = respondenttexts.settle_promise(plan, bool((plan.get("emails") or {}).get("confirmation")) if sends is None else bool(sends), source_words(plan, path.parent))
        if promised and not args.dry_run:
            path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
        drift = [*drift, *formchange.news(plan, promised)]
    if not args.dry_run:
        review = reviewpage.redraw(path, plan, args.config)  # the design check again, and the page drawn from what is built
        plan = json.loads(path.read_text())
        earlier = plan.get("build", {}).pop("review_page_asked", None)  # the page changed when the question was printed, and nobody was told since
        if review and earlier and review.get("redrawn") and not review.get("changed"):
            review = earlier
        drift = drift or plan.get("build", {}).pop("canvas_changes_asked", None) or []  # named in the question asked, redrawn since
    looked_up = chatbuild.saved_answers(args.asset_rows) if args.asset_rows else {}
    settings = {**org_settings(plan, find_config(path, args.config)), "brand_org_wide": args.brand_org_wide,
                "asset_namespace": looked_up.get("namespace"), "catalog": newfields.find_catalog(plan, path, args.config),
                "canvas_changes": drift, "promised": promised, "give_to": args.give_to, "create_fields": args.create_fields, "clear_default": args.clear_default,
                "run_with": [*(["--create-fields"] if args.create_fields else []), *(["--clear-default"] if args.clear_default else []), *(["--refresh-headers"] if args.refresh_headers else []),
                             *(["--brand-org-wide"] if args.brand_org_wide else []),
                             *(x for flag, value in (*(("--new", x) for x in args.new), ("--config", args.config), ("--give-to", args.give_to), ("--resume", args.resume), ("--asset-rows", args.asset_rows)) if value for x in (flag, value))]}
    if args.chat and args.no_library and not (plan.get("intake") or {}).get("library_declined"):
        plan.setdefault("intake", {})["library_declined"] = True  # "Not now" to the reuse question: said in the build question
        path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    if args.chat and not args.resume:
        fromlibrary.there(plan, path)
    if args.chat and not reuse_checked(plan):
        stop = reuse_stop(plan)
        if args.out:  # replace an earlier dry run's requests, so none of them can be sent
            pathlib.Path(args.out).write_text(json.dumps(stop, indent=1, ensure_ascii=False))
        print("Nothing was read or built: this design was never checked against your org's own form components. "
              f"Ask the question below first (exit {NOT_ASKED}: not a failure).")
        print(json.dumps(stop, indent=1, ensure_ascii=False))
        return NOT_ASKED
    saved = plan  # as its file has it: the matches a plain yes reuses are written there with the yes, never before (issue 693)
    plan, wrong = with_defaults(plan, args.new) if not args.answered else (plan, [])  # with --answered they were settled by its yes
    if wrong:
        fits = [c["library_match"] for c in library_asks(saved) if reusedcomponent.by_default(c["library_match"])]
        print(f"Nothing was built: {', '.join(wrong)} is not a section this build reuses a component for. "
              f"They are: {', '.join(str(m.get('section') or m['name']) for m in fits) or 'none'}.")
        return 2
    sforg.SAYING["on"] = not args.dry_run  # one line per stage on stderr while it reads and writes; a dry run reads no org
    org = None if args.dry_run else Org(args.org)
    if org is not None:
        specialist_gate(plan, build_mode(plan))
        suggestion_gate(plan, path.parent)
        settings["build_with"] = {"out_dir": path.parent, "refresh_headers": args.refresh_headers, "leave_out_new_fields": args.leave_out_new_fields,
                                  "asset_rows": chatbuild.answer_rows(looked_up["assets"]) if looked_up.get("assets") else looked_up.get("assets")}
        question = ask_first(plan, org, settings)

        def ask_it(plan: dict, question: dict, written: list, why: str = "") -> int:
            if review and review.get("changed"):
                plan.setdefault("build", {})["review_page_asked"] = review
            if drift:
                plan.setdefault("build", {})["canvas_changes_asked"] = drift  # the redraw above put them on the canvas: the answer is still to these
            if (review and review.get("changed")) or drift:
                path.write_text(json.dumps({**saved, "build": plan["build"]}, indent=1, ensure_ascii=False))
            print((f"Nothing on the form was changed. Before it stopped it had written {', '.join(written)}: " if written else "Nothing was built: ")
                  + (f"{why}." if why else "the plan, the org or the form is not what that question was asked about, so it is asked again." if args.asked else
                     "this build has not been asked about yet.") + f" Ask the question below and run it again on a yes (exit {NOT_ASKED}: not a failure).")
            short = chatbuild.ask_short(question["answer_to"], why) if why else question["ask"]  # they have the list: only what the answer left open is asked (issue 723)
            print(json.dumps({"ask": short, "asked": question["asked"], **({"review_page": review} if review else {}),
                              **({"written_before_it_stopped": written} if written else {"nothing_was_written": True}), **({"refused": why} if why else {"changed": "The plan, the org or the form is not what that question was asked about."} if args.asked else {}),
                              "next": "ask it, as written, in its own message, and end the turn. On a plain yes to it, run the same command with --asked "
                                      + question["asked"] + " --words \"<their whole answer, as they typed it>\". There is nothing to fix and nothing to retry before that yes"
                                      + (". A yes that names component library matches adds --reuse <those names>; every match it does not name is built new"
                                         if library_asks(plan) else "")
                                      + (SAY_NEW if any("in place of yes" in x for x in default_lines(plan)) else "")}, indent=1))
            return NOT_ASKED

        if args.asked != question["asked"]:
            return ask_it(plan, question, [])
        why = chatbuild.why_not(question["answer_to"], args.words) if args.words is not None else None
        if why:
            return ask_it(plan, question, [], why)

    if args.chat and args.answered:
        unasked = chatbuild.not_listed(plan, chatbuild.load(pathlib.Path(args.answered)))
        if unasked:
            raise BuildError("Nothing was built: the component library was refreshed after that question, and what it fits is not the same now: " + " ".join(unasked)
                             + " Run the dry run again without --reuse and --answered, and ask its question.")
    reuse = [x.strip() for x in args.reuse.split(",") if x.strip()]
    if reuse or (org is not None and (library_asks(plan) or default_lines(plan))):  # the answers to the library lines of the yes just given (issue 545)
        wrong = take_library_answers(plan, reuse)
        if wrong:
            valid = ", ".join(f"{reusedcomponent.label(c['library_match'])} ({c['library_match']['name']})" for c in unanswered(plan))
            print(f"Nothing was built: {', '.join(wrong)} is not a component library match this plan asks about. "
                  f"The matches: {valid or 'none'}.")
            return 2
        path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
        saved = plan

    def remember(template_id: str, key: str) -> None:
        plan.setdefault("build", {}).update({"org": args.org or "default", "template_id": template_id, "key": key})
        path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))

    missing = [x.strip() for x in (args.missing_fields or "").split(",") if x.strip()]
    settings["library_yes"], settings["answered_file"] = bool(reuse or args.answered), args.answered
    settings["as_planned"] = json.loads(json.dumps(plan)) if args.chat else None  # before the build fills anything in (issue 676)
    settings["planned_from"] = chatbuild.of_plan(json.loads(path.read_text())) if args.chat else None
    if args.chat and not args.resume and fromlibrary.used(plan):
        settings["library"] = fromlibrary.for_build(plan, path, settings.get("audiences"))
    if args.chat and not args.answered and not args.org_rows:
        orgfacts.unchecked(path.parent)
    try:
        rows = {**wholebuild.still_stands(args.answered), **newfields.org_rows(args.org_rows, form_name(plan))} if args.chat else None
        report = build(plan, org, args.dry_run, settings, path.parent, remember, args.refresh_headers, missing, args.leave_out_new_fields,
                       chatbuild.answer_rows(looked_up["assets"]) if looked_up.get("assets") else looked_up.get("assets"), rows,
                       newfields.saved_rows(args.resume) if args.chat and args.resume else None,
                       None if org is None else question["texts"])
    except AskedAgain as stop:  # the question again, of the plan as it is saved and of the form as it is now
        plan = saved = json.loads(path.read_text())
        return ask_it(plan, ask_first(plan, org, settings), stop.written)
    except NewFieldsNeedAHome as stop:
        if args.out:  # replace an earlier dry run's requests, so none of them can be sent
            pathlib.Path(args.out).write_text(json.dumps(stop.report(), indent=1, ensure_ascii=False))
        raise
    if isinstance(getattr(org, "stopped", None), OrgTimeout):  # a call that ran out of time, where a caller went on without its answer: the build still stops
        raise org.stopped
    if not args.dry_run:
        if review:
            report["review_page"] = review
            plan.setdefault("build", {})["review_page"] = review  # the round trip says so too while the page is older than the build
        else:
            plan.get("build", {}).pop("review_page", None)
        builtrecord.built(plan)
        plan.get("build", {}).pop("rendered", None)  # the last build's check says nothing about this one
        path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))  # keeps build.prefix and form_ids, so a rebuild keeps every name
        report = rendered.after_build(path, plan, org, settings, report, args.form_url)
    if args.chat and not args.answered and args.org_rows and report.get("requests") and library_asks(plan):  # a yes that names one settles it by itself (issue 705)
        more = reuseyes.reads_before(settings["as_planned"], library_asks(plan), lambda chosen: build(
            chosen, None, True, {**settings, "library_yes": True, "as_planned": json.loads(json.dumps(chosen))}, path.parent, None, args.refresh_headers, missing, args.leave_out_new_fields,
            chatbuild.answer_rows(looked_up["assets"]) if looked_up.get("assets") else looked_up.get("assets"), newfields.org_rows(args.org_rows, form_name(plan)),
            newfields.saved_rows(args.resume) if args.resume else None), take_library_answers)
        report = {"build_mode": report["build_mode"], "reads": more, "next": READ_ON} if more else report
    if args.chat and args.answered:
        whole = chatbuild.load(pathlib.Path(args.answered))
        report = carry_yes(report, whole, reuse, made_field_lines(plan), args.org_rows)
        if whole.get("whole"):
            pathlib.Path(args.answered).write_text(json.dumps(whole, indent=1, ensure_ascii=False))
    if args.chat and report.get("requests"):
        report["plan"] = str(path)
        if args.org_rows:
            report["rows_file"] = str(args.org_rows)
            chatbuild.sealed(report)
        if report.get("whole") and report.get("yes") and args.out and not report.get("from_library"):  # the reuse is written, and what the form needs is still to be created
            report["next"] = wholebuild.next_steps(report, args.out)
            chatbuild.sealed(report)
        report = approvedlist.take(report, args.approved, plan, canvasdrift.drawn(path, plan), args.out, args.org_read, not_reused)
        if report.get("yes") and args.approved and not report.get("from_library"):
            orgfacts.checked(path.parent, report, args.org_rows)  # read after that yes, for what its steps work out. Which org a change goes to is each step's own read (chatbuild.org_ask)
    if args.chat and report.get("requests"):
        report["plan_is"] = chatbuild.bound_to(json.loads(path.read_text(encoding="utf-8")))  # the design these requests are made from, bound to them (issue 740)
        chatbuild.sealed(report)
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.out:
        pathlib.Path(args.out).write_text(text)
    print(text if args.out is None and len(text) < 6000 else json.dumps({k: v for k, v in report.items() if k not in ("template", "pages", "sections", "components_to_create", "requests", "plan_build", "whole", "as_planned", "run_with", *(("ask", "question", "yes_to", "yes", "yes_id", "session") if report.get("yes") else ()))}, indent=1))
    return 1 if (report.get("rendered") or {}).get("status") == "failed" else 0


if __name__ == "__main__":
    try:
        sys.exit(stopfirst.run(main))
    except chatbuild.Steps as first:  # nothing is wrong: something else comes first
        print(first)
    except BuildError as error:
        sys.exit(f"build-template: {error}")
