"""A box, or a page, on which nobody could answer anything is not drawn, and the reply says where its questions went (issue 754).

A FormAssembly form shows returning members their membership, filled in and locked. Its rule read a value nobody sees, so the design showed everyone
five empty locked boxes: such a box now shows once it is filled in, and to nobody else. And once the payment was left for later, a page still opened
with an empty type and an empty amount. A box with no rule whose every question is locked, with nothing in the design to fill it, comes off the form
and is kept whole in ``plan["left_off"]``. On every draw each one is put back first (`restore`) and judged again by the same test (`apply`), so it is on
the form as soon as something fills it, a prefill flow, a link's parameter, the payment turned on, or ``empty_boxes`` in ``keep``, whatever came first.

With a payment that is left for later only the card's own questions leave by themselves, taken by the payment step (issue 769: a rule that guessed what else was
for the payment took a form's only name and email). A billing address stays where it is, and the reply asks once whether it goes with the payment (`offered`, `doubt`).
The person's yes puts its ids in ``payment.only_for_it``, which takes no other question (`problems`); their no puts ``billing`` in ``keep``, and nothing asks again.

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import json
import re
import shlex

from . import askedfor, conditions, planrules
import paymentstep  # noqa: E402  the shared lib, on the path through planrules
import reusedcomponent  # noqa: E402  names in one phrase

KEEP, KEEP_BILLING = "empty_boxes", "billing"
BILLED = "left out with the payment, which this design leaves for later"
BILLING = re.compile(r"\bbilling\b", re.I)
OTHER_ADDRESS = re.compile(r"\b(?:mailing|shipping|delivery|home|residential|physical|permanent|current|work|business|school|contact|emergency)\b", re.I)
NUMBER = re.compile(r"^(\d+)(?= \S)")


def _title(part: dict) -> str:
    return re.sub(r"^\d+ (?=\S)", "", str(part.get("Header_Title__c") or part.get("Title__c") or part.get("Page_Label__c") or "")).strip(" :*")


def _filled(plan: dict) -> bool:
    """A prefill flow may fill any locked question, so with one named nothing is empty for sure."""
    return paymentstep.prefill_flow(plan) not in (None, "Bypass")


def _locked(plan: dict, section: dict, read: set) -> bool:
    """Nobody can answer anything in it, and nothing on the form reads it."""
    asked = [f for f in section.get("fields") or [] if not planrules.is_address_part(f)]
    if not asked or section.get("Component_Type__c") in ("Flow", "Lightning Web Component") or section.get("condition"):
        return False
    return all(f.get("read_only") and f.get("source_id") and str(f["source_id"]) not in read and planrules._bare(f.get("field")) not in read
               and not askedfor.holds(plan, "field", askedfor.field_id(f), "read_only") for f in asked)


def _given(plan: dict, section: dict) -> bool:
    """A link's parameter fills one of its questions."""
    given = {planrules._bare(p.get("field")) for p in plan.get("url_parameters") or [] if isinstance(p, dict)}
    return any(planrules._bare(f.get("field")) in given for f in section.get("fields") or [])


def _read(plan: dict) -> set:
    """What a rule or the payment reads: the box that holds it stays, so nothing is decided by a question that is gone."""
    out = set()
    for _, rule in conditions.iter_rules(plan):
        for c in rule.get("conditions") or []:
            out |= {str(c.get("source_id")), planrules._bare(c.get("field"))}
    amount = (plan.get("payment") or {}).get("amount") if not paymentstep.later(plan.get("payment") or {}) else None
    if isinstance(amount, dict):
        out |= {str(amount.get("source_id")), planrules._bare(amount.get("field"))}
    return out - {"", "None"}


def _titles(ir: dict | None):
    names = {str(n.get("id")): str(n.get("label") or "") for n in (ir or {}).get("structure") or []}
    return lambda f: names.get(str(f.get("section_id"))) or str(f.get("section_path") or "").split("/")[-1]


def _later(plan: dict) -> bool:
    return paymentstep.later(plan.get("payment") or {}) and not planrules.kept(plan, KEEP_BILLING)


