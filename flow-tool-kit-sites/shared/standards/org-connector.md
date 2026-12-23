# Which Salesforce connector

In claude.ai chat a partner often has several Salesforce connectors on at once, one per org ("Release Preview (Studio)", "Riverside UAT", "Riverside Production"). Never pick one silently.

## Before the first org read or write in a chat

1. **List the Salesforce connectors available**, found by their tools (No Salesforce connector on in this chat, below), each by its name as the chat shows it.
2. **One connector:** name it in one plan line ("Reading your org through Riverside UAT.") and go on.
3. **More than one:** ask one multiple-choice question ([asking.md](asking.md)), each connector an option by its name, the recommended one first:

```
1. Which org should I use?
   A. Riverside UAT (recommended)
   B. Release Preview (Studio)
   C. Riverside Production
   Other: ...
   Additional information (optional): ...
```

   Recommend the connector the project config already names for this work; otherwise the org the request points to.
4. **Record it.** Save the connector's name with the org Id in `flow-tool-kit.json` (`orgs.<org Id>.connector`; ftk-start's `ftk_config.py set-org <org-id> --connector "<name>"`), so every later step and skill reuses it without asking.
5. **Confirm again** when memory, an earlier chat or the config points at a different org or connector than the one in use, or when the recorded connector is not in this chat.

## Any org, after a yes that names it

**No skill blocks on the org's type.** A sandbox, a scratch org, a Developer Edition and production are read, built in and changed the same way. Every change waits for a yes that names the org, as its own question ([asking.md](asking.md), Changes in the org):

- **The question names the org** the way the person knows it, with the connector when the two differ, and says "production" when it is: "Build this form in Riverside Foundation (production), through the Riverside Production connector?"
- **A yes is for that org only.** Another connector, or the same one now pointing at another org, is asked again.
- **Never send the person to another org first**, and never turn "this is production" into a reason not to ask.

## Every skill that calls a connector

Use the connector recorded for this org, and name it in the step's first line. A skill run on its own, with nothing recorded, asks the question above first.

## No Salesforce connector on in this chat

**Look before saying it. A Salesforce connector is told by its tools, never by its name:** the person names it ("Riverside UAT", "Forms_dev"), and nothing in the name has to say Salesforce. Go through every connector in this chat's own tool list:

