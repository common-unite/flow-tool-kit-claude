"""Every text a person reads on the source form is on the design, or named as left out with its reason (issue 656).

The PDF reader names the words it cannot carry in ``form.left_out_text`` (issue 652) and the starter turns each into a
line of ``changes_from_source``. A web form's reader (FormAssembly) lists every text the page shows beside its questions in
``form.seen_text``, ``[{"kind", "id", "text"}]``: page and section titles, texts, the words beside a single box, links. A
chat renames sections, splits pages and drops card questions after that, so each draw compares the list with the plan it
draws and writes the same ``changes_from_source`` line for each text the form no longer shows. The lines this module wrote
(they carry ``seen_text``, the source id) are written again on every draw; nobody else's are touched.

Python 3 standard library only.
"""
from __future__ import annotations

import html
import re

from . import conditions, planrules

# Never drawn as words: names, ids, the plan's own reasons, and the source's words kept only to compare with
NOT_DRAWN = {"source_id", "field", "component", "condition", "component_rule", "required_when", "placement", "status", "object", "label_change",
             "description_source", "subtitle_source", "rich_text_source", "help_source", "meaning_check", "config", "sensitive", "_key"}
REWORDED = 0.75  # the share of a longer text's words one drawn text holds before it reads as reworded, not lost
SHOWN = 80
KINDS = {"text": "", "choice": "", "page title": "The page title ", "section title": "The heading ", "link": "The link "}


