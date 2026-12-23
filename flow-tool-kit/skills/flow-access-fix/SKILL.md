---
name: flow-access-fix
description: Fixes "You do not have the level of access necessary to perform the operation you requested" (FLOW_ACCESS_RESTRICTED) on a screen flow, Flow Section or Flow Tool Kit form, for guests, portal and internal users. Use first whenever that message appears near a flow or form, a guest cannot save progress or resume, or a guest picker shows no records.
---

# Flow Access Fix

One message, "You do not have the level of access necessary to perform the operation you requested", covers most access failures on Flow Tool Kit forms. It nearly always has the same two causes, checked in this order before anything else:

1. **The flow does not require permission to run.** Without that setting a flow runs only for users with Run Flows, which guests and portal users never have, and a permission set grant to it does nothing.
2. **No permission set the running user holds grants the flow.** Once the flow is restricted, everyone who runs it needs a grant, a System Administrator included.

**Changes in the org wait for a yes.** Every grant, assignment, deploy, sharing rule and activation is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([../../shared/standards/asking.md](../../shared/standards/asking.md), Changes in the org).

This skill fixes both for each audience in the project (guest, portal, internal), then the access around the flow: the records it reads, and for guest forms, the save and resume flows.

**Called by** the build skills, once per audience, with the flow or component they built ([references/audiences.md](references/audiences.md), Who calls this skill), and directly. **Hands over** to build-email-templates for the Save Progress email a guest receives, and to sf-guest-audit to check the other direction, what guests can see that they should not (load each with the Skill tool, `flow-tool-kit:build-email-templates`, `flow-tool-kit:sf-guest-audit`; in chat, read its SKILL.md).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/asking.md](../../shared/standards/asking.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

| Runtime | What works |
|---|---|
| claude.ai chat, no Salesforce connector | Diagnose from what the person shares: the message, the flow file or a screenshot of its settings. Run `scripts/flowaccess.py` in the code sandbox on uploaded files to produce corrected files, and give the Setup steps in [references/setup-clicks.md](references/setup-clicks.md). |
| claude.ai chat, with a Salesforce connector | All of the diagnosis: run the read-only queries from `flowaccess.py queries` through the connector (Headless 360: `dispatch_readonly`, the SOQL as `q` in `queryParams`, never in the address). Then the two fixes whose route is on, each after its own yes that names the org: access to a flow or an Apex class, and giving someone a permission set, both in the set chat made for that form; a set the org had already is given too, as it is, when it opens only this form's own fields ([From chat](#from-chat-the-grant-and-the-assignment)). Not from chat yet: requiring permission to run a flow, a guest sharing rule, anything for a guest user, and any change in a set chat did not make (a grant in Form Flow (Guest User) among them). Say it in one line and give the Setup steps ([references/setup-clicks.md](references/setup-clicks.md)). A system-mode copy is never made, turned on or granted from chat. |
| Claude Code, local or on the web, with the Salesforce CLI | Everything: `flowaccess.py diagnose`, retrieve, edit, deploy, and the check in a new guest session with a headless browser. |

Also beside this file:
- [references/worked-example.md](references/worked-example.md): a form fixed end to end.
- `scripts/flowaccess.py --help`: the helper. Editing commands change nothing without `--write`. `scripts/chataccess.py --help`: the grant from chat.
- Plugin standards: `../../shared/standards/documentation.md`, `../../shared/standards/project-config.md`. Where this skill and a standard disagree, the standard wins.

## The first reply: the usual causes, then one question

The first reply to a report of this error **explains before it asks**. Run the read-only checks the org allows first (section 1), then, in this order ([references/first-reply.md](references/first-reply.md), read before writing it):

1. **The usual causes**, all four: the flow or **a subflow it calls** is **not granted** to the audience's set; **require permission to run** and the grant are not both there; Save Progress, Stages or a resume link needs a **system-mode copy**, the org's own choice (section 7); no guest **sharing** rule on the records the flow reads.
2. **What the org read has already ruled out, or found**, one line each. A flow `diagnose` found the guest cannot run is named now, with its exact grant.
3. **One question, last: which site, and which form.** No cause waits on its answer.

The next step after the answer is the no-browser reproduction (section 4), never a debug log.

## 1. Who runs it, and which flow

1. **The audiences.** Read `flow-tool-kit.json` (`../../shared/standards/project-config.md`). No audiences saved: ask ftk-start's one question ("Who fills this form in: the public without signing in, signed-in community members, staff, or a mix?") and save the answer. A handover from another skill names the audience; fix each one it names.
2. **The flow that really runs.** An active override replaces a packaged flow for everyone, so check the override, not the packaged flow. Which flow each symptom points at: [references/diagnosis.md](references/diagnosis.md), Which flow.
3. **The running user.** Guest: the site's guest user (`Site.GuestUserId`). Portal: one real member, by username. Internal: one real staff user, never your own admin login.

In Claude Code, one command answers all three and steps two and three below (`--user <username>` in place of `--site` for a portal or staff user):

```bash
python3 scripts/flowaccess.py diagnose --org <org-alias> --flow <Flow_Api_Name> --site <Site_Name>
```

In chat, `flowaccess.py queries` with the same options prints the same checks as SOQL for the connector.

## 2. Step one: the flow requires permission to run

The flow file carries `<isAdditionalPermissionRequiredToRun>true</isAdditionalPermissionRequiredToRun>` at the top level. Every flow a guest or portal user runs needs it, and so does every subflow it calls. `flowaccess.py restrict <file> --write` sets it; retrieve the flow from the org first, so the fix lands on the version that runs. Saving the flow makes a new version: activate it.

## 3. Step two: the running user's permission set grants it

The permission set needs a `<flowAccesses>` entry for the flow, enabled (the XML: `references/diagnosis.md`). Use the org's own permission set for that audience ([references/audiences.md](references/audiences.md)). The package's permission sets grant only the package's own flows, and you cannot add yours to them. For guests, the set is **Form Flow (Guest User)** (`Form_Flow_Guest_User`): the Flow Tool Kit installer may already have created it; if not, create it with that name, and assign it to the guest user beside Form (Flow User).

- **Claude Code:** retrieve the set, `flowaccess.py grant <permset file> --flow <Flow_Api_Name> --write` (add `--apex <Class>` for an Apex action the flow calls), deploy the set. Never deploy a permission set file you did not retrieve first: write into the org's current copy.
- **Chat with a Salesforce connector:** the grant, after its own yes, below.

### From chat: the grant and the assignment

Two changes, two questions, never in one message and never together with another change. The rules, and whether each route is on, are in [../../shared/standards/org-connector.md](../../shared/standards/org-connector.md) (What chat builds, Chat's routes). **Only in the permission set chat made for that form in this org** (build-template's `newfields.py --chat access`), by the plan's own record of it and the org's answer. `scripts/chataccess.py` carries the grant and build-template's `newfields.py --chat assign` the assignment: each prints its reads first, then the question to ask word for word, and writes the requests; send nothing it did not print. Read [references/from-chat.md](references/from-chat.md) before the first one: the commands, the three steps (read, ask, on the yes), and what the scripts stop at.

- **Ask `ask`, word for word**, alone, and end the turn. A guest user is said as **"anyone who is not signed in"**, in the question and in what you say afterwards.
- A refusal is a stop: say what is in the org and what is missing, and delete nothing. After a no, nothing is asked again.
- The scripts stop, with nothing written, at a set chat did not make, at a guest user (while that route is off), at a flow that runs in system mode, and at a flow another one runs in place of. Say what it said, in one line, then the Setup steps ([references/setup-clicks.md](references/setup-clicks.md)).
- Nothing is bundled (the flow's subflow is its own grant, its own yes) and nothing is ever removed.

## 4. Reproduce it without a browser, then test in a new session

**Reproduce first, changing nothing.** As soon as the site and form are known, before any fix and before any debug log, offer and run the request a logged-out visitor's browser makes:

```bash
python3 scripts/flowaccess.py reproduce --url "https://<site domain>/<site path>/<form page>"
```

It submits nothing (`references/diagnosis.md`, The reproduction). Only on a site of the person's own org. "Not reproduced" is an answer: say it, and go on to the new-session walk.

**A debug log comes last, as its own question.** A trace flag on the guest user is a change in the org: ask for it alone, after the reproduction and the walk found nothing, and end the turn there ([../../shared/standards/asking.md](../../shared/standards/asking.md), Changes in the org). On a no it is a follow-up.

A guest session keeps the access it started with: a grant or an activation never reaches a page that is already open. Test in a new private window (or sign the guest out first: `references/diagnosis.md`, The new session), as the real audience: a guest, a portal member, a staff user. An admin's test proves nothing about anyone else. In Claude Code, do the guest walk with a headless browser; otherwise give the person the steps.

## 5. Only then look further

Both steps are in place and the error stays: check the **subflows** the flow calls, its **Apex actions**, **object and field access** on what it reads, creates and receives, then **record access** (section 6), in that order (`references/diagnosis.md`, Looking further).

## 6. Guest forms: the records a guest reads

A guest sees no record of any object until a **guest sharing rule** shares it: criteria based, read only, for that site's guest user. Object and field read in the guest's set are needed too, and are not enough alone. Whenever a guest flow or form reads records (open events, public Campaigns, a Record Picker's Accounts), remind the person of this, check the org for a rule, and propose the narrowest one for the records the flow actually reads (`flowaccess.py sharing-proposal <flow file> --site <Site_Name>`; [references/guest-sharing.md](references/guest-sharing.md), What the proposal reads). Propose each rule as object, criteria and Read Only, with what it exposes ("every active workshop Campaign, to anyone on the internet"), and write it only on the person's yes (`sharing-rule ... --write`). The package's own guest rules are in the same reference. **Never offer a rule on Form Submission, or write one when asked**, a Pre-fill Template included: anyone on the internet could read that form's default answers. Say so, and give the two ways round (that reference, The pre-fill warning).

## 7. Guest forms: Save Progress, Stages, Autosave and resume

A guest can create a Form Submission but never update one, and cannot read it once saved. So a guest form that saves more than once (Allow Save Progress, Stages Mode, Enable Autosave, or a resume link) needs the org's own **system-mode copies** of two packaged flows, the save override and the resume prefill ([references/guest-save-and-resume.md](references/guest-save-and-resume.md): read it before building one). Build them **only when a guest form actually needs them**: when each guest submits once, leave the packaged flows in place and tell the person why.

Decide from the templates, check whether the installer already deployed the save override, inactive, and build the copy from the packaged flow retrieved from the same org (`flowaccess.py guest-copy`; steps 1 to 3 of the reference). `guest-copy` writes a file; nothing is in the org yet.

**Then four changes, four questions**, each alone in its message with the turn ended there. A yes to one is never a yes to the next, and a no stops there with the org left as it is:
- **The deploy of the inactive copy** (for resume, with its picklist value). Running these copies in system context is the org's own security decision, so say what each copy exposes (the reference has the words) and that, inactive, nothing runs through it yet.
- **The grant** (step two) in the set of **every** audience that saves, since the override serves their saves too, creating Form Flow (Guest User) when the org has none: name the flow, each set and who has it.
- **The assignment** of Form Flow (Guest User) to each site's guest user: name the site, and say it reaches anyone who is not signed in.
- **The activation**, last, so no save meets the override without its grant. Before asking, say plainly: "Once this override is active, every save in the org runs through it in system mode: guests, portal users and staff, on every form, not only this one."

## 8. Portal and internal users

A portal or staff user who has only Form (Flow User) cannot save progress or submit: give portal users an org set with Edit on Form Submission and Form Submission Stage, and staff Form Builder Internal User. Never give the Edit set to the guest user. Once a flow is restricted, staff need the grant too. In full: `references/audiences.md`.

## 9. Wiring a new flow

When another skill hands over a new flow, do in the same change, for each audience it names: both steps, its subflows and Apex classes likewise, object and field read, and for guests the sharing proposal. Then the walk in a new session ([references/audiences.md](references/audiences.md), Wiring a new flow).

## Done when

The message is gone for every audience, tested in a new session as that audience. The checklist, line by line: [references/common-mistakes.md](references/common-mistakes.md), Done when.

## Common mistakes

Before reporting the fix done, check it against [references/common-mistakes.md](references/common-mistakes.md).
