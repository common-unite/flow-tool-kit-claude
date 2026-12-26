# Saving and turning on a flow through the API

Turning a flow on from chat, and why saving one is not from chat. **The save's route is off** ([Chat's routes](../../../shared/standards/org-connector.md)): through the connector every flow create answered a server error, twice after a person's yes (issues 633 and 712).

The save below is what the API takes, as confirmed with the Salesforce CLI, for the day a connector carries it. Headless 360's flow skill saves a flow with Flow Builder's own save, so the connector calls the same Salesforce endpoints. [../../shared/lib/chatflow.py](../../../shared/lib/chatflow.py) prints every request below; send nothing it did not print.

**Confirmed** 2026-12-06 in a Developer Edition scratch org with a namespace, on API 68.0, with the Salesforce CLI (`sf api request rest`). Test flows were drafts made for the test; one autolaunched test flow was turned on and off again. Not yet confirmed through the Headless 360 connector itself: the chat test does that (below).

**Contents**

- From chat, step by step
- Saving: Flow Builder's own save
- Turning a version on
- What the chat test checks

## From chat, step by step

For new-mapping-flow and build-flow-section alike:

1. **Hand the flow over.** `python3 ../../shared/lib/chatflow.py save <Flow_Api_Name>.flow-meta.xml --out flow.json` writes the draft, always in user mode (a file in system mode is not from chat), and prints `tell_them` (what it does, when it runs, the exact command that deploys it, and the way without the CLI), `validate` and `file`. Send `validate` once when a connector is on (it saves nothing), say what Salesforce answered in one line, then say `tell_them` word for word and attach the file. **It asks nothing, and neither do you**: there is no save to say yes to.
2. **Turning it on**, once it is in the org, is a route of its own, its own question, only when the person asks: `python3 ../../shared/lib/chatflow.py on <Flow_Api_Name> [--version <n>] --connector "<name>" --out flow-on.json`, then build-template's `chatbuild.py` (`yes`, `next <file>`; the answer to the step `org` goes back with `next <file> --org <its answer>`, which gives the change, and every other with `sent <file> --step <its step> --rows <its answer>`; then `reads` and `check`). A version with errors, or one not in user mode, is never turned on from chat.

When the save's route is on again, `save` prints its reads and one question instead; the connector's own "approve" is then only the mechanical step after that yes (`when_the_connector_asks`), and the draft is read back by Id and compared whole.

## Saving: Flow Builder's own save

`POST /services/data/v68.0/flowbuilder/flow/actions/save`. **Not on API 67.0** (404 NOT_FOUND there): an org that answers 404 does not have it yet, and nothing was written.

```json
{"flow": {"fullName": "<API name>", "metadata": { "<the flow's Metadata, as Tooling's Flow.Metadata holds it>" }}, "saveType": "saveAsNewDefinition"}
```

- **`flow` takes `fullName` and `metadata` only.** Anything more is refused before anything is saved: "Only the Metadata and FullName fields may be specified on Flow, or else Metadata must be excluded" (a `runInMode` beside `metadata`, for one). An unknown name inside it is refused too: "The flow property is not a valid flow definition. Details: Unrecognized field ..."
- **`metadata`** is the flow's definition as JSON, the same shape a Tooling read of `Flow.Metadata` gives: a name the Metadata API repeats is a list even with one item (`recordCreates`, `inputAssignments`, `processMetadataValues`), and one list sent as an object is refused with its name. A number or a yes or no sent as text is taken. [../../shared/lib/flowjson.py](../../../shared/lib/flowjson.py) turns the checked `.flow-meta.xml` into it.
- **`runInMode` goes in `metadata`**, and nowhere else. Sent without it, the flow is stored with none (Tooling `RunInMode` null, the default mode): chat always sends `UserMode`.
- **`status` in `metadata` is not used:** `Active` there is saved as `Draft`. Saving never turns a flow on. Chat sends `Draft`.
- **`saveType`**, a text the save does not check:

| saveType | What it does |
|---|---|
| `saveAsNewDefinition` | A new flow, as version 1. A name the org has already is refused: "The fullName: <Name>-1 for Flow version is not unique." |
| `saveAsNewVersion` | A new version of a flow the org has, by its stored name: in an org with a namespace, `<prefix>__<Name>` (the bare name answers 500 INTERNAL_ERROR "Failed to save and validate flow."). The version that is on stays on |
| anything else, or none | Writes over the latest version in place, when it is a draft, under a new Id; "In field: fullName - no Flow named X found" when there is none. **Never sent** |

- **A new flow in an org with a namespace** is stored under it: `Form_Volunteer_Contact` sent comes back as `<prefix>__Form_Volunteer_Contact`.

### The answer

Always **201**, made or not, so the status says nothing: `isSuccess` does.

```json
{"definitionId": "300...", "errors": [], "flowId": "301...", "fullName": "<prefix>__<Name>", "isSuccess": true, "status": "Draft", "versionNumber": 1, "warnings": []}
```

