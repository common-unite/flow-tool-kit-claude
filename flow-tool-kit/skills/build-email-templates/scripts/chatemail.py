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
import confirmation  # noqa: E402  (beside this file) what stands between a form and its confirmation
import brandimages  # noqa: E402  how a picture gets into an org, by hand
import emailbody  # noqa: E402  its plain-text version
import emailedit  # noqa: E402  (beside this file) a change to an email the org has, in the email as it is
from emailblanks import no_blank  # noqa: E402,F401  (beside this file)
import plainyes  # noqa: E402  shared: the one rule for a yes
import emaillook  # noqa: E402  the letterhead, and which addresses are links
import emailgate  # noqa: E402
import emailfirst  # noqa: E402  a copy of another form's email, made this form's own
import emailshort  # noqa: E402  the question and the reply, in few words
import emailways  # noqa: E402  every change to an email besides other words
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
from emailbase import ADDRESS, AskThem, CHANGE_IT, DIFFERS, ME, MERGE, N, NUMBER, NoDraft, ON_FORM, TellThem, ToFix, WORDS, again, by_label, command_file, holds, in_quotes, inputs, made_on, one_row, place, shown, shows, subject, told, words  # noqa: E402,F401
from emailasked import ASKED_FOR, declined, drafted_now, EVERY, LEFT, NOBODY, OTHER, addressed, asks_of, changed_words, changes_said, drop_asked, drop_changes, drop_way, in_words_of, left_line, recall, remember, said_so_far, staff_every, staff_list, stay_or_go, told_of, steps_said, without_blanks, words_given  # noqa: E402,F401
from emailsends import ACCESS_BACK, EMAILS_BACK, TOGETHER, access_apart, group, record, skills_given, to_look_up, told_apart  # noqa: E402,F401
from emailyes import not_taken, which_said, with_their_words  # noqa: E402,F401
import onequestion  # noqa: E402  shared: the one place that words a question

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
    who, keep = who_it_is(args, org)
    short = emailshort.Said(onequestion.listed(found.get("forms") or [found["label"]]))
    short.fields(new)
    short.staff([NOBODY] if waits else [], [])
    short.new(found["label"], short.form, subject(found))
    if ask_naming:
        short.add(1, "The form uses it only once you say so: that is the next question." if forms else "The form is not in your org yet, so nothing uses this until it is built.")
    elif forms:
        short.add(0, emailshort.LIVE if "Real people" in used else "The form names it already, so it uses it as soon as it is there.")
        if "It is not sent while" in used:
            short.dark(emailshort.SWITCHED_OFF.format(onequestion.listed(ON_FORM[u] for u in found["uses"] if u in ON_FORM)))
    full = [f"A new email template, {found['label']}, for the form {', '.join(found.get('forms') or [])}. Its subject: {found['record']['Subject']}", *onequestion.folded(lines), used, "No email is sent.", *who]
    return {"change": "email", "keep": {**keep, **short.keep(full)},
            "next": cc.NEXT + ("" if ask_naming or not forms else ". There is no naming question after it: the form names it already") + f". {emailshort.ask_for_all(args.out)}",
            "requests": [*before, cc.create(cb, "email", "EmailTemplate", record, f"The email template {found['label']}: created.", taken_soql)],
            "question": short.put(org, "create", "all of it" if new else "it", [found["label"]], who)}


def spelled_here(fields: list[dict], org) -> list[str]:
    return [f"{org.namespace}__{f['name']}" if org.namespace else f["name"] for f in fields]


