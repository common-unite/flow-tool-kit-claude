# What the org needs after the build, and who comes next

The build's report lists, under `setup`, only the items this template needs, each in full below, and under `handoffs` the skills that finish it.

## Handing over

In this order, loading each skill with the Skill tool (`flow-tool-kit:build-form-component`, `flow-tool-kit:build-flow-section`, `flow-tool-kit:build-custom-lwc`, `flow-tool-kit:build-email-templates`, `flow-tool-kit:new-mapping-flow`; in chat, read its SKILL.md):

1. **build-form-component** for each metadata component the plan names and the org does not have yet (`action: build metadata`), and for an approved `update` to a shared component, then a rebuild, so the section shows it.
2. **build-flow-section** and **build-custom-lwc** for each section the report's `handoffs` names.
3. **build-email-templates** for the confirmation, Save Progress and resume emails the plan designs. The template names them already; until they are built, the package sends its built-in emails, and the report lists the names the org does not have yet.
4. **new-mapping-flow** for the conversion to records.

## Optional: offer consolidate-sections once

A section of questions only one form asks (`form-only`) belongs to that form, as JSON on the section. When an org has several templates, some of those sections may turn out to ask the same questions. Merging them into one shared component is **optional** and is the **consolidate-sections** skill's job, not this one's: not every consultant or organization will use it.

- **In Claude Code only.** Chat cannot put a shared component on forms that are built, so a chat build does not offer it.
- **After a build, when the org has two or more templates, offer it once,** in one line, and move on whatever the answer: *"Some sections may repeat across your templates. Would you like me to check, and merge any that do into one shared component? It is optional; nothing changes without your yes."* Never run it as a step of the build, and never offer it again in the same session after a no.
- **On a yes,** run org-catalog again (so its catalog knows this build), then load `flow-tool-kit:consolidate-sections` with the Skill tool (in chat, read its SKILL.md) and pass this template's `plan.json` along. It works on the whole org, shows each group and every difference before anything changes, and records any merged section in this template's `plan.json` (`build --plan`) so the next rebuild keeps the shared component.

## The answers PDF: the conversion's running user

With **Attach PDF to Confirmation Email** on (a long form that sends a confirmation), each confirmation email carries a PDF of the answers, also saved in the submission's Files. The email is sent by the conversion, which runs on the **Form Submission Convert** platform event trigger. Salesforce runs that trigger as the **Automated Process** user unless a running user is named, and Automated Process cannot be given access to the page that draws the PDF. Without a running user the email goes **without** the PDF, the submission still converts, and its Conversion Log carries a warning saying so.

Set it once per org:

1. Pick an active user with the System Administrator profile who will stay active.
2. Write the config (it checks the user when given the org):
   ```bash
   python3 scripts/runninguser.py --user <username> --out <project-dir> --org <org-alias>
   ```
   It writes `platformEventSubscriberConfigs/Form_Submission_Convert_Running_User.platformEventSubscriberConfig-meta.xml`, consumer `FlowToolKit__Form_Submission_Convert`. Salesforce has no Setup screen that creates one.
3. Deploy it, once the person agrees: `sf project deploy start --source-dir <project-dir>/force-app/main/default/platformEventSubscriberConfigs/Form_Submission_Convert_Running_User.platformEventSubscriberConfig-meta.xml --target-org <org-alias>`.
4. Setup, Platform Events, **Form Submission Convert**, Subscriptions, **Manage** next to `Form_Submission_Convert`: **Suspend** and confirm, then **Resume** and confirm. Without this Salesforce can take an unspecified time to use the new user; Resume processes any event that arrived meanwhile.
5. Check: the Subscriptions list shows the user in the User column, and, when the person asks build-email-templates for a test email (it asks before creating one, to its fake test recipient, never a real mailbox), the Conversion Log shows the confirmation with the PDF attached.

What changes: records the conversion creates show that user as Created By and owner, and the Conversion Log rows are created by that user. The trigger still runs in system context. If the user is deactivated, run the steps again with another.

