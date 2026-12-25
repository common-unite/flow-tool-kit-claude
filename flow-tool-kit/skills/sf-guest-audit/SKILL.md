---
name: sf-guest-audit
description: Checks what a client's Experience Cloud site exposes to guests: opens each guest form and prefill link logged out and lists every field the browser received but the page did not show, reviews guest flows, and audits guest profiles, permission sets, sharing and site settings, with the fix for each finding. Never writes to the org. Use when someone asks whether a public site, guest forms or prefilled Form Templates expose data, or before or after a guest form goes public.
---

# Guest Exposure Audit

Check your client's guest exposure: what anyone on the internet receives, reads, runs or calls through each Experience Cloud site in an org you build for them, and what to change. Three parts, run in this order after one interview:

1. **The live guest pass.** Open each form as a logged-out visitor, fill it in with fake data, follow the prefill links, and list every field the browser **received**, marked shown on screen or not. A form can be handed a whole record; every field of it then reaches the browser and is readable in the developer console, even though the page shows five of them.
2. **The flow review** (needs the flows' metadata). Finds the flow behind it: a guest flow in system context whose Get Records stores all fields and passes the whole record into a form or record component, with no FLS Record(s) Sanitizer in between.
3. **The setup audit** (needs the org). What each site's guest can read, run or call: profiles, permission sets, guest sharing rules and their counts, site settings, guest flows, Apex. Read only, counts never record data. An opt-in outside probe confirms it from the public URL, and checks whether a file's contents come back to a visitor (it throws them away; nothing is saved).

Nothing here writes to the org. The live pass is a visitor; it may create a test record only where the form saves as it goes, and only with the person's yes.

**Called by** ftk-start ("is the client's site exposing data", "check the guest access", "is this prefilled form safe"), flow-access-fix (after it wires guest access, so the other direction is checked as well), Flow Tool Kit (Sites)' build-site-pages and build-template once a guest form or site is ready, and directly. **Hands over** to flow-access-fix for any change to a guest flow, a guest permission set's flow grants or a guest sharing rule (load `flow-tool-kit:flow-access-fix` with the Skill tool; in chat, read its SKILL.md).

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

| Runtime | Live guest pass | Flow review | Setup audit |
|---|---|---|---|
| Claude Code, local or on the web | Headless: `scripts/guest_pass.cjs` (Node and Playwright with Chromium) | Retrieves the guest flows with the Salesforce CLI | One command with the Salesforce CLI, sharing rule criteria included |
| claude.ai chat, with a Salesforce connector | No browser here: the person captures a HAR with their browser's developer tools and uploads it; the same parser reads it | Only on flow files the person uploads (the review reads a flow's file, which a connector does not return) | Query by query through the connector; sharing rule criteria from Setup or a screenshot |
| claude.ai chat, no connector | The HAR path, as above | Uploaded flow files | Only from screenshots or files the person shares. Tell them plainly the audit needs the org |

Read on demand, beside this file:
- [references/what-it-reads.md](references/what-it-reads.md): every setup audit query, the snapshot, and the chat path.
- [references/safe-guest-setup.md](references/safe-guest-setup.md): what a safe Flow Tool Kit guest setup has.
- [references/outside-probe.md](references/outside-probe.md): the opt-in outside probe.
- Scripts: `guest_pass.cjs` (Node), and `exposure.py`, `flow_review.py`, `guest_audit.py`, `probe.py` (Python 3 standard library). Each takes `--help`.
- Plugin standards: `../../shared/standards/project-config.md` (which org), `../../shared/standards/documentation.md` (section 6, Naming: where files go), `../../shared/standards/runtime.md` (installing Playwright, network access on the web). Where this skill and a standard disagree, the standard wins.

## Safety rules for the live pass

Say these to the person before the first pass, and keep to them.

