#!/usr/bin/env python3
"""What a forms canvas holds, in plain words, for the reply in Claude Code to "get this canvas" (issue 109).

    python3 canvas_holds.py _forms/<slug>/plan.json --dry-run _forms/<slug>/dry-run.json

That command says what the build will create, counted from the dry run's own output, and each new field, which the dry run does not list
(exit 1: that file is not a dry run that passed). canvas_state.py read --code prints the lines about the canvas after it restored the plans. Everything is counted from the plan, so the reply
says what the canvas has and no more: its pages, sections and questions, the fields still to be created, the flows and custom
components it refers to (only the build, which reads the org, may call one missing), the emails written with it, the words still in brackets, and every question the plan still has open.

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from formdesign import closing, nearfield, suggestions  # first: the package puts the plugin's shared folder on the path
import checked
import fieldmeaning
import partwords
import placeholders

REPEATS = ("Repeater", "Table")
BUILT_FIRST = ("shared-new", "extend", "update")  # a component of its own, beside the form


def sections(plan: dict) -> list[dict]:
    return [s for page in plan.get("pages") or [] for s in page.get("sections") or []]


def asked(section: dict) -> int:
    """A repeating block counts as the questions of one row, as the draw's own count does (planrules.facts), whether its row is
    a field's repeater or the section's own Repeater or Table design."""
    repeats = section.get("repeater_design") or section.get("component_type") in REPEATS or section.get("Component_Type__c") in REPEATS
    rows = checked.row_questions(section) if repeats else section.get("fields") or []
    return sum(len((f.get("repeater") or {}).get("columns") or []) or 1 for f in rows)


def many(n: int, what: str) -> str:
    return f"{n} {what}" + ("" if n == 1 else "s")


def new_fields(plan: dict) -> list[str]:
    """The fields the build's own check counts, once each, on the object each one is really on."""
    found, _ = fieldmeaning.plan_new_fields(plan)
    return [f"{partwords.called(f)} ({fieldmeaning.bare(obj)}.{fieldmeaning.bare(f['field'])})" for obj, f, _ in found]


def parts(plan: dict) -> list[str]:
    """Each section that shows a flow or a custom component, by its title, with what the design says it does."""
    components = {c.get("key"): c for c in plan.get("components") or [] if c.get("key")}
    out = []
    for section in sections(plan):
        component = components.get(section.get("component")) or {}
        kind = partwords.PARTS.get(section.get("Component_Type__c"))
        named = section.get(kind[0]) if kind else None
        if not kind and component.get("decision") in ("flow-section", "custom-lwc"):
            kind = partwords.PARTS["Flow" if component["decision"] == "flow-section" else "Lightning Web Component"]
            named = section.get(kind[0])
        if kind:
            what = str(component.get("what_it_does") or "").rstrip(".")
            out.append(f"{partwords.title(section)}: a {kind[1]}" + (f" named {named}" if named else "") + (f". {what}" if what else ""))
    return out


EMAILS = {"confirmation": "the confirmation email", "staff": "the staff notice", "saved": "the saved-form email", "resume": "the resume-link email",
          "start": "the start invitation"}  # every message build-email-templates reads (its emails-format.md); letterhead and sample_merge are none
PEOPLE = {"emergency_contact": "the emergency contact", "references": "the references"}


def texts(value) -> list[str]:
    if isinstance(value, (dict, list)):
        return [x for v in (value.values() if isinstance(value, dict) else value) for x in texts(v)]
    return [value] if isinstance(value, str) else []


def emails(plan: dict) -> dict[str, dict]:
    """{what a person calls it: the email} for every message whose words the plan holds; one named and not written is not said."""
    held = plan.get("emails") or {}
    return {called: held[key] for key, called in EMAILS.items() if isinstance(held.get(key), dict)}


def brackets(plan: dict) -> str:
    """Each word still in brackets with every place that shows it, the emails included."""
    found = {words: list(places) for words, places in placeholders.on_form(plan).items()}
    for name, mail in emails(plan).items():
        for words in dict.fromkeys(w for text in texts(mail) for w in placeholders.left(text)):
            found.setdefault(words, []).append(name)
    return "; ".join(f"{words}, in {' and in '.join(dict.fromkeys(places))}" for words, places in found.items())


def near(plan: dict) -> tuple[list[tuple[str, str]], list[str]]:
    """The fields the org has under nearly a new one's name, as the design kept them (nearfield): ([(the question to ask, `question=field` for
    draw_plan.py --use-field)], [what is only to know]). A question whose field was settled since is not asked about."""
    held = {f.get("source_id"): f for s in sections(plan) for f in s.get("fields") or []}
    ask, know = [], []
    for match in plan.get("library_matches") or []:
        field = held.get(match.get("source_id")) if match.get("kind") == "near" else None
        name = match.get("field")
        if not field or not name or fieldmeaning.bare(field.get("field") or "") == fieldmeaning.bare(name):
            continue
        label, mine = partwords.called(field), fieldmeaning.bare(field["field"])
        if "Ask with the draft" not in str(match.get("line")):
            know.append(f"{label} saves in {mine}. The org also has {name}, which cannot hold this answer (other choices, or one choice where this asks several).")
        elif field.get("new_field"):
            ask.append((f"{label} gets a new field, {mine}, and the org already has {name}, {'where another form asks the same question' if match.get('why') == nearfield.ASKED else 'which offers every choice here'}. Save on {name} instead of a new field?",
                        f"{match['source_id']}={name}"))
    return ask, know