def still_needed(form: dict, row: dict, between=None) -> list[str]:
    """What else has to be true before a person gets the email: a submission that becomes a Contact or Lead, and the access of whoever
    fills the form in and whoever the email is sent as (package-behaviour.md, Who needs what)."""
    confirms, out = (form.get("settings") or {}).get("Email_Template_Name_Confirmation__c"), []
    if confirms:
        out += (between or confirmation.of(row, anonymous=bool(form.get("anonymous")))).whole(row.get(confirmation.CONVERSION))
    if form.get("guests"):  # never of a form nobody said that of (issue 826: a form for signed-in families was told it)
        opens = f"the permission set {form['permission_set']}" if form.get("permission_set") else "a permission set of yours"
        out.append(f"People who are not signed in fill in this form: the site's guest user needs Form (Flow User), and Read and Edit on the form's own fields ({opens}), both given in Setup. Without them the answers this email shows "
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


def to_start(given: dict, labels: dict, row: dict | None = None) -> str:
    """The one line for the person: what turns sending on, never written from chat. row: the form as it is: what is on there already is not to be turned on (issue 826)."""
    said = {k: label + ("" if given[k] is True else f" ({given[k]})") for k, label in labels.items() if given.get(k) and (row or {}).get(N + k) != given[k]}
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
    said = lambda x: str(x).replace("_", " ") if x else "none"  # noqa: E731
    lines = [f"- Its {ON_FORM[CALLED[k.removeprefix(N)]]} becomes {said(v)} (now {said(row.get(k))})" for k, v in changes.items()]
    lines += [f"{' and '.join(on)} {'is' if len(on) == 1 else 'are'} already on for this form, so real people get the new email from then on."] if on else []
    if any(not NAMES[k.removeprefix(N)] for k in changes):
        lines.append("The resume link and the start invitation have no switch: naming their template is what makes it the one real people get.")
    return changes, lines


def on_the_form(short, form: dict, row: dict, wanted: dict, changes: dict, moving: set, cb, between=None) -> None:
    """What the form does with the emails, and whether anybody gets them, in few words. between: confirmation.of this form. moving: the names of the emails that are new, or say something else after this."""
    old = [str(row[k]).replace("_", " ") for k in changes if row.get(k)]
    if changes:
        short.uses(row["Name"], len(changes), old)
    use = {k: CALLED[k.removeprefix(N)] for k in wanted if k in changes or wanted[k] in moving}
    switch = {k: N + NAMES[k.removeprefix(N)] for k in use if NAMES[k.removeprefix(N)]}
    between = between or confirmation.of(row, anonymous=bool(form.get("anonymous")))
    confirms = [k for k in use if use[k] == "confirmation"]
    stuck = confirms if between.stuck else []
    if stuck:
        short.dark(between.question())
        short.later(between.next_step())
    elif confirms and between.anonymous:
        short.add(1, confirmation.UNSIGNED)
    if any(k not in stuck and (k not in switch or row.get(switch[k]) is True) for k in use):
        short.goes_out()
    off = [k for k in switch if row.get(switch[k]) is not True]
    if said := onequestion.listed(ON_FORM[use[k]] for k in off if k not in stuck):
        short.dark(emailshort.SWITCHED_OFF.format(said))
    if off := onequestion.listed(ON_FORM[use[k]] for k in off if k not in stuck or between.converts):  # else the one next step says it
        short.later(emailshort.TURN_ON.format(off))
    if form.get("guests") and use:
        short.later("People who are not signed in need access to the form's questions. Ask me how to open them.")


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
    rows = org.rest(f"SELECT Id, Name, {', '.join(sorted({*wanted, *sends, *confirmation.READ}))} FROM {FORM_TEMPLATE} WHERE {where}")
    if len(rows) != 1:
        raise ValueError(f"{len(rows) or 'no'} Form Template{'s are' if len(rows) != 1 else ' is'} named {form['form_template']}: build the form first, or "
                         "put its Id in the plan")
    row, called = rows[0], sorted(set(wanted.values()))
    start, needed = to_start(form.get("settings") or {}, cb.SENDING, row), still_needed(form, row)
    have = org.rest(f"SELECT Id, DeveloperName, {', '.join(KIND)} FROM EmailTemplate WHERE DeveloperName IN ({cc.quoted(called)})") if called else []
    for name in called:
        mine = [r for r in have if r["DeveloperName"] == name]
        if len(mine) != 1 or any(mine[0].get(k) != v for k, v in KIND.items()):
            raise ValueError(f"the email template {name} is " + ("not in the org yet: create it first" if not mine else "there more than once" if len(mine) > 1
                             else "not one the form can use (a Lightning template on Form Submission)") + ". Nothing is set")
    changes, lines = naming(form, row, wanted, cb)
    if not changes:
        return {"nothing_to_do": f"the Form Template {row['Name']} already names these email templates. " + " ".join(filter(None, [start, *needed]))}
    who, keep = who_it_is(args, org)
    short = emailshort.Said(row["Name"])
    on_the_form(short, form, row, wanted, changes, set(wanted.values()), cb)
    full = [f"The form {row['Name']} then uses {'this email' if len(changes) == 1 else 'these emails'}:", *lines, "Nothing else on the form is changed.", *who]
    return {"change": "email settings", "next": f"{cc.NEXT}. {emailshort.ask_for_all(args.out)}", "keep": {**keep, **short.keep(full), "then_say": list(filter(None, [start, *needed]))},
            "requests": [name_it("form", row, changes, cb)], "ids": {"form": row["Id"]},
            "question": short.put(org, "name", f"{'it' if len(changes) == 1 else 'them'} on the form", [row["Name"]], who)}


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


def named_pictures(args, kit: dict, look: dict, org_id, beside) -> dict:
    """{the logo or the banner that was asked for: its name in this org}: the design's or this org's own, else the name it is to have when somebody loads it, looked for with the rest (issue 784)."""
    asked = {what.partition("=>")[0].strip().strip("\u201c\u201d\"").casefold() for what in (ep.for_email(x)[1] for x in args.picture or [])} & {"logo", "banner"}
    have = {**eb.brand_from(eb.read_json(args.catalog, "catalog") or {}, kit, eb.kit_names(kit, str(beside), org_id, args.config))[2], **(look.get("assets") or {})} if asked else {}
    return {role: str(have.get(role) or f"asset:{brandimages.suggested_name(kit.get('brandName'), role)}") for role in sorted(asked)}


def no_pictures(args, cb, reader, asked: dict, assets: list[dict]) -> TellThem | None:
    """What is said where pictures that were asked for ({role: name}) are not ones mail clients can load from this org: why, each step to put them there, and that nothing was drafted or written; None where
    every one can be used. All of them at once, and each read that looked for one is made again next time (issue 784: with two asked for, the one that was loaded since was never looked for)."""
    said = [x for role, name in asked.items() if (x := no_picture(args, cb, reader, role, name.removeprefix("asset:"), assets))]
    if not said:
        return None
    reader.let_go({name for _, name, _, _ in said})
    roles, one = [role for role, _, _, _ in said], len(said) == 1
    for role in asked:
        drop_way(args, "picture", role)
    kinds = " and the ".join(roles)
    return TellThem(f"The email is as it was: {'; '.join(why for _, _, why, _ in said)}. Nothing was drafted, and nothing was written. I cannot upload a picture from chat, and you can:\n" + "\n".join(step for _, _, _, step in said)
                    + f"\nThen tell me {'it is' if one else 'they are'} there, and I show you the email with the {' and the '.join(asked)} in it.",
                    f"say tell_them, word for word, and end the turn: it is all there is to say, so read no script and no --help for it. When they say the {kinds} {'is' if one else 'are'} there: "
                    f"{again(args, *(f'--picture {role}' for role in asked))} (below other words: that option as they first asked it)")


def no_picture(args, cb, reader, role: str, name: str, assets: list[dict]) -> tuple[str, str, str, str] | None:
    """(which picture, its name, why it cannot be used, what to do), None where it can."""
    if name.startswith("https://"):
        return None
    row = next((a for a in assets if name in (a["DeveloperName"], f"{a.get('NamespacePrefix')}__{a['DeveloperName']}")), None)
    if row and row.get("IsVisibleByExternalUsers"):
        return None
    picture = (eb.read_kit(args.brand).get("images") or {}).get(role) or {}
    org = orgread.read(cb, reader.saved[cb.row_key(cb.ORGANIZATION)], cb.ORGANIZATION)[0].get("Name") or "your org"
    why = f"the {role} is in {org}, and people who are not signed in cannot see it, so no email could show it" if row else f"{org} has no {role} under the name {name}" + ("" if picture else f", and your brand kit has none either")
    step = brandimages.picture_step(1, {"role": role, "do": "public" if row else "upload", "name": name, "file": picture.get("file"), "label": None if row else name.replace("_", " ")}).partition(". ")[2]
    return role, name, why, step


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


def compare(cb, state: dict, rows: dict, out_file, again: str) -> dict:
    """What was read back against what was sent, and a way on: templates that differ are put right by one more question of their own.
    `again` is how the person's next step is said for a form whose fields differ."""
    sent_steps = [r["step"] for r in state["requests"] if r["kind"] != "read" and r.get("object") in ("EmailTemplate", FORM_TEMPLATE)]
    out = cb.check(state, rows)
    who = list(filter(None, [out.pop("say_too", None)]))  # as whom it was written, or that it could not be checked (build-template's whichorg.told)
    if still := state.get("still_differs"):  # a correction: what the read back before it found, and this one does not put right (issue 716)
        right = out["passed"]
        out.update(passed=False, still_differs=still)
        if right:
            return {**out, **({"say_too": who[0]} if who else {}), "next": f"Say that the email is right now, then {'say_too, then ' if who else ''}each line of still_differs: it was found before this correction, which did not touch it. Never say that every value "
                                   f"reads back. For the form's fields run {again} again: it reads the form, and asks only for what differs. A field, or the access to it, the person looks at "
                                   "in Setup."}
    if out["passed"]:
        first = [x for x in state.get("then_say") or [] if x.startswith(LEFT)]
        short = [{sf.NOT_SENDING: "The staff notice does not send yet: the file I attach has to be put in your org first.", sf.SENDING: "The staff notice you have goes on until the file I attach is put in your org.",
                  sf.NEW_ONE: "The new staff notice does not send yet: the file I attach has to be put in your org first."}[k] for x in state.get("then_say") or [] for k in (sf.NOT_SENDING, sf.SENDING, sf.NEW_ONE) if x.startswith(k)]
        return {**out, "reply": emailshort.after(state, [*first, *short]), "say_with_it": [*who, *filter(None, [plainyes.not_acted_on(state.get("beside"))]), *(state.get("then_say") or []), UNCHECKED, UNSHOWN], **({"hand_over": state["hand_over"]} if state.get("hand_over") else {})}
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
        asked = cb.question(onequestion.put([*((0, emailshort.not_as_sent(cb.title(request).removeprefix("The email template "), wrong)) for request, _, wrong in emails), (0, f"I send {'it again as it was' if one else 'them again as they were'}. Nothing else in {'it' if one else 'them'} changes, and no email is sent."),
                                             *([(1, f"{onequestion.listed([f'{len(others)} more'])} differ too, and this does not put that right.")] if others else [])],
                                            "put", f"{'it' if one else 'them'} right", state["org"], of=("email", "email template"), lead=f"I will put this right in {state['org'].split(', through ')[0].split(' (')[0]}:"))
        made = cb.sealed({"change": "email fix", "org": state["org"], "namespace_check": state["namespace_check"], "requests": requests, "ids": ids, "done": [], "ask": asked["text"],
                          "question": asked, "details": emailshort.details([*lines, state.get("details") or ""]),
                          **{k: state[k] for k in ("then_say", "short", "hand_over", "signed_in", "as_user", "beside") if k in state}, **({"still_differs": others} if others else {})})
        ownfile.put(out_file, made)
        out.update(ask=made["ask"], question=made["question"]["id"], next=cc.NEXT + f". After it, chatemail.py check on this new file. {emailshort.ask_for_all(out_file)}")
    return out


def finished(cb, state: dict, out: dict) -> dict:
    """The answer once every value has read back: the reply in few words, and the full ones in the file."""
    done = [r for r in state["requests"] if r["kind"] != "read" and r.get("object") in ("EmailTemplate", FORM_TEMPLATE)]
    what = [f"{how}: {'; '.join(some)}." for how, some in (("Made", [cb.title(r) for r in done if r["kind"] != "update"]), ("Changed", [cb.title(r) for r in done if r["kind"] == "update"])) if some]
    hand = [x for one in out.get("hand_over") or [] for x in (*one["say"], *one["commands"])]
    state["details"] = emailshort.details([" ".join([f"In {state['org']}.", *what, "Every value reads back as it was sent."]), *out["say_with_it"], *hand])
    return {"say_with_it": out["reply"], **{k: v for k, v in out.items() if k not in ("say_with_it", "reply")}}  # first in what is printed, and first in the reply (issue 732)


def check(args) -> int:
    """The read back of one change made in parts (template, settings)."""
    cb = cc.chatbuild(SKILL_DIR)
    state, rows = cb.load(pathlib.Path(args.file)), cc.saved(args)
    partial = orgread.not_whole(cb, {**state, "comparing": True}, rows)
    out = compare(cb, state, rows, args.out, "chatemail.py settings")
    if out["passed"]:
        out = finished(cb, state, out)
        ownfile.put(args.file, cb.sealed(state))
        out["next"] = f"the reply is say_with_it: every line, in this order. {emailshort.ask_for_all(args.file)}"
    if partial:
        out["read_again"] = [f"{step}: {why}" for step, why in partial.items()]
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return unread_back(out)


def unread_back(out: dict) -> int:
    """0 where every value is right, or a question that puts a difference right is printed; 1 where a value differs and nothing here changes it, or one was not read."""
    return 0 if out["passed"] or out.get("question") else 1


# ---------------------------------------------------------------- all of it: one build, one question
BREAKS = "Each choice is on a line of its own."
PREVIEW = "What you see is a preview with made-up answers. Tell me what to change in it, or answer the question."
KEPT = " already are kept."


# ---------------------------------------------------------------- the plan, from short answers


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
        "\"<fieldName>=<customLabel>=<picklistOptionOverrides>\", as the answer has them ( *__ in a name is FlowToolKit__ ; a question of a section on Contact or another object is written by the FlowToolKit__ field that the section's own Submission_Field_Map__c copies it to, and one in a Repeater or a Table cannot be shown), with its staff: or confirmation: still before it, and --person \"<fieldName>\" for the first name, last name, "
        "email and phone of whoever fills the form in, where its labels say so (never a child's or a participant's; a section with no JSON and no component record, only FormQualifiedApiName " + ep.CONTACT_COMPONENT + ", asks " + ", ".join(N + f for f, _ in ep.CONTACT_ASKS) + "), or --person none when it asks none")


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
    if args.form:
        of_now(cb, reader, args, uses)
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
    # the org has an email that might be changed, whether a flow sends it to somebody else, or where the form by itself brings it to nobody (issue 830)
    whole = "staff" in uses or any(map(may_change, there)) or "confirmation" in uses and any(map(confirmation.asks_about_flows, rows))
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
    as_typed = {u: typed_in(args, u, known, uses) for u in uses} if args.between else {}
    who, nobody = ep.who_said([x for x in args.person or [] if x.lower() != "none"], known)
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
    if nobody and known and not waiting:  # said to nobody before: the draft came back with no greeting, and the chat wrote one of its own (issue 784)
        args.person = [x for x in args.person if x not in nobody]
        names = list(dict.fromkeys(ep.label_of(q) for q in known if ep.first_name(q)))
        raise ToFix(f"no one question of this form is {' or '.join(repr(x) for x in nobody)}, so nobody is greeted. Its first names: {'; '.join(names) or 'none'}", "--person \"<one of its first names>\"")
    written = {u for u, e in ((design or {}).get("emails") or {}).items() if isinstance(e, dict)}
    greets = look and not args.person and not {"confirmation", "staff"}.isdisjoint(set(uses) - written)  # who the person is comes from the form alone
    if look and (lost or more or greets):
        drop_asked(args, [*lost, *more])
        option = " ".join([*(["--show \"<as look_at says>\""] if more else []), *(["--choices \"<as look_at says>\""] if lost else []), "--person \"<fieldName>\"", ROWS])
        print(json.dumps({"say_first": [cc.siblings.version_line()], "reads": reader.needs, "each_once": once(), "look_at": {**look, "how": LOOK.format(whose=WHOSE.format(id=rows[0]["Id"]) if rows else NEWEST, asked=" and ".join(f'"{ep.for_email(x)[1]}"' for x in [*lost, *more]) or "who the person is")},
                          "next": f"one message for all of them. Save each answer of `reads` whole under its key in answers.json, then run this with what look_at says: {again(args, option)}"}, indent=1, ensure_ascii=False))
        return None, []
    who = [{**q, "fills": True} for q in who]  # --person: who fills it in, as they said it
    people = {p: q for p in (ep.FIRST, ep.LAST, ep.EMAIL, ep.PHONE) for q in reversed([*who, *also, *known]) if ep.bare(q["field"]) == p}
    title = " ".join(filter(None, [form, *(str(((design or {}).get("template") or {}).get(k) or "") for k in ("Name", "Title__c", "Header_Title__c"))]))
    by_name, no_name = ep.greeted_by(title, known, [x for x, _ in unshown], who)
    by_name = [by_name] if by_name else []
    several = [{**q, "several": True} for q in several]
    cannot = list(dict.fromkeys([*unshown, *((q["label"] or ep.bare(q["field"]), PICTURE) for q in known if q.get("no_words"))]))
    if every_answer(args) and cannot:
        left_said = "Not shown in any email: " + " ".join(f"{', '.join(label for label, w in cannot if w == why)}: {CANNOT[why]}." for why in dict.fromkeys(w for _, w in cannot))
    else:
        left_said = ""
    names = {n for q in [*several, *also, *people.values(), *by_name] for n in ep.spellings(q)} | ({N + "Internal_Resume_Link__c"} if {"saved", "resume"} & set(uses) else set())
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
    kit, found = eb.read_kit(args.brand), rows[0] if rows and row else {}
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
        args.pictures_asked = named_pictures(args, kit, look, cb.checked_org(row)["org_id"], out)
        look["assets"].update(args.pictures_asked)
        if images := pictures_of(args, kit, [look], cb.checked_org(row)["org_id"], out):
            reader.ask(pictures_soql(images))  # with the rest, not a trip later
    if reader.needs:
        reads_out(args, fix)
        return None, []
    if fix:
        raise fix
    for q in [*several, *also, *people.values(), *by_name]:
        q["field"] = ep.stored(q, fields)
    given = {u: json.loads(eb.lh.MERGE.sub(lambda m: "{{" + ep.stored({"field": m[1]}, fields) + "}}", json.dumps(e, ensure_ascii=False))) for u, e in given.items()}
    args.form_now = rows
    args.ref_rows, args.there_names = ref_rows(cb, reader, args), {t["DeveloperName"].casefold() for t in there}
    called = ep.names_for(found["Name"], uses, called_already, dict(named_on(found)), {t["DeveloperName"] for t in there}, row["Name"], right)
    args.numbered_too = {called[u]: str(e["name"]) for u, e in called_already.items() if e.get("name") and u not in ep.SHARED and ep.with_its_number(found["Name"], str(e["name"]), ep.ENDINGS[u]) == called[u]}
    typed = {u: e["name"] for u, e in given.items() if e.get("name")}  # a name they gave with the words
    args.its_own = {u: t for u, t in its_own_ones(args, uses, there, found, {u: e.get("name") for u, e in called_already.items()}).items() if typed.get(u) in (None, t["DeveloperName"])}
    args.copied = {} if args.redraw else to_copy(args, uses, there, found, given, set(drawn))
    edits = set() if args.redraw else {*args.its_own, *args.copied}
    called.update({u: t["DeveloperName"] for u, t in {**args.reused, **args.its_own}.items()})
    address = re.match(r"https://[\w.-]+\.my\.salesforce\.com(?=/)", str(found.get(N + "Form_Banner_Image_URL__c") or ""))
    args.instance_url = args.instance_url or (address[0] if address else None)  # the org's own address, as the form has it: nobody is asked for it
    plan, told = ep.compose(found, design, kit, uses, called, several, also, {p: q["field"] for p, q in people.items()}, lambda text: bool(eb.CONTACT.search(eb.plain(text))),
                            way=args.choices_as, staff_to=args.staff_to or (), contact=args.contact, given=given, assets={"logo": asset} if asset else None,
                            listed=staff_list(args), who=list(people.values()), every=staff_every(args), greets=by_name[0]["field"] if by_name else "", no_name=no_name, typed=as_typed)
    args.no_name = {(found["Name"], u): x for u, e in plan["emails"].items() if isinstance(e, dict) and (x := e.pop("no_name", None)) and u not in edits}
    if pictures := getattr(args, "pictures_asked", None):
        plan["assets"] = {**(plan.get("assets") or {}), **pictures}
    if edits:
        args.asked_names = {ep.bare(q["field"]): q for q in [*ep.of_design(design or {}), *known]}
        plan["emails"].update({u: {**plan["emails"][u], "asks": asks_of(args, u, given.get(u) or {}, [*several, *also]), **({"from": args.copied[u]["DeveloperName"]} if u in args.copied else {})} for u in edits})
        greets = {**{p: q["field"] for p, q in people.items() if p != ep.FIRST}, **({ep.FIRST: by_name[0]["field"]} if by_name else {})}
        for u in args.copied:
            plan["emails"][u]["asks"] = emailfirst.fitted_to(plan["emails"][u]["asks"], args.copied[u], u, greets, known, found["Name"], no_name)
            if points := plan["emails"][u]["asks"].get("points"):  # the fields those lines show from now on, as the org has them: in the read of all of the form's questions, nearly always
                ways = {n for _, now, _ in points for x in ep.spellings({"field": now.strip("{}")}) for n in (x, f"{space}__{x}" if space and x.count("__") == 1 else x)}
                fields.update({r["QualifiedApiName"]: r for r in fields_read(reader, ways - set(fields), alike, space)})
                if reader.needs:
                    reads_out(args)
                    return None, []
                plan["emails"][u]["asks"]["points"] = [[was, "{{" + ep.stored({"field": now.strip("{}")}, fields) + "}}", said] for was, now, said in points]
            if getattr(args, "keep_with", None):
                plan["emails"][u]["asks"]["notes"] = [*(plan["emails"][u]["asks"].get("notes") or []), "Your new words take the place of what is taken out. Tell me if a line of it should stay."]
        told = [x for x in told if not x.startswith("The confirmation's words are")]
        told.append(f"Only what was asked for changes in the {' and the '.join(ON_FORM.get(u, 'staff notice') for u in uses if u in edits)}: everything else in it is as your org has it.")
        told += [f"The {ON_FORM.get(u, 'staff notice')} {'the form names' if u in FIELD_OF else 'its flow has'}, {t['Name']}, is not one I made for this form: what you asked for is made in a copy of it, and that one stays as it is." for u, t in args.copied.items()]
    if reworded := {u: drawn[u] for u in given if u in drawn and u not in edits}:
        plan = none_lost(args, plan, reworded)
    if kept_words := [u for u in drawn if u not in edits]:
        told.append("The words written for " + " and ".join(ON_FORM.get(u, "staff alert") for u in kept_words) + KEPT)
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