def offered(plan: dict, ir: dict | None) -> list[dict]:
    """The source's questions the reply asks about, whether they are on the form or left out by now: the parts of an address that says billing, or that stands beside a
    card's own questions and names no other kind of address. None of an address that something on the form reads, or that repeats."""
    if not _later(plan):
        return []
    fields, card, title = (ir or {}).get("fields") or [], planrules.card_ids(ir), _titles(ir)
    home = lambda f: str(f.get("section_id") or f.get("section_path") or "")  # noqa: E731
    with_card, read = {home(f) for f in fields if str(f.get("id")) in card} - {""}, _read(plan)
    words = lambda f: f"{f.get('label')} {title(f)}"  # noqa: E731
    maybe = [f for f in fields if str(f.get("id")) not in card and planrules.billing_part(f) and not OTHER_ADDRESS.search(words(f)) and (BILLING.search(words(f)) or home(f) in with_card)]
    here = {str(f.get("source_id")): f for p in planrules.pages(plan) for s in p.get("sections") or [] if not _whole(s) for f in s.get("fields") or [] if f.get("source_id")}
    away = {str(f.get("source_id")): f for box in plan.get("left_off") or [] if box.get("why") == "billing" for f in box["section"].get("fields") or []}
    held = {home(f) for f in maybe if str(f["id"]) in read or planrules._bare((here.get(str(f["id"])) or {}).get("field")) in read}
    return [f for f in maybe if home(f) not in held and str(f["id"]) in {**here, **away}]


def _whole(section: dict) -> bool:
    """Its questions are one thing: rows that repeat, or what a flow or a component asks."""
    return section.get("Component_Type__c") in ("Flow", "Lightning Web Component", "Repeater", "Table") or section.get("component_type") in planrules.REPEATING


def _told(plan: dict) -> list[str]:
    said = (plan.get("payment") or {}).get("only_for_it")
    return [str(i) for i in (said if isinstance(said, list) else [said] if said else [])]


def _names(fields: list) -> str:
    names = [str(f.get("label") or f.get("id")).strip(" :*") for f in fields]
    return f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else "".join(names)


def problems(plan: dict, ir: dict | None) -> list[str]:
    """What ``payment.only_for_it`` holds that the reply never asked about: refused by name, for nothing else leaves a form with its payment (issue 769)."""
    if planrules.is_built(plan) or not paymentstep.later(plan.get("payment") or {}):
        return []
    may, by_id = offered(plan, ir), {str(f.get("id")): f for f in (ir or {}).get("fields") or []}
    wrong = [i for i in _told(plan) if i not in {str(f["id"]) for f in may}]
    named = [repr(str(by_id[i].get("label")).strip(" :*")) + f" ({i})" if i in by_id else repr(i) for i in wrong]
    one, takes = len(wrong) == 1, f"It takes only {_names(may)}: {json.dumps([str(f['id']) for f in may])}" if may else "This form has no question it takes"
    return [f"payment.only_for_it: {', '.join(named)} {'is' if one else 'are'} not what the reply asked about, so {'it stays' if one else 'they stay'} on the form. {takes}"] if wrong else []


def doubt(plan: dict, ir: dict | None) -> str:
    """For the reply, once: the billing address that stays while the payment is left out, and the question the person settles."""
    here = planrules.on_form(plan)
    stays = [f for f in offered(plan, ir) if str(f["id"]) in here]
    if not stays or planrules.is_built(plan) or _told(plan):
        return ""
    one = len(stays) == 1
    return (f"{_names(stays)} {'is' if one else 'are'} still on the form, though the payment is left out. Should I keep {'it' if one else 'them'}, or leave {'it' if one else 'them'} out "
            f"with the payment? {'It stays' if one else 'They stay'} until you say"
            + (f", and nobody has to fill {'it' if one else 'them'} in before that" if any(f.get("waits_required") for p in planrules.pages(plan) for s in p.get("sections") or [] for f in s.get("fields") or []) else ""))


WAITS = "nobody has to answer it while the payment is left out and you have not said whether it stays"


def _theirs(plan: dict, f: dict) -> bool:
    """The person said of this one whether it has to be filled in: that stands, whatever is said of the address after it."""
    return askedfor.holds(plan, "field", askedfor.field_id(f), "required")


