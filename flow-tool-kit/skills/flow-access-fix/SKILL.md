---
name: flow-access-fix
description: Fixes "You do not have the level of access necessary to perform the operation you requested" (FLOW_ACCESS_RESTRICTED) on a screen flow, Flow Section or Flow Tool Kit form, for guests, portal and internal users, and sets up what a guest form needs around its flows. Use first whenever that message appears near a flow or form, a debug log stops at FLOW_CREATE_INTERVIEW_BEGIN, a guest cannot save progress or resume, or a guest picker shows no records.
---

# Flow Access Fix

One message, "You do not have the level of access necessary to perform the operation you requested", covers most access failures on Flow Tool Kit forms. It nearly always has the same two causes, checked in this order before anything else:

1. **The flow does not require permission to run.** Without that setting a flow runs only for users with Run Flows, which guests and portal users never have, and a permission set grant to it does nothing.
2. **No permission set the running user holds grants the flow.** Once the flow is restricted, everyone who runs it needs a grant, a System Administrator included.

**Changes in the org wait for a yes.** Every grant, assignment, deploy, sharing rule and activation is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([_shared/standards/asking.md](_shared/standards/asking.md), Changes in the org).

This skill fixes both for each audience in the project (guest, portal, internal), then the access around the flow: the records it reads, and for guest forms, the save and resume flows.

**Called by** build-flow-section and build-custom-lwc (once per audience, with the flow or component they built), build-template (its `setup` list for guests), Flow Tool Kit (Sites)' build-site-pages, new-mapping-flow, ftk-start ("access errors on a form or flow"), and directly: "the public form says I do not have access", "guests cannot save progress", "the event picker is empty on the site". **Hands over** to build-email-templates for the Save Progress email a guest receives, and to sf-guest-audit to check the other direction, what guests can see that they should not (load each with the Skill tool, `flow-tool-kit:build-email-templates`, `flow-tool-kit:sf-guest-audit`; in chat, read its SKILL.md).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([_shared/standards/asking.md](_shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([_shared/standards/org-connector.md](_shared/standards/org-connector.md)).

| Runtime | What works |
|---|---|
| claude.ai chat, no Salesforce connector | Diagnose from what the person shares: the message, the flow file or a screenshot of its settings. Run `scripts/flowaccess.py` in the code sandbox on uploaded files (`inspect`, `restrict`, `grant`, `sharing-proposal`, `sharing-rule`) to produce corrected files, and give the Setup steps in [references/setup-clicks.md](references/setup-clicks.md). |
| claude.ai chat, with a Salesforce connector | All of the diagnosis: run the read-only queries from `flowaccess.py queries` through the connector (Headless 360: `dispatch_readonly`, the SOQL as `q` in `queryParams`, never in the address). Then the two fixes whose route is on, each after its own yes that names the org: access to a flow or an Apex class, and giving someone a permission set, both in the set chat made for that form; a set the org had already is given too, as it is, when it opens only this form's own fields ([From chat](#from-chat-the-grant-and-the-assignment)). Not from chat yet: requiring permission to run a flow, a guest sharing rule, anything for a guest user, and any change in a set chat did not make (a grant in Form Flow (Guest User) among them). Say it in one line and give the Setup steps ([references/setup-clicks.md](references/setup-clicks.md)). A system-mode copy is never made, turned on or granted from chat. |
| Claude Code, local or on the web, with the Salesforce CLI | Everything: `flowaccess.py diagnose`, retrieve, edit, deploy, and the check in a new guest session with a headless browser. |

