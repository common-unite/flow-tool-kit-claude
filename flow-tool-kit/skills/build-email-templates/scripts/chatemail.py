#!/usr/bin/env python3
"""Emails from claude.ai chat: written, built, asked about once and put in the org, in two commands.

    python3 chatemail.py all <plan.json> [more plans] [--rows reads.json] [--connector "<name>"] --out email.json
    python3 chatemail.py go  <email.json> --question <id> --words "<their whole message>"
    python3 chatemail.py go  <email.json> --answers <what came back, by step>

all        everything at once: the reads, the build and its preview, and one question that names every change (each template, the list field
           and its access and who gets it, the templates named on the form). One yes covers what it names and nothing else.
go         takes the yes, then gives what can be sent together, a group at a time, records every answer from one file, compares the lot with
           what was sent, and ends with what to say and the staff flow's file and commands.

The same in parts, for one template alone or for the form's fields alone:

    python3 chatemail.py context <plan.json> [more plans] [--rows reads.json] [--instance-url <My Domain URL>] [--catalog ...] [--brand ...] --out org.json
    python3 chatemail.py template <build.json> --template <DeveloperName> [--rows reads.json] [--connector "<name>"] --out email.json
    python3 chatemail.py staff    <build.json> [--form "<Form Template>"] [--form-id <Id in that org>] [--alias <org alias>] --out staff-flow.zip
    python3 chatemail.py settings <build.json> [--form "<Form Template>"] [--rows reads.json] [--connector "<name>"] --out settings.json
    python3 chatemail.py check <email.json or settings.json> --rows back.json [--out fix.json]

context    the org context emailbuild.py build takes: it prints the reads for exactly the fields these emails merge and the images they
           show, and writes org.json from what came back. Never a list of every field.
template   creates the one email template named, as emailbuild.py built it: the kind a deploy makes (a Lightning template on Form
           Submission), so the form finds it and its merges fill. A developer name that is taken stops it: never a second one. With an
           answer of several choices in it, the same question names the formula field that shows them as a list, and who can read it.
staff      the staff notification's flow, which is not made from chat: a ZIP of it alone, and the commands that put it in the org. Its email
           template is created with `template`, as any other. It finds the form by its record, which differs in each org: for another org,
           --form-id is the Id of the form there.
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
import contextlib
import io
import json
import os
import pathlib
import re
import shlex
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(SKILL_DIR)), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path[:0] = [_SHARED_LIB, HERE]  # its own folder too: python3 -I does not look there
import chatchange as cc  # noqa: E402
import picklistvalues  # noqa: E402  the active choices of a field, one query shape
import emailbuild as eb  # noqa: E402
import listfields as lf  # noqa: E402

N = "FlowToolKit__"
ROUTE = "Email templates"
NOT_YET = "putting an email template in your org, or setting one on the form. Its files are ready for Claude Code, or for someone in Setup"
FORM_TEMPLATE = N + "Form_Template__c"
KIND = {"UiType": "SFX", "TemplateType": "custom", "TemplateStyle": "none", "RelatedEntityType": eb.SUBMISSION}  # what a deploy makes, and what the form looks for
CONVERSION = N + "Conversion_Type__c"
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


def own_names(read, record: dict, namespace: str | None, coming=(), have=None) -> dict:
    """The record with every Form Submission field it merges named as the org stores it: as written, or the org's own under its own
    namespace. A field with a prefix is never taken for one without. A field the org lacks stops it, but one made just before it (`coming`).
    `have`: the names this very run has read from the org."""
    spelled = {m: {m} | ({f"{namespace}__{m}"} if namespace and m.count("__") == 1 else set()) for text in (record["Subject"], record["HtmlValue"]) for m in MERGE.findall(text) if m != "Name"}
    if not spelled:
        return dict(record)
    have = set(have) | set(coming) if have is not None else {r["QualifiedApiName"] for r in read(f"SELECT QualifiedApiName FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{eb.SUBMISSION}' "
                                                f"AND QualifiedApiName IN ({cc.quoted(sorted(set().union(*spelled.values())))})", True)} | set(coming)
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


def forms_of(summary: dict, found: dict, org) -> list[dict]:
    """The Form Templates this email is for, as the org has them now: the fields that name its emails, what turns each on, and whether
    a submission is turned into records at all. Part of what the question rests on, so it is read again after the yes."""
    fields = [eb.USES[u]["field"] for u in found.get("uses") or [] if eb.USES[u]["field"]]
    forms = [f for f in summary.get("form_templates") or [] if f["form_template"] in (found.get("forms") or [])]
    if not fields or not forms:
        return []
    ids, names = [f["id"] for f in forms if f.get("id")], [f["form_template"] for f in forms if not f.get("id")]
    where = " OR ".join([*([f"Id IN ({cc.quoted(ids)})"] if ids else []), *([f"Name IN ({cc.quoted(names)})"] if names else [])])
    more = [NAMES[f] for f in fields if NAMES[f]]
    return org.rest(f"SELECT Id, Name, {', '.join(sorted(N + f for f in [*fields, *more]))} FROM {FORM_TEMPLATE} WHERE {where}")


def in_use(found: dict, rows: list[dict], cb) -> tuple[str, bool]:
    """(the one true line on whether the form uses this email, from what the form holds now; whether naming it is still to be asked)."""
    fields = [eb.USES[u]["field"] for u in found.get("uses") or [] if eb.USES[u]["field"]]
    if not fields:
        return "No form names this one: its notification flow sends it. That flow is not made from chat: I give you its file and the commands next.", False
    if not rows:
        return "The form is not in your org yet, so nothing uses this email until the form is built and names it.", True
    named = [(r, f) for r in rows for f in fields if r.get(N + f) == found["name"]]
    if len(named) < len(rows) * len(fields):
        return "The form does not use it until it is named there, which I ask about next, on its own.", True
    called = " and ".join(sorted({str(r["Name"]) for r in rows}))
    live = [cb.SENDING[NAMES[f]] for r, f in named if NAMES[f] and r.get(N + NAMES[f]) is True]
    off = [cb.SENDING[NAMES[f]] for r, f in named if NAMES[f] and r.get(N + NAMES[f]) is not True]
    line = f"The form {called} already names this template, so it uses it as soon as the template exists, and there is no naming question after this one."
    if off:
        line += f" It is not sent while {' and '.join(dict.fromkeys(off))} is off."
    if live or any(not NAMES[f] for _, f in named):
        line += " Real people get it from then on" + (f": {' and '.join(dict.fromkeys(live))} is on." if live else ".")
    return line, False


def to_send(found: dict, org) -> dict:
    """The record of one built template, for this org, of the one kind the form finds."""
    record = {**found["record"], "FolderId": org.id}
    if set(record) != set(RECORD):
        raise ValueError(f"the build's record holds something chat does not send, or lacks something ({', '.join(sorted(set(record) ^ set(RECORD)))}): build it "
                         "again with emailbuild.py")
    wrong = [f"{k} {record.get(k)}" for k, v in KIND.items() if record.get(k) != v]
    if wrong:
        raise ValueError(f"the form would never find this template ({', '.join(wrong)}): build it again with emailbuild.py")
    return record


def is_there(found: dict, record: dict, taken: list[dict], cb) -> bool:
    """Whether the org has this very template already. Another one by its developer name is a stop."""
    if len(taken) == 1 and all(cb.same_field("EmailTemplate", k, v, taken[0].get(k)) for k, v in record.items()):
        return True
    if taken:
        raise ValueError(f"the org already has an email template named {found['name']} ({taken[0].get('Name')}), and a second one by that name could be sent in "
                         "its place, so none is made. Give the new one another name in the plan, or change that one in Setup, Email Templates")
    return False


def template(args, summary: dict, read, org, cb) -> dict:
    for_this_org(summary, org)
    found = next((t for t in summary.get("templates") or [] if t["name"] == args.template), None)
    if not found:
        raise ValueError(f"build.json has no email template named {args.template}")
    record = to_send(found, org)
    taken_soql = f"SELECT Id, {', '.join(RECORD)} FROM EmailTemplate WHERE DeveloperName = {cc.quoted([found['name']])}"
    taken = org.rest(taken_soql)
    forms = forms_of(summary, found, org)
    new, there = lf.in_org(found.get("list_fields") or [], read, cb, org.namespace)
    record = own_names(read, record, org.namespace, spelled_here([*new, *there], org))
    record["HtmlValue"] = as_stored(record["HtmlValue"])
    used, ask_naming = in_use(found, forms, cb)
    after = "name it on the form next (settings)" if ask_naming else "the form names it already" if forms else "its flow is next (staff)"
    if is_there(found, record, taken, cb):
        return {"nothing_to_do": f"the email template {found['label']} is in the org already, exactly as it was built here: {after}. {used}"}
    before, lines = lf.chat(new, (found.get("forms") or [found["label"]])[0], read, org, cb) if new else ([], [])
    lines += list(filter(None, map(lf.already, [*({**f, "exists": True} for f in there), *new])))
    lines += [x for x in (eb.website_line(found.get("pictures") or {}),) if x]
    what = ["email template", "template", "email", *(["field", "template and the field", "template and field", "field and the template", "email and the field"] if new else [])]
    return {"change": "email", "yes_to": {"do": ["create", "make", "add"], "what": what, "names": [found["label"], found["name"]], "count": 1, **({"many": True} if new else {}),
                                           "said": ["in Public Email Templates"]},
            "next": cc.NEXT + ("" if ask_naming or not forms else ". There is no naming question after it: the form names it already"),
            "requests": [*before, cc.create(cb, "email", "EmailTemplate", record, f"The email template {found['label']}: created.", taken_soql)],
            "question": org.asked(f"Create this email template in {org.words}?\n- Template: {found['label']} ({found['name']}), in Public Email Templates\n"
                   f"- For the form: {', '.join(found.get('forms') or [])}\n- Subject: {found['record']['Subject']}\n"
                   + "".join(f"{line}\n" for line in lines)
                   + f"{used} No email is sent.\n{UNCHECKED}\n{UNSHOWN}", f"Shall I create {'all of it' if new else 'the email template ' + found['label']} in {org.words}?", cb.namespace_line(org.check, found["name"], "An email template"))}


def spelled_here(fields: list[dict], org) -> list[str]:
    return [f"{org.namespace}__{f['name']}" if org.namespace else f["name"] for f in fields]


NOTHING_CONVERTS = (None, "", "Bypass")  # the conversion stops before its email step (package-behaviour.md, Confirmation in detail)


def still_needed(form: dict, row: dict) -> list[str]:
    """What else has to be true before a person gets the email: a submission that becomes a Contact or Lead, and the access of whoever
    fills the form in and whoever the email is sent as (package-behaviour.md, Who needs what)."""
    import newfields
    confirms, out = (form.get("settings") or {}).get("Email_Template_Name_Confirmation__c"), []
    if confirms and row.get(CONVERSION) in NOTHING_CONVERTS:
        out.append(f"This form's Conversion Type is {row.get(CONVERSION) or 'empty'}, so no confirmation goes out yet, whatever is turned on: it goes to the Contact or Lead a "
                   "submission becomes, and this form makes none. That takes a mapping flow (ask me for it).")
    audience = form.get("audience")
    guests = "guest" in newfields.who_fills_it_in({"intake": {"audience": audience}})
    if guests or not audience:
        opens = f"the permission set {form['permission_set']}" if form.get("permission_set") else "a permission set of yours"
        out.append(("People who are not signed in fill in this form: the" if guests else "If people who are not signed in fill in this form, the")
                   + f" site's guest user needs Form (Flow User), and Read and Edit on the form's own fields ({opens}), both given in Setup. Without them the answers this email shows "
                   "are never saved. The guest needs nothing for the email itself.")
    if confirms:
        out.append("The confirmation is sent as Salesforce's own Automated Process user, which takes no permission set. If your org names another user to run the conversion, that "
                   "user needs Read on every field the email shows.")
    return out


def hand_over(flow: dict, out: pathlib.Path, alias: str, form_id: str | None, made: bool = False) -> dict:
    """A staff notification's flow alone, in a ZIP, with the commands that put that one file in the org, never the project's flows folder.
    `made`: it is given with the result, when its email template is there."""
    folder, path = "staff-flow", "force-app/main/default/flows"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{folder}/sfdx-project.json", json.dumps({"packageDirectories": [{"path": "force-app", "default": True}], "sourceApiVersion": "62.0"}, indent=1) + "\n")
        z.writestr(f"{folder}/{path}/{flow['name']}.flow-meta.xml", eb.staff_flow_xml(flow["form"], flow["template"], flow["to"], form_id))
    return {"file": str(out), "commands": [f"unzip {out.name}", f"cd {folder}", f"sf org login web --alias {alias}",
                                           f"sf project deploy start --source-dir {path}/{flow['name']}.flow-meta.xml --target-org {alias}"],
            "say": [f"The staff email's template is made in chat. Its flow, {flow['name']}, is not: the connector has answered new flows with a server error, so it comes as this file.",
                    f"It needs the email template {flow['template']}, which is in your org now: the flow finds it by that name." if made else
                    f"Create the template {flow['template']} first: the flow finds it by that name, and without it staff get nothing and the submission's Conversion Log says why.",
                    f"The flow is on as soon as it is deployed: from then on every {flow['form']} submission emails {', '.join(flow['to'])}.",
                    f"{eb.by_record(flow['form']) if form_id else eb.name_only(flow['form'])} Renaming the email template stops {'it' if form_id else 'it too'}.",
                    "The last command sends that one file and nothing else of a project.",
                    "For a sandbox, add --instance-url https://test.salesforce.com to the login command."],
            "next": "give them the file and the commands as they are, with each line of say"}


def staff(args) -> int:
    """The one part of a staff notification chat cannot make: its flow, by itself, ready to deploy."""
    summary = eb.read_build(args.build)
    flows = [f for f in summary.get("flows") or [] if not args.form or f["form"] == args.form]
    if len(flows) != 1:
        raise ValueError("this build has no staff notification" + (f" for {args.form}" if args.form else "") if not flows else
                         f"this build has several staff notifications: pass --form with one of {', '.join(f['form'] for f in flows)}")
    if args.form_id and not eb.AN_ID.match(args.form_id):
        raise ValueError(f"--form-id {args.form_id} is not a record Id: it is the Id of the Form Template in the org the flow goes to")
    print(json.dumps(hand_over(flows[0], pathlib.Path(args.out), args.alias, args.form_id or flows[0].get("form_id")), indent=1, ensure_ascii=False))
    return 0


def to_start(given: dict, labels: dict) -> str:
    """The one line for the person: what turns sending on, never written from chat."""
    said = {k: label + ("" if given[k] is True else f" ({given[k]})") for k, label in labels.items() if given.get(k)}
    if not said:
        return ""
    pdf = " The answers PDF also needs a running user, which is a deploy." if "Attach_PDF_Confirmation__c" in said else ""
    return f"To start sending, turn on {', '.join(said.values())} on the Form Template, once the sender is checked.{pdf}"


def named_by(summary: dict, form: dict, cb) -> dict:
    """{the Form Template's field: the template it names} from the build, for the four fields chat writes, and nothing else."""
    given = form.get("settings") or {}
    other = sorted(set(given) - set(NAMES) - set(cb.SENDING))
    if other:
        raise ValueError(f"the build's settings hold {', '.join(other)}, which chat never writes: build it again with emailbuild.py. Nothing is set")
    built = {t["name"] for t in summary.get("templates") or []}
    strange = sorted(str(v) for k, v in given.items() if k in NAMES and v not in built)
    if strange:
        raise ValueError(f"the settings name {', '.join(strange)}, which is not an email template of this build. Nothing is set")
    return {N + k: given[k] for k in NAMES if k in given}


def naming(form: dict, row: dict, wanted: dict, cb) -> tuple[dict, list[str]]:
    """(what changes on the form, the question's lines on it): each field with its new value and the old one, and whether real people get it."""
    changes = {k: v for k, v in wanted.items() if not cb.same(v, row.get(k))}
    on = [cb.SENDING[NAMES[k.removeprefix(N)]] for k in wanted if NAMES[k.removeprefix(N)] and row.get(N + NAMES[k.removeprefix(N)]) is True]
    lines = [f"- {k.removeprefix(N)}: {v} (now {row.get(k) or 'empty'})" for k, v in changes.items()]
    lines += [f"{' and '.join(on)} {'is' if len(on) == 1 else 'are'} already on for this form, so real people get the new email from then on."] if on else []
    if any(not NAMES[k.removeprefix(N)] for k in wanted):
        lines.append("The resume link and the start invitation have no switch: naming their template is what makes it the one real people get.")
    return changes, lines


def name_it(step: str, row: dict, changes: dict, cb) -> dict:
    return {"step": step, "kind": "update", "object": FORM_TEMPLATE, "method": "PATCH", "path": f"{cb.API}/sobjects/{FORM_TEMPLATE}/{row['Id']}",
            "body": changes, "waits_for": [], "say": f"The email templates named on {row['Name']}: filled in."}


def settings(args, summary: dict, read, org, cb) -> dict:
    for_this_org(summary, org)
    form = eb.one_form(summary, args.form)
    start = to_start(form.get("settings") or {}, cb.SENDING)
    wanted = named_by(summary, form, cb)
    if not wanted:
        return {"nothing_to_do": "this build names no email template on the Form Template. " + start}
    sends = [N + NAMES[k.removeprefix(N)] for k in wanted if NAMES[k.removeprefix(N)]]
    where = f"Id = {cc.quoted([form['id']])}" if form.get("id") else f"Name = {cc.quoted([form['form_template']])}"
    rows = org.rest(f"SELECT Id, Name, {', '.join(sorted([*wanted, *sends, CONVERSION]))} FROM {FORM_TEMPLATE} WHERE {where}")
    if len(rows) != 1:
        raise ValueError(f"{len(rows) or 'no'} Form Template{'s are' if len(rows) != 1 else ' is'} named {form['form_template']}: build the form first, or "
                         "put its Id in the plan")
    row, called = rows[0], sorted(set(wanted.values()))
    needed = still_needed(form, row)
    have = org.rest(f"SELECT Id, DeveloperName, {', '.join(KIND)} FROM EmailTemplate WHERE DeveloperName IN ({cc.quoted(called)})") if called else []
    for name in called:
        mine = [r for r in have if r["DeveloperName"] == name]
        if len(mine) != 1 or any(mine[0].get(k) != v for k, v in KIND.items()):
            raise ValueError(f"the email template {name} is " + ("not in the org yet: create it first" if not mine else "there more than once" if len(mine) > 1
                             else "not one the form can use (a Lightning template on Form Submission)") + ". Nothing is set")
    changes, lines = naming(form, row, wanted, cb)
    if not changes:
        return {"nothing_to_do": f"the Form Template {row['Name']} already names these email templates. " + " ".join(filter(None, [start, *needed]))}
    return {"change": "email settings",
            "yes_to": {"do": ["name", "set", "use"], "what": ["email template", "template", "email"], "names": called if len(changes) == 1 else [], "count": len(changes),
                       "where": ["on the form", f"on {row['Name']}"]},
            "requests": [name_it("form", row, changes, cb)], "ids": {"form": row["Id"]},
            "question": org.asked("\n".join([f"Name {'this email template' if len(changes) == 1 else 'these email templates'} on the form {row['Name']} in {org.words}?", *lines,
                              "Nothing else on the form is changed. " + start, *needed, UNCHECKED, UNSHOWN]),
                                              f"Shall I name {'it' if len(changes) == 1 else 'them'} on {row['Name']} in {org.words}?"), "beside": " ".join(filter(None, [start, *needed])) or None}


# ---------------------------------------------------------------- before the build, and after the create
def gather(args, cb, reader, plans: list[dict]) -> tuple[dict | None, dict]:
    """(org.json for emailbuild.py build, what was found): this org, the images the emails show and the Form Submission fields they merge,
    each read by name. None while a read is missing: all that can be read now is asked for together, the namespace with the rest."""
    brand, merged, images = eb.read_kit(args.brand), set(), set()
    for plan in plans:
        for email in (plan.get("emails") or {}).values():
            if isinstance(email, dict):
                merged |= {m for m in eb.lh.merges(json.dumps(email, ensure_ascii=False)) if not m.startswith(eb.lh.GLOBAL_PREFIXES) and m not in eb.ALWAYS_FIELDS}
    row = cb.organization(reader)
    check = cb.checked_org(row) if row else {"namespace": None, "org_id": None}
    if row or not brand:
        _, _, kit = eb.brand_from(eb.read_json(args.catalog, "catalog") or {}, brand, eb.kit_names(brand, args.plans[0], check["org_id"], args.config))
        for plan in plans:
            assets = {**kit, **(plan.get("assets") or {})}
            images |= {str(assets[r]).removeprefix("asset:") for r in ("logo", "banner") if assets.get(r) and not str(assets[r]).startswith("https://")}
    ways = {m: {m} | ({f"{check['namespace']}__{m}"} if check["namespace"] and m.count("__") == 1 else set()) for m in merged}
    rows = {r["QualifiedApiName"]: r for r in reader.ask(f"SELECT QualifiedApiName, DataType, Label FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{eb.SUBMISSION}' AND "
                                                       f"QualifiedApiName IN ({cc.quoted(sorted(set().union(*ways.values())))})", True)} if ways else {}
    found = set(rows)
    several = {m: rows[n] for m, spelled in ways.items() for n in sorted(spelled & found) if rows[n].get("DataType") in lf.MULTI}
    assets = reader.ask("SELECT DeveloperName, NamespacePrefix, IsVisibleByExternalUsers FROM ContentAsset WHERE DeveloperName IN "
                        f"({cc.quoted(sorted({i.rpartition('__')[2] for i in images}))})") if images else []
    # the field that shows an answer as a list, and the one that shows it one on each line: whichever the org has is named in the first reply
    names = {way: lf.list_names([row["QualifiedApiName"] for row in several.values()], way) for way in lf.WAYS}
    lists = {way: {m: names[way][row["QualifiedApiName"]] for m, row in several.items()} for way in lf.WAYS}
    called = sorted({n for of in lists.values() for x in of.values() for n in (x, f"{check['namespace']}__{x}" if check["namespace"] else x)})
    made = {r["QualifiedApiName"]: r for r in reader.ask(f"SELECT QualifiedApiName, DataType, Description FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = "
                                                         f"'{eb.SUBMISSION}' AND QualifiedApiName IN ({cc.quoted(called)})", True)} if several else {}
    values = [v for part in picklistvalues.batches(eb.SUBMISSION, sorted({r["QualifiedApiName"] for r in several.values()}))
              for v in reader.ask(picklistvalues.soql(eb.SUBMISSION, part))]
    if reader.needs:
        return None, {"several": several}

    def there(name: str) -> dict | None:
        return made.get(name) or made.get(f"{check['namespace']}__{name}")
    choices = [lf.entry(m, row, values, there(lists[lf.LIST][m]), lists[lf.LIST][m], {"name": lists[lf.LINES][m], "there": there(lists[lf.LINES][m])}) for m, row in sorted(several.items())]
    here = {**({"multi_selects": choices} if choices else {}), "org_id": check["org_id"], "submission_fields": sorted({"Name", *(m for m, spelled in ways.items() if spelled & found)}), "assets": assets}
    url = args.instance_url if str(args.instance_url).startswith("https://") else None
    here.update({"instance_url": url} if url else {})
    return here, {"several": several, "choices": choices, "stored": found | set(made), "found": sorted(m for m in ways if ways[m] & found),
                  "missing": sorted(m for m in ways if not ways[m] & found), "ask_them": ASK_URL if images and not args.instance_url else None}


ASK_URL = ("The emails show an image, and its address needs the org's My Domain URL: ask them for it (Setup, My Domain), and run this again with "
           "--instance-url. Without it the images are left out.")


def context(args) -> int:
    """gather, on its own: org.json, and what was found."""
    cb = cc.chatbuild(SKILL_DIR)
    reader = cb.RowsOrg(cc.saved(args))
    here, found = gather(args, cb, reader, [eb.read_json(p, "plan") for p in args.plans])
    if here is None:
        return cc.print_reads(reader)
    cc.write(args.out, here)
    print(json.dumps({"org_json": args.out, **({"several_choices": [m["label"] for m in found["choices"]]} if found["choices"] else {}), "merge_fields_found": found["found"],
                      "not_in_the_org": found["missing"], **({"ask_them": found["ask_them"]} if found["ask_them"] else {})}, indent=1, ensure_ascii=False))
    return 0


def shown(key: str, sent, got) -> str:
    """Where the two differ, in a few words of each."""
    a, b = str(sent), str(got)
    at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    cut = slice(max(0, at - 20), at + 40)
    return f"- {key}: I sent \"{a[cut]}\", and your org has \"{b[cut]}\"" if max(len(a), len(b)) > 70 else f"- {key}: I sent \"{a}\", and your org has \"{b}\""


def compare(cb, state: dict, rows: dict, out_file, again: str) -> dict:
    """What was read back against what was sent, and a way on: templates that differ are put right by one more question of their own.
    `again` is how the person's next step is said for a form whose fields differ."""
    sent_steps = [r["step"] for r in state["requests"] if r["kind"] != "read" and r.get("object") in ("EmailTemplate", FORM_TEMPLATE)]
    out = cb.check(state, rows)
    if still := state.get("still_differs"):  # a correction: what the read back before it found, and this one does not put right (issue 716)
        right = out["passed"]
        out.update(passed=False, still_differs=still)
        if right:
            return {**out, "next": f"Say that the email is right now, then each line of still_differs: it was found before this correction, which did not touch it. Never say that every value "
                                   f"reads back. For the form's fields run {again} again: it reads the form, and asks only for what differs. A field, or the access to it, the person looks at "
                                   "in Setup."}
    if out["passed"]:
        return {**out, "say_with_it": [*(state.get("then_say") or []), UNCHECKED, UNSHOWN], **({"hand_over": state["hand_over"]} if state.get("hand_over") else {})}
    if out["not_sent"] or out["not_read_back"]:
        return out
    differ = []  # (the request, its row, what differs), the templates and the form alone
    for step in sent_steps:
        request, row = cb.find(state, step), None
        try:
            row = next(iter(cb.answer_rows(rows.get(step))), None)
        except cb.BuildError:
            pass  # chatbuild says which one was not read back
        if not row:
            return out
        wrong = {k: v for k, v in cb.fill(request["body"], state["ids"]).items() if not cb.same_field(request.get("object"), k, v, row.get(k))}
        if wrong:
            differ.append((request, row, wrong))
    emails = [x for x in differ if x[0]["object"] == "EmailTemplate"]
    if not differ:
        out["next"] = "Say each difference. The email template itself is as it was sent; what differs is the field it shows, or the access to it: the person looks at it in Setup."
    elif not emails:
        out["next"] = f"Say each difference. Then run {again} again: it reads the form, and asks only for what differs."
    elif emails[0][0]["kind"] == "update" or not cb.route_on(ROUTE):
        out["next"] = ("Say each difference, and stop: nothing more is sent for it. The person looks at the template in Setup, Email Templates. It is not named on the form "
                       "until it is right.")
    elif not out_file:
        out["next"] = "Say each difference. Run this again with --out <fix.json> for the one request that puts it right, and its question."
    else:
        requests, ids, lines = [], {}, []
        for n, (request, row, wrong) in enumerate(emails, 1):
            step, title = request["step"], cb.title(request)
            template_id = ids[step] = state["ids"][step]
            soql = f"SELECT Id, {', '.join(wrong)} FROM EmailTemplate WHERE Id = '{template_id}'"
            requests.insert(n - 1, cb.read_again(f"again:{n}", cb.get(soql), [{"Id": row.get("Id", template_id), **{k: row.get(k) for k in wrong}}], "What I asked about: read again."))
            requests.append({"step": step, "kind": "update", "object": "EmailTemplate", "method": "PATCH", "path": f"{cb.API}/sobjects/EmailTemplate/{template_id}", "body": wrong,
                             "waits_for": [], "say": f"{title}: updated."})
            lines += [f"{title} was created in {state['org']}, and what your org holds differs from what I sent:", *(shown(k, v, row.get(k)) for k, v in wrong.items())]
        others = [shown(d["where"], d["sent"], d["in_the_org"]) for d in out["differences"] if not any(d["where"].startswith(cb.title(r) + ", ") for r, _, _ in emails)]
        lines += ["This differs too, and this change does not put it right:", *others] if others else []
        one = len(emails) == 1
        asked = cb.question("\n".join([*lines, f"Nothing else in {'it' if one else 'them'} changes, and no email is sent.", f"Shall I put {'it' if one else 'them'} right in {state['org']}?"]))
        made = cb.sealed({"change": "email fix", "org": state["org"], "namespace_check": state["namespace_check"], "requests": requests, "ids": ids, "done": [], "ask": asked["text"],
                          "question": asked, "yes_to": {"do": ["put", "correct", "fix"], "what": ["email template", "template", *([] if one else ["email templates", "templates"])], "count": len(emails)},
                          **{k: state[k] for k in ("then_say", "hand_over") if k in state}, **({"still_differs": others} if others else {})})
        cc.write(out_file, made)
        out.update(ask=made["ask"], question=made["question"]["id"], next=cc.NEXT + ". After it, chatemail.py check on this new file")
    return out


def check(args) -> int:
    """The read back of one change made in parts (template, settings)."""
    cb = cc.chatbuild(SKILL_DIR)
    out = compare(cb, cb.load(pathlib.Path(args.file)), cc.saved(args), args.out, "chatemail.py settings")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if out["passed"] else 1


# ---------------------------------------------------------------- all of it: one build, one question
BREAKS = "Each choice is on a line of its own."
PREVIEW = ("What you see is a preview with made-up answers, drawn from the very email I would create. An email has no review canvas of its own: tell me what to change in it, "
           "or answer the question.")


def before_the_question(args, cb) -> tuple[dict | None, dict]:
    """The reads, then the build: (build.json's content, what was found). Every read that can be made at once is asked for at once."""
    plans = [eb.read_json(p, "plan") for p in args.plans]
    reader = cb.RowsOrg(cc.saved(args))
    names = sorted({str(e.get("name")) for plan in plans for u, e in (plan.get("emails") or {}).items() if u in eb.USES and isinstance(e, dict) and e.get("name")})
    forms = [{"id": (plan.get("template") or {}).get("Id") or (plan.get("build") or {}).get("template_id"), "form_template": (plan.get("template") or {}).get("Name") or plan.get("slug")}
             for plan in plans]
    here, found = gather(args, cb, reader, plans)
    if names:
        reader.ask(taken_soql(names))
    if all(f["form_template"] or f["id"] for f in forms):
        reader.ask(forms_soql(forms))
    if found["several"] and not args.no_list_field and all(cb.route_on(x) for x in (lf.ROUTE, lf.ACCESS, lf.ASSIGN)):
        import orgsets
        reader.ask(orgsets.taken_soql(lf.set_pairs(forms[0]["form_template"] or "Form")))
    if reader.needs:
        cc.print_reads(reader)
        return None, found
    if found["ask_them"]:
        print(json.dumps({"ask_them": found["ask_them"], "next": "ask it, and end the turn. They cannot give it: run this again with --instance-url none"}, indent=1))
        return None, found
    folder = pathlib.Path(args.build_dir or pathlib.Path(args.plans[0]).resolve().parent / "emails")
    cc.write(folder / "org.json", here)
    flags = [x for k in ("catalog", "brand", "config", "source_dir") if getattr(args, k) for x in ("--" + k.replace("_", "-"), str(getattr(args, k)))]
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = eb.main(["build", *map(str, args.plans), "--org", str(folder / "org.json"), "--out", str(folder), *flags, *(["--no-list-field"] if args.no_list_field else [])])
    if code:
        sys.exit("chatemail: the emails were not built, so nothing is asked:\n" + said.getvalue().strip())
    return {**eb.read_build(str(folder / "build.json")), "preview": str(folder / "preview.html")}, found


def taken_soql(names: list[str]) -> str:
    return f"SELECT Id, {', '.join(RECORD)} FROM EmailTemplate WHERE DeveloperName IN ({cc.quoted(sorted(names))})"


def forms_soql(forms: list[dict]) -> str:
    """The Form Templates these emails are for: the fields that name an email, what turns each on, and whether a submission is converted."""
    ids, names = sorted({str(f["id"]) for f in forms if f.get("id")}), sorted({str(f["form_template"]) for f in forms if not f.get("id")})
    where = " OR ".join([*([f"Id IN ({cc.quoted(ids)})"] if ids else []), *([f"Name IN ({cc.quoted(names)})"] if names else [])])
    fields = sorted({N + f for pair in NAMES.items() for f in pair if f} | {CONVERSION})
    return f"SELECT Id, Name, {', '.join(fields)} FROM {FORM_TEMPLATE} WHERE {where}"


def subject(t: dict) -> str:
    """A subject as a person reads it: each merged answer by its label."""
    return MERGE.sub(lambda m: f"[{eb.lh.label_for(m[1])}]", t["record"]["Subject"])


def everything(args, summary: dict, found: dict, read, org, cb) -> dict:
    """Every change these emails need, in one question that names each one, and the requests of all of it."""
    for_this_org(summary, org)
    templates, forms, flows = summary.get("templates") or [], summary.get("form_templates") or [], summary.get("flows") or []
    if not templates:
        raise ValueError("the plan has no emails (emails.confirmation and the others): write them first")
    taken, held = org.rest(taken_soql([t["name"] for t in templates])), org.rest(forms_soql([{"id": f.get("id"), "form_template": f["form_template"]} for f in forms]))
    lists = list({f["name"]: f for t in templates for f in t.get("list_fields") or []}.values())
    new = [f for f in lists if not f["exists"]]
    before, field_lines = lf.chat(new, forms[0]["form_template"], read, org, cb) if new else ([], [])
    field_lines = [x.removeprefix("One yes covers all of it. ") for x in field_lines]  # said once, at the top
    creates, lines, ready = [], [], []
    away = [f for f in flows if f.get("form_id") and not any(str(x["Id"])[:15] == f["form_id"][:15] for x in held)]  # the plan's form is another org's
    for t in templates:
        record = own_names(read, to_send(t, org), org.namespace, spelled_here(lists, org), found["stored"])
        record["HtmlValue"] = as_stored(record["HtmlValue"])
        title = f"{t['label']} ({t['name']})"
        if is_there(t, record, [x for x in taken if x["DeveloperName"] == t["name"]], cb):
            ready.append(f"The email template {title} is in the org already, exactly as it was built here.")
            continue
        step = "email" + (f":{len(creates) + 1}" if creates else "")
        creates.append({**cc.create(cb, step, "EmailTemplate", record, f"The email template {t['label']}: created.", taken_soql([t["name"]])), "wave": "emails"})
        lines.append(f"- New email template: {title}, in Public Email Templates, for the form {', '.join(t['forms'])}. Subject: {subject(t)}")
        if "staff" in t["uses"]:
            lines.append("  No form names this one: its notification flow sends it. That flow is not made from chat" +
                         (": you get its file and its commands after this." if any(f["template"] == t["name"] for f in flows if f not in away) else "."))
    updates, form_lines, needed, start = [], [], [], []
    rows_of = {}
    for form in forms:
        rows = [x for x in held if (str(x["Id"])[:15] == str(form["id"])[:15] if form.get("id") else x["Name"] == form["form_template"])]
        if len(rows) > 1:
            raise ValueError(f"{len(rows)} Form Templates are named {form['form_template']}: put the Id of the one you mean in the plan (template.Id)")
        wanted = named_by(summary, form, cb)
        if not rows:
            form_lines += [f"The form {form['form_template']} is not in your org yet, so nothing uses these emails until it is built and names them."] if wanted else []
            continue
        row = rows_of[form["form_template"]] = rows[0]
        if not wanted:
            continue
        changes, said = naming(form, row, wanted, cb)
        start.append(to_start(form.get("settings") or {}, cb.SENDING))
        needed += still_needed(form, row)
        if changes:
            updates.append(name_it("form" + (f":{len(updates) + 1}" if updates else ""), row, changes, cb))
            form_lines += [f"On the form {row['Name']}, and nothing else on it:", *said]
        else:
            form_lines += [f"The form {row['Name']} names {'this template' if len(wanted) == 1 else 'these templates'} already, so nothing on it is changed.", *said]
    needed += [f"The staff alert's flow for {f['form']} is not made yet: it finds the form by its record, which differs in each org, and this org has no form with the plan's Id, "
               f"{f['form_id']}. Once the form is here (its Id in the plan, template.Id), I make the flow for this org." for f in away]
    after = list(dict.fromkeys(filter(None, [*start, *needed])))
    hand = [hand_over(f, pathlib.Path(args.out).with_name("staff-flow" + (f"-{n}" if n > 1 else "") + ".zip"), "my-org", f.get("form_id") or (rows_of.get(f["form"]) or {}).get("Id"), True)
            for n, f in enumerate([f for f in flows if f not in away], 1)]
    if not creates and not updates:  # the flow is not seen from here: whoever still needs it gets it (issue 716)
        return {"nothing_to_do": " ".join([*ready, *form_lines, *after]),
                **({"hand_over": hand, "next": "say nothing_to_do, then each hand_over, for a staff alert that is not in the org yet: attach its file and give its commands and its say "
                                               "lines as printed. Write no command of your own"} if hand else {})}
    there_now = list(filter(None, map(lf.already, lists)))
    after += [BREAKS] if any(f.get("way") == lf.LINES for f in lists) else []
    pictures = list(dict.fromkeys(filter(None, (eb.website_line(t.get("pictures") or {}) for t in templates))))
    many = len(creates) + len(updates) + len(new) > 1
    what = ["email", "emails", "template", "templates", "email template", "email templates", *(["field", "template and the field", "template and field", "email and the field"] if new else [])]
    return {"change": "emails", "requests": [*before, *creates, *updates], "ids": {u["step"]: u["path"].rsplit("/", 1)[1] for u in updates},
            "yes_to": {"do": ["create", "make", "add", *(["name", "set", "use"] if updates else [])], "what": what, "names": [x for t in templates for x in (t["label"], t["name"])],
                       "count": max(1, len(creates)), "many": many, "said": ["in Public Email Templates"], "where": ["on the form", *(f"on {r['Name']}" for r in rows_of.values())]},
            "question": org.asked("\n".join([f"In {org.words}, may I make these changes? One yes covers what is named here and nothing else.", *lines, *ready, *field_lines, *there_now, *pictures, *form_lines,
                                              *after, f"No email is sent.\n{UNCHECKED}\n{UNSHOWN}"]),
                                  f"Shall I {'create all of it' if creates and many else 'create it' if creates else 'name them on the form'} in {org.words}?",
                                  cb.namespace_line(org.check, creates[0]["body"]["DeveloperName"], "An email template") if creates else ""),
            "keep": {"then_say": after, **({"hand_over": hand} if hand else {})},
            "also": {"say_first": [cc.siblings.version_line(), *there_now], "emails": [{"template": t["name"], "for": t["uses"], "subject": subject(t)} for t in templates],
                     "preview": summary["preview"], "say_with_the_preview": PREVIEW, **({"warnings": summary["warnings"]} if summary.get("warnings") else {})},
            "next": ("one reply: each line of say_first, the preview shown (preview.html) with each subject, say_with_the_preview, each warning, then this question word for word, last. "
                     f"End the turn. On their answer: python3 scripts/chatemail.py go {shlex.quote(str(args.out))} --question <the id above> --words \"<their whole message>\"")}


def all_of_it(args) -> int:
    cb = cc.chatbuild(SKILL_DIR)
    if not cb.route_on(ROUTE):
        sys.exit(f"chatemail: Not from chat yet: {NOT_YET}. Nothing was written.")
    summary, found = before_the_question(args, cb)
    if summary is None:
        return 0
    return cc.run("chatemail", SKILL_DIR, lambda cb: True, NOT_YET, args, lambda read, org, cb: everything(args, summary, found, read, org, cb))


# ---------------------------------------------------------------- the yes, and what it starts: a group at a time
TOGETHER = ("send all of these in one message, as parallel tool calls, each exactly as printed (Headless 360: dispatch_readonly for a read, with queryParams = params; dispatch for a "
            "change, with skillId as printed or, where `discover` is printed, the sor_id of the skill those words find whose describe names this very url, found once for each kind). "
            "Save every whole answer in one JSON file, each under its step, then: python3 scripts/chatemail.py go {file} --answers <that file>. Say the say line and nothing else")


def pending(cb, state: dict) -> list[dict]:
    return [r for r in state["requests"] if r["step"] not in state["done"]]


def standing(cb, step: str, answer) -> int:
    """0 made, 1 refused, 2 not known: the order the answers of changes sent together are recorded in, so a stop says all that was made."""
    if answer is None:
        return 2
    if cb.says_made(answer) and not cb.is_refusal(answer):
        return 0
    return 1 if cb.is_refusal(answer) else 2


def record(cb, state: dict, answers: dict) -> dict | None:
    """Every answer that came back, each by chatbuild's own rules. What it says when the work stops there, or None to go on."""
    handed, held = state.pop("handed", None) or [], {**(state.pop("held", None) or {}), **answers}
    strange = sorted(set(answers) - set(handed))
    if strange:
        state["handed"] = handed
        cb.sealed(state)
        raise cb.BuildError(f"{', '.join(strange)} was not given out, so it has no answer to record. Given out: {', '.join(handed) or 'nothing'}.")
    writes = {r["step"]: r for r in state["requests"] if r["kind"] != "read" and not r.get("batch")}
    mine = sorted([s for s in handed if s in writes], key=lambda s: standing(cb, s, held.get(s)))
    if len(mine) > 1:  # sent side by side, so none waits for another: recorded in the order that leaves nothing unsaid
        at = sorted(state["requests"].index(writes[s]) for s in mine)
        for place, step in zip(at, mine):
            state["requests"][place] = writes[step]
    todo = [*(s for s in handed if s not in writes), *mine]
    cb.sealed(state)
    while todo:
        step = todo[0]
        if step in writes:
            if (cb.upcoming(state) or {}).get("step") != step:
                break  # another one is settled first; this one keeps its answer
            state["out"] = step
            cb.sealed(state)
            if held.get(step) is None:
                break  # sent, with no answer: the next step reads the org before it is sent again
        elif step not in held:
            break  # a read nobody answered is given again
        todo.pop(0)
        said = cb.sent(state, step, rows=held.pop(step))
        if said.get("nothing_was_written"):
            state["first"] = said["next"].split("then chatbuild.py next")[0].strip(" ,")
        if state.get("unclear") and step in writes:
            break
        if not state.get("yes") or state.get("refused") or state.get("stuck"):
            left = [s for s in todo if s in writes and standing(cb, s, held.get(s)) == 2]  # a refused one was not made: the new yes sends it again
            state.update({"handed": left, "held": {s: held[s] for s in left if s in held}} if left else {})
            cb.sealed(state)
            return {**said, **({"not_known_yet": [cb.title(writes[s]) for s in left]} if left else {})}
    left = [s for s in todo if s in writes and s != state.get("out") and s != (state.get("unclear") or {}).get("step")]
    state.update({"handed": left, "held": {s: held[s] for s in left if s in held}} if left else {})
    cb.sealed(state)
    return None


def as_sent_now(cb, state: dict, r: dict) -> dict:
    """One request as it is sent, with the words that find its skill where none is printed."""
    out = cb.fill({k: r[k] for k in ("step", "kind", "method", "path", "params", "soql", "tooling", "body", "skillId") if k in r}, state["ids"])
    return out if r["kind"] == "read" or "skillId" in r else {**out, "discover": cb.DISCOVER[cb.skill_kind(r)]}


def group(cb, state: dict, file: str) -> dict:
    """What goes out now: chatbuild's next request, with those behind it that wait for nothing this one gives."""
    waiting = list(state.get("handed") or [])
    first = cb.upcoming(state)
    org_read = bool(state.get("yes")) and not cb.stale(state) and not state.get("unclear") and first is not None and first["kind"] == "read" and not cb.org_is_read(state)
    got = cb.give(state, file)
    if got.get("tell_them"):
        return got
    say = [got.get("say")]
    if got.get("all_sent"):
        send, say = [{"kind": "read", **r} for r in got["reads"]], ["Everything was sent. I am reading it all back."]
        state["comparing"] = True
    elif "requests" in got or "reads" in got:
        send = got.get("requests") or got["reads"]
    elif first is None or got["step"] != first["step"]:  # a read of chatbuild's own: which org this is, or whether something went through
        send = [{k: v for k, v in got.items() if k not in ("say", "next", "by")}]
    else:
        send = [as_sent_now(cb, state, first)]
        behind = pending(cb, state)[1:]
        for r in behind:
            alike = r["kind"] == "read" == first["kind"] or r["kind"] == first["kind"] == "create" and r.get("wave") and r.get("wave") == first.get("wave")
            if not alike or r["step"] in waiting or any(w not in state["ids"] for w in cb.waits(r)):
                break
            if r["kind"] != "read":
                state.setdefault("given", {})[r["step"]] = cb.now().astimezone().isoformat(timespec="seconds")
            send.append(as_sent_now(cb, state, r))
            say.append(r["say"])
        if org_read:
            send.insert(0, {"step": "org", "kind": "read", "method": "GET", **cb.apart(cb.get(cb.ORGANIZATION)), "soql": cb.ORGANIZATION})
        say = ["I am reading your org once more, to see that it is as it was when I asked."] if first["kind"] == "read" and org_read else say
    state["handed"] = [*(r["step"] for r in send), *waiting]
    skill = state.pop("first", None)
    say = [re.sub(r": (created|added|filled in|updated)\.$", "", x) for x in say if x] if send and send[0]["kind"] != "read" else [x for x in say if x]
    return {**({"first": skill} if skill else {}), "send": send, "say": "; ".join(dict.fromkeys(say)), "next": TOGETHER.format(file=file)}


def go(args) -> int:
    """The yes, then every group of requests, then the comparison: each run records what came back and prints what is next."""
    cb = cc.chatbuild(SKILL_DIR)
    path = pathlib.Path(args.file)
    file, answers, code = shlex.quote(str(path)), json.loads(pathlib.Path(args.answers).read_text(encoding="utf-8")) if args.answers else {}, 0
    if not isinstance(answers, dict):
        raise ValueError("--answers takes one JSON object: each whole answer under its step")
    state = cb.load(path)
    try:
        if args.words is not None:
            cb.say_yes(state, args.words, args.question, str(path))
        elif not answers and not state.get("yes"):
            raise cb.BuildError("No yes is recorded for this file's question. Ask it, as written, and end the turn.")
        if state.pop("comparing", None):
            state["handed"] = []
            out = compare(cb, cb.sealed(state), answers, path.with_name(path.stem + "-fix.json"), "chatemail.py all")
            if out.get("question"):
                fix = path.with_name(path.stem + "-fix.json")
                out["next"] = f"ask it, as written, and end the turn. On their answer: python3 scripts/chatemail.py go {shlex.quote(str(fix))} --question <the id above> --words \"<their whole message>\""
            elif out["passed"]:
                out["next"] = "say that every value reads back as it was sent, then each line of say_with_it" + (", then each hand_over: attach its file and give its commands and its say lines as printed. "
                                                                                                                "Write no command of your own" if out.get("hand_over") else "")
            code = 0 if out["passed"] else 1
        else:
            out = record(cb, state, answers) or group(cb, state, file)
            if "send" not in out:
                again = state["question"]["id"] if state.get("question") and not state["question"].get("answered") and not state.get("stuck") else None
                out = {**{k: v for k, v in out.items() if k in ("tell_them", "exists", "missing", "failed", "not_known_yet")}, **({"question": again} if again else {}),
                       "next": "say tell_them, word for word" + (", what is not known yet with it" if out.get("not_known_yet") else "") + ", and end the turn. Send nothing else and try no other way"
                               + (f". On their answer: python3 scripts/chatemail.py go {file} --question {again} --words \"<their whole message>\"" if again else "")}
                code = 1
    except cb.BuildError as error:
        sys.exit("chatemail: " + str(error).replace("<this file>", file).replace("chatbuild.py yes", "chatemail.py go"))
    finally:
        path.write_text(json.dumps(cb.sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return code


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
    for name in ("context", "all"):
        p = sub.add_parser(name)
        p.add_argument("plans", nargs="+", help="plan.json, or an emails.json with the same keys")
        p.add_argument("--catalog", help="org-catalog's catalog.json, for the brand kit's images")
        p.add_argument("--brand", help="the brand kit's brand-kit.json, as read from its design system, for its images")
        p.add_argument("--config", help="flow-tool-kit.json, for this org's names for them (default: found above the plan)")
        p.add_argument("--instance-url", help="the org's My Domain URL, when the emails show an image; none when they cannot give it")
        cc.arguments(p)
        if name == "all":
            p.add_argument("--no-list-field", action="store_true", help="they want no new field: the email shows several choices as Salesforce keeps them")
            p.add_argument("--source-dir", help="where the metadata goes (default: force-app/main/default)")
            p.add_argument("--build-dir", help="where build.json, org.json and preview.html go (default: an emails folder beside the first plan)")
    p = sub.add_parser("go")
    p.add_argument("file", help="the file `all` wrote")
    p.add_argument("--question", help="the id of the question they answered")
    p.add_argument("--words", help="their whole message, as they typed it")
    p.add_argument("--answers", help="what came back for everything given out, each whole answer under its step, in one JSON file")
    p = sub.add_parser("staff")
    p.add_argument("build", help="emailbuild.py's build.json")
    p.add_argument("--form", help="the Form Template's Name, when the build covers several")
    p.add_argument("--form-id", help="the Form Template's Id in the org the flow goes to, when that is not the org of this build")
    p.add_argument("--alias", default="my-org", help="the name the commands give the org")
    p.add_argument("--out", required=True, help="the ZIP to write")
    p = sub.add_parser("check")
    p.add_argument("file", help="the requests file that was sent")
    p.add_argument("--rows", help="what chatbuild.py reads gave, each whole answer under its step")
    p.add_argument("--out", help="where the one request that puts a difference right is written")
    args = parser.parse_args(argv)
    single = {"context": context, "check": check, "staff": staff, "all": all_of_it, "go": go}
    if args.change in single:
        try:
            return single[args.change](args)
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
