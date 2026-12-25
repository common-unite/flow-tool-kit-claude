#!/usr/bin/env python3
"""Emails from claude.ai chat: written, built, asked about once and put in the org, in three commands: start, all, go.

    python3 chatemail.py start --form "<form>" --emails confirmation,staff [--choices "<question>"] [--show "<question>"] [--staff-to <address>] [--brand brand-kit.json]
                         [--add "<one more line>"] [--subject|--heading|--body "<their words>"] [--design plan.json] [--connector "<name>"] --out email.json
    python3 chatemail.py start                                                                                         # the page alone, and _canvas/
    python3 chatemail.py all --out email.json [--rows answers.json] [--contact "<who>"] [--fill "[<blank>]=<words>"] [...]                 # goes on with that command: only what is new
    python3 chatemail.py all <plan.json> [more plans] [--rows reads.json] [--connector "<name>"] --out email.json      # emails already in a plan
    python3 chatemail.py go  <email.json> --question <id> --words "<their whole message>"
    python3 chatemail.py go  <email.json> --answers <what came back, by step>

start      the first command of a chat: the options `all` takes, from the request's words. It prints the reads and the page from there on.
all        everything at once: the reads, the build and its preview, and one question that names every change (each template, the list field
           and its access and who gets it, the templates named on the form). One yes covers what it names and nothing else. With --emails it
           writes the plan itself (emailplan.py): the look from the brand kit's own file, the questions and words from the form's saved
           design, or from the form as the org has it. It says every email the form names that the org does not have. The form is its record:
           of several with one name the newest, said in the question with the others, or the one --form-id gives. An email of this form's
           own that the org has is changed in place, and the question says what changes in it (emaildiff.py); a name that is another's gets
           a number, in the same run. What the first command was given is kept beside --out (email-command.json), so the next has
           only what is new, and every stop prints it. The answers it was given are kept beside --out and used again: nothing is read twice.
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
import html
import io
import json
import os
import pathlib
import re
import shlex
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(SKILL_DIR)), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path[:0] = [_SHARED_LIB, HERE]  # its own folder too: python3 -I does not look there
import chatchange as cc  # noqa: E402
import heldanswers  # noqa: E402  (beside this file) what was read of the org, and how old it is
from heldanswers import KEEPS_FOR, QUERIES, answered, digest_of, first_in, fresh_goes_on, in_row, kept_files, mark_of, org_in  # noqa: E402,F401
import emailedit  # noqa: E402  (beside this file) a change to an email the org has, in the email as it is
from emailblanks import no_blank  # noqa: E402  (beside this file)
import emailgate  # noqa: E402
import orgread  # noqa: E402  (beside this file) whether a saved answer of the org is a whole one
import ownfile  # noqa: E402  (beside this file) what these scripts wrote, and nothing else, is written over
import staffflow as sf  # noqa: E402  (beside this file) which flow of the org is a form's staff notice
import savedanswers  # noqa: E402  the one reader of the answers a chat saved
import picklistvalues  # noqa: E402  the active choices of a field, one query shape
import emailbuild as eb  # noqa: E402
import emaildiff  # noqa: E402  what new words change in an email the org has
import emailplan as ep  # noqa: E402
import formquestions as fq  # noqa: E402  the one list of what a form asks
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


JUST_READ = 30 * 60  # seconds the reads a question rests on stay good after the yes. Older ones are made again before the first change (issue 732), newer ones are not (issue 762)


class Taken(Exception):
    """An email's name is another one's in the org: `all` gives this one the next free name and goes on, in the same run (issue 732)."""

    def __init__(self, names: dict):
        super().__init__(", ".join(names))
        self.names = names  # {the name in the build: whether its developer name is taken, or only what it is called}


def is_there(found: dict, record: dict, taken: list[dict], cb) -> bool:
    """Whether the org has this very template already. Another one by its developer name is a stop, but in `all`, which looks before it asks this."""
    if len(taken) == 1 and all(cb.same_field("EmailTemplate", k, v, taken[0].get(k)) for k, v in record.items()):
        return True
    if taken:
        raise ValueError(f"the org already has an email template named {found['name']} ({taken[0].get('Name')}), and a second one by that name could be sent in "
                         "its place, so none is made. Give the new one another name in the plan (with --emails: \"name\" beside its words, in --words), or change that one in Setup, Email Templates")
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
    waits = "staff" in found["uses"] and not any(f["template"] == found["name"] for f in summary.get("flows") or [])  # nobody is named to get it
    used = f"No form names this one: its notification flow sends it. {NOBODY}" if waits else used
    after = "its flow waits for who gets it" if waits else "name it on the form next (settings)" if ask_naming else "the form names it already" if forms else "its flow is next (staff)"
    emailgate.every([{"step": "email", "object": "EmailTemplate", "kind": "create", "body": record}], {"email": (None, record, {"drawn": True})})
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


def holds_flow(name: str):
    """Whether a ZIP is this very flow's hand over: another form's, handed over before, is kept."""
    def fits(at: pathlib.Path) -> bool:
        with zipfile.ZipFile(at) as z:
            return any(x.startswith("staff-flow/") and x.endswith(f"/{name}.flow-meta.xml") for x in z.namelist())
    return fits


def hand_over(flow: dict, out: pathlib.Path, alias: str, form_id: str, made: bool = False, unchecked: bool = False) -> dict:
    """A staff notification's flow alone, in a ZIP, with the commands that put that one file in the org, never the project's flows folder.
    `made`: it is given with the result, when its email template is there. `unchecked`: nobody read that org's flows, so the check comes first."""
    folder, path = "staff-flow", "force-app/main/default/flows"
    two = eb.another_on(flow)
    first = [f"CHECK FIRST: whether the org this goes to has a staff notice for this form already was not checked. If it has one, this file adds a second and every notice goes out twice.",
             f"Before you deploy, read which flows it has: sf data query --target-org {alias} --query \"{sf.FLOWS_SOQL}\"",
             f"Then the definition of each that starts on Form Submission: sf data query --use-tooling-api --json --target-org {alias} --query \"{sf.definition_soql('<its ActiveVersionId>')}\"",
             f"Deploy only when none of them has the record {form_id} in its start conditions and emails staff. If one has, turn it off first, or keep it and do not deploy this."] if unchecked else []
    first += [f"BEFORE YOU DEPLOY: {line}" for line in two]
    ownfile.zipped(out, {**({f"{folder}/CHECK_FIRST.txt": "\n".join(first) + "\n"} if first else {}),
                         f"{folder}/sfdx-project.json": json.dumps({"packageDirectories": [{"path": "force-app", "default": True}], "sourceApiVersion": "62.0"}, indent=1) + "\n",
                         f"{folder}/{path}/{flow['name']}.flow-meta.xml": eb.staff_flow_xml(flow["form"], flow["template"], flow["to"], form_id, flow.get("mark") or "")})
    return {"file": str(out), **({"unchecked": True} if unchecked else {}),
            "commands": [f"unzip {out.name}", f"cd {folder}", f"sf org login web --alias {alias}",
                         f"sf project deploy start --source-dir {path}/{flow['name']}.flow-meta.xml --target-org {alias}"],
            "say": [*first, *([] if made or unchecked else [sf.sends_now(flow, out.name)]),
                    f"The staff email's template is made in chat. Its flow, {flow['name']}, is not: the connector has answered new flows with a server error, so it comes as this file.",
                    f"It needs the email template {flow['template']}, which is in your org now: the flow finds it by that name." if made else
                    f"Create the template {flow['template']} first: the flow finds it by that name, and without it staff get nothing and the submission's Conversion Log says why.",
                    f"The flow is on as soon as it is deployed: from then on every {flow['form']} submission emails {', '.join(flow['to'])}.",
                    f"{eb.by_record(flow['form'])} Renaming the email template stops it.",
                    "The last command sends that one file and nothing else of a project.",
                    "For a sandbox, add --instance-url https://test.salesforce.com to the login command."],
            "next": ("say the check first, word for word: the file is not safe to deploy before it. Then give them " if first else "give them ") + "the file and the commands as they are, with each line of say"}


def staff(args) -> int:
    """The one part of a staff notification chat cannot make: its flow, by itself, ready to deploy."""
    summary = eb.read_build(args.build)
    flows = [f for f in summary.get("flows") or [] if not args.form or f["form"] == args.form]
    if not flows and any("staff" in t["uses"] for t in summary.get("templates") or []):
        raise ValueError(NOBODY + " Build it again with the address: --staff-to <address>, or emails.staff.to in the plan")
    if len(flows) != 1:
        raise ValueError("this build has no staff notification" + (f" for {args.form}" if args.form else "") if not flows else
                         f"this build has several staff notifications: pass --form with one of {', '.join(f['form'] for f in flows)}")
    if args.form_id and not eb.AN_ID.match(args.form_id):
        raise ValueError(f"--form-id {args.form_id} is not a record Id: it is the Id of the Form Template in the org the flow goes to")
    flow = flows[0]
    if args.form_id and args.form_id[:15] != str(flow.get("form_id") or "")[:15]:  # another org's record: a flow of its own there, and nobody read that org
        flow = {k: v for k, v in flow.items() if k not in ("older", "unsure", "owed")}  # said of this org, not of that one
        flow.update(name=sf.own_name(flow["form"], args.form_id), form_id=args.form_id, state="new", checked=False)
    elif flow.get("checked") or not flow.get("form_id"):
        if why := eb.not_yet(flow):
            raise ValueError(why)
    print(json.dumps(hand_over(flow, pathlib.Path(args.out), args.alias, flow["form_id"], unchecked=not flow.get("checked")), indent=1, ensure_ascii=False))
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
    if any(not NAMES[k.removeprefix(N)] for k in changes):
        lines.append("The resume link and the start invitation have no switch: naming their template is what makes it the one real people get.")
    return changes, lines


def kept_off(row: dict, wanted: dict, cb) -> dict:
    """The names among these that would switch an email on by themselves (the resume link and the start invitation have no switch) and are not on
    the form yet: the email is made in the one question, and the form starts using it only when they say so (issue 724)."""
    return {k: v for k, v in wanted.items() if not NAMES[k.removeprefix(N)] and not cb.same(v, row.get(k))}


def off_line(field: str, name: str, row: dict) -> str:
    use = CALLED[field.removeprefix(N)]
    now = f"{row['Name']} goes on using {row[field]}" if row.get(field) else \
        "people who ask for a link go on getting Flow Tool Kit's built-in email" if use == "resume" else "no invitation goes out"
    return (f"The {ON_FORM[use]} ({name}) is not switched on: {now}. It has no switch of its own, so naming it on the form is what turns it on: tell me when the form "
            "should start using it.")


def switches(row: dict, uses, cb) -> str:
    """How sending stands on the form, read again right before the first change: said with the result, so nobody reads the form for it."""
    said = [f"{cb.SENDING[on]} is {'on' if row.get(N + on) is True else 'off'}" for name, on in NAMES.items() if on and CALLED[name] in uses and N + on in row]
    return f"The switches that send emails were not changed on {row['Name']}: {' and '.join(said)}." if said else ""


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
FIELDS = "SELECT QualifiedApiName, DataType, Label, Description FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' AND QualifiedApiName IN ({names})"


def list_ways(fields, namespace: str | None) -> dict:
    """{way: {an answer: the field that shows its choices that way}}, and every name those fields may have in this org: an answer the plan spells
    without its prefix is one field, so both its plain name and the marked one are looked for."""
    names = {way: lf.list_names(fields, way) for way in lf.WAYS}
    every = {lf.list_name(f, marked, way) for f in fields for marked in (False, True) for way in lf.WAYS}
    return {"names": names, "all": {n for x in every for n in (x, f"{namespace}__{x}" if namespace else x)}}


def several_of(plans: list[dict]) -> set:
    """The answers a plan says take several choices: their list fields, choices and order are read with everything else, not a trip later."""
    return {n for plan in plans for q in ep.of_design(plan) if q["several"] for n in ep.spellings(q)}


def choices_read(reader, fields, plans: list[dict]) -> tuple[list, dict]:
    """(the active choices of these answers, {the answer: the order the field itself has}) where no plan has the form's order."""
    values = [v for part in picklistvalues.batches(eb.SUBMISSION, sorted(fields)) for v in reader.ask(picklistvalues.soql(eb.SUBMISSION, part))]
    return values, {f: lf.set_values(next(iter(reader.ask(lf.order_soql(f), True)), None)) for f in sorted(fields) if not any(lf.form_order(p, f) for p in plans)}


def formulas_read(reader, rows: dict, api: str, ways) -> None:
    """The formula of each list field the org has for this answer, put on its row: the order an email really shows the choices in."""
    for name, row in rows.items():
        if any(lf.is_list_of(api, row, way) for way in ways):
            row["formula"] = ((next(iter(reader.ask(lf.order_soql(name), True)), None) or {}).get("Metadata") or {}).get("formula")


def pictures_of(args, brand: dict, plans: list[dict], org_id, beside) -> set:
    """The images these emails show, by asset name: the plan's own, else the brand kit's as this org has them."""
    _, _, kit = eb.brand_from(eb.read_json(args.catalog, "catalog") or {}, brand, eb.kit_names(brand, str(beside), org_id, args.config))
    return {str(a[r]).removeprefix("asset:") for a in ({**kit, **(p.get("assets") or {})} for p in plans) for r in ("logo", "banner") if a.get(r) and not str(a[r]).startswith("https://")}


def pictures_soql(images) -> str:
    return ("SELECT DeveloperName, NamespacePrefix, IsVisibleByExternalUsers FROM ContentAsset WHERE DeveloperName IN "
            f"({cc.quoted(sorted({i.rpartition('__')[2] for i in images}))})")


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
        images = pictures_of(args, brand, plans, check["org_id"], args.plans[0])
    ways = {m: {m} | ({f"{check['namespace']}__{m}"} if check["namespace"] and m.count("__") == 1 else set()) for m in merged}
    spelled = set().union(*ways.values()) if ways else set()
    known = spelled & several_of(plans)  # their list fields come with the same read
    asked = spelled | (list_ways(known, check["namespace"])["all"] if known else set())
    seen = getattr(args, "seen", None) or {}  # read already, for these very emails (short answers)
    rows = seen.get("fields") or ({r["QualifiedApiName"]: r for r in reader.ask(FIELDS.format(obj=eb.SUBMISSION, names=cc.quoted(sorted(asked))), True)} if ways else {})
    found = set(rows) & spelled
    several = {m: rows[n] for m, spelled in ways.items() for n in sorted(spelled & found) if rows[n].get("DataType") in lf.MULTI}
    assets = reader.ask(pictures_soql(images)) if images else []
    # the field that shows an answer as a list, and the one that shows it one on each line: whichever the org has is named in the first reply
    ends = list_ways([row["QualifiedApiName"] for row in several.values()], check["namespace"])
    lists = {way: {m: ends["names"][way][row["QualifiedApiName"]] for m, row in several.items()} for way in lf.WAYS}
    late = sorted(ends["all"] - asked - set(rows)) if several and not seen else []
    made = {n: r for n, r in rows.items() if n in ends["all"]}
    made.update({r["QualifiedApiName"]: r for r in reader.ask(FIELDS.format(obj=eb.SUBMISSION, names=cc.quoted(late)), True)} if late else {})
    values, orders = (seen["values"], seen["orders"]) if seen else choices_read(reader, known | {r["QualifiedApiName"] for r in several.values()}, plans)
    if not seen and not getattr(args, "no_list_field", False):
        used = {e.get("choices_as") or (p.get("emails") or {}).get("choices_as") or lf.LIST for p in plans for e in (p.get("emails") or {}).values() if isinstance(e, dict)} & set(lf.WAYS)
        for row in several.values():
            formulas_read(reader, made, row["QualifiedApiName"], used)
    if reader.needs:
        return None, {"several": several}

    def there(name: str) -> dict | None:
        return made.get(name) or made.get(f"{check['namespace']}__{name}")
    choices = [lf.entry(m, row, values, there(lists[lf.LIST][m]), lists[lf.LIST][m], {"name": lists[lf.LINES][m], "there": there(lists[lf.LINES][m])}) for m, row in sorted(several.items())]
    for entry in choices:
        order = orders.get(entry["api"])
        entry.update({"values": lf.in_order(entry["values"], order), "ordered": True} if order else {})
    here = {**({"multi_selects": choices} if choices else {}), "org_id": check["org_id"], "submission_fields": sorted({"Name", *(m for m, spelled in ways.items() if spelled & found)}), "assets": assets}
    url = args.instance_url if str(args.instance_url).startswith("https://") else None
    here.update({"instance_url": url} if url else {})
    return here, {"several": several, "choices": choices, "stored": found | set(made), "found": sorted(m for m in ways if ways[m] & found),
                  "missing": sorted(m for m in ways if not ways[m] & found), "ask_them": ASK_URL if images and not args.instance_url else None, "images": images}


ASK_URL = ("The emails show an image, and its address needs the org's My Domain URL: ask them for it (Setup, My Domain), and run this again with "
           "--instance-url. Without it the images are left out.")


def context(args) -> int:
    """gather, on its own: org.json, and what was found."""
    cb = cc.chatbuild(SKILL_DIR)
    reader = orgread.reader(cb)(cc.saved(args))
    plans = [eb.read_json(p, "plan") for p in args.plans]
    staffed = [p for p in plans if isinstance((p.get("emails") or {}).get("staff"), dict)]
    here, found = gather(args, cb, reader, plans)
    flows = flows_read(reader) if staffed else ([], [])
    if here is None or flows is None:
        return cc.print_reads(reader)
    here["staff_flows"], here["submission_object"] = flows
    ownfile.put(args.out, here)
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
            row = next(iter(orgread.read(cb, rows.get(step))), None)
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
        emailgate.every(requests, {r["step"]: (row, r["body"], {"approved": r["body"]}) for r, row, _ in emails})  # what was approved, once more
        one = len(emails) == 1
        asked = cb.question("\n".join([*lines, f"Nothing else in {'it' if one else 'them'} changes, and no email is sent.", f"Shall I put {'it' if one else 'them'} right in {state['org']}?"]))
        made = cb.sealed({"change": "email fix", "org": state["org"], "namespace_check": state["namespace_check"], "requests": requests, "ids": ids, "done": [], "ask": asked["text"],
                          "question": asked, "yes_to": {"do": ["put", "correct", "fix"], "what": ["email template", "template", *([] if one else ["email templates", "templates"])], "count": len(emails)},
                          **{k: state[k] for k in ("then_say", "hand_over") if k in state}, **({"still_differs": others} if others else {})})
        ownfile.put(out_file, made)
        out.update(ask=made["ask"], question=made["question"]["id"], next=cc.NEXT + ". After it, chatemail.py check on this new file")
    return out


def check(args) -> int:
    """The read back of one change made in parts (template, settings)."""
    cb = cc.chatbuild(SKILL_DIR)
    state, rows = cb.load(pathlib.Path(args.file)), cc.saved(args)
    partial = orgread.not_whole(cb, {**state, "comparing": True}, rows)
    out = compare(cb, state, rows, args.out, "chatemail.py settings")
    if partial:
        out["read_again"] = [f"{step}: {why}" for step, why in partial.items()]
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return unread_back(out)


def unread_back(out: dict) -> int:
    """0 where every value is right, or a question that puts a difference right is printed; 1 where a value differs and nothing here changes it, or one was not read."""
    return 0 if out["passed"] or out.get("question") else 1


# ---------------------------------------------------------------- all of it: one build, one question
BREAKS = "Each choice is on a line of its own."
PREVIEW = ("What you see is a preview with made-up answers, drawn from the very email I would create. An email has no review canvas of its own: tell me what to change in it, "
           "or answer the question.")


# ---------------------------------------------------------------- the plan, from short answers
class ToFix(ValueError):
    """What is still needed before a question can be asked: said, and no failure. `more`: what the command that is run next has besides."""

    def __init__(self, said: str, *more: str):
        super().__init__(said)
        self.more = more


class NoDraft(Exception):
    """What is still needed, found while the changes are put together: said as a ToFix is."""


class AskThem(Exception):
    """One question only they can answer comes before the draft: what it is, and what is run on each answer."""

    def __init__(self, question: str, then: str):
        super().__init__(question)
        self.then = then


CHANGE_IT = ('--change "<the words as they are in the email>=><the new words>"',)
COMMAND = "chatemail_command"
REMEMBERED = ("plans", "catalog", "brand", "config", "instance_url", "connector", "emails", "form", "design", "canvas", "choices", "choices_as", "show", "person", "staff_to", "use_resume", "contact",
              "fill", "skills", "words", "no_list_field", "source_dir", "build_dir", "form_id", "not_a_notice", "subject", "heading", "body", "add", "keep_answer", "let_go", "change_words", "redraw")
ADDED_TO, IN_PLACE = ("choices", "show", "person", "fill", "not_a_notice", "add", "keep_answer", "let_go", "change_words"), ("subject", "heading", "body")
ASKED_FOR = ("choices", "choices_as", "show", "subject", "heading", "body", "add", "words", "contact", "fill", "keep_answer", "let_go", "change_words", "redraw", "use_resume")  # what is in the org once it is done


def command_file(args) -> pathlib.Path:
    return place(pathlib.Path(args.out).with_name(pathlib.Path(args.out).stem + "-command.json"), args, fits=holds(COMMAND))


def recall(args) -> None:
    """`all` with no --emails and no plan goes on with the last one for this --out: what it was given, and what is given now besides (issue 732: every run was the whole command typed
    again, and an option was looked for in --help). An answer, a fill or a line is added; anything else takes the place of what was there."""
    at = None if args.emails or args.plans else command_file(args)
    kept = json.loads(at.read_text(encoding="utf-8")) if at and at.exists() else {COMMAND: {}}
    had = kept[COMMAND]
    if kept.get("done"):  # all of that is in the org: what is asked for now is this alone (issue 762)
        blank = ("add", "body") if args.fill or args.contact else ()  # what goes in a line that was left out: the line is in the words they gave then
        had = {k: v for k, v in had.items() if k not in ASKED_FOR or k in blank}
        said = {ep.for_email(x)[0] for k in ("choices", "show", "subject", "heading", "body", "add", "change_words") for x in getattr(args, k) or []}
        if said and None not in said and not args.staff_to and not args.contact and not args.fill and had.get("emails"):
            had["emails"] = ",".join(u for u in had["emails"].split(",") if u.strip() in said) or had["emails"]
    for k, other in (("keep_answer", "let_go"), ("let_go", "keep_answer")):  # what they say now of an answer takes the place of what they said before
        had[k] = [x for x in had.get(k) or [] if x not in (getattr(args, other) or [])]
    for k in (k for k in REMEMBERED if k in had):
        now = getattr(args, k)
        if k in ADDED_TO:
            setattr(args, k, list(dict.fromkeys([*(had[k] or []), *(now or [])])) or None)
        elif k in IN_PLACE:
            new = {ep.for_email(x)[0] for x in now or []}
            setattr(args, k, [*(x for x in had[k] or [] if now is None or None not in new and ep.for_email(x)[0] not in new), *(now or [])] or None)
        elif not now:
            setattr(args, k, had[k])


def remember(args) -> None:
    ownfile.put(command_file(args), {"done": False, COMMAND: {k: v for k in REMEMBERED if (v := getattr(args, "choices_said" if k == "choices_as" else k))}})


def drop_asked(args, texts) -> None:
    """An answer that is no question of the form is not asked for again: the one that takes its place is added."""
    at = command_file(args)
    if texts and at.exists():
        had = json.loads(at.read_text(encoding="utf-8"))[COMMAND]
        ownfile.put(at, {COMMAND: {k: v for k, held in had.items() if (v := [x for x in held if x not in texts] if k in ("show", "choices") else held)}})


ME = f"python3 {shlex.quote(os.path.join(HERE, 'chatemail.py'))}"  # as it is run from the folder the chat works in, which is not this one


def again(args, *more: str) -> str:
    """The next command, whole: it runs from the folder the chat works in, and has only what is new."""
    return " ".join([ME, "all --out", shlex.quote(str(args.out)), *more])


ROWS = "--rows answers.json"


CANVAS = "_canvas"  # where a chat saves what it read out of a review canvas (form-design's chat.md, A canvas link in a new chat)