- one whose tools are `discover`, `describe`, `dispatch` and `dispatch_readonly` (Salesforce's Headless 360 server), or whose tools read a Salesforce org another way (SOQL, sObjects, records), is one;
- tools that are listed and not loaded yet count: load them, they are on;
- this is the chat's own list, never a search of claude.ai's connector directory.

Only when that list holds none, none is on. Say it first, in your own words, before any question and before anything claude.ai shows beside the reply. For example:

> No Salesforce connector is on in this chat, so I can't see your org. I can still read your form (attach it or paste it), design it and review it with you, with every Salesforce name marked to verify. To let me read the org, add Salesforce's Headless 360 server as a custom connector and turn it on in this chat (Getting started, "In claude.ai chat"). Once it is on, I can build the form from here too, after you say yes. I'll go on without an org unless you tell me otherwise.

- **Go on with the request in the same reply.** An org named in the request does not need a connector: record the name for the build and design with the targets marked `verify`.
- **Never look for, suggest or turn on a connector for them.** claude.ai's own suggestion card then takes the place of the answer. The card titled **Salesforce** or **Salesforce - Beta** is a claude.ai directory listing, open only to organizations Salesforce approved. It is not the person's connector: never say it "is set up on your account" or "is turned off for this chat", and never tell them to turn it on.
- **Never offer a sign-in instead.** No auth URL, password, token, session id or key is asked for, offered or accepted in the conversation, and the code sandbox never signs in to an org ([asking.md](asking.md), Never a credential in the conversation). "How will you reach my org?" has two answers: this connector, or Claude Code.
- **What counts as the person's connector:** one whose tools are in this chat's list, loaded or not, or one named in `flow-tool-kit.json`. A recorded connector that is not on is named by that name ("Riverside UAT is not on in this chat").
- Someone asking "can you see my org from here?" gets this answer, then what chat can build once it is on (below): never only a card, and never a made-up org detail.

## What chat builds

The one rule for claude.ai chat, used by every skill that plans, offers, builds or hands off there. **Chat comes first:** a partner does all of it in chat, without opening Claude Code, and no page sends them to Claude Code for something chat can do. Say the case that fits and nothing wider, the same in every reply of the conversation:

| In chat | Say |
|---|---|
| Every field the form needs is in the org, and a connector is on | "I can build this form from here, in <org>. I'll show you every record first, and I build it once you say yes." |
| A field is missing | The form is not created until every field has a home: ask the one question about it ([A field the org lacks](#a-field-the-org-lacks)) |
| A route marked `not yet` below | "Not from chat yet: <what>." Then how it gets done: by the person, in Setup or Form Builder, or in Claude Code |
| Not checked yet (no org read, targets marked `verify`) | "Whether it needs new fields is not checked yet. Once I can read your org I can build it from here." |
| No connector on | "The design is done. Once your Salesforce connector is on in this chat, I can build it from here; Claude Code with `plan.json` and `flow-tool-kit.json` can too." |

**A Claude Code session that builds through a connector** follows the same routes, in its own words: never "in Claude Code" or "from Claude Code", because the person is in it ([asking.md](asking.md), Which surface this is). A route marked `not yet` is "Not through the connector yet: <what>.", then Setup, and the Salesforce CLI only when it is signed in to this org. `newfields.py` words both with `--surface code`.

### Chat's routes

Each row is one route, and its **From chat** cell is the switch: `yes`, or `not yet` until a test of it has passed. It turns on or off in that one word; the pages and scripts read it here. **A route is on only when a script carries it:** the question with its id, the yes, the requests and the read back, all from that script. A route with no script is `not yet`, whatever has been tested, because words alone hold nothing.

| Route | From chat | What it is, and what its yes names |
|---|---|---|
| Form Template, pages and sections | yes | Records, created and updated one at a time, each section's form as JSON. The yes names every one (build-template) |
| New field: Text | yes | `POST /headless/metadata/CustomField` with `type` and `fullName` as query parameters and `type`, `fullName` and `xmlRep` in the body, whole, with the field skill's `skillId`, as the script prints it: nothing is adapted. The yes lists each field's label, type and object, and covers them all: their creates go together. Each kind below is sent the same way, and is tested on its own |
| New field: Picklist | yes | The same, with the field's own values in the list |
| New field: Multi-select picklist | yes | The same |
| New field: Long text | yes | The same |
| New field: Rich text | yes | The same |
| New field: Number | yes | The same |
| New field: Currency | yes | The same |
| New field: Date | yes | The same |
| New field: Date and time | yes | The same |
| New field: Time | yes | The same. A formula, lookup, roll-up, geolocation, encrypted or auto number field is not from chat either |
| New field: Percent | yes | The same |
| New field: Checkbox | yes | The same, always with a default (off): one sent without it is refused |
| New field: Email | yes | The same |
| New field: Phone | yes | The same |
| New field: URL | yes | The same |
| A permission set of chat's own, with access to its fields | yes | One set per form, Read and Edit on exactly the new fields, given to nobody: the whole build's yes or its own yes shows its API name and its label. No set in the org has either, a package's included: read before the question and again after the yes. A field the org had before is never opened: refused if marked new, else named as left out |
| Giving someone a permission set | yes | `POST /tooling/sobjects/PermissionSetAssignment`. The yes names each person, as the org names them, the set and everything it opens, read from the org before the question and again after the yes (fields, objects, flows, classes, pages, tabs, custom and system permissions), never from the plan: what cannot be read or named means no question and no assignment. Only a set chat made, by the plan's own record, or one the row below lets through. Whether a user is active is read by the standard query, not the Tooling one |
| Giving someone a permission set chat did not make, that opens only this form's own fields | yes | The same assignment, of a set that was in the org already and has the form's name or label, as it is: nothing in it is changed. Read whole from the org before the question and all of it again after the yes: its definition (asked for by the prefix and name of the set's own row), held against the org's own lists. It opens Read and Edit on custom fields of the org's own that this form asks, every field the plan marks as new among them, and nothing else: no record access, system permission, flow, class, tab, app or record type, no license, no group, and no guest user has it. One set only: two that answer to the name are both left alone, and a package's always is. The yes says chat did not make it in this conversation, names the set, every field it opens, who has it and who gets it. Anything else is said with its reason and what to do in Setup |
| Giving a guest user anything | not yet | A set, or access in a set a guest has: who has it is read first. When it is on, its yes says who in plain words: "anyone who is not signed in" |
| Access to a flow | yes | `POST /sobjects/SetupEntityAccess`, on a draft flow too. The yes names the flow, every permission set it goes into, and who has each set: a query on PermissionSetAssignment, right before the question, because a grant opens it to everyone who has the set. A guest among them is the route above |
| Access to an Apex class | yes | The same, for a class: `POST /sobjects/SetupEntityAccess` with the class's Id. The yes names the class, every permission set it goes into, and who has each set |
| A flow, saved as a draft | yes | `POST /flowbuilder/flow/actions/save` (`chatflow.py save`): `saveType` `saveAsNewDefinition` (new) or `saveAsNewVersion` (its own), never another; `metadata.runInMode` UserMode, whatever the connector's guide suggests: never system mode, and never DefaultMode. **Our own question comes first:** it names the org and the flow, says what the flow does and that it is saved as a draft in user mode, is alone in its message, and is answered before the save is prepared. The connector then shows a plan and asks for an "approve": that is the mechanical step after that yes, given only when its plan is that flow in that org and nothing more. Anything else in it is a stop and a new question. Saving never turns the flow on. Read back whole |
| Turning a flow on | yes | Its own yes, never part of the save's: `chatflow.py on` (`activeVersionNumber`), read back; user mode only |
| A value on a field's own list, on an object with no record types | yes | `PUT /headless/metadata` of the field's whole definition, read again after the yes, with the one value at the end, read back and compared whole (`newfields.py --chat value`). The yes names the field, its values and the new one. Only a field of the org's own |
| A value on a field's own list, on an object with record types | not yet | The same, and which record types offer it |
| A value in a global value set | not yet | It changes every field that uses the set, and chat cannot list every one, so nothing is offered: name the value, and say it is added in Claude Code, or in Setup by someone who sees every field |
| A permission set chat did not make | not yet | Only one they asked for by name: the whole set read, the whole set sent back, and compared. Never one of the package's |
| Requiring permission to run a flow | not yet | It closes the flow to everyone without a grant. The person does it in Setup, or Claude Code |
| A guest sharing rule | not yet | It opens records to anyone who is not signed in. The person does it in Setup, or Claude Code deploys it |
| A set inside a group | not yet | Who has it cannot be read whole: neither changed nor given from chat |
| A new reusable form component | not yet | A record one: its questions go on the section; afterwards the person imports it in Form Builder. A metadata one on Flow Tool Kit 5.10 or later is the row below |
| A metadata form component, on Flow Tool Kit 5.10 or later | yes | Builder Request's deployMetadataForm, the checked component JSON as it is, alone in its call (build-form-component `chatform.py form`). Only when the action is in the org and the installed Flow Tool Kit is 5.10 or later, and the object has a Form Object, read before the question and again after the yes. The yes names the org, the form's label, its sections and fields, its object, and new or update: a new form is stored under names the org gives it and every piece, kept in `<Name>.deployed.json`, so the next deploy of the same JSON is an update of that form, which every template using it shows. Read back by the deployment's Id (Tooling, Succeeded, read once a turn and never waited on in place) and the form by the org's name. A refusal is a stop. Nothing is deleted |
| Setting an object up for metadata forms, on Flow Tool Kit 5.10 or later | yes | Builder Request's ensureFormObject (`chatform.py object`), its own yes before the form's, only when the Form Object read finds none for the object: the yes names the org and the object. Read back by the deployment's Id until it has Succeeded; the form's question comes after |
| A page section of a form that has no plan | not yet | A Repeater's or Table's settings, a Flow Section or custom component named on a section, a consolidation's repoint: no script carries the update. A planned form's sections are written by its own build (the first row). Otherwise Claude Code runs the update, or the person sets it in Form Builder |
| Turning a form's emails on | not yet | No Send, Recipients or Attach PDF switch is written from chat, by any route, a plan or a file edited by hand included. The person turns them on, on the Form Template, once the sender is checked; a rebuild leaves them as they are |
| A test email | not yet | Never offered: the sender cannot be read from chat, and an email cannot be taken back |
| Email templates | yes | `POST /sobjects/EmailTemplate` with UiType SFX, TemplateType custom, TemplateStyle none, RelatedEntityType `FlowToolKit__Form_Submission__c` (the package finds a confirmation template only there, and its describe does not list it), FolderId the org's Id, IsActive true; then the Form Template's `Email_Template_Name_*` settings, as their own yes, **and nothing else on it: never a Send, Recipients or Attach PDF switch**, which would start emails going out. Never the classic kind, which prints merge fields as braces. The developer name is checked first, and a second one by the same name is never made. Two limits, said in the reply: that the merge fields fill in has not been shown, and there is no test email from chat, because the sender (the Default Workflow User, Deliverability) cannot be read: say what was not checked, and never offer a test email |

### What every change in chat keeps to

- **One change, one question, one message.** The fields, the access to them, giving it to someone, the form, a flow, a grant and an email are separate questions. None is bundled into another's yes, and a request that names the goal is not a yes.
- **Read whether the org has a namespace before any write:** `SELECT Id, Name, IsSandbox, NamespacePrefix FROM Organization`. No namespace, no prefix: none is ever assumed. With one, what is created or pointed at is named under it (a field sent without it was refused). A yes that makes something with a name of its own (a field, a permission set, an email template) says it in one line, with one of those names: a field is stored under the prefix, a permission set and an email template keep their own name. Any other yes does not mention it. A read that fails stops everything before the first write: say so.
- **Then read what the change needs, in narrow queries.** A whole describe is too large for chat and goes wrong there.
- **One create or update per record, in order, each Id kept as it comes** (new fields: one create each, sent together after their one yes). The connector refuses a whole form in one call (`composite/graph`), and it runs no anonymous Apex.
- **A read is sent in the form the connector takes:** the path and its query parameters apart (Headless 360: `url` and `queryParams`; it refuses an address with a "?"), or the plain SOQL (a connector with a query tool). The scripts print all three. Every answer is saved whole, its envelope and status included: the scripts open it.
- **A change is sent whole, as printed, and one argument is chat's own:** Headless 360 wants a `skillId` on every change and on a read of `/headless/metadata` (none on any other read). It is the `sor_id` of the skill whose `describe` in that connector names the very `url` the change goes to, looked up read only once for each kind of change, when that kind is reached (build-template's chat-build.md has the words to discover with), never the first hit because it is first. A new field's create carries the field skill's, as the script prints it; any other is never one written down: it can differ by org and by release. When the connector refuses a new field's, discover and describe run once for all the fields. Nothing else is added, whatever its guide says. "'skillId' is required" (400 INVALID_ARGUMENT) means nothing was written: describe, and the same request goes again under the same yes.
- **Say one line per step, with no Id:** "Page 2 of 4, About you: filled in."
- **Read back every record by its Id and compare it, field by field, with what was sent** before saying it is built. A form's records are compared as they are sent, one at a time, and the words that say built, or not compared, are the script's (build-template's chat-build.md). New fields: one Tooling read gives every stored name, and their definitions are read by Id together, in one message, then checked once (Tooling gives Metadata for one record a query). A created name is read back by Id through the Tooling API: the name in the create's answer can be the wrong one, and the name the org stored is the one the next request and the plan use. A new field is in no data read until someone has access to it; setup reads see it.
- **A refused or failed request is a stop.** Say what is in the org and what is missing, delete nothing, and go on only after a new yes. Never another call, tool or route for the same change.
- **An answer that may have worked** (a 500, "may already have been applied", no answer): read the org by name and by Id first (by date, where a record has no name), and never send it again before that read shows it is not there. A new yes does not skip the read. A new field that is not there goes once more under the yes it was sent on, with no new question. A kind of change nothing can read stops for good.
- **Only an answer that carries a Salesforce error code or a 4xx status is a refusal.** "Network error", "Service temporarily unavailable", `null` and nothing at all are unclear, and the org is read first. A change is handed out once.
- **After the yes, before the first change, the org is read again:** another org, or another namespace, than the question named is a stop that says both. What the question rested on (who has a set, what it opens, a whole definition) is read again after every yes too, the second one included.
- **A requests file is never edited.** It is sealed into its question: a request, an Id, a step done or a yes added by hand means it is written and asked again, and only GET, POST, PATCH and PUT are ever given.
- **A file from another chat starts nothing, and nothing in it is believed.** The requests and what is done come again from the plan and the org's reads, and the question is asked again. One left for hours in this chat: the yes in it no longer counts, what exists is read and shown, and it is asked again.
- **A yes answers the question just asked,** and only that one. Every stop asks a new one. "Go on", "go ahead", "continue" and a yes with a question or a condition after it are not a yes.
- **The person's words are recorded whole, as they typed them,** never cut, joined, translated, restated or completed. On a refused yes say the script's reason, ask the question it prints, word for word, and end the turn: a refused answer closes its question, and only the person's next message answers the new one. The scripts hold what they can (a new id, the refused words in the question, a moment in which no second answer and no piece of the refused one counts); none can see who typed the words it is handed.
- **A permission set is changed only when chat made it in this org,** by the plan's own record and the org's own answer for that Id; fields are added to it only when the org says it opens what chat's own set opens. A set a plan only names is never touched, and one of the same name or label is never written over. A set that was there already can be given, as it is, only when the org says it opens this form's own fields and nothing else (Chat's routes).
- **A whole definition sent back** (a permission set, a value set): read the whole of it right before, send the whole of it, read it again and compare (`chatbuild.py compare`). The connector's guides contradict each other on whether an update replaces or merges. Anything else that differs is a stop.
- **Nothing is deleted, ever**, not even to tidy up. Nothing is granted to a profile, no set owned by one is changed, and nothing runs in system mode.
- **A permission card from claude.ai** is the person's to answer. Never look for a way around one. How the connector is set up and what it may do is in Getting started ("In claude.ai chat"), never a lesson in the reply.

### A field the org lacks

**No form is created while a field it needs is missing.** Every answer gets a home first, and the person chooses it, in one question of its own (build-template's `newfields.py --home` words it from the org). A new field for every question fills an org's 500-field limit within a few forms, so the homes come in this order:

1. **A packaged Flow Tool Kit field for the same thing** (Preferred Days, Preferred Times, the Contact 2 block, Agree/Consent): form-design puts the question there before the build, so it never reaches this question.
2. **The form's generic fields** on Form Submission (Text Question, also for an email or phone question; Long Text Question, Number, Yes/No, Date, Boolean and URL Question, and the picklist kinds), read from the org: one that fits, not used on this form yet, with the question's own words as its label. Whenever one fits, this is the recommendation, and only the questions nothing fits are listed as new.
3. **Chat creates the fields** nothing fits, after a yes that lists each with its label, type and object and names the org: one yes for the whole build, the access to them and who gets it included. Recommended only when nothing fits.
4. **The person adds them by hand**, and says so; chat reads the org again and links them.
5. **Claude Code creates them**, in chat. In a Claude Code session that builds through a connector, the person is in Claude Code already: this home is "I create them with the Salesforce CLI", offered only when the CLI is signed in to this org, and left out when it is not (`newfields.py --home --surface code`).

### Claude Code, or the person, for the rest

What no connector call does: metadata components below version 5.10 (on 5.10 or later one is deployed through Chat's routes, after its yes), conversions to metadata, Form Labels, custom LWCs, Apex, site pages, deploys from a project, the headless render check. Chat writes the files or the steps and hands them over. A new reusable record component is not created from chat either: its questions go on the section, existing components are reused by reference, and making it reusable is offered afterwards, through Form Builder's Import.

## Builder Request (Flow Tool Kit 5.10 or later)

One package action, Flow Tool Kit: Builder Request, reads and builds forms in one call where the routes above take several. It runs as the person (their object, field and record access) and needs the Form Builder (Administrator) or Form Builder (Manager) permission set.

**The gate.** Use it only when the org's Flow Tool Kit is 5.10 or later: the version org-catalog reads (`ftkversion.py`), then `builderrequest.available(version)`. Below 5.10, or with the action missing, the skill keeps its own path and says once: "This is faster on Flow Tool Kit 5.10 or later."

- **Call:** `POST /services/data/v67.0/actions/custom/apex/FlowToolKit__FormBuilderRequest_Invocable`. The prefix is the org's own: read it from `GET /services/data/v67.0/actions/custom/apex` (the action whose name ends in `FormBuilderRequest_Invocable`; none before it when the org's copy has no namespace), never assumed. Headless 360: `dispatch` with that `url`, method POST and the body below; a `skillId` only when the connector asks for one, found as above. Claude Code: `python3 builderrequest.py call --target-org <alias> --op <op> --request-file <json>`, the shared script, in every skill that reads or builds forms.
- **Body:** `{"inputs": [{"operation": "<op>", "requestJson": "<the request, as one JSON string>"}]}`. At most 10 inputs a call; a `deployMetadataForm` goes alone, one form a call (`builderrequest.batch`).
- **Answer:** for each input `isSuccess`, `errorMessage` and `resultJson`, a JSON string; a refusal's is `{"schemaVersion": 1, "error": {"code": "..."}}`. `builderrequest.parse` gives each `ok`, `code`, `message` and `data`.

| Operation | Kind | One request (`requestJson`) |
|---|---|---|
| formCatalog | read, paged | `{"schemaVersion": 1, "objects": ["Contact"], "offset": 0, "pageSize": 25}` |
| getFormTemplate | read | `{"schemaVersion": 1, "templateId": "a0F000000000001AAA", "includeSectionJson": false}` |
| objectSchema | read, paged | `{"schemaVersion": 1, "objects": ["Contact", "FlowToolKit__Form_Submission__c"], "offset": 0}` |
| ensureFormObject | change | `{"schemaVersion": 1, "objectApiName": "Contact"}` |
| createFormComponent | change | `{"schemaVersion": 1, "component": {"QualifiedApiName": "Volunteer_Profile", ...}}` (the component's design) |
| createFormTemplate | change | `{"schemaVersion": 1, "template": {"formTemplate": {"Name": "Volunteer Sign Up"}, "formTemplatePages": [{"FlowToolKit__Position__c": 1, "FlowToolKit__Page_Label__c": "About you", "FlowToolKit__Form_Template_Page_Sections__r": {"records": [{"FlowToolKit__Position__c": 1, "FlowToolKit__Title__c": "About you", "FlowToolKit__Form_Component__c": "a2o000000000001AAA"}], "done": true, "totalSize": 1}}]}}` (a template's Export shape: no other key holds the sections; a section names its record component's Id) |
| deployMetadataForm | change, alone | `{"schemaVersion": 1, "form": {"QualifiedApiName": "Volunteer_Intake", "Label": "Volunteer intake", "*__sections__r": [...]}}` |

- **Pages are joined before anything uses them.** Send `offset` as the last page's `nextOffset` until it is null; formCatalog sends the first page's `asOf` on every later page; an objectSchema entry with `continued: true` joins the object of the same name (`builderrequest.pages`).
- **A refusal is a stop.** Say `builderrequest.stop_text`'s one line, and never send the same work through another call, tool or route without a new yes. The only resend is a `NOT_RUN` request, as it was, in a new call.
- **A change waits for the yes the skill already asks** ([asking.md](asking.md), Changes in the org), and every rule in What every change in chat keeps to still holds: the read back included.
