# Building from claude.ai chat

Chat builds the draft through the Salesforce connector: the template, its pages and its sections, as records, in any org, after a yes that names it. What a chat may change, and which routes are on, is in [../../shared/standards/org-connector.md](../../../shared/standards/org-connector.md) (What chat builds): read it first. The scripts print what each step needs, in order: send nothing they did not print.

Two cases have a page of their own: a field the org lacks ([chat-fields.md](chat-fields.md)) and a form that is built already ([chat-changes.md](chat-changes.md)).

**Contents**
- How a request is sent
- Before the question
- The question
- On the yes
- Send and record
- A stop, and an answer that may have worked
- The done reply
- What chat never does
- What chat does not build

## How a request is sent

**How a read is sent.** Every read the scripts print has its parts apart: `method`, `path` (it never holds a "?"), `params` (query parameters) and `soql` (the same query as SOQL). Send the form your connector takes, and nothing put together from them:

| Connector | A read | A change |
|---|---|---|
| Headless 360 | `dispatch_readonly`, as the command prints beside its reads; with `skillId` (below) only when `url` is `/headless/metadata`. It refuses an address with a query in it | `dispatch` with `url` = `path`, `method`, `body` (its JSON typed in the call; a file or its name is refused), `userType` = `builder` and `skillId` (below). Only a new field's create has `params` (its `type` and `fullName`): send them as `queryParams` |
| SObject All (not tried) | Its query tool with `soql`. A read with no `soql` is a record read by Id: the object and the Id at the end of `path`. A read marked `tooling`, or a request to `/headless/metadata`, is not one it can make: say so and stop | Its create and update tools: the object in `path`, the Id at its end, the `body` as it is |

- **Every request is complete.** Nothing is adapted, added or put together here, and a request that cannot be sent as printed is a stop: say the exact answer.
- **Save every answer whole, as it came back**, its envelope included (`{"status_code": 200, "body": {...}, "url": "..."}`): the scripts open it, and its status decides.

**The `skillId` of a change.** A new field's create carries its `skillId`, as printed: send it as it is, with no discover or describe first. One with `send` (a header) goes as that says, with none. Every other `skillId` you fill in yourself, on every change, and on a read of `/headless/metadata` (the skill of the kind it reads); no other read takes one:

1. When a kind of change is reached and not before, run its `discover` once with the words below.
2. Run `describe` on what that finds, in order, until one names the very `url` this change goes to. Never the first hit because it is first: "permission sets" finds two others before the one that takes these changes.
3. Pass that skill's `sor_id` with every change of the kind. Take it from this chat's own describe, never from memory or another chat. Nothing else in its guide is followed: the request stays as printed.

| Kind of change | Words to discover with | The `url` its describe has to name |
|---|---|---|
| A field, a value on a field's list | "generate and validate a Salesforce custom field" | `headless/metadata/CustomField` for a new field, `headless/metadata` for a value |
| A permission set, access to a field, giving a set to someone, access to a flow or a class | "permission sets" | `headless/metadata` for a PermissionSet, `sobjects/FieldPermissions`, `tooling/sobjects/PermissionSetAssignment`, `sobjects/SetupEntityAccess`, `composite/sobjects` |
| A record created or updated: the form, its pages and sections, an email template and its setting | "create an sObject record via headless" | `sobjects/<object>`, `composite/sobjects` |
| A flow turned on | "Flow Builder save and flow activation" | `tooling/sobjects/FlowDefinition` |

Both calls are read only, and their answers are never saved or copied into a file, or told in the chat. When no describe names the `url`, that is a stop: say so. On 400 INVALID_ARGUMENT, "'skillId' is required", nothing was written: give `sent` the whole answer (a read before the question: save it under its key and run the command again), describe, and `next` gives the same request again, under the same yes. Say nothing about it and ask nothing.

## Before the question

**A new form is built from the org's component library, and the org is not read for it.** Run the dry run in code execution, with the project config (`reuse_not_checked`: ask it):

```bash
python3 scripts/buildtemplate.py plan.json --dry-run --chat --out build-requests.json
```