def from_canvas(args) -> tuple[list[tuple[dict, pathlib.Path, object]], list[str], bool]:
    """([(a plan, its place here, what brings it back)], what could not be read, whether the account was looked at at all) of the canvases read into
    this folder. form-design's own reader checks each plan against its digest. Looking writes nothing: only the design that is this form's is
    brought back, to where every other step looks, and no other form's plan, org or links (issue 724)."""
    if args.canvas and args.canvas.lower() == "none":
        return [], [], True
    folder = pathlib.Path(args.canvas or CANVAS)
    if not folder.is_dir() or not args.canvas and not any(folder.iterdir()):  # `start` makes it, empty
        if args.canvas:
            raise ToFix(f"--canvas {args.canvas}: there is no such folder. Save the canvas's files in it first, or --canvas none when the account has none of this form")
        return [], [], False
    state_file = "ftk-settings.json"
    held = [f for f in (folder, *sorted(x for x in folder.iterdir() if x.is_dir())) if (f / state_file).is_file()]
    if not held:  # a canvas drawn before it kept its plan
        return [], [], True
    home = cc.siblings.find(SKILL_DIR, "form-design", subdir="scripts", markers=["canvas_state.py"])
    if home not in sys.path:
        sys.path.append(home)
    import canvas_state

    def back(state, entry, plan, slug):
        def bring() -> None:
            said, here = io.StringIO(), pathlib.Path.cwd()
            with contextlib.redirect_stdout(said):
                code = canvas_state.restore(canvas_state.for_one(state, plan), [({**entry, "slug": slug}, plan)], here, here / "flow-tool-kit.json")
            if code:
                raise ValueError(f"the saved design: {said.getvalue().strip()}")
        return bring
    out, unread = [], []
    for one in held:
        try:
            state, plans = canvas_state.held(one)
        except canvas_state.Unreadable as exc:
            unread.append(f"the saved design in {one}: {exc}")
            continue
        for entry, plan in plans:
            slug = free_slug(entry["slug"], plan)
            args.canvases = {**(getattr(args, "canvases", None) or {}), str(pathlib.Path("_forms") / slug / "plan.json"): {"canvas": str(one), "drawn": str(state.get("written_on") or "")[:16]}}
            out.append((str(state.get("written_on") or ""), plan, pathlib.Path("_forms") / slug / "plan.json", back(state, entry, plan, slug)))
    return [x[1:] for x in sorted(out, key=lambda x: x[0], reverse=True)], unread, True  # the one drawn last first


def free_slug(slug: str, plan: dict) -> str:
    """The folder this plan has here, or can have: one that holds another form's plan is left as it is."""
    n, out = 1, slug
    while (at := pathlib.Path("_forms") / out / "plan.json").exists():
        with contextlib.suppress(OSError, ValueError):
            if json.loads(at.read_text(encoding="utf-8")) == plan:
                break
        n += 1
        out = f"{slug}-{n}"
    return out


def saved_design(args, org_id=None, row: dict | None = None) -> tuple[dict | None, pathlib.Path | None]:
    """The form's design: the file named; else the one in _forms, this chat's own or brought back from its canvas, by the form's record and then by
    its name; with the emails somebody wrote beside it (emails.json), whose words come first. All are read, and never written.
    `args.design_from` says where it came from, or why none is used."""
    given = args.design or next(iter(args.plans), None)
    args.design_from, args.looked, args.may_be, args.alike, twins = None, True, False, [], getattr(args, "twins", None) or []
    if given:
        return with_written(eb.read_json(given, "design"), pathlib.Path(given)), pathlib.Path(given)
    if not args.form:
        return None, None

    def mine(plans):
        """The one whose record is this form's, else one of its name that is not another record's."""
        by_id = [(p, at) for p, at in plans if row and str(row["Id"])[:15] in record_of(p)[1]]
        by_name = [(p, at) for p, at in plans if record_of(p)[0] == str(args.form).strip().casefold() and not another_forms(p, args.form, org_id, row)
                   and (not twins or record_of(p)[1])]  # two forms have the name, and this design does not say which of them it is of
        args.alike += [p for p, _ in plans if record_of(p)[0] == str(args.form).strip().casefold()]
        return next(iter([*by_id, *by_name]), None)
    here = []
    for name in ("plan.json", WRITTEN):
        for path in sorted(pathlib.Path("_forms").glob("*/" + name)):
            with contextlib.suppress(OSError, ValueError, AttributeError):
                plan = json.loads(path.read_text(encoding="utf-8"))
                record_of(plan)
                here.append((plan, path))
    found, drawn = mine(here), []
    if not found:
        drawn, unread, args.looked = from_canvas(args)
        found = mine([x[:2] for x in drawn])
        if unread and not found:  # one of them may be this form's: never a guess
            raise ToFix("; ".join(unread) + ". Not this form's canvas: take its folder out of --canvas")
        if found and row:  # whose design it is is known for sure once the form's record is
            next(bring for plan, _, bring in drawn if plan is found[0])()
    if not found:
        args.may_be = not row and any(record_of(p)[1] for p, *_ in drawn)  # one under an older name: its record says so once the form is read
        args.design_from = OTHERS if drawn and not args.may_be else None
        return None, None
    args.design_from = SAVED if ep.of_design(found[0]) else None
    if not drawn and str(found[1]) not in (getattr(args, "canvases", None) or {}):  # brought back by an earlier run: which canvas it was is said all the same
        with contextlib.suppress(ToFix, ValueError, OSError):
            from_canvas(args)
    args.design_used = {"file": str(found[1]), **((getattr(args, "canvases", None) or {}).get(str(found[1])) or {}), "record": next(iter(sorted(record_of(found[0])[1])), None)}
    return with_written(*found), found[1]


SAVED = "The questions, their order and the words come from the form's saved design."
OTHERS = "The saved design this account has is another form's, so the form was read from the org instead."


def record_of(design: dict) -> tuple[str, set]:
    """(the name of the form a design is of, its records' Ids), as they are compared."""
    template = design.get("template") or {}
    return str(template.get("Name") or "").strip().casefold(), {str(i)[:15] for i in (template.get("Id"), (design.get("build") or {}).get("template_id")) if i}


def another_forms(design: dict, form: str, org_id=None, row: dict | None = None) -> str | None:
    """Why this design is not this form's, or None. Its record says so before its name does: a form renamed since is still that form, and one
    whose design was made for another org has another record here."""
    name, (said, ids) = str((design.get("template") or {}).get("Name") or "").strip(), record_of(design)
    same = said == str(form).strip().casefold()
    if row and ids:
        if str(row["Id"])[:15] in ids:
            return None
        made_in = str((design.get("intake") or {}).get("org_id") or "")[:15]
        if same and made_in and made_in != str(org_id)[:15]:
            return None
        return (f"the design is of the form record {min(ids)}" + (f" ({name})" if name else "") + f", and {form} here is {str(row['Id'])[:15]}: its emails are another form's. "
                "Give this form's own design, or leave --design out. If it is this form's, made for another org or before the form was made again, take template.Id and build out of it first")
    if name and not same and (row or not ids):
        return f"the design is of the form {name}, not {form}: its emails are another form's. Give this form's own design, or leave --design out"
    return None


WRITTEN, ASKED = "emails.json", "emails-asked.json"  # the emails a person or Claude wrote; the plan this script writes from the answers, a file of its own


def with_written(design: dict | None, path: pathlib.Path) -> dict | None:
    beside = path.with_name(WRITTEN)
    if path.name == WRITTEN or path.name.startswith(pathlib.Path(ASKED).stem) or not beside.is_file():
        return design
    more = eb.read_json(str(beside), "emails") or {}
    (name, ids), (other, theirs) = record_of(design or {}), record_of(more)
    if ids.isdisjoint(theirs) if ids and theirs else bool(name and other and name != other):  # another form's
        return design
    return {**(design or {}), **{k: v for k, v in more.items() if k in ("style", "assets")}, 
            "template": {**(more.get("template") or {}), **((design or {}).get("template") or {})}, "emails": {**((design or {}).get("emails") or {}), **(more.get("emails") or {})}}


SECTION, PAGE = N + "Form_Template_Page_Section__c", N + "Form_Template_Page__r." + N + "Form_Template__r.Name"


def asked_file(path: pathlib.Path | None, form: str, args) -> pathlib.Path:
    """Where the plan of these answers goes: a file of the script's own, never the one it was given."""
    folder = path.parent if path else pathlib.Path("_forms") / ((re.sub(r"[^a-z0-9]+", "-", form.lower()).strip("-") or "form")
                                                                + (f"-{eb.record_key(args.record).lower()}" if getattr(args, "twins", None) and args.record else ""))  # each form of one name its own
    return place(folder / ASKED, args, [path] if path else ())


def of_this_form(sections: list[dict], row: dict | None) -> list[dict]:
    """The sections of this form's record alone: another form can have its name (issue 732)."""
    whose = [((s.get(N + "Form_Template_Page__r") or {}).get(N + "Form_Template__c"), s) for s in sections]
    return [s for of, s in whose if not of or not row or str(of)[:15] == str(row["Id"])[:15]]


def sections_soql(form: str) -> str:
    return (f"SELECT Id, {N}Title__c, {N}Component_Type__c, {N}FormQualifiedApiName__c, {N}FormConfigJSON__c, {N}Form_Component__r.{N}ObjectApiName__c, {N}Form_Component__r.{N}Submission_Field_Map__c, "
            f"{N}Form_Component__r.{N}FormConfigJSON__c, {N}Form_Template_Page__r.{N}Form_Template__c FROM {SECTION} WHERE {PAGE} = {cc.quoted([form])} "
            f"ORDER BY {N}Form_Template_Page__r.{N}Form_Template__r.CreatedDate DESC")


def components_soql(names: list[str], metadata: bool = False) -> str:
    """The components a design or a section only names: where the answers they collect are copied to, and what they ask."""
    if metadata:
        return f"SELECT QualifiedApiName, {N}config__c FROM {N}Form__mdt WHERE QualifiedApiName IN ({cc.quoted(names)})"
    return (f"SELECT Id, RecordType.DeveloperName, {N}QualifiedApiName__c, {N}Version__c, {N}ObjectApiName__c, {N}Submission_Field_Map__c, {N}FormConfigJSON__c FROM {N}Form_Component__c "
            f"WHERE {N}QualifiedApiName__c IN ({cc.quoted(names)})")


def components_read(cb, reader, wanted: tuple[list[str], list[str]]) -> tuple[dict, bool]:
    """(formquestions.components_held of these, whether a read is still missing). A metadata component's questions come from build-template's own read of them."""
    import recordcomponents  # beside chatbuild, whose folder cc.chatbuild put on the path
    (records, metadata), before = wanted, len(reader.needs)
    rows = reader.ask(components_soql(records)) if records else []
    maps = reader.ask(components_soql(metadata, True)) if metadata else []
    designs = recordcomponents.metadata_designs(reader, metadata) if metadata else {}
    return fq.components_held(rows, maps, designs), len(reader.needs) > before


LOOK = ("send this read with the others, look at its answer, and do not save it (it is long): find {asked} in it{whose}. Then run the same command again with each question they asked for written as "
        "\"<fieldName>=<customLabel>=<picklistOptionOverrides>\", as the answer has them ( *__ in a name is FlowToolKit__ ; a question of a section on Contact or another object is written by the FlowToolKit__ field that the section's own Submission_Field_Map__c copies it to, and one in a Repeater or a Table cannot be shown), with its staff: or confirmation: still before it, and --person \"<fieldName>\" for the form's own first name, last name, "
        "email and phone questions, where it has them (a section with no JSON and no component record, only FormQualifiedApiName " + ep.CONTACT_COMPONENT + ", asks " + ", ".join(N + f for f, _ in ep.CONTACT_ASKS) + "), or --person none when it asks none")


def from_answers(args, cb, reader) -> tuple[str | None, list[str]]:
    """The plan written from the answers and what is held already: (its file, what to say of its words), or None while a read is missing.
    Everything it reads is what the build and the question read: each once."""
    uses = [u.strip() for u in args.emails.split(",") if u.strip()]
    wrong = [u for u in uses if u not in ep.ENDINGS]
    if wrong or not uses:
        raise ValueError(f"--emails takes {', '.join(ep.ENDINGS)}, with commas between them, not {', '.join(wrong) or 'nothing'}")
    if len(args.plans) > 1:
        raise ValueError("--emails writes the emails of one form at a time: give one design")
    space_row = cb.organization(reader)
    if args.form_id and not args.form:  # the record alone: its name is read first
        found = reader.ask(forms_soql([{"id": args.form_id}], FORM_MORE))
        if reader.needs:
            reads_out(args)
            return None, []
        if not found:
            raise ToFix(NO_RECORD.format(id=args.form_id))
        args.form = found[0]["Name"]
    held = held_form(cb, reader, args.form, args) if args.form else None
    design, path = saved_design(args, cb.checked_org(space_row)["org_id"] if space_row else None, held)
    form = args.form or ((design or {}).get("template") or {}).get("Name")
    if not form:
        raise ToFix("which form? Pass --form with its name in the org")
    if wrong := another_forms(design or {}, form):
        raise ValueError(wrong)
    row = space_row
    space = (cb.checked_org(row) if row else {"namespace": None})["namespace"]
    rows = list(filter(None, [which_of(args, reader.ask(form_soql(form)), form)]))
    args.record = rows[0]["Id"] if rows else None
    guess, likely = names_read(cb, reader, form, design)  # in the same message as the form, by the names these emails nearly always have
    guesses, there = [guess], reader.ask(guess)
    refs_read(args, reader, likely)
    # with whatever else is read in this message, the definitions too, once the flows are known: never a message of their own (issue 732). For a confirmation alone they count only where
    # the org has an email that might be changed: whether a flow sends it to somebody else
    whole = "staff" in uses or any(map(may_change, there))
    args.flow_rows = flows_read(reader, True, whole)
    if (args.choices or every_answer(args)) and not args.no_list_field:  # the set a new list field needs: whether its name is free
        import orgsets
        reader.ask(orgsets.taken_soql(lf.set_pairs(form)))
    if not args.looked:  # the canvas first: the form is read from the org only when the account has none (issue 724)
        reads_out(args, find_design=FIND.format(form=form), next=FIND_NEXT.format(again=again(args, "--canvas _canvas", ROWS)))
        return None, []
    if not rows and cb.row_key(form_soql(form)) in reader.saved:
        reader.forget()  # what is read next time has to be new: they may rename it, or build it
        raise ToFix(NO_FORM.format(form=form), '--form "<its name there>"', "--fresh")
    if rows and row and (wrong := another_forms(design or {}, form, row["Id"], rows[0])):
        raise ValueError(wrong)
    every, look = every_answer(args), None
    held_ones, waiting = components_read(cb, reader, fq.to_read(design, every=every))  # a shared component: what it asks, and which submission field has each answer
    known, unshown = fq.questions(design, held=held_ones, every=every)
    if not known and args.may_be:  # a canvas holds a form of another name: whether it is this one renamed is known once the form is read
        reads_out(args)
        return None, []
    if not known:
        soql = sections_soql(form)
        key = cb.row_key(soql)
        sections = of_this_form(orgread.read(cb, reader.saved[key], sections_soql(form)), rows[0] if rows else None) if key in reader.saved else []
        held_ones, more_to_read = components_read(cb, reader, fq.to_read(sections=sections))
        waiting = waiting or more_to_read
        known, not_shown = fq.questions(sections=sections, held=held_ones)
        unshown = [*unshown, *not_shown]
        if every_answer(args):  # every question is wanted, so the script reads them itself, and nobody looks for one in it
            reader.ask(soql)
            waiting = waiting or key not in reader.saved
        look = None if key in reader.saved or every_answer(args) else {"key": key, "method": "GET", **cb.apart(cb.get(soql)), "soql": soql, "tooling": False}
    (several, lost), (also, more) = asked_for(args.choices, known, uses, listed=True), asked_for(args.show, known, uses)
    who, _ = ep.wanted([x for x in args.person or [] if x.lower() != "none"], known)
    for q in [x for x in also if x["several"]]:  # one the design says takes several choices is listed however it was asked for: nobody has to look which it is
        also.remove(q)
        same = next((x for x in several if x["field"] == q["field"]), None)
        if same:
            same["in"] = same["in"] | q["in"] if same["in"] and q["in"] else set()
        else:
            several.append(q)
    if (lost or more or every_answer(args)) and waiting:  # one of them may be in a component that is not read yet
        reads_out(args)
        return None, []
    fix = None
    if (lost or more) and look is None:  # said with the reads, which go on for every other answer: what takes its place comes with what they give, in one run (issue 732)
        cannot = [(label, why) for label, why in dict.fromkeys(unshown) if any(ep.plain(ep.for_email(x)[1]) in ep.plain(label) for x in [*lost, *more])]
        fix = ToFix(f"no one question of this form is {' or '.join(repr(ep.for_email(x)[1]) for x in [*lost, *more])}. "
                    + "".join(f"{label}: {CANNOT[why]}. " for label, why in cannot)
                    + f"Its questions: {'; '.join(dict.fromkeys(ep.label_of(q) if q.get('of') else q['label'] for q in known if q['label']))}",
                    *(f"{option} {in_quotes((f'{use}:' if use else '') + '<one of its questions>')}" for option, texts in (("--choices", lost), ("--show", more)) for x in texts for use in [ep.for_email(x)[0]]))
        drop_asked(args, [*lost, *more])
    written = {u for u, e in ((design or {}).get("emails") or {}).items() if isinstance(e, dict)}
    greets = look and not args.person and not {"confirmation", "staff"}.isdisjoint(set(uses) - written)  # who the person is comes from the form alone
    if look and (lost or more or greets):
        drop_asked(args, [*lost, *more])
        option = " ".join([*(["--show \"<as look_at says>\""] if more else []), *(["--choices \"<as look_at says>\""] if lost else []), "--person \"<fieldName>\"", ROWS])
        print(json.dumps({"say_first": [cc.siblings.version_line()], "reads": reader.needs, "each_once": ONCE, "look_at": {**look, "how": LOOK.format(whose=WHOSE.format(id=rows[0]["Id"]) if rows else NEWEST, asked=" and ".join(f'"{ep.for_email(x)[1]}"' for x in [*lost, *more]) or "who the person is")},
                          "next": f"one message for all of them. Save each answer of `reads` whole under its key in answers.json, then run this with what look_at says: {again(args, option)}"}, indent=1, ensure_ascii=False))
        return None, []
    people = {p: q for p in (ep.FIRST, ep.LAST, ep.EMAIL, ep.PHONE) for q in reversed([*who, *also, *known]) if ep.bare(q["field"]) == p}
    several = [{**q, "several": True} for q in several]
    cannot = list(dict.fromkeys([*unshown, *((q["label"] or ep.bare(q["field"]), PICTURE) for q in known if q.get("no_words"))]))
    if every_answer(args) and cannot:
        left_said = "Not shown in any email: " + " ".join(f"{', '.join(label for label, w in cannot if w == why)}: {CANNOT[why]}." for why in dict.fromkeys(w for _, w in cannot))
    else:
        left_said = ""
    names = {n for q in [*several, *also, *people.values()] for n in ep.spellings(q)} | ({N + "Internal_Resume_Link__c"} if {"saved", "resume"} & set(uses) else set())
    given = words_given(args, uses)
    said = {m for e in given.values() for m in eb.lh.merges(json.dumps(e, ensure_ascii=False)) if not m.startswith(eb.lh.GLOBAL_PREFIXES) and m not in eb.ALWAYS_FIELDS}
    said |= {m for _, _, new in changes_said(args) for m in eb.lh.merges(new) if not m.startswith(eb.lh.GLOBAL_PREFIXES) and m not in eb.ALWAYS_FIELDS}
    names |= {n for m in said for n in ep.spellings({"field": m})}
    if args.choices_said and (design or {}).get("emails"):  # said now: it is for every email, whatever a drawn one had of its own
        design = {**design, "emails": every_list_as(design["emails"], args.choices_said)}
    drawn = {u: e for u, e in ((design or {}).get("emails") or {}).items() if u in uses and isinstance(e, dict)}
    names |= {m for e in drawn.values() for m in eb.lh.merges(json.dumps(e, ensure_ascii=False)) if not m.startswith(eb.lh.GLOBAL_PREFIXES) and m not in eb.ALWAYS_FIELDS}
    names |= {f"{space}__{n}" for n in names if space and n.count("__") == 1}
    lists = {n for q in several for n in ep.spellings(q)} | (names & several_of([design or {}]))
    lists |= {n for q in known if q["several"] for n in ep.spellings(q)} if fix else set()  # what takes the lost one's place may be any of them
    needed = names | (list_ways(lists, space)["all"] if lists else set())
    alike = [*known, *(q for p in args.alike for q in ep.of_design(p))]  # the designs of every form with this name: which one it is may turn on a read not made yet
    fields = {r["QualifiedApiName"]: r for r in fields_read(reader, needed, alike, space)} if names else {}
    order = {"pages": [*((design or {}).get("pages") or []), {"sections": [{"fields": several}]}], "components": (design or {}).get("components")}
    values, orders = choices_read(reader, lists, [order]) if lists else ([], {})
    if lists and not args.no_list_field:
        import orgsets
        reader.ask(orgsets.taken_soql(lf.set_pairs(form)))
    late = {n for n, r in fields.items() if n in names and r.get("DataType") in lf.MULTI} - lists  # one shown as an ordinary answer that takes several
    if late:
        fields.update({r["QualifiedApiName"]: r for r in fields_read(reader, list_ways(late, space)["all"], alike, space)})
        more_values, more_orders = choices_read(reader, late, [order])
        values, orders = [*values, *more_values], {**orders, **more_orders}
    kit, found = eb.read_kit(args.brand), rows[0] if rows else {}
    asset, right = "", set()
    out = asked_file(path, form, args)
    called_already = {u: {**(drawn.get(u) or {}), **({"name": given[u]["name"]} if (given.get(u) or {}).get("name") else {})} for u in uses}
    if found:  # its names are what is read next: the emails it names, and the ones to make
        derived = ep.names_for(found["Name"], uses, called_already, {}, set(), row["Name"])
        late_names = uncovered({*derived.values(), *(v for _, v in named_on(found))}, read_for(guess)[0])
        if late_names:
            guesses.append(there_soql(late_names, whole=True))
            there = [*there, *reader.ask(guesses[-1])]
        refs_read(args, reader, {v for u, v in (*derived.items(), *named_on(found)) if u in uses and u not in ep.SHARED})
        if not whole and any(map(may_change, there)):
            args.flow_rows = flows_read(reader, True)
        if args.flow_rows is not None and "staff" in uses:  # the one its flow sends, whatever it is called and whatever its number (issue 732: the sixth was not read)
            sent = sent_by(args, found["Name"], found["Id"])
            if more_names := uncovered(sent, [n for soql in guesses for n in read_for(soql)[0]]):
                guesses.append(there_soql(more_names, whole=True))
                there = [*there, *reader.ask(guesses[-1])]
            refs_read(args, reader, sent)
        right = {t["DeveloperName"] for t in there if all(t.get(k) == v for k, v in KIND.items())}
        asset = str(found.get(N + "Logo_Override__c") or "").partition("?")[0].rpartition("/")[2] if not (design or {}).get("assets", {}).get("logo") else ""
        if not args.no_list_field:
            ways = {args.choices_as if several else ((design or {}).get("emails") or {}).get("choices_as") or lf.LIST} | {e["choices_as"] for e in drawn.values() if e.get("choices_as")}
            for api in [n for n, r in fields.items() if r.get("DataType") in lf.MULTI]:
                formulas_read(reader, fields, api, ways)
        look = {**(design or {}), "assets": {**((design or {}).get("assets") or {}), **({"logo": asset} if asset else {})}}
        if images := pictures_of(args, kit, [look], cb.checked_org(row)["org_id"], out):
            reader.ask(pictures_soql(images))  # with the rest, not a trip later
    if reader.needs:
        reads_out(args, fix)
        return None, []
    if fix:
        raise fix
    for q in [*several, *also, *people.values()]:
        q["field"] = ep.stored(q, fields)
    given = {u: json.loads(eb.lh.MERGE.sub(lambda m: "{{" + ep.stored({"field": m[1]}, fields) + "}}", json.dumps(e, ensure_ascii=False))) for u, e in given.items()}
    args.ref_rows, args.there_names = ref_rows(cb, reader, args), {t["DeveloperName"].casefold() for t in there}
    called = ep.names_for(found["Name"], uses, called_already, dict(named_on(found)), {t["DeveloperName"] for t in there}, row["Name"], right)
    typed = {u: e["name"] for u, e in given.items() if e.get("name")}  # a name they gave with the words
    args.its_own = {u: t for u, t in its_own_ones(args, uses, there, found, {u: e.get("name") for u, e in called_already.items()}).items() if typed.get(u) in (None, t["DeveloperName"])}
    args.copied = {} if args.redraw else to_copy(args, uses, there, found, given, set(drawn))
    edits = set() if args.redraw else {*args.its_own, *args.copied}
    called.update({u: t["DeveloperName"] for u, t in {**args.reused, **args.its_own}.items()})
    address = re.match(r"https://[\w.-]+\.my\.salesforce\.com(?=/)", str(found.get(N + "Form_Banner_Image_URL__c") or ""))
    args.instance_url = args.instance_url or (address[0] if address else None)  # the org's own address, as the form has it: nobody is asked for it
    plan, told = ep.compose(found, design, kit, uses, called, several, also, {p: q["field"] for p, q in people.items()}, lambda text: bool(eb.CONTACT.search(eb.plain(text))),
                            way=args.choices_as, staff_to=args.staff_to or (), contact=args.contact, given=given, assets={"logo": asset} if asset else None,
                            listed=staff_list(args), who=list(people.values()), every=staff_every(args))
    if edits:
        args.asked_names = {ep.bare(q["field"]): q for q in [*ep.of_design(design or {}), *known]}
        plan["emails"].update({u: {**plan["emails"][u], "asks": asks_of(args, u, given.get(u) or {}, [*several, *also]), **({"from": args.copied[u]["DeveloperName"]} if u in args.copied else {})} for u in edits})
        told = [x for x in told if not x.startswith("The confirmation's words are")]
        told.append(f"Only what was asked for changes in the {' and the '.join(ON_FORM.get(u, 'staff notice') for u in uses if u in edits)}: everything else in it is as your org has it.")
        told += [f"The {ON_FORM.get(u, 'staff notice')} your org sends now, {t['Name']}, is not one I made for this form: what you asked for is made in a copy of it, and that one stays as it is." for u, t in args.copied.items()]
    if reworded := {u: drawn[u] for u in given if u in drawn and u not in edits}:
        plan = none_lost(args, plan, reworded)
    if kept_words := [u for u in drawn if u not in edits]:
        told.append("The words written for " + " and ".join(ON_FORM.get(u, "staff alert") for u in kept_words) + " already are kept.")
    if left_said:
        told.append(left_said)
    plan = told_from_others(args, without_blanks(args, changed_words(args, plan, uses, edits)))
    args.offers_all = "staff" in uses and "staff" not in drawn and (staff_list(args) or staff_every(args)) and ep.SEE_ALL not in (plan["emails"]["staff"].get("body") or [])
    if args.offers_all:  # offered, never added: it puts the submission's number in an email they said the answers of (issue 732)
        told.append("The staff notice can also have a line on where to open the whole submission in Salesforce: say so and I add it.")
    if args.design_from:
        told.insert(0, args.design_from)
    if "staff" in uses:
        staff_email = plan["emails"]["staff"]
        args.staff_said = {(found["Name"], staff_email["name"]): goes_to(staff_email, ("." if args.staff_to else DRAWN if (drawn.get("staff") or {}).get("to") else
                                                                      GAVE if args.contact else GIVES))}
    ownfile.put(out, plan)
    args.seen = {"fields": fields, "values": values, "orders": orders, "form": rows, "templates": guesses, "logo": asset or None,
                 "shared": {called[u] for u in uses if u in ep.SHARED and u not in drawn and u not in given}}
    args.wrote = str(out)
    return str(out), told