def _as_one(plan: dict, group: list) -> bool:
    """An address when the person said it of one part: Flow Tool Kit's Address takes one setting for the whole address, so the parts nobody named follow, and none of it waits."""
    address = [f for f in group if f.get("control") == "Address"]
    said = [f for f in address if _theirs(plan, f)]
    for f in address if said else []:
        f.pop("waits_required", None)
        if not _theirs(plan, f):
            f["required"] = any(x.get("required") for x in said)
        if f.get("required_change") in (WAITS, askedfor.SAID, askedfor.SAID_BEFORE):
            f.pop("required_change")
        if not f["required"]:
            f.setdefault("required_change", askedfor.SAID)
    return bool(said)


def required_back(plan: dict) -> list[str]:
    """The questions of a billing address that wait for the person's word, required again as the form has them, so every rule judges the whole form. `hold_required` comes last."""
    was = []
    for section in (s for p in planrules.pages(plan) if not planrules.is_built(plan) for s in p.get("sections") or []):
        waited = [f for f in section.get("fields") or [] if f.pop("waits_required", False)]
        for f in waited:
            f["required"] = bool(f.get("required")) if _theirs(plan, f) else True
            if f.get("required_change") == WAITS:
                f.pop("required_change")
                f.update({} if f["required"] else {"required_change": askedfor.SAID})
            was.append(askedfor.field_id(f))
        _as_one(plan, section["fields"] if waited else [])
    return was


def hold_required(plan: dict, ir: dict | None, was: list, may: bool) -> list[str]:
    """A billing address the reply asks about stays on the form, and nobody has to fill it in before that is answered (issue 776: with the payment left out, everyone
    was made to type a billing address). `may`: on the first draw or with an edit; a canvas the person has seen changes for nothing else."""
    open_, now = doubt(plan, ir) if may or was else "", []
    ids, followed = {str(f["id"]) for f in offered(plan, ir)} if open_ else set(), False
    for section in (s for p in planrules.pages(plan) for s in p.get("sections") or []):
        held = [section["fields"][n] for n in _billing(section, ids)]
        before = json.dumps(held)
        settled = _as_one(plan, held)
        followed = followed or json.dumps(held) != before
        for f in held:
            if f.get("required") and not _theirs(plan, f) and not (settled and f.get("control") == "Address"):
                f.update(required=False, waits_required=True)
                f.setdefault("required_change", WAITS)
                now.append(askedfor.field_id(f))
    return ["who has to fill in the billing address follows whether it stays"] if now != was or followed else []


def doubt_command(plan: dict, ir: dict | None) -> list[str]:
    if not doubt(plan, ir):
        return []
    ids, here = [str(f["id"]) for f in offered(plan, ir)], planrules.on_form(plan)
    out = json.dumps([{"at": "payment.only_for_it", "set": [i for i in ids if i in here]}])
    return [f"BILLING: when they say to leave those out: --edits {shlex.quote(out)}; when they say to keep them: --edits {shlex.quote(json.dumps([{'at': 'keep', 'append': KEEP_BILLING}]))}; with either, --their-words \"<what they wrote>\""]


def _for_payment(plan: dict, ir: dict | None) -> set:
    """What leaves with this design's payment: what the person said does, of what the reply asked about."""
    return set(_told(plan)) & {str(f["id"]) for f in offered(plan, ir)}


def _billing(section: dict, ids: set) -> list[int]:
    """The places of this section's questions that leave with the payment, an address's unnamed parts with their row."""
    fields = section.get("fields") or []
    found = [n for n, f in enumerate(fields) if str(f.get("source_id")) in ids] if not _whole(section) else []
    row = any(planrules.is_address_part(fields[n]) or fields[n].get("control") == "Address" for n in found)
    return [n for n, f in enumerate(fields) if n in found or row and f.get("control") == "Address" and not f.get("source_id")]


def _spot(now: list, order: list, own) -> int:
    """Where a part goes back among those that are there now: after the nearest one it came after in the form's own order, else before the nearest it came before
    (issue 769: a number kept from the page it stood on put a billing address before the sections it followed)."""
    at = order.index(own) if own in order else len(order)
    for one in reversed(order[:at]):
        if one and one in now:
            return now.index(one) + 1
    return next((now.index(one) for one in order[at + 1:] if one and one in now), len(now))


def _filled_rule(section: dict) -> dict:
    """Shown when one of its own locked answers is there: its number or Id where it has one."""
    asked = [f for f in section["fields"] if not planrules.is_address_part(f)]
    f = next((f for f in asked if re.search(r"\b(number|id)\b", str(f.get("label") or ""), re.I)), asked[0])
    return {"label": f"{str(f.get('label') or 'It').strip(' :*')} is filled in", "object": f.get("object") or "Form_Submission__c", "mode": "showWhen", "type": "AND",
            "conditions": [{"field": f["field"], "operator": "NOTBLANK", "source_id": f["source_id"]}]}