- `flowId` is the version's Id (what the read back reads), `definitionId` the flow's.
- **Refused:** `isSuccess` false, every Id null, and `errors` holding `{"message": ..., "errorCode": null, "erroneousElementApiName": ..., "erroneousElementType": ..., "erroneousFields": ...}`. Nothing was written.
- **Saved with errors:** `isSuccess` true and `status` `InvalidDraft`, with each error in `warnings` (`errorCode` FIELD_NOT_FOUND, ELEMENT_INVALID_REFERENCE): the draft is in the org, and cannot be turned on until it is fixed in Flow Builder.
- **Saved with warnings:** `isSuccess` true, `status` `Draft`, and `warnings` such as SCREEN_MISSING_FOOTER_AND_LIGHTNING_COMPONENT (a Flow Section's review screen hides its footer on purpose). No failure.
- **Malformed** (an empty `flow`): 400 ILLEGAL_QUERY_PARAMETER_VALUE ("Missing required property: flow." or "saveType"), or 500 INTERNAL_ERROR "Failed to save and validate flow.": read by name first.

### A 500 through the connector (chat test C1, issue 633)

Through the Salesforce MCP connector every flow create answered 500 "Internal error" (this save and a Tooling `Flow` create alike), while `validate` answered, and `/headless/metadata` refuses Flow. So the route is off. If a save was sent all the same, after one 500 it is **never sent again**: `chatbuild.py unclear`, then the read by name.

When the flow is not there, `chatbuild.py sent` prints `tell_them`, `validate` and `file` (`chatflow.hand_over`): send `validate` once (it saves nothing) and say in one line whether Salesforce found errors, then say `tell_them` word for word and attach the `.flow-meta.xml`.

It says plainly that the connector cannot create flows yet, and gives the Salesforce CLI command (`sf project deploy start --source-dir ...`) for Claude Code or whoever deploys to the org. Setup has no import for a flow file, so without the CLI the flow is built in Flow Builder from the file. The file stops there. A 500 whose read finds the flow is a save that went through, and the build goes on.

**Never fall back to the connector's metadata-experts execute-action route after a flow save 500.** It refuses Flow ("Access to experts knowledge is not enabled for metadata type: Flow", probed 2026-12-22 in a scratch org, issue 633), so the hand-over of the validated `.flow-meta.xml` above stays the path.

### The read back

`GET /services/data/v67.0/tooling/query` with `SELECT Id, Status, VersionNumber, RunInMode, ProcessType, Metadata FROM Flow WHERE Id = '<flowId>'` (Tooling gives Metadata for one record a query). `GET /services/data/v68.0/flowbuilder/flow/<flowId>` answers too, with `{"flow": {"id", "definitionId", "fullName", "masterLabel", "metadata", "processType", "status", "versionNumber", ...}}`; chat uses the Tooling read, which every connector that reads Tooling has.

How the org keeps what was sent: every name of the type, most of them null, empty or false; **lists of named things sorted by name** (a Create Records element's `inputAssignments` by `field`); and a screen field's own layout filled in (`styleProperties.verticalAlignment` `top`, `width` 12). `chatbuild.kept_as_sent` compares with all of that taken into account, and anything else that differs is a difference.

Whether an unclear save went through: Tooling `SELECT Id FROM Flow WHERE Definition.DeveloperName = '<Name>' AND Definition.NamespacePrefix = <prefix or null>` (a new flow), or `... WHERE DefinitionId = '<Id>' AND VersionNumber > <the latest before>` (a new version).

### Not used

`POST /services/data/v68.0/flowbuilder/flow/actions/validate` takes `{"flow": {"fullName", "metadata"}}` and saves nothing: `{"errors": [], "isSuccess": true, "warnings": [...]}`. Its warnings do not say which stop a flow being turned on (a Flow Section's review screen warns, and is right), so chat uses it only after a 500 (above), to say whether Salesforce found errors: the save's own `status` says the rest.

## Turning a version on

No action in the `flowbuilder` family turns a flow on (`activate`, `activateVersion`, `setActive`, `status` and the others answer 404). The Tooling API does:

`PATCH /services/data/v67.0/tooling/sobjects/FlowDefinition/<definitionId>` (68.0 the same):

```json
{"Metadata": {"activeVersionNumber": 2, "description": null, "masterLabel": null, "urls": null}}
```

- **204**, no body, when it is on. `activeVersionNumber` null turns the flow off.
- **The whole definition is sent back**, as read right before (`SELECT Id, Metadata FROM FlowDefinition WHERE Id = '<Id>'`, Tooling, one record), with only the number changed.
- **A version with errors:** 400 FLOW_EXCEPTION, one per error, with `extendedErrorDetails` (`severity` WARNING_BLOCK_ACTIVATION). Nothing changed.
- **A version the flow does not have:** 403 INVALID_INPUT "Invalid version number: 9".
- **Read back:** `SELECT DurableId, ActiveVersionId, IsActive FROM FlowDefinitionView WHERE DurableId = '<definitionId>'` (the standard API).

The question before it reads FlowDefinitionView (`ApiName`, `NamespacePrefix`, `Label`, `Description`, `ProcessType`, `TriggerType`, `TriggerObjectOrEventLabel`, `RecordTriggerType`, `ManageableState`, `IsActive`, `ActiveVersionId`, `LatestVersionId`) and FlowVersionView (`VersionNumber`, `Status`, `RunInMode`, `Description`, by `FlowDefinitionViewId`).

## What the chat test checks

Through the Headless 360 connector, in a sandbox or scratch org, before either route is switched on:

1. The connector's `discover` and `describe` (words: "Flow Builder save and flow activation") find a skill whose `describe` names `flowbuilder/flow/actions/save`, and one that names `tooling/sobjects/FlowDefinition`: their `sor_id` goes with each change. Either missing is a stop for that route.
2. The connector sends the printed `url`, `method` and `body` unchanged, a large flow's whole `metadata` included, and its plan before the approve shows that one flow in that org and nothing more.
3. The answer comes back in its envelope with the 201 and `isSuccess`, and `chatbuild.py sent` and `check` take it: a conversion flow (Form Submission to Contact and Account) and a prefill flow, each saved, read back as passed, then turned on and read back as passed.
4. `dispatch_readonly` reads the Tooling `Flow` with its `Metadata` (one record).