EVERY = "all"  # --show staff:all: every answer of every section
PICTURE = "picture"
CANNOT = {PICTURE: "a picture or a file, shown only when it is asked for by name", fq.UNREAD: "a shared component whose questions I could not read",
          fq.ROWS: "each of its rows is a record of its own, and an email of the submission merges the submission's own answers alone",
          fq.OWN: "a flow or a component of its own asks there, and its answers are not the form's", fq.NOWHERE: "it is saved to no field",
          fq.ELSEWHERE: "the form saves it to another record and copies it to no Form Submission field, so no email of the submission can merge it"}
WIDE = 4000  # characters of names in one read: a query goes in an address, which has a length


def fields_read(reader, needed: set, known: list[dict], space) -> list[dict]:
    """The Form Submission fields these emails need, from what is held already; else read with every other question of the form in the same read, and the
    list fields of those that take several choices, so another answer asked for later is there already (issue 732: the list was read twice)."""
    def asks(names) -> str:
        return FIELDS.format(obj=eb.SUBMISSION, names=cc.quoted(sorted(names)))
    rows, left = reader.held_names(asks, needed)
    if not left:
        return rows
    names, size = set(left), sum(len(n) + 4 for n in left)
    for q in known:
        more = set(ep.spellings(q))
        more |= {f"{space}__{n}" for n in more if space and n.count("__") == 1}
        more |= list_ways(more, space)["all"] if q["several"] else set()
        size += sum(len(n) + 4 for n in more - names)
        if size > WIDE:
            break
        names |= more
    parts, size = [[]], 0
    for n in sorted(names):  # as many reads as it takes, none longer than an address may be
        size += len(n) + 4
        if size > WIDE:
            parts.append([])
            size = len(n) + 4
        parts[-1].append(n)
    return [*rows, *(r for part in parts for r in reader.ask(asks(part), True) if r.get("QualifiedApiName") in left)]


OTHER = ": tell me if someone else should get it."
DRAWN, GAVE, GIVES = f", as the form's design has it{OTHER}", f", the address you gave for questions{OTHER}", f", the address the form gives for questions{OTHER}"
NOBODY = "Nobody is named to get the staff notice yet, so its email alone is made here. Tell me who gets it, and I give you its flow's file then. Until then no staff notice goes out."


def staff_list(args) -> bool:
    """Whether they listed what the staff notice shows, with --show or --choices, for it alone or for both emails: then it shows that, and no contact answers besides (issue 732)."""
    asked = [words.strip().lower() for email, words in map(ep.for_email, [*(args.show or []), *(args.choices or [])]) if email in (None, "", "staff")]
    return bool(asked) and EVERY not in asked


def staff_every(args) -> bool:
    """Whether they asked for every answer in the staff notice."""
    return any(words.strip().lower() == EVERY and email in (None, "", "staff") for email, words in map(ep.for_email, [*(args.show or []), *(args.choices or [])]))


A_CONTACT = re.compile(r"\b(?:contact|e-?mail|mailbox|phone|telephone|tel|mobile|cell|fax)\b", re.I)
A_PHONE, AN_EMAIL = re.compile(r"\b(?:phone|telephone|tel|mobile|cell|fax)\b", re.I), re.compile(r"\b(?:e-?mail|mailbox)\b", re.I)
CALL = re.compile(r"\b(?:call|phone|ring|text|dial)(?:\s+(?:us|me|them|her|him))?(?:\s+(?:at|on))?\s*$", re.I)  # the words right before a blank that takes a number
A_NUMBER = re.compile(r"\+?[\d() .-]{7,}(?:\s*(?:x|ext\.?)\s*\d+)?")


def in_quotes(text: str) -> str:
    """Words as a person types them in a command, in double quotes where that is safe."""
    return f'"{text}"' if not re.search(r'["$`\\!]', text) else shlex.quote(text)


def words_given(args, uses: list[str], every: list[str] | None = None) -> dict:
    """{email: its words as they gave them}: --subject, --heading, --body and --add, over those of --words. One with no email before it is for the confirmation and the staff notice, or for the
    emails there are where they are neither. `every`: the emails of all the plans of this build, where these are one plan's."""
    of_these = [x for x in every or uses if x not in ep.SHARED] or every or uses
    out = {u: dict(e) for u, e in ((eb.read_json(args.words, "words") if args.words else None) or {}).items() if u in uses and isinstance(e, dict)}
    for option in ("subject", "heading", "body", "add"):
        said: dict = {}
        for text in getattr(args, option, None) or []:
            use, what = ep.for_email(text)
            if use and use not in uses:
                if every:
                    continue  # another plan of this build has it
                raise ValueError(f"--{option} {text!r} is for the {use} email, and --emails does not name it: {', '.join(uses)}")
            for u in [use] if use else [x for x in uses if x in of_these]:
                said.setdefault(u, []).append(what.strip())
        for u, what in said.items():
            out.setdefault(u, {})[option if option != "body" else "opening" if u == "staff" else "paragraphs"] = what[-1] if option in ("subject", "heading") else what
    return out


def changes_said(args) -> list[tuple[str | None, str, str]]:
    """[(the one email it is for, the words now, the new words)] from --change "confirmation:two weeks=>three weeks"; nothing after the arrow takes them out."""
    out = []
    for text in getattr(args, "change_words", None) or []:
        use, what = ep.for_email(text)
        old, arrow, new = what.partition("=>")
        if not arrow or not old.strip():
            raise ToFix(f"--change takes the words the email has now, an arrow and the new words, not {text!r}", '--change "<the words now>=><the new words>"')
        out.append((use, old.strip().strip("\u201c\u201d\""), new.strip().strip("\u201c\u201d\"")))
    return out


def asks_of(args, use: str, words: dict, questions: list[dict]) -> dict:
    """What was asked for in one email the org has, and nothing else: the rest of it stays as it is (emailedit.py, issue 762)."""
    return {**{k: words[k] for k in ("subject", "heading") if words.get(k)}, "change": [[old, new] for u, old, new in changes_said(args) if u in (None, use)],
            "paragraphs": words.get("paragraphs") or words.get("opening") or ([words["body"]] if isinstance(words.get("body"), str) else words.get("body") or []), "opening": use == "staff",
            "add": words.get("add") or [], "show": [q["field"] for q in questions if not q.get("in") or use in q["in"]], "only": use == "staff" and staff_list(args),
            "texts": [*([args.contact] if args.contact else []), *fills(args).values()], "again": bool(args.choices_said), "contact": args.contact if use != "staff" else None,
            "use": use, "keep": {k: "" if is_address(k) else f"{in_words_of(args, k)} {{{{{k}}}}}" for k in told_of(args.keep_answer, use)}, "let": told_of(args.let_go, use)}


def told_of(option, use: str) -> list[str]:
    """What they said to keep, or to let go, of one email: an answer's field, or where a link or a picture leads."""
    return [what.strip() for of, what in map(ep.for_email, option or []) if of in (None, use)]


def is_address(text: str) -> bool:
    return not re.fullmatch(r"\w+", text)


def in_words_of(args, field: str) -> str:
    if ep.bare(field) == "Name":
        return "The number of the submission:"
    return ep.asked_in_words({"label": "", **(getattr(args, "asked_names", None) or {}).get(ep.bare(field), {}), "field": field})


def stay_or_go(args, open_ones: list[tuple[str, str, str, str]]) -> AskThem:
    """The one question about what new words leave out: [(the email, what it is, the field or the address, its words)]."""
    asks, one = [], len(open_ones) == 1
    if where := [x for x in open_ones if x[1] == emailedit.WHERE]:  # a link's words are an address, and it leads to another one
        said = "; ".join(f"in the {ON_FORM.get(use, 'staff notice')}, the link on \"{words}\" leads to {key}" for use, _, key, words in where)
        elsewhere = [f"--change {shlex.quote(use + ':' + key + '=>')}" + '"<where it leads>"' for use, _, key, _ in where]
        as_it_is = [f"--keep-answer {shlex.quote(use + ':' + key)}" for use, _, key, _ in where]
        return AskThem(f"One thing first: with the new words, {said}. Where should {'it' if len(where) == 1 else 'each'} lead?",
                       f"ask it, and end the turn. To another address: {again(args, *elsewhere)}. It stays as it is: {again(args, *as_it_is)}")
    for use in dict.fromkeys(u for u, *_ in open_ones):
        said = [in_words_of(args, key).rstrip(":") + (f" {words}" if words else "") if what == emailedit.ANSWER else f"a {what} to {key}" + (f" (\"{words}\")" if words else "") if what == "link" else f"\"{words}\"" if what == emailedit.WORDS else f"a picture, {words or key}"
                for u, what, key, words in open_ones if u == use]
        asks.append(f"the {ON_FORM.get(use, 'staff notice')} shows {' and '.join(said)} now, and the new words do not")
    keep, drop = ([f"--{how} {shlex.quote(f'{use}:{key}')}" for use, _, key, _ in open_ones] for how in ("keep-answer", "let-go"))
    return AskThem(f"One thing first: {'; '.join(asks)}. Should I keep {'it, as a line of its own' if one else 'them, each as a line of its own'}, or leave {'it' if one else 'them'} out?",
                   f"ask it, and end the turn. They want to keep {'it' if one else 'them'}: {again(args, *keep)}. They want {'it' if one else 'them'} out: {again(args, *drop)}."
                   + ("" if one else " Some of each: one option for each of them, in one command.") + " Other words that have it in them: the same command with the new --body, --heading or --subject")


def changed_words(args, plan: dict, uses: list[str], edits: set) -> dict:
    """The plan with each --change in the words of an email that is not in the org yet. One that no email of this run has is said, with what they do say."""
    emails = dict(plan["emails"])
    for only, old, new in changes_said(args):
        found = bool(edits & ({only} if only else set(uses)))  # looked for in the org's own email when it is changed
        mine = [u for u in uses if u in emails and u not in edits and only in (None, u)]
        every = [str(x) for u in mine for x in (emails[u].get("subject") or "", emails[u].get("heading") or "", *(emails[u].get("body") or []))]
        loose = not any(emailedit.in_words(x, old, new) is not None for x in every) and sum(emailedit.in_words(x, old, new, True) is not None for x in every) == 1  # in other letters, in one place alone
        for u in mine:
            e = dict(emails[u])
            for k in ("subject", "heading"):
                if (put := emailedit.in_words(str(e.get(k) or ""), old, new, loose)) is not None:
                    e[k], found = put, True
            body = [emailedit.in_words(str(x), old, new, loose) for x in e.get("body") or []]
            found = found or any(x is not None for x in body)
            e["body"] = [y for x, y in zip(e.get("body") or [], [b if b is not None else x for x, b in zip(e.get("body") or [], body)]) if str(y).strip()]
            emails[u] = e
        if not found:
            drop_changes(args, old)
            raise ToFix(f"\"{old}\" is in none of these emails. They say: " + " / ".join(eb.plain(str(x)) for u in uses if u in emails and only in (None, u) for x in (emails[u].get("subject"), emails[u].get("heading"), *(emails[u].get("body") or []))),
                        '--change "<the words as they are there>=><the new words>"')
    return {**plan, "emails": emails}


def drop_changes(args, old: str | None = None) -> None:
    """A change of words nothing has is not tried again with the one that takes its place."""
    at = command_file(args)
    if at.exists():
        kept = json.loads(at.read_text(encoding="utf-8"))
        kept[COMMAND]["change_words"] = [x for x in kept[COMMAND].get("change_words") or [] if old is not None and old not in x]
        ownfile.put(at, kept)


def fills(args) -> dict:
    """{a blank as the words have it: what goes there} from --fill "[start date]=June 3"."""
    out = {}
    for text in getattr(args, "fill", None) or []:
        blank, _, words = str(text).partition("=")
        if not words.strip() or not eb.PLACEHOLDER.fullmatch(blank.strip()):
            raise ValueError(f"--fill takes the blank as it is written and the words for it, such as \"[start date]=June 3\", not {text!r}")
        out[blank.strip().casefold()] = words.strip()
    return out


NUMBER, ADDRESS, WORDS = "number", "address", "words"  # what a blank takes


LEFT = "**Left out:**"  # how the reply marks a line that is not in an email, so nobody misses it


def left_line(blank: str, kind: str, line: str, use: str) -> str:
    """What the reply says once the email is there without a line of theirs: the line, and the one sentence that adds it."""
    where, name = f"the {ON_FORM.get(use, 'staff notice')}", blank.strip("[]")
    if not blank:
        return f"{LEFT} {where} says nobody to write to with questions. To add it, say: \"Questions go to\", and the address."
    return f"{LEFT} \"{line}\" is not in {where}. To add it, say: \"The {name} is\", and {'what it is' if kind == WORDS else 'the ' + kind}."


def without_blanks(args, plan: dict) -> dict:
    """The plan with no blank ([program contact]) left in its emails: filled with what they said (--contact, --fill), or with the address the form itself gives;
    else the sentence is left out and the one question asks for it (args.blanks). Never a stop of its own: the build ran three times for one address (issue 732)."""
    emails, given = dict(plan.get("emails") or {}), fills(args)
    form = str((plan.get("template") or {}).get("Name") or "")
    contact = args.contact or ep.write_to(plan, {})
    asks, fill_with, open_ones, left_lines = (args.__dict__.setdefault(k, []) for k in ("blanks", "fill_with", "open_ones", "left_lines"))

    def put(text: str) -> str:
        def words(m):
            number = A_PHONE.search(m[0]) and not AN_EMAIL.search(m[0]) or CALL.search(eb.plain(text[:m.start()]) or "")
            fits = bool(contact) and A_CONTACT.search(m[0]) and (bool(A_NUMBER.fullmatch(contact.strip())) if number else not (AN_EMAIL.search(m[0]) and "@" not in contact))
            if m[0].casefold() in given:
                return given[m[0].casefold()]  # exactly as they typed it
            its = contact if fits else None
            if its and not args.contact:
                asks.append(f"Where the words have {m[0]}, the email says {its}, the address the form itself gives. Tell me if it should be another.")
            return ep.mid_sentence(its, eb.plain(text[:m.start()])) if its else m[0]
        return eb.PLACEHOLDER.sub(words, text)

    def cut(text: str) -> str:
        """The paragraph without each sentence that still has a blank, nor the short question that only led to it ("Questions?")."""
        if not (left := eb.PLACEHOLDER.findall(eb.plain(text))):
            return text
        if (out := no_blank(text)) == text:
            return text  # it cannot be taken out for certain: the build stops and says what to ask
        for blank in dict.fromkeys(left):
            to_write = A_CONTACT.search(blank) and not (A_PHONE.search(blank) and not AN_EMAIL.search(blank))
            fill_with.append('--contact "<what they say>"' if to_write else f"--fill {in_quotes(blank + '=<what they say>')}")
            kind = NUMBER if A_PHONE.search(blank) and not AN_EMAIL.search(blank) else ADDRESS if A_CONTACT.search(blank) else WORDS
            asks.append(f"The words leave out {'a phone number' if kind == NUMBER else 'who to write to'} ({blank}), so that sentence is not in the email yet." if kind != WORDS else
                        f"The words have a blank, {blank}, so that sentence is not in the email yet.")
            open_ones.append({"blank": blank, "kind": kind, "contact": bool(to_write), "asked": asks[-1]})
            left_lines.append(left_line(blank, kind, eb.plain(text), use))
        return out
    for use in [u for u in emails if u in eb.USES and isinstance(emails[u], dict)]:
        e, so_far = dict(emails[use]), [len(x) for x in (asks, fill_with, open_ones, left_lines)]
        first = {"subject": f"We received your {form}" if use == "confirmation" else f"New {form}" if use == "staff" else form,
                 "heading": "Thank you" if use == "confirmation" else f"New {form}" if use == "staff" else form}
        for k in first:
            e[k] = cut(put(str(e[k]))) or first[k] if e.get(k) else e.get(k)
        if e.get("body"):
            was = [e["body"]] if isinstance(e["body"], str) else e["body"]
            e["body"] = [x for x in (cut(put(str(x))) for x in was) if x.strip()]
            if use == "confirmation" and e["body"] != was:  # an email of one paragraph is no confirmation: what is certain goes before what is left
                for line in (f"We received your {form}.", f"Thank you for your {form}."):
                    if eb.paragraphs(e["body"]) < 2:
                        e["body"].insert(0, line)
        if isinstance(e.get("button"), dict):
            button = {k: put(str(v)) for k, v in e["button"].items()}
            e["button"] = button
            if any(cut(v) != v for v in button.values()):
                del e["button"]
        if use == "confirmation" and not args.contact and not eb.CONTACT.search(eb.plain(" ".join([str(e.get("heading") or ""), *map(str, e.get("body") or [])]))) \
                and not (emails.get("letterhead") or {}).get("email"):
            e["contact_later"] = True
            if not any("who to write to" in x for x in asks):
                asks.append("The confirmation says nobody to write to with questions.")
                open_ones.append({"blank": "", "kind": ADDRESS, "contact": True, "asked": asks[-1]})
                left_lines.append(left_line("", ADDRESS, "", use))
                fill_with.append('--contact "<what they say>"')
        if isinstance(e.get("asks"), dict):  # the org's own email: a blank of the design's words is none of it, and one in what they ask for now is
            for held, n in zip((asks, fill_with, open_ones, left_lines), so_far):
                del held[n:]
            e["asks"] = {**e["asks"], **{k: [x for x in (cut(put(str(x))) for x in e["asks"].get(k) or []) if x.strip()] for k in ("paragraphs", "add")}}
        emails[use] = {k: v for k, v in e.items() if v is not None}
    if ep.address_in(args.contact) and "confirmation" in emails and not (emails.get("letterhead") or {}).get("email"):
        emails["letterhead"] = {**(emails.get("letterhead") or {}), "email": ep.address_in(args.contact)}
    args.blanks, args.fill_with = list(dict.fromkeys(asks)), list(dict.fromkeys(fill_with))
    args.open_ones = [x for n, x in enumerate(open_ones) if x not in open_ones[:n]]
    return {**plan, "emails": emails}


def addressed(args) -> None:
    """--contact and --staff-to with one whole address each, or a word on what was given: never a piece of it that would do (issue 732: a notice went to be sent to another person's mailbox)."""
    if why := ep.addresses.one_in(args.contact)[1]:
        raise ToFix(f"--contact {args.contact!r}: {why}. Ask them for the one address people write to", '--contact "<who to write to, with that one address>"')
    if bad := [x for x in args.staff_to or [] if not ep.addresses.valid(x)]:
        raise ToFix(f"--staff-to {' and '.join(map(repr, bad))}: one whole address by itself each time, with no name around it. Where it is not certain which, ask them", '--staff-to "<one address>"')


NOT_IN_A_PLAN = ("show", "choices", "person")


def none_lost(args, plan: dict, was: dict) -> dict:
    """The plan with every answer its emails (`was`) showed before the new words: each stays as a line of its own or goes, as they say, and is asked about before any draft (issue 732)."""
    emails, asks = dict(plan["emails"]), []
    args.asked_names = {**{ep.bare(q["field"]): q for q in ep.of_design(plan)}, **(getattr(args, "asked_names", None) or {})}
    for use, before in was.items():
        kept, let = ({ep.bare(x) for x in told_of(option, use)} for option in (args.keep_answer, args.let_go))
        gone = ep.lost(before, emails[use])
        if stay := [(m, f"{in_words_of(args, m)} {{{{{m}}}}}") for m in gone if ep.bare(m) in kept]:
            emails[use] = {**emails[use], "body": ep.with_shown({**emails[use], "subject": "", "heading": ""}, stay, lambda text: bool(eb.CONTACT.search(eb.plain(text))))["body"]}
        asks += [(use, emailedit.ANSWER, m, "") for m in gone if ep.bare(m) not in kept | let]
    if asks:
        raise stay_or_go(args, asks)
    return {**plan, "emails": emails}


def every_list_as(emails: dict, way: str) -> dict:
    """These emails with several choices shown one way in each: --choices-as takes the place of what one email had of its own (issue 732: that one won, and nothing was said)."""
    return {**{u: {k: v for k, v in e.items() if k != "choices_as"} if u in eb.USES and isinstance(e, dict) else e for u, e in emails.items()}, "choices_as": way}


def plan_changed(args, plan: dict, every: list[str]) -> dict:
    """Emails somebody wrote in a plan, with the words, the lines and the recipients given since: the same options the emails of the short answers take (issue 732: they were taken and not used,
    so the same draft came back with the same question)."""
    emails = dict(plan.get("emails") or {})
    given = words_given(args, [u for u in emails if u in eb.USES and isinstance(emails[u], dict)], every)
    was = {u: emails[u] for u in given}
    for u, words in given.items():
        emails[u] = ep.with_words(emails[u], words, lambda text: bool(eb.CONTACT.search(eb.plain(text))))
    if args.staff_to and isinstance(emails.get("staff"), dict):
        emails["staff"] = {**{k: v for k, v in emails["staff"].items() if k != "to_later"}, "to": list(args.staff_to)}
    if args.choices_said:
        emails = every_list_as(emails, args.choices_said)
    return none_lost(args, {**plan, "emails": emails}, was) if emails else plan