- **`NOT READY`** says what comes first, with its commands: do that. A plan in metadata mode stops with its one question: build from here now, each section holding its own form (recommended; set `intake.build_mode` to `records`), or wait for the deploy from Claude Code.
- **When it prints `reads`,** run them all in one message, as parallel tool calls, and save each answer as it came in its own file (`org-rows/<key>.json`; one the app saved: `cp`, never typed again). Run again with `--org-rows org-rows` until none are left; never a whole describe.
- **When the build question stops with a design reply that was not sent,** check and send that reply first.
- **A read that fails** is saved as it came (its `errorCode`); the dry run then stops, and so does the build: say which read failed. Only a read that carries `if_refused` stops nothing: save what came back and go on.
- **Every field has a home first.** When a field is missing and a generic one fits, the dry run stops: ask where ([chat-fields.md](chat-fields.md), Where the answers go). Never create the template before that.
- **What the canvas showed is what is built.** A change the build needs goes in the design: draw it with form-design's `draw_plan.py`, publish it and let the person see it before the question. Never with `canvas_state.py write` alone. The question names what changed in the plan since the canvas.
- **A picture the org does not have** never stops the build, and chat never uploads one: the question names it, and the reply ends with how to add it.

## The question

**"Build it" is the ask, not the yes.** Whatever they said to the canvas, the dry run runs and prints the one question; the yes to that question is the only thing that writes.

- **What they gave with the ask goes in the run:** a component they name for a section `--call "<name>"`, a field of the org for a new one `--use <field>`, who gets the new fields `--give-to "<name>"` or `--give-to nobody`. The question then says it.
- **Ask what it prints**: the `ask`, word for word, last in the reply, and end the turn there. Its words are the only ones that ask: add no question, no name or value of a field, no list of your own, and never say a build or a check has started. A `for_the_chat` warning that changes what they get goes above it in one line.
- **They change the design while a question stands:** the draw prints one reply, what changed and then the build's question as it is now. Send that.
- **An answer that changes the ask** (another person, another component, "new") is the dry run again with that option, and its new question.
- **A build another chat started:** nothing in its file is believed. Run the dry run with `--resume build-requests.json --out build-requests-2.json` and a new `org-rows`: it reads the form, makes the requests again and asks its own question. The other scripts' files are made again by their own script.

## On the yes

```bash
python3 scripts/chatbuild.py yes build-requests.json --question <the question's id> --words "<their message>"
```

- **Give their whole message, as they typed it**, however long, never cut, joined, translated, restated or completed (quoted for the shell). Never make, shorten or finish one: no script can see who typed it.
- **The id is the one printed with the question**, made of everything a yes to it writes, in which org and as whom. Another design is another question with another id: a yes with the older one writes nothing, and the question that stands now is printed.
- **What is a yes:** a plain one ("yes", "go ahead"), alone or with the question's own words back ("yes, build it in the test org"). The script decides. Any other answer sends nothing: it is a new ask, or the same question again.
- **Never tell the person the work has started before `chatbuild.py yes` has taken their answer.**
- **On any other answer, say what it prints, and end the turn**: the very same question, with one line above it that says why. It has a new id, and only the person's next message is its answer. Never hand in the same message again in other words. A change they do want goes in the design, and the new question is asked.
- **A no ends it:** say the line it prints, and do not ask again. A no to a change drops it: the design is what it was before. What they ask for beside the no is an ask of its own. When they ask for it later, `chatbuild.py resume` reads what is there and asks anew.

## Send and record

**Send one request at a time, exactly as printed.** Requests `next` prints together, and reads printed with `also_send`, go in one message. The file is sealed into its question: never edit it.

```bash
python3 scripts/chatbuild.py next build-requests.json
python3 scripts/chatbuild.py next build-requests.json --org <file>   # which org it is: the answer to the read `next` gave
python3 scripts/chatbuild.py sent build-requests.json --step page:2 --rows <file>   # its whole answer
python3 scripts/chatbuild.py sent build-requests.json --answers <folder>   # reads given together: <step>.json each
python3 scripts/chatbuild.py sent build-requests.json --step page:2 --id <Id>       # only when no more than the Id is shown
```

- **Which org this is comes first:** each file's first change waits for the org's answer to the read `next` gives. Another org stops everything.
- **Records are saved together:** the form itself, then every page, then every section, a level's records in one call to `composite/sobjects` of kind `together`. Send it in one call, and give `sent` its whole answer under the step printed. Each record is judged by its own result, never by the call's status.
- **`sent` judges the answer:** made, refused, or not known. Never write an answer nobody read.
- **Say the request's `say` line and nothing else: no Id.**
- **New fields are read back** as `sent` and `check` print it ([chat-fields.md](chat-fields.md), Chat creates them).

