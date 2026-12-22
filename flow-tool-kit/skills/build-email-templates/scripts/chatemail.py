#!/usr/bin/env python3
"""A built email from claude.ai chat: the template, then the Form Template's email fields, each with its own question.

    python3 chatemail.py context <plan.json> [more plans] [--rows reads.json] [--instance-url <My Domain URL>] [--catalog ...] [--brand ...] --out org.json
    python3 chatemail.py template <build.json> --template <DeveloperName> [--rows reads.json] [--connector "<name>"] --out email.json
    python3 chatemail.py settings <build.json> [--form "<Form Template>"] [--rows reads.json] [--connector "<name>"] --out settings.json
    python3 chatemail.py check <email.json or settings.json> --rows back.json [--out fix.json]

context    the org context emailbuild.py build takes: it prints the reads for exactly the fields these emails merge and the images they
           show, and writes org.json from what came back. Never a list of every field.
template   creates the one email template named, as emailbuild.py built it: the kind a deploy makes (a Lightning template on Form
           Submission), so the form finds it and its merges fill. A developer name that is taken stops it: never a second one.
settings   names the templates on the Form Template, when each is in the org once, and of that kind. Only the four fields that name
           a template are written from chat. What turns sending on (Send, Recipients, Attach PDF) is one line for the person, and
           anything else in the build's settings is refused.
check      the read back of either, compared exactly, but the email's HTML by what it says: Salesforce spells the same HTML its own way.
           A real difference in a template this file made prints one more question, and the one request that puts it right.

Both print the reads they need first (save what came back by key, run again with --rows), then the question to ask, word for word,
and write the requests build-template's chatbuild.py gives out after the yes. Off while the org connector standard (Chat's routes)
says `not yet` for email templates. No email is sent, and no test is made, from here. Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(SKILL_DIR)), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path[:0] = [_SHARED_LIB, HERE]  # its own folder too: python3 -I does not look there
import chatchange as cc  # noqa: E402
import emailbuild as eb  # noqa: E402

N = "FlowToolKit__"
ROUTE = "Email templates"
NOT_YET = "putting an email template in your org, or setting one on the form. Its files are ready for Claude Code, or for someone in Setup"
FORM_TEMPLATE = N + "Form_Template__c"
KIND = {"UiType": "SFX", "TemplateType": "custom", "TemplateStyle": "none", "RelatedEntityType": eb.SUBMISSION}  # what a deploy makes, and what the form looks for
UNCHECKED = ("Not checked from chat: the Default Workflow User every one of these emails is sent from, and Deliverability. Check them in Setup "
             "(Process Automation Settings, and Deliverability), or in Claude Code.")
UNSHOWN = "Not shown from chat: the answers filled into the email, since no test email is sent from here (chat cannot read the sender)."
RECORD = ("Name", "DeveloperName", "FolderId", "TemplateType", "TemplateStyle", "UiType", "RelatedEntityType", "Subject", "HtmlValue", "IsActive", "Description")
# The only fields of the Form Template chat writes for an email, each by its name, and what naming a template there makes happen
NAMES = {"Email_Template_Name_Confirmation__c": "Send_Confirmation__c", "Email_Template_Name_Saved__c": "Send_Save_Progress_Email__c",
         "Email_Template_Name_Resume_Form__c": None, "Email_Template_Name_Start_Form__c": None}
MERGE = re.compile(r"\{\{\{" + re.escape(eb.SUBMISSION) + r"\.(\w+)\}\}\}")


# ---------------------------------------------------------------- the HTML as Salesforce keeps it
def as_stored(markup: str) -> str:
    """The same HTML the way Salesforce writes it back (seen in four stored templates): an empty head, a space before a closing
    slash, and &nbsp; for &#160;."""
    markup = re.sub(r"^<html><body\b", "<html><head></head><body", markup)
    return re.sub(r"\s*/>", " />", markup).replace("&#160;", "&nbsp;")