def _ours(section: dict) -> bool:
    """Its show rule is the one `_filled_rule` wrote, not one the person gave it since."""
    own = {planrules._bare(f.get("field")) for f in section.get("fields") or []}
    tests = (section.get("condition") or {}).get("conditions") or []
    return len(tests) == 1 and tests[0].get("operator") == "NOTBLANK" and planrules._bare(tests[0].get("field")) in own


def _runs(plan: dict) -> bool:
    return not planrules.is_built(plan) and planrules.has_source_form(plan)


def restore(plan: dict) -> list:
    """Every box this took off or gave a rule, back as the form has it, so the rules and `apply` judge the whole form as it is now. Returns what to hand
    to `apply`: the boxes that were off, and those that were shown when filled in."""
    if not _runs(plan):
        return []
    was = []
    for box in sorted(plan.pop("left_off", None) or [], key=lambda b: b["at"]):
        pages, section = planrules.pages(plan), box["section"]
        gone = {str(f.get("source_id")) for f in section.get("fields") or []}
        plan["dropped"] = [d for d in plan.get("dropped") or [] if not (isinstance(d, dict) and d.get("left_off") and str(d.get("source_id")) in gone)]
        home = next((s for p in pages for s in p.get("sections") or [] if s.get("component") == section.get("component")), None) if box.get("places") else None
        if home is not None:  # else the person took the rest of its section away since: these questions are that section now, judged as any other
            for n, f in zip(box["places"], section["fields"]):
                home["fields"].insert(_spot([askedfor.field_id(x) for x in home["fields"]], box["fields_order"], askedfor.field_id(f)) if box.get("fields_order") else min(n, len(home["fields"])), f)
            was.append(("off", section.get("component"), *box["places"]))
            continue
        order, own = box.get("order") or [], section.get("component")
        near = [[s.get("component") for s in p.get("sections") or []] for p in pages]
        at = order.index(own) if own in order else 0
        beside = [k for k in (*reversed(order[:at]), *order[at + 1:]) if k in box["beside"]] or box["beside"]  # the nearest first: its page may be joined to another by now
        page = next((p for k in beside for p, keys in zip(pages, near) if k and k in keys), None)
        if page is None:
            page = {**box["page"], "sections": []}
            if box.get("header_lent") and pages and pages[0].get("header") == page.get("header"):
                pages[0].pop("header")
            plan["pages"].insert(max((n + 1 for n, keys in enumerate(near) if (set(order[:at]) - {None}) & set(keys)), default=0) if order else min(box["at"][0], len(pages)), page)
        keys = [s.get("component") for s in page["sections"]]
        page["sections"].insert(_spot(keys, order, own) if order else min(box["at"][1], len(keys)), section)
        if box["component"] and not any(c.get("key") == box["component"].get("key") for c in plan.get("components") or []):
            plan.setdefault("components", []).insert(box.get("component_at", len(plan.get("components") or [])), box["component"])
        was.append(("off", section.get("component")))
    for section in (s for p in planrules.pages(plan) for s in p.get("sections") or [] if s.get("shown_when_filled")):
        if _ours(section):
            section.pop("condition")
            was.append(("shown", section.get("component")))
        section.pop("shown_when_filled")
    if any(row[0] == "off" for row in was):
        renumber(plan)
    return was