def still_open(plan: dict) -> list[str]:
    """Every question the plan leaves for the person: its own, a field the org may have already, a rule nobody could write, and whether other people become Contacts."""
    out = [str(q.get("ask") or q.get("question") or "") if isinstance(q, dict) else str(q) for q in plan.get("questions") or []
           if not (isinstance(q, dict) and q.get("answer"))]
    out += [ask for ask, _ in near(plan)[0]]
    out += closing.open_rules(plan)
    records = plan.get("contact_records") or {}
    if records.get("ask_at_build") and records.get("said_by") != "the person":
        who = [PEOPLE[s] for s in records.get("sections") or [] if s in PEOPLE]
        ask = str(records["ask_at_build"])
        out.append(ask.replace("the emergency contact and references", who[0]) if len(who) == 1 else ask)
    return [x for x in dict.fromkeys(x.strip() for x in out) if x]


def lines(plan: dict) -> list[str]:
    pages, every = plan.get("pages") or [], sections(plan)
    count = sum(asked(s) for s in every)
    out = [f"{many(len(pages), 'page')}, {many(len(every), 'section')}, {many(count, 'question')}."]
    fields, waits = new_fields(plan), parts(plan)
    out.append(f"Fields to create ({len(fields)}): {'; '.join(fields)}." if fields else "No field to create.")
    if waits:
        out.append(f"Refers to a flow or a custom component ({len(waits)}), which the build looks for in the org: {'; '.join(waits)}.")
    made = [str(c.get("new_name") or c.get("name") or c["key"]) for c in plan.get("components") or [] if c.get("key") and c.get("decision") in BUILT_FIRST]
    if made:
        out.append(f"Form components to create or change ({len(made)}): {', '.join(made)}.")
    if written := emails(plan):
        out.append("Emails written with it: " + "; ".join(name + (f' ("{mail["subject"]}")' if mail.get("subject") else "") for name, mail in written.items()) + ".")
    if words := brackets(plan):
        out.append(f"Words still in brackets: {words}.")
    undecided = [q for q, _ in suggestions.questions(plan)] + [f"add {s.get('title') or s['section']}?" for s in suggestions.sections(plan)]
    if undecided:
        out.append("Not decided on the canvas yet, and the build waits for it: " + " ".join(undecided))
    if asks := still_open(plan):
        out.append(f"Still open ({len(asks)}), asked in the message with the build's own question: " + " ".join(f"{n}) {ask}" for n, ask in enumerate(asks, 1)))
    offers, know = near(plan)
    out += [f"To know, nothing to answer: {line}" for line in know]
    out += [f'(Not for the reply. On a yes to {fits.split("=")[1]}: draw_plan.py <the plan> --use-field "{fits}", before the dry run.)' for _, fits in offers]
    if (plan.get("build") or {}).get("template_id"):
        out.append("The form is in the org already: building it updates that form.")
    return out


def will_create(plan: dict, report: dict) -> list[str]:
    """What the build writes, counted from its dry run. New fields are the plan's: the dry run lists none, because they are created first, in a step of their own."""
    rows, made = report["sections"], report.get("components_to_create") or []
    name = (report.get("template") or {}).get("Name")
    updates = bool((plan.get("build") or {}).get("template_id"))
    parts = [f"{'the' if updates else '1'} form template{f' ({name})' if name else ''}", many(len(report["pages"]), "page"),
             f"{many(len(rows), 'section')} with {many(sum(asked(s) for s in sections(plan)), 'question')}"]
    if made:
        parts.append(f"{many(len(made), 'form component')} ({', '.join(str(c.get('name')) + (' for the header' if c.get('kind') == 'header' else '') for c in made)})")
    out = [("The form is in the org already, so the build updates it: " if updates else "The build will create, as a draft: ") + ", ".join(parts) + "."]
    fields = new_fields(plan)
    out.append(f"New fields ({len(fields)}), created before it in their own step with their own yes, so the dry run does not list them: {'; '.join(fields)}."
               if fields else "No new field.")
    mails = [EMAILS.get(key, f"the {str(key).replace('_', ' ')} email") for h in report.get("handoffs") or [] for key in (h.get("emails") or {})]
    if mails:
        out.append(f"After it, in a step of its own: {', '.join(dict.fromkeys(mails))}.")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plan", help="_forms/<slug>/plan.json")
    ap.add_argument("--dry-run", required=True, help="the file the build's dry run wrote")
    args = ap.parse_args(argv)
    try:
        plan, report = (json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig")) for p in (args.plan, args.dry_run))
    except (OSError, ValueError) as exc:
        print(f"Cannot read what the dry run wrote: {exc}")
        return 1
    if not (isinstance(report, dict) and isinstance(report.get("pages"), list) and isinstance(report.get("sections"), list)):
        print("That is not a dry run that passed, so there is no list of what the build creates. Do what its own answer says and run it again.")
        return 1
    print("For the reply, what the build will create:")
    for line in will_create(plan, report):
        print(f"  {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