def own_names(read, record: dict, namespace: str | None) -> dict:
    """The record with every Form Submission field it merges named as the org stores it: as written, or the org's own under its own
    namespace. A field with a prefix is never taken for one without. A field the org lacks stops it."""
    spelled = {m: {m} | ({f"{namespace}__{m}"} if namespace and m.count("__") == 1 else set()) for text in (record["Subject"], record["HtmlValue"]) for m in MERGE.findall(text) if m != "Name"}
    if not spelled:
        return dict(record)
    have = {r["QualifiedApiName"] for r in read(f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{eb.SUBMISSION}' "
                                                f"AND QualifiedApiName IN ({cc.quoted(sorted(set().union(*spelled.values())))})", True)}
    names = {m: ([m] if m in have else sorted(ways & have)) for m, ways in spelled.items()}
    missing = sorted(m for m, found in names.items() if len(found) != 1)
    if missing:
        raise ValueError(f"the email merges {', '.join(missing)}, which Form Submission does not have: nothing is created")
    return {k: MERGE.sub(lambda m: "{{{%s.%s}}}" % (eb.SUBMISSION, names.get(m[1], [m[1]])[0]), v) if isinstance(v, str) else v for k, v in record.items()}


def for_this_org(summary: dict, org) -> None:
    built_for = (summary.get("org") or {}).get("org_id")
    if built_for and built_for[:15] != org.id[:15]:
        raise ValueError("these emails were built for another org (their images carry its address): build again with this org's context")
    if not built_for and any(t.get("images") for t in summary.get("templates") or []):
        raise ValueError("the build does not say which org its images are in: build again with this org's context")


def template(args, summary: dict, read, org, cb) -> dict:
    for_this_org(summary, org)
    found = next((t for t in summary.get("templates") or [] if t["name"] == args.template), None)
    if not found:
        raise ValueError(f"build.json has no email template named {args.template}")
    record = {**found["record"], "FolderId": org.id}
    if set(record) != set(RECORD):
        raise ValueError(f"the build's record holds something chat does not send, or lacks something ({', '.join(sorted(set(record) ^ set(RECORD)))}): build it "
                         "again with emailbuild.py")
    wrong = [f"{k} {record.get(k)}" for k, v in KIND.items() if record.get(k) != v]
    if wrong:
        raise ValueError(f"the form would never find this template ({', '.join(wrong)}): build it again with emailbuild.py")
    taken_soql = f"SELECT Id, {', '.join(RECORD)} FROM EmailTemplate WHERE DeveloperName = {cc.quoted([found['name']])}"
    taken = org.rest(taken_soql)
    record = own_names(read, record, org.namespace)
    record["HtmlValue"] = as_stored(record["HtmlValue"])
    if len(taken) == 1 and all(cb.same_field("EmailTemplate", k, v, taken[0].get(k)) for k, v in record.items()):
        return {"nothing_to_do": f"the email template {found['label']} is in the org already, exactly as it was built here: name it on the form next"}
    if taken:
        raise ValueError(f"the org already has an email template named {found['name']} ({taken[0].get('Name')}), and a second one by that name could be sent in "
                         "its place, so none is made. Give the new one another name in the plan, or change that one in Setup, Email Templates")
    return {"change": "email", "yes_to": {"do": ["create", "make", "add"], "what": ["email template", "template", "email"], "names": [found["label"], found["name"]], "count": 1,
                                           "said": ["in Public Email Templates"]},
            "requests": [cc.create(cb, "email", "EmailTemplate", record, f"The email template {found['label']}: created.", taken_soql)],
            "question": org.asked(f"Create this email template in {org.words}?\n- Template: {found['label']} ({found['name']}), in Public Email Templates\n"
                   f"- For the form: {', '.join(found.get('forms') or [])}\n- Subject: {found['record']['Subject']}\n"
                   f"The form does not use it until it is named there, which I ask about next, on its own. No email is sent.\n{UNCHECKED}\n{UNSHOWN}", f"Shall I create the email template {found['label']} in {org.words}?", cb.namespace_line(org.check, found["name"], "An email template"))}


def to_start(given: dict, labels: dict) -> str:
    """The one line for the person: what turns sending on, never written from chat."""
    said = {k: label + ("" if given[k] is True else f" ({given[k]})") for k, label in labels.items() if given.get(k)}
    if not said:
        return ""
    pdf = " The answers PDF also needs a running user, which is a deploy." if "Attach_PDF_Confirmation__c" in said else ""
    return f"To start sending, turn on {', '.join(said.values())} on the Form Template, once the sender is checked.{pdf}"