def plain(value) -> str:
    """Words only, lower case, one space between, a space at each end so a match is a whole word."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return " " + " ".join(re.findall(r"[^\W_]+", text.lower().replace("’", "").replace("'", ""))) + " "


def drawn(plan: dict) -> list[str]:
    """Every text the plan draws, as it is written."""
    out: list = []

    def walk(node, key=""):
        if isinstance(node, str):
            out.append(node)
        elif isinstance(node, dict):
            for k, v in node.items():
                if k in NOT_DRAWN or k == "attestation_text" and node.get("variant") != "attestation":
                    continue
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)

    walk(planrules.pages(plan))
    walk((plan.get("template") or {}))
    return [t for t in out if t.strip()]


def missing(plan: dict, ir: dict) -> list[dict]:
    """[{"id", "change", "why"}]: each text the source shows and this plan does not, with the true reason."""
    seen = (ir.get("form") or {}).get("seen_text") or []
    if not seen:
        return []
    texts = drawn(plan)
    words = [plain(t) for t in texts]
    raw = " ".join(html.unescape(t) for t in texts)
    named = [plain(c.get("change")) for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and not c.get("seen_text")]
    out, said = [], set()
    for item in seen:
        kind, text = item.get("kind"), " ".join(str(item.get("text") or "").split())
        want = plain(text)
        key = (want, kind, item.get("url"))  # two links with the same words are two links
        if not want.strip() or key in said or any(want in n for n in named):
            continue
        said.add(key)
        if kind == "choice" and re.fullmatch(r" (yes|on|true|ok|x|check(ed)?|tick(ed)?|select(ed)?) ", want):
            continue  # one box says yes itself
        if kind == "link":
            if item.get("url") and str(item["url"]) in raw:
                continue
        elif any(want in w for w in words):
            continue
        quoted = f"“{text if len(text) <= SHOWN else text[:SHOWN].rsplit(' ', 1)[0] + '...'}”"
        if kind == "text" and _reworded(want, words):
            out.append({"id": item.get("id"), "change": f"{quoted} is worded differently", "why": "the design's own wording says it"})
            continue
        out.append({"id": item.get("id"), "change": f"{KINDS.get(kind, '')}{quoted} is left out", "why": _why(kind, item, plan, ir)})
    return out


def _reworded(want: str, words: list[str]) -> bool:
    asked = want.split()
    return len(asked) >= 8 and any(sum(w in set(have.split()) for w in asked) >= REWORDED * len(asked) for have in words)


def _why(kind: str, item: dict, plan: dict, ir: dict) -> str:
    """Why this text is not on the form, read from the plan and the source, never guessed."""
    if kind == "link":
        return "a question's label holds words only, so the link's words stay and its address does not"
    if kind == "choice":
        return "one box says yes by itself"
    import starter_plan  # the source's structure, read the way the starter reads it

    nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}
    if kind == "text":
        block = next((b for b in (ir.get("form") or {}).get("content_blocks") or [] if b.get("id") == item.get("id")), {})
        return _rule_why(starter_plan.text_rule(block, ir, nodes), plan, ir) or "it was taken out of the draft: tell me if you want it back"
    inside = [f for f in ir.get("fields") or [] if planrules.seen_in_source(f) and item.get("id") in starter_plan.above(f, nodes)]
    homes = {}
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            for f in section.get("fields") or []:
                homes.setdefault(f.get("source_id"), (page, section))
    for f in inside:
        if f.get("id") in homes:
            page, section = homes[f["id"]]
            under = (page.get("Page_Label__c") if kind == "page title" else section.get("Header_Title__c") or page.get("Page_Label__c")) or ""
            return f"its questions are under “{under}”" if under else "its questions are on the form with no heading of their own"
    if inside and any(planrules.is_card_detail(f) for f in inside) and planrules.payment_stands_in(plan):
        return "the payment step takes its card questions, under its own heading"
    rule = next((r for r in ir.get("conditions") or [] if r.get("element_id") == item.get("id")), None)
    return _rule_why(rule, plan, ir) or ("its questions are not on this form" if inside else "nothing a person answers stands under it")


HIDDEN_RULE = "the original shows it only when a value the person never sees says so, and this form does not hold that value"


def _rule_why(rule: dict | None, plan: dict, ir: dict) -> str | None:
    """Why a source rule keeps its text off the form: a value nobody sees, a question this form does not ask, or logic the
    draft does not write, the rule named so the person can say (issue 670). None when there is no rule or the form can hold it."""
    import starter_plan

    if not rule:
        return None
    by_option = starter_plan.option_owners(ir)
    asked = {f.get("id"): f for f in ir.get("fields") or []}
    on_form = {i: {"field": "", **f} for i, f in conditions.by_source_id(plan).items()}
    owners = [by_option.get(ref, (ref,))[0] for ref in rule.get("references") or []]
    if any(not planrules.seen_in_source(asked.get(owner) or {}) for owner in owners):
        return HIDDEN_RULE
    if starter_plan.page_condition(rule, by_option, on_form):
        return None
    words = str(rule.get("reads_as") or rule.get("expression") or "").strip()
    shown = f"the original shows it only by its own rule{f' ({words})' if words else ''}"
    within = {d.get("source_id") for d in plan.get("dropped") or [] if d.get("asked_in") or d.get("row_of")}  # asked inside another question
    if any(owner not in on_form and owner not in within for owner in owners):
        return f"{shown}, and this form does not ask every question that rule reads"
    return f"{shown}, which this draft does not write yet: tell me when it should show"


def apply(plan: dict, ir: dict | None) -> list[str]:
    """Write one changes_from_source line for each text left out, in place of the last draw's. Returns what changed."""
    if not planrules.has_source_form(plan) or not ir or not (ir.get("form") or {}).get("seen_text"):
        return []
    held = plan.get("changes_from_source") or []
    kept = [c for c in held if not (isinstance(c, dict) and c.get("seen_text"))]
    lines = [{"change": m["change"], "why": m["why"], "kind": "web", "seen_text": m["id"]} for m in missing(plan, ir)]
    if kept + lines == held:
        return []
    plan["changes_from_source"] = kept + lines
    return [f"changes_from_source: {line['change']} ({line['why']})" for line in lines] or ["changes_from_source: every text is on the form again"]
