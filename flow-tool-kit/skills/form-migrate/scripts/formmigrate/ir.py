"""The intermediate representation every source adapter produces.

The IR is the contract. A source adapter's only job is to emit one of these;
everything downstream - the Field Plan, the validator, the client questions, the
workbook, and the `build-form-component` skill that authors the rebuild - reads
the IR and never touches a source file.

Key ordering is stable so two runs over the same inputs diff cleanly: a
regenerated IR that shuffles its keys is useless for spotting what a form
actually changed between exports.

## Coverage is part of the contract, not a nicety

Sources differ in what they can even see. FormAssembly publishes its connector,
so the object graph is *parsed*. A Google Form has no connector and never had
one, so it is *none_exist*. A form somebody screenshotted in a hurry may have
had conditional logic nobody wrote down, which is *not_captured*.

Those three produce an identical-looking IR - an empty list - and exactly one of
them is safe. ``coverage`` is what tells them apart, and ``validate.py`` reads it
to decide whether an empty list is a fact or a hole. An adapter that leaves
coverage unset gets ``unknown``, which is reported, because silence must never
read as completeness.
"""

from __future__ import annotations

import json
import re

from . import conditions as conditions_module

# Bump when a change would make an older ir.json misread rather than merely
# lack a key. Consumers should refuse a major they do not know. 2.1 added the
# optional page-section keys (``structure[].section``, ``fields[].repeat_section``,
# ``fields[].submission_landing``); a 2.0 reader simply does not see them. The optional
# Likert keys (``structure[].likert``, ``fields[].likert_id``, mark_likert) need no bump.
SCHEMA_VERSION = "2.1"

# What a Flow Tool Kit page section draws (``structure[].section.component_type``)
# and the key each kind needs to be rebuilt; the form-bearing kinds need ``form``.
SECTION_COMPONENT_TYPES = ("Field Set", "Repeater", "Table", "Flow", "Lightning Web Component", "Display Text")
_SECTION_PAYLOAD = {"Flow": "flow_api_name", "Lightning Web Component": "lwc_component_name",
                    "Display Text": "text"}

# Tokens inside %%...%% in formulas and skip conditions.
_TOKEN_RE = re.compile(r"%%([A-Za-z0-9_]+)%%")

# What an adapter may claim about each aspect of a form.
#
#   parsed         read from a machine-readable source; trustworthy
#   hand_authored  transcribed by a human from screenshots or a PDF
#   none_exist     the platform has no such concept (a Google Form's connector)
#   not_captured   it exists, nobody captured it - an ACKNOWLEDGED HOLE
#   unknown        the adapter did not say; treated as not_captured, and flagged
COVERAGE_STATES = ("parsed", "hand_authored", "none_exist", "not_captured", "unknown")

# Every aspect an adapter is expected to declare.
COVERAGE_ASPECTS = (
    "structure",       # section/page tree
    "fields",          # the questions themselves
    "options",         # picklist/checkbox choices
    "validation",      # required flags, type constraints
    "conditions",      # conditional visibility
    "connector",       # the Salesforce mapping spec, if the platform has one
    "images",          # banners and inline art
    "custom_scripts",  # injected JavaScript
)

# Aspects with no honest "none_exist": every form has fields and a structure.
_MUST_EXIST = ("structure", "fields")


def new_document(
    platform: str,
    form_id: str = "",
    connector_id: str = "",
    form_name: str = "",
    source_url: str = "",
    coverage: dict | None = None,
) -> dict:
    """Start a contract-valid, empty IR for one form.

    Adapters fill the lists; ``finalize`` orders and checks them. Building the
    skeleton here rather than in each adapter is what keeps a new source from
    quietly omitting a key that downstream indexes without a ``.get``.
    """
    declared = dict(coverage or {})
    return {
        "schema_version": SCHEMA_VERSION,
        "source": {
            "platform": platform,
            "form_id": form_id,
            "form_name": form_name,
            "source_url": source_url,
            "connector_id": connector_id,
            "coverage": {
                aspect: declared.get(aspect, "unknown") for aspect in COVERAGE_ASPECTS
            },
        },
        "form": {
            "form_id": form_id,
            "connector_id": connector_id,
            "section_paths": [],
        },
        "fields": [],
        "structure": [],
        "conditions": [],
        "dependent_picklists": [],
        "connector": {
            "nodes": [],
            "options": {},
            "declared_target_fields": [],
            "branches": [],
        },
        "images": [],
        "custom_scripts": [],
        "findings": [],
    }