def apply(plan: dict, before: list | None = None, ir: dict | None = None) -> list[str]:
    """Take each empty box off, as the form is now. One line for each that is not as it was on the last draw (`before`, from `restore`)."""
    if not _runs(plan):
        return []
    before = restore(plan) if before is None else before
    lines, now = [], []
    keep, filled = planrules.kept(plan, KEEP), _filled(plan)
    read, took, ids = _read(plan), False, _for_payment(plan, ir)
    later = paymentstep.later(plan.get("payment") or {})
    unsettled = {r.get("which"): r for r in plan.get("unsettled_rules") or [] if r.get("what") == "section"}
    whole = [(p, page, list(page.get("sections") or [])) for p, page in enumerate(planrules.pages(plan))]
    order, everyone = [c.get("key") for c in plan.get("components") or []], [s.get("component") for _, _, sections in whole for s in sections]
    for p, page, sections in whole:
        for s, section in enumerate(sections):
            mine = _billing(section, ids) if ids else []
            if mine and len(mine) < len(section["fields"]):
                fields = section["fields"]
                own = next((c for c in plan.get("components") or [] if c.get("key") == section.get("component")), {})
                plan.setdefault("left_off", []).append({
                    "section": {**{k: copy.deepcopy(v) for k, v in section.items() if k not in ("fields", "rich_text", "condition")}, "fields": [fields[n] for n in mine]},
                    "component": copy.deepcopy(own), "page": {k: copy.deepcopy(v) for k, v in page.items() if k != "sections"}, "at": [p, s],
                    "beside": [x.get("component") for x in sections if x is not section], "why": "billing", "places": mine, "order": everyone, "fields_order": [askedfor.field_id(f) for f in fields]})
                section["fields"] = [f for n, f in enumerate(fields) if n not in mine]
                _drop(plan, plan["left_off"][-1]["section"], BILLED)
                now.append(("off", section.get("component"), *mine))
                lines += [f"{_title(section)}: {len(mine)} question(s) left out with the payment, as they said"] if now[-1] not in before else []
                continue
            if not mine and (keep or not _locked(plan, section, read)):
                continue
            shown = "" if mine else str((unsettled.get(section.get("component")) or {}).get("source_rule") or "").rstrip(".")
            if shown:  # the original's own rule, by what the form can read: the box shows once a prefill or a link has filled it, and to nobody else
                section["condition"], section["shown_when_filled"] = _filled_rule(section), shown
                for row in plan.get("decisions") or []:  # it is not shown to everyone after all
                    if str(row.get("what")).startswith(f"{unsettled[section['component']].get('label')!r} is shown to everyone for now"):
                        row.update(what=f"{_title(section)}: shown when it is filled in. The source shows it only when {shown}", why="The source decides it by a value people never see: the reply says it and the person decides")
                now.append(("shown", section.get("component")))
                if now[-1] not in before:
                    lines.append(f"{_title(section)}: shown when it is filled in (the original: {shown})")
                continue
            if not mine and (filled or _given(plan, section)) or sum(len(x.get("sections") or []) for x in planrules.pages(plan)) == 1:
                continue
            why = "billing" if mine else "payment" if later and p == len(whole) - 1 else "locked"
            component = next((c for c in plan.get("components") or [] if c.get("key") == section.get("component")), {})
            plan.setdefault("left_off", []).append({
                "section": copy.deepcopy(section), "component": copy.deepcopy(component), "page": {k: copy.deepcopy(v) for k, v in page.items() if k != "sections"},
                "at": [p, s], "beside": [x.get("component") for x in sections if x is not section], "why": why, "order": everyone,
                **({"component_at": order.index(component["key"])} if component.get("key") in order else {})})
            page["sections"] = [x for x in page["sections"] if x is not section]
            plan["components"] = [c for c in plan.get("components") or [] if c is not component]
            _drop(plan, section, BILLED if mine else f"nobody types it and nothing in this design fills it: {_title(section)} is not drawn")
            now.append(("off", section.get("component")))
            if now[-1] not in before:
                lines.append(f"{_title(section)}: not drawn, " + ("left out with the payment, as they said" if mine else "nobody could answer anything in it"))
            took = True
    if took:
        first = planrules.pages(plan)[0]
        plan["pages"] = [page for page in planrules.pages(plan) if page.get("sections")]
        if first.get("header") and not first.get("sections") and "header" not in plan["pages"][0]:
            plan["pages"][0]["header"] = copy.deepcopy(first["header"])
            next(box for box in plan["left_off"] if box["at"][0] == 0)["header_lent"] = True
        renumber(plan)
    here = {s.get("component"): s for _, _, sections in whole for s in sections}
    lines += [f"{_title(here[row[1]])}: back on the form, now that something fills it" for row in before if row[0] == "off" and row not in now and row[1] in here]
    lines += [f"{_title(here[row[1]])}: shown to everyone" for row in before if row[0] == "shown" and row not in now and row[1] in here]
    return lines


def _drop(plan: dict, section: dict, reason: str) -> None:
    for f in section.get("fields") or []:
        if f.get("source_id"):
            plan.setdefault("dropped", []).append({"source_id": f["source_id"], "left_off": True, "reason": reason})