def settings(args, summary: dict, read, org, cb) -> dict:
    for_this_org(summary, org)
    form = eb.one_form(summary, args.form)
    given = form.get("settings") or {}
    start = to_start(given, cb.SENDING)
    other = sorted(set(given) - set(NAMES) - set(cb.SENDING))
    if other:
        raise ValueError(f"the build's settings hold {', '.join(other)}, which chat never writes: build it again with emailbuild.py. Nothing is set")
    built = {t["name"] for t in summary.get("templates") or []}
    strange = sorted(str(v) for k, v in given.items() if k in NAMES and v not in built)
    if strange:
        raise ValueError(f"the settings name {', '.join(strange)}, which is not an email template of this build. Nothing is set")
    wanted = {N + k: given[k] for k in NAMES if k in given}
    if not wanted:
        return {"nothing_to_do": "this build names no email template on the Form Template. " + start}
    sends = [N + NAMES[k] for k in NAMES if k in given and NAMES[k]]
    where = f"Id = {cc.quoted([form['id']])}" if form.get("id") else f"Name = {cc.quoted([form['form_template']])}"
    rows = org.rest(f"SELECT Id, Name, {', '.join(sorted([*wanted, *sends]))} FROM {FORM_TEMPLATE} WHERE {where}")
    if len(rows) != 1:
        raise ValueError(f"{len(rows) or 'no'} Form Template{'s are' if len(rows) != 1 else ' is'} named {form['form_template']}: build the form first, or "
                         "put its Id in the plan")
    row, called = rows[0], sorted(set(wanted.values()))
    have = org.rest(f"SELECT Id, DeveloperName, {', '.join(KIND)} FROM EmailTemplate WHERE DeveloperName IN ({cc.quoted(called)})") if called else []
    for name in called:
        mine = [r for r in have if r["DeveloperName"] == name]
        if len(mine) != 1 or any(mine[0].get(k) != v for k, v in KIND.items()):
            raise ValueError(f"the email template {name} is " + ("not in the org yet: create it first" if not mine else "there more than once" if len(mine) > 1
                             else "not one the form can use (a Lightning template on Form Submission)") + ". Nothing is set")
    on = [cb.SENDING[s.removeprefix(N)] for s in sends if row.get(s) is True]
    changes = {k: v for k, v in wanted.items() if not cb.same(v, row.get(k))}
    if not changes:
        return {"nothing_to_do": f"the Form Template {row['Name']} already names these email templates. " + start}
    lines = [f"- {k.removeprefix(N)}: {v} (now {row.get(k) or 'empty'})" for k, v in changes.items()]
    request = {"step": "form", "kind": "update", "object": FORM_TEMPLATE, "method": "PATCH", "path": f"{cb.API}/sobjects/{FORM_TEMPLATE}/{row['Id']}",
               "body": changes, "waits_for": [], "say": f"The email templates named on {row['Name']}: filled in."}
    live = [f"{' and '.join(on)} {'is' if len(on) == 1 else 'are'} already on for this form, so real people get the new email from then on."] if on else []
    live += ["The resume link and the start invitation have no switch: naming their template is what makes it the one real people get."] \
        if any(k in given and not NAMES[k] for k in NAMES) else []
    return {"change": "email settings",
            "yes_to": {"do": ["name", "set", "use"], "what": ["email template", "template", "email"], "names": called if len(changes) == 1 else [], "count": len(changes),
                       "where": ["on the form", f"on {row['Name']}"]},
            "requests": [request], "ids": {"form": row["Id"]},
            "question": org.asked("\n".join([f"Name {'this email template' if len(changes) == 1 else 'these email templates'} on the form {row['Name']} in {org.words}?", *lines,
                              *live, "Nothing else on the form is changed. " + start, UNCHECKED, UNSHOWN]),
                                              f"Shall I name {'it' if len(changes) == 1 else 'them'} on {row['Name']} in {org.words}?"), "beside": start or None}