def taken_in_a_plan(args, plans: list[dict]) -> list[str]:
    """The emails these plans have. Every option that changes the draft is used, or is said: none is passed over."""
    if passed := [f"--{k}" for k in NOT_IN_A_PLAN if getattr(args, k)]:
        args.show = args.choices = args.person = None
        remember(args)
        raise ToFix(f"{' and '.join(passed)}: these emails are written in a plan, so which answers they show is in it. Write the answer into the email's body there, as the page on the plan's format "
                    "says (emails-format.md), and run the command below as it is", "")
    there = {u for p in plans for u, e in (p.get("emails") or {}).items() if u in eb.USES and isinstance(e, dict)}
    for option in ("subject", "heading", "body", "add"):
        for use in {ep.for_email(x)[0] for x in getattr(args, option) or []} - {None} - there:
            raise ValueError(f"--{option} is for the {use} email, and this plan has none: {', '.join(sorted(there))}")
    if args.staff_to and "staff" not in there:
        raise ValueError(f"--staff-to is for the staff email, and this plan has none: {', '.join(sorted(there))}")
    return sorted(there)


def goes_to(staff: dict, whose: str) -> str:
    """Who gets the staff notice: as they said, or proposed from what the form says already. Never a question of its own (issue 724)."""
    to = [staff["to"]] if isinstance(staff.get("to"), str) else staff.get("to") or []
    return f"The staff notice goes to {', '.join(to)}{whose}" if to else NOBODY


def before_the_question(args, cb) -> tuple[dict | None, dict]:
    """The reads, then the build: (build.json's content, what was found). Every read that can be made at once is asked for at once."""
    reader, told = reader_of(cb, args), []
    if args.emails:
        plan, told = from_answers(args, cb, reader)
        if plan is None:
            return None, {}
        args.plans = [plan]
    plans = [eb.read_json(p, "plan") for p in args.plans]
    args.which = [(args.twins, args.record)] if args.emails and args.twins else []
    own = None if args.emails else its_own_form(args, cb, reader, plans)
    if not getattr(args, "staff_said", None):  # emails somebody wrote in a plan
        args.staff_said = {((plan.get("template") or {}).get("Name") or plan.get("slug"), e.get("name")): goes_to(e, "." if args.staff_to else f", as the plan of these emails has it{OTHER}") for plan in plans
                           if isinstance(e := (plan.get("emails") or {}).get("staff"), dict)}
    names = sorted({str(e.get("name")) for plan in plans for u, e in (plan.get("emails") or {}).items() if u in eb.USES and isinstance(e, dict) and e.get("name")})
    forms = [{"id": (plan.get("template") or {}).get("Id") or (plan.get("build") or {}).get("template_id"), "form_template": (plan.get("template") or {}).get("Name") or plan.get("slug")}
             for plan in plans]
    staffed = [p for p in plans if isinstance((p.get("emails") or {}).get("staff"), dict)]
    if not args.emails:
        args.flow_rows = flows_read(reader, True, bool(staffed))  # with the rest of them
    flows = args.flow_rows if staffed else ([], [])
    here, found = gather(args, cb, reader, plans)
    if here is not None and flows is not None:
        here["staff_flows"], here["submission_object"] = flows
        here["not_staff_notices"] = getattr(args, "not_a_notice", None) or []
        here["emails_there"] = {t["DeveloperName"]: {"Subject": t.get("Subject"), "HtmlValue": t.get("HtmlValue"), "Body": t.get("Body")} for t in [*(getattr(args, "its_own", None) or {}).values(), *(getattr(args, "copied", None) or {}).values()]}
    held = getattr(args, "seen", {}).get("form")
    held = own if held is None else held
    # the ones to make are read at once, the others the form names as soon as the form is read: each name once
    others = sorted({v for r in held or [] for _, v in named_on(r)} - set(names))
    # what the new ones would be called, just as it is: another email may be called that already, with its number or in words of the plan's own
    called = {e.get("label") or eb.default_label(str((p.get("template") or {}).get("Name") or ""), u, e["name"]) for p in plans for u, e in (p.get("emails") or {}).items()
              if u in eb.USES and u not in ep.SHARED and isinstance(e, dict) and e.get("name") and e["name"] not in {t["DeveloperName"] for t in (getattr(args, "its_own", None) or {}).values()}}  # one that is there keeps its name
    reads = getattr(args, "seen", {}).get("templates")
    if not reads:
        guess, likely = names_read(cb, reader, str(forms[0]["form_template"]), plans[0])
        reads = [guess, *([there_soql(more, whole=True)] if (more := uncovered({*names, *others}, read_for(guess)[0])) else [])] if cb.row_key(guess) in reader.saved else [there_soql(part, called=called if part is names else (), whole=True) for part in (names, others) if part]
    called = set(uncovered(called, [n for soql in reads for n in read_for(soql)[1]]))
    if more := uncovered({*names, *others}, sorted({n for soql in reads for n in read_for(soql)[0]})):  # a name given in this run, in place of one that is taken
        reads = [*reads, there_soql(more, called=called, whole=True)]
    elif called:
        reads = [*reads, there_soql([], called=called, whole=True)]
    there = [t for soql in reads for t in reader.ask(soql)]
    for r in held or [] if staffed and args.flow_rows is not None and not args.emails else []:
        if more := uncovered(sent_by(args, r["Name"], r["Id"]), [n for soql in reads for n in read_for(soql)[0]]):
            reads = [*reads, there_soql(more, whole=True)]
            there += reader.ask(reads[-1])
    own_ones = {e["name"] for plan in plans for u, e in (plan.get("emails") or {}).items() if u in eb.USES and u not in ep.SHARED and isinstance(e, dict) and e.get("name")}
    if not args.emails:
        refs_read(args, reader, names_read(cb, reader, str(forms[0]["form_template"]), plans[0])[1])  # the very read of the short answers, where there was one
    refs_read(args, reader, own_ones)
    if not args.emails and not staffed and any(may_change(t) and not uncovered([t["DeveloperName"]], own_ones) for t in there):
        args.flow_rows = flows_read(reader, True)
    args.ref_rows, args.there_names = ref_rows(cb, reader, args), {t["DeveloperName"].casefold() for t in there}
    found.update(form_rows=held or [], template_reads=reads, told=told, shared=getattr(args, "seen", {}).get("shared") or set())
    if not args.emails and not reader.needs:
        found["there"] = there
        if not args.renamed and in_the_org(args, plans, held or [], there):  # the org's own email of that form, whatever the plan calls it: built again under its name
            args.renamed = True
            return before_the_question(args, cb)
    if found["several"] and not args.no_list_field and all(cb.route_on(x) for x in (lf.ROUTE, lf.ACCESS, lf.ASSIGN)):
        import orgsets
        reader.ask(orgsets.taken_soql(lf.set_pairs(forms[0]["form_template"] or "Form")))
    if reader.needs:
        reads_out(args)
        return None, found
    logo = getattr(args, "seen", {}).get("logo")  # the form's own: used when any mail client can load it
    public = logo and any(a.get("IsVisibleByExternalUsers") and logo in (a["DeveloperName"], f"{a.get('NamespacePrefix')}__{a['DeveloperName']}") for a in here["assets"])
    if found["ask_them"] and (public or found["images"] != {logo}):  # no address is asked for a picture that cannot be used
        print(json.dumps({"ask_them": found["ask_them"], "next": f"ask it, and end the turn. On their answer: {again(args, '--instance-url <the address>')}. They cannot give it: {again(args, '--instance-url none')}"}, indent=1))
        return None, found
    if logo and not (public and here.get("instance_url")):
        plans[0]["assets"].pop("logo")
        ownfile.put(args.plans[0], plans[0])
        told.append(f"The form's logo ({logo}) is left out: " + ("it is not a Public Asset File in your org, and mail clients could not load it." if not public else "the org's address is not known."))
    folder = pathlib.Path(args.build_dir or pathlib.Path(args.plans[0]).resolve().parent / "emails")
    context_file = place(folder / "org.json", args)
    ownfile.put(context_file, here)
    flags = [x for k in ("catalog", "brand", "config", "source_dir") if getattr(args, k) for x in ("--" + k.replace("_", "-"), str(getattr(args, k)))]
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = eb.main(["build", *map(str, args.plans), "--org", str(context_file), "--out", str(folder), *flags, *(["--no-list-field"] if args.no_list_field else [])])
    if code:
        raise ToFix("the emails were not built, so nothing is asked:\n" + said.getvalue().strip())
    return eb.read_build(eb.summary_at(str(folder))), found


def in_the_org(args, plans: list[dict], rows: list[dict], there: list[dict]) -> bool:
    """Emails written in a plan, each under the name of the form's own that the org has: the one the form points to now (issue 762). Whether a plan was changed for it."""
    done = False
    for n, plan in enumerate(plans):
        ids = [str(i)[:15] for i in ((plan.get("template") or {}).get("Id"), (plan.get("build") or {}).get("template_id")) if i]
        name = str((plan.get("template") or {}).get("Name") or plan.get("slug"))
        row = next((r for r in rows if str(r["Id"])[:15] in ids), None) or next((r for r in rows if not ids and r["Name"] == name), None)
        emails = dict(plan.get("emails") or {})
        uses = [u for u in emails if u in eb.USES and u not in ep.SHARED and isinstance(emails[u], dict) and emails[u].get("name")]
        for u, t in (its_own_ones(args, uses, there, row, {u: emails[u]["name"] for u in uses}) if row else {}).items():
            if t["DeveloperName"].casefold() != emails[u]["name"].casefold():
                emails[u], done = {**emails[u], "name": t["DeveloperName"], "label": t["Name"]}, True
        if emails != (plan.get("emails") or {}):
            path = pathlib.Path(args.plans[n])
            args.plans[n] = str(path if path.name.startswith(pathlib.Path(ASKED).stem) else place(path.with_name(ASKED), args, [pathlib.Path(p).resolve() for p in args.plans]))
            ownfile.put(args.plans[n], {**plan, "emails": emails})
    return done


def by_name(there: list[dict], names) -> list[str]:
    """The names of the org's templates among these. Salesforce takes two spellings of one name, in capitals or not, for the same."""
    low = {str(n).casefold() for n in names}
    return sorted({t["DeveloperName"] for t in there if t["DeveloperName"].casefold() in low})


def flows_asked(reader) -> list[dict]:
    """The org's own flows that run after a record is saved, with the first of all reads."""
    return a_whole_one(reader, sf.FLOWS_SOQL, False, sf.listed)


def a_whole_one(reader, soql: str, tooling: bool, check) -> list:
    """The rows of one read of the flows. One that failed, is one page of several or has another shape is no answer, least of all "none": it is asked for again, by name."""
    cb = cc.chatbuild(SKILL_DIR)
    try:
        rows = reader.ask(soql, tooling)
        why = check(rows)[1] if cb.row_key(("tooling " if tooling else "") + soql) in reader.saved else ""
    except cb.BuildError as error:
        rows, why = [], str(error).split(". Say which read")[0]
    if not why:
        return rows
    why = f"What came back for this read is no whole answer ({why}), so whether the org has a staff notice for this form already is not known. Run it again: {soql}"
    if hasattr(reader, "again"):
        reader.again(soql, tooling, why)
        return []
    raise ValueError(why)


def flows_read(reader, ahead: bool = False, whole: bool = True) -> tuple[list[dict], list[dict]] | None:
    """(the org's own after-save flows, each that may start on a submission with its definition, the read of that object), for staffflow.decide; None while a read is missing.
    `ahead`: that object is read beside the flows, whatever their number, so their definitions are the second message and never the third. `whole` False: no definition is read."""
    before = len(reader.needs)
    flows = flows_asked(reader)
    about = a_whole_one(reader, sf.OBJECT_SOQL, False, lambda rows: orgread.whole(rows, sf.OBJECT_SOQL, ("DurableId", "QualifiedApiName"))) if ahead or sf.many(flows) else []
    if len(reader.needs) > before:
        return None
    rows = [{k: r.get(k) for k in ("ApiName", "Description", "IsActive", "ActiveVersionId", "LatestVersionId", "TriggerObjectOrEventId")} for r in flows]

    for r in sf.candidates(rows, sf.object_id(about)) if whole else ():
        found = a_whole_one(reader, sf.definition_soql(sf.version(r)), True, lambda rows, of=sf.version(r): sf.defined(rows, of))
        if found:
            r["Definition"] = {k: found[0][k] for k in ("Id", "Metadata")}  # with the Id it came with: emailbuild looks at it again
    if len(reader.needs) > before:
        return None
    return rows, about or None


def taken_soql(names: list[str]) -> str:
    return f"SELECT Id, {', '.join(RECORD)}, Body FROM EmailTemplate WHERE DeveloperName IN ({cc.quoted(sorted(names))})"


RESUMES = "Resume_Link"  # how the organization's one resume email ends (emailplan.ENDINGS): its name comes from the org's, which is not read yet


def there_soql(names, ending: str | None = None, called=(), whole: bool = False) -> str:
    """Which of these the org has, with no email's HTML: what the question rests on. A name with a % is every name like it.
    `called`: what the new ones would be called, to people. `whole`: with what each says, so one of this form's own is compared in the same read (issue 732: that was a third message)."""
    return (f"SELECT Id, Name, {', '.join(x for x in RECORD if x != 'Name') + ', Body' if whole else 'DeveloperName, ' + ', '.join(KIND)} FROM EmailTemplate WHERE "
            + " OR ".join(filter(None, [one_of("DeveloperName", [*names, *([f"%{ending}"] if ending else [])]), one_of("Name", called)])))


def one_of(column: str, names) -> str:
    """The condition that a column holds one of these names, or one like those with a % in them."""
    exact, like = sorted(n for n in names if "%" not in n), sorted(n for n in names if "%" in n)
    return " OR ".join([*([f"{column} IN ({cc.quoted(exact)})"] if exact else []), *(f"{column} LIKE {cc.quoted([n])}" for n in like)])


def any_number(name: str, ending: str) -> str:
    """Every name `ep.numbered` or `ep.labelled` gives this one, whatever the number, as a query asks for them: a form may have had its sixth copy, or its twelfth (issue 732).
    A long name is cut to make room for its number, so what is asked for then is all that starts the same."""
    stem = name.removesuffix(ending) if ending != ")" else name
    room, mark = 80 - 8 - len(ending), "_" if ending != ")" else " ("
    return f"{stem}{mark}%{ending}" if len(stem) <= room else f"{stem[:room].rstrip('_ ')}%{ending}"


SLOTS = [N + f for f in NAMES]


def refs_soql(names) -> str:
    """Every form of the org that names one of these templates, in any of the places a form names one: whose an email is turns on it, never on how it is called (issue 732)."""
    return f"SELECT Id, Name, {', '.join(SLOTS)} FROM {FORM_TEMPLATE} WHERE " + " OR ".join(one_of(slot, names) for slot in SLOTS)


def refs_read(args, reader, names, asked=()) -> None:
    """The forms that name one of these, each name asked for once. `asked`: names a read of this run asked for."""
    held = args.__dict__.setdefault("refs", [])
    if more := uncovered(names, [n for soql in held for n in read_for(soql)[0]]):
        held.append(refs_soql(more))
        reader.ask(held[-1])


def may_change(t: dict) -> bool:
    """Whether a template the org has may be one of a form's own: the shared resume email never is."""
    return all(t.get(k) == v for k, v in KIND.items()) and not t["DeveloperName"].endswith(RESUMES)


def ref_rows(cb, reader, args) -> list[dict]:
    """The forms those reads gave, each once."""
    return list({r["Id"]: r for soql in args.refs for r in reader.ask(soql)}.values())


def read_for(soql: str) -> tuple[list[str], list[str]]:
    """(the developer names a read of the templates, or of the forms that name them, asks for, the names people see)."""
    own, seen = [], []
    for column, said in re.findall(r"(?:^| OR )(\w+) (?:IN \(|LIKE )((?:'(?:[^'\\]|\\.)*'(?:, )?)+)", soql.partition(" WHERE ")[2]):
        (seen if column == "Name" else own).extend(re.sub(r"\\(.)", r"\1", n) for n in re.findall(r"'((?:[^'\\]|\\.)*)'", said))
    return own, seen


def likely_names(form: str, design: dict | None) -> list[str]:
    """The names this form's emails nearly always have, known before the form is read: its own, the ones its design draws and the ones it is saved with."""
    template, emails = (design or {}).get("template") or {}, (design or {}).get("emails") or {}
    own = {ep.apiname.make(form, ending=ep.ENDINGS[u]) for u in ("confirmation", "staff")}
    own |= {str(template[f]) for f in NAMES if template.get(f)} | {str(e["name"]) for u, e in emails.items() if u in eb.USES and isinstance(e, dict) and e.get("name")}
    # the free number is known in the same read, and each one there is: of a name the design has too, which may be another form's (issue 762)
    return sorted(own | {any_number(n, ending) for n in own for ending in ep.ENDINGS.values() if n.endswith(ending) and not n.endswith(RESUMES)})


def made_for(use: str, row: dict, text) -> str | None:
    """Whom a template's own mark says it was made for: "record" (this very form's), "name" (a form of this name), else None: no mark, or another form's."""
    uses, whom = eb.our_mark(text) or ((), "")
    if use not in uses:
        return None
    if whom.endswith(f" (record {str(row['Id'])[:15]})"):
        return "record"  # whatever the form was called then
    return "name" if whom == str(row["Name"]) else None


def is_its_own(args, use: str, t: dict, row: dict | None) -> bool:
    """Whether a template the org has is this very form's own, so new words change it in place (issue 732: a second copy was drafted beside it, and dropped). Two things, both of them:
    it has the mark of an email made here for this form (emailbuild.our_mark: the whole of its Description), and no other form names it and no other flow sends it. A name is no
    sign of anything: one somebody made by hand may have the very name this would give. A mark with a form's name alone, where several forms have the name, counts
    where this form is the one that uses it."""
    if not row or any(t.get(k) != v for k, v in KIND.items()):
        return False
    how = made_for(use, row, t.get("Description"))
    if not how or used_elsewhere(args, t, row):
        return False
    if how == "record" or not any(o["Id"] != row["Id"] and o["Name"] == row["Name"] for o in same_named(args, row)):
        return True
    name = t["DeveloperName"].casefold()
    return name in ({str(row.get(N + FIELD_OF[use]) or "").casefold()} if use in FIELD_OF else {x.casefold() for x in sent_by(args, str(row["Name"]), row["Id"])})


def same_named(args, row: dict) -> list[dict]:
    """The forms of this one's name that were read, this one with them."""
    return next((ones for ones, _ in [*(getattr(args, "which", None) or []), (getattr(args, "twins", None) or [], None)] if any(o["Id"] == row["Id"] for o in ones)), [])


def used_elsewhere(args, t: dict, row: dict) -> list[str]:
    """What else in the org uses this template, each as the question says it: any other form that names it in any place, and any flow on a submission that is not this form's own
    and has its name or its Id anywhere in it. What was not read counts as a use: nothing is changed on a guess."""
    name, record, out = t["DeveloperName"].casefold(), str(row["Id"])[:15], []
    if uncovered([t["DeveloperName"]], [n for soql in getattr(args, "refs", None) or [] for n in read_for(soql)[0]]):
        return ["which forms name it was not read"]
    for other in args.ref_rows:
        places = [ON_FORM[use] for use, held in named_on(other) if str(held).strip().casefold() == name]
        if places and str(other["Id"])[:15] != record:
            out.append(f"the form {other['Name']}{' (another one of that name)' if other['Name'] == row['Name'] else ''} names it for its {' and its '.join(places)}")
    if getattr(args, "flow_rows", None) is None:
        return [*out, "which flows send it was not read"]
    rows, about = args.flow_rows
    alone = not any(o["Name"].casefold() == str(row["Name"]).casefold() and str(o["Id"])[:15] != record for o in [*args.ref_rows, *(getattr(args, "twins", None) or []), *(x for ones, _ in getattr(args, "which", None) or [] for x in ones)])
    for flow in sf.candidates(sf.inventory(rows, about or None)[0], sf.object_id(about or None)):
        found = sf.definition(flow.get("Metadata"))
        if not found:
            out.append(f"what the flow {flow['ApiName']} sends was not read")
        elif sf.mentions(found, t["DeveloperName"], t["Id"]) and sf.says(found, str(row["Name"]), row["Id"])[0] not in ("mine", *(["by name"] if alone else [])):
            out.append(f"the flow {flow['ApiName']}, which is not this form's own, sends it")
    return list(dict.fromkeys(out))


def stays_as_it_is(args, use: str, there: list[dict], row: dict | None) -> list[str]:
    """One line for each email this form uses now that is not changed in place, with why: a new one is made beside it, and nobody has to guess what for (issue 732)."""
    if not row or use in ep.SHARED:
        return []
    now = {str(row.get(N + FIELD_OF[use]) or "").casefold()} if use in FIELD_OF else {x.casefold() for x in sent_by(args, str(row["Name"]), row["Id"])}
    base, out = ep.apiname.make(str(row["Name"]), ending=ep.ENDINGS.get(use, "")).casefold(), []
    for t in there:
        used, mine = t["DeveloperName"].casefold() in now, t["DeveloperName"].casefold() == base
        if not (used or mine) or is_its_own(args, use, t, row):
            continue
        why = used_elsewhere(args, t, row)
        marked = eb.our_mark(t.get("Description"))
        if not marked:
            why.insert(0, "its description is not one I write, so somebody made it, or changed it, by hand")
        elif not made_for(use, row, t.get("Description")):
            why.insert(0, f"its description says I made it as the {' and '.join(eb.USES[u]['what'].lower() for u in marked[0])} for {marked[1]}")
        out.append(f"  {t['Name']} ({t['DeveloperName']}) is not changed: {'; '.join(why) or 'several forms have this name, and nothing says which of them it is for'}.")
    return out


def sent_by(args, form: str, record: str) -> list[str]:
    """The email templates the org's own flows for this form send now."""
    rows, about = getattr(args, "flow_rows", None) or ([], [])
    about = about or None
    return sf.sends(form, record, sf.inventory(rows, about)[0], sf.object_id(about))


def sent_now(args, use: str, row: dict) -> list[str]:
    """The emails this form sends today, by the name it has for this one or by its flows."""
    return [x for x in ([str(row.get(N + FIELD_OF[use]) or "")] if use in FIELD_OF else sent_by(args, str(row["Name"]), row["Id"])) if x]


def asked_in_one(args, use: str, given: dict, drawn: set) -> bool:
    """Whether anything was asked for in this email, by any option there is for it. What a new one shows, where the design draws it, is no change to the one there is: it is drawn, and the question
    lists all that goes with the other (replaced)."""
    if any(of in (None, use) for of, _, _ in changes_said(args)) or set(given.get(use) or {}) - {"name"}:
        return True
    return use not in drawn and bool(told_of([*(args.show or []), *(args.choices or [])], use) or use != "staff" and args.contact)


def to_copy(args, uses, there: list[dict], row: dict, given: dict, drawn: set) -> dict:
    """{email: the template this form sends today, which is not its own}: whatever is asked for in "the confirmation" is a change to that one, made in a copy of it that is this form's
    (issue 762: an older email the form no longer named was changed, and the form was given it back; and with a saved design, a new subject alone took all its words out). Only --redraw draws from
    the design. A copy that is there and that nothing uses, since the form was never given it, is the one (args.reused): no second one is made."""
    out = {}
    for use in (u for u in uses if u not in ep.SHARED and u not in args.its_own):
        now = {x.casefold() for x in sent_now(args, use, row)}
        held = [t for t in there if t["DeveloperName"].casefold() in now and may_change(t) and str(t.get("HtmlValue") or "").strip()]
        if asked_in_one(args, use, given, drawn) and len(held) == 1:
            out[use] = held[0]
            names = {x.casefold() for r in args.ref_rows for _, x in named_on(r)} | {x.casefold() for x in sent_by(args, str(row["Name"]), row["Id"])}
            left = [t for t in there if t["DeveloperName"].casefold() not in now | names and is_its_own(args, use, t, row) and emailedit.alike_ones(t, held[0])]
            if left and not (given.get(use) or {}).get("name"):
                args.reused[use] = left[0]
    return out


def replaced(args, t: dict, record: dict, there: list[dict], rows: list[dict]) -> list[tuple[dict, list[str]]]:
    """[(an email a form sends today that this new one takes the place of, and is no copy of; the lines that say so, with all of it that goes)]."""
    out = []
    for use, row in ((u, r) for u in t["uses"] if u not in ep.SHARED for r in rows if r["Name"] in t["forms"]):
        for name in sent_now(args, use, row):
            if name.casefold() != t["name"].casefold() and (now := next((x for x in there if x["DeveloperName"].casefold() == name.casefold()), None)) and (goes := emailgate.goes(now, record)):
                out.append((now, [f"  It is a new email and no copy of {now.get('Name')} ({name}), which the form sends today: what that one says is replaced. What goes:", *(f"    {x}" for x in goes)]))
    return out