def finalize(document: dict, resolver=None) -> dict:
    """Order keys, derive what can be derived, and record contract violations.

    Called by every adapter as its last step. Deriving branch analysis and
    reference resolution HERE rather than per-adapter means a new source gets
    both for free and cannot get them subtly wrong.
    """
    connector = document.setdefault("connector", {})
    connector.setdefault("nodes", [])
    connector["options"] = dict(sorted((connector.get("options") or {}).items()))
    connector["declared_target_fields"] = sorted(
        set(connector.get("declared_target_fields") or [])
    )
    connector["branches"] = analyze_branches(connector["nodes"])

    for entry in document.get("conditions", []):
        tree = entry.get("tree")
        if not tree:
            continue
        entry["references"] = conditions_module.references(tree)
        entry["unresolved_references"] = [
            reference
            for reference in entry["references"]
            if resolver is None or resolver.resolve(reference) is None
        ]
        entry.setdefault("reads_as", conditions_module.describe(tree, resolver))

    # Every source marks the questions that collect sensitive information the same way.
    from . import sensitive, signers

    sensitive.mark(document)
    # And who signs: the built-in signature, the guardian's own fields, and what an application lacks.
    signers.mark(document)
    document["findings"] = list(document.get("findings", [])) + [
        {"source": "contract", "message": message}
        for message in validate_document(document)
    ]
    return document


def validate_document(document: dict) -> list[str]:
    """Contract violations in an adapter's output. Empty means conforming.

    This checks SHAPE, not truth - that the adapter declared what it saw and
    produced trees downstream can read. Whether the parse was *right* is what
    the source-specific sanity checks in the SKILL are for.
    """
    problems: list[str] = []

    major = str(document.get("schema_version", "")).split(".")[0]
    if major != SCHEMA_VERSION.split(".")[0]:
        problems.append(
            f"schema_version {document.get('schema_version')!r} is not compatible "
            f"with {SCHEMA_VERSION}."
        )

    source = document.get("source") or {}
    if not source.get("platform"):
        problems.append("source.platform is empty; every IR must name its adapter.")

    coverage = source.get("coverage") or {}
    for aspect in COVERAGE_ASPECTS:
        state = coverage.get(aspect, "unknown")
        if state not in COVERAGE_STATES:
            problems.append(f"coverage.{aspect} is {state!r}, not one of {COVERAGE_STATES}.")
        elif state == "unknown":
            problems.append(
                f"coverage.{aspect} was not declared. An undeclared aspect is "
                "treated as NOT CAPTURED, never as complete."
            )
        elif state == "not_captured":
            problems.append(
                f"coverage.{aspect} is not_captured - an acknowledged hole. "
                "Anything downstream reading it is reading an absence, not a fact."
            )
        elif state == "none_exist" and aspect in _MUST_EXIST:
            problems.append(
                f"coverage.{aspect} claims none_exist, but every form has {aspect}."
            )

    # An empty list is only trustworthy when coverage says the source was read.
    for aspect, key in (("conditions", "conditions"), ("fields", "fields")):
        if not document.get(key) and coverage.get(aspect) in ("parsed", "hand_authored"):
            problems.append(
                f"coverage.{aspect} claims {coverage.get(aspect)} but {key} is empty - "
                "either the source genuinely has none, or the adapter missed them."
            )

    for index, entry in enumerate(document.get("conditions", [])):
        tree = entry.get("tree")
        if tree:
            problems.extend(
                conditions_module.validate_tree(tree, f"conditions[{index}].tree")
            )

    problems.extend(_section_problems(document))
    return problems


def _section_problems(document: dict) -> list[str]:
    """Shape checks for the optional page-section keys (schema 2.1).

    A section that lost its type, or a repeater whose fields no longer point at
    it, would rebuild as ordinary single questions, which is the flattening the
    keys exist to prevent.
    """
    problems: list[str] = []
    repeating = set()
    for index, node in enumerate(document.get("structure", [])):
        section = node.get("section")
        if section is None:
            continue
        where = f"structure[{index}].section"
        if not isinstance(section, dict):
            problems.append(f"{where} is not an object.")
            continue
        kind = section.get("component_type")
        if kind not in SECTION_COMPONENT_TYPES:
            problems.append(f"{where}.component_type is {kind!r}, not one of {SECTION_COMPONENT_TYPES}.")
            continue
        if kind in ("Repeater", "Table"):
            repeating.add(node.get("id"))
            if not node.get("repeat"):
                problems.append(f"{where} is a {kind} but the node is not marked repeat.")
        payload = _SECTION_PAYLOAD.get(kind, "form")
        if payload not in section:
            problems.append(f"{where} is a {kind} section with no {payload!r}.")
        landing = section.get("submission_field_map")
        if landing is not None and not isinstance((landing or {}).get("fields"), dict):
            problems.append(f"{where}.submission_field_map has no fields object.")
    likert = {n.get("id") for n in document.get("structure", []) if isinstance(n.get("likert"), dict)}
    for index, field in enumerate(document.get("fields", [])):
        if field.get("likert_id") is not None and field["likert_id"] not in likert:
            problems.append(f"fields[{index}].likert_id {field['likert_id']!r} is not a Likert matrix node.")
        owner = field.get("repeat_section")
        if owner is not None and owner not in repeating:
            problems.append(f"fields[{index}].repeat_section {owner!r} is not a Repeater or Table section.")
        landing = field.get("submission_landing")
        if landing is not None and not (isinstance(landing, list) and all(isinstance(x, str) for x in landing)):
            problems.append(f"fields[{index}].submission_landing is not a list of field names.")
    return problems