# ---------------------------------------------------------------- before the build, and after the create
def context(args) -> int:
    """org.json for emailbuild.py build: this org, the images the emails show and the Form Submission fields they merge, each read by name."""
    cb = cc.chatbuild(SKILL_DIR)
    plans = [eb.read_json(p, "plan") for p in args.plans]
    brand = eb.read_kit(args.brand)
    merged, images = set(), set()
    for plan in plans:
        for email in (plan.get("emails") or {}).values():
            if isinstance(email, dict):
                merged |= {m for m in eb.lh.merges(json.dumps(email, ensure_ascii=False)) if not m.startswith(eb.lh.GLOBAL_PREFIXES) and m not in eb.ALWAYS_FIELDS}
    reader = cb.RowsOrg(cc.saved(args))
    row = cb.organization(reader)
    if row is None:
        return cc.print_reads(reader)
    check = cb.checked_org(row)
    _, _, kit = eb.brand_from(eb.read_json(args.catalog, "catalog") or {}, brand, eb.kit_names(brand, args.plans[0], check["org_id"], args.config))
    for plan in plans:
        assets = {**kit, **(plan.get("assets") or {})}
        images |= {str(assets[r]).removeprefix("asset:") for r in ("logo", "banner") if assets.get(r) and not str(assets[r]).startswith("https://")}
    ways = {m: {m} | ({f"{check['namespace']}__{m}"} if check["namespace"] and m.count("__") == 1 else set()) for m in merged}
    found = {r["QualifiedApiName"] for r in reader.ask(f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{eb.SUBMISSION}' AND "
                                                       f"QualifiedApiName IN ({cc.quoted(sorted(set().union(*ways.values())))})", True)} if ways else set()
    assets = reader.ask("SELECT DeveloperName, NamespacePrefix, IsVisibleByExternalUsers FROM ContentAsset WHERE DeveloperName IN "
                        f"({cc.quoted(sorted({i.rpartition('__')[2] for i in images}))})") if images else []
    if reader.needs:
        return cc.print_reads(reader)
    here = {"org_id": check["org_id"], "submission_fields": sorted({"Name", *(m for m, spelled in ways.items() if spelled & found)}), "assets": assets}
    cc.write(args.out, {**here, **({"instance_url": args.instance_url} if args.instance_url else {})})
    print(json.dumps({"org_json": args.out, "merge_fields_found": sorted(m for m in ways if ways[m] & found), "not_in_the_org": sorted(m for m in ways if not ways[m] & found),
                      **({"ask_them": "The emails show an image, and its address needs the org's My Domain URL: ask them for it (Setup, My Domain), and run this again with "
                                      "--instance-url. Without it the images are left out."} if images and not args.instance_url else {})}, indent=1, ensure_ascii=False))
    return 0


def shown(key: str, sent, got) -> str:
    """Where the two differ, in a few words of each."""
    a, b = str(sent), str(got)
    at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    cut = slice(max(0, at - 20), at + 40)
    return f"- {key}: I sent \"{a[cut]}\", and your org has \"{b[cut]}\"" if max(len(a), len(b)) > 70 else f"- {key}: I sent \"{a}\", and your org has \"{b}\""