def its_own_ones(args, uses, there: list[dict], row: dict, drawn: dict | None = None) -> dict:
    """{email: this form's own template that the org has}: the one it names or its flow sends now, then the one its design names (`drawn`), then by name. Where the
    form sends another today, none: an older one it no longer uses is not changed. The design may be a copy of another
    form's, with that one's names in it: which email is meant is what the org says (issue 762)."""
    out = {}
    for use in uses:
        first = [*sent_now(args, use, row), str((drawn or {}).get(use) or "")]
        now = {x.casefold() for x in sent_now(args, use, row)}
        used = [t for t in there if t["DeveloperName"].casefold() in now]
        mine = sorted((t for t in (used or there) if is_its_own(args, use, t, row)), key=lambda t: (next((n for n, x in enumerate(first) if x.casefold() == t["DeveloperName"].casefold()), 99), t["DeveloperName"]))
        if mine and use not in ep.SHARED:
            out[use] = mine[0]
    return out


def told_from_others(args, plan: dict) -> dict:
    """The plan with the numbers its emails need to be told from others: a name the org has already, or another form with this form's name (issue 732).
    args.marks: {(the form's record, or "" where any form has it, a name as it was written): (its number, whether the developer name takes it too)}, so two
    records of one name in one build never have one number."""
    marks, was = args.__dict__.setdefault("marks", {}), args.__dict__.setdefault("was", {})
    form, k = str((plan.get("template") or {}).get("Name") or ""), place_among(args)
    emails = dict(plan.get("emails") or {})
    for use in [u for u in emails if u in eb.USES and isinstance(emails[u], dict) and emails[u].get("name")]:
        name = emails[use]["name"]
        if (own := {**(getattr(args, "reused", None) or {}), **(getattr(args, "its_own", None) or {})}.get(use)) and own["DeveloperName"].casefold() == name.casefold():  # the org's, changed in place: its names stay
            emails[use] = {**emails[use], "name": own["DeveloperName"], "label": own["Name"], **({"mark": args.record[:15]} if k and use == "staff" else {})}
            continue
        key = (args.record, name) if k and use not in ep.SHARED else ("", name)
        if key[0]:
            marks.setdefault(key, (k, name == ep.apiname.make(form, ending=ep.ENDINGS.get(use, "")) or shares(args, key)))
            emails[use] = {**emails[use], **({"mark": args.record[:15]} if use == "staff" else {})}
        if key in marks:
            number, own = marks[key]
            now = ep.numbered(name, number) if own else name
            was[now] = key
            emails[use] = {**emails[use], "name": now, "label": ep.labelled(emails[use].get("label") or eb.default_label(form, use, name), number)}
    return {**plan, "emails": emails}


def shares(args, key: tuple) -> bool:
    """Whether another record of this build has an email by the same name."""
    return any(name == key[1] and record and record != key[0] for record, name in args.marks)


def next_number(args, key: tuple, own: bool) -> tuple[int, bool]:
    """The next number no other record of this build has for that name."""
    number, had = args.marks.get(key, (1, False))
    others = {n for (record, name), (n, _) in args.marks.items() if name == key[1] and record != key[0]}
    taken = (getattr(args, "there_names", None) or set()) | named_elsewhere(args, key[0])
    number += 1
    while number in others or (own or had) and ep.numbered(key[1], number).casefold() in taken:  # each one the org has is known: the first free one, however many there are
        number += 1
    return number, own or had


def named_elsewhere(args, record: str = "") -> set[str]:
    """Every name another form has for an email of its own, there or not: a new email never takes one, or that form would send it (issue 762)."""
    mine = str(record or getattr(args, "record", None) or "")[:15]
    return {str(held).strip().casefold() for row in getattr(args, "ref_rows", None) or [] if str(row["Id"])[:15] != mine for _, held in named_on(row)}


def names_read(cb, reader, form: str, design: dict | None) -> tuple[str, list[str]]:
    """(the read of the templates by their likely names, those names): the very one that was made already, when a design or a plan came after it."""
    bare = {k: v for k, v in (design or {}).items() if k != "emails"}
    ways = [likely_names(form, d) for d in (design, bare, None)]
    called = [x for u in ("confirmation", "staff") for label in [eb.default_label(form, u, "")] for x in (label, any_number(label, ")"))]
    likely = next((x for x in ways if cb.row_key(there_soql(x, RESUMES, called, True)) in reader.saved), ways[0])
    return there_soql(likely, RESUMES, called, True), likely


def uncovered(names, asked: list[str]) -> list[str]:
    """The names no read asked for, by themselves or by a name like them. Salesforce takes two spellings of one name, in capitals or not, for the same."""
    exact, like = {n.casefold() for n in asked}, [re.compile(re.escape(n).replace("%", ".*"), re.I | re.S) for n in asked if "%" in n]
    return sorted({n for n in names if n.casefold() not in exact and not any(p.fullmatch(n) for p in like)})


FORM_MORE = [*ep.WORDS, "Stages_Mode__c", "Allow_Save_Progress__c", "Logo_Override__c", "Form_Banner_Image_URL__c", "CreatedDate"]


def form_soql(form: str) -> str:
    """The one read of a form, everything of it these emails need."""
    return forms_soql([{"form_template": form}], FORM_MORE)


def held_form(cb, reader, form, args) -> dict | None:
    """The form's row where that read was made already; it asks for nothing."""
    key = cb.row_key(form_soql(str(form)))
    return which_of(args, orgread.read(cb, reader.saved[key], form_soql(form)), form) if key in reader.saved else None


NO_FORM = ("no Form Template is named {form} in this org: ask them which name the form has there, or whether it is still to be built (its emails come after it). Never give a name in its "
           "place that is not the form's own. Once it is there, run this with --fresh and no --rows")
NO_RECORD = "this org has no Form Template with the Id {id}. Ask them which form they mean"
WHOSE = " (the sections whose Form_Template__c is {id} alone)"
NEWEST = " (where the sections are of more than one Form_Template__c, two forms have this name: the first one's alone, the newest)"


def which_of(args, rows: list[dict], form) -> dict | None:
    """The one form record these emails are for. Where several have the name: the Id they gave, else the record of the design they gave, else the newest, and
    the question says which and lists the others (args.twins, the oldest first). Never a stop, and nobody is asked to rename a form (issue 732)."""
    args.twins = sorted(rows, key=lambda r: (str(r.get("CreatedDate") or ""), r["Id"])) if len(rows) > 1 else []
    if args.form_id:
        one = next((r for r in rows if str(r["Id"])[:15] == args.form_id[:15]), None)
        if rows and not one:
            raise ToFix(f"no Form Template named {form} has the Id {args.form_id} in this org. " + " ".join(f"{r['Name']}: {r['Id']}, {made_on(r)}." for r in rows) + " Ask them which one they mean, by when it was made, and give its Id")
        return one
    if not args.twins:
        return rows[0] if rows else None
    given, ids = args.design or next(iter(args.plans), None), set()
    if given:
        with contextlib.suppress(eb.InputError, OSError, ValueError):
            ids = record_of(eb.read_json(given, "design"))[1]
    return next((r for r in args.twins if str(r["Id"])[:15] in ids), args.twins[-1])


def place_among(args) -> int:
    """This form's number among those with its name, the oldest 1; 0 where it is the only one."""
    twins = getattr(args, "twins", None) or []
    return next((n for n, r in enumerate(twins, 1) if r["Id"] == args.record), 0)