Read on demand, beside this file:
- [references/diagnosis.md](references/diagnosis.md): every message a form shows and its cause, the queries, how to read a debug log, and the order to look further.
- [references/audiences.md](references/audiences.md): what guests, portal users and internal users each need, and which permission sets carry it.
- [references/guest-sharing.md](references/guest-sharing.md): proposing the narrowest guest sharing rule from what the flow or form reads.
- [references/guest-save-and-resume.md](references/guest-save-and-resume.md): the system-mode copies for guest Save Progress, Stages, Autosave and resume, verified against the package.
- [references/setup-clicks.md](references/setup-clicks.md): the same fixes as clicks in Setup and Flow Builder, for chat or a person.
- [references/worked-example.md](references/worked-example.md): one public form fixed end to end, with the commands.
- `scripts/flowaccess.py --help`: the helper. Editing commands change nothing without `--write`. `scripts/chataccess.py --help`: the grant from chat (the assignment is build-template's `newfields.py --chat assign`).
- Plugin standards: `_shared/standards/documentation.md` (flow names and descriptions; section 6, Naming), `_shared/standards/project-config.md` (the audiences). Where this skill and a standard disagree, the standard wins.

## The first reply: the usual causes, then one question

The first reply to a report of this error **explains before it asks**. Run the read-only checks the org allows first (section 1), then answer in this shape, in this order:

1. **The usual causes**, all four, in a short paragraph or list, for a guest form:
   - the form's flow, or **a subflow it calls**, is **not granted** to the guest user's permission set (Form Flow (Guest User));
   - the flow is set to **require permission to run** with no grant, or is granted without that setting: each needs the other;
   - **Save Progress, Stages or a resume link** needs a **system-mode copy** of the save or prefill flow, which is the org's own choice to make (section 7);
   - the **sharing** on the records the flow reads: no guest sharing rule.
2. **What the org read has already ruled out, or found**, one line each ("Save Progress is off on every guest template, so not the third"). When `diagnose` found a flow the guest cannot run, **name that flow and the exact grant** its `fix` lines print (the flow, the permission set) now: no log is needed first.
3. **One question, last: which site, and which form** (its public address is best). One question, not two, and no cause waits on its answer. Skip it when the request named them.

Signed-in and staff reports take the same shape with that audience's set. The next step after the answer is the no-browser reproduction (section 4), never a debug log.

## 1. Who runs it, and which flow

1. **The audiences.** Read `flow-tool-kit.json` (`_shared/standards/project-config.md`). No audiences saved: ask ftk-start's one question ("Who fills this form in: the public without signing in, signed-in community members, staff, or a mix?") and save the answer. A handover from another skill names the audience; fix each one it names.
2. **The flow.** A Flow Section: the section's Flow API Name. A flow on a page: the flow component's API name, or `flowDevName` in the failing request. "You do not have permission to run this form's save process": the save flow, `(Form) Upsert | Overridable`. A form that fails as it opens: the template's Prefill Flow. Then the flow that **really runs**: an active override replaces a packaged flow for everyone, so check the override, not the packaged flow.
3. **The running user.** Guest: the site's guest user (`Site.GuestUserId`). Portal: one real member, by username. Internal: one real staff user, never your own admin login.

In Claude Code, one command answers all three and steps two and three below:

```bash
python3 scripts/flowaccess.py diagnose --org <org-alias> --flow <Flow_Api_Name> --site <Site_Name>
python3 scripts/flowaccess.py diagnose --org <org-alias> --flow FlowToolKit__Form_Submission_Upsert --user <username>
```

In chat, `python3 scripts/flowaccess.py queries --flow <Flow_Api_Name> --site <Site_Name>` prints the same checks as SOQL for the connector.

## 2. Step one: the flow requires permission to run

The flow file must contain, at the top level between `<interviewLabel>` and `<label>`:

```xml
    <isAdditionalPermissionRequiredToRun>true</isAdditionalPermissionRequiredToRun>
```

In Flow Builder it is the advanced setting "Override default behavior and restrict access to enabled profiles or permission sets". Every flow a guest or portal user runs needs it, and so does every subflow it calls. `flowaccess.py restrict <file> --write` sets it; retrieve the flow from the org first, so the fix lands on the version that runs. Saving the flow makes a new version: activate it.

## 3. Step two: the running user's permission set grants it

The permission set must contain:

```xml
    <flowAccesses>
        <enabled>true</enabled>
        <flow>Flow_Api_Name</flow>
    </flowAccesses>
```

Use the org's own permission set for that audience ([references/audiences.md](references/audiences.md)). The package's permission sets grant only the package's own flows, and you cannot add yours to them. For guests, the set is **Form Flow (Guest User)** (`Form_Flow_Guest_User`): the Flow Tool Kit installer may already have created it; if not, create it with that name, and assign it to the guest user beside Form (Flow User).

- **Claude Code:** retrieve the set, `flowaccess.py grant <permset file> --flow <Flow_Api_Name> --write` (add `--apex <Class>` for an Apex action the flow calls), deploy the set. Never deploy a permission set file you did not retrieve first: write into the org's current copy.
- **Chat with a Salesforce connector:** the grant, after its own yes, below.

### From chat: the grant and the assignment

Two changes, two questions, never in one message and never together with another change. The rules, and whether each route is on, are in [_shared/standards/org-connector.md](_shared/standards/org-connector.md) (What chat builds, Chat's routes): access to a flow, access to an Apex class, giving someone a permission set, and giving a guest user anything. **Only in the permission set chat made for that form in this org** (build-template's `newfields.py --chat access`), by the plan's own record of it and the org's answer. Each script prints its reads first (the org's namespace before any other), then the question to ask word for word, and writes the requests; send nothing it did not print, but for what chat-build.md says a change through Headless 360 also takes. build-template's scripts are in the folder that `python3 _shared/lib/siblings.py build-template --subdir scripts` prints:

```bash
python3 scripts/chataccess.py --flow <Flow_Api_Name> --plan plan.json --connector "<name>" --out grant.json     # or --class <Apex_Class>; --plan again for another form's set
python3 <build-template's scripts>/newfields.py plan.json --chat assign --person <user Id> --connector "<name>" --out assign.json     # the assignment
```

1. **Read.** Run each read it prints through the connector, save each answer whole, as it came back, under its key in one file, and run it again with `--rows <that file>` until it prints no more. A read that fails is a stop: say which.
2. **Ask `ask`, word for word**, alone, and end the turn. A grant's question names the flow or class, every permission set it goes into, and who has each set. An assignment's names each person and everything the set opens, read from the org. A guest user is said as **"anyone who is not signed in"**, in the question and in what you say afterwards.
3. **On the yes,** build-template's `chatbuild.py`: `yes` with the printed `question` id, then `next` and `sent --rows <the whole answer>`, one at a time (the first ones read again what the question rested on, and anything else there now is a stop), then `reads` and `check`. The grant or the assignment is done when the check passes. A refusal is a stop: say what is in the org and what is missing, and delete nothing. An answer that may have worked is `unclear`: what it made is read before anything is sent again.

**How a read and a change are sent** is the table at the top of build-template's `references/chat-build.md` (the part each connector takes, `path`, `params` and `soql` apart); save every answer whole, as it came back. **A yes the script refuses, and a no,** are step 4 there: say its one-line reason first, then the question word for word; after a no, nothing is asked again. The words handed in are the person's whole message, never cut or restated, and a refused answer closes its question: only their next message answers the one it prints.

They stop, with nothing written, at a set chat did not make (a profile's, a package's, and one a plan only names among them), at a set a guest has or that is inside a group and at a guest user (while that route is off), at a flow that runs in system mode, and at a flow another one runs in place of. The assignment alone has one case more: a set the org had already, given as it is, when the org says it opens this form's own fields and nothing else. Say what it said, in one line, then the Setup steps ([references/setup-clicks.md](references/setup-clicks.md)). A flow that is only a draft can be granted. The grant does nothing until the flow requires permission to run: say so when it does not yet. A requests file from another chat is refused ("cannot verify this file"): run the same command again, which reads what is in the org and asks again only for what is missing. Nothing is bundled (the flow's subflow is its own grant, its own yes) and nothing is ever removed.

## 4. Reproduce it without a browser, then test in a new session

**Reproduce first, changing nothing.** As soon as the site and form are known, before any fix and before any debug log, offer and run the request a logged-out visitor's browser makes, and read the server's own answer:

```bash
python3 scripts/flowaccess.py reproduce --url "https://<site domain>/<site path>/<form page>"
python3 scripts/flowaccess.py reproduce --url "<form page>" --flow <Flow_Api_Name> --flow-file <retrieved flow file>   # Aura sites
```

It opens the page with no session, reports a sign-in redirect, an HTTP error or the access message, reads the form's record as the guest on an LWR site, and on an Aura site starts the named screen flow as the guest, only when its file shows nothing written before its first screen. It submits nothing. Only on a site of the person's own org. `curl -sL <form page>` reads the same page by hand. "Not reproduced" is an answer: say it, and go on to the new-session walk.

**A debug log comes last, as its own question.** A trace flag on the guest user is a change in the org: ask for it alone, after the reproduction and the walk found nothing, and end the turn there ([_shared/standards/asking.md](_shared/standards/asking.md), Changes in the org). On a no it is a follow-up.


A guest session keeps the access it started with: a grant or an activation never reaches a page that is already open, and the save keeps failing. Test in a new private window, or sign the guest out at `https://<site domain>/<site path>/secur/logout.jsp` and load the form again. Test as the real audience: a guest in a private window, a portal member, a staff user. An admin's test proves nothing about anyone else. In Claude Code, do the guest walk with a headless browser; otherwise give the person the steps.

## 5. Only then look further

Both steps are in place and the error stays. Check, in this order ([references/diagnosis.md](references/diagnosis.md)):

1. **Subflows** the flow calls: each needs both steps for the same audience (`flowaccess.py inspect` lists them).
2. **Apex actions**: a custom invocable needs Apex Class Access in the same set. Packaged actions come with Form (Flow User).
3. **Object and field access** on everything the flow reads, creates and receives as input.
4. **Record access**: the rows themselves. Guests: section 6. Portal users: the external sharing model, sharing sets and sharing rules.

## 6. Guest forms: the records a guest reads

A guest sees no record of any object until a **guest sharing rule** shares it: criteria based, read only, for that site's guest user. Object and field read in the guest's set are needed too, and are not enough alone. Whenever a guest flow or form reads records (open events, public Campaigns, programs taking applications, volunteer shifts, a Record Picker's Accounts), remind the person of this, check the org for a rule, and propose the narrowest one for the records the flow actually reads:

```bash
python3 scripts/flowaccess.py sharing-proposal <flow file> --site <Site_Name> --existing sharingRules/<Object>.sharingRules-meta.xml
```

It reads the flow's own filters (Active equals True, Type equals Workshop) as the rule's criteria, says when an existing rule already covers them, and asks when no fixed filter exists. Propose each rule as object, criteria and Read Only, with what it exposes ("every active workshop Campaign, to anyone on the internet"), and write it only on the person's yes (`sharing-rule ... --write`). The package's own guest rules (Form Template, Pre-fill Templates, record components) are in [references/guest-sharing.md](references/guest-sharing.md). Never share Form Submission records with guests, except Pre-fill Templates.

## 7. Guest forms: Save Progress, Stages, Autosave and resume

A guest can create a Form Submission but never update one, and cannot read it once saved. So a guest form that saves more than once needs the org's own **system-mode copies** of two packaged flows, verified against the package in [references/guest-save-and-resume.md](references/guest-save-and-resume.md). Build them **only when a guest form actually needs them**:

| A guest form uses | It needs |
|---|---|
| Allow Save Progress, Stages Mode or Enable Autosave | **(Form) Upsert \| Guest Override** (`Form_Submission_Upsert_Guest`): a flow override of `(Form) Upsert \| Overridable` in System Context Without Sharing |
| Resume links (the Save Progress email, or the Stages "Email me a resume link" button) | **(Form) Prefill \| Guest Resume** (`Form_Submission_Prefill_Guest`): a copy of `(Form) Prefill \| Template` in System Context Without Sharing, added to the Prefill Flow picklist and chosen as the Prefill Flow on every such template |
| None of these: each guest submits once | Nothing. Leave the packaged flows in place and tell the person why: a single submit is one insert, which the packaged save flow already handles for guests |

1. **Decide from the templates.** Query the guest templates' Save Progress, Stages and Autosave settings (the query is in the reference) and save the rows as JSON. `flowaccess.py guest-copy upsert|prefill <retrieved file> --templates <rows.json> --out <dir> --write` builds a copy only when a template needs it, names the templates and settings that need it, and otherwise prints "not needed, so not built" and writes nothing. A guest save refused because a URL parameter or prefill passes a record the guest cannot read is not a reason for the override: stop passing that record.
2. **Check the org first:** the installer may have deployed the save override already, inactive.
3. **Build the copy** from the packaged flow retrieved from the same org. `guest-copy` writes a file; nothing is in the org yet.
4. **Then four changes, four questions**, each alone in its message with the turn ended there. A yes to one is never a yes to the next, and a no stops there with the org left as it is:
   - **The deploy of the inactive copy** (for resume, with its picklist value). Running these copies in system context is the org's own security decision, so say what each copy exposes (the reference has the words) and that, inactive, nothing runs through it yet.
   - **The grant** (step two) in the set of **every** audience that saves, since the override serves their saves too, creating Form Flow (Guest User) when the org has none: name the flow, each set and who has it.
   - **The assignment** of Form Flow (Guest User) to each site's guest user: name the site, and say it reaches anyone who is not signed in.
   - **The activation**, last, so no save meets the override without its grant. Before asking, say plainly: "Once this override is active, every save in the org runs through it in system mode: guests, portal users and staff, on every form, not only this one."

## 8. Portal and internal users

- **Saving.** Form (Flow User) grants Create and Read on Form Submission and Form Submission Stage, never Edit, so it stays assignable to guests. A portal or staff user who has only that set cannot save progress or submit: give portal users an org set with Edit on both objects, and staff Form Builder Internal User. Never give the Edit set to the guest user.
- **Restricted flows.** Once a flow is restricted, staff need the grant too: Run Flows no longer covers it.
- **Portal record access.** Form Submission is private to external users: a member updates submissions they own. Another member resuming it needs a sharing rule or sharing set.

## 9. Wiring a new flow

When another skill hands over a new flow (a Flow Section, a screen flow on a site page, a subflow), do in the same change, for each audience it names: restrict it, grant it in that audience's set, its subflows and Apex classes likewise, object and field read on what it reads, and for guests the sharing proposal. Then the walk in a new session. A renamed flow needs its grant again: the grant names the flow.

## Done when

- The message is gone for every audience, tested in a new session as that audience.
- Every flow a guest or portal user runs, and every subflow, requires permission to run and is granted in the org's own set for that audience.
- Every record a guest flow or form reads is shared by a read-only guest rule the person agreed to, with criteria, and nothing more.
- A guest form with Save Progress, Stages, Autosave or resume has its active system-mode copies, each deployed, granted, assigned and activated on its own yes, and a resume walk passed in a new private window (the person's own, or Claude Code's save walk on their yes). An org whose guest forms each submit once keeps the packaged flows, and the person was told why.
- Everything created carries a description in the shape `_shared/standards/documentation.md` sets: what it is for and, for system mode, why.
- The person has a short list of what changed and why, and of what is not from chat yet with who does it.

## Common mistakes

| Mistake | Instead |
|---|---|
| Asking which site before saying anything | The four usual causes and what the org read ruled out, then the one question |
| A debug log as the next step | `flowaccess.py reproduce` first: it changes nothing. The log is its own question, last |
| "The fix depends on a log" when `diagnose` found the flow | Name the flow and the grant from its `fix` lines now |
| Granting the flow and stopping | Restrict it too: a grant does nothing on an unrestricted flow |
| Restricting the flow and stopping | Grant it to every audience, staff included |
| Debugging object access, field access or Apex first | The two steps first, every time |
| Testing in the guest session that was already open | A new private window, or the logout address |
| Checking the packaged save flow when an override is active | Check and grant the flow that runs |
| Adding your flow to a packaged permission set | The org's own set for that audience |
| A guest sharing rule with no criteria, or sharing Form Submission | Criteria from what the flow reads; Form Submission only for Pre-fill Templates |
| A system-mode copy built from an old file or from source | Retrieve the packaged flow from the same org first |
| From chat, granting the flow and assigning the set on one yes | Two questions, each alone: `chataccess.py`, then `newfields.py --chat assign` |
| "The guest user" in a question a partner answers | "Anyone who is not signed in" |
| From chat, a record for a set chat did not make, a guest user or a system-mode flow | `chataccess.py` stops there: say what it said, with the Setup steps |
| Activating a system-mode copy without the person's yes | Deploy it inactive, say that every audience's saves will run through it in system mode, activate on their yes |
| One yes taken for the copy's deploy, grant, assignment and activation | Four questions, in that order, each in its own message |
| Building the save override for a guest form that submits once | Only Save Progress, Stages or Autosave need it; otherwise the packaged flow stays |
| An Edit permission set for the guest user | Guests save through the save override; Salesforce blocks Edit for guests |