def check(args) -> int:
    """The read back, and a way on: a template that differs is put right by one request of its own, asked for again."""
    cb = cc.chatbuild(SKILL_DIR)
    state, rows = cb.load(pathlib.Path(args.file)), cc.saved(args)
    step = next(r["step"] for r in state["requests"] if r["kind"] != "read")
    request, row = cb.find(state, step), None
    try:
        row = next(iter(cb.answer_rows(rows.get(step))), None)
    except cb.BuildError:
        pass  # chatbuild says which one was not read back
    sent = cb.fill(request["body"], state["ids"])
    out = cb.check(state, rows)
    if out["passed"]:
        print(json.dumps({**out, "say_with_it": [UNCHECKED, UNSHOWN]}, indent=1, ensure_ascii=False))
        return 0
    if out["not_sent"] or out["not_read_back"] or not row:
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return 1
    if step != "email":
        out["next"] = "Say each difference. Then run chatemail.py settings again: it reads the form, and asks only for what differs."
    elif request["kind"] == "update" or not cb.route_on(ROUTE):
        out["next"] = ("Say each difference, and stop: nothing more is sent for it. The person looks at the template in Setup, Email Templates. It is not named on the form "
                       "until it is right.")
    elif not args.out:
        out["next"] = "Say each difference. Run this again with --out <fix.json> for the one request that puts it right, and its question."
    else:
        wrong = {k: v for k, v in sent.items() if not cb.same_field("EmailTemplate", k, v, row.get(k))}
        title, template_id = cb.title(request), state["ids"][step]
        soql = f"SELECT Id, {', '.join(wrong)} FROM EmailTemplate WHERE Id = '{template_id}'"
        again = cb.read_again("again:1", cb.get(soql), [{"Id": row.get("Id", template_id), **{k: row.get(k) for k in wrong}}], "What I asked about: read again.")
        fix = {"step": step, "kind": "update", "object": "EmailTemplate", "method": "PATCH", "path": f"{cb.API}/sobjects/EmailTemplate/{template_id}", "body": wrong,
               "waits_for": [], "say": f"{title}: updated."}
        ask = (f"{title} was created in {state['org']}, and what your org holds differs from what I sent:\n" + "\n".join(shown(k, v, row.get(k)) for k, v in wrong.items())
               + f"\nNothing else in it changes, and no email is sent.\nShall I put it right in {state['org']}?")
        asked = cb.question(ask)
        made = cb.sealed({"change": "email fix", "org": state["org"], "namespace_check": state["namespace_check"], "requests": [again, fix], "ids": {step: template_id}, "done": [],
                          "ask": asked["text"], "question": asked, "yes_to": {"do": ["put", "correct", "fix"], "what": ["email template", "template"], "count": 1}})
        cc.write(args.out, made)
        out.update(ask=made["ask"], question=made["question"]["id"], next=cc.NEXT + ". After it, chatemail.py check on this new file")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A built email from claude.ai chat, each change its own question")
    sub = parser.add_subparsers(dest="change", required=True)
    for name in ("template", "settings"):
        p = sub.add_parser(name)
        p.add_argument("build", help="emailbuild.py's build.json")
        if name == "template":
            p.add_argument("--template", required=True, help="the email template's developer name, as build.json has it")
        else:
            p.add_argument("--form", help="the Form Template's Name, when the build covers several")
        cc.arguments(p)
    p = sub.add_parser("context")
    p.add_argument("plans", nargs="+", help="plan.json, or an emails.json with the same keys")
    p.add_argument("--catalog", help="org-catalog's catalog.json, for the brand kit's images")
    p.add_argument("--brand", help="the brand kit's brand-kit.json, as read from its design system, for its images")
    p.add_argument("--config", help="flow-tool-kit.json, for this org's names for them (default: found above the plan)")
    p.add_argument("--instance-url", help="the org's My Domain URL, when the emails show an image")
    cc.arguments(p)
    p = sub.add_parser("check")
    p.add_argument("file", help="the requests file that was sent")
    p.add_argument("--rows", help="what chatbuild.py reads gave, each whole answer under its step")
    p.add_argument("--out", help="where the one request that puts a difference right is written")
    args = parser.parse_args(argv)
    if args.change in ("context", "check"):
        try:
            return {"context": context, "check": check}[args.change](args)
        except (eb.InputError, cc.siblings.NotFound, OSError, ValueError, KeyError, StopIteration) as error:
            sys.exit(f"chatemail: {error}")
        except cc.chatbuild(SKILL_DIR).BuildError as error:
            sys.exit(f"chatemail: {error}")
    make = {"template": template, "settings": settings}[args.change]
    try:
        summary = eb.read_build(args.build)
        if args.change == "settings":
            eb.one_form(summary, args.form)
    except eb.InputError as error:
        sys.exit(f"chatemail: {error}")
    return cc.run("chatemail", SKILL_DIR, lambda cb: cb.route_on(ROUTE), NOT_YET, args, lambda read, org, cb: make(args, summary, read, org, cb))


if __name__ == "__main__":
    sys.exit(main())