DRAWN, GAVE, GIVES = f", as the form's design has it{OTHER}", f", the address you gave for questions{OTHER}", f", the address the form gives for questions{OTHER}"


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
        raise ToFix(f"{' and '.join(passed)}: these emails are written in a plan, so which answers they show is in it. Write the answer into that email's `body` there, a list of "
                    "paragraphs, where it belongs, as {{<its field's API name>}}, such as \"We have you down for {{Camp_Week__c}}.\", and run the command below as it is", "")
    there = {u for p in plans for u, e in (p.get("emails") or {}).items() if u in eb.USES and isinstance(e, dict)}
    for option in ("subject", "heading", "body", "add"):
        for use in {ep.for_email(x)[0] for x in getattr(args, option) or []} - {None} - there:
            raise ValueError(f"--{option} is for the {use} email, and this plan has none: {', '.join(sorted(there))}")
    if args.staff_to and "staff" not in there:
        raise ValueError(f"--staff-to is for the staff email, and this plan has none: {', '.join(sorted(there))}")
    return sorted(there)


def who_it_is(args, org) -> tuple[list[str], dict]:
    """(the question's line on who the connector is signed in as, what the file of requests holds of it). The read of the org that comes before every question says the user too (orgread.py), so the
    question names both; the one after the yes says them again, and another user is a stop (issue 784: the question said the user could not be checked, and nothing had read it)."""
    import whichorg  # build-template's, found with chatbuild
    row = org.reader.saved.get(org.cb.row_key(org.cb.ORGANIZATION)) if getattr(org, "reader", None) else None
    user = (orgread.read(org.cb, row, org.cb.ORGANIZATION)[0] if row is not None else {}).get("User")
    if user:
        return [f"It is made as {whichorg.named(user)}."], {whichorg.FLAG: True, "asked_as": user}
    return [whichorg.before(None)], {whichorg.FLAG: True}


def another_user(cb, state: dict, folder: pathlib.Path) -> dict | None:
    """What is said where the connector is signed in as another user than the question named, or does not say who: nothing was written, that question is over, and the next one reads the org and its user again. The
    question says the user is read again before anything is written, so without that read nothing is (issue 784)."""
    import whichorg
    asked, now = state.get("asked_as"), state.get("signed_in")
    writes = {r["step"] for r in state["requests"] if r["kind"] != "read"} & {*(state.get("done") or []), *([state["out"]] if state.get("out") else [])}
    if not asked or (str(asked["Id"])[:15] == str(now["Id"])[:15] if now else state.get("as_user") != whichorg.UNREAD or bool(writes)):
        return None
    key = cb.row_key(cb.ORGANIZATION)
    for kept in kept_files(folder):
        held = json.loads(kept.read_text(encoding="utf-8"))
        for answers in (held.get("answers") or {}, (held.get("aside") or {}).get("answers") or {}):
            answers.pop(key, None)
        ownfile.put(kept, held)
    state["stuck"] = (f"Nothing was written. The question named {whichorg.named(asked)}, and the connector is signed in as {whichorg.named(now)} now. Sign in as the first one, or tell me the second one "
                      "is right: ask for the change once more, and the new question names whoever is signed in then.") if now else (
                      f"Nothing was written. Your yes is for {whichorg.named(asked)}, and I could not read again who the connector is signed in as. Ask for the change once more: I read it again, and the new "
                      "question says who it is, or that I cannot see it.")
    state["other_user"] = True
    return {"tell_them": state["stuck"]}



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
        alone = not staffed and any((p.get("emails") or {}).get("confirmation") for p in plans) and any(map(confirmation.asks_about_flows, own or []))
        args.flow_rows = flows_read(reader, True, bool(staffed) or alone)  # with the rest of them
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
    if said := no_pictures(args, cb, reader, getattr(args, "pictures_asked", None) or {}, here["assets"]):
        raise said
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
        for role in ("logo", "banner"):  # one the org does not have is not asked for again with the next words
            if f"the brand kit's {role} is not in this org as a public picture" in said.getvalue():
                drop_way(args, "picture", role)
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
    return f"SELECT Id, {', '.join(RECORD)}, Body, EnhancedLetterheadId FROM EmailTemplate WHERE DeveloperName IN ({cc.quoted(sorted(names))})"


RESUMES = "Resume_Link"  # how the organization's one resume email ends (emailplan.ENDINGS): its name comes from the org's, which is not read yet


