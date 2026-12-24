"""What an org needs beside a form's records for it to work end to end, and the Form Theme it has to have. Read-only: nothing here writes.
Python 3 standard library only."""
from __future__ import annotations

import json

import guestread
import headings
import paymentstep
from sforg import BuildError, quoted

N = "FlowToolKit__"


def check_theme(plan: dict, stored, org) -> None:
    """The Form Theme the form will wear is the one it was drawn with, or the build stops before anything is written. A theme's
    heading background and colors come before the form's own styles, and they are in the org: one read, in chat too.
    stored: on a rebuild, the theme the form has (a plan that names none leaves it); None for a new form, which gets Form Default."""
    named = (plan.get("template") or {}).get("Theme__c")
    name = str(named or (headings.DEFAULT_THEME if stored is None else stored))
    if not name:  # a form with no theme: its own styles are what it shows
        if headings.theme(plan)["held"]:
            raise BuildError("Not built: this form has no Form Theme, and the design was drawn with one (style.theme). Take it out of the plan's style and draw it "
                             "again, or name the theme in template.Theme__c.")
        return
    rows = org.query(headings.theme_query(name))
    if getattr(org, "needs", None):
        return  # chat: the read has not come back yet
    drawn, default = headings.theme(plan), bool(headings.YIELDS.search(name))
    try:
        row = headings.theme_answer(rows, name)
    except ValueError as cut:
        raise BuildError(f"Not built: {cut}, so nobody can say what is behind the form's headings. Run it again and save the whole row, blank values "
                         f"(null) included: {headings.theme_query(name)}")
    if row is None and default:  # every Flow Tool Kit org has it, so an empty answer is a read this user was not given
        raise BuildError(f"Not built: the Form Theme {name} came with Flow Tool Kit and the read of it found nothing, so nobody can say what is behind the "
                         "form's headings. This user may not see custom metadata: have an administrator run the build, or give the user access to the "
                         "Form Theme custom metadata type (Setup, Custom Metadata Types; a permission set's Custom Metadata Types), then build again.")
    if row is None:
        raise BuildError(f"Not built: the Form Theme {name} is not in this org, or this user cannot see it, so the form would not look as it was drawn. Correct "
                         "template.Theme__c, or take it out.")
    seen = headings.theme_values(row)
    planned = {f: drawn.get(f) for f in headings.THEME_FIELDS} if drawn["name"] == name else {}
    wrong = headings.theme_difference(planned, seen, name) if drawn["name"] == name or default else list(seen) or ["its name"]
    if wrong or (not default and not drawn["held"]):
        raise BuildError(f"Not built: this form's Form Theme is {name}, whose heading values ({', '.join(wrong) or 'all of them'}) are not the ones the design was "
                         f"drawn with, and they come before the form's own styles. Put Theme__c {json.dumps(name)} in the plan's template and this in style.theme, "
                         f"draw the plan again so the person sees it, then build: {json.dumps({'QualifiedApiName': name, **seen})}")