def analyze_branches(nodes: list[dict]) -> list[dict]:
    """Report mirrored branches so the rebuild plans one pipeline, not two.

    A connector that carries a prefilled path and a not-prefilled path
    duplicates most of its mappings across both. In FlowToolKit the difference
    is source injection, so the duplicate work collapses.

    Operates on IR nodes rather than any source's model, so every
    connector-bearing platform gets this analysis without reimplementing it.
    """
    branches: dict[str, list[dict]] = {}
    for node in nodes:
        root = (node.get("order_path") or "").split(".")[0]
        branches.setdefault(root, []).append(node)

    signatures = {
        root: {
            (node.get("sobject"), mapping.get("target_field_label"))
            for node in grouped
            for mapping in node.get("mappings", [])
        }
        for root, grouped in branches.items()
    }

    analysis = []
    roots = sorted(signatures)
    for index, root in enumerate(roots):
        entry = {
            "root": root,
            "node_paths": [node.get("order_path") for node in branches[root]],
            "mapping_count": len(signatures[root]),
            "overlaps": [],
        }
        for other in roots[index + 1 :]:
            shared = signatures[root] & signatures[other]
            if not shared:
                continue
            smaller = min(len(signatures[root]), len(signatures[other])) or 1
            entry["overlaps"].append(
                {
                    "with_root": other,
                    "shared_mappings": len(shared),
                    "overlap_ratio": round(len(shared) / smaller, 3),
                }
            )
        analysis.append(entry)
    return analysis


def resolve_tokens(text: str | None, resolver) -> list[dict]:
    """Resolve %%token%% references so a formula reads in business language."""
    if not text:
        return []
    resolved = []
    for token in dict.fromkeys(_TOKEN_RE.findall(text)):
        found = resolver.resolve(token) if resolver else None
        resolved.append(
            {
                "token": token,
                "kind": found["kind"] if found else "unknown",
                "reads_as": resolver.describe(token) if found else None,
            }
        )
    return resolved


_ID_CLEAN_RE = re.compile(r"[^a-z0-9]+")


def derive_field_id(label: str, used: set[str]) -> str:
    """A stable, readable field id from a question's label.

    Shared because any source whose questions are identified by their text
    rather than by a platform id needs exactly this, and two implementations
    would drift into producing different ids for the same form.
    """
    stem = _ID_CLEAN_RE.sub("_", (label or "").lower()).strip("_")[:48] or "field"
    candidate = stem
    suffix = 2
    while candidate in used:
        candidate = f"{stem}_{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def mark_likert(document: dict, node_id: str, field_ids: list, columns: list | None = None, label: str = "",
                parent_id=None) -> dict | None:
    """Mark a Likert matrix, statements that share one row of answer columns, as one structure node (issue 562): a node
    with ``likert: {columns, rows}`` and each row's field ``likert_id``. Each statement stays its own question, so every
    count is unchanged; form-design draws the rows as one likert section. Marked only with two rows or more that offer
    the same single choices (the columns, else the first row's options), never a yes or no only."""
    fields = {f.get("id"): f for f in document.get("fields") or []}
    rows = [fields[i] for i in field_ids if i in fields]
    scales = {tuple(sorted(str(o.get("label") or "").strip().lower() for o in f.get("options") or [])) for f in rows}
    scale = next(iter(scales)) if len(scales) == 1 else ()
    if len(rows) < 2 or len(scale) < 2 or any(f.get("multiple") for f in rows) or set(scale) <= YES_NO:
        return None
    node = {"id": node_id, "tag": "group", **({"label": label} if label else {}), "layout": ["likert"],
            "parent_id": parent_id, "has_condition": False,
            "likert": {"columns": list(columns or [o.get("label") for o in rows[0]["options"]]),
                       "rows": [f["id"] for f in rows]}}
    document.setdefault("structure", []).append(node)
    for f in rows:
        f["likert_id"] = node_id
    return node