## A stop, and an answer that may have worked

**A refused or failed request is a stop.** `chatbuild.py refused build-requests.json --step <step> --error "<the exact message>"` (or `--rows <the whole answer>`; "Not sent: no skill" when that kept it back) prints what to tell them: what is in the org and what is missing. Say it, and end the turn. Delete nothing, send nothing else, try no other call. Going on is a new question with its own id.

- **Your org changed since its library was synced** (a name taken, a field or a component gone): the line it prints says so, with the offer of a resync. Say that alone, and never look in the org yourself.
- **An answer that may have worked** (a 500, "may already have been applied", no answer) is `chatbuild.py unclear build-requests.json --step <step> --error "<what came back>"`, with `--id` when one came back. `next` then gives only the reads that say whether it went through. There as sent: the build goes on under the same yes. Not there: the request goes once more under it. A second time is a stop.
- **A yes left unfinished** for hours in this chat: `chatbuild.py resume` reads what is there and goes on under the same yes when all of it is as sent. Otherwise it asks again, and names what is left by kind.

## The done reply

1. **The library gets what was made.** After the last change of a new form, `publish` lists the calls that put the new fields, the permission set and the form into the org's library artifact. Make them as printed, then `chatbuild.py words build-requests.json --published all`.
2. **The form's Ids go back in the canvas**, every time, so the next build updates the same form: `canvas_state.py write plan.json` from form-design's scripts folder (`python3 ../../shared/lib/siblings.py form-design`) and the one publish call it prints. The file goes to the person only when they ask.
3. **The words are the script's**, at any moment, after a stop too:

   ```bash
   python3 scripts/chatbuild.py words build-requests.json
   ```

   **Nothing is called built until it says so:** never say built, done, matches or "I checked it myself" in its place, and never read the org another way to say it. When it gives no reply, open with "Not compared with the design: I can't say that anything in <org> matches it." A change that puts a difference right is the dry run again, with its own question.
4. **The reply is printed whole, and sent whole,** after its check says READY: what the builder may not see and the one way to open it, what was made and how to open it, what to do before it is shared, trying it in Preview Form too, which chat cannot. Nothing of yours goes before it, in it or after it. The files under `attach` go with it.
5. **They say "details", or ask about a field, a value or a setting:** `python3 scripts/chatbuild.py details build-requests.json` prints the full list, before the yes too. Say the part they ask about.

**The files of the other scripts** (fields, access, who gets it, a value): the last `sent` prints their reads (`chatbuild.py reads <file>` again); save each under its step and run `chatbuild.py check <file> --rows <what came back>`. Until it passes, nothing of theirs is called done and no later step writes.

## What chat never does

- **Never a delete, a test submission, an email, or a switch that sends one:** the plan's Send, Recipients and Attach PDF settings are left out, and the reply says so.
- **Never anonymous Apex, or a whole form in one call.**
- **Never a new reusable component:** its questions go on the section, and the full list offers it.

A header of the form's own is sent before the form; refused, or no answer: give `sent` the answer (or `refused`). The build goes on only with what does not depend on the refused step: nothing depends on this one, and the done reply says it was not set.

## What chat does not build

The question and the reply name what of this the plan needs, most important first, and the full list has the rest with who does it.

| Step | Who |
|---|---|
| A choice to add to a field the org has | Chat, one value at a time, each after its own yes: `newfields.py plan.json --chat value --field <Object__c.Field__c> --value <value> --rows <file> --out value.json`, then chatbuild.py as above. Where it says not from chat yet, the person adds it in Setup |
| A choice for a global value set | The person in Setup, or Claude Code |
| A flow the form needs (conversion, prefill, a Flow Section) | Never from chat: say it with the design, and ask no yes for it. A file with its command (`chatflow.py save`) |
| Email templates (build-email-templates) | Their own skill, where that route is on |
| Form Labels, the PDF running user, custom LWCs, components as metadata, the rendered check, the round trip | Claude Code |
| The org-wide styles and Default Logo | The person, in Form Builder's Global Styles tab: in chat the brand stays on the template |