def setup_steps(org, plan: dict, template_fields: dict, components: dict, settings: dict, report: dict) -> list[str]:
    """What the org needs, beyond the records, for this template to work end to end."""
    steps = []
    audiences = set(settings.get("audiences") or [])
    if template_fields.get(N + "Attach_PDF_Confirmation__c"):
        configured = []
        try:
            configured = org.tooling_query("SELECT DeveloperName, UserId FROM PlatformEventSubscriberConfig")
        except Exception:  # noqa: BLE001 - the Tooling object is missing on some editions; the step is listed either way
            configured = []
        if not any("Form_Submission_Convert" in str(r.get("DeveloperName")) for r in configured):
            steps.append("Answers PDF: the confirmation runs as the Automated Process user, which cannot open the PDF page, so the email goes "
                         "without the PDF until the Form Submission Convert trigger has a running user. Run scripts/runninguser.py "
                         "--org <org-alias> --user <an active system administrator's username>, deploy what it writes, then in Setup, "
                         "Platform Events, Form Submission Convert, Subscriptions, Manage: Suspend, then Resume.")
    if template_fields.get(N + "Send_Save_Progress_Email__c") or template_fields.get(N + "Stages_Mode__c"):
        steps.append("Save Progress and resume emails: set the template's web form address (Open Web Form or Change Web Form Address) or the org's "
                     "Default Web Form URL, and verify the org's Default Workflow User's email address; the emails are sent from it.")
    record_components = list(report.get("record_components") or [])
    if report.get("header", {}).get("mode") == "created":
        record_components.append(str(report["header"]["component"]).removesuffix("_v0"))
    if "guest" in audiences:
        if record_components:
            steps.append("Guests read record components only through a guest sharing rule on Form Component that covers every component this "
                         "form uses (Read, where Active is true, or where Record Type is Record Component); without it the header or section is "
                         f"blank for guests. Used here: {', '.join(sorted(set(filter(None, record_components))))}. flow-access-fix sets it up.")
        if template_fields.get(N + "Payment_Conditions__c"):
            fields = sorted({c["field"] for c in ((plan.get("payment") or {}).get("condition") or {}).get("conditions") or []})
            steps.append("Conditional payment: the guest permission set needs Read on Form Template's Payment Conditions and on every field the "
                         f"rule reads ({', '.join(fields)}); an unreadable rule blocks submission rather than waiving payment.")
        if plan.get("url_parameters"):
            steps.append("URL parameters: the guest needs Edit on every Form Submission field a parameter fills.")
    guests = guestread.follow_up(guestread.check(plan, (report.get("org") or {}).get("namespace"), org, settings.get("audiences")))
    if guests:
        report["guest_read"] = guests
        steps.append(f"Questions a site's guest user cannot read: {guests['what']}")
    for p in plan.get("url_parameters") or []:
        steps += url_parameter_notes(org, p)
    flow = paymentstep.prefill_flow(plan)
    state = (report.get("prefill") or {}).get("flow_state")
    if flow and state != "active":
        steps.append(f"Prefill flow {flow}: " + ("not found among this org's flows" if state == "missing" else "not active" if state == "inactive"
                                                 else "could not be checked") + ". Build and activate it before the form is opened (it takes the "
                     "input record and returns prefillRecord, and prefillRelatedRecords for tagged sections); until then the form shows that its "
                     "default answers could not be loaded.")
    emails = [v.get("name") for k, v in (plan.get("emails") or {}).items() if isinstance(v, dict) and v.get("name") and k in ("confirmation", "saved", "resume")]
    if emails:
        found = {r["DeveloperName"] for r in org.query(f"SELECT DeveloperName FROM EmailTemplate WHERE DeveloperName IN ({quoted(emails)})")}
        missing = [e for e in emails if e not in found]
        if missing:
            steps.append(f"Email templates the template names but the org does not have yet: {', '.join(missing)}. build-email-templates builds them; "
                         "until then the package sends its built-in emails.")
    gaps = (report.get("picklists") or {}).get("gaps") or []
    if gaps:
        steps.append("Picklist values the plan offers but the org does not, so the form leaves them out: " +
                     "; ".join(f"{g['field']}: {', '.join(g['missing'])} ({g['record_type']} record type)" for g in gaps) +
                     ". Add each value to the field (Setup, Object Manager), then to that record type's picklist values. The form "
                     "already lists them, so no rebuild is needed.")
    steps += report.get("global_values") or []
    steps.append("Reset Form Cache in Form Builder after any metadata change, then open Preview Form from the template record.")
    return steps


def url_parameter_notes(org, parameter: dict) -> list[str]:
    obj = N + "Form_Submission__c"
    try:
        rows = org.query(f"SELECT QualifiedApiName, DataType FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName = '{obj}' "
                         f"AND QualifiedApiName = '{parameter['field'].replace(STAR, N)}'")
    except Exception:  # noqa: BLE001
        rows = []
    kind = (rows[0].get("DataType") if rows else "") or ""
    if kind.startswith("Time"):
        return [f"URL parameter {parameter['param']}: a Time field takes the 24-hour clock in the link ({parameter['param']}=9:30 or 14:05); "
                "9:30 PM or noon is skipped. Flow Tool Kit 5.3 or later."]
    if kind.startswith("Lookup") or kind == "Id":
        return [f"URL parameter {parameter['param']}: a 15-character record Id (what a Lightning email template's lookup merge writes) is "
                "turned into its 18-character form before the prefill flow sees it, on the Flow Tool Kit release that adds this; on an older "
                "org, put the 18-character Id in the link (CASESAFEID in a formula)."]
    return []