# A scale of these alone is a run of yes or no questions, never a Likert matrix.
YES_NO = {"yes", "no", "n/a", "na", "not applicable", "unsure", "not sure", "don't know"}


def show_rules(document: dict) -> list[list[dict]]:
    """The source's show-and-hide rules as a person counts them: one per distinct "when" that shows or hides questions.
    A rule on something no one answers (a Save and Resume block) is not one, and one "when" written on several questions
    or blocks (a mailing address's street and the rest of it) is one rule. Each item lists the conditions it merges.
    The one count the READ line and every reply give (issue 467: 10, then "8 where your original had 9"). A rule the source
    states only in words (signers.stated_rules) is one too, as the canvas draws it (issue 474)."""
    nodes = {str(n.get("id")): n for n in document.get("structure") or [] if n.get("id")}
    fields = [f for f in document.get("fields") or [] if f.get("id")]

    def above(field: dict) -> set:
        node_id, seen = str(field.get("section_id") or field.get("section_path") or ""), set()
        while node_id in nodes and node_id not in seen:
            seen.add(node_id)
            node_id = str(nodes[node_id].get("parent_id") or "")
        return seen

    def governed(element_id) -> frozenset:
        element_id = str(element_id)
        return frozenset(str(f["id"]) for f in fields if str(f["id"]) == element_id or element_id in above(f))

    rules = []
    for condition in document.get("conditions") or []:
        if condition.get("action") == "require":
            continue  # a required toggle (a fillable PDF's script) shows and hides nothing: required_rules counts it
        covers = governed(condition.get("element_id"))
        if not covers:
            continue  # it shows or hides nothing a person answers
        when = condition.get("expression") or condition.get("reads_as")
        same = next((r for r in rules if r["when"] == when), None)
        if same:
            same["covers"] |= covers
            same["conditions"].append(condition)
        else:
            rules.append({"when": when, "covers": covers, "conditions": [condition]})
    # A rule the source states in words (the guardian signs only under 18) is drawn as a rule, so it is counted as one,
    # unless a rule the source writes already shows those questions (issue 474)
    from . import signers  # here: signers is a reader of this document, never needed to build one

    for stated in signers.stated_rules(document):
        if not any(set(stated["covers"]) & r["covers"] for r in rules):
            rules.append({"when": stated["reads_as"], "covers": set(stated["covers"]), "conditions": [stated]})
    return [r["conditions"] for r in rules]


def required_rules(document: dict) -> list[dict]:
    """The rules that make a question required only when another answer holds (``action: "require"``, a fillable PDF's
    script): said in the READ line beside the show-and-hide rules, never counted as one."""
    return [c for c in document.get("conditions") or [] if c.get("action") == "require"]


def unread_scripts(document: dict) -> list[dict]:
    """The source's scripts no reader followed (``custom_scripts[].unread``), each kept whole as a note to decide."""
    return [s for s in document.get("custom_scripts") or [] if isinstance(s, dict) and s.get("unread")]


def to_json(document: dict) -> str:
    """Serialize the IR with stable ordering and readable indentation."""
    return json.dumps(document, indent=2, ensure_ascii=False)


def load(path: str) -> dict:
    """Read an ir.json from disk. A key an older or hand-written ir.json leaves out (the connector of a source that has
    none, a field's section_path) reads as empty, so every reader works (#382: plan_form.py stopped with KeyError)."""
    with open(path, encoding="utf-8") as handle:
        document = json.load(handle)
    skeleton = new_document(str((document.get("source") or {}).get("platform") or ""))
    for key, empty in skeleton.items():
        if key not in ("schema_version", "source") and document.get(key) is None:
            document[key] = empty
    for entry in document.get("fields") or []:
        entry.setdefault("section_path", "")
        entry.setdefault("present_in_rendered_form", True)  # every adapter's default: the question is on the form
        if entry.get("options") is None:
            entry["options"] = []
    for entry in document.get("conditions") or []:
        entry.setdefault("references", [])
        entry.setdefault("unresolved_references", [])
    connector = document.get("connector")
    if not isinstance(connector, dict):
        connector = document["connector"] = {}
    for key, empty in (("nodes", []), ("options", {}), ("declared_target_fields", []), ("branches", [])):
        if connector.get(key) is None:
            connector[key] = empty
    return document