If the org overrides the send flow `(Form Submission) Convert | Utility | Send Email | Overridable`, its override gets no PDF until the new steps are copied in; new-mapping-flow covers that.

## Save Progress and resume emails

- **Save Progress email** (ordinary pages with Save Progress on): set where the form lives, with **Open Web Form** or **Change Web Form Address** on the template, or the org's Default Web Form URL. Without an address no email is sent and a Conversion Log row says how to fix it.
- **Stages mode** never sends the Save Progress email; the **Email me a resume link** button sends the resume email (Email Template Name Resume Form).
- Both are sent from the org's **Default Workflow User**, whose email address must be verified.
- A guest who opens a resume link sees a new form with a notice unless the org lets guests resume (a system-mode copy of the prefill flow): that is the org's own security decision, and flow-access-fix explains it.

## Guests (a public site)

| The template uses | The guest needs |
|---|---|
| Any record component (a created Compact or Split header, an extended or shared component) | A guest sharing rule on Form Component that covers every component the form uses: Read, where Active is true, or where Record Type is Record Component. Without it the header or section is blank and the form shows an error ("Form Name is Not Valid", Form Load Error) |
| A record component that is not active | Active turned on, after asking (other templates may use it). The build makes every component active and names any inactive one it only uses (`inactive_components`) |
| Conditional payment | Read on Form Template's Payment Conditions, and on every field the rule reads. An unreadable rule blocks submission rather than waiving payment |
| URL parameters | Edit on every Form Submission field a parameter fills |
| Your own Form Template fields in the header (Brand_Color__c) | Read on them |
| New fields | The permission set newfields.py wrote, assigned to the guest user |
| Any question | Read on its field, Flow Tool Kit's own fields included (below) |

**A question the guest cannot read is not drawn,** and a section whose every question is hidden shows as an empty box. Form Flow User opens only some packaged fields; the rest are in sets such as Form Questions All Access. The build reads each active site's guest user and names every question it cannot read, with the sites and the sets that open it (`guest_read`, and a setup step; in chat, a follow-up).

**Never a sharing rule or read access on Form Submission,** a Pre-fill Template included: the guest needs access to the fields, never to a saved record.

flow-access-fix sets these up; sf-guest-audit checks what guests can see.

## The prefill flow

A template whose plan names `prefill.flow` carries it in **Prefill Flow API Name**. The flow must be active before anyone opens the form, or the form says its default answers could not be loaded.

It takes the input `record` (the Form Submission, already holding the Prefill Template, source and URL parameter values) and returns `prefillRecord`; to fill a repeater or table section with related rows it also returns `prefillRelatedRecords`, built by the **Form Submission | Prefill From Mapped Record** action in **Related Records** mode with the section's **Section Tag**. The report lists the step when the flow is missing or inactive.

Section Tag is a restricted picklist sharing the **Data Conversion Tag(s)** value set (Default, Contacts, Tasks, Cases, Opportunities as shipped). A tag the org lacks stops a metadata-mode build; records mode leaves it off and lists it. Add the value in Setup, Picklist Value Sets, Data Conversion Tag(s), then rebuild. Each tag is used once per template.

## Removing a draft build

To take a prototype or a test build out of the org, delete what the build added, using the Ids in the report and in `plan.json` `build`:

1. The Form Template (`template_id`). Its pages and sections go with it.
2. Its **Pre-fill Template**: the Form Submission Flow Tool Kit created with the template (`prefill_template_id`, marked Is Pre-fill Template, auto-named). Deleting the template does not delete it. Delete it only when no other template or section names it in its Pre-fill Template field. For a template built before the report named it, read the template's Pre-fill Template field before deleting the template.
3. The record components in the report's `components` (each with its Id), once no other template or section uses them: a header or a shared component often serves other templates too. Never a component the plan reused.

Leave `build` in `plan.json`: a later build finds the template gone, builds a new one under the same names, and deletes the old Pre-fill Template if it is still there and unused.

## After any change

Reset Form Cache in Form Builder after a metadata change, then open Preview Form from the template record. On an Experience Cloud LWR site, the site serves its last publish: publish it again after a package upgrade or component change.