def made_on(row: dict) -> str:
    at = re.match(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", str(row.get("CreatedDate") or ""))
    return f"made on {at[1]} at {at[2]} UTC" if at else "made on a date I could not read"


def which_lines(args) -> tuple[list[str], list[dict]]:
    """(what the question says where several forms have this name, the same for the chat, with each Id)."""
    lines, all_said, drawn = [], [], []
    with contextlib.suppress(ToFix, ValueError, OSError):
        drawn = [p for p, *_ in from_canvas(args)[0]]

    def words(x):
        return ", ".join(filter(None, [f"the one {x['made']}", x["emails"], x["canvas"]]))
    for twins, record in getattr(args, "which", None) or []:
        if any(x["id"] == record for x in all_said):
            continue
        all_of = {r for ones, r in args.which if {x["Id"] for x in ones} == {x["Id"] for x in twins}}  # several of them in one build
        said = the_ones(twins, all_of, drawn)
        mine, others = [x for x in said if x["this_one"]], [x for x in said if not x["this_one"]]
        newest = " (the newest)" if mine == said[:1] else ""
        all_said += said
        lines.append(f"{len(said)} forms are named {twins[0]['Name']}. All of this is for {', and for '.join(map(words, mine))}{newest}. "
                     + (f"Not touched: {'; '.join(map(words, others))}. If you mean another one, say which, and I draft it for that one. " if others else "") + "No form has to be renamed.")
    return lines, all_said


def told(args, row: dict) -> str:
    """The form's name, with when it was made where another one has it too."""
    one = next((x for twins, _ in getattr(args, "which", None) or [] for x in twins if x["Id"][:15] == str(row.get("Id"))[:15]), None)
    return f"{one['Name']}, {made_on(one)}," if one else row["Name"]


def the_ones(twins: list[dict], records: set, drawn: list[dict]) -> list[dict]:
    """The forms of one name, the newest first, each with what tells it from the others."""
    said = []
    for r in reversed(twins):
        emails = [ON_FORM[u] for u, _ in named_on(r)]
        said.append({"id": r["Id"], "created": str(r.get("CreatedDate") or ""), "made": made_on(r), "emails": f"it names a {' and a '.join(emails)} already" if emails else "it names no emails yet",
                     "canvas": "its review canvas is in this account" if any(str(r["Id"])[:15] in record_of(p)[1] for p in drawn) else None, "this_one": r["Id"] in records})
    return said


def its_own_form(args, cb, reader, plans: list[dict]) -> list[dict] | None:
    """Emails somebody wrote in a plan: each plan's form as a record of this org, read with every other form of its name; None while that read is missing. A plan
    that had only a name gets the record's Id, in a copy. A name the org does not have is a stop: nothing is drafted for a form nobody could find."""
    if args.form_id and len(plans) > 1:
        raise ValueError("--form-id says which form one plan is of: give one plan with it, or put each form's Id in its plan (template.Id)")
    every = taken_in_a_plan(args, plans)
    names = [str((p.get("template") or {}).get("Name") or p.get("slug")) for p in plans]
    ids = [args.form_id or next(iter(sorted(filter(None, ((p.get("template") or {}).get("Id"), (p.get("build") or {}).get("template_id"))), key=len, reverse=True)), None) for p in plans]
    if len(plans) == 1 and (key := cb.row_key(form_soql(names[0]))) in reader.saved and (kept := orgread.read(cb, reader.saved[key], form_soql(names[0]))) and (
            not ids[0] or any(str(r["Id"])[:15] == str(ids[0])[:15] for r in kept)):
        found = kept  # read for these very emails, before their plan was changed by hand: never a second time
    else:
        before = len(reader.needs)
        found = reader.ask(forms_soql([*({"id": i} for i in ids if i), *({"form_template": n} for n in names)], ["CreatedDate"]))
        if len(reader.needs) > before:
            return None
    out = []
    for n, (plan, name, own) in enumerate(zip(plans, names, ids)):
        row = next((r for r in found if own and str(r["Id"])[:15] == str(own)[:15]), None)
        if args.form_id and not row:
            raise ToFix(NO_RECORD.format(id=args.form_id))
        alike = [r for r in found if r["Name"] == (row or {"Name": name})["Name"]]
        if own and not row and alike:  # a plan made for another org: said in the question, as it is
            alike = []
        elif not alike:
            reader.forget()
            raise ToFix(NO_FORM.format(form=name))
        args.twins = sorted(alike, key=lambda r: (str(r.get("CreatedDate") or ""), r["Id"])) if len(alike) > 1 else []
        row = row or (alike[-1] if len(alike) == 1 else args.twins[-1] if alike else None)
        args.record = row["Id"] if row else None
        now = plan if not row or own and not args.form_id else {**plan, "template": {**(plan.get("template") or {}), "Id": row["Id"]}}
        if not args.renamed:  # each of these once: the plan has them already where it is built again under the org's names
            now = without_blanks(args, plan_changed(args, now, every))
            now = told_from_others(args, now) if args.twins or args.marks else now
        if row:
            out.append(row)
        if now != plan:  # whatever was added to it, its record first of all: the build has only the plan to go by
            path = pathlib.Path(args.plans[n])
            plans[n], args.plans[n] = now, str(place(path.with_name(ASKED), args, [pathlib.Path(p).resolve() for p in args.plans]))
            ownfile.put(args.plans[n], now)
        args.which = [*getattr(args, "which", []), *([(args.twins, args.record)] if args.twins else [])]
    return out


ONE_FOR_ALL = ("a resume email shows no answers: it is one email for every form of the organization, so it cannot name a question of this one. "
               "Answers go in the confirmation or the staff notice (confirmation:<question>, staff:<question>). Take this one out, and tell them so")


def every_answer(args) -> bool:
    return any(ep.for_email(x)[1].strip().lower() == EVERY for k in ("show", "choices") for x in getattr(args, k, None) or [])


def asked_for(texts, known: list[dict], uses: list[str], listed: bool = False) -> tuple[list[dict], list[str]]:
    """emailplan.wanted, with the emails each answer is for ("staff:Bed size"): one with none named is in the confirmation and the staff notice."""
    out, lost = {}, []
    if texts and set(uses) <= set(ep.SHARED):
        raise ValueError(f"{texts[0]!r} has no email to be in: {ONE_FOR_ALL}")
    for text in texts or []:
        use, what = ep.for_email(text)
        if use in ep.SHARED:
            raise ValueError(f"{text!r} is for the {use} email, and {ONE_FOR_ALL}")
        if use and use not in uses:
            raise ValueError(f"{text!r} is for the {use} email, and --emails does not name it: {', '.join(uses)}")
        every = what.strip().lower() == EVERY  # always every answer: a question labelled "All" is asked for by its field
        found, no = ([{**q, "every": True} for q in known if not q.get("no_words") and (q["several"] or not listed)], [] if known else [text]) if every else ep.wanted([what], known)
        lost += [text] if no else []  # with the email it is for: what takes its place is for the same one
        for q in found:
            before = out.get(q["field"])
            into = (before["in"] | {use} if before["in"] and use else set()) if before else ({use} if use else set())
            out[q["field"]] = {**q, "in": into}
    return list(out.values()), lost


FIND = ("The form's saved design first, once: list this account's artifacts. A design canvas named {form}, or nearly: read its project/ftk-settings.json and project/plan.json by "
        "their paths, in one step, and save each exactly as it came into _canvas/, one file for each read. A canvas of several forms has no plan.json: read every "
        "plan-<slug>.json its ftk-settings.json lists under plans, and save each under that name (more than one such canvas: _canvas/1/, _canvas/2/). There is none: --canvas none")
FIND_NEXT = "one message for the design and all the reads. Save each read's answer whole under its key in answers.json, then run this (with --canvas none when there is no design): {again}"
READ_NEXT = ("send every one of `reads` in one message, as parallel tool calls: they are all there are now. Save each whole answer under its key in answers.json (one the chat saved in a file of its own: "
             "--row <its key>=<that file> instead), then run exactly this, once, with every answer: ")


ONE_LIST = re.compile(r"^(.* )([\w.]+) IN \(([^()]*)\)$")


def inputs(args) -> list[pathlib.Path]:
    """Every file this run was given to read."""
    named = [*(getattr(args, "plans", None) or []), *(getattr(args, k, None) for k in ("build", "file", "design", "brand", "rows", "catalog", "config", "answers")),
             getattr(args, "words", None) if args.change in ("all", "start") else None, *(one_row(x)[1] for x in getattr(args, "row", None) or [])]
    return [pathlib.Path(p).resolve() for p in named if p]


def place(path, args, used=(), fits=lambda at: True) -> pathlib.Path:
    """Where a file this script names itself goes: never over one it was given, nor over one that is there, unless that is its own as it wrote it (ownfile) and `fits`."""
    first = at = pathlib.Path(path)
    n = 1
    while at.resolve() in inputs(args) or at in used or not ownfile.free(at) or ownfile.ours(at) and not fits(at):
        n += 1
        at = first.with_name(f"{first.stem}-{n}{first.suffix}")
    return at


def holds(*keys):
    """Whether a file is a JSON object with all of these."""
    def ours(at: pathlib.Path) -> bool:
        try:
            said = json.loads(at.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return isinstance(said, dict) and all(k in said for k in keys)
    return ours




ONCE = ("each read once: what it gave counts however the chat shows it, so write it down from there, and never run a read again to have it in a file. An answer the chat saved in a file of "
        "its own goes in as it is: --row <its key>=<that file>, for each. Some of them are enough: the next run prints only what is still missing")


def given_rows(args) -> dict:
    """Every answer this run was given: --rows, and --row for one the chat has in a file of its own (issue 732: five reads were run again only to have them in files).
    They are put together here and in no file."""
    rows = savedanswers.saved(args.rows) if args.rows else {}
    for text in getattr(args, "row", None) or []:
        key, file = one_row(text)
        rows[key] = json.loads(file.read_text(encoding="utf-8"))
    return rows


def one_row(text: str) -> tuple[str, pathlib.Path]:
    key, _, file = (x.strip() for x in str(text).partition("="))
    if key == "org" and file:  # which org this is, read before the first command: never a second time (issue 762)
        return cc.chatbuild(SKILL_DIR).row_key(cc.chatbuild(SKILL_DIR).ORGANIZATION), pathlib.Path(file).expanduser()
    if not re.fullmatch(r"r\w{4,}", key) or not file:
        raise ValueError(f"--row takes a read's key and the file its answer is in, such as r12345678=answer.json, not {text!r}")
    return key, pathlib.Path(file).expanduser()


def reader_of(cb, args):
    """The saved answers, with one thing more than chatbuild's reader: a read whose names were all in an earlier one of the same kind is answered
    from that one. The queries of this file are kept beside it (issue 724: an email changed before the question had its form and fields read again)."""
    kept = place(pathlib.Path(args.out).with_name(pathlib.Path(args.out).stem + "-queries.json"), args, fits=holds(QUERIES))
    given = given_rows(args)  # a second pass of this run reads what it was given again, and what is kept
    if getattr(args, "fresh", False) and not getattr(args, "fresh_on", False):
        args.fresh_on = True
        if not fresh_goes_on(cb, kept, args):
            given, args.rows, args.row = {}, None, None
            for path in kept_files(kept.parent):  # whatever was read before, in any file of this connector, is not used again
                said = json.loads(path.read_text(encoding="utf-8"))
                if path.resolve() not in inputs(args) and not (said.get("connector") and args.connector and said["connector"] != args.connector):
                    ownfile.put(path, {**said, "since": None, "answers": {}, "at": {}, "fresh": False})
            ownfile.put(kept, {QUERIES: [], "connector": args.connector, "org": None, "since": time.time(), "answers": {}, "first": first_in(kept.parent), "fresh": True})
    stale = {k: v for p in kept_files(kept.parent) for k, v in (json.loads(p.read_text(encoding="utf-8")).get("stale") or {}).items()}
    if old := [k for k, v in given.items() if stale.get(k) == digest_of(v)]:  # from before the last change, in a file of answers the chat went on with
        given = {k: v for k, v in given.items() if k not in old}
    asked = {k: at for k, at in heldanswers.asked_in(kept.parent).items() if k not in given}
    first = heldanswers.first_seen(cb, kept, args, given, dict(map(one_row, getattr(args, "row", None) or [])))
    before, stored, when = heldanswers.answers_kept(cb, kept, args, given, inputs(args))
    good = {k: v for k, v in given.items() if answered(cb, v)}
    when = {**when, **{k: time.time() for k in good if k not in stored or stored[k] != good[k]}}
    stored = {**stored, **good}
    args.held_rows = {**stored, **given}

    class Held(orgread.reader(cb)):
        def held(self, soql: str, tooling: bool = False) -> list[dict] | None:
            """These rows where a read already made has them; it asks for nothing."""
            name = ("tooling " if tooling else "") + soql
            this = ONE_LIST.match(soql)
            if cb.row_key(name) in self.saved:
                return super().ask(soql, tooling)
            if this:
                wanted = set(re.findall(r"'([^']*)'", this[3]))
                for earlier, tooled in before:
                    that = ONE_LIST.match(str(earlier))
                    key = cb.row_key(("tooling " if tooled else "") + str(earlier))
                    if that and bool(tooled) == tooling and that[1] == this[1] and that[2] == this[2] and key in self.saved and wanted <= set(re.findall(r"'([^']*)'", that[3])):
                        return [r for r in orgread.read(cb, self.saved[key], str(earlier)) if in_row(r, this[2]) in wanted]
            return None

        def held_names(self, asks, names: set) -> tuple[list[dict], set]:
            """(the rows of these names that the reads made already have, the names none of them asked for). `asks(names)`: the Tooling query."""
            this, rows, left = ONE_LIST.match(asks(["x"])), [], set(names)
            for earlier, tooled in before:
                that, key = ONE_LIST.match(str(earlier)), cb.row_key("tooling " + str(earlier))
                if that and tooled and that[1] == this[1] and that[2] == this[2] and key in self.saved:
                    got = left & set(re.findall(r"'([^']*)'", that[3]))
                    rows += [r for r in orgread.read(cb, self.saved[key], str(earlier)) if in_row(r, this[2]) in got] if got else []
                    left -= got
            return rows, left

        def ask(self, soql: str, tooling: bool = False) -> list[dict]:
            rows = self.held(soql, tooling)
            return super().ask(soql, tooling) if rows is None else rows

        def again(self, soql: str, tooling: bool, why: str) -> None:
            """An answer that is none: it is dropped from what is held, and the very read is asked for once more."""
            key = cb.row_key(("tooling " if tooling else "") + soql)
            for held in (self.saved, stored, args.held_rows):
                held.pop(key, None)
            self.owed = [*getattr(self, "owed", []), why]
            super().ask(soql, tooling)

        def keep(self) -> None:
            new = [[n["soql"], bool(n.get("tooling"))] for n in self.needs if n.get("soql")]
            ownfile.put(kept, {QUERIES: [*before, *(x for x in new if x not in before)], "connector": args.connector, "org": org_in(cb, stored), "since": min(when.values(), default=time.time()), "answers": stored, "at": when, "first": first, "asked": {**{n["key"]: time.time() for n in self.needs if n.get("key")}, **asked}, "stale": {k: v for k, v in stale.items() if k not in {n.get("key") for n in self.needs}},
                            "fresh": bool(getattr(args, "fresh", False))})

        def settled_now(self) -> None:
            """There is a question: a --fresh after this one starts over."""
            if kept.exists():
                ownfile.put(kept, {**json.loads(kept.read_text(encoding="utf-8")), "fresh": False})

        def forget(self) -> None:
            """The next run reads the org again."""
            if kept.exists():
                ownfile.put(kept, {QUERIES: before, "connector": args.connector, "org": None, "since": None, "answers": {}, "first": first, "stale": stale})
    held = Held(cc.saved(args))
    if given:
        held.keep()
    held.skills_wanted = to_look_up(cb, args) if not held.saved else []
    held.when = {k: min(when[k], first.get(mark_of(cb, k, v), when[k])) for k, v in stored.items()}  # how old what the question rests on is: never from when it was handed in again
    args.reader = held
    return held




HOW_TO_FIND = ("Headless 360 only, once, beside the reads: each discover, then the describe calls after it, until one names them. "
               "Then add --skills <kind>=<its sor_id>, with commas, so every request after the yes is printed whole. Another connector needs none")


def reads_out(args, fix: ToFix | None = None, **more) -> None:
    """Every read that can be made now, and the very command that comes after them. `fix`: what to put right in that command, known already."""
    reader = args.reader
    reader.keep()
    more = {**({"to_fix": str(fix)} if fix else {}), "next": READ_NEXT + again(args, *(fix.more if fix else ()), ROWS)
            + (". Put to_fix right in it from what the person said; what only they know, ask them in one question and end the turn" if fix else ""), **more}
    if reader.skills_wanted:
        more = {**more, "find": reader.skills_wanted, "how_to_find": HOW_TO_FIND}
    if owed := getattr(reader, "owed", None):
        more = {**more, "read_again": owed}
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        cc.print_reads(reader)
    print(json.dumps({"say_first": [cc.siblings.version_line()], **json.loads(said.getvalue()), "each_once": ONCE, **more}, indent=1, ensure_ascii=False))


CALLED = {eb.USES[use]["field"]: use for use in eb.FIELD_LABELS}
FIELD_OF = {use: field for field, use in CALLED.items()}
WITHOUT = {"confirmation": "so no confirmation can go out", "saved": "so Flow Tool Kit's built-in email goes instead", "resume": "so Flow Tool Kit's built-in email goes instead"}
ON_FORM = {"confirmation": "confirmation", "saved": "Save Progress email", "resume": "resume link email", "start": "start invitation"}


def named_on(row: dict) -> list[tuple[str, str]]:
    """[(which email, the template the form names for it)]"""
    return [(use, row[N + field]) for field, use in CALLED.items() if row.get(N + field)]


def missing_lines(rows: list[dict], there: list[dict], making, becomes: dict | None = None) -> tuple[list[str], list[str]]:
    """(one line for each email a form names that the org does not have, one line for each with the result: there now, or still missing).
    `becomes` is {the form's Id: what changes on it}: the result is of what the form names after that."""
    have, now, after = {t["DeveloperName"] for t in there if all(t.get(k) == v for k, v in KIND.items())}, [], []
    for row in rows:
        for use, name in named_on(row):
            if name in have:
                continue
            says = f"The form {row['Name']} names {name} for its {ON_FORM[use]}"
            new = ((becomes or {}).get(row["Id"]) or {}).get(N + FIELD_OF[use])
            if new and new != name:
                now.append(f"{says}, and your org has no such template on Form Submission: {new} takes its place here.")
                after.append(f"The form {row['Name']} names {new} for its {ON_FORM[use]} now, in place of {name}, which your org does not have.")
                continue
            now.append(f"{says}, and your org has no such template on Form Submission" + (": it is one of those I would make here." if name in making else f", {WITHOUT[use]}." if use in WITHOUT else "."))
            after.append(f"{says}: " + ("it is in your org now." if name in making else "it is still not in your org" + (f", {WITHOUT[use]}." if use in WITHOUT else ".")))
    return now, after


def forms_soql(forms: list[dict], more=()) -> str:
    """The Form Templates these emails are for: the fields that name an email, what turns each on, and whether a submission is converted."""
    ids, names = sorted({str(f["id"]) for f in forms if f.get("id")}), sorted({str(f["form_template"]) for f in forms if not f.get("id")})
    where = " OR ".join([*([f"Id IN ({cc.quoted(ids)})"] if ids else []), *([f"Name IN ({cc.quoted(names)})"] if names else [])])
    fields = sorted({N + f for pair in NAMES.items() for f in pair if f} | {CONVERSION} | {f if f == "CreatedDate" else N + f for f in more})
    return f"SELECT Id, Name, {', '.join(fields)} FROM {FORM_TEMPLATE} WHERE {where}"


NEEDS_ADDRESS = ("The button in a resume email leads to the form's web address (Web Form URL on the Form Template), so the form needs one before anybody gets that email. "
                 "Whether it has one was not read here.")


def shows(t: dict) -> list[str]:
    """The answers an email shows, as the reply names them: what was asked for this one, and nothing else, is seen at a glance."""
    asks = {**dict(ep.CONTACT_ASKS), "Name": "Submission number"}
    return [asks.get(ep.bare(m)) or eb.lh.label_for(m) for m in dict.fromkeys(MERGE.findall(t["record"]["Subject"] + t["record"]["HtmlValue"])) if ep.bare(m) != "Internal_Resume_Link__c"]


def words(t: dict) -> str:
    """What the email says, each merged answer by its label: read here, so its page is not searched for it (issue 732: that search was shown as a failed step)."""
    return MERGE.sub(lambda m: f"[{eb.lh.label_for(m[1])}]", eb.plain(re.sub(r"<(style|title)\b.*?</\1>|<!--.*?-->", " ", t["record"]["HtmlValue"], flags=re.S | re.I)))


def subject(t: dict) -> str:
    """A subject as a person reads it: each merged answer by its label."""
    return MERGE.sub(lambda m: f"[{eb.lh.label_for(m[1])}]", t["record"]["Subject"])


DIFFERS = "    "  # before each line of what changes in an email the org has


def spelled_so(piece: str, markup: str) -> str:
    """A piece with its merges named as the email that is sent names them (own_names)."""
    have = {ep.bare(m): m for m in MERGE.findall(markup)}
    return MERGE.sub(lambda m: "{{{%s.%s}}}" % (eb.SUBMISSION, have.get(ep.bare(m[1]), m[1])), piece)


def by_label(text: str) -> str:
    return MERGE.sub(lambda m: f"[{eb.lh.label_for(m[1])}]", text)


NOT_SEEN = ("  No other form names an email I change here, and no other flow on a submission sends it. Not read: a campaign that names it, an email alert, any other kind of flow, or code.")


def not_made_there(args, uses) -> str:
    """What was asked for in an email that is every form's: it is not made, and that is said (issue 762)."""
    asked = [f"\"{old}\" to \"{new}\"" if new else f"\"{old}\" taken out" for of, old, new in changes_said(args) if of in uses or of is None and set((args.emails or "").split(",")) <= set(ep.SHARED)]
    asked += [f"{what}: \"{x}\"" for k, what in (("subject", "the subject"), ("heading", "the heading"), ("body", "a paragraph"), ("add", "a line")) for of, x in map(ep.for_email, getattr(args, k) or []) if of in uses]
    return f" What you asked for in it is NOT made, because every form of the organization uses it: {'; '.join(asked)}." if asked else ""


def also_there(args, t: dict, uses, row: dict) -> list[str]:
    """Where else this very form uses an email that changes."""
    name = t["DeveloperName"].casefold()
    more = [ON_FORM[u] for u, held in named_on(row) if u not in uses and str(held).casefold() == name]
    more += ["staff notice"] if "staff" not in uses and name in {x.casefold() for x in sent_by(args, str(row["Name"]), row["Id"])} else []
    return [f"  The form uses it for its {' and its '.join(more)} too, so that changes with it."] if more else []


def with_only(row: dict, soql: str) -> dict:
    """A row with the columns of this query alone, as that query gives it back."""
    columns = {"attributes", *re.findall(r"\w+", soql.split(" FROM ")[0])}
    return {k: v for k, v in row.items() if k in columns}


def everything(args, summary: dict, found: dict, read, org, cb) -> dict:
    """Every change these emails need, in one question that names each one, and the requests of all of it."""
    for_this_org(summary, org)
    templates, forms, flows = summary.get("templates") or [], summary.get("form_templates") or [], summary.get("flows") or []
    if not templates:
        raise ValueError("the plan has no emails (emails.confirmation and the others): write them first")
    there = list({(t["Id"], t["DeveloperName"]): t for soql in found["template_reads"] for t in read(soql)}.values())
    mine = by_name(there, {x["name"] for x in templates})
    taken = [t for t in there if t["DeveloperName"] in mine]  # each read whole with the rest
    narrow = forms_soql([{"id": f.get("id"), "form_template": f["form_template"]} for f in forms])
    keep = {"attributes", *re.findall(r"\w+", narrow.split(" FROM ")[0])}
    held = [{k: v for k, v in r.items() if k in keep} for r in found["form_rows"]]
    exact = there_soql(sorted({t["name"] for t in templates} | {v for r in held for _, v in named_on(r)}))
    named = set(re.findall(r"'([^']*)'", exact))
    org.rested.append((exact, [with_only(t, exact) for t in there if t["DeveloperName"] in named], False))  # after the yes, these names alone
    lists = list({f["name"]: f for t in templates for f in t.get("list_fields") or []}.values())
    new = [f for f in lists if not f["exists"]]
    before, field_lines = lf.chat(new, forms[0]["form_template"], read, org, cb) if new else ([], [])
    field_lines = [x.removeprefix("One yes covers all of it. ") for x in field_lines]  # said once, at the top
    creates, betters, lines, ready, rests_on, mine_only = [], [], [], [], [], []
    said_of, in_the_way, gates = getattr(args, "staff_said", None) or {}, {}, {}
    which, same_name = which_lines(args)
    many_forms = len(forms) > 1

    def who_gets(name: str, only=lambda line: True) -> list[str]:
        """Who gets one staff email, a line for each form that sends it: two forms may share its words and not its people."""
        return [f"For the form {form}: {line}" if many_forms else line for (form, email), line in said_of.items() if email == name and only(line)]
    nobody = [x for name in dict.fromkeys(n for _, n in said_of) for x in who_gets(name, lambda line: line == NOBODY)]

    def stays(t: dict) -> list[str]:
        ids = {str(f["id"])[:15] for f in forms if f.get("id")}
        return [x for u in t["uses"] for r in held if r["Name"] in t["forms"] and (not ids or str(r["Id"])[:15] in ids) for x in stays_as_it_is(args, u, there, r) if x not in lines]
    away = [f for f in flows if f.get("form_id") and not any(str(x["Id"])[:15] == f["form_id"][:15] for x in held)]  # the plan's form is another org's
    waits = {id(f): why for f in flows if f not in away and (why := eb.not_yet(f))}
    given = [f for f in flows if f not in away and id(f) not in waits]  # the flows whose file goes with the result
    for t in templates:
        held_now = next((x for x in there if x["DeveloperName"].casefold() == (t.get("from") or t["name"]).casefold()), {}) if "pieces" in t else {}
        said_so = [f"  {x}" for x in (t.get("pieces") or {}).get("said") or []]
        record = own_names(read, to_send(t, org), org.namespace, spelled_here(lists, org), found["stored"] | {m for k in ("Subject", "HtmlValue") for m in MERGE.findall(str(held_now.get(k) or ""))})
        record["HtmlValue"] = record["HtmlValue"] if "pieces" in t else as_stored(record["HtmlValue"])
        claim = json.loads(spelled_so(json.dumps(t["pieces"]), record["HtmlValue"] + record["Subject"])) if "pieces" in t else {"drawn": True}
        plain_text = claim.get("Body") or held_now.get("Body") if t.get("from") or claim.get("Body") else None
        plain_too = {"Body": plain_text} if plain_text else {}
        if "pieces" in t and (more := emailedit.outside(held_now.get("HtmlValue"), record["HtmlValue"], claim)):
            raise emailgate.Unsure(list(dict.fromkeys(x.partition(":")[0] for x in more)))  # what it is, and never its words
        title = f"{t['label']} ({t['name']})"
        copy_of = f"  It is a copy of the email the form sends today, {held_now.get('Name')} ({held_now.get('DeveloperName')}), with what you asked for changed in the copy. That one is not changed. What is different in the copy:"
        have = [x for x in taken if x["DeveloperName"].casefold() == t["name"].casefold()]
        who = who_gets(t["name"]) if "staff" in t["uses"] else []  # said whether the email is new or there already (issue 724)
        if t["name"] in found.get("shared", ()) and len(have) == 1 and all(have[0].get(k) == v for k, v in KIND.items()) and have[0].get("IsActive") is not False and eb.lh.has_resume_link(have[0].get("HtmlValue")):
            ready.append(f"Your org has the shared resume email {have[0].get('Name')} ({t['name']}) already: it is used as it is and not changed, so its words may differ from the preview." + not_made_there(args, t["uses"]))
            rests_on.append(have[0])
            continue
        ids = {str(f["id"])[:15] for f in forms if f.get("id")}
        of = next((x for x in held if x["Name"] in t["forms"] and (not ids or str(x["Id"])[:15] in ids) and any(is_its_own(args, u, have[0], x) for u in t["uses"])), None) if len(have) == len(t["forms"]) == 1 else None
        if of:  # this form's own email: what differs is changed in it, and its names and its place stay (issue 732)
            own = have[0]
            rests_on.append(own)
            if "pieces" not in t and own.get("Body"):  # its plain-text copy is drawn again with it
                plain_too = {"Body": "\n\n".join(emaildiff.lines(record["HtmlValue"]))}
            wrong = {k: v for k, v in {**record, **plain_too}.items() if k in ("Subject", "HtmlValue", "IsActive", "Body") and not cb.same_field("EmailTemplate", k, v, own.get(k))}
            title = f"{own['Name']} ({own['DeveloperName']})"
            if "pieces" not in t and not args.redraw and (gone := emailedit.lost(own, record, {f["name"]: f["source"] for f in lists})):
                raise NoDraft(f"the plan's {title} leaves out what your org's has: {'; '.join(gone)}. Nobody asked for that, so put it in the plan. For a change of a few words give --change and no plan. "
                            "They do want it gone: --redraw", "--redraw")
            sends_it = [f"  {x}" for x in [*(sf.there_is(f) for f in given if f["template"] == t["name"]), *who]] if "staff" in t["uses"] else []
            mine_only.append(own)
            if not wrong:
                lines += stays(t)
                ready.append(f"The email template {title} is in the org already, " + ("and has what you asked for: nothing in it is changed. To have it drawn again whole, say so." if "pieces" in t else
                                                                                       "and it is word for word this one: there is nothing to change in it.") + "".join(f" {x.strip()}" for x in [*said_so, *who]))
                continue
            step = "email" + (f":{len(creates) + len(betters) + 1}" if creates or betters else "")
            betters.append({"step": step, "kind": "update", "object": "EmailTemplate", "method": "PATCH", "path": f"{cb.API}/sobjects/EmailTemplate/{own['Id']}", "body": wrong, "waits_for": [],
                            "say": f"The email template {own['Name']}: updated.", "wave": "emails"})
            gates[step] = (own, {**own, **wrong}, {**claim, "told": lines}) if "from" not in t else (held_now, {**held_now, **own, **wrong}, claim)
            if t.get("from"):
                rests_on.append(held_now)
                lines += [f"- Use the email {title}, a copy I made for this form before, which no form names. What changes in it:", *(DIFFERS + x for x in emaildiff.said(own, {**own, **wrong}, by_label)), copy_of, *said_so, *stays(t), *sends_it]
                continue
            lines += [f"- Change the email your org has for the form {told(args, of).rstrip(',')}: {title}. No second one is made. What changes in it:",
                      *(DIFFERS + x for x in emaildiff.said(own, {**own, **wrong}, by_label)), *said_so, *also_there(args, own, t["uses"], of), *stays(t), *sends_it]
            if "pieces" not in t and (goes := emailgate.goes(own, {**own, **wrong})):
                lines += ["  The whole email is drawn again, so what it says today is replaced. What goes:", *(f"    {x}" for x in goes)]
            continue
        alike = [x for x in there if x["DeveloperName"].casefold() != t["name"].casefold() and str(x.get("Name")).casefold() == t["label"].casefold()]
        if "staff" in t["uses"] or not set(t["uses"]) & set(ep.SHARED):
            if t["name"].casefold() in named_elsewhere(args, next((str(f["id"]) for f in forms if f.get("id") and f["form_template"] in t["forms"]), "")) and not have and len(t["forms"]) == 1:
                in_the_way[t["name"]] = True  # another form names it: made now, that form would send it
                continue
        if have and not all(cb.same_field("EmailTemplate", k, v, have[0].get(k)) for k, v in record.items()) or alike and not have:
            in_the_way[t["name"]] = bool(have)
            continue
        if is_there(t, record, have, cb):
            ready.append(f"The email template {title} is in the org already, exactly as it was built here." + "".join(f" {x}" for x in who))
            continue
        step = "email" + (f":{len(creates) + len(betters) + 1}" if creates or betters else "")
        creates.append({**cc.create(cb, step, "EmailTemplate", {**record, **plain_too}, f"The email template {t['label']}: created.", taken_soql([t["name"]])), "wave": "emails"})
        whose = ((getattr(args, "was", None) or {}).get(t["name"]) or ("",))[0]
        lines.append(f"- New email template: {title}, in Public Email Templates, for the form {told(args, {'Id': whose, 'Name': ', '.join(t['forms'])}).rstrip(',')}. Subject: {subject(t)}")
        if (was := (getattr(args, "was", None) or {}).get(t["name"], ("", None))[1]) and not which:
            lines.append(f"  Your org has another email named {was} already, so this one has a number: {t['name']}. The other one is not changed." if was != t["name"] else
                         f"  Your org has another email called {t['label'].rpartition(' (')[0]} already, so this one has a number, and you can tell them apart.")
        if t.get("from"):
            rests_on.append(held_now)
            lines += [copy_of, *(DIFFERS + x for x in emaildiff.said({k: held_now.get(k) for k in ("Subject", "HtmlValue", "Body")}, {**{k: record[k] for k in ("Subject", "HtmlValue")}, "Body": plain_text}, by_label)), *said_so]
            gates[step] = (held_now, record, claim)
        else:
            gone = replaced(args, t, record, there, [x for x in held if not ids or str(x["Id"])[:15] in ids])
            for now, said in gone:
                lines += said
                rests_on.append(now)
            gates[step] = (gone[0][0] if gone else None, record, {**claim, "told": lines})
        lines += stays(t)
        if "staff" in t["uses"]:
            lines.append("  No form names this one: its notification flow sends it. That flow is not made from chat" +
                         (": you get its file and its commands after this." if any(f["template"] == t["name"] for f in given) else "."))
            lines += ["  " + sf.there_is(f) for f in given if f["template"] == t["name"]]
            lines += ["  " + x for x in who]
    if in_the_way:
        raise Taken(in_the_way)
    for step, (was, now, claim) in gates.items():  # every line of the question, those that came after it too
        gates[step] = (was, now, {**claim, **({"told": "\n".join(claim["told"])} if "told" in claim else {})})
    emailgate.every([*creates, *betters], gates)  # the last gate: no request is written before it, whatever was asked for
    if rests_on:  # what each says now is what the question rests on: another word in it after this is a stop
        soql = taken_soql([t["DeveloperName"] for t in rests_on])
        org.rested.append((soql, [with_only(t, soql) for t in rests_on], False))
    guard = taken_soql([t["DeveloperName"] for t in mine_only]) if mine_only else ""  # what is written over: read again after every yes, however new the question's own read is
    if betters and guard not in {soql for soql, _, _ in org.rested}:
        org.rested.append((guard, [with_only(t, guard) for t in mine_only], False))
    if betters:  # whose it is, too: a form that names one of them since, or a flow that was turned on or changed, is a stop before the change (a definition is one version's, by its Id)
        names = {t["DeveloperName"].casefold(): t["DeveloperName"] for t in mine_only}
        org.rested.append((refs_soql(names.values()), [r for r in args.ref_rows if any(str(r.get(s) or "").casefold() in names for s in SLOTS)], False))
        org.rested.append((sf.FLOWS_SOQL, read(sf.FLOWS_SOQL), False))
        lines.append(NOT_SEEN)
    updates, form_lines, needed, start, stands = [], [], [], [], []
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
        waiting = kept_off(row, wanted, cb)
        if args.use_resume:  # they asked for the resume link email, and for nothing else that has no switch
            waiting.pop(N + FIELD_OF["resume"], None)
        wanted = {k: v for k, v in wanted.items() if k not in waiting}
        needed += [off_line(k, v, row) for k, v in waiting.items()]
        needed += [NEEDS_ADDRESS] if any(CALLED[k.removeprefix(N)] in ("resume", "saved") for k in (*wanted, *waiting)) else []
        stands.append(switches(row, [CALLED[k.removeprefix(N)] for k in wanted], cb))
        if not wanted:
            continue
        changes, said = naming(form, row, wanted, cb)
        making = {c["body"]["DeveloperName"] for c in creates}
        better = {t["DeveloperName"] for t in rests_on for b in betters if b["path"].endswith(t["Id"])}
        if on := [ON_FORM[CALLED[k.removeprefix(N)]] for k, v in wanted.items() if v in better and k not in changes and (not NAMES[k.removeprefix(N)] or row.get(N + NAMES[k.removeprefix(N)]) is True)]:
            said += [f"The form sends its {' and its '.join(on)} already: people get the changed one from then on."]
        if live := [k for k, v in wanted.items() if not NAMES[k.removeprefix(N)] and k not in changes and v in making]:
            said += [f"The form names {wanted[k]} for its {ON_FORM[CALLED[k.removeprefix(N)]]} already, and that email has no switch: people get it as soon as it is created." for k in live]
        start.append(to_start(form.get("settings") or {}, cb.SENDING))
        needed += still_needed(form, row)
        if changes:
            updates.append(name_it("form" + (f":{len(updates) + 1}" if updates else ""), row, changes, cb))
            form_lines += [f"On the form {told(args, row)}{'' if told(args, row).endswith(',') else ','} and nothing else on it:", *said]
        else:
            form_lines += [f"The form {told(args, row)} names {' and '.join(sorted(set(wanted.values())))} already, so nothing on it is changed.", *said]
    # read again after the yes, before the first change, whatever is made: what the form names and its switches decide whether an email made here is live at
    # once, a staff notice too when somebody has put its name on the form since. Any difference is a stop (issue 732)
    if forms:
        org.rested.append((narrow, held, False))
    gone, result = missing_lines(held, there, {t["name"] for t in templates}, {u["path"].rsplit("/", 1)[1]: u["body"] for u in updates})
    needed += [f"The staff alert's flow for {f['form']} is not made yet: it finds the form by its record, which differs in each org, and this org has no form with the plan's Id, "
               f"{f['form_id']}. Once the form is here (its Id in the plan, template.Id), I make the flow for this org." for f in away]
    needed += [why[:1].upper() + why[1:] + ("" if why.endswith(".") else ".") for why in dict.fromkeys(waits.values())]
    needed += [line for f in given for line in eb.another_on(f)]  # in the question; after it each hand_over says it
    after = list(dict.fromkeys(filter(None, [*start, *needed])))
    hand, zips = [], []
    for f in given:
        zips.append(place(pathlib.Path(args.out).with_name("staff-flow.zip"), args, zips, holds_flow(f["name"])))
        hand.append(hand_over(f, zips[-1], "my-org", f["form_id"], True))
    now = [sf.sends_now(f, z.name) for f, z in zip(given, zips)]
    later = [x for x in after if x not in {line for f in given for line in eb.another_on(f)}]
    if not creates and not updates and not betters:  # the flow is not seen from here: whoever still needs it gets it (issue 716)
        return {"nothing_to_do": " ".join([*ready, *now, *form_lines, *gone, *later, *dict.fromkeys(getattr(args, "left_lines", None) or [])]),
                **({"hand_over": hand, "next": "say nothing_to_do, then each hand_over, for a staff alert that is not in the org yet: attach its file and give its commands and its say "
                                               "lines as printed. Write no command of your own"} if hand else {})}
    there_now = list(filter(None, map(lf.already, lists)))
    for told_later in (after, later):
        told_later += [BREAKS] if any(f.get("way") == lf.LINES for f in lists) else []
    pictures = list(dict.fromkeys(filter(None, (eb.website_line(t.get("pictures") or {}) for t in templates))))
    many = len(creates) + len(updates) + len(new) + len(betters) > 1
    open_ones = getattr(args, "open_ones", None) or []
    then = "I create them" if len(creates) > 1 and not betters else "I create it" if creates and not betters else "I change it" if len(betters) == 1 and not creates else "I make these changes"
    go_ahead = [f"Tell me {'what goes there' if len(open_ones) == 1 and open_ones[0]['kind'] == WORDS else 'the ' + open_ones[0]['kind'] if len(open_ones) == 1 else 'what goes in each'}, or say \"leave "
                f"{'it' if len(open_ones) == 1 else 'them'} out\", and {then}. A plain yes leaves {'it' if len(open_ones) == 1 else 'them'} out."] if open_ones else []
    fill_with = getattr(args, "fill_with", None) or []
    what = ["email", "emails", "template", "templates", "email template", "email templates", *(["field", "template and the field", "template and field", "email and the field"] if new else [])]
    return {"change": "emails", "requests": [*before, *creates, *betters, *updates], "ids": {u["step"]: u["path"].rsplit("/", 1)[1] for u in [*betters, *updates]},
            "yes_to": {**({"alone": left_out(open_ones)} if open_ones else {}), "do": [*(["create", "add"] if creates or new else []), "make", *(["update", "change"] if betters else []), *(["name", "set", "use"] if updates else [])], "what": what, "names": [x for t in templates for x in (t["label"], t["name"])],
                       "count": max(1, len(creates) + len(betters)), "many": many, "said": ["in Public Email Templates"], "where": ["on the form", *(f"on {r['Name']}" for r in rows_of.values())]},
            "question": org.asked("\n".join([f"In {org.words}, may I make these changes? One yes covers what is named here and nothing else.", *which, *lines, *ready, *field_lines, *there_now, *pictures, *form_lines,
                                              *(getattr(args, "blanks", None) or []), *go_ahead, *after, f"No email is sent.\n{UNCHECKED}\n{UNSHOWN}"]),
                                  f"Shall I {'make all of these changes' if betters and many else 'change it' if betters else 'create all of it' if creates and many else 'create it' if creates else 'name them on the form'} in {org.words}?",
                                  cb.namespace_line(org.check, creates[0]["body"]["DeveloperName"], "An email template") if creates else ""),
            "keep": {"read_at": min(((getattr(args.reader, "when", None) or {}).values()), default=0), "guards": [n for n, (soql, _, _) in enumerate(org.rested, 1) if soql == narrow or betters and soql == guard],
                     **({"blanks": [x for x in open_ones]} if open_ones else {}), **({"skills": skills} if (skills := skills_given(cb, args.skills)) else {}), **({"add_back": again(args, *fill_with)} if open_ones and fill_with else {}), "then_say": list(dict.fromkeys(filter(None, [*now, *(getattr(args, "left_lines", None) or []), *result, *stands, *later, *nobody]))), **({"hand_over": hand} if hand else {}), **({"same_name": same_name} if same_name else {})},
            "also": {**({"if_they_looked": "they say a flow the question names is no staff notice of this form: the same command with --not-a-notice <its name>, for each. It is one: it stays as it is, "
                                           "and no flow is made"} if any(f.get("unsure") for f in flows) else {}), "say_first": [cc.siblings.version_line(), *gone, *there_now], **({"forms_with_this_name": same_name} if same_name else {}),
                     **({"design": args.design_used} if getattr(args, "design_used", None) else {}), "emails": [{"template": t["name"], "for": t["uses"], "subject": subject(t), "shows": shows(t), "words": words(t)} for t in templates],
                     "preview": summary["preview"], **({"kept": summary["kept"]} if summary.get("kept") else {}), "say_with_the_preview": " ".join([PREVIEW, *found.get("told", [])]), **({"warnings": summary["warnings"]} if summary.get("warnings") else {})},
            "next": ((f"they mean another of forms_with_this_name: {again(args, '--form-id <its id>')}. " if same_name else "") + "one reply: each line of say_first, the preview shown (preview.html) with each subject, say_with_the_preview, each warning, then this question word for word, last. "
                     f"End the turn. On their answer: {ME} go {shlex.quote(str(args.out))} --question <the id above> --words \"<their whole message>\"."
                     + (f" They fill what the words leave out, or say to leave it out: that same go command, which puts it in. With more than that: {again(args, *fill_with)}, once (only what they gave, with the rest "
                        "they asked for), then the new draft and its question." if fill_with else "")
                     + f" They want other words: {again(args, '<what changes>')}, once, with --subject, --heading, --body{', --add or --staff-to' if said_of else ' or --add'}"
                     + (f". They want the line on where to open the submission: the same with --add {in_quotes('staff:' + ep.SEE_ALL)}" if getattr(args, "offers_all", False) else ""))}


def opens_with() -> str:
    return f"\nThe first reply in this chat opens with this line, whatever it says: {cc.siblings.version_line()}"


def all_of_it(args) -> int:
    """`all`, with the version line in whatever it prints: the first reply of a chat may come from any of it, a stop too (issue 724)."""
    version, said = cc.siblings.version_line(), io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            code = everything_asked(args)
    except ToFix as fix:  # nothing failed: it says what to put right, or what to ask them (issue 732: the chat showed it as a failed step)
        print(json.dumps({"say_first": [version], "to_fix": str(fix), "next": "nothing is asked for yet, and nothing was sent. Put it right from what this chat holds and run "
                          f"{again(args, *(getattr(fix, 'more', None) or ['<what puts it right>']))}. What only they know, ask them in one question and end the turn"}, indent=1, ensure_ascii=False))
        return 0
    except AskThem as one:
        print(json.dumps({"say_first": [version], "ask_them": str(one), "next": one.then}, indent=1, ensure_ascii=False))
        return 0
    except SystemExit as stop:
        raise SystemExit(stop.code + opens_with() if isinstance(stop.code, str) else stop.code)
    out = json.loads(said.getvalue())
    if version not in out.get("say_first", []):
        out = {"say_first": [version, *out.get("say_first", [])], **{k: v for k, v in out.items() if k != "say_first"}}
    first = ("say_first", "ask", "question", "next")  # what the reply cannot do without, before anything long: what a chat shows of one command has an end (issue 732)
    out = {**{k: out[k] for k in first if k in out}, **{k: v for k, v in out.items() if k not in first}} if "ask" in out else out
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return code


def everything_asked(args) -> int:
    cb = cc.chatbuild(SKILL_DIR)
    if not cb.route_on(ROUTE):
        sys.exit(f"chatemail: Not from chat yet: {NOT_YET}. Nothing was written.")
    if not args.plans and not args.emails:
        raise ToFix("which emails? Give --emails (confirmation, staff, saved, resume) with --form \"<the form's name>\", or the plan that has them", "--emails <which>", "--form \"<the form's name>\"")
    if pathlib.Path(args.out).name in (WRITTEN, ASKED, "plan.json"):
        raise ValueError(f"--out {args.out} is a file this reads or somebody wrote, and it would be written over: give another name, such as email.json")
    remember(args)
    addressed(args)
    args.marks, args.was, args.twins, args.record, plans = {}, {}, [], None, list(args.plans)
    while True:  # each time round takes a higher number, and the org's names have an end
        args.blanks, args.fill_with, args.open_ones, args.left_lines, args.renamed = [], [], [], [], False
        args.plans, args.staff_said, args.seen, args.its_own, args.flow_rows, args.refs, args.ref_rows = list(plans), None, {}, {}, None, [], []
        args.copied, args.reused = {}, {}
        try:
            summary, found = before_the_question(args, cb)
        except emailedit.NotThere as no:  # the words they gave are not in the email as the org has it: what it says is here, so no page and no script is opened for it (issue 762)
            drop_changes(args, no.old or None)
            raise ToFix(f"{no}. It says: {' / '.join(no.words)}", '--change "<the words as it has them>=><the new words>"' if no.old else "--redraw") from no
        except emailedit.Leaves as gone:
            raise stay_or_go(args, [(gone.use, *x) for x in gone.items]) from gone
        except emailedit.NotShown as no:
            raise ToFix(f"{no}. Nothing is changed in one place alone: give the new words for that place too", '--change "<the words as they are there>=><the new words>"') from no
        if summary is None:
            return 0
        try:
            code = cc.run("chatemail", SKILL_DIR, lambda cb: True, NOT_YET, args, lambda read, org, cb: everything(args, summary, found, read, org, cb))
            args.reader.settled_now()
            return code
        except emailgate.Unsure as no:  # the last gate: kinds and places alone, and none of the email's words
            raise AskThem(f"One thing first: I cannot show that only what you asked for would change in the email, so nothing is drafted. What would differ besides: {no}. "
                          "Should I draw the whole email again from the design, or will you give me the words that change, as they are in the email?",
                          f"ask it, and end the turn. Drawn again: {again(args, '--redraw')}. Other words: {again(args, *CHANGE_IT)}") from no
        except NoDraft as no:
            raise ToFix(*no.args) from no
        except Taken as taken:  # the next number, here: no other run, and nobody is asked for a name
            for name, own in taken.names.items():
                key = args.was.get(name, ("", name))
                args.marks[key] = next_number(args, key, own)


# ---------------------------------------------------------------- the yes, and what it starts: a group at a time
TOGETHER = ("send all of these in one message, as parallel tool calls, each exactly as printed (Headless 360: dispatch_readonly for a read, with queryParams = params; dispatch for a "
            "change, with skillId as printed, or the sor_id of what `discover` finds; where `find` is printed, run its discover and describe calls in this same message and put each sor_id beside the answers as "
            "\"skills\": {{\"<kind>\": \"<sor_id>\"}}). "
            "Save every whole answer in one JSON file, each under its step, then: {ME} go {file} --answers <that file>. Say the say line and nothing else")


def skills_given(cb, text) -> dict:
    """{the kind of change: the connector's skill that takes it} from --skills: this chat's own describe found them, once, before the question."""
    out = {}
    for pair in filter(None, (x.strip() for x in str(text or "").split(","))):
        kind, _, skill = (x.strip() for x in pair.partition("="))
        if kind not in cb.DISCOVER or not re.fullmatch(r"[\w.:-]{1,120}", skill):
            raise ValueError(f"--skills takes record=<sor_id>,access=<sor_id>, as this chat's describe gave them, not {pair!r}")
        out[kind] = skill
    return out


def to_look_up(cb, args) -> list[dict]:
    """The skills these emails need, looked for beside the first reads and not after the yes (issue 724). Their ids are the connector's own: they can
    differ by org and by release, so none is written down here."""
    have, kinds = skills_given(cb, args.skills), {"record": [ONE_RECORD]}
    if (args.choices or args.show) and not args.no_list_field:
        kinds["access"] = ["PermissionSet", "FieldPermissions", "PermissionSetAssignment"]
    return [{"kind": k, "discover": cb.DISCOVER[k], "its_describe_names": v} for k, v in kinds.items() if k not in have]


ONE_RECORD = "the create of one record of any object (here an EmailTemplate)"  # the skill that creates one record names no object of its own: live, it was passed over for naming no EmailTemplate


def refuses_skill(cb, answer, skill: str) -> bool:
    """The connector's refusal of the skill itself. Its own sor_id is taken out first: "create" in a name is no word that something was created."""
    return answer is not None and cb.skill_refused(json.loads(json.dumps(answer).replace(skill, "this")))


def whole_back(cb, request: dict, answer) -> bool:
    """Whether a read made on the way already holds all that is compared of this record at the end."""
    try:
        rows = orgread.read(cb, answer)
    except cb.BuildError:
        return False
    return len(rows) == 1 and all(key.split(".")[0] in rows[0] for key in request.get("expect") or {})


EMAILS_BACK, ACCESS_BACK = "emails/read", "who/read"
UNDER = {"FieldPermissions": "FieldPerms", "PermissionSetAssignment": "Assignments"}  # what a permission set holds, by the names the PermissionSet object gives them


def access_together(cb, state: dict, reads: list[dict]) -> list[dict]:
    """Who can read the new fields and who has the set, in one query on the set they are under."""
    mine = [r for r in reads if r.get("of") and cb.find(state, r["of"][0]).get("object") in UNDER]
    if len(mine) < 2 or "set" not in state["ids"]:
        return reads
    parts = []
    for r in mine:
        fields = list(dict.fromkeys(k for s in r["of"] for k in cb.find(state, s)["body"]))
        parts.append(f"(SELECT Id, {', '.join(fields)} FROM {UNDER[cb.find(state, r['of'][0])['object']]})")
    soql = f"SELECT Id, {', '.join(parts)} FROM PermissionSet WHERE Id = '{state['ids']['set']}'"
    state["access_back"] = {UNDER[cb.find(state, r["of"][0])["object"]]: r for r in mine}
    return [*(r for r in reads if r not in mine), {"step": ACCESS_BACK, "of": [s for r in mine for s in r["of"]], "method": "GET", **cb.apart(cb.get(soql)), "soql": soql}]


def access_apart(cb, state: dict, answers: dict) -> list[dict]:
    """The answer of access_together, each kind under its own step. Where the org did not give one, those reads by themselves, once: never a value left uncompared."""
    parts = state.pop("access_back", None)
    if not parts:
        return []
    row, answer = {}, answers.pop(ACCESS_BACK, None)
    try:
        row = next(iter(orgread.read(cb, answer, "FROM PermissionSet")), None) or {}
    except cb.BuildError:
        pass
    left = []
    for child, read in parts.items():
        held = row.get(child)
        if isinstance(held, dict) and held.get("done") is not False and isinstance(held.get("records"), list):
            answers[read["step"]] = {"records": held["records"]}
        else:
            left.append(read)
    return left


def read_together(cb, state: dict, reads: list[dict]) -> list[dict]:
    """The read back, with nothing read twice: what a read on the way gave already is kept, and the emails come in one query."""
    reads = access_together(cb, state, [r for r in reads if r["step"] not in (state.get("read_early") or {})])
    emails = [r for r in reads if not r.get("of") and cb.find(state, r["step"]).get("object") == "EmailTemplate"]
    if len(emails) < 2:
        return reads
    fields = list(dict.fromkeys(k for r in emails for k in cb.find(state, r["step"])["body"]))
    soql = f"SELECT Id, {', '.join(fields)} FROM EmailTemplate WHERE Id IN ({cc.quoted([state['ids'][r['step']] for r in emails])})"
    state["emails_back"] = [r["step"] for r in emails]
    return [*(r for r in reads if r not in emails), {"step": EMAILS_BACK, "of": state["emails_back"], "method": "GET", **cb.apart(cb.get(soql)), "soql": soql}]


def told_apart(cb, state: dict, answers: dict) -> dict:
    """Every record's own answer under its own step, as the comparison takes them."""
    out = {**(state.get("read_early") or {}), **answers}
    if steps := state.get("emails_back"):
        try:
            rows = {str(r.get("Id"))[:15]: r for r in orgread.read(cb, out.pop(EMAILS_BACK, None), "FROM EmailTemplate")}
        except cb.BuildError:
            rows = {}
        for step in steps:
            if row := rows.get(str(state["ids"][step])[:15]):
                out[step] = {"records": [row]}
    return out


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
    skills = answers.pop("skills", None)
    if isinstance(skills, dict):  # which of the connector's skills takes each kind of change: found once, printed with every request after
        state["skills"] = {**(state.get("skills") or {}), **{k: v for k, v in skills.items() if k in cb.DISCOVER and re.fullmatch(r"[\w.:-]{1,120}", str(v))}}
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
        answer = held.pop(step)
        printed = (state.get("printed") or {}).get(step) if step in writes and step not in state.get("skill_asked", []) else None
        if printed and refuses_skill(cb, answer, printed):
            kind = cb.skill_kind(writes[step])  # the connector took nothing: the same request again, with the skill its describe names
            state.pop("out", None)
            state.setdefault("skill_asked", []).append(step)
            if (state.get("skills") or {}).get(kind) == printed:
                state["skills"].pop(kind)
            state["first"] = REFUSED_SKILL.format(words=cb.DISCOVER[kind], path=writes[step]["path"].removeprefix(cb.API), kind=kind)
            cb.sealed(state)
            continue
        said = cb.sent(state, step, rows=answer)
        request = next((r for r in state["requests"] if r["step"] == step), {})
        if request.get("reads_back") and step in state["done"] and whole_back(cb, cb.find(state, request["reads_back"]), answer):
            state.setdefault("read_early", {})[request["reads_back"]] = answer
            cb.sealed(state)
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
    if r["kind"] == "read" or "skillId" in r:
        return out
    kind = cb.skill_kind(r)
    skill = (state.get("skills") or {}).get(kind)
    if skill:
        state.setdefault("printed", {})[r["step"]] = skill
    return {**out, "skillId": skill} if skill else {**out, "discover": cb.DISCOVER[kind]}


REFUSED_SKILL = ("the connector refused the skill printed with this, so nothing of it was written. Run its discover once with \"{words}\" and describe what it finds, in order, until one names "
                 "the very address it goes to, {path}. Send what is below with that skill's sor_id as its skillId, and put it beside the answers as \"skills\": {{\"{kind}\": \"<sor_id>\"}}. "
                 "Say nothing about it and ask nothing")


def to_find(cb, state: dict) -> list[dict]:
    """The connector's skills the changes to come need, one for each kind, with the words that find it and every address its describe has to name:
    looked up beside the reads, so no step waits for it."""
    kinds: dict = {}
    for r in pending(cb, state):
        if r["kind"] != "read" and "skillId" not in r and cb.skill_kind(r) not in (state.get("skills") or {}):
            path = r["path"].removeprefix(cb.API)
            kinds.setdefault(cb.skill_kind(r), set()).add(path.rsplit("/", 1)[0] if r["method"] == "PATCH" else path)
    return [{"kind": k, "discover": cb.DISCOVER[k], "its_describe_names": [*sorted(v), *(["or " + ONE_RECORD] if k == "record" else [])]} for k, v in kinds.items()]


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
        send, say = [{"kind": "read", **r} for r in read_together(cb, state, got["reads"])], ["Everything was sent. I am reading it all back."]
        state["comparing"] = True
    elif "requests" in got or "reads" in got:
        send = got.get("requests") or got["reads"]
    elif first is None or got["step"] != first["step"]:  # a read of chatbuild's own: which org this is, or whether something went through
        send = [{k: v for k, v in got.items() if k not in ("say", "next", "by")}]
    else:
        send = [as_sent_now(cb, state, first)]
        behind = pending(cb, state)[1:]
        for r in behind:
            alike = r["kind"] == "read" == first["kind"] or r["kind"] == first["kind"] and r["kind"] in ("create", "update") and r.get("wave") and r.get("wave") == first.get("wave")
            if not alike or r["step"] in waiting or any(w not in state["ids"] for w in cb.waits(r)):
                break
            if r["kind"] != "read":
                state.setdefault("given", {})[r["step"]] = cb.now().astimezone().isoformat(timespec="seconds")
            send.append(as_sent_now(cb, state, r))
            say.append(r["say"])
        if org_read:
            send.insert(0, cb.org_ask(state))
        say = ["I am reading your org once more, to see that it is as it was when I asked."] if first["kind"] == "read" and org_read else say
    state["handed"] = [*(r["step"] for r in send), *waiting]
    skill = state.pop("first", None)
    find = to_find(cb, state) if send and all(r["kind"] == "read" for r in send) and not state.get("comparing") and not state.get("looked_up") else []
    state.update({"looked_up": True} if find else {})
    say = [re.sub(r": (created|added|filled in|updated)\.$", "", x) for x in say if x] if send and send[0]["kind"] != "read" else [x for x in say if x]
    return {**({"first": skill} if skill else {}), **({"find": find} if find else {}), "send": send, "say": "; ".join(dict.fromkeys(say)), "next": TOGETHER.format(file=file, ME=ME)}


MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
A_FORM = r"(?:\s+(?:one|form|version|application|record)\b)"
OLD_ONE, OTHER_ONE = re.compile(rf"\b(?:oldest|older|old|earlier|original|previous){A_FORM}|\b(?:oldest|older)(?=\W*$)|\bmade first\b", re.I), re.compile(rf"\bother{A_FORM}|\bthe other(?=\W*$)", re.I)
NEW_ONE = re.compile(rf"\b(?:newest|newer|new|latest|most recent){A_FORM}|\b(?:newest|newer|latest|most recent)(?=\W*(?:$|,))|\bmade last\b", re.I)
PLACES = ("first", "second", "third", "fourth", "fifth", "sixth")
IN_A_ROW = re.compile(rf"\b(?:({'|'.join(PLACES)}|last)|([1-9])(?:st|nd|rd|th)){A_FORM}|\b(?:form|number|option)\s+([1-9])\b", re.I)
LEFT_ALONE = re.compile(r"\b(?:leave|keep|ignore|not|never|don'?t|do not|without)\b[^.;!?]*$", re.I)
AS_IT_IS = re.compile(r"\s*(?:(?:can|should|will|must)\s+)?(?:stays?|remains?|is (?:left|fine|not)|as it is|alone)\b", re.I)


def made_words(made: str) -> str:
    """How a person writes the day and the time a form was made, as a pattern."""
    at = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)", made or "")
    if not at:
        return r"(?!)"
    month = MONTHS[int(at[2]) - 1]
    name, day = rf"{month[:3]}(?:{month[3:]})?\.?", rf"0?{int(at[3])}(?:st|nd|rd|th)?"
    clock = rf"(?:,? (?:at )?{at[4]}:{at[5]}(?: ?UTC)?)"
    return rf"(?:\b(?:on )?(?:the one |the form )?(?:made )?(?:on )?(?:{at[1]}-{at[2]}-{at[3]}|{name} {day}(?:,? {at[1]})?|{day} (?:of )?{name}(?: {at[1]})?){clock}?|\b{at[4]}:{at[5]}(?: ?UTC)?)(?!\d)"


def which_said(cb, state: dict, words: str, file: str = "email.json") -> dict | None:
    """What an answer that says which form, where several have the name, leads to; None for every other answer, which the one yes function reads. It is neither a
    yes nor a refusal: nothing is sent on it, and the question stays open (issue 732, with the yes of issue 723)."""
    ones = state.get("same_name") or []
    if sum(x["this_one"] for x in ones) != 1 or (state.get("question") or {}).get("answered"):
        return None
    words = str(words or "").replace("\u2019", "'")
    order = sorted(ones, key=lambda x: (x["created"], x["id"]))
    here, others = next(x for x in ones if x["this_one"]), [x for x in ones if not x["this_one"]]
    said, spans = set(), []  # the forms the answer points to, and where

    def points(pattern, to) -> None:
        for m in re.finditer(pattern, words, re.I) if isinstance(pattern, str) else pattern.finditer(words):
            before = LEFT_ALONE.search(words[:m.start()])
            after = AS_IT_IS.match(words, m.end())
            spans.append((before.start() if before else m.start(), after.end() if after else m.end()))
            if not before and not after:
                said.update(x["id"] for x in to)
    older = [x for x in order if x is not here and order.index(x) < order.index(here)]
    points(OLD_ONE, [order[0]] if len(order) == 2 or re.search(r"\b(?:oldest|made first|original)\b", words, re.I) else older or [order[0]])
    points(NEW_ONE, [order[-1]])
    points(OTHER_ONE, others)
    shown, unclear = [here, *others], []  # as the question has them: this one, then the others
    for m in IN_A_ROW.finditer(words):
        at = PLACES.index(m[1].lower()) if m[1] and m[1].lower() != "last" else -1 if m[1] else int(m[2] or m[3]) - 1
        if at < len(ones):  # the place in the question, and the place by when each was made: where they differ, only the person knows
            either = {x[at]["id"]: x[at] for x in ((shown,) if m[3] else (shown, order))}
            points(re.escape(m[0]), list(either.values()))
            unclear += list(either.values()) if len(either) > 1 else []
    for x in ones:
        points(rf"\b{re.escape(x['id'][:15])}\w*", [x])
        alike = [o for o in ones if o["created"][:10] == x["created"][:10]]
        for m in re.finditer(made_words(x["created"]), words, re.I):
            if len(alike) == 1 or x["created"][11:16] in m[0]:
                points(re.escape(m[0]), [x])
    if not spans or re.search(r"\b(?:delete|remove|rename|deactivate)\b", words, re.I):
        return None
    meant = [x for x in ones if x["id"] in said]
    if meant and (here not in meant or unclear):
        if len(meant) == 1:
            return {"form_id": meant[0]["id"], "next": f"they mean another form of this name, so this question is over and nothing was sent. Run {ME} all --out {file} --form-id {meant[0]['id']} "
                                                        "and ask the question it prints. It is no refusal: say nothing about a yes"}
        return {"tell_them": "Which one do you mean? " + " ".join(f"The one {x['made']}, {x['emails']}." for x in meant),
                "next": "say tell_them, and end the turn. On their answer, " f"{ME} all --out {file} --form-id " "<its id>: " + ", ".join(f"{x['id']} {x['made']}" for x in meant)}
    if cb.why_not(state, words) is None:
        return None  # a yes that says which form as well: the yes function takes it, whole
    rest = words
    for a, b in sorted(spans, reverse=True):
        rest = rest[:a] + rest[b:]
    why = cb.why_not(state, rest) if re.search(r"\w", rest) else None
    if why and not why.startswith("There is no yes"):
        return None  # something else in it speaks against the list, and that is what the yes function says
    return {"tell_them": f"That is the one this is for, {here['made']}. {cb.ask_short(state)}", "question": state["question"]["id"],
            "next": f"say tell_them, and end the turn: nothing was sent and nothing was refused. Their next message is the answer: the same go command, with --question {state['question']['id']}"}


# What an answer may say to leave a blank out, or to fill it, and be the go-ahead the question says it is (issue 732: "Leave that line out." was shown as a failed step, and the yes was asked
# for again). Only these, and a yes beside them: the shared reader of a yes judges the whole answer with them (yes_to's "alone"), so one word more is no go-ahead.
def left_out(open_ones: list[dict]) -> list[str]:
    """Every way to leave out all the blanks there are: "it" is said of one, "them" of several."""
    if not open_ones:
        return []
    one, two = len(open_ones) == 1, len(open_ones) == 2
    kinds = {x["kind"] for x in open_ones}
    nouns = ["line", "sentence", *(["number", "phone number", "phone line"] if kinds == {NUMBER} else ["address", "email address", "contact"] if kinds == {ADDRESS} else ["blank"])]
    things = ["it", "that", "this", "that one", *(f"{a} {n}" for a in ("the", "that") for n in nouns)] if one else \
        ["them", "them all", "all of them", "those", "these", *(["both", "both of them", "them both"] if two else []), *(f"{a} {n}s" for a in ("the", "those", "these", "both" if two else "all", "all the") for n in ("line", "sentence", "blank"))]
    said = [w for x in things for w in (f"leave {x} out", f"leave out {x}", f"leaving {x} out", f"go ahead without {x}", f"go without {x}", f"without {x}", f"create {'it' if one else 'them'} without {x}",
                                        *((f"skip {x}", f"omit {x}", f"drop {x}") if " " in x and x not in ("them all", "all of them", "both of them", "them both") else ()))]  # "drop it" may be all of it
    return [f"{a}{w}{b}" for w in said for a in ("", "just ", "you can ") for b in ("", " then")]


def filled_in(blank: dict, value: str) -> list[str]:
    """Every way to give one blank its number or its address."""
    own = blank["blank"].strip("[]").strip()
    nouns = [*(["number", "phone", "phone number"] if blank["kind"] == NUMBER else ["address", "email", "email address", "contact", "contact address"]), *([own] if own else [])]
    acts = ["use", "put", "put in", "add", "fill in", *(["call", "with"] if blank["kind"] == NUMBER else ["write to", "email", "contact", "with"])]
    return [value, *(f"{a} {value}" for a in ("it's", "it is", "that's", "that is", "that would be", *acts)), f"put {value} in", f"put {value} there", f"use {value} there",
            *(f"{a}{n} {b} {value}" for a in ("", "the ", "our ", "my ", "that ") for n in nouns for b in ("is", "should be")), *(f"{value} is {a} {n}" for a in ("the", "our") for n in nouns),
            *(f"{a} {n} {value}" for a in ("use", "with", "add") for n in nouns)]


A_DATE = re.compile(r"\d{4}-\d\d-\d\d")


def values_said(open_ones: list[dict], words: str) -> list[tuple[dict, str]]:
    """[(a blank, the one number or address this answer has for it)]; none where there are two of either, or two blanks for one."""
    out = []
    address = ep.addresses.one_in(words)[0]
    numbers = {m[0].strip(" .-") for m in A_NUMBER.finditer(re.sub(r"\S+@\S+", " ", words)) if sum(c.isdigit() for c in m[0]) >= 7 and not A_DATE.search(m[0])}
    for kind, value in ((NUMBER, numbers.pop() if len(numbers) == 1 else None), (ADDRESS, address)):
        mine = [x for x in open_ones if x["kind"] == kind]
        if value and len(mine) == 1:
            out.append((mine[0], value))
    return out


def as_plain(cb, state: dict, words: str) -> bool:
    """Whether the answer is a yes, or leaves every blank out, and says nothing more."""
    return bool(cb.yes_pattern(state).match(cb.without_org(cb.plain(words), cb.org_names(state), cb.repeats(state))))


def only_filled(old: dict, new: dict, values: list[str]) -> bool:
    """Whether a draft with its blanks filled asks for the very changes the question named: the same requests, but for the words of its emails, and no other line in the list."""
    def bare(state):
        return [{**r, "body": {k: v for k, v in (r.get("body") or {}).items() if k not in ("Subject", "HtmlValue")}} if r.get("object") == "EmailTemplate" else r for r in state["requests"]]
    was, now = old["question"]["text"].splitlines(), new["question"]["text"].splitlines()
    of_blanks = {x["asked"] for x in old["blanks"]}
    gone = [x for x in was if x not in now and x not in of_blanks and not x.startswith("Tell me ")]
    more = [x for x in now if x not in was and not (x.startswith(DIFFERS) and any(v in x for v in values))]
    return not gone and not more and not new.get("blanks") and json.dumps(bare(old), sort_keys=True) == json.dumps(bare(new), sort_keys=True)


def with_their_words(cb, state: dict, words: str, path: pathlib.Path) -> tuple[dict | None, dict | None]:
    """An answer to a question that has blanks: (the state their yes is recorded in, None) or (None, what is printed in its place). A number or an address goes in; where it fills every
    blank and the shared reader of a yes finds nothing else in the answer, that is the go-ahead, for the changes the question named and no other."""
    open_ones, me = state.get("blanks") or [], f"{ME} all --out {shlex.quote(str(path))}"
    if not open_ones or state["question"].get("answered") or as_plain(cb, state, words):
        return state, None
    given = values_said(open_ones, words)
    if not given and cb.NO.match(words.strip().replace("\u2019", "'")):
        if not any(cb.plain(x) in cb.plain(words) for x in left_out(open_ones)):
            return state, None  # a no to all of it
        return None, {"tell_them": f"Nothing is sent yet. {next(x for x in state['question']['text'].splitlines() if x.startswith('Tell me '))}", "question": state["question"]["id"],
                      "next": "say tell_them, and end the turn: \"no\" and the blank in one answer can be read two ways. Their next message is the answer: the same go command"}
    if not given:
        free = [x["blank"] for x in open_ones if x["kind"] == WORDS]
        if not free:
            return state, None
        return None, {"still_open": free, "question": state["question"]["id"],
                      "next": f"nothing was sent, and nothing was refused. What their answer says for {' and '.join(free)}, and whatever else it asks for, goes in now: {me} "
                              + " ".join(f"--fill {in_quotes(b + '=<what they say>')}" for b in free) + " <what else changes>, once, then the new draft and its question. It says nothing for it: ask what goes there, or whether to leave it out, and end the turn"}
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        main(["all", "--out", str(path), *(y for x, v in given for y in (["--contact", v] if x["contact"] else ["--fill", f"{x['blank']}={v}"]))])
    out, every = json.loads(said.getvalue()), len(given) == len(open_ones)
    alone = [p for x, v in given for p in filled_in(x, v)]
    trial = {**state, "yes_to": {**state["yes_to"], "alone": alone}}
    new = cb.load(path) if "ask" in out else None
    if new and every and cb.why_not(trial, words) is None and only_filled(state, new, [v for _, v in given]):
        told = [f"{x['blank'].strip('[]').capitalize() or 'Who to write to'}: {v}, as you said it." for x, v in given]
        return cb.sealed({**trial, **{k: new[k] for k in ("requests", "ids", "hand_over") if k in new}, "then_say": [*told, *(new.get("then_say") or [])]}), None
    why = "one more blank is open" if not every else "their answer has more in it than that, or the list is another one with it"
    return None, {"say_with_it": f"{' and '.join(v for _, v in given)} is in the draft now.", **out,
                  "next": (f"nothing was sent, and nothing was refused: {why}. What else they asked for goes in first: {me} <what changes>. " if new else "") + str(out.get("next") or "")}


def not_taken(cb, state: dict, error, file: str) -> dict:
    """An answer that starts nothing, as what to say. It is what a person may well answer, and no failure of anything (issue 732)."""
    first, _, rest = str(error).replace("<this file>", file).replace("chatbuild.py yes", "chatemail.py go").partition("\n")
    if not isinstance(error, cb.NotTaken):
        return {"tell_them": first, "next": rest or "say tell_them, and end the turn"}
    if state["question"].get("answered"):
        return {"tell_them": first, "next": "say tell_them and end the turn. Do not ask it again"}
    return {"tell_them": f"{first}\n{rest.splitlines()[-1]}", "question": state["question"]["id"],
            "next": f"they asked for a change in that answer: {ME} all --out {file} <what changes>, then the new draft and its question. Else say tell_them, word for word, never the list again, and end the "
                    f"turn: their next message, whole, is the answer: {ME} go {file} --question {state['question']['id']} --words \"<their whole message>\""}


def just_read(state: dict) -> None:
    """After a yes that comes soon, what the question rests on is not read a second time, but for two things a change made meanwhile would do harm in: the form's switches and names, which say
    whether people get the email at once, and the email that is written over (issue 762: each yes had up to six reads made again). A file from before this, or with no time in it, has all of them."""
    if 0 <= time.time() - (state.get("read_at") or 0) < JUST_READ:
        keep = {f"again:{n}" for n in state.get("guards") or []}
        state["not_again"] = [r for r in state["requests"] if r["kind"] == "read" and r["step"].startswith("again:") and r["step"] not in keep]
        state["requests"] = [r for r in state["requests"] if r not in state["not_again"]]


def made_again_after_all(state: dict) -> None:
    """A yes whose changes were not sent soon: the reads it left out are old by now, so they are made before the first change after all (issue 762)."""
    writes = {r["step"] for r in state["requests"] if r["kind"] != "read"}
    if state.get("not_again") and not writes & {*(state.get("given") or {}), *(state.get("done") or []), *([state["out"]] if state.get("out") else [])} and time.time() - (state.get("read_at") or 0) >= JUST_READ:
        first = next((n for n, r in enumerate(state["requests"]) if r["step"] in writes), 0)  # after the reads that are out already
        state["requests"][first:first] = state.pop("not_again")


def settled(cb, state: dict, back: dict, path: pathlib.Path) -> None:
    """Every value has read back: what was read before is used again in this chat, with what was written in it as the org gave it back, so the next ask reads none of it twice, and that
    ask starts with no words of this one (issue 762). An answer that cannot be brought up to date is let go, and read again when it is needed."""
    writes = [r for r in state["requests"] if r["kind"] != "read"]
    only_ours = all(r.get("object") in ("EmailTemplate", FORM_TEMPLATE) for r in writes)
    came = {}
    for r in writes if only_ours else ():
        rows = orgread.read(cb, back[r["step"]]) if back.get(r["step"]) is not None else []
        record = str(state["ids"].get(r["step"]) or (rows[0].get("Id") if rows else ""))
        came[record[:15]] = (r["object"], {**r["body"], **{k: v for k, v in (rows[0] if rows else {}).items() if k != "attributes"}, "Id": record})
    for kept in kept_files(path.parent):
        held = json.loads(kept.read_text(encoding="utf-8"))
        aside = held.pop("aside", None)
        if not aside:
            continue
        queries = {cb.row_key(("tooling " if tooled else "") + str(soql)): str(soql) for soql, tooled in held[QUERIES]}
        queries[cb.row_key(cb.ORGANIZATION)] = cb.ORGANIZATION
        answers, stale, first = {}, dict(held.get("stale") or {}), dict(held.get("first") or {})
        for key, answer in aside["answers"].items():
            stale[key] = digest_of(answer)
            soql = queries.get(key, "")
            if soql == cb.ORGANIZATION:
                answers[key] = answer
                del stale[key]
            elif soql and only_ours and all(record for record in came):
                try:
                    rows = brought_up(cb, soql, orgread.read(cb, answer, soql), came)
                except (cb.BuildError, KeyError):
                    continue
                answers[key] = answer if rows is None else {"totalSize": len(rows), "done": True, "records": rows}
                first[mark_of(cb, key, answers[key])] = first.get(mark_of(cb, key, answer), (held.get("at") or {}).get(key, 0))  # made from it, so as old as it is
                if rows is None:
                    del stale[key]
        ownfile.put(kept, {**held, "since": aside["since"], "answers": answers, "at": {k: v for k, v in (held.get("at") or {}).items() if k in answers}, "first": first, "stale": stale})
    command = path.with_name(path.stem + "-command.json")
    if command.exists() and ownfile.ours(command):
        ownfile.put(command, {**json.loads(command.read_text(encoding="utf-8")), "done": True})


def brought_up(cb, soql: str, rows: list[dict], came: dict) -> list[dict] | None:
    """The rows of one read with these records as they are now, None where it has nothing to do with them; a KeyError where a column of one is not known."""
    of = next((o for o in ("EmailTemplate", FORM_TEMPLATE) if f" FROM {o} " in soql), None)
    mine = {i: row for i, (what, row) in came.items() if what == of}
    if not mine:
        return None
    columns = re.findall(r"[\w.]+", soql.partition("SELECT ")[2].partition(" FROM ")[0].replace(",", " "))
    out = [{**r, **{k: v for k, v in mine.get(str(r.get("Id"))[:15], {}).items() if k in columns}} for r in rows]
    have, asked = {str(r.get("Id"))[:15] for r in rows}, read_for(soql)
    for i, row in mine.items():
        if i in have:
            continue
        if of == "EmailTemplate":
            wanted = not uncovered([str(row.get("DeveloperName") or "")], asked[0]) or not uncovered([str(row.get("Name") or "")], asked[1])
        else:  # the form names one of these now
            wanted = any(row.get(s) and not uncovered([str(row[s])], asked[0]) for s in SLOTS)
        if wanted:
            out.append({k: row.get(k) if k == "Body" else row[k] for k in columns})  # an org without a plain-text copy gives null
    return out


def go(args) -> int:
    """The yes, then every group of requests, then the comparison: each run records what came back and prints what is next."""
    cb = cc.chatbuild(SKILL_DIR)
    path = pathlib.Path(args.file)
    state = cb.load(path)
    file, code = shlex.quote(str(path)), 0
    answers = savedanswers.saved(args.answers, ["org", *(r["step"] for r in state.get("requests") or [])]) if args.answers else {}
    if args.words is not None and args.question == (state.get("question") or {}).get("id") and (which := which_said(cb, state, args.words, file)):
        print(json.dumps(which, indent=1, ensure_ascii=False))
        return 0
    if answers:  # the org is being read again and changed: what was read before the question is not used after this
        for kept in kept_files(path.parent):
            held = json.loads(kept.read_text(encoding="utf-8"))
            if held.get("answers"):  # put aside, for when every value has read back
                ownfile.put(kept, {**held, "since": None, "answers": {}, "aside": {"since": held.get("since"), "answers": held["answers"]}})
    partial = orgread.not_whole(cb, state, answers)  # one that is no whole answer is not recorded: the very read goes out again
    if args.words is not None and args.question == (state.get("question") or {}).get("id"):
        kept, instead = with_their_words(cb, state, str(args.words), path)
        if instead:
            print(json.dumps(instead, indent=1, ensure_ascii=False))
            return 0
        state = kept
    try:
        if args.words is not None:
            try:
                cb.say_yes(state, args.words, args.question, str(path))
                just_read(state)
            except cb.BuildError as error:
                print(json.dumps(not_taken(cb, state, error, file), indent=1, ensure_ascii=False))
                return 0
        elif state.get("yes"):
            made_again_after_all(state)
        elif not answers:
            raise cb.BuildError("No yes is recorded for this file's question. Ask it, as written, and end the turn.")
        apart = access_apart(cb, state, answers) if state.get("comparing") else []
        if apart:
            state.setdefault("read_early", {}).update(answers)
            state["handed"] = [r["step"] for r in apart]
            out = {"send": [{"kind": "read", **r} for r in apart], "say": "I am reading back who has access.", "next": TOGETHER.format(file=file, ME=ME)}
        elif state.pop("comparing", None):
            state["handed"] = []
            fix = place(path.with_name(path.stem + "-fix.json"), args)
            back = told_apart(cb, state, answers)
            out = compare(cb, cb.sealed(state), dict(back), fix, "chatemail.py all")
            if out.get("question"):
                out["next"] = f"ask it, as written, and end the turn. On their answer: {ME} go {shlex.quote(str(fix))} --question <the id above> --words \"<their whole message>\""
            elif out["passed"]:
                settled(cb, state, back, path)
                first = [x for x in out["say_with_it"] if x.startswith((sf.NOT_SENDING, sf.SENDING, sf.NEW_ONE))] + [x for x in out["say_with_it"] if x.startswith(LEFT)]
                done = [r for r in state["requests"] if r["kind"] != "read" and r.get("object") in ("EmailTemplate", FORM_TEMPLATE)]
                what = [f"{how}: {'; '.join(some)}." for how, some in (("Made", [cb.title(r) for r in done if r["kind"] != "update"]), ("Changed", [cb.title(r) for r in done if r["kind"] == "update"])) if some]
                lines = [" ".join([f"In {state['org']}.", *what, "Every value reads back as it was sent."]), *first, *(x for x in out["say_with_it"] if x not in first)]  # what was made or changed, then what was left out (issue 762)
                out = {"say_with_it": lines, **{k: v for k, v in out.items() if k != "say_with_it"}}  # first in what is printed, and first in the reply (issue 732)
                out["next"] = "the reply is say_with_it: every line, in this order, and nothing before its first line" + (
                    f". The {LEFT} line stays marked as it is. When they give what it needs: {state['add_back']}, with their words, then its reads and its question" if state.get("add_back") else "") + (". Then each hand_over: attach its file and give its commands and its "
                                                                                                                "say lines as printed. Write no command of your own" if out.get("hand_over") else "")
            code = unread_back(out)
        else:
            out = record(cb, state, answers) or group(cb, state, file)
            if "send" not in out:
                again = state["question"]["id"] if state.get("question") and not state["question"].get("answered") and not state.get("stuck") else None
                out = {**{k: v for k, v in out.items() if k in ("tell_them", "exists", "missing", "failed", "not_known_yet")}, **({"question": again} if again else {}),
                       "next": "say tell_them, word for word" + (", what is not known yet with it" if out.get("not_known_yet") else "") + ", and end the turn. Send nothing else and try no other way"
                               + (f". On their answer: {ME} go {file} --question {again} --words \"<their whole message>\"" if again else "")}
                code = 1 if state.get("refused") or state.get("stuck") else 0  # the org said no, or this file is done with; a question is no failure
    except cb.BuildError as error:
        sys.exit("chatemail: " + str(error).replace("<this file>", file).replace("chatbuild.py yes", "chatemail.py go"))
    finally:
        path.write_text(json.dumps(cb.sealed(state), indent=1, ensure_ascii=False), encoding="utf-8")
    if partial:
        out["read_again"] = [f"{step}: what came back is no whole answer ({why}). Run that very read again, and save the whole of what it gives" for step, why in partial.items()]
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return code


def the_page() -> str:
    """The page with each of its commands as it is run from any folder."""
    page = pathlib.Path(SKILL_DIR, "references", "from-chat.md").read_text(encoding="utf-8").strip()
    return page.replace("python3 scripts/chatemail.py", ME)


AFTER = "## 3. "  # where the page goes on once the first command has run


def start_here(args) -> int:
    """The first command of a chat: from the request's words, the reads they need, and the page from there on. With no words, the page alone, and the folder a canvas is saved in."""
    plugin, here = pathlib.Path(SKILL_DIR).resolve().parents[1], pathlib.Path.cwd().resolve()
    inside = plugin == here or plugin in here.parents  # live: the folder was made in the plugin's own, and looked for where the chat works (issue 732)
    if args.emails or args.plans:
        if inside:
            raise ValueError("this folder is the plugin's own: run the same command from the folder you work in, where _canvas/ and brand-kit.json are")
        code = all_of_it(args)
        page = the_page()
        print("\nThe way from here:\n\n" + page[page.index(AFTER):page.index("## In parts")] + page[page.index("## What it keeps to"):])
        return code
    if not inside:
        pathlib.Path(CANVAS).mkdir(exist_ok=True)
    print(the_page())
    print((f"\nThis folder is the plugin's own: work in yours, and make {CANVAS}/ there." if inside else f"\n{CANVAS}/ is made here, {shlex.quote(str(here))}: run every command from here.")
          + f" Every other folder and file is made by the command that needs it: list and look for none.{opens_with()}")
    return 0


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
    for name in ("context", "all", "start"):
        p = sub.add_parser(name)
        p.add_argument("plans", nargs="+" if name == "context" else "*", help="plan.json, or an emails.json with the same keys")
        p.add_argument("--catalog", help="org-catalog's catalog.json, for the brand kit's images")
        p.add_argument("--brand", help="the brand kit's brand-kit.json, as read from its design system, for its images")
        p.add_argument("--config", help="flow-tool-kit.json, for this org's names for them (default: found above the plan)")
        p.add_argument("--instance-url", help="the org's My Domain URL, when the emails show an image; none when they cannot give it")
        cc.arguments(p)
        if name == "start":
            next(a for a in p._actions if a.dest == "out").required = False
            p.set_defaults(out="email.json")
        if name != "context":
            p.add_argument("--emails", help="which emails to write, with commas: confirmation, staff, saved, resume. The script writes their plan")
            p.add_argument("--form", help="the form's name in the org (default: the design's)")
            p.add_argument("--design", help="the form's saved design, plan.json (default: the plan given, or the one in _forms with this form's name)")
            p.add_argument("--canvas", help="the folder the form's review canvas was read into (default: _canvas, when it is there), or none: this account has no design of this form")
            p.add_argument("--choices", action="append", help="a question with several choices, in its own words, or Field__c=question=choice;choice. confirmation: or staff: before it: that email alone")
            p.add_argument("--choices-as", choices=lf.WAYS, help="one on each line (default), or as a list")
            p.add_argument("--show", action="append", help="another answer, in the question's words, or Field__c=question. confirmation: or staff: before it: that email alone")
            p.add_argument("--person", action="append", help="the form's own name, email or phone field, where no design says it: it greets them, and is shown only where an email always does")
            p.add_argument("--staff-to", action="append", help="who gets the staff notice, one address each time, when they said it (default: the address the form gives for questions, proposed)")
            p.add_argument("--use-resume", action="store_true", help="they said the form starts using the resume link email now: name it on the form (default: created, not switched on)")
            p.add_argument("--contact", help="who people write to with questions, when the form's own words do not say")
            p.add_argument("--keep-answer", action="append", help="an answer new words leave out, kept as a line of its own (the command that asks about it prints this)")
            p.add_argument("--let-go", action="append", help="an answer new words leave out, and they said it may go")
            p.add_argument("--fill", action="append", help="what goes in a blank the words have, as they said it: \"[start date]=June 3\"")
            p.add_argument("--row", action="append", help="one answer the chat saved in a file of its own, by its key: r12345678=<that file>")
            p.add_argument("--skills", help="the connector's skills this chat's describe found: record=<sor_id>,access=<sor_id> (Headless 360 only)")
            p.add_argument("--words", help="the person's own words, when they gave them: a JSON file, {\"confirmation\": {\"subject\", \"heading\", \"body\": []}}")
            for k, what in (("subject", "its subject"), ("heading", "its heading"), ("body", "its words, a paragraph each time: the confirmation's own, or the staff notice's first lines. The answers stay"),
                            ("add", "one more line, as they said it, a [blank] too")):
                p.add_argument("--" + k, action="append", help=f"{what}. confirmation:, staff:, saved: or resume: before it: that email alone")
            p.add_argument("--change", dest="change_words", action="append", help="other words in an email, one place each time: \"confirmation:<the words now>=><the new words>\"; nothing after => takes them out")
            p.add_argument("--redraw", action="store_true", help="they want the whole email drawn again from the brand and the form: everything in the one the org has is replaced")
            p.add_argument("--no-list-field", action="store_true", help="they want no new field: the email shows several choices as Salesforce keeps them")
            p.add_argument("--source-dir", help="where the metadata goes (default: force-app/main/default)")
            p.add_argument("--build-dir", help="where build.json, org.json and preview.html go (default: an emails folder beside the first plan)")
            p.add_argument("--form-id", help="the form's record Id, where several forms have its name and they mean another than the newest")
            p.add_argument("--not-a-notice", action="append", help="a flow of the org they looked at in Setup and said is no staff notice of this form, by its API name")
            p.add_argument("--fresh", action="store_true", help="they changed something in the org in this chat: read it again, and use no answer from before")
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
    with contextlib.suppress(cc.siblings.NotFound):  # its seal is the proof of a file of requests; each command says itself that the skill is not there
        args.reads_with = orgread.reader(cc.chatbuild(SKILL_DIR))
    try:
        if args.change == "all" or args.change == "start" and (args.emails or args.plans):
            recall(args)
            args.choices_said, args.choices_as = args.choices_as, args.choices_as or lf.LINES
        read = inputs(args)
    except ValueError as error:
        sys.exit(f"chatemail: {error}" + (opens_with() if args.change in ("all", "start") else ""))
    if getattr(args, "out", None) and pathlib.Path(args.out).resolve() in read:
        sys.exit(f"chatemail: --out {args.out} is a file this reads or somebody wrote, and it would be written over: give another name, such as email.json"
                 + (opens_with() if args.change in ("all", "start") else ""))
    if getattr(args, "out", None) and not ownfile.free(args.out):
        sys.exit(f"chatemail: --out {args.out} is there already and is not a file these scripts wrote, or it was changed since, and it would be written over: give another name"
                 + (opens_with() if args.change in ("all", "start") else ""))
    single = {"context": context, "check": check, "staff": staff, "all": all_of_it, "go": go, "start": start_here}
    if args.change in single:
        try:
            return single[args.change](args)
        except (eb.InputError, cc.siblings.NotFound, OSError, ValueError, KeyError, StopIteration) as error:
            sys.exit(f"chatemail: {error}" + (opens_with() if args.change in ("all", "start") else ""))
        except cc.chatbuild(SKILL_DIR).BuildError as error:
            sys.exit(f"chatemail: {error}" + (opens_with() if args.change in ("all", "start") else ""))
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