def left(plan: dict) -> set:
    """The source ids of the questions in a box that is not drawn: left out for a reason the reply gives."""
    return {str(f.get("source_id")) for box in plan.get("left_off") or [] for f in box["section"].get("fields") or [] if f.get("source_id")}


def said(plan: dict) -> list[tuple[str, str]]:
    """(each box that is not drawn, what was in it, and what brings it back; the same for all of its kind in the reply's few words)."""
    hides = [f"“{_title(s)}”" for p in planrules.pages(plan) for s in p.get("sections") or [] if s.get("shown_when_filled") and s.get("condition")]
    out = [(f"“{_title(s)}” is hidden until {str(s['condition']['label']).removesuffix(' is filled in')} is filled in. Your original shows it only when {s['shown_when_filled']}, a value people "
           "never see. A prefill flow fills it in for the people it is for, so tell me if you want that.",
            f"{reusedcomponent.some(hides)} {'shows' if len(hides) == 1 else 'show'} once people fill in what {'it needs' if len(hides) == 1 else 'they need'}: your original decides it by a value people never see.")
           for p in planrules.pages(plan) for s in p.get("sections") or [] if s.get("shown_when_filled") and s.get("condition")]
    pages = {str(p.get("Page_Label__c")) for p in planrules.pages(plan)}
    boxes = [b for b in plan.get("left_off") or [] if b["why"] != "billing"]  # that one is said with the payment (paymentstep.waiting)
    for box in boxes:
        same = [f"“{_title(b['section'])}”" for b in boxes if b["why"] == box["why"]]
        gone = f"{reusedcomponent.some(same)} {'is' if len(same) == 1 else 'are'} left out" + (" until the payment is on." if box["why"] == "payment" else f", because nothing fills {'it' if len(same) == 1 else 'them'} in yet.")
        names = [str(f.get("label") or "").strip(" :*") for f in box["section"].get("fields") or [] if not planrules.is_address_part(f)]
        listed = f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else names[0]
        page = str(box["page"].get("Page_Label__c") or "").strip(" :*")
        what = f"“{_title(box['section'])}” is not on the form" + (f", and neither is the page {page}, which held nothing else" if box["page"].get("Page_Label__c") not in pages and page else "")
        one = "it" if len(names) == 1 else "them"
        why = {"payment": f"It shows {listed}, which nobody types, and with the payment left for later nothing gives {one}",
               "locked": f"It shows {listed}, which nobody types, and nothing in this design gives {one}"}[box["why"]]
        back = {"payment": "It comes back when the payment is turned on"}.get(box["why"], "It comes back once a prefill flow gives them, so tell me if you want that")
        out.append((f"{what}. {why}. {back}.", gone))
    return out


def renumber(plan: dict) -> None:
    """The numbers the run put before its section titles, in order again after a box came off or moved. Never a number of the original's own or the person's:
    only where every title has one. What is said of a section's match in the component library says the new title too (`match_words`)."""
    titled = [s for p in planrules.pages(plan) for s in p.get("sections") or [] if s.get("Header_Title__c") and not s.get("continues")]
    if planrules.is_original(plan) or not titled or not all(NUMBER.match(str(s["Header_Title__c"])) for s in titled):
        return
    for number, section in enumerate(titled, 1):
        for key in ("Header_Title__c", "Title__c"):
            if NUMBER.match(str(section.get(key) or "")):
                section[key] = NUMBER.sub(str(number), section[key])


def match_words(plan: dict) -> list[str]:
    """What is said of a component match names the section as it is titled now (a chat sent one more edit only to correct "3 Emergency Contact")."""
    lines = []
    titles = {s.get("component"): str(s.get("Header_Title__c") or "") for p in planrules.pages(plan) for s in p.get("sections") or []}
    for c in plan.get("components") or []:
        match, title = c.get("library_match") or {}, titles.get(c.get("key"))
        old = str(match.get("section") or "")
        if not title or not old or old == title or planrules.is_built(plan) or not NUMBER.match(old) and not askedfor.holds(plan, "section", str(c.get("key")), "Header_Title__c"):
            continue
        match["section"] = title
        match["question"] = str(match.get("question") or "").replace(f" for {old}?", f" for {title}?")
        lines.append(f"{title}: its match in the component library is said under its title")
    return lines
