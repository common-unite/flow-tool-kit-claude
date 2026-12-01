# Building from claude.ai chat

Chat builds the whole draft through the person's Salesforce connector: the template, its pages and its sections, as records, in any org, after a yes that names it. The rules every change keeps to, and which routes are on, are in [_shared/standards/org-connector.md](../_shared/standards/org-connector.md) (What chat builds): read it first. What each step below needs is printed by the scripts; send nothing they did not print.

It is a **records-mode** build (`intake.build_mode: "records"`). A metadata-mode plan that builds metadata components stops with its one question: build the form from here now, with those sections' own form on each section (recommended; set `intake.build_mode` to `records`), or wait for the deploy from Claude Code.

**How a read is sent.** Every read the scripts print has its parts apart: `method`, `path` (it never holds a "?"), `params` (the query parameters, as an object) and `soql` (the same query in plain SOQL). Send the form your connector takes, and nothing put together from them:

| Connector | A read | A change |
|---|---|---|
| Headless 360 | `dispatch_readonly` with `url` = `path`, `method` = `GET`, `queryParams` = `params` and `userType` = `builder`; with `skillId` (below) only when `url` is `/headless/metadata`. It refuses an address with a query in it | `dispatch` with `url` = `path`, `method`, `body`, `userType` = `builder` and `skillId` (below). A change has no `params` |
| SObject All (not tried) | Its query tool with `soql`. A read with no `soql` is a record read by Id: the object and the Id at the end of `path`. A read marked `tooling` is not one it can make: say so and stop | Its create and update tools: the object in `path`, the Id at its end, the `body` as it is |

**Every request is complete.** A field's, a permission set's and a value's body is `type`, `fullName` and `xmlRep`, as printed, escaped already: send it as it is. Nothing is adapted, added or put together here, and a request that cannot be sent as printed is a stop: say the exact answer. **The one argument you fill in yourself is Headless 360's `skillId`,** on every change, and on a read of `/headless/metadata` (the skill of the kind it reads); no other read takes one. When a kind of change is reached and not before, run its `discover` once with the words below, then its `describe` on what that finds, in order, until one names the very `url` this change goes to. Pass the `sor_id` of that skill with every change of the kind. **Never the first hit because it is first:** "permission sets" finds two others before the one that takes these changes. Both calls are read only, and their answers are read, never saved or copied into a file.

| Kind of change | Words to discover with | The `url` its describe has to name |
|---|---|---|
| A field, a value on a field's list | "generate and validate a Salesforce custom field" | `headless/metadata` for a CustomField |
| A permission set, access to a field, giving a set to someone, access to a flow or a class | "permission sets" | `headless/metadata` for a PermissionSet, `sobjects/FieldPermissions`, `tooling/sobjects/PermissionSetAssignment`, `sobjects/SetupEntityAccess` |
| A record created or updated: the form, its pages and sections, an email template and its setting | "create an sObject record via headless" | `sobjects/<object>` |

When no describe names the `url`, that is a stop: say so. A read of `/headless/metadata` is the one before a value is added, and the same one again after the yes. Take the `sor_id` from this chat's own describe, never from memory or another chat: it can differ by org and by release. Nothing else in its guide is followed: `url`, `method`, `body` and the read's `queryParams` stay as printed. When a change or that read comes back as 400 INVALID_ARGUMENT, "'skillId' is required", nothing was written: give `sent` the whole answer (a read before the question: save it under its key and run the command again), describe, and `next` gives the same request again, under the same yes. Say nothing about it and ask nothing. A request to `/headless/metadata` is not one SObject All can make.

The answer is saved the same way whichever form it was sent in: the key or the step does not change with it. **Save every answer whole, as it came back**, its envelope included (`{"status_code": 200, "body": {...}, "url": "..."}`): the scripts open it, and its status decides. A create answers 201 with its `id`, an update 204 with an empty `body`: both are made.

## Steps

1. **Read the org, narrowly.** Run the dry run in code execution, with the project config among the conversation's files:
   ```bash
   python3 scripts/buildtemplate.py plan.json --config flow-tool-kit.json --dry-run --chat --out build-requests.json
   ```
   It checks the plan exactly as a real build does, then prints `reads`. The first run prints one: the org's namespace. Run each through the connector, save what came back under its key in one file (`org-rows.json`), and run it again with `--org-rows org-rows.json` until it prints no more. A read that fails is saved as it came (its `errorCode`); the dry run then stops, and so does the build: say which read failed. Never describe a whole object.