1. **Only a site you are authorized to test for your client.** The person confirms it in the interview; the plan file records `"authorized": true`, and the script refuses to run without it.
2. **Prefer a sandbox site,** with test records. Test a live site only when the client asks, and then only with test records.
3. **Ask before submitting a form.** The default is to fill in and step through to the last page, then stop without submitting. Offer that first. A submit creates a real submission, runs the form's conversion and sends the form's emails, staff notices included: say so in the question. Submitting needs the person's yes for that form, `"submit": true` in the plan and `--allow-submit` on the command.
4. **Obviously fake test data only**, in the format each field accepts: text starts `BT_` wherever it can (`BT_Guest Check`), and the one email address is `ftk.test.recipient@example.org`, where no one receives mail. Never payment, card, password or file fields. A form that saves as you go (Autosave, Save Progress, a flow that saves between screens) can create a test record even without a submit: say so, and name it for the client to delete.
5. **Never try to bypass a sign-in, a CAPTCHA or bot protection.** The pass stops there and says so.
6. **Read only what the browser receives.** Use each prefill link exactly as given, for a test record the person chose. Never edit a link or guess a record Id to reach someone else's record.
7. **Keep captured payloads in the project folder, and redact personal data in the report.** Captures go to `_audits/guest-pass-<yyyy-mm-dd>/captures/`, out of version control, and are deleted once the fix is confirmed. The reports hold field names and the kind of each value, never the value, and replace link parameter values with placeholders.

## 1. Interview (one round)

Ask everything at once, numbered, each with its default, and go on with the defaults the person accepts:

1. **The site, and authorization.** Which site, and are you authorized by your client to test it? Default: the site of the org in `flow-tool-kit.json`. No live pass without a yes.
2. **Sandbox or live.** Default: the sandbox site.
3. **The forms.** The public addresses of the forms to test. Default: none until named; offer the guest flows the setup audit lists as a hint.
4. **Prefill links and templates.** Real prefill links with their parameters (`?pv1=<test record id>`, a resume link), each for a test record, and which Form Templates use a Pre-fill Template or a prefill flow. Default: none; the pass tests each form blank.
5. **Guest flows to review.** Default: every flow granted to a site's guest (from the setup audit), plus any the person names.
6. **What Claude can read.** In Claude Code with the Salesforce CLI signed in: the metadata, so all three parts run. In chat: the live pass by HAR, the flow review on uploaded flow files, the setup audit through a connector. Default: what this runtime can do, naming the parts it leaves out.
7. **Fill, step, submit.** Default: fill with fake data, step to the last page, never submit.
8. **Where captures go.** Default: `_audits/guest-pass-<yyyy-mm-dd>/captures/`, kept out of version control (offer the `.gitignore` line).

## 2. The live guest pass

**Claude Code:** write the plan (`guest-pass.json`, shape in [references/live-pass.md](references/live-pass.md)) from the answers, then:

```bash
node scripts/guest_pass.cjs --plan _audits/guest-pass-<date>/guest-pass.json --out _audits/guest-pass-<date>/captures
python3 scripts/exposure.py analyze _audits/guest-pass-<date>/captures/capture.json --out _audits/guest-pass-<date>
```

Each form opens in a fresh logged-out browser, and the pass records what the site sent it; what it records, and how it fills and steps: [references/live-pass.md](references/live-pass.md), What the headless pass does.

**Chat:** no browser here. The person captures a HAR with their browser's developer tools (stop before submit) and uploads it, and `exposure.py analyze form.har` reads it: the steps and the command are in [references/live-pass.md](references/live-pass.md), The chat path.