def there_soql(names, ending: str | None = None, called=(), whole: bool = False) -> str:
    """Which of these the org has, with no email's HTML: what the question rests on. A name with a % is every name like it.
    `called`: what the new ones would be called, to people. `whole`: with what each says, so one of this form's own is compared in the same read (issue 732: that was a third message)."""
    return (f"SELECT Id, Name, {', '.join(x for x in RECORD if x != 'Name') + ', Body, EnhancedLetterheadId' if whole else 'DeveloperName, ' + ', '.join(KIND)} FROM EmailTemplate WHERE "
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
    if ending == ")":
        return f"{stem}{mark}%{ending}" if len(stem) <= room else f"{stem[:room].rstrip('_ ')}%{ending}"
    if len(stem) > room:  # as it is cut for a number of any length: a word before the form's own number may go (ep.name_of)
        stem = os.path.commonprefix([stem[:room], ep.name_of(stem, f"{ending}_{10 ** 6}")]).rstrip("_ ")
    return f"{stem}%{ending}%"  # its number after what it is for, and before it as it was up to 2.2.104


SLOTS = [N + f for f in NAMES]


def refs_soql(names) -> str:
    """Every form of the org that names one of these templates, in any of the places a form names one: whose an email is turns on it, never on how it is called (issue 732)."""
    return f"SELECT Id, Name, {', '.join(SLOTS)} FROM {FORM_TEMPLATE} WHERE " + " OR ".join(one_of(slot, names) for slot in SLOTS)


def refs_read(args, reader, names, asked=()) -> None:
    """The forms that name one of these, each name asked for once. `asked`: names a read of this run asked for."""
    held = args.__dict__.setdefault("refs", [])
    if more := uncovered(names, [n for soql in held for n in read_for(soql)[0]]):
        made = uncovered([m["DeveloperName"] for m in getattr(args, "made", None) or []], more)  # made earlier in this chat: in the same read, whether a form names them still
        held.append(refs_soql([*more, *made]))
        reader.ask(held[-1])


def may_change(t: dict) -> bool:
    """Whether a template the org has may be one of a form's own: the shared resume email never is."""
    return all(t.get(k) == v for k, v in KIND.items()) and not t["DeveloperName"].endswith(RESUMES)


def ref_rows(cb, reader, args) -> list[dict]:
    """The forms those reads gave, each once."""
    rows = {r["Id"]: r for soql in args.refs for r in reader.ask(soql)}
    for r in (getattr(args, "seen", None) or {}).get("form") or getattr(args, "form_now", None) or []:  # this form as it was read for this very ask
        if r["Id"] in rows or named_on(r):
            rows[r["Id"]] = {**rows.get(r["Id"], {}), **{k: r.get(k) for k in ("Id", "Name", *SLOTS)}}
    return list(rows.values())


def read_for(soql: str) -> tuple[list[str], list[str]]:
    """(the developer names a read of the templates, or of the forms that name them, asks for, the names people see)."""
    own, seen = [], []
    for column, said in re.findall(r"(?:^| OR )(\w+) (?:IN \(|LIKE )((?:'(?:[^'\\]|\\.)*'(?:, )?)+)", soql.partition(" WHERE ")[2]):
        (seen if column == "Name" else own).extend(re.sub(r"\\(.)", r"\1", n) for n in re.findall(r"'((?:[^'\\]|\\.)*)'", said))
    return own, seen


def likely_names(form: str, design: dict | None) -> list[str]:
    """The names this form's emails nearly always have, known before the form is read: its own, the ones its design draws and the ones it is saved with."""
    template, emails = (design or {}).get("template") or {}, (design or {}).get("emails") or {}
    own = {ep.name_of(form, ep.ENDINGS[u]) for u in ("confirmation", "staff")}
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
    base, out = ep.name_of(str(row["Name"]), ep.ENDINGS.get(use, "")).casefold(), []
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
    if steps_said(args, use) or set(given.get(use) or {}) - {"name"}:
        return True
    return use not in drawn and bool(told_of([*(args.show or []), *(args.choices or [])], use) or use != "staff" and args.contact)


def to_copy(args, uses, there: list[dict], row: dict, given: dict, drawn: set) -> dict:
    """{email: the template this form sends today, which is not its own}: whatever is asked for in "the confirmation" is a change to that one, made in a copy of it that is this form's
    (issue 762: an older email the form no longer named was changed, and the form was given it back; and with a saved design, a new subject alone took all its words out). Only --redraw draws from
    the design. A copy that is there and that nothing uses, since the form was never given it, is the one (args.reused): no second one is made."""
    out = {}
    for use in (u for u in uses if u not in ep.SHARED and u not in args.its_own and u not in (getattr(args, "drafted", None) or [])):  # they ask for a change in the draft they were just shown
        now = {x.casefold() for x in sent_now(args, use, row)}
        held = [t for t in there if t["DeveloperName"].casefold() in now and may_change(t) and str(t.get("HtmlValue") or "").strip()]
        if asked_in_one(args, use, given, drawn) and len(held) == 1:
            out[use] = held[0]
            names = {x.casefold() for r in args.ref_rows for _, x in named_on(r)} | {x.casefold() for x in sent_by(args, str(row["Name"]), row["Id"])}
            done = {m["DeveloperName"].casefold() for m in getattr(args, "made", None) or []}  # finished in this chat, with what they asked for in it: it is not written over (issue 773)
            left = [t for t in there if t["DeveloperName"].casefold() not in now | names | done and is_its_own(args, use, t, row) and emailedit.alike_ones(t, held[0])]
            if left and not (given.get(use) or {}).get("name"):
                args.reused[use] = left[0]
    return out


def why_a_number(args, t: dict, was: str, there: list[dict]) -> str:
    """Why a new email has a number, from what holds the name without it in this org (issue 784: the reason was told of an email that had another name)."""
    label = t["label"].rpartition(" (")[0]
    by_name = next((x for x in there if x["DeveloperName"].casefold() == was.casefold()), None)
    holds = by_name or next((x for x in there if str(x.get("Name")).casefold() == label.casefold()), None)
    of = list(dict.fromkeys(str(r["Name"]) for r in getattr(args, "ref_rows", None) or [] if any(str(v).strip().casefold() == (holds["DeveloperName"] if holds else was).casefold() for _, v in named_on(r))))
    forms = f"the form{'s' * (len(of) > 1)} {' and '.join(of)}"
    if by_name:
        return (f"Your org has another email named {holds['DeveloperName']} already" + (f", for {forms}" if of else "") + f", so this one has a number: {t['name']}. The other one is not changed.")
    if holds:
        return (f"Your org has another email called {holds['Name']} already ({holds['DeveloperName']}" + (f", for {forms}" if of else "") + "), so this one has a number, and you can tell them apart.")
    return f"{was} is the name {forms} {'have' if len(of) > 1 else 'has'} for an email of {'their' if len(of) > 1 else 'its'} own, so this one has a number: {t['name']}." if of else \
        f"Another email made here is named {was}, so this one has a number: {t['name']}."


def replaced(args, t: dict, record: dict, there: list[dict], rows: list[dict]) -> list[tuple[dict, list[str]]]:
    """[(an email a form sends today that this new one takes the place of, and is no copy of; the lines that say so, with all of it that goes)]."""
    out = []
    for use, row in ((u, r) for u in t["uses"] if u not in ep.SHARED for r in rows if r["Name"] in t["forms"]):
        for name in sent_now(args, use, row):
            if name.casefold() != t["name"].casefold() and (now := next((x for x in there if x["DeveloperName"].casefold() == name.casefold()), None)) and (goes := emailgate.goes(now, record)):
                out.append((now, [f"  It is a new email and no copy of {now.get('Name')} ({name}), which {'the form names' if use in FIELD_OF else 'its flow has'} now: what that one says is replaced. What goes:", *(f"    {x}" for x in goes)]))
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
            marks.setdefault(key, (k, name == ep.name_of(form, ep.ENDINGS.get(use, "")) or shares(args, key)))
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


def of_now(cb, reader, args, uses) -> None:
    """The form's own row and the emails it names, where they were read for an ask before this one: used as they are (args.reuses), or read again in one message where that came to no question (draft_and_ask)."""
    since, soql = getattr(args, "asked_at", None) or 0, form_soql(str(args.form))
    row = held_form(cb, reader, args.form, args)
    if not row:
        return
    names = {str(row.get(N + FIELD_OF[u]) or "") for u in uses if u in FIELD_OF} - {""}
    if "staff" in uses and args.flow_rows is not None:
        names |= set(sent_by(args, str(row["Name"]), row["Id"]))
    old = [q for q in dict.fromkeys([soql, *(q for n in names for q in reader.reads_of(n))]) if reader.older(q, since)]
    args.reuses = bool(old) and not args.renew
    for q in old if args.renew else ():
        reader.anew(q)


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


def typed_in(args, use: str, known: list[dict], uses: list[str]) -> list[tuple[str, object]]:
    """[("body" or "add", how many paragraphs) or ("show", the fields)] of one email, in the order they were typed; none where its words are others by now."""
    out, texts = [], {k: list(getattr(args, k, None) or []) for k in ("body", "add", "show", "choices")}
    for what, of, whole in args.between or []:
        if of not in (None, use) or of is None and use in ep.SHARED:
            continue
        if whole not in texts[what]:
            return []
        if what in ("show", "choices"):
            out.append(("show", [ep.bare(q["field"]) for q in asked_for([whole], known, uses)[0]]))
        else:
            said = ep.for_email(whole)[1]
            out.append((what, len(emaillook.in_paragraphs(said)) if not said.lstrip().startswith("<") else 1))
    return out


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


ONCE = ("each read once: what it gave counts however the chat shows it, so write it down from there, and never run a read again to have it in a file. An answer the chat saved in a file of "
        "its own goes in as it is: --row <its key>=<that file>, for each. Some of them are enough: the next run prints only what is still missing")


def once() -> str:
    """How each read goes out, and that it goes out one time."""
    return f"{cc.chatbuild(SKILL_DIR).HOW_READ}, {ONCE}"


def given_rows(args) -> dict:
    """Every answer this run was given: --rows, and --row for one the chat has in a file of its own (issue 732: five reads were run again only to have them in files).
    They are put together here and in no file."""
    rows = savedanswers.saved(args.rows) if args.rows else {}
    for text in getattr(args, "row", None) or []:
        key, file = one_row(text)
        rows[key] = json.loads(file.read_text(encoding="utf-8"))
    return rows


def in_one(cb, needs: list[dict]) -> tuple[list[dict], dict]:
    """(the reads to print, {the key of one that is two: the two queries}): a form as it is and the forms that name its emails are one read of the forms, where both are asked for in one message (issue 784: the first
    ask read the forms twice)."""
    two = [n for n in needs if f" FROM {FORM_TEMPLATE} WHERE " in str(n.get("soql")) and not n.get("tooling")]
    if len(two) != 2:
        return needs, {}
    columns = [set(re.findall(r"\w+", n["soql"].partition(" FROM ")[0])) for n in two]
    first, more = two if columns[1] <= columns[0] else reversed(two)
    if not min(columns, key=len) <= max(columns, key=len):
        return needs, {}
    soql = f"{first['soql']} OR {more['soql'].partition(' WHERE ')[2]}"
    one = {**first, "key": cb.row_key(soql), **cb.apart(cb.get(soql)), "soql": soql}
    return [one if n is first else n for n in needs if n is not more], {one["key"]: [first["soql"], more["soql"]]}


def meets(row: dict, soql: str) -> bool:
    """Whether a row is one of those a query of the forms asks for, by its Id, its Name or the emails it names."""
    for column, said in re.findall(r"(?:^| OR )(\w+) (?:IN \(|LIKE )((?:'(?:[^'\\]|\\.)*'(?:, )?)+)", soql.partition(" WHERE ")[2]):
        names = [re.sub(r"\\(.)", r"\1", n) for n in re.findall(r"'((?:[^'\\]|\\.)*)'", said)]
        if row.get(column) and (any(str(row[column])[:15] == n[:15] for n in names) if column == "Id" else not uncovered([str(row[column])], names)):
            return True
    return False


def told_apart_again(cb, folder: pathlib.Path, given: dict) -> dict:
    """The answers this run was given, with each one that answers two reads as the answer to each: its rows by what each asked for. One that is no whole answer is none to both. One that is
    not asked for now is in a file the chat goes on with, and takes the place of nothing that came since."""
    every = [json.loads(p.read_text(encoding="utf-8")) for p in kept_files(folder)]
    have = {k for said in every for k in said.get("answers") or {}} | set(given)
    for said in every:
        for key, two in (said.get("in_one") or {}).items():
            if key not in given:
                continue
            answer = given.pop(key)
            two = two if key in (said.get("in_one_now") or ()) else [soql for soql in two if cb.row_key(soql) not in have]
            if not two:
                continue
            try:
                rows = orgread.read(cb, answer, two[0])
                given.update({cb.row_key(soql): {"totalSize": len(mine), "done": True, "records": mine} for soql in two for mine in [[with_only(r, soql) for r in rows if meets(r, soql)]]})
            except cb.BuildError:
                given.update({cb.row_key(soql): answer for soql in two})
    return given


def reader_of(cb, args):
    """The saved answers, with one thing more than chatbuild's reader: a read whose names were all in an earlier one of the same kind is answered
    from that one. The queries of this file are kept beside it (issue 724: an email changed before the question had its form and fields read again)."""
    kept = place(pathlib.Path(args.out).with_name(pathlib.Path(args.out).stem + "-queries.json"), args, fits=holds(QUERIES))
    given = told_apart_again(cb, kept.parent, given_rows(args))  # a second pass of this run reads what it was given again, and what is kept
    if getattr(args, "fresh", False) and not getattr(args, "fresh_on", False):
        args.fresh_on = True
        if not fresh_goes_on(cb, kept, args):
            given, args.rows, args.row = {}, None, None
            for path in kept_files(kept.parent):  # whatever was read before, in any file of this connector, is not used again
                said = json.loads(path.read_text(encoding="utf-8"))
                if path.resolve() not in inputs(args) and not (said.get("connector") and args.connector and said["connector"] != args.connector):
                    ownfile.put(path, {**said, "since": None, "answers": {}, "at": {}, "fresh": False})
            ownfile.put(kept, {QUERIES: [], "connector": args.connector, "org": None, "since": time.time(), "answers": {}, "first": first_in(kept.parent), "fresh": True})
    stale: dict = {}  # {a read: every answer to it from before a change that was made since}
    for p in kept_files(kept.parent):
        for k, v in (json.loads(p.read_text(encoding="utf-8")).get("stale") or {}).items():
            stale[k] = list(dict.fromkeys([*stale.get(k, []), *([v] if isinstance(v, str) else v)]))
    if old := [k for k, v in given.items() if digest_of(v) in stale.get(k, ())]:  # from before the last change, in a file of answers the chat went on with
        given = {k: v for k, v in given.items() if k not in old}
    asked = {k: at for k, at in heldanswers.asked_in(kept.parent).items() if k not in given}
    first = heldanswers.first_seen(cb, kept, args, given, dict(map(one_row, getattr(args, "row", None) or [])))
    before, stored, when = heldanswers.answers_kept(cb, kept, args, given, inputs(args))
    good = {k: v for k, v in given.items() if answered(cb, v)}
    when = {**when, **{k: time.time() for k in good if k not in stored or stored[k] != good[k]}}
    stored = {**stored, **good}
    args.held_rows = {**stored, **given}

    plain = [True for p in kept_files(kept.parent) if json.loads(p.read_text(encoding="utf-8")).get("plain")]  # this connector did not take the read that says the user too

    in_ones = {k: v for p in kept_files(kept.parent) for k, v in (json.loads(p.read_text(encoding="utf-8")).get("in_one") or {}).items()}

    class Held(orgread.reader(cb)):
        def look_up(self, name: str, how: dict, take=None) -> list[dict]:
            if name == cb.ORGANIZATION:  # which org, and which user, in the one read before the question (issue 784): the question names both, as a build's does
                import whichorg
                key = cb.row_key(name)
                if key in self.saved and not plain and whichorg.refused(self.saved[key]) and not whichorg.busy(self.saved[key]):
                    for answers in (self.saved, stored, args.held_rows):
                        answers.pop(key, None)
                    plain.append(True)  # a connector that does not take that one is given the plain one, once
                elif key not in self.saved and not plain:
                    how = {**how, **whichorg.ask(orgread.WHO)}
            return super().look_up(name, how, take)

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

        def anew(self, soql: str) -> None:
            """The same read once more, for a new ask: what is held of it is let go, and nothing is wrong with it."""
            key = cb.row_key(soql)
            for mark in [m for m in first if m.startswith(f"{key}:")]:  # what a form names can go back to what it was
                del first[mark]
            for held in (self.saved, stored, args.held_rows, when):
                held.pop(key, None)
            super().ask(soql)

        def let_go(self, pictures: set) -> None:
            """What is held of any read that looked for one of these picture files is used no more: it is made again when somebody asks for it."""
            for soql in {str(q) for q, _ in before}:
                if " FROM ContentAsset " in soql and {n.rpartition("__")[2] for n in pictures} & set(re.findall(r"'([^']*)'", soql)):
                    for held in (self.saved, stored, args.held_rows, when):
                        held.pop(cb.row_key(soql), None)
            self.keep()

        def older(self, soql: str, than: float) -> bool:
            """Whether what is held of this read came before then."""
            key = cb.row_key(soql)
            return key in self.saved and (self.when or {}).get(key, 0) < than

        def reads_of(self, name: str) -> list[str]:
            """The reads made whose rows have the email of this name."""
            return [str(q) for q, tooled in before if not tooled and " FROM EmailTemplate " in str(q) and (key := cb.row_key(str(q))) in self.saved
                    and any(str(r.get("DeveloperName") or "").casefold() == name.casefold() for r in orgread.read(cb, self.saved[key], str(q)))]

        def keep(self) -> None:
            new = [[n["soql"], bool(n.get("tooling"))] for n in self.needs if n.get("soql")]
            ownfile.put(kept, {QUERIES: [*before, *(x for x in new if x not in before)], "connector": args.connector, "org": org_in(cb, stored), "since": min(when.values(), default=time.time()), "answers": stored, "at": when, "first": first, "asked": {**{n["key"]: time.time() for n in self.needs if n.get("key")}, **asked}, "stale": {k: v for k, v in stale.items() if k not in {n.get("key") for n in self.needs}},
                            "fresh": bool(getattr(args, "fresh", False)), "plain": bool(plain), "in_one": {**in_ones, **(now := in_one(cb, self.needs)[1])}, "in_one_now": list(now)})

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
    needs, two = in_one(cc.chatbuild(SKILL_DIR), reader.needs)
    if not getattr(args, "looked_in", True) and any(k in given_rows(args) for k in two):
        raise InHand
    more = {**({"to_fix": str(fix)} if fix else {}), "next": READ_NEXT + again(args, *(fix.more if fix else ()), ROWS)
            + (". Put to_fix right in it from what the person said; what only they know, ask them in one question and end the turn" if fix else ""), **more}
    if reader.skills_wanted:
        more = {**more, "find": reader.skills_wanted, "how_to_find": HOW_TO_FIND}
    if owed := getattr(reader, "owed", None):
        more = {**more, "read_again": owed}
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        cc.print_reads(reader)
    print(json.dumps({"say_first": [cc.siblings.version_line()], **json.loads(said.getvalue()), "reads": needs, "each_once": once(), **more}, indent=1, ensure_ascii=False))


CALLED = {eb.USES[use]["field"]: use for use in eb.FIELD_LABELS}
FIELD_OF = {use: field for field, use in CALLED.items()}
WITHOUT = {"confirmation": "so no confirmation can go out", "saved": "so Flow Tool Kit's built-in email goes instead", "resume": "so Flow Tool Kit's built-in email goes instead"}


def named_on(row: dict) -> list[tuple[str, str]]:
    """[(which email, the template the form names for it)]"""
    return [(use, row[N + field]) for field, use in CALLED.items() if row.get(N + field)]


def unused(args, rows: list[dict], becomes: dict) -> list[str]:
    """Each email made earlier in this chat for a form to name, which no form names once this is done: it stays where it is, and they are told (issue 773). Said only where the forms that name it were
    read for this very ask: another form may have been given it since any read before."""
    now = {str(name).casefold() for r in [*args.ref_rows, *rows] for name in {**{s: r.get(s) for s in SLOTS}, **(becomes.get(r["Id"]) or {})}.values() if name}
    since = getattr(args, "asked_at", None) or 0
    new = [soql for soql in args.refs if not args.reader.older(soql, since)]
    read = [m for m in getattr(args, "made", None) or [] if not uncovered([m["DeveloperName"]], [n for soql in new for n in read_for(soql)[0]])]
    return [f"Not used: {m['Name']} ({m['DeveloperName']}), which I made earlier in this chat. No form named it when I read them for this change. I delete nothing: you can remove it in the App Launcher, under Email Templates."
            for m in read if m["DeveloperName"].casefold() not in now]


def missing_lines(rows: list[dict], there: list[dict], making, becomes: dict | None = None) -> tuple[list[str], list[str]]:
    """(one line for each email a form names that the org does not have, one line for each with the result: there now, or still missing).
    `becomes` is {the form's Id: what changes on it}: the result is of what the form names after that."""
    have, now, after = {t["DeveloperName"] for t in there if all(t.get(k) == v for k, v in KIND.items())}, [], []
    for row in rows:
        for use, name in named_on(row):
            if name in have:
                continue
            says, lacks = f"The form {row['Name']} names {name} for its {ON_FORM[use]}", f"The {ON_FORM[use]} that {row['Name']} names is not in your org"
            new = ((becomes or {}).get(row["Id"]) or {}).get(N + FIELD_OF[use])
            if new and new != name:
                now.append(f"{lacks}: the new one takes its place.")
                after.append(f"The form {row['Name']} names {new} for its {ON_FORM[use]} now, in place of {name}, which your org does not have.")
                continue
            now += [lacks + (f", {WITHOUT[use]}." if use in WITHOUT else ".")] if name not in making else []  # the one that is made here is the question's own
            after.append(f"{says}: " + ("it is in your org now." if name in making else "it is still not in your org" + (f", {WITHOUT[use]}." if use in WITHOUT else ".")))
    return now, after


def forms_soql(forms: list[dict], more=()) -> str:
    """The Form Templates these emails are for: the fields that name an email, what turns each on, and whether a submission is converted."""
    ids, names = sorted({str(f["id"]) for f in forms if f.get("id")}), sorted({str(f["form_template"]) for f in forms if not f.get("id")})
    where = " OR ".join([*([f"Id IN ({cc.quoted(ids)})"] if ids else []), *([f"Name IN ({cc.quoted(names)})"] if names else [])])
    fields = sorted({N + f for pair in NAMES.items() for f in pair if f} | set(confirmation.READ) | {f if f == "CreatedDate" else N + f for f in more})
    return f"SELECT Id, Name, {', '.join(fields)} FROM {FORM_TEMPLATE} WHERE {where}"


NEEDS_ADDRESS = ("The button in a resume email leads to the form's web address (Web Form URL on the Form Template), so the form needs one before anybody gets that email. "
                 "Whether it has one was not read here.")


def spelled_so(piece: str, markup: str) -> str:
    """A piece with its merges named as the email that is sent names them (own_names)."""
    have = {ep.bare(m): m for m in MERGE.findall(markup)}
    return MERGE.sub(lambda m: "{{{%s.%s}}}" % (eb.SUBMISSION, have.get(ep.bare(m[1]), m[1])), piece)


NOT_SEEN = ("  Before I write, I read once more whether another form names an email I change here, or another flow on a submission sends it: if one does, I write nothing. Not read: a campaign that names it, an email alert, any other kind of flow, or code.")


def not_made_there(args, uses) -> str:
    """What was asked for in an email that is every form's: it is not made, and that is said (issue 762)."""
    asked = [f"\"{old}\" to \"{new}\"" if new else f"\"{old}\" taken out" for of, old, new in changes_said(args) if of in uses or of is None and set((args.emails or "").split(",")) <= set(ep.SHARED)]
    asked += [f"{what}: \"{x}\"" for k, what in (("subject", "the subject"), ("heading", "the heading"), ("body", "a paragraph"), ("add", "a line")) for of, x in map(ep.for_email, getattr(args, k) or []) if of in uses]
    return f" What you asked for in it is NOT made, because every form of the organization uses it: {'; '.join(asked)}." if asked else ""


def told_short(t: dict) -> str:
    return onequestion.listed(t["forms"])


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


def one_read_each(org, new: set, rests_on: list[dict], over: list[dict], there: list[dict], narrow: str) -> set:
    """What is read again after the yes, each object once, whatever asked for it (issue 784: a yes in a long chat read the email twice and the form twice); the queries that are made after every yes, however new
    the question's own reads are. It proves every saved value the question rests on, so no ask reads those before its question."""
    mails = [x for x in org.rested if " FROM EmailTemplate " in x[0]]
    names = new | {t["DeveloperName"] for t in (*rests_on, *over)}
    if len(mails) > 1 and rests_on or over:
        soql = taken_soql(names)
        folded = {n.casefold() for n in names}
        rows = [with_only(t, soql) for t in there if t["DeveloperName"].casefold() in folded]
        if all("HtmlValue" in r for r in rows):
            org.rested[:] = [(soql, rows, False), *(x for x in org.rested if x not in mails)]
            mails = [org.rested[0]]
    forms = [x for x in org.rested if f" FROM {FORM_TEMPLATE} " in x[0]]
    if len(forms) == 2:  # the form, and every form that names what is written over
        (which, naming, _), (_, held, _) = sorted(forms, key=lambda x: x[0] == narrow)
        ids = {r["Id"] for r in held}
        if not [r for r in naming if r["Id"] not in ids]:  # another one is no email of this form's alone, and nothing is written over then
            narrow = f"{narrow} OR {which.partition(' WHERE ')[2]}"
            org.rested[:] = [*(x for x in org.rested if x not in forms), (narrow, held, False)]
    return {narrow, *(soql for soql, _, _ in mails if rests_on or over)}


def rested_since(cb, args, asked: list[str], mails: list[str]) -> float:
    """How old the oldest answer is that the question rests on and that is not read again after every yes. A read of some emails by name is as old as the reads they came with."""
    when = getattr(args.reader, "when", None) or {}
    ages = [when.get(cb.row_key(soql)) or min((when.get(cb.row_key(x), 0) for x in mails), default=0) for soql in asked]
    return min(ages, default=time.time())


PROOF = ("done by this command, before it wrote anything: every line, link, picture and answer of the email, and each tag and character, before and after. What the question lists is all that differs. "
         "Compare nothing yourself, write no script for it, and read no file of this folder to check it")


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
    short = emailshort.Said(onequestion.listed(dict.fromkeys(f["form_template"] for f in forms)))  # each thing once more, in few words
    said_of, in_the_way, gates = getattr(args, "staff_said", None) or {}, {}, {}
    which, same_name = which_lines(args)
    short.which(same_name)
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
        for nameless in (getattr(args, "no_name", None) or {}).items() if "pieces" not in t else ():
            if nameless[0][1] in t["uses"] and nameless[0][0] in t["forms"]:
                short.greets_nobody(nameless[1])
        look = []  # what changes in it besides its words: a bold word, where a link leads
        for x in (t.get("pieces") or {}).get("said") or []:
            if x.startswith("It greets nobody"):
                short.greets_nobody(x)
            else:
                look.append(x)
        if "pieces" not in t:  # drawn here: who it greets, and what of it is no link
            said_so += [f"  {x}" for (form, use), x in (getattr(args, "no_name", None) or {}).items() if use in t["uses"] and form in t["forms"]] + [f"  {emailways.no_link_line(x)}" for x in emaillook.left_as_words(t["record"]["HtmlValue"])]
        proved = [emaildiff.NOTHING_ELSE] if "pieces" in t else []  # so by the last gate below, which stops everything where it is not
        record = own_names(read, to_send(t, org), org.namespace, spelled_here(lists, org), found["stored"] | {m for k in ("Subject", "HtmlValue") for m in MERGE.findall(str(held_now.get(k) or ""))})
        record["HtmlValue"] = record["HtmlValue"] if "pieces" in t else as_stored(record["HtmlValue"])
        claim = json.loads(spelled_so(json.dumps(t["pieces"]), record["HtmlValue"] + record["Subject"])) if "pieces" in t else {"drawn": True}
        plain_text = claim.get("Body") or held_now.get("Body") if t.get("from") or claim.get("Body") else None
        plain_too = {"Body": plain_text} if plain_text else {}
        if "pieces" in t and (more := emailedit.outside(held_now.get("HtmlValue"), record["HtmlValue"], claim)):
            raise emailgate.Unsure(list(dict.fromkeys(x.partition(":")[0] for x in more)))  # what it is, and never its words
        title = f"{t['label']} ({t['name']})"
        copy_of = f"  It is a copy of the email {'its flow has' if 'staff' in t['uses'] else 'the form names'} now, {held_now.get('Name')} ({held_now.get('DeveloperName')}), with what you asked for changed in the copy. That one is not changed. What is different in the copy:"
        have = [x for x in taken if x["DeveloperName"].casefold() == t["name"].casefold()]
        who = who_gets(t["name"]) if "staff" in t["uses"] else []  # said whether the email is new or there already (issue 724)
        if "staff" in t["uses"]:
            short.staff(who, [f for f in given if f["template"] == t["name"]])
        if t["name"] in found.get("shared", ()) and len(have) == 1 and all(have[0].get(k) == v for k, v in KIND.items()) and have[0].get("IsActive") is not False and eb.lh.has_resume_link(have[0].get("HtmlValue")):
            ready.append(f"Your org has the shared resume email {have[0].get('Name')} ({t['name']}) already: it is used as it is and not changed, so its words may differ from the preview." + not_made_there(args, t["uses"]))
            rests_on.append(have[0])
            short.there(str(have[0].get("Name")), bool(not_made_there(args, t["uses"])))
            continue
        ids = {str(f["id"])[:15] for f in forms if f.get("id")}
        of = next((x for x in held if x["Name"] in t["forms"] and (not ids or str(x["Id"])[:15] in ids) and any(is_its_own(args, u, have[0], x) for u in t["uses"])), None) if len(have) == len(t["forms"]) == 1 else None
        if of and t.get("from") and have[0]["DeveloperName"].casefold() not in {x["DeveloperName"].casefold() for x in args.reused.values()}:  # one of its own that says something else: the copy has the next name
            in_the_way[t["name"]] = True
            continue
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
            differs = lambda proved=False: [DIFFERS + x for x in emaildiff.said(own, {**own, **wrong}, by_label, proved)]  # noqa: E731,B023
            sends_it = [f"  {x}" for x in [*(sf.there_is(f) for f in given if f["template"] == t["name"]), *who]] if "staff" in t["uses"] else []
            mine_only.append(own)
            if not wrong:
                lines += stays(t)
                short.there(str(own["Name"]))
                ready.append(f"The email template {title} is in the org already, " + ("and has what you asked for: nothing in it is changed. To have it drawn again whole, say so." if "pieces" in t else
                                                                                       "and it is word for word this one: there is nothing to change in it.") + "".join(f" {x.strip()}" for x in [*said_so, *who]))
                continue
            step = "email" + (f":{len(creates) + len(betters) + 1}" if creates or betters else "")
            betters.append({"step": step, "kind": "update", "object": "EmailTemplate", "method": "PATCH", "path": f"{cb.API}/sobjects/EmailTemplate/{own['Id']}", "body": wrong, "waits_for": [],
                            "say": f"The email template {own['Name']}: updated.", "wave": "emails"})
            gates[step] = (own, {**own, **wrong}, {**claim, "told": lines}) if "from" not in t else (held_now, {**held_now, **own, **wrong}, claim)
            short.better(str(own["Name"]), [*(x.removeprefix(DIFFERS) for x in differs("pieces" in t)), *look], unused=bool(t.get("from")))
            short.add(0, " ".join(x.strip() for x in also_there(args, own, t["uses"], of)) if not t.get("from") else "")
            if t.get("from"):
                rests_on.append(held_now)
                lines += [f"- Use the email {title}, a copy I made for this form before, which no form names. What changes in it:", *differs(), copy_of.partition(" What is different")[0], *said_so, *stays(t), *sends_it]
                continue
            lines += [f"- Change the email your org has for the form {told(args, of).rstrip(',')}: {title}. No second one is made. What changes in it:",
                      *differs("pieces" in t), *said_so, *proved, *also_there(args, own, t["uses"], of), *stays(t), *sends_it]
            if "pieces" not in t and (goes := emailgate.goes(own, {**own, **wrong})):
                lines += ["  The whole email is drawn again, so what it says today is replaced. What goes:", *(f"    {x}" for x in goes)]
                short.add(0, emailshort.goes(goes, "The whole email is drawn again."))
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
            short.there(t["label"])
            continue
        step = "email" + (f":{len(creates) + len(betters) + 1}" if creates or betters else "")
        creates.append({**cc.create(cb, step, "EmailTemplate", {**record, **plain_too}, f"The email template {t['label']}: created.", taken_soql([t["name"]])), "wave": "emails"})
        whose = ((getattr(args, "was", None) or {}).get(t["name"]) or ("",))[0]
        lines.append(f"- New email template: {title}, in Public Email Templates, for the form {told(args, {'Id': whose, 'Name': ', '.join(t['forms'])}).rstrip(',')}. Subject: {subject(t)}")
        if (was := (getattr(args, "was", None) or {}).get(t["name"], ("", None))[1]) and not which:
            lines.append("  " + why_a_number(args, t, was, there))
            short.add(4, "It has a number, because its name without one is taken.")
        if (drawn := (getattr(args, "numbered_too", None) or {}).get(was or t["name"])):
            lines.append(f"  The design calls it {drawn}, without the number in the form's name: I put that in, so no other form's email is taken for it.")
        if t.get("from"):
            rests_on.append(held_now)
            differ = emaildiff.said({k: held_now.get(k) for k in ("Subject", "HtmlValue", "Body")}, {**{k: record[k] for k in ("Subject", "HtmlValue")}, "Body": plain_text}, by_label, "pieces" in t)
            lines += [copy_of, *(DIFFERS + x for x in differ), *said_so, *proved]
            short.copy(t["label"], told_short(t), str(held_now.get("Name")), [*differ, *look])
            gates[step] = (held_now, record, claim)
        else:
            gone = replaced(args, t, record, there, [x for x in held if not ids or str(x["Id"])[:15] in ids])
            short.new(t["label"], told_short(t), subject(t))
            for now, said in gone:
                lines += said
                short.add(0, emailshort.goes(emailgate.goes(now, record), "" if any(u in FIELD_OF for u in t["uses"]) else f"It takes the place of {now.get('Name')}.", "Only the old one says"))
                rests_on.append(now)
            gates[step] = (gone[0][0] if gone else None, record, {**claim, "told": lines})
            lines += said_so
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
            short.add(1, f"The form {form['form_template']} is not in your org yet, so nothing uses this until it is built." if wanted else "")
            continue
        row = rows_of[form["form_template"]] = rows[0]
        waiting = kept_off(row, wanted, cb)
        if args.use_resume:  # they asked for the resume link email, and for nothing else that has no switch
            waiting.pop(N + FIELD_OF["resume"], None)
        wanted = {k: v for k, v in wanted.items() if k not in waiting}
        needed += [off_line(k, v, row) for k, v in waiting.items()]
        for k in waiting:
            short.waits(ON_FORM[CALLED[k.removeprefix(N)]])
        if any(CALLED[k.removeprefix(N)] in ("resume", "saved") for k in (*wanted, *waiting)):
            needed.append(NEEDS_ADDRESS)
            short.later("Give the form its web address, if it has none: the button in the email leads there.")
        stands.append(switches(row, [CALLED[k.removeprefix(N)] for k in wanted], cb))
        if not wanted:
            continue
        changes, said = naming(form, row, wanted, cb)
        making = {c["body"]["DeveloperName"] for c in creates}
        better = {t["DeveloperName"] for t in rests_on for b in betters if b["path"].endswith(t["Id"])}
        between = confirmation.of(row, sf.makes_contacts((getattr(args, "flow_rows", None) or ([],))[0], row["Name"], row["Id"]), bool(form.get("anonymous")))
        on_the_form(short, form, row, wanted, changes, making | better, cb, between)
        if on := [ON_FORM[CALLED[k.removeprefix(N)]] for k, v in wanted.items() if v in better and k not in changes and (not NAMES[k.removeprefix(N)] or row.get(N + NAMES[k.removeprefix(N)]) is True)]:
            said += [f"The form sends its {' and its '.join(on)} already: people get the changed one from then on."]
        if live := [k for k, v in wanted.items() if not NAMES[k.removeprefix(N)] and k not in changes and v in making]:
            said += [f"The form names {wanted[k]} for its {ON_FORM[CALLED[k.removeprefix(N)]]} already, and that email has no switch: people get it as soon as it is created." for k in live]
        start.append(to_start(form.get("settings") or {}, cb.SENDING, row))
        needed += still_needed(form, row, between)
        if changes:
            updates.append(name_it("form" + (f":{len(updates) + 1}" if updates else ""), row, changes, cb))
            form_lines += [f"On the form {told(args, row)}{'' if told(args, row).endswith(',') else ','} and nothing else on it:", *said]
        else:
            form_lines += [f"The form {told(args, row)} names {' and '.join(sorted(set(wanted.values())))} already, so nothing on it is changed.", *said]
    # read again after the yes, before the first change, whatever is made (one_read_each): what the form names and its switches decide whether an email made here is live at
    # once, a staff notice too when somebody has put its name on the form since. Any difference is a stop (issue 732)
    if forms:
        org.rested.append((narrow, held, False))
    guards = ({sf.FLOWS_SOQL} if betters else set()) | one_read_each(org, {c["body"]["DeveloperName"] for c in creates if c["object"] == "EmailTemplate"}, rests_on, mine_only if betters else [], there, narrow)
    gone, result = missing_lines(held, there, {t["name"] for t in templates}, {u["path"].rsplit("/", 1)[1]: u["body"] for u in updates})
    left_unused = unused(args, held, {u["path"].rsplit("/", 1)[1]: u["body"] for u in updates})
    needed += [f"The staff alert's flow for {f['form']} is not made yet: it finds the form by its record, which differs in each org, and this org has no form with the plan's Id, "
               f"{f['form_id']}. Once the form is here (its Id in the plan, template.Id), I make the flow for this org." for f in away]
    needed += [why[:1].upper() + why[1:] + ("" if why.endswith(".") else ".") for why in dict.fromkeys(waits.values())]
    needed += [line for f in given for line in eb.another_on(f)]  # in the question; after it each hand_over says it
    after = list(dict.fromkeys(filter(None, [*start, *needed])))
    if away or any(not next(f for f in flows if id(f) == i).get("unsure") for i in waits):
        short.add(1, "The staff email sends nothing yet, and I give no file for it yet. I say why after this.")
        short.later("The staff email sends nothing yet. Say \"details\" for what it waits for.")
    for f in flows:
        short.add(1, sf.beside_it(f))
        if f in given and f.get("older"):
            short.later("Another staff notice is on already. Say \"details\" before the new one's file is put in, or staff get two.")
    if left_unused:
        short.later("I made an email earlier in this chat that no form uses. I delete nothing: say \"details\" for which.")
    hand, zips = [], []
    for f in given:
        zips.append(place(pathlib.Path(args.out).with_name("staff-flow.zip"), args, zips, holds_flow(f["name"])))
        hand.append(hand_over(f, zips[-1], "my-org", f["form_id"], True))
    now = [sf.sends_now(f, z.name) for f, z in zip(given, zips)]
    later = [x for x in after if x not in {line for f in given for line in eb.another_on(f)}]
    if not creates and not updates and not betters and getattr(args, "reuses", False):
        raise Renew
    if not creates and not updates and not betters:  # the flow is not seen from here: whoever still needs it gets it (issue 716)
        own = (getattr(args, "its_own", None) or {}).get("confirmation")
        no_name = own and args.person and [x for x in args.person if x.lower() != "none"] and not eb.lh.merges(str(own.get("HtmlValue") or "").partition("</h1>")[0])  # --person is for one that is drawn (issue 773)
        return {**({"next": "say nothing_to_do. They asked to be greeted by name: that is new words in this email, so nothing is done yet: run it again with --heading \"Hello, {{<the first name's field>}}\""} if no_name else {}),
                "nothing_to_do": " ".join([*ready, *now, *form_lines, *gone, *later, *dict.fromkeys(getattr(args, "left_lines", None) or [])]),
                **({"hand_over": hand, "next": "say nothing_to_do, then each hand_over, for a staff alert that is not in the org yet: attach its file and give its commands and its say "
                                               "lines as printed. Write no command of your own"} if hand else {})}
    there_now = list(filter(None, map(lf.already, lists)))
    for told_later in (after, later):
        told_later += [BREAKS] if any(f.get("way") == lf.LINES for f in lists) else []
    pictures = list(dict.fromkeys(filter(None, (eb.website_line(t.get("pictures") or {}) for t in templates))))
    many = len(creates) + len(updates) + len(new) + len(betters) > 1
    open_ones = getattr(args, "open_ones", None) or []
    fill_with = getattr(args, "fill_with", None) or []
    who, reads_who = who_it_is(args, org)
    short.fields(new)
    for x in getattr(args, "blanks", None) or []:
        short.add(0, re.sub(r" \(\[[^\]]*\]\)", "", x))
    if pictures:
        short.later("A picture in it loads from a website. If it is moved there, it is gone from every email.")
    if any("still not in your org" in x for x in result):
        short.later("The form names an email your org does not have. Say \"details\" for which.")
    # what is beside the yes stands in the question last, and what it has no room for is in the full list: above it, it made the reply 12 lines (the walk of issue 826)
    warned = [w for w in eb.warnings_said(summary) if not (getattr(args, "blanks", None) and "nobody to write to" in w)]
    beside = [x[:1].upper() + x[1:].rstrip(".") + "." for x in dict.fromkeys([*gone, *there_now, *found.get("told", []), *warned])]
    for n, x in enumerate(beside, len(warned) - len(beside)):
        short.add(4 if n >= 0 or x == SAVED or x.endswith(KEPT) else 2 if " left out" in x else 3, x)
    full = [*(re.sub(r" \(\w*_\w*\)", "", x) for x in onequestion.folded([*which, *lines, *ready, *field_lines, *form_lines])), *(getattr(args, "blanks", None) or []), *filter(None, map(sf.beside_it, flows)), *beside, "No email is sent.", *who]
    sent = {r["body"].get("DeveloperName") for r in creates} | {r["path"].rsplit("/", 1)[1] for r in betters}
    plain_stays = [x for t in templates if t["name"] in sent or betters for x in (t.get("pieces") or {}).get("said") or [] if x.startswith(emailbody.STAYS)]  # said once more with the result
    return {"change": "emails", "requests": [*before, *creates, *betters, *updates], "ids": {u["step"]: u["path"].rsplit("/", 1)[1] for u in [*betters, *updates]},
            "question": short.put(org, *(("make", "all of these changes") if many and (betters or updates) else ("change", "it") if betters else ("create", "all of it" if many else "it") if creates else ("name", "them on the form")),
                                  [t["label"] for t in templates], who, change=not creates),
            "keep": {**reads_who, **short.keep(full), "read_at": rested_since(cb, args, [soql for soql, _, _ in org.rested if soql not in guards], found["template_reads"]),
                     "guards": [n for n, (soql, _, _) in enumerate(org.rested, 1) if soql in guards],
                     **({"blanks": [x for x in open_ones]} if open_ones else {}), **({"skills": skills} if (skills := skills_given(cb, args.skills)) else {}), **({"add_back": again(args, *fill_with)} if open_ones and fill_with else {}), "named": [c["step"] for c, t in zip(creates, [t for t in templates if t["name"] in {c["body"]["DeveloperName"] for c in creates}]) if "staff" not in t["uses"] and not set(t["uses"]) & set(ep.SHARED)],
                     "then_say": list(dict.fromkeys(filter(None, [*left_unused, *now, *(getattr(args, "left_lines", None) or []), *result, *stands, *plain_stays, *pictures, *later, *nobody]))), **({"hand_over": hand} if hand else {}), **({"same_name": same_name} if same_name else {})},
            "also": {**({"proof": PROOF} if any("pieces" in t for t in templates) else {}), **({"if_they_looked": "they say a flow the question names is no staff notice of this form: the same command with --not-a-notice <its name>, for each. It is one: it stays as it is, "
                                           "and no flow is made"} if any(f.get("unsure") for f in flows) else {}), "say_first": [cc.siblings.version_line()], **({"forms_with_this_name": same_name} if same_name else {}),
                     **({"design": args.design_used} if getattr(args, "design_used", None) else {}), "emails": [{"template": t["name"], "for": t["uses"], "subject": subject(t), "shows": shows(t), "words": words(t)} for t in templates],
                     "preview": summary["preview"], **({"kept": summary["kept"]} if summary.get("kept") else {}), "say_with_the_preview": PREVIEW},
            "next": ((f"they mean another of forms_with_this_name: {again(args, '--form-id <its id>')}. " if same_name else "") + "one reply: each line of say_first, the preview shown (preview.html, with no words of yours), say_with_the_preview, then this question word for word, last. "
                     f"End the turn. On their answer: {ME} go {shlex.quote(str(args.out))} --question <the id above> --words \"<their whole message>\"."
                     + (f" They give the number or the address the words leave out: that same go command, which puts it in. With more than that: {again(args, *fill_with)}, once (only what they gave, with the rest "
                        "they asked for), then the new draft and its question." if fill_with else "")
                     + (f" They want a line kept: {again(args, *args.keep_with)}, with those alone that they name." if getattr(args, "keep_with", None) else "")
                     + f" They want other words: {again(args, '<what changes>')}, once, with --subject, --heading, --body{', --add or --staff-to' if said_of else ' or --add'}"
                     + (f". They want the line on where to open the submission: the same with --add {in_quotes('staff:' + ep.SEE_ALL)}" if getattr(args, "offers_all", False) else ""))}


def opens_with() -> str:
    return f"\nThe first reply in this chat opens with this line, whatever it says: {cc.siblings.version_line()}"


def as_printed(out: dict, file) -> dict:
    """The question and what the chat does with it: it is held against what the chat is about to send, as form-design's draw holds its reply (reply_check.py). Live, a chat wrote the question in its own
    words, without the subjects and the folder, and the yes was to those (issue 803)."""
    if "ask" not in out and not out.get("passed"):
        return out
    path = pathlib.Path(file).resolve()
    kept = path.with_name(path.stem + "-question")
    said = out["ask"].split("\n") if "ask" in out else out["say_with_it"]
    ownfile.put(kept / "reply.json", {"lines": [x.strip() for x in said if x.strip()]})
    check = pathlib.Path(cc.siblings.find(SKILL_DIR, "form-design", subdir="scripts", markers=["reply_check.py"])) / "reply_check.py"
    if "ask" not in out:
        return {**out, "next": f"{out['next']}. Before you send it, once: python3 {shlex.join([str(check), str(kept)])} - <<'REPLY' ... your whole reply ... REPLY. Only a reply it calls READY is sent"}
    return {**out, "next": f"{emailshort.ask_for_all(file)}. Now send this question as it is, every line of it, in this one reply. It asks one thing, their yes: what is still open is said in it, and nothing else is asked for beside it. Before you send the reply, once: "
                           f"python3 {shlex.join([str(check), str(kept)])} - <<'REPLY' ... your whole reply ... REPLY. It prints READY, or your reply with each line it left out put in: only a reply it calls READY is sent. "
                           + str(out.get("next") or "")}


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
    except TellThem as one:
        print(json.dumps({"say_first": [version], "tell_them": str(one), "next": one.then}, indent=1, ensure_ascii=False))
        return 0
    except SystemExit as stop:
        raise SystemExit(stop.code + opens_with() if isinstance(stop.code, str) else stop.code)
    out = json.loads(said.getvalue())
    if getattr(args, "also", None) and "ask" in out:  # what no option does, asked for with something one does
        out["say_first"] = [*out.get("say_first", []), *map(emailways.instead_of, args.also)]
    if version not in out.get("say_first", []):
        out = {"say_first": [version, *out.get("say_first", [])], **{k: v for k, v in out.items() if k != "say_first"}}
    out = as_printed(out, args.out)
    first = ("say_first", "ask", "question", "next")  # what the reply cannot do without, before anything long: what a chat shows of one command has an end (issue 732)
    out = {**{k: out[k] for k in first if k in out}, **{k: v for k, v in out.items() if k not in first}} if "ask" in out else out
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return code


def unsure(args, no) -> AskThem:
    """The stop of the last gate, wherever it comes: kinds and places alone, and none of the email's words. What was asked for is not kept for the next ask."""
    asked = said_so_far(args)
    return AskThem(f"One thing first: I cannot show that only what you asked for would change in the email, so nothing is drafted. What would differ besides: {no}. "
                   "Should I draw the whole email again from the design, or will you give me the words that change, as they are in the email?",
                   f"ask it, and end the turn. Drawn again: {again(args, '--redraw', *asked)}. Other words: {again(args, *CHANGE_IT)}")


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
    at, before = command_file(args), dict(vars(args))
    typed, now = at.read_text(encoding="utf-8") if at.exists() else None, {"reuses": False, "renew": False, "looked_in": False}
    while True:  # three times round at the most
        for k in set(vars(args)) - set(before):
            delattr(args, k)
        vars(args).update(before, **now)
        try:
            return draft_and_ask(args, cb)
        except InHand:
            now["looked_in"] = True
        except (Renew, NoDraft, AskThem, ValueError, SystemExit):
            if not args.reuses:
                raise
            now["renew"] = True
        if typed is not None:
            ownfile.put(at, json.loads(typed))


class InHand(Exception):
    """The answer to a read that is two is in what this run was given, from a chat whose own files are not here: it is told apart now that it is known what it answers."""


class Renew(Exception):
    """Nothing to ask, by what was read for an ask before this one: that is said of what the org has now, and of nothing older."""


def draft_and_ask(args, cb) -> int:
    """The draft and its question. An email and a form that were read for an ask before this one are used as they were saved: the read right before the write proves them. Where there is no question to say
    yes to (words that are not in the email, a change that is there already), nothing would prove them, so they are read again first and it is all done once more (issue 784)."""
    args.marks, args.was, args.twins, args.record, plans = {}, {}, [], None, list(args.plans)
    while True:  # each time round takes a higher number, and the org's names have an end
        args.blanks, args.fill_with, args.open_ones, args.left_lines, args.renamed = [], [], [], [], False
        args.plans, args.staff_said, args.seen, args.its_own, args.flow_rows, args.refs, args.ref_rows = list(plans), None, {}, {}, None, [], []
        args.copied, args.reused = {}, {}
        try:
            summary, found = before_the_question(args, cb)
        except emailgate.Unsure as no:
            raise unsure(args, no) from no
        except (emailedit.NotThere, emailedit.NotShown) as no:
            if of := getattr(no, "of", None):  # one of the other ways: what it takes, and it is not tried again as it was
                drop_way(args, *of)
                raise ToFix(f"{no}." + (f" It says: {' / '.join(no.words)}" if isinstance(no, emailedit.NotThere) else " Nothing is changed in one place alone, so nothing of this is. Say to them which place it is, and ask what they want"),
                            no.option) from no
            if isinstance(no, emailedit.NotShown):
                raise ToFix(f"{no}. Nothing is changed in one place alone: give the new words for that place too", '--change "<the words as they are there>=><the new words>"') from no
            # the words they gave are not in the email as the org has it: what it says is here, so no page and no script is opened for it (issue 762)
            drop_changes(args, no.old or None)
            raise ToFix(f"{no}. It says: {' / '.join(no.words)}", '--change "<the words as it has them>=><the new words>"' if no.old else "--redraw") from no
        except emailedit.Leaves as gone:
            sure = [x for x in gone.items if gone.use in args.copied and x[0] != emailedit.WHERE]
            if sure:  # a copy: that email keeps all it says, so what the new words leave out is a line of the one question, and no question before it (issue 773)
                args.let_go = [*(args.let_go or []), *(f"{gone.use}:{key}" for _, key, _ in sure)]
                args.keep_with = [*(args.__dict__.get("keep_with") or []), *(f"--keep-answer {shlex.quote(f'{gone.use}:{key}')}" for _, key, _ in sure)]
                continue
            raise stay_or_go(args, [(gone.use, *x) for x in gone.items]) from gone
        if summary is None:
            return 0
        try:
            code = cc.run("chatemail", SKILL_DIR, lambda cb: True, NOT_YET, args, lambda read, org, cb: everything(args, summary, found, read, org, cb))
            args.reader.settled_now()
            drafted_now(args, [u for t in summary.get("templates") or [] if "pieces" not in t for u in t["uses"]])
            return code
        except emailgate.Unsure as no:
            raise unsure(args, no) from no
        except NoDraft as no:
            raise ToFix(*no.args) from no
        except Taken as taken:  # the next number, here: no other run, and nobody is asked for a name
            for name, own in taken.names.items():
                key = args.was.get(name, ("", name))
                args.marks[key] = next_number(args, key, own)


# ---------------------------------------------------------------- the yes, and what it starts: a group at a time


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
    proved = {(r.get("params") or {}).get("q") for r in state["requests"] if r["kind"] == "read" and r["step"].startswith("again:") and r["step"] in (state.get("done") or [])}
    for r in writes if only_ours else ():
        rows = orgread.read(cb, back[r["step"]]) if back.get(r["step"]) is not None else []
        record = str(state["ids"].get(r["step"]) or (rows[0].get("Id") if rows else ""))
        before = {}  # what else is known of that form, from the reads made before
        if r.get("object") == FORM_TEMPLATE:
            for held in (json.loads(p.read_text(encoding="utf-8")) for p in kept_files(path.parent)):
                for soql, tooled in held[QUERIES]:
                    answer = ((held.get("aside") or {}).get("answers") or {}).get(cb.row_key(("tooling " if tooled else "") + str(soql)))
                    if answer is not None and f" FROM {FORM_TEMPLATE} " in str(soql):
                        with contextlib.suppress(cb.BuildError):
                            before.update(next(({k: v for k, v in x.items() if k != "attributes"} for x in orgread.read(cb, answer, str(soql)) if str(x.get("Id"))[:15] == record[:15]), {}))
        came[record[:15]] = (r["object"], {**before, **r["body"], **{k: v for k, v in (rows[0] if rows else {}).items() if k != "attributes"}, "Id": record})
    for kept in kept_files(path.parent):
        held = json.loads(kept.read_text(encoding="utf-8"))
        aside = held.pop("aside", None)
        if not aside:
            continue
        queries = {cb.row_key(("tooling " if tooled else "") + str(soql)): str(soql) for soql, tooled in held[QUERIES]}
        queries[cb.row_key(cb.ORGANIZATION)] = cb.ORGANIZATION
        answers, stale, first = {}, {k: [v] if isinstance(v, str) else list(v) for k, v in (held.get("stale") or {}).items()}, dict(held.get("first") or {})
        for key, answer in aside["answers"].items():
            stale[key] = list(dict.fromkeys([*stale.get(key, []), digest_of(answer)]))  # each one: the first of them is in the chat's own file for as long as it lasts (issue 784)
            soql = queries.get(key, "")
            if soql == cb.ORGANIZATION:
                answers[key] = answer
                stale[key].remove(digest_of(answer))
            elif soql and only_ours and all(record for record in came):
                try:
                    rows = brought_up(cb, soql, orgread.read(cb, answer, soql), came)
                except (cb.BuildError, KeyError):
                    continue
                answers[key] = answer if rows is None else {"totalSize": len(rows), "done": True, "records": rows}
                first[mark_of(cb, key, answers[key])] = first.get(mark_of(cb, key, answer), (held.get("at") or {}).get(key, 0))  # made from it, so as old as it is
                if rows is None:
                    stale[key].remove(digest_of(answer))
                if soql in proved:  # read again before the change, and it was the same: as new as that (issue 784: every yes of a long chat read the flows again)
                    first[mark_of(cb, key, answers[key])] = held.setdefault("at", {})[key] = time.time()
        ownfile.put(kept, {**held, "since": aside["since"], "answers": answers, "at": {k: v for k, v in (held.get("at") or {}).items() if k in answers}, "first": first, "stale": stale})
    command = path.with_name(path.stem + "-command.json")
    if command.exists() and ownfile.ours(command):
        kept = json.loads(command.read_text(encoding="utf-8"))
        made = [{k: r["body"][k] for k in ("Name", "DeveloperName")} for r in writes if r.get("object") == "EmailTemplate" and r["kind"] != "update" and r["step"] in (state.get("named") or [])]
        ownfile.put(command, {**kept, "made": [*(kept.get("made") or []), *made], "done": True})


def changed_since(cb, state: dict, out: dict, folder: pathlib.Path) -> str | None:
    """What is said where the read right before the write found another email, form or flow than the question was about, and nothing is written yet: those are read again, and nothing else is, and
    the same ask is drafted on them (issue 784: what was read for the ask before is used until this read, so this read is where a change made in Setup shows)."""
    writes = {r["step"] for r in state["requests"] if r["kind"] != "read"}
    if cb.NOT_AS_IT_WAS not in str(out.get("tell_them")) or state.get("change") != "emails" or writes & {*(state.get("done") or []), *([state["out"]] if state.get("out") else [])}:
        return None
    for kept in kept_files(folder):
        held = json.loads(kept.read_text(encoding="utf-8"))
        aside = held.pop("aside", None) or {"answers": {}, "since": None}
        again = {cb.row_key(("tooling " if tooled else "") + str(soql)) for soql, tooled in held[QUERIES] if re.search(rf" FROM (?:EmailTemplate|{FORM_TEMPLATE}|FlowDefinitionView|Flow) ", str(soql))}
        stale = {k: [v] if isinstance(v, str) else list(v) for k, v in (held.get("stale") or {}).items()}
        for k in again & set(aside["answers"]):
            stale[k] = [*stale.get(k, []), digest_of(aside["answers"][k])]
        ownfile.put(kept, {**held, "since": aside["since"], "answers": {k: v for k, v in aside["answers"].items() if k not in again}, "stale": stale})
    state["stuck"] = "The email, its form or a flow that sends it was changed in your org since I read it, so I sent nothing. Here is what you asked for on it as it is now."
    return state["stuck"]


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
            out.append({k: row.get(k) if k in ("Body", "EnhancedLetterheadId") else row[k] for k in columns})  # an org without a plain-text copy, or a letterhead, gives null
    return out


def go(args) -> int:
    """The yes, then every group of requests, then the comparison: each run records what came back and prints what is next."""
    cb = cc.chatbuild(SKILL_DIR)
    path = pathlib.Path(args.file)
    if not path.is_file():
        raise ValueError(f"there is no {path}. It is the file `chatemail.py all` or `start` wrote with its --out, and nothing was sent or recorded: run that command again, as it was")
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
        instead = with_their_words(cb, state, str(args.words), path, main)
        if instead:
            print(json.dumps(instead, indent=1, ensure_ascii=False))
            return 0
    try:
        if args.words is not None:
            try:
                cb.say_yes(state, args.words, args.question, str(path))
                just_read(state)
            except cb.BuildError as error:
                if isinstance(error, cb.NotTaken) and state.get("declined"):
                    declined(path.with_name(path.stem + "-command.json"))
                print(json.dumps(as_printed(not_taken(cb, state, error, file, str(args.words)), path), indent=1, ensure_ascii=False))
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
                out["next"] = f"ask it, as written, and end the turn. On their answer: {ME} go {shlex.quote(str(fix))} --question <the id above> --words \"<their whole message>\". {emailshort.ask_for_all(fix)}"
            elif out["passed"]:
                settled(cb, state, back, path)
                out = finished(cb, state, out)
                out["next"] = "the reply is say_with_it: every line, in this order, and nothing of yours before it, in it or after it" + (
                    ". Attach the file of each hand_over to it. How it is put in is in the details: say those lines when they ask, as printed. Write no command of your own" if out.get("hand_over") else "") + (
                    f". The {LEFT} line stays marked as it is. When they give what it needs: {state['add_back']}, with their words, then its reads and its question" if state.get("add_back") else "") + f". {emailshort.ask_for_all(path)}"
                out = as_printed(out, path)
            code = unread_back(out)
        else:
            out = record(cb, state, answers) or another_user(cb, state, path.parent) or group(cb, state, file)
            if since := changed_since(cb, state, out, path.parent):
                out = {"tell_them": since, "next": f"in this same turn, with no question first: {ME} all --out {file}, with nothing else. It reads what changed and drafts what they asked for on it. Then one reply: tell_them, "
                                                   "then what that gives, as always, with its question last"}
            elif "send" not in out:
                on_form = [r for r in state["requests"] if r["kind"] == "update" and r.get("object") == FORM_TEMPLATE]
                if out.get("tell_them") and on_form and not state.get("other_user") and not {r["step"] for r in on_form} & {*(state.get("done") or []), *(state.get("handed") or [])}:  # its new email is not there (issue 773)
                    one = len(on_form) == 1
                    wanted = [str(r["step"]) for r in state["requests"] if r["kind"] == "create" and r.get("object") == "EmailTemplate"]
                    there, wanted = {*wanted} & {*(state.get("done") or [])}, len(wanted)
                    out["tell_them"] = (f"{'The copy is made' if 'It is a copy of the email' in json.dumps(state) else 'The new email is made' if len(there) == 1 == wanted else 'The new emails are made' if len(there) == wanted else 'Not all of the new emails are made'}, and the form still uses the one it had before: nobody gets the new one yet. To try again, "
                                        f"{'answer yes, and only what is not done yet is sent' if state.get('question') and not state['question'].get('answered') and not state.get('stuck') else 'ask for the same change once more'}. " if there else
                                        f"{'The form is' if one else 'The forms are'} not changed: {'it names' if one else 'each names'} the email it named before. ") + out["tell_them"]
                again = state["question"]["id"] if state.get("question") and not state["question"].get("answered") and not state.get("stuck") else None
                out = {**{k: v for k, v in out.items() if k in ("tell_them", "exists", "missing", "failed", "not_known_yet")}, **({"question": again} if again else {}),
                       "next": "say tell_them, word for word" + (", what is not known yet with it" if out.get("not_known_yet") else "") + ", and end the turn. Send nothing else and try no other way"
                               + (f". On their answer: {ME} go {file} --question {again} --words \"<their whole message>\"" if again else "")}
                code = 1 if (state.get("refused") or state.get("stuck")) and not state.get("other_user") else 0  # the org said no, or this file is done with; a question is no failure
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
        print("\nThe way from here:\n\n" + page[page.index(AFTER):])
        return code
    if not inside:
        pathlib.Path(CANVAS).mkdir(exist_ok=True)
    print(the_page())
    print((f"\nThis folder is the plugin's own: work in yours, and make {CANVAS}/ there." if inside else f"\n{CANVAS}/ is made here, {shlex.quote(str(here))}: run every command from here.")
          + f" Every other folder and file is made by the command that needs it: list and look for none.{opens_with()}")
    return 0


class Options(argparse.ArgumentParser):
    """An option there is not is answered with the ones there are, and is no failure: a chat that asked for one of its own read the script to find out (issue 773)."""

    given: list = []

    def error(self, message):
        if re.match("unrecognized arguments|ambiguous option", message) and {"all", "start"} & set(self.given[:1]):
            print(json.dumps({"say_first": [cc.siblings.version_line()], "to_fix": f"{message.partition(': ')[2] or message}: there is no such option. To change an email: "
                              + "; ".join([f"{emailways.OTHER_WORDS[0]}: {emailways.OTHER_WORDS[1]}", *(f"{how}: {what}" for how, what in emailways.OPTIONS.values())])
                              + ". Anything else they ask of it: --also \"<what they ask>\"", "next": "nothing was read and nothing was sent: the same command with the option that does it"}, indent=1, ensure_ascii=False))
            raise SystemExit(0)
        super().error(message)


class InOrder(argparse.Action):
    """An option given more than once, and which came before which of them all (args.order)."""

    def __call__(self, parser, args, value, option=None):
        setattr(args, self.dest, [*(getattr(args, self.dest, None) or []), value])
        args.order = [*(args.order or []), [self.dest, value]]


class InPlace(argparse.Action):
    """The words of an email and the answers it shows, in the order they were typed: `args.between` is [[body, add, show or choices, the one email it is for, its text]], where some of it is words and
    some is answers (issue 784)."""

    def __call__(self, parser, args, value, option=None):
        setattr(args, self.dest, [*(getattr(args, self.dest, None) or []), value])
        args.typed = [*(getattr(args, "typed", None) or []), [self.dest, ep.for_email(value)[0], value]]
        kinds = {k for k, _, _ in args.typed}
        args.between = args.typed if "body" in kinds and kinds & {"show", "choices"} else None


def main(argv=None) -> int:
    Options.given = list(sys.argv[1:] if argv is None else argv)
    parser = Options(description="A built email from claude.ai chat, each change its own question")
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
            p.add_argument("--choices", action=InPlace, help="a question with several choices, in its own words, or Field__c=question=choice;choice. confirmation: or staff: before it: that email alone")
            p.add_argument("--choices-as", choices=lf.WAYS, help="one on each line (default), or as a list")
            p.add_argument("--show", action=InPlace, help="another answer, in the question's words, or Field__c=question; it stands where it is typed among --body. confirmation: or staff: before it: that email alone")
            p.add_argument("--person", action="append", help="the name, email or phone question of whoever fills the form in, where no label says so: the email greets them, and is shown only where an email always does")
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
                p.add_argument("--" + k, action=InPlace if k in ("body", "add") else "append", help=f"{what}. confirmation:, staff:, saved: or resume: before it: that email alone")
            p.set_defaults(order=None, between=None)
            p.add_argument("--change", dest="change_words", action=InOrder, help="other words in an email, one place each time: \"confirmation:<the words now>=><the new words>\"; nothing after => takes them out")
            for k, (_, what) in emailways.OPTIONS.items():
                p.add_argument("--" + k.replace("_", "-"), action=InOrder, help=what)
            p.add_argument("--also", action="append", help="something asked of the email that no option does (who it is from, a color, a file on it): it says what to tell them")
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
            if args.also and not args.rows and not any(getattr(args, k, None) for k in ASKED_FOR if k != "also"):  # nothing to draft: what to tell them, and no read
                print(json.dumps({"say_first": [cc.siblings.version_line()], "tell_them": " ".join(map(emailways.instead_of, args.also)), "next": "say tell_them, in their language, and end the turn. Nothing was read and "
                                  "nothing was sent. They take up what it offers: the command that does it"}, indent=1, ensure_ascii=False))
                return 0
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