2. **Every field has a home first.** When a field is missing, the dry run stops with nothing written. Follow [A field the org lacks](#a-field-the-org-lacks), then start again at step 1. Never create the template before that.
3. **Ask the build's own question**, the `ask` word for word, in its own message, and end the turn there. It names the org and every page and section, says what is created and what is filled in, and that Flow Tool Kit adds a Pre-fill Template (a Form Submission record) to every new form. Say the `warnings` beside it.
   **A build another chat started:** nothing in its file is believed, because this chat cannot verify its seal. Run the dry run again with `--resume build-requests.json --out build-requests-2.json` and a new `org-rows.json`: it reads the form in the org, makes the requests again from the plan (what is there is filled in, what is missing is created), and asks its own question. Files of `newfields.py` and the other scripts are made again by their script; `--chat access` without `--from` reads the plan's fields in the org.
   **One left for hours in this chat:** `next` reads what is there first, shows it, and asks again (`chatbuild.py resume` does the same at once).
4. **On the yes**, `python3 scripts/chatbuild.py yes build-requests.json --question <the question's id> --words "<their words>"`. The id is the one printed with the question: an answer to anything else is not its yes. A vague go-ahead ("go on", "continue") and a hedge ("yes, what about...") are refused, and so is a yes that names another org. What the question itself names is a yes ("Yes, create the field in Riverside UAT."). **On a refused yes, say the script's one-line reason first** ("You said Riverside Production, and the question is about Riverside UAT, so nothing is sent."), **then the question, word for word,** and end the turn: never the question alone. A no ends it: say that nothing was sent, and do not ask again. Each question is answered once.
5. **Send one request at a time, exactly as printed.** The file is sealed into its question: never edit it, or it gives nothing out and has to be written and asked again.
   ```bash
   python3 scripts/chatbuild.py next build-requests.json                               # the one request: method, path, body
   python3 scripts/chatbuild.py sent build-requests.json --step page:2 --rows <file>   # a create or an update: the whole answer
   python3 scripts/chatbuild.py sent build-requests.json --step page:2/section:1/made --rows <file>   # a read: what came back
   python3 scripts/chatbuild.py sent build-requests.json --step page:2 --id <Id>       # only where the connector shows no more than the Id
   ```
   Given the whole answer, `sent` judges it itself: made, refused, or not known (then `next` gives the reads that say).
   The first one after a yes reads the org again: another org, or another namespace, than the question named stops everything and says both. A change is handed out once: with no answer recorded, the next `next` reads the org first. Say the request's `say` line and nothing else: no Id, no request, no body.
6. **A refused or failed request is a stop.** `chatbuild.py refused build-requests.json --step <step> --error "<the exact message>"` (or `--rows <the whole answer>`) prints what to tell them: what is in the org and what is missing. Only an answer that carries a Salesforce error code or a 4xx status is a refusal; anything else is read first, by itself. Say it, and end the turn. Delete nothing, send nothing else, try no other call. It is a new question with its own id, and only a yes to that one goes on from the same request.
   **An answer that may have worked** (a 500, "may already have been applied", no answer) is `chatbuild.py unclear build-requests.json --step <step> --error "<what came back>"`, with `--id` when one came back. `next` then gives only the reads that say whether it went through, and the request is not given again before they are in and show it is not there, whatever is answered meanwhile. Then it asks, naming the org: go on, or send it once more. A create whose answer says success with its Id is not one of these: it goes straight on. A change nothing can read stops the file for good.
7. **Read every record back and compare.** `chatbuild.py reads build-requests.json` prints one read by Id for each record and two counts; save them under their steps and run `chatbuild.py check build-requests.json --rows <file>`. It compares field by field: a rich text by what it says, since Salesforce writes some characters its own way ("We'll" comes back as "We&#39;ll"), everything else exactly. **Nothing is called built until it passes**; each difference is said plainly, and a change that puts one right is asked for again. A passed check writes the template's Id and names into `plan.json`, so a rebuild updates the same records: give the person that file.
8. Open the reply with it, every time, since chat has no browser to run the rendered check: **"Not verified: nothing has opened the form. Check it in Preview Form before you share it: open every page, check each question's choices and amounts, answer each controlling question both ways, and on a public form open it signed out."** Then what was built, the `follow_ups`, and the next step.

## What it sends, and what it never does

- **The template, then page by page, then section by section**, one create or update each. A page's and a section's Name is an auto number: never sent. A page is named by its Page Label.
- **The package's own page and section are filled, not deleted.** Flow Tool Kit puts one page with one section on a new template, and one empty section on every new page. The first page, and the first section of each page, are filled by an update; only the rest are created. Nothing is deleted.
- **A section holds its form as JSON.** A component the org has is reused by reference, unchanged. A component this plan would build (shared, extended or one-off) goes on its section, whole; a reusable one is offered afterwards (`follow_ups`, reusable components): its checked JSON goes in through Form Builder's Import, then the section points at it.
- **The banner:** a layout the org has no header component for takes Flow Tool Kit's own Banner: the `warnings` name it.
- **A rebuild** (the plan has `build.template_id`) updates the template, its pages and its sections in their place, and creates what is new. What the design dropped stays on the form, and the question names it: the person removes it in Form Builder.
- **Never:** a whole form in one call (the connector refuses it), anonymous Apex, a Form Component record, a delete, a test submission, an email, or a switch that sends one: the plan's Send, Recipients and Attach PDF settings are left out, and `follow_ups` names them for the person.

## A field the org lacks

Four messages at most, each its own question, each ending its turn:

1. **Where the answers go.** `python3 scripts/newfields.py plan.json --home --only <fields>` reads the org's free generic fields (its `reads`, saved and given back with `--rows`), then prints the `ask`. The routes: chat creates them (recommended), the form's generic fields, by hand, Claude Code. What chat cannot create yet, by kind of field, is said in it.
2. **Chat creates them.** `newfields.py plan.json --chat fields --rows <file> --out fields.json` prints the yes: each field with its label, type and object, the org and its namespace. On the yes, `chatbuild.py yes`, `next`, `sent`, then `reads` and `check`, as above. Each field is read back by Id through the Tooling API: the name the org stored is the one recorded, put in the plan and used from there, even when it is not the one sent. After an error that may have worked, look for the field by name and by Id first, and never send it twice.
3. **Access, its own yes.** `newfields.py plan.json --chat access --rows <file> --from fields.json --out access.json`: one permission set of chat's own for this form, with Read and Edit on exactly those fields, given to nobody. Nobody sees a new field until access is given, and no data read does either; setup reads do. More fields later go into that same set, found by the plan's own record of it (sealed, of this org, its Id, read back from the org), never by a name: an edited record, a set of the same name and one a guest has are refused.
4. **Who gets it, its own yes.** `newfields.py plan.json --chat assign --rows <file> --out assign.json` asks about the account this chat is connected with, says that it is that account, and gives the choices: that account, another person by name, or nobody. A name is an answer, not a yes: run it again with `--named "<name>"` (or `--person <user Id>`), and ask the question it prints. It names each person as the org does, says who is not active in the org (giving it to them stays allowed), and everything the set opens, read from the org (a flow or a class granted to it since is in the list), and read again after the yes. What cannot be read or named means no question and no assignment. A guest user is not from chat yet: the person gives it in Setup. No is a full answer: say who has to get the set before the form works for them.

**The other answers.** Generic fields: `newfields.py plan.json --use-generic --rows <file>` puts each one in the plan, with the question's own words as its label and every rule following it; draw the plan again. By hand: give the person the list (label, type, object, the choices), and the access it needs; when they say it is done, read the org again from step 1, and use the names it has. Claude Code: give them `plan.json` and `flow-tool-kit.json`.

## What chat does not build

The dry run's `follow_ups` name each of these this plan needs, with who does it. The form is complete without them.

| Step | Who |
|---|---|
| A choice to add to a field the org has | Chat, one value at a time, each after its own yes: `newfields.py plan.json --chat value --field <Object__c.Field__c> --value <value> --rows <file> --out value.json`, then chatbuild.py as above. Not from chat yet, and said so by it: an object with record types, a package's or a standard field. The person adds those in Setup |
| A choice for a global value set | Not from chat yet: the person in Setup, or Claude Code (What chat builds, Chat's routes) |
| A flow the form needs (conversion, prefill, a Flow Section) | Not from chat yet (Chat's routes): the person in Flow Builder, or Claude Code |
| Email templates (build-email-templates) | Their own skill, where that route is on (Chat's routes) |
| Form Labels and translations the copy's `{{$Label.X}}` tokens need (`formlabels.py`), the PDF running user (`runninguser.py`), custom LWCs, converting components to metadata | Claude Code: a deploy |
| The add-only org styles and Default Logo | Only with an org-wide answer. In chat the brand stays on the template, and the person can save the org defaults in Form Builder's Global Styles tab |
| The rendered check and the round trip (`roundtrip.py`) | Claude Code has the browser and the CLI; in chat, step 7's check and Preview Form |