**Rated by what arrived, not by a field's name.** HIGH needs a real record's own value (or another person's record). The form's own setup, its Pre-fill Template, new-record defaults and empty fields are LOW: "sensitive-looking field, default or empty value".

Either way, `exposure.md` lists per form every record and field the browser received, shown or not, what each looks like (date of birth, government id, financial, health, protected characteristic, internal note, secret or token, personal contact, owner or audit), and whether another person's record arrived. `--subject-id <id>` names the record a prefill link is for, when the link does not carry it.

## 3. The flow review and the setup audit (metadata)

Run when the org's metadata is readable (Claude Code with the CLI), or on uploaded flow files.

```bash
# the setup audit (and, opt-in, the outside probe against a site you may test):
python3 scripts/guest_audit.py audit --org <org-alias> [--site "<Site label>"] [--probe "https://<site>/s"] \
    --out _audits/guest-exposure-<date>
# the flow review of the guest flows it found, plus any the person named:
python3 scripts/flow_review.py review --org <org-alias> --flow <Flow_Api_Name> [--flow ...] \
    --snapshot _audits/guest-exposure-<date>/snapshot.json --out _audits/guest-pass-<date>
```

**Which site.** `--site` takes a site's exact name or its path (`/testing`). Anything else, or a word that fits more than one site, stops with the list and audits nothing: put that list to the person and ask which one. Never pick for them, and never guess from a partial name.

**Incomplete is not clean.** When any query or fetch fails, the audit exits 3 and `findings.md` opens with "incomplete: N queries failed" and lists them. Report that first, run it again, and never report a count of findings, or "nothing found", from an incomplete run.

In chat with a connector, the setup audit runs query by query ([references/what-it-reads.md](references/what-it-reads.md), "The chat path"), and the flow review runs on uploaded files: `python3 scripts/flow_review.py review <flow files> --guest-flow <name>`.

The flow review flags, per flow, naming the flow, the element, the component and the fix ([references/flow-review.md](references/flow-review.md)):
- **System context, all fields, to a form, no sanitizer** is HIGH, and so is **a lookup by a value the visitor controls** in system context whose record reaches the screen. Chosen fields that look sensitive in system context are MEDIUM; all fields in the default context, LOW. Each check in full: the reference, What the review flags.

## 4. Report it

Join both parts into one report, then lead with the outcome:

```bash
python3 scripts/exposure.py report --exposure _audits/guest-pass-<date>/exposure.json \
    --flows _audits/guest-pass-<date>/flow-review.json --out _audits/guest-pass-<date>
```

`guest-report.md` has one row per form or flow: what is exposed, the severity, and the first fix; a flow finding the live pass saw in action is marked confirmed. Put it to the person in one sentence first ("The renewal form sends each visitor the contact's birth date and case notes; one flow to fix"), then each HIGH and MEDIUM row, consequence first, then the setup audit's `findings.md` the same way, then the file paths. Every report holds field names and value kinds only, so it can go to the client; it describes how to reach their data, so keep it out of public places. In claude.ai the report can also be shown as an artifact page for the client.

**The fix for a flow sending whole records, in order:**
1. **The FLS Record(s) Sanitizer.** In the system-context flow, pass the record through the Flow Tool Kit action **FLS Record(s) Sanitizer** before the form component: it removes every field the running user has not been granted, so the guest's profile and permission sets decide ([references/flow-review.md](references/flow-review.md), The sanitizer fix, in full).
2. Then, in order: keep the guest's field Read to the fields the form shows, query only the needed fields, avoid system context, and scope prefill templates and flows (`references/flow-review.md`, The fixes after the sanitizer).

A lookup by a value from the link needs a single-use token or a sign-in instead; the sanitizer strips fields, not records.

## 5. Fixing

This skill changes nothing. Then:
- **Guest flows, flow grants, guest sharing rules, the guest save and resume flows:** flow-access-fix makes those changes and checks a guest form still works afterwards. Change in this order: narrow (add the sanitizer, narrow field Read), test the form as a guest, then remove the rest.
- **Object and field access, system permissions, site settings, Apex:** the person changes them in Setup ([references/fix-catalog.md](references/fix-catalog.md)), or asks for the metadata change as separate work.
- **Run the pass and the review again** after the fixes: each finding should be gone, and each form should receive only what it shows.

## How severity is decided

HIGH: anyone can read or change data they should not, today. MEDIUM: exposure wider than needed, or one step from HIGH. LOW: least privilege. INFO: worth knowing. The examples for each: [references/fix-catalog.md](references/fix-catalog.md), How severity is decided.

A guest-readable record can be fetched by anyone through the site's own data services, not only seen on its pages. And whatever a flow hands a component reaches the browser in full, whatever the component shows. So the audit counts what the guest *can* read, and the pass lists what the browser *did* receive.

## Done when

Every named form and link has its row or a note why it could not run, every HIGH and MEDIUM was put to the person, consequence first, and anything not run or not read is said, not guessed. The checklist: [references/common-mistakes.md](references/common-mistakes.md), Done when.

## Common mistakes

Before reporting the audit, check it against [references/common-mistakes.md](references/common-mistakes.md).
